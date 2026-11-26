import ast
import ctypes
import datetime
import math
import operator
import os
import platform
import re
import shutil
import struct
import subprocess
import time
import webbrowser
from shlex import quote
from urllib.parse import quote as url_quote

import eel
import pyautogui
import pvporcupine
import pyaudio
import requests

from engine.config import ASSISTANT_NAME, COUNTRY_CODE, DB_PATH, PICOVOICE_ACCESS_KEY
from engine.db import add_contact, get_connection, init_db
from engine.helper import extract_yt_term, remove_words
from engine.voice import _play_mp3_interruptible

init_db()

_ALLOWED_MATH_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}
_ALLOWED_MATH_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
}
_ALLOWED_MATH_CONSTS = {"pi": math.pi, "e": math.e}


@eel.expose
def playAssistantSound() -> None:
    music_path = os.path.join("www", "assets", "audio", "start_sound.mp3")
    if not os.path.exists(music_path):
        return
    try:
        _play_mp3_interruptible(music_path)
    except Exception as exc:
        print(f"Could not play assistant sound: {exc}")


def openCommand(query: str, db_path: str = DB_PATH) -> str:
    cleaned = query.lower().replace(ASSISTANT_NAME, "").replace("open", "").strip()
    if not cleaned:
        return "Please specify which app or website to open."

    try:
        with get_connection(db_path) as con:
            cursor = con.cursor()
            cursor.execute("SELECT path FROM sys_command WHERE LOWER(name) = LOWER(?)", (cleaned,))
            results = cursor.fetchall()
            if results:
                os.startfile(results[0][0])
                return f"Opened {cleaned}."

            cursor.execute("SELECT url FROM web_command WHERE LOWER(name) = LOWER(?)", (cleaned,))
            results = cursor.fetchall()
            if results:
                webbrowser.open(results[0][0])
                return f"Opened {cleaned} in your browser."

        if cleaned.startswith(("http://", "https://")) or "." in cleaned:
            url = cleaned if cleaned.startswith(("http://", "https://")) else f"https://{cleaned}"
            webbrowser.open(url)
            return f"Opened {url}."

        exe_path = shutil.which(cleaned)
        if exe_path:
            subprocess.Popen([exe_path], shell=False)
            return f"Launched {cleaned}."

        if os.name == "nt":
            subprocess.Popen(["cmd", "/c", "start", "", cleaned], shell=False)
            return f"Attempted to open {cleaned}."

        return f"{cleaned} was not found."
    except Exception as exc:
        return f"Could not open {cleaned}: {exc}"


def PlayYoutube(query: str) -> str:
    search_term = extract_yt_term(query) or query.strip()
    if not search_term:
        return "Please tell me what to play on YouTube."

    try:
        import pywhatkit as kit

        kit.playonyt(search_term)
        return f"Playing {search_term} on YouTube."
    except Exception:
        webbrowser.open(f"https://www.youtube.com/results?search_query={url_quote(search_term)}")
        return f"Opened YouTube search results for {search_term}."


def hotword() -> None:
    porcupine = None
    paud = None
    audio_stream = None
    try:
        create_kwargs = {"keywords": ["jarvis", "alexa"]}
        if PICOVOICE_ACCESS_KEY:
            create_kwargs["access_key"] = PICOVOICE_ACCESS_KEY

        porcupine = pvporcupine.create(**create_kwargs)
        paud = pyaudio.PyAudio()
        audio_stream = paud.open(
            rate=porcupine.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=porcupine.frame_length,
        )

        while True:
            keyword = audio_stream.read(porcupine.frame_length, exception_on_overflow=False)
            pcm = struct.unpack_from("h" * porcupine.frame_length, keyword)
            if porcupine.process(pcm) >= 0:
                print("hotword detected")
                pyautogui.hotkey("ctrl", "j")
                time.sleep(2)
    except Exception as exc:
        print(f"Hotword listener stopped: {exc}")
    finally:
        if audio_stream is not None:
            audio_stream.close()
        if paud is not None:
            paud.terminate()
        if porcupine is not None:
            porcupine.delete()


def findContact(query: str, db_path: str = DB_PATH):
    words_to_remove = [
        ASSISTANT_NAME,
        "make",
        "a",
        "to",
        "phone",
        "call",
        "send",
        "message",
        "sms",
        "whatsapp",
        "wahtsapp",
        "video",
        "mobile",
    ]
    cleaned = remove_words(query, words_to_remove).strip().lower()
    if not cleaned:
        return 0, ""

    try:
        with get_connection(db_path) as con:
            row = con.execute(
                "SELECT mobile_no, name FROM contacts WHERE LOWER(name) LIKE ? OR LOWER(name) LIKE ?",
                (f"%{cleaned}%", f"{cleaned}%"),
            ).fetchone()
            if not row:
                return 0, ""

            mobile_number_str = str(row[0]).strip()
            contact_name = str(row[1]).strip()
            if not mobile_number_str.startswith("+"):
                mobile_number_str = f"{COUNTRY_CODE}{mobile_number_str}"
            return mobile_number_str, contact_name
    except Exception as exc:
        print(f"findContact error: {exc}")
        return 0, ""


