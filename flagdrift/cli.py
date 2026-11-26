"""Command line interface: `flagdrift --project 1`."""
from __future__ import annotations

import argparse
import json
import os
import sys

from rich.console import Console
from rich.table import Table

from .client import DEFAULT_API_URL, AdminClient, FlagsmithAPIError
from .diff import Drift, FlagValue, build_environment_flags, compute_drift, environment_sort_key
from .report import to_markdown


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="flagdrift",
        description="Show feature flags that differ between Flagsmith environments.",
        epilog="Auth: set FLAGSMITH_ADMIN_TOKEN to an Organisation API key. "
        "Exit codes: 0 no drift, 1 drift found, 2 error.",
    )
    p.add_argument(
        "--project",
        type=int,
        default=os.getenv("FLAGSMITH_PROJECT_ID"),
        required=not os.getenv("FLAGSMITH_PROJECT_ID"),
        help="Flagsmith project ID (or set FLAGSMITH_PROJECT_ID)",
    )
    p.add_argument(
        "--api-url",
        default=os.getenv("FLAGSMITH_API_URL", DEFAULT_API_URL),
        help=f"Admin API base URL (default: {DEFAULT_API_URL})",
    )
    p.add_argument(
        "--env",
        action="append",
        help="Only compare these environments, in this order (repeatable, not case sensitive)",
    )
    p.add_argument("--ignore", action="append", default=[], help="Ignore a feature by name (repeatable)")
    p.add_argument("--ignore-values", action="store_true", help="Compare enabled state only")
    fmt = p.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="Machine-readable output")
    fmt.add_argument("--markdown", action="store_true", help="Markdown report (for PR comments)")
    p.add_argument("--no-fail", action="store_true", help="Always exit 0, even when drift is found")
    return p.parse_args(argv)


def render_table(envs: list[str], drifts: list[Drift], console: Console) -> None:
    table = Table(title="Flag drift between environments", header_style="bold")
    table.add_column("Feature", style="bold")
    for env in envs:
        table.add_column(env)
    table.add_column("Why", style="yellow")

    def cell(v: FlagValue | None) -> str:
        if v is None:
            return "[dim]missing[/dim]"
        return f"[green]{v.label()}[/green]" if v.enabled else f"[red]{v.label()}[/red]"

    for d in drifts:
        table.add_row(d.feature, *(cell(d.values[e]) for e in envs), ", ".join(d.reasons))
    console.print(table)


def to_json(envs: list[str], drifts: list[Drift]) -> str:
    return json.dumps(
        {
            "environments": envs,
            "drift_count": len(drifts),
            "drift": [
                {
                    "feature": d.feature,
                    "reasons": d.reasons,
                    "values": {
                        e: None if v is None else {"enabled": v.enabled, "value": v.value}
                        for e, v in d.values.items()
                    },
                }
                for d in drifts
            ],
        },
        indent=2,
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    machine_output = args.json or args.markdown
    console = Console(stderr=machine_output)  # keep stdout clean for JSON / Markdown

    token = os.getenv("FLAGSMITH_ADMIN_TOKEN")
    if not token:
        console.print("[red]Set FLAGSMITH_ADMIN_TOKEN to an Organisation API key.[/red]")
        return 2

    client = AdminClient(
        token=token,
        api_url=args.api_url,
        auth_scheme=os.getenv("FLAGSMITH_AUTH_SCHEME", "Api-Key"),
    )

    try:
        envs = client.list_environments(args.project)
        if args.env:
            order = {name.lower(): i for i, name in enumerate(args.env)}
            found = {e["name"].lower() for e in envs}
            missing = [n for n in args.env if n.lower() not in found]
            if missing:
                console.print(f"[red]Environments not found: {', '.join(missing)}[/red]")
                return 2
            envs = sorted(
                (e for e in envs if e["name"].lower() in order),
                key=lambda e: order[e["name"].lower()],
            )
        else:
            envs = sorted(envs, key=lambda e: environment_sort_key(e["name"]))
        if len(envs) < 2:
            console.print("[red]Need at least two environments to compare.[/red]")
            return 2

        names = {f["id"]: f["name"] for f in client.list_features(args.project)}
        snapshot = {
            e["name"]: build_environment_flags(client.list_feature_states(e["api_key"]), names)
            for e in envs
        }
    except FlagsmithAPIError as exc:
        console.print(f"[red]{exc}[/red]")
        return 2

    drifts = compute_drift(snapshot, ignore_values=args.ignore_values, ignore_features=args.ignore)
    env_names = list(snapshot)

    if args.json:
        print(to_json(env_names, drifts))
    elif args.markdown:
        print(to_markdown(env_names, drifts), end="")
    elif drifts:
        render_table(env_names, drifts, console)
        console.print(f"\n[bold red]{len(drifts)} flag(s) drifted.[/bold red]")
    else:
        console.print(f"[bold green]No drift across {', '.join(env_names)}.[/bold green]")

    return 0 if (not drifts or args.no_fail) else 1


if __name__ == "__main__":
    sys.exit(main())
