"""AITAM offline conversation. No prompts, audio or session state written to disk."""
from collections import deque
from datetime import datetime
from pathlib import Path
import re, sys
from layout import BASE, DOCS, VOICE, DB, HERE
import records as rec
import hybrid_excel_search as x
import local_ai as ai

def normalize(text):
    q=x.norm(text.replace("%"," percent "))
    for p,sub in (
        (r"a i t a m|aitem|itam","aitam"),(r"item(?= (?:college|campus|library))","aitam"),
        (r"c s e","cse"),(r"e c e","ece"),(r"c s m","csm"),(r"h o d","hod"),
        (r"who (?:leads|heads|runs|is in charge of)","hod of"),
        (r"biggest|greatest","highest"),(r"teaching team|educators|lecturers and professors","faculty"),
        (r"headcount|head count","faculty count"),(r"branch(?:es)?","department"),
        (r"out of (?:every )?(?:100|one hundred)|per cent","percentage"),
        (r"doctorates|doctoral degrees?","phd"),(r"folks teaching|instructors","teachers"),
        (r"financial aid|study grants","scholarships"),(r"dormitories|dorms?|residence halls?","hostels"),
        (r"enrol[l]?ment capacity","intake"),(r"modules|coursework","subjects")):
        q=re.sub(r"\b(?:"+p+r")\b",sub,q)
    if re.search(r"\b(?:percentage|percent|fraction|share)\b",q) and x.degree_filter(q):
        q=re.sub(r"\bhow many\b","",q)
    return " ".join(q.split())

def fast(q):
    if re.fullmatch(r"(?:hi|hello|hey)(?: aitam)?",q): return "Hello! How can I help you?"
    if re.fullmatch(r"(?:what(?: s| is)|whats|tell me) your name|who are you",q): return "Autonomous AI Assistance."
    if re.fullmatch(r"who (?:built|build|developed|created|made) you",q): return "Sriram."
    if q in {"thanks","thank you","thank you very much"}: return "You're welcome!"
    if re.fullmatch(r"what can you do|how can you help(?: me)?",q): return "I can answer questions about AITAM and general topics."
    if re.fullmatch(r"(?:what is the |what |current )?time(?: is it| now)?",q):
        return datetime.now().strftime("%I:%M %p")
    return None

def seats(q):
    if not re.search(r"\b(?:intake|seats?)\b",q) or re.search(r"\b(?:hod|faculty|professors?|quota|lateral|available|vacant|mba|mca|m tech|bus|library|hostel|scholarships?)\b",q):
        return None
    branches=rec._branches(rec._branch_text(q))
    if not branches and not re.search(r"\b(?:highest|lowest|most|fewest|all|largest|maximum|minimum)\b",q):
        return None
    counts={}
    for sheet,row in x.records("Departments"):
        if x.norm(sheet)!="departments": continue
        b=x.value(row,"Code","Department Code").upper()
        n=x.value(row,*x.INTAKE_KEYS).replace(",","")
        if b and n.isdigit() and (not branches or b in branches):
            counts[b]=int(n)
    if not counts or set(branches)-set(counts): return "I couldn't verify all requested B.Tech intakes in Departments.xlsx."
    names=sorted(counts,key=counts.get,reverse=True)
    lines=["B.Tech intake | listed seats"]+[f"{b}: {counts[b]}" for b in names]
    for pattern,fn,label in (("highest|maximum|largest|most",max,"Highest"),("lowest|minimum|fewest|smallest",min,"Lowest")):
        if re.search(r"\b(?:"+pattern+r")\b",q):
            best=fn(counts.values())
            lines.append(label+" — "+", ".join(b for b in names if counts[b]==best)+f" ({best})")
    if len(names)==2:
        a,b=names
        d=counts[a]-counts[b]
        lines.append(f"{a} has {d} more seats than {b}." if d else "Equal intake.")
    if re.search(r"\b(?:total|combined|together)\b",q): lines.append(f"Total: {sum(counts.values())}")
    return "\n".join(lines+["Source: Departments.xlsx"])