def saveContact(name: str, mobile_no: str, db_path: str = DB_PATH) -> str:
    if not name.strip() or not mobile_no.strip():
        return "Both a contact name and phone number are required."
    add_contact(name, mobile_no, db_path=db_path)
    return f"Saved {name.strip()} ({mobile_no.strip()}) to contacts."


def whatsApp(mobile_no: str, message: str, flag: str, name: str) -> str:
    if flag == "message":
        target_tab = 12
        status_message = f"Message sent to {name} on WhatsApp."
    elif flag == "call":
        target_tab = 7
        message = ""
        status_message = f"Started WhatsApp call with {name}."
    else:
        target_tab = 6
        message = ""
        status_message = f"Started WhatsApp video call with {name}."

    encoded_message = url_quote(message)
    whatsapp_url = f"whatsapp://send?phone={mobile_no}&text={encoded_message}"

    if os.name == "nt":
        os.startfile(whatsapp_url)
    else:
        webbrowser.open(whatsapp_url)

    time.sleep(5)
    pyautogui.hotkey("ctrl", "f")
    for _ in range(1, target_tab):
        pyautogui.hotkey("tab")
    pyautogui.hotkey("enter")
    return status_message


def makeCall(name: str, mobileNo: str) -> str:
    cleaned_no = mobileNo.replace(" ", "")
    if not shutil.which("adb"):
        return "ADB is not installed, so I cannot place a mobile call."
    subprocess.run(
        ["adb", "shell", "am", "start", "-a", "android.intent.action.CALL", "-d", f"tel:{quote(cleaned_no)}"],
        check=False,
    )
    return f"Calling {name} via mobile."


def sendMessage(message: str, mobileNo: str, name: str) -> str:
    from engine.helper import adbInput, goback, keyEvent, replace_spaces_with_percent_s, tapEvents

    if not shutil.which("adb"):
        return "ADB is not installed, so I cannot send a mobile SMS."

    encoded_message = replace_spaces_with_percent_s(message)
    encoded_no = replace_spaces_with_percent_s(mobileNo)
    goback(4)
    time.sleep(1)
    keyEvent(3)
    tapEvents(136, 2220)
    tapEvents(819, 2192)
    adbInput(encoded_no)
    tapEvents(601, 574)
    tapEvents(390, 2270)
    adbInput(encoded_message)
    tapEvents(957, 1397)
    return f"SMS sent to {name}."


def getCurrentDatetime() -> str:
    now = datetime.datetime.now()
    return now.strftime("Today is %A, %B %d, %Y and the time is %I:%M %p.")


def getSystemStatus() -> str:
    parts = [f"OS: {platform.system()} {platform.release()}"]

    total, used, free = shutil.disk_usage(os.getcwd())
    free_gb = free / (1024**3)
    total_gb = total / (1024**3)
    parts.append(f"Disk free: {free_gb:.1f} GB of {total_gb:.1f} GB")

    if os.name == "nt":
        class SYSTEM_POWER_STATUS(ctypes.Structure):
            _fields_ = [
                ("ACLineStatus", ctypes.c_byte),
                ("BatteryFlag", ctypes.c_byte),
                ("BatteryLifePercent", ctypes.c_byte),
                ("SystemStatusFlag", ctypes.c_byte),
                ("BatteryLifeTime", ctypes.c_ulong),
                ("BatteryFullLifeTime", ctypes.c_ulong),
            ]

        power = SYSTEM_POWER_STATUS()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power)):
            pct = power.BatteryLifePercent
            if pct <= 100:
                plugged = "plugged in" if power.ACLineStatus == 1 else "on battery"
                parts.append(f"Battery: {pct}% ({plugged})")

    return "; ".join(parts) + "."


