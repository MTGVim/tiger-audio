import ctypes
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
import wave

from .assets import Failure, progress
from .runtime import ACOUSTIC, BASE_LM, PLANNER, SYNTH, Runtime, check_memory, run

DISCLOSURE = "이 음성은 AI로 합성되었습니다."
ENGINES = {"tts": "supertonic", "sfx": "earshot", "music": "ace-step"}
SFX_SETS = {"ui": 17, "game": 22, "arcade": 16, "film": 17}
# The pinned ace-synth accepts 15,000 latent frames, five per planner code.
MAX_PLANNER_AUDIO_CODES = 15_000 // 5
# VoxCPM2 writes 0.16 seconds per decoding step. The pinned CLI caps its default at 200 steps.
VOXCPM_STEP_FRAMES = 7_680
VOXCPM_RATE = 48_000
VOXCPM_CHARS = 120
SPEECH_RATES = {"supertonic": 44_100, "pulip": 24_000, "voxcpm2": VOXCPM_RATE}


def directory_output(args):
    if args.command == "sfx":
        return bool(args.set or (args.n is not None and args.n > 1))
    return getattr(args, "split", False)


def script_jobs(args, folder):
    rows = [(i, line.strip()) for i, line in enumerate(args.text.splitlines(), 1) if line.strip()]
    groups = [[row] for row in rows] if args.split else [rows]
    return [
        {"path": str(folder / f"{i:03}.wav"), "rows": group} for i, group in enumerate(groups, 1)
    ]


def speech_outputs(args, jobs):
    progress(DISCLOSURE + " 사용 시 합성 사실을 표시하세요.")
    return [(Path(job["path"]), {"line": job["rows"][0][0]} if args.split else {}) for job in jobs]


def speech(rt, args, folder):
    jobs = script_jobs(args, folder)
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
    return speech_outputs(args, jobs), {
        "voice": args.voice,
        "lang": args.lang,
        "disclosure": DISCLOSURE,
    }


def game_speech(rt, args, folder):
    tuning = {name: getattr(args, name) for name in ("speed", "pitch", "pitch_range", "pause")}
    jobs = script_jobs(args, folder)
    request = {
        "code": str(rt.path),
        "model": str(rt.models / next(iter(rt.spec["files"]))),
        "voice": args.voice,
        "tuning": tuning,
        "jobs": jobs,
    }
    unread = json.loads(
        run(
            [rt.python, "-IB", Path(__file__).with_name("pulip.py")],
            env=rt.env,
            stdin=json.dumps(request),
            stage="음성 합성",
            code=4,
            timeout=max(300, len(args.text) * 2),
        )
    )
    info = {"voice": args.voice, "lang": "ko", **tuning, "disclosure": DISCLOSURE}
    if unread:
        info["respell"] = unread
        progress("철자로 읽거나 빠뜨린 말이 있습니다. 한글로 적어 주세요.  " + ", ".join(unread))
    return speech_outputs(args, jobs), info


def phrases(text, limit=VOXCPM_CHARS):
    """Pack whole sentences up to the limit, splitting only a sentence that exceeds it."""
    packed = ""
    for sentence in re.split(r"(?<=[.!?。！？…])\s+|(?<=[。！？])(?![」』）”’。！？…])", text):
        if packed and len(packed) + 1 + len(sentence) > limit:
            yield packed
            packed = ""
        packed = f"{packed} {sentence}".strip()
        while len(packed) > limit:
            boundary = packed.rfind(" ", 0, limit + 1)
            if boundary <= 0:
                boundary = limit
            yield packed[:boundary]
            packed = packed[boundary:].lstrip()
    if packed:
        yield packed


def write_pcm(path, rate, blocks):
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        for block in blocks:
            output.writeframes(block)


