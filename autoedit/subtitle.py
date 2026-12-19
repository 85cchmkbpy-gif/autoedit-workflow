"""功能四：语音识别生成字幕，可选烧录进视频（可选依赖 faster-whisper）。"""
from __future__ import annotations

from pathlib import Path

from .utils import ensure_dir, log, run_command


def srt_timestamp(seconds: float) -> str:
    millis = int(round(seconds * 1000))
    hours, millis = divmod(millis, 3_600_000)
    minutes, millis = divmod(millis, 60_000)
    secs, millis = divmod(millis, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def write_srt(segments, srt_path: Path) -> Path:
    lines: list[str] = []
    for i, seg in enumerate(segments, 1):
        lines.append(str(i))
        lines.append(f"{srt_timestamp(seg.start)} --> {srt_timestamp(seg.end)}")
        lines.append(seg.text.strip())
        lines.append("")
    srt_path.write_text("\n".join(lines), encoding="utf-8")
    log(f"字幕已写出: {srt_path}")
    return srt_path


def transcribe(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    model_size: str = "base",
    language: str | None = None,
    device: str = "cpu",
) -> Path:
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise RuntimeError(
            "字幕功能需要 faster-whisper，请先执行: pip install faster-whisper"
        )
    out_dir = ensure_dir(output_dir)
    log(f"加载语音模型 {model_size}（首次运行会下载模型）")
    model = WhisperModel(model_size, device=device, compute_type="int8")
    segments_iter, info = model.transcribe(str(input_path), language=language)
    segments = list(segments_iter)
    log(f"识别完成，共 {len(segments)} 条字幕，语言: {info.language}")
    srt = out_dir / f"{Path(input_path).stem}.srt"
    return write_srt(segments, srt)


def burn(input_path: str | Path, srt_path: str | Path, output_path: str | Path) -> Path:
    # ffmpeg 的 subtitles 过滤器需要转义盘符冒号；Linux 下无冒号，转义无害。
    srt = str(srt_path).replace("\\", "/").replace(":", "\\:")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(input_path),
        "-vf", f"subtitles='{srt}'",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output_path),
    ]
    run_command(cmd)
    log(f"字幕已烧录: {Path(output_path).name}")
    return Path(output_path)


def process(
    input_path: str | Path,
    output_dir: str | Path,
    *,
    model_size: str = "base",
    language: str | None = None,
    burn_in: bool = False,
) -> tuple[Path, Path | None]:
    srt = transcribe(input_path, output_dir, model_size=model_size, language=language)
    if burn_in:
        target = Path(output_dir) / f"{Path(input_path).stem}_subbed.mp4"
        burned = burn(input_path, srt, target)
        return srt, burned
    return srt, None
