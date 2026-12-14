#!/usr/bin/env python3
"""Rebuild v-fanuzpbo/previews/ from pages.json. Run from anywhere: python3 v-fanuzpbo/tools/make_previews.py
Copies each page as it exists on a stage's git ref (see "stages" in pages.json), marks it as a preview,
strips tracking and redirect scripts, neuters links. Re-run after a release branch changes.
Stages marked "done" (published) get no stage previews. Their history is rebuilt from git into previews/past/<id>/ and past.json:
see "Past versions" at the bottom (taken from each published stage's "liveCommit", never reconstructed)."""
import os, re, json, shutil, subprocess, html, datetime
from zoneinfo import ZoneInfo
V = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); REPO = os.path.dirname(V)
P = V + "/previews"
cfg = json.load(open(V + "/pages.json"))
def _resolve(ref):  # fresh clones only have origin/<branch>; use it when no local branch exists
    if subprocess.run(["git", "rev-parse", "--verify", "-q", ref], cwd=REPO, capture_output=True).returncode == 0: return ref
    return "origin/" + ref
for _st in cfg["stages"].values(): _st["ref"] = _resolve(_st["ref"])
def git(*a, raw=False):
    r = subprocess.run(["git", *a], cwd=REPO, capture_output=True, text=not raw); return r
def show(ref, path):
    r = git("show", f"{ref}:{path}"); return r.stdout if r.returncode == 0 else None
main_assets = set(git("ls-tree", "-r", "--name-only", "main", "assets").stdout.split())
ASSET_EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".ico", ".css")
def past_assets(h, commit, vid):
    """Past versions keep their own images and stylesheet, copied from the commit that was live (so the page looks as it did).
    Root-relative /assets/x refs become previews/past/<vid>/assets/x; a stylesheet's relative url() files are copied beside it."""
    out = f"{P}/past/{vid}/assets"; names = set(git("ls-tree", "--name-only", commit, "assets/").stdout.split())
    done = set()
    def grab(n):
        if n in done or "assets/" + n not in names or not n.lower().endswith(ASSET_EXT): return False
        done.add(n); os.makedirs(out, exist_ok=True)
        data = git("show", f"{commit}:assets/{n}", raw=True).stdout; open(f"{out}/{n}", "wb").write(data)
        if n.endswith(".css"):
            for u in re.findall(r'url\(["\']?([A-Za-z0-9_.\-]+)(?:\?[^)"\']*)?["\']?\)', data.decode("utf-8", "replace")): grab(u)
        return True
    def sub(m):
        n = m.group(2)
        return m.group(1) + f"/v-fanuzpbo/previews/past/{vid}/assets/" + n if grab(n) else m.group(0)
    return re.sub(r'(["\'(])/assets/([A-Za-z0-9_.\-]+)', sub, h)
def wrap(h, label, ph, past=None, banner="PREVIEW, not live. "):
    # assets only on a release branch live in previews/assets
    if past: h = past_assets(h, *past)
    else:
      for n in set(re.findall(r'/(assets/[A-Za-z0-9_.\-]+)', h)):
        if n not in main_assets: h = h.replace("/" + n, "/v-fanuzpbo/previews/" + n)
    h = re.sub(r'<script[^>]*pixel\.js[^>]*></script>', '', h)
    # silent previews: no scripts (players, tracking), no media or embeds, no autoplay
    h = re.sub(r'<script\b.*?</script>', '', h, flags=re.S | re.I)
    h = re.sub(r'<(audio|video|iframe|object|embed)\b.*?</\1>', '', h, flags=re.S | re.I)
    h = re.sub(r'<(audio|video|iframe|embed|source)\b[^>]*/?>', '', h, flags=re.I)
    h = re.sub(r'\sautoplay(=("[^"]*"|\'[^\']*\'))?', '', h, flags=re.I)
    h = re.sub(r'<script>\s*/\* Before release.*?</script>', '', h, flags=re.S)
    h = re.sub(r'href="/[^"]*"', lambda m: m.group(0) if m.group(0).startswith(('href="/assets/', 'href="/v-fanuzpbo/previews/')) else 'href="#"', h)
    h = re.sub(r'href="https://finnian\.ca/[^"]*"', 'href="#"', h)
    h = re.sub(r'<link rel="canonical"[^>]*>', '', h)
    if ph:
        def mark(m):
            return m.group(1) + m.group(2) + " (placeholder link)" + m.group(3) if (ph == "ALL" or m.group(2).strip() in ph) else m.group(0)
        h = re.sub(r'(<a class="btn[^"]*" href="[^"]*">)([^<]+)(</a>)', mark, h)
    h = h.replace("<head>", '<head><meta name="robots" content="noindex,nofollow">', 1)
    bar = (f'<div class="vbar" style="position:sticky;top:0;z-index:99;background:#e0a800;color:#17171a;font:700 12px/1.4 monospace;padding:5px 10px;text-align:center">{banner}{html.escape(label)}</div>'
           '<a class="vbar" href="/v-fanuzpbo/" style="position:fixed;top:34px;left:8px;z-index:100;background:#17171a;color:#fff;font:700 13px/1 monospace;padding:9px 13px;border-radius:999px;text-decoration:none;border:1px solid #fff">&larr; Back</a>'
           '<script>if(top!==self){document.querySelectorAll(".vbar").forEach(function(x){x.remove()})}else{addEventListener("keydown",function(k){if(k.key==="Escape")location.href="/v-fanuzpbo/"})}</script>')
    return re.sub(r'(<body[^>]*>)', lambda m: m.group(1) + bar, h, count=1)
