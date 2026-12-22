#!/usr/bin/env python3
"""Inventory a Git tree without modifying its contents or checking it out."""
import argparse
import json
import subprocess


def inventory(ref):
    commit = subprocess.check_output(["git", "rev-parse", "--verify", ref + "^{commit}"],
                                     text=True).strip()
    raw = subprocess.check_output(["git", "ls-tree", "-r", "-l", "-z", commit])
    entries = []
    for item in raw.split(b"\0"):
        if not item:
            continue
        header, path = item.split(b"\t", 1)
        mode, kind, oid, size = header.decode("ascii").split()
        entries.append({"path": path.decode("utf-8"), "mode": mode, "type": kind,
                        "git_object": oid, "bytes": None if size == "-" else int(size)})
    return {"version": "git-tree-inventory/1", "commit": commit,
            "file_count": len(entries), "entries": entries}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ref")
    parser.add_argument("output")
    args = parser.parse_args()
    result = inventory(args.ref)
    with open(args.output, "x", encoding="utf-8", newline="") as out:
        json.dump(result, out, indent=2)
        out.write("\n")
