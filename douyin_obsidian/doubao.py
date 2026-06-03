import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict

from .errors import ExternalServiceError
from .models import Transcript, VideoItem
from .state import utc_now


TEMPLATE_REQUIREMENTS = """请用专家模式把下面的抖音视频文字内容整理成 Obsidian 笔记。

必须输出 Markdown，结构固定为：
## 核心观点
## 关键内容拆解
## 重要概念解释
## 总结与行动建议
## 个人备注

要求：
- 核心观点用 3-5 条编号列表，每条一句话。
- 关键内容拆解按 2-4 个三级标题展开，每个小节使用要点列表。
- 重要概念解释只保留视频中真实涉及的概念；没有就写“暂无”。
- 总结与行动建议包含“核心总结”和 2-4 个 Obsidian 任务列表。
- 不要编造视频中没有的信息；如果转写低可信，请明确标注不确定性。
- 不要重复输出视频基本信息表，也不要输出 YAML frontmatter。
"""


def save_pending(video: VideoItem, transcript: Transcript, pending_dir: Path, prompt_dir: Path) -> Dict[str, Path]:
    pending_dir.mkdir(parents=True, exist_ok=True)
    prompt_dir.mkdir(parents=True, exist_ok=True)
    pending_path = pending_dir / f"{video.video_id}.json"
    prompt_path = prompt_dir / f"{video.video_id}.md"
    payload = {
        "video": asdict(video),
        "transcript": asdict(transcript),
        "prompt_path": str(prompt_path),
        "created_at": utc_now(),
    }
    pending_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    prompt_path.write_text(render_prompt(video, transcript), encoding="utf-8")
    return {"pending_path": pending_path, "prompt_path": prompt_path}


def render_prompt(video: VideoItem, transcript: Transcript) -> str:
    confidence_note = ""
    if transcript.provider == "title_fallback":
        confidence_note = (
            "\n\n注意：本次没有拿到可靠 ASR 转写，下面文字主要来自标题/描述，"
            "请把输出标记为低可信，并避免扩展不存在的细节。"
        )
    return "\n".join(
        [
            "# 豆包专家模式提示词",
            "",
            TEMPLATE_REQUIREMENTS.strip(),
            confidence_note.strip(),
            "",
            "## 视频基本信息",
            f"- 标题：{video.title}",
            f"- 博主：{video.author}",
            f"- 链接：{video.url}",
            f"- 视频 ID：{video.video_id}",
            f"- 发布日期：{video.published_at or '未知'}",
            f"- 收藏时间：{video.collected_at or '未知'}",
            "",
            "## 视频文字内容",
            transcript.text.strip(),
            "",
        ]
    )


def load_pending(pending_dir: Path, video_id: str) -> Dict[str, Any]:
    pending_path = pending_dir / f"{video_id}.json"
    if not pending_path.exists():
        raise ExternalServiceError(f"找不到豆包待回填记录: {pending_path}")
    return json.loads(pending_path.read_text(encoding="utf-8"))


def video_from_pending(payload: Dict[str, Any]) -> VideoItem:
    video = payload.get("video")
    if not isinstance(video, dict):
        raise ExternalServiceError("豆包待回填记录缺少 video")
    return VideoItem(**video)


def transcript_from_pending(payload: Dict[str, Any]) -> Transcript:
    transcript = payload.get("transcript")
    if not isinstance(transcript, dict):
        raise ExternalServiceError("豆包待回填记录缺少 transcript")
    return Transcript(**transcript)


def cleanup_pending(pending_dir: Path, video_id: str) -> None:
    pending_path = pending_dir / f"{video_id}.json"
    if pending_path.exists():
        pending_path.unlink()
