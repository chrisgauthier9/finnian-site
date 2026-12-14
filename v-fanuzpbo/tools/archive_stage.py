#!/usr/bin/env python3
"""Mark a hub stage as published and keep its history. The ONE place a stage becomes "done".
  python3 v-fanuzpbo/tools/archive_stage.py --stage dec18 --live HEAD
Run automatically by scripts/publish_due_stages.py right after it merges a stage; run by hand only for a stage you shipped by hand.
It (1) sets the stage "done": true and "liveCommit": <full sha of the commit on main where it went live>,
(2) drops the stage from every page's `changes`/`compare` (a page that exists on main gets "now" first; `thumb` goes back to "now"),
(3) rebuilds previews and past.json (make_previews.py), which saves the version it replaced as a Past version.
The editor and hub then show only Now plus unpublished stages, with published ones in the Past dropdown. Idempotent."""
import argparse, json, os, subprocess, sys
V = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); REPO = os.path.dirname(V)
ap = argparse.ArgumentParser(); ap.add_argument("--stage", required=True); ap.add_argument("--live", required=True, help="commit on main where the stage went live (e.g. HEAD)")
ap.add_argument("--no-previews", action="store_true"); a = ap.parse_args()
def git(*x):
    r = subprocess.run(["git", *x], cwd=REPO, capture_output=True, text=True); return r.stdout.strip() if r.returncode == 0 else None
sha = git("rev-parse", "--verify", a.live + "^{commit}")
if not sha: sys.exit(f"archive_stage: commit {a.live} not found")
if git("rev-parse", "--verify", sha + "^1") is None: sys.exit("archive_stage: live commit has no parent, so no outgoing version to keep")
path = V + "/pages.json"; cfg = json.load(open(path))
st = cfg["stages"].get(a.stage)
if not st or a.stage == "now": sys.exit(f"archive_stage: unknown stage {a.stage}")
st["done"] = True; st["liveCommit"] = sha
for p in cfg["pages"]:
    had = a.stage in p.get("changes", []) or a.stage in p.get("compare", [])
    p["changes"] = [s for s in p.get("changes", []) if s != a.stage]
    p["compare"] = [s for s in p.get("compare", []) if s != a.stage]
    if had and "now" not in p["compare"] and not p.get("nowRedirect") and git("cat-file", "-e", f"{sha}:{p['file']}") is not None:
        p["compare"].insert(0, "now")   # a page that was new in this stage is now simply a page on main
    if p.get("thumb") == a.stage or cfg["stages"].get(p.get("thumb"), {}).get("done"): p["thumb"] = "now"
open(path, "w").write(json.dumps(cfg, indent=1) + "\n")
print(f"archive_stage: {a.stage} marked done, liveCommit {sha[:7]}")
if not a.no_previews:
    sys.exit(subprocess.run([sys.executable, V + "/tools/make_previews.py"], cwd=REPO).returncode)
