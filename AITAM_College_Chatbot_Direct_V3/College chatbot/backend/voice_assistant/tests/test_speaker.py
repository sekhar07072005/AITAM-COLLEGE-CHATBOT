from config import WELCOME_MESSAGE, THINKING_MESSAGE
from src.text_to_speech import TextToSpeech

if __name__ == "__main__":
    speaker = TextToSpeech()
    try:
        for message in (WELCOME_MESSAGE, THINKING_MESSAGE,
                        "This is a test of the AITAM AI Assistant speaker output."):
            print(message)
            speaker.speak(message)
    finally:
        speaker.close()
    print("Speaker test completed. Confirm that all three messages were audible.")
