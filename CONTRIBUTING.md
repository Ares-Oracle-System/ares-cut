# Contributing / 参与贡献

Ares Cut welcomes small, testable edits. Open a [GitHub issue](https://github.com/Ares-Oracle-System/ares-cut/issues) with the workflow you want to improve. For a bug, include the operating system, Python and FFmpeg versions, a short reproduction command and what you expected. Replace any personal paths with placeholders.

欢迎提交能复现的问题和小范围改进。请附系统、Python 与 FFmpeg 版本、最短复现命令、预期和实际结果。复现时优先用合成素材，删除私人路径和账号信息。

## Before a pull request / 提交前

```sh
python -m unittest discover -s tests -v
python -m arescut demo -o out/review
python -m arescut summary out/review/brief.json
python -m cutfx catalog
```

- Add a regression test for the behavior you change. For a visual change, include the relevant frame numbers and verify both ends of the transition.
- Keep execution local and opt-in. Do not introduce credentials, automatic downloads, startup services or model calls into the render path.
- Document changed commands in English and Chinese. Keep examples reproducible with original or synthetic assets.
- Do not attach private footage, raw transcripts, account details or editor drafts. See [security reporting](SECURITY.md).

修改行为要补回归测试。调整特效时说明检查帧号，核对转场首尾。保留手动启动和本地执行，更新中英文用法。请勿上传私人素材、完整字幕、凭据或本机剪辑工程。
