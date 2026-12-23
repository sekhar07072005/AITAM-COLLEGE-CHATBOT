AITAM | Autonomous AI Assistance
Offline v13 • Windows • Existing Direct V3 installation

SETUP
Extract the AITAM_Offline folder inside your existing backend folder.
The launcher should be backend\AITAM_Offline\Start_AITAM.cmd.
Double-click it. Press Enter for voice or type T and press Enter for text.
No existing project file needs replacing. The older chat_next.py still launches v7.

The launcher uses backend\voice_assistant\.venv\Scripts\python.exe.
It starts local Ollama if necessary when ollama.exe is on PATH. It never installs
models. If needed, start your existing Ollama app and run the launcher again.
The assistant can still read many local sources when the model is unavailable.

COMMANDS IN THE CHAT
/voice       Start continuous listening. Speak after the listening message.
/text        Switch to typing. In voice mode say "text mode".
/history     Display the five most recent requests, oldest first.
/repeat      Repeat the last full answer. In voice mode say "repeat".
/clear       Clear this session's questions and follow-up context.
/check       Read local file, model, library and index status.
exit         Quit. You can also say "stop" or "exit".

Use "in short" to shorten an answer. Use "in detail" to request more depth
from Llama. Direct record lists keep their available entries in normal mode.
Long voice replies are shortened for speech, with full results printed in CMD.
Say "repeat" to hear the full answer. Single-branch follow-ups can reuse
the last branch topic. Ask for the previous or third previous question to
recall a request. Recall commands do not displace the five remembered requests.
Use /clear between users at a shared kiosk. Closing the program clears session memory.

OPTIONAL CMD RUN MODES
From the backend folder run one of these commands.
AITAM_Offline\Start_AITAM.cmd --text
AITAM_Offline\Start_AITAM.cmd --voice
AITAM_Offline\Start_AITAM.cmd --check

FILES AND LIMITATIONS
The assistant reads the project's documents folder beside backend. Restart after
replacing data. Lookup caches also refresh on file timestamp or size changes.
The lookup_sources subfolder contains six copies from the saved AITAM records.
When a recognized Word layout is unavailable the assistant may use these snapshots.
Check source labels. Keep backup copies current, especially fee and admission rules.
Spreadsheets, the original database and trained models remain in your installation.
For general document search the existing database\chroma_db index must match
your current Word files. Installing this package alone requires no reindex.
If you later change indexed content, use your established indexing workflow.

The offline services are Ollama on 127.0.0.1:11434 with llama3.2:3b and
nomic-embed-text, plus the local Chroma collection aitam_college_information.
Direct rules run before model-based intent matching. Embeddings rank topic
descriptions using cosine similarity for unresolved college queries. Ambiguous
matches are skipped. These thresholds are heuristics, not calibrated probabilities.
Supported requests can use more than one source. Up to four separate clauses
can be routed per turn. Unusual phrasing, complex combinations, speech noise
and incomplete data can still lead to errors. Verify important answers.
Counts are based on distinct normalized names, not verified employee IDs.

Voice uses the existing local Whisper model, SpeechRecognition, PyAudio, NumPy,
faster-whisper and pyttsx3. Keep quiet during calibration and use a close microphone.
The microphone stops listening while the program speaks. It cannot identify or
isolate a specific speaker. No audio files or conversation logs are created by
this package. CMD scrollback and separate local services have their own behavior.
The assistant makes no web searches. It contacts only local Ollama for AI requests.
If the microphone or TTS fails, the launcher switches to text.

PACKAGE CONTENTS
start.py runs the console, checks and controls. assistant.py routes requests
and keeps the session. records.py handles Word and spreadsheet analysis.
hybrid_excel_search.py and simple_calendar.py read the existing workbooks.
local_ai.py handles embeddings, local Chroma and generative answers.
voice_io.py captures microphone samples in memory and speaks answers.
layout.py resolves project locations. Start_AITAM.cmd uses your existing environment.
