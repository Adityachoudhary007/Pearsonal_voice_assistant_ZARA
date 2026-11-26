import os
import shutil
import subprocess
import webbrowser

import eel

# Registers all @eel.expose functions (allCommands, stopSpeaking, settings, history)
import engine.command  # noqa: F401
from engine.auth import recoganize
from engine.config import ENABLE_ADB_ON_STARTUP, ENABLE_FACE_AUTH
from engine.db import get_setting, init_db
from engine.features import playAssistantSound
from engine.voice import safe_eel_call, speak


def _open_ui(url: str) -> None:
    """Open the assistant UI in Edge app mode if available, otherwise default browser."""
    edge_path = shutil.which("msedge") or shutil.which("msedge.exe")
    if not edge_path and os.name == "nt":
        for candidate in (
            os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        ):
            if os.path.exists(candidate):
                edge_path = candidate
                break

    if edge_path:
        subprocess.Popen([edge_path, f"--app={url}"], shell=False)
    else:
        webbrowser.open(url)


def start() -> None:
    init_db()
    eel.init("www")
    playAssistantSound()

    @eel.expose
    def init():
        if ENABLE_ADB_ON_STARTUP and os.path.exists("device.bat") and shutil.which("adb"):
            try:
                subprocess.call(["device.bat"], timeout=15)
            except Exception as exc:
                print(f"ADB setup skipped: {exc}")

        safe_eel_call("hideLoader")

        face_setting = get_setting("face_auth_enabled")
        use_face_auth = (
            face_setting.lower() in ("1", "true", "yes")
            if face_setting is not None
            else ENABLE_FACE_AUTH
        )

        if use_face_auth:
            speak("Ready for Face Authentication", notify_ui=False)
            flag = recoganize.AuthenticateFace()
        else:
            flag = 1

        if flag == 1:
            safe_eel_call("hideFaceAuth")
            speak("Face Authentication Successful", notify_ui=False)
            safe_eel_call("hideFaceAuthSuccess")
            speak("Hello, welcome back. How can I help you?", notify_ui=False)
            safe_eel_call("hideStart")
            playAssistantSound()
        else:
            speak("Face Authentication Failed", notify_ui=False)

    _open_ui("http://localhost:8000/index.html")
    eel.start("index.html", mode=None, host="localhost", port=8000, block=True)


if __name__ == "__main__":
    start()
