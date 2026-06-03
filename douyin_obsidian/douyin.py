import json
import subprocess
from pathlib import Path
from typing import Iterable, List, Optional

from .errors import ExternalServiceError
from .models import VideoItem


def load_videos_from_file(path: Path) -> List[VideoItem]:
    if not path.exists():
        raise ExternalServiceError(f"输入文件不存在: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return []
    if path.suffix.lower() == ".json":
        payload = json.loads(text)
        if isinstance(payload, dict):
            payload = payload.get("videos", [])
        return [_video_from_dict(item) for item in payload]
    videos = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        videos.append(
            VideoItem(
                video_id=derive_video_id(line),
                title="未命名抖音视频",
                author="未知作者",
                url=line,
            )
        )
    return videos


def fetch_favorites(command: Optional[List[str]], input_file: Optional[Path]) -> List[VideoItem]:
    if input_file:
        return load_videos_from_file(input_file)
    if not command:
        raise ExternalServiceError("未配置 douyin.favorites_command 或 douyin.input_file")
    result = subprocess.run(command, text=True, capture_output=True, check=False)
    if result.returncode != 0:
        raise ExternalServiceError(
            f"收藏夹拉取命令失败({result.returncode}): {result.stderr.strip() or result.stdout.strip()}"
        )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ExternalServiceError("收藏夹命令必须输出 JSON") from exc
    if isinstance(payload, dict):
        payload = payload.get("videos", [])
    if not isinstance(payload, list):
        raise ExternalServiceError("收藏夹 JSON 必须是列表或包含 videos 列表")
    return [_video_from_dict(item) for item in payload]


def resolve_audio(video: VideoItem, command: Optional[List[str]]) -> str:
    if video.audio_url:
        return video.audio_url
    if not command:
        raise ExternalServiceError("视频缺少 audio_url，且未配置 douyin.media_command")
    result = subprocess.run(
        command + [video.url],
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise ExternalServiceError(
            f"媒体解析命令失败({result.returncode}): {result.stderr.strip() or result.stdout.strip()}"
        )
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise ExternalServiceError("媒体解析命令必须输出 JSON") from exc
    audio_url = payload.get("audio_url")
    if not audio_url:
        raise ExternalServiceError("媒体解析结果缺少 audio_url")
    return str(audio_url)


def _video_from_dict(item: dict) -> VideoItem:
    if not isinstance(item, dict):
        raise ExternalServiceError("视频条目必须是对象")
    url = str(item.get("url") or item.get("share_url") or "").strip()
    video_id = str(item.get("video_id") or item.get("id") or derive_video_id(url)).strip()
    if not video_id:
        raise ExternalServiceError("视频条目缺少 video_id 或 url")
    return VideoItem(
        video_id=video_id,
        title=str(item.get("title") or "未命名抖音视频"),
        author=str(item.get("author") or item.get("nickname") or "未知作者"),
        url=url,
        audio_url=item.get("audio_url"),
        collected_at=item.get("collected_at"),
        published_at=item.get("published_at"),
    )


def derive_video_id(value: str) -> str:
    cleaned = value.strip().rstrip("/")
    if not cleaned:
        return ""
    for marker in ["/video/", "modal_id="]:
        if marker in cleaned:
            tail = cleaned.split(marker, 1)[1]
            return tail.split("?", 1)[0].split("&", 1)[0].strip("/")
    return str(abs(hash(cleaned)))


def delete_media(paths: Iterable[Path]) -> None:
    for path in paths:
        try:
            if path.exists() and path.is_file():
                path.unlink()
        except OSError:
            pass
