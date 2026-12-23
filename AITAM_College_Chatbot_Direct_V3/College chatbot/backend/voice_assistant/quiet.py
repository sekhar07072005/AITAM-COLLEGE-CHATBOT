r"""AITAM Direct V3 offline voice session with room noise suppression. No installer or changes to project files.
Run with the project's Python from the voice_assistant directory or put this
file next to main.py. Use --test for before/after playback, --strict for louder nearby speech,
or --check to check the local Word document. No microphone audio is written to disk.
"""
import argparse
from collections import defaultdict
from functools import lru_cache
import os
from pathlib import Path
import re
import sys
import time

def project():
    for p in (Path(__file__).resolve().parent, Path.cwd()):
        if all((p / f).is_file() for f in ('main.py','config.py','src/microphone.py',
                                            'src/quick_replies.py','src/speech_recognition.py')):
            return p
    raise FileNotFoundError("Run from the voice_assistant folder containing main.py.")

def plain(text):
    q = " ".join(re.findall("[a-z0-9]+", text.lower().replace("’","'").replace("who's","who is").replace("what's","what is")))
    q = re.sub(r"^(?:(?:hello|hey|hi|please) )+", "", q).removesuffix(" please")
    q = re.sub(r"\b(?:a i t a m|a i tam)\b", "aitam", q)
    return re.sub(r"\b(?:h o d|h v o d|h v d|c s d|c s c|e c e|c s e|c s m|e e e)\b",
                  lambda m: m[0].replace(" ",""), q)

def suggest(question):
    """Ask before interpreting the calendar homophones from the voice tests."""
    try:
        import aitam_calendar as cal
    except ModuleNotFoundError:
        return None
    q = cal.normalize(question)
    prefix = r"(?:(?:when is|when he is|venice|what is the date of) )?(?:the )?"
    end = r"(?: festival)?(?: in| for)? (20[0-9]{2}|next year|this year)"
    match = re.fullmatch(prefix + r"(?:zogadhi|vagadhi|ogadhi|ogaadi|vugadi|zogadi|vagadi)" + end, q)
    if match:
        return "Ugadi", match[1]
    match = re.fullmatch(r"(?:" + prefix + r"(?:devalid|dewali|wally|walid|valley)|(?:1|10|when) is the valid)" + end, q)
    if match:
        return "Diwali", match[1]

SMALL = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
NUMBERS = {word:i for i,word in enumerate(SMALL)}
for i,tens in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(),2):
    NUMBERS[tens] = 10*i
    for j in range(1,10):
        NUMBERS[tens+' '+SMALL[j]] = 10*i+j
def number(text):
    return int(text) if re.fullmatch(r"[0-9]{1,3}",text) else NUMBERS.get(text)

def bus_role(q):
    """Only recognize an explicit job or route contact with a bus number."""
    q = re.sub(r" (?:at|in|of) (?:the )?(?:aitam|itam|item)(?: college)?$", "", q)
    m = re.fullmatch(r"(?:(?:who|what) is (?:the |that )?)?(driver|staff in charge|in charge|incharge|phone number|contact number|route contact|phone|contact) (?:of|for|on) (?:the )?(?:aitam )?(?:bus (?:number |no )?(.+)|(.+) (?:number )?bus)",q)
    if not m:
        return None
    n = number(m[2] or m[3])
    if not n:
        return None
    field = 'driver' if m[1]=='driver' else ('staff' if 'charge' in m[1] else 'contact')
    return n,field

SITE = r"(?:aitam|itam|item)(?: college)?"
PLACE = r"(?:srikakulam|srika kulam|strecacolam|srakha colum|syrika kulam)"
HOD = r"(?:(?:who is|is|name|tell me) )?(?:the )?(?:hod|hvd|hvod|head of (?:the )?department) (?:of |for |in )?(?:the )?(.+?)(?: department| branch)?(?: (?:in|at|of) aitam(?: college)?)?"
LIBRARY = "What services does the AITAM central library provide?"
ROUTE = "How many AITAM buses are listed for Srikakulam?"
CONTACT = "How can I contact the AITAM principal?"
FEE = "What is the fee structure of AITAM college?"

