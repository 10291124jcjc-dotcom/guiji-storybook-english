---
name: guiji-storybook-english
description: "把生活场景、童话、英语短句或现有剧本做成真人电影感三句英语微短剧或二维绘本英语动画。用户要复用同一角色拍下一集、只换演员或剧本、生成独立参考图和分时提示词，或制作带词义音标的双语教学视频时使用。可选 Renoise MCP、MAGI-2、MiniMax 或 OpenRouter。"
---

# 英语情景短片

先沿用用户选好的画风、角色、台词、时长和工具。用户只想看剧本、图、提示词或报价时，停在指定阶段。新需求未指定风格时，按题材提议一种，给出可直接审阅的第一版。

## 1. 选样片，写能看懂的动作

- **真人童话或日常口语**用[雨夜小屋](examples/rainy-cottage/README.md)。默认参考 9:16、23 秒，开场有需求，连续演出三句和三个结果，末尾留一个回忆问题。按[真人拍法与改编](references/remix.md)确定视线、机位、动作切点和发声人。
- **手绘角色或单词启蒙**用[买苹果](examples/apple-stall/script-and-prompt.md)。默认参考 16:9、17 秒。按[绘本剧本](references/episode-script.md)让提问得到一个可见答案，按[绘本画风](references/style-and-cast.md)核对线条和底色。新角色参考[晴天找围巾](examples/sunny-scarf/README.md)。

## 2. 换剧本、换人或两项一起换

拿到自然语言需求后，主动为新一集整理文件，保留已通过的原件。工作文件放在用户项目的独立目录，脚本和示例路径以本 Skill 根目录为准。

- 只换剧本，保留已确认的角色图、服装和音色。替换整组 `shots`、声音和题目。把每句对应的动作结果、下镜起始状态写全。场景或道具变了，只补变化的图。
- 只换人物，保留分镜时间和对白，按 `guest`、`host` 等角色位置改名字、造型、图和音色。检查称谓、代词、身高、衣物、道具操作是否仍合理。需要改原话时先标给用户看。
- 两项都换，先定新动作，再列最少素材。用内置 ImageGen 按样片同类图出单独的人物、空景和道具参考。人物三视图对应同一人，空景无人。确认造型后再生成视频。
- 参考[改编示例和命令](references/remix.md)，用 `scripts/remix.py` 写出新集，`scripts/episode.py` 检查时间、图和提示词。Windows 跨盘输出或需要独立素材包时，给 `remix.py` 加 `--copy-images`。核对换掉的旧人名、旧图链接和旧台词全部清除。绘本也提供 [episode.json](examples/apple-stall/episode.json)，可用相同命令改编。

## 3. 生成与验收

按[生成流程](references/generation.md)选一条通路。Renoise MCP 使用当次上传的素材 ID。走 [API](references/video-api.md) 用有权提交的 HTTPS 图片，OpenRouter 先[按能力查型号](references/openrouter.md)。不能把 MCP 引用直接发给 HTTP 接口。

能容纳整集时优先一次生成。确需拆段时，在动作结束处切，给下段补开场状态。展示最终提示词、模型、规格、每段引用和总费用，按用户对本次费用的明确授权提交。记录任务 ID，超时续查，不重复扣费。

拿到视频后逐句听，检查脸、手、位置、物品、英语、中文和说话人。按实际发声重新计时，用 `scripts/bilingual_subtitles.py` 输出 ASS 或带字幕 MP4。交付可播放视频并说明可见偏差。
