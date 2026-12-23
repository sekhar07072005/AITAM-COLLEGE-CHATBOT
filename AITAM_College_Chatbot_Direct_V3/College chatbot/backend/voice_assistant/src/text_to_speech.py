"""Offline Windows SAPI speaker, compatible with AITAM Direct V3."""
import win32com.client
from config import VOICE_RATE, VOICE_VOLUME, VOICE_INDEX


class TextToSpeech:
    def __init__(self):
        # SAPI uses relative rate (-10 to 10), not words per minute.
        self.rate = max(-10, min(10, round((VOICE_RATE - 170) / 20)))
        self.volume = max(0, min(100, round(VOICE_VOLUME * 100)))
        self.voice_index = VOICE_INDEX

    def speak(self, text):
        text = str(text or "").strip()
        if not text:
            return
        # A fresh native speech object per message avoids stale speech queues.
        voice = win32com.client.DispatchEx("SAPI.SpVoice")
        try:
            voices = voice.GetVoices()
            if 0 <= self.voice_index < voices.Count:
                voice.Voice = voices.Item(self.voice_index)
            voice.Rate = self.rate
            voice.Volume = self.volume
            # 16 = plain text (not XML); without async flag, Speak blocks.
            voice.Speak(text, 16)
        finally:
            del voice

    def close(self):
        # No persistent speech engine or asynchronous queue to stop.
        pass
