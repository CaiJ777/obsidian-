import tempfile
import unittest
from pathlib import Path

from douyin_obsidian.models import Summary, Transcript, VideoItem
from douyin_obsidian.obsidian import render_note, safe_filename, write_note


class ObsidianTests(unittest.TestCase):
    def test_safe_filename_removes_invalid_chars(self):
        self.assertEqual(safe_filename('a/b:c*?"<>|\n'), "a b c")

    def test_render_note_has_expected_frontmatter(self):
        video = VideoItem(video_id="123", title="标题", author="@作者", url="https://example.com")
        transcript = Transcript(text="这是原始转写。", provider="test")
        summary = Summary(
            category="AI",
            tags=["AI"],
            core_points=["观点一"],
            quotes=["金句"],
            actions=["行动"],
            transcript_summary="摘要",
        )

        note = render_note(video, transcript, summary)

        self.assertIn("source: douyin", note)
        self.assertIn('video_id: "123"', note)
        self.assertIn("## 核心观点", note)
        self.assertIn("## 原始转写", note)

    def test_render_note_uses_template_shape_for_doubao_response(self):
        video = VideoItem(video_id="123", title="标题", author="@作者", url="https://example.com")
        transcript = Transcript(text="完整转写。", provider="test")
        summary = Summary(
            category="AI",
            tags=["AI"],
            core_points=["观点一"],
            quotes=[],
            actions=["行动"],
            transcript_summary="摘要",
            doubao_response="## 核心观点\n1. 豆包观点\n\n## 总结与行动建议\n- [ ] 行动",
        )

        note = render_note(video, transcript, summary)

        self.assertIn("## 视频基本信息", note)
        self.assertIn("## 视频文字内容提取", note)
        self.assertIn("完整转写。", note)
        self.assertIn("## 核心观点", note)
        self.assertIn("豆包观点", note)
        self.assertIn("## 原始转写附录", note)

    def test_write_note_uses_category_folder_and_deduplicates(self):
        taxonomy = {
            "categories": {
                "AI": {"folder": "AI", "tags": ["AI"], "keywords": []},
            }
        }
        video = VideoItem(video_id="123", title="标题", author="@作者", url="https://example.com")
        transcript = Transcript(text="这是原始转写。", provider="test")
        summary = Summary(
            category="AI",
            tags=["AI"],
            core_points=["观点一"],
            quotes=[],
            actions=["行动"],
            transcript_summary="摘要",
        )

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            first = write_note(root, "抖音知识库", taxonomy, video, transcript, summary)
            second = write_note(root, "抖音知识库", taxonomy, video, transcript, summary)

        self.assertEqual(first.name, "标题.md")
        self.assertEqual(second.name, "标题-123.md")
        self.assertEqual(first.parent.name, "AI")


if __name__ == "__main__":
    unittest.main()
