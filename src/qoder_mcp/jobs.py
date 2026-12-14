"""One detached job per canonical workspace, shared across MCP clients."""

import fcntl
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path


def find_cli(explicit=None):
    candidates = (
        [explicit]
        if explicit
        else [
            "qoderclicn",
            "qodercli",
            Path.home() / ".qodersec/bin/qoderclicn",
            Path.home() / ".qoder-cn/bin/qoderclicn/qoderclicn",
        ]
    )
    for candidate in candidates:
        path = shutil.which(str(candidate))
        if path:
            return str(Path(path).absolute())
    raise ValueError("Qoder CLI unavailable. Pass --cli with the executable path.")


class Jobs:
    def __init__(self, root, cli, timeout=1800, allow_edit=False):
        self.root = Path(root).resolve(strict=True)
        if not self.root.is_dir() or timeout <= 0:
            raise ValueError("Expected a workspace directory and positive timeout")
        self.cli = find_cli(cli)
        self.timeout = timeout
        self.allow_edit = allow_edit
        base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
        key = hashlib.sha256(os.fsencode(self.root)).hexdigest()
        self.state = base.resolve() / "qoder-mcp" / key
        self.state.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.workers = []

    def lock(self, stream):
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            return False

    def read(self, job_id):
        job = str(uuid.UUID(job_id))
        if job != job_id or not (self.state / job).is_file():
            raise ValueError("Unknown job")
        return json.loads((self.state / job).read_text())

    def result(self, job_id):
        self.workers = [p for p in self.workers if p.poll() is None]
        with (self.state / "lock").open("a") as lock:
            free = self.lock(lock)
            data = self.read(job_id)
            if data["status"] == "running" and (
                free or (self.state / "latest").read_text() != job_id
            ):
                data["status"] = "interrupted"
            elif (
                data["status"] == "running"
                and (self.state / job_id).with_suffix(".cancel").exists()
            ):
                data["status"] = "cancelling"
            return data

    def cancel(self, job_id):
        data = self.result(job_id)
        if data["status"] == "running":
            (self.state / job_id).with_suffix(".cancel").touch()
            data = self.result(job_id)
        return {"job_id": job_id, "status": data["status"]}

    def history(self):
        for path in self.state.glob("????????-????-????-????-????????????"):
            if path.is_file():
                data = self.result(path.name)
                yield {k: v for k, v in data.items() if k not in ("result", "session")}

    def listing(self, limit=20, offset=0):
        if not 1 <= limit <= 100 or offset < 0:
            raise ValueError("Expected limit 1..100 and nonnegative offset")
        rows = sorted(
            self.history(), key=lambda r: r.get("started_at", 0), reverse=True
        )
        return {
            "workspace": str(self.root),
            "total": len(rows),
            "jobs": rows[offset : offset + limit],
        }

    def usage(self, job_id=None):
        rows = [self.result(job_id)] if job_id is not None else list(self.history())
        totals, reported = {}, {}
        for key in ("total_credits", "total_cost_usd", "input_tokens", "output_tokens"):
            values = [r.get("usage", {}).get(key) for r in rows]
            valid = [v for v in values if type(v) in (int, float) and math.isfinite(v)]
            totals[key] = (
                (sum(valid) if key.endswith("tokens") else math.fsum(valid))
                if valid
                else None
            )
            reported[key] = len(valid)
        return {"jobs": len(rows), "totals": totals, "reported_jobs": reported}

    def start(self, prompt, edit=False, previous=None):
        if not prompt.strip() or len(prompt.encode()) > 64000:
            raise ValueError("Prompt must contain 1–64000 bytes of text")
        self.workers = [p for p in self.workers if p.poll() is None]
        with (self.state / "lock").open("a") as lock:
            if not self.lock(lock):
                raise ValueError("Workspace busy")
            latest = self.state / "latest"
            session = str(uuid.uuid4())
            if previous is not None:
                old = self.read(previous)
                if latest.read_text() != previous or old["status"] != "completed":
                    raise ValueError("Only the latest completed job can be resumed")
                session, edit = old["session"], old["edit"]
            if edit and not self.allow_edit:
                raise ValueError(
                    "Editing disabled. Start server with --allow-edit to opt in."
                )
            job = str(uuid.uuid4())
            path = self.state / job
            temp = path.with_suffix(".new")
            temp.write_text(
                json.dumps(
                    {
                        "job_id": job,
                        "status": "running",
                        "started_at": time.time(),
                        "edit": edit,
                        "previous": previous,
                    }
                )
            )
            latest.write_text(job)
            temp.replace(path)
            # Pass the open lock to the worker so a client disconnect cannot unlock it.
            proc = subprocess.Popen(
                [sys.executable, str(Path(__file__).with_name("worker.py")), str(path)],
                cwd=self.root,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                pass_fds=(lock.fileno(),),
                start_new_session=True,
            )
            self.workers.append(proc)
            with proc.stdin:
                proc.stdin.write(
                    json.dumps(
                        {
                            "cli": self.cli,
                            "timeout": self.timeout,
                            "session": session,
                            "edit": edit,
                            "resume": previous is not None,
                            "prompt": prompt,
                        }
                    ).encode()
                )
            return {"job_id": job, "status": "running"}
