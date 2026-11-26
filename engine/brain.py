import json
import re
from typing import Any, Callable

import requests

from engine import config
from engine.db import clear_history, get_all_settings, get_recent_history, save_message
from engine.features import (
    PlayYoutube,
    calculateMath,
    findContact,
    getCurrentDatetime,
    getSystemStatus,
    getWeather,
    makeCall,
    openCommand,
    saveContact,
    searchKnowledge,
    sendMessage,
    whatsApp,
)

SYSTEM_PROMPT = (
    "You are Z.A.R.A., a sharp, friendly AI personal voice assistant running on Windows. "
    "Keep responses concise (1-3 clear sentences unless asked for detail) and natural to speak aloud. "
    "Avoid markdown symbols like asterisks or backticks. "
    "Whenever the user asks to open apps or websites, play YouTube, send messages, place calls, "
    "check time/date, check system status, calculate math, or save contacts, invoke the appropriate tool."
)


def _tool_open_app_or_website(target: str) -> str:
    return openCommand(f"open {target}")


def _tool_play_youtube(query: str) -> str:
    return PlayYoutube(f"play {query} on youtube")


def _tool_send_whatsapp_message(contact_name: str, message: str) -> str:
    mobile_no, name = findContact(contact_name)
    if mobile_no == 0:
        return f"Could not find {contact_name} in contacts."
    return whatsApp(mobile_no, message, "message", name)


def _tool_make_whatsapp_call(contact_name: str, video: bool = False) -> str:
    mobile_no, name = findContact(contact_name)
    if mobile_no == 0:
        return f"Could not find {contact_name} in contacts."
    return whatsApp(mobile_no, "", "video call" if video else "call", name)


def _tool_send_mobile_sms(contact_name: str, message: str) -> str:
    mobile_no, name = findContact(contact_name)
    if mobile_no == 0:
        return f"Could not find {contact_name} in contacts."
    return sendMessage(message, mobile_no, name)


def _tool_make_mobile_call(contact_name: str) -> str:
    mobile_no, name = findContact(contact_name)
    if mobile_no == 0:
        return f"Could not find {contact_name} in contacts."
    return makeCall(name, mobile_no)


def _tool_remember_contact(name: str, phone: str) -> str:
    return saveContact(name, phone)


TOOL_SPECS: list[dict[str, Any]] = [
    {
        "name": "open_app_or_website",
        "description": "Open a desktop application or website by name or URL (e.g. youtube, google, github, notepad).",
        "parameters": {
            "type": "object",
            "properties": {"target": {"type": "string", "description": "App name, shortcut name, or URL"}},
            "required": ["target"],
        },
        "handler": _tool_open_app_or_website,
    },
    {
        "name": "play_youtube",
        "description": "Play or search for a video or song on YouTube.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Song or video query"}},
            "required": ["query"],
        },
        "handler": _tool_play_youtube,
    },
    {
        "name": "send_whatsapp_message",
        "description": "Send a WhatsApp text message to a saved contact.",
        "parameters": {
            "type": "object",
            "properties": {
                "contact_name": {"type": "string", "description": "Contact name to look up"},
                "message": {"type": "string", "description": "Message text to send"},
            },
            "required": ["contact_name", "message"],
        },
        "handler": _tool_send_whatsapp_message,
    },
    {
        "name": "make_whatsapp_call",
        "description": "Start a WhatsApp audio or video call with a saved contact.",
        "parameters": {
            "type": "object",
            "properties": {
                "contact_name": {"type": "string", "description": "Contact name to call"},
                "video": {"type": "boolean", "description": "True for video call, false for audio call"},
            },
            "required": ["contact_name"],
        },
        "handler": _tool_make_whatsapp_call,
    },
    {
        "name": "send_mobile_sms",
        "description": "Send an SMS message via connected Android phone (ADB).",
        "parameters": {
            "type": "object",
            "properties": {
                "contact_name": {"type": "string", "description": "Contact name"},
                "message": {"type": "string", "description": "SMS body"},
            },
            "required": ["contact_name", "message"],
        },
        "handler": _tool_send_mobile_sms,
    },
    {
        "name": "make_mobile_call",
        "description": "Place a mobile phone call via connected Android phone (ADB).",
        "parameters": {
            "type": "object",
            "properties": {"contact_name": {"type": "string", "description": "Contact name"}},
            "required": ["contact_name"],
        },
        "handler": _tool_make_mobile_call,
    },
    {
        "name": "remember_contact",
        "description": "Save a new contact name and phone number into Zara's local SQLite database.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Person's name"},
                "phone": {"type": "string", "description": "Phone number"},
            },
            "required": ["name", "phone"],
        },
        "handler": _tool_remember_contact,
    },
    {
        "name": "get_current_datetime",
        "description": "Get the current local date, day of week, and time.",
        "parameters": {"type": "object", "properties": {}},
        "handler": getCurrentDatetime,
    },
    {
        "name": "get_system_status",
        "description": "Check OS, disk free space, and battery status.",
        "parameters": {"type": "object", "properties": {}},
        "handler": getSystemStatus,
    },
    {
        "name": "calculate",
        "description": "Evaluate a mathematical expression safely.",
        "parameters": {
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "Math expression like '25 * 14 + 3'"}},
            "required": ["expression"],
        },
        "handler": calculateMath,
    },
    {
        "name": "get_weather",
        "description": "Get live current weather conditions for a city or current location.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name, or empty string for current location"}
            },
        },
        "handler": getWeather,
    },
    {
        "name": "search_knowledge",
        "description": "Look up general factual information or summaries from Wikipedia / DuckDuckGo.",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Topic or question to look up"}},
            "required": ["query"],
        },
        "handler": searchKnowledge,
    },
]

