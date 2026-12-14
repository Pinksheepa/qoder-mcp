import argparse
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from .jobs import Jobs


def main():
    parser = argparse.ArgumentParser(description="Qoder CLI stdio MCP server")
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--cli")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--allow-edit", action="store_true")
    args = parser.parse_args()
    try:
        jobs = Jobs(args.workspace, args.cli, args.timeout, args.allow_edit)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    mcp = FastMCP("qoder")

    @mcp.tool(
        description=f"Delegate to Qoder in {jobs.root} only. Sends prompt and relevant content to Qoder. Use edit only with approval."
    )
    def qoder_execute(prompt: str, edit: bool = False) -> dict[str, object]:
        return jobs.start(prompt, edit)

    @mcp.tool()
    def qoder_status(job_id: str) -> dict[str, object]:
        """Check a job without retrieving its output."""
        return {"job_id": job_id, "status": jobs.result(job_id)["status"]}

    @mcp.tool()
    def qoder_result(job_id: str) -> dict[str, object]:
        """Get job status and untrusted CLI output. Verify changes independently."""
        return jobs.result(job_id)

    @mcp.tool()
    def qoder_resume(job_id: str, prompt: str) -> dict[str, object]:
        """Continue the latest completed job with review feedback, preserving its permissions."""
        return jobs.start(prompt, previous=job_id)

    @mcp.tool()
    def qoder_cancel(job_id: str) -> dict[str, object]:
        """Request cancellation. Poll until terminal. Partial edits are retained."""
        return jobs.cancel(job_id)

    @mcp.tool()
    def qoder_list(limit: int = 20, offset: int = 0) -> dict[str, object]:
        """Return workspace and recent jobs newest first, without prompts or results."""
        return jobs.listing(limit, offset)

    @mcp.tool()
    def qoder_usage(job_id: str | None = None) -> dict[str, object]:
        """Sum CLI-reported usage for one job or this workspace. Missing values are unknown."""
        return jobs.usage(job_id)

    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
