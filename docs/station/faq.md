# Station FAQ

Every question that Michal (CBDOO manager), Catherine (remote parcel checker, in the Philippines), Lukas (warehouse lead, also written Lukasz) and Jay (customer service) actually asked about the "Poste d'expédition" between 7 and 16 October 2026, paraphrased, with the answer as of 2026-10-16 and links to the detailed docs.

- **Sources:** `feedback/whatsapp_2026-10-09_to_10-12/michal.txt` and `lukas.txt` (lines quoted as `michal L012`, `lukas L019`, or "context" for lines before 9 Oct), `feedback/messages.log` (from 12 Oct), `feedback/TRACKER.md` (rows T01 to T47), `feedback/whatsapp_2026-10-09_to_10-12/REPORT.md`, the git log of `cbdoo-pipeline` branch `setup3/integration`, and Saad's work sessions. `feedback/` is not in git. A copy is in the offline package `_HANDOVER/CBDOO-LUMECAV/cbdoo-pipeline.zip`, but it was frozen on 13 Oct at about 11:00 (rows T01 to T30, messages to 13 Oct 10:06): the later rows and messages cited here were only on Saad's PC on 16 Oct ([README.md](README.md#other-documentation-in-the-repository)).
- **Dates:** the day the question was asked. Times in the chats are Algeria time (UTC+1); the laptop uses France time (one hour later until 25 Oct).
- **No personal data** is copied here: no names of customers, no phone numbers, no e-mail addresses, no access links.
- The fixes named below are installed on the Lumecav laptop: Setup `2026.10.16.1312 lien-cloudflare` was installed on 16 Oct at 15:32 France time (`feedback/TRACKER.md`, Log).

Related docs: [troubleshooting.md](troubleshooting.md) (symptom, cause, fix), [operator-guide.md](operator-guide.md), [hardware.md](hardware.md), [remote-access.md](remote-access.md), [it-runbook.md](it-runbook.md), [configuration.md](configuration.md), [architecture.md](architecture.md), [codebase.md](codebase.md), [development.md](development.md), [README.md](README.md).

**Contents**

- [Michal's two handover questions (16 Oct)](#michals-two-handover-questions-16-oct)
- [Questions from Michal](#questions-from-michal)
- [Questions from Catherine](#questions-from-catherine)
- [Questions from Lukas and the packing team](#questions-from-lukas-and-the-packing-team)
- [Questions from Jay](#questions-from-jay)

---

## Michal's two handover questions (16 Oct)

### Q1 How do I connect the tablet to the computer?

**Short answer: there is no cable between them.** The tablet is only a screen. It shows the bench page that the Lumecav laptop serves over the warehouse Wi-Fi. In Fully Kiosk Browser on the tablet, the start address is the laptop's address on the local network followed by `:8000/poste`. Since the Livebox crash of 9 Oct the laptop is at `192.168.1.12`, so that is `http://192.168.1.12:8000/poste` (`feedback/TRACKER.md` T01 and Log 2026-10-12 23:10). Always read the current address on card 5 of « Vérifier les appareils » rather than trusting this number: the laptop has no fixed address yet. Everything that must be **plugged in** goes into the **laptop**, never the tablet (`software/README.md`; `docs/EXPEDITION_SETUP_GUIDE.md` section 1).

```mermaid
flowchart LR
    subgraph LAPTOP["Lumecav laptop (the server)"]
        ST["Station cbdoo-station.exe<br/>port 8000 for the tablet<br/>port 8001 for Catherine"]
        BW["Window Poste d'expedition<br/>reads scanner, pedal, cameras"]
    end
    SC["Scanner Eyoyo (USB, COM mode)"] --> LAPTOP
    PD["Foot pedal PCsensor (USB, sends F13)"] --> LAPTOP
    CA["2 cameras: parcel and label (USB)"] --> LAPTOP
    ZB["Zebra printers (bag stickers, carrier labels)"] --> LAPTOP
    TB["Tablet, Fully Kiosk<br/>http://192.168.1.12:8000/poste"] -- "Wi-Fi Livebox-29F0, no cable" --> ST
```

Why it is split this way: a browser only allows the camera on `localhost`, never on a network address, so the cameras, scanner and pedal must live on the machine that serves the page; the tablet is a display (`docs/EXPEDITION_SETUP_GUIDE.md` section 1). A scanner plugged into the tablet would do nothing on the bench page (`REPORT.md` section 6, K09).

**Every day: the tablet shows an error page or « hors ligne »**

1. Check that the laptop is on, awake and logged on, and that the desktop icon « Poste d'expédition » opens the bench on it.
2. On the laptop, double-click the desktop icon « Vérifier les appareils ». Card **5. Adresse pour la tablette** says « Sur la tablette, ouvrez : http://\<adresse>:8000/poste » (`software/web/devices.html`).
3. On the tablet, reload the page in Fully Kiosk. If the bench appears (« Scannez un bac » and the day counter at the bottom), you are done.
4. If the tablet's error page shows another address than card 5 (this is what happened on 9 Oct: the tablet opened `.11`, the laptop was `.12`): unpin Fully Kiosk with the Android PIN (the tablet is locked with Android « Épingler l'application »), open **Fully Settings › Web Content › Start URL**, type the address from card 5, reload, then pin the app again (`REPORT.md` bug 1; `software/TODO_2026-09-24_table_test.md`).
5. Change the Start URL in Fully's **settings**, not only in the address bar: an address typed in the bar is lost when the tablet restarts (`feedback/TRACKER.md` Log 2026-10-12 23:10).

**What you should see:** the bench screen « Scannez un bac », the footer with « Aujourd'hui : x / y colis » and the carriers, and no « hors ligne ». If the laptop window works but the tablet never does, see [troubleshooting.md TAB-1](troubleshooting.md#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench) and [NET-3](troubleshooting.md#net-3-firewall-or-network-profile-blocks-the-tablet) (Windows network profile must be Private for the firewall rule « CBDOO Station », TCP 8000).

**Setting up a new or reset tablet** (`software/TODO_2026-09-24_table_test.md`, option chosen on 26 Sep)

1. Connect the tablet to the warehouse Wi-Fi « Livebox-29F0 », the same network as the laptop.
2. Install **Fully Kiosk Browser, free version**. Leave every PLUS option off (they add a watermark).
3. In Fully's settings: Start URL `http://<address from card 5>:8000/poste`, fullscreen mode, keep screen on, start on boot.
4. Lock the tablet on Fully with Android « Épingler l'application » and a PIN. ("Add to home screen" does not work: Chrome wants HTTPS and the bench is plain HTTP.)
5. Open the page once and check the bench appears.

**To stop the address from changing** (the real cause of the 9 Oct outage): reserve the laptop's address in the Livebox, turn off random hardware addresses in the laptop's Wi-Fi settings, ideally use an Ethernet cable. About 15 minutes on site with the Livebox admin password (`feedback/messages.log` 2026-10-12 21:19). Step by step: [troubleshooting.md NET-1](troubleshooting.md#net-1-the-laptop-address-changed-after-a-livebox-restart). Status: "still to do on site" as of 13 Oct (T01); done since: unverified.

**Not in the docs (ask LUMECAV):** the tablet PIN, the Livebox admin password, how many tablets are in use, and whether the tablet stays on a charger. None of these is in any source file.

Devices on the laptop, models and how to set them up: [hardware.md](hardware.md).

### Q2 How do I restart Catherine's access, as Saad did on 16 Oct?

**Short answer.** Since the afternoon of 16 Oct, Catherine's link goes through a **Cloudflare tunnel** (Windows service `Cloudflared` on the laptop) to `https://controle.lume33.cloud/controle?k=<her key>`, and the station checks that link **from the internet** once a minute. The morning fix of 16 Oct (`Restart-Service Tailscale`) now only concerns the **spare** link through Tailscale Funnel (`feedback/TRACKER.md` T47; commit `1023f95`).

**What happened on 16 Oct** (`feedback/TRACKER.md` T47; session of 2026-10-16)

1. Catherine's link (then a Tailscale Funnel address) stopped working overnight. On the morning of 16 Oct the tablet footer said « Catherine ne contrôle plus depuis 19 h 40 », which means her page had asked nothing for **19 hours 40 minutes** (a duration, `software/web/poste.html` `veille()`), not "since 19:40". She saw « This site can't be reached ».
2. Through AnyDesk on the laptop, Saad found the station, port 8001 and the Tailscale login all fine, and the link opened **on the laptop**. But the link's public name no longer existed on the internet.
3. `tailscale funnel --bg 8001` changed nothing. **`Restart-Service Tailscale`** in an administrator PowerShell brought the name back within about a minute; Catherine's link worked again at about 12:30 France time (10:27 UTC in Saad's session).
4. To stop depending on that, Saad moved the CRM's domain `lume33.cloud` to Cloudflare, created the tunnel `poste-lumecav` and installed it as a Windows service on the laptop, routing `controle.lume33.cloud` to `http://127.0.0.1:8001`. Same key, new address. The CRM's own DNS records (`@` and `www`) were kept "DNS only" (grey cloud) in Cloudflare: anyone editing that zone should leave them as they are, because the CRM is reached through them (what switching them to "Proxied" would do: unverified) (`feedback/TRACKER.md` T47).
5. Commit `1023f95` (Setup `lien-cloudflare`, installed 15:32 France time) made the station test her link from outside every minute and warn on the bench.

**What to do when her link is down now** (anyone can do steps 1 to 3; steps 4 and 5 need an administrator PowerShell on the laptop, on site or through AnyDesk)

1. **Laptop on, awake, logged on, with internet?** Open `google.fr` on the laptop. Her queue and photos are only on that laptop.
2. **Open « Vérifier les appareils », card 6 « Lien de Catherine (à distance) ».**
   - « Vérifié depuis Internet : il répond. » means the link works: send her the link again with **« Copier le lien »** (go to step 6).
   - « Coupé depuis HH:MM (vu depuis Internet : …) » means it is down: read the fix line under it.
   - « Serveur injoignable. Est-il démarré ? » means the station is down: double-click « Redémarrer le poste », OK, then read card 6 again.
3. **While you fix it**, if card 6 shows a spare link, click « Copier le lien de secours » and send it to Catherine by private message.
4. **Do what the fix line says** (`software/web/devices.html`):

   | Fix line says | Do this |
   |---|---|
   | « … PowerShell en administrateur : Start-Service Cloudflared » | in an administrator PowerShell: `Start-Service Cloudflared`, then `sc.exe query Cloudflared` must say `RUNNING` |
   | « Le service Cloudflared n'est plus installé : le réinstaller depuis Cloudflare (tunnel poste-lumecav, commande « service install ») » | reinstall the connector from the Cloudflare dashboard (needs the Cloudflare account; see [remote-access.md](remote-access.md)) |
   | « Le lien arrive sur un autre poste que celui-ci : un deuxième tunnel poste-lumecav tourne ailleurs, à arrêter. » | find and stop the other machine running the tunnel |
   | « Le service Cloudflared tourne : vérifiez Internet, puis redémarrez le poste. » | check the internet, then « Redémarrer le poste »; in PowerShell `Test-NetConnection 127.0.0.1 -Port 8001` must be `True` |

5. **If you are on the spare Tailscale link and it is dead too**, do exactly what Saad did on 16 Oct, in an administrator PowerShell:

   ```powershell
   & "C:\Program Files\Tailscale\tailscale.exe" status
   Restart-Service Tailscale
   & "C:\Program Files\Tailscale\tailscale.exe" funnel status
   ```

   If `status` says "Logged out" or "NeedsLogin", run `& "C:\Program Files\Tailscale\tailscale.exe" up` and sign in with the production Tailscale account (named in `feedback/TRACKER.md` T47). If `funnel status` shows nothing, run `& "C:\Program Files\Tailscale\tailscale.exe" funnel --bg 8001`. Details: [troubleshooting.md REM-2](troubleshooting.md#rem-2-the-spare-tailscale-link-does-not-open).
6. **Confirm from outside, then tell Catherine.** About a minute after the fix, card 6 says « Vérifié depuis Internet : il répond. ». To test by hand, use a phone with Wi-Fi off, on 4G. **Never** test on the laptop: the laptop reaches itself without going through the internet, which is what made the link look fine there on 16 Oct. If the address did not change she only reloads her page; otherwise send her the link from « Copier le lien ».

**Never:** screenshot card 6, post her link in a group, or paste the Cloudflare `service install` command anywhere: the link and the command contain secrets. If the link leaked, rotate her key ([troubleshooting.md REM-6](troubleshooting.md#rem-6-catherines-link-leaked)).

Full procedure, decision tree and how the tunnel was built: [remote-access.md](remote-access.md) (Procedure A, section 5 "What Saad did on 2026-10-16"). Symptom entries: [troubleshooting.md REM-1 to REM-5](troubleshooting.md#11-remote-access-catherine-jay-anydesk).

**Code note for developers:** the outside check and the new card 6 are in commit `1023f95`, present in `france-cbdoo/cbdoo-pipeline` `setup3/integration` and in `france-cbdoo/cbdoo-station` `main` (sync commit `d3f78e2` of 16 Oct). Saad's personal copy `SaadLab06/cbdoo-station` (`ce6a035`) and `cbdoo-pipeline` `main` do not have them.

---

## Questions from Michal

### Q3 Can the automation warn us when a carrier label could not be generated, without blocking the rest? (8 Oct)

Yes, since 8 Oct (commit `0bb4dd3`, Setup `2026.10.08.1112`). At the end of the carrier step, « Étiquettes du jour » shows « ⚠️ Attention : étiquette de livraison non générée pour ces commandes » with each order and its bin, as Michal specified; the other labels are still made. Since 12 Oct every refusal is also written to `Desktop\Étiquettes du jour\transporteur_journal.csv` and the next export's step 1 lists prepared orders that still have no carrier label (commit `884eff9`). What to do with a refused order: [troubleshooting.md CAR-1](troubleshooting.md#car-1-a-carrier-label-was-refused).

### Q4 When does the "already processed" message appear, which order was it, and why was it processed again? Do they pick orders by hand? (8 Oct)

It means an order of the export was already prepared in an earlier export. On 8 Oct it was 458527: its Chronopost label failed in the 07:45 export (no street number), so unlike the others it never moved to "Terminée" in WooCommerce, stayed "En cours" and was ticked again at 10:52 (`michal.txt` context 8 Oct 11:37 to 12:07). Yes, the team selects orders by hand in WooCommerce (orders "En cours" whose « État d'export » is « - »). Since 8 Oct step 1 names each such order, the export that prepared it and its bin (commit `95f988e`); since 12 Oct it also flags those without a carrier label (commit `884eff9`). See [troubleshooting.md GS-6](troubleshooting.md#gs-6-orders-already-done-before).

### Q5 On some label photos the order number cannot be read; can Catherine check with the customer name? (8 Oct)

Yes, since 8 Oct. The first question of her checklist shows the order number with the customer's name from the sheet (commit `f9746db`).

### Q6 At step 1 nothing is exported yet, they still have to click "next", correct? (8 Oct)

Correct. Step 1 only finds the export in Téléchargements and counts it. The work starts with « Étape suivante », then the yellow « Préparer les étiquettes » on step 2: that pastes the export into the sheet, gives the orders their bins and prepares the labels. Until that click nothing is marked as done, so the team can still wait for Jay's SAV check and redo the export (`michal.txt` context 8 Oct 13:47). Steps: [operator-guide.md](operator-guide.md).

### Q7 Which bin is order N in? (8 Oct)

Type the order number in the bench window on the laptop: it answers with the bin, or opens the parcel when it can be packed (`software/cbdoo/poste.py`, `quel_bac`). « Étiquettes du jour » › « Réimprimer une ancienne commande » also has a search that shows « Commande N → bac X » with the customer's name (commit `8f7c230`).

### Q8 Were some processed orders not counted? Can you list them (for example 3 of 17 Colissimo)? (8 Oct)

The day counter only counts parcels validated with « Valider la photo ». On 8 Oct twelve orders were not validated on the bench, mostly because two red bands hid « Valider la photo » from 14:48 (fixed the same day by `2a0a11d`), bin switches without validation, and Jay's changes after the export (`REPORT.md` section 6, M24). Since 12 Oct a touch on « Aujourd'hui : x / y colis » lists exactly the orders not counted, by sack, with their stage; each sack shows « contrôlés N »; « À garder » lists parcels that must stay out of the sack (commits `2136213`, `da73b68`). See [troubleshooting.md BENCH-2](troubleshooting.md#bench-2-the-day-counter-is-lower-than-expected).

### Q9 Can I have access to the code and the infrastructure, so I can debug when Saad is off? The application does not launch. (9 Oct, again 10 and 12 Oct)

- **Code:** all repos are in the private GitHub organisation `france-cbdoo`. The newest station code is `france-cbdoo/cbdoo-pipeline`, branch `setup3/integration`; `france-cbdoo/cbdoo-station` is a copy of its station part, rebuilt from it by a nightly script until Saad leaves (`_HANDOVER` `cbdoo-station` HANDOVER section 2; [development.md, section 10](development.md#10-keeping-cbdoo-station-in-step-with-cbdoo-pipeline)). See [codebase.md](codebase.md) and [development.md](development.md).
- **The 9 Oct "does not launch":** the station ran all day; the tablet could not reach it because the laptop's address changed after a Livebox restart ([Q1](#q1-how-do-i-connect-the-tablet-to-the-computer); `REPORT.md` bug 1).
- **Infrastructure:** the station runs only on the Lumecav laptop; remote admin is AnyDesk; Catherine's link is a Cloudflare tunnel ([remote-access.md](remote-access.md), [it-runbook.md](it-runbook.md)). Credentials are in the offline `_SECRETS` package, never in the repos.

### Q10 Why did order 458679 get an "Amnesia Haze 2g" sticker? (9 Oct)

From 9 Oct the team's Google Sheet started turning Jay's CRM lines (« Ajouter N g X ») into stickers, while the station already did; the sheet's copy took the name and batch of the order's existing gift. So one bag got two stickers, one naming the wrong product (458679, 458741, 458736, 458779). Saad reproduced it from the label files the station saves at each click (`REPORT.md` bug 2; `feedback/messages.log` 2026-10-12 21:19). Fixed 12 Oct: the station drops the sheet's duplicate (commit `83dfe88`), and the rule "the station owns Jay's lines, the sheet only `KDO1:` lines" is written in `docs/CONTRAT_NOTE_COMMANDE.md`. See [troubleshooting.md BENCH-8](troubleshooting.md#bench-8-a-sticker-names-a-product-that-is-not-in-the-order).

### Q11 Please tell me before changing how the CRM writes the order note: our own gift labels depended on it. (9 Oct)

Agreed and written down in `docs/CONTRAT_NOTE_COMMANDE.md` (commit `c52462e`): who writes the WooCommerce order note, who parses which lines, and that any change to the CRM wording (Karol), the sheet's KDO or report formulas (Michal) or the station's parsing is announced first in the shared group, with an example and a go-live time, outside working hours (`feedback/TRACKER.md` T06).

### Q12 Catherine's tool was not reachable from the morning, then it came back. Why? (9 Oct)

That day the laptop lost the internet several times (about 09:59 to 10:29 France time), and a remote link cannot reach an offline laptop. At the same time the tablet could not reach the station (address change), so only 3 of 69 orders were validated and almost nothing reached her queue (`REPORT.md` section 5.1; T03). Since then the bench warns when she goes silent (« Catherine ne contrôle plus depuis … ») and, since 16 Oct, when her link is dead (« Le lien de Catherine est coupé depuis HH:MM »). See [troubleshooting.md REM-1](troubleshooting.md#rem-1-catherines-link-does-not-open) and [REM-5](troubleshooting.md#rem-5-catherine-no-longer-checking).

### Q13 Does an update on GitHub change the running station? Is GitHub deployed somewhere? Where are the logs? (12 Oct)

- **No.** GitHub only keeps the code. Production is a Setup `.exe` built from the code and installed by hand on the Lumecav laptop (`software/README.md`, Packaging; `REPORT.md` 5.7). How to build, install and roll back: [it-runbook.md](it-runbook.md), [development.md](development.md).
- **Logs** are on the laptop in `%LOCALAPPDATA%\CBDOO Station\logs\`: `station-YYYY-MM-DD.log` (one file a day, keys masked) and `evenements-YYYY-MM-DD.jsonl` (one line per « Préparer » click). The label folder `Desktop\Étiquettes du jour\` holds `journal.csv`, `impressions.csv`, `transporteur_journal.csv` and dated copies (commits `f772913`, `884eff9`). Which program runs: `http://localhost:8000/version`. See [troubleshooting.md section 2b](troubleshooting.md#2b-where-to-look-diagnostic-tools).

### Q14 Can't you reproduce the wrong labels from the logs instead of fake data? (12 Oct)

Yes, and that is what found the cause: running the project's own label code on the label files the station saved at each click reproduced every wrong sticker exactly (`REPORT.md` bug 2 and 5.10). Rule kept from that day: replay only from real files, on a **copy** of the sheet, never the live one, and mask the key in logs before sharing them (`REPORT.md` 5.10).

### Q15 The main issue is stability: if the connection breaks or the computer restarts in the middle, it should resume and not block everything. (12 Oct)

Built on 12 Oct (Setups `stabilite-12oct` and later):

- A laptop without internet is a known state: « Le PC n'a pas internet », nothing is half-done, click again later (commit `15eca10`; [troubleshooting.md NET-2](troubleshooting.md#net-2-no-internet-on-the-laptop)).
- « Étiquettes du jour » survives a restart: « Reprendre là où j'en étais » (commit `ae5c2d7`; [GS-5](troubleshooting.md#gs-5-export-already-done-after-a-restart)).
- The bench never drops a photographed parcel; earlier days' unfinished parcels stay listed for 4 days (commits `48f4a17`, `9b8df5b`; [BENCH-1](troubleshooting.md#bench-1-pas-valide-prompt-and-the-pas-valides-list)).
- « Redémarrer le poste » restarts the station without Task Manager (commit `bf8c257`; [SVC-1](troubleshooting.md#svc-1-the-station-does-not-answer)).
- Open pages reload themselves after an install (commit `d8db638`).

Still open: no keep-awake for the laptop, no backup, the Livebox reservation ([troubleshooting.md section 14](troubleshooting.md#14-known-gaps-not-fixed-in-code-as-of-2026-10-16)).

### Q16 Is there a backup if the local network breaks? (12 Oct)

- **Local network down** (the tablet cannot reach the laptop): pack on the laptop's own « Poste d'expédition » window; it needs no network (`REPORT.md` section 3, Day 0 item 3).
- **Internet down:** share a 4G phone's connection with the laptop by USB; never paste exports into the sheet by hand (`REPORT.md` section 3).
- **Manual day:** photo before the box is closed, the box stays out of the sack until Catherine answers, never paste old exports into the live sheet; afterwards record parcels sent by hand with « Parti à la main » (`REPORT.md` section 3; commit `72d5216`).

### Q17 Wouldn't it be better to have the logs on a server, so we do not depend on the Lumecav laptop? (12 Oct)

Partly done: dated daily logs, one JSON line per labels click, and every raw export kept, all readable and with keys masked (commit `f772913`, T09 SHIPPED). **Not done:** a copy off the laptop (T09: "off-laptop copy still later"). The proposal is Google Drive for desktop or a scheduled `rclone` under a CBDOO-owned account, copying `logs\`, `Étiquettes du jour\` and a nightly database backup, never the `cle_*.txt` files and never through the photo Apps Script (`REPORT.md` section 3, item 15).

### Q18 Could I plug the solution into my own cloud? (9 Oct)

Moving the station to a hosted server was judged not worth it: it drives USB printers, cameras, a COM scanner and LAN tablets, and it would add a hard internet dependency, which is exactly what failed on 9 and 12 Oct. The real need is logs and backups off the laptop ([Q17](#q17-wouldnt-it-be-better-to-have-the-logs-on-a-server-so-we-do-not-depend-on-the-lumecav-laptop-12-oct)) (`REPORT.md` section 3, "Not worth doing").

### Q19 Orders 458910 and 458922 were validated by the packer, but no photo is in Drive and Catherine never got them. (12 Oct)

They were never validated: both were photographed, then the packer scanned another bin and answered « Oui, bac X », which closed them without validation. Drive and the Google account were fine (`REPORT.md` bug 3). Since 12 Oct the bench asks « PAS VALIDÉ : Catherine ne le recevra pas » with three choices, and lists such parcels as « pas validés » (commit `48f4a17`). 458922 had left by hand: the reason « Parti à la main » was added for it (commit `72d5216`). See [troubleshooting.md PH-6](troubleshooting.md#ph-6-a-packed-parcel-is-not-in-drive-and-catherine-never-got-it).

### Q20 Can there be an "End of the day" button that tells Catherine no more orders are coming? (12 Oct, request from Lukas)

Yes, since 12 Oct: « Fin de journée » in the bench footer between two parcels. It first names what is not finished; her page then says « Fin de journée : plus aucun colis aujourd'hui (le poste a terminé à HH:MM, heure de France) ». A later validation or export reopens the day (« Journée rouverte »), and each day starts open (commit `a40c8e9`, T16). See [troubleshooting.md BENCH-10](troubleshooting.md#bench-10-end-of-day-and-day-reopened).

### Q21 Can you share the photo Drive with my own Google account instead of switching accounts? (12 Oct)

Decided on 12 Oct: no account switch; the folder "CBDOO - Journal des colis" is shared directly with Michal's Google account (T15, IN PROGRESS). Whether the share was made: unverified. The journal and its Drive belong to Saad's personal Google account and must move to a CBDOO-owned account before that account closes (`REPORT.md` 5.5; [troubleshooting.md PH-7](troubleshooting.md#ph-7-journal-not-sent-and-photos-not-in-drive)).

### Q22 Did you manage to deploy any fix? (12 Oct)

Setup `2026.10.12.2028 stabilite-12oct` was installed on 12 Oct at 22:40, then follow-ups on 13, 14 and 16 Oct (`feedback/TRACKER.md` Log). The list of every Setup, its commit and what it carries is `software/setups/versions.txt`. To know what is installed, open `http://localhost:8000/version` on the laptop ([troubleshooting.md SVC-4](troubleshooting.md#svc-4-wrong-version-after-an-install)).

### Q23 Can you explain the double gift stickers? Were you able to reproduce it? (12 Oct)

Yes, reproduced from the label files. Example 458736 (bin B24): Jay's note said « Ajouter 14 g » of a product; the station printed it correctly; the sheet also made a row from the same line but with the order's gift name and batch, so a second, wrong sticker printed. Up to Thursday 8 Oct 14:00 the sheet ignored those CRM lines; from Friday's first export it read them (`feedback/messages.log` 2026-10-12 21:19). Fix: [Q10](#q10-why-did-order-458679-get-an-amnesia-haze-2g-sticker-9-oct).

### Q24 Is there a way to make the laptop's address stable, so we are not stuck again? (12 Oct)

Yes: a fixed lease for the laptop in the Livebox, random hardware address off in the laptop's Wi-Fi settings, and ideally an Ethernet cable. After that a Livebox restart changes nothing. About 15 minutes on site with the Livebox admin password (`feedback/messages.log` 2026-10-12 21:19). Steps: [troubleshooting.md NET-1](troubleshooting.md#net-1-the-laptop-address-changed-after-a-livebox-restart).

### Q25 The system was down for Catherine at 11:30, then came back. What happened? (13 Oct)

Saad was installing a new Setup; her page was gone for a few seconds (`feedback/messages.log` 2026-10-13 11:30 to 11:31). Rule since then: install outside working hours (`feedback/TRACKER.md` Log 2026-10-13 02:20). Her open page reloads itself after an install (commit `d8db638`).

### Q26 Can the CRM have a link to the double-check photos in Drive, so the team can check a parcel's content? (13 Oct, request from Lukas)

Done in the CRM, not in the station: the CRM's « Modifier » panel shows « Photos du colis (double contrôle) » (a Drive search by order number; files are named `<order>_<bin>.jpg`) and « Toutes les photos » (the folder). Deployed by Saad on 14 Oct; the team's Google accounts need access to the folder (`feedback/TRACKER.md` T33). The CRM is documented in the `cbdoo-crm-sav` repo.

### Q27 On the two exports some product information was missing; is a formula deleted somewhere? (13 Oct)

Yes. In the sheet tab « Report - Liste etiquettes - produits », row 32 had no formula in columns H and I (name and weight), while rows 3 to 967 had it; any product landing on row 32 had no name or weight. Fix: copy H31:I31 into H32:I32. Saad did it on 14 Oct (`feedback/TRACKER.md` T34). If it happens on another row, it is the same cause and the same fix ([troubleshooting.md PRN-6](troubleshooting.md#prn-6-missing-product-information-at-preparer)).

### Q28 This message is confusing for the user. (13 Oct) Workers do not need technical messages that change nothing for them. (15 Oct)

The message meant: Jay's line got one sticker and the sheet's duplicate was removed, nothing to do. It was first reworded (commit `bb73429`), then, on Michal's second remark, these "nothing to do" notes were removed from the page and kept only in that order's `journal.csv` line (commit `958c2d2`, T35 and T44).

### Q29 Lukas asks for a way to download and print the planning. (13 Oct)

Printing already existed at step 4 (« Imprimer le planning », « Voir le planning à l'écran »). Lukas meant an **older** day's planning after the app was closed or the PC rebooted. Since 14 Oct each planning is kept beside its export: « Réimprimer une ancienne commande » offers « Réimprimer le planning » and « Voir le planning » for older exports, and step 4 prints the kept planning without internet (commits `5437ae0`, `16049c3`, T36 and T41). Only plannings printed or viewed after the 14 Oct install are kept.

### Q30 Could you fix the sheet's row 32 for me? (14 Oct)

Done on 14 Oct by Saad by hand (his AI assistant's write through the Google API was blocked by its own permission rules, so a person did it); checked afterwards through the API: every row from 3 to 967 carries the formula (`feedback/TRACKER.md` T34). The station's robot account is an Editor of the live sheet (it pastes the exports), but nobody should let a program rewrite the sheet's formulas.

### Q31 The code on GitHub was not updated since Monday. (15 Oct)

Synced on 16 Oct. In the morning `cbdoo-station` `main` was brought to the production code of that time (`ce6a035`, equal to `cbdoo-pipeline` `958c2d2`), and `setup3/integration` was pushed to `cbdoo-pipeline` (T45). In the `france-cbdoo` organisation copies, on the evening of 16 Oct, `cbdoo-pipeline` `setup3/integration` is at `178a45b` and `cbdoo-station` `main` at `d3f78e2` (synced at 15:31 UTC, `_HANDOVER/_tools/daily_org_sync.log`), both carrying the Cloudflare change `1023f95` that the laptop runs ([development.md, section 10](development.md#10-keeping-cbdoo-station-in-step-with-cbdoo-pipeline)). Until Saad leaves, a scheduled task on his PC pushes `setup*` branches and re-syncs `cbdoo-station` every evening at 20:00 (his PC's clock).

### Q32 Lukasz had an error about the Solero batch at « Préparer », and the sticker printed without a batch. (15 Oct)

The sheet's product base no longer had WeNeed | SOLERO CREAM (batch 4473), so the page asked for its batch and nobody knew it. Since 16 Oct the page pre-fills a missing batch or category from the last sticker this station printed for that product, with « … : vérifiez sur le pot. » (commit `958c2d2`, T43). Root cause, found in Saad's session of 16 Oct: the sheet's product tab imports a separate master file (tab « Base de donnée ») and keeps only the rows whose column A checkbox is ticked; Solero's checkbox had been **unticked**, the row was not deleted (TRACKER T43 still says "re-add the row"). A person with access to the master file must tick it again (the station's robot account cannot open that file); Saad asked Michal to do it on 16 Oct; done since: unverified ([troubleshooting.md PRN-6](troubleshooting.md#prn-6-missing-product-information-at-preparer)).

### Q33 Jay cannot remove a product he added by mistake in the CRM. (15 Oct)

A CRM matter, not the station: a « Retirer » action for products added through the CRM was pushed to the CRM repo on 16 Oct (commit `c3cd95a` there) but **not deployed** at that time (`feedback/TRACKER.md` T46). Deployed since: unverified. For order 459149 Jay had already corrected the order in WordPress himself (his message relayed on 15 Oct, `feedback/messages.log`). Why it matters for the bench: the station reads Jay's lines from the WooCommerce customer note and shows changes made after the export on the tablet ([troubleshooting.md BENCH-7](troubleshooting.md#bench-7-jay-changed-the-order-after-the-export); `docs/CONTRAT_NOTE_COMMANDE.md`). If a sticker or a line names a product that should not ship, the packer stops and asks. See the `cbdoo-crm-sav` docs for the CRM side.

### Q34 Should I send these messages by e-mail on Saad's days off? (15 Oct)

Saad answered: keep using WhatsApp. After his departure there is **no named on-duty contact** in any source: deciding who answers Michal, Lukas and Catherine is an open question for CBDOO (`_HANDOVER` `cbdoo-pipeline-HANDOVER.md` section 13). Until then: [troubleshooting.md](troubleshooting.md) and [it-runbook.md](it-runbook.md).

---

## Questions from Catherine

(Asked through Michal.)

### Q35 The export says "Libanais Rouge" but the system says "Lebanese Red": is that the same product? (7 Oct)

Yes. The export uses the French name from the website, the system uses the English name from the product list (`michal.txt` context 7 Oct 10:58).

### Q36 Is there a back button if I click the check button by mistake? (7 Oct)

There is no back button, but nothing is final until « Valider le colis ». If you ticked something by mistake, press « Erreur » at any step, even on the last question: all the products are listed, including those already ticked; select the right one, add a note and send it back to the packer. If the parcel is fine, carry on and validate (`michal.txt` context 7 Oct 10:58). In the red « Erreur » panel, « Annuler » closes it and leaves the checklist where it was; nothing is written (`software/HANDOFF_2026-09-18_controle.md`).

### Q37 The order number is not readable on some photos; can I check with the name? (8 Oct)

Yes: the first question shows the order number with the customer's name (commit `f9746db`).

### Q38 On a « Corrigé » parcel, the product I flagged still shows and I must tick it again to clear it. (12 Oct)

Since 12 Oct a corrected parcel shows « Vous aviez signalé : \<your note> » and tags the product you flagged « vous l'aviez signalé » on its step, its tick and the recap (commit `a40c8e9`, T17). The 12 Oct case (A06 / 458779) was itself a phantom bag from the double gift stickers, fixed by `83dfe88` ([Q10](#q10-why-did-order-458679-get-an-amnesia-haze-2g-sticker-9-oct)).

### Q39 Can a product that appears several times be one question with the total quantity, instead of "1 sur 5, 2 sur 5"? (12 Oct)

Yes, since 12 Oct: one question per product with its total, for example « 5 × FEUILLES KING SIZE SLIM CBDOO ». A gift and a bag Jay added stay separate; the bags-on-photo count question is unchanged; the packer still ticks one line per bag (commit `a40c8e9`, T18).

### Q40 My link says "This site can't be reached". (16 Oct)

See [Q2](#q2-how-do-i-restart-catherines-access-as-saad-did-on-16-oct). Her new link since 16 Oct is on `controle.lume33.cloud` with the same key; Michal or Lukas sends it from « Test du poste » card 6 with « Copier le lien ». Whether she switched her bookmark: unverified.

### Q41 How do I know there are no more parcels today?

When the team presses « Fin de journée », her page says « Fin de journée : plus aucun colis aujourd'hui (le poste a terminé à HH:MM, heure de France) » ([Q20](#q20-can-there-be-an-end-of-the-day-button-that-tells-catherine-no-more-orders-are-coming-12-oct-request-from-lukas)). (Not asked by Catherine herself: it is the answer to Lukas's request made for her.)

---

## Questions from Lukas and the packing team

### Q42 How do we do with two or three scanners? Can't we use more than one? (8 Oct)

On the expedition laptop, one scanner in USB COM mode: in automatic mode the station needs exactly one USB serial port; with several, `/version` says « plusieurs ports USB série … » and the developer must name one port (`software/cbdoo/douchette.py`). Reading two scanners at once is not built. [troubleshooting.md SCAN-5](troubleshooting.md#scan-5-two-or-more-scanners-on-one-laptop).

### Q43 Catherine's error bands should be small, top right, without the words "commande" and "bac". (8 Oct)

Done on 8 Oct: one « ⚠ N » icon top right, the list on a touch, without « bac » and « commande »; a correction keeps its problem in the orange header (commit `93c65ba`).

### Q44 If I have a problem tomorrow while Saad is off, what do I do? (8 Oct)

Then: message Saad. Now: use [troubleshooting.md](troubleshooting.md) (find what the screen says in its summary table) and [it-runbook.md](it-runbook.md). Who is the on-duty contact after Saad: not decided in any source ([Q34](#q34-should-i-send-these-messages-by-e-mail-on-saads-days-off-15-oct)).

### Q45 The internet box crashed; now the tablet shows an error. Even after restarting the tablet three times. (9 Oct)

The Livebox restart gave the laptop a new address (`.11` to `.12`) and the tablet kept opening the old one. Restarting the tablet, the laptop or the station cannot fix that; changing the tablet's Start URL does, and reserving the address in the Livebox prevents it ([Q1](#q1-how-do-i-connect-the-tablet-to-the-computer); [troubleshooting.md TAB-1](troubleshooting.md#tab-1-the-tablet-shows-an-error-page-instead-of-the-bench)). The advice given that day ("refresh and restart everything", "stop the program in Task Manager") was withdrawn (`REPORT.md` section 3, Day 0 item 3).

### Q46 After a PC restart, « Étiquettes du jour » loses where we were; can there be an option to go back? (9 Oct)

Yes, since 12 Oct: « Reprendre là où j'en étais » at opening, for an unfinished round of today; it restores the steps without preparing, printing or booking anything by itself (commit `ae5c2d7`, T07). [troubleshooting.md GS-5](troubleshooting.md#gs-5-export-already-done-after-a-restart).

### Q47 Gifts are wrong and something was sent twice. (9 Oct)

Two causes: the double gift stickers ([Q10](#q10-why-did-order-458679-get-an-amnesia-haze-2g-sticker-9-oct)) and, for 458757, a manual reprint from « Réimprimer une ancienne commande » that made one bag more (`REPORT.md` bug 7). Since 12 Oct a reprint asks first and warns « une réimpression = un sachet de plus dans le colis » (commit `884eff9`). [troubleshooting.md PRN-5](troubleshooting.md#prn-5-a-reprint-made-an-extra-bag).

### Q48 Monday 7am: "full bugged", what is wrong? (12 Oct)

The laptop had no internet from about 07:41 to 09:31 France time, right after a restart; every Google call failed and the page showed a raw « 500 » and the paste-by-hand steps (`REPORT.md` bug 4). Since 12 Oct it says « Le PC n'a pas internet » and never falls back to the hand steps (commit `15eca10`). [troubleshooting.md NET-2](troubleshooting.md#net-2-no-internet-on-the-laptop).

### Q49 Can you remove this from the list? It was done. (13 Oct)

A parcel packed and sent by hand: record it with « Parti à la main » on its line of the « pas validés » list (two touches) (commits `72d5216`, `6f13630`). [troubleshooting.md BENCH-1](troubleshooting.md#bench-1-pas-valide-prompt-and-the-pas-valides-list).

### Q50 Will this other scanner work for the expedition table? (13 Oct)

Yes: unplug the old one and plug this one into the laptop (`feedback/messages.log` 2026-10-13 09:49). A replacement must then be set to USB COM mode from its paper manual and unplugged and replugged ([troubleshooting.md SCAN-4](troubleshooting.md#scan-4-a-new-or-replaced-scanner)).

### Q51 Can « Valider la photo » be yellow? Can the instructions go under the products? Can there be a scroll bar on big orders? (13 Oct)

All done on 13 Oct: yellow « Valider la photo », instruction box under the list and above the button, a drawn scroll bar beside long lists (commit `98c850f`, T26 to T28).

### Q52 Can the photos appear faster? A low-quality preview first? (13 Oct)

A light copy (2560 px since 7 Oct, 1600 px before) is already what the tablet shows and what goes to Drive; the 4K original stays on the laptop and is only loaded when someone opens the zoom (`software/web/poste.html`, photo reducer comment; `software/cbdoo/journal.py`). Since 13 Oct every pedal press writes its timings in the day log so the slow step can be found; the measurement has not been analysed yet (T29, IN PROGRESS). [troubleshooting.md PH-5](troubleshooting.md#ph-5-photos-are-slow-to-appear-on-the-tablet).

### Q53 Can the tablet work even when the station is not the front window on the laptop, so someone can use the laptop meanwhile? (13 Oct, again 14 Oct)

Yes, since 13 and 14 Oct:

- **Pedal:** the station catches F13 from any window and sends it to the bench window (commit `98c850f`). The bench window must stay **open** (it may be behind).
- **Scanner:** in USB COM mode the station reads it directly; confirmed working on 14 Oct after scanning the paper manual's « USB COM » code and replugging (T42). The QR image made on 13 Oct was wrong; do not use it ([troubleshooting.md SCAN-6](troubleshooting.md#scan-6-the-scanner-types-a-setup-barcode-as-text)).

### Q54 The box "WeNeed" should not be clickable nor counted; and we need to touch the count again to correct it. (13 Oct)

Done on 13 Oct: a box's label is a heading over its bags (no checkbox, never counted; the count is every bag); a touch on the red « Compté X, attendu Y » asks the count again before the photo (commit `98c850f`, T31 and T32). [troubleshooting.md BENCH-3](troubleshooting.md#bench-3-red-count-mismatch-compte-x-attendu-y).

### Q55 The planning printer « IMPRIMANTE LOGISTIQUE » often shows as offline although it is on; I had to reboot the computer. (14 Oct)

Windows showed it « Par défaut, Hors connexion ». The cause was not analysed (unverified). Steps to try and what to note next time: [troubleshooting.md PRN-2](troubleshooting.md#prn-2-planning-printer-not-found-or-offline).

### Q56 How do we go back to check a parcel again when the worker is unsure? When he rescans the bin, the photo is not shown. (14 Oct)

Scan the bin again: since 14 Oct a packed parcel shows its validated photos, « Photos validées à HH:MM », for display only; « ← Retour au scan » leaves without changing anything (commit `8c65697`, T37). Before the photo, « Revoir les produits » goes back from the count to the list (commit `287ccbb`).

### Q57 Can the photos be on the tablet too, and bigger? (14 Oct)

Yes: scan the bin, or type the bin code on the laptop, to see a parcel's photos; the photo panel now fills its column, the two cameras stacked (commit `8c65697`, T38 and T39). Typing the order **number** only shows the bin.

### Q58 Can we reprint the delivery (carrier) sticker from the tablet when there is a problem? (14 Oct)

Yes: « Réimprimer l'étiquette transporteur » on an open parcel, two touches within 5 s; it reprints the existing label and never books a new one (commits `8c65697`, `c65fef8`, T40). [troubleshooting.md CAR-4](troubleshooting.md#car-4-reprinting-a-carrier-label-from-the-tablet).

### Q59 We need the planning of an older day after the app is closed or the PC rebooted, and the previous exports in general. (14 Oct)

See [Q29](#q29-lukas-asks-for-a-way-to-download-and-print-the-planning-13-oct).

### Q60 How do I check that the QR stickers work before printing all of them? (14 Oct)

These were stock-management stickers (codes like `S-0001`), a separate project waiting on Lukas's list (T20). Print one, then scan it with a phone camera: it should show the code (`feedback/messages.log` 2026-10-14 16:28). Note: the bench scanner is in USB COM mode since 14 Oct and types nothing into Notepad, so the "scan into Notepad" test only works with a scanner in keyboard mode.

### Q61 What is the login, please? (14 Oct)

That question was about the LUMECAV CRM (`lume33.cloud`), not the station. Logins are never written in these docs; they are in the offline `_SECRETS` package and the CRM's own handover.

### Q62 Can you give me AnyDesk access / can you check from AnyDesk? (12 Oct)

Saad's AnyDesk unattended access was lost when he was logged out of the paid account; Lukas granted it again from the laptop (T21). Someone on site must accept an AnyDesk request. Whose account it is: unverified. [remote-access.md](remote-access.md), [troubleshooting.md REM-7](troubleshooting.md#rem-7-remote-access-to-the-laptop-anydesk-lost).

---

## Questions from Jay

### Q63 An item was added by mistake (459149) and I cannot remove it in the CRM. (15 Oct, relayed by Michal)

See [Q33](#q33-jay-cannot-remove-a-product-he-added-by-mistake-in-the-crm-15-oct).

### Q64 How should I write a note that is only a comment, not a product change? (Saad's instruction of 8 Oct)

Write the comment after the CRM's long dash (Unicode U+2014) or ` -- `, on the same line: everything after it is never read as an order. Never start a comment with Ajouter, Échantillon, Échange or Retirer followed by a weight (`docs/CONTRAT_NOTE_COMMANDE.md`; `REPORT.md` section 6, K08).

### Q65 What does my SAV page do?

`/sav` (his own link, from « Test du poste » card 6, « Copier le lien de Jay ») has one box: Jay types the last order he checked; « Étiquettes du jour » then shows which orders of the export are not checked yet. It informs and never blocks (commit `7ba0645`). His link uses the same tunnel as Catherine's; if it stops working, follow [Q2](#q2-how-do-i-restart-catherines-access-as-saad-did-on-16-oct). (Not a question Jay asked: it is here because his page is part of the station.)
