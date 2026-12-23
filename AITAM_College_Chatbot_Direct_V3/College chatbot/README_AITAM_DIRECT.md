# AITAM AI Voice Assistant — Direct Python integration

## Included
This project retains the uploaded college documents, existing ChromaDB collection
(14 records, 768-dimensional embeddings), local Whisper Base model, original web
frontend, and existing chatbot modules. The voice assistant imports
`backend/chat.py:generate_answer` directly. FastAPI and Uvicorn are retained for
the existing web frontend only; they are not started by the voice assistant.
Existing Ollama code uses its local loopback HTTP interface at port 11434 to
execute `llama3.2:3b` and `nomic-embed-text`. There are no external API keys.
Web searching is disabled for voice by default (`ALLOW_WEB_SEARCH=False` in
`backend/voice_assistant/config.py`). The existing web chatbot retains its
previous online search behavior. A local-only current-information request gets
an explicit unavailable message rather than a guessed live answer.

## Installation on Windows
1. Keep a backup of your current project. Extract the ZIP into a separate test
   folder, or merge into your existing `D:\College chatbot` after backup.
   The ZIP contains a top-level `College chatbot` directory.
2. From CMD:
   ```
   cd /d "D:\College chatbot\backend\voice_assistant"
   setup_assistant.bat
   ```
   This creates a Python 3.13 virtual environment if needed or reuses the
   existing one; it installs the voice and backend dependencies. Internet is
   needed for first-time package installation unless packages are cached.
   The archived Windows virtual environment was excluded because venvs are
   not portable. Existing test recordings and logs were excluded as well.
3. Install Ollama if not already installed, then confirm local models:
   ```
   ollama list
   ```
   If missing, download once:
   ```
   ollama pull llama3.2:3b
   ollama pull nomic-embed-text
   ```
   The Whisper model is already bundled; no new download is needed.
4. Test speaker:
   ```
   .venv\Scripts\python.exe -m tests.test_speaker
   ```
5. Test existing database and Llama:
   ```
   .venv\Scripts\python.exe -m tests.test_chatbot
   ```
6. Start voice assistant:
   ```
   start_assistant.bat
   ```
   Or `.venv\Scripts\python.exe main.py`. Ollama is checked and started
   locally if needed. Say "exit", "quit" or "goodbye" to stop, or press Ctrl+C.
   For keyboard input plus speaker output, run `start_assistant.bat --text`.

## Changes
- Direct import of the existing chatbot; no voice-to-FastAPI HTTP requests.
- Offline speaker greeting, thinking announcement and answer; microphone
  capture occurs only after synchronous speech finishes.
- Fixed missing calibration constants in microphone.py.
- Added precise date/time matching to avoid intercepting admission-date,
  weather or time-complexity questions.
- Original `College Information.docx` files are zero bytes; changed the
  document loader to use the nonempty `College_Information_Detailed.docx`.
  The original ChromaDB files are preserved, not rebuilt. Do not run rag.py
  unless you intentionally want to rebuild the database.
- Existing web server files and backup files are retained.
- Hardware-free unit test:
  `.venv\Scripts\python.exe -m unittest tests.test_direct_integration`
- Source compilation and mocked integration checks do not verify physical
  microphones, speakers, Windows dependencies, or actual Ollama answers.
  The original backend's keyword-based classifier can still misroute
  ambiguous questions; include AITAM/college in college-related questions.
  Local model responses may be wrong: verify important facts.
