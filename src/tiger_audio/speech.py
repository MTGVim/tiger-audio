"""Entry point inside the isolated Supertonic environment."""

import importlib.util
import json
from pathlib import Path
import re
import sys

import numpy as np
import soundfile as sf


def chunks(helper, sentence, limit):
    for part in helper.chunk_text(sentence, max_len=limit):
        while len(part) > limit:
            boundary = part.rfind(" ", 0, limit + 1)
            if boundary <= 0:
                boundary = limit
            yield part[:boundary]
            part = part[boundary:].lstrip()
        if part:
            yield part


def spoken(audio, sample_rate):
    # Keep the attack of the first phoneme, including quiet consonants.
    window = sample_rate // 100
    for index in range(0, audio.size, window):
        if np.mean(audio[index : index + window] ** 2) >= 0.003**2:
            return audio[max(0, index - 4 * window) :]
    raise ValueError("무음입니다.")


def generate(request):
    spec = importlib.util.spec_from_file_location("helper", request["helper"])
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    folder = Path(request["models"])
    model = helper.load_text_to_speech(str(folder / "onnx"), use_gpu=False)
    style = helper.load_voice_style([str(folder / "voice_styles" / (request["voice"] + ".json"))])
    lang = request["lang"]
    limit = 120 if lang in {"ko", "ja"} else 300
    rate = model.sample_rate
    pause = np.zeros(round(rate * 0.3), dtype=np.float32)
    for job in request["jobs"]:
        with sf.SoundFile(job["path"], "w", rate, 1, subtype="PCM_16") as output:
            for line, text in job["rows"]:
                try:
                    for sentence in re.split(r"(?<=[.!?。！？])\s+", text):
                        for index, part in enumerate(chunks(helper, sentence, limit)):
                            audio, duration = model.batch(
                                [part], [lang], style, total_step=8, speed=1.05
                            )
                            frames = int(float(np.ravel(duration)[0]) * rate)
                            if not 0 < frames <= audio.shape[1] or not np.isfinite(audio).all():
                                raise ValueError("잘못된 합성 결과입니다.")
                            samples = audio[0, :frames]
                            if index:
                                output.write(pause)
                            else:
                                samples = spoken(samples, rate)
                            output.write(samples)
                except Exception as exc:
                    raise RuntimeError(f"대본 {line}행 합성 실패 ({exc})") from exc


if __name__ == "__main__":
    generate(json.load(sys.stdin))