_TOOL_HANDLERS: dict[str, Callable[..., str]] = {t["name"]: t["handler"] for t in TOOL_SPECS}


def _execute_tool(name: str, args: dict[str, Any]) -> str:
    handler = _TOOL_HANDLERS.get(name)
    if handler is None:
        return f"Unknown tool: {name}"
    try:
        return str(handler(**args))
    except Exception as exc:
        return f"Tool '{name}' error: {exc}"


def _gemini_declarations() -> list[dict[str, Any]]:
    return [{"name": t["name"], "description": t["description"], "parameters": t["parameters"]} for t in TOOL_SPECS]


def _openai_tools() -> list[dict[str, Any]]:
    return [
        {"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["parameters"]}}
        for t in TOOL_SPECS
    ]


def _run_gemini(history: list[dict[str, str]], api_key: str, model: str) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    contents = []
    for msg in history:
        role = "model" if msg["role"] == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": msg["content"]}]})

    for _ in range(5):
        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": list(contents),
            "tools": [{"functionDeclarations": _gemini_declarations()}],
        }
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            break

        content = candidates[0].get("content", {})
        parts = content.get("parts", [])
        contents.append({"role": "model", "parts": parts})

        fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
        if not fn_calls:
            texts = [p["text"] for p in parts if "text" in p]
            if texts:
                return " ".join(texts).strip()
            break

        fn_responses = []
        for call in fn_calls:
            result = _execute_tool(call["name"], call.get("args") or {})
            fn_responses.append(
                {"functionResponse": {"name": call["name"], "response": {"result": result}}}
            )
        contents.append({"role": "user", "parts": fn_responses})

    return "Done."


def _run_openai_compatible(
    history: list[dict[str, str]],
    base_url: str,
    api_key: str,
    model: str,
) -> str:
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}, *history]

    for _ in range(5):
        payload: dict[str, Any] = {
            "model": model,
            "messages": list(messages),
            "tools": _openai_tools(),
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=30)
        resp.raise_for_status()
        choice = resp.json()["choices"][0]["message"]
        messages.append(choice)

        tool_calls = choice.get("tool_calls") or []
        if not tool_calls:
            return (choice.get("content") or "Done.").strip()

        for tc in tool_calls:
            fn = tc["function"]
            raw_args = fn.get("arguments") or "{}"
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            result = _execute_tool(fn["name"], args)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result,
                }
            )

    return "Done."


def _resolved_provider_config(db_path: str = config.DB_PATH) -> tuple[str, dict[str, str]]:
    """Determine which AI backend to use based on saved DB settings and environment variables."""
    saved = get_all_settings(db_path)
    provider = saved.get("ai_provider", config.AI_PROVIDER).lower()
    gemini_key = saved.get("gemini_api_key") or config.GEMINI_API_KEY
    openai_key = saved.get("openai_api_key") or config.OPENAI_API_KEY
    groq_key = saved.get("groq_api_key") or config.GROQ_API_KEY
    ollama_url = saved.get("ollama_base_url") or config.OLLAMA_BASE_URL
    custom_model = saved.get("ai_model", "").strip()

    creds = {
        "gemini_key": gemini_key,
        "gemini_model": custom_model if provider == "gemini" and custom_model else config.GEMINI_MODEL,
        "openai_key": openai_key,
        "openai_url": config.OPENAI_BASE_URL,
        "openai_model": custom_model if provider == "openai" and custom_model else config.OPENAI_MODEL,
        "groq_key": groq_key,
        "groq_model": custom_model if provider == "groq" and custom_model else config.GROQ_MODEL,
        "ollama_url": ollama_url,
        "ollama_model": custom_model if provider == "ollama" and custom_model else config.OLLAMA_MODEL,
    }

    if provider != "auto":
        return provider, creds

    if gemini_key:
        return "gemini", creds
    if groq_key:
        return "groq", creds
    if openai_key:
        return "openai", creds

    # Probe local Ollama if running
    try:
        ping_url = ollama_url.rstrip("/").replace("/v1", "") + "/api/tags"
        if requests.get(ping_url, timeout=0.6).ok:
            return "ollama", creds
    except Exception:
        pass

    return "local", creds


