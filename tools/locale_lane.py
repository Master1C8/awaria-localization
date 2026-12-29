#!/usr/bin/env python3
"""Evidence, author-stage gates and native packaging for one CLI lane."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import runpy
from zipfile import ZipFile
from io import BytesIO

HERE = Path.cwd().resolve()
SHARED = HERE.parent / "inputs"
native = runpy.run_path(str(SHARED / "localize.py"))
budget = runpy.run_path(str(SHARED / "author_budget.py"))
packets = runpy.run_path(str(SHARED / "review_packets.py"))
sha = native["sha256"]
MODEL = "gpt-6.2-sol"
EFFORT = "medium"
PLAN = HERE / "review-plan.json"
LEDGER = HERE / "author-stages.jsonl"
DRAFT = HERE / "target.json"
SNAPSHOT = HERE / "draft-reviewed.json"
CLOSURE = HERE / "verify-plan.json"
CONFIG = json.loads((HERE / "lane.json").read_text(encoding="utf-8"))
LOCALE = CONFIG["locale"]
FILE_ORDER = native["NAMES"]


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def thread():
    current = os.environ.get("CODEX_THREAD_ID")
    if not current:
        raise ValueError("This action requires its dedicated CLI thread.")
    return current


def verify_model():
    journal, = (Path.home() / ".codex/sessions").glob(f"????/??/??/*{thread()}.jsonl")
    context = {}
    for line in journal.open(encoding="utf-8"):
        if '"turn_context"' in line:
            entry = json.loads(line)
            if entry.get("type") == "turn_context":
                context = entry["payload"]
    if (context.get("model"), context.get("effort")) != (MODEL, EFFORT):
        raise ValueError("The active turn is not pinned to the approved model and effort.")
    return dict(thread=thread(), model=MODEL, effort=EFFORT)


def record(event, **values):
    row = dict(event=event, locale=LOCALE, thread=thread(), **values)
    with LEDGER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row) + "\n")


def gate(action, stage, pin):
    verify_model()
    rows = [json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines()]
    budget["check"](rows, LOCALE, thread(), action, stage, pin)


def digest(path):
    return sha(path.read_bytes())


def review_snapshot(path):
    snapshot = path.with_name(path.stem + "-reviewed" + path.suffix)
    data = path.read_bytes()
    if snapshot.exists():
        if snapshot.read_bytes() != data:
            raise ValueError(f"Conflicting author review snapshot: {snapshot.name}")
    else:
        with snapshot.open("xb") as out:
            out.write(data)
    return snapshot


def inputs():
    local = HERE / "glossary.json"
    if digest(local) != CONFIG["glossarySha256"] or digest(SHARED / "source.json") != CONFIG["sourceSha256"]:
        raise ValueError("Pinned linguistic input changed.")
    manifest = load(SHARED / "source-manifest.json")
    return manifest, load(SHARED / "source.json")


def validate(target):
    manifest, original = inputs()
    params = native["locale_rules"](LOCALE, CONFIG["chapter10"])
    payload = native["validate_target"](manifest, target, **params)
    for name, file in manifest["files"].items():
        for i, row in enumerate(file["rows"]):
            if "exact" not in row and target[name][i] == original[name][i]:
                allowed = load(HERE / "same-text.json") if (HERE / "same-text.json").exists() else {}
                if not allowed.get(row["id"], "").strip():
                    raise ValueError(f"{row['id']}: identical wording needs a locale-specific reason.")
    return payload


def units(manifest, original, target):
    scenes = load(SHARED / "speaker-map.json")
    for name, file in manifest["files"].items():
        context = defaultdict(list)
        for row in scenes.get(name[:-5], {}).get("rows", []):
            context[row["dialogueLine"] - 1].append(f"{row['speaker']} ({row['event']})")
        for i, item in enumerate(file["rows"]):
            if "exact" in item:
                continue
            surface = name if name in ("m.json", "ch.json", "g.json") else "cutscenes"
            group = f"{name}:{i//7}" if surface != "cutscenes" else name
            note = ", ".join(context[i])
            if not note:
                note = ("Speaker label" if "speakerDelimiters" in item else
                        "Yaga's recipe segment" if name == "g.json" and i >= 14 else
                        "Developer commentary" if name == "g.json" else "Positional native text")
            yield dict(id=item["id"], source=original[name][i], target=target[name][i],
                       section=surface, group=group, context=note)


def start_review():
    verify_model()
    if LEDGER.exists() or PLAN.exists():
        raise ValueError("Author read is already bound. Continue using show.")
    manifest, original = inputs()
    target = load(DRAFT)
    validate(target)
    special_path = HERE / "special.json"
    special = load(special_path)
    groups = load(SHARED / "source-cases.json")["cases"]
    if set(special) != {case["id"] for case in groups}:
        raise ValueError("Special scenes need explicit reviewed decisions.")
    for case in groups:
        if not isinstance(special[case["id"]], str) or not special[case["id"]].strip():
            raise ValueError(f"Missing decision for {case['id']}")
    rows = list(units(manifest, original, target))
    SNAPSHOT.write_bytes(DRAFT.read_bytes())
    required_inputs = [SNAPSHOT, HERE / "glossary.json", review_snapshot(special_path),
                       SHARED / "source.json", SHARED / "source-manifest.json", SHARED / "source-cases.json",
                       SHARED / "speaker-map.json", SHARED / "localize.py", SHARED / "locale_lane.py",
                       SHARED / "author_budget.py", SHARED / "review_packets.py"]
    same_text = HERE / "same-text.json"
    if same_text.exists():
        required_inputs.append(review_snapshot(same_text))
    write(PLAN, dict(reviewer_thread=thread(), mode="full", rows=rows,
                     required_ids=[r["id"] for r in rows], byte_limit=10000,
                     inputs={str(p): digest(p) for p in required_inputs}))
    record("controller_started", phase="translation")
    gate("start", "read", digest(PLAN))
    record("author_stage_started", stage="read", plan_sha256=digest(PLAN))
    return packets["Review"](PLAN).show(0)


def apply_review():
    gate("resume", "read", digest(PLAN))
    summary = packets["Review"](PLAN).check()
    if digest(DRAFT) != digest(SNAPSHOT):
        raise ValueError("Draft changed during the complete read.")
    target = load(SNAPSHOT)
    changed = set()
    for f in summary["findings"]:
        name, i = f["id"].split(":")
        i = int(i)-1
        if target[name][i] != f["current"]:
            raise ValueError(f"Stale finding for {f['id']}")
        target[name][i] = f["proposed"]
        changed.add(f["id"])
    validate(target)
    write(HERE / "review-summary.json", summary)
    record("author_stage_finished", stage="read", plan_sha256=digest(PLAN))
    pin = digest(HERE / "review-summary.json")
    gate("start", "correct", pin)
    record("author_stage_started", stage="correct", plan_sha256=pin)
    write(DRAFT, target)
    record("author_stage_finished", stage="correct", plan_sha256=pin)

    extra = load(HERE / "dependencies.json") if (HERE / "dependencies.json").exists() else {}
    universe = load(PLAN)["required_ids"]
    if any(k not in changed or not isinstance(v, list) or any(x not in universe for x in v)
           for k,v in extra.items()):
        raise ValueError("Dependency references must be in the pinned inventory and anchored to changes.")
    cases = load(SHARED / "source-cases.json")["cases"]
    scope = changed | {x for values in extra.values() for x in values}
    scope |= {x for case in cases for x in case["ids"]}
    scope |= {f"m.json:{i}" for i in (12,13,15,16,17,18,21,22,38,40,41,43,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64)}
    flags = scope & set(universe)
    manifest, original = inputs()
    rows = [r for r in units(manifest, original, target) if r["id"] in flags]
    write(CLOSURE, dict(changed=[x for x in universe if x in changed],
                        extraDependencies=extra, rows=rows, targetSha256=digest(DRAFT)))
    gate("start", "verify", digest(CLOSURE))
    record("author_stage_started", stage="verify", plan_sha256=digest(CLOSURE))
    return {"changed": len(changed), "verifyRows": len(rows)}


def finalize():
    gate("resume", "verify", digest(CLOSURE))
    plan = load(CLOSURE)
    author = load(HERE / "verification.json")
    if digest(DRAFT) != plan["targetSha256"] or author.get("verifiedIds") != [r["id"] for r in plan["rows"]]:
        raise ValueError("Targeted read coverage or target hash changed.")
    if not isinstance(author.get("unresolved"), list):
        raise ValueError("Explicit unresolved findings are required.")
    target = load(DRAFT)
    payload = validate(target)
    package = HERE / f"awaria-1.0-{LOCALE}.zip"
    data = native["archive_bytes"](payload, native["BATCH_INSTRUCTIONS"], "Install.txt")
    with ZipFile(BytesIO(data)) as zf:
        if zf.testzip() or any(zf.read(path) != raw for path,raw in payload.items()):
            raise ValueError("Packaged locale does not match validated payload.")
    if not author["unresolved"]:
        package.write_bytes(data)
    record("author_stage_finished", stage="verify", plan_sha256=digest(CLOSURE))
    record("text_finalized" if author["unresolved"] else "author_review_complete")
    result = dict(locale=LOCALE, model=MODEL, effort=EFFORT, thread=thread(),
                  translationSha256=digest(DRAFT), verifiedTranslationUnits=190,
                  reviewedUnits=load(HERE/"review-summary.json")["count"],
                  targetedUnits=len(plan["rows"]), correctedUnits=len(plan["changed"]),
                  independentReview="not-run", runtime="not-run", visual="not-run",
                  package=package.name if not author["unresolved"] else None,
                  packageSha256=sha(data) if not author["unresolved"] else None,
                  unresolved=author["unresolved"])
    write(HERE / "final.json", result)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["verify-model","check","begin","show","save","correct","verify-show","finalize"])
    p.add_argument("--offset", type=int, default=0)
    args = p.parse_args()
    import sys
    if args.command == "verify-model":
        result = verify_model()
    elif args.command == "check":
        verify_model()
        payload = validate(load(DRAFT))
        result = {"files":len(payload),"editedSlots":190}
    elif args.command == "begin":
        result = start_review()
    elif args.command in ("show","save"):
        gate("resume","read",digest(PLAN))
        review = packets["Review"](PLAN)
        review.check_inputs()
        result = review.show(review.position()) if args.command == "show" else review.save(json.load(sys.stdin))
    elif args.command == "correct":
        result = apply_review()
    elif args.command == "verify-show":
        gate("resume","verify",digest(CLOSURE))
        plan = load(CLOSURE)
        if digest(DRAFT)!=plan["targetSha256"]:
            raise ValueError("Candidate changed during targeted review.")
        rows = plan["rows"][args.offset:args.offset+16]
        result = dict(rows=rows,nextOffset=args.offset+len(rows),total=len(plan["rows"]))
    else:
        result = finalize()
    print(json.dumps(result,ensure_ascii=False))


if __name__ == "__main__":
    main()
