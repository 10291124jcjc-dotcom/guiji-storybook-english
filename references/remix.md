# 换剧本和换人物

可以直接让 Skill 按自然语言改。下面的命令让你在付费生成前检查提示词、引用和时长，在仓库根目录执行。所有脚本示例保留原文件，输出请使用新路径。

## 只换剧情

> 保留小红帽、外婆和雨夜木屋。这一集学问东西在哪儿。小红帽在长凳下找回篮子，结尾让观众回忆位置。先看提示词。

先给物品设定唯一位置，再安排观众见到它的时机。用[第二集剧本](../examples/rainy-cottage/find-basket.json)替换原集的标题、镜头和声音，沿用房间和角色。`outside` 保留在素材库，整段提示词只用四张图。

```sh
python scripts/remix.py examples/rainy-cottage/episode.json --story examples/rainy-cottage/find-basket.json --output work/basket/episode.json
python scripts/episode.py work/basket/episode.json
```

| 时段 | 镜头和动作 | 说话人 |
|---|---|---|
| 0–6 秒 | 油灯旁留着空位，切近景，摊开双手 | 孩子问 Where’s my basket? |
| 6–10 秒 | 双人中景，手指向长凳底部，凳下不入画 | 长辈说 Look under the bench. |
| 10–17 秒 | 贴地机位，先看到藤篮，再看到拿起后空掉的凳下 | 孩子说 I found it! |
| 17–23 秒 | 提篮站起，看镜头停一拍 | 孩子问 Where was it? |

## 只换角色

> 原来的雨夜剧情、三句台词和切点都不动。小红帽换成穿蓝外套的男孩，外婆换成爷爷。先出他们的定妆图，复用原来的两张空景和道具图。

1. 沿用[出图提示词](../examples/rainy-cottage/image-prompts.txt)中的真人摄影、年代和布光描述，替换人物特征。每人一张正面、侧面、背面定妆图，三视图同一人同一服装。可脱外套的镜头要说清内搭。新脸以本次确认的照片或虚构设定为准。
2. 确认衣服能完成原来的动作。外套要有可解的扣子，干发要有湿头发。角色变成一只动物或没有外套的机器人时，先把动作和台词调整到成立。
3. 新图存成 `work/boy.png` 和 `work/grandpa.png`。把下面的 JSON 存到 `work/cast.local.json`。只换一人就只留那个人的整项。这里的男孩、爷爷是示范设定，仓库没有附这两张新图。

```json
{
  "guest": {
    "name": "小路",
    "image": "boy.png",
    "look": "九岁男孩，栗色短发，靛蓝羊毛外套，领口黄铜扣，内搭长袖棉衫和长裤，棕靴。",
    "voice": "清亮自然的男童声"
  },
  "host": {
    "name": "爷爷",
    "image": "grandpa.png",
    "look": "银白短发，圆眼镜，深褐针织背心，浅色衬衣。",
    "voice": "温和偏低的年长男声，中英文清楚，语速平稳"
  }
}
```

```sh
python scripts/remix.py examples/rainy-cottage/episode.json --cast work/cast.local.json --output work/new-cast/episode.json
python scripts/episode.py work/new-cast/episode.json
```

同样可换 `room`、`outside`、`props`，这三项省略 `voice`。新图路径相对替换文件，生成的剧本以输出目录为基准重算相对路径。默认不复制图片，输出和图片需在同一盘。跨盘或要打包时，给 `remix.py` 加 `--copy-images`，将本集使用的图片一起复制到输出目录。换人后，API 同步换 `--image-map` 的对应网址，MCP 重新绑定新素材。文字音色只帮助保持风格，分段间仍要试听。

## 两项一起换，有现成素材可试

这条命令把绘本角色、天气、物品和剧本全部换掉。围巾版 `cast.json` 还包含长凳和围巾，需搭配 `story.json`。只想换绘本人物时，另存一份只含 `host` 和 `guest` 的配置。画法和画幅沿用旧集。

```sh
python scripts/remix.py examples/apple-stall/episode.json --story examples/sunny-scarf/story.json --cast examples/sunny-scarf/cast.json --output work/scarf/episode.json
python scripts/episode.py work/scarf/episode.json
```

## 自己写新剧本

- 参照 [episode.json](../examples/rainy-cottage/episode.json)。整集 `look` 写公共摄影和画风，`refs` 写角色及场地。人物的衣服、发型、声音写在对应的角色项。`action` 用 `{guest}`、`{host}` 等位置描述，避免把旧人名、性别或颜色写死在镜头里。
- `--story` 完整替换 `title`、`shots`、`sound`，需要时同时换 `look`、`ratio`。新增第三位角色要先在基础剧本的 `refs` 增加新键，如 `friend`。每个角色使用独立图片。`--cast` 用于替换已有键。
- 每个镜头写累计结束秒数 `end` 和 `action`。用儿童视线高度、越肩、手部特写等写明从哪里看、谁先动、动作停在哪儿。镜头之间用动作接起来。开门前后明确门内门外，帽子、外套、道具保持上个镜头结束时的位置。
- 有对白时加 `speaker`、`en`、`zh`，每条只给一个人开口，同一机位多句可连续写“保持机位”。`speaker` 要出现在动作的花括号里。`speak_zh` 为 `true` 时英文后接普通话，否则只说英文。中文仍可做字幕。
- 计划分段时，切点必须落在整数秒的镜头边界。在下一段的第一镜加 `resume`，交代人与物接下来从哪里动。`--section 10:23` 会把该段首镜改为从 0 秒开始，删除没用到的图片并重排编号。
- 换主题后检查提问有没有答案、台词和动作对不对、是否还引用上一集的物件。新字幕按新音频重排。脚本检查结构和文件，场景逻辑与画面仍需人工核对。
