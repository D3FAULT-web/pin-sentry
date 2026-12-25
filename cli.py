import asyncio
import json
from pathlib import Path

import httpx
import typer
from rich.progress import Progress

from core import approve, scan

cli = typer.Typer(no_args_is_help=True, pretty_exceptions_enable=False)


@cli.command()
def snapshot(root: Path, dest: Path):
    """Create a new baseline from a reviewed, clean release."""
    try:
        asyncio.run(approve(root, dest))
    except (OSError, ValueError, RecursionError):
        typer.echo("Snapshot refused. Check scope, policy and destination.", err=True)
        raise typer.Exit(2)
    typer.echo("Baseline created.")


@cli.command()
def verify(root: Path | None = None, baseline: Path | None = None,
           simulate: bool = False, workers: int = typer.Option(8, min=1, max=32),
           as_json: bool = typer.Option(False, "--json")):
    """Check release policy. Exit 1 blocks a release. Exit 2 means incomplete."""
    with Progress(disable=as_json) as bar:
        task = bar.add_task("Verifying", total=None)
        try:
            report = asyncio.run(scan(root, baseline, simulate, workers,
                                      lambda n, t: bar.update(task, completed=n, total=t)))
        except (OSError, ValueError, RecursionError):
            report = dict(status="error", reason="Input or baseline rejected")
    if as_json:
        typer.echo(json.dumps(report, sort_keys=True))
    else:
        typer.echo(report["status"].upper())
        for row in report.get("findings", []):
            typer.echo(f"{row['rule']:10} {ascii(row['file'])}  line {row['line']}")
        if "total" in report:
            typer.echo(f"{report['total']} findings across {report['files']} scanned files")
    raise typer.Exit({"pass": 0, "block": 1, "error": 2}[report["status"]])


@cli.command()
def status():
    """Read the loopback daemon only."""
    try:
        response = httpx.get("http://127.0.0.1:8000/api/report", trust_env=False, timeout=3)
        typer.echo(json.dumps(response.raise_for_status().json()))
    except (httpx.HTTPError, ValueError):
        raise typer.Exit(2)


if __name__ == "__main__":
    cli()
