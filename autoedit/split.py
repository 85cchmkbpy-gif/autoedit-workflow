"""功能二：长视频自动切片（按时长 / 按场景）。"""
from __future__ import annotations

import re
from pathlib import Path

from .utils import ensure_dir, log, probe_duration, run_command

_TIME_RE = re.compile(r"pts_time:([\d.]+)")


def detect_scene_times(input_path: str | Path, threshold: float = 0.4) -> list[float]:
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(input_path),
        "-vf", f"select='gt(scene,{threshold})',showinfo", "-f", "null", "-",
    ]
    result = run_command(cmd)
    times = [float(x) for x in _TIME_RE.findall(result.stderr or "")]
    log(f"检测到 {len(times)} 个场景切换点")
    return times


def split_by_duration(
    input_path: str | Path,
    output_dir: str | Path,
    duration: float = 60,
    *,
    accurate: bool = False,
    ext: str = "mp4",
) -> list[Path]:
    out_dir = ensure_dir(output_dir)
    pattern = str(out_dir / f"part_%03d.{ext}")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_path),
    ]
    if accurate:
        cmd += [
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
        ]
    else:
        cmd += ["-c", "copy"]
    cmd += [
        "-f", "segment", "-segment_time", str(duration),
        "-reset_timestamps", "1", pattern,
    ]
    run_command(cmd)
    outputs = sorted(out_dir.glob(f"part_*.{ext}"))
    log(f"按时长切片完成，共 {len(outputs)} 段")
    return outputs


def split_by_scene(
    input_path: str | Path,
    output_dir: str | Path,
    threshold: float = 0.4,
    *,
    min_gap: float = 2.0,
    ext: str = "mp4",
) -> list[Path]:
    out_dir = ensure_dir(output_dir)
    times = detect_scene_times(input_path, threshold)
    total = probe_duration(input_path)
    boundaries = [0.0] + [t for t in times if t > min_gap] + [total]
    outputs: list[Path] = []
    for i in range(len(boundaries) - 1):
        start, end = boundaries[i], boundaries[i + 1]
        if end - start < 1.0:
            continue
        out = out_dir / f"scene_{i + 1:03d}.{ext}"
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-i", str(input_path), "-t", f"{end - start:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out),
        ]
        run_command(cmd)
        outputs.append(out)
    log(f"按场景切片完成，共 {len(outputs)} 段")
    return outputs


def process(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    mode: str = "duration",
    duration: float = 60,
    threshold: float = 0.4,
    accurate: bool = False,
) -> list[Path]:
    if mode == "scene":
        return split_by_scene(input_path, output_dir, threshold=threshold)
    if mode == "duration":
        return split_by_duration(input_path, output_dir, duration=duration, accurate=accurate)
    raise ValueError(f"未知切片模式: {mode}（可选 duration / scene）")