def _eval_ast_node(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast_node(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in _ALLOWED_MATH_CONSTS:
        return _ALLOWED_MATH_CONSTS[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ALLOWED_MATH_OPS:
        return _ALLOWED_MATH_OPS[type(node.op)](_eval_ast_node(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_MATH_OPS:
        left = _eval_ast_node(node.left)
        right = _eval_ast_node(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return _ALLOWED_MATH_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _ALLOWED_MATH_FUNCS:
        args = [_eval_ast_node(arg) for arg in node.args]
        return float(_ALLOWED_MATH_FUNCS[node.func.id](*args))
    raise ValueError("Unsupported math expression")


def calculateMath(expression: str) -> str:
    """Safely evaluate arithmetic expressions without using Python eval()."""
    try:
        cleaned = expression.strip().replace("^", "**").replace("×", "*").replace("÷", "/")
        tree = ast.parse(cleaned, mode="eval")
        result = _eval_ast_node(tree)
        if result.is_integer():
            return f"The result is {int(result)}."
        return f"The result is {round(result, 6)}."
    except Exception as exc:
        return f"Could not calculate '{expression}': {exc}"


_WMO_CODES = {
    0: "clear sky",
    1: "mainly clear",
    2: "partly cloudy",
    3: "overcast",
    45: "foggy",
    48: "depositing rime fog",
    51: "light drizzle",
    53: "moderate drizzle",
    55: "dense drizzle",
    61: "slight rain",
    63: "moderate rain",
    65: "heavy rain",
    71: "light snow",
    73: "moderate snow",
    75: "heavy snow",
    80: "rain showers",
    81: "moderate rain showers",
    82: "violent rain showers",
    95: "thunderstorm",
}


def getWeather(city: str = "") -> str:
    """Fetch live weather for a given city (or auto-detected IP location) using Open-Meteo."""
    headers = {"User-Agent": "ZaraVoiceAssistant/1.0"}
    target_city = city.strip()
    lat = None
    lon = None
    place_label = target_city

    try:
        if target_city:
            geo = requests.get(
                "https://geocoding-api.open-meteo.com/v1/search",
                params={"name": target_city, "count": 1, "language": "en", "format": "json"},
                headers=headers,
                timeout=8,
            ).json()
            results = geo.get("results") or []
            if not results:
                return f"I couldn't find weather data for {target_city}."
            top = results[0]
            lat = top["latitude"]
            lon = top["longitude"]
            place_label = top.get("name") or target_city
        else:
            # Auto-detect approximate location via IP
            for ip_url in ("https://ipwho.is/", "https://ipapi.co/json/"):
                try:
                    loc = requests.get(ip_url, headers=headers, timeout=5).json()
                    if loc.get("latitude") is not None and loc.get("longitude") is not None:
                        lat = loc["latitude"]
                        lon = loc["longitude"]
                        place_label = loc.get("city") or loc.get("region") or "your area"
                        break
                except Exception:
                    continue

        if lat is None or lon is None:
            return "Please specify a city name, like 'weather in Delhi'."

        weather = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,weather_code,wind_speed_10m",
            },
            headers=headers,
            timeout=8,
        ).json()
        current = weather.get("current") or {}
        temp = current.get("temperature_2m")
        feels = current.get("apparent_temperature")
        humidity = current.get("relative_humidity_2m")
        wind = current.get("wind_speed_10m")
        desc = _WMO_CODES.get(current.get("weather_code"), "current conditions")

        return (
            f"Currently in {place_label}, it is {temp}°C (feels like {feels}°C) "
            f"with {desc}, {humidity}% humidity, and {wind} km/h wind."
        )
    except Exception as exc:
        return f"Sorry, I couldn't fetch the weather right now: {exc}"


def searchKnowledge(query: str) -> str:
    """Look up factual answers using DuckDuckGo Instant Answer and Wikipedia REST summaries."""
    cleaned = re.sub(
        r"^(?:who is|what is|what are|tell me about|explain|define|when was|where is)\s+",
        "",
        query.strip(),
        flags=re.IGNORECASE,
    ).strip(" ?.")
    if not cleaned:
        return "Please tell me what topic you'd like me to look up."

    headers = {"User-Agent": "ZaraVoiceAssistant/1.0"}

    # 1. Try DuckDuckGo Instant Answer
    try:
        ddg = requests.get(
            "https://api.duckduckgo.com/",
            params={"q": cleaned, "format": "json", "no_html": "1", "skip_disambig": "1"},
            headers=headers,
            timeout=6,
        ).json()
        abstract = (ddg.get("AbstractText") or ddg.get("Answer") or "").strip()
        if abstract:
            sentences = re.split(r"(?<=[.!?])\s+", abstract)
            return " ".join(sentences[:2]).strip()
    except Exception:
        pass

    # 2. Fallback to Wikipedia search + summary
    try:
        search = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "opensearch", "search": cleaned, "limit": 1, "namespace": 0, "format": "json"},
            headers=headers,
            timeout=6,
        ).json()
        titles = search[1] if len(search) > 1 else []
        if titles:
            summary = requests.get(
                f"https://en.wikipedia.org/api/rest_v1/page/summary/{url_quote(titles[0])}",
                headers=headers,
                timeout=6,
            ).json()
            extract = (summary.get("extract") or "").strip()
            if extract:
                sentences = re.split(r"(?<=[.!?])\s+", extract)
                return " ".join(sentences[:2]).strip()
    except Exception:
        pass

    return ""
