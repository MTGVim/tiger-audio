import ctypes
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import wave

from .assets import Failure, progress
from .runtime import PLANNER, SYNTH, Runtime, run

DISCLOSURE = "이 음성은 AI로 합성되었습니다."
ENGINES = {"tts": "supertonic", "sfx": "earshot", "music": "ace-step"}


def speech(rt, args, folder):
    rows = [(i, line.strip()) for i, line in enumerate(args.text.splitlines(), 1) if line.strip()]
    groups = [[row] for row in rows] if args.split else [rows]
    jobs = [
        {"path": str(folder / f"{i:03}.wav"), "rows": group} for i, group in enumerate(groups, 1)
    ]
    request = {
        "helper": str(rt.path / "helper.py"),
        "models": str(rt.models),
        "voice": args.voice,
        "lang": args.lang,
        "jobs": jobs,
    }
    run(
        [rt.python, "-IB", Path(__file__).with_name("speech.py")],
        env=rt.env,
        stdin=json.dumps(request),
        stage="음성 합성",
        code=4,
        timeout=max(300, len(args.text) * 2),
    )
    progress(DISCLOSURE + " 사용 시 합성 사실을 표시하세요.")
    return [(Path(job["path"]), job["rows"][0][0] if args.split else None) for job in jobs], {
        "voice": args.voice,
        "lang": args.lang,
        "disclosure": DISCLOSURE,
    }


def effect(rt, args, folder):
    command = [rt.python, "-IB", "-m", "earshot", "make", "--json", "--n", "1", "-o", "effect.wav"]
    command.extend(["--sound", args.sound] if args.sound else ["--", args.text])
    try:
        response = json.loads(run(command, cwd=folder, env=rt.env, stage="효과음 합성", code=4))
    except Failure as exc:
        if "unknown sound" in str(exc) or "no sound in the catalogue" in str(exc):
            raise Failure(
                str(exc), "영어 설명이나 --sound page/turn 같은 ID를 사용하세요.", 2
            ) from exc
        raise
    summary = response["summary"]
    if (
        response.get("not_in_sound")
        or response.get("unknown")
        or response.get("source") == "recipe"
        or any(
            marker in summary
            for marker in (
                "not followed:",
                "earshot makes no ",
                "not in this catalogue, left out:",
                "Name one with sound=<id>",
            )
        )
    ):
        raise Failure(
            summary, "설명을 줄이거나 --sound ID로 다시 시도하세요.", 2, response.get("also")
        )
    takes = response["takes"]
    if len(takes) != 1 or not takes[0]["checks"]["ok"]:
        raise Failure("Earshot 출력 검사 실패", "다른 효과음 ID를 선택하세요.", 4)
    return [(folder / "effect.wav", None)], {"sound": response["sound"]}


def music(rt, args, folder):
    seed = secrets.randbits(32) if args.seed is None else args.seed
    request = dict(
        task_type="text2music",
        caption=args.text,
        lyrics="[Instrumental]",
        duration=args.duration,
        seed=seed,
        inference_steps=8,
        guidance_scale=1.0,
        shift=3.0,
        solver="euler",
        synth_batch_size=1,
        output_format="wav16",
        synth_model=SYNTH,
    )
    if args.bpm is not None:
        request["bpm"] = args.bpm
    result = {"requested_seconds": args.duration, "seed": seed, "mode": "instrumental"}
    if args.lyrics:
        result.update(mode="vocal", lang=args.lang)
        request.update(
            lyrics=args.lyrics,
            vocal_language=args.lang,
            lm_model=PLANNER,
            lm_batch_size=1,
            lm_seed=seed,
            use_cot_caption=False,
            lm_mode="generate",
            lm_temperature=0.85,
            lm_cfg_scale=2,
            lm_top_p=0.9,
            lm_top_k=0,
            timesignature="4",
        )
    else:
        request["caption"] += " Instrumental only. No vocals, spoken words or vocal samples."
    path = folder / "request.json"
    path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
    device = "MTL0" if rt.backend == "metal" else "CPU"
    options = ["--device", device, "--models", rt.models, "--request"]
    timeout = max(900, args.duration * 60) if device == "CPU" else 900
    if args.lyrics:
        planner = [rt.path / "ace-lm", *options, path]
        if device == "CPU":
            # Avoid allocating the full 8192-token KV cache for short songs.
            # Budget for prompt/metadata, repeated text and 5 audio codes per second.
            budget = 1024 + 2 * len((args.text + args.lyrics).encode()) + args.duration * 5
            if budget <= 4096:
                planner.extend(["--max-seq", "2048" if budget <= 2048 else "4096"])
        run(
            planner,
            cwd=folder,
            stage="보컬 계획",
            code=4,
            timeout=timeout,
        )
        path = folder / "request0.json"
        planned = json.loads(path.read_text(encoding="utf-8"))
        if any(
            planned.get(k) != request[k]
            for k in ("caption", "duration", "vocal_language", "lyrics")
        ):
            raise Failure("플래너가 요청 내용을 변경했습니다.", "가사와 언어를 확인하세요.", 4)
    run(
        [rt.path / "ace-synth", *options, path],
        cwd=folder,
        stage="음악 합성",
        code=4,
        timeout=timeout,
    )
    return [(folder / (path.stem + "0.wav"), None)], result


