# versions (hidden page, finnian.ca/v-fanuzpbo/)

Chris and Laleh's map of which pages exist on finnian.ca and what changes are scheduled. Hidden: `noindex`,
secret path (not in `robots.txt`, which would reveal it), not in `sitemap.xml`, not linked from any page. Pushing to `main` publishes it.

Files: `pages.json` (the only thing to edit by hand; `scripts/check_hub.py` at the repo root verifies it), `index.html` (grid), `compare/index.html` (now vs after),
`common.css`, `previews/` (generated copies of pages), `tools/make_previews.py`.

## Rule: the hub moves with the branch (2026-11-25)
**Any chat that creates or changes a site release branch (`release/*`, `release-*`) or adds/removes a page must update `pages.json` in the same push**: the branch under `stages` (label with the go-live time, Eastern), every changed page in `pages`, `changes` and `compare`, a new page's entry, and `retired` for a branch that has gone live or been dropped. Then run `python3 v-fanuzpbo/tools/make_previews.py` and `python3 scripts/check_hub.py` (lists branches and changed pages missing from `pages.json`, exits 1 on a mismatch) and push `main`. A release is not done until the check passes. When the stage goes live, follow "When a change goes live" below.

**Dated stages auto-publish (2026-11-26).** Every stage in `pages.json` carries `"at": "YYYY-MM-DDTHH:MM:SS-05:00"` (ISO with Toronto offset; `check_hub.py` requires it). `.github/workflows/publish-due-stages.yml` runs every 15 min (a run starting within 25 min of a stage sleeps until it), and `scripts/publish_due_stages.py` merges each stage whose time has passed and whose branch is not on main into `main` (oldest first) and pushes. **Stages replace, they never stack (Chris, 2026-11-26):** after the merge the whole tree outside `v-fanuzpbo/` and `.github/` is made identical to the branch's (extra files deleted), so the live site equals exactly what the hub previews for that stage. Anything edited on main since the branch forked is overwritten, so keep stage branches current with main. Only a real error (missing branch, failed push) opens the issue, then requests a Pages build. Idempotent (merged branches are skipped). The run then fails and opens a GitHub issue "Stage auto-publish failed". Any stage name works, so a new stage flips with no new code. Dry-run: `python3 scripts/publish_due_stages.py --dry-run [--now 2026-12-01T00:01:00-05:00]` (each stage tested alone against main; for a real sequence test merge them in order in a scratch worktree). After a stage goes live, still do "When a change goes live" below. **A gate WAV/file swap is not part of this**; it stays a separate box job per release (`~/gate-release/` on the box).

**Every page for an unreleased track carries `"release": "YYYY-MM-DD"` in `pages.json`** (the go-live date, Eastern). The hub card and editor header show a red "Unreleased, out Dec 1" badge until that date, then it vanishes by itself; `check_hub.py` fails if a download page with a stage, or a page not yet on main, lacks it. Remove the field (or leave it) once live.

## Published stages and Past versions (2026-12-13)
The editor's date buttons are **Now plus stages that have not published yet**. Published stages are **Past**.
- **One source:** a stage is published when `pages.json` has `"done": true` and `"liveCommit"` (the commit on main where it went live: the auto-publish merge commit, or the hand-ship commit). `tools/archive_stage.py --stage <id> --live <commit>` writes both, drops the stage from every page's `changes`/`compare`, sets `thumb` back to `now`, then runs `make_previews.py`. `scripts/publish_due_stages.py` runs it automatically right after it merges a stage and pushes both commits (merge, then "Archive stage"), so nothing is edited by hand when Dec 18 goes live. If the archive step fails the stage is still live, the run fails and raises the usual GitHub issue; fix with the command above. Hand-shipped stage: run it yourself.
- **Past versions** (`past.json`, `previews/past/<id>/<page>.html`, rebuilt by `make_previews.py` straight from git, never reconstructed): the version a stage put live is saved as the state of main **just before the next stage went live** (that commit's first parent), so it includes main edits made while it was live. The version before the first published stage is saved too ("Before Nov 30"). A page is listed under a version only if its file exists there and differs from the next version (or from Now for the newest). Label = the date the version went live (the publish commit's Toronto date); the editor shows the date range and the commit.
- Past views are view only (Edit and Save off) and are silent copies (same stripping as previews: no scripts, players or embeds). Each keeps its own images and stylesheet from that commit, under `previews/past/<id>/assets/`.
- Old links such as `edit/?p=links&s=dec1` keep working: a published stage id opens that past version, or Now if the page is the same as Now. The hub grid and compare page ignore published stages; compare has a Past dropdown.
- `scripts/check_hub.py` also fails when a stage whose branch is on main is not done, a done stage has no/foreign `liveCommit`, a page still lists a done stage, or `past.json` and its previews disagree.
- Dry run of the whole flow (nothing pushed): mirror-clone the repo, clone that, and run `python3 scripts/publish_due_stages.py --now 2026-12-18T00:01:00-05:00` there (tested 2026-12-13).

