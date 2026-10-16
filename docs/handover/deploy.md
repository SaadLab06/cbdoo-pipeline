# Deploy: how code reaches production

Production is **one Windows laptop at the LUMECAV packing bench**. There is no server, no CI, no
container and no cloud hosting for the station (`.github/` does not exist). A release is a Windows
installer, `CBDOO-Station-Setup.exe`, built on a developer PC and run by hand on the laptop.
The station's own IT view of the same procedure: [../station/it-runbook.md](../station/it-runbook.md).

The automated line has no deployment: it was never built. Its "releases" are documents
([Design deliverables](#design-deliverables-the-automated-line)).

## Branches and versions

### The branch model (October 2026)

From `git log --merges setup3/integration` and `HANDOVER.md` (on `main`):

| Branch | Role | State |
|---|---|---|
| `setup3/integration` | **The production code line.** Everything is merged into it: all `setup1/*`, `setup2/*`, `setup3/polish` and the old `main` (`git merge-base --is-ancestor` checked for each) | Head 178a45b (2026-10-16 13:13 +01:00). The `france-cbdoo` copy has 178a45b too (GitHub API, branch list read for this handover). 157 commits, all by Saad |
| `setup1/integration` | Integration of the first stability wave (12 Oct): `net-state`, `bench-no-drop`, `gift-echo-guard`, `carrier-log-reprint`, `logs-watchdog`, `catherine-fix`, `dispatch-hold-fix`, `round-resume`, `print-order-view`, `bench-first-note` | Merged into setup2 and setup3 |
| `setup2/integration` | Built on setup1: `labels`, `bench-core`, `bench-flow`, `dayturn-fix`, `pages`, `api-files`, `build` (13 Oct) | Merged into setup3 |
| `setup1/*`, `setup2/*`, `setup3/polish` | One feature or fix each, reviewed, then merged | All merged except `setup1/catherine`, superseded by `setup1/catherine-fix` (identical tree per `HANDOVER.md`) |
| `main` | The GitHub default branch. Stops at 94a4bc9 (2026-10-08) in Saad's clone; in `france-cbdoo` it also carries 4191eb6 "Add HANDOVER.md" | **87 commits behind** `setup3/integration` (`git rev-list --count main..setup3/integration`); not live |
| `handover/uncommitted-2026-10-16` | Snapshot commit 5307448 of files that were only on Saad's disk (`pdf/CBDOO_Bin_Labels_C.pdf`, `png/Eyoyo_EY5500_USB_COM.png`, `png/Eyoyo_EY5500_USB_COM_HD.png`) on top of 7c66def | Org only. The `_HD.png` is the wrong scanner code (tracker T42) |
| `worktree-*` | Leftovers of automated worktrees in Saad's clone, no unique commits (`HANDOVER.md`) | Not copied to the org (its branch list has none); ignore |

`setup3/integration` started on 13 October from `setup2/integration` plus `setup2/log-noise`,
`setup2/door-8001-fix`, `setup2/earlier-lot-fix` and `setup3/polish` (merge commits ce97300, 20dde3e,
bc9b9e9, 0e6cfae). After 14 October fixes were committed directly on `setup3/integration` (or merged
into it from short branches: `Merge saved plannings per export (T41)`, `Merge bench: validated photos ...`,
`Merge bench review fixes ...`).

**Recommended first step for the new owner** (a decision, not done yet): make `main` the live branch
again. Because the org's `main` has the `HANDOVER.md` commit that `setup3/integration` lacks, this is a
merge, not a fast-forward:

```bash
git checkout main
git merge --no-ff setup3/integration -m "Make main the live branch (setup3/integration, 2026-10-16)"
git push origin main
```

Then develop on short branches off `main`. Until that is done, `setup3/integration` is the branch to
build from.

### Setup version numbers

- Version = the build's date and time, `YYYY.MM.DD.HHMM`, set by `make_station_setup.py`
  (`datetime.now().strftime("%Y.%m.%d.%H%M")`) and stored by Inno Setup as the app's DisplayVersion.
- Each Setup also gets a short name (`--nom`), for example `lien-cloudflare`.
- File kept as `software/setups/CBDOO-Station-Setup <version> <name>.exe` (gitignored), plus
  `software/CBDOO-Station-Setup.exe` (the newest, the one to copy).
- `software/setups/versions.txt` gets one line: version, name, commit, commit subject, settings
  ("version A, transporteur"), then `+ uncommitted changes` and/or `+ not in git: ...` when the build
  took something git does not have. This file **is** in git.
- On the laptop, `http://localhost:8000/version` returns `setup` (the installed Setup number, from the
  registry), `construit` (exe build time), `pid`, `demarre`, `build` (hash of the pages) and `douchette`
  (scanner mode) (`software/cbdoo/api.py` `/version`).

## Release procedure (the station)

Do this on a Windows build PC prepared as in [setup.md](setup.md), with Inno Setup 6, pywin32 and the
secrets from `_SECRETS/CBDOO-LUMECAV-SECRETS.zip` in `label_button/private/`.

### 1. Preflight

```bash
git checkout setup3/integration
git pull
git status                      # must be clean: versions.txt records "+ uncommitted changes" otherwise
cd software
python -m pytest tests -q
cd .. && python -m pytest label_button -q
for f in software/tests/*.js; do node "$f" || break; done
```

### 2. Build the exe (always; about 9 minutes)

```bat
cd software
python -m PyInstaller cbdoo-station.spec --noconfirm --clean
```

Output `software\dist\cbdoo-station\` (`cbdoo-station.exe` + `_internal\`). Never build from a
command line instead of the spec (`software/README.md`).

### 3. Smoke-test the built exe

```bat
python tests\e2e_poste_exe.py
python tests\e2e_service_exe.py
```

Every line must say PASS. `e2e_poste_exe.py` needs `label_button/config.json` pointing at a sheet copy
with orders in A11 and A12.

### 4. Build the Setup

```bat
python make_station_setup.py --config ..\label_button\private\config_live.json --version-a --transporteur --nom <short-name>
```

- The flags must agree with the config (`allow_live_sheet` and `transporteur` are both true in the live
  config; every Setup since 2026-10-08 is "version A, transporteur"), or the script refuses.
- It needs `label_button/private/service_account.json`, and bundles `label_button/private/woo.json` when
  present (`software/cbdoo-station.iss` `[Files]`).
- It refuses when `dist/cbdoo-station/cbdoo-station.exe` does not exist, but it does **not** check that
  the exe is fresh. This is how four empty Setups shipped on 2026-10-13 (`versions.txt`, the `!!`
  line). Step 2 is not optional.

### 5. Record it

```bash
git add software/setups/versions.txt
git commit -m "Setups: <short-name> logged"
git push
```

### 6. Install on the bench laptop

1. Choose a moment outside working hours (`feedback/TRACKER.md` log 2026-10-13 02:20). Nobody may be
   packing: the installer stops the station and its browser windows (`cbdoo-station.iss`, `PrepareToInstall`).
2. Copy `software\CBDOO-Station-Setup.exe` to the laptop. Remote installs go through AnyDesk (tracker
   T21); the file bundles live keys, so never send it through a public link or email. On 2026-10-13
   Saad also asked Lukas to click the install on site (tracker T24).
3. On the laptop, run it over the installed version. It is not code-signed: SmartScreen shows
   "Windows protected your PC", choose More info, then Run anyway. One admin prompt (firewall rule for
   TCP 8000). The rule is created for the **private** network profile only (`cbdoo-station.iss` `[Run]`,
   `profile=private`): if Windows classifies the warehouse Wi-Fi as Public, the tablet cannot reach
   port 8000 even though the laptop's own window works.
4. The installer starts `--service` and offers to open « Poste d'expédition ».

### 7. Verify

| Check | How | Expected |
|---|---|---|
| The new Setup answers | On the laptop: `http://localhost:8000/version` | `setup` = the new version, `installe: true`, `demarre` just now |
| Tablet | Reload Fully Kiosk on `http://<laptop>:8000/poste` | Bench screen; open pages also reload themselves once (`build` changed) |
| Devices | Icon « Vérifier les appareils » (`/devices`, "Test du poste") | Cards 1 to 4 green (page, « Douchette », « Pédale », both cameras under « Caméra »). Card 7 « Imprimante » is only the line service's printer (`printer.txt`); the three queues of « Étiquettes du jour » are not checked there (`docs/2026-10-06_station_blockers.md` #19): print one test label from `/etiquettes` instead |
| Catherine | `/devices` card 6, then her link from a phone on mobile data | Her page opens; card 6 shows what the outside check last saw |
| Health line | Newest `logs\station-YYYY-MM-DD.log` in `%LOCALAPPDATA%\CBDOO Station` | A `sante :` line every minute (`SANTE_S = 60.0`) with `internet ok`, `tailscale ...`, `lien ok` |
| People | Tell Lukas and Michal; ask Catherine to refresh | |

Then set the tracker rows of the fixes it carries to SHIPPED (see [operations.md](operations.md#the-feedback-loop)).

### 8. Rollback

Run the previous Setup over the new one. Old Setups are in `software/setups/` on the build PC, not in
git. Data in `%LOCALAPPDATA%\CBDOO Station` is untouched by installs and uninstalls, and the station
adds database columns at start-up but never removes them (`software/cbdoo/poste.py` `_ajouter_colonnes`),
so an older exe runs on a newer database; this was not tested for every pair: unverified.

Which file to roll back to, as of 2026-10-16:

- Installed now: `2026.10.16.1312 lien-cloudflare`. The Setup installed before it was
  `2026.10.14.1239 photos-planning` (installed 2026-10-14 15:20 per the `feedback/TRACKER.md` log);
  `2026.10.16.0935 batch-solero` was built but never installed (row T43). Rolling back to
  `photos-planning` also removes Catherine's outside link check and the batch pre-fill (1023f95, 958c2d2);
  her Cloudflare link itself should keep working, since it was verified from outside while
  `photos-planning` was still the installed Setup (tracker log, 2026-10-16 "pm" entry, before the 15:32
  install).
- Both files are only in Saad's working copy (`E:\Saad\cbdoo-pipeline\software\setups\`). The `_HANDOVER`
  project zip was packed on 2026-10-13 and stops at `2026.10.13.1053 pedale-fond`, one of the four
  **empty** Setups of that day (`versions.txt`, the `!!` line): never install that one.
- The fallback named in the tracker for the first stability Setup was `2026.10.08.1723 notes-jay-icone`
  (log 2026-10-12 21:30); it predates every fix since 12 October.

## Other deploy targets (only when they change)

| Target | Steps | Source |
|---|---|---|
| Shop plugin "CBDOO Étiquettes transporteur" | `python software/make_plugin_zip.py` (makes or reuses `etiquettes_token` in `woo.json`), then wp-admin > Extensions > Ajouter > Téléverser `label_button/private/cbdoo-etiquettes-transporteur.zip`, activate. If the token changed, rebuild the Setup too (it carries `woo.json`) | `software/make_plugin_zip.py` |
| Parcel journal Apps Script | `python software/make_a_coller.py --config label_button/private/config_live.json`, paste `label_button/private/journal_colis_A_COLLER.gs` into the Apps Script project (owner account), Save, run `installer` once if the sheet layout changed, Deploy > Manage deployments > edit > New version (keeps the same URL). Open the web-app URL in a browser: it returns `version` and `feuille` | `software/HANDOFF_2026-09-15_bench_golive.md` section 7 |
| Journal moved to a new Google account | Same, but New deployment from that account: a new `journal_url` goes into `config_live.json` and needs a new Setup | same |
| Google service account | New key (ideally in a CBDOO Google Cloud project), share the live sheet with its address as Editor (version A), replace `label_button/private/service_account.json`, rebuild the Setup | `label_button/PLAN.md`, `HANDOVER.md` |
| Catherine's or Jay's key | On the laptop delete `%LOCALAPPDATA%\CBDOO Station\cle_distante.txt` (or `cle_sav.txt`), restart with « Redémarrer le poste »; a new key is drawn, the new link is on `/devices` card 6. Send it privately | `software/cbdoo/distant.py` `cle()` |
| Cloudflare tunnel | Set up once on 2026-10-16: tunnel `poste-lumecav`, service "Cloudflared" on the laptop, public hostname routed to service URL `http://127.0.0.1:8001` (first typed as `localhost:8001` and corrected: the station listens on IPv4 loopback only and Windows may resolve `localhost` to IPv6 first). Changing the hostname: Cloudflare dashboard, plus config key `lien_public` (or the `LIEN_PUBLIC` default in `software/cbdoo/api.py` and a new Setup) | commit 1023f95, `feedback/TRACKER.md` T47, Saad's session of 2026-10-16, [../station/remote-access.md](../station/remote-access.md) |
| Tailscale Funnel (spare) | On the laptop: `tailscale funnel --bg 8001` once; it survives reboots | `software/cbdoo/distant.py` docstring |
| Bin labels | `python scripts/bin_labels_pdf.py <units>` then print the PDF on the Zebra at 9.8 x 15 cm, actual size | `scripts/bin_labels_pdf.py` |

## The cbdoo-station repo

`france-cbdoo/cbdoo-station` is a **downstream copy** made for Michal's code access (`feedback/TRACKER.md`
T10, T45). Facts, checked on 2026-10-16 against the org repo through the GitHub API:

| Commit in `cbdoo-station` | Date | What it is |
|---|---|---|
| up to 535804f | to 2026-10-08 17:25 | Path-filtered copy of this repo's history (rewritten hashes): 535804f has the same subject and date as this repo's 94a4bc9 |
| 6ee71f8 | 2026-10-12 | Own root `README.md` and `.gitignore` ("Split out of `cbdoo-pipeline` on 2026-10-12 with its full git history") |
| ce6a035 | 2026-10-16 09:30 +01:00 | One squashed commit: "brings this repo up to ... (branch setup3/integration of cbdoo-pipeline, commit 958c2d2)" |
| af59538 | 2026-10-16 10:54 +01:00 | Its own `HANDOVER.md`, written at ce6a035 (so it still says Tailscale Funnel and "no spec") |
| d3f78e2 | 2026-10-16 15:31 UTC | "Sync with cbdoo-pipeline setup3/integration 178a45b": 12 files, including the new `software/cbdoo-station.spec` and `software/tests/test_lien_catherine.py` (commit 1023f95's Cloudflare link and watchdog) |

- **Content at d3f78e2:** `software/` and `label_button/` are identical to this repo's 178a45b (every git
  blob hash matches); `docs/` holds only the five station files (`2026-10-06_station_blockers.md`,
  `CONTRAT_NOTE_COMMANDE.md`, `EXPEDITION_OPERATOR_GUIDE_FR.md`, `EXPEDITION_SETUP_GUIDE.md`,
  `EXPEDITION_TABLE.md`). The other 41 `docs/` files of this repo (line research and the Word guides)
  are not there. Its own files: `README.md`, `.gitignore`, `HANDOVER.md`.
- **The spec is tracked there since d3f78e2**, although its `.gitignore` still lists `software/*.spec`
  without the `!software/cbdoo-station.spec` exception this repo has. Ignore rules do not apply to a
  tracked file, so edits to it are committed normally; a clone now has everything needed to build the exe.
- **Its `versions.txt` hashes are this repo's hashes.** `make_station_setup.py` writes `git log -1 --format=%h`
  of whichever repo it runs in, so build Setups only from `cbdoo-pipeline`.
- Its `.gitignore` ignores `*.xlsx`, `*.zip`, `*.exe` and `software/sheets/` everywhere; this repo's
  `.gitignore` names only specific zips and exes and ignores no `.xlsx` (see `AGENTS.md`, gotcha 2).

Sync procedure (reconstructed from the commits; no script exists in either repo):

1. Clone both repos side by side; check out `setup3/integration` here and note its short hash
   (`git log -1 --format=%h`).
2. Copy over `software/`, `label_button/` and the five station files of `docs/` (and `docs/station/`
   once these docs are in), without `software/build/`, `software/dist/`, `software/History/`,
   `software/setups/*.exe`, `software/sheets/`, `label_button/private/`, `label_button/out/`,
   `label_button/config.json` or any `.omc/` folder.
3. In `cbdoo-station`: `git status`, check that only expected files changed and that no secret or
   export is staged, then commit "Sync with cbdoo-pipeline setup3/integration <hash>: ..." and push.
4. Check: `git diff --stat` between the two trees for `software/` and `label_button/` should be empty.

Open decision for the new owner: keep two repos (and sync after every release), or archive one.

## Which accounts deploy touches

| Step | Account |
|---|---|
| GitHub push | `france-cbdoo` org member (the old remote `SaadLab06/cbdoo-pipeline` is Saad's personal repo) |
| Copy and install on the laptop | AnyDesk access to the bench laptop; a Windows admin on the laptop |
| Plugin upload | WordPress admin on cbdoo.fr (holder unverified) |
| Journal script | The Google account that owns the journal (today Saad's personal account) |
| Service account key | The Google Cloud project that owns it (today Saad's personal project) |
| Tunnel | The Cloudflare account that holds the zone `lume33.cloud` and the tunnel: per `feedback/TRACKER.md` T47 it is signed in with an ExoBoost contact address, not a CBDOO one (created on 2026-10-16); password holder: ask Saad |

Details and the move plan: [configuration.md](configuration.md#external-accounts).

## Design deliverables (the automated line)

There is nothing to deploy; a "release" is a regenerated document sent to Lukas:

1. Change the source (`3d/engine/params.json`, a block's `params.json`, or a `scripts/*.py`).
2. Run the checks: `cd 3d/engine && python lineparams.py --report` (and `python bNparams.py` per block).
3. Regenerate: the script's own command (docstring), or `python blueprint/master.py` then
   `node blueprint/make_pdfs.mjs`, or `node Proposals/revG/topdf.cjs` from `Proposals/revG/`.
4. Check the PDF by its text and numbers. Saad's working rule was to verify by calculation, never by
   screenshots (`docs/HANDOFF_2026-08-08_final_bin.md`, "Working rules").
5. Proposals for Lukas are prose without drawings or dimensions; engineering sheets are for the builder
   (same source).
