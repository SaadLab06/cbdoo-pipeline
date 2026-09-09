# CBDOO — BOM Matériel (recherche vérifiée, juillet 2026)

> Méthode : 8 sous-systèmes recherchés en parallèle (web, marché FR/EU), puis chaque recommandation **contre-vérifiée par un second agent** (existence produit + prix ±40 %). Verdict : 8/8 plausibles. Prix TTC sauf mention HT ; les prix AliExpress/USD fluctuent ±30 %.

---

## Synthèse budget — le premier chiffrage du projet

| Bloc | Contenu | Fourchette |
|---|---|---:|
| **Phase 1 — postes** (prio 1) | Étiqueteuse + imprimante, 5 balances, lecteurs QR, station expédition, voyants | **~5 300 – 6 000 €** |
| **Phase 2 — le train** (prio 2) | Convoyeurs, pneumatique, poste pesée auto, portique 130 bacs | **~2 400 – 3 300 €** |
| **Logiciel** | n8n, Mosquitto, ESPHome, ZPL brut : open source | **~16 €** (2× Fully Kiosk PLUS) |
| **TOTAL ligne complète** | | **≈ 7 700 – 9 300 €** |

*À comparer au coût d'un seul poste d'étiquetage print-and-apply industriel (~23 000 €) ou d'une trieuse pondérale dynamique (inutilisable de toute façon : ±0,2 g au mieux en Chine, ±0,05-0,08 g en EMFC européen à 5 chiffres — la pesée statique 0,01 g est confirmée comme le bon choix).*

---

## 1. Étiquetage (étapes 2 + 5) — **~2 450 €**

**Recommandation : Zebra ZD421t 300 dpi Ethernet (~650 €) + DTM/Primera PL400e Pouch Labeler (1 795 € MSRP, dtm-print.eu).**

| Option | Prix | Notes |
|---|---:|---|
| ✅ Zebra ZD421t 300dpi + **PL400e** | ~2 450 € | Le PL400e est un applicateur **conçu pour sachets plats** : largeurs 81–229 mm (couvre 85/110/130), zip/euro-hole OK, 1 300 étiq./h, réglage sans outil, garantie EU 3 ans. Le pic du lundi passe en <30 min |
| Zebra ZD421t + Zonesun ZS-TB180 | ~1 600–1 950 € | Semi-auto posé-main, 20–40 pcs/min |
| Zonesun ZS-TB180PBF (margeur à friction) | ~2 600–2 800 € | Alimentation automatique par pile — **risque gousset** (double-feed), exiger test |
| ADR LAB510-COF (clé en main EU) | ~12 500–13 500 € | 4 000 sachets/h — surdimensionné ; variante print-and-apply intégré ~23 000 € |

