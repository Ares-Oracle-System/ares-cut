# Ares Cut local guide / 本地使用手册

## Setup

Use a trusted Python 3.10+ installation with NumPy 1.25+ and Pillow 10+. FFmpeg and ffprobe are external commands. The video encoder requires libx264, narration uses AAC. Check with `ffmpeg -version`, `ffprobe -version` and `ffmpeg -encoders`. Existing environments can run the source checkout directly. For an isolated install, select a virtual environment and run `python -m pip install .`. This installs both Python entry points, not FFmpeg or fonts.

已有依赖可直接从源码根目录运行。若终端找不到程序，可以只在当前终端指定位置。下方示例将两个可执行文件放在同一个目录，按你的实际位置替换。程序先读环境变量，再查 PATH。如果未找到 ffprobe，还会尝试 `FFMPEG_EXE` 同目录的同扩展名程序。不要把本机路径提交到仓库。

```powershell
$env:FFMPEG_EXE = (Resolve-Path "local/bin/ffmpeg.exe").Path
$env:FFPROBE_EXE = (Resolve-Path "local/bin/ffprobe.exe").Path
python -m arescut demo -o out/demo
```

```sh
export FFMPEG_EXE="$PWD/local/bin/ffmpeg"
export FFPROBE_EXE="$PWD/local/bin/ffprobe"
python -m arescut demo -o out/demo
```

Use a readable TrueType font with the required glyphs. The renderer checks common Windows, macOS and Linux font locations. Set `ARESCUT_FONT` for Latin fallback, `ARESCUT_DISPLAY` for the poster face and `ARESCUT_CJK` for Chinese text. 字体由本机提供。出现缺字时请指定支持这些字符的字体并预览。固定输入、参数、字体和软件版本可复跑时间线，不承诺跨机器 MP4 逐字节相同。

## Local CLI and Python / 兼容调用

The original `arescut` package, CLI, `arescut.media.probe(path, kind="video")`, `compile_job` and `render` remain available. A new output folder is required for every job. `plan` prints detailed local metadata. `batch` continues after a failed job and returns a nonzero exit code if any failed. Maximum 32 briefs per batch.

```sh
python -m arescut plan out/demo/brief.json
python -m arescut render out/demo/brief.json -o out/check --width 360
python -m arescut batch out/demo/brief.json local/second.json -o out/group --width 720
```

```python
from arescut import compile_job, render

brief = "out/demo/brief.json"
job = compile_job(brief)
print(job.compact())
if not job.review:
    print(render(brief, "out/take01", width=540)["output"])
```

To reuse the old template projects, keep each original JSON next to its existing media folder. Pass the local brief to `plan` first. No files need to be copied into this repository. 旧项目保留目录结构，先检查计划，再指定新的输出目录。更换模板时若显式声明了卡点，请按镜头数量重新设置。

## Brief / 任务字段

For the [full sample](../examples/brief.json), supply your own four authorized videos under `examples/media` with names `wide.mp4`, `macro.mp4`, `action.mp4`, `finale.mp4`. This sample also needs a Chinese font. The self-contained demo requires no user media. A minimal task is `{"clips":["a.mp4"]}`.

| Field | Meaning / 规则 |
|---|---|
| `template` | `pulse` (default), six shots in 9.4 s with four clips. `paper` creates a four-shot 8.4 s catalog. Fewer or more clips change the defaults. 动感快剪或简洁画册。 |
| `clips` | 1–24 local MP4, MOV, M4V, MKV, WebM or AVI videos, each 0.2 s to 2 h. Requires a decodable video stream and valid duration. 路径相对 JSON 文件，可用字符串或下述对象。 |
| `file`, `start`, `length` | Source filename, optional start in seconds and selected span (0.2–30 s). Without start, sample at 6 fps through the first 120 s for contrast, brightness, edges and motion. 自动选段不理解语义或对白。未指定长度时根据镜头时长与曲线选取。 |
| `matte`, `focus` | Optional same-size, same-duration grayscale video, white subject on black, aligned frame by frame. Crop center [x,y] or [x,y,end_x,end_y] in 0–1 across the source. 使用预制蒙版，未提供时采用普通画面。取景点插值不等于自动跟踪。 |
| `title`, `tag`, `slogan` | Optional project text. `label` and `subline` belong inside a clip. Keep text short. 标题、角标、收尾文案及素材内的特写标注。 |
| `cut_at` | Cumulative end times in seconds, one per shot including the last. Absolute times round to frames and override per-shot lengths. 按累计时间卡点，避免逐段舍入漂移。 |
| `captions` | Up to 300 non-overlapping objects with `start`, `end` seconds and single-line `text` (≤48 characters). Minimum display 0.1 s. 需自行提供时间码。 |
| `voice` | One WAV, MP3, M4A or FLAC file. A short track is padded with silence in the movie. A long track fails. 源片静音，旁白独立添加。 |
| `needs` | List hard requirements such as `timed_cuts`, `subtitles`, `subject_cutout`. Missing resources and unsupported needs such as tracking or original audio produce `route=review` and block core rendering. 只校验已声明的必选能力。 |

