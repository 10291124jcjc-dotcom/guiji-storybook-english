# 真人童话与绘本英语短片 Skill

把一句英语变成一个看得懂的动作。外婆说 **Take off your coat.** 孩子解开衣扣，外套挂到窗边。教 **One, two, three.** 就让苹果一颗一颗落进空盘。

<table>
<tr><th>真人童话 · 小红帽的雨夜</th><th>二维绘本 · 小鸭买苹果</th></tr>
<tr><td align="center"><a href="https://raw.githubusercontent.com/10291124jcjc-dotcom/guiji-storybook-english/main/examples/rainy-cottage/rainy-cottage-23s.mp4"><img src="examples/rainy-cottage/preview.gif" width="216" alt="孩子敲门、进屋，与外婆学习三句英语"></a></td><td align="center"><a href="https://raw.githubusercontent.com/10291124jcjc-dotcom/guiji-storybook-english/main/examples/apple-stall/apple-stall-17s.mp4"><img src="examples/apple-stall/counting-preview.gif" width="384" alt="小鸭买三个苹果，逐个数数"></a></td></tr>
<tr><td align="center"><a href="https://raw.githubusercontent.com/10291124jcjc-dotcom/guiji-storybook-english/main/examples/rainy-cottage/rainy-cottage-23s.mp4">看 23 秒有声成片</a> · <a href="examples/rainy-cottage/README.md">五张图和提示词</a></td><td align="center"><a href="https://raw.githubusercontent.com/10291124jcjc-dotcom/guiji-storybook-english/main/examples/apple-stall/apple-stall-17s.mp4">看 17 秒有声成片</a> · <a href="examples/apple-stall/script-and-prompt.md">四张图和提示词</a></td></tr>
</table>

两条样片均用 ImageGen 制作参考图，经 Renoise MCP 调用 MAGI-2 各生成一次，再按实际发声加双语字幕。动图是无声节选。点击可播放或下载完整 MP4。

## 装好后怎么说

将仓库放到 Codex 的 skills 目录。以 Windows PowerShell 为例，已有安装请先核对本地改动，再更新原目录。

```powershell
git clone https://github.com/10291124jcjc-dotcom/guiji-storybook-english.git "$env:USERPROFILE/.codex/skills/guiji-storybook-english"
```

新开会话，选一句直接用。你可以只给题材，让 Skill 整理剧本、列图、出提示词。

**换剧本，保留人物**

> $guiji-storybook-english 沿用小红帽、外婆和木屋，拍《我的篮子呢？》。用三个动作教孩子问位置、听指令、找到东西。23 秒竖屏，先给我看剧本和提示词。

**换人物，保留剧本**

> $guiji-storybook-english 保留《小红帽的雨夜》的台词和切点，把两个人换成穿蓝外套的男孩和爷爷。先用 ImageGen 出两张人物三视图。屋内、屋外、道具图沿用，声音也跟着人物换。

**换人物和剧情**

> $guiji-storybook-english 保留绘本画风。雨天变晴天，小兔和小熊在湖边找红围巾，教 It’s under the bench. 用仓库里的晴天素材，先预览 17 秒提示词。

## 免费在本地试改剧本

在仓库根目录运行，使用 Python 3.10+ 标准库，不用密钥。第一条把原集改成新集，第二条打印整集提示词和实际要用的图。想换演员用 `--cast`，可和 `--story` 一起用。Windows 跨盘创建新集，或需要把图一起打包时，加 `--copy-images`。

```sh
python scripts/remix.py examples/rainy-cottage/episode.json --story examples/rainy-cottage/find-basket.json --output work/next/episode.json
python scripts/episode.py work/next/episode.json
```

[换人换剧本完整示例](references/remix.md) · [真人五张参考图](examples/rainy-cottage/README.md) · [绘本画风](references/style-and-cast.md) · [晴天找围巾素材](examples/sunny-scarf/README.md)

## 接哪种视频模型

| 通路 | 使用方式 |
|---|---|
| [Renoise MCP](references/generation.md) | 用登录后的插件上传本集图片，绑定真实素材 ID，先看报价再生成。两条样片走这条路线。 |
| [MAGI-2 官方 API](references/video-api.md) | Sand AI 国际站与国内站各用对应密钥，23 秒样片可整条预览。保留 Kie.ai 代理适配。 |
| [OpenRouter](references/openrouter.md) | 按时长、画幅、图数、分辨率和原生音频筛选 Seedance、Wan、Gemini Omni、Veo 等型号。多图参考和单首帧分别处理。 |
| [MiniMax H3](references/video-api.md) | 示例在挂好外套时切成 10 秒和 13 秒。第二段自动从 0 开始，带入衣服、藤篮和演员的状态。 |

```sh
python scripts/openrouter_models.py --duration 23 --ratio 9:16 --resolution 1080p --images 5 --audio
python scripts/video_api.py --provider magi2 preview --model magi-2 --episode examples/rainy-cottage/episode.json --image-map examples/rainy-cottage/urls.example.json
```

第一条只查公开目录，第二条只做本地请求预览。API 路线已检查请求和模拟回包，未逐家付费生成。真实出片需自备相应权限和额度，提交前核价。生成效果、口型和双语发声需逐句验收。

## 加字幕

真人版用金色中英大字，下面配单词、音标和词义。绘本版用白色双行字幕。新集需按实际音轨重排时间。出 ASS 只用 Python，烧入 MP4 需 FFmpeg、ffprobe、libass 和对应字体。[拼接、验片和字幕命令](references/generation.md) · [离线测试](tests)

```sh
python scripts/bilingual_subtitles.py examples/rainy-cottage/subtitle-cues.json rain.ass --duration 23
python -m unittest discover -s tests
```
