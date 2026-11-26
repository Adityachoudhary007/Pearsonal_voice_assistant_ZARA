import asyncio
import ctypes
import os
import re
import tempfile
import threading
import time
import uuid

import eel
import pyttsx3
import requests
import speech_recognition as sr

from engine import config
from engine.db import get_all_settings

_stop_event = threading.Event()
_speech_lock = threading.Lock()


def safe_eel_call(fn_name: str, *args) -> None:
    """Invoke an exposed JS function via Eel and flush WebSocket frames immediately."""
    try:
        fn = getattr(eel, fn_name, None)
        if fn is not None:
            fn(*args)
            eel.sleep(0.01)
    except Exception:
        pass


def clean_text_for_speech(text: str) -> str:
    """Strip markdown syntax so spoken TTS output sounds natural."""
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", str(text))
    cleaned = re.sub(r"[`*_~#>]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def stop_speaking() -> None:
    """Signal any active audio playback to stop immediately."""
    _stop_event.set()


def _play_mp3_interruptible(file_path: str) -> None:
    """Play an MP3 file cleanly with interrupt support on Windows, or fallback to playsound."""
    if os.name == "nt":
        winmm = ctypes.windll.winmm
        alias = f"zara_tts_{uuid.uuid4().hex[:8]}"
        buf = ctypes.create_unicode_buffer(64)

        def mci(cmd: str) -> int:
            return winmm.mciSendStringW(cmd, buf, len(buf), None)

        if mci(f'open "{file_path}" type mpegvideo alias {alias}') == 0:
            try:
                mci(f"play {alias}")
                while not _stop_event.is_set():
                    if mci(f"status {alias} mode") != 0:
                        break
                    if buf.value.lower() != "playing":
                        break
                    time.sleep(0.05)
                if _stop_event.is_set():
                    mci(f"stop {alias}")
            finally:
                mci(f"close {alias}")
            return

    from playsound import playsound

    playsound(file_path)


def _speak_edge_tts(spoken_text: str, voice: str) -> bool:
    """Synthesize neural speech using edge-tts into a temporary MP3 and play it."""
    import edge_tts

    tmp_file = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
    tmp_path = tmp_file.name
    tmp_file.close()

    try:
        async def _synthesize():
            communicate = edge_tts.Communicate(spoken_text, voice)
            await communicate.save(tmp_path)

        asyncio.run(_synthesize())
        if not _stop_event.is_set():
            _play_mp3_interruptible(tmp_path)
        return True
    except Exception as exc:
        print(f"Edge TTS unavailable, falling back to SAPI5: {exc}")
        return False
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except OSError:
            pass


def _speak_sapi5(spoken_text: str) -> None:
    """Offline Windows SAPI5 TTS fallback via pyttsx3."""
    com_initialized = False
    try:
        if os.name == "nt":
            try:
                import comtypes

                comtypes.CoInitialize()
                com_initialized = True
            except Exception:
                pass
        engine = pyttsx3.init("sapi5")
        voices = engine.getProperty("voices")
        if voices:
            selected_voice = voices[1].id if len(voices) > 1 else voices[0].id
            engine.setProperty("voice", selected_voice)
        engine.setProperty("rate", 174)
        engine.say(spoken_text)
        engine.runAndWait()
    except Exception as exc:
        print(f"TTS unavailable: {exc}")
    finally:
        if com_initialized:
            try:
                import comtypes

                comtypes.CoUninitialize()
            except Exception:
                pass


def speak(text: str, notify_ui: bool = True) -> None:
    """Display text in the UI and speak it aloud using neural Edge TTS or SAPI5 fallback."""
    text_str = str(text)
    print(f"Zara: {text_str}")
    if notify_ui:
        safe_eel_call("DisplayMessage", text_str)
        safe_eel_call("receiverText", text_str)

    spoken = clean_text_for_speech(text_str)
    if not spoken:
        return

    runtime = get_all_settings()
    tts_engine = runtime.get("tts_engine", config.TTS_ENGINE).lower()
    edge_voice = runtime.get("edge_voice", config.EDGE_TTS_VOICE)

    with _speech_lock:
        _stop_event.clear()
        if tts_engine == "edge":
            if _speak_edge_tts(spoken, edge_voice):
                return
        if not _stop_event.is_set():
            _speak_sapi5(spoken)


def _transcribe_with_whisper_api(wav_bytes: bytes, api_key: str, url: str, model: str) -> str:
    """Transcribe WAV audio via Groq or OpenAI Whisper API."""
    resp = requests.post(
        url,
        headers={"Authorization": f"Bearer {api_key}"},
        files={"file": ("speech.wav", wav_bytes, "audio/wav")},
        data={"model": model},
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("text", "").strip()


def listen_voice() -> str:
    """Capture microphone audio and transcribe with Whisper API (if configured) or Google STT."""
    r = sr.Recognizer()
    r.dynamic_energy_threshold = True

    try:
        with sr.Microphone() as source:
            print("listening....")
            safe_eel_call("DisplayMessage", "listening....")
            r.pause_threshold = 0.8
            r.adjust_for_ambient_noise(source, duration=0.4)
            audio = r.listen(source, timeout=10, phrase_time_limit=12)
    except sr.WaitTimeoutError:
        print("Listening timed out.")
        return ""
    except Exception as exc:
        print(f"Microphone error: {exc}")
        return ""

    safe_eel_call("DisplayMessage", "recognizing....")
    runtime = get_all_settings()
    groq_key = runtime.get("groq_api_key") or config.GROQ_API_KEY
    openai_key = runtime.get("openai_api_key") or config.OPENAI_API_KEY

    wav_data = audio.get_wav_data()
    if groq_key:
        try:
            text = _transcribe_with_whisper_api(
                wav_data,
                groq_key,
                "https://api.groq.com/openai/v1/audio/transcriptions",
                "whisper-large-v3-turbo",
            )
            if text:
                print(f"user said (Groq Whisper): {text}")
                safe_eel_call("DisplayMessage", text)
                return text
        except Exception as exc:
            print(f"Groq Whisper fallback to Google STT: {exc}")
    elif openai_key:
        try:
            text = _transcribe_with_whisper_api(
                wav_data,
                openai_key,
                f"{config.OPENAI_BASE_URL.rstrip('/')}/audio/transcriptions",
                "whisper-1",
            )
            if text:
                print(f"user said (OpenAI Whisper): {text}")
                safe_eel_call("DisplayMessage", text)
                return text
        except Exception as exc:
            print(f"OpenAI Whisper fallback to Google STT: {exc}")

    try:
        query = r.recognize_google(audio, language="en-in")
        print(f"user said: {query}")
        safe_eel_call("DisplayMessage", query)
        return query.strip()
    except sr.UnknownValueError:
        print("Could not understand audio.")
        return ""
    except sr.RequestError as exc:
        print(f"Speech recognition service error: {exc}")
        return ""
    except Exception as exc:
        print(f"Recognition error: {exc}")
        return ""
