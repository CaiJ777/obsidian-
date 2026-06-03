# 自动化运行

## 手动执行

```bash
cp config.example.yaml config.yaml
cp .env.example .env
export ALIYUN_API_KEY="你的阿里云百炼 API Key"
python3 -m douyin_obsidian --config config.yaml validate-config
python3 -m douyin_obsidian --config config.yaml prepare-doubao
```

## 豆包半自动回填

默认配置使用 `summarizer.provider: "doubao_manual"`。执行 `prepare-doubao` 后会生成：

```text
state/doubao_pending/<video_id>.json
tmp/doubao_prompts/<video_id>.md
```

把 prompt 文件内容粘贴到豆包助手，使用专家模式总结。将豆包返回保存为 Markdown 后执行：

```bash
python3 -m douyin_obsidian --config config.yaml import-doubao --video-id <video_id> --response-file tmp/doubao_response.md
```

导入成功后，脚本会按 Obsidian 标准模板结构写入笔记，并标记该视频已处理。

## 浏览器豆包执行方案

当 in-app Browser 已经具备抖音和豆包登录态时，可以走浏览器方案：

1. 打开抖音收藏夹页面。
2. 进入指定收藏夹，读取视频链接和页面可见文案。
3. 打开豆包并切换到 `思考` 模式。
4. 将视频链接、文案和输出结构要求发送给豆包。
5. 读取豆包 Markdown 结果，写入 Obsidian 的 `抖音笔记/<分类>/`。

如出现登录、验证码、扫码或授权页面，应暂停自动操作，提示用户手动完成后再继续。详细说明见 [browser-doubao-workflow.md](browser-doubao-workflow.md)。

## 收藏夹适配器约定

`douyin.favorites_command` 必须向标准输出打印 JSON：

```json
[
  {
    "video_id": "7340000000000000000",
    "title": "视频标题",
    "author": "@作者",
    "url": "https://www.douyin.com/video/7340000000000000000",
    "audio_url": "https://example.com/audio.mp3"
  }
]
```

如果没有 `audio_url`，系统会调用 `douyin.media_command`，并把视频 URL 追加为最后一个参数。该命令必须输出：

```json
{"audio_url": "https://example.com/audio.mp3"}
```

阿里云百炼 Paraformer 录音文件识别需要可公网访问的音频 URL。本地音频文件需要先通过你自己的适配器上传到 OSS 或其他可访问地址。

## cron 示例

如需定时只准备豆包提示词，可每小时执行一次：

```cron
0 * * * * cd /Users/apple/Documents/obsidian自动化 && /usr/bin/env bash -lc 'export ALIYUN_API_KEY="你的 Key"; python3 -m douyin_obsidian --config config.yaml prepare-doubao >> logs/cron.log 2>&1'
```

## launchd 示例

将以下内容保存为 `~/Library/LaunchAgents/com.local.douyin-obsidian.plist` 后加载：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.local.douyin-obsidian</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/env</string>
    <string>bash</string>
    <string>-lc</string>
    <string>cd /Users/apple/Documents/obsidian自动化 && export ALIYUN_API_KEY="你的 Key"; python3 -m douyin_obsidian --config config.yaml prepare-doubao</string>
  </array>
  <key>StartInterval</key>
  <integer>3600</integer>
  <key>StandardOutPath</key>
  <string>/Users/apple/Documents/obsidian自动化/logs/launchd.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/apple/Documents/obsidian自动化/logs/launchd.err.log</string>
</dict>
</plist>
```
