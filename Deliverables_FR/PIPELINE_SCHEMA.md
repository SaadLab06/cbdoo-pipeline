# CBDOO — Schéma complet de la ligne de préparation de commande

> Version détaillée, consolidée depuis les 3 documents sources (DOCX process actuel, XLSX tableau process, PDF schémas par étape) + plan d'intégration.
> Périmètre automatisé : formats 1–4 g, 10 g, 20 g (95 % des volumes). Les 50/100/200 g restent manuels.
> Objectifs : 300+ sachets/jour · pointe lundi ~130 commandes · 3 → 2 opérateurs · scelleuse existante conservée · pas de pré-production.

---

## 1. Vue d'ensemble — flux physique

```mermaid
flowchart LR
    subgraph B1["BLOC 1 — Préparation doypacks"]
        E1["1. Réception bobines<br/>étiquettes AV + AR"] --> E2["2. Pose étiquettes AR<br/>(session hebdo, hors prod)"]
        E2 --> E3["3. Étagère tampon<br/>par format F1/F2/F3"]
        E3 --> E5["5. Étiqueteuse-imprimante<br/>étiquette AV + QR, à la volée"]
        E5 --> E6["6. Coupe de pile<br/>1 pile / variété"]
    end
    subgraph B2["BLOC 2 — Remplissage"]
        E7["7. Scan variété<br/>tablette : répartition"] --> E10["10. 4 balances connectées<br/>0,01 g, voyants LED"]
        E10 --> E11["11. Coupelle-verseuse<br/>impression 3D alimentaire"]
        E11 --> E12["12. Zip fermé main"]
        E12 --> E14["14. Dépose à plat sur tapis<br/>QR vers le haut"]
    end
    subgraph B3["BLOC 3 — Double check + scellage"]
        E16["16. Tapis 1 tampon<br/>+ cadenceur"] --> E17["17. Pesée statique 0,01 g<br/>+ lecture QR + verdict"]
        E17 -->|NOK| E17b["17b. Éjection bac rebut<br/>retour remplissage"]
        E17 -->|OK| E18["18. Scelleuse à bande<br/>à plat, au défilé"]
        E18 --> E19["19. Chute godet portique"]
    end
    subgraph B4["BLOC 4 — Tri + expédition"]
        E21["21. Portique 2 axes<br/>matrice ~130 bacs"] --> E22["22. Retrait bac LED verte"]
        E22 --> E24["24. Scan bac → écran<br/>+ BL imprimé + annexes"]
        E24 --> E25["25. Photo colis<br/>pédale, auto-nommée"]
        E25 --> E27["27. Double check distance"]
        E27 --> E29["29. Comptage transporteur<br/>validation tablette"]
        E29 --> E30["30. Expédition"]
    end
    E6 --> E7
    E14 --> E16
    E19 --> E21
```

---

## 2. Vue d'ensemble — flux de données (dorsale QR + n8n)

```mermaid
flowchart TD
    SHOP["Boutique en ligne<br/>(commandes payées)"] -->|"webhook paiement"| N8N["n8n<br/>orchestrateur"]
    N8N -->|"file d'impression<br/>triée variété→grammage"| PRINT["Étiqueteuse-imprimante<br/>(étape 5) — job direct"]
    PRINT -->|"QR = n° commande + réf"| QR[("QR sur chaque sachet<br/>= identité unique")]
    N8N --> DB[("Base commandes<br/>+ journal pesées")]
    QR --> S17["Poste double check (17)<br/>lecture QR → cible poids"]
    QR --> S21["Portique tri (21)<br/>lecture QR → coordonnées bac"]
    QR --> S24["Table expédition (24)<br/>scan bac → contenu attendu"]
    TAB1["Tablette remplissage (7)"] <-->|WebSocket| DB
    SCALES["4 balances série (10)"] -->|"flux continu poids"| BRIDGE["Service passerelle<br/>(pyserial → MQTT/WS)"]
    BRIDGE --> TAB1
    BRIDGE --> LED["Voyants LED par balance"]
    S17 -->|"verdict OK/NOK + log"| DB
    S21 -->|"bac x,y ↔ commande"| DB
    S24 -->|"BL + étiquette transporteur"| SHIP["Imprimantes expédition"]
    CAM["Webcam potence (25)"] -->|"photo → n° commande"| DB
    DB --> CHECK["Double check à distance (27)<br/>photo + détail attendu"]
    CHECK -->|"si erreur : notification"| TAB2["Tablette expédition"]
```

