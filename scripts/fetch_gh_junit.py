"""Pull JUnit XML artifacts from a GitHub repo's recent Actions runs and ingest
them into an Argus history, so you can point the tool at *someone else's* CI.

Needs the GitHub CLI (`gh`) authenticated. It lists recent successful+failed
runs of a workflow, downloads each run's artifacts, keeps the JUnit `.xml`
files, and calls `argus ingest` once per run (run-id = the GitHub run id, which
is monotonic, so history stays chronological).

    python scripts/fetch_gh_junit.py OWNER/REPO --artifact junit --limit 15
    argus report --history-dir .argus-gh

Not every repo uploads JUnit as an artifact -- many push coverage to a service
instead and expose nothing here. If a repo comes back empty, that's a real
finding about that repo's CI, not a bug in this script. Reporting "boringly
healthy" or "no JUnit artifacts published" is a legitimate outcome.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def gh_json(*args) -> list | dict:
    out = subprocess.run(["gh", *args], capture_output=True, text=True)
    if out.returncode != 0:
        sys.exit(f"gh {' '.join(args)} failed:\n{out.stderr}")
    return json.loads(out.stdout)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="OWNER/REPO")
    parser.add_argument("--artifact", default="junit",
                        help="substring of the artifact name holding JUnit XML")
    parser.add_argument("--limit", type=int, default=15, help="how many runs to pull")
    parser.add_argument("--history-dir", default=".argus-gh")
    parser.add_argument("--workflow", default=None, help="workflow file or name to filter")
    args = parser.parse_args(argv)

    list_args = ["run", "list", "-R", args.repo, "-L", str(args.limit),
                 "--json", "databaseId,displayTitle,conclusion"]
    if args.workflow:
        list_args += ["-w", args.workflow]
    runs = gh_json(*list_args)
    if not runs:
        print(f"no workflow runs found for {args.repo}")
        return 1

    ingested = 0
    for run in runs:
        run_id = str(run["databaseId"])
        with tempfile.TemporaryDirectory() as tmp:
            dl = subprocess.run(
                ["gh", "run", "download", run_id, "-R", args.repo, "-D", tmp],
                capture_output=True, text=True)
            if dl.returncode != 0:
                print(f"run {run_id}: no downloadable artifacts, skipping")
                continue
            xmls = [p for p in Path(tmp).rglob("*.xml")
                    if args.artifact.lower() in str(p).lower()
                    or args.artifact.lower() in p.name.lower()]
            if not xmls:
                # fall back to any xml if the name filter matched nothing
                xmls = list(Path(tmp).rglob("*.xml"))
            if not xmls:
                print(f"run {run_id}: artifacts present but no JUnit .xml, skipping")
                continue
            staged = Path(tmp) / "_junit"
            staged.mkdir()
            for i, x in enumerate(xmls):
                shutil.copy(x, staged / f"{i}-{x.name}")
            rc = subprocess.run(
                [sys.executable, "-m", "argus", "ingest", str(staged),
                 "--source", args.repo.split("/")[-1],
                 "--run-id", run_id, "--history-dir", args.history_dir]).returncode
            if rc == 0:
                ingested += 1
                print(f"run {run_id}: ingested ({run['conclusion']})")

    print(f"\ningested {ingested}/{len(runs)} runs into {args.history_dir}/")
    print(f"now run:  argus report --history-dir {args.history_dir}")
    return 0 if ingested else 1


if __name__ == "__main__":
    raise SystemExit(main())
