# Moving the station's Google pieces to contact@cbdoo.shop

Two Google pieces of the packing station still live on Saad's personal Google accounts. This page is the
plan to move them to the CBDOO Google account **contact@cbdoo.shop** before Saad leaves. About 15 minutes
on Michal's side, plus one 10 minute call.

| Piece | What it does | Today | After the move |
|---|---|---|---|
| Label-button robot (Google service account) | Reads and writes the live preparation sheet. Its key is `label_button/private/service_account.json`, built into every Setup | Saad's personal Google Cloud project | Project "CBDOO Station" owned by contact@cbdoo.shop |
| "Journal des colis" (Apps Script web app + Drive folder with the parcel photos) | Logs every parcel and stores its photos | Saad's personal Gmail Drive | contact@cbdoo.shop's Drive |

Facts this plan relies on (checked in `software/google/journal_colis.gs` and `label_button/button.py`):
the robot only uses the Google Sheets API, so it needs no Drive space and **no billing account**. The bench
runs "version A", so the robot needs **Editor** on the live sheet. The script's `installer` function creates
the "CBDOO - Journal des colis" folder by itself. The journal URL, its token and the robot key are built
into the Setup, so **nothing changes on the bench until a new Setup is installed**: the old setup keeps
working until then.

## What Michal does (signed in as contact@cbdoo.shop)

### 1. Google Cloud project

1. Go to console.cloud.google.com.
2. Project picker at the top > **New project** > name it "CBDOO Station" > **Create**. No billing needed.
3. Open the project > **IAM & Admin** > **IAM** > **Grant access** > add **saadlabri123@gmail.com** with the role
   **Owner** (if Owner is refused, use **Editor**) > **Save**.
4. If Google says outside accounts are not allowed (usual on Google Workspace), create the robot yourself
   instead: **IAM & Admin** > **Service accounts** > **Create**, name "label-button", no role, then
   **Keys** > **Add key** > **JSON**. Send the downloaded JSON file to Saad privately (not in a chat).
   If key creation is blocked too, Saad will say which organization policy to switch off.

Saad then enables the Google Sheets API and creates the robot.

### 2. Live preparation sheet

When Saad sends the robot's address (`label-button@...iam.gserviceaccount.com`), share the sheet
"Préparation Commande - Template - Version OK" with it as **Editor**. Leave the old robot on for now.
(The product base comes in through IMPORTRANGE inside that sheet, so it needs no separate share.)

### 3. Journal des colis (Apps Script)

1. Open script.new, rename the project "CBDOO Journal des colis", then **Share** > add **saadlabri123@gmail.com** as **Editor**.
   Saad pastes the code.
2. On a 10 minute call: run the function **installer** and allow the access Google asks for. Then
   **Deploy** > **New deployment** > type **Web app**, Execute as **Me**, Who has access **Anyone** >
   **Deploy**, and send Saad the web app URL. It must be done with this login: the script runs as whoever
   deploys it, and the photos go to that person's Drive.
3. `installer` creates the folder "CBDOO - Journal des colis" (journal sheet + Photos folder) in your
   Drive. Do not create it by hand, or you get two. Share it with Lukas.

## Switch order

1. Cloud project and new robot.
2. New robot shared on the live sheet.
3. Journal deployed under contact@cbdoo.shop (with a new token).
4. Saad builds a new Setup with the new robot key and journal link; Lukas installs it
   (see "Ship a new station version" in `AGENTS.md`).
5. Check that one packed parcel appears in the new journal.
6. Michal removes the old robot from the sheet; Saad deletes his old key, project and script.

The old journal (photos up to the switch day) stays in Saad's Drive; before he leaves he shares it with
Michal so anything worth keeping can be copied. The new journal starts empty on switch day.
