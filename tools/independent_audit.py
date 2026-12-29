#!/usr/bin/env python3
"""Prepare and observe independent, revision-bound Awaria CLI review."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import time

PROJECT = Path(__file__).resolve().parents[1]
CODEX = Path.home() / ".codex"
SITE = PROJECT.parent / "SiteForMods"
AUTHOR = runpy.run_path(str(PROJECT / "tools/run_localizations.py"))
VERIFY = runpy.run_path(str(PROJECT / "tools/verify_cli_batch.py"))
NATIVE = runpy.run_path(str(PROJECT / "tools/localize.py"))
MODEL, EFFORT, PROVIDER = "gpt-6.2-sol", "medium", "openai"
BATCHES = ("awaria-15-sol62-medium", "awaria-13-sol62-medium")

BRIEF = """Independently review the assigned Awaria text for {locale}, cycle {cycle}. This is a separately authorized independent editorial role. You are a dedicated CLI reviewer on gpt-6.2-sol, medium, openai. The author thread is separate. Do not create additional agents, use another model or translation service, start any game/engine/installer/runtime/visual job, publish or edit project sources. Only write within this lane. Use English for findings and use the assigned target language for the proposed replacement. Do not load other locales.

Read the immutable ../inputs/game-localization-audit-workflow.md and glossary.json for source meanings, aliases and gender. The original shared English and speaker evidence are ../inputs/source.json, ../inputs/speaker-map.json and ../inputs/source-cases.json. The current target is cycle-{cycle}/target.json. Read necessary extra context if the packet alone is insufficient; do not retranslate or reread unrelated rows. The author already read the complete corpus. This is the independent dependency-aware diff for the selected closure, or the exact delta on a later cycle. The mandatory regression catalogue is bound in cycle-{cycle}/assignment.json. Its unchanged already-reviewed rows retain their receipts; on a delta verify their binding and re-evaluate any catalogue check affected by the changes.

Execute python3 -B ../inputs/independent_lane.py begin {cycle}. It verifies your model, unique reviewer identity, frozen input hashes, authoritative closure and actual row contents. Read every row of every packet explicitly and compare its complete source, target, approved terminology and speaker context. Objective findings only: factual/grammar/idiom error, lost or added meaning, incorrect speaker/referent, register distortion, or inconsistent UI/glossary. Leave equally valid natural variants alone. Keep clipped speech, uncertain identity, game symbols, names, recipe data and conditions in context. A proposed replacement must cover the entire row and preserve unaffected material and protected tokens. Prompt glue is inside review-guide.md in ../inputs.