## Forwarding pages show a card (2026-12-13)
A page that forwards visitors somewhere right now is not shown as a page in the hub: the editor's Now (or any stage) view shows a card "This page forwards to <link, new tab>, until <date>", with Edit and Save off; the grid thumbnail and compare tile say "Forwards to <host>". Detected by `v-fanuzpbo/forward.js` from the page's own source (fetched raw from GitHub for the branch or commit being viewed, so no hand-kept list), at view time against the clock, so a dated forward drops away by itself:
- counts: `if (Date.now() < Date.parse("ISO")) location.replace("url")` (active until the date), an undated top-level `location.replace/assign/href = "url"`, a timer-wrapped redirect, `<meta http-equiv="refresh">`;
- ignores: redirects inside functions or click handlers, anything under another condition, `<noscript>`, comments, non-literal URLs.
- A past version shows the card in past tense when its saved source (past.json `commit`) was forwarding at its `at` time.
- Unit tests and a scan of every hub page: `node v-fanuzpbo/tools/test_forward.js [ISO time]`. Today only `go-a-little/index.html` forwards (to Hypeddit until Dec 18 00:00 Toronto); the Dec 18 stage branch has no redirect, so its view is the real page.
- Limits: the raw source can be up to 5 minutes old (GitHub cache); if it cannot be fetched the normal view shows.

## Stage assets in the editor (2026-12-13)
The editor's Worker rewrites `/assets/x` to `/v-fanuzpbo/previews/assets/x` for every file GitHub compare (merge base) lists as added on the stage branch, even if main got the same file later. `make_previews.py` copies all of those, and `check_hub.py` fails if one is missing (go-a-little-cover.jpg was a broken image in the Dec 18 view).

## Release page button standard (Chris, 2026-12-13)
Every release page's button stack uses these buttons in this order, all plain `class="btn"` (none highlighted): **Spotify, Apple Music, SoundCloud, Download, Beatport, Deezer, Amazon Music, Tidal.**
- Download goes to the song's own `/<song>/download/` page. No Bandcamp button. A store button appears only once its real track link exists: never invent or guess one (a Hypeddit fallback may stand in for Spotify, Apple Music and Deezer until release morning, and the SoundCloud profile link for SoundCloud).
- A page with no Beatport yet leaves it off (the `<!--BEATPORT-->` comment marks the slot on never-wanted-to-hurt-you; the extended mix is not on Beatport yet).
- `scripts/check_hub.py` fails when a `release` page, on main or on any pending stage, has a button out of order, repeated, highlighted (`btn--solid` etc.), not in the list, or a Download that does not point at `/<song>/download/`. A version that only forwards to Hypeddit before release (`location.replace`) is skipped.
- **Release morning:** fill the real store links (replace the Hypeddit fallbacks, then add Beatport, Amazon Music, Tidal in their slots, each only when its link exists), put the SoundCloud track id in the gate Worker, confirm the SoundCloud permalink on the download page, push, load the live pages.
- **Every release gets its download page** (`/<song>/download/`, built by `gate/make_pages.py`, file mode until Bandcamp is public) and a `type: download` entry in `pages.json`; the gate Worker holds an `opens` time that refuses the whole flow and the file until release.

