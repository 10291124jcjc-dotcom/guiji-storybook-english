# 通过 OpenRouter 选视频模型

在仓库根目录执行。先用这个命令看哪些模型能一次生成《小红帽的雨夜》。它只读取[公开视频模型目录](https://openrouter.ai/api/v1/videos/models)，无需密钥，不会发送图片、提示词或创建视频任务。

```powershell
python scripts/openrouter_models.py --duration 23 --images 5 --ratio 9:16 --resolution 1080p --audio
```

2026-12-15 核对时，符合上面条件的有 `bytedance/seedance-2.5`、`alibaba/wan-3.0`、`alibaba/happywan`、`alibaba/happywan-prime`。这里验证的是公开参数。仓库中的 23 秒样片使用 MAGI-2，未对上述四个模型逐一付费出片。

## 先分清多图参考和单张首帧

- **多图参考**。默认的 `--image-mode reference` 发送 `input_references`。本集用五张独立素材，依次为小红帽、外婆、屋外、室内和道具。换人时替换对应定妆图和剧本里的描述。单张参考图也可以走此模式。
- **单张首帧**。`--image-mode first-frame` 发送 `frame_images`，且 `frame_type` 为 `first_frame`。先做一张与输出画幅相同的真实开场画面，例如女孩提着藤篮站在雨中的木门前。首帧自然进入正片，避免把人物三视图、素材拼贴或空景当开场。用单独一份提示词，写清后续出场的人物和动作，删掉对其他素材编号的引用。

[OpenRouter 视频 API](https://openrouter.ai/docs/api_reference/videos) 把两类输入分开定义。`supported_frame_images` 描述首尾帧，`input_modalities` 中的 `image` 说明能接收图片。两者均未给出参考图张数。脚本按具体模型另查下表的参考图限制，未核实的型号会显示 `unverified`，指定 `--images` 做参考图检查时会拦下。首帧模式单独检查 `first_frame`。

## 当前可选型号

下表给出仅使用图片作参考时的预检上限。时长、分辨率和画幅还会按实时目录核对。供应商可能另有图片尺寸、地区、人物或参数组合限制。

| OpenRouter ID | 单次时长 | 参考图 | 选用时留意 |
| --- | --- | --- | --- |
| [bytedance/seedance-2.5](https://openrouter.ai/bytedance/seedance-2.5) | 4–30 秒 | 30 | [字节官方限制](https://docs.byteplus.com/zh-CN/docs/ModelArk/create-video-generation-task-api)区分图片数和图、音、视频总数 |
| [bytedance/seedance-2.5-flash](https://openrouter.ai/bytedance/seedance-2.5-flash) | 4–30 秒 | 10 | 最高 720p，可试长片动作 |
| [bytedance/seedance-2.0](https://openrouter.ai/bytedance/seedance-2.0)、`-fast`、`-mini` | 4–15 秒 | 9 | 23 秒按动作断点拆开，Fast 和 Mini 最高 720p |
| [alibaba/happywan](https://openrouter.ai/alibaba/happywan)、[alibaba/happywan-prime](https://openrouter.ai/alibaba/happywan-prime) | 2–45 秒 | 50 | 可以整条提交 17 秒绘本或 23 秒真人剧 |
| [alibaba/wan-3.0](https://openrouter.ai/alibaba/wan-3.0) | 2–30 秒 | 10 | 见[阿里云参考图约束](https://help.aliyun.com/zh/model-studio/wan3-video-generation-api-reference)。[Wan 3.0 Prime](https://openrouter.ai/alibaba/wan-3.0-prime) 走首帧 |
| [google/gemini-omni-1.2-flash](https://openrouter.ai/google/gemini-omni-1.2-flash) | 3–15 秒 | 6 | [Google 指南](https://aistudio.google.com/docs/omni)列出最多两个角色，每个角色最多三张。可选 360p 试片 |
| [google/veo-3.1](https://openrouter.ai/google/veo-3.1) | 参考图 8 秒 | 3 | [同一主体的参考照](https://docs.cloud.google.com/gemini/platform/models/video/generate-videos-from-references)。[单首帧](https://docs.cloud.google.com/gemini/platform/models/veo/3-1-generate)可选 4、6、8 秒 |
| [minimax/hailuo-3](https://openrouter.ai/minimax/hailuo-3) | 5–15 秒 | 9 | OpenRouter 此路由列出 `2K`。直接接 [MiniMax V2](https://platform.minimax.io/docs/api-reference/video-generation-v2-create) 时使用另一套型号和参数 |
| [black-forest-labs/flux-3-1-video](https://openrouter.ai/black-forest-labs/flux-3-1-video) | 5–20 秒 | 8 | 模型默认带音轨 |
| [x-ai/grok-imagine-video-1.5](https://openrouter.ai/x-ai/grok-imagine-video-1.5)、[x-ai/grok-imagine-video](https://openrouter.ai/x-ai/grok-imagine-video) | 参考图分别最多 15、10 秒 | 14、7 | [参考图模式](https://docs.grok.com/developers/model-capabilities/video/reference-to-video)最高 720p |

## 查型号并离线预览

指定 `--model` 就能看到这个型号未通过的具体原因。省略 `--images` 时不核实参考图上限。`--audio` 要求原生音频，目录里的 `generate_audio` 表示默认值，脚本也会检查是否支持切换。音轨存在仍需验收说话人、口型与台词。

```powershell
# 测试一个 10 秒、五张参考图的片段
python scripts/openrouter_models.py --model google/gemini-omni-1.2-flash --duration 10 --images 5 --ratio 9:16 --resolution 720p --audio

# 另一种做法，先挑一张实际开场图，检查首帧模式
python scripts/openrouter_models.py --model google/veo-3.1 --image-mode first-frame --images 1 --duration 8 --ratio 9:16 --resolution 1080p --audio

# 保存可选模型的目录快照，方便离线核对
python scripts/openrouter_models.py --json | Set-Content -Encoding utf8 ./video-models.json
python scripts/openrouter_models.py --catalog ./video-models.json --duration 23 --images 5 --ratio 9:16 --resolution 1080p --audio
```

把五张图分别对应到一个本地 `image-map.json` 文件。下方示例地址仅用于预览。实际生成前换成服务端可读取的 HTTPS 链接，别把带签名的地址或密钥提交到仓库。

```json
{
  "guest": "https://example.org/girl.png",
  "host": "https://example.org/grandma.png",
  "outside": "https://example.org/exterior.png",
  "room": "https://example.org/interior.png",
  "props": "https://example.org/props.png"
}
```

```powershell
# 一次生成整集的预览。时长和画幅由剧本提供
python scripts/video_api.py --provider openrouter preview --catalog ./video-models.json --model bytedance/seedance-2.5 --episode examples/rainy-cottage/episode.json --image-map ./image-map.json --resolution 1080p

# 换成单次最多 15 秒的模型，在第 10 秒拆开。第二段用 --section 10:23
python scripts/video_api.py --provider openrouter preview --catalog ./video-models.json --model google/gemini-omni-1.2-flash --episode examples/rainy-cottage/episode.json --section 0:10 --image-map ./image-map.json --resolution 720p

# 只用一张首帧时，先准备自己的 8 秒提示词 opening.txt
python scripts/video_api.py --provider openrouter preview --catalog ./video-models.json --model google/veo-3.1 --image-mode first-frame --prompt-file opening.txt --image-url https://example.org/opening.png --duration 8 --ratio 9:16 --resolution 1080p
```

`preview` 离线运行。加上 `--catalog` 才会用本地快照核验，省略时只检查请求结构。默认请求原生音频，`--model-default-audio` 则省略该参数，声音由模型默认设置决定。需要后期配音的镜头先核实音轨。

确认价格、时长和素材后再设置 `OPENROUTER_API_KEY`，按照[提交与续查](video-api.md)操作。`run` 会先取实时目录做检查，无法核验时停止。换模型时同步修改片长和动作安排，不自动切段、裁图或降级。
