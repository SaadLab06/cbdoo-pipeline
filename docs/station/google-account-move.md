# Moving the station's Google pieces to contact@cbdoo.shop

Two Google pieces of the packing station still live on my personal Google accounts (me = Saad). This page
is the plan to move them to the CBDOO Google account **contact@cbdoo.shop** before I leave. It takes about
15 minutes on your side, plus one 10 minute call with me.

| Piece | What it does | Today | After the move |
|---|---|---|---|
| Label-button robot (Google service account) | Reads and writes the live preparation sheet. Its key is `label_button/private/service_account.json`, built into every Setup | My personal Google Cloud project | Project "CBDOO Station" owned by contact@cbdoo.shop |
| "Journal des colis" (Apps Script web app + Drive folder with the parcel photos) | Logs every parcel and stores its photos | My personal Drive | contact@cbdoo.shop's Drive |

Good to know before you start (checked in `software/google/journal_colis.gs` and `label_button/button.py`):
the robot only uses the Google Sheets API, so it needs no Drive space and **no billing account**. The bench
runs "version A", so the robot needs **Editor** on the live sheet. The script's `installer` function creates
the "CBDOO - Journal des colis" folder by itself. The journal URL, its token and the robot key are built
into the Setup, so **nothing changes on the bench until a new Setup is installed**: the current setup
keeps working until then.

## What you do (signed in as contact@cbdoo.shop)

### 1. Google Cloud project

1. Go to console.cloud.google.com.
2. Project picker at the top > **New project** > name it "CBDOO Station" > **Create**. No billing needed.
3. Open the project > **IAM & Admin** > **IAM** > **Grant access** > add **saadlabri123@gmail.com** with the role
   **Owner** (if Owner is refused, use **Editor**) > **Save**.
4. If Google says outside accounts are not allowed (usual on Google Workspace), create the robot yourself
   instead: **IAM & Admin** > **Service accounts** > **Create**, name "label-button", no role, then
   **Keys** > **Add key** > **JSON**. Send me the downloaded JSON file privately (not in a chat).
   If key creation is blocked too, I'll tell you which organization policy to switch off.

Then I enable the Google Sheets API and create the robot.

### 2. Live preparation sheet

When I send you the robot's address (`label-button@...iam.gserviceaccount.com`), share the sheet
"Préparation Commande - Template - Version OK" with it as **Editor**. Leave the old robot on for now.
(The product base comes in through IMPORTRANGE inside that sheet, so it needs no separate share.)

### 3. Journal des colis (Apps Script)

1. Open script.new, rename the project "CBDOO Journal des colis", then **Share** > add
   **saadlabri123@gmail.com** as **Editor**. I'll paste the code in.
2. On a 10 minute call with me: run the function **installer** and allow the access Google asks for. Then
   **Deploy** > **New deployment** > type **Web app**, Execute as **Me**, Who has access **Anyone** >
   **Deploy**, and send me the web app URL. It has to be done with your login: the script runs as whoever
   deploys it, and the photos go to that person's Drive.
3. `installer` creates the folder "CBDOO - Journal des colis" (journal sheet + Photos folder) in your
   Drive. Don't create it by hand, or you'll end up with two. Share it with Lukas.

## Switch order

1. Cloud project and new robot.
2. New robot shared on the live sheet.
3. Journal deployed under contact@cbdoo.shop (with a new token).
4. I build a new Setup with the new robot key and journal link, and Lukas installs it
   (see "Ship a new station version" in `AGENTS.md`).
5. We check that one packed parcel shows up in the new journal.
6. You remove the old robot from the sheet, and I delete my old key, project and script.

The old journal (photos up to the switch day) stays in my Drive. Before I leave, I'll share it with you so
you can copy anything worth keeping. The new journal starts empty on switch day.
