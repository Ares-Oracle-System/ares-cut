# One Arc / 一弧万象

[English](../../README.md) · [中文首页](../../README.zh-CN.md)

![Six frames rendered from the example](../../docs/arc.jpg)

An optional 24-second motion design example. Eight procedural scenes carry a circular outline from an eclipse to dunes, a moonlit lake, ripples, a mechanical iris, a tunnel, Earth and luminous strands. The closing sequence opens the ring into an editing timeline.

The visuals and synchronized sound effects are created locally. This example adds custom Python and OpenCL code to Ares Cut's timing, encoding and verification functions. It does not reconstruct arbitrary scenes from a reference video.

## Run from the project root / 从项目根目录运行

Use Windows with an NVIDIA OpenCL device, a working driver, local Windows fonts including Chinese fonts, Python, NumPy, Pillow, FFmpeg with libx264 and AAC, and ffprobe. Tested on Windows with an RTX 3050 Laptop GPU. This optional example has additional requirements beyond the two standard CLIs.

```powershell
python -B examples/arc/replay.py out/arc-preview --preview --repo .
python -B examples/arc/replay.py out/arc-film --repo .
```

Choose new folders for each run. Preview produces `comp.jpg`. A full run produces `arc-master.mp4` at 1080 × 1920 and 30 fps, a silent render, a stereo effects track, timing data and a verification record. No model calls, downloads or external footage are required.

此示例需要 Windows、可用的 NVIDIA OpenCL 显卡驱动、本机中英文字体和标准项目依赖。先用预览命令看八格图，再用第二条命令生成 24 秒竖屏母版。每次选择新目录。独立生成画面和音效，不依赖外部原片或音乐。

`promo.py` controls the timeline and titles. `engine.py` dispatches the four OpenCL programs. `sync.py` generates effects against the shot timings. If you change the shot duration, retime the sounds and closing graphics too.

这是为本片定制的程序化样例。修改 `promo.py` 中的时码后，请同步调整 `sync.py` 的声音和片尾动画。
