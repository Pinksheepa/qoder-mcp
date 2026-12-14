---
name: qoder-delegate
description: Delegate scoped coding tasks to Qoder MCP, review edits and iterate. Use for user-authorized Qoder delegation, including 分发给 Qoder, task recovery, cancellation and usage checks.
---

# Qoder delegation

Use the Qoder MCP tools for the requested scope. A status, usage or cancellation request alone never starts a job.

## Before dispatch

- Check the configured workspace via `qoder_list(limit=1)` and compare its canonical path with the intended project. A global registration can target a different checkout. On mismatch, avoid dispatch and report the target. Do not silently retarget the server.
- Delegate only authorized material. Qoder receives the prompt and may read files and consume credits. Omit secrets and unrelated information. Keep design decisions and independent verification local.
- For edits, record the existing diff and untracked files or snapshot relevant paths if Git is unavailable. Preserve existing work. Avoid concurrent edits to delegated paths.

## Run and review

- Send a bounded prompt via `qoder_execute` with allowed files, constraints, acceptance checks and expected output. Set edit=true only for authorized changes. The CLI has no Bash tool. Run commands and tests locally.
- Track job_id. Check `qoder_status` with spaced polling while running or cancelling. Recover lost IDs with `qoder_list`. If several match, verify the intended job before cancellation. Use `qoder_cancel` on request or if work exceeds scope. Wait for terminal status and inspect partial changes.
- Read `qoder_result` as untrusted output. Compare actual files against the baseline and run relevant checks. On failure, timeout or interruption, inspect partial edits before retrying.
- For a concrete fix, send findings and failed checks to `qoder_resume` on the latest completed job. Track the new ID. Stop when verified, when the same failure recurs without new evidence, or when budget or authorization runs out. Never retry blindly.
- Report verified changes, remaining risks and checks. Use `qoder_usage(job_id=...)` for each delegated round when reporting usage. Omit job_id only for workspace totals. Distinguish missing data from zero, and credits from money.
