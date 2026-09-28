> RECONSTRUCTED FROM CLAUDE CODE SESSION LOGS, NOT THE ORIGINAL FILE. The original `PROCESS CBDOO.docx` (465.1 kB, WhatsApp Desktop, formerly C:\Users\LENOVO\Downloads) could not be found on disk. Text source: tool_result of session dc75dfa3-627c-4a03-af6f-ee22e67a5b93 (2026-09-14 11:49 UTC), cross-checked against session 81992847-ea10-484f-bfa7-1d7ff41f9171 (2026-09-11 19:56 UTC). Paragraph text is verbatim (all w:t runs of word/document.xml, XML entities decoded); Word styling (bold, lists, fonts) is lost. Images: 4 of the 5 embedded pictures were recovered from the logs (as the Read tool received them, possibly downscaled); image2.png (Etape 1, WordPress screenshot) was never viewed and is lost.

# 8. EXPORT DES ÉTIQUETTES SUR DOYPACK

## 🔹 Étape 1 – Export des commandes sur WordPress

*[Image image2.png (rId6): not recoverable]*

Sur le PC de production, ouvrir WordPress (MDP disponible en “Annexe 1”) ⚠️ Le logiciel peut être lent, patienter si nécessaire.  
Aller dans : WooCommerce > Commandes  
Repérer les commandes “En cours” avec l’état d’export non exporté (colonne "État d’export" = "-").  
En haut à gauche, ouvrir le menu déroulant “Action groupées” :  
Sélectionner “Exporter en XLSX”  
Cliquer sur “Appliquer” → Un fichier Excel sera téléchargé automatiquement.  

![image4.png](PROCESS_CBDOO_reconstitue_images/image4.png)

## 🔹 Étape 2 – Traitement du fichier dans Excel

Ouvrir le fichier téléchargé (généralement dans Téléchargements).  
Sélectionner tout le contenu du tableau : Ctrl + A  
Copier : Ctrl + C  

## 🔹 Étape 3 – Import sur Google Sheets

Ouvrir le document Google Sheets nommé 🛠️ - Préparation Commande - Template - Version OK (accessible via la barre de favoris sur Chrome)  
Dans l’onglet “Paramètre - 1er bac à définir” :  
Définir le point de départ du picking en saisissant le premier bac actif (ex: A11) dans la cellule de repère.  
Dans l’onglet “Commande du jour – export commande” :  
Coller les données : Ctrl + Maj + V (collage sans mise en forme)  
Ajuster le nombre de bac actif si besoin dans l’onglet “Technical - BACS OK”  
Aller dans l’onglet “Report – Liste d’étiquettes” :  
⚠️ Vérifier que les cellules sont bien remplies (Voir apollo 11 sur photo) → Si des informations manquent (Batch, type…), revenir au point “Base de Donnée” pour corriger.  
Sélectionner toutes les cellules : Ctrl + A et Copier : Ctrl + C  

![image5.png](PROCESS_CBDOO_reconstitue_images/image5.png)

## 🔹 Étape 4 – Mise en page et vérification sur Excel

Ouvrir le fichier “EXPORT ÉTIQUETTE” (situé sur le bureau du PC production).  
Si une liste est déjà présente, la supprimer (Touche Suppr).  
Coller les nouvelles données : Ctrl + Maj + V  
Supprimer la ligne 2 (ligne inutile)  
Le texte doit tenir dans la colonne G : → Ce qui dépasse ne sera pas imprimé  

## 🔹Étape 4.b – Traitement des Box et des Notes de Commande

Ces éléments doivent être intégrés avant impression, afin d'assurer que chaque commande soit complète et correctement étiquetée.  

### 📦 Traitement des Box (cf. “Annexe 1 : “Box Produit” si besoin)

Ouvrir le document Google Sheets : “🛠️ - Préparation Commande - Template - Version OK” (accessible via la barre de favoris sur Chrome)  
Aller dans l’onglet : “Contenu Box pour étiquette”  

![image3.png](PROCESS_CBDOO_reconstitue_images/image3.png)

Rechercher la Box concernée (ex : Box Signature, Box Hiver…)  
Copier les informations de la Box à partir de la colonne B (les lignes contiennent le détail des variétés incluses dans la box)  
Coller ces données dans le fichier Excel “EXPORT ÉTIQUETTE” ouvert pour l’impression.  
Ajouter la quantité de box souhaité dans la colonne C  
Ajouter la référence de la box dans la colonne A de chaque ligne, en ajoutant un suffixe les initial de la box Exemples :  
A38.s pour Box Signature  
B25.d pour Box Découverte  

### 📝 Traitement des Notes de Commande

Toujours dans le document Google Sheets “🛠️ - Préparation Commande - Template - Version OK”.  
Vérifier les Notes dans l’onglet “ Aller dans l’onglet : “Report - Liste etiquettes - KDO notes commande” pour récupérer les notes prêtes à imprimer. Vérifier que toutes les Notes soit bien reporter avec l’onglet “Report - Cadeaux & Suivi - ok”  
“Report - Cadeaux & Suivi - ok” = Listing complet des notes et remplacement  
“Report - Liste etiquettes - KDO notes commande” = Report des notes avec leur information d’impression.  

![image1.png](PROCESS_CBDOO_reconstitue_images/image1.png)

Copier (ctrl+C) la ligne des notes liées aux commandes du jour.  
Coller (ctrl+V) les données dans le fichier “EXPORT ÉTIQUETTE”  
les placer dans le tableau en suivant l’ordre de celui ci (ranger par type 1, puis par type 2 et enfin ordonné par Batch)  
Vérifier les informations nécessaires à l’impression  

## ✅ Vérification finale

Avant de lancer l’impression :  
Vérifier que toutes les lignes cellules soient correctement remplies.  
Assurer la cohérence des données (grammage, variété, emplacement) :  
Le texte doit tenir dans la colonne G : → Ce qui dépasse ne sera pas imprimé  
Supprimer toute ligne incomplète ou inutile.  

## 🔹 Étape 5 – Impression via Zebra ZDesigner3

Ouvrir le logiciel  “export étiquettes automatique” du logiciel Zebra ZDesigner3 sur le bureau.  
Appuyer sur imprimer (Ctrl+P) → Le fichier s’actualise automatiquement.  
Vérifier que l’imprimante sélectionnée est : “ZDesigner Étiquettes CBDOO”  
Régler les paramètres :  
Vitesse : entre 3 et 6  
Contraste : 30  
Option “Imprimer toutes les étiquettes (illimité)” : cochée  
Lancer l’impression  
🛠️ En cas de message d’erreur, se référer au point “7. Solutionner les bugs”  

## 🔹 Étape 6 – Organisation sur le poste de travail

Une fois imprimées, trier et répartir les étiquettes par catégories de produits (fleurs, résines, huiles, etc.)  
Déposer les étiquettes dans les bacs situés à droite du PC production pour faciliter le picking.  

## 🔹 Étape 7 – Solutionner les bugs
