# 绘本英语短动画 Skill

[![小鸭买苹果，MAGI-2 计数镜头预览](examples/apple-stall/counting-preview.gif)](examples/apple-stall/apple-stall-17s.mp4)

[播放完整 17 秒有声示例](examples/apple-stall/apple-stall-17s.mp4) · [实测剧本和提示词](examples/apple-stall/script-and-prompt.md)

给一句英语或一个生活场景，做成 15–20 秒左右的二维绘本短动画。让角色真的完成一件事，把英语拍成可见的动作。角色、天气和地点随本集剧本调整，出图沿用同一套线条、色块和绘本质感。

## 安装

想先试跑剧本和参考图流程，可以直接[在线试跑绘本英语短动画](https://socialistic.ai/zh/skill/guiji-storybook-english-564210?utm_source=github&utm_medium=readme&utm_campaign=20261204-kids-story-video-tools&utm_content=hyperlink)；本地使用时把仓库放到 Codex 的 skills 目录。Windows 默认路径可以这样安装，已有同名 Skill 时先核对其位置再更新。

```powershell
git clone https://github.com/10291124jcjc-dotcom/guiji-storybook-english.git "$env:USERPROFILE/.codex/skills/guiji-storybook-english"
```

新开一个会话，输入：

> $guiji-storybook-english 用小兔和小熊做一条约 17 秒的晴天绘本英语短片。小兔找红围巾，教 “It’s under the bench.” 先出剧本和独立参考图。

## 制作流程

1. **写剧本**，先有一件生活小事、一句关键英语和看得见的结果。[剧本模板](references/episode-script.md)
2. **出参考图**，用内置 ImageGen 画空景、角色、道具。用随仓库附带的参考图锁定画法。[画风和换角色](references/style-and-cast.md)
3. **生成视频**，把文字和独立参考图一起提交。可以走 Renoise MCP，也可以接 OpenRouter、MiniMax、Kie.ai 或兼容的第三方 REST 接口。任务的时长、参考图和音频参数按具体型号核对。[生成流程](references/generation.md) · [第三方 API 配置](references/video-api.md)
4. **验片并加字幕**，检查台词、动作、数量和角色一致性，按实际音轨加英文大字和中文小字。[字幕脚本](scripts/bilingual_subtitles.py)

[晴天找围巾](examples/sunny-scarf/README.md)展示了如何替换背景、人物和道具。雨天买苹果是一次 MAGI-2 成片实测。第三方配置依据各家官方接口文档，收费生成由使用者按自己的接口和授权执行。
