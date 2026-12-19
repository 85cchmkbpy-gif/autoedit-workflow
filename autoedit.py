#!/usr/bin/env python3
"""自动剪辑工作流 - 命令行入口。

用法示例：
    python autoedit.py --source input --output output all
    python autoedit.py silence --source video.mp4 --noise -35dB
    python autoedit.py split --mode scene --threshold 0.5
    python autoedit.py transcode --preset mobile
    python autoedit.py subtitle --model small --language zh --burn
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from autoedit import silence as m_silence
from autoedit import split as m_split
from autoedit import subtitle as m_subtitle
from autoedit import transcode as m_transcode
from autoedit.utils import check_ffmpeg, iter_videos, log


def pick(arg, cfg: dict, key: str, default):
    """命令行参数优先，其次配置文件，最后默认值。"""
    return arg if arg is not None else cfg.get(key, default)


def load_config(path: str | Path) -> dict:
    p = Path(path)
    if not p.exists():
        return {}
    with p.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def add_common_args(parser, *, suppress: bool = False) -> None:
    """公共参数支持放在子命令前或后；子命令处的值优先。"""
    parser.add_argument("--config", default=("config.yaml" if not suppress else argparse.SUPPRESS), help="配置文件路径")
    parser.add_argument("--source", default=("input" if not suppress else argparse.SUPPRESS), help="输入视频文件或目录")
    parser.add_argument("--output", default=("output" if not suppress else argparse.SUPPRESS), help="输出目录")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="自动剪辑工作流：去静音 / 切片 / 转码 / 字幕"
    )
    add_common_args(parser)
    sub = parser.add_subparsers(dest="command")

    # 每个子命令也接受公共参数，便于 `all --source ...` 这类写法
    p_silence = sub.add_parser("silence", help="去静音并按语音段切片")
    add_common_args(p_silence, suppress=True)
    p_silence.add_argument("--noise", default=None, help="静音判定阈值，如 -30dB")
    p_silence.add_argument("--min-duration", type=float, default=None, help="最短静音时长（秒）")
    p_silence.add_argument("--padding", type=float, default=None, help="切片前后保留余量（秒）")
    p_silence.add_argument("--merge", action="store_true", default=None, help="把有效片段合并为一条")

    p_split = sub.add_parser("split", help="长视频切片")
    add_common_args(p_split, suppress=True)
    p_split.add_argument("--mode", choices=["duration", "scene"], default=None)
    p_split.add_argument("--duration", type=float, default=None, help="每段时长（秒）")
    p_split.add_argument("--threshold", type=float, default=None, help="场景切换阈值")
    p_split.add_argument("--accurate", action="store_true", default=None, help="精确切片（重编码）")

    p_trans = sub.add_parser("transcode", help="批量转码压缩")
    add_common_args(p_trans, suppress=True)
    p_trans.add_argument("--preset", choices=list(m_transcode.PRESETS), default=None)

    p_sub = sub.add_parser("subtitle", help="语音识别字幕")
    add_common_args(p_sub, suppress=True)
    p_sub.add_argument("--model", default=None, help="whisper 模型大小")
    p_sub.add_argument("--language", default=None, help="语言代码，如 zh / en")
    p_sub.add_argument("--burn", action="store_true", default=None, help="烧录字幕进画面")

    p_all = sub.add_parser("all", help="按 config.yaml 中启用的功能全部执行")
    add_common_args(p_all, suppress=True)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    check_ffmpeg()
    cfg = load_config(args.config)
    command = args.command or "all"

    videos = iter_videos(args.source)
    if not videos:
        log(f"未在 {args.source} 找到视频，退出")
        return 0

    for video in videos:
        out_root = Path(args.output) / video.stem
        log(f"=== 处理 {video.name} ===")

        if command == "silence" or (
            command == "all" and cfg.get("silence", {}).get("enabled", True)
        ):
            c = cfg.get("silence", {})
            m_silence.process(
                video, out_root / "silence",
                noise=pick(getattr(args, "noise", None), c, "noise", "-30dB"),
                min_duration=pick(getattr(args, "min_duration", None), c, "min_duration", 0.5),
                padding=pick(getattr(args, "padding", None), c, "padding", 0.2),
                merge=bool(pick(getattr(args, "merge", None), c, "merge", False)),
                min_clip=c.get("min_clip", 1.0),
            )

        if command == "split" or (
            command == "all" and cfg.get("split", {}).get("enabled", True)
        ):
            c = cfg.get("split", {})
            m_split.process(
                video, out_root / "split",
                mode=pick(getattr(args, "mode", None), c, "mode", "duration"),
                duration=pick(getattr(args, "duration", None), c, "duration", 60),
                threshold=pick(getattr(args, "threshold", None), c, "threshold", 0.4),
                accurate=bool(getattr(args, "accurate", False) or c.get("accurate", False)),
            )

        if command == "transcode" or (
            command == "all" and cfg.get("transcode", {}).get("enabled", True)
        ):
            c = cfg.get("transcode", {})
            m_transcode.process(
                video, out_root / "transcode",
                preset=pick(getattr(args, "preset", None), c, "preset", "web"),
            )

        if command == "subtitle" or (
            command == "all" and cfg.get("subtitle", {}).get("enabled", False)
        ):
            c = cfg.get("subtitle", {})
            m_subtitle.process(
                video, out_root / "subtitle",
                model_size=pick(getattr(args, "model", None), c, "model", "base"),
                language=pick(getattr(args, "language", None), c, "language", None),
                burn_in=bool(getattr(args, "burn", False) or c.get("burn", False)),
            )

    log("全部处理完成")
    return 0


if __name__ == "__main__":
    sys.exit(main())