def interpret(text):
    """Return (proposed question, confirmation). None asks for a fresh question."""
    q = plain(text)
    if q in {"what is the purpose of","what is the purpose","which of course have high demand in this",
             "what is hard efficient lens","and we re off","what is the","who is the"}:
        return None, "Please repeat the full question."
    m = re.fullmatch(HOD,q)
    if m:
        dept = m[1]
        if dept == "ecu":
            return "Who is the HOD of ECE?", "Did you mean the HOD of E C E?"
        if dept in {"csd","csc","cse","csm","eee","ece","it","mechanical engineering","civil engineering",
                    "data science","cyber security","mechanical","civil","mba","mca","bba","bca"}:
            return f"Who is the HOD of {dept.upper() if len(dept)<=3 else dept}?", None
    if re.fullmatch(r"what is (?:the )?purpose of (?:the )?(?:item|itam) (?:like layering|library)",q):
        return LIBRARY, "Did you mean the purpose of the AITAM library?"
    if re.fullmatch(r"what is (?:the )?fish structure (?:of|at|in) "+SITE,q):
        return FEE, "Did you mean the AITAM fee structure?"
    if re.fullmatch(r"how (?:to|can i|do i) (?:contact|conduct) (?:the )?(?:"+SITE+r" )?(?:principle|principal)",q):
        if 'conduct' in q or 'principle' in q:
            return CONTACT, "Did you mean how to contact the AITAM principal?"
        return CONTACT, None
    if re.fullmatch(r"how many (?:aitam )?(?:buses|bosses) (?:are )?(?:there )?"
                    r"(?:(?:allocated|relocated|assigned|listed) )?(?:from|for|to|in) "
                    + PLACE + r"(?: (?:in|at|of) aitam(?: college)?)?", q):
        if 'bosses' in q or 'relocated' in q or " srikakulam" not in q or 'aitam' not in q:
            return ROUTE, "Did you mean how many AITAM buses are listed for Srikakulam?"
        return ROUTE,None
    m = re.fullmatch(r"who is (?:that|the) driver of ([0-9]{1,3}) ?ghz",q)
    if m:
        return f"Who is the driver of AITAM bus {m[1]}?",f"Did you mean the driver of AITAM bus {m[1]}?"
    m = re.fullmatch(r"what is the phone number for ([0-9]{1,3}) was number",q)
    if m:
        return f"What is the route contact for AITAM bus {m[1]}?",f"Did you mean the route contact for AITAM bus {m[1]}?"
    m = re.fullmatch(r"who is (?:the )?enchords of (.+?) bus (?:in|at) "+SITE,q)
    if m and number(m[1]):
        n=number(m[1])
        return f"Who is the staff in charge of AITAM bus {n}?",f"Did you mean the staff member in charge of bus {n}?"
    if re.fullmatch(r"how many btec branches (?:are there )?(?:at|in) "+SITE,q):
        return "How many B.Tech branches are there at AITAM?", "Did you mean B Tech branches at AITAM?"
    if re.fullmatch(r"what is the national (?:animal|fruit|bird|flower) of our country",q):
        return q.removesuffix("our country")+"India?", "Do you mean India?"
    if re.fullmatch(r"(?:when|what|venice|1|one|10|devalid|vagadhi|zogadhi|ogadhi|ogaadi|vugadi|zogadi|vagadi|dewali|wally|walid|valley) .+",q) and re.search(r"\b(?:20[0-9]{2}|year|twenty|thousand)\b", q):
        guess = suggest(text)
        if guess:
            name,year=guess
            return f"When is {name} {year}?", f"Did you mean {name} {year}?"
    return text,None

def choose_question(ask,say):
    text=ask()
    while True:
        target, prompt = interpret(text)
        if not prompt:
            return target
        if not target:
            say(prompt)
            text=ask()
            continue
        say(prompt+" Say yes please, or ask again.")
        expires=time.monotonic()+35
        answer=ask()
        short=plain(answer)
        if short in {'yes','yes please','yeah','correct','yes correct','that is correct'}:
            if time.monotonic() <= expires:
                return target
            say("Please repeat the full question.")
            answer=ask()
        elif short in {'no','cancel','wrong','no thanks','no thank you','no please'}:
            say("Please ask your question again.")
            answer=ask()
        text=answer