def word(file,heading,level=2,nested=False,limit=4):
    for folder in (DOCS,rec.BACKUP):
        try:
            rows=rec.section(rec.paragraphs(file,folder),heading,level,include_subheadings=nested)
        except rec.READ_ERRORS:
            continue
        if rows:
            source=("lookup_sources/" if folder==rec.BACKUP else "")+file
            return "\n".join(t for _,t in rows[:limit])+"\nSource: "+source
    return None

def campus_topics(q):
    parts=[]
    def add(label,value):
        parts.append(label+"\n"+(value or "This part could not be confirmed from the saved records."))
    admission=bool(re.search(r"\badmissions?\b",q))
    hostel=bool(re.search(r"\bhostels?\b",q))
    aid=bool(re.search(r"\bscholarships?\b",q))
    if not (aid or hostel or (admission and re.search(r"\b(?:regular|lateral|requirements|eligibility)\b",q))):
        return None
    if re.search(r"\b(?:attendance|condonation|wardens?|deadline|application date|contact|library|directions|gate timings)\b",q):
        return None
    if admission:
        if re.search(r"\b(?:mba|mca|m tech|management quota|bca|bba|category b)\b",q): return None
        lateral="lateral" in q
        if (not lateral or "regular" in q) and re.search(r"\b(?:regular|eligibility|requirements|qualifications)\b",q):
            add("Regular B.Tech",word("Admissions.docx",r"apply.*b tech"))
        if lateral: add("Lateral entry",word("Admissions.docx",r"^lateral entry"))
        if not lateral and re.search(r"\b(?:procedure|process|documents?|steps|checklist)\b",q):
            add("Admissions",rec.lookup_admissions(re.sub(r"\b(?:fees?|hostels?|scholarships?)\b","",q)))
    if hostel:
        if re.search(r"\b(?:facilities|amenities|rooms?|accommodation)\b",q):
            add("Hostel facilities",word("Hostels.docx",r"room sharing|amenities"))
            if "boys" in q and "girls" in q:
                add("Access",word("Hostels.docx",r"entry.*library"))
        if re.search(r"\b(?:fees?|tariff|charges?|costs?|rates?)\b",q):
            add("Hostel charges",word("Hostels.docx",r"hostel charges",1,True))
    if aid:
        if re.search(r"\b(?:pragati|saksham|swanath|renewal|apply|application|merit concessions)\b",q):
            return None
        add("Scholarship options",word("Fees_Scholarships.docx",r"scholarships.*assistance|assistance.*scholarships"))
    return "\n\n".join(parts) or None

def campus(q):
    return bool(rec._branches(rec._branch_text(q)) or re.search(
        r"\b(?:aitam|college|campus|hostels?|admissions?|library|h[o]ds?|principal|chairman|director|"
        r"departments?|faculty|teachers?|professors?|fees?|attendance|exams?|placement[s]?|"
        r"transport|buses|bus|scholarships?|timetable|syllabus|ar23|ar25|regulations|intake|"
        r"semester|credits?|labs?|laboratories|racks?|classrooms?|academic|counselling)\b",q))

