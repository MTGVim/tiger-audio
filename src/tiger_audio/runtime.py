"""Engine-specific installations live outside the CLI environment."""

import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import shutil
import subprocess
import tarfile
import tempfile

from .assets import Failure, digest, fetch, progress

ENGINES = json.loads(Path(__file__).with_name("engines.json").read_text())
PLANNER = "acestep-5Hz-lm-0.6B-Q8_0.gguf"
SYNTH = "acestep-v15-turbo-Q4_K_M.gguf"
BASE_LM = "VoxCPM2-BaseLM-Q4_K-protected.gguf"
ACOUSTIC = "VoxCPM2-Acoustic-Q8.gguf"
# Engines compiled from source, with the executable every request needs.
BINARIES = {"ace-step": "ace-synth", "voxcpm2": "voxcpm2-cli"}
# Only these settings identify an installed runtime. Dates and notes must not trigger a rebuild.
RUNTIME_KEYS = ("revision", "ggml", "python", "wheels", "runtime")
COMMON_FLAGS = [
    "-DCMAKE_BUILD_TYPE=Release",
    "-DBUILD_SHARED_LIBS=OFF",
]
METAL_FLAGS = [
    "-DGGML_METAL=ON",
    "-DGGML_METAL_EMBED_LIBRARY=ON",
]
CPU_FLAGS = [
    "-DGGML_CPU=ON",
    "-DGGML_NATIVE=ON",
    "-DGGML_METAL=OFF",
    "-DGGML_CUDA=OFF",
    "-DCMAKE_SKIP_RPATH=ON",
]
VOXCPM_FLAGS = [
    "-DLLAMA_BUILD_TESTS=OFF",
    "-DLLAMA_BUILD_EXAMPLES=OFF",
    "-DLLAMA_BUILD_SERVER=OFF",
    "-DLLAMA_BUILD_APP=OFF",
    "-DLLAMA_BUILD_UI=OFF",
    "-DLLAMA_OPENSSL=OFF",
]
PLATFORMS = "macOS Apple Silicon 또는 Linux x86_64 (glibc 2.28 이상)"
# The pinned CLI ignores request.peak_clip and clips the top 0.001% by default.
# Normalize to the absolute peak with 1 dB of headroom before writing PCM.
PEAK_PATCH = {
    "double pct = 1.0 - (double) peak_clip / 1000000.0;": "double pct = 1.0;",
    "float gain = 1.0f / ref;": "float gain = 0.89125094f / ref;",
}


def patch_peak(source):
    header = source / "src/audio-io.h"
    text = header.read_text()
    for old, new in PEAK_PATCH.items():
        if text.count(old) != 1:
            raise Failure("ACE-Step 음량 설정을 적용할 수 없습니다.", "소스 버전을 확인하세요.")
        text = text.replace(old, new)
    header.write_text(text)


def supported():
    if platform.system() == "Darwin":
        return platform.machine() == "arm64"
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        return False
    library, version = platform.libc_ver()
    parts = version.split(".")[:2]
    return (
        library == "glibc"
        and len(parts) == 2
        and all(part.isdigit() for part in parts)
        and tuple(map(int, parts)) >= (2, 28)
    )


def available_memory():
    """Bytes that can be used without heavy swapping."""
    # ponytail: ignores container memory limits; read cgroup memory.max if that matters.
    try:
        if platform.system() == "Linux":
            for line in Path("/proc/meminfo").read_text().splitlines():
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
        else:
            total, free_percent = subprocess.check_output(
                ["/usr/sbin/sysctl", "-n", "hw.memsize", "kern.memorystatus_level"], text=True
            ).split()
            return int(total) * int(free_percent) // 100
    except (OSError, ValueError, subprocess.CalledProcessError):
        pass
    return None


