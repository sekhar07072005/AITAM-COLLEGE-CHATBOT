"""Direct local chatbot integration with limited campus follow-up context."""
import re
import sys
from config import BACKEND_DIR, ALLOW_WEB_SEARCH

# Only resolve short, unqualified campus-role questions. Explicitly named
# organizations and unrelated general questions are not rewritten.
_ROLE = r"(?:director|principal|chairman|chairperson|dean|hod|head of department)"
_ROLE_QUESTION = re.compile(
    r"(?:(?:who (?:is|was)|who s|tell me (?:about|the name of)) "
    r"(?:(?:the|that|our|your) )?" + _ROLE + r"(?: name)?"
    r"|(?:what is|what s) (?:the |our |your )?" + _ROLE + r" s name)"
)
_ROLE_FOLLOWUP = re.compile(
    r"(?:and |what about |how about )(?:(?:the|that|our|your) )?" + _ROLE
)

class ChatbotEngine:
    def __init__(self):
        backend = str(BACKEND_DIR)
        if backend not in sys.path:
            sys.path.append(backend)
        from chat import generate_answer, classify_question, get_date_or_time
        self._generate = generate_answer
        self._classify = classify_question
        self._clock = get_date_or_time
        self._college_context = False

    def answer(self, question):
        question = str(question).strip()
        q = " ".join(re.sub(r"[^a-z0-9]+", " ", question.lower()).split())
        # AITAM is the default institution for an unqualified campus role.
        # Short elliptical follow-ups use the previous college topic only.
        if _ROLE_QUESTION.fullmatch(q) or (
                self._college_context and _ROLE_FOLLOWUP.fullmatch(q)):
            role = re.search(r"\b" + _ROLE + r"\b", q).group(0)
            question = f"Who is the {role} of AITAM?"
            print("Resolved college question:", question)
        is_clock = self._clock(question) is not None
        route = "date/time" if is_clock else self._classify(question)
        result = self._generate(question, allow_web=ALLOW_WEB_SEARCH)
        if not isinstance(result, str) or not result.strip():
            self._college_context = False
            return "Sorry, I could not generate an answer."
        if route != "date/time":
            self._college_context = route == "college"
        return result.strip()
