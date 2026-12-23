"""Remember the last five spoken requests in one AITAM assistant conversation."""
from collections import deque
import re

_LIMIT = 5
_NUMBER_WORDS = (
    ("one", "first"), ("two", "second"), ("three", "third"), ("four", "fourth"),
    ("five", "fifth"), ("six", "sixth"), ("seven", "seventh"), ("eight", "eighth"),
    ("nine", "ninth"), ("ten", "tenth"),
)
_DIGITS = {word: str(i) for i, pair in enumerate(_NUMBER_WORDS, 1) for word in pair}
_RECENT = r"(?:previous|last|past|most recent)"
_SINGULAR = re.compile(
    rf"(?:{_RECENT}(?: (?P<after>[0-9]+))?|(?P<before>[0-9]+) (?:to )?{_RECENT}) question"
    r"(?: (?:that )?i asked)?"
)
_PLURAL = re.compile(rf"{_RECENT}(?: ([0-9]+))? questions(?: (?:that )?i asked)?")
_AGO = re.compile(r"(?:what did i ask|what was (?:my|the) question) ([0-9]+) questions? ago")
_PREVIOUS = {"what did i just ask", "what did i ask last", "what did i ask before",
             "what did i ask before this", "what did i ask before this one",
             "what did i ask you last", "what question did i just ask",
             "what was the last thing i asked", "repeat what i just asked"}
_CLEAR = {"clear my question history", "clear question history", "forget my previous questions"}
_SOCIAL = {"hi", "hello", "hey", "thanks", "thank you", "okay", "ok", "goodbye"}


def command_words(text):
    text = text.casefold().replace("’", "'").replace("what's", "what is")
    text = " ".join(re.findall(r"[a-z0-9]+", text))
    text = re.sub(r"\b([0-9]+)\s*(?:st|nd|rd|th)\b", r"\1", text)
    text = re.sub(r"\b(?:qestion|qustion)(s?)\b", r"question\1", text)
    return " ".join(_DIGITS.get(w, w) for w in text.split()).removeprefix("please ").removesuffix(" please")


def recall_request(text):
    if text in _PREVIOUS:
        return "one", "1"
    ago = _AGO.fullmatch(text)
    if ago:
        return "one", ago[1]
    text = re.sub(r"^(?:(?:can|could|would) you )?(?:tell me |remind me (?:of )?|repeat |"
                  r"list |show me |give me )", "", text)
    text = re.sub(r"^what (?:was|is|were|are) ", "", text)
    text = re.sub(r"^(?:my|the) ", "", text)
    if text == "question before last":
        return "one", "2"
    match = _SINGULAR.fullmatch(text)
    if match:
        return "one", match["after"] or match["before"] or "1"
    match = _PLURAL.fullmatch(text)
    if match:
        return "list", match[1] or str(_LIMIT)
    return None


class QuestionMemory:
    def __init__(self):
        self.questions = deque(maxlen=_LIMIT)

    def handle(self, question):
        """Return a control reply, or remember an ordinary request for normal routing."""
        text = command_words(question)
        if text in _CLEAR:
            self.questions.clear()
            return "Your question history is clear."
        request = recall_request(text)
        if request is None:
            if text and text not in _SOCIAL:
                self.questions.append(question.strip())
            return None

        kind, count = request
        if count not in {"1", "2", "3", "4", "5"}:
            return "I can recall your last five questions. Choose a number from one to five."
        if not self.questions:
            return "You haven’t asked a question in this session yet."
        n = int(count)
        if kind == "list":
            recent = list(reversed(self.questions))[:n]
            return "Most recent first. " + " ".join(
                f"{i}. {question}" for i, question in enumerate(recent, 1))
        if n > len(self.questions):
            available = len(self.questions)
            noun = "question" if available == 1 else "questions"
            return f"I have only {available} earlier {noun} in this session."
        return f"You asked: {self.questions[-n]}"


def install():
    """Add a per-conversation handler to the existing launcher's voice loop."""
    import ast
    import os
    from io import BytesIO
    from pathlib import Path
    from tempfile import NamedTemporaryFile
    import tokenize

    path = Path(__file__).resolve().with_name("main.py")
    if not path.is_file():
        raise ValueError("Place question_memory.py beside main.py in the voice_assistant folder.")
    data = path.read_bytes()
    encoding, _ = tokenize.detect_encoding(BytesIO(data).readline)
    text = data.decode(encoding)
    tree = ast.parse(text)
    funcs = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == "conversation"]
    if len(funcs) != 1:
        raise ValueError("Could not locate the conversation function in main.py.")
    func = funcs[0]
    if any(isinstance(node, ast.ImportFrom) and node.module == "question_memory" for node in func.body):
        print("Question memory is already enabled.")
        return
    loops = [node for node in func.body if isinstance(node, ast.While)]
    if len(loops) != 1:
        raise ValueError("Could not identify the assistant's conversation loop.")
    loop = loops[0]
    exits = [i for i, node in enumerate(loop.body) if isinstance(node, ast.If)
             and ast.unparse(node.test) == "is_exit_command(question)"
             and any(isinstance(stmt, ast.Break) for stmt in node.body)]
    if len(exits) != 1 or exits[0] + 1 >= len(loop.body):
        raise ValueError("Could not locate the point after the voice exit command.")
    lines = text.splitlines(keepends=True)
    line = loop.lineno - 1
    inside = loop.body[exits[0] + 1].lineno - 1
    indent = re.match(r"[ \t]*", lines[line])[0]
    body = re.match(r"[ \t]*", lines[inside])[0]
    unit = body[len(indent):]
    nl = "\r\n" if "\r\n" in text else "\n"
    block = ["memory_reply = question_memory.handle(question)",
             "if memory_reply is not None:",
             unit + 'print("AITAM:", memory_reply, flush=True)',
             unit + "speaker.speak(memory_reply)",
             unit + "if not CONTINUOUS_LISTENING:",
             unit * 2 + "break",
             unit + "continue"]
    lines.insert(inside, "".join(body + s + nl for s in block) + nl)
    lines.insert(line, indent + "from question_memory import QuestionMemory" + nl
                 + indent + "question_memory = QuestionMemory()" + nl + nl)
    updated = "".join(lines)
    compile(updated, str(path), "exec")
    backup = path.with_name("main.before_question_memory.py.bak")
    if backup.is_file():
        if backup.read_bytes() != data:
            raise ValueError("A backup from a different main.py exists. Keep it and rename it before installing.")
    else:
        with backup.open("xb") as out:
            out.write(data)
    with NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
    try:
        temp.write_bytes(updated.encode(encoding))
        temp.chmod(path.stat().st_mode)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    print("Question memory enabled. Start the voice assistant as usual.")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", required=True)
    parser.parse_args()
    try:
        install()
    except (ValueError, OSError, SyntaxError) as error:
        parser.exit(1, f"Could not enable question memory: {error}\n")