if os.path.exists(P): shutil.rmtree(P)
os.makedirs(P + "/assets")
for st in cfg["stages"].values():   # copy release-branch-only assets
    if st.get("done"): continue
    # the editor's Worker rewrites /assets/x to previews/assets/x for every file GitHub compare lists as "added" on the stage branch
    # (merge-base compare), even when main later got the same file; so copy those too (go-a-little-cover.jpg was a 404 in the Dec 18 view)
    added = set(git("diff", "--name-only", "--diff-filter=A", f"main...{st['ref']}", "--", "assets").stdout.split())
    for n in git("ls-tree", "-r", "--name-only", st["ref"], "assets").stdout.split():
        if (n not in main_assets or n in added) and not n.startswith("assets/email") and not n.endswith((".mp3", ".js", ".webm", ".mp4")):
            open(P + "/assets/" + os.path.basename(n), "wb").write(git("show", f"{st['ref']}:{n}", raw=True).stdout)
n_out = 0
for pg in cfg["pages"]:
    for s in dict.fromkeys([pg["thumb"]] + [c for c in pg["compare"]]):
        if s=="now" and pg.get("nowRedirect"): continue
        if cfg["stages"][s].get("done"): continue   # published: its history lives under previews/past/
        st = cfg["stages"][s]; h = show(st["ref"], pg["file"])
        if h is None: print("missing", pg["id"], s); continue
        os.makedirs(f"{P}/{s}", exist_ok=True)
        open(f"{P}/{s}/{pg['id']}.html", "w").write(wrap(h, st["label"], pg.get("placeholders", {}).get(s)))
        n_out += 1
print("wrote", n_out, "previews")


# ---- Past versions (v-fanuzpbo/past.json + previews/past/<id>/<page>.html) ----
# A stage is published once pages.json marks it "done" with "liveCommit" (the commit on main where it went live: the auto-publish
# merge commit, or the hand-ship commit). That marking is written by archive_stage.py, which the publish job runs.
# Version k = the site as it stood on main just before the NEXT stage went live (that commit's first parent), so it is the last
# state that really was live, including any main edits made while it was live. The first version is the one live before the
# first published stage. A page is listed under a version only when its file exists there AND differs from the next version
# (the next past version, or Now for the newest), so no page has duplicate entries. Nothing is reconstructed: every file is
# `git show <commit>:<file>`.
TZ = ZoneInfo("America/Toronto")
def rp(c):
    r = git("rev-parse", "--verify", "-q", c + "^{commit}"); return r.stdout.strip() if r.returncode == 0 else None
def blob(spec):
    r = git("rev-parse", "--verify", "-q", spec); return r.stdout.strip() if r.returncode == 0 else None
def cdate(c):
    t = int(git("show", "-s", "--format=%ct", c).stdout.strip()); return datetime.datetime.fromtimestamp(t, TZ).date()
def md(d): return d.strftime("%b ") + str(d.day)
now_ref = cfg["stages"]["now"]["ref"]
pub = []
for sid, st in cfg["stages"].items():
    if st.get("done") and st.get("liveCommit"):
        sha = rp(st["liveCommit"])
        if not sha: raise SystemExit(f"stage {sid}: liveCommit {st['liveCommit']} not found in git")
        pub.append((int(git("show", "-s", "--format=%ct", sha).stdout.strip()), sid, sha))
pub.sort()
versions = []   # oldest first
for i, (_, sid, sha) in enumerate(pub):
    first_parent = rp(sha + "^1")
    if not first_parent: raise SystemExit(f"stage {sid}: live commit {sha[:7]} has no parent")
    # the version that was live BEFORE stage i went live
    prev_live = cdate(pub[i - 1][2]) if i else None
    versions.append({"id": sid if i == 0 else pub[i - 1][1], "pre": i == 0, "snap": first_parent, "from": prev_live, "until": cdate(sha), "next": sid})
# fix ids/labels: version before the first stage is "pre-<sid>", the version a stage put live carries that stage's id
for i, v in enumerate(versions):
    if i == 0: v["id"] = "pre-" + pub[0][1]; v["label"] = "Before " + md(v["until"])
    else: v["id"] = pub[i - 1][1]; v["label"] = md(v["from"])
chain = [v["snap"] for v in versions] + [now_ref]
doc = {"versions": []}
shutil.rmtree(P + "/past", ignore_errors=True)
for i, v in enumerate(versions):
    nxt = chain[i + 1]; pages = []
    for pg in cfg["pages"]:
        a = blob(f"{v['snap']}:{pg['file']}"); b = blob(f"{nxt}:{pg['file']}")
        if not a or a == b: continue
        until = md(v["until"])
        lab = (f"PAST VERSION, view only. Live until {until}" if v["pre"] else f"PAST VERSION, view only. Live {v['label']} to {until}")
        h = show(v["snap"], pg["file"])
        os.makedirs(f"{P}/past/{v['id']}", exist_ok=True)
        open(f"{P}/past/{v['id']}/{pg['id']}.html", "w").write(wrap(h, "", None, past=(v["snap"], v["id"]), banner=lab))
        pages.append(pg["id"])
    if pages:
        doc["versions"].append({"id": v["id"], "label": v["label"], "from": v["from"].isoformat() if v["from"] else None,
            "until": v["until"].isoformat(), "snapshot": v["snap"][:7], "commit": v["snap"],
            "at": git("show", "-s", "--format=%cI", v["snap"]).stdout.strip(),
            "basis": "main as it stood just before the next version went live (that commit's first parent)", "pages": pages})
doc["versions"].reverse()   # newest first
open(V + "/past.json", "w").write(json.dumps(doc, indent=1) + "\n")
print("past versions:", ", ".join(f"{x['id']}({len(x['pages'])})" for x in doc["versions"]) or "none")
