#!/usr/bin/env python3
"""Start and observe the authorized Awaria CLI locale roster."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

PROJECT = Path(__file__).resolve().parents[1]
MASTER = PROJECT.parent / "SiteForMods"
CODEX = Path.home() / ".codex"
MODEL = "gpt-6.2-sol"
EFFORT = "medium"
PROVIDER = "openai"
LOCALES = ("zh","es","es-419","pt-BR","ja","de","ko","fr","tr","zh-TW","it","th","vi","id","uk")
EVIDENCE = MASTER / "outputs/glossary-source-evidence/awaria"

BRIEF = """Produce the Awaria 1.0 native text localization for {language} ({locale}). This is your only locale and assignment.
You are an isolated fresh Codex CLI author with gpt-6.2-sol, medium, openai. No parallel agents, external translation/model services, fallback models, Git edits, website work, installers, runtime, games, engines, screenshots or visual checks. Work text-only. Write files only in this current lane. The parent owns Git and integration. Keep operational notes in English.

Run python3 -B ../inputs/locale_lane.py verify-model first. If model/effort are unknown or differ, pause before reading any localization source. Read the attached full universal instructions ../inputs/game-localization-prompt.md and ../inputs/game-localization-audit-workflow.md. The current owner's scope takes precedence: complete the authorized static native text scope without launching anything. The independent and runtime checks stay not-run. No need to create a project, website card, glossary or new workflow. Read ../inputs/HANDOFF.md for established native mechanism and unverified renderer, ../inputs/source-cases.json and ../inputs/source-manifest.json for the inventory and scope, and glossary.json plus glossary-approval.md for the approved locale. The approved target glossary is bound by lane.json. Don't change it. Translate each phrase yourself from English; other locale wording is out of scope.

The shared original ../inputs/source.json is the complete 16-file English corpus. It maps the exact filenames m.json, ch.json, g.json, 1.json through 13.json to arrays of physical lines. ../inputs/speaker-map.json contains speaker labels, line indexes, and events. Review every source unit. Prepare the special scenes first with actual target wording for their rows. Save an English decision string per case ID in special.json covering the chosen language adaptation, bound to the exact rows in your final target.json. Before the ordinary batches, review the complete special cases and preserve names, roles, referents, figure quantities and humorous register. This is a whole-locale translation of 190 editable rows and 11 exact protected slots. Keep all original indexes, duplicates, trailing spaces, BOM/CRLF (builder handles encoding), numeric tokens, Latin sector and Roman labels, names in the original credits, optional-credit sentinel and source-only comment, bracket shapes, intentional anonymous ??? and silent pause. For speaker labels keep brackets plus original inner boundary spaces. Use the approved glossary Chapter 10 title verbatim. Keep outer dialogue quotation delimiters on g.json lines 15 to 27, using a quotation style appropriate for the target. Avoid added tags or markup. Write your authored complete map as target.json; retain source filenames in original order. Use same-text.json only for exact source-equal visible strings that genuinely remain identical in the locale, with a specific English reason keyed by file:line.

