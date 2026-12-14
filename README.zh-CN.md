# qoder-mcp

独立开发的本地 MCP 服务。客户端通过 stdio 向 Qoder CLI 分发任务，检查文件改动后可在同一会话中反馈审查意见。

## Codex 自定义插件市场

需要 Linux、Git、uvx、Python 3.11+ 及已登录的 Qoder CLI。安装后重启 Codex。插件直接从 GitHub 版本标签加载服务，包含委派 Skill，默认只读。工作目录取自服务启动目录，委派前请用 qoder_list 核对路径。如需编辑或指定固定目录，请改用下方的手动安装方式。

```sh
codex plugin marketplace add https://github.com/Pinksheepa/qoder-mcp.git
codex plugin add qoder-mcp@pinksheepa
```

## 安装

需要 Linux、Python 3.11 或更高版本和已登录的 Qoder CLI。已验证中国版 1.1.81，国际版尚未验证。在仓库根目录运行以下命令，替换目标项目路径。

```sh
uv sync
codex mcp add qoder-local -- "$PWD/.venv/bin/qoder-mcp" --workspace /项目绝对路径
```

也可在虚拟环境中执行 `python -m pip install .`。自动探测失败时用 `--cli` 指定可执行文件。全局注册后，即使从其他项目调用，也会操作启动时指定的目录。

## 任务流程

1. 给 `qoder_execute` 传入 prompt，保存返回的 job_id。
2. 用 `qoder_status` 查询 job_id，直到状态离开 running。
3. 用 `qoder_result` 取回结果，检查状态、文件差异和测试结果。
4. 给 `qoder_resume` 传入最近成功任务的 job_id 和审查意见 prompt。续接沿用原权限，返回新的 job_id。

同一状态目录下每个项目一次只运行一个任务。默认超时 1800 秒，可用 `--timeout` 调整。断开客户端后任务可能继续执行。取消、失败或超时都可能留下部分改动。

## 权限与隐私

默认开放 Read、Glob、Grep。服务启动时加入 `--allow-edit` 且任务指定 `edit=true` 才开放 Write 和 Edit。工具列表排除了 Bash。工具限制无法提供操作系统级隔离，只应连接可信客户端、项目和 CLI 配置。

提示词和相关代码可能发送给 Qoder 并消耗额度。提示词会出现在进程参数中，请勿包含密钥。任务结果保留在 `$XDG_STATE_HOME/qoder-mcp`，默认路径为 `~/.local/state/qoder-mcp`，需手动清理。Qoder 会话由 CLI 单独管理。测试命令见 [英文说明](README.md)。

## v0.2.0 任务管理

- `qoder_list(limit=20, offset=0)` 按时间倒序返回项目路径和任务摘要。每页最多 100 条，时间戳单位为 Unix 秒。
- `qoder_cancel(job_id)` 请求停止任务。处于 cancelling 状态时继续查询，直到任务结束。任务可能抢先完成。取消不会回滚文件或退还额度。
- `qoder_usage(job_id)` 查看单次任务的额度、美元和 Token 数据。省略 job_id 则汇总工作区历史。reported_jobs 表示各指标的上报任务数，没有上报的指标为 null。统计仅反映 CLI 返回值，无法推算账户余额。
- 将仓库中的 [qoder-delegate](skills/qoder-delegate/SKILL.md) 所在目录复制到 ~/.codex/skills，在新会话中使用 `$qoder-delegate`。


[MIT License](LICENSE) © 2026 Pinksheepa
