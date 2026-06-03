import argparse
import sys

from .config import load_config, validate_config
from .errors import ConfigError, DouyinObsidianError
from .workflow import import_doubao_response, prepare_doubao, run_once


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m douyin_obsidian")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("validate-config", help="校验配置")
    subparsers.add_parser("run-once", help="执行一轮收藏夹处理")
    subparsers.add_parser("retry-failed", help="重试失败队列中仍在收藏夹列表里的视频")
    subparsers.add_parser("prepare-doubao", help="生成待粘贴到豆包的提示词和转写文本")
    import_parser = subparsers.add_parser("import-doubao", help="导入豆包反馈并写入 Obsidian")
    import_parser.add_argument("--video-id", required=True, help="待回填的视频 ID")
    import_parser.add_argument("--response-file", required=True, help="豆包反馈 Markdown 文件路径")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        config = load_config(args.config)
        if args.command == "validate-config":
            validate_config(config, check_runtime=True)
            print("配置校验通过")
            return 0
        if args.command == "run-once":
            stats = run_once(config)
            print(format_stats(stats))
            return 0 if stats["failed"] == 0 else 2
        if args.command == "retry-failed":
            stats = run_once(config, retry_only=True)
            print(format_stats(stats))
            return 0 if stats["failed"] == 0 else 2
        if args.command == "prepare-doubao":
            stats = prepare_doubao(config)
            print(format_prepare_stats(stats))
            return 0 if stats["failed"] == 0 else 2
        if args.command == "import-doubao":
            note_path = import_doubao_response(config, args.video_id, config.resolve_path(args.response_file))
            print(f"写入笔记: {note_path}")
            return 0
        parser.error(f"未知命令: {args.command}")
        return 2
    except ConfigError as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return 2
    except DouyinObsidianError as exc:
        print(f"执行失败: {exc}", file=sys.stderr)
        return 1


def format_stats(stats: dict) -> str:
    return (
        f"seen={stats['seen']} skipped={stats['skipped']} "
        f"processed={stats['processed']} failed={stats['failed']}"
    )


def format_prepare_stats(stats: dict) -> str:
    return (
        f"seen={stats['seen']} skipped={stats['skipped']} "
        f"prepared={stats['prepared']} failed={stats['failed']}"
    )
