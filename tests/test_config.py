import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from douyin_obsidian.config import load_config
from douyin_obsidian.errors import ConfigError


def base_config(root: Path):
    vault = root / "vault"
    vault.mkdir()
    cookie = root / "cookie.txt"
    cookie.write_text("sessionid=demo", encoding="utf-8")
    return {
        "obsidian": {"vault_path": str(vault), "base_folder": "抖音知识库"},
        "douyin": {"cookie_file": str(cookie), "favorites_command": None, "media_command": None, "input_file": None},
        "asr": {"provider": "aliyun_bailian", "api_key_env": "ALIYUN_API_KEY"},
        "taxonomy": {
            "default_category": "未分类",
            "categories": {
                "未分类": {"folder": "未分类", "tags": ["未分类"], "keywords": []},
            },
        },
        "retention": {"keep_media": False, "tmp_dir": "tmp"},
        "state": {"processed_file": "state/processed.json", "failures_file": "state/failures.json"},
        "logging": {"file": "logs/run.log"},
        "failure_policy": "record_and_skip",
    }


def write_config(root: Path, data):
    path = root / "config.yaml"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


class ConfigTests(unittest.TestCase):
    def test_load_config_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = write_config(root, base_config(root))
            with patch.dict(os.environ, {"ALIYUN_API_KEY": "key"}, clear=False):
                config = load_config(str(path))
            self.assertEqual(config.base_folder, "抖音知识库")

    def test_load_config_requires_api_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = write_config(root, base_config(root))
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(ConfigError, "API Key"):
                    load_config(str(path))

    def test_load_config_reads_dotenv(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = write_config(root, base_config(root))
            (root / ".env").write_text("ALIYUN_API_KEY=dotenv-key\n", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                config = load_config(str(path))
            self.assertEqual(config.asr_api_key, "dotenv-key")

    def test_load_config_accepts_doubao_manual(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_config(root)
            data["summarizer"] = {"provider": "doubao_manual", "allow_title_fallback": True}
            data["doubao"] = {"pending_dir": "state/doubao_pending", "prompt_dir": "tmp/doubao_prompts"}
            path = write_config(root, data)
            with patch.dict(os.environ, {"ALIYUN_API_KEY": "key"}, clear=False):
                config = load_config(str(path))
            self.assertEqual(config.summarizer_provider, "doubao_manual")
            self.assertEqual(config.doubao_pending_dir, root / "state" / "doubao_pending")

    def test_load_config_rejects_unknown_summarizer_provider(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_config(root)
            data["summarizer"] = {"provider": "unknown"}
            path = write_config(root, data)
            with patch.dict(os.environ, {"ALIYUN_API_KEY": "key"}, clear=False):
                with self.assertRaisesRegex(ConfigError, "summarizer.provider"):
                    load_config(str(path))

    def test_load_config_rejects_empty_cookie_file(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_config(root)
            Path(data["douyin"]["cookie_file"]).write_text("", encoding="utf-8")
            path = write_config(root, data)
            with patch.dict(os.environ, {"ALIYUN_API_KEY": "key"}, clear=False):
                with self.assertRaisesRegex(ConfigError, "Cookie 文件为空"):
                    load_config(str(path))

    def test_load_config_rejects_missing_default_category(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            data = base_config(root)
            data["taxonomy"]["default_category"] = "不存在"
            path = write_config(root, data)
            with patch.dict(os.environ, {"ALIYUN_API_KEY": "key"}, clear=False):
                with self.assertRaisesRegex(ConfigError, "default_category"):
                    load_config(str(path))


if __name__ == "__main__":
    unittest.main()
