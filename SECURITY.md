# Security and privacy / 安全与隐私

Use an up-to-date local Python, Pillow and FFmpeg build. Run only projects and media you trust. Input validation limits paths, formats and edit parameters. Ares Cut is not a sandbox for malicious media.

Keep project folders, filenames, diagnostics, private captions, audio, reports and editor drafts local. If using an agent, share only a reviewed successful `arescut summary` response. Keep output paths and execution under your control. Never paste an AI session, key or password into a brief or an issue.

Only the explicit [API planner](docs/api.md) sends a model request. Review the destination and payload first. Configure keys in the local process environment, never in briefs, command arguments, screenshots or commits. Use a trusted endpoint and rotate any accidentally exposed key at the provider.

For a suspected vulnerability, use **Security → Report a vulnerability** on GitHub if available. Otherwise open a minimal issue requesting a private contact channel. Omit sensitive details, exploit material and affected media from public discussions.

请使用可信的本地媒体和及时更新的依赖。程序会校验输入，但没有隔离恶意媒体的沙箱。只把检查过的匿名摘要交给 Agent，切勿把密钥、会话、原片、私人字幕、本机路径和工程草稿贴到公开页面。发现安全问题时优先使用仓库的私密报告入口。若该入口不可用，可开一个不含漏洞细节的议题请求私下联系。

主动使用 [API 分镜](docs/api.md#中文)前，请核对服务地址和预览内容。密钥仅通过本机进程的环境变量提供，不能写入任务文件、命令行参数、截图或代码。若密钥意外公开，请及时在服务商处更换。
