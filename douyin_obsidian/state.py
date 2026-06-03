import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Iterable, List


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class StateStore:
    def __init__(self, processed_file: Path, failures_file: Path):
        self.processed_file = processed_file
        self.failures_file = failures_file
        self.processed_file.parent.mkdir(parents=True, exist_ok=True)
        self.failures_file.parent.mkdir(parents=True, exist_ok=True)
        self.processed = self._load_object(self.processed_file)
        self.failures = self._load_object(self.failures_file)

    def _load_object(self, path: Path) -> Dict[str, dict]:
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def save(self) -> None:
        self.processed_file.write_text(
            json.dumps(self.processed, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        self.failures_file.write_text(
            json.dumps(self.failures, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )

    def is_processed(self, video_id: str) -> bool:
        return video_id in self.processed

    def mark_processed(self, video_id: str, note_path: Path) -> None:
        self.processed[video_id] = {
            "note_path": str(note_path),
            "processed_at": utc_now(),
        }
        self.failures.pop(video_id, None)
        self.save()

    def record_failure(self, video_id: str, stage: str, error: str) -> None:
        current = self.failures.get(video_id, {})
        self.failures[video_id] = {
            "stage": stage,
            "error": error,
            "count": int(current.get("count", 0)) + 1,
            "last_failed_at": utc_now(),
        }
        self.save()

    def failed_video_ids(self) -> List[str]:
        return list(self.failures.keys())

    def filter_new(self, video_ids: Iterable[str]) -> List[str]:
        return [video_id for video_id in video_ids if not self.is_processed(video_id)]
