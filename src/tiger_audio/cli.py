import argparse
import json
from pathlib import Path
import platform
import re
import shutil
import sys
import wave
from importlib.metadata import PackageNotFoundError, version

from .assets import Failure, progress, valid
from .generate import DISCLOSURE, SFX_SETS, directory_output, generate
from .runtime import BINARIES, ENGINES, PLANNER, PLATFORMS, Runtime, home, supported

TTS_LANGS = "ar bg cs da de el en es et fi fr hi hr hu id it ja ko lt lv nl pl pt ro ru sk sl sv tr uk vi".split()
VOCAL_LANGS = "ar az bg bn ca cs da de el en es fa fi fr he hi hr ht hu id is it ja ko la lt ms ne nl no pa pl pt ro ru sa sk sr sv sw ta te th tl tr uk ur vi yue zh".split()
VOICES = [
    Path(name).stem for name in ENGINES["supertonic"]["files"] if name.startswith("voice_styles/")
]
PULIP_VOICES = ["baram", "pulip", "seori"]
# The ranges the PulipTTS author offers in the official demo, with its default last.
PULIP_TUNING = {
    "speed": (0.75, 1.35, 1.0, "말하는 속도 배율"),
    "pitch": (-3.0, 3.0, 0.0, "음높이 (반음)"),
    "pitch_range": (0.6, 1.4, 1.0, "억양 폭 배율, 작을수록 단조로움"),
    "pause": (0.06, 0.8, 0.22, "문장과 줄 사이의 쉼 (초)"),
}


def invalid(message):
    raise Failure(message, "입력과 출력 위치를 확인하세요. tiger-audio --help", 2)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        invalid(message)


