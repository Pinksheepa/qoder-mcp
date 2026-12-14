# qoder-mcp

[中文说明](README.zh-CN.md)

An independent stdio MCP server for delegating tasks to a local Qoder CLI. Start a job, review its output and file changes, then send feedback to the same session.

## Codex marketplace

Requires Linux, Git, uvx, Python 3.11+ and a logged-in Qoder CLI. Restart Codex after installation. The plugin uses the launch working directory and read-only tools. Confirm the workspace with qoder_list before delegating. Use the manual setup below instead if you need editing or an explicit workspace. The plugin installs the server directly from the GitHub tag and bundles the delegate skill.

```sh
codex plugin marketplace add https://github.com/Pinksheepa/qoder-mcp.git
codex plugin add qoder-mcp@pinksheepa
```

## Local install

Use Python 3.11+ on Linux with a logged-in Qoder CLI. Tested with Qoder CLI CN 1.1.81. From this checkout, create a virtual environment and register a distinct Codex server for a trusted workspace.

```sh
uv sync
codex mcp add qoder-local -- "$PWD/.venv/bin/qoder-mcp" --workspace /absolute/path/to/project
```

Alternatively run `python -m pip install .` in an active virtual environment. Pass `--cli /absolute/path/to/qoderclicn` to override detection. The server checks qoderclicn and qodercli on PATH, then common CN install locations. International CLI compatibility is unverified.

## Review loop

1. Call `qoder_execute` with a prompt. Save the returned job_id.
2. Poll `qoder_status` with job_id while status is running.
3. Fetch `qoder_result` with job_id. Check status for completed, failed, timeout or interrupted. Verify the diff and run tests yourself.
4. Call `qoder_resume` with the latest completed job_id and a feedback prompt. Track the new job_id. The session retains its original edit permission.

One active job per workspace and state directory. The timeout defaults to 1800 seconds and can be set with `--timeout`. Cancellation can leave partial edits. Disconnecting a client can leave a job running. A timeout or failure can leave partial edits.

## Trust and privacy

Add `--allow-edit` to the server command and pass `edit=true` on execution to enable Write and Edit. Read, Glob and Grep are enabled by default. The CLI tool list excludes Bash. These settings do not provide OS isolation. Only use trusted clients, workspaces and CLI configurations. A globally registered server always targets its configured workspace, even from another project.

Qoder receives prompts and may receive source code. Usage may incur charges. Avoid secrets in prompts, which also appear in CLI arguments. Job results persist under `$XDG_STATE_HOME/qoder-mcp` (default `~/.local/state/qoder-mcp`) until manually removed. Qoder manages its own sessions separately.

## Development

```sh
uv run python -m unittest discover -s tests -v
uv build
# Optional live test using Qoder credits in a disposable directory
uv run python tests/live.py
```

## v0.2.0 job management

- `qoder_list(limit=20, offset=0)` returns workspace and recent job metadata. Maximum page size is 100. Timestamps are Unix seconds.
- `qoder_cancel(job_id)` requests a stop. Poll through cancelling until terminal. A job may finish before the request takes effect. Cancellation does not undo writes or charges.
- `qoder_usage(job_id)` shows reported credits, USD and tokens. Omit job_id for the workspace sum. Each reported_jobs count describes coverage. Missing metrics are null when no job reports them. CLI totals are not an account balance.
- Install [qoder-delegate](skills/qoder-delegate/SKILL.md) by copying its directory into ~/.codex/skills. Invoke with `$qoder-delegate` in a fresh session.


[MIT License](LICENSE) © 2026 Pinksheepa
