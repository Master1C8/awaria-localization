#!/usr/bin/env python3
"""Validate independent review receipts and create correction-only delta cycles."""
import argparse
import io
import json
from pathlib import Path
import runpy
from collections import defaultdict
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = runpy.run_path(str(ROOT / "tools/independent_audit.py"))
read, write, sha = (TOOLS[name] for name in ("read","write","sha"))
NATIVE, VERIFY = TOOLS["NATIVE"], TOOLS["VERIFY"]


def verified(lane, cycle):
    work=lane/f"cycle-{cycle}"
    result=read(work/"review-result.json")
    terminal=read(work/"terminal.json")
    assignment=read(work/"assignment.json")
    plan=read(work/"review-plan.json")
    if terminal.get("exitCode")!=0 or result["reviewer_thread"]!=plan["reviewer_thread"]:
        raise ValueError(f"{lane.name}: review did not exit with a matching result.")
    if result["reviewer_thread"]==assignment["author_thread"]:
        raise ValueError(f"{lane.name}: author and independent reviewer match.")
    if assignment.get("reviewer_thread",result["reviewer_thread"])!=result["reviewer_thread"]:
        raise ValueError(f"{lane.name}: delta changed reviewer identity.")
    usage=VERIFY["approved_model"](result["reviewer_thread"])
    version=runpy.run_path(str(lane.parent/"inputs/review_packets.py"))
    actual=version["Review"](work/"review-plan.json").check()
    if any(result.get(k)!=v for k,v in actual.items()):
        raise ValueError(f"{lane.name}: reported results differ from the immutable review receipts.")
    if result["locale"]!=lane.name or result["target_sha256"]!=sha(work/"target.json"):
        raise ValueError(f"{lane.name}: review target mismatch.")
    return result,plan,usage


def candidate_dependencies(run,plan,changed,universe,source):
    """Bound scene neighbors, repeated strings and authored special-case ties."""
    ids=set(universe)
    new=set()
    by_source=defaultdict(set)
    for name,lines in source.items():
        for n,line in enumerate(lines,1):
            if line:
                by_source[line].add(f"{name}:{n}")
    cases=read(run/"inputs/source-cases.json")["cases"]
    previous={r["id"]:r for r in plan["rows"]}
    components={}
    for key in changed:
        name,n=key.split(":")
        n=int(n)
        near={f"{name}:{i}" for i in range(n-1,n+2)}
        if name not in ("m.json","ch.json","g.json"):
            near={f"{name}:{i}" for i in range(1,len(source[name])+1)}
        repeats=by_source[source[name][n-1]]
        linked={rid for case in cases if key in case["ids"] for rid in case["ids"]}
        linked |= {r["id"] for r in plan["rows"]
                   if r["id"]!=key and r["target"]==previous[key]["target"]}
        components[key]=dict(exchange=sorted(near & ids),repetition=sorted(repeats & ids),
                             concept=sorted(linked & ids))
        new |= (near|repeats|linked)&ids
    return components,new


def apply_findings(locale,target,result,adjudication):
    findings={f["id"]:f for f in result["findings"]}
    accepted=set(adjudication["accept"])
    rejected=adjudication["reject"]
    replacements=adjudication.get("replacements",{})
    if accepted & rejected.keys() or (accepted|rejected.keys())!=findings.keys():
        raise ValueError(f"{locale}: incomplete finding disposition.")
    if any(not isinstance(note,str) or not note.strip() for note in rejected.values()):
        raise ValueError(f"{locale}: rejected findings need an objective reason.")
    if not replacements.keys()<=accepted or any(
        not isinstance(edit.get("text"),str) or not edit["text"].strip() or not edit.get("reason")
        for edit in replacements.values()
    ):
        raise ValueError(f"{locale}: adjusted corrections need replacement text and a reason.")
    for key in accepted:
        name,n=key.split(":")
        idx=int(n)-1
        f=findings[key]
        if target[name][idx]!=f["current"]:
            raise ValueError(f"{locale}/{key}: stale finding")
        target[name][idx]=replacements[key]["text"] if key in replacements else f["proposed"]
    return accepted


