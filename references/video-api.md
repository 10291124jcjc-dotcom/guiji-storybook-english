# 用 API 提交视频

在仓库根目录用 Python 3.10 或更高版本运行。`preview` 不上传图片、不读密钥、不创建任务。`run` 是付费提交，`resume` 只查原任务。Renoise 用户看 [MCP 用法](generation.md)。

## 先接通图片

已有样片可用 [episode.json](../examples/rainy-cottage/episode.json) 和 [urls.example.json](../examples/rainy-cottage/urls.example.json) 预览。换图时，把图片放在你授权且服务商可读的 HTTPS 存储，另存 `work/urls.local.json`，按 `guest`、`host` 等名字换掉对应地址。带有效期的链接应在任务完成前有效。

本地文件用于验图，服务端取图用网址。脚本**不会自动上传新图**。如果使用仓库自带的样片 URL，脚本会检查本地图是否和对应样片图一致，发现不一致会阻止提交。自行提供的网址仍需核对。请核对图和链接，勿公开私照、签名 URL、密钥或带素材 ID 的任务。每次只把对应服务商的密钥放进自己的运行环境。

| `--provider` | 环境变量 | 提交内容和说明 |
|---|---|---|
| `magi2` | `SAND_API_KEY` | [Sand AI 国际站](https://platform.sand.ai/docs/api-reference/)的 `/v2/generations`，图文写入 `parts` |
| `magi2-cn` | `SAND_CN_API_KEY` | [Sand AI 国内站](https://platform.sandai.cn/docs/api-reference/)，用 `api.sandai.cn` 和该站密钥 |
| `openrouter` | `OPENROUTER_API_KEY` | [视频 API](https://openrouter.ai/docs/guides/overview/multimodal/video-generation)，换 `--model`，预检支持的输入 |
| `minimax` | `MINIMAX_API_KEY` | [MiniMax H3 V2](https://platform.minimax.io/docs/api-reference/video-generation-v2-create) 的 `content` 图文数组，[按任务 ID 查询](https://platform.minimax.io/docs/api-reference/video-generation-v2-query) |
| `kie` | `KIE_API_KEY` | [Kie.ai 代理](https://kie.ai/magi-2)，[查询结果](https://docs.kie.ai/market/common/get-task-detail) 解析 `resultJson` |

## 选择一种方式预览

**MAGI-2 官方直连**可按示例一次请求 23 秒、五张图。分辨率默认 1080p。国内站将 `--provider magi2` 换为 `--provider magi2-cn`。另附 Kie.ai 的独立命令。

```sh
python scripts/video_api.py --provider magi2 preview --model magi-2 --episode examples/rainy-cottage/episode.json --image-map examples/rainy-cottage/urls.example.json
python scripts/video_api.py --provider kie preview --model magi-2/reference-to-video --episode examples/rainy-cottage/episode.json --image-map examples/rainy-cottage/urls.example.json
```

**OpenRouter** 先查[模型和限制](openrouter.md)。第一条命令只查公开目录，第二条是本地组装。预览加 `--catalog` 可离线检查已保存的目录。真正提交会重新联网预检，不支持时停止。默认使用多图参考并请求音频，单首帧模式请使用另写的开场提示词。

```sh
python scripts/openrouter_models.py --duration 23 --images 5 --ratio 9:16 --resolution 1080p --audio
python scripts/video_api.py --provider openrouter preview --model bytedance/seedance-2.5 --episode examples/rainy-cottage/episode.json --image-map examples/rainy-cottage/urls.example.json
```

**MiniMax** 的 H3 单次 4–15 秒。下面在第 10 秒切成两个任务。`--section` 按镜头边界筛选并从 0 计时，第二段自动带入 `resume`。标准 H3 可换成 `2K`，其他型号以官方组合为准。两段要分别报价并合计。可按[拼接和字幕](generation.md)合并。

```sh
python scripts/video_api.py --provider minimax preview --model MiniMax-H3 --resolution 768P --episode examples/rainy-cottage/episode.json --section 0:10 --image-map examples/rainy-cottage/urls.example.json
python scripts/video_api.py --provider minimax preview --model MiniMax-H3 --resolution 768P --episode examples/rainy-cottage/episode.json --section 10:23 --image-map examples/rainy-cottage/urls.example.json
```

**原绘本模板**也可用 `--episode examples/apple-stall/episode.json --image-map examples/apple-stall/urls.example.json`。兼容旧版 `--config`、纯文字文件和依次列出的图。下面演示原始提示词的顺序，变量提前填对应的 HTTPS 地址。

```powershell
python scripts/video_api.py --config references/kie-magi2.example.json preview --model magi-2/reference-to-video --prompt-file examples/apple-stall/prompt.txt --image-url $backgroundUrl --image-url $foxUrl --image-url $ducklingsUrl --image-url $appleUrl --duration 17 --ratio 16:9 --resolution 1080p
```

## 提交与续查

`preview` 隐去网址，不能验证服务器能否取图，不返回实时报价。先核对账号权限、图片、模型、报价和任务数。获得本次授权后，在选定的命令里将 `preview` 改成 `run`，去掉 `--catalog`，末尾加 `--output work/part1.mp4`。第二段使用另一个输出名。脚本打印任务 ID，轮询后保存为新 MP4，已有文件不覆盖。

网络中断后保留相同的 `--provider` 或 `--config`，用正确的任务 ID 续查。若提交响应丢失，先到提供商任务列表找 ID，避免重复提交。

```sh
python scripts/video_api.py --provider magi2 resume --task-id TASK_ID --output work/part1.mp4
```

`--timeout` 和 `--interval` 写在子命令前面，分别控制总时限和轮询间隔，默认 900 秒、10 秒。OpenRouter 用受信的内容端点下载，跳转到 CDN 时不会转发密钥。两个样片都经 MCP 实际生成，直连和代理路线以文档、请求预览、模拟响应测试为依据。真实任务的授权、价格、内容限制和生成质量还需在所用账号核实。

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