@lru_cache(maxsize=1)
def read_profile(path, mtime, size):
    from docx import Document
    paragraphs = [" ".join(p.text.split()) for p in Document(path).paragraphs]
    data=defaultdict(list)
    for line in paragraphs:
        m=re.match(r"^AITAM bus (\d+) [—–-] (.+?)\. Registration (\w+)\. (.*)",line,re.I)
        if m:
            n,place,reg,info=m.groups()
            driver=re.search(r"\bDriver (.+?)\.(?: Staff | Listed | Route |$)",info)
            staff=re.search(r"\bStaff in-charge (.+?)\. Route contact",info)
            phone=re.search(r"\bRoute contact ([0-9]{10})\b",info)
            data["buses"].append(dict(n=int(n),place=place,reg=reg,staff_only='staff vehicle' in info.lower(),
                driver=driver[1] if driver else "",staff=staff[1] if staff else "",contact=phone[1] if phone else ""))
        elif line.startswith('AITAM bus '):
            data["unparsed"].append(line)
        elif line.startswith("Which B.Tech programmes are listed for AITAM?"):
            items=re.sub(r'^The college profile lists ', '',line.partition('?')[2].strip()).rstrip('.')
            parts=re.split(r", (?:and )?",items)
            if len(parts)>1 and len(set(parts))==len(parts):
                data['programmes']=parts
        elif line.startswith("AITAM Principal."):
            email=re.search(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]+\b",line)
            if email:
                data["email"].append(email[0])
        elif line.startswith("When is the AITAM library open?"):
            data["library_hours"].append(line.partition('?')[2].strip())
        elif line.startswith("Which services does the central library provide?"):
            data["library"].append(line.partition('?')[2].strip())
        elif line.startswith("Where can I check college fees?"):
            data["fees"].append(line.partition('?')[2].strip().split(". ")[0].rstrip(".")+".")
            email=re.search(r"\b[\w.+-]+@[\w.-]+\.[a-zA-Z]+\b",line)
            if email:
                data["fees"][-1]+=f" Ask the accounts office at {email[0]} for the approved circular."
    return data

def profile():
    from src.quick_replies import COLLEGE_FILE
    try:
        s=COLLEGE_FILE.stat()
        return read_profile(COLLEGE_FILE,s.st_mtime_ns,s.st_size)
    except Exception as exc:
        print(f"College directory unavailable ({type(exc).__name__}). Close Word and check {COLLEGE_FILE.name}.", file=sys.stderr)
        return defaultdict(list)

def doc_reply(text):
    """Return a sourced reply for narrow questions only. All others retain normal routing."""
    q=plain(text)
    if q==plain(ROUTE) or re.fullmatch(r"(?:how|so) many (?:aitam )?buses (?:are there )?(?:in|at|of|does) (?:our college|"+SITE+r")(?: have)?",q) or q in {'how many aitam buses are there','how many buses does aitam have'}:
        data=profile()
        if not data['buses'] or data['unparsed']:
            return "I could not verify the count in the AITAM bus roster."
        rows=data['buses']
        if q==plain(ROUTE):
            rows=[r for r in rows if re.match(r"^Srikakulam\b",r['place'],re.I)]
            if not rows:
                return "I could not verify the Srikakulam routes in the roster."
            count=len({r['n'] for r in rows})
            staff=len({r['n'] for r in rows if r['staff_only']})
            note=f" This includes {staff} marked for staff." if staff else ""
            return f"The AITAM roster lists {count} bus numbers for Srikakulam."+note
        return f"The AITAM roster lists {len({r['n'] for r in rows})} distinct bus numbers and {len({r['reg'] for r in rows})} distinct registrations. The current fleet size is unconfirmed."
    bus=bus_role(q)
    if bus:
        n,field=bus
        matches=[r for r in profile()['buses'] if r['n']==n]
        if not matches:
            return f"I could not verify bus {n} in the AITAM roster."
        values={r[field] for r in matches}
        if len(values)>1:
            return f"Bus {n} has different assignments. Please check the route with the transport office."
        value=values.pop()
        if not value:
            return f"The roster has no listed {field} for bus {n}."
        if field=='contact':
            return f"The listed route contact for AITAM bus {n} is {value}."
        role='driver' if field=='driver' else 'staff member in charge'
        return f"The {role} for bus {n} is {value}."
    if re.fullmatch(r"how many (?:academic )?blocks (?:are there )?(?:at|in|of) "+SITE,q):
        return "I cannot verify the number of academic blocks from the college profile."
    if re.fullmatch(r"how many (?:b tech |btech |engineering )?branches (?:are there )?(?:in|at|of) "+SITE,q):
        items=profile()['programmes']
        return f"The AITAM profile lists {len(items)} B.Tech programmes." if items else "I could not verify the B.Tech programme count."
    if re.fullmatch(r"(?:what|which) are (?:the )?(?:engineering |b tech |btech )?branches (?:in|at|of) (?:engineering )?"+SITE,q):
        items=profile()['programmes']
        if items:
            return "The listed B.Tech programmes are " + ", ".join(items)+"."
        return "I could not verify the list of B.Tech programmes."
    if q==plain(CONTACT):
        emails=set(profile()['email'])
        if len(emails)==1:
            return f"The principal's office email is {emails.pop()}."
        return "I could not verify the principal's office email."
    if re.fullmatch(r"what are (?:the )?timings of (?:the )?(?:aitam )?(?:central )?library",q):
        hours=profile()['library_hours']
        if len(hours)==1:
            return hours[0]
    if q==plain(LIBRARY) or re.fullmatch(r"what is (?:the )?purpose of (?:the )?aitam (?:central )?library",q):
        entries=profile()['library']
        if len(entries)==1:
            return entries[0]
    if re.fullmatch(r"what is (?:the )?fees? structure (?:of|at|in) "+SITE,q):
        fees=profile()['fees']
        if len(fees)==1:
            return fees[0]
        return "Please check the approved fee circular for your course and academic year."
    return None


