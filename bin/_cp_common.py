"""Shared compiler, runner, and repository helpers for comp-prog CLI tools."""

from __future__ import annotations

import glob as glob_mod
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


USE_COLOR_OUT = sys.stdout.isatty() and not bool(os.environ.get("NO_COLOR"))
USE_COLOR_ERR = sys.stderr.isatty() and not bool(os.environ.get("NO_COLOR"))
MAX_CAPTURE_BYTES = 16 * 1024 * 1024  # 16 MiB cap per stream


def color(text: str, code: str, *, stderr: bool = False) -> str:
    enabled = USE_COLOR_ERR if stderr else USE_COLOR_OUT
    if not enabled:
        return text
    return f"\033[{code}m{text}\033[0m"


def bold(text: str) -> str:
    return color(text, "1")


def green(text: str) -> str:
    return color(text, "32")


def red(text: str, *, stderr: bool = False) -> str:
    return color(text, "31", stderr=stderr)


def yellow(text: str) -> str:
    return color(text, "33")


def cyan(text: str) -> str:
    return color(text, "36")


def dim(text: str) -> str:
    return color(text, "2")


def find_repo_root() -> Path:
    env_root = os.environ.get("CP_ROOT")
    if env_root:
        p = Path(env_root).expanduser().resolve()
        if (p / "deps.json").is_file():
            return p
    return Path(__file__).resolve().parent.parent


def load_deps(repo_root: Path | None = None) -> dict:
    root = repo_root or find_repo_root()
    return json.loads((root / "deps.json").read_text(encoding="utf-8"))


def resolve_source(target: str) -> Path:
    p = Path(target)
    if p.is_file():
        return p.resolve()
    for ext in (".cc", ".cpp", ".cxx"):
        cand = Path(f"{target}{ext}")
        if cand.is_file():
            return cand.resolve()
    raise FileNotFoundError(f"Source file not found for '{target}' (tried .cc, .cpp, .cxx)")


def _find_versioned_binaries(prefix: str, extra_dirs: Iterable[Path] = ()) -> list[tuple[int, str]]:
    found: dict[str, int] = {}
    search_dirs: list[Path] = []
    for d in extra_dirs:
        if d.is_dir():
            search_dirs.append(d)
    for raw in os.environ.get("PATH", "").split(os.pathsep):
        if raw:
            p = Path(raw)
            if p.is_dir():
                search_dirs.append(p)
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
    for directory in search_dirs:
        try:
            entries = list(directory.iterdir())
        except OSError:
            continue
        for entry in entries:
            m = pattern.match(entry.name)
            if not m:
                continue
            if os.access(entry, os.X_OK) and not entry.is_dir():
                ver = int(m.group(1))
                resolved = str(entry)
                if resolved not in found:
                    found[resolved] = ver
    return sorted(((v, p) for p, v in found.items()), key=lambda x: x[0], reverse=True)


def detect_compiler(use_clang: bool = False, override: str | None = None) -> tuple[str, bool]:
    if override:
        is_clang = "clang" in Path(override).name.lower()
        return override, is_clang

    if not use_clang:
        env_cxx = os.environ.get("CP_CXX")
        if env_cxx:
            is_clang = "clang" in Path(env_cxx).name.lower()
            return env_cxx, is_clang

    if sys.platform == "darwin":
        if use_clang:
            brew_llvm_dirs = [
                Path("/opt/homebrew/opt/llvm/bin"),
                Path("/usr/local/opt/llvm/bin"),
                Path("/opt/homebrew/bin"),
            ]
            for _, path in _find_versioned_binaries("clang++", brew_llvm_dirs):
                return path, True
            for d in brew_llvm_dirs[:2]:
                cand = d / "clang++"
                if cand.is_file() and os.access(cand, os.X_OK):
                    return str(cand), True
            clang = shutil.which("clang++")
            if clang:
                return clang, True
            raise RuntimeError("No clang++ compiler found")

        gccs = _find_versioned_binaries("g++", [Path("/opt/homebrew/bin"), Path("/usr/local/bin")])
        if gccs:
            return gccs[0][1], False
        clang = shutil.which("clang++")
        if clang:
            return clang, True
        raise RuntimeError("No C++ compiler found (install Homebrew gcc or Xcode CLT)")

    # Linux and other POSIX systems
    if use_clang:
        clangs = _find_versioned_binaries("clang++")
        if clangs:
            return clangs[0][1], True
        clang = shutil.which("clang++")
        if clang:
            return clang, True
        raise RuntimeError("No clang++ compiler found")

    gccs = _find_versioned_binaries("g++")
    gpp = shutil.which("g++")
    if gccs and gpp:
        try:
            out = subprocess.check_output([gpp, "-dumpversion"], text=True, stderr=subprocess.DEVNULL).strip()
            default_major = int(out.split(".")[0])
        except Exception:
            default_major = 0
        if gccs[0][0] > default_major:
            return gccs[0][1], False
        return gpp, False
    if gpp:
        return gpp, False
    if gccs:
        return gccs[0][1], False
    clang = shutil.which("clang++")
    if clang:
        return clang, True
    raise RuntimeError("No C++ compiler found")


