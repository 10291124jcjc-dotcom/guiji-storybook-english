# 小红帽的雨夜 · 真人情景英语

[播放 23 秒有声成片](https://raw.githubusercontent.com/10291124jcjc-dotcom/guiji-storybook-english/main/examples/rainy-cottage/rainy-cottage-23s.mp4) · [仓库内查看 MP4](rainy-cottage-23s.mp4) · [下载双语字幕](rainy-cottage.srt)

[![实片片段，无声预览](preview.gif)](rainy-cottage-23s.mp4)

在雨夜里，女孩提篮敲门，外婆请她进屋、脱外套、擦头发。下一句跟着上一步的结果走。五张 ImageGen 图配一条提示词，Renoise MCP 调用 MAGI-2 一次生成，竖屏 1080 × 1920，字幕后加。预览动图只节选部分画面。

## 先看五张图

| 小红帽 | 外婆 | 屋外 | 屋内 | 道具 |
|---|---|---|---|---|
| [![小红帽](images/girl.png)](images/girl.png) | [![外婆](images/grandma.png)](images/grandma.png) | [![屋外](images/exterior.png)](images/exterior.png) | [![屋内](images/interior.png)](images/interior.png) | [![道具](images/props.png)](images/props.png) |
| `guest` | `host` | `outside` | `room` | `props` |

[五张图的出图提示词](image-prompts.txt) · [实测视频提示词](prompt.txt) · [按实片校准的字幕](subtitle-cues.json)

## 按成片看三个动作

| 字幕时间 | 台词 | 画面要回答的问题 |
|---|---|---|
| 3.56–5.28 | Come inside! ／ 快进来！ | 外婆一让，孩子有没有迈过门槛？ |
| 6.28–9.20 | Take off your coat. ／ 脱下外套。 | 衣扣解开后，外套挂在哪里？ |
| 13.44–16.12 | Dry your hair. ／ 擦干头发。 | 毛巾有没有从外婆手里递到孩子头发上？ |
| 20.64–22.84 | Do you get it? ／ 你学会了吗？ | 结尾换孩子看镜头提问。 |

实片有两处偏差。开门时外婆短暂出现在门外。前两句有中英口播，第三句只听到英文，中文由字幕补足。需要全程双语口播时，单独核听第三句，必要时补录或重新生成。

## 改成下一集

`prompt.txt` 保留实测文字，用方括号代替当时的私有素材 ID。[episode.json](episode.json) 是为换人、换剧本重新整理的版本，增加了门内站位和分段开场状态。两份提示词有差别，同一份提示词再次生成也会有变化。

试试第二集[我的篮子呢？](find-basket.json)。它有可执行的剧本和对应的四张图，还没有生成视频。按[改编指南](../../references/remix.md)操作。若选择 API，[网址对照表](urls.example.json)只对应本页的五张公开图片。