# The microphone stays open only during calibration, testing, or listening.
# Raw and filtered samples remain in memory. No WAV files are written.
import numpy as np
from collections import deque

def pcm16k(raw, rate):
    import speech_recognition as sr
    b = sr.AudioData(raw, rate, 2).get_raw_data(convert_rate=16000, convert_width=2)
    return np.frombuffer(b, dtype="<i2").astype(np.float32) / 32768.0


class RoomFilter:
    """Reduce stationary room noise with a smoothed spectral gain and overlap-add."""
    size, hop = 512, 256

    def __init__(self, room):
        self.window = np.sqrt(np.hanning(self.size + 1)[:-1]).astype(np.float32)
        spectrum = self.analysis(room)
        # Ignore edge padding and reject short sounds during calibration.
        power = np.abs(spectrum[1:-1]) ** 2
        base = np.median(power, axis=0)
        self.noise = np.maximum(base, np.minimum(power.mean(axis=0), 1.6 * base))
        freq = np.fft.rfftfreq(self.size, 1 / 16000)
        self.lowcut = np.clip((freq - 32) / 70, 0.02, 1)
        self.room_rms = float(np.median(np.sqrt(np.mean(
            np.asarray(room[:len(room)//320*320]).reshape(-1, 320)**2, axis=1))))

    def analysis(self, x):
        block = np.pad(x, (self.hop, self.hop + (-len(x)) % self.hop))
        frames = np.lib.stride_tricks.sliding_window_view(block, self.size)[::self.hop]
        return np.fft.rfft(frames * self.window, axis=1)

    def clean(self, x):
        if len(x) == 0:
            return np.empty(0, dtype=np.float32)
        # Leave an already quiet input alone.
        if self.room_rms < 0.00018:
            return np.ascontiguousarray(x, dtype=np.float32)
        z = self.analysis(x)
        p = np.abs(z) ** 2
        # Smooth the power estimate to avoid isolated ringing frequencies.
        edge = np.pad(p, ((1,1),(0,0)), mode="edge")
        smoothed = (edge[:-2] + 2 * p + edge[2:]) / 4
        n = self.noise[None, :]
        gain = np.clip(1.0 - 1.22 * n / (smoothed + 1e-12), 0.14, 1.0)
        edge = np.pad(gain, ((0,0),(1,1)), mode="edge")
        gain = (edge[:, :-2] + 4 * gain + edge[:, 2:]) / 6
        # Preserve the original phase. The squared windows sum to one.
        frames = np.fft.irfft(z * gain * self.lowcut, n=self.size, axis=1) * self.window
        y = np.zeros((len(frames) + 1) * self.hop, dtype=np.float32)
        y[:-self.hop] += frames[:, :self.hop].reshape(-1)
        y[self.hop:] += frames[:, self.hop:].reshape(-1)
        return np.clip(y[self.hop:self.hop+len(x)], -1, 1)


class QuietMicrophone:
    """Look for sustained close speech in the voice band before passing audio to Whisper."""
    def __init__(self, config, strict=False):
        import speech_recognition as sr
        self.cfg = config
        if config.SAMPLE_RATE != 16000:
            raise ValueError("The AITAM recognizer requires 16 kHz input.")
        self.mic = sr.Microphone(device_index=config.MICROPHONE_INDEX, chunk_size=config.CHUNK_SIZE)
        self.strict = strict
        self.rate = self.mic.SAMPLE_RATE
        self.block = round(self.rate * 0.02)
        self.window = np.hanning(self.block).astype(np.float32)
        freqs = np.fft.rfftfreq(self.block, 1 / self.rate)
        self.band = (freqs >= 150) & (freqs <= 4400)
        self.scale = 2.0 / (self.block * float(np.sum(self.window**2)))
        self.filter = None
        self.room_rms = 0.0

    def read(self, src):
        if src.stream is None:
            raise RuntimeError("Cannot open the selected microphone. Check the Windows input device.")
        data = src.stream.read(self.block)
        if len(data) != self.block * 2:
            raise RuntimeError("No complete block arrived from the microphone.")
        return data

    def level(self, raw):
        block = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
        spectrum = np.fft.rfft((block - block.mean()) * self.window)
        return float(np.sqrt(self.scale * np.sum(np.abs(spectrum[self.band])**2)))

    def calibrate(self):
        with self.mic as src:
            # Allow the Windows input stream to settle for about 0.2 seconds.
            for _ in range(10):
                self.read(src)
            count = max(75, round(self.cfg.CALIBRATION_DURATION * 50))
            samples = [self.read(src) for _ in range(count)]
        levels = np.array([self.level(s) for s in samples])
        typical = float(np.median(levels))
        # Robust to a few taps or a cough while learning the room.
        upper = float(np.quantile(levels, .75))
        floor = max(typical, min(upper, 1.4 * typical))
        self.start_level = max(0.013 if self.strict else 0.006,
                               floor * (3.1 if self.strict else 2.05))
        self.keep_level = max(self.start_level * .52, floor * 1.45)
        room = pcm16k(b"".join(samples), self.rate)
        self.filter = RoomFilter(room)
        self.room_rms = self.filter.room_rms

    def record_samples(self):
        if self.filter is None:
            self.calibrate()
        lead = deque(maxlen=40)  # up to 800 ms of context before the trigger
        hot = deque(maxlen=10)
        follow = deque(maxlen=4)
        frames = None
        last_active = 0
        pause = max(20, int(round(self.cfg.PAUSE_THRESHOLD * 50)))
        max_idle = int((self.cfg.LISTEN_TIMEOUT or 15) * 50)
        max_speech = int((self.cfg.PHRASE_TIME_LIMIT or 30) * 50)
        with self.mic as src:
            for i in range(max_idle + max_speech):
                data = self.read(src)
                level = self.level(data)
                if frames is None:
                    lead.append(data)
                    hot.append(level >= self.start_level)
                    if sum(hot) >= (6 if self.strict else 4):
                        frames = list(lead)
                        last_active = len(frames)
                        onset = i
                    elif i + 1 >= max_idle:
                        return None
                    continue
                frames.append(data)
                follow.append(level >= self.keep_level)
                if sum(follow) >= 2:
                    last_active = len(frames)
                if len(frames) - last_active >= pause or i - onset >= max_speech:
                    break
        if frames is None:
            return None
        # Retain soft endings. Existing Silero speech detection runs on this result.
        clean = self.filter.clean(pcm16k(b"".join(frames[:last_active + 26]), self.rate))
        return clean


def test_microphone(config, strict):
    """Play the same six seconds before and after filtering, entirely in memory."""
    import winsound
    import speech_recognition as sr
    from src.speech_recognition import OfflineSpeechRecognition
    mic = QuietMicrophone(config, strict)
    model = OfflineSpeechRecognition()
    print("Stay quiet for two seconds. Leave the fan running as usual.", flush=True)
    mic.calibrate()
    with mic.mic as src:
        idx = src.device_index
        device = (src.audio.get_default_input_device_info() if idx is None
                  else src.audio.get_device_info_by_index(idx))
        print("Microphone:", device["name"], flush=True)
        print("Speak one question now. Leave a little silence at the end.", flush=True)
        blocks = [mic.read(src) for _ in range(300)]
    raw = pcm16k(b"".join(blocks), mic.rate)
    clean = mic.filter.clean(raw)
    for label, samples in (("Original", raw), ("Noise reduced", clean)):
        print(label, flush=True)
        pcm = np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()
        wav = sr.AudioData(pcm, 16000, 2).get_wav_data()
        try:
            winsound.PlaySound(wav, winsound.SND_MEMORY)
        except RuntimeError:
            print("Playback unavailable. Check the Windows output device.")
            break
    levels = np.asarray([mic.level(b) for b in blocks])
    hits = np.convolve((levels >= mic.start_level).astype(int), np.ones(10), "valid")
    if hits.max() < (6 if strict else 4):
        print("Below the listening threshold. Try moving closer or using normal mode.")
    if np.mean(np.abs(raw) >= .999) > .001:
        print("Possible clipping. Try lowering the input volume.")
    result = model.transcribe(clean)
    text = result.get("text", "")
    if text:
        print("Recognized:", text)
        correction, prompt = interpret(text)
        if prompt:
            print("Voice check:", prompt)
        elif correction != text:
            print("Understood:",correction)
    else:
        print("Recognition declined:", result.get("reason") or "No clear speech detected.")
    return 0


def check_directory():
    from src.quick_replies import get_quick_reply, COLLEGE_FILE
    print("Using", COLLEGE_FILE)
    if not COLLEGE_FILE.is_file():
        raise FileNotFoundError("College_Information_Detailed.docx was not found.")
    data=profile()
    for question in ("Who is the HVD of CSD Department?", "How many buses are there at AITAM?",
                     ROUTE, "How many B.Tech branches are there at AITAM?"):
        cleaned,_=interpret(question)
        print(question, get_quick_reply(cleaned) or doc_reply(cleaned) or "No verified answer.")
    print("No microphone or online service was used.")
    return 0 if data["buses"] and not data["unparsed"] else 1

def start():
    parser=argparse.ArgumentParser(description="Offline AITAM voice session")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--test",action="store_true",help="Play six seconds from the mic and transcribe the same samples.")
    group.add_argument("--check",action="store_true",help="Check the local college directory.")
    parser.add_argument("--strict", action="store_true", help="Require louder, more sustained speech to start listening.")
    args=parser.parse_args()
    root=project()
    os.chdir(root)
    sys.path.insert(0,str(root))
    os.environ["HF_HUB_OFFLINE"]="1"
    import config
    config.PAUSE_THRESHOLD=1.3
    config.BEAM_SIZE=3
    config.SPEECH_PAD_MS=max(550,config.SPEECH_PAD_MS)
    if args.check:
        return check_directory()
    if args.test:
        return test_microphone(config, args.strict)
    import main
    from src import microphone as mic_module
    old_capture = mic_module.MicrophoneCapture
    old_args = sys.argv
    normal=main.listen_for_question
    previous=main.QuickReplySession

    class CampusReplies(previous):
        def answer(self,question):
            answer=super().answer(question)
            if answer is not None:
                return answer
            if re.fullmatch(HOD,plain(question)) and re.fullmatch(
                    r"who is the hod of (?:csd|csc|cse|csm|it|ece|eee|civil|mechanical|data science|cyber security|mba|bba|mca|bca|civil engineering|mechanical engineering)",plain(question)):
                return "I could not verify this HOD in the AITAM directory."
            return doc_reply(question)

    def listen(microphone,recognizer,speaker):
        def say(text):
            print("AITAM:",text,flush=True)
            speaker.speak(text)
        return choose_question(lambda:normal(microphone,recognizer,speaker),say)

    print("Noise reduction enabled." + (" Louder speech required." if args.strict else ""), flush=True)
    mic_module.MicrophoneCapture = lambda: QuietMicrophone(config, args.strict)
    sys.argv = [str(root / "main.py")]
    main.listen_for_question=listen
    main.QuickReplySession=CampusReplies
    try:
        return main.main()
    finally:
        sys.argv = old_args
        mic_module.MicrophoneCapture = old_capture
        main.listen_for_question=normal
        main.QuickReplySession=previous

if __name__=="__main__":
    try:
        raise SystemExit(start())
    except KeyboardInterrupt:
        raise SystemExit(0)
    except Exception as error:
        print("Voice session stopped:",error,file=sys.stderr)
        raise SystemExit(1)
