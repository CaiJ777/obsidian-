import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .errors import ConfigError


@dataclass(frozen=True)
class AppConfig:
    root: Path
    raw: Dict[str, Any]
    env: Dict[str, str]

    @property
    def vault_path(self) -> Path:
        return Path(self.raw["obsidian"]["vault_path"]).expanduser()

    @property
    def base_folder(self) -> str:
        return self.raw["obsidian"]["base_folder"]

    @property
    def cookie_file(self) -> Path:
        return self.resolve_path(self.raw["douyin"]["cookie_file"])

    @property
    def favorites_command(self) -> Optional[List[str]]:
        command = self.raw["douyin"].get("favorites_command")
        return list(command) if command else None

    @property
    def media_command(self) -> Optional[List[str]]:
        command = self.raw["douyin"].get("media_command")
        return list(command) if command else None

    @property
    def input_file(self) -> Optional[Path]:
        value = self.raw["douyin"].get("input_file")
        return self.resolve_path(value) if value else None

    @property
    def asr_provider(self) -> str:
        return self.raw["asr"]["provider"]

    @property
    def asr_api_key(self) -> str:
        env_name = self.raw["asr"].get("api_key_env", "ALIYUN_API_KEY")
        return self.env.get(env_name, "")

    @property
    def asr_model(self) -> str:
        return self.raw["asr"].get("model", "paraformer-v2")

    @property
    def asr_poll_interval(self) -> int:
        return int(self.raw["asr"].get("poll_interval_seconds", 5))

    @property
    def asr_timeout(self) -> int:
        return int(self.raw["asr"].get("timeout_seconds", 900))

    @property
    def allow_title_fallback(self) -> bool:
        return bool(self.raw.get("summarizer", {}).get("allow_title_fallback", False))

    @property
    def summarizer_provider(self) -> str:
        return self.raw.get("summarizer", {}).get("provider", "extractive")

    @property
    def doubao_pending_dir(self) -> Path:
        return self.resolve_path(self.raw.get("doubao", {}).get("pending_dir", "state/doubao_pending"))

    @property
    def doubao_prompt_dir(self) -> Path:
        return self.resolve_path(self.raw.get("doubao", {}).get("prompt_dir", "tmp/doubao_prompts"))

    @property
    def taxonomy(self) -> Dict[str, Any]:
        return self.raw["taxonomy"]

    @property
    def keep_media(self) -> bool:
        return bool(self.raw["retention"].get("keep_media", False))

    @property
    def tmp_dir(self) -> Path:
        return self.resolve_path(self.raw["retention"].get("tmp_dir", "tmp"))

    @property
    def processed_file(self) -> Path:
        return self.resolve_path(self.raw["state"].get("processed_file", "state/processed.json"))

    @property
    def failures_file(self) -> Path:
        return self.resolve_path(self.raw["state"].get("failures_file", "state/failures.json"))

    @property
    def log_file(self) -> Path:
        return self.resolve_path(self.raw["logging"].get("file", "logs/run.log"))

    def resolve_path(self, value: str) -> Path:
        path = Path(value).expanduser()
        if path.is_absolute():
            return path
        return self.root / path


def load_config(path: str = "config.yaml") -> AppConfig:
    config_path = Path(path).expanduser()
    if not config_path.is_absolute():
        config_path = Path.cwd() / config_path
    if not config_path.exists():
        raise ConfigError(f"配置文件不存在: {config_path}")
    load_dotenv(config_path.parent / ".env")
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"配置文件必须使用 JSON-compatible YAML/JSON 格式: {config_path}: {exc}"
        ) from exc
    config = AppConfig(root=config_path.parent, raw=raw, env=dict(os.environ))
    validate_config(config, check_runtime=True)
    return config


def validate_config(config: AppConfig, check_runtime: bool = True) -> None:
    raw = config.raw
    required_paths = [
        ("obsidian.vault_path", ["obsidian", "vault_path"]),
        ("obsidian.base_folder", ["obsidian", "base_folder"]),
        ("douyin.cookie_file", ["douyin", "cookie_file"]),
        ("taxonomy.categories", ["taxonomy", "categories"]),
        ("asr.provider", ["asr", "provider"]),
        ("retention.keep_media", ["retention", "keep_media"]),
        ("failure_policy", ["failure_policy"]),
    ]
    for label, keys in required_paths:
        value: Any = raw
        for key in keys:
            if not isinstance(value, dict) or key not in value:
                raise ConfigError(f"缺少必要配置: {label}")
            value = value[key]

    if raw["asr"]["provider"] != "aliyun_bailian":
        raise ConfigError("首版仅支持 asr.provider = aliyun_bailian")
    if raw["failure_policy"] != "record_and_skip":
        raise ConfigError("首版仅支持 failure_policy = record_and_skip")
    if "summarizer" in raw and not isinstance(raw["summarizer"], dict):
        raise ConfigError("summarizer 必须是对象")
    summarizer_provider = raw.get("summarizer", {}).get("provider", "extractive")
    if summarizer_provider not in {"extractive", "doubao_manual"}:
        raise ConfigError("summarizer.provider 仅支持 extractive 或 doubao_manual")
    if "doubao" in raw:
        if not isinstance(raw["doubao"], dict):
            raise ConfigError("doubao 必须是对象")
        for key in ["pending_dir", "prompt_dir"]:
            if key in raw["doubao"] and not raw["doubao"][key]:
                raise ConfigError(f"doubao.{key} 不能为空")
    categories = raw["taxonomy"]["categories"]
    if not isinstance(categories, dict) or not categories:
        raise ConfigError("taxonomy.categories 必须是非空对象")
    default_category = raw["taxonomy"].get("default_category", "未分类")
    if default_category not in categories:
        raise ConfigError("taxonomy.default_category 必须存在于 taxonomy.categories")
    for name, item in categories.items():
        if not isinstance(item, dict):
            raise ConfigError(f"分类配置必须是对象: {name}")
        if not item.get("folder"):
            raise ConfigError(f"分类缺少 folder: {name}")
        if not isinstance(item.get("tags", []), list):
            raise ConfigError(f"分类 tags 必须是列表: {name}")
        if not isinstance(item.get("keywords", []), list):
            raise ConfigError(f"分类 keywords 必须是列表: {name}")

    if check_runtime:
        if not config.vault_path.exists():
            raise ConfigError(f"Obsidian vault 路径不存在: {config.vault_path}")
        if not config.cookie_file.exists():
            raise ConfigError(f"抖音 Cookie 文件不存在: {config.cookie_file}")
        if not config.cookie_file.read_text(encoding="utf-8").strip():
            raise ConfigError(f"抖音 Cookie 文件为空: {config.cookie_file}")
        if not config.asr_api_key:
            env_name = raw["asr"].get("api_key_env", "ALIYUN_API_KEY")
            raise ConfigError(f"缺少阿里云百炼 API Key 环境变量: {env_name}")


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value
