"""Fixed answers shared by the standalone assistant and web chatbot."""
from functools import lru_cache
from pathlib import Path
import re
from zipfile import BadZipFile

from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError


QUICK_REPLIES = {
    "what is your name": "Autonomous AI Assistance",
    "whats your name": "Autonomous AI Assistance",
    "who build you": "Sriram",
    "who built you": "Sriram",
    "who developed you": "Sriram",
    "who created you": "Sriram",
    "hello": "Hello! How can I help you?",
    "hi": "Hello! How can I help you?",
    "what can you do": "I can answer questions about AITAM and general topics.",
    "how can you help me": "I can answer questions about AITAM and general topics.",
    "thank you": "You're welcome!",
    "thanks": "You're welcome!",
}

# Read names from the same Word file used by backend/document_loader.py.
COLLEGE_FILE = Path(__file__).resolve().parents[3] / "documents" / "College_Information_Detailed.docx"
HOD_QUESTION = "Which department?"
BSH_QUESTION = "For Basic Sciences and Humanities, which engineering branch?"
COLLEGE_NAMES = r"(?:aitam(?: college)?|aditya institute of technology and management|our college|this college|the college|your college|college)"
SOCIETY = "sri aditya educational society"
ROLE_ALIASES = {
    "chairman": ("chairperson", "college chairman"),
    "vice chairperson": ("vice chairman", "vice chairwoman", "vice chair"),
    "honorary chairman": ("honorary chairperson", "honorary chairman of the governing body"),
    "dean of academics": ("academic dean", "dean academics", "dean of academic affairs"),
    "dean of student affairs": ("student affairs dean", "dean student affairs"),
    "dean of training and placement": ("placement dean", "dean of placements", "training and placement dean"),
    "placement officer": ("placements officer",),
    "controller of examinations": ("exam controller", "controller of exams", "examination controller", "coe"),
    "chief warden": ("chief hostel warden", "head warden"),
    "grievance convener": ("grievance convenor", "grievance cell convener", "grievance cell convenor"),
    "librarian": ("college librarian", "head librarian"),
}
# Each key is the department label (up to parentheses) in the supplied directory.
DEPARTMENTS = {
    "computer science and engineering": ("cse", "computer science"),
    "artificial intelligence and machine learning": ("csm", "ai ml", "aiml", "ai and ml", "cse aiml"),
    "data science": ("csd", "data science", "cse data science", "csc", "cyber security", "cybersecurity", "cse cyber security"),
    "electronics and communication engineering": ("ece", "electronics and communication"),
    "electrical and electronics engineering": ("eee", "electrical and electronics"),
    "mechanical engineering": ("mechanical", "mech"),
    "civil engineering": ("civil", "ce"),
    "information technology": ("it",),
    "mba and bba": ("mba", "bba", "management studies"),
    "mca and bca": ("mca", "bca", "computer applications"),
}
BASIC_SCIENCES = {"bsh", "bs and h", "bs h", "basic sciences and humanities"}
GROUP_QUESTIONS = {
    "important people", "important persons", "key people", "key persons",
    "college leaders", "leaders", "leadership", "key officials", "important people in the document", "important persons in the document",
    "most important people", "most important persons", "important staff",
    "key people in the document",
}
DIRECT_QUESTIONS = {
    "who handles student grievances": "grievance convener",
    "who handles grievances": "grievance convener",
    "who can i contact about grievances": "grievance convener",
    "who is in charge of the library": "librarian",
    "who runs the library": "librarian",
    "who handles examinations": "controller of examinations",
    "who is in charge of transport": "transport officer",
}
TITLE = r"(?:Dr|Prof|Mr|Mrs|Ms|Sri|Smt)\.?"
DIRECTORY_LINE = re.compile(r"^AITAM (.+?)\.\s+(" + TITLE + r"\s+.+?)(?=\s+\(|,|$)")
NAME_TITLE = re.compile(r"^(?:dr|doctor|prof|professor|sri|smt|mr|mrs|ms) ")


def normalize(text):
    text = text.casefold().replace("’", "'").replace("&", " and ")
    text = re.sub(r"'s(?= name\b)", "", text)
    text = text.replace("who's", "who is").replace("what's", "what is").replace("'", "")
    text = " ".join(re.findall(r"[a-z0-9]+", text))
    # Whisper can spell out H.O.D., C.S.E., or a person's initials.
    return re.sub(r"\b[a-z](?: [a-z])+(?!\w)", lambda m: m[0].replace(" ", ""), text)


def subject_of(question):
    subject = re.sub(r"^(?:(?:hello|hi|hey|please) )+", "", question)
    subject = re.sub(r" please$", "", subject)
    subject = re.sub(r"^(?:(?:can|could) you (?:please )?)?(?:tell me |give me )?", "", subject)
    subject = re.sub(r"^(?:who (?:is|are)|what (?:is|are)) ", "", subject)
    subject = re.sub(r"^(?:name the |list (?:the )?)", "", subject)
    subject = re.sub(r"^(?:the )?name of ", "", subject)
    subject = re.sub(r"^(?:the |our |your |current )+", "", subject)
    subject = re.sub(r" (?:of|at|in|for) (?:the )?" + COLLEGE_NAMES + r"$", "", subject)
    subject = re.sub(r"^" + COLLEGE_NAMES + r"(?:s)? ", "", subject)
    return re.sub(r" name$", "", subject)


def department_key(text):
    text = re.sub(r"^(?:the |department of )+", "", text)
    return re.sub(r" (?:department|branch)$", "", text)


