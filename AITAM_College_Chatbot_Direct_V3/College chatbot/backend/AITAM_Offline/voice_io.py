"""Half-duplex microphone and Windows speech. All audio is processed in RAM."""
import sys, re, time, os
from pathlib import Path
from layout import VOICE

def model_dir():
    if str(VOICE) not in sys.path:
        sys.path.insert(0,str(VOICE))
    try:
        import config
        root=Path(config.WHISPER_MODEL_PATH)
        for p in (root,VOICE/root):
            if (p/"model.bin").is_file() and (p/"tokenizer.json").is_file():
                return p
    except (ImportError,AttributeError,OSError):
        pass
    options=[f.parent for f in VOICE.rglob("model.bin")
             if ".venv" not in f.parts and (f.parent/"tokenizer.json").exists()
             and "whisper" in str(f).lower()]
    if options:
        return sorted(options,key=lambda p:("base" not in str(p).lower(),len(str(p))))[0]
    raise FileNotFoundError("Whisper model missing. Check WHISPER_MODEL_PATH in voice_assistant/config.py.")

def clean_spoken(s):
    s=re.sub(r"\b(?:a[ .-]*i[ .-]*t[ .-]*a[ .-]*m|aitem|itam)\b","AITAM",s,flags=re.I)
    s=re.sub(r"\bitem\b(?= (?:college|campus|hostel|library))","AITAM",s,flags=re.I)
    s=re.sub(r"\b(hod|director|chairman|principal) of item\b",r"\1 of AITAM",s,flags=re.I)
    s=re.sub(r"\b(?:ogadhi|vagadhi|ogadi|ugadhi)\b","Ugadi",s,flags=re.I)
    return s.strip()

class Voice:
    def __init__(self):
        import speech_recognition as sr
        import pyttsx3
        from faster_whisper import WhisperModel
        self.sr=sr
        self.mic=sr.Microphone()
        self.rec=sr.Recognizer()
        self.rec.pause_threshold=1.05
        self.rec.non_speaking_duration=0.45
        print("Loading local Whisper...",flush=True)
        self.model=WhisperModel(str(model_dir()),device="cpu",compute_type="int8",local_files_only=True)
        self.calibrate()
        self.speaker=pyttsx3.init()
        self.speaker.setProperty("rate",175)
    def calibrate(self):
        print("Calibrating. Stay quiet for a moment.",flush=True)
        with self.mic as src:
            self.rec.adjust_for_ambient_noise(src,duration=1)
        self.rec.energy_threshold=max(self.rec.energy_threshold,350)
        self.rec.dynamic_energy_threshold=False
    def listen(self):
        import numpy as np
        print("\nListening... Speak now.",flush=True)
        try:
            with self.mic as src:
                phrase=self.rec.listen(src,timeout=7,phrase_time_limit=22)
        except self.sr.WaitTimeoutError:
            print("No speech detected.")
            return ""
        print("Recognizing speech...",flush=True)
        pcm=phrase.get_raw_data(convert_rate=16000,convert_width=2)
        audio=np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768.0
        segments,_=self.model.transcribe(audio,language="en",beam_size=3,condition_on_previous_text=False,
            vad_filter=True,vad_parameters={"min_silence_duration_ms":550},
            initial_prompt="AITAM, Tekkali, CSE, ECE, EEE, CSM, CSD, HOD, DBMS, AR23, Ugadi.")
        text=clean_spoken(" ".join(p.text.strip() for p in segments if p.no_speech_prob<0.70))
        if not text: print("No clear speech detected.")
        return text
    def say(self,text):
        spoken=re.sub(r"(?m)^Source:.*$|\(Source:[^)]*\)","",text)
        spoken=re.sub(r"\b(CSE|ECE|EEE|CSM|CSD|HOD|DBMS|BSH)\b",lambda m:" ".join(m[1]),spoken)
        self.speaker.say(spoken.replace("₹"," rupees ").replace("|",", "))
        self.speaker.runAndWait()
        time.sleep(.25)
    def close(self):
        self.speaker.stop()
