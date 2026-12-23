"""Offline speech test: diagnostic recordings plus a controlled live WER test."""

import argparse
import os
import re
import sys

# Set before importing faster-whisper / Hugging Face.
os.environ["HF_HUB_OFFLINE"] = "1"

from config import INPUT_DIR
from src.speech_recognition import OfflineSpeechRecognition

DEFAULT_SENTENCE = "Hello CampusMind, what departments are available in our college?"


def normalize(text):
    # Ignore punctuation, case and the common "Campus Mind" spelling.
    text = re.sub(r"\bcampus\s+mind\b", "campusmind", text.lower())
    return re.findall(r"\b[\w']+\b", text)


def word_error_rate(reference, hypothesis):
    ref, hyp = normalize(reference), normalize(hypothesis)
    if not ref:
        raise ValueError("Reference sentence must contain words.")
    previous = list(range(len(hyp) + 1))
    for i, ref_word in enumerate(ref, 1):
        current = [i]
        for j, hyp_word in enumerate(hyp, 1):
            current.append(min(current[-1] + 1, previous[j] + 1,
                               previous[j-1] + (ref_word != hyp_word)))
        previous = current
    return previous[-1] / len(ref)


def display_result(result):
    print("\n" + "=" * 60)
    print("Speech Recognition Results")
    print("=" * 60)
    print(f"Recognized text : {result['text'] or '[none]'}")
    print(f"Language        : {result['language']}")
    print(f"Audio duration  : {result['audio_duration']:.2f} seconds")
    print(f"Processing time : {result['processing_time']:.2f} seconds")
    print(f"Real-time factor: {result['real_time_factor']:.2f}")
    print(f"Audio RMS       : {result['audio_rms']:.5f}")
    print(f"Audio peak      : {result['audio_peak']:.5f}")
    if result["speech_duration"] is not None:
        print(f"VAD audio duration: {result['speech_duration']:.2f} seconds")
    print(f"Filter status   : {result['status']}")
    if result["reason"]:
        print(f"Reason          : {result['reason']}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recordings-only", action="store_true",
                        help="Inspect saved recordings without microphone.")
    parser.add_argument("--reference", default=DEFAULT_SENTENCE,
                        help="Exact sentence to speak in the live test.")
    parser.add_argument("--max-wer", type=float, default=0.10,
                        help="Maximum acceptable word error rate, default 0.10.")
    args = parser.parse_args()
    if not normalize(args.reference) or not 0 <= args.max_wer <= 1:
        parser.error("Reference must contain words and max WER must be 0..1.")

    print("=" * 60)
    print("CampusMind - Offline Speech Recognition V2")
    print("=" * 60)
    recognizer = OfflineSpeechRecognition()
    audio_files = sorted(INPUT_DIR.glob("*.wav"),
                         key=lambda p: p.stat().st_mtime, reverse=True)

    for audio_path in audio_files[:3]:
        print(f"\nTesting existing recording: {audio_path.name}")
        display_result(recognizer.transcribe(audio_path))

    if args.recordings_only:
        print("\nDiagnostics only: accuracy not scored (no reference text).")
        return 0 if audio_files else 1

    from src.microphone import MicrophoneCapture
    print("\nLIVE CONTROLLED MICROPHONE TEST")
    print("Speak exactly this sentence after calibration:")
    print(f"  {args.reference}")
    microphone = MicrophoneCapture()
    microphone.calibrate()
    audio_path = microphone.record()
    if audio_path is None:
        print("TEST FAILED: No audio recorded.")
        return 1

    result = recognizer.transcribe(audio_path)
    display_result(result)
    wer = word_error_rate(args.reference, result["text"])
    print(f"Expected text   : {args.reference}")
    print(f"Word error rate : {wer:.1%}")
    print(f"Maximum allowed : {args.max_wer:.1%}")
    passed = result["status"] == "accepted" and wer <= args.max_wer
    print("CONTROLLED TRANSCRIPTION TEST PASSED!" if passed
          else "CONTROLLED TRANSCRIPTION TEST FAILED!")
    print("This score describes one utterance, not overall recognition accuracy.")
    return 0 if passed else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"\nERROR: {error}", file=sys.stderr)
        raise
