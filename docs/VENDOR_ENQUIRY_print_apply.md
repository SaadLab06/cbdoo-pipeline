# Block 1 print-and-apply — buying strategy and enquiries

Budget ceiling: **~EUR 5,000-6,000** (HARDWARE_BOM_EN.md Phase 1).
Requirement: **print-on-demand**. No pre-printed rolls. Must mount over a belt.

---

## Decision summary

| Route | Verdict | Why |
|---|---|---|
| New cab HERMES Q4 + applicator | **OUT** | USD 7,502 printer + USD 2,189 applicator = ~USD 9,700 US list, before French margin, freight and install. ~2x the budget. |
| New HERMA PA4 | **OUT** | Same class, same band. Also a 740 x 760 mm pedestal system built for cartons. |
| Chinese print-and-apply | **OUT** | Shanghai SKILT "Automatic Flat Pouch Print and Apply" is **USD 9,900** — MORE than cab. They fit the same Novexx/Zebra print engine, so they inherit the same cost. No CE stated. No saving, extra risk. |
| **Used European** | **TARGET** | Real machines in budget. See below. |

The Chinese route was worth checking and it is genuinely dead: the print
engine is the cost, and everybody buys the same one.

---

## The target machine

**Weber / Bluhm Legi-Air 4050**, fitted with a **Zebra ZE500-4, 300 dpi**.

Live listing found on Machineseeker:
> Bluhm Weber Legi-Air 4050, year 2017, condition "excellent (used)"
> **EUR 2,900 + VAT, negotiable**
> FCA Oradea, Romania — "more pieces in stock"

Why this machine:

- **Label range 10 x 5 mm to 173 x 350 mm.** Our 50 x 70 mm sits mid-range.
- **Zebra ZE500-4 = 300 dpi + ZPL/ZPLII + internal 10/100 Ethernet print
  server.** That is raw ZPL on TCP port 9100 — **`cbdoo/zpl.py` works
  unchanged**, exactly the path already in SOFTWARE_PLAN.md. This is the same
  integration we planned for the ZD421t, on a machine that actually applies
  the label.
- **Modular**: separate unwinder, rewinder, applicator module, printer module.
  A failed module is replaced, not the machine.
- **Over 1,500 applicator variants** exist for this frame, including roll-on
  and wipe types — so a pouch-friendly applicator is obtainable.
- Up to 210 labels/min. We need ~25/min. Enormous headroom, which on a used
  machine means it will never be worked hard.
- Bluhm Weber is a live German company. Parts and service still exist.
- At EUR 2,900 + VAT there is ~EUR 2,000-3,000 left inside the budget for the
  conveyor, the sensor, freight and a service check.

### The one real risk

The 4050's **standard applicator is tamp-blow — designed for cartons.** The
used unit will come with whatever applicator its previous owner needed, and
that is probably wrong for a limp 5 g pouch. A replacement applicator module
is a real cost and must be priced before committing. Questions U6 and U7 exist
for exactly this.

Do not buy this machine before that question is answered.

### Also worth hunting

- **cab Hermes A4L / A4L-300** — several used units listed. Predecessor to the
  Hermes Q, cab still supports it, and cab Technologies France is in
  Niedermodern for parts.
- **Novexx / Avery ALX 73x, ALX 92x** — Novexx publishes **French manuals**
  for both, so French installed base and French service.
- **Zebra ZE500-4 sold separately** — one listed "like new" out of a Legi-Air
  4050 LH. Useful as a spare, or to re-engine a cheaper frame.

### Where to hunt

- Machineseeker / Maschinensucher — https://www.machineseeker.com/mss/labeler
- Exapro (French marketplace) — https://www.exapro.com/packaging-conditioning-labellers-c167/
- Surplex, Kitmondo, Machinio
- Ask **Bluhm Weber France** and **cab Technologies France** directly whether
  they have trade-ins or refurbished stock. Manufacturers often hold used
  units they never list.

---

# MESSAGE — used machine enquiry

Adapt the greeting per seller. Send to every listing that matches, same day —
used stock moves fast and there is no reserving it.

**Objet :** Legi-Air 4050 d'occasion — questions techniques avant achat

Bonjour,

Je suis intéressé par votre [MACHINE, ANNÉE, RÉFÉRENCE ANNONCE].

Nous montons une petite ligne qui étiquette des **doypacks vides et à plat**
avant remplissage : sachet souple d'environ 5 à 10 g, posé à plat sur un
tapis, étiquette de face de **50 x 70 mm** avec données variables sur chaque
étiquette, cadence d'environ 1000 à 1500 sachets/heure. Nos données
d'impression sortent de notre propre logiciel en **ZPL natif**, envoyé en
socket TCP brut sur le **port 9100**.

Avant de me déplacer ou de payer, j'ai besoin de réponses précises sur les
points suivants. Une machine incomplète ou dont le module d'impression n'a pas
sa carte réseau ne nous sert à rien.

