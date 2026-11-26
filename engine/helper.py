import re
import shutil
import subprocess
import time
from typing import Iterable, Optional


def extract_yt_term(command: str) -> Optional[str]:
    """Extract the search term from commands like 'play <song> on youtube' or '<song> on youtube'."""
    if not command:
        return None

    match = re.search(r"play\s+(.*?)\s+on\s+youtube", command, re.IGNORECASE)
    if match:
        term = match.group(1).strip()
        return term or None

    match = re.search(r"^(.*?)\s+on\s+youtube$", command.strip(), re.IGNORECASE)
    if match:
        term = re.sub(r"^(search|find|watch)\s+", "", match.group(1).strip(), flags=re.IGNORECASE).strip()
        return term or None

    return None


def remove_words(input_string: str, words_to_remove: Iterable[str]) -> str:
    """Remove unwanted filler/command words case-insensitively."""
    blocked = {word.lower() for word in words_to_remove}
    words = input_string.split()
    filtered_words = [word for word in words if word.lower() not in blocked]
    return " ".join(filtered_words)


def _run_adb(args: list[str]) -> bool:
    """Run an adb command safely without shell interpolation."""
    if not shutil.which("adb"):
        print("ADB executable not found in PATH.")
        return False
    try:
        subprocess.run(["adb", *args], check=False, timeout=10)
        return True
    except Exception as exc:
        print(f"ADB command failed: {exc}")
        return False


def keyEvent(key_code: int) -> None:
    _run_adb(["shell", "input", "keyevent", str(key_code)])
    time.sleep(1)


def tapEvents(x: int, y: int) -> None:
    _run_adb(["shell", "input", "tap", str(x), str(y)])
    time.sleep(1)


def adbInput(message: str) -> None:
    _run_adb(["shell", "input", "text", message])
    time.sleep(1)


def goback(key_code: int) -> None:
    for _ in range(6):
        keyEvent(key_code)


def replace_spaces_with_percent_s(input_string: str) -> str:
    return input_string.replace(" ", "%s")
