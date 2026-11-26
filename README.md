# Personal AI Voice Assistant — Z.A.R.A.

An upgraded **Agentic AI Desktop Voice Assistant** for Windows built with **Python**, **Eel**, **Multi-Provider LLM Tool Calling** (Gemini / Groq / OpenAI / Local Ollama), **Neural TTS (`edge-tts`)**, **OpenCV Face Authentication**, **Whisper / Google Speech-to-Text**, **WhatsApp Desktop automation**, and **ADB** Android integration.

## Features
* **AI Brain with Tool Calling (`engine/brain.py`):** Natural-language understanding across **Google Gemini**, **Groq**, **OpenAI**, or **Local Ollama** (with persistent SQLite conversation memory and smart local fallback).
* **10 Built-in Agent Tools:** Open apps/websites, play YouTube, send WhatsApp messages/calls, place Android mobile calls/SMS via ADB, save contacts by voice, check date/time, inspect battery & disk status, and safely evaluate math expressions.
* **Natural Neural Voice (`engine/voice.py`):** Interruptible `edge-tts` neural voices (e.g., `en-IN-NeerjaNeural`, `en-US-AriaNeural`) with automatic offline `pyttsx3` (SAPI5) fallback.
* **Interactive Desktop UI (`www/`):** Jarvis-style particle orb, SiriWave visualizer, Stop Speaking (`Esc`) button, persistent chat history drawer, and an in-app **Settings Modal** (`⚙`) to configure AI keys, voices, contacts, and app shortcuts.

## Setup

1. **Create a virtual environment & install dependencies (Python 3.10–3.12):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. **Configure AI API Key (Optional — or set inside the UI Settings gear icon):**
   Copy `.env.example` to `.env` and add one of:
   * `GEMINI_API_KEY` (free tier at Google AI Studio)
   * `GROQ_API_KEY` (fast Llama + Whisper STT)
   * `OPENAI_API_KEY`
   * Or run **Ollama** locally (`http://localhost:11434`) with zero API keys!

3. **Initialize the SQLite database (`zara.db`):**
   ```powershell
   python -m engine.db
   ```

## Running Zara

* **Full launcher (UI + background Porcupine hotword process):**
  ```powershell
  .\.venv\Scripts\python.exe run.py
  ```
* **UI only (skip webcam face auth if desired):**
  ```powershell
  $env:ZARA_ENABLE_FACE_AUTH = "false"
  .\.venv\Scripts\python.exe main.py
  ```

## Running Unit Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
