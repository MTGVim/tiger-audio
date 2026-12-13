import argparse
import json
from pathlib import Path
import platform
import shutil
import sys
from importlib.metadata import PackageNotFoundError, version

from .assets import Failure, progress, valid
from .generate import DISCLOSURE, SFX_SETS, directory_output, generate
from .runtime import ENGINES, PLANNER, PLATFORMS, Runtime, home, supported

TTS_LANGS = "ar bg cs da de el en es et fi fr hi hr hu id it ja ko lt lv nl pl pt ro ru sk sl sv tr uk vi".split()
VOCAL_LANGS = "ar az bg bn ca cs da de el en es fa fi fr he hi hr ht hu id is it ja ko la lt ms ne nl no pa pl pt ro ru sa sk sr sv sw ta te th tl tr uk ur vi yue zh".split()
VOICES = [
    Path(name).stem for name in ENGINES["supertonic"]["files"] if name.startswith("voice_styles/")
]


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
        sub = commands.add_parser(name, help=description, description=description, epilog=example)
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

    tts = command(
        "tts",
        "내레이션 생성 (한국어 F2 기본)",
        'tiger-audio tts "안녕하세요" -o voice.wav  '
        + DISCLOSURE
        + " 사용 시 합성 사실을 표시하세요.",
    )
    source = tts.add_mutually_exclusive_group(required=True)
    source.add_argument("text", nargs="?", help="읽을 문장")
    source.add_argument("--file", type=Path, help="UTF-8 대본")
    tts.add_argument(
        "--split",
        action="store_true",
        help="--file의 빈 줄을 건너뛰고 한 줄에 WAV 하나씩 저장합니다.",
    )
    tts.add_argument("--voice", choices=VOICES, default="F2", help="화자 (기본 F2)")
    tts.add_argument("--lang", choices=TTS_LANGS, default="ko", help="읽을 언어 (기본 ko)")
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
    music.add_argument("--duration", required=True, type=int, help="길이 (8~120초)")
    music.add_argument("--bpm", type=int, help="분당 박자 수 (20~300)")
    music.add_argument("--seed", type=int, help="난수 시드 (0~4294967295)")
    command("doctor", "설치와 파일 무결성 확인", "tiger-audio doctor --json")
    return app


def read_text(path):
    try:
        return path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        invalid(f"{path} 파일을 읽지 못했습니다 ({exc}).")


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
        if not 8 <= args.duration <= 120:
            invalid("--duration 범위는 8~120초입니다.")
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


def inspect_engine(name):
    rt = Runtime(name)
    spec = rt.spec
    result = {
        "revision": spec["revision"],
        "runtime": str(rt.path),
        "backend": rt.backend,
        "python": spec["python"],
    }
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
        if name == "ace-step":
            if not rt.binary_ready("ace-synth"):
                missing.append("ace-synth")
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
        if name == "supertonic":
            for key, asset in spec["runtime"].items():
                if not valid(rt.path / key, asset):
                    missing.append(key)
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