def parser():
    app = Parser(prog="tiger-audio", description=f"로컬 음성, 효과음, 음악 생성기 · {PLATFORMS}")
    try:
        release = version("tiger-audio")
    except PackageNotFoundError:
        release = "source"
    app.add_argument("--version", action="version", version="%(prog)s " + release)
    commands = app.add_subparsers(dest="command", required=True)

    def command(name, description, example):
        sub = commands.add_parser(
            name,
            help=description,
            description=description,
            epilog=example,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        sub.add_argument("--json", action="store_true", help="표준 출력에 JSON 객체 하나를 씁니다.")
        if name != "doctor":
            sub.add_argument(
                "-o",
                "--output",
                required=True,
                type=Path,
                help="새 WAV 경로 (분할·여러 변형·세트는 새 폴더)",
            )
        return sub

    memory = ENGINES["voxcpm2"]["memory_bytes"] / 1e9
    tts = command(
        "tts",
        "내레이션 생성 (한국어 F2 기본)",
        f"""tiger-audio tts "안녕하세요" -o voice.wav

게임과 짧은 안내 (pulip):
  tiger-audio tts "문이 열렸어요. 서둘러요!" --engine pulip --voice baram -o door.wav
  tiger-audio tts "거기 누구냐!" --engine pulip --pitch -2 --speed 1.1 --pitch-range 1.3 -o guard.wav
  한국어만 읽습니다. 처음에는 약 40 MB를 내려받습니다.
  사전에 없는 영어와 버전 번호는 한글로 적으세요. 예: "쿠버네티스 일 점 이 점 삼"

연기하는 목소리 (voxcpm2):
  인물마다 목소리를 하나 만들고, 그 WAV로 모든 대사를 읽습니다.
  tiger-audio tts "오늘 회의가 세 개나 있었어요. 집에 오니까 벌써 아홉 시네요." \\
    --engine voxcpm2 --style "30대 한국인 남성 직장인, 낮고 지친 목소리" -o worker.wav
  tiger-audio tts "아, 오늘은 진짜 못 하겠다." \\
    --engine voxcpm2 --reference worker.wav --style "한숨을 쉬며 지친 말투" -o line-1.wav

  --style에는 목소리를 만들 때 나이, 성별과 음색을, 대사를 읽을 때 감정과 말투를 씁니다.
  대사 앞의 괄호는 읽지 않고 말투로 씁니다. 예: "(웃으며) 정말 그렇게 생각해?"
  처음에는 약 2.4 GB를 내려받습니다. 실행하려면 메모리 {memory:.1f} GB가 비어 있어야 합니다.
  실제 사람의 목소리는 본인이나 권한이 있는 당사자가 허락한 경우에만 --reference로 쓰세요.

{DISCLOSURE} 사용 시 합성 사실을 표시하세요.""",
    )
    source = tts.add_mutually_exclusive_group(required=True)
    source.add_argument("text", nargs="?", help="읽을 문장")
    source.add_argument("--file", type=Path, help="UTF-8 대본")
    tts.add_argument(
        "--split",
        action="store_true",
        help="--file의 빈 줄을 건너뛰고 한 줄에 WAV 하나씩 저장합니다.",
    )
    tts.add_argument(
        "--engine",
        choices=("supertonic", "pulip", "voxcpm2"),
        default="supertonic",
        help="supertonic은 차분한 내레이션을, pulip은 게임 대사를 정해진 화자로 읽습니다. "
        "voxcpm2는 설명이나 음원으로 정한 목소리로 연기합니다.",
    )
    tts.add_argument(
        "--voice",
        choices=VOICES + PULIP_VOICES,
        help="supertonic F1~F5, M1~M5 (기본 F2) 또는 pulip baram, pulip, seori (기본 baram)",
    )
    tts.add_argument("--lang", choices=TTS_LANGS, help="supertonic이 읽을 언어 (기본 ko)")
    for name, (low, high, default, meaning) in PULIP_TUNING.items():
        tts.add_argument(
            "--" + name.replace("_", "-"),
            type=float,
            help=f"pulip {meaning} ({low:g}~{high:g}, 기본 {default:g})",
        )
    tts.add_argument(
        "--style", help='voxcpm2 목소리와 연기 설명 (예: "지친 30대 남성, 한숨 섞인 말투")'
    )
    tts.add_argument(
        "--reference", type=Path, help="voxcpm2가 따라 할 목소리 WAV (16비트 PCM, 1~30초)"
    )
    tts.add_argument(
        "--seed",
        type=int,
        help="voxcpm2 난수 시드 (1~2147483647, 생략하면 무작위로 정해 결과에 표시)",
    )
    sfx = command("sfx", "효과음 및 세트 생성", "tiger-audio sfx --sound page/turn -o page.wav")
    source = sfx.add_mutually_exclusive_group(required=True)
    source.add_argument("text", nargs="?", help='영어 설명 (예: "page turn")')
    source.add_argument("--sound", help="카탈로그 ID (예: lock/latch)")
    source.add_argument("--set", choices=SFX_SETS, help="기본 효과음 세트")
    sfx.add_argument("--n", type=int, help="변형 수 (1~12, 기본 1)")
    sfx.add_argument("--duration", type=float, help="효과음의 목표 길이 (초, 최대 120)")
    loop = sfx.add_mutually_exclusive_group()
    loop.add_argument("--loop", action="store_true", help="설명으로 반복 재생할 소리를 요청")
    loop.add_argument("--no-loop", action="store_true", help="한 번만 재생할 소리를 요청")
    music = command(
        "music",
        "무보컬 음악 또는 가사가 있는 노래 생성",
        'tiger-audio music "warm piano" --duration 30 -o music.wav',
    )
    music.add_argument("text", help="장르, 분위기, 악기와 음색을 영어로 설명하세요.")
    music.add_argument("--lyrics-file", type=Path, help="보컬곡에 사용할 UTF-8 가사")
    music.add_argument(
        "--lang", choices=VOCAL_LANGS, help="가사 언어 (기본 ko, --lyrics-file 전용)"
    )
    music.add_argument("--duration", required=True, type=int, help="길이 (1~600초)")
    music.add_argument("--bpm", type=int, help="분당 박자 수 (20~300)")
    music.add_argument("--seed", type=int, help="난수 시드 (0~4294967295)")
    command("doctor", "설치와 파일 무결성 확인", "tiger-audio doctor --json")
    return app


def read_text(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        invalid(f"{path} 파일을 읽지 못했습니다 ({exc}).")


def validate_voice(args):
    for name, (low, high, default, _) in PULIP_TUNING.items():
        value, option = getattr(args, name), "--" + name.replace("_", "-")
        if args.engine != "pulip":
            if value is not None:
                invalid(f"{option}에는 --engine pulip이 필요합니다.")
        elif value is None:
            setattr(args, name, default)
        elif not low <= value <= high:
            invalid(f"{option} 범위는 {low:g}~{high:g}입니다.")
    if args.engine != "voxcpm2":
        if args.style or args.reference or args.seed is not None:
            invalid("--style, --reference, --seed에는 --engine voxcpm2가 필요합니다.")
        voices = VOICES if args.engine == "supertonic" else PULIP_VOICES
        args.voice = args.voice or ("F2" if args.engine == "supertonic" else voices[0])
        if args.voice not in voices:
            invalid(f"{args.engine}에서 쓸 수 있는 화자는 {', '.join(voices)}입니다.")
        args.lang = args.lang or "ko"
        if args.engine == "pulip" and args.lang != "ko":
            invalid("pulip은 한국어만 읽습니다. 다른 언어에는 --engine supertonic을 쓰세요.")
        return
    if args.voice or args.lang:
        invalid("voxcpm2에는 --voice와 --lang 대신 --style을 쓰세요.")
    args.style = (args.style or "").strip()
    if not args.style and not args.reference:
        invalid("voxcpm2에는 목소리를 정할 --style이나 --reference가 필요합니다.")
    if any(mark in args.style for mark in "()（）\n"):
        invalid("--style에는 괄호와 줄바꿈을 쓸 수 없습니다.")
    if args.seed is not None and not 1 <= args.seed < 2**31:
        invalid("--seed 범위는 1~2147483647입니다.")
    if args.reference:
        args.reference = args.reference.expanduser().absolute()
        try:
            with wave.open(str(args.reference), "rb") as stream:
                channels, width, rate, frames = stream.getparams()[:4]
                data = stream.readframes(rate * 30 + 1)
        except (OSError, EOFError, wave.Error) as exc:
            invalid(f"참조 음원을 읽지 못했습니다 ({exc}). 16비트 PCM WAV가 필요합니다.")
        if len(data) < min(frames, rate * 30 + 1) * channels * width:
            invalid("참조 음원의 끝이 잘려 있습니다. 온전한 WAV를 지정하세요.")
        seconds = len(data) / (channels * width * max(rate, 1))
        if width != 2 or rate < 8000 or not 1 <= seconds <= 30 or not any(data):
            invalid("참조 음원은 소리가 있는 1~30초 길이의 16비트 PCM WAV여야 합니다.")
        args.reference_audio = channels, rate, data


def validate(args):
    args.output = args.output.expanduser().absolute()
    if args.output.exists() or args.output.is_symlink():
        invalid(f"출력 경로가 이미 있습니다. {args.output}")
    if not directory_output(args) and args.output.suffix.lower() != ".wav":
        invalid("출력 파일의 확장자는 .wav여야 합니다.")
    if args.command == "tts":
        if args.split and not args.file:
            invalid("--split에는 --file이 필요합니다.")
        if args.file:
            args.text = read_text(args.file)
        validate_voice(args)
    if args.command == "sfx":
        if args.n is not None and not 1 <= args.n <= 12:
            invalid("--n 범위는 1~12입니다.")
        if args.duration is not None and not 0 < args.duration <= 120:
            invalid("--duration은 0초 초과 120초 이하여야 합니다.")
        if args.loop and not (args.text or "").strip():
            invalid("--loop에는 영어 설명이 필요합니다.")
        if args.set and (args.n is not None or args.duration is not None or args.no_loop):
            invalid("--set은 --n, --duration, --no-loop와 함께 사용할 수 없습니다.")
    if args.command == "music":
        if not 1 <= args.duration <= 600:
            invalid("--duration 범위는 1~600초입니다.")
        if args.bpm is not None and not 20 <= args.bpm <= 300:
            invalid("--bpm 범위는 20~300입니다.")
        if args.seed is not None and not 0 <= args.seed < 2**32:
            invalid("--seed 범위는 0~4294967295입니다.")
        if args.lang and not args.lyrics_file:
            invalid("--lang에는 --lyrics-file이 필요합니다.")
        args.lang = args.lang or "ko"
        args.lyrics = None
        if args.lyrics_file:
            args.lyrics = read_text(args.lyrics_file).strip()
            if not args.lyrics or args.lyrics == "[Instrumental]":
                invalid("보컬곡 가사가 비어 있습니다.")
    if not (args.text or getattr(args, "sound", None) or getattr(args, "set", None) or "").strip():
        invalid("입력이 비어 있습니다.")


def sources(spec):
    """Where each pinned part came from, so another tool can look for newer versions."""
    found = []
    for asset in spec["runtime"].values():
        match = re.match(
            r"https://(?:codeload\.github|raw\.githubusercontent)\.com/([^/]+/[^/]+)/", asset["url"]
        )
        if match and spec["revision"] in asset["url"]:
            entry = {
                "kind": "git",
                "source": f"https://github.com/{match[1]}.git",
                "revision": spec["revision"],
            }
            if "watch" in spec:
                entry["path"] = spec["watch"]
            found.append(entry)
            break
    models = {}
    for name, asset in spec.get("files", {}).items():
        if match := re.match(
            r"(https://github\.com/[^/]+/[^/]+)/releases/download/v([^/]+)/", asset["url"]
        ):
            found.append(
                {
                    "kind": "github-release",
                    "source": f"{match[1]}.git",
                    "tag": r"v(\d+(?:\.\d+)+)",
                    "version": match[2],
                }
            )
            continue
        match = re.match(
            r"https://huggingface\.co/([^/]+/[^/]+)/resolve/([0-9a-f]{40})/(.+)", asset["url"]
        )
        if not match or match[3].endswith(".md") or match[3] == "LICENSE":
            continue
        entry = models.setdefault(
            match.group(1, 2),
            {"kind": "huggingface", "source": match[1], "revision": match[2], "files": []},
        )
        entry["files"].append(match[3])
        if name in spec.get("quantized", {}):
            entry["quantized"] = spec["quantized"][name] | {"bytes": asset["bytes"]}
    return found + list(models.values())


def inspect_engine(name):
    rt = Runtime(name)
    spec = rt.spec
    result = {
        "revision": spec["revision"],
        "runtime": str(rt.path),
        "backend": rt.backend,
        "python": spec["python"],
        "checked_on": spec["checked_on"],
        "sources": sources(spec),
    }
    if "held" in spec:
        result["held"] = spec["held"]
    paths = [rt.path]
    if "model" in spec:
        paths.append(rt.models)
        result.update(model_revision=spec["model"], models=str(rt.models))
    result["bytes"] = sum(
        p.stat().st_size
        for root in paths
        for p in root.rglob("*")
        if not p.is_symlink() and p.is_file()
    )
    missing = []
    if name == "ace-step":
        result.update(instrumental_ready=False, vocal_ready=False, ggml_revision=spec["ggml"])
    if name == "supertonic":
        result.update(voices=[], default_ready=False)
    if not supported():
        status = "unsupported"
    elif not any(p.exists() for p in paths):
        status = "not_installed"
    else:
        if name in BINARIES:
            if not rt.binary_ready(BINARIES[name]):
                missing.append(BINARIES[name])
        elif not rt.python_ready():
            missing.append("venv")
        for key, asset in rt.required():
            if not valid(rt.models / key, asset):
                missing.append(key)
        if name == "ace-step":
            result["instrumental_ready"] = not missing
            present = (rt.path / "ace-lm").exists() or (rt.models / PLANNER).exists()
            planner = rt.binary_ready("ace-lm") and valid(
                rt.models / PLANNER, spec["files"][PLANNER]
            )
            result["vocal_ready"] = planner and not missing
            if present and not planner:
                missing.append("ace-lm / " + PLANNER)
        if name in ("supertonic", "pulip"):
            for key, asset in spec["runtime"].items():
                if not valid(rt.path / key, asset):
                    missing.append(key)
        if name == "supertonic":
            common_ready = not missing
            voices = []
            for voice in VOICES:
                key = f"voice_styles/{voice}.json"
                if valid(rt.models / key, spec["files"][key]):
                    voices.append(voice)
                elif (rt.models / key).exists():
                    missing.append(key)
            result.update(voices=voices, default_ready="F2" in voices and common_ready)
            if not voices:
                missing.append("voice_styles")
        status = "incomplete" if missing else "ready"
    result.update(status=status, missing=missing)
    return result


def doctor(as_json):
    engines = {name: inspect_engine(name) for name in ENGINES}
    data = {
        "system": platform.platform(),
        "home": str(home()),
        "engines": engines,
        "uv": shutil.which("uv"),
    }
    broken = any(e["status"] in ("incomplete", "unsupported") for e in engines.values())
    if broken:
        data["hint"] = f"{PLATFORMS}에서 해당 생성 명령을 다시 실행하세요."
    if as_json:
        print(json.dumps(data, ensure_ascii=False))
    else:
        print(data["system"], home())
        for name, e in engines.items():
            print(
                name,
                e["status"],
                e["backend"],
                e["revision"][:10],
                f"{e['bytes'] / 1e6:.1f} MB",
                e["runtime"],
            )
            if "models" in e:
                print("  모델", e["models"])
            if "voices" in e:
                print("  화자", ", ".join(e["voices"]))
            if "vocal_ready" in e:
                print(
                    "  무보컬",
                    "준비됨" if e["instrumental_ready"] else "미준비",
                    " 보컬",
                    "준비됨" if e["vocal_ready"] else "미준비",
                )
            if e["missing"]:
                print("  확인 필요", ", ".join(e["missing"]))
        if broken:
            print(data["hint"])
    return 3 if broken else 0


def main():
    as_json = "--json" in sys.argv[1:]
    try:
        args = parser().parse_args()
        if args.command == "doctor":
            return doctor(args.json)
        validate(args)
        result = generate(args)
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            if "sound" in result:
                progress(result["sound"])
            for item in result["files"]:
                print(f"{item['path']}  {item['duration_seconds']:.3f}s")
        return 0
    except KeyboardInterrupt:
        progress("중단했습니다. 같은 명령으로 다시 시도할 수 있습니다.")
        return 130
    except Failure as exc:
        error = exc
    except FileExistsError as exc:
        error = Failure(str(exc), "새 출력 경로를 지정하세요.", 2)
    except OSError as exc:
        error = Failure(str(exc), "경로와 쓰기 권한, 여유 공간을 확인하세요.")
    if as_json:
        print(json.dumps({"error": error.info}, ensure_ascii=False))
    else:
        progress(f"{error}  {error.info['hint']}")
        if "alternatives" in error.info:
            progress(", ".join(error.info["alternatives"]))
    return error.code
