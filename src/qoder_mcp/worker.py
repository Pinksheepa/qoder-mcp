import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def run(path, cli, timeout, session, edit, resume, prompt):
    tools = ["Read", "Glob", "Grep"]
    if edit:
        tools.extend(["Edit", "Write"])
    args = [
        cli,
        "--strict-mcp-config",
        "--setting-sources",
        "user",
        "--permission-mode",
        "accept_edits" if edit else "dont_ask",
        "--tools",
        *tools,
        "--resume" if resume else "--session-id",
        session,
        "-o",
        "json",
        "-p",
        "--",
        prompt,
    ]
    stop = path.with_suffix(".cancel")
    if stop.exists():
        return {"status": "cancelled"}
    deadline = time.monotonic() + timeout
    with subprocess.Popen(
        args,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        start_new_session=True,
    ) as proc:
        while True:
            try:
                stdout, _ = proc.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                cancelled = stop.exists()
                if not cancelled and time.monotonic() < deadline:
                    continue
                # Only the owning worker signals its unreaped child group.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                return {"status": "cancelled" if cancelled else "timeout"}
    response = json.loads(stdout)
    usage = response.get("usage") or {}
    denied = len(response.get("permission_denials") or [])
    failed = proc.returncode or response.get("is_error", True) or denied
    return {
        "status": "failed" if failed else "completed",
        "edit": edit,
        "session": response.get("session_id") or session,
        "denied": denied,
        "usage": {
            "total_credits": response.get("total_credits"),
            "total_cost_usd": response.get("total_cost_usd"),
            "input_tokens": usage.get("input_tokens"),
            "output_tokens": usage.get("output_tokens"),
        },
        "result": response.get("result", ""),
    }


if __name__ == "__main__":
    path = Path(sys.argv[1])
    try:
        data = run(path, **json.load(sys.stdin))
    except (ValueError, OSError, TypeError, AttributeError) as exc:
        data = {
            "status": "failed",
            "result": f"CLI error ({type(exc).__name__}). Check CLI version and login.",
        }
    temp = path.with_suffix(".tmp")
    temp.write_text(
        json.dumps({**json.loads(path.read_text()), **data, "finished_at": time.time()})
    )
    temp.replace(path)
