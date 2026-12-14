#!/usr/bin/env python3
"""Check that the version hub (v-fanuzpbo/pages.json) matches the real release branches.
Run from anywhere: python3 scripts/check_hub.py   (exit 1 when something is off)
- every release/* and release-* branch must be a stage ref, or be listed under "retired" in pages.json
- every html page whose file differs between main and the stage branch tip (2-dot diff, not the merge base: publishing replaces the whole tree, and the same fix made on both branches is no change) must be a page whose `changes` and `compare` include that stage
- every page's `changes` stage must really have that file on the stage's branch
- every page `file` must exist on main, or have a stage
- pages not on main, or download pages with a pending stage, must carry "release": "YYYY-MM-DD"
- warns when a stage branch is far behind main (merging it could undo live edits)
Every stage needs "at" (ISO datetime with offset): .github/workflows/publish-due-stages.yml merges its branch into main then.
Release pages (type "release") must follow the button standard: Spotify, Apple Music, SoundCloud, Download, Beatport, Deezer, Amazon Music, Tidal, in order, plain "btn" (see check_buttons).
A stage may carry "ignore": [files] for known-stale leftovers.
Published stages (2026-12-13): a stage is "done" with "liveCommit" (set by v-fanuzpbo/tools/archive_stage.py, run by the publish job). The check fails when
- a stage whose branch is already on main is not marked done (the archive step did not run), or a done stage has no liveCommit / its liveCommit is not on main
- a done stage is still listed in a page's changes/compare/thumb (the editor and hub would still show it as a date button)
- v-fanuzpbo/past.json or previews/past/ do not match the published stages (every version's snapshot commit exists and every listed page preview is there)."""
import os, json, re, subprocess, sys
V = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "v-fanuzpbo")
REPO = os.path.dirname(V)
cfg = json.load(open(V + "/pages.json"))
def git(*a):
    r = subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=True); return r.stdout.strip() if r.returncode == 0 else None
def ref(b):
    for c in (b, "origin/" + b):
        if git("rev-parse", "--verify", "-q", c): return c
subprocess.run(["git", "fetch", "-q", "origin"], cwd=REPO, capture_output=True)
problems, notes = [], []
all_stages = {k: v for k, v in cfg["stages"].items() if k != "now"}
stages = {k: v for k, v in all_stages.items() if not v.get("done")}   # pending: not yet published
branches = set()
for line in (git("branch", "-a", "--format=%(refname:short)") or "").splitlines():
    b = line.replace("origin/", "", 1)
    if b.startswith(("release/", "release-")) and b != "release-day": branches.add(b)
refs = {s["ref"] for s in all_stages.values()}
retired = set(cfg.get("retired", []))
for b in sorted(branches - refs - retired):
    problems.append(f"branch {b} is not a hub stage and not in 'retired': add it as a stage or retire it")
byfile = {p["file"]: p for p in cfg["pages"]}
for sid, st in stages.items():
    r = ref(st["ref"])
    if not r: problems.append(f"stage {sid}: ref {st['ref']} does not exist"); continue
    changed = [f for f in (git("diff", "--name-only", "main", r) or "").splitlines()
               if f.endswith(".html") and not f.startswith("v-fanuzpbo/") and f not in st.get("ignore", [])]
    for f in changed:
        p = byfile.get(f)
        if not p: problems.append(f"stage {sid} ({st['ref']}) changes {f}: not in pages.json")
        elif sid not in p["changes"] or sid not in p["compare"]: problems.append(f"stage {sid} changes {f}: page '{p['id']}' lacks '{sid}' in changes/compare")
    behind = int(git("rev-list", "--count", f"{r}..main") or 0)
    if behind > 20: notes.append(f"stage {sid} ({st['ref']}) is {behind} commits behind main: rebase before its day or it may undo live edits")
for p in cfg["pages"]:
    for sid in p["changes"]:
        st = cfg["stages"].get(sid)
        r = ref(st["ref"]) if st else None
        if not r: problems.append(f"page {p['id']}: stage {sid} unknown"); continue
        if git("rev-parse", "-q", "--verify", f"{r}:{p['file']}") is None: problems.append(f"page {p['id']}: {p['file']} missing on {st['ref']}")
        elif sid not in p["compare"]: problems.append(f"page {p['id']}: '{sid}' in changes but not compare")
    if git("rev-parse", "-q", "--verify", f"main:{p['file']}") is None and not p["changes"]:
        problems.append(f"page {p['id']}: {p['file']} is not on main and has no stage")
import datetime
def on_main(c): return subprocess.run(["git", "merge-base", "--is-ancestor", c, "main"], cwd=REPO, capture_output=True).returncode == 0
for sid, st in all_stages.items():
    r = ref(st["ref"])
    if not st.get("done"):
        if r and on_main(r): problems.append(f"stage {sid}: branch {st['ref']} is already on main but the stage is not done: run python3 v-fanuzpbo/tools/archive_stage.py --stage {sid} --live <the commit it went live in>")
        continue
    lc = st.get("liveCommit")
    if not lc or not git("rev-parse", "-q", "--verify", lc + "^{commit}"): problems.append(f"stage {sid}: done but liveCommit missing or not in git (run archive_stage.py)")
    elif not on_main(lc): problems.append(f"stage {sid}: liveCommit {lc[:7]} is not on main")
