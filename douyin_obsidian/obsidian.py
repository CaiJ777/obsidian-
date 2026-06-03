import re
from pathlib import Path
from typing import Dict, Iterable, List

from .models import Summary, Transcript, VideoItem
from .state import utc_now


INVALID_FILENAME_CHARS = re.compile(r'[\\/:*?"<>|\n\r\t]+')


def write_note(vault_path: Path, base_folder: str, taxonomy: Dict, video: VideoItem, transcript: Transcript, summary: Summary) -> Path:
    category_config = taxonomy["categories"][summary.category]
    folder = vault_path / base_folder / category_config["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    filename = safe_filename(video.title) or video.video_id
    path = folder / f"{filename}.md"
    if path.exists():
        path = folder / f"{filename}-{video.video_id}.md"
    path.write_text(render_note(video, transcript, summary), encoding="utf-8")
    return path


def render_note(video: VideoItem, transcript: Transcript, summary: Summary) -> str:
    if summary.doubao_response:
        return render_doubao_note(video, transcript, summary)
    return render_extractive_note(video, transcript, summary)


def render_extractive_note(video: VideoItem, transcript: Transcript, summary: Summary) -> str:
    tags = "[" + ", ".join(yaml_quote(tag) for tag in summary.tags) + "]"
    lines = [
        "---",
        f"title: {yaml_quote(video.title)}",
        "source: douyin",
        f"author: {yaml_quote(video.author)}",
        f"url: {yaml_quote(video.url)}",
        f"video_id: {yaml_quote(video.video_id)}",
        f"category: {yaml_quote(summary.category)}",
        f"tags: {tags}",
        f"processed_at: {yaml_quote(utc_now())}",
    ]
    if video.collected_at:
        lines.append(f"collected_at: {yaml_quote(video.collected_at)}")
    if video.published_at:
        lines.append(f"published_at: {yaml_quote(video.published_at)}")
    lines.extend(
        [
            "---",
            "",
            "## 核心观点",
            numbered(summary.core_points),
            "",
            "## 金句摘录",
            quote_block(summary.quotes),
            "",
            "## 行动启发",
            numbered(summary.actions),
            "",
            "## 原视频链接",
            f"[{video.url}]({video.url})" if video.url else "未提供",
            "",
            "## 原始转写摘要",
            summary.transcript_summary,
            "",
            "## 原始转写",
            transcript.text.strip(),
            "",
        ]
    )
    return "\n".join(lines)


def render_doubao_note(video: VideoItem, transcript: Transcript, summary: Summary) -> str:
    tags = "[" + ", ".join(yaml_quote(tag) for tag in summary.tags) + "]"
    obsidian_tags = " ".join(f"#{tag}" for tag in ["抖音笔记"] + summary.tags)
    doubao_body = summary.doubao_response.strip()
    lines = [
        "---",
        f"title: {yaml_quote(video.title)}",
        "source: douyin",
        f"author: {yaml_quote(video.author)}",
        f"url: {yaml_quote(video.url)}",
        f"video_id: {yaml_quote(video.video_id)}",
        f"category: {yaml_quote(summary.category)}",
        f"tags: {tags}",
        f"processed_at: {yaml_quote(utc_now())}",
    ]
    if video.collected_at:
        lines.append(f"collected_at: {yaml_quote(video.collected_at)}")
    if video.published_at:
        lines.append(f"published_at: {yaml_quote(video.published_at)}")
    lines.extend(
        [
            "---",
            "",
            "# 抖音视频笔记",
            "",
            "## 视频基本信息",
            "| 项目 | 内容 |",
            "|------|------|",
            f"| **博主** | [[{escape_table_cell(video.author)}]] |",
            f"| **标题** | {escape_table_cell(video.title)} |",
            f"| **发布日期** | {escape_table_cell(video.published_at or '未知')} |",
            f"| **视频链接** | [{escape_table_cell(video.url)}]({video.url}) |",
            "| **视频时长** | 未知 |",
            "| **抖音标签** | 未提取 |",
            f"| **Obsidian分类标签** | {escape_table_cell(obsidian_tags)} |",
            "",
            "## 视频文字内容提取",
            transcript.text.strip(),
            "",
            doubao_body,
            "",
            "## 原始转写附录",
            f"- 转写来源：{transcript.provider}",
            f"- 转写摘要：{summary.transcript_summary}",
            "",
        ]
    )
    return "\n".join(lines)


def safe_filename(value: str, max_length: int = 80) -> str:
    cleaned = INVALID_FILENAME_CHARS.sub(" ", value).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    cleaned = cleaned.strip(". ")
    return cleaned[:max_length].strip()


def yaml_quote(value: str) -> str:
    escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def escape_table_cell(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ").strip()


def numbered(items: Iterable[str]) -> str:
    return "\n".join(f"{index}. {item}" for index, item in enumerate(items, start=1))


def quote_block(items: List[str]) -> str:
    if not items:
        return "> 暂无"
    return "\n\n".join(f"> {item}" for item in items)