def acted_speech(rt, args, folder):
    """Speak with a described voice, or keep the voice of a reference WAV."""
    seed = args.seed or secrets.randbelow(2**31 - 1) + 1
    jobs = script_jobs(args, folder)
    cpu = rt.backend == "cpu"
    pause = bytes(round(VOXCPM_RATE * 0.3) * 2)
    with tempfile.TemporaryDirectory(dir=folder, prefix=".voice-") as tmp:
        work = Path(tmp)
        reference = None
        if args.reference:
            # The engine reads 16-bit PCM only, so hand it a plain header with the same samples.
            reference = work / "reference.wav"
            channels, rate, data = args.reference_audio
            samples = memoryview(data).cast("h")
            mono = samples if channels == 1 else samples[::channels]
            write_pcm(reference, rate, [mono.tobytes()])
        count = 0
        for job in jobs:
            blocks = []
            for line, text in job["rows"]:
                for phrase in phrases(text):
                    count += 1
                    piece = work / f"{count:04}.wav"
                    # The description sets the first phrase. Its audio then fixes the voice.
                    directed = args.style and (args.reference or count == 1)
                    steps = min(199, 40 + 3 * len(phrase))
                    command = [rt.path / "voxcpm2-cli", "-o", piece, "--seed", str(seed)]
                    command += ["--steps", str(steps)]
                    command += ["-t", f"({args.style}){phrase}" if directed else phrase]
                    if cpu:
                        command += ["--cpu", "--n-gpu-layers", "0"]
                    if reference:
                        command += ["-r", reference]
                    run(
                        [*command, rt.models / BASE_LM, rt.models / ACOUSTIC],
                        cwd=work,
                        stage=f"음성 합성 (대본 {line}행)",
                        code=4,
                        timeout=3600 if cpu else 300,
                    )
                    metadata = inspect_wav(piece, "tts", rate=VOXCPM_RATE)
                    with wave.open(str(piece), "rb") as stream:
                        frames = stream.getnframes()
                        data = stream.readframes(frames)
                    if frames >= steps * VOXCPM_STEP_FRAMES:
                        raise Failure(
                            f"대본 {line}행의 음성이 끝나지 않아 저장하지 않았습니다 "
                            f"({metadata['duration_seconds']:.1f}초).",
                            "다른 --seed 값을 지정하거나 문장을 짧게 나눠 다시 실행하세요.",
                            4,
                        )
                    blocks += [pause, data] if blocks else [data]
                    reference = reference or piece
            write_pcm(job["path"], VOXCPM_RATE, blocks)
    info = {"seed": seed, "disclosure": DISCLOSURE}
    if args.style:
        info["style"] = args.style
    if args.reference:
        info["reference"] = str(args.reference)
    return speech_outputs(args, jobs), info


def effect(rt, args, folder):
    command = [rt.python, "-IB", "-m", "earshot", "make", "--json"]
    if args.set:
        command += ["--set", args.set, "--format", "wav", "-o", "."]
    else:
        command += ["--n", str(args.n or 1), "-o", "effect.wav"]
        if args.duration is not None:
            command += ["--dur", str(args.duration)]
        if args.no_loop:
            command.append("--no-loop")
        if args.sound:
            command += ["--sound", args.sound]
        else:
            command += ["--", args.text + (" loop" if args.loop else "")]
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
    rows = response["sounds" if args.set else "takes"]
    names = [row["file"] for row in rows]
    count = SFX_SETS[args.set] if args.set else (args.n or 1)
    if args.text and len(names) != count:
        raise Failure(
            f"요청한 변형 수({count}개)와 생성된 변형 수({len(names)}개)가 다릅니다.",
            "영어 설명의 변형 수를 빼고 --n으로 지정하거나 --sound ID를 사용하세요.",
            2,
        )
    if (
        len(names) != count
        or len(set(names)) != count
        or set(names) != {Path(name).name for name in response["files"]}
        or any(Path(name).name != name or Path(name).suffix != ".wav" for name in names)
    ):
        raise ValueError(f"Earshot에서 예상한 WAV {count}개를 받지 못했습니다.")
    expected = set(names)
    if args.set:
        manifest = folder / "manifest.json"
        if manifest.is_symlink() or json.loads(manifest.read_bytes())["sounds"] != rows:
            raise ValueError("Earshot 세트 목록이 출력 파일과 일치하지 않습니다.")
        expected.add(manifest.name)
        info = {"set": args.set, "manifest": str(args.output / manifest.name)}
    else:
        info = {"sound": response["sound"]}
    if {path.name for path in folder.iterdir()} != expected:
        raise ValueError("Earshot 출력 폴더의 파일이 목록과 일치하지 않습니다.")
    outputs = []
    for name, row in zip(names, rows):
        checks = {"ok": row["ok"]} if args.set else row["checks"]
        if checks["ok"] is not True:
            warnings = "; ".join(warning["msg"] for warning in checks.get("warnings", ()))
            message = f"Earshot 출력 검사 실패 ({name})"
            if warnings:
                message += f": {warnings}"
            raise Failure(message, "다른 효과음 ID나 세트를 선택하세요.", 4)
        loop = row.get("loop", False)
        if (args.loop and not loop) or (args.no_loop and loop):
            raise Failure(
                f"요청한 반복 조건을 적용하지 못했습니다. {name}",
                "반복을 지원하는 효과음 설명을 사용하세요.",
                2,
            )
        details = {"loop": loop, "sound": row["sound"] if args.set else response["sound"]}
        if "lufs_max" in row:
            details["earshot_lufs_max"] = row["lufs_max"]
        outputs.append((folder / name, details))
    return outputs, info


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
        codes = (planned.get("audio_codes") or "").split(",")
        if len(codes) > MAX_PLANNER_AUDIO_CODES:
            planned["audio_codes"] = ",".join(codes[:MAX_PLANNER_AUDIO_CODES])
            path.write_text(json.dumps(planned, ensure_ascii=False), encoding="utf-8")
            result["planner_audio_codes_removed"] = len(codes) - MAX_PLANNER_AUDIO_CODES
    run(
        [rt.path / "ace-synth", *options, path],
        cwd=folder,
        stage="음악 합성",
        code=4,
        timeout=timeout,
    )
    return [(folder / (path.stem + "0.wav"), {})], result