def _darwin_major_version() -> int:
    if sys.platform != "darwin":
        return 0
    try:
        return int(os.uname().release.split(".", 1)[0])
    except Exception:
        return 0


def _gcc_major_version(compiler: str) -> int | None:
    try:
        out = subprocess.check_output([compiler, "-dumpversion"], text=True, stderr=subprocess.DEVNULL).strip()
        return int(out.split(".", 1)[0])
    except Exception:
        return None


def build_compile_cmd(
    src: Path,
    out_bin: Path,
    *,
    compiler: str,
    is_clang: bool,
    fast: bool = False,
    std: str = "c++23",
    repo_root: Path | None = None,
    extra_flags: list[str] | None = None,
) -> list[str]:
    root = repo_root or find_repo_root()
    cmd = [
        compiler,
        f"-std={std}",
        "-O2",
        f"-I{root / 'templates'}",
    ]
    if not fast:
        san_flag = "-fsanitize=address,undefined"
        # GCC < 16 libasan deadlocks during init on macOS 26+ (darwin kernel >= 25).
        if not is_clang and _darwin_major_version() >= 25:
            major = _gcc_major_version(compiler)
            if major is not None and major < 16:
                san_flag = "-fsanitize=undefined"
        cmd.extend([
            "-Wall",
            "-Wextra",
            "-Wshadow",
            "-Wconversion",
            "-Wno-sign-conversion",
            "-DLOCAL",
            "-DNEAL_DEBUG",
            san_flag,
        ])
        if not (is_clang and sys.platform == "darwin"):
            cmd.append("-D_GLIBCXX_DEBUG")
    if extra_flags:
        cmd.extend(extra_flags)
    cmd.extend([src.name, "-o", str(out_bin)])
    return cmd


LOCAL_INCLUDE_RE = re.compile(rb'^\s*#\s*include\s*"([^"]+)"', re.MULTILINE)


def _hash_local_includes(src: Path, src_bytes: bytes, templates_dir: Path, hasher: "hashlib._Hash") -> None:
    seen: set[Path] = set()
    for match in LOCAL_INCLUDE_RE.finditer(src_bytes):
        rel = match.group(1).decode("utf-8", errors="ignore")
        for base in (src.parent, templates_dir):
            cand = (base / rel).resolve()
            if cand.is_file() and cand not in seen:
                seen.add(cand)
                hasher.update(b"\0inc\0" + str(cand).encode() + b"\0")
                hasher.update(cand.read_bytes())
                break


def compile_cached(
    src: Path,
    *,
    fast: bool = False,
    use_clang: bool = False,
    compiler_override: str | None = None,
    std: str = "c++23",
    force: bool = False,
    extra_flags: list[str] | None = None,
    repo_root: Path | None = None,
) -> tuple[Path, bool, float, str]:
    root = repo_root or find_repo_root()
    compiler, is_clang = detect_compiler(use_clang=use_clang, override=compiler_override)

    cache_dir = src.parent / ".cp_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    src_bytes = src.read_bytes()
    hasher = hashlib.sha256()
    hasher.update(compiler.encode())
    hasher.update(b"\0")
    hasher.update(std.encode())
    hasher.update(b"\0fast" if fast else b"\0debug")
    if extra_flags:
        for fl in extra_flags:
            hasher.update(b"\0" + fl.encode())
    hasher.update(b"\0")
    hasher.update(src_bytes)
    _hash_local_includes(src, src_bytes, root / "templates", hasher)

    digest = hasher.hexdigest()[:12]
    mode_tag = "fast" if fast else "dbg"
    comp_tag = re.sub(r"[^A-Za-z0-9._-]", "_", Path(compiler).name)
    out_bin = cache_dir / f"{src.stem}.{mode_tag}.{comp_tag}.{digest}"

    if out_bin.is_file() and not force:
        return out_bin, False, 0.0, compiler

    tmp_bin = cache_dir / f".{out_bin.name}.tmp.{os.getpid()}"
    cmd = build_compile_cmd(
        src,
        tmp_bin,
        compiler=compiler,
        is_clang=is_clang,
        fast=fast,
        std=std,
        repo_root=root,
        extra_flags=extra_flags,
    )
    t0 = time.perf_counter()
    try:
        res = subprocess.run(cmd, cwd=src.parent)
    except OSError as exc:
        if tmp_bin.exists():
            tmp_bin.unlink(missing_ok=True)
        raise RuntimeError(f"Failed to launch compiler '{compiler}': {exc}") from exc
    except BaseException:
        if tmp_bin.exists():
            tmp_bin.unlink(missing_ok=True)
        raise
    elapsed = time.perf_counter() - t0
    if res.returncode != 0:
        tmp_bin.unlink(missing_ok=True)
        raise RuntimeError(f"Compilation failed (exit {res.returncode})")

    tmp_bin.replace(out_bin)

    # Prune older cached builds for the same stem, mode, and compiler after success.
    escaped_prefix = glob_mod.escape(f"{src.stem}.{mode_tag}.{comp_tag}.")
    for stale in cache_dir.glob(f"{escaped_prefix}*"):
        if stale != out_bin:
            try:
                stale.unlink()
            except OSError:
                pass

    return out_bin, True, elapsed, compiler