**Principe clé** : le QR (n° commande + référence) est lu **sachet par sachet** à chaque poste — jamais de comptage de séquence. Un sachet écarté en route ne décale rien.

---

## 3. Spécification détaillée par station

### Station A — Étiquetage (étapes 1–6, Bloc 1)

| Aspect | Spécification |
|---|---|
| **Mode 1 (hebdo, hors prod)** | Pose seule des étiquettes AR pré-imprimées sur piles de doypacks vierges, 15–20 min/session, sortie vers étagère tampon rangée par format F1/F2/F3 |
| **Mode 2 (en flux)** | Impression transfert thermique + pose à la volée de l'étiquette AV (variété, grammage, emplacement, puis QR en phase 2), dans l'ordre exact de la file n8n |
| **Alimentation** | Margeur haute pile, rouleaux à friction tirent le doypack du bas ; 1 pile = 1 format ; changement de format = réglage sans outil (guides + porte) |
| **Cahier des charges fournisseur** | Marche autonome haute pile · impression intégrée · connexion PC (Ethernet/USB) pilotable par jobs · multi-largeurs 85–130 mm · **vidéo de test sur nos doypacks avant achat** |
| **Encombrement** | Module 1 du train : 2,4 × 0,8 m |
| **Sortie** | Le préparateur coupe la pile par variété (séparateur imprimé ou pastille couleur entre variétés) |
| **Responsables** | Karol (étiquettes, tailles) · Michal (machine) |

### Station B — Poste de remplissage (étapes 7–15, Bloc 2)

| Aspect | Spécification |
|---|---|
| **Guidage** | Tablette en 4 écrans : ① confirmation variété au scan → ② répartition (« 5 doypacks 1 g à droite de chaque balance ») → ③ tare → ④ pesée live |
| **Balances** | 4 × 0,01 g connectées (liaison série, émission continue), extensible ; zone d'atteinte d'un opérateur immobile |
| **Voyants** | LED par balance : vert = bon poids · orange = compléter en small buds (mini-sac cousu au sac de vrac) · rouge = manque · jaune = trop. Seuils définis dans l'application, pas dans la balance |
| **Validation** | Cible atteinte (vert) puis retour balance à 0 (coupelle reposée vide) = sachet validé + re-tarage auto ; bouton TARE tablette pour les 4 d'un coup |
| **Outil** | Coupelle-verseuse : poignée à gauche, bec conique à droite, 2 tailles (1–4 g / 10–20 g), impression 3D contact alimentaire ou pelle-entonnoir inox ; poids de coupelle connu → mauvais jeu détecté automatiquement ; tige inox à bout arrondi pour débloquer |
| **Dépose** | Une seule règle : à plat sur le dos, QR vers le haut, bouche côté scelleuse, un sachet par repère (~40 cm) marqué au bord du tapis — l'espacement est fait à la dépose |
| **Journalisation** | Chaque pesée journalisée (traçabilité par sachet) |

### Station C — Double check poids + transfert (étapes 16–17.1, Bloc 3) — *spec la plus aboutie du PDF*