Use python3 -B ../inputs/locale_lane.py check once the draft is complete. Then python3 -B ../inputs/locale_lane.py begin opens the single complete author audit. Work through every bilingual packet from begin, show and save, with the exact source, target and speaker. At each packet give an explicit sequence of [count,"ok"] or [count,"finding"], full findings [{{id,current,proposed,reason}}], and "unresolved":[] through JSON stdin to python3 -B ../inputs/locale_lane.py save. Correct only objective issues and include the displayed packet token. Save returns the next packet and show resumes a packet safely. If a proposed correction affects physical neighboring/context, exact repetitions, concept, voice, layout or trigger references beyond the mandatory regression groups, specify dependencies.json as changed ID to array of all affected row IDs before applying corrections. Use python3 -B ../inputs/locale_lane.py correct once when all packets are saved; it applies the one consolidated correction batch and opens targeted verification. Use python3 -B ../inputs/locale_lane.py verify-show --offset 0 and subsequent offsets until all target rows and mandatory regressions are verified. Save verification.json with "verifiedIds" equal to the exact IDs actually checked, in order, and "unresolved" listing any discovered unresolved findings. Do not start another author read/correction cycle. Run python3 -B ../inputs/locale_lane.py finalize to verify native resource parity and produce this locale's static ZIP and final.json. If paused, leave verified drafts and receipts to continue only the same assignment. Report exact translated/reviewed coverage, artifacts and unresolved checks. A static check is never runtime or independent review evidence.
"""


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, obj):
    temp = path.with_suffix(path.suffix + ".new")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def configure():
    codex = shutil.which("codex")
    if not codex or MODEL != "gpt-6.2-sol" or EFFORT != "medium" or PROVIDER != "openai":
        raise ValueError("No verified approved Codex model configuration.")
    catalog = json.loads(subprocess.check_output(
        [codex, "debug", "models", "-c", 'model_provider="openai"']))
    models = [m for m in catalog["models"] if m.get("slug") == MODEL]
    if len(models) != 1 or EFFORT not in {e["effort"] for e in models[0]["supported_reasoning_levels"]}:
        raise ValueError("Approved model and reasoning level are not in the CLI catalog.")
    return codex


def select_locales(remaining):
    locales_ts = (MASTER / "lib/language-data/site-locales.ts").read_text(encoding="utf-8")
    catalog = re.findall(r'"([a-zA-Z0-9-]+)"', locales_ts.split("] as const;", 1)[0])
    card = load(MASTER / "data/game-drafts/awaria.json")
    eligible = tuple(c for c in catalog if c not in {*card["officialLocales"], "ru"})
    if card["sourceLanguage"] != "en" or eligible[:15] != LOCALES:
        raise ValueError("Roster differs from the canonical locale catalog.")
    if not remaining:
        return LOCALES, locales_ts
    delivered = load(PROJECT / "translations/locales.json")
    receipts = {}
    for file in sorted((PROJECT / "review").glob("cli-*.json")):
        receipts.update(load(file)["results"])
    if not set(delivered).issubset(eligible):
        raise ValueError("Delivered locale catalog contains an ineligible language.")
    for code, config in delivered.items():
        receipt = receipts[code]
        if (receipt["verifiedTranslationUnits"] != 190 or receipt["unresolved"] or
                config["glossarySha256"] != receipt["glossarySha256"] or
                digest(PROJECT / "translations" / (code + ".json")) != receipt["translationSha256"]):
            raise ValueError(f"Cannot establish delivery for {code}.")
    for code in eligible:
        if code not in delivered and (PROJECT / "translations" / (code + ".json")).exists():
            raise ValueError(f"Reconcile the existing source for {code} before creating a new task.")
    pending = tuple(c for c in eligible if c not in delivered)
    if not pending:
        raise ValueError("Every eligible language already has a verified delivery.")
    return pending, locales_ts


def setup(run, remaining=False):
    codex = configure()
    locales, locales_ts = select_locales(remaining)
    display_section = locales_ts.split("export const SITE_LOCALE_NAMES:", 1)[1].split("};", 1)[0]
    names = dict(re.findall(r'^\s*"?([a-zA-Z0-9-]+)"?:\s*"([^"]+)"', display_section, re.M))
    source = MASTER / "data/games/awaria/glossary.json"
    if digest(source) != "36122611f2a702a2dc0c8aa53d1976f4a4736e981e73ba165de4e7f27957de24":
        raise ValueError("Canonical English source changed.")
    manifest = load(PROJECT / "source-manifest.json")
    source_lines = {}
    for name, row in manifest["files"].items():
        p = EVIDENCE / "itch-windows" / name
        if digest(p) != row["sha256"]:
            raise ValueError(f"Original native asset changed: {name}")
        source_lines[name] = p.read_bytes().decode("utf-16").splitlines()
    layers = load(source.with_name("glossary-translations.json"))
    accepted = {}
    for locale in locales:
        layer = layers[locale]
        data = json.dumps(layer, ensure_ascii=False, separators=(",", ":")).encode()
        review = source.parent / f"glossary-review/locales/{locale}.md"
        text = review.read_text(encoding="utf-8")
        digest_ = hashlib.sha256(data).hexdigest()
        if (list(layer) != [e["id"] for e in load(source)] or
                digest_ not in text or "## Layer 1" not in text or "## Layer 2" not in text):
            raise ValueError(f"Approval or glossary version mismatch: {locale}")
        accepted[locale] = (data, digest_, review, layer["awaria-057"]["term"])
    run.mkdir(parents=True)
    shared = run / "inputs"
    shared.mkdir()
    snapshot = [
        PROJECT / "source-manifest.json", PROJECT / "source-cases.json", PROJECT / "HANDOFF.md",
        PROJECT / "tools/localize.py", PROJECT / "tools/locale_lane.py",
        EVIDENCE / "speaker-map.json", CODEX / "instructions/game-localization-prompt.md",
        CODEX / "instructions/game-localization-audit-workflow.md",
        CODEX / "skills/vn-game-localize/scripts/author_budget.py",
        CODEX / "skills/vn-game-localize/references/review_packets.py",
        CODEX / "skills/vn-game-localize/references/localization_context.py",
        CODEX / "skills/vn-game-localize/references/REVIEW-PACKETS.md",
    ]
    for path in snapshot:
        shutil.copyfile(path, shared / path.name)
    write(shared / "source.json", source_lines)
    tasks = []
    for locale in locales:
        language = names[locale]
        lane = run / locale
        lane.mkdir()
        data, pin, review, heading = accepted[locale]
        (lane / "glossary.json").write_bytes(data)
        shutil.copyfile(review, lane / "glossary-approval.md")
        write(lane / "lane.json", dict(locale=locale, language=language, chapter10=heading,
                                      glossarySha256=pin, sourceSha256=digest(shared / "source.json")))
        (lane / "brief.txt").write_text(BRIEF.format(locale=locale, language=language), encoding="utf-8")
        tasks.append(dict(locale=locale, language=language, output=str(lane.relative_to(PROJECT))))
    write(run / "roster.json", dict(model=MODEL, reasoningEffort=EFFORT, modelProvider=PROVIDER,
                                   fallbackAllowed=False, remaining=remaining, tasks=tasks, approvedAt=stamp(), codex=codex,
                                   inputsSha256={str(x.relative_to(run)):digest(x) for x in
                                                 [*shared.iterdir(), *(run / k / x for k in locales for x in
                                                  ["glossary.json","glossary-approval.md","lane.json","brief.txt"])]}))


def start(run):
    roster = load(run / "roster.json")
    locales, _ = select_locales(roster.get("remaining", False))
    exact = (MODEL, EFFORT, PROVIDER, False, locales)
    actual = (roster["model"], roster["reasoningEffort"], roster["modelProvider"], roster["fallbackAllowed"],
              tuple(t["locale"] for t in roster["tasks"]))
    if exact != actual or roster["codex"] != configure():
        raise ValueError("Rejecting an unverified model/provider/effort/roster before requesting text.")
    for path, expected in roster["inputsSha256"].items():
        if digest(run / path) != expected:
            raise ValueError(f"Snapshot changed: {path}")
    lock = run / "launch.lock"
    with lock.open("x") as f:
        f.write(str(os.getpid())+"\n")
    env = dict(os.environ)
    env.pop("CODEX_THREAD_ID", None)
    jobs = {}
    for task in roster["tasks"]:
        locale = task["locale"]
        lane = run / locale
        args = [roster["codex"], "exec", "--ignore-user-config", "--no-read-memories",
                "--no-subagents", "--web-search", "disabled", "--sandbox", "workspace-write",
                "--model", MODEL, "--effort", EFFORT, "-c", 'model_provider="openai"',
                "-c", 'approval_policy="never"', "--json", "--color", "never", "-C", str(lane),
                "-o", str(lane / "last-message.txt"), "-"]
        try:
            with (lane / "brief.txt").open("rb") as inp, (lane / "events.jsonl").open("xb") as out, \
                    (lane / "stderr.log").open("xb") as err:
                proc = subprocess.Popen(args, stdin=inp, stdout=out, stderr=err, env=env, start_new_session=True)
            jobs[locale] = proc
            write(lane / "launch.json", dict(pid=proc.pid, model=MODEL, effort=EFFORT, provider=PROVIDER,
                                            startedAt=stamp(), argumentList=args))
        except OSError as exc:
            write(lane / "terminal.json", dict(state="launch-error", error=str(exc), endedAt=stamp()))
    print(f"Started {len(jobs)}/{len(locales)} dedicated workers.", flush=True)
    while jobs:
        for locale, proc in tuple(jobs.items()):
            code = proc.poll()
            if code is not None:
                write(run / locale / "terminal.json", dict(exitCode=code, endedAt=stamp()))
                del jobs[locale]
        if jobs:
            time.sleep(3)
    print("All launch outcomes reconciled.", flush=True)


def status(run):
    result = []
    for task in load(run / "roster.json")["tasks"]:
        lane = run / task["locale"]
        trail = lane / "events.jsonl"
        thread_id, usage, errors, active_step = None, None, [], None
        if trail.exists():
            for line in trail.open(encoding="utf-8", errors="replace"):
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                kind = event.get("type")
                if kind == "thread.started":
                    thread_id = event.get("thread_id")
                elif kind == "turn.completed":
                    usage = event.get("usage")
                elif kind in ("error", "turn.failed"):
                    msg = event.get("message") or (event.get("error") or {}).get("message")
                    if msg:
                        errors.append(re.sub(r"\s+", " ", msg)[:220])
                elif kind == "item.started":
                    active_step = (event.get("item") or {}).get("type")
        row = dict(locale=task["locale"],threadId=thread_id,activeStep=active_step,usage=usage)
        if (lane / "launch.json").exists():
            row["pid"] = load(lane/"launch.json")["pid"]
        row["state"]="running" if row.get("pid") else "ready"
        row["phase"] = next((label for path,label in [
            ("final.json","static-acceptance"),("verify-plan.json","targeted-verification"),
            ("review-plan.json","complete-author-read"),("target.json","draft-written"),
            ("special.json","special-scenes"),("glossary.json","inputs") ] if (lane/path).is_file()),None)
        row["reviewPackets"] = len(list((lane/"review-plan-receipts").glob("packet-*.json")))
        if (lane/"terminal.json").exists():
            terminal=load(lane/"terminal.json")
            row.update(terminal)
            if (lane/"final.json").exists():
                final=load(lane/"final.json")
                row["state"]="verified" if terminal.get("exitCode")==0 and not final["unresolved"] else "needs-review"
                row.update(coverage=final["verifiedTranslationUnits"], sha256=final["translationSha256"])
            else:
                row["state"]="unresolved" if terminal.get("exitCode")==0 else "failed"
        if errors:
            row["lastError"]=errors[-1]
        result.append(row)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("action",choices=["prepare","start","status"])
    p.add_argument("run",type=Path)
    p.add_argument("--remaining", action="store_true", help="Prepare only languages without a verified local delivery.")
    a=p.parse_args()
    run=a.run.resolve()
    if (PROJECT/"dist").resolve() not in run.parents:
        raise ValueError("Run must be owned by Awaria's dist directory.")
    if a.action=="prepare":
        setup(run, a.remaining)
        print(run)
    elif a.action=="start":
        start(run)
    else:
        print(json.dumps(status(run),ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