@lru_cache(maxsize=1)
def read_directory(path, modified, size):
    # The file fingerprint invalidates this cache after a Word edit or replacement.
    from docx import Document
    doc = Document(path)
    roles, departments, people, bsh = {}, {}, {}, {}
    for para in doc.paragraphs:
        match = DIRECTORY_LINE.match(para.text.strip())
        if not match:
            continue
        label, name = match.groups()
        # Group membership lines can list several people.
        if label.startswith("grievance committee members"):
            continue
        label_key = normalize(label)
        if label.startswith("HOD, "):
            full = label[5:]
            key = normalize(full.partition("(")[0])
            if key == "basic sciences and humanities":
                _, sep, branches = full.partition(" for ")
                if sep:
                    for branch in re.split(r",\s*(?:and )?| and ", branches):
                        bsh[normalize(branch)] = name
            elif key in DEPARTMENTS:
                for alias in (key, normalize(full), *DEPARTMENTS[key]):
                    departments[alias] = name
        else:
            roles[label_key] = name
        people.setdefault(NAME_TITLE.sub("", normalize(name)), []).append(label)

    for table in doc.tables:
        if len(table.columns) != 3 or table.cell(0, 1).text.strip() != "Governing-body role":
            continue
        for row in table.rows[1:]:
            name, role, designation = (c.text.strip() for c in row.cells)
            key = normalize(role)
            if key in {"chairman", "honorary chairman", "vice chairperson"}:
                roles[key] = name
            elif designation.split(",")[0].strip() in {"Secretary", "Treasurer"}:
                key = normalize(designation.split(",")[0])
                roles[key] = name
            else:
                continue
            people.setdefault(NAME_TITLE.sub("", normalize(name)), []).append(role if role != "Member" else designation)
        break
    for role, aliases in ROLE_ALIASES.items():
        if role in roles:
            for alias in aliases:
                roles[alias] = roles[role]
    return roles, departments, people, bsh


def directory():
    try:
        stat = COLLEGE_FILE.stat()
        return read_directory(COLLEGE_FILE, stat.st_mtime_ns, stat.st_size)
    except (OSError, BadZipFile, KeyError, ValueError, PackageNotFoundError, XMLSyntaxError):
        return {}, {}, {}, {}


def head_subject(subject):
    subject = re.sub(r"\b(?:head of (?:the )?department|department head)\b", "hod", subject)
    # Accept both "head of civil engineering" and "who heads the civil department".
    if subject.startswith("head of ") or subject.startswith("who heads "):
        return department_key(re.sub(r"^(?:head of |who heads )", "", subject))
    if subject in {"hod", "hod of department"}:
        return ""
    if subject.startswith("hod "):
        return department_key(re.sub(r"^hod (?:of |for |in )?", "", subject))
    if subject.endswith(" hod"):
        return department_key(subject[:-4])
    return None


def department_answer(dept, departments, bsh):
    if not dept:
        return HOD_QUESTION
    if dept in BASIC_SCIENCES:
        return BSH_QUESTION
    for prefix in BASIC_SCIENCES:
        if dept.startswith(prefix + " for "):
            return bsh.get(dept[len(prefix + " for "):])
    return departments.get(dept)


def get_quick_reply(question):
    text = normalize(question)
    reply = QUICK_REPLIES.get(text)
    if reply is not None:
        return reply
    text = re.sub(r"^(?:(?:hello|hi|hey) )+", "", text)
    if text in QUICK_REPLIES:
        return QUICK_REPLIES[text]

    subject = subject_of(text)
    roles, departments, people, bsh = directory()
    if not roles and not departments:
        return None
    if subject in GROUP_QUESTIONS:
        titles = ("principal", "director", "chairman", "vice chairperson", "secretary")
        parts = [f"{title.capitalize()}: {roles[title]}" for title in titles if title in roles]
        return ". ".join(parts) + "." if parts else None
    subject = DIRECT_QUESTIONS.get(text.removesuffix(" at aitam"), subject)
    if subject.endswith(" of " + SOCIETY):
        subject = subject.removesuffix(" of " + SOCIETY)
    if subject in roles:
        return roles[subject]
    dept = head_subject(subject)
    if dept is not None:
        return department_answer(dept, departments, bsh)
    person = NAME_TITLE.sub("", subject)
    if person in people:
        return "AITAM " + " and ".join(dict.fromkeys(people[person])) + "."
    return None


class QuickReplySession:
    """One conversation's clarification state, never shared across web requests."""

    def __init__(self):
        self.pending = None

    def answer(self, question):
        pending, self.pending = self.pending, None
        reply = None
        if pending:
            _, departments, _, bsh = directory()
            dept = department_key(normalize(question))
            if pending == BSH_QUESTION:
                reply = bsh.get(dept)
            else:
                reply = department_answer(dept, departments, bsh)
        if reply is None:
            reply = get_quick_reply(question)
        if reply in {HOD_QUESTION, BSH_QUESTION}:
            self.pending = reply
        return reply
def clean_answer(text):
    text = re.sub(
        r"\b(?:a[. -]*i[. -]*th?[. -]*a[. -]*m|aitem|itham|itam|aytam|i tam|eye tam)\b",
        "AITAM", text, flags=re.I
    )

    text = re.sub(
        r"\bitem\b(?= (?:college|campus|library|hostels?|placements?|is an? [^.!?\n]{0,50}college)\b)",
        "AITAM", text, flags=re.I
    )

    return re.sub(
        r"\b((?:principal|director|chairman|hod|branches|students) (?:of|at) )item\b",
        r"\1AITAM", text, flags=re.I
    )