#!/usr/bin/env python3
"""Verify exited CLI lanes and stage their accepted text and receipts."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
native = runpy.run_path(str(ROOT / "tools/localize.py"))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def approved_model(thread):
    log, = Path.home().joinpath(".codex", "sessions").glob(f"????/??/??/*{thread}.jsonl")
    session, context, metered = {}, {}, None
    with log.open(encoding="utf-8") as lines:
        for line in lines:
            if not line.endswith("\n"):
                continue
            row = json.loads(line)
            data = row["payload"]
            if row["type"] == "session_meta":
                session = data
            elif row["type"] == "turn_context":
                context = data
            elif row["type"] == "event_msg" and data.get("type") == "token_count" and data.get("info"):
                metered = data["info"].get("total_token_usage", metered)
    if (context.get("model"), context.get("effort"), session.get("model_provider")) != ("gpt-6.2-sol", "medium", "openai"):
        raise ValueError("Session model/provider/effort mismatch.")
    return metered


def inspect(run, locale, manifest, review_tools, stages):
    lane = run / locale
    config = read(lane / "lane.json")
    final = read(lane / "final.json")
    terminal = read(lane / "terminal.json")
    if terminal.get("exitCode") != 0 or final["unresolved"]:
        raise ValueError("CLI exited unsuccessfully or has unresolved findings.")
    usage = approved_model(final["thread"])
    plan_tool = review_tools["Review"](lane / "review-plan.json")
    full = plan_tool.check()
    expected = [row["id"] for spec in manifest["files"].values() for row in spec["rows"] if "exact" not in row]
    if full["count"] != 190 or plan_tool.plan["required_ids"] != expected:
        raise ValueError("Complete author review lacks inventory coverage.")
    stage_data = [json.loads(line) for line in (lane / "author-stages.jsonl").read_text().splitlines()]
    stage_state = stages["status"](stage_data, locale, final["thread"])
    if stage_state["terminal"] != "author_review_complete" or stage_state["completed"] != ["read","correct","verify"]:
        raise ValueError("Author stage receipts are incomplete.")
    target = lane / "target.json"
    final_digest = sha(target)
    verify = read(lane / "verify-plan.json")
    actual = read(lane / "verification.json")
    changed = {f["id"] for f in full["findings"]}
    original = read(lane / "draft-reviewed.json")
    result = read(target)
    actual_change = {f"{name}:{i}" for name, before in original.items()
                     for i,(a,b) in enumerate(zip(before, result[name]),1) if a!=b}
    if (final["locale"] != locale or final["translationSha256"] != final_digest or
            verify["targetSha256"] != final_digest or changed != actual_change or
            set(verify["changed"]) != changed or
            actual["verifiedIds"] != [r["id"] for r in verify["rows"]] or actual["unresolved"]):
        raise ValueError("Final text differs from the verified correction and dependency receipts.")
    if config["glossarySha256"] != sha(lane / "glossary.json"):
        raise ValueError("Approved glossary version changed.")
    options = native["locale_rules"](locale, config["chapter10"])
    expected_zip = native["validate_target"](manifest, result, **options)
    package_path = lane / f"awaria-1.0-{locale}.zip"
    if package_path.name != final["package"] or sha(package_path) != final["packageSha256"]:
        raise ValueError("The final archive is absent or mismatched.")
    expected_zip["Install.txt"] = native["BATCH_INSTRUCTIONS"]
    with ZipFile(package_path) as package:
        if package.namelist() != list(expected_zip) or package.testzip():
            raise ValueError("Unexpected archive layout.")
        if any(package.read(name) != data for name,data in expected_zip.items()):
            raise ValueError("Packaged locale differs from the validated target.")
    return final, config, full, usage, target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("--stage",action="store_true")
    args=parser.parse_args()
    run=args.run.resolve()
    if ROOT/"dist" not in run.parents:
        parser.error("Expected a task-owned output directory.")
    roster=read(run/"roster.json")
    if (roster["model"],roster["reasoningEffort"],roster["modelProvider"],roster["fallbackAllowed"]) != (
            "gpt-6.2-sol","medium","openai",False):
        raise ValueError("Invalid model roster.")
    for name,pin in roster["inputsSha256"].items():
        if sha(run/name)!=pin:
            raise ValueError(f"Pinned input changed: {name}")
    manifest=read(run/"inputs/source-manifest.json")
    if sha(ROOT/"source-manifest.json")!=sha(run/"inputs/source-manifest.json"):
        raise ValueError("Canonical source inventory changed.")
    tools=runpy.run_path(str(run/"inputs/review_packets.py"))
    stages=runpy.run_path(str(run/"inputs/author_budget.py"))
    rows=[]
    configs={}
    stage=run/"verified"
    if args.stage:
        stage.mkdir(exist_ok=True)
    for task in roster["tasks"]:
        locale=task["locale"]
        lane=run/locale
        if not (lane/"terminal.json").exists() or not (lane/"final.json").exists():
            rows.append(dict(locale=locale,state="pending"))
            continue
        try:
            final,config,full,usage,target=inspect(run,locale,manifest,tools,stages)
        except (ValueError,OSError,KeyError,AssertionError) as exc:
            rows.append(dict(locale=locale,state="needs-review",error=str(exc)))
            continue
        receipts=dict(final,authorReview=full,modelUsage=usage,
                      stageLedgerSha256=sha(lane/"author-stages.jsonl"),
                      glossarySha256=config["glossarySha256"],sourceSha256=config["sourceSha256"])
        rows.append(dict(locale=locale,state="verified",translationSha256=sha(target),
                         packageSha256=final["packageSha256"],coverage=190,usage=usage))
        configs[locale]=dict(chapter10=config["chapter10"], glossarySha256=config["glossarySha256"])
        if args.stage:
            (stage/f"{locale}.json").write_bytes(target.read_bytes())
            write(stage/f"{locale}-receipt.json",receipts)
    if args.stage:
        write(stage/"locales.json",configs)
        write(stage/"batch-status.json",rows)
    print(json.dumps(rows,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
