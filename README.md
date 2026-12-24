# recherche-pc

Lit les sites carrières que le NAS ne sait pas ouvrir et lui envoie chaque offre dès qu'elle est lue.

Programme Windows. Il ne sert qu'avec un NAS équipé de l'onglet Emploi : sans lui, il n'a nulle part où envoyer les offres.

## Installer

1. Télécharger `recherche-pc.zip` dans la dernière version publiée (« Releases »), puis tout extraire dans un dossier.
2. Ouvrir `recherche-pc.exe`. Le programme n'est pas signé : Windows peut afficher un avertissement (« Informations complémentaires », « Exécuter quand même »).
3. Saisir l'adresse du NAS, puis approuver sur le portail le code affiché (onglet Emploi, Recherche, « PC reliés »).

Pour qu'il démarre avec Windows : page « Ce PC », « Démarrer avec Windows ».
La clé du PC reste dans `config.local.json`, à côté du programme : ne pas partager ce fichier.

En ligne de commande : `python -m recherche_pc run --config <config.local.json>`.

La croix cache la fenêtre : le programme reste actif près de l'horloge (clic droit, « Quitter » pour l'arrêter).
`recherche-pc.exe --discret` démarre sans fenêtre. Un passage part seul chaque jour, 2 minutes après l'ouverture du programme.

## Utiliser

- **Recherche** : lancer, arrêter, suivre l'avancement ; « Relire » ne reprend que les sites qui n'ont pas abouti.
- **Offres** : les 1000 dernières envoyées au NAS, avec recherche et lien vers l'annonce. Les notes sont sur le NAS.
- **Sites** : le dernier résultat de chacun. « À vérifier » : le site répond mais ne liste plus rien, il a sans doute changé.
- **Ce PC** : matériel, nombre de passages par jour (0 à 4), mode de lecture, démarrage avec Windows, liaison au NAS.
- Le NAS peut aussi lancer, relancer et arrêter la recherche (onglet Emploi, Recherche) ; le PC répond en 10 secondes environ.

Le NAS reçoit la fiche du PC (nom, Windows, processeur, mémoire, disque, alimentation, adresse locale) : seuls ses administrateurs la voient.

## Comment ça marche

- `moteur.py` : un seul passage à la fois, demandé par la fenêtre, l'icône, le NAS ou l'horaire. `page.py` et `tableau.py` : la fenêtre.
- `sante.py` : le dernier résultat de chaque site ; il dit quoi relire.
- Le PC ne se met pas en veille tout seul pendant un passage.
- Tous les sites sont lus en même temps ; chacun ne reçoit qu'une requête à la fois, espacée d'une seconde ou du délai que
  demande son `robots.txt`.
- Offres que les profils du NAS peuvent encore retenir (14 jours au plus), en France (sauf les VIE). `donnees\memoire.db` retient ce qui a été lu : rien n'est rouvert.
- `envoi.py` regroupe les offres pendant 2 secondes puis les dépose. NAS injoignable : elles attendent dans `donnees\file`.
- 10 minutes au plus par site ; la suite est lue au passage suivant.
- Pas de modèle d'IA. Chromium ne sert qu'à Business France ; s'il manque, ce site est sauté (mode léger).

## Ajouter un site

Une entrée dans `sites.py` (méthode de lecture) et une dans la liste des sites du NAS (activation).
Méthodes : `plan`, `radancy`, `flux_successfactors`, `talentsoft`, `avature`, `talent_cloud`, `phenom`, `eightfold`, `oracle`, `bnp`, `business_france`.

## Construire l'exécutable

`pyinstaller --noconfirm --distpath build/sortie --workpath build/travail scripts/recherche-pc.spec`

## Ce que le programme ne fait pas

Pas de contournement de CAPTCHA ni de détection de bots. Un site qui refuse est signalé et laissé de côté.
