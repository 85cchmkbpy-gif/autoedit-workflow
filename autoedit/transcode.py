"""功能三：批量转码压缩与尺寸适配。"""
from __future__ import annotations

from pathlib import Path

from .utils import ensure_dir, iter_videos, log, run_command

PRESETS = {
    "mobile": {"scale": "scale=-2:720", "crf": "28", "preset": "veryfast", "audio": "96k"},
    "web": {"scale": "scale=-2:1080", "crf": "23", "preset": "medium", "audio": "128k"},
    "archive": {"scale": "scale=-2:1080", "crf": "18", "preset": "slow", "audio": "192k"},
}


def transcode_one(
    input_path: str | Path,
    output_path: str | Path,
    *,
    preset: str = "web",
) -> Path:
    cfg = PRESETS.get(preset)
    if cfg is None:
        raise ValueError(f"未知预设: {preset}，可选 {list(PRESETS)}")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_path),
        "-vf", cfg["scale"],
        "-c:v", "libx264", "-preset", cfg["preset"], "-crf", cfg["crf"],
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", cfg["audio"],
        "-movflags", "+faststart", str(output_path),
    ]
    run_command(cmd)
    log(f"转码完成: {Path(input_path).name} -> {Path(output_path).name}")
    return Path(output_path)


def process(
    source: str | Path,
    output_dir: str | Path,
    *,
    preset: str = "web",
    ext: str = "mp4",
    recursive: bool = True,
) -> list[Path]:
    out_dir = ensure_dir(output_dir)
    videos = iter_videos(source, recursive=recursive)
    if not videos:
        log(f"未在 {source} 找到视频文件")
        return []
    outputs = []
    for video in videos:
        target = out_dir / f"{video.stem}_{preset}.{ext}"
        outputs.append(transcode_one(video, target, preset=preset))
    log(f"批量转码完成，共 {len(outputs)} 个文件")
    return outputs