def prepare_delta(run,lane,cycle):
    result,plan,_=verified(lane,cycle)
    work=lane/f"cycle-{cycle}"
    adjudication=read(work/"adjudication.json")
    target=read(work/"target.json")
    accepted=apply_findings(lane.name,target,result,adjudication)
    if not accepted:
        return
    base=read(lane/"base.json")
    manifest=read(run/"inputs/source-manifest.json")
    rules=NATIVE["locale_rules"](lane.name,base["chapter10"]) if lane.name!="ru" else {}
    NATIVE["validate_target"](manifest,target,**rules)
    u=read(lane/"universe.json")
    source=read(run/"inputs/source.json")
    components,new=candidate_dependencies(run,plan,accepted,u,source)
    extra=set(adjudication.get("additional_dependencies",[]))
    if not extra<=set(u):
        raise ValueError(f"{lane.name}: additional dependency outside the native corpus.")
    new|=extra
    existing=set(plan["required_ids"])
    evidence=dict(previousPlanSha256=result["plan_sha256"], previousTargetSha256=result["target_sha256"],
                  adjudicationSha256=sha(work/"adjudication.json"), components=components,
                  additionalDependencies=sorted(extra), previousScope=plan["required_ids"])
    TOOLS["make_plan"](run,lane,cycle+1,target,evidence,accepted,plan["regression_ids"],existing|new,
                       previous=plan["required_ids"],invalidated=new&existing)


def accepted_target(lane):
    cycles=[]
    before=None
    cycle=1
    while True:
        work=lane/f"cycle-{cycle}"
        result,plan,usage=verified(lane,cycle)
        target_path=work/"target.json"
        target=read(target_path)
        if before is not None and (
            target!=before or set(plan["changed_ids"])!=accepted or
            plan["previous_ids"]!=prior_plan["required_ids"] or
            plan["regression_ids"]!=prior_plan["regression_ids"]
        ):
            raise ValueError(f"{lane.name}: delta does not match the prior reviewed target and corrections.")
        receipt=dict(cycle=cycle, readRows=result["count"], planSha256=result["plan_sha256"],
                     resultSha256=sha(work/"review-result.json"), targetSha256=sha(target_path),
                     requiredRows=len(plan["required_ids"]), mandatoryRows=len(plan["regression_ids"]))
        cycles.append(receipt)
        if not result["findings"]:
            break
        decision_path=work/"adjudication.json"
        decision=read(decision_path)
        before=read(target_path)
        accepted=apply_findings(lane.name,before,result,decision)
        receipt.update(adjudicationSha256=sha(decision_path),accepted=sorted(accepted),
                       rejected=decision["reject"])
        if not accepted:
            break
        prior_plan=plan
        cycle+=1
    if (lane/f"cycle-{cycle+1}").exists():
        raise ValueError(f"{lane.name}: an unaccounted review cycle exists.")
    return target_path, dict(reviewer=result["reviewer_thread"], cycles=cycles, usage=usage)


