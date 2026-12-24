"""Entry point inside the isolated PulipTTS environment."""

import json
import re
import sys
import wave

COUNTER = "시|개|명|잔|병|권|마리|장|살|달|곳|가지|그릇|조각|송이|자루|켤레|채|곡|편"


def counted(text, g2p):
    """Spell out numbers that the pinned code misreads, such as 100명, 2.5개 and 5개월."""
    return re.sub(
        r"(?<![0-9A-Za-z/:.,-])(?:"
        r"[0-9][0-9,]*(?:\.[0-9]+)?(?=\s*(?:개월|개국|개년|달러))|"
        rf"(?:[0-9][0-9,]{{2,}}|[0-9][0-9,]*\.[0-9]+)(?=\s*(?:{COUNTER})))",
        lambda match: g2p._number(match[0]),
        text,
    )


def watch_words(g2p, found):
    """Collect words read letter by letter, which also drops any digits in them."""
    read = g2p._english

    def english(word):
        spoken = read(word)
        letters = "".join(g2p.LETTER_KO.get(c, "") for c in word.upper())
        if len(word) > 1 and spoken == letters and not (word.isalpha() and word.isupper()):
            found.append(word)
        return spoken

    g2p._english = english


def generate(request):
    sys.path.insert(0, request["code"])
    import infer_python
    import korean_g2p
    import numpy as np
    import onnxruntime as ort

    found = []
    watch_words(korean_g2p, found)
    session = ort.InferenceSession(request["model"], providers=["CPUExecutionProvider"])
    voice = infer_python.VOICES[request["voice"]]
    tuning = request["tuning"]
    pause = bytes(round(infer_python.RATE * tuning["pause"]) * 2)
    for job in request["jobs"]:
        with wave.open(job["path"], "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(infer_python.RATE)
            for index, (line, text) in enumerate(job["rows"]):
                # The pinned code drops letters of other scripts without a word.
                found += re.findall(r"[^\W\d_A-Za-z가-힣ㄱ-ㅎㅏ-ㅣ]+", text)
                try:
                    audio = infer_python.synthesize(
                        session,
                        counted(text, korean_g2p),
                        voice,
                        speed=tuning["speed"],
                        pitch_semitones=tuning["pitch"],
                        pitch_range=tuning["pitch_range"],
                        pause=tuning["pause"],
                    )
                    if not np.isfinite(audio).all():
                        raise ValueError("잘못된 합성 결과입니다.")
                except Exception as exc:
                    raise RuntimeError(f"대본 {line}행 합성 실패 ({exc})") from exc
                if index:
                    output.writeframes(pause)
                output.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    return list(dict.fromkeys(found))


if __name__ == "__main__":
    print(json.dumps(generate(json.load(sys.stdin))))
