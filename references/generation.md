# 视频生成、验片和字幕

## 把本集变成同一份任务

生成提示词以一段风格描述开头。随后写场景、各角色定妆和道具分别对应哪张参考图。把每张图用成一种输入，不从剧情前后状态拼图。再用时间段写镜头、画面动作和逐字英文对白。指定谁讲话、人物和物件的位置、每次动作后道具的数量或状态。配合故事保留轻环境声，生成时留空字幕，方便后期对实际发声贴字幕。

《小鸭买苹果》已在 MAGI-2 跑通 17 秒、16:9、1080p、四张图片参考以及原生英文对白与雨声：[实测剧本和提示词](../examples/apple-stall/script-and-prompt.md)。接入其他服务时，用相同的文字和独立图片，按接入能力调整参数。

## 走 Renoise MCP

已装插件时，先调用 `get_account` 和 `list_models` 核对余额与实时能力。首次连接可以在 Codex 桌面端发送安装指令，按插件界面登录。

```text
Install plugin from the repo https://github.com/renoise-ai/renoise-plugins-official
```

[Renoise 安装文档](https://renoise.ai/docs/codex) · [官方插件仓库](https://github.com/renoise-ai/renoise-plugins-official)

1. 读 Renoise 的 model-routing 工作流，找已选型号的实时配置。实测型号是 `magi-2-cn`。
2. 上传通过的参考图，绑定 `reference_image`。提示词用当前任务拿到的素材引用，并写出每张图的用途。本集的背景、狐、小鸭和苹果分别绑定。
3. 按实际规格估价，按用户对本次费用的授权提交 `create_tasks`。保存任务 ID，等生成完成，再下载。MAGI-2 在本次用原生英文对白，声音跟随文字里的台词和角色。
4. 走 OpenRouter、MiniMax、Kie.ai 或自有接口时，按 [第三方 API 接法](video-api.md) 查模型能力并配置请求。长于模型单次上限时，先确定缩短整条或分段，复用同一套角色和背景。

## 核对成片

确认画风、人物和说话人、英语台词与动作的一致性。计数类重点检查空容器、每次数完的可见数量、最后交付的数量。找东西检查位置句和实物位置是否一致。技术上检查实际时长、画幅、可播放性及音轨。若发现问题，先确定出在参考图、剧本、动作还是声音，修正对应部分再决定是否生成。

对白核对完，再按实际音轨写时间戳 JSON。English 字体大一点，中文字体小一点，两行居中，白字深描边。可仅输出 ASS，也可直接生成 H.264/AAC MP4。需要 Python 3 和带 libass 的 FFmpeg，建议按脚本帮助确认本机字体与参数。

```text
python scripts/bilingual_subtitles.py examples/apple-stall/subtitle-cues.json apple.ass --duration 17
python scripts/bilingual_subtitles.py cues.json final.ass --duration 17 --video generated.mp4 --output-video final.mp4
```

字幕模板：[苹果篇实测时间戳](../examples/apple-stall/subtitle-cues.json)。