| Aspect | Spécification |
|---|---|
| **Périmètre** | Pesée unitaire de chaque doypack fermé (zip fermé, pas encore scellé), lecture QR → cible, verdict OK/NOK, transfert vers scellage. 3 formats mélangés dans le flux |
| **Décision ferme** | **Pesée statique, pas de checkweigher dynamique** (0,01 g exigé ; meilleur dynamique du marché ≈ ±0,08 g) |
| **Cycle** (~3–4 s, 15–20 sachets/min) | ① cadenceur libère un sachet → ② glisse sur plateau mort (jeu 5 mm/côté, aucun contact tapis pendant pesée) → ③ lecture QR, chargement cible → ④ stabilisation, lecture poids → ⑤ verdict, feu LED → ⑥ vérin Z descend la lèvre derrière le sachet, vérin X balaie 2–3 cm, Z remonte, X revient |
| **Pousseur** | 2 axes (vérin Z + vérin X), lèvre souple silicone 140 mm (le 1 g est quasi plat — une lame rigide monterait dessus) ; course X 120 mm (ou glissière courroie 300 mm) ; course Z = épaisseur 20 g à plat + 15 mm (~40–45 mm, à mesurer) |
| **Tapis 2 (sortie)** | Plus rapide, bande rough-top, calé 2–3 mm plus bas : accroche le bord avant et tire le sachet |
| **Balance** | Sur colonne et dalle indépendantes + pare-brise plexi (0,01 g ⇒ découplage vibrations + protection courants d'air) |
| **Cotes** | Plateau mort 250 × 150 mm PEHD 3 mm ; bandes ≥ 150 mm ; dimensionné sur le 20 g (empreinte 130 × 225 mm), petits formats dans l'empreinte du grand |
| **NOK / QR illisible** | Éjection pendant l'arrêt de pesée, côté dos → bac rebut → re-pesée au remplissage (retour étape 10). QR illisible suit la même sortie par défaut |
| **Interfaces** | Balance série mode émission continue (protocole documenté exigé) · lecteur QR USB-HID · cadenceur + 2 vérins + feu LED tricolore + 2 cellules photo pilotés par **ESP32** → remontée PC |
| **À compléter** | Poste amont exact · évacuation NOK (arrêt+reprise vs éjection dédiée) · cadence cible · journalisation par sachet · orchestrateur/PC de pilotage |

### Station D — Scellage (étapes 18–19)

| Aspect | Spécification |
|---|---|
| **Machine** | Scelleuse à bande VEVOR **existante**, montée à l'horizontale : la bouche du sachet dépasse du bord du tapis et passe à plat dans la fente latérale, vitesse accordée |
| **Pourquoi ça marche à plat** | Zip déjà fermé ⇒ fleurs enfermées sous le zip, la soudure (au-dessus du zip) reste propre même à plat |
| **À vérifier** | Tête pivotante horizontale/verticale sur notre modèle exact ; variante si le test à plat déçoit : redresseur à bascule gravitaire en bout de tapis + fente verticale |
| **Sortie** | Chute directe dans le godet du portique (point fixe) |

### Station E — Tri par commande : portique 2 axes (étapes 21–22)

| Aspect | Spécification |
|---|---|
| **Technologie** | Portique cartésien 2 axes au-dessus d'une matrice de bacs — mécanique d'imprimante 3D (la plus documentée qui soit), NEMA23 |
| **Emprise** | ~2,7 × 2,0 m au sol, ~130 bacs + 5 bacs XL + bac reprise, extensible par rangées (dimensionné sur la pointe du lundi) |
| **Cycle** | Sachet tombe dans le godet (point fixe sous la scelleuse) → lecture QR embarquée → le système renvoie les coordonnées du bac de SA commande → déplacement → bascule du godet |
| **Association bac↔commande** | Dynamique, à la composition de la session ; chaque bac porte son QR de position ; bac plein / commande en plusieurs fois : bacs voisins liés, allocation en points selon formats |
| **LED par bac** | rouge = sachets manquants · orange = attend du 50–100 g (complément manuel) · vert = commande complète |
| **Règle de sécurité** | Retrait des bacs verts/orange **par la bordure ouest uniquement** — matrice interdite aux mains |
| **QR illisible** | Déposé au bac reprise sans arrêter la machine → douchette + réinjection |

### Station F — Table d'expédition (étapes 20, 23–30)

| Aspect | Spécification |
|---|---|
| **Scan bac** | Au scan du QR du bac : contenu attendu à l'écran + **BL imprimé au même moment** (plus rien à préparer d'avance dans les bacs — supprime l'étape 20 actuelle) |
| **Produits annexes** | Huiles, gummies, accessoires sur étagère derrière : prélevés et scannés un à un, cochés à l'écran ; **l'étiquette transporteur ne sort que si tout y est** |
| **Photo** | Webcam fixe sur potence, cadrée une fois pour toutes ; pédale USB mains libres ; photo auto-nommée au n° de commande, archivée dans le dossier commande (remplace photo manuelle + Signal) |
| **Double check distance (Catherine)** | Photo + détail attendu côte à côte → une seule chose à vérifier : la correspondance. Si erreur : 1 clic → notification sur la tablette de préparation avec le n° de commande |
| **Comptage transporteur** | La tablette affiche le compte attendu par transporteur (GLS/Chronopost/Colissimo) ; l'opérateur compte ses piles et valide ; tout écart bloque avant le passage du transporteur |

---

## 4. Chaîne de convoyage — décision groupée

Les étapes **14, 16, 17, 17b, 17.1, 18, 19, 21** forment un seul système physique (le « train ») : tapis dépose → tapis tampon+cadenceur → poste pesée → tapis rapide → scelleuse → godet → portique. **À chiffrer et décider ensemble** (dixit les 3 docs). Un seul axe rectiligne de la dépose à la scelleuse, aucun changement d'axe.

## 5. Options non retenues (orange — « à valider »)

| Option | Idée | Pourquoi en attente |
|---|---|---|
| **5a** Ouverture auto | Ventouses (2 dessous sur trappe + 2 dessus) + jet d'air, trappe basculante, goulotte, chute bouche en haut | Gain à valider ; exiger vidéo 50 ouvertures consécutives sans échec, ou montage composants standard (ventouses soufflet, venturi, électrovannes, mini-vérins, ESP32). N'existe pas en machine autonome sur étagère |
| **6a** Carrousel de tri | Plateau tournant sous la chute, 1 bac = 1 variété, cellule IR compte les chutes, cran NEMA23 au changement de variété | Risque de sur-optimisation : beaucoup de variétés à 2–3 doypacks ⇒ allers-retours perdants |

## 6. Phasage de déploiement (d'après les priorités du tableau)

```mermaid
flowchart LR
    subgraph P1["PHASE 1 — à lancer maintenant (prio 1)"]
        direction TB
        A1["Étiqueteuse-imprimante (2+5)"]
        A2["Automatisation impression n8n + QR (4)"]
        A3["4 balances connectées + voyants (10)"]
        A4["Coupelles 3D (11) + tare auto (13)"]
        A5["Process coupe de pile (6)"]
        A6["Scan bac + BL à l'expédition (24)"]
        A7["Photo auto colis (25)"]
        A8["Comptage transporteur (29)"]
        A9["Double check : balance statique 0,01g (17)"]
    end
    subgraph P2["PHASE 2 — dépend d'une prio 1"]
        direction TB
        B1x["Tablette remplissage (7)"]
        B2x["Chaîne de convoyage complète (14,16,17b,17.1,18,19)"]
        B3x["Portique de tri 130 bacs (21,22)"]
        B4x["BL/items à la table (20) + check distance (27)"]
    end
    subgraph P3["PHASE 3 — optimisation de fin"]
        direction TB
        C1["Emplacements étagères (3, 8)"]
        C2["Ouverture doypacks (9)"]
    end
    P1 --> P2 --> P3
```

**Lecture pragmatique** : la Phase 1 est presque entièrement « poste par poste » et fonctionne **sans aucun convoyeur** (la balance à seuils du poste 17 sert telle quelle en mode semi-automatique en attendant le transfert). La Phase 2 est le « train » + le portique. La Phase 3 est du rangement.

## 7. Trous à combler (marqués « à compléter » dans les sources)

- Budget cible global — **absent des 3 documents**
- Cadence cible chiffrée du poste 17 (au-delà de « 15–20/min »)
- Poste amont exact du tapis 1 ; mode d'évacuation NOK définitif
- Journalisation par sachet : schéma de données ; choix de l'orchestrateur/PC
- Taille des bacs (étape 19/21) ; process caméra étape 6
- Modèle exact de la scelleuse VEVOR (tête pivotante ?)
- Plateforme e-commerce exacte (pour le connecteur n8n)