def inspect_wav(path, command):
    if path.is_symlink() or not path.is_file():
        raise ValueError("출력 파일이 없습니다.")
    with wave.open(str(path), "rb") as stream:
        channels, width, rate, frames = stream.getparams()[:4]
        if command == "tts":
            ok = (channels, width, rate) == (1, 2, 44100)
        elif command == "music":
            ok = (channels, width, rate) == (2, 2, 48000)
        else:
            ok = channels in (1, 2) and rate == 48000 and width in (2, 3)
        if not ok or frames == 0:
            raise ValueError("잘못된 WAV 형식입니다.")
        length = 0
        signal = False
        totals = [0, 0]
        while block := stream.readframes(65536):
            length += len(block)
            signal = signal or any(block)
            if command == "music":
                # Both supported architectures store signed PCM16 little-endian.
                samples = memoryview(block).cast("h")
                for channel in range(2):
                    totals[channel] += sum(samples[channel::2])
        if length != frames * channels * width or not signal:
            raise ValueError("잘렸거나 무음인 WAV입니다.")
        # A failed synthesis can produce a near-constant offset even at -1 dBFS peak.
        if command == "music" and max(map(abs, totals)) >= frames * 8192:
            raise Failure(
                "음악 신호의 중심이 크게 치우쳐 결과를 저장하지 않았습니다.",
                "다른 --seed 값을 지정하거나 음악 설명을 바꿔 다시 실행하세요.",
                4,
            )
        return {"duration_seconds": frames / rate, "sample_rate": rate, "channels": channels}


def publish(source, destination):
    # Both syscalls reject an existing destination, including an empty directory.
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(source), os.fsencode(destination)
    if sys.platform == "linux":
        at_fdcwd, rename_noreplace = -100, 1
        result = libc.renameat2(at_fdcwd, src, at_fdcwd, dst, rename_noreplace)
    else:
        result = libc.renamex_np(src, dst, 4)  # RENAME_EXCL
    if result:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))


def generate(args):
    destination = args.output
    destination.parent.mkdir(parents=True, exist_ok=True)
    rt = Runtime(ENGINES[args.command])
    handler = {"tts": speech, "music": music, "sfx": effect}[args.command]
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".tiger-") as tmp:
        rt.prepare(getattr(args, "voice", None), bool(getattr(args, "lyrics", None)))
        progress(f"{rt.name}  생성 중")
        folder = Path(tmp)
        try:
            outputs, info = handler(rt, args, folder)
            files = []
            for path, line in outputs:
                metadata = inspect_wav(path, args.command)
                final = destination
                if line is not None:
                    metadata["line"] = line
                    final = destination / path.name
                files.append({"path": str(final), **metadata})
        except (OSError, ValueError, wave.Error, KeyError, EOFError, TypeError) as exc:
            raise Failure(
                f"{rt.name} 출력 검사 실패 ({exc})", "입력과 런타임을 확인하세요.", 4
            ) from exc
        publish(folder if getattr(args, "split", False) else outputs[0][0], destination)
    if "model" in rt.spec:
        info["model_revision"] = rt.spec["model"]
    return {
        "engine": rt.name,
        "backend": rt.backend,
        "revision": rt.spec["revision"],
        "files": files,
        **info,
    }
