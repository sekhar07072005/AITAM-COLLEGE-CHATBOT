"""Resolve the project without using the current working directory."""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
candidates = [p for parent in (HERE, *HERE.parents) for p in (parent, parent / "backend")]
BASE = next((p for p in candidates if (p/"voice_assistant").is_dir() and (p.parent/"documents").is_dir()),
            next((p for p in candidates if (p/"chat.py").exists() and (p.parent/"documents").is_dir()), HERE.parent))
DOCS = BASE.parent/"documents"
VOICE = BASE/"voice_assistant"
DB = BASE.parent/"database"/"chroma_db"
for key,value in {"ANONYMIZED_TELEMETRY":"False","HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1",
                  "HF_HUB_DISABLE_TELEMETRY":"1","DO_NOT_TRACK":"1"}.items():
    os.environ[key]=value
