from dataclasses import dataclass, field
from typing import List, Optional


@dataclass(frozen=True)
class VideoItem:
    video_id: str
    title: str
    author: str
    url: str
    audio_url: Optional[str] = None
    collected_at: Optional[str] = None
    published_at: Optional[str] = None


@dataclass(frozen=True)
class Transcript:
    text: str
    provider: str
    raw: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Summary:
    category: str
    tags: List[str]
    core_points: List[str]
    quotes: List[str]
    actions: List[str]
    transcript_summary: str
    doubao_response: Optional[str] = None
