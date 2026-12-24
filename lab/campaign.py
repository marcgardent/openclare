#!/usr/bin/env python3
"""Puts every entry of a sequence of the catalogue in the queue of lab, all on
one reference.

    python3 lab/campaign.py campaign-1x --ref v1.0.0 [--from NAME] [--dry-run]

The entries of the papers read what those before them left in the checkout of
their commit, and a campaign lasts days: on `main`, a merge in the middle
would send the rest to another checkout. Each entry is one `lab run --detach`,
in the order of the sequence, so that one that fails does not stop the others.
In a batch that compares references (the axis `ref`), `main` becomes --ref
and the others stay. The catalogue is the jobs.toml beside this script.
`--from` starts at an entry, to go on with a campaign; `--dry-run` prints the
commands and queues nothing.
"""

import argparse
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

CATALOGUE = Path(__file__).resolve().parent / "jobs.toml"


def command(name, entry, reference):
    line = ["lab", "--catalogue", str(CATALOGUE), "run", name, "--detach"]
    compared = entry.get("axes", {}).get("ref")
    if compared is None:
        return [*line, "--ref", reference]
    values = [value["value"] if isinstance(value, dict) else value for value in compared]
    return [*line, "--axis", "ref=" + ",".join(reference if value == "main" else value for value in values)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sequence")
    parser.add_argument("--ref", required=True, help="the tag or the commit every entry runs on")
    parser.add_argument("--from", dest="first", metavar="NAME", help="leave out the entries before this one")
    parser.add_argument("--dry-run", action="store_true", help="print the commands, queue nothing")
    options = parser.parse_args()

    catalogue = tomllib.loads(CATALOGUE.read_text())
    entries = {entry["name"]: entry for kind in ("job", "batch") for entry in catalogue.get(kind, [])}
    sequences = {sequence["name"]: sequence["jobs"] for sequence in catalogue.get("sequence", [])}
    if options.sequence not in sequences:
        sys.exit(f"no sequence {options.sequence} (known: {', '.join(sequences)})")
    names = sequences[options.sequence]
    if options.first:
        if options.first not in names:
            sys.exit(f"{options.first} is not in {options.sequence}")
        names = names[names.index(options.first):]
    for name in names:
        line = command(name, entries[name], options.ref)
        print(shlex.join(line), flush=True)
        if not options.dry_run and subprocess.run(line).returncode != 0:
            sys.exit(f"{name} was not queued: go on with --from {name}")


if __name__ == "__main__":
    main()