## U1. Qu'y a-t-il exactement dans la machine ?

Merci de lister ce qui est **physiquement présent** : dérouleur motorisé,
enrouleur de liner, module d'impression, module applicateur, armoire de
commande, colonne lumineuse, capteur produit, support/potence, notice.
La machine est-elle **complète et fonctionnelle**, ou a-t-elle été
partiellement démontée / prélevée pour pièces ?

## U2. Le module d'impression — point critique

- Quelle marque et quel modèle exact (Zebra ZE500-4, SATO, cab, Datamax) ?
- Quelle **résolution** : 203 ou 300 dpi ? Il nous faut **300 dpi**.
- **La carte réseau Ethernet est-elle installée ?** Sans le serveur
  d'impression interne, nous ne pouvons pas envoyer de ZPL sur le port 9100 et
  la machine ne nous convient pas.
- Quelle version de firmware ?
- **État de la tête d'impression** : nombre de mètres/heures si connu, y a-t-il
  des pixels morts ? Merci d'envoyer **une étiquette test imprimée**,
  photographiée à plat, comportant du texte fin et un **QR code**.

## U3. L'applicateur

- Quel type est monté : **tamponnage (tamp-blow), soufflage, ou rouleau /
  roll-on** ?
- Quelle course, et quelle taille de patin (tampon) ?
- Le patin est-il d'origine et en bon état ? Photo du patin, s'il vous plaît.

## U4. Historique et état

- Année, heures de fonctionnement, nombre d'étiquettes posées si le compteur
  est lisible.
- Que faisait-elle avant — quel produit, quel format d'étiquette ?
- Pourquoi est-elle vendue ?
- A-t-elle été entretenue, par qui, et avez-vous les rapports ?

## U5. Preuve de fonctionnement

Pouvez-vous m'envoyer une **vidéo de la machine sous tension et sous air**,
imprimant et posant une étiquette, en un seul plan continu ? C'est la seule
preuve qui compte. Une machine d'occasion vendue "en état de marche" sans
vidéo, je ne l'achète pas.

Puis-je venir la voir fonctionner avant paiement ?

## U6. Notre application — soyez franc

Notre produit est un **sachet souple vide de 5 à 10 g**, pas un carton. Un
applicateur à soufflage risque de déplacer le sachet, et un tamponnage sans
plaque d'appui risque de le plisser.

- D'après ce que vous connaissez de cette machine, l'applicateur monté
  convient-il à ce type de produit ?
- Si non, savez-vous quel module applicateur il faudrait, et est-il
  interchangeable sur ce châssis ?

## U7. Pièces et support

- Bluhm Weber [ou cab / Novexx] fournit-il encore les pièces pour ce modèle et
  cette année ?
- Avez-vous les **notices et schémas électriques/pneumatiques** ?
- Y a-t-il des **consommables propriétaires**, ou rouleaux et rubans standard ?

## U8. Conformité

- Marquage **CE** et déclaration de conformité présents ?
- Arrêt d'urgence et protections en place ?
- Tension : **230 V 50 Hz** ? Pression d'air requise et consommation ?

## U9. Transport et paiement

- L'annonce indique **FCA [VILLE]** : nous organisons donc l'enlèvement.
  Quel est le poids, l'encombrement, et la machine est-elle palettisée /
  emballée pour la route ?
- Délai de disponibilité ?
- Conditions de paiement, et acceptez-vous une **inspection avant paiement
  final** ?
- Facture avec TVA intracommunautaire ?

Cordialement,
[nom] — CBDOO

---

## En parallèle — les constructeurs

Envoyez la même semaine, une question courte :

> Bonjour,
>
> Nous cherchons un système print & apply d'occasion ou reconditionné pour
> étiqueter des doypacks vides et à plat (étiquette 50 x 70 mm, ~1500/h,
> données variables en ZPL, tête montée au-dessus d'un tapis existant).
>
> Disposez-vous de machines de **reprise, de démonstration ou reconditionnées**
> ? Notre budget est de l'ordre de 5 000 EUR pour la tête d'impression-pose.
>
> Si oui, merci de m'indiquer le modèle, l'année, le module d'impression monté
> (résolution et présence de la carte Ethernet), le type d'applicateur, et le
> prix.

- **Bluhm Weber France**
- **cab Technologies France** — Niedermodern, +33 3 88 72 25 01
- **HERMA France** — Beinheim, +33 3 88 05 05 80
- **Novexx France**

---

## Règle d'achat

Ne payez rien avant d'avoir : la **vidéo** (U5), l'**étiquette test avec QR**
(U2), et la confirmation écrite que la **carte Ethernet est montée** (U2).

Ces trois éléments coûtent zéro au vendeur. Un vendeur qui refuse les trois
vend une machine qui ne marche pas.
