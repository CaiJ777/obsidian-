import json
import tempfile
import unittest
from pathlib import Path

from douyin_obsidian.config import AppConfig
from douyin_obsidian.doubao import render_prompt, save_pending
from douyin_obsidian.models import Transcript, VideoItem
from douyin_obsidian.state import StateStore
from douyin_obsidian.workflow import import_doubao_response


class DoubaoTests(unittest.TestCase):
    def test_render_prompt_contains_video_transcript_and_template_requirements(self):
        video = VideoItem(video_id="1", title="标题", author="作者", url="https://example.com")
        transcript = Transcript(text="完整转写内容", provider="test")

        prompt = render_prompt(video, transcript)

        self.assertIn("标题", prompt)
        self.assertIn("作者", prompt)
        self.assertIn("https://example.com", prompt)
        self.assertIn("完整转写内容", prompt)
        self.assertIn("## 核心观点", prompt)
        self.assertIn("Obsidian", prompt)

    def test_save_pending_writes_json_and_prompt(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            video = VideoItem(video_id="1", title="标题", author="作者", url="https://example.com")
            transcript = Transcript(text="完整转写内容", provider="test")

            paths = save_pending(video, transcript, root / "pending", root / "prompts")

            self.assertTrue(paths["pending_path"].exists())
            self.assertTrue(paths["prompt_path"].exists())
            payload = json.loads(paths["pending_path"].read_text(encoding="utf-8"))
            self.assertEqual(payload["video"]["video_id"], "1")
            self.assertIn("完整转写内容", paths["prompt_path"].read_text(encoding="utf-8"))

    def test_import_doubao_writes_note_marks_processed_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            vault = root / "vault"
            vault.mkdir()
            cookie = root / "cookie.txt"
            cookie.write_text("sessionid=demo", encoding="utf-8")
            response_file = root / "doubao.md"
            response_file.write_text("## 核心观点\n1. 豆包观点", encoding="utf-8")
            config = AppConfig(
                root=root,
                env={"ALIYUN_API_KEY": "key"},
                raw={
                    "obsidian": {"vault_path": str(vault), "base_folder": "抖音知识库"},
                    "douyin": {"cookie_file": str(cookie), "favorites_command": None, "media_command": None, "input_file": None},
                    "asr": {"provider": "aliyun_bailian", "api_key_env": "ALIYUN_API_KEY"},
                    "summarizer": {"provider": "doubao_manual", "allow_title_fallback": True},
                    "doubao": {"pending_dir": "state/doubao_pending", "prompt_dir": "tmp/doubao_prompts"},
                    "taxonomy": {
                        "default_category": "未分类",
                        "categories": {
                            "AI": {"folder": "AI", "tags": ["AI"], "keywords": ["转写"]},
                            "未分类": {"folder": "未分类", "tags": ["未分类"], "keywords": []},
                        },
                    },
                    "retention": {"keep_media": False, "tmp_dir": "tmp"},
                    "state": {"processed_file": "state/processed.json", "failures_file": "state/failures.json"},
                    "logging": {"file": "logs/run.log"},
                    "failure_policy": "record_and_skip",
                },
            )
            video = VideoItem(video_id="1", title="标题", author="作者", url="https://example.com")
            transcript = Transcript(text="完整转写内容", provider="test")
            save_pending(video, transcript, config.doubao_pending_dir, config.doubao_prompt_dir)

            first = import_doubao_response(config, "1", response_file)
            save_pending(video, transcript, config.doubao_pending_dir, config.doubao_prompt_dir)
            second = import_doubao_response(config, "1", response_file)

            self.assertEqual(first.name, "标题.md")
            self.assertEqual(second.name, "标题-1.md")
            self.assertIn("豆包观点", first.read_text(encoding="utf-8"))
            self.assertFalse((config.doubao_pending_dir / "1.json").exists())
            self.assertTrue(StateStore(config.processed_file, config.failures_file).is_processed("1"))


if __name__ == "__main__":
    unittest.main()