for p in cfg["pages"]:
    for sid in p["changes"] + p["compare"] + [p.get("thumb", "now")]:
        if all_stages.get(sid, {}).get("done"): problems.append(f"page {p['id']}: still lists published stage '{sid}' (changes/compare/thumb): run archive_stage.py")
past = json.load(open(V + "/past.json")) if os.path.exists(V + "/past.json") else None
done_n = sum(1 for st in all_stages.values() if st.get("done"))
if done_n and past is None: problems.append("v-fanuzpbo/past.json is missing: run tools/make_previews.py")
for v in (past or {}).get("versions", []):
    if not git("rev-parse", "-q", "--verify", v["snapshot"] + "^{commit}"): problems.append(f"past version {v['id']}: snapshot commit {v['snapshot']} not in git")
    for pid in v["pages"]:
        if not os.path.exists(f"{V}/previews/past/{v['id']}/{pid}.html"): problems.append(f"past version {v['id']}: preview for page {pid} is missing: run tools/make_previews.py")
for p in cfg["pages"]:
    not_on_main = git("rev-parse", "-q", "--verify", f"main:{p['file']}") is None
    if not p.get("release") and (not_on_main or (p.get("type") == "download" and p["changes"])):
        problems.append(f"page {p['id']}: unreleased track page (not on main, or download with a pending stage) lacks \"release\": \"YYYY-MM-DD\" in pages.json")
    if p.get("release"):
        try: datetime.date.fromisoformat(p["release"])
        except ValueError: problems.append(f"page {p['id']}: bad release date {p['release']}")
for sid, st in stages.items():
    try:
        if datetime.datetime.fromisoformat(st["at"]).tzinfo is None: raise ValueError("no UTC offset")
    except (KeyError, ValueError) as e:
        problems.append(f"stage {sid}: needs \"at\": \"YYYY-MM-DDTHH:MM:SS-05:00\" (ISO with offset, Toronto); the publish workflow merges the branch at that time ({e})")
# editor Worker rewrite (gate/src/admin.js /admin/api/render): on an unpublished stage, every /assets/x the page references that GitHub compare
# (merge base) lists as "added" is rewritten to /v-fanuzpbo/previews/assets/x; that file must exist or the editor shows a broken image
import re
for sid, st in stages.items():
    r = ref(st["ref"])
    if not r: continue
    added = {f[len("assets/"):] for f in (git("diff", "--name-only", "--diff-filter=A", f"main...{r}", "--", "assets") or "").splitlines()}
    for p in cfg["pages"]:
        h = git("show", f"{r}:{p['file']}")
        if h is None: continue
        for n in sorted(set(re.findall(r'["\'(]/assets/([A-Za-z0-9_.\-]+)', h)) & added):
            if not os.path.exists(f"{V}/previews/assets/{n}"):
                problems.append(f"stage {sid}, page {p['id']}: the editor will rewrite /assets/{n} to previews/assets/{n} but that file is missing: run tools/make_previews.py")
# Release page button standard (2026-12-13, Chris): every release page's `<div class="stack">` holds only these buttons, in this order, all plain
# class="btn" (none highlighted): Spotify, Apple Music, SoundCloud, Download (to /<song>/download/), Beatport, Deezer, Amazon Music, Tidal.
# A store appears only when its real link exists (so a page may skip any), never Bandcamp. Checked on main's file and on every pending stage's
# copy (the whole tree is replaced when a stage publishes). A version that only forwards to Hypeddit before release (location.replace) is skipped.
BUTTONS = ["Spotify", "Apple Music", "SoundCloud", "Download", "Beatport", "Deezer", "Amazon Music", "Tidal"]
def check_buttons(label, page, html):
    if "location.replace(" in html: return
    d = os.path.dirname(page["file"])
    for st in re.findall(r'<div class="stack"[^>]*>(.*?)</div>', html, re.S):
        st = re.sub(r"<!--.*?-->", "", st, flags=re.S)
        last = -1
        for m in re.finditer(r"<a\b([^>]*)>(.*?)</a>", st, re.S):
            attrs, text = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            cls = (re.search(r'class="([^"]*)"', attrs) or [None, ""])[1]
            href = (re.search(r'href="([^"]*)"', attrs) or [None, ""])[1]
            if text not in BUTTONS: problems.append(f"{page['id']} ({label}): button '{text}' is not in the standard list {BUTTONS}"); continue
            i = BUTTONS.index(text)
            if i <= last: problems.append(f"{page['id']} ({label}): button '{text}' is out of order or repeated (standard: {', '.join(BUTTONS)})")
            last = max(last, i)
            if cls.split() != ["btn"]: problems.append(f"{page['id']} ({label}): button '{text}' has class \"{cls}\", must be plain \"btn\" (none highlighted)")
            if text == "Download" and href != f"/{d}/download/": problems.append(f"{page['id']} ({label}): Download must link to /{d}/download/, not {href}")
for p in cfg["pages"]:
    if p.get("type") != "release": continue
    h = git("show", f"main:{p['file']}")
    if h: check_buttons("main", p, h)
    for sid, st in stages.items():
        r = ref(st["ref"]); h = git("show", f"{r}:{p['file']}") if r else None
        if h: check_buttons(sid, p, h)
for n in notes: print("NOTE", n)
for x in problems: print("MISMATCH", x)
print("hub matches branches" if not problems else f"{len(problems)} mismatch(es): fix v-fanuzpbo/pages.json, run tools/make_previews.py")
sys.exit(1 if problems else 0)
