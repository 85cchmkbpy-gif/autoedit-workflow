"""功能一：检测并去除静音段，可按语音区间切成多条短片。"""
from __future__ import annotations

import re
from pathlib import Path

from .utils import ensure_dir, human_time, log, probe_duration, run_command

_START_RE = re.compile(r"silence_start:\s*([\d.]+)")
_END_RE = re.compile(r"silence_end:\s*([\d.]+)")


def detect_silence(
    input_path: str | Path, *, noise: str = "-30dB", min_duration: float = 0.5
) -> list[tuple[float, float]]:
    """返回静音区间列表 [(start, end), ...]。"""
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(input_path),
        "-af", f"silencedetect=noise={noise}:d={min_duration}",
        "-f", "null", "-",
    ]
    result = run_command(cmd)
    stderr = result.stderr or ""
    starts = [float(x) for x in _START_RE.findall(stderr)]
    ends = [float(x) for x in _END_RE.findall(stderr)]
    if not starts:
        log("未检测到静音段")
        return []
    total = probe_duration(input_path)
    ranges: list[tuple[float, float]] = []
    for i, start in enumerate(starts):
        end = ends[i] if i < len(ends) else total
        if end > start:
            ranges.append((start, end))
    log(f"检测到 {len(ranges)} 段静音")
    return ranges


def keep_ranges(
    duration: float,
    silence: list[tuple[float, float]],
    *,
    padding: float = 0.2,
    min_clip: float = 1.0,
) -> list[tuple[float, float]]:
    """由静音区间反推需要保留的语音区间。"""
    kept: list[tuple[float, float]] = []
    cursor = 0.0
    for start, end in silence:
        seg_start = max(0.0, cursor)
        seg_end = max(seg_start, start - padding)
        if seg_end - seg_start >= min_clip:
            kept.append((seg_start, seg_end))
        cursor = max(cursor, end + padding)
    tail = max(cursor, duration - padding)
    if duration - tail >= min_clip:
        kept.append((tail, duration))
    return kept


def cut_ranges(
    input_path: str | Path,
    ranges: list[tuple[float, float]],
    output_dir: str | Path,
    *,
    merge: bool = False,
    ext: str = "mp4",
) -> list[Path]:
    out_dir = ensure_dir(output_dir)
    outputs: list[Path] = []
    for idx, (start, end) in enumerate(ranges, 1):
        out = out_dir / f"clip_{idx:03d}.{ext}"
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{start:.3f}", "-i", str(input_path),
            "-t", f"{end - start:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", str(out),
        ]
        run_command(cmd)
        outputs.append(out)
        log(f"切片 {idx}: {human_time(start)} -> {human_time(end)}  {out.name}")
    if merge and outputs:
        merged = out_dir / f"merged.{ext}"
        list_file = out_dir / "_concat.txt"
        list_file.write_text(
            "".join(f"file '{p.name}'\n" for p in outputs), encoding="utf-8"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "concat", "-safe", "0", "-i", str(list_file),
            "-c", "copy", "-movflags", "+faststart", str(merged),
        ]
        run_command(cmd)
        log(f"已合并为 {merged.name}")
    return outputs


def process(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    noise: str = "-30dB",
    min_duration: float = 0.5,
    padding: float = 0.2,
    merge: bool = False,
    min_clip: float = 1.0,
) -> list[Path]:
    duration = probe_duration(input_path)
    silence = detect_silence(input_path, noise=noise, min_duration=min_duration)
    if not silence:
        log("无静音段，输出原视频副本")
        out_dir = ensure_dir(output_dir)
        target = out_dir / f"{Path(input_path).stem}_full.mp4"
        run_command([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(input_path), "-c", "copy", str(target),
        ])
        return [target]
    ranges = keep_ranges(duration, silence, padding=padding, min_clip=min_clip)
    log(f"保留 {len(ranges)} 段有效语音")
    return cut_ranges(input_path, ranges, output_dir, merge=merge)
