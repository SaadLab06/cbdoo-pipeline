# CBDOO — Résumé exécutif : les 3 documents + le plan

*Rédigé le 18/07/2026 — pour Saad, mise à jour rapide.*

---

## 1. Ce que dit chaque document

### 📄 `Process_traitement_commandes_CBDOO_actuel.docx` — le AS-IS (comment on travaille aujourd'hui)

Le processus actuel, **100 % manuel**, photos à l'appui (19 photos) :

- **Volumes** : 50–200 commandes/jour en semaine, 10–30 le samedi. ~130 produits en stock (100–140 selon ruptures/arrivages).
- **Mix ventes** : fleurs 60 % · résines 30 % · produits annexes 10 % (huiles, gummies, accessoires — pas de doypack, pas de pesée).
- **Emballage** : doypacks en 6 formats pour 7 variations (1/4/10/20/50/100/200 g) ; les résines partent avec un papier sulfurisé anti-collage.
- **Le flux actuel** : collage hebdo des étiquettes AR avec un outil artisanal → impression des étiquettes du jour → collage manuel des étiquettes AV → pesée **une balance, un sachet à la fois** → remplissage → tri en bacs par grammage → **re-pesée de TOUS les doypacks** au double check → scellage un par un → dispatch manuel dans ~130 bacs numérotés (A11, A25…) → feuille papier d'expédition → **photo au téléphone envoyée sur un groupe Signal** avec le n° tapé à la main → enveloppe + foliopak → étiquette transporteur → comptage manuel par transporteur.

C'est la base de référence : chaque étape de ce document a son miroir dans le tableau XLSX.

### 📊 `abc_préparation_de_commande-final.xlsx` — le TABLEAU DE PILOTAGE (30 étapes)

2 feuilles :

- **« Process »** : les 30 étapes (+ options 5a/6a), chacune avec : aujourd'hui / problématique / cible / problématique de la cible / gain / à mettre en place / **priorité (1-2-3)** / **par qui** / quoi faire / infos complémentaires.
- **« Information clé »** : les contraintes cadres —
  - 3 formats seulement pour l'automatisation (95 % des volumes) ; les grands formats restent manuels *par choix de simplicité* ;
  - cadence 300+ sachets/jour, pointe lundi ~130 commandes ;
  - **3 → 2 opérateurs** ; pas de pré-production ; scelleuse conservée ; résines = même process que fleurs ;
  - **budget cible : « à compléter »** (le seul grand blanc du projet) ;
  - étapes 14-16-17-17b-17.1-18-19-21 = **chaîne de convoyage, à décider ensemble**.

**Répartition des rôles** : Karol = étiquettes, process, emplacements · Michal = machines d'étiquetage · Lucho = process terrain · **Saad (toi) = tout le convoyage, le double check, le tri automatique, l'expédition et le système** (étapes 14, 16, 17, 17b, 17.1, 18, 19, 20, 21, 22, 24, 25, 27, 29).

### 📐 `Preparation_de_commande_schemas_par_etape.pdf` — le TO-BE illustré (28 pages)

Reprend les 30 étapes **avec un schéma chacune** + une « Solution proposée » d'ingénierie. Les décisions techniques déjà arrêtées :

1. **QR = n° commande + référence**, imprimé sur l'étiquette AV, lu **sachet par sachet** à chaque poste (jamais de comptage de séquence → un sachet écarté ne décale rien).
2. **n8n** tire les commandes payées → compose la file d'impression triée variété→grammage → job direct à l'étiqueteuse.
3. **Une seule étiqueteuse-imprimante pour les 2 faces** : mode « pose seule » hebdo pour l'AR, print-and-apply en flux pour l'AV.
4. **4 balances 0,01 g en liaison série, flux continu**, voyants LED 4 couleurs (vert/orange-small-buds/rouge/jaune), tare auto au retour à 0.
5. **Pesée statique** au double check — les checkweighers dynamiques sont **écartés** (meilleur du marché ±0,08 g vs 0,01 g exigé). Pousseur 2 vérins + lèvre silicone, balance découplée des vibrations, ESP32 en pilotage.
6. **Scelleuse VEVOR existante à l'horizontale** : la bouche dépasse du tapis et passe à plat dans la fente (zip déjà fermé ⇒ soudure propre).
7. **Portique 2 axes type imprimante 3D** (~2,7 × 2,0 m) au-dessus d'une **matrice ~130 bacs** avec godet basculant + lecteur QR embarqué + LED par bac (rouge/orange/vert).
8. **Table d'expédition** : scan bac → BL imprimé + contenu à l'écran → annexes scannés un à un → l'étiquette transporteur ne sort que si tout y est → photo pédale auto-nommée → double check à distance → comptage par transporteur bloquant.

---

## 2. Ce que j'ai fait pendant ton absence (le plan)

| # | Action | Statut |
|---|---|---|
| 1 | **Install RAG-Anything** : `raganything 1.3.1` + `lightrag-hku 1.5.4` fonctionnels sur Python 3.14 | ✅ fait |
| 2 | **Backend de parsing** (docling) pour l'ingestion de documents | ⏳ install en cours (compat Python 3.14 incertaine — non bloquant, les 3 docs sont déjà lus intégralement) |
| 3 | **Lecture intégrale des 3 documents** (PDF 28 p., DOCX, XLSX 2 feuilles) | ✅ fait |
| 4 | **Recherche matériel** : 8 agents de recherche web + 8 agents de vérification (prix/existence), un par sous-système : étiqueteuse, balances, lecteurs QR, convoyeurs+pneumatique, portique de tri, poste de pesée, poste d'expédition, stack logicielle — 16/16 agents, verdicts 8/8 plausibles | ✅ → [HARDWARE_BOM.md](HARDWARE_BOM.md) |
| 5 | **Schéma détaillé de la ligne** : flux physique, flux de données, spec station par station, phasage 1-2-3, trous à combler | ✅ → [PIPELINE_SCHEMA.md](PIPELINE_SCHEMA.md) |
| 6 | **Ce résumé** | ✅ → tu le lis |
| 7 | **Page artefact** consolidée (schémas + BOM + résumé) consultable sur téléphone | ✅ lien envoyé dans le chat |

## 3. Les 3 chiffres à retenir

- **15–20 sachets/min** : cadence du poste de pesée statique (cycle 3–4 s) — largement au-dessus des 300 sachets/**jour** requis. Le goulot n'est pas la machine, c'est le remplissage humain.
- **~130 bacs** : dimensionnement du portique sur la pointe du lundi, extensible par rangées.
- **≈ 7 700 – 9 300 €** : le premier chiffrage du projet (le budget était « à compléter » dans les 3 docs) — ligne complète, matériel vérifié, dont ~5 300–6 000 € pour la Phase 1. Détail dans [HARDWARE_BOM.md](HARDWARE_BOM.md).

## 4. Décisions qu'il te reste à prendre (extraites des « à compléter »)

1. Valider le **cahier des charges étiqueteuse** et exiger la vidéo de test sur vos doypacks (avec Michal).
2. Trancher l'**évacuation NOK** au poste 17 : arrêt+reprise manuelle vs éjection dédiée.
3. Confirmer la **tête pivotante** de la scelleuse VEVOR (test à plat).
4. Choisir l'**orchestrateur/PC de pilotage** et le schéma de journalisation par sachet.
5. Valider le **budget cible** — plancher réaliste établi : ≈ 7 700–9 300 € ligne complète (voir BOM, ordre d'achat conseillé inclus).
6. Me dire quelle est la **plateforme e-commerce** (Woo/Presta/Shopify) pour verrouiller le connecteur n8n.