### Custom shots / 自定分镜

```json
{
  "clips": ["a.mp4","b.mp4","c.mp4"],
  "shots": [
    {"clips":[0],"frames":48,"curve":"rush"},
    {"clips":[2,0,1],"look":"triptych","frames":60,"transition":"blades"},
    {"clips":[1],"frames":48,"transition":"iris","curve":"brake"}
  ]
}
```

- `look` supports `plain` (default), `cover`, `detail`, `triptych`, `echo`, `outro`. Clip indices start at zero. Triptych takes three indices, others one. 自定分镜替换模板顺序。
- `curve` supports `linear` (default), `rush`, `brake`, `flow`, `freeze`. Adjacent frames are blended for fractional samples. 快速运动慢放可能重影，没有光流补帧。
- `transition` supports `cut` (default), `diagonal`, `push`, `blades`, `iris`, `fade`. The first shot must cut. Core transitions use the last frame of the preceding shot within the incoming shot. 需要两边同时运动的转场请看 [cutfx](effects.md)。
- 12–900 frames per shot, 1–60 shots, up to 120 seconds at 30 fps. Core renders 9:16 at widths 360, 540, 720 or 1080. 居中裁切可能丢失边缘，先用 360 宽预览。

### Output and safety / 导出与边界

`edit.mp4` is the final H.264 movie. `report.json` holds local timings and verification. With captions or voice, `picture.mp4` retains composited graphics without the dialogue text and audio. `captions.srt` and `voice.wav` are emitted only for supplied tracks. The renderer probes the result and checks a complete decode before moving it to a new folder. The report is local, even when it contains no absolute paths.

只处理可信的本地素材与授权内容。核心 JSON 最大 256,000 字节，拒绝重复字段、目录穿越、网址、绝对素材路径和动态命令。不要把未知媒体当成安全输入，FFmpeg 和图片解码器并非隔离沙箱。命令行的项目、输出路径和程序位置由本地操作者控制。演示不需要网络、登录、自启或定时任务。

For manual finishing, line up the clean picture, separate subtitles and voice at zero. The optional [experimental exporter](../tools/jianying_handoff.py) requires an existing trusted pyJianYingDraft environment. Run `python -I tools/jianying_handoff.py out/film local/Trial01` only on your own verified export. It creates a local draft with external references, without controlling an editor. This release has not verified editor compatibility. 该草稿会引用本机路径，不能上传。图形与特效已合成，无法拆回独立图层。

## Use the same cuts in cutfx / 复用剪点

The two CLIs have different JSON schemas. Use the render report to transfer exact cut boundaries. With the demo from the README, run these commands from the repository root.

```sh
python -m cutfx plan out/demo/media/0.mp4 out/demo/media/1.mp4 out/demo/media/2.mp4 out/demo/media/3.mp4 --timing-report out/demo/report.json --ratio 1:1 --preset soft -o out/demo/fx-plan.json
python -m cutfx render out/demo/fx-plan.json --width 360 -o out/square
```

The square edit reuses the six end frames **54, 90, 120, 174, 216, 282**.
It chooses its own shots, layouts and effects. 核心版和进阶版通过报告复用准确剪点。示例生成 9.4 秒方片，保留节奏，另行决定画面、取景和转场。不要把两种任务文件互换，也不要向模型传递带路径的工程。
