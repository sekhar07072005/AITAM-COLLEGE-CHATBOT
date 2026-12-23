"""
CampusMind Offline Voice Assistant
Microphone Capture Module
"""

import speech_recognition as sr
import logging

from datetime import datetime
from pathlib import Path

from config import (
    INPUT_DIR,
    LOG_FILE,
    SAMPLE_RATE,
    CHUNK_SIZE,
    MICROPHONE_INDEX,
    ENERGY_THRESHOLD,
    DYNAMIC_ENERGY_THRESHOLD,
    PAUSE_THRESHOLD,
    LISTEN_TIMEOUT,
    PHRASE_TIME_LIMIT,
    CALIBRATION_DURATION,
    MIN_ENERGY_THRESHOLD
)


# ==========================================
# 1. LOGGING
# ==========================================

logging.basicConfig(
    filename=str(LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8"
)

logger = logging.getLogger(__name__)


# ==========================================
# 2. MICROPHONE CLASS
# ==========================================

class MicrophoneCapture:

    def __init__(self):

        self.recognizer = sr.Recognizer()

        self.recognizer.energy_threshold = ENERGY_THRESHOLD

        self.recognizer.dynamic_energy_threshold = (
            DYNAMIC_ENERGY_THRESHOLD
        )

        self.recognizer.pause_threshold = PAUSE_THRESHOLD

        self.microphone = sr.Microphone(
            device_index=MICROPHONE_INDEX,
            chunk_size=CHUNK_SIZE
        )

        self.calibrated = False

        logger.info("Microphone initialized")


    # ======================================
    # 3. AVAILABLE MICROPHONES
    # ======================================

    @staticmethod
    def list_microphones():
        import pyaudio

        audio = pyaudio.PyAudio()
        microphones = []
        try:
            print("\nAvailable input microphones:")
            print("-" * 50)
            for index in range(audio.get_device_count()):
                device = audio.get_device_info_by_index(index)
                if device.get("maxInputChannels", 0) > 0:
                    name = device["name"]
                    microphones.append(name)
                    print(f"[{index}] {name}")
        finally:
            audio.terminate()
        return microphones


    # ======================================
    # 4. BACKGROUND NOISE CALIBRATION
    # ======================================

    def calibrate(self):

        print("\nCalibrating background noise...")
        print("Please remain silent.")

        with self.microphone as source:

            self.recognizer.adjust_for_ambient_noise(
                source,
                duration=CALIBRATION_DURATION
            )

            print(
                f"Microphone sample rate: "
                f"{source.SAMPLE_RATE} Hz"
            )

        self.recognizer.energy_threshold = max(
            MIN_ENERGY_THRESHOLD, self.recognizer.energy_threshold
        )

        self.calibrated = True

        print("Calibration completed!")

        print(
            f"Energy threshold: "
            f"{self.recognizer.energy_threshold:.2f}"
        )

        logger.info("Background noise calibration completed")


    # ======================================
    # 5. LISTEN FOR USER VOICE
    # ======================================

    def listen(self):

        if not self.calibrated:
            self.calibrate()

        try:

            with self.microphone as source:

                print("\nListening... Speak now.")

                audio = self.recognizer.listen(
                    source,
                    timeout=LISTEN_TIMEOUT,
                    phrase_time_limit=PHRASE_TIME_LIMIT
                )

            print("Speech captured successfully!")

            logger.info("Speech captured")

            return audio

        except sr.WaitTimeoutError:

            print("No speech detected. Listening timed out.")

            logger.info("Listening timeout")

            return None


    # ======================================
    # 6. SAVE AUDIO AS WAV
    # ======================================

    def save_audio(self, audio, filename=None):

        if audio is None:
            return None

        if filename is None:

            timestamp = datetime.now().strftime(
                "%Y%m%d_%H%M%S_%f"
            )

            filename = f"voice_{timestamp}.wav"

        filepath = INPUT_DIR / filename

        wav_data = audio.get_wav_data(
            convert_rate=SAMPLE_RATE,
            convert_width=2
        )

        with open(filepath, "wb") as file:
            file.write(wav_data)

        print(f"Audio saved: {filepath}")

        logger.info(f"Audio saved: {filepath}")

        return Path(filepath)


    # ======================================
    # 7. COMPLETE RECORDING PROCESS
    # ======================================

    def record(self):

        audio = self.listen()

        if audio is None:
            return None

        return self.save_audio(audio)
