# Changelog / 版本记录

## 0.3.0

- Preview or request a shot list with `arescut api` or [Python](docs/api.md#python). Supports OpenAI-compatible Chat Completions, pace and exact duration, local validation and provider-reported token counts.
- The local agent, reference editing and rendering paths remain offline. No new package dependencies.

新增[可选 AI 分镜接口](docs/api.md#中文)。支持离线预览、选择节奏、指定时长、校验分镜和查看服务商返回的用量。保留原有离线剪辑方式，无新增依赖。

## 0.2.0

- Local two-template editor, custom shot plans, speed curves, masks, captions, optional narration and batch export.
- CutFX for reference pacing, exact timing from earlier reports, audio onsets, silence trimming, transitions, color and multiple aspect ratios.
- Compact anonymous summaries, validated shot-only decisions and a reusable [agent skill](skills/arescut/SKILL.md).
- Two local examples generate their own media. Try the [product reel](README.md#quick-start) or the [poster montage](docs/effects.md#quick-start).

首个公开版本包括双模板与自定分镜、参考视频剪点估算、剪辑报告逐帧复用、音频卡点、口播去停顿和多画幅导出。提供匿名摘要、受限的 Agent 决策文件，以及两组可复跑的合成素材示例。