@dataclass
class RunResult:
    returncode: int
    signal_num: int | None
    timed_out: bool
    wall_seconds: float
    peak_rss_kb: int
    stdout: str
    stderr: str


def _read_capped(file_obj, limit: int = MAX_CAPTURE_BYTES) -> str:
    file_obj.seek(0)
    data = file_obj.read(limit + 1)
    truncated = len(data) > limit
    if truncated:
        data = data[:limit]
    text = data.decode("utf-8", errors="replace")
    if truncated:
        text += f"\n... [output truncated at {limit // (1024 * 1024)} MiB]\n"
    return text


def run_with_metrics(
    cmd: list[str],
    *,
    stdin_bytes: bytes | None = None,
    timeout: float = 5.0,
    cwd: Path | None = None,
) -> RunResult:
    env = os.environ.copy()
    env.setdefault("ASAN_OPTIONS", "detect_leaks=0")

    with (
        tempfile.TemporaryFile() as in_f,
        tempfile.TemporaryFile() as out_f,
        tempfile.TemporaryFile() as err_f,
    ):
        if stdin_bytes is not None:
            in_f.write(stdin_bytes)
            in_f.seek(0)
            stdin_arg = in_f
        else:
            stdin_arg = subprocess.DEVNULL

        t0 = time.perf_counter()
        proc = subprocess.Popen(
            cmd,
            stdin=stdin_arg,
            stdout=out_f,
            stderr=err_f,
            cwd=str(cwd) if cwd else None,
            env=env,
            start_new_session=True,
        )

        lock = threading.Lock()
        reaped = False
        timed_out = False

        def _kill_group(mark_timeout: bool) -> None:
            nonlocal timed_out
            with lock:
                if reaped:
                    return
                if mark_timeout:
                    timed_out = True
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    pass

        timer = threading.Timer(timeout, _kill_group, args=(True,))
        timer.daemon = True
        timer.start()
        try:
            _, status, rusage = os.wait4(proc.pid, 0)
            with lock:
                reaped = True
        except BaseException:
            timer.cancel()
            _kill_group(False)
            try:
                os.wait4(proc.pid, 0)
            except ChildProcessError:
                pass
            with lock:
                reaped = True
            proc.returncode = -signal.SIGKILL
            raise
        finally:
            timer.cancel()
        wall = time.perf_counter() - t0

        if os.WIFEXITED(status):
            rc = os.WEXITSTATUS(status)
            sig_num = None
            proc.returncode = rc
            # Normal exit won the race against timeout timer; never misreport as TLE.
            timed_out = False
        elif os.WIFSIGNALED(status):
            sig_num = os.WTERMSIG(status)
            rc = -sig_num
            proc.returncode = rc
            if sig_num != signal.SIGKILL:
                timed_out = False
        else:
            rc = status
            sig_num = None
            proc.returncode = rc

        rss = int(rusage.ru_maxrss)
        if sys.platform == "darwin":
            rss //= 1024

        return RunResult(
            returncode=rc,
            signal_num=sig_num,
            timed_out=timed_out,
            wall_seconds=wall,
            peak_rss_kb=rss,
            stdout=_read_capped(out_f),
            stderr=_read_capped(err_f),
        )
