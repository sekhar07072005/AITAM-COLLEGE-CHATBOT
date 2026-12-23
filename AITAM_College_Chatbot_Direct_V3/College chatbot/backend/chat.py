
from pathlib import Path
from datetime import datetime
import re

import chromadb
import requests

from embeddings import create_embedding
from voice_assistant.src.quick_replies import get_quick_reply


# ==========================================
# CHROMADB CONFIGURATION
# ==========================================

DB_PATH = (
    Path(__file__).parent.parent
    / "database"
    / "chroma_db"
)

client = chromadb.PersistentClient(path=str(DB_PATH))

collection = client.get_collection(
    name="aitam_college_information"
)


# ==========================================
# OLLAMA CONFIGURATION
# ==========================================

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:3b"


# ==========================================
# COLLEGE QUESTION KEYWORDS
# ==========================================

COLLEGE_KEYWORDS = [
    "aitam", "aditya institute of technology and management",
    "college", "campus", "admission",
    "department", "departments", "branch", "branches",
    "faculty", "principal", "hod", "timetable",
    "fee", "fees", "hostel", "placement",
    "library", "laboratory", "lab", "transport",
    "bus", "scholarship", "semester", "attendance",
    "college event", "college facility", "cse", "ece", "eee", "csm", "csd",
    "professor", "professors", "admissions", "syllabus", "credits", "regulations",
    "quantum lab", "rack", "hostels", "placements", "scholarships"
]


# ==========================================
# CURRENT INFORMATION KEYWORDS
# ==========================================

CURRENT_KEYWORDS = [
    "current", "present", "today", "latest",
    "right now", "currently", "recent",
    "president of", "governor of",
    "current cm", "present cm", "cm of",
    "weather", "news headlines", "live score", "stock price"
]


# ==========================================
# QUESTION CLASSIFICATION
# ==========================================

def classify_question(question):

    q = " ".join(re.sub(r"[^a-z0-9]+", " ", question.lower()).split())
    q = re.sub(r"\ba i t a m\b", "aitam", q)

    for word in COLLEGE_KEYWORDS:
        if re.search(r"\b" + re.escape(word) + r"\b", q):
            return "college"

    for word in CURRENT_KEYWORDS:
        if word in q:
            return "current"

    return "general"


# ==========================================
# DATE AND TIME QUESTIONS
# ==========================================

def get_date_or_time(question):

    q = re.sub(r"[^a-z0-9' ]", " ", question.lower())
    q = " ".join(q.split())
    now = datetime.now().astimezone()

    # Match actual clock questions, not "college admission date",
    # "today's weather", "time complexity", etc.
    date_patterns = (
        r"(?:what(?: is|'s) )?(?:the )?(?:today's date|date today|current date|date)",
        r"(?:what(?: is|'s) )?(?:the )?(?:day today|today's day|day of the week)",
        r"what day is (?:it|today)",
        r"what is today",
        r"(?:tell me |give me )(?:the )?(?:date|today's date|current date)",
    )
    time_patterns = (
        r"(?:what(?: is|'s) )?(?:the )?(?:time|current time|time now|time right now)",
        r"what time is (?:it|it now|it right now)",
        r"(?:tell me |give me )(?:the )?(?:time|current time)",
    )
    q = re.sub(r"^(?:please |hey |hello )+", "", q)
    q = re.sub(r" please$", "", q)
    if any(re.fullmatch(pattern, q) for pattern in date_patterns):
        return "Today is " + now.strftime("%A, %d %B %Y") + "."
    if any(re.fullmatch(pattern, q) for pattern in time_patterns):
        return "The current time is " + now.strftime("%I:%M %p") + "."
    return None


# ==========================================
# INTERNET SEARCH
# ==========================================

def search_internet(question):

    print("Searching the internet for current information...")

    try:

        from ddgs import DDGS

        results = list(
            DDGS().text(
                question,
                max_results=5
            )
        )

        if not results:
            return ""

        search_context = []

        for item in results:

            title = item.get("title", "")
            body = item.get("body", "")
            link = item.get("href", "")

            search_context.append(
                f"Title: {title}\n"
                f"Information: {body}\n"
                f"Source: {link}"
            )

        return "\n\n".join(search_context)

    except Exception as error:

        print("Internet search error:", error)
        return ""


# ==========================================
# RETRIEVE COLLEGE INFORMATION
# ==========================================

def retrieve_information(question, top_k=3):

    total_chunks = collection.count()

    if total_chunks == 0:
        return ""

    question_embedding = create_embedding(question)

    results = collection.query(
        query_embeddings=[question_embedding],
        n_results=min(top_k, total_chunks)
    )

    documents = results["documents"][0]

    return "\n\n".join(documents)


# ==========================================
# GENERATE ANSWER USING OLLAMA
# ==========================================

def ask_ollama(prompt):

    response = requests.post(
        OLLAMA_CHAT_URL,

        json={
            "model": MODEL_NAME,

            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],

            "stream": False,

            "options": {
                "temperature": 0.2,
                "num_predict": 120
            }
        },

        timeout=180
    )

    response.raise_for_status()

    return response.json()["message"]["content"].strip()


# ==========================================
# MAIN CHATBOT FUNCTION
# ==========================================

