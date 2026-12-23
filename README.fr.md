[🇬🇧 English](README.md) | 🇫🇷 Français

# Tagger GUI – Tagger audio Discogs

[![Banner](img/homeworkdirartifactsbannerstagger_banner_1.png)](img/homeworkdirartifactsbannerstagger_banner_1.png)

Tagger GUI est une petite application de bureau qui **tague automatiquement vos albums MP3** à partir de la base de données musicale [Discogs](https://www.discogs.com).

Vous lui donnez le **code-barres** imprimé au dos d'un CD et le **dossier** qui contient les fichiers MP3 ripés. Elle retrouve l'album sur Discogs, puis écrit dans chaque fichier l'artiste, l'album, les titres des pistes, le genre, l'année, le compositeur et la pochette. Elle détecte aussi le **type d'album** (normal, multi-artistes ou compilation), affiche les tags obtenus et la qualité audio de chaque piste dans un tableau, et vous permet d'**écouter les pistes**, de **consulter leurs détails** et de **parcourir les images de l'album**.

Si vous n'avez pas le code-barres sous la main, l'application peut le **rechercher sur Discogs** à partir de l'artiste et du titre de l'album. Elle peut aussi produire un **rapport de qualité audio** (exportable en PDF) et **remplacer la pochette** de toutes les pistes par l'une des images de l'album.

[![tagger_GUI](img/V2.8.2_Tagger_gui_full.jpg)](img/V2.8.2_Tagger_gui_full.jpg)

Le projet comporte les parties suivantes :

| Fichier | Rôle |
|---------|------|
| `src/tagger.py` | Le moteur. Un script en ligne de commande qui dialogue avec Discogs et écrit les tags ID3. Il peut être utilisé seul. |
| `src/gui/tagger_gui.py` | L'interface graphique Qt6. Elle collecte les paramètres, lance `tagger.py` en arrière-plan, affiche le log, le tableau des tags, les images de l'album, les détails des pistes et le lecteur de musique, et change la pochette. |
| `src/gui/analyse_qualite.py` | Le vérificateur de qualité audio utilisé par le **bouton Q** et par la fenêtre de détails d'une piste. Il détecte les « faux » MP3 à haut débit. Il peut aussi être utilisé seul. |
| `src/gui/rapport_qualite.py` | La **fenêtre de rapport qualité** et son export PDF. |
| `src/gui/barcode_search.py` | La **recherche de code-barres** sur Discogs (sans interface). |
| `src/gui/barcode_windows.py` | La **fenêtre de recherche de code-barres** ouverte par le bouton loupe. |

---

## Table des matières

1. [Fonctionnalités](#fonctionnalités)
2. [Fonctionnement](#fonctionnement)
3. [Prérequis](#prérequis)
4. [Installation et configuration de Python](#installation-et-configuration-de-python)
5. [Obtenir un token Discogs](#obtenir-un-token-discogs)
6. [Utilisation](#utilisation)
7. [Recherche de code-barres (bouton loupe)](#recherche-de-code-barres-bouton-loupe)
8. [Détection du type d'album](#détection-du-type-dalbum)
9. [L'interface graphique en détail](#linterface-graphique-en-détail)
   - [Tableau des pistes](#tableau-des-pistes)
   - [Menus contextuels](#menus-contextuels)
   - [Fenêtre de détails d'une piste](#fenêtre-de-détails-dune-piste)
   - [Lecteur de musique](#lecteur-de-musique)
   - [Images de l'album et visionneuse](#images-de-lalbum-et-visionneuse)
   - [Changer la pochette](#changer-la-pochette)
   - [Zone de log et grande fenêtre de log](#zone-de-log-et-grande-fenêtre-de-log)
   - [Raccourcis clavier et souris](#raccourcis-clavier-et-souris)
10. [Analyse de la qualité audio (bouton Q)](#analyse-de-la-qualité-audio-bouton-q)
    - [Fenêtre de rapport qualité et export PDF](#fenêtre-de-rapport-qualité-et-export-pdf)
11. [Référence des paramètres](#référence-des-paramètres)
12. [Ce qui est écrit dans vos fichiers](#ce-qui-est-écrit-dans-vos-fichiers)
13. [Documentation de l'API Discogs](#documentation-de-lapi-discogs)
14. [Structure du projet](#structure-du-projet)
15. [Notes de sécurité](#notes-de-sécurité)
16. [Limitations connues](#limitations-connues)
17. [Dépannage](#dépannage)

---

## Fonctionnalités

**Tagging**

- Retrouve un album sur Discogs à partir de son **code-barres**, ou d'un **Release ID** que vous imposez manuellement.
- Écrit les tags ID3 (ID3v2.4, UTF-8) : artiste, artiste de l'album, album, titre, genre, année, compositeur, code-barres et page web Discogs.
- **Détecte le type d'album** (`NORMAL`, `MULTI` ou `COMPILATION`) à partir des tags existants et tague chaque fichier en conséquence : les artistes de chaque piste sont conservés sur les albums multi-artistes, le drapeau *Compilation* est posé sur les compilations, et l'artiste de l'album vaut `VA` quand c'est pertinent.
- Permet d'**imposer** le genre, la release, l'interprète (`-i`), l'**artiste de l'album** (`-A`) et le **titre de l'album** (`-a`, utilisé pour le tag et pour le nom du dossier final).
- Intègre la **pochette** dans chaque MP3 et télécharge **toutes les images de l'album** dans le dossier.
- Gère les **albums multi-disques**, les **sorties classiques** avec rubriques (headings) et sous-pistes, et l'ajout optionnel du **nom du compositeur dans les titres**.
- Complète les numéros de piste et titres manquants à partir des noms de fichiers avant le tagging, et conserve les numéros de piste et de disque existants.
- **Fait une sauvegarde** de votre dossier avant toute modification.

**Interface graphique**

- **Recherche de code-barres** sur Discogs à partir de l'artiste et du titre de l'album, avec le nombre de pistes de chaque édition.
- **Changement de pochette** : appliquez n'importe quelle image de l'album à tous les fichiers MP3 d'un clic droit.
- Propose de supprimer un dossier `MP3_SAVE` existant avant le tagging.
- **Tableau des pistes** avec code couleur, colonnes redimensionnables et colonne dédiée **Artiste album** avec alertes de cohérence.
- Libellé du **type d'album** avec code couleur, détecté automatiquement quand vous choisissez un dossier.
- **Fenêtre de détails d'une piste** : informations techniques, tous les tags ID3, pochette intégrée et cutoff estimé.
- **Lecteur de musique** : lecture, pause, stop, précédent, suivant, position et volume, directement dans la fenêtre.
- **Visionneuse d'images** (carrousel) : miniatures dimensionnées automatiquement et visionneuse redimensionnable avec boutons précédent/suivant.
- **Zone de log** avec menu clic droit (copier, exporter, nettoyer, tout sélectionner) et **grande fenêtre de log détachée**.
- **Liste de genres** avec confirmation avant l'ajout d'un nouveau genre.
- Le titre de la fenêtre affiche la version de `tagger.py` utilisée.

**Qualité audio**

- Colonne qualité avec code couleur, fondée sur le débit déclaré.
- **Bouton Q :** vérifie que vos fichiers MP3 sont réellement aussi bons que leur débit le prétend, en analysant trois segments de chaque piste, en cherchant la coupure nette des hautes fréquences typique des sources de mauvaise qualité ré-encodées à haut débit, en mesurant le ratio d'énergie haute fréquence, et en calculant un **score de qualité global de 0 à 100**. Une image de spectrogramme n'est créée que pour les pistes douteuses.
- **Rapport qualité** dans sa propre fenêtre, avec les informations de l'album, les résultats, l'explication des colonnes, les spectrogrammes et une synthèse, **exportable en PDF**.

**Sécurité**

- Le token Discogs n'est **jamais stocké dans le code**. Il est lu depuis une variable d'environnement ou saisi dans une boîte de dialogue (ou dans le champ masqué de l'interface).

---

## Fonctionnement

[![Pipeline](img/Pipeline_tagger_MP3.jpg)](img/Pipeline_tagger_MP3.jpg)

Dans l'ordre, le script fait ceci :

1. Lit les paramètres et récupère le token Discogs.
2. Vérifie que le dossier existe et contient des fichiers MP3.
3. Applique les permissions de lecture/écriture aux fichiers du dossier.
4. **Détecte le type d'album** à partir des tags artiste des fichiers d'origine, et mémorise l'artiste d'origine de chaque fichier (les anciens tags sont effacés à l'écriture des nouveaux). Voir [Détection du type d'album](#détection-du-type-dalbum).
5. **Copie le dossier d'origine dans `MP3_SAVE`** (à côté de votre dossier audio) pour que vous puissiez toujours revenir en arrière.
6. Ajoute un numéro de piste et un titre (tiré du nom de fichier) à tout fichier qui n'a pas de numéro de piste.
7. Cherche le code-barres sur Discogs. Si plusieurs releases correspondent, il utilise la release principale du *master* correspondant, ou à défaut la première release valide. Vous pouvez forcer un choix avec `-r`.
8. Télécharge les détails de la release. Si Discogs indique « Various » comme artiste, le type d'album passe à `COMPILATION`.
9. Calcule **une seule fois** l'artiste de la piste et l'artiste de l'album (utilisés pour les tags et pour le nom du dossier final), selon le type d'album. Il s'arrête avec un message clair, avant de toucher à un tag, si aucun artiste n'est trouvé.
10. Compare le nombre de pistes sur Discogs avec le nombre de fichiers, et vous avertit s'ils diffèrent.
11. Construit les titres des pistes. Les rubriques et sous-pistes (fréquentes en classique) sont ajoutées en préfixe. Avec `-c`, le compositeur est ajouté entre parenthèses. Avec `-a`, le titre d'album que vous avez saisi remplace celui de Discogs.
12. Écrit les tags et la pochette dans chaque fichier. Les fichiers sont associés aux pistes Discogs dans l'**ordre du numéro de piste** (et du numéro de disque pour les albums multi-disques).
13. Télécharge chaque image de l'album dans le dossier sous les noms `album_image_1.jpg`, `album_image_2.jpg`, etc.
14. Affiche un tableau des tags finaux.
15. **Copie le dossier tagué dans `Artiste album -- Album`** (dans le dossier parent de votre dossier audio).
16. Indique le débit, la fréquence d'échantillonnage et la qualité de chaque piste.

---

## Prérequis

| Prérequis | Détails |
|-----------|---------|
| **Python** | 3.10 ou plus récent (le projet a été développé avec 3.11). |
| **Système d'exploitation** | Linux est la plateforme de référence (le script `run_tagger_gui.sh` est un script Bash). macOS et Windows devraient fonctionner en lançant directement les fichiers Python. |
| **Compte Discogs** | Gratuit. Nécessaire pour générer un token d'accès personnel. |
| **Accès Internet** | Pour joindre `api.discogs.com`. |
| **Fichiers MP3** | Un album par dossier. Seuls les fichiers `.mp3` sont tagués. |
| **Paquets Python** | `PyQt6` (avec son module `QtMultimedia`, utilisé par le lecteur de musique), `mutagen`, `requests`, `tabulate`, plus `numpy`, `pandas`, `librosa`, `soundfile`, `matplotlib` et `tqdm` pour la vérification de qualité (voir plus bas). |
| **Version de Qt** | Qt 6.5 ou plus récent, pour le backend de lecture FFmpeg utilisé par le lecteur de musique (le `PyQt6>=6.10.0` imposé convient). |
| **Sortie audio** | Un périphérique de sortie sonore fonctionnel, pour le lecteur de musique. |
| **Tkinter** *(optionnel)* | Utilisé pour la boîte de dialogue du token quand vous lancez `tagger.py` seul. S'il est absent, le script demande le token dans le terminal. |

---

## Installation et configuration de Python

### 1. Récupérer le code

```bash
git clone https://github.com/<your-user>/tagger_gui.git
cd tagger_gui
```

### 2. Créer un environnement virtuel

Un environnement virtuel garde les bibliothèques du projet séparées du reste de votre système.

**Avec le module standard `venv` :**

```bash
python3 -m venv venv_tagger
source venv_tagger/bin/activate        # Windows : venv_tagger\Scripts\activate
```

**Ou avec `pyenv` (ce qu'attend `run_tagger_gui.sh`) :**

```bash
pyenv install 3.11.13
pyenv virtualenv 3.11.13 venv_tagger
pyenv activate venv_tagger
```

### 3. Installer les dépendances

Le fichier `requirements.txt` à la racine du projet contient :

```text
PyQt6>=6.10.0
mutagen>=1.47.0
requests>=2.31.0
tabulate>=0.9.0
# --- MP3 quality check (Q button, src/gui/analyse_qualite.py) ---
numpy>=1.26.0
pandas>=2.1.0
librosa>=0.10.1
soundfile>=0.12.1
matplotlib>=3.8.0
tqdm>=4.66.0
```

Installez-le :

```bash
pip install -r requirements.txt
```

> Les paquets de la vérification de qualité (surtout `librosa`) sont assez volumineux : la première installation peut prendre quelques minutes.

### 4. Linux uniquement : bibliothèque système Qt

Les versions récentes de Qt 6 ont besoin d'une bibliothèque système sous Linux. Sur Debian ou Ubuntu :

```bash
sudo apt install libxcb-cursor0
```

---

## Obtenir un token Discogs

L'API Discogs exige une authentification pour télécharger les images et pour éviter des limites de débit strictes.

1. Connectez-vous à Discogs.
2. Ouvrez **Settings → Developers** : <https://www.discogs.com/settings/developers>
3. Cliquez sur **Generate new token** et copiez-le.

Traitez le token comme un mot de passe. Ne le versez pas dans Git et ne le collez pas dans un endroit public.

### Comment l'application trouve votre token

Le token est cherché dans cet ordre, et le premier trouvé est utilisé :

| Ordre | Source | S'applique à |
|-------|--------|--------------|
| 1 | Le champ **DISCOGS Token** de l'interface (affiché sous forme `*****` ; pré-rempli si une variable d'environnement est définie) | GUI |
| 2 | La variable d'environnement **`TOKEN_DISCOGS`** ou **`DISCOGS_TOKEN`** | GUI et `tagger.py` |
| 3 | Une **boîte de dialogue** qui vous demande de le saisir (saisie masquée) | GUI et `tagger.py` |

L'interface accepte les deux noms de variable (`DISCOGS_TOKEN` est lu en premier si les deux sont définis) et utilise `DISCOGS_TOKEN` pour transmettre le token à `tagger.py`. Dans l'interface, la boîte de dialogue apparaît quand vous cliquez sur **▶ Exécuter Tagger** ou sur le bouton loupe et qu'aucun token n'est disponible. Le token saisi reste dans le champ jusqu'à la fermeture de l'application.

Si vous annulez la boîte de dialogue ou laissez le token vide, rien ne s'exécute et une erreur s'affiche.

---

## Utilisation

### Option A – Interface graphique (recommandée)

**Avec le script de lancement (Linux/macOS) :**

```bash
# Le token est demandé dans une boîte de dialogue
./run_tagger_gui.sh

# Le token est pris dans l'environnement : pas de boîte de dialogue
TOKEN_DISCOGS="your_token_here" ./run_tagger_gui.sh
```

Pour ne pas le retaper à chaque fois, vous pouvez ajouter cette ligne à votre `~/.bash_profile` (ou `~/.bashrc`) :

```bash
export TOKEN_DISCOGS="your_token_here"
```

Le script de lancement charge `pyenv`, active l'environnement `venv_tagger`, installe si besoin les dépendances de `requirements.txt`, applique le contournement `libbz2` si nécessaire (voir [Dépannage](#dépannage)), et démarre l'application.

**Ou directement avec Python :**

```bash
source venv_tagger/bin/activate
python src/gui/tagger_gui.py
```

**Utiliser la fenêtre :**

1. Choisissez le **dossier audio** (obligatoire) : tapez le chemin puis Entrée, ou utilisez le bouton **…**. Le tableau des pistes, les images de l'album et le **type d'album** se rafraîchissent automatiquement, et le Log est vidé.
2. Saisissez le **code-barres** (obligatoire), ou cliquez sur le **bouton loupe** pour le [rechercher sur Discogs](#recherche-de-code-barres-bouton-loupe). Si vous le souhaitez, renseignez le genre, le Release ID, l'interprète, l'artiste de l'album, le **titre de l'album**, ou cochez *Ajouter le compositeur au titre*. Les champs vides sont ignorés et les valeurs Discogs sont utilisées.
3. Cliquez sur **▶ Exécuter Tagger**. Si un dossier `MP3_SAVE` existe déjà, une boîte de dialogue demande s'il faut d'abord le supprimer (voir la note ci-dessous).
4. Suivez le log en couleur en bas de la fenêtre. Les erreurs sont en rouge, les avertissements en orange.
5. Quand c'est terminé, le **tableau des pistes** à droite et les **images de l'album** à gauche se rafraîchissent automatiquement.
6. Vérifiez le résultat : la colonne **Qualité** est codée en couleur du rouge (faible) au vert (excellente), et la colonne **Artiste album** vous avertit si l'artiste de l'album est vide ou différent d'une piste à l'autre. **↻ Rafraîchir** vide le Log et recharge le tableau et les images à tout moment.
7. Faites un **clic droit** sur une piste pour voir ses détails ou la jouer. Faites un **double-clic** sur une piste pour ouvrir ses détails. Cliquez sur une miniature pour ouvrir l'image en grand.
[![details](img/V2.8.2_Tagger_gui_détail.jpg)](img/V2.8.2_Tagger_gui_détail.jpg)
8. Cliquez sur le bouton vert **Q**, à côté du champ dossier, pour vérifier la qualité réelle des fichiers MP3 et obtenir un [rapport qualité](#analyse-de-la-qualité-audio-bouton-q).
[![qualité](img/V2.8.2_Tagger_gui_Qualité.jpg)](img/V2.8.2_Tagger_gui_Qualité.jpg)
9. Pour utiliser une autre image comme pochette, faites un **clic droit sur une miniature** (voir [Changer la pochette](#changer-la-pochette)).

### Option B – Ligne de commande

```bash
python src/tagger.py BARCODE -f "/path/to/album/folder" [options]
```

Exemples :

```bash
# Cas simple
python src/tagger.py 081227819781 -f "/home/me/Audio/MP3" --loglevel=DEBUG

# Les codes-barres avec espaces doivent être entre guillemets ; ajout du compositeur aux titres
python src/tagger.py "3 149020 949252" -f "/home/me/Audio/MP3" --compositeur

# Imposer le genre, la release et l'interprète
python src/tagger.py "3 149020 949252" -f "/home/me/Audio/MP3" \
    --genre "Chanson Française" --release 30305858 --interprete "Michel Jonasz"

# Imposer le titre de l'album (utilisé pour le tag album et pour le nom du dossier final)
python src/tagger.py 081227819781 -f "/home/me/Audio/MP3" --album "My Album Title"

# Imposer l'artiste de l'album (tag et nom du dossier final), par exemple pour une compilation
python src/tagger.py 081227819781 -f "/home/me/Audio/MP3" --artiste_album "Various Artists"

# Détecter seulement le type d'album d'un dossier : aucun appel Discogs, rien n'est modifié
python src/tagger.py --detect-type -f "/home/me/Audio/MP3"
```

Utilisez `python src/tagger.py --help` pour l'aide intégrée.

> **Important :** chaque exécution demande un **dossier propre**. En ligne de commande, le script s'arrête avec une erreur si `MP3_SAVE` (ou le dossier final `Artiste album -- Album`) existe déjà à côté de votre dossier audio.
>
> Dans l'**interface**, quand `MP3_SAVE` existe déjà, une boîte de dialogue demande s'il faut le supprimer. **Oui** le supprime et le tagging démarre ; **Non** (choix par défaut) annule l'exécution pour que vous puissiez vous en occuper vous-même. La suppression est définitive : `MP3_SAVE` contient les fichiers d'origine de l'exécution précédente. Un dossier `Artiste album -- Album` existant doit toujours être renommé ou supprimé à la main.

---

## Recherche de code-barres (bouton loupe)

Le bouton vert **loupe**, à côté du champ *Code-Barre*, ouvre la fenêtre **Recherche Code-Barre**. Utilisez-la quand vous n'avez pas le code-barres du CD sous la main.

[![barcode_search](img/V3.0.0_Barcode_search.jpg)](img/V3.0.0_Barcode_search.jpg)

**Recherche**

1. **Artiste de l'Album** et **Titre de l'album** sont pré-remplis quand le dossier audio est nommé `Artiste -- Titre` (`VA` devient `Various`). Sinon, saisissez-les. Les deux sont obligatoires.
2. Cliquez sur **Recherche ...** ou appuyez sur Entrée. Seules les releases au format **CD** sont recherchées.

**Résultats**

| Colonne | Contenu |
|---------|---------|
| **Code-barre** | Code EAN-13 ou UPC-A. Les entrées dont la clé de contrôle est fausse, et les autres inscriptions que Discogs range dans le même champ, sont écartées. |
| **Release ID** | Numéro de la release Discogs. |
| **Année** | Année de sortie. |
| **Pays / Région** | Pays ou région de l'édition. |
| **Nb Pistes** | Nombre de pistes de la release (tous disques confondus). |

- Une ligne est **verte** quand la release a autant de pistes qu'il y a de fichiers MP3 dans le dossier audio (sous-dossiers inclus).
- Survolez une cellule pour voir le titre de la release et sa référence catalogue. Cliquez sur un en-tête de colonne pour trier.
- **Double-cliquez sur une ligne** pour copier le code-barres dans *Code-Barre* et le numéro de release dans *DISCOGS Release ID*, puis fermer la fenêtre. Le tagger utilisera alors exactement cette édition.

**À savoir**

- Les nombres de pistes sont lus une release à la fois, en arrière-plan. Après les 30 premières, l'application attend environ 1 seconde entre deux requêtes pour respecter la limite de débit de Discogs. Si la limite est atteinte, elle fait une pause d'une minute, puis reprend. `?` signifie que le nombre est indisponible.
- Au maximum **500 éditions** (5 pages de 100) sont lues. S'il y en a davantage, la fenêtre indique que la liste est incomplète : précisez la recherche.
- Les erreurs (token refusé, pas de réseau, limite de débit) s'affichent dans la barre d'état de la fenêtre et dans le Log.
- Les champs *Code-Barre* et *DISCOGS Release ID* ne sont **pas** vidés quand vous choisissez un autre dossier. Vérifiez-les avant de taguer l'album suivant.

---

## Détection du type d'album

Avant de modifier le moindre tag, `tagger.py` examine les tags artiste des fichiers **d'origine** et décide de quel type d'album il s'agit. Le type change la façon dont les tags artiste et le nom du dossier final sont construits.

| Type | Signification | Couleur dans l'interface |
|------|---------------|--------------------------|
| `NORMAL` | Un seul artiste pour tout l'album | vert |
| `MULTI` | Plusieurs artistes, mais l'un d'eux domine nettement (par exemple un album avec quelques invités) | orange |
| `COMPILATION` | Beaucoup d'artistes différents, ou album explicitement marqué comme compilation | violet |

### Comment le type est décidé

1. **Les signes explicites de compilation passent en premier.** L'album est une `COMPILATION` si :
   - un tag *artiste de l'album* vaut `Various Artists`, `Various`, `VA`, `V.A.`, `Divers`, `Artistes divers` ou `Compilation`, ou
   - le tag *Compilation* (`TCMP`) vaut `1` sur au moins un fichier, ou
   - Discogs indique « Various » comme artiste de la release (vérifié après l'appel Discogs ; cela peut faire changer le type).
2. **Sinon, les artistes des pistes sont comparés** (les fichiers sans artiste sont ignorés) :
   - un seul artiste pour toutes les pistes → `NORMAL` ;
   - deux artistes ou plus, et **l'artiste dominant couvre au moins 60 % des pistes** → `MULTI` ;
   - sinon → `COMPILATION`.

Les co-artistes sont séparés avant la comparaison (`A & B`, `A feat. B`, `A, B`, `A et B`, `A / B`…) : « Simon & Garfunkel » compte donc pour deux noms. Si aucun fichier n'a d'artiste, l'album est traité comme `NORMAL` et l'artiste est pris sur Discogs.

### Ce qui change selon le type

| | `NORMAL` | `MULTI` | `COMPILATION` |
|---|---|---|---|
| **Artiste de la piste** (`artist`, TPE1) | Artiste Discogs, ou `-i` | Artiste de **chaque fichier d'origine** ; s'il est vide, l'artiste Discogs de cette piste ; sinon l'artiste principal de la release | Comme `MULTI` |
| **Artiste de l'album** (`albumartist`, TPE2) | Identique à l'artiste de la piste, ou `-A` | `-A`, sinon `-i`, sinon l'artiste Discogs | `-A`, sinon **`VA`** |
| **Tag Compilation** (TCMP) | non écrit | non écrit | **`1`** |
| **Option `-i`** | Appliquée à toutes les pistes | Non appliquée aux pistes (sert d'artiste de l'album si `-A` est absent) | Ignorée (un avertissement est journalisé) |
| **Nom du dossier final** | `Artiste -- Album` | `Artiste album -- Album` | `VA -- Album` |

### Détection seule

```bash
python src/tagger.py --detect-type -f "/path/to/album/folder"
```

Cette commande affiche deux lignes puis quitte, sans appeler Discogs et sans rien modifier :

```text
ALBUM_TYPE = MULTI (3 artistes differents, artiste dominant 'X' sur 75 % des pistes (seuil 60 %) - 3 artiste(s) distinct(s) sur 12 fichier(s))
ALBUM_DOMINANT_ARTIST = X
```

Le code-barres n'est pas nécessaire dans ce mode.

### Dans l'interface

- Le libellé **Type d'album**, sous le champ dossier, affiche le type dans sa couleur. Survolez-le pour voir la raison.
- Le type est détecté automatiquement quand vous choisissez un dossier, et à chaque rafraîchissement du tableau. Le résultat est aussi écrit dans le Log.
- Après une exécution du tagger, l'interface affiche le type détecté sur les fichiers **d'origine** (les tags ont été réécrits depuis, donc une nouvelle détection donnerait un autre résultat).
- Les textes d'aide (placeholders) des champs **Interprète** et **Artiste de l'album** s'adaptent au type (par exemple « conservé par piste » pour `MULTI` et `COMPILATION`, `VA` pour une compilation). Ils n'écrasent jamais ce que vous avez saisi.

---

## L'interface graphique en détail

La fenêtre comporte trois zones : les **paramètres** et les **images de l'album** à gauche, le **tableau des pistes** à droite, et le **Log** en bas. Le lecteur de musique apparaît sous le Log quand vous jouez une piste. La poignée verticale entre les panneaux gauche et droit peut être déplacée pour les redimensionner (elle devient bleue quand vous la survolez).

### Tableau des pistes

Colonnes : **Fichier**, **N°**, **Titre**, **Artiste**, **Artiste album**, **Album**, **Genre**, **Qualité**.

- Les colonnes sont **redimensionnables** à la souris. Leur largeur est ajustée au contenu à chaque rafraîchissement (jusqu'à 450 px), puis vous pouvez la modifier.
- Les cellules **Artiste album** sont mises en évidence : **rouge** avec `(vide)` quand l'artiste de l'album est vide, **violet** quand il diffère d'une piste à l'autre. Un message sous le tableau résume le contrôle (vert si cohérent, orange avec la liste des valeurs différentes sinon).
- **Qualité** est fondée sur le débit déclaré :

  | Débit déclaré | Libellé | Couleur |
  |---------------|---------|---------|
  | 300 kbps ou plus | Excellente | vert foncé |
  | 240 – 299 kbps | Très bonne | vert clair |
  | 180 – 239 kbps | Bonne | jaune |
  | 120 – 179 kbps | Moyenne | orange |
  | Moins de 120 kbps | Faible | rouge |

- La piste en cours de lecture affiche une icône **▶** et son nom de fichier en **gras**.
- Le tableau est trié par numéro de piste. Il liste aussi les fichiers MP3 des sous-dossiers.

### Menus contextuels

**Tableau des pistes** (clic droit sur une piste) :

| Entrée | Action |
|--------|--------|
| **Affiche détails** | Ouvre la [fenêtre de détails d'une piste](#fenêtre-de-détails-dune-piste). Un double-clic sur une piste fait la même chose. |
| **▶ Jouer** | Joue la piste dans le [lecteur de musique](#lecteur-de-musique). |

**Log** (clic droit dans la zone de log ou dans la grande fenêtre de log) :

| Entrée | Action |
|--------|--------|
| **Copier** | Copie le texte sélectionné (texte brut, sans couleurs). Grisé si rien n'est sélectionné. |
| **Exporter…** | Enregistre le texte sélectionné dans un fichier `.txt` UTF-8 (nom par défaut `tagger_log.txt`). Grisé si rien n'est sélectionné. |
| **Nettoyer** | Vide le Log. |
| **Agrandir** | Ouvre la [grande fenêtre de log](#zone-de-log-et-grande-fenêtre-de-log). |
| **Sélectionner tout** | Sélectionne tout le Log. |

### Fenêtre de détails d'une piste

Ouverte depuis le tableau des pistes (clic droit → **Affiche détails**, ou double-clic). Elle est **non modale** : vous pouvez en ouvrir plusieurs et continuer à travailler dans la fenêtre principale.

- **Pochette :** la pochette intégrée au fichier, avec sa taille en pixels, son type et son poids. Si le fichier n'a pas de pochette, un message l'indique.
- **Informations techniques :** nom du fichier, dossier, taille, durée, débit (et mode CBR/VBR), fréquence d'échantillonnage, canaux (stéréo, joint stéréo…), version et couche MPEG, et encodeur quand il est connu.
- **Cutoff et qualité estimée :** calculés en arrière-plan (l'analyse spectrale prend un moment) : la fenêtre s'ouvre donc immédiatement et affiche « Calcul en cours… » jusqu'à l'arrivée du résultat. L'estimation est la même que celle du [bouton Q](#analyse-de-la-qualité-audio-bouton-q), y compris son alerte si la piste paraît suspecte.
- **Tags ID3 :** un tableau de toutes les trames ID3 du fichier (titre, artiste, artiste de l'album, album, numéro de piste et de disque, genre, date, compositeur, site web, tags personnalisés…), à l'exception des images. Les trames principales viennent en premier, avec des noms lisibles. Les longues valeurs (comme des paroles) sont raccourcies dans le tableau ; l'info-bulle montre la valeur complète.

Vous pouvez fermer la fenêtre pendant l'analyse ; celle-ci se termine discrètement en arrière-plan.

### Lecteur de musique

Une barre de lecture se trouve en bas de la fenêtre. Elle reste masquée tant que vous ne jouez pas de piste (clic droit → **▶ Jouer**).

[![player](img/V3.0.0_MP3_Player.jpg)](img/V3.0.0_MP3_Player.jpg)

| Contrôle | Action |
|----------|--------|
| ⏮ / ⏭ | Piste précédente / suivante, dans l'ordre du tableau. Grisés sur la première et la dernière piste. |
| ▶ / ⏸ | Lecture / pause. L'icône suit l'état. |
| ⏹ | Arrête et revient au début de la piste. |
| Curseur de position | Montre la progression. Faites-le glisser, ou **cliquez n'importe où** dessus pour sauter à cet endroit. Le temps est affiché sous la forme `écoulé / total`. |
| Curseur de volume | Volume perceptuel (logarithmique). La valeur est **mémorisée** d'un lancement à l'autre. |
| ✕ | Arrête la lecture et masque le lecteur. |

À savoir :

- La **barre d'espace** bascule lecture/pause tant que le lecteur est visible (sauf quand vous saisissez du texte dans un champ).
- Le lecteur utilise le `QMediaPlayer` de Qt avec le backend FFmpeg (Qt 6.5 ou plus récent) : il se comporte donc de la même façon sous Linux et sous Windows.
- Quand vous cliquez sur **▶ Exécuter Tagger** ou que vous choisissez un autre dossier, la lecture est arrêtée et le fichier est libéré. C'est important sous Windows, où un fichier en cours de lecture ne peut être ni renommé ni réécrit.
- Les erreurs de lecture s'affichent en rouge dans le Log, en commençant par `✗ Lecture`.

### Images de l'album et visionneuse

La zone **Images album**, à gauche, affiche toutes les images du dossier (`.jpg`, `.jpeg`, `.png`, `.bmp`, `.gif`), comme les fichiers `album_image_N.jpg` téléchargés par le tagger. Les images sont triées dans l'ordre naturel (`album_image_2` avant `album_image_10`).

[![images_album](img/V2.8.2_Tagger_gui_Images_album.jpg)](img/V2.8.2_Tagger_gui_Images_album.jpg)

**Miniatures**

- La grille est choisie automatiquement pour afficher les images **le plus grand possible**, sans défilement, tant que chaque case reste large d'au moins 100 px. S'il y a trop d'images, des cases carrées et une barre de défilement verticale sont utilisées à la place.
- La disposition suit la taille du panneau quand vous redimensionnez la fenêtre ou déplacez la poignée du séparateur.
- Une miniature reçoit un cadre bleu quand vous la survolez. Cliquez dessus pour ouvrir la visionneuse, ou faites un clic droit pour l'[utiliser comme pochette](#changer-la-pochette).

**Visionneuse (carrousel)**


[![carrousel](img/V3.0.0_carrousel_pochettes.jpg)](img/V3.0.0_carrousel_pochettes.jpg)

- S'ouvre dans sa propre fenêtre, à **80 % de la hauteur de l'écran** (et au plus 95 % de sa largeur), centrée sur l'écran de la fenêtre principale.
- La fenêtre est **redimensionnable** (coins, bords, bouton agrandir). L'image garde toujours ses proportions.
- Les boutons **`<`** et **`>`**, dessinés par-dessus l'image, passent à l'image précédente et suivante de l'album. Ils sont grisés sur la première et la dernière image. La barre de titre affiche le nom du fichier et la position (par exemple `album_image_3.jpg (3/6)`).
- Si vous n'avez pas redimensionné la fenêtre, chaque nouvelle image reprend la taille par défaut ; si vous l'avez fait, votre taille est conservée.
- La visionneuse est **non modale** : plusieurs images peuvent être ouvertes en même temps. Cliquer sur une image déjà ouverte ramène sa fenêtre au premier plan.
- Appuyez sur **Échap** ou cliquez sur le bouton de fermeture de la fenêtre pour la fermer.
- Les visionneuses sont fermées quand les images sont rafraîchies (après une exécution du tagger ou un rafraîchissement), car les fichiers ont pu changer.

### Changer la pochette

**Clic droit sur une miniature** → **Choisir cette image comme pochette**. La miniature désignée reçoit un cadre bleu épais tant que le menu est ouvert.

[![cover](img/V2.9.4_Switch_cover.jpg)](img/V2.9.4_Switch_cover.jpg)

Une confirmation indique le nombre de morceaux concernés. Si la copie taguée `Artiste album -- Album` est trouvée à côté du dossier audio, la case **Appliquer aussi au dossier** est proposée, cochée par défaut.

Ce qui se passe :

- **Toutes les images** intégrées à chaque MP3 sont supprimées, et l'image choisie est ajoutée comme **pochette avant** (ID3v2.4). Les fichiers MP3 des sous-dossiers sont inclus.
- Une image JPEG ou PNG d'au plus 1024 px sur son plus grand côté est reprise telle quelle. Une image plus grande est réduite à 1024 px et convertie en JPEG (le Log vous l'indique) ; les autres formats sont convertis en JPEG. L'image du dossier n'est pas modifiée.
- La lecture est arrêtée, et le Log indique combien de morceaux ont été mis à jour dans chaque dossier.
- L'opération est impossible pendant que le tagger ou l'analyse qualité tourne.

> **Aucune sauvegarde n'est faite et il n'y a pas d'annulation :** la pochette précédente est définitivement remplacée. `MP3_SAVE` n'est pas modifié.

### Zone de log et grande fenêtre de log

Le Log affiche ce que `tagger.py` écrit, plus les messages de l'interface, en couleur : erreurs en rouge, avertissements en orange, messages de debug en gris, commande lancée en bleu.

- Clic droit pour le [menu du Log](#menus-contextuels).
- **Agrandir** ouvre une **grande fenêtre de log** (1100 × 700, redimensionnable, avec bouton agrandir). Elle démarre avec une copie du Log puis reste **synchronisée** avec le panneau : les nouvelles lignes apparaissent dans les deux, et vider l'un vide l'autre. Elle a son propre menu clic droit (où **Agrandir** est grisé puisqu'elle est déjà ouverte) et un bouton **Fermer**. Une seule fenêtre de ce type peut être ouverte ; en redemander une la ramène au premier plan.
- Le Log est vidé au début de chaque exécution du tagger, quand vous choisissez un autre dossier et quand vous cliquez sur **↻ Rafraîchir**. Le rafraîchissement du tableau en fin d'exécution du tagger ne le vide pas. Pendant une analyse qualité, **↻ Rafraîchir** est ignoré.
- Pendant la vérification de qualité, le retour à la ligne automatique est désactivé pour que le tableau de résultats reste aligné.

[![log](img/V2.8.2_Tagger_gui_Log.jpg)](img/V2.8.2_Tagger_gui_Log.jpg)


### Raccourcis clavier et souris

| Action | Raccourci |
|--------|-----------|
| Lecture / pause | **Espace** (quand le lecteur est visible et qu'aucun champ de saisie n'a le focus) |
| Ouvrir les détails d'une piste | **Double-clic** sur une piste, ou clic droit → **Affiche détails** |
| Jouer une piste | Clic droit → **▶ Jouer** |
| Utiliser une image comme pochette | **Clic droit** sur une miniature |
| Choisir un résultat de recherche de code-barres | **Double-clic** sur la ligne |
| Lancer une recherche de code-barres | **Entrée** dans la fenêtre de recherche |
| Se déplacer dans la piste | **Clic** sur le curseur de position |
| Image suivante / précédente | Boutons **`>`** / **`<`** dans la visionneuse |
| Fermer la visionneuse ou la grande fenêtre de log | **Échap** |
| Redimensionner les panneaux | Faire glisser la **poignée du séparateur** entre gauche et droite |
| Redimensionner une colonne du tableau | Faire glisser le séparateur dans l'en-tête du tableau |

---

## Analyse de la qualité audio (bouton Q)

Le bouton vert **Q**, à côté du champ *Dossier audio*, vérifie les fichiers MP3 de ce dossier. Pendant l'analyse, une fenêtre d'attente avec une barre animée est affichée. Les résultats sont ensuite présentés dans la [fenêtre de rapport qualité](#fenêtre-de-rapport-qualité-et-export-pdf) et aussi écrits dans la zone **Log**. Rien n'est écrit dans vos tags, et **aucun rapport CSV n'est créé**.

Il ne modifie pas vos fichiers. Vous pouvez l'utiliser avant ou après le tagging.

[![Q](img/V2.9.3_Fenetre_Analyse_Qualité.jpg)](img/V2.9.3_Fenetre_Analyse_Qualité.jpg)

### Pourquoi c'est utile

La colonne *Qualité* du tableau lit seulement le **débit déclaré** (par exemple 320 kbps). Or un fichier de mauvaise qualité peut être ré-encodé en 320 kbps sans rien gagner : l'étiquette dit « 320 » alors que le son n'est pas meilleur que du 128 kbps.

Un MP3 de mauvaise qualité a un signe typique : le son **s'arrête brutalement à une certaine hauteur**, comme coupé aux ciseaux (par exemple à 16 kHz, là où un vrai 320 kbps monte jusqu'à environ 20 kHz). Le vérificateur cherche cette coupure, et mesure aussi la quantité réelle d'énergie haute fréquence que contient la piste.

### Ce qu'il fait

1. Lit les fichiers MP3 directement dans le dossier *Dossier audio* (les sous-dossiers ne sont **pas** parcourus).
2. Lit les informations techniques de chaque fichier : débit, mode de débit (CBR/VBR), fréquence d'échantillonnage, canaux, durée.
3. Charge une seule fois les **90 premières secondes** de chaque fichier (mono, 44,1 kHz) et analyse **trois segments de 20 secondes** : un au début, un au milieu et un à la fin de cet extrait de 90 secondes. Une piste de 25 secondes ou moins est analysée en un seul segment, et une piste de moins de 8 secondes est signalée comme trop courte.
4. Dans chaque segment, cherche la **plus forte chute brutale de niveau sonore** entre 4 000 Hz et 21 500 Hz. Si la chute est d'au moins **15 dB**, c'est une coupure nette. Le cutoff le **plus bas** trouvé parmi les segments est conservé (le plus pessimiste). Sa fréquence (`cutoff_hz`) est convertie en qualité estimée.
5. Calcule le **ratio haute fréquence** (`hf_ratio`) : le niveau moyen entre 16 et 20 kHz divisé par le niveau moyen entre 2 et 8 kHz, en médiane des segments. Une valeur très basse signifie que le haut du spectre est presque vide.
6. Compare ces mesures avec le débit déclaré et lève une alerte si elles ne concordent pas.
7. Calcule un **score de qualité global de 0 à 100** avec un libellé.
8. Crée un **spectrogramme** (une image du son par hauteur au fil du temps) **uniquement pour les pistes douteuses**.
9. Affiche un tableau de résultats et quelques statistiques dans le Log, puis ouvre la fenêtre de rapport.

Les fichiers sont analysés en parallèle (4 à la fois), en arrière-plan. La fenêtre d'attente ne peut pas être fermée avant la fin de l'analyse, et le bouton Q est grisé pendant ce temps. Les couleurs du Log facilitent la lecture : rouge pour les erreurs (`❌`), orange pour les avertissements (`⚠️`), vert pour les succès (`✅`).

### Exemple de résultat

```text
🔍 Analyse de 23 fichier(s) MP3...
📁 Dossier de l'album : /home/me/Audio/MP3
🎚️  Seuil de chute     : 15 dB
🧩 Segments analysés   : début / milieu / fin (20 s)

Analyse: 100%|██████████████████████████████████████| 23/23 [00:02<00:00,  7.99fichier/s]

✅ Aucune piste douteuse détectée → pas de spectrogramme généré.

========================================================================================================================
RÉSULTATS DE L'ANALYSE
========================================================================================================================
fichier                                  bitrate_kbps  bitrate_mode     cutoff_hz  hf_ratio  quality_score  quality_label  estimated_quality      alerte
01 - Prelude - Suite I en Re Majeur.mp3  320           BitrateMode.CBR  20144      0.1520    100            Excellent      Excellent (~320 kbps)
...

------------------------------------------------------------
STATISTIQUES
------------------------------------------------------------
Bitrate moyen déclaré        : 320 kbps
Cutoff moyen (si détecté)    : 20140 Hz
Ratio HF moyen               : 0.1480
Score qualité moyen          : 98/100
Sans coupure franche         : 0
Pistes douteuses             : 0
```

### Fenêtre de rapport qualité et export PDF

À la fin de l'analyse, la fenêtre **Analyse Qualité** s'ouvre. Vous pouvez la garder ouverte tout en utilisant la fenêtre principale ; une nouvelle analyse la remplace.

Le rapport contient, dans cet ordre :

| Partie | Contenu |
|--------|---------|
| **En-tête** | Pochette (intégrée aux fichiers, sinon `cover`, `folder`, `front` ou `album_image_1` du dossier), titre de l'album, artiste de l'album, année, dossier, date, nombre de fichiers et seuil de chute. |
| **Résultats** | Une ligne par fichier : *Fichier, Débit, Mode, Coupure, Ratio HF, Score, Appréciation, Estimation, Alerte*. Le score est codé en couleur, les pistes douteuses ont un fond orange et les fichiers non analysés un fond rouge. |
| **Signification des colonnes** | Une courte explication de chaque colonne. |
| **Spectrogrammes** | Un par piste douteuse, avec la raison pour laquelle elle a été signalée et la façon de lire l'image. |
| **Synthèse** | Un verdict, les statistiques et la liste des pistes à vérifier. |

Cliquez sur **Sauvegarder en PDF…** pour l'exporter en PDF **A4 paysage**. Le fichier est proposé dans le dossier audio sous le nom `Analyse_Qualite_<nom du dossier>.pdf`. Le PDF a le même contenu que la fenêtre et ne demande aucune bibliothèque supplémentaire. **Fermer** ferme la fenêtre.

### Comment lire les résultats

| Colonne | Signification |
|---------|---------------|
| `bitrate_kbps` | Débit déclaré dans le fichier. |
| `bitrate_mode` | `CBR` (constant) ou `VBR`/`ABR` (variable). |
| `cutoff_hz` | Hauteur où le son est brutalement coupé (valeur la plus basse sur les segments). Vide si aucune coupure nette n'a été trouvée. |
| `hf_ratio` | Part d'énergie haute fréquence (16–20 kHz) par rapport au médium (2–8 kHz). Autour de 0,12 ou plus, c'est sain ; sous 0,05, c'est bas ; sous 0,03, c'est très bas. |
| `quality_score` | Score global de 0 à 100 (voir plus bas). |
| `quality_label` | Libellé du score. |
| `estimated_quality` | Qualité déduite du seul cutoff (tableau ci-dessous). C'est une **indication**, pas une mesure. |
| `alerte` | Un avertissement si le fichier paraît moins bon que son débit déclaré. |

**Qualité estimée d'après le cutoff :**

| Cutoff | Qualité estimée |
|--------|-----------------|
| 19 800 Hz ou plus | Excellent (~320 kbps) |
| 19 500 – 19 799 Hz | Très bon (~256 kbps) |
| 18 500 – 19 499 Hz | Bon (~192 kbps) |
| 17 000 – 18 499 Hz | Moyen (~160 kbps) |
| 15 500 – 16 999 Hz | Faible (~128 kbps) |
| Moins de 15 500 Hz | Très faible (< 128 kbps) |
| Pas de coupure nette | « Pas de coupure franche détectée » |

> **Pas de cutoff trouvé ne veut pas dire « excellent ».** Cela signifie seulement que le vérificateur n'a vu aucune chute brutale. Le fichier n'est alors pas suspecté, mais il n'est pas certifié non plus.

**Score de qualité global**

Le score part de 50 et est ajusté par quatre facteurs :

- le **cutoff** (un cutoff élevé ajoute des points, un cutoff bas en retire ; l'absence de cutoff en ajoute quelques-uns) ;
- la **cohérence avec le débit déclaré** (un cutoff au niveau ou au-dessus de ce que le débit devrait donner ajoute des points ; un cutoff très inférieur en retire) ;
- le **ratio haute fréquence** (un ratio sain ajoute des points, un ratio très bas en retire) ;
- une **pénalité de 20 points** si la piste est signalée comme douteuse.

Le résultat est limité à l'intervalle 0–100 et converti en libellé :

| Score | Libellé |
|-------|---------|
| 85 – 100 | Excellent |
| 70 – 84 | Très bon |
| 55 – 69 | Bon |
| 40 – 54 | Moyen |
| 25 – 39 | Faible |
| 0 – 24 | Très faible |

Un fichier illisible reçoit un score de 0 et le libellé `Erreur`. Le score mesure à quel point la qualité **réelle** correspond au débit **déclaré** ; c'est un guide, pas une mesure de laboratoire.

**Alertes** (une piste est alors marquée *douteuse* et reçoit un spectrogramme) :

| Alerte | Condition |
|--------|-----------|
| ⚠️ FORT SUSPECT (320 kbps avec cutoff bas) | Débit déclaré ≥ 320 kbps et cutoff inférieur à 19 500 Hz |
| ⚠️ Suspect (haut bitrate + cutoff trop bas) | Débit déclaré ≥ 256 kbps et cutoff inférieur à 18 500 Hz |
| ⚠️ Qualité inférieure au bitrate annoncé | Débit déclaré ≥ 192 kbps et cutoff inférieur à 17 000 Hz |
| ⚠️ Énergie HF anormalement faible | Débit déclaré ≥ 192 kbps et `hf_ratio` inférieur à 0,025 |
| ℹ️ Débit faible (< 128 kbps) | Débit déclaré inférieur à 128 kbps (information seulement, non marqué comme douteux) |
| ❌ Fichier illisible | Le fichier ne peut pas être lu comme un MP3 |


[![Quality](img/V2.9.0-Qualité_Faux_MP3.jpg)](img/V2.9.0-Qualité_Faux_MP3.jpg)

### Spectrogrammes

Si au moins une piste est douteuse, un dossier `spectrograms_suspects/` est créé **dans le dossier audio**. Il contient une image par piste douteuse, nommée `<nom du fichier>_suspect.png`, construite à partir des 45 premières secondes de la piste. Une ligne en pointillés montre le cutoff détecté. Un fichier sain montre du son jusqu'à environ 20 kHz ; un fichier douteux montre une bande vide au-dessus du cutoff.

Si aucune piste n'est douteuse, aucun dossier ni aucune image n'est créé.

[![spectogram](img/V2.9.0_Qualité_Faux_MP3_Spectrogramme.jpg)](img/V2.9.0_Qualité_Faux_MP3_Spectrogramme.jpg)

### Messages d'erreur

Les problèmes s'affichent en **rouge** dans le Log, et l'application continue de fonctionner :

- aucun dossier saisi, dossier introuvable, chemin qui n'est pas un dossier, ou accès refusé ;
- aucun fichier MP3 dans le dossier ;
- une bibliothèque Python manquante (le message donne la commande `pip install` à lancer) ;
- un fichier MP3 illisible ou trop court (signalé dans le tableau et à la fin des statistiques, les autres fichiers sont quand même analysés) ;
- toute erreur inattendue.

### Utilisation sans l'interface

Le vérificateur est un module Python ordinaire et peut être testé seul :

```bash
python src/gui/analyse_qualite.py "/home/me/Audio/MP3/"
```

Sa fonction principale est `analyser_dossier(dossier, log=print, seuil_chute=15, jobs=4, on_report=None)`. Elle envoie chaque ligne de sortie à la fonction `log` et retourne `0` si tout s'est bien passé, `1` en cas d'erreur. Si `on_report` est fourni, il reçoit les données structurées qui servent à construire la fenêtre de rapport. La fonction `analyze_one(path)` analyse un seul fichier et est aussi utilisée par la [fenêtre de détails d'une piste](#fenêtre-de-détails-dune-piste). En ligne de commande, il n'y a ni fenêtre de rapport ni PDF.

### Ajuster la sensibilité

Les réglages sont des constantes en haut de `src/gui/analyse_qualite.py` :

| Constante | Défaut | Effet |
|-----------|--------|-------|
| `DROP_DB_DEFAULT` | `15` | Chute minimale (en dB) pour parler de cutoff. Augmentez-la (par ex. 20) si vous avez trop de fausses alertes, diminuez-la (par ex. 10) pour détecter davantage. |
| `SEARCH_MIN_HZ` / `SEARCH_MAX_HZ` | `4000` / `21500` | Plage de hauteurs où le cutoff est cherché. |
| `LOW_BITRATE_KBPS` | `128` | En dessous de ce débit, un message d'information est affiché. |
| `SEGMENT_DURATION` | `20.0` | Durée en secondes de chaque segment analysé. |

---

## Référence des paramètres

[![ref](img/V2.8.2_Tagger_gui_parameters.jpg)](img/V2.8.2_Tagger_gui_parameters.jpg)

| Champ de l'interface | Ligne de commande | Description |
|----------------------|-------------------|-------------|
| Code-Barre * | `BARCODE` (positionnel) | Le code-barres de l'album (EAN/UPC). Obligatoire, sauf avec `--detect-type`. |
| Bouton **loupe** | *(aucun, GUI seulement)* | Ouvre la [recherche de code-barres](#recherche-de-code-barres-bouton-loupe). |
| Dossier audio * | `-f`, `--audio_folder` | Dossier contenant les fichiers MP3. La valeur par défaut est un chemin personnel : renseignez-le toujours vous-même. |
| Niveau de log | `--loglevel` | `DEBUG`, `INFO` (défaut), `WARNING` ou `ERROR`. |
| Ajouter le compositeur au titre | `-c`, `--compositeur` | Ajoute le compositeur au titre de la piste, par ex. `Titre (Compositeur)`, quand Discogs en a un. |
| Genre | `-g`, `--genre` | Impose le genre pour tout l'album. Dans l'interface, c'est une liste modifiable ; un genre absent de la liste doit être confirmé avant d'être ajouté, et un champ vide signifie « utiliser le genre Discogs ». |
| DISCOGS Release ID | `-r`, `--release` | Impose une release Discogs précise. Accepte `30305858` ou `[r30305858]`. |
| Interprète (s) | `-i`, `--interprete` | Impose le nom de l'artiste. Appliqué à toutes les pistes d'un album `NORMAL` ; voir [Détection du type d'album](#détection-du-type-dalbum) pour `MULTI` et `COMPILATION`. |
| Artiste de l'album | `-A`, `--artiste_album` | Impose l'**artiste de l'album** (tag `albumartist` et nom du dossier final). Par défaut : l'artiste de la piste, ou `VA` pour une compilation. |
| Titre album | `-a`, `--album` | Impose le titre de l'album. Optionnel : s'il est omis ou vide, le titre Discogs est utilisé. La valeur est écrite dans le tag `album` de chaque piste et sert aussi au nom du dossier final `Artiste album -- Titre album`. |
| *(aucun)* | `--detect-type` | Détecte le type d'album du dossier `-f`, l'affiche et quitte. Aucun appel Discogs, aucune modification des fichiers. |
| Type d'album | *(automatique)* | Affiche le type détecté (`NORMAL`, `MULTI`, `COMPILATION`). Lecture seule. |
| DISCOGS Token | *(environnement)* | Voir [Obtenir un token Discogs](#obtenir-un-token-discogs). |
| Bouton **Q** | *(aucun, GUI seulement)* | Lance la [vérification de qualité audio](#analyse-de-la-qualité-audio-bouton-q) sur le *Dossier audio* et ouvre le rapport. La vérification seule est aussi disponible : `python src/gui/analyse_qualite.py FOLDER`. |
| **↻ Rafraîchir** | *(aucun, GUI seulement)* | Vide le Log et recharge le tableau, le type d'album et les images. |
| Clic droit sur une miniature | *(aucun, GUI seulement)* | [Change la pochette](#changer-la-pochette). |

---

## Ce qui est écrit dans vos fichiers

### Tags ID3

Les tags sont écrits en **ID3v2.4** (UTF-8). Les anciens tags sont d'abord effacés, mais le **numéro de piste** et le **numéro de disque** sont conservés.

| Tag | Source |
|-----|--------|
| `artist` | `NORMAL` : premier artiste Discogs, ou la valeur de `--interprete`. `MULTI` / `COMPILATION` : l'artiste de chaque fichier d'origine (repli : l'artiste Discogs de la piste, puis l'artiste principal de la release) |
| `albumartist` | `NORMAL` : identique à `artist`, ou `--artiste_album`. `MULTI` : `--artiste_album`, sinon `--interprete`, sinon l'artiste Discogs. `COMPILATION` : `--artiste_album`, sinon `VA` |
| `compilation` | `1` pour un album `COMPILATION`, non écrit sinon |
| `album` | La valeur de `--album` si elle est donnée. Sinon le `title` de la release Discogs |
| `title` | Titre de la piste, précédé du nom de la rubrique/sous-piste s'il y en a un, plus le compositeur avec `-c` |
| `genre` | La valeur de `--genre` si elle est donnée. Sinon le premier genre Discogs, affiché `Classique` pour les sorties *Classical* et `Baroque` quand le style est *Baroque* |
| `date` | `year` de la release |
| `composer` | Crédits avec le rôle *Composed By*, *Written-By* ou *Author* |
| `barcode` | Le code-barres que vous avez saisi |
| `website` | Page Discogs de la release (les trames URL n'acceptent que le Latin-1 : des caractères comme `Œ` sont donc remplacés) |
| `tracknumber`, `discnumber` | Conservés depuis le fichier d'origine |
| Image de pochette | Première image de la release (pochette avant). L'interface permet de la [remplacer](#changer-la-pochette) ensuite |

### Fichiers et dossiers supplémentaires

| Élément | Quand | Rôle |
|---------|-------|------|
| `MP3_SAVE/` | Avant toute modification par le tagger | Sauvegarde des fichiers d'origine |
| `album_image_N.jpg` | Après le tagging | Toutes les images de la release, enregistrées dans le dossier audio |
| `spectrograms_suspects/` | Bouton Q, seulement si une piste est douteuse | Une image de spectrogramme par MP3 douteux, dans le dossier audio |
| `Analyse_Qualite_<dossier>.pdf` | Seulement quand vous sauvegardez le rapport qualité | Rapport PDF, proposé dans le dossier audio |
| `Artiste album -- Album/` | À la fin | Copie de l'album tagué avec un nom propre (`/` dans les noms est remplacé par `-`). L'artiste de l'album est la valeur du tag `albumartist` (`VA` pour une compilation) et la partie album est la valeur de `--album` si elle est donnée, sinon le titre Discogs |

---

## Documentation de l'API Discogs

Le projet utilise l'**[API REST Discogs](https://www.discogs.com/developers/)** publique. Toutes les requêtes sont des requêtes `GET` vers `https://api.discogs.com` et retournent du JSON. Les détails d'authentification et d'en-têtes ci-dessous décrivent `tagger.py` ; la recherche de code-barres envoie le token dans l'en-tête `Authorization` uniquement.

### Authentification et en-têtes

Chaque requête est authentifiée par un **token d'accès personnel**, de deux façons à la fois :

- un en-tête HTTP : `Authorization: Discogs token=<YOUR_TOKEN>`
- un paramètre de requête : `?token=<YOUR_TOKEN>` (sur l'appel de recherche et les téléchargements d'images)

Discogs exige un en-tête **`User-Agent`** descriptif : le script en envoie donc toujours un. Toutes les requêtes utilisent un délai de 10 secondes pour la connexion et de 30 secondes pour la lecture. Le script force aussi **IPv4** pour ses connexions, afin d'éviter de longues attentes quand IPv6 ne fonctionne pas.

### Points d'accès utilisés

| # | Endpoint | Utilisé pour | Appelé depuis |
|---|----------|--------------|---------------|
| 1 | `GET /database/search` | Trouver des releases à partir d'un code-barres | `main()` |
| 2 | `GET /masters/{master_id}` | Résoudre une release *master* en sa release principale | `select_release()` |
| 3 | `GET /releases/{release_id}` | Obtenir les détails complets d'une release | `get_release_data()` |
| 4 | URL d'images retournées par `/releases/{id}` | Télécharger la pochette et toutes les images de l'album | `download_cover_art()`, `download_image()` |

La recherche de code-barres de l'interface (`barcode_search.py`) utilise aussi :

| Endpoint | Utilisé pour |
|----------|--------------|
| `GET /database/search?type=release&artist=…&release_title=…&format=CD&per_page=100` | Lister les éditions CD d'un album et leurs codes-barres |
| `GET /releases/{release_id}` | Compter les pistes de chaque édition |

#### 1. Recherche par code-barres

```text
GET https://api.discogs.com/database/search?barcode=081227819781&page=1
```

Seul le champ `resource_url` de chaque résultat est conservé. Il pointe soit vers une release (`.../releases/123`), soit vers un master (`.../masters/456`).

#### 2. Release master (seulement si le code-barres correspond à plusieurs résultats)

```text
GET https://api.discogs.com/masters/456
```

Le champ `main_release_url` donne la release préférée. Si aucun master ne donne de résultat exploitable, la première release standard valide est utilisée.

#### 3. Détails de la release

```text
GET https://api.discogs.com/releases/123
```

Si vous passez `-r 123`, la recherche n'est pas utilisée pour le choix de la release et cette URL est utilisée directement.

Champs de la réponse lus par le tagger (simplifié) :

```jsonc
{
  "title": "Album title",
  "year": 1998,
  "uri": "https://www.discogs.com/release/123-...",   // web page of the release
  "artists": [ { "name": "Artist name" } ],           // "Various" => COMPILATION
  "genres": ["Electronic"],
  "styles": ["Baroque"],
  "images": [ { "uri": "https://i.discogs.com/..." } ], // first one = cover
  "tracklist": [
    {
      "type_": "track",                 // "track", "heading" or "index"
      "title": "Track title",
      "artists": [ { "name": "Track artist" } ],         // only when it differs from the release
      "extraartists": [ { "name": "Composer", "role": "Composed By" } ]
    },
    {
      "type_": "index",                 // a work split into movements
      "title": "Work title",
      "sub_tracks": [ { "title": "I. Allegro" }, { "title": "II. Adagio" } ]
    }
  ]
}
```

Comment la `tracklist` est interprétée :

| `type_` | Signification | Utilisation |
|---------|---------------|-------------|
| `track` | Une piste normale | Compte pour un fichier et donne un titre (et, s'il est présent, un artiste de piste utilisé sur les albums `MULTI` / `COMPILATION` quand le fichier n'en a pas) |
| `heading` | Un titre de section (par ex. une œuvre ou un nom de disque) | N'est pas une piste. Son titre est ajouté en préfixe aux titres suivants |
| `index` | Une œuvre divisée en mouvements | Chaque entrée de `sub_tracks` compte pour un fichier. Le titre de l'index est utilisé comme préfixe |

#### 4. Images

Les adresses des images viennent de la liste `images` de la release. La pochette est téléchargée une fois pour être intégrée aux fichiers MP3. Ensuite, chaque image est enregistrée dans le dossier audio. Le téléchargement des images exige une requête authentifiée.

### Test rapide avec `curl`

Vous pouvez vérifier votre token et un code-barres sans lancer l'application :

```bash
curl -H "Authorization: Discogs token=YOUR_TOKEN" \
     -H "User-Agent: MyTaggerTest/1.0" \
     "https://api.discogs.com/database/search?barcode=081227819781"
```

### Limites de débit et erreurs

- Discogs limite le nombre de requêtes par minute (environ 60 pour les requêtes authentifiées). Le tagging d'un album normal n'utilise que quelques appels plus un appel par image. Une [recherche de code-barres](#recherche-de-code-barres-bouton-loupe) utilise un appel par page de résultats plus un par release, et gère elle-même cette limite. Si vous taguez beaucoup d'albums à la suite, laissez une courte pause entre eux.
- Si l'appel de **recherche** ne renvoie pas HTTP 200 (par exemple `401` pour un token invalide), le script journalise le code d'état et s'arrête.
- Si un appel de **release** échoue, l'erreur est affichée et le script s'arrête avec un message indiquant qu'aucune donnée n'a été trouvée.
- Si le téléchargement d'une **image** échoue, il est journalisé et le script continue sans cette image.

Pour la référence officielle, voir :

- Recherche dans la base : <https://www.discogs.com/developers/#page:database,header:database-search>
- Release : <https://www.discogs.com/developers/#page:database,header:database-release>
- Release master : <https://www.discogs.com/developers/#page:database,header:database-master-release>
- Authentification et limitation de débit : <https://www.discogs.com/developers/#page:authentication>

---

## Structure du projet

Le code attend cette organisation (l'interface cherche `tagger.py` un dossier au-dessus d'elle-même, et l'icône dans `img/`) :

```text
tagger_gui/
├── run_tagger_gui.sh        # Script de lancement (pyenv + venv + dépendances)
├── requirements.txt         # Dépendances Python
├── README.md
├── README.fr.md
├── img/
│   └── icone2.png           # Icône de l'application
└── src/
    ├── tagger.py            # Moteur de tagging en ligne de commande
    └── gui/
        ├── tagger_gui.py        # Interface graphique Qt6
        ├── analyse_qualite.py   # Vérificateur de qualité MP3 (bouton Q, détails de piste)
        ├── rapport_qualite.py   # Fenêtre de rapport qualité et export PDF
        ├── barcode_search.py    # Recherche de code-barres sur Discogs
        └── barcode_windows.py   # Fenêtre de recherche de code-barres
```

L'interface lance `tagger.py` comme un processus séparé et lui transmet le token par une variable d'environnement : le token n'apparaît donc jamais dans la ligne de commande ni dans le log. Elle appelle aussi `tagger.py --detect-type` pour connaître le type d'album d'un dossier, de sorte que la logique de détection n'existe qu'à un seul endroit.

`analyse_qualite.py`, `rapport_qualite.py`, `barcode_search.py` et `barcode_windows.py` doivent rester dans le même dossier que `tagger_gui.py` : l'interface les importe depuis là quand vous utilisez la fonction correspondante.

Le lecteur de musique mémorise le volume avec `QSettings` de Qt (organisation `tagger`, application `tagger_gui`), stocké dans votre profil utilisateur.

---

## Notes de sécurité

- **Ne versez jamais votre token dans Git.** Si un token a un jour été écrit dans un fichier que vous avez partagé ou poussé sur Git, générez-en un nouveau sur la page développeur de Discogs et révoquez l'ancien.
- **Ne partagez pas les logs `DEBUG`.** Au niveau `DEBUG`, le script journalise l'URL de recherche complète, qui contient le token dans sa chaîne de requête. Utilisez `INFO` quand vous copiez des logs dans un rapport de bug, et relisez le texte avant d'utiliser **Exporter…** sur le Log.
- Un fichier `.gitignore` est recommandé :

  ```text
  __pycache__/
  *.pyc
  .pip_installed
  .env
  venv*/
  .vscode/
  ```

---

## Limitations connues

- Seuls les fichiers **MP3** sont tagués (le script liste `.flac` et `.m4a` comme extensions audio, mais le tagging et le tri ne fonctionnent que sur les MP3). Le tableau et le lecteur ne listent eux aussi que les fichiers `.mp3`.
- Les fichiers sont associés aux pistes Discogs par **numéro de piste** : un fichier mal numéroté recevra donc le mauvais titre. Le script vous avertit quand le nombre de fichiers et le nombre de pistes Discogs diffèrent.
- Pour le tagging à partir d'un code-barres, `tagger.py` ne lit que la **première page** des résultats de recherche. La recherche de code-barres de l'interface ne couvre que les releases **CD**, jusqu'à 500 éditions, et seulement celles pour lesquelles Discogs a un code-barres valide.
- Le changement de pochette se fait **sans sauvegarde et sans annulation**.
- Un dossier doit contenir **un seul album**.
- Le type d'album est **détecté, pas choisi** : il n'existe pas d'option pour le forcer. Si la détection est mauvaise, vous pouvez orienter le résultat avec `-A` (artiste de l'album) et `-i`, ou corriger d'abord les tags artiste et compilation des fichiers d'origine.
- Sur les albums `MULTI` et `COMPILATION`, un fichier sans tag artiste reçoit l'artiste Discogs de cette piste, ou l'artiste principal de la release quand Discogs n'en donne pas.
- Le dossier audio par défaut, en ligne de commande comme dans l'interface, est un chemin personnel. Renseignez le vôtre à chaque fois, ou modifiez-le dans le code.
- Les messages de log de `tagger.py` et de la vérification de qualité, ainsi que les libellés de l'interface, sont en partie en français.
- La vérification de qualité donne une **estimation**. Un enregistrement très calme ou très grave (certaine musique classique ou acoustique) peut ne montrer aucun cutoff net même s'il s'agit d'un mauvais fichier, et un bon fichier peut occasionnellement déclencher une fausse alerte. Un spectrogramme aide à confirmer.
- Elle n'analyse que les **90 premières secondes** de chaque piste (trois segments de 20 secondes dans cet extrait) et ne parcourt **pas** les sous-dossiers (alors que le tableau des pistes, le changement de pochette et le comptage de la recherche de code-barres les incluent). Le segment « fin » est donc la fin de cet extrait, pas la fin de la piste.
- La colonne de couleur *Qualité* du tableau est fondée **uniquement sur le débit déclaré**, alors que le bouton Q examine aussi **le son lui-même**. Les deux peuvent diverger, et le résultat du Q est le plus fiable.
- La fenêtre de détails d'une piste affiche le cutoff et la qualité estimée, mais pas le score global ni le ratio haute fréquence (ceux-ci se trouvent dans les résultats et le rapport du bouton Q).
- Le lecteur de musique joue une piste à la fois : il ne passe pas tout seul à la piste suivante quand une piste se termine.

---

## Dépannage

| Problème | Cause probable et solution |
|----------|----------------------------|
| Erreur `401` dans le log | Le token est faux ou vide. Générez-en un nouveau et réessayez. |
| « Le dossier de sauvegarde existe déjà » | `MP3_SAVE` ou `Artiste album -- Album` existe déjà. Supprimez-le ou renommez-le, puis relancez. Pour `MP3_SAVE`, l'interface propose de le supprimer. |
| « Pas de release trouvé avec ce barcode » | Le code-barres n'est pas sur Discogs, ou il est écrit autrement. Trouvez la release sur le site Discogs et passez son ID avec `-r`. |
| Le nombre de fichiers ne correspond pas au nombre de pistes Discogs | La release trouvée n'est pas la bonne édition. Essayez un autre Release ID avec `-r`. |
| « Impossible de determiner l'artiste » | Discogs n'a pas d'artiste pour cette release et `-i` est vide. Relancez avec `-i "Nom de l'artiste"`, ou avec un autre Release ID. Rien n'a été modifié. |
| Mauvais genre | Utilisez `-g` pour imposer la valeur (interface : liste *Genre*). |
| Mauvais titre d'album (ou vous préférez le vôtre) | Utilisez `-a "Titre de l'album"` (interface : champ *Titre album*) pour imposer la valeur. Elle sert pour le tag `album` et pour le nom du dossier final. |
| Mauvais artiste de l'album ou mauvais nom de dossier | Utilisez `-A "Artiste de l'album"` (interface : champ *Artiste de l'album*). |
| Le type d'album affiché est `COMPILATION` (ou `MULTI`) alors que vous attendiez `NORMAL` | Les fichiers d'origine ont des artistes différents, l'*artiste de l'album* est « Various », ou le tag *Compilation* est posé. Vérifiez les colonnes **Artiste** et **Artiste album**, lancez `--detect-type` pour lire la raison, et corrigez les tags si besoin. |
| `-i` semble ignoré | Sur les albums `MULTI` et `COMPILATION`, l'artiste de chaque piste est conservé et `-i` n'est pas appliqué aux pistes (un avertissement est journalisé). |
| Les cellules *Artiste album* sont rouges ou violettes | L'artiste de l'album est vide, ou différent d'une piste à l'autre. Lancez le tagger, ou imposez-le avec `-A`. |
| Le lecteur ne joue pas, ou le Log affiche `✗ Lecture` | Vérifiez que PyQt6 fournit Qt 6.5 ou plus récent, que le fichier existe toujours, et qu'un périphérique de sortie sonore est disponible sur votre système. |
| Le tagger n'arrive pas à réécrire un fichier sous Windows | Le fichier est encore ouvert dans le lecteur. L'interface le libère avant de s'exécuter ; si vous jouez des fichiers avec un autre programme, fermez-le d'abord. |
| La fenêtre ne s'ouvre pas sous Linux (erreur `xcb`) | Installez la bibliothèque système : `sudo apt install libxcb-cursor0`. |
| `run_tagger_gui.sh` dit que l'environnement virtuel est introuvable | Créez-le avec `pyenv virtualenv 3.11.13 venv_tagger`, ou adaptez `VENV_NAME` et `PYTHON_VERSION` en haut du script. |
| Bouton Q : « Bibliothèque manquante » dans le log | Un paquet de la vérification de qualité n'est pas installé. Lancez `pip install -r requirements.txt` dans l'environnement `venv_tagger`. |
| Bouton Q : `libbz2.so.1.0: cannot open shared object file` | Le système fournit `libbz2.so.1` mais Python cherche `libbz2.so.1.0`. `run_tagger_gui.sh` corrige cela automatiquement. Si vous lancez l'interface directement, exécutez : `mkdir -p ~/.local/lib && ln -s /lib64/libbz2.so.1 ~/.local/lib/libbz2.so.1.0 && export LD_LIBRARY_PATH="$HOME/.local/lib:$LD_LIBRARY_PATH"`. |
| Bouton Q : « Aucun fichier MP3 trouvé » | Le *Dossier audio* ne contient aucun `.mp3` directement (les sous-dossiers ne sont pas parcourus). Vérifiez le chemin. |
| Bouton Q : « Fichier trop court pour être analysé » | La piste dure moins de 8 secondes. Elle est signalée comme une erreur mais n'arrête pas les autres fichiers. |
| Loupe : « Aucun CD avec code-barre trouvé » | Vérifiez l'orthographe de l'artiste et du titre, ou raccourcissez le titre. Les releases qui ne sont pas des CD ou n'ont pas de code-barres valide ne sont pas listées. |
| Loupe : « Token Discogs refusé » | Le token est faux ou a été révoqué. Corrigez le champ **DISCOGS Token**. |
| « Pochette : attendez la fin du traitement en cours » | Attendez la fin du tagger ou de l'analyse qualité, puis réessayez. |
| Le bouton Q signale un fichier que vous pensez bon | Ouvrez son spectrogramme dans `spectrograms_suspects/`. Si le son monte réellement dans les aigus, augmentez `DROP_DB_DEFAULT` (voir [Ajuster la sensibilité](#ajuster-la-sensibilité)). |
| Le cutoff reste sur « Calcul en cours… » dans la fenêtre de détails | L'analyse spectrale est encore en cours (elle peut prendre quelques secondes), ou `librosa` est absent, auquel cas un message d'erreur remplace le texte. |
| Aucune boîte de dialogue de token n'apparaît quand on lance `tagger.py` seul | Tkinter n'est pas installé. Le token est alors demandé dans le terminal. |

---

## Crédits

Les données et les images des albums sont fournies par [Discogs](https://www.discogs.com). Ce projet n'est ni affilié à Discogs ni approuvé par Discogs. Merci de respecter les [conditions d'utilisation de l'API Discogs](https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use).


## **Licence**

Ce programme est un logiciel libre : vous pouvez le redistribuer et/ou le modifier selon les termes de la Licence Publique Générale GNU telle que publiée par la Free Software Foundation, soit la version 3 de la Licence, soit (à votre convenance) toute version ultérieure.

Ce programme est distribué dans l'espoir qu'il sera utile, mais SANS AUCUNE GARANTIE ; sans même la garantie implicite de COMMERCIALISATION ou d'ADÉQUATION À UN OBJECTIF PARTICULIER. Consultez la Licence Publique Générale GNU pour plus de détails.

Vous devriez avoir reçu une copie de la Licence Publique Générale GNU avec ce programme. Si ce n'est pas le cas, consultez <https://www.gnu.org/licenses/>.

*Texte original en anglais ; cette traduction est fournie à titre indicatif, seule la version anglaise fait foi.*

Copyright (C) 2026 Jean-Marc DIGNE
