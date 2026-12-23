"""AITAM standalone voice assistant."""
import argparse
from contextlib import contextmanager, redirect_stdout
from io import StringIO
import logging
import os

os.environ.setdefault("HF_HUB_OFFLINE", "1")

from config import CONTINUOUS_LISTENING, LOG_FILE, SAMPLE_RATE, THINKING_MESSAGE, WELCOME_MESSAGE
from src.query_router import clean_question, is_exit_command
from src.quick_replies import QuickReplySession, clean_answer

logging.basicConfig(filename=str(LOG_FILE), level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s", encoding="utf-8")
logger = logging.getLogger(__name__)


@contextmanager
def diagnostic_output():
    """Keep model and recording details in the log during synchronous calls."""
    with StringIO() as output:
        try:
            with redirect_stdout(output):
                yield
        finally:
            details = output.getvalue().strip()
            if details:
                logger.info("%s", details)


def listen_in_memory(microphone):
    """Convert a live microphone phrase to Whisper samples without opening a file."""
    import numpy as np

    phrase = microphone.listen()
    if phrase is None:
        return None
    pcm = phrase.get_raw_data(convert_rate=SAMPLE_RATE, convert_width=2)
    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0


def listen_for_question(microphone, recognizer, speaker):
    print("\nListening... Speak now.", flush=True)
    record_samples = getattr(microphone, "record_samples", None)
    silence_notice = "No speech detected. Still listening..."
    last_notice = None
    while True:
        with diagnostic_output():
            if callable(record_samples):
                audio = record_samples()
                options = {"room_rms": microphone.room_rms}
            else:
                audio = listen_in_memory(microphone)
                options = {}
        if audio is None:
            if last_notice != silence_notice:
                print(silence_notice, flush=True)
            last_notice = silence_notice
            continue

        print("Recognizing speech...", flush=True)
        with diagnostic_output():
            result = recognizer.transcribe(audio, **options)
            del audio

        question = clean_question(result.get("text", ""))
        if question:
            print("You:", question, flush=True)
            return question

        reason = result.get("reason", "")
        if reason in {"Voice activity detection found no speech.", "No clear speech detected."}:
            notice = silence_notice
        elif "one at a time" in reason.lower():
            notice = reason
        elif "quiet" in reason.lower() or "closer" in reason.lower():
            notice = "Please speak a little closer to the microphone."
        else:
            notice = "Speech unclear. Please repeat your question."
        print(notice, flush=True)
        if notice != last_notice and "one at a time" in reason.lower():
            speaker.speak(notice)
        last_notice = notice


def conversation(microphone, recognizer, speaker, chatbot):
    quick_replies = QuickReplySession()
    speaker.speak(WELCOME_MESSAGE)
    if microphone is not None:
        print("Calibrating microphone. Please stay quiet.", flush=True)
        with diagnostic_output():
            microphone.calibrate()

    from question_memory import QuestionMemory
    question_memory = QuestionMemory()

    while True:
        if microphone is None:
            try:
                question = clean_question(input("\nYou: "))
            except EOFError:
                break
        else:
            question = listen_for_question(microphone, recognizer, speaker)
        if not question:
            continue
        if is_exit_command(question):
            goodbye = "Goodbye. Have a nice day."
            print("AITAM:", goodbye, flush=True)
            speaker.speak(goodbye)
            break

        memory_reply = question_memory.handle(question)
        if memory_reply is not None:
            print("AITAM:", memory_reply, flush=True)
            speaker.speak(memory_reply)
            if not CONTINUOUS_LISTENING:
                break
            continue

        from simple_calendar import calendar_reply
        calendar_result = calendar_reply(question)
        if calendar_result is not None:
            spoken, grid = calendar_result
            if grid:
                print(grid, flush=True)
            print("AITAM:", spoken, flush=True)
            speaker.speak(spoken)
            if not CONTINUOUS_LISTENING:
                break
            continue

        answer = quick_replies.answer(question)
        if answer is None:
            print("AITAM:", THINKING_MESSAGE, flush=True)
            speaker.speak(THINKING_MESSAGE)
            try:
                with diagnostic_output():
                    answer = chatbot.answer(question)
            except Exception:
                logger.exception("Chatbot processing failed")
                answer = "I could not retrieve an answer. Please check the local Ollama service and college database."
        answer = clean_answer(answer)
        print("AITAM:", answer, flush=True)
        speaker.speak(answer)
        if not CONTINUOUS_LISTENING:
            break


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", action="store_true", help="Use keyboard input")
    args = parser.parse_args()
    speaker = None
    try:
        with diagnostic_output():
            from src.ollama_runtime import ensure_ollama
            from src.chatbot_engine import ChatbotEngine
            from src.text_to_speech import TextToSpeech

            ensure_ollama()
            chatbot = ChatbotEngine()
            speaker = TextToSpeech()
            microphone = recognizer = None
            if not args.text:
                from src.microphone import MicrophoneCapture
                from src.speech_recognition import OfflineSpeechRecognition

                microphone = MicrophoneCapture()
                recognizer = OfflineSpeechRecognition()

        conversation(microphone, recognizer, speaker, chatbot)
        return 0
    except KeyboardInterrupt:
        print("\nAssistant stopped.")
        return 0
    except Exception as exc:
        logger.exception("Assistant startup/runtime failed")
        print("ERROR:", exc)
        return 1
    finally:
        if speaker is not None:
            speaker.close()


if __name__ == "__main__":
    raise SystemExit(main())
