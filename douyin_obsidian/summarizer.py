from typing import Any, Dict, List

from .models import Summary, Transcript, VideoItem
from .taxonomy import choose_category


def summarize(video: VideoItem, transcript: Transcript, taxonomy: Dict[str, Any]) -> Summary:
    text = transcript.text.strip()
    category, category_config = choose_category(
        " ".join([video.title, video.author, text]),
        taxonomy,
    )
    sentences = split_sentences(text)
    core_points = take_unique(sentences, limit=3) or [text[:120]]
    quotes = [sentence for sentence in sentences if "“" in sentence or "”" in sentence or len(sentence) <= 42]
    quotes = take_unique(quotes, limit=3)
    actions = infer_actions(sentences)
    return Summary(
        category=category,
        tags=list(category_config.get("tags", [])),
        core_points=core_points,
        quotes=quotes,
        actions=actions,
        transcript_summary=compact_text(text, 240),
    )


def split_sentences(text: str) -> List[str]:
    normalized = text.replace("\r", "\n")
    chunks: List[str] = []
    current = []
    for char in normalized:
        current.append(char)
        if char in "。！？!?\n":
            chunk = "".join(current).strip()
            if chunk:
                chunks.append(chunk)
            current = []
    tail = "".join(current).strip()
    if tail:
        chunks.append(tail)
    return chunks


def take_unique(items: List[str], limit: int) -> List[str]:
    seen = set()
    result = []
    for item in items:
        cleaned = item.strip()
        if not cleaned or cleaned in seen:
            continue
        seen.add(cleaned)
        result.append(cleaned)
        if len(result) >= limit:
            break
    return result


def infer_actions(sentences: List[str]) -> List[str]:
    candidates = [
        sentence for sentence in sentences if any(word in sentence for word in ["可以", "建议", "需要", "先", "再", "步骤"])
    ]
    return take_unique(candidates, 3) or ["复盘视频观点，提炼一个可在当前工作流中验证的小行动。"]


def compact_text(text: str, limit: int) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"