def inspect_wav(path, command, *, loop=False, rate=44100):
    if path.is_symlink() or not path.is_file():
        raise ValueError("출력 파일이 없습니다.")
    with wave.open(str(path), "rb") as stream:
        expected = rate
        channels, width, rate, frames = stream.getparams()[:4]
        if command == "tts":
            ok = (channels, width, rate) == (1, 2, expected)
        elif command == "music":
            ok = (channels, width, rate) == (2, 2, 48000)
        else:
            ok = channels in (1, 2) and rate == 48000 and width in (2, 3)
        if not ok or frames == 0:
            raise ValueError("잘못된 WAV 형식입니다.")
        length = 0
        first = b""
        signal = False
        totals = [0, 0]
        while block := stream.readframes(65536):
            if loop:
                if not first:
                    first = block[: channels * width]
                last = block[-channels * width :]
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
        metadata = {"duration_seconds": frames / rate, "sample_rate": rate, "channels": channels}
    if loop:
        metadata["loop_boundary_delta"] = max(
            abs(
                int.from_bytes(first[i : i + width], "little", signed=True)
                - int.from_bytes(last[i : i + width], "little", signed=True)
            )
            for i in range(0, channels * width, width)
        ) / (1 << (width * 8 - 1))
    return metadata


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
    engine = getattr(args, "engine", None) or ENGINES[args.command]
    if engine == "voxcpm2":
        check_memory(engine)
    rt = Runtime(engine)
    handler = {
        "supertonic": speech,
        "pulip": game_speech,
        "voxcpm2": acted_speech,
        "ace-step": music,
        "earshot": effect,
    }[engine]
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".tiger-") as tmp:
        rt.prepare(getattr(args, "voice", None), bool(getattr(args, "lyrics", None)))
        progress(f"{rt.name}  생성 중")
        folder = Path(tmp)
        try:
            outputs, info = handler(rt, args, folder)
            files = []
            for path, details in outputs:
                metadata = inspect_wav(
                    path,
                    args.command,
                    loop=details.get("loop", False),
                    rate=SPEECH_RATES.get(engine),
                )
                if args.command == "sfx" and args.duration is not None:
                    duration = metadata["duration_seconds"]
                    if abs(duration - args.duration) > 0.1:
                        raise Failure(
                            f"효과음 길이가 요청한 {args.duration:g}초와 다릅니다. "
                            f"{path.name}의 길이는 {duration:.3f}초입니다.",
                            "길이 조절을 지원하는 효과음을 선택하세요.",
                            2,
                        )
                final = destination / path.name if directory_output(args) else destination
                files.append({"path": str(final), **metadata, **details})
        except (OSError, ValueError, wave.Error, KeyError, EOFError, TypeError) as exc:
            raise Failure(
                f"{rt.name} 출력 검사 실패 ({exc})", "입력과 런타임을 확인하세요.", 4
            ) from exc
        publish(folder if directory_output(args) else outputs[0][0], destination)
    if "model" in rt.spec:
        info["model_revision"] = rt.spec["model"]
    return {
        "engine": rt.name,
        "backend": rt.backend,
        "revision": rt.spec["revision"],
        "files": files,
        **info,
    }
