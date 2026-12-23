"""Run from Start_AITAM.cmd or with the project's Python."""
from layout import BASE, DOCS, VOICE, DB, HERE
import re, sys, shutil, subprocess, time, importlib.util
from assistant import Session, summary, ai, x, rec
from voice_io import Voice, model_dir

def ollama(start=False):
    try:
        return [m["name"] for m in ai.api("tags",timeout=1)["models"]]
    except ai.FAIL:
        if start and sys.platform=="win32" and shutil.which("ollama"):
            try:
                import os
                env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434",OLLAMA_NO_CLOUD="1")
                subprocess.Popen(["ollama","serve"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,env=env)
                for i in range(8):
                    time.sleep(.35)
                    tags=ollama()
                    if tags is not None: return tags
            except OSError: pass
        return None

def check(full=False):
    print("Data folder:",DOCS)
    missing=[b for b in x.BOOKS if not (DOCS/(b+".xlsx")).exists()]
    print("Excel:", "missing "+", ".join(missing) if missing else "all seven files present")
    print("Chroma index:", "present" if (DB/"chroma.sqlite3").is_file() else "missing")
    try: print("Whisper:",model_dir())
    except Exception as exc: print("Voice check:",exc)
    tags=ollama(start=not full)
    if tags is None:
        print("Ollama unavailable. Direct local answers still work.")
    else:
        for model in (ai.MODEL,ai.EMBED):
            print(model,"available" if model in tags or model+":latest" in tags else "not listed")
    if full:
        for b in x.BOOKS:
            try:
                if b=="Calendar":
                    import simple_calendar as cal
                    dates,_=cal.read_calendar(cal.FILE.stat().st_mtime_ns)
                    print("Calendar dates:",sum(isinstance(key,cal.date) for key in dates))
                else: print(b,"rows:",len(x.records(b)))
            except Exception as exc: print(b,exc)
        for f in sorted((HERE/"lookup_sources").glob("*.docx")):
            try: print(f.name,"backup paragraphs:",len(rec.paragraphs(f.name,f.parent)))
            except Exception as exc: print(f.name,exc)
        if tags:
            for label,fn in [("Semantic vectors",lambda: len(ai.anchors())),("Indexed records",lambda:ai.collection().count())]:
                try: print(label,fn())
                except Exception as exc: print(label,"unavailable",type(exc).__name__)
        for name in ("numpy","pyttsx3","pyaudio","speech_recognition","faster_whisper","chromadb"):
            print(name,"installed" if importlib.util.find_spec(name) else "missing")

def run():
    print("AITAM | Autonomous AI Assistance | Offline v13",flush=True)
    if "--check" in sys.argv:
        check(True)
        return
    check()
    print("Commands: /voice  /text  /check  /history  /clear  /repeat  exit")
    session=Session()
    voice=None
    mode="voice" if "--voice" in sys.argv else "text" if "--text" in sys.argv else input("Press Enter for voice or type T for text: ").strip().lower()
    talking=mode in ("","v","voice","1")
    try:
        while True:
            try:
                if talking:
                    try:
                        if voice is None: voice=Voice()
                        question=voice.listen()
                    except Exception as exc:
                        print("Voice unavailable:",exc,"\nUsing text mode. Enter /voice to retry.")
                        talking=False
                        continue
                    if question: print("You:",question)
                else:
                    question=input("\nYou: ").strip()
                if not question: continue
                cmd=question.lower().strip().rstrip(".!?")
                if cmd in ("exit","stop","quit","stop listening","goodbye","/exit"): break
                if cmd in ("/voice","voice mode","switch to voice"):
                    talking=True
                    continue
                if cmd in ("/text","text mode","switch to text"):
                    talking=False
                    continue
                if cmd=="/check":
                    check(True)
                    continue
                if cmd in ("/clear","/history","/repeat"):
                    question={"/clear":"clear memory","/history":"history","/repeat":"repeat"}[cmd]
                if re.search(r"(?i)python(?:\.exe)?\s+.*\.py|start_aitam\.cmd",question):
                    print("The assistant is already running.")
                    continue
                answer=session.answer(question)
                print("\nAITAM:",answer,flush=True)
                if talking:
                    try:
                        voice.say(answer if cmd in ("repeat","repeat answer","read more","/repeat","continue reading") else summary(answer))
                    except Exception as exc:
                        print("Speaker unavailable:",exc)
                        talking=False
            except (EOFError,KeyboardInterrupt): break
            except Exception as exc: print("Could not finish this request:",exc)
    finally:
        if voice: voice.close()
        session.clear()
        print("\nAITAM: Goodbye!")
if __name__=="__main__":
    try: run()
    except (EOFError,KeyboardInterrupt): pass
