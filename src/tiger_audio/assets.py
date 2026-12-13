"""Verified, resumable downloads. The caller holds the engine lock."""

import hashlib
import http.client
import shutil
import sys
import time
import urllib.error
import urllib.request


class Failure(Exception):
    def __init__(self, message, hint, code=3, alternatives=None):
        super().__init__(message)
        self.code = code
        self.info = {"code": code, "message": message, "hint": hint}
        if alternatives:
            self.info["alternatives"] = alternatives[:3]


def progress(message):
    print(message, file=sys.stderr, flush=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def valid(path, asset):
    return (
        not path.is_symlink()
        and path.is_file()
        and path.stat().st_size == asset["bytes"]
        and digest(path) == asset["sha256"]
    )


def transfer(asset, part, label):
    total = asset["bytes"]
    offset = part.stat().st_size if part.exists() else 0
    if offset == total:
        return
    request = urllib.request.Request(asset["url"], headers={"Accept-Encoding": "identity"})
    if offset:
        request.add_header("Range", f"bytes={offset}-")
    with urllib.request.urlopen(request, timeout=45) as response:
        if response.status == 206:
            if not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                raise ValueError("이어받기 범위가 일치하지 않습니다.")
        elif response.status == 200:
            offset = 0
        else:
            raise ValueError(f"HTTP {response.status}")
        received = offset
        start = last = time.monotonic()
        with part.open("ab" if offset else "wb") as out:
            while chunk := response.read1(512 * 1024):
                received += len(chunk)
                if received > total:
                    raise ValueError("배포 파일이 예상 크기를 초과했습니다.")
                out.write(chunk)
                now = time.monotonic()
                if now - last >= (2 if sys.stderr.isatty() else 15):
                    rate = (received - offset) / (now - start)
                    message = (
                        f"{label}  {received / total:.0%}  {received / 1e6:.1f}/{total / 1e6:.1f} MB"
                        f"  {rate / 1e6:.1f} MB/s  약 {(total - received) / rate:.0f}초 남음"
                    )
                    if sys.stderr.isatty():
                        print("\r\033[K" + message, end="", file=sys.stderr, flush=True)
                    else:
                        progress(message)
                    last = now
        if received != total:
            raise ConnectionError(f"{received}/{total} bytes")


def fetch(asset, target, candidates=()):
    if valid(target, asset):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + "." + asset["sha256"][:12] + ".part")
    if part.is_symlink() or (part.exists() and (not part.is_file() or part.stat().st_nlink != 1)):
        raise Failure(f"사용할 수 없는 임시 파일입니다. {part}", "저장 경로를 확인하세요.")
    for candidate in candidates:
        if candidate.is_file() and candidate.stat().st_size == asset["bytes"]:
            if part.exists() and candidate.samefile(part):
                continue
            if digest(candidate) != asset["sha256"]:
                continue
            shutil.copyfile(candidate, part)
            if valid(part, asset):
                progress(f"기존 파일 재사용  {target.name}")
                part.replace(target)
                return
            part.unlink()
    label = target.name
    large = asset["bytes"] >= 1_000_000
    if large:
        action = "이어받기" if part.exists() else "다운로드"
        progress(f"{action}  {label}  {asset['bytes'] / 1e6:.1f} MB")
    if part.exists() and part.stat().st_size > asset["bytes"]:
        part.unlink()
    remaining = asset["bytes"] - (part.stat().st_size if part.exists() else 0)
    if shutil.disk_usage(target.parent).free < remaining:
        raise Failure(
            f"{label} 저장 공간이 부족합니다.", f"{remaining / 1e6:.1f} MB 이상 확보하세요."
        )
    for attempt in range(4):
        try:
            try:
                transfer(asset, part, label)
            finally:
                if sys.stderr.isatty():
                    print("\r\033[K", end="", file=sys.stderr, flush=True)
            if not valid(part, asset):
                raise ValueError("SHA-256 불일치")
            part.replace(target)
            if large and sys.stderr.isatty():
                progress(f"검증 완료  {label}")
            return
        except (OSError, http.client.HTTPException, ValueError) as exc:
            retry = True
            if isinstance(exc, urllib.error.HTTPError):
                retry = exc.code in (408, 416, 429) or exc.code >= 500
                if exc.code == 416:
                    part.unlink(missing_ok=True)
            elif isinstance(exc, ValueError):
                part.unlink(missing_ok=True)
            elif isinstance(exc, OSError) and exc.errno in (13, 28, 30):
                raise
            if attempt == 3 or not retry:
                raise Failure(
                    f"{label} 다운로드 실패 ({exc})",
                    "네트워크와 저장 공간을 확인하고 같은 명령을 다시 실행하세요.",
                ) from exc
            wait = 2**attempt
            progress(f"{label}  {wait}초 후 다시 시도합니다 ({attempt + 1}/3).")
            time.sleep(wait)