- Le Zebra imprime les QR en ZPL natif (`^BQN`) piloté par n8n en **TCP port 9100** — intégration directe, zéro driver.
- ⚠️ Caveats : (1) envoyer des sachets échantillons des 3 formats pour test de pose **avant achat** (les 3 docs l'exigent déjà) ; (2) en mode données variables, une étiquette gâchée désynchronise le rouleau → le lecteur QR aval (déjà prévu) sert de garde-fou ; (3) 300 dpi requis si mentions légales CBD fines sur l'étiquette avant.

## 2. Balances de remplissage ×4 (étape 10) — **~600 – 1 450 €**

**Recommandation : KERN PCB 1000-2 (1200 g × 0,01 g) + adaptateur KUP-03 USB — ~290–350 €/unité, ~1 200–1 400 € les 4.**

| Option | Prix/u | Notes |
|---|---:|---|
| ✅ KERN PCB 1000-2 + KUP-03 | ~290–350 € | Protocole **KCP documenté publiquement** (commande `SIR` = flux continu + tare à distance), chaîne d'appro EU. ⚠️ La génération actuelle « IoT-Line » n'a **plus de RS-232 intégré** — le module KUP (~67–80 €) est obligatoire |
| 💡 G&G JJ1000B (test d'abord) | ~100–150 € | RS-232 **de série**, protocole dans le manuel public (gandg.de), vendeur allemand. **Acheter 1 unité test** : si le flux parse bien, la flotte à moitié prix |
| Radwag WTC 600/2000 | ~424–500 € | Stabilisation 2 s, 2×RS232+2×USB de série, protocole le mieux documenté — l'option premium |
| Ohaus Scout SPX222 + kit RS232 | ~460–570 € | Stabilisation ~1 s (la plus rapide) mais interfaces en option payante |

## 3. Balance double check (étape 17) — **~500 – 550 €**

**Recommandation : Radwag WTC 600 (600 g × 0,01 g) — 423,60 € TTC (shop.radwagfrance.fr) + découplage vibrations DIY (~70–120 €).**

- Seule balance <500 € combinant : stabilisation **2 s** (la contrainte du cycle 3–4 s), plateau 128×128 mm (le plateau mort 250×150 s'y boulonne), RS232 + USB-A + USB-B de série, flux continu ~10 lectures/s documenté (protocole CBCP), bureau France (Cholet).
- Découplage : dalle granit (chute de marbrier, 20–40 kg) sur plots sorbothane + pare-brise plexi 3 faces — **au lieu de** la plaque anti-vibration KERN YPS-05 à 882 €.
- ⚠️ Linéarité ±0,02 g ⇒ tolérance terrain réaliste ±0,03–0,05 g : attrape toute erreur de référence ou de remplissage, mais ce n'est pas du 0,01 g métrologique absolu (la classe II e=0,1 g est de toute façon la référence DGCCRF pour les préemballés).
- Pousseur : v1 recommandée **2 servos DS3218/DS3225** (~30–50 € tout compris, PWM direct ESP32) ; upgrade pneumatique (2 vérins MAL16 + électrovannes + compresseur silencieux) si l'usure apparaît. Les micro-vérins électriques sont **disqualifiés** (10–30 mm/s : cycle raté).

## 4. Lecteurs QR — **~190 – 230 €**

**Recommandation : Newland FM430 Barracuda (137,77 € chez Logiscenter.eu) au poste pesée + module GROW GM805-L (~15 €, AliExpress) sur le portique + douchette 2D filaire Tera/NETUM (~35 €) à l'expédition.**

| Option | Prix | Notes |
|---|---:|---|
| ✅ Newland FM430 (poste fixe principal) | 138–178 € | Capteur mégapixel, mode Sense (auto-trigger IR), USB virtual-COM, QR 15 mil lu de 40 à 210 mm, garantie 5 ans — 1/3 du prix du Zebra DS457 (~400–520 €) |
| ✅ GM805-L embarqué (godet portique) | 10–18 € | UART TTL 3,3/5 V **direct sur ESP32**, lit 7–50 cm, modes continu/auto-sense |
| ✅ Douchette 2D filaire | 30–45 € | Impérativement **imageur 2D** (pas laser 1D) ; filaire = pas de panne batterie le lundi |
| Datalogic Matrix 120 (industriel) | 830 €+ | Lecture au défilé sans arrêt — inutile ici, le sachet s'arrête pour la pesée |

- ⚠️ Le vrai risque est le **reflet du film brillant**, pas le décodeur : monter le lecteur à ~15° de la perpendiculaire, QR sur la zone étiquette mate, zone de silence ≥4 modules. Valider sur vos sachets réels.

## 5. Convoyeurs + pneumatique + capteurs + IO — **~700 – 1 000 €**

**Recommandation :**

| Élément | Choix | Prix |
|---|---|---:|
| Tapis 1 (tampon, plat) | VEVOR 1500×198 mm inox, vitesse 0–25 m/min (vevor.fr) | ~251 € |
| Tapis 2 (rough-top) | Vendeur Alibaba/AliExpress petit convoyeur, bande grip sur demande — VEVOR n'a pas de rough-top | ~250–350 € |
| Pneumatique complet | 2× vérins MAL16 + électrovannes 4V210-08 24V + ventouses soufflet + venturi CV-10HS (clones Airtac AliExpress) | < 80 € |
| Compresseur silencieux | IMPLOTEX 480 W, 48 dB, 9 L (⚠️ prix réel ~180–239 €, pas 140) | ~180–240 € |
| Cellules photo | E3F-DS30C4 M18 NPN réglable 10–30 cm, ×4 | ~8 €/u |
| **Cerveau IO** | **Waveshare ESP32-S3-ETH-8DI-8RO** : rail DIN, 8 entrées opto 24 V + 8 relais 10 A + RS485 + Ethernet — accepte les capteurs NPN et pilote électrovannes/tapis nativement | ~50–65 € |

- Équivalent Festo/SMC du kit pneumatique : 400 €+ — le clone Airtac suffit à cette cadence.
- ⚠️ Le variateur du VEVOR est un gradateur AC **sans entrée de commande externe** : le cadencement start/stop passe par relais/SSR (acceptable à 300/jour), ou retrofit moteur DC/stepper plus tard.

## 6. Portique de tri 130 bacs (étape 21) — **~1 300 – 2 000 € complet**

**Recommandation : construction DIY V-slot, architecture OpenBuilds ACRO mise à l'échelle 2,7 × 2,0 m.**

| Élément | Choix | Prix |
|---|---|---:|
| Mécanique XY | Rails 2040/2060 V-slot coupe custom + plaques + courroies GT2 (BulkMan 3D, à la carte — le kit ACRO s'arrête à 1500×1500) | ~300–450 € |
| Moteurs | 2× NEMA23 3 Nm + DM542T (Y, dual-X) + **1× closed-loop CL57T sur l'axe X long** (un pas perdu = toutes les commandes suivantes mal triées) | ~200–260 € |
| Contrôleur | **Elecrow 6x CNC FluidNC** (ESP32, ~49 $) : G-code en USB **et WiFi Telnet/WebSocket** → n8n résout commande → coordonnées bac → streame le déplacement | ~50 € |
| Godet | Servo DS3225 25 kg·cm + godet imprimé 3D + GM805-L embarqué | ~35 € |
| Structure | Profilé alu 4040 (Motedis/Systeal FR — >2 m = fret) | ~150–250 € |
| Bacs | 130× bacs à bec 3,5 L (~150×230×125 mm) par lots de 25–48 (Manutan/SOS Rayonnages) — pitch matrice ~207×200 mm OK | ~200–390 € |
| LED par bac | WS2812B 30 LED/m ×3 rouleaux + **ESP32 dédié sous WLED** (API REST/UDP appelée par n8n) — découplé du motion | ~60–75 € |
| Alim + chaîne câble | Mean Well LRS-350-24 + alim 5 V LED + 6 m chaîne 10×20 | ~110–130 € |

- Alternatives : kit ACRO 1515 complet (~400–650 €) comme **prototype de validation** à mi-échelle ; ou 3 modules linéaires FUYU pré-assemblés (~1 000–1 300 € la motion seule) pour gagner le temps d'assemblage.

## 7. Station expédition (étapes 24–29) — **~850 – 1 000 €**

| Élément | Choix | Prix |
|---|---|---:|
| Tablettes ×2 (remplissage + expédition) | Samsung Galaxy Tab A9+ 11" (dès ~133 € sur idealo) + coque antichoc | ~310–470 € |
| Imprimante étiquettes transporteur | Zebra GK420d **reconditionnée** 238,80 € TTC (UltraTactile.fr, garantie 1 an) — ZPL natif, rouleaux génériques 2–3 cts. *Alternative neuve : ZD220d ~175–230 € TTC, garantie 2 ans* | ~175–240 € |
| Imprimante BL A4 | Brother HL-L2400DW laser mono, recto-verso, WiFi | ~105–127 € |
| Webcam potence | Logitech C920s (UVC, zéro driver, `getUserMedia` direct) + bras articulé NEEWER C-clamp 90 cm | ~95–130 € |
| Pédale USB | PCsensor FS2007U1/FS2020U1 — HID clavier, mappée F13, mains libres | ~20–32 € |
| Douchette | (comptée section 4) | — |

- ⚠️ Vérifier le format des étiquettes transporteur sorties de n8n (Colissimo/Chronopost/GLS) : si PDF-only → impression via driver Windows du Zebra (OK mais tester le rendu 203 dpi).

## 8. Stack logicielle — **~16 € + 0 €/mois**

**Recommandation (tout open source, tout self-hosted sur le mini-PC d'atelier) :**

```
Boutique ─webhook paiement→ n8n (Docker, self-hosted, 0 €)
        Shopify: node natif 'orders/paid' · Woo: order.updated filtré status=processing
        Presta: node communautaire n8n-nodes-prestashop8 (réel, MIT, maintenu) + réconciliation par polling quotidien
n8n ─HTTP→ Service ligne Python (1 seul service Windows) :
        · Templates ZPL bruts (QR = ^BQN) → imprimantes en TCP 9100 / RAW spool
        · pyserial : 1 thread par COM (5 balances) → parse poids+flag stable
        · publie tout sur Mosquitto MQTT (listener 1883 devices + 9001 WebSocket)
Tablettes : web-app kiosk servie par le PC + Fully Kiosk Browser PLUS (7,90 €/tablette, licence perpétuelle)
        live via MQTT-over-WebSocket (MQTT.js) — pas d'APK à déployer
ESP32 : ESPHome (YAML, MQTT natif, OTA + rollback) pour les stations capteurs/relais
        Arduino/PlatformIO si logique custom · FluidNC uniquement pour le portique (G-code)
Design étiquettes : ZebraDesigner Essentials 3 (gratuit) + preview Labelary (gratuit)
        → NiceLabel (876 €/an) et BarTender (~185 €/an) : à NE PAS acheter, listés pour référence
```

- ⚠️ Caveat n°1 de toute la stack : **confirmer la plateforme e-commerce de CBDOO** — elle décide du connecteur d'entrée. (2) Le plan ZPL suppose une imprimante qui parle ZPL : Zebra/Honeywell oui, beaucoup de budget-printers AliExpress parlent TSPL → rester sur Zebra.

---

## Ordre d'achat conseillé

1. **Semaine 1** — commander : 1× G&G JJ1000B (test protocole, 150 €) + Radwag WTC 600 + Newland FM430 + GM805-L + douchette + pédale + webcam + potence + Brother + GK420d/ZD220d + 2 tablettes. *(~1 700 €, débloque étapes 10, 17 semi-auto, 24, 25, 29)*
2. **Semaine 1 aussi** — demander à DTM Print le **test de pose PL400e sur vos 3 formats** (gratuit) + devis ZD421t 300 dpi chez RAJA/Performances Diffusion.
3. **Selon test G&G** : commander la flotte balances (4× G&G ~600 € ou 4× KERN ~1 400 €).
4. **Semaine 2-3** — pneumatique + capteurs + Waveshare IO + VEVOR (~600 €), prototyper le poste 17 complet.
5. **Ensuite** — kit ACRO 1515 en prototype de tri (~500 €), puis scale 2,7×2,0 m (~1 500 €).
