
"""
CampusMind Offline Voice Assistant
Microphone Functionality Test
"""

import wave

from src.microphone import MicrophoneCapture


def test_microphone():

    print("=" * 60)
    print("CampusMind - Microphone Test")
    print("=" * 60)

    try:

        MicrophoneCapture.list_microphones()

        microphone = MicrophoneCapture()

        microphone.calibrate()

        print("\nSay a sentence when listening starts.")

        audio_path = microphone.record()

        if audio_path is None:

            print("\nTEST FAILED: No audio recorded.")

            return False

        with wave.open(str(audio_path), "rb") as audio:

            channels = audio.getnchannels()

            sample_rate = audio.getframerate()

            sample_width = audio.getsampwidth()

            frames = audio.getnframes()

            duration = frames / sample_rate

        print("\n" + "=" * 60)
        print("Recorded Audio Information")
        print("=" * 60)

        print(f"File          : {audio_path}")
        print(f"Channels      : {channels}")
        print(f"Sample rate   : {sample_rate} Hz")
        print(f"Bit depth     : {sample_width * 8} bits")
        print(f"Duration      : {duration:.2f} seconds")
        print(f"File size     : {audio_path.stat().st_size} bytes")

        passed = (
            channels == 1
            and sample_rate == 16000
            and sample_width == 2
            and duration > 0
        )

        print("=" * 60)

        if passed:
            print("MICROPHONE TEST PASSED!")
        else:
            print("MICROPHONE TEST FAILED!")

        print("=" * 60)

        return passed

    except Exception as error:

        print(f"\nERROR: {error}")

        return False


if __name__ == "__main__":
    raise SystemExit(0 if test_microphone() else 1)
