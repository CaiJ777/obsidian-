import json
from pathlib import Path
from typing import Dict, Iterable, List


def load_cookie_header(path: Path) -> str:
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Cookie 文件为空: {path}")
    if text.startswith("["):
        return cookies_json_to_header(json.loads(text))
    return text


def cookies_json_to_header(items: Iterable[Dict]) -> str:
    pairs: List[str] = []
    for item in items:
        name = str(item.get("name") or "").strip()
        value = str(item.get("value") or "")
        if not name:
            continue
        pairs.append(f"{name}={value}")
    if not pairs:
        raise ValueError("Cookie JSON 中没有可用的 name/value")
    return "; ".join(pairs)