def basic(text):
    q=normalize(text)
    short=fast(q)
    if short: return short
    if re.fullmatch(r"(?:what is |tell me )?(?:the )?(?:department )?(?:head|hod)",q):
        return "Please specify the department code for the HOD."
    if re.search(r"\b(?:today|tomorrow|yesterday|festival|festivals|date|calendar|saturday)\b",q) or re.search(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\b",q):
        result=rec.calendar_reply(text)
        if result: return result[0]
    if re.search(r"\b(?:where|which)\b.*\b(?:birth|home) address\b",q):
        return "I can't provide private addresses."
    if re.search(r"\b(?:hod|hods)\b",q) and not rec._branches(rec._branch_text(q)) and not re.search(r"\b(?:all|directory|list|every|each)\b",q):
        return "Please specify the department code for the HOD."
    if re.search(r"\b(?:books?|shelves|racks?)\b",q) and re.search(r"\b(?:library|call number|rack|shelf|where|locate|find)\b",q):
        a=rec.direct_answer(q, calendar=False)
        if a: return a
    if re.search(r"\blibrary\b",q) and re.search(r"\b(?:timings?|open|opening|hours|closing)\b",q) and 'hostel' not in q:
        return word("Library.docx","opening hours",1,True)
    answer=seats(q) or campus_topics(q)
    if answer: return answer
    # The v7 helper includes calendar matching. Preserve the original punctuation for dates.
    answer=rec.direct_answer(q, calendar=False) or x.search_excel(q)
    if answer: return answer
    if not campus(q):
        result=rec.calendar_reply(text)
        if result: return result[0]
    return None

def semantic(text,q):
    # Classify unfamiliar college phrasing. Never use an embedding to invent a value.
    try: kind=ai.closest(text)
    except ai.FAIL: return None
    branches=rec._branches(rec._branch_text(q))
    if kind=="hod" and len(branches)==1 and re.search(r"\b(?:who|name|leader|head|charge|chief)\b",q):
        return x.hod_lookup(branches[0])
    if kind=="faculty" and branches and re.search(r"\b(?:how many|number|size|strength|count)\b",q):
        return rec.faculty_summary("faculty total "+q) or x.filtered_faculty("faculty count "+q)
    if kind=="seats" and branches and re.search(r"\b(?:capacity|intake|seats|intakes)\b",q):
        return seats("intake "+q)
    if kind=="syllabus" and branches: return rec.lookup_subjects("subjects "+q)
    if kind=="library" and re.search(r"\b(?:clock|opens|closes|hours|timing|schedule)\b",q):
        return word("Library.docx","opening hours",1,True)
    if kind=="attendance" and re.search(r"\b(?:aggregate|shortage|condonation|absences)\b",q):
        return rec.lookup_attendance("attendance "+q)
    if kind=="hostel" and re.search(r"\b(?:amenities|facilities|rooms|living|accommodation)\b",q):
        return campus_topics("hostel "+q)
    if kind=="scholarship" and re.search(r"\b(?:grants|aid|assistance|funding)\b",q): return campus_topics("scholarship "+q)
    if kind=="admission" and re.search(r"\b(?:procedure|steps|certificates|documents|process)\b",q): return rec.lookup_admissions("admission "+q)
    return None

def split_requests(text):
    # Keep known compound intents intact, including titles containing "and".
    base=normalize(text)
    if (re.search(r"\bhod\b",base) and re.search(r"\bwhere (?:is|is the) (?:department|it)\b",base)
            and len(rec._branches(base))==1 and base.count(" and ")==1):
        return [text]
    if re.search(r"\b(?:their|its|the) call (?:number|no)\b",base) and "book" in base and "timing" not in base:
        return [text]
    chunks=re.split(r"\?+\s*(?=[A-Za-z])|;\s*|\s+(?:and|also|plus)\s+(?=(?:who|how many|what|which|where|when|tell me|explain|list)\b)",text,flags=re.I)
    chunks=[s.strip(" ,") for s in chunks if s.strip(" ,")]
    if len(chunks)<=1: return [text]
    if len(chunks)>4: return []
    # Reuse a single department only for references within the same request.
    codes=rec._branches(rec._branch_text(normalize(chunks[0])))
    for i in range(1,len(chunks)):
        q=normalize(chunks[i])
        if len(codes)==1 and not rec._branches(rec._branch_text(q)) and re.search(r"\b(?:it|its|department|faculty|seats?|intake|hod)\b",q):
            chunks[i]=chunks[i].rstrip("?")+" "+codes[0]
    return chunks

ORD={"last":1,"first":1,"second":2,"third":3,"fourth":4,"fifth":5,"one":1,"two":2,"three":3,"four":4,"five":5}
class Session:
    def __init__(self):
        self.history=deque(maxlen=5)
        self.topic=""
        self.previous=""
        self.pending=""
    def clear(self):
        self.__init__()
        ai.vector.cache_clear()
        import simple_calendar
        simple_calendar.pending_month = ""
        simple_calendar.repeat_until = 0
    def one(self,text,style):
        q=normalize(text)
        result=basic(text)
        if result: return result
        if re.search(r"\b(?:weather|live score|latest news|current chief minister|today s news)\b",q):
            return "Live information is unavailable offline."
        college=campus(q)
        if college:
            routed=semantic(text,q)
            if routed: return routed
            if re.search(r"\b(?:percentage|how many|highest|lowest|number of|count|headcount)\b",q) and re.search(r"\b(?:professors?|faculty|teachers?|intake|seats?)\b",q):
                return "I couldn't verify that calculation. Please specify the departments, qualification and measure."
            if len(q.split())<3 and not rec._branches(q):
                return "Please specify the detail you need, such as timings, location or eligibility."
        return ai.generate(text,college,style,list(self.history))
    def answer(self,raw):
        text=rec.clean_input(raw)
        q=x.norm(text)
        if not q: return "Please repeat your question."
        if q in {"clear memory","forget history","clear history"}:
            self.clear()
            return "Session memory cleared."
        if re.search(r"\b(?:previous|last|earlier|recent|history|prior)\b",q) and (re.search(r"\bquestions?\b",q) or "did i ask" in q or q=="history"):
            if not self.history: return "No earlier questions in this session."
            m=re.search(r"\b(\d+)(?:st|nd|rd|th)?\b",q)
            n=int(m[1]) if m else next((ORD[w] for w in q.split() if w in ORD and w!="last"),0)
            if "questions" in q or q=="history":
                return "\n".join(f"{i}. {t}" for i,t in enumerate(list(self.history)[-(n or 5):],1))
            return self.history[-(n or 1)] if (n or 1)<=len(self.history) else "That question is outside my five-question memory."
        if q in {"repeat","repeat answer","repeat the answer","read more","continue reading"}:
            return self.previous or "No previous answer."
        if self.topic and re.fullmatch(r"(?:and |what about |how about )?(?:the |its )?(?:seat intake|intake|faculty count|hod|faculty strength)",q):
            last=rec._branches(rec._branch_text(normalize(self.topic)))
            if len(last)==1:
                text=text.rstrip(" ?")+" "+last[0]
                q=x.norm(text)
        if self.pending and q.upper() in x.DEPARTMENTS:
            text=self.pending.rstrip(" ?")+" "+q.upper()
            q=x.norm(text)
        self.pending=""
        follow=re.fullmatch(r"(?:(?:what|how) about |and |same for |for )?([a-z]{2,5})(?: department)?",q)
        if follow and follow[1].upper() in x.DEPARTMENTS and self.topic:
            old=rec._branches(rec._branch_text(normalize(self.topic)))
            if len(old)==1:
                text=re.sub(r"\b"+old[0]+r"\b",follow[1],rec._branch_text(normalize(self.topic)),flags=re.I)
        style="short" if re.search(r"\b(?:briefly|short answer|in short|summarize)\b",q) else "detailed" if re.search(r"\b(?:detail|detailed|fully|elaborate)\b",q) else "auto"
        if q in {"explain more","give more details","explain in detail","elaborate","summarize"} and self.topic:
            text=self.topic
            if style=="auto": style="detailed"
        text=re.sub(r"\b(?:briefly|in short|in detail|short answer)\b","",text,flags=re.I).strip()
        parts=split_requests(text)
        if not parts: return "Please ask up to four parts at a time."
        answers=[]
        for part in parts:
            try:
                answer=self.one(part,style)
            except rec.READ_ERRORS as err:
                answer="Could not verify this part. Check your local documents ("+type(err).__name__+")."
            if answer not in answers: answers.append(answer)
        result="\n\n".join(answers)
        if "specify the department code" in result: self.pending=text
        self.topic=text
        self.previous=result
        self.history.append(raw.strip())
        return summary(result,60) if style=="short" else result

def summary(value,words=65):
    if len(value.split())<=words: return value
    lines=value.split()
    brief=[]
    for line in lines:
        if not line.strip(): continue
        if len(" ".join(brief).split())>=words: break
        brief.append(line)
    prefix=" ".join(brief).split()
    if len(prefix)>=len(value.split()) and len(prefix)<=words: return value
    return " ".join(prefix[:words])+"… Say repeat for the full answer."
