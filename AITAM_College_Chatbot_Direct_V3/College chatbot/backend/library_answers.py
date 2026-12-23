"""Local, document-backed answers for the AITAM library."""
from functools import lru_cache
from pathlib import Path
import re
from zipfile import BadZipFile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError
from lxml.etree import XMLSyntaxError


DOCUMENTS = Path(__file__).resolve().parent.parent / "documents"
RACK_FILE = "AITAM_Library_Racks.docx"
PROFILE = "College_Information_Detailed.docx"
REPEAT = "Please repeat the subject or say the rack number and its section separately."
MISSING = "I could not verify that detail in the AITAM library documents."
NO_LIVE = "I don’t have live borrowing records. Please check with the library desk."
CLOCK = r"\d{1,2}:\d{2}\s*[ap]m"
HOURS = rf"({CLOCK})\s+to\s+({CLOCK})"
HEADERS = ("Rack label", "Subject on the sign", "Listed title or topic", "Call no. / label")
ALIASES = {"python": "python programming", "java": "java programming",
           "operating system": "operating systems", "dbms": "database management systems"}
NUMBERS = "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen".split()


def words(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


@lru_cache(maxsize=2)
def load_file(path, modified, size):
    doc = Document(path)
    if path.name == PROFILE:
        return " ".join(" ".join(p.text.split()) for p in doc.paragraphs)
    rows = []
    for table in doc.tables:
        data = iter(table.rows)
        first = next(data, None)
        if first is None or tuple(c.text.strip() for c in first.cells) != HEADERS:
            continue
        for row in data:
            rack, subject, title, number = (c.text.strip() for c in row.cells)
            rows.append((rack, subject, title, number))
    return rows


def source(name):
    path = DOCUMENTS / name
    stat = path.stat()
    return load_file(path, stat.st_mtime_ns, stat.st_size)


def profile_answer(q):
    if "library" not in q.split() or re.search(r"\b(racks?|shel(?:f|ves)|call number)\b", q):
        return None
    # Specific-title inventory and departmental counts are different questions.
    scope = r"(?:(?:the |our )?(?:(?:aitam|college|central) )*library(?: s)?)"
    total = re.fullmatch(
        rf"(?:how many (?:different |distinct |book )?(titles|volumes|books) "
        rf"(?:does {scope} (?:have|hold|list|contain)|(?:are (?:there )?)?in {scope})|"
        rf"what is the (?:total )?number of (titles|books|volumes) in {scope})", q)
    if total:
        which = total[1] or total[2]
        item = "titles" if which == "titles" else "volumes"
        match = re.search(r"([\d,]+) volumes,\s*([\d,]+) titles", source(PROFILE), re.I)
        if not match:
            return MISSING
        count = match[2] if item == "titles" else match[1]
        return f"The AITAM library inventory lists {count} {item}."
    if re.fullmatch(rf"how many (?:students|people) can (?:sit|be seated) in {scope}|"
                    rf"how many seats (?:does {scope} have|are (?:there )?in {scope})", q):
        match = re.search(r"central library covers [^.]*?(?:\.\d+)?[^.]*?and seats ([\d,]+)", source(PROFILE), re.I)
        return f"The central library seats {match[1]} people." if match else MISSING
    q = q.replace("working this", "working days").replace("send s", "sunday")
    clock_question = re.search(r"\b(open|opens|opening|close|closes|closing|hours|timings)\b", q)
    if clock_question and not re.search(r"\b(book|books|return|borrow|desk|digital|now|today|tomorrow|yesterday)\b", q):
        sunday = re.search(r"\b(sundays?|holidays?|vacation)\b", q)
        weekday = re.search(r"\b(working days?|weekdays?)\b", q)
        if not sunday and not weekday:
            return None
        text = source(PROFILE)
        work = re.search(r"On working days, the central library is open from\s+" + HOURS, text, re.I)
        off = re.search(r"On Sundays, holidays and during vacation,[^.]{0,240}?" + HOURS, text, re.I)
        if weekday and sunday:
            if not work or not off:
                return MISSING
            return (f"Working days: {work[1]} to {work[2]}. "
                    f"Sundays, holidays and vacations: {off[1]} to {off[2]}.")
        match = off if sunday else work
        if not match:
            return MISSING
        if sunday:
            return f"On Sundays and holidays, and during vacations, the central library is open from {match[1]} to {match[2]}."
        return f"On working days, the central library is open from {match[1]} to {match[2]}."
    return None


def spoken_label(q):
    """Require an intelligible number and section to identify a specific rack."""
    for i, word in enumerate(NUMBERS, 1):
        q = re.sub(r"\b" + word + r"\b", str(i), q)
    q = re.sub(r"\bfirst floor\b", "ff", q)
    q = re.sub(r"\bsecond floor\b", "sf", q)
    q = re.sub(r"\b(?:ref|reference)(?: section)?\b", "ref", q)
    q = re.sub(r"\b(?:number|no|on|of|the|in|rack|section)\b", " ", q)
    q = " ".join(q.split())
    match = re.search(r"\b(\d{1,2}) (ff|sf|ref)\b|\b(ff|sf|ref) (\d{1,2})\b", q)
    if not match:
        return None
    num, area = (match[1], match[2]) if match[1] else (match[4], match[3])
    return f"Ref {int(num):02}" if area == "ref" else f"{int(num):02}/{area.upper()}"


def display(rack):
    return rack.replace("Ref ", "Reference rack ") if rack.startswith("Ref ") else f"rack {rack}"


def book_terms(q):
    """Isolate the requested title, preserving descriptive words in a book name."""
    q = re.sub(r"^(?:what(?: is| s)? (?:the )?call number (?:for|of)|"
               r"where (?:can i (?:find|get|locate)|(?:is|are)(?: located)?)|"
               r"(?:which|what) (?:racks?|shelves|shelf) (?:has|have|holds?|contains?|lists?)|"
               r"are |is )\s*", "", q)
    q = re.sub(r"\s+(?:on|in|at) (?:the |our )?(?:(?:aitam|central|college) )*library$", "", q)
    q = re.sub(r"\s+(?:on|in) (?:the )?same (?:sf |ff |reference )?(?:rack|shelf)$", "", q)
    q = re.sub(r"\b(?:books?|textbooks?) (?:on|about|for)\s+", "", q)
    q = re.sub(r"\s+(?:books?|textbooks?)$", "", q)
    parts = [part.removeprefix("the ").strip() for part in q.split(" and ")]
    return [ALIASES.get(p, p) for p in parts]


def catalog_answer(q):
    if (re.search(r"\b(?:book|books|copies|library)\b", q)
            and re.search(r"\b(?:borrow|available|checked out|in stock)\b", q)
            and re.search(r"\b(?:copies|checked out|right now|currently|today|in stock)\b", q)):
        return NO_LIVE
    # These substitutions are used only for a lookup, never to alter a transcript.
    q = re.sub(r"\b([sf]) f\b", r"\1f", q)
    q = re.sub(r"\b(sf|ff) (?:reg|rec)\b", r"\1 rack", q)
    q = re.sub(r"^which (?:ranks|reacts) how\b(?= .*\bbooks?\b)", "which racks have", q)
    shelf_word = re.search(r"\b(?:racks?|shelf|shelves|call number)\b", q)
    book_location = q.startswith("where ") and re.search(r"\b(?:books?|textbooks?)\b", q)
    if book_location and re.search(r"\b(?:online|buy|purchase|download|amazon|bookstore)\b", q):
        return None
    if not shelf_word and not book_location:
        return None
    if "rack" in q and re.search(r"\b(?:arjavayan|paitan|followfff)\b", q):
        return REPEAT
    if re.search(r"\b(?:book titles|what books|which books|what subjects|what is listed|what is on)\b", q) and shelf_word:
        label = spoken_label(q)
        if not label:
            return REPEAT
        items = [(s,t,n) for rack,s,t,n in source(RACK_FILE) if rack == label]
        if not items:
            return "That rack is not listed in the library directory. Please check the number and section."
        if all(n == "—" for _,_,n in items):
            return f"Library {display(label)} is labelled {items[0][0]}. Its sign lists no individual titles."
        titles = list(dict.fromkeys(t for _,t,n in items if n != "—"))
        return f"On {display(label)}, the sign lists " + ", ".join(titles) + "."
    if not (book_location or q.startswith(("which rack", "what rack", "what shelf", "which shelf",
                                           "which shelves","what shelves","what is the call number",
                                           "what s the call number", "what call number"))
            or "same" in q.split()):
        return None
    if re.search(r"\bvoice\b", q) and "operating system" in q:
        return "Did you mean Operating Systems books? Please ask again using the book title."
    rows = source(RACK_FILE)
    if not rows:
        return MISSING
    topics = book_terms(q)
    # Some printed titles themselves contain "and".
    full_title = " and ".join(topics)
    if any(words(title) == full_title for _,_,title,_ in rows):
        topics = [full_title]
    groups = []
    for topic in topics:
        matches = [(rack,title,num) for rack,section,title,num in rows if words(title) == topic and num != "—"]
        if not matches and len(topics) == 1 and "call number" not in q:
            matches = [(rack,section,"") for rack,section,title,num in rows if words(section) == topic]
        if not matches:
            return "I couldn’t identify that title in the AITAM rack directory. Please repeat the book or subject name."
        groups.append(matches)
    if "same" in q.split() and len(groups) == 2:
        area = next((s.upper() for s in ("sf","ff") if s in q.split()), None)
        racks = [{r for r,_,_ in g if area is None or r.endswith("/" + area)} for g in groups]
        if not all(racks):
            return "The directory does not list both titles in that section."
        shared = sorted(racks[0] & racks[1])
        if shared:
            return "Yes. Both are listed on " + " and ".join(map(display,shared)) + "."
        return ("They are on different racks. " + ". ".join(
            f"{g[0][1]} is on " + " and ".join(map(display,sorted(rs))) for g,rs in zip(groups,racks)) + ".")
    answers = []
    for group in groups:
        title = group[0][1]
        if "call number" in q:
            numbers = list(dict.fromkeys(n for _,_,n in group))
            if len(numbers) == 1:
                answers.append(f"The call number for {title} is {numbers[0]}.")
            else:
                answers.append(f"{title}: " + "; ".join(f"{display(r)}, {n}" for r,_,n in group) + ".")
        else:
            shelves = dict.fromkeys(r for r,_,_ in group)
            answers.append(f"{title} is listed on " + " and ".join(map(display,shelves)) + ".")
    return " ".join(answers)


def get_library_answer(question):
    q = words(question)
    if not q:
        return None
    try:
        answer = profile_answer(q)
        if answer is not None:
            return answer
        return catalog_answer(q)
    except (OSError, PackageNotFoundError, BadZipFile, KeyError, ValueError, XMLSyntaxError):
        return MISSING


def install():
    """Enable the lookup in this backend, keeping a backup of the original chat.py."""
    import ast
    import io
    from tempfile import NamedTemporaryFile
    import tokenize

    path = Path(__file__).resolve().with_name("chat.py")
    if not path.is_file():
        raise ValueError("Place library_answers.py in the backend folder beside chat.py first.")
    data = path.read_bytes()
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    text = data.decode(encoding)
    functions = [node for node in ast.parse(text).body
                 if isinstance(node, ast.FunctionDef) and node.name == "generate_answer"]
    if len(functions) != 1:
        raise ValueError("Could not identify a single generate_answer function in chat.py.")
    func = functions[0]
    if any(isinstance(node, ast.ImportFrom) and node.module == "library_answers" for node in func.body):
        print("Library answers are already enabled.")
        return
    if "question" not in [v.arg for v in func.args.posonlyargs + func.args.args + func.args.kwonlyargs]:
        raise ValueError("Expected a question parameter in generate_answer.")
    lines = text.splitlines(keepends=True)
    first = func.body[1] if ast.get_docstring(func, clean=False) is not None and len(func.body) > 1 else func.body[0]
    target = first.lineno - 1
    if target <= func.lineno - 1 or first.col_offset == 0:
        raise ValueError("Expected a multi-line generate_answer function.")
    indent = re.match(r"[ \t]*", lines[target])[0]
    newline = "\r\n" if "\r\n" in text else "\n"
    block = ["from library_answers import get_library_answer",
             "library_reply = get_library_answer(question)",
             "if library_reply is not None:",
             indent + "return library_reply"]
    insert = "".join(indent + line + newline for line in block) + newline
    lines.insert(target, insert)
    edited = "".join(lines)
    compile(edited, str(path), "exec")
    backup = path.with_name("chat.before_library_answers.py.bak")
    if backup.exists():
        if backup.read_bytes() != data:
            raise ValueError("A different backup already exists. Keep it and rename it before installing.")
    else:
        with backup.open("xb") as f:
            f.write(data)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
    try:
        temp.write_bytes(edited.encode(encoding))
        temp.chmod(path.stat().st_mode)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    print("Library answers enabled. Start the voice assistant as usual.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", required=True,
                        help="Enable library answers in the chat.py beside this file")
    parser.parse_args()
    try:
        install()
    except (OSError, SyntaxError, ValueError) as error:
        parser.exit(1, f"Could not enable library answers: {error}\n")
