# Le contrôle des colis depuis les Philippines

Catherine n'est plus sur le réseau de l'atelier. Ce document remplace la première version de
la journée, qui lui demandait d'installer Tailscale chez elle : c'était trop pour elle.

**Son côté, désormais : un lien. Rien d'autre, jamais.**

---

## Ce qu'il n'y a pas eu à refaire

La page de contrôle fonctionne telle quelle depuis n'importe où. Vérifié dans le code :

- le serveur écoute déjà sur `0.0.0.0` (`run_station.py`) ;
- `web/controle.html` n'a aucune adresse en dur : appels relatifs, et le temps réel se
  construit à partir de `location.origin`, donc il passe en `wss` tout seul en HTTPS.

La photo pèse 150 à 300 Ko. La distance ne change rien.

---

## Comment elle entre

Le portable du poste publie **un second port** sur Internet via Tailscale Funnel. Catherine
ouvre un lien, le met en favori, et n'y repense plus.

    https://<portable>.<tailnet>.ts.net/controle?k=<clé>

Le lien complet est affiché sur la page **« Test du poste »**, carte **6. Lien de Catherine**,
avec un bouton **Copier le lien**. Ne le recopiez pas à la main : ce lien *est* la clé.

### L'installation, une fois pour toutes, sur le portable du poste

1. Installer Tailscale, se connecter.
2. Activer HTTPS et Funnel dans la console Tailscale (la commande suivante dit quoi cliquer).
3. Lancer une seule fois :

       tailscale funnel --bg 8001

`--bg` écrit la configuration dans l'état persistant du nœud : elle survit à la fermeture du
terminal **et aux redémarrages**. Personne n'a à relancer quoi que ce soit le matin.

> Si le lien ne répond pas juste après cette première commande, redémarrez le service
> Tailscale. La config `--bg` est bien écrite localement mais n'est pas toujours annoncée au
> plan de contrôle Tailscale avant un redémarrage du démon. C'est le seul piège connu, et il
> ne se produit qu'à l'installation.

---

## Deux ports, et pourquoi

| Port | Qui | Exposé |
|---|---|---|
| 8000 | l'atelier : la tablette, le portable | réseau local, **inchangé** |
| 8001 | Catherine | `127.0.0.1` seulement, publié par Funnel, **derrière la clé** |

L'API du poste n'a **aucune authentification** : ni mot de passe, ni jeton. Sur le réseau de
l'atelier c'est sans conséquence. Publiée, elle laisserait n'importe qui valider des colis ou
piloter `/poste/*`.

Un tunnel n'expose pas « la page de contrôle », il expose **le port**, donc tout le poste. La
porte est donc sur un second port plutôt qu'un filtre sur le premier : le dehors est
*toujours* fermé, il n'y a pas de réglage qu'un soir de fatigue laisse ouvert, et la tablette
de l'atelier ne change pas d'un octet.

L'autre solution, un seul port plus « cette requête vient-elle d'un proxy ? », s'ouvre toute
seule le jour où le proxy cesse de poser l'en-tête qu'on reniflait. Rejetée pour ça.

### La clé

Tirée au sort au premier démarrage, rangée dans `cle_distante.txt` **à côté de la base**, pas
dans `Program Files` : une mise à jour remplace le programme et laisse les données, donc le
favori de Catherine survit aux versions.

Elle ouvre le lien une fois, un cookie est posé pour un an, et l'adresse marche ensuite sans
la clé dans la barre.

**La faire tourner** (le jour où le lien fuite) : supprimer `cle_distante.txt`, redémarrer le
poste, renvoyer le nouveau lien. L'ancien cesse de fonctionner immédiatement.

**Ce qu'elle ouvre** (depuis le 2026-10-13, `pour_controle` dans `cbdoo/distant.py`) : sa page et
rien d'autre. `/controle` et ses appels, `/zoom.js`, les photos du poste, `/ws` et `/version` (sa
page la lit toutes les 30 s et se recharge seule après un nouveau Setup ; lecture seule, aucune clé
dedans). Tout le reste (`/poste/*`, `/etiquettes/*`, `/transporteur/*`, `/lien`, `/sav`...) répond
403 sur le port 8001, même avec sa clé. Avant, sa clé ouvrait tout le poste : qui tenait son lien pouvait
supprimer un colis emballé, réserver une étiquette transporteur ou lire la clé de Jay sur `/lien`.
La clé de Jay (`cle_sav.txt`) n'ouvre toujours que `/sav`. Le port 8000 ne change pas.

