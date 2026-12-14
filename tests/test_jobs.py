import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from qoder_mcp.jobs import Jobs

FAKE = """#!/usr/bin/env python3
import json,sys,time
args=sys.argv
prompt=args[-1]
if prompt=="slow": open("started","w").close(); time.sleep(3)
if prompt=="invalid": sys.exit(2)
flag="--resume" if "--resume" in args else "--session-id"
print(json.dumps(dict(result=args[1:],session_id=args[args.index(flag)+1],is_error=prompt=="error",
    total_credits=0.25, total_cost_usd=0, usage={"input_tokens":3},
    permission_denials=["Write"] if prompt=="denied" else [])))
"""


class TestJobs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cli = self.root / "fake"
        self.cli.write_text(FAKE)
        self.cli.chmod(0o700)
        env = patch.dict(os.environ, XDG_STATE_HOME=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.jobs = Jobs(self.root, self.cli, timeout=1)

    def finish(self, job):
        for p in self.jobs.workers:
            p.wait(5)
        return self.jobs.result(job["job_id"])

    def test_read_only(self):
        with self.assertRaises(ValueError):
            self.jobs.start("write", True)
        result = self.finish(self.jobs.start("--test"))
        args = result["result"]
        self.assertEqual(args[-2:], ["--", "--test"])
        self.assertNotIn("Write", args)
        self.assertNotIn("Bash", args)

    def test_resume(self):
        self.jobs = Jobs(self.root, self.cli, allow_edit=True)
        first = self.finish(self.jobs.start("create", True))
        with self.assertRaises(ValueError):
            Jobs(self.root, self.cli).start("again", previous=first["job_id"])
        second = self.finish(self.jobs.start("again", previous=first["job_id"]))
        self.assertEqual(first["session"], second["session"])
        self.assertIn("--resume", second["result"])
        self.assertIn("Write", second["result"])
        with self.assertRaises(ValueError):
            self.jobs.start("stale", previous=first["job_id"])

    def test_busy_and_timeout(self):
        job = self.jobs.start("slow")
        with self.assertRaisesRegex(ValueError, "busy"):
            Jobs(self.root, self.cli).start("race")
        self.assertEqual(self.finish(job)["status"], "timeout")

    def test_failures(self):
        for prompt in ["error", "denied", "invalid"]:
            self.assertEqual(self.finish(self.jobs.start(prompt))["status"], "failed")

    def test_validation(self):
        with self.assertRaises(ValueError):
            self.jobs.result("../fake")
        with self.assertRaises(ValueError):
            self.jobs.start(" ")

    def test_cancel_across_clients(self):
        self.jobs = Jobs(self.root, self.cli, timeout=10)
        job = self.jobs.start("slow")
        other = Jobs(self.root, self.cli)
        for _ in range(100):
            if (self.root / "started").exists():
                break
            time.sleep(0.01)
        self.assertTrue((self.root / "started").exists())
        self.assertIn(
            other.cancel(job["job_id"])["status"], ("cancelling", "cancelled")
        )
        self.assertEqual(self.finish(job)["status"], "cancelled")
        self.assertEqual(other.cancel(job["job_id"])["status"], "cancelled")
        self.assertIsNone(other.usage()["totals"]["total_credits"])
        self.assertEqual(self.finish(self.jobs.start("next"))["status"], "completed")

    def test_history_and_usage(self):
        first = self.finish(self.jobs.start("secret"))
        second = self.finish(self.jobs.start("again", previous=first["job_id"]))
        self.assertEqual(self.jobs.listing(1)["jobs"][0]["job_id"], second["job_id"])
        self.assertEqual(self.jobs.listing(1, 1)["jobs"][0]["job_id"], first["job_id"])
        self.assertNotIn("secret", str(self.jobs.listing()))
        self.assertEqual(self.jobs.usage(first["job_id"])["totals"]["input_tokens"], 3)
        self.assertEqual(
            self.jobs.usage()["totals"],
            {
                "input_tokens": 6,
                "output_tokens": None,
                "total_credits": 0.5,
                "total_cost_usd": 0,
            },
        )
        self.assertEqual(self.jobs.usage()["reported_jobs"]["output_tokens"], 0)
        self.assertEqual(self.jobs.cancel(first["job_id"])["status"], "completed")
        with self.assertRaises(ValueError):
            self.jobs.listing(101)
