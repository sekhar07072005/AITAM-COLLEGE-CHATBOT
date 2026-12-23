
"""
CampusMind Offline Voice Assistant
Central Configuration File
"""

from pathlib import Path

# ==========================================
# 1. PROJECT DIRECTORIES
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = BASE_DIR.parent
PROJECT_DIR = BACKEND_DIR.parent

MODELS_DIR = BASE_DIR / "models"
AUDIO_DIR = BASE_DIR / "audio"
INPUT_DIR = AUDIO_DIR / "input"
OUTPUT_DIR = AUDIO_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

# ==========================================
# 2. WHISPER MODEL CONFIGURATION
# ==========================================

WHISPER_MODEL_SIZE = "base"

WHISPER_MODEL_PATH = MODELS_DIR / "whisper_base"

WHISPER_DEVICE = "cpu"
WHISPER_COMPUTE_TYPE = "int8"

LANGUAGE = "en"
BEAM_SIZE = 5

# Initial, adjustable speech validation thresholds.
MIN_AUDIO_DURATION = 0.4
MIN_AUDIO_RMS = 0.0015
MIN_AUDIO_PEAK = 0.01
VAD_THRESHOLD = 0.5
MIN_SPEECH_DURATION_MS = 200
MIN_SILENCE_DURATION_MS = 700
SPEECH_PAD_MS = 400
MIN_AVG_LOGPROB = -1.0
MAX_NO_SPEECH_PROB = 0.6
MAX_COMPRESSION_RATIO = 2.4
REPETITION_PENALTY = 1.1
NO_REPEAT_NGRAM_SIZE = 3

# ==========================================
# 3. MICROPHONE CONFIGURATION
# ==========================================

SAMPLE_RATE = 16000
CHANNELS = 1
CHUNK_SIZE = 1024

MICROPHONE_INDEX = None

ENERGY_THRESHOLD = 300
# Recalibrate at startup, then keep a stable listening threshold.
# Set True to allow the recognizer to adapt during listening.
DYNAMIC_ENERGY_THRESHOLD = False
MIN_ENERGY_THRESHOLD = 600
CALIBRATION_DURATION = 2.0

PAUSE_THRESHOLD = 1.8
LISTEN_TIMEOUT = 15
PHRASE_TIME_LIMIT = 30

# ==========================================
# 4. TEXT-TO-SPEECH CONFIGURATION
# ==========================================

VOICE_RATE = 170
VOICE_VOLUME = 1.0
VOICE_INDEX = 0

# ==========================================
# 5. EXISTING OLLAMA CONFIGURATION
# ==========================================

OLLAMA_MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434"

# ==========================================
# 6. ASSISTANT CONFIGURATION
# ==========================================

ASSISTANT_NAME = "AITAM AI Assistant"
WELCOME_MESSAGE = "Hello, I am AITAM AI Assistance. How can I help you?"
THINKING_MESSAGE = "I am Thinking"
ALLOW_WEB_SEARCH = False
EMBEDDING_MODEL = "nomic-embed-text"

CONTINUOUS_LISTENING = True

EXIT_COMMANDS = [
    "exit",
    "quit",
    "stop assistant",
    "goodbye",
    "shutdown assistant"
]

# ==========================================
# 7. LOGGING CONFIGURATION
# ==========================================

LOG_FILE = LOGS_DIR / "voice_assistant.log"

# ==========================================
# 8. ENSURE DIRECTORIES EXIST
# ==========================================

for directory in [
    MODELS_DIR,
    WHISPER_MODEL_PATH,
    INPUT_DIR,
    OUTPUT_DIR,
    LOGS_DIR
]:
    directory.mkdir(parents=True, exist_ok=True)


# ==========================================
# 9. CONFIGURATION TEST
# ==========================================

if __name__ == "__main__":
    print("=" * 50)
    print("CampusMind Voice Assistant Configuration")
    print("=" * 50)

    print(f"Project Directory : {PROJECT_DIR}")
    print(f"Backend Directory : {BACKEND_DIR}")
    print(f"Voice Directory   : {BASE_DIR}")
    print(f"Whisper Model     : {WHISPER_MODEL_SIZE}")
    print(f"Model Path        : {WHISPER_MODEL_PATH}")
    print(f"Processing Device : {WHISPER_DEVICE}")
    print(f"Compute Type      : {WHISPER_COMPUTE_TYPE}")
    print(f"Language          : {LANGUAGE}")
    print(f"Sample Rate       : {SAMPLE_RATE} Hz")
    print(f"Voice Rate        : {VOICE_RATE}")
    print(f"Ollama Model      : {OLLAMA_MODEL}")
    print(f"Continuous Mode   : {CONTINUOUS_LISTENING}")

    print("=" * 50)
    print("Configuration loaded successfully!")
