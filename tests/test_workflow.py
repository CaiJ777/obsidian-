import tempfile
import unittest
from pathlib import Path

from douyin_obsidian.models import Transcript, VideoItem
from douyin_obsidian.state import StateStore
from douyin_obsidian.summarizer import summarize
from douyin_obsidian.taxonomy import choose_category


class WorkflowTests(unittest.TestCase):
    def test_choose_category_matches_keywords(self):
        taxonomy = {
            "default_category": "未分类",
            "categories": {
                "AI": {"folder": "AI", "tags": ["AI"], "keywords": ["大模型"]},
                "未分类": {"folder": "未分类", "tags": ["未分类"], "keywords": []},
            },
        }

        name, item = choose_category("这个视频讲大模型应用", taxonomy)

        self.assertEqual(name, "AI")
        self.assertEqual(item["folder"], "AI")

    def test_summarize_builds_structured_summary(self):
        taxonomy = {
            "default_category": "未分类",
            "categories": {
                "效率": {"folder": "效率", "tags": ["效率"], "keywords": ["自动化"]},
                "未分类": {"folder": "未分类", "tags": ["未分类"], "keywords": []},
            },
        }
        video = VideoItem(video_id="1", title="自动化技巧", author="a", url="u")
        transcript = Transcript(text="可以先整理输入。再自动化处理。最后复盘结果。", provider="test")

        summary = summarize(video, transcript, taxonomy)

        self.assertEqual(summary.category, "效率")
        self.assertTrue(summary.core_points)
        self.assertTrue(summary.actions)

    def test_state_records_processed_and_failures(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            state = StateStore(root / "processed.json", root / "failures.json")

            state.record_failure("1", "stage", "error")
            self.assertEqual(state.failed_video_ids(), ["1"])

            state.mark_processed("1", root / "note.md")
            self.assertTrue(state.is_processed("1"))
            self.assertEqual(state.failed_video_ids(), [])


if __name__ == "__main__":
    unittest.main()