For each packet, give JSON with the displayed packet token, explicit runs of [count,"ok"] or [count,"finding"], findings of form [{{id,current,proposed,reason}}], and unresolved:[] to python3 -B ../inputs/independent_lane.py save {cycle}. This mechanically checks receipts; you supply the editorial judgments. show {cycle} resumes an unsealed packet. When there are no more packets, run python3 -B ../inputs/independent_lane.py finish {cycle}. If something is genuinely unresolved, leave a clear separate note and do not claim a clean review. Do not apply changes. The coordinator adjudicates each finding, rebuilds the archive and returns only the correction delta to your existing reviewer thread if needed. Report read count and finding count.
"""


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def base_inputs(run):
    return {str(p.resolve()): sha(p) for p in (run / "inputs").iterdir() if p.is_file()}


def make_plan(run, lane, cycle, target, evidence, changed, regression, dependency, previous=None, invalidated=()):
    root = lane / f"cycle-{cycle}"
    root.mkdir()
    target_path = root / "target.json"
    write(target_path, target)
    spec = read(lane / "base.json")
    universe = read(lane / "universe.json")
    source = read(run / "inputs/source.json")
    speakers = read(run / "inputs/speaker-map.json")
    changed, regression, dependency, invalidated = map(set, (changed, regression, dependency, invalidated))
    scope = changed | regression | dependency
    if not scope <= set(universe) or not invalidated <= scope:
        raise ValueError(f"Unknown scope IDs in {lane.name}.")
    ordered = lambda ids: [key for key in universe if key in ids]
    prior_ids = set(previous or [])
    selected = scope if previous is None else changed | (scope - prior_ids) | invalidated
    if not selected:
        raise ValueError("A correction cycle must have a real review delta.")
    about = {}
    for scene, elements in speakers.items():
        for row in elements["rows"]:
            key = f"{scene}.json:{row['dialogueLine']}"
            text = f"{row['speaker']} ({row['event']})"
            about.setdefault(key, [])
            if text not in about[key]:
                about[key].append(text)
    manifest = read(run / "inputs/source-manifest.json")["files"]
    rows = []
    for key in ordered(selected):
        name, slot = key.split(":")
        idx = int(slot) - 1
        metadata = manifest[name]["rows"][idx]
        note = ", ".join(about.get(key, []))
        if not note:
            note = ("Speaker label" if "speakerDelimiters" in metadata else
                    "Yaga's recipe segment" if name == "g.json" and idx >= 14 else
                    "Developer commentary" if name == "g.json" else "Positional native text")
        section = name if name in ("m.json","ch.json","g.json") else "cutscenes"
        rows.append(dict(id=key,source=source[name][idx],target=target[name][idx],
                         section=section,group=f"{name}:{idx//7}" if section!="cutscenes" else name,context=note))
    evidence_path = root / "closure-evidence.json"
    write(evidence_path, evidence)
    inputs = base_inputs(run)
    inputs.update({str(p.resolve()):sha(p) for p in [target_path, evidence_path, lane/"glossary.json",
                                                    lane/"base.json", lane/"universe.json"]})
    anchor = ordered(changed | regression)[0]
    edges = [dict(kind="binding", anchor=anchor, ids=ordered(dependency),
                  evidence=str(evidence_path.resolve()), reason="Bound author or correction dependency closure.")] if dependency else []
    plan = dict(mode="first" if previous is None else "delta", required_ids=ordered(scope), rows=rows,
                changed_ids=ordered(changed), regression_ids=ordered(regression), dependencies=edges,
                byte_limit=9400, inputs=inputs)
    if previous is not None:
        plan.update(previous_ids=ordered(prior_ids), invalidated_ids=ordered(invalidated),
                    delta_ids=ordered(selected), removed_ids=ordered(prior_ids - scope))
    assignment = dict(locale=spec["locale"], author_thread=spec["author_thread"], target_sha256=sha(target_path),plan=plan)
    if previous is not None:
        assignment["reviewer_thread"] = read(lane / f"cycle-{cycle-1}/review-result.json")["reviewer_thread"]
    write(root/"assignment.json",assignment)
    (root/"brief.txt").write_text(BRIEF.format(locale=spec["locale"],cycle=cycle),encoding="utf-8")


def prepare(run):
    codex = AUTHOR["configure"]()
    run.mkdir(parents=True)
    shared = run/"inputs"
    shared.mkdir()
    first = PROJECT/"dist/cli"/BATCHES[0]/"inputs"
    documents = {
        "source.json":first/"source.json",
        "source-manifest.json":PROJECT/"source-manifest.json",
        "source-cases.json":PROJECT/"source-cases.json",
        "speaker-map.json":first/"speaker-map.json",
        "independent_lane.py":PROJECT/"tools/independent_lane.py",
        "review_packets.py":CODEX/"skills/vn-game-localize/references/review_packets.py",
        "review-guide.md":CODEX/"skills/vn-game-localize/references/REVIEW-PACKETS.md",
        "game-localization-audit-workflow.md":CODEX/"instructions/game-localization-audit-workflow.md",
    }
    for name,path in documents.items():
        shutil.copyfile(path,shared/name)
    manifest = read(shared/"source-manifest.json")
    universe = [row["id"] for f in manifest["files"].values() for row in f["rows"] if "exact" not in row]
    fixed = {x for case in read(shared/"source-cases.json")["cases"] for x in case["ids"]}
    fixed |= {f"m.json:{n}" for n in (12,13,15,16,17,18,21,22,38,40,41,43,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64)}
    fixed &= set(universe)
    roster = []
    for batch in BATCHES + ("ru",):
        if batch == "ru":
            origins = [("ru",PROJECT/"dist/audit/ru")]
        else:
            prior = PROJECT/"dist/cli"/batch
            if sha(prior/"inputs/source.json")!=sha(shared/"source.json"):
                raise ValueError("Author source revision differs from the review source.")
            origins = [(t["locale"],prior/t["locale"]) for t in read(prior/"roster.json")["tasks"]]
        for code,old in origins:
            target = PROJECT/"translations"/f"{code}.json"
            target_sha = sha(target)
            if code=="ru":
                cycle = read(PROJECT/"review/ru-cycle-1.json")
                if cycle["fullReviewCount"]!=190 or cycle["correctedTranslationSha256"]!=target_sha:
                    raise ValueError("Russian author coverage changed.")
                glossary = old/"glossary-ru.json"
                scope = cycle["closureIds"]
                changed = cycle["changedIds"]
                snapshot = read(old/"review-plan.json")
                author_thread = snapshot["reviewer_thread"]
                package_sha = sha(PROJECT/"dist/awaria-ru-1.0.zip")
                config = {"chapter10":"Глава 10: ???","glossarySha256":sha(glossary)}
                verify_path=PROJECT/"review/ru-cycle-1.json"
                original_package=PROJECT/"dist/awaria-ru-1.0.zip"
                instructions=(PROJECT/"Установка.txt").read_bytes()
                native_zip = NATIVE["archive_bytes"](NATIVE["validate_target"](manifest, read(target)), instructions)
            else:
                final=read(old/"final.json")
                if final["unresolved"] or final["reviewedUnits"]!=190 or final["translationSha256"]!=target_sha:
                    raise ValueError(f"Author coverage changed for {code}.")
                verify_path=old/"verify-plan.json"
                verification=read(verify_path)
                scope=[r["id"] for r in verification["rows"]]
                changed=verification["changed"]
                if verification["targetSha256"]!=target_sha or read(old/"verification.json")["verifiedIds"]!=scope:
                    raise ValueError(f"Author closure mismatch for {code}.")
                glossary=old/"glossary.json"
                config=read(old/"lane.json")
                if config["glossarySha256"]!=sha(glossary):
                    raise ValueError(f"Approved glossary changed for {code}.")
                author_thread=final["thread"]
                package_sha=final["packageSha256"]
                original_package=old/f"awaria-1.0-{code}.zip"
                options=NATIVE["locale_rules"](code,config["chapter10"])
                native_zip=NATIVE["archive_bytes"](NATIVE["validate_target"](manifest,read(target),**options),
                                                   NATIVE["BATCH_INSTRUCTIONS"],"Install.txt")
            if (sha(original_package)!=package_sha or hashlib.sha256(native_zip).hexdigest()!=package_sha or
                not set(scope)<=set(universe) or not set(changed)<=set(scope)):
                raise ValueError(f"Authored artifact or correction scope mismatch: {code}")
            lane=run/code
            lane.mkdir()
            shutil.copyfile(glossary,lane/"glossary.json")
            write(lane/"universe.json",universe)
            write(lane/"base.json",dict(config,locale=code,author_thread=author_thread,
                                        originalTargetSha256=target_sha,originalPackageSha256=package_sha))
            make_plan(run,lane,1,read(target),
                      dict(authorClosure=scope, authorClosureSha256=sha(verify_path),
                           originalTargetSha256=target_sha,nativeArchiveSha256=package_sha,
                           completeAuthorRows=190),
                      changed,fixed,scope)
            roster.append(code)
    if len(roster)!=29 or len(set(roster))!=29:
        raise ValueError("Review roster does not contain all 29 distinct eligible locales.")
    write(run/"roster.json",dict(locales=roster,codex=codex,model=MODEL,effort=EFFORT,provider=PROVIDER,
                                 playtest="not-run",inputs=base_inputs(run)))


def launch(run, cycle):
    roster=read(run/"roster.json")
    if (roster["model"],roster["effort"],roster["provider"],roster["codex"]) != (MODEL,EFFORT,PROVIDER,AUTHOR["configure"]()):
        raise ValueError("The approved Sol model or launcher is unavailable.")
    for path,pin in roster["inputs"].items():
        if sha(Path(path))!=pin: raise ValueError("Frozen review input changed.")
    write(run/f"launch-{cycle}.json", {"cycle":cycle,"at":AUTHOR["stamp"]()})
    env=dict(os.environ)
    env.pop("CODEX_THREAD_ID",None)
    pending=[run/code for code in roster["locales"] if (run/code/f"cycle-{cycle}/assignment.json").exists()]
    jobs={}
    while jobs or pending:
        while pending and len(jobs)<15:
            lane=pending.pop(0)
            work=lane/f"cycle-{cycle}"
            task=read(work/"assignment.json")
            argv=[roster["codex"],"exec","--ignore-user-config",
                  "--web-search","disabled","--sandbox","workspace-write","--model",MODEL,"--effort",EFFORT,
                  "-c",'model_provider="openai"',"-c",'approval_policy="never"',"--json","--color","never",
                  "-C",str(lane),"-o",str(work/"last-message.txt")]
            if task.get("reviewer_thread"):
                argv += ["resume","--disable","multi_agent_v2","--disable","memories","--model",MODEL,
                         "--effort",EFFORT,task["reviewer_thread"]]
            else:
                argv += ["--no-subagents","--no-read-memories"]
            argv.append("-")
            try:
                with (work/"brief.txt").open("rb") as brief, (work/"events.jsonl").open("xb") as out, \
                        (work/"stderr.log").open("xb") as err:
                    proc=subprocess.Popen(argv,stdin=brief,stdout=out,stderr=err,env=env,start_new_session=True)
            except OSError as e:
                write(work/"terminal.json",dict(launchError=str(e),endedAt=AUTHOR["stamp"]()))
                continue
            jobs[lane.name]=proc
            write(work/"launch.json",dict(pid=proc.pid,startedAt=AUTHOR["stamp"](),argv=argv))
            print(f"{lane.name} started in cycle {cycle}",flush=True)
        for code,proc in list(jobs.items()):
            exitcode=proc.poll()
            if exitcode is not None:
                write(run/code/f"cycle-{cycle}/terminal.json",dict(exitCode=exitcode,endedAt=AUTHOR["stamp"]()))
                print(f"{code} exited ({exitcode})",flush=True)
                del jobs[code]
        if jobs:
            time.sleep(3)


def status(run,cycle):
    rows=[]
    for code in read(run/"roster.json")["locales"]:
        work=run/code/f"cycle-{cycle}"
        if not work.exists():continue
        terminal=read(work/"terminal.json") if (work/"terminal.json").exists() else {}
        result=read(work/"review-result.json") if (work/"review-result.json").exists() else {}
        state=("findings" if result.get("findings") else "clean") if result and terminal.get("exitCode")==0 else (
            "failed" if terminal else "active" if (work/"launch.json").exists() else "queued")
        rows.append(dict(locale=code,state=state,packets=len(list((work/"review-plan-receipts").glob("packet-*.json"))),
                         findings=len(result.get("findings",[])) if result else None,count=result.get("count")))
    return rows


def main():
    arg=argparse.ArgumentParser(description=__doc__)
    arg.add_argument("action",choices=["prepare","start","status"])
    arg.add_argument("run",type=Path)
    arg.add_argument("--cycle",type=int,default=1)
    args=arg.parse_args()
    run=args.run.resolve()
    if PROJECT/"dist" not in run.parents:
        arg.error("Expected a task-owned Awaria dist directory.")
    if args.action=="prepare":
        prepare(run)
    elif args.action=="start":
        launch(run,args.cycle)
    else:
        print(json.dumps(status(run,args.cycle)))


if __name__=="__main__":
    main()
