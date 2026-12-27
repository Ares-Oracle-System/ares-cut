# CutFX · 进阶剪辑

[English](#quick-start) · [中文](#中文用法) · [Agent](agent.md) · [Ares Cut](../README.md)

![Six frames from the ten-second poster edit](showcase.jpg)

## Quick start

Use the [same Python and FFmpeg environment](editing.md#setup) as Ares Cut. All commands run from the source tree. Try this fully local ten-second example. The script creates original artwork and an editable timeline. Choose a fresh folder each time.

```sh
python examples/cutfx/demo.py out/posters
python -m cutfx render out/posters/showcase.json -o out/show --width 540
python -m cutfx catalog
```

Open `out/show/edit.mp4` and inspect `out/show/report.json`. The fourth shot moves behind a fixed circular aperture. Modify `focus`, the mask or the incoming transition, then render to a new folder. The poster source is [here](../examples/cutfx/demo.py).

### Three ways to reuse an edit

1. **Already have an Ares Cut or CutFX montage report?** Use `--timing-report`. This reads only the frame boundaries. Transitions, crops, source paths, audio and text stay out. The original clips are unnecessary. Without a duration override, cuts land on exactly the saved frames.
2. **Only have an authorized reference movie?** Use `--reference`. Estimate cut points and fades from local 64 × 48 thumbnails at 12 fps, up to the first 120 seconds. The default reference preset interprets likely fades as dissolves and adds a small push-in to higher-motion shots. No reference frames, sound or file path go into the new plan. Inspect cuts visually. Whip pans, flashes, slow wipes, moving subjects and similar scenes can confuse the estimate. Increase `--threshold` from 0.25 for fewer cut candidates, decrease for more. Minimum detected shot length is 0.4 seconds.
3. **Want a different soundtrack?** Supply a local WAV, MP3, M4A or FLAC you are authorized to use via `--audio`. Without a reference, report or BPM, spectral changes near evenly spaced targets drive the cuts. If no feasible peak is near a target, it stays on the grid. This detects onsets, not musical downbeats. Set `--bpm 120 --offset 0.1` for an explicit beat grid shifted by 100 ms. When a different timing source is selected the audio only supplies sound.

After the poster example, run either workflow or both. The last example demonstrates how to enforce a fixed duration and ratio.

```sh
python -m cutfx analyze out/show/edit.mp4
python -m cutfx plan out/posters/field.png out/posters/pace.png out/posters/end.png --reference out/show/edit.mp4 -o out/estimated.json
python -m cutfx render out/estimated.json -o out/estimated --width 360

python -m cutfx plan out/posters/focus.png out/posters/blend.png out/posters/pace.png --timing-report out/show/report.json --preset soft -o out/exact.json
python -m cutfx render out/exact.json -o out/exact --width 540

python -m cutfx plan out/posters/end.png out/posters/pace.png out/posters/cover.png --bpm 120 --duration 4 --ratio 4:5 --preset kinetic -o out/grid.json
python -m cutfx render out/grid.json -o out/grid --width 720
```

The plan must be beside or above all replacement media on the local filesystem. The reference may be elsewhere. List clips in order. For reference or report timing, fewer inputs cycle and extras are ignored. Check `used_inputs`. A duration override scales the timing. Reuse pacing with original material, clear rights for all assets, and review the result before sharing.

### CutFX timeline v1

Only this command reads the following format. The core `arescut` brief and an agent's index-only decision have [separate schemas](agent.md). Keep the timeline local because it contains filenames.

```json
{
  "version": 1,
  "ratio": "9:16",
  "shots": [
    {"file": "posters/cover.png", "frames": 45, "zoom": 1.08},
    {
      "file": "posters/field.png",
      "frames": 60,
      "background": "posters/mask.png",
      "transition": "whip_pan",
      "blend": 9,
      "focus": [0.5, 0.5, 0.31, 0.67],
      "zoom": 1.75,
      "grade": "warm_analogue",
      "mask": {"shape": "circle", "center": [0.5, 0.58], "size": [0.77, 0.5], "feather": 0.002}
    }
  ]
}
```

Save the example as `out/two.json` after generating the posters. Run `python -m cutfx render out/two.json -o out/two`. Optional top-level `audio` is a project-relative replacement file. The montage always mutes clip sound. Replacement audio is trimmed or padded to length, then encoded as AAC. Use the dialogue command below to keep speech.

| Control | Values and behavior |
|---|---|
| Inputs | MP4, M4V, MOV, MKV, WebM, AVI with a local decoder, or a still JPEG, PNG, WebP up to 40 megapixels. RGB compositing. For matte videos, captions and narration see [the core editor](editing.md). |
| Length | 30 fps. 1–120 shots, each at least 2 frames, combined at most 120 seconds. Tempo planning reserves at least 6 frames per input. |
| Canvas | 9:16, 16:9, 1:1, 4:5. Width 180, 360, 540, 720, 1080, 1280 or 1920. Long edge at most 2400. H.264 MP4. |
| Source time | Video `start` and `span` in seconds. A short clip may be stretched. `curve` changes how the selected interval plays. |
| Camera | `focus` is a crop anchor [x,y] or two keyframes [x0,y0,x1,y1] in 0–1. `zoom` 1–3 pushes in, 0.5–1 pulls back. The crop stays inside the image. |
| Incoming transition | Use `cut` first. `blend` is 2–18 frames, default 8, capped to incoming shot length. The previous shot continues under the effect. Total frame count stays fixed. |
| Compositing | Optional `background` replaces the blurred fallback for a mask or layout. Mask `size` and `center` are fractions of the canvas, `feather` is 0–1 and `invert` is boolean. |
| Presets | `clean` for restraint, `kinetic` for fast motion, `soft` for smooth movement, `reference` for estimated cuts and fades. |

### Trim dialogue

```sh
python -m cutfx tighten interview.mp4 -o out/talk --threshold-db -38 --min-silence 0.55 --padding 0.12
```

Uses the first audio stream, keeps a small margin around speech and writes the retained frame intervals into the report. Supports 0.2–600 seconds, up to 4K, with at most 0.25 seconds of initial audio/video length difference and 120 retained segments. Listen around each edit. Persistent background noise can hide pauses. Quiet syllables can be trimmed. Lower the threshold or increase padding when needed.

## 中文用法

先运行页首两行命令生成海报和十秒样片。新项目可直接替换素材。用 `python -m cutfx catalog` 查看当前版本所有可填的效果名称。原片声音在混剪时静音，保留口播请用上方 `tighten` 命令。

- **复用旧版**。有本程序导出的混剪报告，优先用 `--timing-report`。按 30 帧逐个复用镜头边界。版式、文字、音频、文件名和特效不继承。需要保留全部效果时，另存原时间线并换掉里面的素材。
- **模仿节奏**。仅有获准参考片时，先 `analyze` 再 `plan --reference`。每秒采样 12 次，最长 120 秒，估算切点、渐变和运动强度。默认阈值 0.25，漏切可调低，误切可调高。快速运镜、相似画面、长转场需要人工看一遍。无法还原叙事、原工程或精确相机轨迹。计划中没有参考文件，独立渲染只读取新素材。
- **自动卡点**。提供有使用权的本地音频 `--audio`，在均分点附近找瞬态。也可指定 `--bpm` 和秒数偏移 `--offset`。没有合适音频峰值时采用均分。若指定参考片或剪辑报告，节奏优先按该来源，配音轨只负责声音。
- **选镜和构图**。用素材顺序排镜头。参考片或报告模式下，素材不足循环使用，多余的跳过，查看 `used_inputs`。文件放在计划同级或其子目录，使用相对路径。建议先用 360 宽预览，确认构图、切点和声音后再用 720 或 1080 导出。每次输出选新目录。
- **口播去停顿**。上面的示例会查找低于 −38 dB 且持续至少 0.55 秒的静音区，留出 0.12 秒余量。按响度判断，环境音会影响剪点。输出带原声，先听每个接缝。输入最长十分钟，建议长片先分段。

### Effect catalog · 效果表

| Category · 类别 | Identifiers · 可填名称 |
|---|---|
| Cuts and transitions · 硬切、甩镜、变焦模糊、漏光、亮度、匹配叠化、旋转、划入、分色、闪白、故障 | `cut`, `whip_pan`, `zoom_blur`, `light_leak`, `luma`, `match_dissolve`, `spin`, `wipe_left`, `wipe_up`, `prism`, `flash`, `glitch` |
| Masks · 圆、椭圆、矩形、圆角、心形、菱形、星形、分割、胶片 | `circle`, `ellipse`, `rect`, `rounded_rect`, `heart`, `diamond`, `star`, `split`, `filmstrip` |
| Grades · 青橙、黑白、暖胶片、故障、漂白、高明度、黑色电影、双色、录像带、原色 | `teal_orange`, `monochrome`, `warm_analogue`, `glitch`, `bleach_bypass`, `pastel`, `noir`, `duotone`, `vhs`, `none` |
| Timing · 匀速、缓停、平滑、快慢快、定格 | `linear`, `brake`, `flow`, `rush`, `freeze` |
| Layout · 全屏、左右、上下、画中画 | `full`, `split`, `stack`, `pip` |

Match dissolves use brightness differences. Pre-align the subject manually. Avoid rapid flashes in sensitive contexts. 匹配叠化需要自行对齐主体。使用闪白、故障等效果时留意频闪。
