import eel

from engine.brain import ask_zara
from engine.db import (
    add_contact,
    add_sys_command,
    add_web_command,
    clear_history,
    get_all_settings,
    get_recent_history,
    set_setting,
)
from engine.voice import listen_voice, safe_eel_call, speak, stop_speaking


def takecommand() -> str:
    return listen_voice()


@eel.expose
def stopSpeaking() -> None:
    stop_speaking()


@eel.expose
def getChatHistory():
    return get_recent_history(limit=30)


@eel.expose
def clearChatHistory() -> bool:
    clear_history()
    return True


@eel.expose
def getSettings():
    from engine import config

    saved = get_all_settings()
    return {
        "ai_provider": saved.get("ai_provider", config.AI_PROVIDER),
        "ai_model": saved.get("ai_model", ""),
        "tts_engine": saved.get("tts_engine", config.TTS_ENGINE),
        "edge_voice": saved.get("edge_voice", config.EDGE_TTS_VOICE),
        "face_auth_enabled": saved.get("face_auth_enabled", "true" if config.ENABLE_FACE_AUTH else "false"),
        "has_gemini_key": bool(saved.get("gemini_api_key") or config.GEMINI_API_KEY),
        "has_groq_key": bool(saved.get("groq_api_key") or config.GROQ_API_KEY),
        "has_openai_key": bool(saved.get("openai_api_key") or config.OPENAI_API_KEY),
    }


@eel.expose
def saveSettings(payload: dict) -> bool:
    if not isinstance(payload, dict):
        return False

    for key in ("ai_provider", "ai_model", "tts_engine", "edge_voice", "face_auth_enabled"):
        if key in payload and payload[key] is not None:
            set_setting(key, str(payload[key]).strip())

    # Only overwrite API keys if the user entered a non-empty value
    for key in ("gemini_api_key", "groq_api_key", "openai_api_key"):
        val = (payload.get(key) or "").strip()
        if val:
            set_setting(key, val)

    return True


@eel.expose
def addQuickContact(name: str, phone: str) -> bool:
    if not name.strip() or not phone.strip():
        return False
    add_contact(name, phone)
    return True


@eel.expose
def addQuickShortcut(kind: str, name: str, target: str) -> bool:
    if not name.strip() or not target.strip():
        return False
    if kind == "app":
        add_sys_command(name, target)
    else:
        add_web_command(name, target)
    return True


@eel.expose
def allCommands(message=1):
    if message == 1:
        query = listen_voice()
    else:
        query = str(message).strip()

    if not query:
        speak("I didn't catch that. Please try again.")
        safe_eel_call("ShowHood")
        return

    print(f"Command query: {query}")
    safe_eel_call("senderText", query)

    try:
        reply = ask_zara(query)
        speak(reply)
    except Exception as exc:
        print(f"Error handling command '{query}': {exc}")
        speak("Sorry, something went wrong while processing that request.")
    finally:
        safe_eel_call("ShowHood")
