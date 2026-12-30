# Ares Cut

**简体中文 · [English](README.md)**　|　[快速上手](#快速上手) · [AI 接口](docs/api.md#中文) · [参考片剪辑](#参考片剪辑) · [Agent 技能](skills/arescut/SKILL.md) · [示例](examples)

**让 Agent 编排镜头，让 Python 在本机完成剪辑。** Ares Cut 适合商品展示、短视频混剪和口播去停顿。放入一条参考视频，换成自己的素材，就能沿用它的节奏。也可以用同一份任务文件剪出多个版本，导出后自动检查 MP4。

| 核心能力 | 实际用法 |
|---|---|
| **本地渲染，模型调用为零** | Python 控制剪辑时间线、画面合成与导出，FFmpeg 负责媒体编解码。固定方案可离线反复出片，渲染不消耗模型 token。 |
| **自带 Agent，也能直连 API** | 使用能读写 JSON 的 Agent，登录留在自己的客户端。也可[接入兼容 Chat Completions 的接口](docs/api.md#中文)，请求一次分镜，校验后反复在本机出片。 |
| **减少 Agent 上下文** | 四段素材的示例中，完整计划与精简摘要分别为 366 和 142 个 BPE 单位，这部分输入减少 **61.2%**。[查看实测方法](docs/agent.md)。 |
| **把剪法变成可复用模板** | 使用获准参考的 MP4 估算节奏，或通过上次导出的剪辑报告逐帧复用剪点。换一批素材就能重新剪。 |

## 快速上手

准备 Python 3.10+、含 libx264 的 FFmpeg、ffprobe 和本地字体。将两个可执行文件放入 PATH，或指定 `FFMPEG_EXE` 和 `FFPROBE_EXE`。建议在虚拟环境中安装。[查看 Windows 和其他终端设置](docs/editing.md#setup)。

```sh
git clone https://github.com/Ares-Oracle-System/ares-cut.git
cd ares-cut
python -m pip install .
python -m arescut demo -o out/demo
```

打开 **`out/demo/edit.mp4`**。程序会生成四段原创合成素材、对应蒙版和一份可复用任务文件，再剪成六个镜头并完整解码检查。成片为 360×640、30 帧/秒、9.4 秒的静音短片。已有 NumPy 和 Pillow 时可以跳过安装，直接在源码目录运行。每次使用新输出目录。

## 可选的 AI 分镜

把上面的样片重剪成节奏明快的 5 秒版。先预览将要发送的请求内容，这一步无需密钥，也不联网。

```sh
python -m arescut api out/demo/brief.json --model preview --pace brisk --seconds 5 --dry-run
```

[配置模型和接口](docs/api.md#中文)后运行下面两条命令。只有第一条请求模型，服务商可能收费。发送内容限于匿名时间数据、剪辑要求和模型参数，原片、文件名、路径、标题及字幕正文都留在本机。

```sh
python -m arescut api out/demo/brief.json --pace brisk --seconds 5 -o out/decision.json
python -m arescut render out/demo/brief.json --decision out/decision.json -o out/remix --width 360
```

支持 OpenAI、兼容的 HTTPS 服务和本机模型服务。也可从 [Python 直接调用](docs/api.md#python)，把校验好的分镜交给渲染器。**渲染阶段始终不调用模型。**

## 选择工作流

| 任务 | 命令或指南 |
|---|---|
| 产品快剪、画册、曲线变速、定格、自定取景、分屏、字幕与旁白 | [核心剪辑和 JSON 字段](docs/editing.md) · `python -m arescut plan out/demo/brief.json` |
| 音频卡点、动态转场、蒙版、调色、画中画、图片混剪 | [CutFX 进阶指南](docs/effects.md) · `python -m cutfx catalog` |
| 剪去长停顿并保留说话原声 | `python -m cutfx tighten talk.mp4 -o out/talk` |
| 批量出片、重复剪法、交给剪辑软件精修 | [批处理与精修](docs/editing.md) · [Agent 工作流](docs/agent.md) |

**用自己的素材试剪。** 在视频旁保存 `brief.json`，写入 `{"clips":["product.mp4"],"template":"paper","title":"示范"}`，执行 `python -m arescut render brief.json -o out/product`。核心混剪模板会裁成 9:16 并**移除源片声音**。可单独添加旁白，保留口播请用上面的去停顿命令。

## 参考片剪辑

把有权使用的参考视频和替换素材放到 `local/`。下面用一段视频和一张图片制作新片。文件只需在本地选择，无需上传云端。

```sh
python -m cutfx analyze local/reference.mp4
python -m cutfx plan local/a.mp4 local/b.jpg --reference local/reference.mp4 -o local/edit.json
python -m cutfx render local/edit.json -o out/remix --width 720
```

**有上次的成片报告？** 把 `--reference local/reference.mp4` 换成 `--timing-report out/demo/report.json`，就能逐帧沿用原剪点。只有成片时只能估算，闪光、快速运镜和叠化可能造成偏移或漏检。支持普通视频作参考和 JSON 模板，不直接导入剪映等软件的专有模板，也不会把参考画面拷入新片。

CutFX 提供硬切和 11 种转场、9 种蒙版形状、9 种调色效果、4 种布局，支持 9:16、16:9、1:1、4:5。没有素材时可以[生成一条十秒海报混剪](docs/effects.md#quick-start)。

## 接入自己的 Agent

先用上文生成的样例任务。只把成功返回的匿名摘要交给 Agent，原片、文件名和路径保留在本地。把 Agent 给出的分镜保存成 JSON，就能验证和导出。下面的示例把 9.4 秒原片重剪为 5 秒。

```sh
python -m arescut summary out/demo/brief.json
python -m arescut plan out/demo/brief.json --decision examples/decision.json
python -m arescut render out/demo/brief.json --decision examples/decision.json -o out/short --width 360
```

[决策文件](examples/decision.json)只允许指定素材编号、帧数、布局、曲线和转场，不能传入路径、命令或凭据。[手动任务样例](examples/brief.json)需要自备素材，并用 `cut_at` 锁定剪点。上面的命令请使用 **demo 生成的任务文件**。外部 Agent 的对话消耗与隐私设置单独计算，手动剪辑无需 AI 账号。

[Agent 协议](docs/agent.md) · [技能](skills/arescut/SKILL.md) · [能力边界](docs/editing.md) · [参与贡献](CONTRIBUTING.md) · [安全说明](SECURITY.md) · [版本记录](CHANGELOG.md) · [MIT 许可](LICENSE) · [第三方声明](THIRD_PARTY.md)
