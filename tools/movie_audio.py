"""The voice track of a movie (data.dat 3051-3067, ATRAC3plus in private stream 1) as WAV, and its transcript.

    python -X utf8 tools/movie_audio.py ID..          work/movies/<id>.wav
    python -X utf8 tools/movie_audio.py --whisper     also transcribe all 17 with faster-whisper into work/movies/<id>.tsv
                                                      (start, end in seconds, Japanese)
"""
import argparse
import os
import struct
import subprocess
import uuid
from pathlib import Path

import numpy as np
from numpy import __file__ as numpy_path

import archive
import pmf
from paths import ROOT

OUT = ROOT / "work/movies"
MOVIES = range(3051, 3068)
NAMES = ("幻想水滸伝。テルベの里、アイオニア、聖皇レネフェリアス陛下、ダムディン将軍、ルガト、イリア、ミュラ、ジーノ、"
         "テラスファルマ、シュラート、トルギア、一本の時の樹、ワイバーン、魔石、ケセルメルエクト。")


def riff(movie):
    """The ATRAC3plus frames of a movie as a RIFF file ffmpeg decodes."""
    stream = bytearray()
    for raw, items in pmf.packs(movie):
        for sid, start, length, pay in items:
            if sid == 0xBD:
                stream += raw[pay + 4:start + length]  # 4 bytes: the substream header
    frames, at, size = bytearray(), stream.find(b"\x0f\xd0"), None
    while 0 <= at and at + 8 <= len(stream) and stream[at:at + 2] == b"\x0f\xd0":
        config = stream[at + 2:at + 4]
        length = ((config[0] & 3) << 8 | config[1]) * 8 + 8
        if (config[0] >> 2) & 7 != 2 or (config[0] >> 5) & 7 != 1 or size not in (None, length):
            raise ValueError("not 44.1 kHz stereo ATRAC3plus with one frame size")
        size = length
        frames += stream[at + 8:at + 8 + length]
        at += 8 + length
    if size is None or at < len(stream) - size - 8:
        raise ValueError(f"audio frames end early at {at:#x} of {len(stream):#x}")
    guid = uuid.UUID("E923AABF-CB58-4471-A119-FFFA01E4CE62").bytes_le
    fmt = struct.pack("<HHIIHHHHI", 0xFFFE, 2, 44100, size * 44100 // 2048, size, 0, 34, 2048, 3) + guid + bytes(12)
    body = b"WAVE" + b"fmt " + struct.pack("<I", len(fmt)) + fmt + b"data" + struct.pack("<I", len(frames)) + frames
    return b"RIFF" + struct.pack("<I", len(body)) + body


def movie(number):
    with open(archive.DATA, "rb") as f:
        return archive.read(f, archive.table(f)[number])


def wav(number):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{number}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "-", str(path)], input=riff(movie(number)), check=True)
    return path


def whisper(numbers):
    # the CUDA 12 libraries ctranslate2 wants, from the nvidia-cublas-cu12 and nvidia-cudnn-cu12 wheels
    for folder in (Path(numpy_path).parent.parent / "nvidia").glob("*/bin"):
        os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ['PATH']}"
        os.add_dll_directory(folder)
    from faster_whisper import WhisperModel

    model = WhisperModel("large-v3", device="cuda", compute_type="int8_float16")
    for number in numbers:
        # samples, not the path: faster-whisper's own reader breaks on newer PyAV
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(OUT / f"{number}.wav"), "-ac", "1", "-ar", "16000",
                              "-f", "f32le", "-"], capture_output=True, check=True).stdout
        samples = np.frombuffer(raw, np.float32)
        # two passes: the voice filter drops lines under loud music, the unfiltered pass hallucinates in silence
        for suffix, vad in (("", True), (".all", False)):
            segments, _ = model.transcribe(samples, language="ja", beam_size=5, word_timestamps=True,
                                           vad_filter=vad, condition_on_previous_text=False, initial_prompt=NAMES,
                                           hallucination_silence_threshold=2)
            rows = [f"{s.words[0].start:.2f}\t{s.words[-1].end:.2f}\t{s.text.strip()}" for s in segments if s.words]
            (OUT / f"{number}{suffix}.tsv").write_text("".join(r + "\n" for r in rows), encoding="utf-8", newline="\n")
            print(number, suffix, len(rows), "lines", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*", type=int, default=list(MOVIES))
    ap.add_argument("--whisper", action="store_true")
    args = ap.parse_args()
    for number in args.ids:
        print(wav(number), flush=True)
    if args.whisper:
        whisper(args.ids)


if __name__ == "__main__":
    main()
