"""Normalize recognized commands. The existing chat.py routes knowledge queries."""
import re
from config import EXIT_COMMANDS

def clean_question(text):
    text = " ".join(str(text or "").split())

    text = re.sub(
        r"\b(item|aitam|aitham|aitem|itham|itam|aytam|ai tam|i tam|eye tam|a i t a m)\b",
        "AITAM",
        text,
        flags=re.IGNORECASE
    )

    return text

def is_exit_command(text):
    normalized = re.sub(r"[^a-z0-9 ]", "", clean_question(text).lower())
    return normalized in EXIT_COMMANDS