def fix_aitam(text):
    text = re.sub(
        r"\b(?:(?:a[. -]*i|i|ay|eye)[. -]*th?[. -]*a[. -]*m|aitem)\b",
        "AITAM", text, flags=re.I
    )

    text = re.sub(
        r"\bitem\b(?= (?:college|campus|hostels?|library|placements?|"
        r"is an? [^.!?\n]{0,50}college)\b)",
        "AITAM", text, flags=re.I
    )

    return re.sub(
        r"\b((?:principal|director|chairman|hod|branches|students) (?:of|at) )item\b",
        r"\1AITAM", text, flags=re.I
    )


def generate_answer(question, *, allow_web=False):
    if re.fullmatch(
        r"(?:tell me about |what is |where is )?item[.!?]*",
        question.strip(), re.I
    ):
        question = re.sub(
            r"\bitem\b", "AITAM", question, flags=re.I
        )

    question = fix_aitam(question)
    answer = _generate_answer(question, allow_web=allow_web)

    return fix_aitam(answer)


def _generate_answer(question, *, allow_web=False):
    quick_answer = get_quick_reply(question)
    if quick_answer is not None:
        return quick_answer

    from simple_calendar import calendar_reply
    calendar_result = calendar_reply(question)
    if calendar_result is not None:
        return calendar_result[0]

    from hybrid_excel_search import search_excel
    excel_reply = search_excel(question)
    if excel_reply is not None:
        return excel_reply

    from library_answers import get_library_answer, MISSING, REPEAT
    # Retain legacy rack lookup, but use the new RAG documents for library policy.
    if re.search(r"\\b(?:rack|racks|shelf|shelves|call number|books?)\\b", question, re.I):
        library_reply = get_library_answer(question)
        if library_reply and library_reply not in (MISSING, REPEAT) and not library_reply.startswith(("I couldn’t identify", "That rack is not listed")):
            return library_reply

    # DATE AND TIME QUESTIONS

    direct_answer = get_date_or_time(question)

    if direct_answer:
        print("\nQuestion type: date/time")
        return direct_answer


    # CLASSIFY QUESTION

    question_type = classify_question(question)

    print("\nQuestion type:", question_type)


    # --------------------------------------
    # OPTION 1: COLLEGE QUESTIONS
    # --------------------------------------

    if question_type == "college":

        print("Searching AITAM college database...")

        context = retrieve_information(
            question,
            top_k=14
        )

        if not context.strip():

            return (
                "Sorry, this information is not available "
                "in the AITAM college knowledge base."
            )

        prompt = f"""
You are CampusMind, an AI assistant for AITAM.

Answer using ONLY the college information below.

Rules:
- Never invent information.
- Use simple English.
- Give 2 to 3 short sentences.
- Maximum 35 words where possible.
- If information is missing, say so.

COLLEGE INFORMATION:
{context}

STUDENT QUESTION:
{question}

Give a short and clear answer:
"""


    # --------------------------------------
    # OPTION 2: CURRENT INFORMATION
    # --------------------------------------

    elif question_type == "current":

        if not allow_web:
            return ("Live information is unavailable in local-only mode. "
                    "I can answer using AITAM college information or local Llama knowledge.")

        print("Searching for updated information...")

        context = search_internet(question)

        if not context.strip():

            return (
                "Sorry, I could not find reliable "
                "current information. Please try again."
            )

        prompt = f"""
You are CampusMind, an AI assistant.

Answer the question using the internet search
information provided below.

Rules:
- Use only information supported by the search results.
- Do not use outdated model knowledge.
- Give a direct and accurate answer.
- Use simple English.
- Maximum 2 short sentences.
- Maximum 35 words.
- If sources disagree or information is unclear,
  say that it could not be verified.

SEARCH RESULTS:
{context}

USER QUESTION:
{question}

Give a short and clear answer:
"""


    # --------------------------------------
    # OPTION 3: NORMAL GENERAL QUESTIONS
    # --------------------------------------

    else:

        print("Using offline Llama 3.2...")

        prompt = f"""
You are CampusMind, a helpful AI assistant.

Answer the user's general questions.

Rules:
- Use simple English.
- Give 2 to 3 short sentences.
- Maximum 35 words.
- Keep answers direct and clear.
- Avoid unnecessary examples.
- Answer exactly what the user asks.

USER QUESTION:
{question}

Give a short answer:
"""


    # --------------------------------------
    # GENERATE FINAL ANSWER
    # --------------------------------------

    print("Generating answer using Llama 3.2...\n")

    return ask_ollama(prompt)


# ==========================================
# COMMAND LINE CHATBOT
# ==========================================

if __name__ == "__main__":

    print("=" * 50)
    print("       CAMPUSMIND AI ASSISTANT")
    print("=" * 50)

    print("Model:", MODEL_NAME)
    print("Type 'exit' to stop the chatbot.")

    while True:

        question = input("\nYou: ").strip()

        if question.lower() in ["exit", "quit", "stop"]:
            print("\nCampusMind: Goodbye!")
            break

        if not question:
            continue

        try:

            answer = generate_answer(question)

            print("\nCampusMind:", answer)

        except requests.exceptions.ConnectionError:

            print(
                "\nError: Ollama is not running. "
                "Please start Ollama."
            )

        except Exception as error:

            print("\nError:", error)