---

## Ce qui a changé dans le code

| Fichier | Quoi |
|---|---|
| `cbdoo/distant.py` | **neuf** : la clé, et la porte ASGI (HTTP + WebSocket + lifespan) |
| `run_station.py` | `porte_distante()` : le second serveur, loopback, dans un fil |
| `cbdoo/api.py` | `/lien` assemble le lien complet ; `/net` redevient ce qu'il était |
| `web/devices.html` | carte 6 « Lien de Catherine » + bouton Copier ; imprimante passe en 7 |
| `tests/test_distant.py` | **neuf** : 13 tests (la porte, et la lecture de l'état Tailscale) |

### Vérifications

`pytest software/tests` : **291 passent** (278 avant la journée, 13 neufs).

Et sur un serveur réellement démarré, pas seulement en test :

| Essai | Résultat |
|---|---|
| 8000 sans clé (l'atelier) | 200, le poste est intact |
| 8001 sans clé | 403 |
| 8001 mauvaise clé | 403 |
| 8001 bonne clé | 200 + `Set-Cookie` posé |
| 8001 `/poste/etat` sans clé | 403, le poste est gardé lui aussi |
| 8001 `/photos/...` sans clé | 403 |
| 8001 depuis l'IP du réseau local | connexion refusée : loopback seulement |
| démarrage de l'application | **une seule fois**, la porte avale le second lifespan |
| **depuis l'Internet public**, sans clé | 403 sur `/controle`, `/poste/etat` et `/photos` |
| **depuis l'Internet public**, avec la clé | 200, la vraie page, certificat TLS valide |
| une clé révoquée, depuis l'Internet public | 403 immédiatement |

Ce dernier point compte : sans lui le fil du journal tournerait deux fois et chaque colis
partirait deux fois chez Google.

---

## Ce qui n'est pas vérifié

- **La persistance après redémarrage n'a pas été observée.** Tailscale documente que
  `funnel --bg` reprend tout seul au démarrage ; le service n'a pas pu être redémarré sans
  droits administrateur pour le confirmer. À vérifier une fois sur le portable du poste :
  redémarrez-le, puis rouvrez le lien. Si c'est le seul essai que vous faites, faites
  celui-là.
- **Rien n'a encore tourné sur le portable du poste en France.** Tout ce qui précède a été
  prouvé sur la machine de Saad. Le portable du poste aura **son propre lien**, différent.
- **Catherine n'a jamais ouvert la page.**
- **Le portable doit être allumé et non endormi** pendant qu'elle travaille : sa file et les
  photos sont sur son disque. Endormi, son lien n'affiche rien et rien ne se répare à
  distance. À régler dans les options d'alimentation avant le premier vrai jour.
- La page de contrôle est **en français**. Si Catherine ne lit pas le français, l'accès ne
  résout pas son problème, et c'est un autre chantier.

## Les deux gestes qui restent

1. **Console Tailscale, sur le portable du poste : « Disable key expiry ».** Les clés de nœud
   expirent par défaut au bout de six mois. Sans ce clic, le lien de Catherine s'arrête un
   matin sans que personne ne fasse le rapprochement. C'est le seul réglage qui transforme
   « à refaire deux fois par an » en « une fois pour toutes ».
2. **Refaire l'installation sur le portable du poste** (Tailscale, funnel, nouvel exe), puis
   relever *son* lien sur la page « Test du poste ».

## Une règle

**Ne prenez jamais la carte 6 en capture d'écran.** Ce lien *est* le mot de passe. Le
2026-09-20 une capture a brûlé une clé : elle a été changée en supprimant
`cle_distante.txt` et en relançant le poste, et l'ancienne a été refusée dans la seconde.
C'est aussi la procédure le jour où le lien fuite.
