#!/usr/bin/env python3
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional

from cookie_utils import load_cookie_header


FAVORITE_URL = "https://www.douyin.com/aweme/v1/web/aweme/favorite/"
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/148.0.0.0 Safari/537.36"
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Douyin favorite videos as workflow JSON.")
    parser.add_argument("--cookie-file", required=True)
    parser.add_argument("--max-count", type=int, default=20)
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args()

    try:
        cookie = load_cookie_header(Path(args.cookie_file))
        payload = fetch_favorites(cookie, args.max_count, args.timeout)
        videos = normalize_favorites(payload)[: args.max_count]
    except Exception as exc:
        print(f"导出抖音收藏夹失败: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(videos, ensure_ascii=False, indent=2))
    return 0


def fetch_favorites(cookie: str, max_count: int, timeout: int) -> Dict:
    params = {
        "device_platform": "webapp",
        "aid": "6383",
        "channel": "channel_pc_web",
        "pc_client_type": "1",
        "version_code": "170400",
        "version_name": "17.4.0",
        "cookie_enabled": "true",
        "browser_language": "zh-CN",
        "browser_platform": "MacIntel",
        "browser_name": "Chrome",
        "browser_version": "148.0.0.0",
        "browser_online": "true",
        "engine_name": "Blink",
        "engine_version": "148.0.0.0",
        "os_name": "Mac OS",
        "os_version": "10.15.7",
        "cpu_core_num": "10",
        "device_memory": "16",
        "platform": "PC",
        "downlink": "10",
        "effective_type": "4g",
        "round_trip_time": "50",
        "count": str(max_count),
        "max_cursor": "0",
    }
    url = FAVORITE_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url)
    request.add_header("Cookie", cookie)
    request.add_header("User-Agent", USER_AGENT)
    request.add_header("Referer", "https://www.douyin.com/user/self?showTab=favorite_collection")
    request.add_header("Accept", "application/json, text/plain, */*")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    return json.loads(data)


def normalize_favorites(payload: Dict) -> List[Dict]:
    aweme_list = payload.get("aweme_list") or payload.get("aweme_list_v2") or []
    if not isinstance(aweme_list, list):
        raise RuntimeError("接口响应缺少 aweme_list")
    videos = []
    for item in aweme_list:
        if not isinstance(item, dict):
            continue
        video_id = str(item.get("aweme_id") or item.get("group_id") or "").strip()
        if not video_id:
            continue
        title = (
            item.get("desc")
            or item.get("preview_title")
            or item.get("share_info", {}).get("share_title")
            or "未命名抖音视频"
        )
        author = item.get("author") or {}
        author_name = author.get("nickname") or author.get("unique_id") or "未知作者"
        url = item.get("share_url") or f"https://www.douyin.com/video/{video_id}"
        audio_url = extract_audio_url(item)
        videos.append(
            {
                "video_id": video_id,
                "title": title,
                "author": author_name,
                "url": url,
                "audio_url": audio_url,
            }
        )
    return videos


def extract_audio_url(item: Dict) -> Optional[str]:
    music = item.get("music") or {}
    for key in ["play_url", "cover_hd", "cover_large"]:
        url = first_url(music.get(key))
        if url:
            return url
    video = item.get("video") or {}
    for key in ["play_addr", "download_addr"]:
        url = first_url(video.get(key))
        if url:
            return url
    return None


def first_url(value) -> Optional[str]:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        url_list = value.get("url_list") or []
        if isinstance(url_list, list) and url_list:
            return str(url_list[0])
        if value.get("uri"):
            return str(value["uri"])
    return None


if __name__ == "__main__":
    raise SystemExit(main())
