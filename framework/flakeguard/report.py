"""Render the health report as GitHub-flavoured Markdown."""

from collections import Counter

from framework.flakeguard.scoring import TestStats

GLYPH = {"passed": "✓", "failed": "✗"}
SPARK_WIDTH = 10


def sparkline(outcomes: list[str], width: int = SPARK_WIDTH) -> str:
    return "".join(GLYPH[outcome] for outcome in outcomes[-width:])


def render_markdown(stats: list[TestStats], *, runs: int) -> str:
    counts = Counter(s.verdict for s in stats)
    summary = " · ".join(f"{verdict}: {count}" for verdict, count in sorted(counts.items()))
    lines = [
        "# FlakeGuard health report",
        "",
        f"Runs analyzed: **{runs}** · Tests: **{len(stats)}**",
        "",
        f"**{summary}**",
        "",
        "| Test | Runs | Pass rate | Flip rate | Last 10 | Verdict |",
        "|---|---:|---:|---:|---|---|",
    ]
    for s in stats:
        lines.append(
            f"| `{s.test}` | {len(s.outcomes)} | {s.pass_rate:.0%} "
            f"| {s.flip_rate:.2f} | `{sparkline(s.outcomes)}` | **{s.verdict}** |")
    flaky = [s.test for s in stats if s.verdict == "flaky"]
    lines += ["", "## Quarantine", ""]
    if flaky:
        lines += [f"- `{test}`" for test in flaky]
        lines += ["", "Apply with: `pytest --quarantine`", ""]
    else:
        lines += ["Empty -- no flaky tests detected.", ""]
    return "\n".join(lines)
