# Poste d'expédition, version 2026.09.18 : le contrôle des colis

Deux choses dans cette version : une correction qui compte pour la vraie journée d'essai, et
la deuxième station que Lukas a dessinée.

---

## 1. La correction : 3-4 exports par jour

**Ce qui n'allait pas.** Le poste n'acceptait que les bacs de sa **dernière** lecture de la
feuille. L'équipe exporte 3 ou 4 fois par jour et chaque export ne contient que les **nouvelles**
commandes (Lukas, 2026-09-18). Donc un colis du matin pas encore emballé **cessait d'être
scannable** dès que l'export de l'après-midi arrivait. Reproduit avant correction.

**Ce qui change.** La colonne `lot` de `poste_commandes` contient maintenant le **jour**
(`date.toordinal()`) et non plus un numéro de lecture. Une commande reste scannable jusqu'à ce
qu'elle soit terminée ou que le jour change ; celles de la veille disparaissent toutes seules et
un bac peut resservir le lendemain pour une autre commande.

**Pas de migration** : même colonne INTEGER, sens différent. Rien à faire sur une base existante.
Test : `test_an_order_survives_the_next_export_and_dies_with_the_day`.

Le fait que le **premier bac (B3) avance** entre deux exports est une bonne chose : les commandes
de l'après-midi prennent des bacs neufs et ne tombent pas sur les colis du matin.

---

## 2. Le contrôle des colis (l'écran de Catherine)

D'après `html/controle-des-colis-checklist-7.html`. Son ordinateur, même réseau :
**http://<ip-du-portable>:8000/controle** (l'adresse est affichée sur la page « Test du poste »).

### Le parcours
1. Le préparateur valide un colis → le colis entre dans la file de Catherine, avec sa photo.
2. Elle répond à **une question à la fois** : la commande, le transporteur, le nombre de produits,
   puis **un pas par produit** (le même produit plusieurs fois = un seul pas, « 5 × NOM », à la
   demande de Catherine le 2026-10-12 ; un cadeau reste à part).
3. À la fin : récapitulatif de tout ce qui a été vu, puis **Valider le colis**.
4. **Erreur** à n'importe quel moment : elle coche les produits en cause, ajoute une note si elle
   veut, et envoie. Le produit sur lequel elle était est pré-coché.
5. Le colis part **en bande rouge sur la tablette**. Le préparateur la touche, reprend une photo,
   valide : le colis **repasse en premier** dans la file de Catherine, marqué « Corrigé », avec sa
   note (« Vous aviez signalé : … ») et le produit qu'elle avait coché marqué « vous l'aviez signalé ».
6. **Fin de journée** (bouton du poste, entre deux colis) : sa page dit « plus aucun colis
   aujourd'hui ». Un colis validé ensuite, ou un nouvel export, rouvre la journée (le poste dit
   « Journée rouverte ») ; le lendemain repart ouvert. Si sa page ne demande plus rien par son lien
   (le port 8001) depuis 10 min alors que des colis l'attendent, le poste l'affiche (« Catherine ne
   contrôle plus depuis … »).

### Ce que ça écrit
Les deux colonnes existaient déjà dans le journal : **`Contrôle`** (OK / Erreur) et
**`Note d'erreur`**. La même ligne est mise à jour, jamais dupliquée (clé `ref`). Un colis renvoyé
après correction n'efface pas le verdict précédent tant que Catherine n'a pas répondu à nouveau.

### Les décisions prises (les « à définir » du dessin)
Elles sont à confirmer par Lukas ; rien n'empêche de les changer.
- **« en ligne »** : vert quand la page parle au poste, rouge sinon, avec un bandeau qui dit que la
  page réessaie seule. Elle se rafraîchit toute seule (WebSocket, et toutes les 5 s en secours).
- **Annuler** (panneau rouge) : ferme le panneau et **laisse la checklist où elle était**. Rien
  n'est écrit, se tromper de bouton ne coûte rien.
- **Le colis en correction** : son bac a été libéré à la première validation, donc l'écran n'affiche
  **pas de bac**, seulement « en correction (bac libéré) ». Les cases produits sont en lecture
  seule : une correction est **une nouvelle photo**, pas un nouveau comptage.
- **Un colis corrigé repasse toute la checklist** depuis le début, pas seulement le pas raté. La
  photo a changé, donc tout est à revoir.

### Garde-fous
- Une **erreur vide** au récapitulatif est refusée : il faut au moins un produit coché ou une note.
- **Un clic à la fois** : deux clics rapides sur « Valider » ne valident pas deux colis.
- **Corriger pendant un colis ouvert** est refusé (« Terminez le colis en cours »).
- Pendant que le panneau rouge est ouvert, la checklist est figée et la page ne se rafraîchit pas
  sous ses doigts.
- Le curseur de la checklist est **en mémoire** : un redémarrage la fait recommencer le même colis,
  rien n'est perdu, rien n'est écrit avant qu'elle réponde.

---

## Ce qui est livré

| Fichier | Quoi |
|---|---|
| `software/CBDOO-Station-Setup.exe` | l'installeur, version **2026.09.18.1702**, feuille **live** |
| `label_button/private/journal_colis_A_COLLER.gs` | le script à recoller (jeton réel dedans) |

**Deux gestes pour Saad :**
1. Installer l'exe sur le portable du poste (par-dessus l'ancien, les données sont gardées).
2. Recoller `journal_colis_A_COLLER.gs` dans Apps Script, puis **Déployer > Gérer les déploiements
   > modifier > Nouvelle version** (même URL). Sinon la colonne `Contrôle` reste vide : le
   déploiement ne relance aucun code, c'est le premier colis qui applique le changement.

## Vérifications

- `pytest software/tests` : **278 passent** (dont `test_controle.py`, 12 tests neufs).
- `node software/tests/test_journal_gs.js` : ALL PASS, y compris l'écriture du verdict.
- `python software/tests/e2e_poste_exe.py` : ALL PASS sur **l'exe construit**, y compris que la
  page de contrôle est bien embarquée dedans.

Le smoke test tourne sur la **copie** de Saad, jamais sur la feuille du client.

## Ce qui n'est pas couvert

- La page `/check` (l'ancienne version du contrôle, branchée sur la simulation de ligne) existe
  encore. La page « Test du poste » envoie maintenant Catherine vers `/controle`. `/check` pourra
  être retirée quand elle ne servira plus à personne.
- Aucun essai à deux machines réelles : tout a été vérifié sur une seule (mêmes routes HTTP).
- Le label transporteur à l'impression reste v1 : rien ne s'imprime tant que le snippet
  WordPress n'est pas en place.
