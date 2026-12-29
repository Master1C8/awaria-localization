#!/usr/bin/env python3
"""Bind an independent reviewer and verify their immutable packet receipts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

HERE = Path.cwd().resolve()
PINNED = HERE.parent / "inputs"
packets = runpy.run_path(str(PINNED / "review_packets.py"))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model():
    thread = os.environ.get("CODEX_THREAD_ID")
    journal, = (Path.home() / ".codex/sessions").glob(f"????/??/??/*{thread}.jsonl")
    ctx, meta = {}, {}
    for line in journal.open(encoding="utf-8"):
        if not line.endswith("\n") or not ('"turn_context"' in line or '"session_meta"' in line):
            continue
        row = json.loads(line)
        if row["type"] == "turn_context":
            ctx = row["payload"]
        elif row["type"] == "session_meta":
            meta = row["payload"]
    selected = ctx.get("model"), ctx.get("effort"), meta.get("model_provider")
    if not thread or selected != ("gpt-6.2-sol", "medium", "openai"):
        raise ValueError("Unverified independent review model selection.")
    return thread


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["begin","show","save","finish"])
    p.add_argument("cycle", type=int)
    args = p.parse_args()
    if args.cycle < 1:
        p.error("A positive cycle is required.")
    root = HERE / f"cycle-{args.cycle}"
    plan_file = root / "review-plan.json"
    spec = read(root / "assignment.json")
    thread = model()
    if thread == spec["author_thread"] or (spec.get("reviewer_thread") and thread != spec["reviewer_thread"]):
        raise ValueError("Review must use the separate assigned reviewer thread.")
    if args.action == "begin":
        if plan_file.exists():
            raise ValueError("This assignment is already bound. Use show to continue.")
        plan = dict(spec["plan"], reviewer_thread=thread)
        plan["inputs"][str(root / "assignment.json")] = digest(root / "assignment.json")
        with plan_file.open("x", encoding="utf-8") as out:
            json.dump(plan, out, ensure_ascii=False)
            out.write("\n")
    review = packets["Review"](plan_file)
    if review.reviewer != thread:
        raise ValueError("Review plan belongs to another CLI thread.")
    review.check_inputs()
    if args.action in ("begin","show"):
        result = review.show(review.position())
    elif args.action == "save":
        result = review.save(json.load(sys.stdin))
    else:
        result = review.check()
        result.update(reviewer_thread=thread, model="gpt-6.2-sol", effort="medium",
                      locale=spec["locale"], cycle=args.cycle, target_sha256=spec["target_sha256"])
        with (root / "review-result.json").open("x", encoding="utf-8") as out:
            json.dump(result, out, ensure_ascii=False, indent=2)
            out.write("\n")
        result = {"status":"findings" if result["findings"] else "clean",
                  "reviewed":result["count"], "findings":len(result["findings"])}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