def check_memory(name):
    """Stop before downloading a model that cannot run, and offer Supertonic if it can."""
    available = available_memory()
    needed = ENGINES[name]["memory_bytes"]
    if available is None or available >= needed:
        return
    message = (
        f"{name}에 필요한 메모리가 부족합니다. "
        f"필요 {needed / 1e9:.1f} GB, 현재 사용 가능 {available / 1e9:.1f} GB"
    )
    if available >= ENGINES["supertonic"]["memory_bytes"]:
        raise Failure(
            message,
            "다른 앱을 닫고 다시 실행하거나, 메모리를 적게 쓰는 Supertonic으로 만드세요.",
            alternatives=["--engine supertonic --voice F2", "--engine supertonic --voice M2"],
        )
    raise Failure(message, "다른 앱을 닫아 메모리를 확보한 뒤 다시 실행하세요.")


def run(args, *, env=None, cwd=None, timeout=900, stage="설치", code=3, stdin=None):
    with tempfile.TemporaryFile() as logs:
        try:
            with subprocess.Popen(
                args,
                env=env,
                cwd=cwd,
                stdin=subprocess.PIPE if stdin else subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=logs,
                text=True,
                encoding="utf-8",
                errors="replace",
            ) as proc:
                elapsed = 0
                while True:
                    try:
                        out, _ = proc.communicate(stdin if not elapsed else None, timeout=15)
                        break
                    except subprocess.TimeoutExpired:
                        elapsed += 15
                        if elapsed >= timeout:
                            proc.kill()
                            raise Failure(
                                f"{stage} 제한 시간 초과",
                                "입력 크기와 시스템 상태를 확인하세요.",
                                code,
                            )
                        progress(f"{stage} 진행 중  {elapsed}초 경과")
                    except BaseException:
                        proc.kill()
                        raise
        except OSError as exc:
            raise Failure(
                f"{stage} 실행 실패 ({exc})", "실행 파일과 권한을 확인하세요.", code
            ) from exc
        if proc.returncode:
            if proc.returncode == -signal.SIGKILL:
                raise Failure(
                    f"{stage} 프로세스가 강제 종료됐습니다 (SIGKILL).",
                    "시스템 로그와 메모리 한도를 확인하고 다른 작업을 줄인 뒤 다시 실행하세요.",
                    code,
                )
            logs.seek(max(0, logs.tell() - 2500))
            detail = logs.read().decode(errors="replace").strip() or out.strip()
            raise Failure(
                f"{stage} 실패 ({proc.returncode})  {detail[-600:]}",
                "입력과 설치 상태를 확인하세요. tiger-audio doctor",
                code,
            )
        return out


def home():
    return Path(os.environ.get("TIGER_AUDIO_HOME") or "~/.tigeraudio").expanduser().resolve()


