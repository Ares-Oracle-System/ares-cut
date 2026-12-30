# Local agent protocol / 本地 Agent 协议

The user or a trusted local tool prepares a brief. The agent can select a new sequence by number. This file-based workflow makes no model requests from Ares Cut. A separate [optional API command](api.md) can request a decision directly. There is no background job. Your agent controls its own logging and network policy.

用户在本地准备素材和任务文件。Agent 只拿匿名摘要，用编号和时间决定剪法。仅将 **summary 成功输出**作为可选的模型上下文。不要转发命令行、错误日志、原始 brief、报告、文件列表、帧、媒体或字幕。外部客户端可能记录命令和工具结果，请在可信的本地执行环境运行。

也可用[可选 API 命令](api.md#中文)直接请求分镜。以下文件方式仍然离线运行。文末的 61.2% 只比较两种输入内容，不含 API 提示和返回数据。

## Try it / 复跑

Run from the source root, starting with the demo in the README.

```sh
python -m arescut summary out/demo/brief.json
python -m arescut plan out/demo/brief.json --decision examples/decision.json
python -m arescut render out/demo/brief.json --decision examples/decision.json -o out/remix --width 360
```

The [sample reply](../examples/decision.json) selects three shots, 150 frames or 5 seconds. The original brief and media stay unchanged. Keep the decision as a separate local file. Repeat with a fresh output directory.

- `fps` is 30. `clips` rows are **[zero-based index, start_ms or null for auto, specified length or available ms, matte 0/1]**. An unlocked auto start may change when a shot is retimed.
- `timeline` rows are **[output start frame, length in frames, clip indices]**. `captions` is a count, `voice` a flag. No text or file paths are copied. The agent cannot infer the scene, dialogue or product from timing alone.
- If `route` is `review`, resolve requirements locally. If `can_decide` is false, keep the original timing and inspect locally. An explicit `shots` or `cut_at` in a brief locks the timeline. The full local `plan` carries the reasons and source windows.
- A decision has exactly one top-level field, `shots`. Each row accepts only `clips`, `frames`, and optional `look`, `transition`, `curve`. Use the [allowed values](editing.md). Start with a cut. Never pass the response as a program or command line. The local caller chooses the brief, decision file and destination, never the model.
- A decision replaces the default shot list. It may repeat or omit clip IDs. Local start/length/focus, texts, masks and prerequisites remain in place. Captions and voice are not retimed. If they overrun the new edit, rendering fails. Review the preview before delivery.

**中文速查。** `clips` 每项为素材编号、起点毫秒（null 表示自动）、指定长度或剩余毫秒、是否有蒙版。时间线是起始帧、帧数、素材编号列表。只允许回传 `shots`。已有自定分镜或卡点时不能覆盖。字幕和旁白保持原时间，超出新片长会报错。素材内容不会自动识别。遇到 `review` 时先在本地看原因，不得删掉硬性要求强行出片。

## Measurement / 实测

On the four-clip synthetic demo with Python 3.12, Pillow 13, NumPy 2.3 and FFmpeg 8.1, the default edit produced 282 frames at 360 × 640, 30 fps, H.264 in 9.4 seconds of playback. One local run took 11.85 seconds including source generation, rendering and verification. Hardware and fonts affect results. Model requests from Ares Cut were **zero**.

Minified JSON, UTF-8, excluding the trailing newline and any prompt or chat wrapper:

| Payload | Bytes | Local byte-level BPE units |
|---|---:|---:|
| Full plan | 1,034 | 366 |
| Anonymous summary | 243 | 142 |
| Example decision | 214 | 71 |

That reduces the input payload by 76.5% in bytes and 61.2% in this tokenizer. These are measurements of different levels of detail, not provider billing or a prediction of total agent cost. No estimate for media tokenization is included.

```sh
python -m tools.measure out/demo/brief.json
python -m tools.measure out/demo/brief.json --bpe local/vocabulary
```

The first command needs only normal project dependencies. The second is optional, using an existing `tokenizers` 0.23.3 `ByteLevelBPETokenizer` with defaults and two local Qwen2-family BPE data files. No model is loaded. This is a generic counter, not a chat tokenizer. For exact reproduction the SHA-256 digests are

- `vocab.json` — `ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910`
- `merges.txt` — `599bab54075088774b1733fde865d5bd747cbcc7a547c5bc12610e874e26f5e3`

同一样片的完整计划与匿名摘要分别为 1,034 和 243 字节，使用同一离线 BPE 计数器为 366 和 142 个单位。精简的原因是省去逐镜元数据、重复字段及渲染参数。计数排除了系统提示、对话封装和 Agent 自身开销。未提供词表时只统计字节。
