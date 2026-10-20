# CBDOO expedition station: documentation index

This folder (`docs/station/`) documents the **"Poste d'expédition"**, the software and hardware of the
CBDOO packing bench at the LUMECAV warehouse. It was written on 16 Oct 2026, when Saad (the only
developer so far) handed the project over, so that anyone can run, repair and change the station
without asking him.

The same folder is in two GitHub repos of the `france-cbdoo` organisation:
`cbdoo-pipeline` (the code line production is built from, branch `setup3/integration`) and
`cbdoo-station` (a copy of the station part, branch `main`, rebuilt from `cbdoo-pipeline` by a nightly script on Saad's PC until he leaves, by hand afterwards: [development.md, section 10](development.md#10-keeping-cbdoo-station-in-step-with-cbdoo-pipeline)). On the evening of 16 Oct
both held the production code (`cbdoo-pipeline` `setup3/integration` at 178a45b, `cbdoo-station`
`main` at d3f78e2, a sync of 178a45b). **`cbdoo-pipeline`'s default branch `main` stops on 8 Oct:
after cloning it, run `git checkout setup3/integration`.** Details:
[configuration.md, section 14](configuration.md#14-which-repo-has-which-version-of-these-settings).
See [development.md, section 3.1](development.md#31-which-repository-and-branch) before you change code.

**State described:** the bench PC runs Setup `2026.10.16.1312 lien-cloudflare`, built from
`cbdoo-pipeline` commit 1023f95 and installed on 16 Oct 2026 at 15:32 France time
(`software/setups/versions.txt`; `feedback/TRACKER.md`, log of 2026-10-16).

> **No passwords, keys, tokens or full access links are written in these docs.** They name each
> secret and say where it lives: on the bench PC, on the build PC, or in the offline handover package
> `_HANDOVER` (secrets in `_HANDOVER/_SECRETS/CBDOO-LUMECAV-SECRETS.zip`). See
> [configuration.md, section 11](configuration.md#11-credentials-and-accounts-register).

---

## The station in one minute

1. One Windows laptop at the bench (the "bench PC", called "the Lumecav laptop" in older notes) runs everything, with a tablet, USB scanners, a foot pedal, two cameras and three printers around it.
2. Each morning the team exports the paid orders from the WooCommerce shop cbdoo.fr; the desktop icon « Étiquettes du jour » pastes that export into CBDOO's Google Sheet "Préparation Commande", reads back a bin per order, and prints the bag stickers, the planning and the carrier labels (Colissimo, Chronopost, GLS).
3. A packer scans a bin's QR code, ticks each product on the tablet, presses the pedal to photograph the open parcel and its carrier label, then taps « Valider la photo ».
4. Catherine, in the Philippines, checks every parcel photo in her browser at `https://controle.lume33.cloud/controle?k=<her key>` (a Cloudflare tunnel to the bench PC); an error she flags comes back to the tablet as a red icon.
5. Each validated parcel becomes a row and its photos in the "Journal des colis" Google Sheet and Drive folder; at 18:00 a recap of the day goes to Slack `#expedition`.
6. The program is `cbdoo-station.exe` (Python, FastAPI, plain HTML pages): port 8000 serves the warehouse network (tablet at `http://192.168.1.12:8000/poste`), port 8001 serves the internet behind a key.
7. A watchdog started at each Windows log-on (not at boot: someone must log on) restarts the program if it stops; the desktop icon « Redémarrer le poste » restarts it on demand; data stays in `%LOCALAPPDATA%\CBDOO Station` and is **not backed up**.
8. A new version is a `CBDOO-Station-Setup.exe` built on a developer PC from `cbdoo-pipeline` branch `setup3/integration` and run on the bench PC after packing hours.
9. Secrets (Google key, shop key, plugin token, journal and Slack URLs, Catherine's and Jay's keys) are never in git; the GitHub code alone cannot build a working Setup without the `label_button/private/` files.
10. Several pieces still sit in Saad's personal accounts (Google Cloud key, journal Drive and script, AnyDesk): moving them is the first job after he leaves ([configuration.md, section 12](configuration.md#12-what-to-rotate-or-move-after-saad-leaves)).

```mermaid
flowchart LR
  SHOP["cbdoo.fr<br/>WooCommerce + carrier plugins"] <-->|"export, notes, carrier labels"| PC
  SHEET["Google Sheet<br/>Préparation Commande"] <-->|"paste, read bins"| PC
  PC["Bench PC<br/>cbdoo-station.exe<br/>ports 8000 and 8001"] -->|"rows + photos"| JOURNAL["Journal des colis<br/>(Sheet + Drive, Apps Script)"]
  PC -->|"18:00 recap"| SLACK["Slack #expedition"]
  TAB["Tablet<br/>Fully Kiosk"] -->|"Wi-Fi, port 8000"| PC
  DEV["Scanner, pedal, 2 cameras,<br/>3 printers (USB)"] --- PC
  CATH["Catherine (browser)"] -->|"Cloudflare tunnel to port 8001"| PC
  JAY["Jay (browser)"] -->|"/sav, port 8001"| PC
```

---

## Michal's two questions (16 Oct)

| Question | Short answer | Full answer |
|---|---|---|
| How do I plug the tablet to the computer? | There is **no cable**. The tablet is a screen that opens the bench page over the warehouse Wi-Fi: in Fully Kiosk Browser's settings, Start URL `http://192.168.1.12:8000/poste` (the exact address is on card 5 « Adresse pour la tablette » of the desktop icon « Vérifier les appareils »). Scanner, pedal, cameras and printers plug into the **laptop**. | [faq.md, Q1](faq.md#q1-how-do-i-connect-the-tablet-to-the-computer); [hardware.md, section 3](hardware.md#3-the-tablets-how-to-connect-a-tablet-to-the-station) |
| How do I restart Catherine's access, as Saad did today? | Open « Vérifier les appareils », card 6 « Lien de Catherine (à distance) ». If it says the link is cut, follow the fix line under it (for example `Start-Service Cloudflared` in an administrator PowerShell when the tunnel's service is stopped), then wait for « Vérifié depuis Internet : il répond ». The 16 Oct morning fix (`Restart-Service Tailscale`) now only concerns the spare link. Never test her link on the laptop itself. | [faq.md, Q2](faq.md#q2-how-do-i-restart-catherines-access-as-saad-did-on-16-oct); [remote-access.md, Procedure A](remote-access.md#procedure-a-catherines-link-stopped-working) |

---

## Most common tasks

| Task | Who can do it | In short | Exact section |
|---|---|---|---|
| Connect a tablet, or the tablet shows an error / « hors ligne » | anyone on site | laptop on and awake; card 5 of « Vérifier les appareils » gives the address; set it as **Start URL in Fully's settings** (not only the address bar) | [hardware.md, 3.4](hardware.md#34-set-up-a-tablet-new-tablet-reset-tablet-or-new-address); [troubleshooting.md, TAB-1](troubleshooting.md#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench) |
| The laptop's address changed (after a Livebox restart) | on site, Livebox admin password for the permanent fix | update the tablet's Start URL; reserve the address in the Livebox | [troubleshooting.md, NET-1](troubleshooting.md#net-1-the-laptop-address-changed-after-a-livebox-restart) |
| Restore Catherine's access | steps 1 to 4 anyone; then an administrator PowerShell (on site or AnyDesk) | card 6, then its fix line; spare link with « Copier le lien de secours » | [remote-access.md, Procedure A](remote-access.md#procedure-a-catherines-link-stopped-working); [troubleshooting.md, REM-1](troubleshooting.md#rem-1-catherines-link-does-not-open) |
| Jay's SAV link does not open | same | same door as Catherine's, his own key | [remote-access.md, Procedure B](remote-access.md#procedure-b-jays-sav-link) |
| Restart the station (frozen, slow, after a setting change) | anyone | desktop icon « Redémarrer le poste », OK. Never Task Manager. Then rescan the open parcel's bin | [it-runbook.md, Procedure 5.1](it-runbook.md#procedure-51-restart-the-station-anyone); [troubleshooting.md, SVC-1](troubleshooting.md#svc-1-the-station-does-not-answer) |
| The laptop rebooted, crashed or lost power: bring everything back | anyone on site (a Windows log-on is required) | Livebox first, then laptop, **log on to Windows**, wait one minute, « Poste d'expédition », tablet, then « Vérifier les appareils » cards 5 and 6 | [it-runbook.md, Procedure 15.1](it-runbook.md#procedure-151-after-a-power-cut) and [15.3](it-runbook.md#procedure-153-windows-crashed-or-rebooted-by-itself); [hardware.md, 9.2](hardware.md#92-power-on-order-after-a-power-cut-or-a-monday-morning) |
| Daily health check | anyone | « Vérifier les appareils »: cards 1, 4, 5, 6 ok; no orange band on the tablet | [it-runbook.md, Procedure 11.1](it-runbook.md#procedure-111-daily-quick-check-2-minutes-anyone) |
| Give Jay (or a new checker) a link, or take someone's access away | IT on the laptop | give: copy button on card 6, private message. Revoke: rotate that key and send the new link only to the people who keep access | [remote-access.md, Procedure B](remote-access.md#procedure-b-jays-sav-link), [7.1](remote-access.md#71-give-catherine-or-a-new-checker-the-link), [7.4](remote-access.md#74-revoke-someone-without-giving-a-new-link) |
| Reprint bag stickers (doypack labels) | packers | « Étiquettes du jour » > « Réimprimer une ancienne commande », or « Imprimer une étiquette produit » for one sticker | [operator-guide.md, Reprints and single stickers](operator-guide.md#reprints-and-single-stickers-outside-the-steps) |
| Reprint a carrier label | packers | on the tablet, with the parcel open: « Réimprimer l'étiquette transporteur » (two touches; never books a new parcel) | [operator-guide.md, 6.8](operator-guide.md#68-reprint-the-carrier-label-from-the-tablet) |
| Install a new version (Setup) | IT, after packing hours | run `CBDOO-Station-Setup <version> <name>.exe` on the laptop, SmartScreen: More info > Run anyway; reload the tablet | [it-runbook.md, Procedure 12.2](it-runbook.md#procedure-122-install) |
| Go back to the previous version | IT | run the previous Setup over it (mind [configuration.md rule 9](configuration.md#0-rules-that-bite-read-first) after a key rotation) | [it-runbook.md, Procedure 13.1](it-runbook.md#procedure-131-roll-back) |
| See which version runs | anyone on the laptop | open `http://localhost:8000/version`, read `setup` and `construit` | [it-runbook.md, Procedure 11.2](it-runbook.md#procedure-112-what-version-runs) |
| Read the logs | IT | `%LOCALAPPDATA%\CBDOO Station\logs\station-YYYY-MM-DD.log` | [it-runbook.md, section 7](it-runbook.md#7-logs) |
| Back up the bench data | IT | stop, copy `%LOCALAPPDATA%\CBDOO Station` and `Desktop\Étiquettes du jour`, restart | [it-runbook.md, Procedure 10.1](it-runbook.md#procedure-101-manual-backup-cold-copy) |
| Rotate Catherine's key (link leaked) | IT on the laptop | delete `cle_distante.txt` beside the database, restart, send the new link with « Copier le lien » | [remote-access.md, 7.2](remote-access.md#72-rotate-catherines-key-the-link-leaked-someone-left-or-as-routine) |
| A printer was renamed or replaced | IT | match the queue name the station looks for, or set the `*_imprimante` key | [hardware.md, 7.6](hardware.md#76-replacing-a-printer); [configuration.md, section 13](configuration.md#13-configuration-recipes) |
| The scanner only works when the bench window is in front, or a new scanner arrives | on site | put the scanner in USB COM mode (paper manual code « USB COM »), unplug and replug, Notepad test, bin scan with another window in front | [troubleshooting.md, SCAN-1](troubleshooting.md#scan-1-the-scanner-only-works-when-the-bench-window-is-in-front); [hardware.md, 4.3](hardware.md#43-put-the-eyoyo-ey-5500p-into-usb-com-mode-once) and [4.5](hardware.md#45-replacing-the-scanner) |
| Run « Étiquettes du jour » (the "label button" that pastes the export into the Google Sheet) | Lukas or whoever prepares the export | export from WooCommerce, then steps 1 to 5 on the page, in order | [operator-guide.md, section 4](operator-guide.md#4-preparing-an-export-étiquettes-du-jour), [The label button and the Google Sheet](operator-guide.md#the-label-button-and-the-google-sheet) |
| The pedal does nothing | on site | it must send F13 | [troubleshooting.md, PH-1](troubleshooting.md#ph-1-the-pedal-does-nothing); [hardware.md, 5.2](hardware.md#52-program-the-pedal-to-send-f13-new-pedal-or-a-pedal-that-sends-the-wrong-key) |
| Build a new Setup after a code change | developer | tests, PyInstaller, smoke test, `make_station_setup.py`, in that order | [development.md, section 6](development.md#6-build-and-release-a-setup) |
| Change the bag sticker (doypack) or planning layout | developer | `CHAMPS` in `software/cbdoo/zpl.py` (or `planning.py`), preview PNG, tests, then a Setup | [codebase.md, 9.15](codebase.md#915-change-the-doypack-sticker-layout) and [9.16](codebase.md#916-change-the-a4-planning-layout) |
| Move or rotate credentials after Saad leaves | manager + IT + developer | one checklist, one Setup at the end | [configuration.md, 12.0 checklist](configuration.md#120-at-a-glance-manager-checklist), then [section 12](configuration.md#12-what-to-rotate-or-move-after-saad-leaves) |
| Something else is wrong | anyone | quick triage, then the matching entry | [troubleshooting.md, section 2](troubleshooting.md#2-quick-triage); [section 15, what to send](troubleshooting.md#15-what-to-send-when-you-escalate) |

### Who to call now that Saad has left

- **No successor is named in any source.** The handover file `_HANDOVER/_docs/cbdoo-pipeline/HANDOVER.md`
  lists it as an open question: who receives the WooCommerce admin, Slack, Tailscale and AnyDesk
  credentials, and who becomes the on-duty contact for Michal, Lukas and Catherine. Michal decides;
  write the name and phone of that person on the card at the bench.
- **Several screens still say "Saad".** They were written before he left and change only with a new
  Setup (codebase.md, [9.1](codebase.md#91-change-a-text-the-team-sees)). Read them as "the current IT
  contact": « ... envoyez-la à Saad » and « ... prévenez Saad » on « Étiquettes du jour »
  (`software/web/etiquettes.html`), « ... si elle revient, prévenez Saad » on Catherine's page
  (`software/web/controle.html`), « ... demandez le nouveau lien à Saad » on Jay's page
  (`software/web/sav.html`, shown when his key no longer works).
- **What stops when Saad's PC goes:** the WhatsApp bridge that filled `feedback/messages.log`
  ([configuration.md, section 11](configuration.md#11-credentials-and-accounts-register), row 19), the
  20:00 sync from `cbdoo-pipeline` to `cbdoo-station`
  ([development.md, 10.2](development.md#102-the-automatic-sync-until-saad-leaves)), and the only copies of the
  newest Setups (`E:\Saad\cbdoo-pipeline\software\setups\`,
  [it-runbook.md, 13](it-runbook.md#13-rolling-back-to-an-older-setup)).

---

## Reading order per role

### Manager (Michal)

1. This page: "The station in one minute" and the two questions above.
2. [faq.md](faq.md): Q1 and Q2, then every question the team asked between 7 and 16 Oct with its answer.
3. [architecture.md, sections 1 and 2](architecture.md#2-system-context): what the system is and what it depends on.
4. [configuration.md, sections 11 and 12](configuration.md#11-credentials-and-accounts-register): every account and key, who owns it, what to move after Saad leaves. Start with the one-table checklist [12.0](configuration.md#120-at-a-glance-manager-checklist).
5. [remote-access.md, section 10](remote-access.md#10-accounts-and-owners): the remote-access accounts (Cloudflare, Tailscale, AnyDesk).
6. [google-account-move.md](google-account-move.md): the steps to move the label-button robot and the "Journal des colis" to contact@cbdoo.shop.
6. [troubleshooting.md, sections 1 to 3](troubleshooting.md#2-quick-triage) and [it-runbook.md, section 0](it-runbook.md#0-quick-reference): enough to direct someone on the phone.
7. [troubleshooting.md, section 14](troubleshooting.md#14-known-gaps-not-fixed-in-code-as-of-2026-10-16) and [it-runbook.md, section 16](it-runbook.md#16-known-risks-and-open-items): known gaps and risks (no backup, no authentication on the LAN port, personal accounts).

### Operators

**Packers and the warehouse lead (Lukas):**
1. [operator-guide.md](operator-guide.md), sections 1 to 9: the words on the screens, the day, « Étiquettes du jour », packing a parcel, end of day. Then sections 12 (messages) and 13 (never do this).
2. [troubleshooting.md, section 2](troubleshooting.md#2-quick-triage) when something blocks, then the entry it points to.
3. [hardware.md, section 0](hardware.md#0-quick-answers) and [section 9.2](hardware.md#92-power-on-order-after-a-power-cut-or-a-monday-morning): devices and power-on order.

**Catherine (remote check):** [operator-guide.md, section 10](operator-guide.md#10-catherine-the-control-page-contrôle-des-colis) and [faq.md, Q35 to Q41](faq.md#questions-from-catherine). Fixing her link is not her job: whoever is on site follows [remote-access.md, Procedure A](remote-access.md#procedure-a-catherines-link-stopped-working).

**Jay (customer service):** [operator-guide.md, section 11](operator-guide.md#11-jay-the-sav-page-and-his-changes), [faq.md, Q63 to Q65](faq.md#questions-from-jay), and the order-note rules in `docs/CONTRAT_NOTE_COMMANDE.md` (repo root `docs/`).

### IT person (on site or through AnyDesk)

1. [it-runbook.md](it-runbook.md), all of it: processes, folders, start, stop, restart, logs, database, backups, health checks, installing and rolling back Setups, recovery.
2. [hardware.md](hardware.md): every device, how it connects, how to replace it.
3. [remote-access.md](remote-access.md): Catherine's and Jay's links, the Cloudflare tunnel, Tailscale, AnyDesk.
4. [troubleshooting.md](troubleshooting.md): symptom, cause, fix.
5. [configuration.md](configuration.md): sections 0 (rules), 1 (map), 4 (files beside the database), 8 (Windows settings), 9 (settings outside the PC), 12 (rotation).

### Developer

1. This page, then [architecture.md](architecture.md) (read [section 9, invariants](architecture.md#9-invariants-read-before-changing-code) twice).
2. [codebase.md](codebase.md): every module, route, page and test, with recipes for common changes.
3. [development.md](development.md): fresh Windows PC to released Setup; rules that protect production; keeping `cbdoo-station` in step with `cbdoo-pipeline`.
4. [configuration.md](configuration.md): sections 0, 2, 3, 6, 7 and 14 (keys, private files, environment variables, flags, which repo has what).
5. [troubleshooting.md, section 14](troubleshooting.md#14-known-gaps-not-fixed-in-code-as-of-2026-10-16): what is known to be broken or missing.
6. Older notes in the repo (table below), and `git log` of `setup3/integration`: commit messages explain every change.

### AI coding agent

You were told "read the md files". Do it in this order, then follow the rules below.

1. `docs/station/README.md` (this file).
2. `docs/station/architecture.md`, especially section 9 "Invariants".
3. `docs/station/configuration.md`, section 0 "Rules that bite".
4. `docs/station/development.md`, section 1 "The rules that protect production".
5. `docs/station/codebase.md` for the module you will touch; then only the doc that matches the task (table below).

Rules (each comes from a real incident or design decision documented in the files above):

- **Branch:** production is built from `cbdoo-pipeline` `setup3/integration`. That repo's default branch `main` is 87 commits behind (8 Oct): never build from it. `cbdoo-station` `main` is a copy of the station part rebuilt from `setup3/integration` (synced to 178a45b on 16 Oct, spec included); never commit under its `software/`, `label_button/` or `docs/station/`: the next sync overwrites them (development.md, section 10). Run `git log -1 --oneline` and check that `grep -n LIEN_PUBLIC software/cbdoo/api.py` finds the constant before trusting any line number; the installed Setup is commit 1023f95 ([configuration.md, section 14](configuration.md#14-which-repo-has-which-version-of-these-settings)).
- **Secrets:** never print, write, commit or paste the content of `label_button/config.json`, `label_button/private/*`, `cle_distante.txt`, `cle_sav.txt`, or a link containing `?k=`. They are gitignored and must stay so. Name them, never quote them.
- **Customer data:** never copy names, addresses, phones or e-mails from exports (`orders-*.xlsx`), the database, the photos, the logs or `feedback/` into code, tests, docs or commits.
- **Paid actions:** `python -m cbdoo.transporteur creer` and a config with `"transporteur": true` book **real, paid** parcels. Never run or set them on a development machine.
- **Live sheet:** never use `"allow_live_sheet": true` against CBDOO's real sheet from a development machine; use a sheet whose title starts with "Copy of".
- **Bench PC:** never run the code from source there, never end `cbdoo-station.exe` in Task Manager (use `cbdoo-station.exe --redemarrer`), never test Catherine's link from the bench PC itself.
- **Shipping a change:** tests (`python -m pytest tests -q` in `software/`, `python -m pytest label_button -q` at the root, then each Node page test listed in [development.md, 4.3](development.md#43-page-tests-node-no-npm-install), for example `node software\tests\test_poste_page.js`), then `python -m PyInstaller cbdoo-station.spec --noconfirm --clean`, then `python tests/e2e_poste_exe.py` (all PASS), then `python make_station_setup.py --config ../label_button/private/config_live.json --version-a --transporteur --nom <name>`, then install after hours and check `/version`. `make_station_setup.py` never rebuilds the exe.
- **Language:** the screens are in French and the team reads French; keep page texts in French. Code comments and these docs are in English.
- **Unknowns:** when a doc says "unverified", do not present it as fact; ask the human.

Where to look by task type:

| Task type | Docs | Main code files |
|---|---|---|
| Bench behaviour (scan, ticks, photo, validation) | [architecture.md 5.3](architecture.md#53-packing-one-parcel-at-the-bench), [codebase.md 3.2](codebase.md#32-postepy-2195-lines-the-bench-state-machine) | `software/cbdoo/poste.py`, `software/web/poste.html`, `software/cbdoo/api.py` (`/poste/*`) |
| « Étiquettes du jour », the Google Sheet | [architecture.md 5.1](architecture.md#51-the-label-round--étiquettes-du-jour--version-a), [codebase.md 4](codebase.md#4-label_button) | `label_button/button.py`, `software/web/etiquettes.html`, `software/cbdoo/api.py` (`/etiquettes/*`) |
| Carrier labels | [architecture.md 5.2](architecture.md#52-the-carrier-label-never-booked-twice), [codebase.md 3.8](codebase.md#38-transporteurpy-230-lines-carrier-labels-through-the-shop-plugin) | `software/cbdoo/transporteur.py`, `software/wordpress/cbdoo-etiquettes-transporteur/` |
| Catherine's and Jay's pages, the outside door | [remote-access.md](remote-access.md), [codebase.md 3.3](codebase.md#33-distantpy-225-lines-port-8001) | `software/cbdoo/distant.py`, `software/web/controle.html`, `software/web/sav.html` |
| Start-up, watchdog, restart, logs | [it-runbook.md](it-runbook.md), [codebase.md 2](codebase.md#2-softwarerun_stationpy) | `software/run_station.py`, `software/cbdoo/logs.py` |
| A setting or a key | [configuration.md](configuration.md), [codebase.md 9.5](codebase.md#95-add-a-configuration-key) | `software/cbdoo/api.py` `_cfg_etiquettes`, `software/cbdoo-station.iss` |
| Printing | [hardware.md 7](hardware.md#7-printers), [codebase.md 3.9](codebase.md#39-zplpy-595-lines-labels-and-printing) | `software/cbdoo/zpl.py`, `software/cbdoo/planning.py` |
| Build and release | [development.md 6](development.md#6-build-and-release-a-setup) | `software/cbdoo-station.spec`, `software/make_station_setup.py`, `software/cbdoo-station.iss` |

---

## The files in this folder

| File | Answers | Main readers |
|---|---|---|
| [README.md](README.md) | this index: the station in one minute, common tasks, reading order | everyone |
| [operator-guide.md](operator-guide.md) | how to use the bench day to day, screen by screen, with the French words on the screens; Catherine's and Jay's pages | packers, Lukas, Catherine, Jay |
| [hardware.md](hardware.md) | every device (tablet, scanners, pedal, cameras, printers, network, power): how it connects, how to set it up, how to replace it | on-site staff, IT |
| [remote-access.md](remote-access.md) | Catherine's and Jay's links, the Cloudflare tunnel, the Tailscale spare, AnyDesk; how to restore, rotate and rebuild them | IT, manager |
| [it-runbook.md](it-runbook.md) | operating the bench PC: start, stop, restart, logs, database, backups, health checks, install and roll back Setups, recovery | IT |
| [troubleshooting.md](troubleshooting.md) | symptom, cause and fix for every known problem, with exact on-screen messages | everyone |
| [faq.md](faq.md) | every question Michal, Catherine, Lukas and Jay asked (7 to 16 Oct) with its answer | manager, everyone |
| [architecture.md](architecture.md) | how the system is built: processes, threads, pages, data flows, data model, external services, invariants | developers, IT, AI agents |
| [codebase.md](codebase.md) | a walk through every file: modules, routes, pages, tests, recipes for common changes | developers, AI agents |
| [development.md](development.md) | from a fresh Windows PC to a released Setup; branch model; rules that protect production | developers, AI agents |
| [configuration.md](configuration.md) | every setting, file, environment variable and flag; every credential by name, where it lives, who owns it, what to rotate | IT, developers, manager |

---

## Other documentation in the repository

Older notes written while the station was built. Useful for history and detail; where they disagree
with `docs/station/`, `docs/station/` is newer.

| Path (from the repo root) | What it is | Status |
|---|---|---|
| `docs/CONTRAT_NOTE_COMMANDE.md` | the rules for the WooCommerce order note shared by the station, Jay's CRM and the team's sheet | current; change it only with Michal, Karol and Lukas |
| `docs/EXPEDITION_SETUP_GUIDE.md` | the September setup guide (devices, printer, tablet) | partly outdated: describes the zip and `start-expedition.bat`, and Catherine on the local network |
| `docs/EXPEDITION_OPERATOR_GUIDE_FR.md` | one-page French bench guide | outdated (September flow: `start-expedition.bat`, « COLIS TERMINÉ »); use [operator-guide.md](operator-guide.md) |
| `docs/EXPEDITION_TABLE.md` | the physical bench design (zone E, positions) | design reference |
| `docs/2026-10-06_station_blockers.md` | 42 blockers found on 6 Oct | statuses not kept up to date; many were fixed later |
| `software/README.md` | quick start, layout, packaging | the status block dated 2026-09-11 is stale; the packaging section is current |
| `software/SOFTWARE_PLAN.md` | the July plan of the automated line and the station | history; the automated line was never built |
| `software/HANDOFF_2026-09-15_bench_golive.md`, `HANDOFF_2026-09-18_controle.md`, `HANDOFF_2026-09-20_controle_distant.md`, `TODO_2026-09-24_table_test.md` | session notes from go-live, Catherine's check, the remote door, the table test | history; the Tailscale part of 09-20 is now the spare link |
| `label_button/PLAN.md`, `label_button/HANDOFF_2026-09-15.md` | the label button's plan, Google service-account setup, version A | current for the Google setup steps |
| `HANDOVER.md` (repo root, on `main` of the org copies) | the handover summary of 16 Oct | snapshot |
| `docs/CBDOO_Expedition_Setup_Guide.docx`, `docs/Button Guide.docx`, `docs/CBDOO_Etiquettes_Test_Equipe.docx`, `docs/Export2_process_a_confirmer.docx`, `docs/CBDOO_Expedition_Table.docx` | Word versions sent to the team (setup guide of the zip era, the label button, the test week, the Export 2 process, the bench drawing) | only in `cbdoo-pipeline`; older than this folder |
| `docs/CBDOO_Access_Fix.docx` | **not about remote access**: physical access in the "Top Room" of the automated-line design (aisle widths, cell table) | only in `cbdoo-pipeline`; not about the bench |

**Not in GitHub** (gitignored): `feedback/` (`TRACKER.md`, the live to-do list; `messages.log` and
the WhatsApp transcripts), every built Setup `.exe` (`software/setups/`), `label_button/private/`, the
copy of bench data in `software/History/`, order exports with customer data, and `logs/` (build logs).
The offline package `_HANDOVER` holds copies (`CBDOO-LUMECAV/cbdoo-pipeline.zip` and
`_SECRETS/CBDOO-LUMECAV-SECRETS.zip`), **but it was built on 13 Oct 2026 at about 11:00** (file
dates): its `TRACKER.md` stops at row T30 and its `messages.log` at 13 Oct 10:06, and its newest Setup
is `2026.10.13.1053` (one of the four EMPTY ones). Rows T31 to T47 (including T47, the Cloudflare link),
the 14 to 16 Oct messages, the 14 Oct build logs and the Setups `13oct-complet` to `lien-cloudflare` were
only on Saad's PC (`E:\Saad\cbdoo-pipeline\`) on 16 Oct: ask for a refreshed package. The
`label_button/private/` files in the secrets zip were checked identical to the build PC's on 16 Oct.
These docs cite the newer `TRACKER.md` rows; where they say "in `_HANDOVER`", this caveat applies. The
bench data itself (`%LOCALAPPDATA%\CBDOO Station` on the bench PC) is in no package and has no backup.

---

## Words you will meet

The screens are in French. Full list: [operator-guide.md, section 1](operator-guide.md#1-words-on-the-screens-french--english).

| Term | Meaning |
|---|---|
| Poste d'expédition | the packing bench, and the desktop icon that opens the bench window on the laptop |
| Étiquettes du jour | "today's labels": the page and icon that prepare an export and print stickers, planning and carrier labels |
| Vérifier les appareils | desktop icon opening the check page: heading « Test du poste d'expédition », window title « CBDOO : test du poste » (numbered cards: devices, « 5. Adresse pour la tablette », « 6. Lien de Catherine (à distance) », printer) |
| Redémarrer le poste | desktop icon that restarts the station safely |
| bac | a bin on the shelves, one per order (A01, B32...), with a QR code |
| douchette | the barcode scanner |
| pédale | the foot pedal (sends F13) that takes the photos |
| transporteur, étiquette transporteur | carrier (Colissimo, Chronopost, GLS), carrier label |
| sachet, doypack | the product bag and its sticker |
| version A / version B | the label button pastes the export into the sheet itself (A, in production) or the team pastes by hand (B) |
| Setup | the installer `CBDOO-Station-Setup.exe`; each one has a version like `2026.10.16.1312` and a short name |
| bench PC, Lumecav laptop | the one Windows laptop that runs the station |