## Add a page
1. Add an entry to `pages` in `pages.json`: `id` (short, unique), `type` (`main`, `release` or `download`: which section it sits in; pages with changes list first), `name`, `url`, `file` (path in the site repo), `thumb` (`now`),
   `changes` (`[]`), `compare` (`[]`).
2. Run `python3 v-fanuzpbo/tools/make_previews.py`, then commit `v-fanuzpbo/` and push.

## Add an upcoming change
1. Put the edited page on a release branch (never merged until its day), add the branch under `stages` in `pages.json`
   (`"dec18": {"label": "Dec 18", "ref": "release/..."}`) if the stage is new.
2. On the page's entry: add the stage id to `changes` (drives the orange "Changes Dec 18" badge) and to `compare`
   (order: `now` first, then each stage). `thumb` is the stage shown on the card. For a brand-new page use its first stage as `thumb`.
   Optional: `placeholders` (`{"dec18": "ALL"}` or a list of button labels) marks fake store links "(placeholder link)";
   `nowRedirect` (text) shows a "redirect, no page" tile when the live page only redirects.
3. **The previews must be copied in**: run `python3 v-fanuzpbo/tools/make_previews.py` (reads each stage's git ref, writes
   `v-fanuzpbo/previews/<stage>/<id>.html`, strips tracking and redirect scripts, adds the PREVIEW banner and Back button).
   Re-run it whenever a release branch changes, then commit `v-fanuzpbo/` and push. Needs the release branches fetched locally.

## When a change goes live
Dated stages: nothing to do, the publish job archives the stage (see "Published stages and Past versions"). Shipped by hand: run
`python3 v-fanuzpbo/tools/archive_stage.py --stage <id> --live <commit it went live in>`, run `check_hub.py`, push.

Each card and hidden redirect also shows "Open live", linking to `https://finnian.ca` + the entry's `url` (derived, no extra field; new pages not yet merged will 404 there until release).

Never link `/v-fanuzpbo/` from the site. Keep it out of `sitemap.xml`.

Changed `common.css`? Bump the `?v=` on its link in `index.html` and `compare/index.html` (Cloudflare caches it 4 hours). Same for `pages.json` if edits do not show: open it once with `?x=1` to confirm.

Previews are silent on purpose: `make_previews.py` strips all scripts, audio/video/iframes and autoplay from the copies, and the thumbnails are sandboxed iframes. Do not add players back.

## Tap-to-edit (v1.0, 2026-11-20)
Open the hub, press **Edit: off** (top, shown only on a signed-in device) so it reads **Edit: on**, tap a page, then tap any text, button or link on the rendered page. A bottom sheet edits it (link text and its address together). **Publish now** commits to `main`; **Schedule** takes a Toronto date and time (the 5-minute cron commits it). On a staged version tab (Nov 20, Dec 1, ...) the button reads **Save to <date>** and commits to that release branch instead.
- `edit/index.html` is the page; it calls the finnian-gate Worker (`/admin/api/render|publish|schedule|scheduled|cancel`, source `gate/src/admin.js`) with the secret in the `X-Admin-Token` header (CORS only for finnian.ca). The public hub holds no secret and cannot write.
- Sign in once per device by opening the private hub link (`/admin/hub/<secret>`, kept in `Projects/Finnian/portal-link.txt` and Keychain, never committed). It redirects here with the token in the URL fragment; the hub stores it in localStorage and clears the URL.
- The Worker renders the real source with every text node and link tagged with its parse id; an edit sends id, original text and the file's blob sha. It refuses if the text or the sha no longer matches (a changed page, a wrong node), so no regex or guessing.
- Not editable: structure, images, new pages, `<title>`, option labels. `previews/` thumbnails are not refreshed by an edit; re-run `make_previews.py`.
