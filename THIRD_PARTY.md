# Dependencies and media rights / 依赖和素材权利

The [MIT license](LICENSE) covers original Ares Cut code, documentation and
example recipes. It does not relicense any software or media supplied separately.
This source tree contains no FFmpeg builds, font files, pretrained models or input footage.

| Component | Use | Upstream terms |
|---|---|---|
| [Python](https://docs.python.org/3/license.html) | Runtime | PSF license and notices |
| [Pillow](https://pillow.readthedocs.io/en/stable/about.html#license) | Compositing, type, image operations | MIT-CMU |
| [NumPy](https://numpy.org/doc/stable/license.html) | Sampling, analysis, geometry | BSD-3-Clause and distribution notices |
| [FFmpeg and ffprobe](https://ffmpeg.org/legal.html) | Separate command-line processes | LGPL 2.1+ by default. GPL components such as [libx264](https://www.videolan.org/developers/x264.html) change build terms. Check the exact build with `ffmpeg -L` and `ffmpeg -buildconf`. |
| [setuptools](https://github.com/pypa/setuptools/blob/main/LICENSE) | Optional package build | MIT |
| [pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft) | Optional experimental draft handoff | Apache-2.0 |
| [tokenizers](https://github.com/huggingface/tokenizers) | Optional local measurement only | Apache-2.0. Vocabulary and merge data are separately supplied. |

Use media, typography, reference material and outputs only within your rights.
The demo generates its own geometry, lighting and masks, without recordings.
Check codec, patent, font and redistribution terms for your own build and use.
No license to third-party music, footage, typefaces, editor templates or branding
is granted by this project.

本项目的 MIT 许可仅适用于原创代码、文档和示例配方。依赖、编解码器、字体、
参考片和素材沿用各自的授权。发布时请核对实际构建与用途，不要把本机程序、
字库、词表、个人工程或媒体文件打进源码包。
