# 第三方视频 API

这个接法用普通 HTTPS 请求。脚本把提示词、模型和多张独立图片地址填入配置指定的 JSON，提交一次任务，轮询状态，再下载 MP4。用有声版本时，按提供商文档确认模型支持多图参考、所需时长、画幅和英文对白。图片仍由内置 ImageGen 制作。

## 用 Kie.ai 的 MAGI-2

[示例配置](kie-magi2.example.json)按官方的参考生视频和任务查询接口编写。17 秒样片实测走的是 MCP。这条 API 路线的请求和解析经过本地模拟验证，真实服务的权限、支持参数和价格以当前账户及官方说明为准。[参考生视频](https://docs.kie.ai/market/magi-2/reference-to-video) · [任务查询](https://docs.kie.ai/market/common/get-task-detail)

1. 把本集确认的每张背景、角色和道具图上传到服务商的素材接口，或放在你已授权使用的存储中。保留模型可访问的独立 HTTPS 图片地址。Kie.ai 文件上传的返回地址在 `data.downloadUrl`。[文件上传文档](https://docs.kie.ai/file-upload-api/upload-file-stream)
2. 在运行脚本的终端环境设置 `KIE_API_KEY`，把本集视频提示词存成 UTF-8 的 `episode.txt`。示例中的四个变量按提示词里的引用顺序设为实际图片地址。
3. 先运行以下预览。它只读取本地文件，会显示将提交的 JSON，并把图片链接的路径和签名遮住。

```powershell
python scripts/video_api.py --config references/kie-magi2.example.json preview `
  --model magi-2/reference-to-video --prompt-file episode.txt `
  --image-url $backgroundUrl --image-url $foxUrl --image-url $ducklingsUrl --image-url $appleUrl `
  --duration 17 --ratio 16:9 --resolution 1080p
```

按提供商的计费口径核好本次生成费用。用户确认后，把上面命令里的 `preview` 改成 `run`，最后加 `--output episode.mp4`。脚本会打印任务 ID，再等待结果并下载。网络中断或轮询超时时，用已经返回的 ID 继续查原任务。

```powershell
python scripts/video_api.py --config references/kie-magi2.example.json resume `
  --task-id $taskId --output episode.mp4
```

`--timeout` 和 `--interval` 写在 `preview`、`run` 或 `resume` 前面，单位是秒。默认总时限 900 秒，每 10 秒查一次。若提交响应丢失且没有拿到任务 ID，先查提供商的任务列表，再决定下一步。

## 用 OpenRouter 的 Seedance 2.5

[示例配置](openrouter-seedance.example.json)使用 `bytedance/seedance-2.5`，通过 OpenRouter 提交多张参考图并开启原生音频。在终端设置 `OPENROUTER_API_KEY`，参考图沿用上面的四个 HTTPS 地址。该型号支持 4–30 秒，可直接提交 17 秒剧本。更换型号时，按模型目录重新核对时长范围、参考图和音频支持，并更新配置。 [模型说明](https://openrouter.ai/bytedance/seedance-2.5) · [视频 API](https://openrouter.ai/docs/guides/overview/multimodal/video-generation)

```powershell
python scripts/video_api.py --config references/openrouter-seedance.example.json preview `
  --model bytedance/seedance-2.5 --prompt-file episode.txt `
  --image-url $backgroundUrl --image-url $foxUrl --image-url $ducklingsUrl --image-url $appleUrl `
  --duration 17 --ratio 16:9 --resolution 1080p
```

使用上文的 `run` 和 `resume` 方式提交或续查。下载时，OpenRouter 的内容端点用同一个密钥请求，若重定向到存储地址，凭证只留在初始请求。 [下载 API](https://openrouter.ai/docs/api/api-reference/video-generation/list-videos-content)

## 直连 MiniMax H3

[示例配置](minimax-h3.example.json)使用 `MiniMax-H3` 的 V2 接口。把英文对白写进提示词，脚本把剧本和多张角色、背景、道具参考图一起填入 `content` 数组，并启用音频。设置 `MINIMAX_API_KEY`，选 4–15 秒及此模型支持的分辨率。 [提交接口](https://platform.minimax.io/docs/api-reference/video-generation-v2-create) · [查询接口](https://platform.minimax.io/docs/api-reference/video-generation-v2-query)

```powershell
python scripts/video_api.py --config references/minimax-h3.example.json preview `
  --model MiniMax-H3 --prompt-file episode-15s.txt `
  --image-url $backgroundUrl --image-url $foxUrl --image-url $ducklingsUrl --image-url $appleUrl `
  --duration 15 --ratio 16:9 --resolution 2K
```

提交或续查的命令和上文相同，保留本节的 `--config`。OpenRouter 和 MiniMax 的示例均按官方文档和本地响应模拟核验。上线前按选定的模型试一集，检查角色、数数动作和英文对白。

## 接其他服务

复制示例配置，把字段换成对应文档的写法。

- `auth` 指定环境变量、HTTP 请求头名和可选前缀。例如自定义密钥头可用 `"header": "X-API-Key", "prefix": ""`。配置文件只填变量名。
- `submit.url` 接受 POST JSON。把 `{"$input":"model"}`、`prompt`、`references`、`duration`、`ratio`、`resolution` 作为占位节点，放到服务商指定的字段里。若图片数组的每一项需要一个对象，可在 `submit` 加 `"reference_item": {"url": {"$input":"reference_url"}}`。
- 图片和提示词共用一个数组时，在 `submit.reference_prefix` 里写数组开头的文本项。可以用 `duration_range` 设置该配置的最短和最长秒数。
- `submit.id_path` 指向提交响应中的任务 ID。路径用 JSON 数组写，例如 `["data", "taskId"]`。
- `poll.url` 接受 GET，在同一个 HTTPS 域名下用 `{id}` 表示任务 ID。配置状态路径 `status_path`、等待状态 `pending`、成功状态 `success` 和失败状态 `failure`。
- `poll.video_path` 指向成功响应里的 MP4 地址，数组下标从 0 开始。服务把结果作为 JSON 字符串嵌在一层字段里时，用 `result_json_path` 指向该字符串，再从解析后的内容取 `video_path`。
- 若 HTTP 200 的正文还有业务状态码，在对应的 `submit` 或 `poll` 写 `ok_path` 和 `ok_value`。比如 `["code"]` 配数字 `200`。

下载使用提供商返回的可直接取用或签名的 HTTPS MP4 地址。API 同源内容地址也需要鉴权时，设置 `poll.download_auth` 为 `true`。需要 OAuth、直传二进制、回调或其他授权机制的服务，按其官方文档提交这套独立图片和本集剧本提示词。