def local_intent_fallback(query: str, db_path: str = config.DB_PATH) -> str:
    """Handle direct assistant commands locally when no cloud/Ollama LLM is configured."""
    lowered = query.strip().lower()

    if lowered in ("hi", "hello", "hey", "hi zara", "hello zara"):
        return "Hello! I am Zara. Ask me to open apps, play YouTube, check the time or battery, calculate math, or add an AI API key in Settings for full conversation."

    if "clear" in lowered and ("history" in lowered or "memory" in lowered):
        clear_history(db_path)
        return "Conversation memory cleared."

    if "time" in lowered or "date" in lowered or "day is it" in lowered:
        return getCurrentDatetime()

    if "weather" in lowered or "temperature" in lowered:
        city_match = re.search(r"(?:weather|temperature)\s+(?:in|at|for)\s+([a-zA-Z\s]+)", lowered)
        city = city_match.group(1).strip() if city_match else ""
        return getWeather(city)

    if any(k in lowered for k in ("battery", "system status", "disk space", "storage")):
        return getSystemStatus()

    calc_match = re.match(r"^(?:calculate|compute|what is)\s+(.+)$", lowered)
    if calc_match:
        expr = calc_match.group(1)
        if re.search(r"[0-9+\-*/^%]", expr):
            return calculateMath(expr)

    remember_match = re.match(r"^(?:remember|save)\s+([a-zA-Z ]+?)'?s?\s+(?:number|phone)\s+(?:is\s+)?([+\d \-]+)$", lowered)
    if remember_match:
        return saveContact(remember_match.group(1).strip().title(), remember_match.group(2), db_path=db_path)

    if lowered.startswith("open ") or " open " in f" {lowered}":
        return openCommand(lowered, db_path=db_path)

    if "on youtube" in lowered:
        return PlayYoutube(lowered)

    if any(k in lowered for k in ("send message", "send sms", "phone call", "video call")):
        mobile_no, name = findContact(lowered, db_path=db_path)
        if mobile_no == 0:
            return "I couldn't find that contact. You can add contacts in Settings or say 'remember Rahul's number is 9876543210'."
        if "video call" in lowered:
            return whatsApp(mobile_no, "", "video call", name)
        if "phone call" in lowered:
            return whatsApp(mobile_no, "", "call", name)
        return f"Found {name} ({mobile_no}). In Settings, add an AI key so I can compose and send messages from natural speech."

    knowledge = searchKnowledge(query)
    if knowledge:
        return knowledge

    return (
        "No AI provider key is configured yet. Open the Settings gear icon to add a Gemini, Groq, or OpenAI key "
        "(or run Ollama locally) for full AI conversations, or ask me about weather, facts, time, math, or opening apps."
    )


def ask_zara(user_text: str, db_path: str = config.DB_PATH) -> str:
    """Process a user query using the configured AI brain + tool calling, with memory and local fallback."""
    cleaned = user_text.strip()
    if not cleaned:
        return "I didn't catch that. Please try again."

    # Quick direct local memory clear command
    if cleaned.lower() in ("clear history", "clear memory", "reset memory"):
        clear_history(db_path)
        return "Conversation history cleared."

    save_message("user", cleaned, db_path=db_path)
    history = get_recent_history(limit=20, db_path=db_path)

    provider, creds = _resolved_provider_config(db_path)
    reply = ""

    try:
        if provider == "gemini" and creds["gemini_key"]:
            reply = _run_gemini(history, creds["gemini_key"], creds["gemini_model"])
        elif provider == "groq" and creds["groq_key"]:
            reply = _run_openai_compatible(
                history,
                "https://api.groq.com/openai/v1",
                creds["groq_key"],
                creds["groq_model"],
            )
        elif provider == "openai" and creds["openai_key"]:
            reply = _run_openai_compatible(
                history,
                creds["openai_url"],
                creds["openai_key"],
                creds["openai_model"],
            )
        elif provider == "ollama":
            reply = _run_openai_compatible(
                history,
                creds["ollama_url"],
                "ollama",
                creds["ollama_model"],
            )
    except Exception as exc:
        print(f"AI provider '{provider}' failed, falling back locally: {exc}")
        reply = ""

    if not reply:
        reply = local_intent_fallback(cleaned, db_path=db_path)

    save_message("assistant", reply, db_path=db_path)
    return reply
