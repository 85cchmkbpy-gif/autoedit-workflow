"""通用工具函数。"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".avi", ".flv", ".webm", ".m4v", ".wmv", ".ts"}


def log(message: str) -> None:
    print(f"[autoedit] {message}", flush=True)


def die(message: str) -> None:
    print(f"[autoedit] ERROR: {message}", file=sys.stderr, flush=True)
    sys.exit(1)


def check_ffmpeg() -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        die("未找到 ffmpeg/ffprobe，请先安装（GitHub Actions 中会自动安装）")


def run_command(cmd: list[str], *, capture: bool = True, check: bool = True) -> subprocess.CompletedProcess:
    log("$ " + " ".join(cmd))
    try:
        return subprocess.run(
            cmd,
            check=check,
            text=True,
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.PIPE if capture else None,
        )
    except FileNotFoundError as exc:
        die(f"命令不存在: {exc}")
    except subprocess.CalledProcessError as exc:
        print(exc.stderr or "", file=sys.stderr)
        die(f"命令执行失败（退出码 {exc.returncode}）")


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def is_video(path: str | Path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTS


def iter_videos(path: str | Path, *, recursive: bool = True) -> list[Path]:
    """接受单个视频文件或一个目录，返回视频文件列表。"""
    p = Path(path)
    if p.is_file():
        return [p] if is_video(p) else []
    if not p.exists():
        return []
    globber = p.rglob if recursive else p.glob
    return sorted(f for f in globber("*") if f.is_file() and is_video(f))


def probe_duration(path: str | Path) -> float:
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    result = run_command(cmd)
    try:
        return float(result.stdout.strip())
    except (ValueError, AttributeError):
        die(f"无法读取视频时长: {path}")


def human_time(seconds: float) -> str:
    return f"{seconds:.2f}s"
