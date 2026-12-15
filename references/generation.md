# 生成、验片和字幕

## 生成前

先读出本集的分时提示词、要使用的图片和顺序。以下命令从仓库根目录运行，不上传。

```sh
python scripts/episode.py examples/rainy-cottage/episode.json
python scripts/episode.py examples/rainy-cottage/episode.json --section 10:23
python scripts/episode.py examples/apple-stall/episode.json
```

图只定义造型、空间或物品，运动交给文字。把人物三视图明确成一个人，道具图只在规定的镜头引入物品。保持同一角色的指向、服装、声音。镜头里写清楚谁说话，谁听，动作结束后画面是什么。先生成无字干净画面。

## Renoise MCP

两部样片使用这条通路。[安装说明](https://renoise.ai/docs/codex) · [插件仓库](https://github.com/renoise-ai/renoise-plugins-official)

1. 插件连接后用 `get_account` 核对额度，按当前工具要求由 `search_skills` 找工作流。新剧本配独立图片时加载 `director`，再读 `model-routing` 和其中的 `references/video.md`。用 `list_models` 查目标型号的实时能力。示例任务按 `magi-2-cn` 编排。
2. 用 `upload_files` 上传本集用到的定妆、场景和物品图。用当次返回的整数 ID 制作 `work/ids.local.json`，键为上一步列出的 `images` 键。下面的数字仅说明格式，实际操作必须替换。分段时只放本段用到的键。

```json
{"guest":101,"host":102,"outside":103,"room":104,"props":105}
```

3. 生成待估价任务。脚本只在本地把提示词和引用表配对，每个 `@material:数字` 对应一个 `reference_image`。这里不传素材路径或视频。仅在明确要复用样片的 1080p 规格时加 `--resolution 1080p`，省略时按平台默认。

```sh
python scripts/episode.py examples/rainy-cottage/episode.json --mcp-ids work/ids.local.json --output work/estimate.local.json
```

4. 检查任务中每个 ID 是否与本次上传的内容一致，尤其是开头和每镜出场的角色。MAGI-2 用原生音轨，声音写在提示词里。此脚本只准备 MCP 参数，实际提交通过已登录的插件。
5. 用 `estimate_cost` 传完整 `tasks`。展示最终提示词、规格、图、总价和余额。收到对本次任务的授权后，用返回的同一组任务调用一次 `create_tasks`。保存 ID，`wait_tasks` 到结束，`download_results` 取视频。超时先查原任务。换规格或重跑会产生新费用，先核价。

## API 和分段

HTTP 接口参照[API 用法](video-api.md)。先核时长、图片数量、比例和音轨。换到时长较短的模型时，在动作完成的位置切。例如 23 秒样片第 10 秒，外套在钩上、篮子在长凳上，第二段从拿毛巾开始。两段复用相同的角色和室内图，第二段去掉屋外图。若要连续配音，检查音高、语速和说话者，必要时统一后期配音。

当两段都有声音且画幅相同，先逐帧看交接动作，确认不需要再裁切后可在本地拼接。示例把第一段和第二段的时间戳分别归零。

```sh
ffmpeg -n -i part1.mp4 -i part2.mp4 -filter_complex "[0:v]setpts=PTS-STARTPTS[v0];[0:a]asetpts=PTS-STARTPTS[a0];[1:v]setpts=PTS-STARTPTS[v1];[1:a]asetpts=PTS-STARTPTS[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" -map "[v]" -map "[a]" -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -movflags +faststart joined.mp4
```

## 听完再做字幕

检查能否播放，画幅、时长和音轨是否正确。逐句听原声，标出漏词、重复、错人。看开头、切点和结尾。计数场景看空盘、每次放入后数量和交付数。位置场景看物品在说到的位置。再给字幕定时。提前出字幕会泄露找东西和数数的答案。

- [绘本](../examples/apple-stall/subtitle-cues.json)横版两行，英文大、中文小，白字深描边。
- [真人](../examples/rainy-cottage/subtitle-cues.json)用 `"style":"cinematic"`。每条有 `start/end/en/zh`，教学句可加 `word/ipa/meaning`，音标不用写方括号。结尾用 `"kind":"question"`。金色句子配词义、音标，提问切到白字。字体默认 Noto Serif SC 和 Arial，可通过 `--english-font`、`--chinese-font`、`--ipa-font` 替换。根据实际字宽和人脸位置再调整字号、纵坐标。换句子时先移除样片的逐句字号覆盖。

```sh
python scripts/bilingual_subtitles.py examples/apple-stall/subtitle-cues.json apple.ass --duration 17
python scripts/bilingual_subtitles.py examples/rainy-cottage/subtitle-cues.json rain.ass --duration 23
python scripts/bilingual_subtitles.py work/cues.json work/final.ass --duration 23 --video joined.mp4 --output-video work/final.mp4
```

前两条只生成字幕。最后一条需装有 ffprobe 和支持 libass 的 FFmpeg，输入为新视频和重新对时的 JSON。样片 MP4 已经烧录字幕，别再叠一遍。导出后按手机宽度检查字是否被裁、是否遮脸，以及最后一个字有没有被切掉。