def deliver(run):
    roster=read(run/"roster.json")
    manifest_path=run/"inputs/source-manifest.json"
    if sha(manifest_path)!=sha(ROOT/"source-manifest.json"):
        raise ValueError("The canonical source manifest changed during review.")
    manifest=read(manifest_path)
    native_archives={}
    languages={}
    for code in roster["locales"]:
        lane=run/code
        base=read(lane/"base.json")
        original_target=lane/"cycle-1/target.json"
        if sha(original_target)!=base["originalTargetSha256"] or sha(lane/"glossary.json")!=base["glossarySha256"]:
            raise ValueError(f"{code}: initial translation or glossary changed during review.")
        path,evidence=accepted_target(lane)
        canonical_sha=sha(ROOT/"translations"/f"{code}.json")
        if canonical_sha not in (base["originalTargetSha256"],sha(path)):
            raise ValueError(f"{code}: canonical translation changed outside independent review.")
        russian=code=="ru"
        rules={} if russian else NATIVE["locale_rules"](code,base["chapter10"])
        files=NATIVE["validate_target"](manifest,read(path),**rules)
        instructions=(ROOT/"Установка.txt").read_bytes() if russian else NATIVE["BATCH_INSTRUCTIONS"]
        instructions_name="Установка.txt" if russian else "Install.txt"
        package_name=f"awaria-1.0-{code}.zip"
        package=NATIVE["archive_bytes"](files,instructions,instructions_name)
        with ZipFile(io.BytesIO(package)) as archive:
            expected={**files,instructions_name:instructions}
            if archive.testzip() or archive.namelist()!=list(expected) or any(
                archive.read(name)!=data for name,data in expected.items()
            ):
                raise ValueError(f"{code}: native archive cannot restore the validated target.")
        native_archives[package_name]=package
        original=read(original_target)
        target=read(path)
        changes=[f"{name}:{i}" for name in original for i,(a,b) in
                 enumerate(zip(original[name],target[name]),1) if a!=b]
        languages[code]=dict(evidence,author=base["author_thread"],originalTranslationSha256=base["originalTargetSha256"],
                             glossarySha256=base["glossarySha256"],translationSha256=sha(path),
                             package=package_name, packageSha256=NATIVE["sha256"](package),changedRows=changes)
    if len({row["reviewer"] for row in languages.values()})!=len(languages):
        raise ValueError("Independent reviewers must have distinct threads.")
    group_name="awaria-1.0-29-reviewed.zip"
    group_readme=b"Awaria 1.0 native text patches\n\nUse one language archive and follow the instructions it contains.\n"
    group=NATIVE["archive_bytes"](native_archives,group_readme,"README.txt")
    with ZipFile(io.BytesIO(group)) as archive:
        if archive.testzip() or archive.namelist()!=[*native_archives,"README.txt"] or any(
            archive.read(name)!=contents for name,contents in native_archives.items()
        ):
            raise ValueError("The grouped ZIP does not contain the exact reviewed language ZIPs.")
    stage=run/"delivery"
    stage.mkdir()
    texts=stage/"translations"
    texts.mkdir()
    archives=stage/"archives"
    archives.mkdir()
    for code,row in languages.items():
        cycle=row["cycles"][-1]["cycle"]
        (texts/f"{code}.json").write_bytes((run/code/f"cycle-{cycle}/target.json").read_bytes())
        (archives/row["package"]).write_bytes(native_archives[row["package"]])
    (stage/group_name).write_bytes(group)
    write(stage/"independent.json",dict(model=roster["model"],reasoningEffort=roster["effort"],
          modelProvider=roster["provider"],sourceManifestSha256=sha(manifest_path),
          groupArchive=group_name,groupArchiveSha256=NATIVE["sha256"](group),runtime="not-run",
          visualReview="not-run",locales=languages))
    print(f"{stage}: {len(languages)} independently reviewed language ZIPs.")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["collect","delta","deliver"])
    p.add_argument("run",type=Path)
    p.add_argument("--cycle",type=int,default=1)
    p.add_argument("--locale",action="append")
    args=p.parse_args()
    run=args.run.resolve()
    if ROOT/"dist" not in run.parents:
        p.error("Expected a task-owned output directory.")
    if args.action=="deliver":
        deliver(run)
        return
    rows=[]
    for code in read(run/"roster.json")["locales"]:
        if args.locale and code not in args.locale:
            continue
        lane=run/code
        work=lane/f"cycle-{args.cycle}"
        if not work.exists():
            continue
        if not (work/"terminal.json").exists() or not (work/"review-result.json").exists():
            rows.append(dict(locale=code,state="pending"))
            continue
        try:
            review,plan,usage=verified(lane,args.cycle)
            if args.action=="delta" and review["findings"]:
                prepare_delta(run,lane,args.cycle)
            rows.append(dict(locale=code, state="findings" if review["findings"] else "clean",
                             count=review["count"],findings=review["findings"],usage=usage,
                             targetSha256=review["target_sha256"],reviewer=review["reviewer_thread"]))
        except (OSError,KeyError,ValueError,AssertionError) as error:
            rows.append(dict(locale=code,state="invalid",error=str(error)))
    print(json.dumps(rows,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
