# Ares Cut

**[简体中文](README.zh-CN.md) · English**　|　[Quick start](#quick-start) · [AI API](docs/api.md) · [Reference editing](#cut-to-a-reference-video) · [Agent skill](skills/arescut/SKILL.md) · [Examples](examples)

**Give your agent a shot list. Let Python render the video.** Ares Cut is a local video editor for product reels, short-form montages and dialogue cleanup. Use a reference video as a timing template, make several cuts from one brief, and verify the resulting MP4 before delivery.

| What you get | How it works |
|---|---|
| **Zero model calls to render** | Python controls the timeline, compositing and export. FFmpeg handles media decoding and encoding. Re-render offline with no model tokens or subscription. |
| **Bring your own AI** | Use a JSON-capable agent with your own login, or [connect a Chat Completions API](docs/api.md) for one planning request. Keep the validated shot list and render it offline as often as you like. |
| **Small agent inputs** | The four-clip demo takes **142 vs 366 BPE units** for its compact summary vs full plan, a **61.2% reduction** in that input. [Reproduce the measurement](docs/agent.md). |
| **Reusable edits** | Estimate the pacing of an authorized MP4 or carry over exact frame boundaries from a prior report. Replace the footage and render again. |

## Quick start

Use Python 3.10+, FFmpeg with libx264, ffprobe and a local font. Put both executables on PATH or set `FFMPEG_EXE` and `FFPROBE_EXE`. Use a virtual environment for installation. See [setup](docs/editing.md#setup) for Windows and shell examples.

```sh
git clone https://github.com/Ares-Oracle-System/ares-cut.git
cd ares-cut
python -m pip install .
python -m arescut demo -o out/demo
```

Open **`out/demo/edit.mp4`**. The demo creates four synthetic clips, matching mattes, a reusable brief and a verified six-shot edit. Expect a silent 9.4-second video at 360 × 640, 30 fps. No media download is needed. If NumPy and Pillow are already installed, you can run from source without the install step. Always pick a fresh output directory.

## Optional AI planning

Turn the demo into a brisk five-second cut. First inspect exactly what would be sent. This preview needs no key or network.

```sh
python -m arescut api out/demo/brief.json --model preview --pace brisk --seconds 5 --dry-run
```

After [setting your model and endpoint](docs/api.md), run the following commands. Only the first makes a request, which your provider may bill. It sends anonymous timing data and editing instructions. Media, paths, titles and subtitle text stay local.

```sh
python -m arescut api out/demo/brief.json --pace brisk --seconds 5 -o out/decision.json
python -m arescut render out/demo/brief.json --decision out/decision.json -o out/remix --width 360
```

Use OpenAI, a compatible HTTPS service or a local server. The [Python API](docs/api.md#python) can pass the validated decision directly to the renderer. **Rendering never calls a model.**

## Pick a workflow

| Task | Command or guide |
|---|---|
| Product reel, catalog, speed ramp, freeze frame, custom focus, split screen, timed captions and narration | [Core editing and JSON fields](docs/editing.md) · `python -m arescut plan out/demo/brief.json` |
| Beat grids, audio onsets, moving transitions, masks, color grades, picture-in-picture and still images | [CutFX guide](docs/effects.md) · `python -m cutfx catalog` |
| Trim long silences and retain the speaker's audio | `python -m cutfx tighten talk.mp4 -o out/talk` |
| Multiple versions, exact replays or finishing in an editor | [Batch and handoff](docs/editing.md) · [Agent workflow](docs/agent.md) |

**Your own clips.** Place a `brief.json` beside a video with the content `{"clips":["product.mp4"],"template":"paper","title":"FORM"}`. Run `python -m arescut render brief.json -o out/product`. Core montages crop to 9:16 and **mute source audio**. Use a separate voice track or the dialogue command above.

## Cut to a reference video

Put an authorized reference and replacement clips in `local/`. This example uses a video and a still image. Ares Cut reads them locally.

```sh
python -m cutfx analyze local/reference.mp4
python -m cutfx plan local/a.mp4 local/b.jpg --reference local/reference.mp4 -o local/edit.json
python -m cutfx render local/edit.json -o out/remix --width 720
```

**Have a previous export?** Replace `--reference local/reference.mp4` with `--timing-report out/demo/report.json` to reuse the verified frame boundaries. A rendered reference can only provide estimates. Flashes, fast pans and dissolves can shift or hide cuts. This workflow uses ordinary media or JSON templates. It does not import proprietary editing templates or copy the reference footage into your film.

CutFX includes hard cuts plus 11 transitions, 9 mask shapes, 9 color treatments, four layouts and 9:16, 16:9, 1:1 and 4:5 output. [Try a ten-second poster montage](docs/effects.md#quick-start) with no source media.

## Bring your own agent

Start with the generated demo. Share only the successful summary with your agent, keep media and filenames local, then save its proposed shots as JSON. The sample decision below makes a five-second edit.

```sh
python -m arescut summary out/demo/brief.json
python -m arescut plan out/demo/brief.json --decision examples/decision.json
python -m arescut render out/demo/brief.json --decision examples/decision.json -o out/short --width 360
```

The [decision](examples/decision.json) can select clip indices, durations, layouts, curves and transitions. It cannot supply file paths, commands or credentials. The [manual brief](examples/brief.json) requires your own files and locks timing with `cut_at`. Use the **generated demo brief** for the commands above. The agent client's own usage, privacy settings and chat overhead are separate from local rendering. No model account is needed for manual edits.

[Agent protocol](docs/agent.md) · [Skill](skills/arescut/SKILL.md) · [Editing limits](docs/editing.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md) · [MIT](LICENSE) · [Third-party notices](THIRD_PARTY.md)
