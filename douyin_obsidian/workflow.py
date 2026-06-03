import logging
from pathlib import Path
from typing import Dict, Optional

from .asr import AliyunBailianASR
from .config import AppConfig
from .douyin import fetch_favorites, resolve_audio
from .errors import DouyinObsidianError
from .doubao import cleanup_pending, load_pending, save_pending, transcript_from_pending, video_from_pending
from .models import Summary, Transcript, VideoItem
from .obsidian import write_note
from .state import StateStore
from .summarizer import summarize


def configure_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    root_logger = logging.getLogger()
    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)
        handler.close()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def run_once(config: AppConfig, retry_only: bool = False) -> Dict[str, int]:
    configure_logging(config.log_file)
    state = StateStore(config.processed_file, config.failures_file)
    asr = AliyunBailianASR(
        api_key=config.asr_api_key,
        model=config.asr_model,
        poll_interval=config.asr_poll_interval,
        timeout=config.asr_timeout,
    )
    videos = fetch_favorites(config.favorites_command, config.input_file)
    if retry_only:
        failed = set(state.failed_video_ids())
        videos = [video for video in videos if video.video_id in failed]
    stats = {"seen": len(videos), "skipped": 0, "processed": 0, "failed": 0}
    videos_by_id = {video.video_id: video for video in videos}
    for video in videos_by_id.values():
        if state.is_processed(video.video_id):
            stats["skipped"] += 1
            continue
        try:
            process_video(config, state, asr, video)
            stats["processed"] += 1
        except DouyinObsidianError as exc:
            logging.exception("处理失败: %s %s", video.video_id, video.title)
            state.record_failure(video.video_id, stage=exc.__class__.__name__, error=str(exc))
            stats["failed"] += 1
        except Exception as exc:
            logging.exception("未知处理失败: %s %s", video.video_id, video.title)
            state.record_failure(video.video_id, stage=exc.__class__.__name__, error=str(exc))
            stats["failed"] += 1
    logging.info("处理完成: %s", stats)
    return stats


def prepare_doubao(config: AppConfig, retry_only: bool = False) -> Dict[str, int]:
    configure_logging(config.log_file)
    state = StateStore(config.processed_file, config.failures_file)
    asr = AliyunBailianASR(
        api_key=config.asr_api_key,
        model=config.asr_model,
        poll_interval=config.asr_poll_interval,
        timeout=config.asr_timeout,
    )
    videos = fetch_favorites(config.favorites_command, config.input_file)
    if retry_only:
        failed = set(state.failed_video_ids())
        videos = [video for video in videos if video.video_id in failed]
    stats = {"seen": len(videos), "skipped": 0, "prepared": 0, "failed": 0}
    videos_by_id = {video.video_id: video for video in videos}
    for video in videos_by_id.values():
        if state.is_processed(video.video_id):
            stats["skipped"] += 1
            continue
        try:
            process_video_for_doubao(config, asr, video)
            stats["prepared"] += 1
        except DouyinObsidianError as exc:
            logging.exception("生成豆包提示词失败: %s %s", video.video_id, video.title)
            state.record_failure(video.video_id, stage=exc.__class__.__name__, error=str(exc))
            stats["failed"] += 1
        except Exception as exc:
            logging.exception("未知处理失败: %s %s", video.video_id, video.title)
            state.record_failure(video.video_id, stage=exc.__class__.__name__, error=str(exc))
            stats["failed"] += 1
    logging.info("豆包提示词准备完成: %s", stats)
    return stats


def process_video(config: AppConfig, state: StateStore, asr: AliyunBailianASR, video: VideoItem) -> Path:
    logging.info("开始处理: %s %s", video.video_id, video.title)
    audio_url = resolve_audio(video, config.media_command)
    try:
        transcript = asr.transcribe(audio_url)
    except DouyinObsidianError:
        if not config.allow_title_fallback:
            raise
        logging.warning("ASR 失败，使用标题/描述降级生成笔记: %s", video.video_id)
        transcript = Transcript(
            text=build_fallback_text(video),
            provider="title_fallback",
            raw={"reason": "asr_failed"},
        )
    summary = summarize(video, transcript, config.taxonomy)
    note_path = write_note(
        vault_path=config.vault_path,
        base_folder=config.base_folder,
        taxonomy=config.taxonomy,
        video=video,
        transcript=transcript,
        summary=summary,
    )
    state.mark_processed(video.video_id, note_path)
    logging.info("写入笔记: %s", note_path)
    return note_path


def process_video_for_doubao(config: AppConfig, asr: AliyunBailianASR, video: VideoItem) -> Path:
    logging.info("开始准备豆包提示词: %s %s", video.video_id, video.title)
    audio_url = resolve_audio(video, config.media_command)
    try:
        transcript = asr.transcribe(audio_url)
    except DouyinObsidianError:
        if not config.allow_title_fallback:
            raise
        logging.warning("ASR 失败，使用标题/描述降级生成豆包提示词: %s", video.video_id)
        transcript = Transcript(
            text=build_fallback_text(video),
            provider="title_fallback",
            raw={"reason": "asr_failed"},
        )
    paths = save_pending(video, transcript, config.doubao_pending_dir, config.doubao_prompt_dir)
    logging.info("写入豆包提示词: %s", paths["prompt_path"])
    return paths["prompt_path"]


def import_doubao_response(config: AppConfig, video_id: str, response_file: Path) -> Path:
    configure_logging(config.log_file)
    if not response_file.exists():
        raise DouyinObsidianError(f"豆包反馈文件不存在: {response_file}")
    response = response_file.read_text(encoding="utf-8").strip()
    if not response:
        raise DouyinObsidianError(f"豆包反馈文件为空: {response_file}")
    payload = load_pending(config.doubao_pending_dir, video_id)
    video = video_from_pending(payload)
    transcript = transcript_from_pending(payload)
    base_summary = summarize(video, transcript, config.taxonomy)
    summary = Summary(
        category=base_summary.category,
        tags=base_summary.tags,
        core_points=base_summary.core_points,
        quotes=base_summary.quotes,
        actions=base_summary.actions,
        transcript_summary=base_summary.transcript_summary,
        doubao_response=response,
    )
    note_path = write_note(
        vault_path=config.vault_path,
        base_folder=config.base_folder,
        taxonomy=config.taxonomy,
        video=video,
        transcript=transcript,
        summary=summary,
    )
    StateStore(config.processed_file, config.failures_file).mark_processed(video.video_id, note_path)
    cleanup_pending(config.doubao_pending_dir, video_id)
    logging.info("导入豆包反馈并写入笔记: %s", note_path)
    return note_path


def build_fallback_text(video: VideoItem) -> str:
    return "\n".join(
        [
            f"标题/描述：{video.title}",
            f"作者：{video.author}",
            "说明：当前视频音频未能完成 ASR 转写，本笔记先基于抖音标题、描述和标签生成，后续可重试转写后替换。",
        ]
    )
