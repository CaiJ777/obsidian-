import json
import time
import urllib.error
import urllib.request
from typing import Any, Dict

from .errors import ExternalServiceError
from .models import Transcript


CREATE_URL = "https://dashscope.aliyuncs.com/api/v1/services/audio/asr/transcription"
TASK_URL = "https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}"


class AliyunBailianASR:
    def __init__(self, api_key: str, model: str, poll_interval: int, timeout: int):
        self.api_key = api_key
        self.model = model
        self.poll_interval = poll_interval
        self.timeout = timeout

    def transcribe(self, audio_url: str) -> Transcript:
        if not audio_url.startswith(("http://", "https://")):
            raise ExternalServiceError(
                "阿里云百炼录音文件识别需要可公网访问的音频 URL；本地文件请先上传到 OSS 或配置媒体命令输出 audio_url"
            )
        task_id = self._create_task(audio_url)
        payload = self._wait_task(task_id)
        text = self._extract_text(payload)
        if not text:
            raise ExternalServiceError("ASR 结果为空")
        return Transcript(text=text, provider="aliyun_bailian", raw=payload)

    def _create_task(self, audio_url: str) -> str:
        body = {
            "model": self.model,
            "input": {
                "file_urls": [audio_url],
            },
            "parameters": {},
        }
        payload = self._request(CREATE_URL, body=body)
        task_id = (
            payload.get("output", {}).get("task_id")
            or payload.get("task_id")
            or payload.get("request_id")
        )
        if not task_id:
            raise ExternalServiceError(f"ASR 创建任务失败，缺少 task_id: {payload}")
        return str(task_id)

    def _wait_task(self, task_id: str) -> Dict[str, Any]:
        deadline = time.time() + self.timeout
        last_payload: Dict[str, Any] = {}
        while time.time() < deadline:
            payload = self._request(TASK_URL.format(task_id=task_id), method="GET")
            last_payload = payload
            status = str(payload.get("output", {}).get("task_status") or payload.get("task_status") or "")
            if status.upper() in {"SUCCEEDED", "SUCCESS"}:
                return payload
            if status.upper() in {"FAILED", "CANCELED", "UNKNOWN"}:
                raise ExternalServiceError(f"ASR 任务失败: {payload}")
            time.sleep(self.poll_interval)
        raise ExternalServiceError(f"ASR 任务超时: {last_payload}")

    def _request(self, url: str, body: Dict[str, Any] = None, method: str = "POST") -> Dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Authorization", f"Bearer {self.api_key}")
        request.add_header("Content-Type", "application/json")
        request.add_header("X-DashScope-Async", "enable")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise ExternalServiceError(f"ASR HTTP 错误 {exc.code}: {detail}") from exc
        except OSError as exc:
            raise ExternalServiceError(f"ASR 请求失败: {exc}") from exc

    def _extract_text(self, payload: Dict[str, Any]) -> str:
        output = payload.get("output", {})
        results = output.get("results") or output.get("result") or []
        parts = []
        if isinstance(results, dict):
            results = [results]
        if isinstance(results, list):
            for item in results:
                if not isinstance(item, dict):
                    continue
                text = item.get("transcription") or item.get("text") or item.get("sentence")
                if text:
                    parts.append(str(text))
                sentences = item.get("sentences") or []
                for sentence in sentences:
                    if isinstance(sentence, dict) and sentence.get("text"):
                        parts.append(str(sentence["text"]))
        if not parts and output.get("text"):
            parts.append(str(output["text"]))
        return "\n".join(part.strip() for part in parts if part.strip())
