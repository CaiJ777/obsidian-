# 抖音收藏夹自动整理到 Obsidian

本项目提供一个本地自动化骨架：读取抖音收藏夹新增视频，获取音频 URL，调用阿里云百炼 Paraformer 转写，生成结构化 Markdown，并直接写入 Obsidian vault。

## 当前能力

- `python -m douyin_obsidian validate-config`：校验配置、vault、Cookie、API Key。
- `python -m douyin_obsidian run-once`：执行一轮收藏夹处理。
- `python -m douyin_obsidian prepare-doubao`：拉取 1 条收藏、调用百炼转写并生成可粘贴给豆包的提示词。
- `python -m douyin_obsidian import-doubao --video-id <id> --response-file <path>`：导入豆包反馈并写入 Obsidian。
- `python -m douyin_obsidian retry-failed`：重试失败队列里仍存在于收藏夹列表的视频。
- 浏览器豆包执行方案：通过 in-app Browser 读取抖音收藏夹页面，交给豆包思考模式整理，再写入 Obsidian。详见 [docs/browser-doubao-workflow.md](docs/browser-doubao-workflow.md)。
- 增量处理：`state/processed.json` 记录已处理视频。
- 失败不中断：`state/failures.json` 记录失败阶段和错误。
- 直接写 Obsidian Markdown，不依赖 Obsidian 插件。

## 快速开始

```bash
cp config.example.yaml config.yaml
cp .env.example .env
export ALIYUN_API_KEY="你的阿里云百炼 API Key"
python3 -m douyin_obsidian --config config.yaml validate-config
python3 -m douyin_obsidian --config config.yaml prepare-doubao
```

`config.example.yaml` 使用 JSON-compatible YAML 格式，首版直接由 Python 标准库解析。修改时请保持合法 JSON 语法。

## 外部适配器边界

首版不内置验证码绕过、登录自动化或视频上传能力。你需要提供：

- 抖音 Cookie 文件：用于你自己的收藏夹导出脚本。
- `douyin.favorites_command`：输出收藏夹 JSON；仓库已提供一个基于抖音 Web 收藏接口的 best-effort 脚本 `scripts/export_douyin_favorites.py`。
- `douyin.media_command`：当收藏夹 JSON 没有 `audio_url` 时，输出可公网访问的音频 URL。

阿里云百炼 Paraformer 录音文件识别要求音频 URL 可被服务端访问。本地音频需要先通过适配器上传到 OSS 或其他可访问地址。

如果 ASR 因配乐、受限链接或无有效语音片段失败，`summarizer.allow_title_fallback: true` 会先基于标题/描述生成占位知识笔记，避免整条入库失败。

## 豆包半自动总结流程

当前默认配置使用 `summarizer.provider: "doubao_manual"`：

1. 执行：

```bash
python3 -m douyin_obsidian --config config.yaml prepare-doubao
```

2. 打开输出的 `tmp/doubao_prompts/<video_id>.md`，复制全文到豆包助手，选择专家模式总结。
3. 将豆包输出保存为本地 Markdown 文件，例如 `tmp/doubao_response.md`。
4. 导入反馈并写入 Obsidian：

```bash
python3 -m douyin_obsidian --config config.yaml import-doubao --video-id <video_id> --response-file tmp/doubao_response.md
```

`state/doubao_pending/<video_id>.json` 会保存待回填的视频元数据和转写内容。只有 `import-doubao` 成功后，视频才会被标记为已处理。

## 浏览器豆包执行方案

当前暂定方案是：

1. 用 in-app Browser 打开抖音收藏夹。
2. 遇到登录、验证码、扫码或授权时暂停，让用户手动认证。
3. 进入指定收藏夹并读取视频链接和页面可见文案。
4. 打开豆包，必要时由用户完成登录。
5. 切换豆包到 `思考` 模式。
6. 知识专业类按“抖音视频笔记标准模板”整理；其他内容按“核心要点 + 思维导图结构”整理。
7. 将豆包输出写入 Obsidian 的 `抖音笔记/<分类>/`。

完整操作细节见 [docs/browser-doubao-workflow.md](docs/browser-doubao-workflow.md)。

## 收藏夹 JSON 协议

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

## Obsidian 输出

笔记会写入：

```text
<vault_path>/<base_folder>/<分类 folder>/<标题>.md
```

同名文件会追加视频 ID。frontmatter 包含 `title`、`source`、`author`、`url`、`video_id`、`category`、`tags`、`processed_at`。

## 自动化

cron 和 launchd 示例见 [docs/automation.md](docs/automation.md)。
