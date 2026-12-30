# Optional AI shot planning

[中文](#中文) · [English](#english) · [Python](#python) · [Local agent](agent.md)

## English

Use a model to choose shots once, then preview, revise and render the same JSON locally. This command is optional. It works with the core `arescut` montage editor. CutFX timelines and media files never enter this interface.

### Choose a provider

Set variables in the process that runs Ares Cut. Use a trusted secret manager or a masked terminal prompt for keys. The client does not read a dotenv file. Use the model ID available from your provider.

| Provider | `ARESCUT_BASE_URL` | Authentication |
|---|---|---|
| [OpenAI](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create) | Leave unset for `https://api.openai.com/v1` | `OPENAI_API_KEY` |
| Compatible HTTPS service, e.g. [DeepSeek](https://api-docs.deepseek.com/) | Provider base, e.g. `https://api.deepseek.com` | Separate `ARESCUT_API_KEY` |
| Existing local server, e.g. [Ollama](https://docs.ollama.com/api/openai-compatibility) | e.g. `http://127.0.0.1:11434/v1` | Neither key is sent |

Set `ARESCUT_MODEL` or pass `--model`. The client appends `/chat/completions`. It uses non-streaming Chat Completions with JSON object mode, a 2,048-token output limit (`max_completion_tokens` for OpenAI, `max_tokens` otherwise), and a 60-second socket timeout (`--timeout 1..300`). Choose a model supporting these options. Services with other protocols need a compatible adapter. A local server may itself forward requests, so check its configuration.

### Inspect, request and render

From the source tree, use the [quick start](../README.md#quick-start) to create `out/demo/brief.json`. Preview the destination host, key variable name and request body offline. `preview` here is a placeholder. Use your configured model ID to inspect the exact live payload.

```sh
python -m arescut api out/demo/brief.json --model preview --pace brisk --seconds 5 --dry-run
```

With provider and model configured, run these commands. Only the first can incur model charges.

```sh
python -m arescut api out/demo/brief.json --pace brisk --seconds 5 -o out/decision.json
python -m arescut plan out/demo/brief.json --decision out/decision.json
python -m arescut render out/demo/brief.json --decision out/decision.json -o out/remix --width 360
```

- Choose `balanced` (default), `brisk` or `calm`. Optional `--seconds` requires 1–120 whole seconds. A five-second request must produce exactly 150 frames. Without a duration, the model may choose a length. If the brief contains narration or captions, their original timeline length is preserved by default.
- The request contains a fixed editing instruction, model settings, pace, optional frame target and the [anonymous summary](agent.md). It carries timing, clip IDs and flags, with no filenames, media, dialogue or titles. The model cannot judge scene meaning from these numbers.
- A successful live command saves only `{"shots":[...]}` in a **new** JSON file under an existing directory. The CLI prints the frame count, duration and available provider token counters. Missing usage is `null`. A failed request can still cost tokens. No automatic retries or redirects.
- If the brief already fixes `shots` or `cut_at`, or needs review, the client stops before contacting a model. Invalid, truncated or refused replies are rejected. The model cannot specify files, credentials or executable commands. Preserve any user requirements and check the cut locally.
- To verify without a provider, run `python -m unittest discover -s tests -p "test_api.py" -v`. A temporary loopback test server returns a fixed decision and the test verifies a local MP4. It shuts down with the test.

## 中文

先用 [快速上手](../README.zh-CN.md#快速上手) 生成样例任务。可选择自己的模型提供商，或复用本机已经运行的兼容服务。只支持核心混剪任务，不能将 CutFX 工程或视频当作 API 请求体。

### 配置

仅在运行命令的进程中配置环境变量。用 `ARESCUT_MODEL` 或 `--model` 指定实际模型名称。服务端需要支持非流式 Chat Completions、JSON 对象输出和相应的输出长度限制。

- **OpenAI**。默认使用 `https://api.openai.com/v1`，从 `OPENAI_API_KEY` 读取服务密钥。
- **其他兼容服务**。设置 `ARESCUT_BASE_URL`，例如 `https://api.deepseek.com`，使用独立的 `ARESCUT_API_KEY`，不会转发 OpenAI 密钥。程序会自动追加 `/chat/completions`。远端只接受 HTTPS。
- **本机模型**。已有本机服务时可设置 `http://127.0.0.1:11434/v1` 等回环地址。回环请求不带上述密钥。请确认本机服务本身是否会转发到云端。

密钥只交给本机受信任的环境或密钥管理器。不要把密钥写进命令、仓库、任务文件或聊天框。程序不会自动读取 `.env`。不需要提供 ChatGPT 的账号、密码或会话。

下面的 PowerShell 示例适用于已经运行的本机兼容服务，请换成实际的模型 ID。若使用云端，请按上面的说明配置地址和密钥。

```powershell
$env:ARESCUT_BASE_URL = "http://127.0.0.1:11434/v1"
$env:ARESCUT_MODEL = "your-local-model-id"
python -m arescut api out/demo/brief.json --pace brisk --seconds 5 --dry-run
```

### 核对并执行

`--dry-run` 只打印目标主机、密钥变量名和请求内容，不联网、不写文件。确认后运行下面三条命令。第一条会请求一次模型，服务商可能收费。后两条在本机执行，换输出目录即可反复渲染同一份分镜。

```sh
python -m arescut api out/demo/brief.json --pace brisk --seconds 5 -o out/decision.json
python -m arescut plan out/demo/brief.json --decision out/decision.json
python -m arescut render out/demo/brief.json --decision out/decision.json -o out/remix --width 360
```

- 节奏可选 `balanced`（默认）、`brisk`（明快）、`calm`（舒缓）。可指定 1 至 120 整秒。5 秒必须正好是 150 帧。省略时长时可由模型决定，有旁白或字幕时默认沿用任务原时长。
- 发出的内容只有固定剪辑说明、模型参数、节奏、可选目标帧数和[匿名摘要](agent.md)。不会发送原片、文件名、路径、标题和字幕正文。模型只凭编号和时码安排节奏，无法识别镜头里的具体情节。
- 已有 `shots`、`cut_at` 或要求人工复核的任务会在请求前停止。文件名须为已有目录中的新 `.json` 文件。模型返回的分镜必须通过本地校验。拒答、截断、越界、非法字段或时长不符都不会写入分镜。
- 输出上限为 2,048 个 token，连接读写超时默认 60 秒，可用 `--timeout` 设为 1 至 300 秒。不会自动重试或跟随重定向。终端的 `usage` 只列服务商实际返回的计数，`null` 表示未提供。即使本地校验失败，服务商也可能计费。
- 不接真实服务也能自测。运行 `python -m unittest discover -s tests -p "test_api.py" -v`，测试临时在本机回环地址模拟回包，验证 MP4 后关闭。

## Python

With the same environment settings, call the planner directly. Omit `suggest` entirely when you have a trusted local decision. 也可以直接传入本地分镜字典，跳过模型请求。

```python
from arescut import render
from arescut.api import suggest

brief = "out/demo/brief.json"
result = suggest(brief, pace="brisk", seconds=5)  # one model request
print(result["usage"])
render(brief, "out/python-remix", 360, decision=result["decision"])
```

For a network-free preview, use `suggest(brief, model="preview", dry_run=True)["request"]`. Catch `arescut.api.PlanningError` for rejected requests or decisions. Its `usage` attribute contains any available token counters.