class Runtime:
    def __init__(self, name):
        self.name = name
        self.spec = ENGINES[name].copy()
        linux_wheels = self.spec.pop("linux_wheels")
        linux = platform.system() == "Linux"
        if linux:
            self.spec["wheels"] = self.spec["wheels"] | linux_wheels
        self.backend = "metal" if name in BINARIES and platform.system() == "Darwin" else "cpu"
        self.flags = COMMON_FLAGS + (METAL_FLAGS if self.backend == "metal" else CPU_FLAGS)
        self.root = home()
        self.cache = self.root / "cache"
        self.models = self.root / "models" / name / self.spec.get("model", "")
        if name == "voxcpm2":
            self.flags = self.flags + VOXCPM_FLAGS
        config = {k: self.spec[k] for k in RUNTIME_KEYS if k in self.spec}
        if name in BINARIES:
            config["flags"] = self.flags
        if name == "ace-step":
            config["peak_patch"] = PEAK_PATCH
        key = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[:16]
        self.path = self.root / "runtimes" / name / (platform.machine() + "-" + key)
        self.python = self.path / "venv/bin/python"
        self.env = dict(
            os.environ,
            UV_CACHE_DIR=str(self.cache / "uv"),
            UV_PYTHON_INSTALL_DIR=str(self.root / "runtimes/python"),
            UV_PYTHON_BIN_DIR=str(self.root / "runtimes/bin"),
            UV_NO_PROGRESS="1",
            NUMBA_CACHE_DIR=str(self.cache / "numba"),
            OMP_NUM_THREADS="2",
            OPENBLAS_NUM_THREADS="1",
        )

    def required(self, voice=None, vocal=False):
        for name, asset in self.spec.get("files", {}).items():
            if name.startswith("voice_styles/") and name != f"voice_styles/{voice}.json":
                continue
            if name == PLANNER and not vocal:
                continue
            yield name, asset

    def ensure_models(self, voice, vocal):
        source = os.environ.get("TIGER_AUDIO_MODEL_SOURCE")
        required = list(self.required(voice, vocal))
        missing = sum(
            asset["bytes"] for name, asset in required if not (self.models / name).is_file()
        )
        if missing:
            progress(f"{self.name}  모델·프리셋 준비  {missing / 1e6:.1f} MB")
        for name, asset in required:
            candidates = []
            if source:
                candidates.append(Path(source).expanduser() / name)
            if self.models.parent.is_dir():
                candidates.extend(
                    p / name
                    for p in self.models.parent.iterdir()
                    if p != self.models and p.is_dir()
                )
            fetch(asset, self.models / name, candidates)

    def python_ready(self):
        if not self.python.is_file() or not (self.path / "ready").is_file():
            return False
        pins = list(self.spec["wheels"])
        if self.name == "earshot":
            pins.append("earshot==1.0.0")
        check = """
import sys
from importlib.metadata import version
if sys.version.split()[0] != sys.argv[1]:
    sys.exit(1)
for pin in sys.argv[2:]:
    package, expected = pin.split('==')
    if version(package) != expected:
        sys.exit(1)
"""
        try:
            run(
                [self.python, "-IB", "-c", check, self.spec["python"], *pins],
                env=self.env,
                timeout=30,
            )
        except Failure:
            return False
        return True

    def setup_python(self):
        if self.python_ready():
            return
        if not shutil.which("uv"):
            raise Failure("uv를 찾을 수 없습니다.", "uv를 설치하고 PATH를 확인하세요.")
        progress(f"{self.name}  Python {self.spec['python']} 실행 환경 준비")
        uv = ["uv", "--no-config"]
        (self.path / "ready").unlink(missing_ok=True)
        run(
            [
                *uv,
                "venv",
                "--allow-existing",
                "--managed-python",
                "--python",
                self.spec["python"],
                self.path / "venv",
            ],
            env=self.env,
            stage="Python 설치",
        )
        wheels = []
        for asset in self.spec["wheels"].values():
            path = self.cache / "wheels" / self.name / asset["sha256"] / asset["url"].split("/")[-1]
            fetch(asset, path)
            wheels.append(path)
        install = [
            *uv,
            "pip",
            "install",
            "--offline",
            "--no-deps",
            "--reinstall",
            "--python",
            self.python,
        ]
        run([*install, *wheels], env=self.env, stage="의존성 설치")
        if self.name == "earshot":
            src = self.path / "earshot.tar.gz"
            fetch(self.spec["runtime"][src.name], src)
            run([*install, "--no-build-isolation", src], env=self.env, stage="Earshot 설치")
        imports = {
            "supertonic": "onnxruntime, numpy, soundfile",
            "pulip": "onnxruntime, numpy",
            "earshot": "earshot, scipy, numba, soxr, soundfile",
            "ace-step": "cmake",
            "voxcpm2": "cmake",
        }
        run(
            [self.python, "-IB", "-c", "import " + imports[self.name]],
            env=self.env,
            stage="런타임 검사",
        )
        (self.path / "ready").touch()

    def binary_ready(self, name):
        exe = self.path / name
        receipt = self.path / (name + ".sha256")
        return (
            exe.is_file()
            and not exe.is_symlink()
            and os.access(exe, os.X_OK)
            and receipt.is_file()
            and receipt.read_bytes().strip() == digest(exe).encode()
        )

    def build(self, vocal):
        targets = [BINARIES[self.name]]
        if vocal:
            targets.append("ace-lm")
        missing = [name for name in targets if not self.binary_ready(name)]
        if not missing:
            return
        label = "Metal" if self.backend == "metal" else "CPU"
        if self.backend == "metal" and (
            not shutil.which("xcrun")
            or subprocess.run(
                ["xcrun", "--show-sdk-path"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            ).returncode
        ):
            raise Failure(
                "macOS SDK가 필요합니다.", "xcode-select --install 실행 후 다시 시도하세요."
            )
        compilers = []
        if self.backend == "cpu":
            # Prefer the system toolchain over unrelated cc wrappers on PATH.
            cc = shutil.which("cc", path=os.defpath) or shutil.which("cc")
            cxx = shutil.which("c++", path=os.defpath) or shutil.which("c++")
            if not (cc and cxx and shutil.which("make")):
                raise Failure(
                    f"{self.name} 엔진을 빌드하려면 C/C++ 컴파일러와 make가 필요합니다.",
                    "Debian 또는 Ubuntu에서는 build-essential을 설치한 뒤 다시 실행하세요.",
                )
            compilers = [f"-DCMAKE_C_COMPILER={cc}", f"-DCMAKE_CXX_COMPILER={cxx}"]
        self.setup_python()
        progress(f"{label} 빌드 준비  " + ", ".join(missing))
        cmake = self.path / "venv/bin/cmake"
        with tempfile.TemporaryDirectory(dir=self.cache) as tmp:
            work = Path(tmp)
            for name, asset in self.spec["runtime"].items():
                archive = self.cache / asset["sha256"] / name
                fetch(asset, archive)
                with tarfile.open(archive) as tar:
                    tar.extractall(work, filter="data")
            if self.name == "ace-step":
                source = work / ("acestep.cpp-" + self.spec["revision"])
                patch_peak(source)
                ggml = work / ("ggml-" + self.spec["ggml"])
                options = [f"-DGGML_SOURCE_DIR={ggml}"]
            else:
                source = work / ("llama.cpp-omni-" + self.spec["revision"])
                options = []
            build = work / "build"
            run(
                [
                    cmake,
                    "-S",
                    source,
                    "-B",
                    build,
                    *self.flags,
                    *compilers,
                    *options,
                ],
                env=self.env,
                stage=f"{label} 빌드 설정",
            )
            run(
                [
                    cmake,
                    "--build",
                    build,
                    "--parallel",
                    "4" if self.backend == "metal" else "2",
                    "--target",
                    *missing,
                ],
                env=self.env,
                stage=f"{label} 빌드",
            )
            shutil.copyfile(source / "LICENSE", self.path / "LICENSE")
            if self.name == "ace-step":
                shutil.copyfile(ggml / "LICENSE", self.path / "GGML-LICENSE")
            for name in missing:
                binary = build / name if self.name == "ace-step" else build / "bin" / name
                sha = digest(binary)
                binary.replace(self.path / name)
                (self.path / (name + ".sha256")).write_text(sha)

    def prepare(self, voice=None, vocal=False):
        if not supported():
            raise Failure(
                f"지원 환경은 {PLATFORMS}입니다.", "운영체제와 CPU 아키텍처를 확인하세요."
            )
        import fcntl

        self.cache.mkdir(parents=True, exist_ok=True)
        with (self.cache / (self.name + ".lock")).open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                progress(f"{self.name}  다른 설치가 끝나기를 기다립니다.")
                fcntl.flock(lock, fcntl.LOCK_EX)
            self.path.mkdir(parents=True, exist_ok=True)
            if self.name in BINARIES:
                self.build(vocal)
            else:
                self.setup_python()
                if self.name in ("supertonic", "pulip"):
                    for name, asset in self.spec["runtime"].items():
                        fetch(asset, self.path / name)
            self.ensure_models(voice, vocal)
