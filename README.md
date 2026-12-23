🇬🇧 English | [🇫🇷 Français](README.fr.md)

# Tagger GUI – Discogs Audio Tagger

[![Banner](img/homeworkdirartifactsbannerstagger_banner_1.png)](img/homeworkdirartifactsbannerstagger_banner_1.png)

Tagger GUI is a small desktop application that **automatically tags your MP3 albums** using the [Discogs](https://www.discogs.com) music database.

You give it the **barcode** printed on the back of a CD and the **folder** that contains the ripped MP3 files. It finds the album on Discogs, then writes the correct artist, album, track titles, genre, year, composer and cover art into every file. It also detects the **type of album** (normal, multi-artist or compilation), shows you the resulting tags and the audio quality of each track in a table, and lets you **listen to the tracks**, **inspect their details**, and **browse the album images**.

If you do not have the barcode at hand, the application can **search for it on Discogs** from the artist and album title. It can also produce an **audio quality report** (exportable to PDF) and **replace the cover art** of all the tracks with one of the album images.

[![tagger_GUI](img/V2.8.2_Tagger_gui_full.jpg)](img/V2.8.2_Tagger_gui_full.jpg)

 
The project has these parts:

| File | Role |
|------|------|
| `src/tagger.py` | The engine. A command-line script that talks to Discogs and writes the ID3 tags. It can be used on its own. |
| `src/gui/tagger_gui.py` | The Qt6 graphical interface. It collects the parameters, runs `tagger.py` in the background, displays the log, the tag table, the album images, the track details and the music player, and changes the cover art. |
| `src/gui/analyse_qualite.py` | The audio quality checker used by the **Q button** and by the track details window. It detects "fake" high-bitrate MP3 files. It can also be used on its own. |
| `src/gui/rapport_qualite.py` | The **quality report window** and its PDF export. |
| `src/gui/barcode_search.py` | The Discogs **barcode search** (no interface). |
| `src/gui/barcode_windows.py` | The **barcode search window** opened by the magnifier button. |

---

## Table of contents

1. [Features](#features)
2. [How it works](#how-it-works)
3. [Prerequisites](#prerequisites)
4. [Installation and Python setup](#installation-and-python-setup)
5. [Getting a Discogs token](#getting-a-discogs-token)
6. [Usage](#usage)
7. [Barcode search (magnifier button)](#barcode-search-magnifier-button)
8. [Album type detection](#album-type-detection)
9. [The graphical interface in detail](#the-graphical-interface-in-detail)
   - [Track table](#track-table)
   - [Context menus](#context-menus)
   - [Track details window](#track-details-window)
   - [Music player](#music-player)
   - [Album images and image viewer](#album-images-and-image-viewer)
   - [Changing the cover art](#changing-the-cover-art)
   - [Log panel and large Log window](#log-panel-and-large-log-window)
   - [Keyboard and mouse shortcuts](#keyboard-and-mouse-shortcuts)
10. [Audio quality check (Q button)](#audio-quality-check-q-button)
    - [Quality report window and PDF export](#quality-report-window-and-pdf-export)
11. [Parameters reference](#parameters-reference)
12. [What gets written to your files](#what-gets-written-to-your-files)
13. [Discogs API documentation](#discogs-api-documentation)
14. [Project layout](#project-layout)
15. [Security notes](#security-notes)
16. [Known limitations](#known-limitations)
17. [Troubleshooting](#troubleshooting)

---

## Features

**Tagging**

- Finds an album on Discogs from its **barcode**, or from a **Release ID** you force manually.
- Writes ID3 tags (ID3v2.4, UTF-8): artist, album artist, album, title, genre, year, composer, barcode and Discogs web page.
- **Detects the album type** (`NORMAL`, `MULTI` or `COMPILATION`) from the existing tags and tags each file accordingly: per-track artists are kept on multi-artist albums, the *Compilation* flag is set on compilations, and the album artist is `VA` when relevant.
- Lets you **force** the genre, the release, the performer (`-i`), the **album artist** (`-A`) and the **album title** (`-a`, used for the tag and for the final folder name).
- Embeds the **front cover** in every MP3 and downloads **all album images** into the folder.
- Handles **multi-disc albums**, **classical releases** with headings and sub-tracks, and optional **composer names in track titles**.
- Fills in missing track numbers and titles from the file names before tagging, and keeps existing track/disc numbers.
- **Makes a backup** of your folder before changing anything.

**Graphical interface**

- **Barcode search** on Discogs from the artist and album title, with the number of tracks of each edition.
- **Cover art change**: apply any album image to all the MP3 files with a right-click.
- Offers to delete an existing `MP3_SAVE` folder before tagging.
- Colour-coded **track table** with resizable columns and a dedicated **Album artist** column with consistency alerts.
- **Album type** label with colour code, detected automatically when you choose a folder.
- **Track details window**: technical information, all ID3 tags, embedded cover and estimated cut-off of a track.
- **Music player**: play, pause, stop, previous, next, position and volume, right inside the window.
- **Album image viewer** (carousel): auto-sized thumbnails and a resizable full-size viewer with previous/next buttons.
- **Log panel** with a right-click menu (copy, export, clear, select all) and a **large detached Log window**.
- **Genre list** with confirmation before adding a new genre.
- Window title shows the version of `tagger.py` in use.

**Audio quality**

- Colour-coded quality column based on the declared bitrate.
- **Q button:** checks whether your MP3 files are really as good as their bitrate claims, by analysing three segments of each track, looking for the sharp high-frequency cut-off typical of low-quality sources re-encoded at a high bitrate, measuring the high-frequency energy ratio, and computing a **global quality score from 0 to 100**. A spectrogram image is created only for doubtful tracks.
- **Quality report** in its own window, with album information, results, column explanations, spectrograms and a summary, **exportable to PDF**.

**Security**

- The Discogs token is **never stored in the code**. It is read from an environment variable or typed in a dialog box (or in the masked GUI field).

---

## How it works

[![Pipeline](img/Pipeline_tagger_MP3.jpg)](img/Pipeline_tagger_MP3.jpg)

In order, the script does the following:

1. Reads the parameters and gets the Discogs token.
2. Checks that the folder exists and contains MP3 files.
3. Sets read/write permissions on the files in the folder.
4. **Detects the album type** from the artist tags of the original files, and remembers the original artist of each file (the old tags are erased when new ones are written). See [Album type detection](#album-type-detection).
5. **Copies the original folder to `MP3_SAVE`** (next to your audio folder) so you can always go back.
6. Adds a track number and a title (taken from the file name) to any file that has no track number.
7. Searches Discogs for the barcode. If several releases match, it uses the main release of the matching *master* release, or otherwise the first valid release. You can override this with `-r`.
8. Downloads the release details. If Discogs lists the artist as "Various", the album type is switched to `COMPILATION`.
9. Computes **once** the track artist and the album artist (used for the tags and for the final folder name), depending on the album type. It stops with a clear message, before touching any tag, if no artist can be found.
10. Compares the number of tracks on Discogs with the number of files, and warns you if they differ.
11. Builds the track titles. Headings and sub-tracks (common on classical albums) are added as a prefix. With `-c`, the composer is added in brackets. With `-a`, the album title you typed replaces the Discogs one.
12. Writes the tags and the cover into each file. Files are matched to Discogs tracks in **track-number order** (and disc number order for multi-disc albums).
13. Downloads every album image into the folder as `album_image_1.jpg`, `album_image_2.jpg`, and so on.
14. Prints a table of the final tags.
15. **Copies the tagged folder to `Album artist -- Album`** (in the parent directory of your audio folder).
16. Reports the bitrate, sample rate and quality of every track.

---

## Prerequisites

| Requirement | Details |
|-------------|---------|
| **Python** | 3.10 or newer (the project was developed with 3.11). |
| **Operating system** | Linux is the reference platform (the helper script `run_tagger_gui.sh` is a Bash script). macOS and Windows should work when you run the Python files directly. |
| **Discogs account** | Free. Needed to generate a personal access token. |
| **Internet access** | To reach `api.discogs.com`. |
| **MP3 files** | One album per folder. Only `.mp3` files are tagged. |
| **Python packages** | `PyQt6` (with its `QtMultimedia` module, used by the music player), `mutagen`, `requests`, `tabulate`, plus `numpy`, `pandas`, `librosa`, `soundfile`, `matplotlib` and `tqdm` for the quality check (see below). |
| **Qt version** | Qt 6.5 or newer, for the FFmpeg playback backend used by the music player (the pinned `PyQt6>=6.10.0` is fine). |
| **Audio output** | A working sound output device, for the music player. |
| **Tkinter** *(optional)* | Used for the token dialog when you run `tagger.py` on its own. If it is missing, the script asks for the token in the terminal instead. |

---

## Installation and Python setup

### 1. Get the code

```bash
git clone https://github.com/<your-user>/tagger_gui.git
cd tagger_gui
```

### 2. Create a virtual environment

A virtual environment keeps the project's libraries separate from the rest of your system.

**With the standard `venv` module:**

```bash
python3 -m venv venv_tagger
source venv_tagger/bin/activate        # Windows: venv_tagger\Scripts\activate
```

**Or with `pyenv` (what `run_tagger_gui.sh` expects):**

```bash
pyenv install 3.11.13
pyenv virtualenv 3.11.13 venv_tagger
pyenv activate venv_tagger
```

### 3. Install the dependencies

The `requirements.txt` file at the root of the project contains:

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

Install it:

```bash
pip install -r requirements.txt
```

> The quality-check packages (especially `librosa`) are fairly large, so the first installation can take a few minutes.

### 4. Linux only: Qt system library

Recent versions of Qt 6 need one system library on Linux. On Debian or Ubuntu:

```bash
sudo apt install libxcb-cursor0
```

---

## Getting a Discogs token

The Discogs API requires authentication to download images and to avoid strict rate limits.

1. Log in to Discogs.
2. Open **Settings → Developers**: <https://www.discogs.com/settings/developers>
3. Click **Generate new token** and copy it.

Treat the token like a password. Do not commit it to Git or paste it into a public place.

### How the application finds your token

The token is looked up in this order, and the first one found is used:

| Order | Source | Applies to |
|-------|--------|-----------|
| 1 | The **DISCOGS Token** field in the GUI (shown as `*****`; pre-filled if an environment variable is set) | GUI |
| 2 | The environment variable **`TOKEN_DISCOGS`** or **`DISCOGS_TOKEN`** | GUI and `tagger.py` |
| 3 | A **dialog box** asking you to type it (hidden input) | GUI and `tagger.py` |

The GUI accepts both variable names (`DISCOGS_TOKEN` is read first if both are set) and uses `DISCOGS_TOKEN` to pass the token to `tagger.py`. In the GUI, the dialog box appears when you click **▶ Exécuter Tagger** or the magnifier button and no token is available. The token you type is kept in the field until you close the application.

If you cancel the dialog or leave the token empty, nothing runs and an error is shown.

---

## Usage

### Option A – Graphical interface (recommended)

**With the launcher script (Linux/macOS):**

```bash
# The token is asked in a dialog box
./run_tagger_gui.sh

# The token is taken from the environment, so no dialog box
TOKEN_DISCOGS="your_token_here" ./run_tagger_gui.sh
```

To avoid typing it each time, you can add this line to your `~/.bash_profile` (or `~/.bashrc`):

```bash
export TOKEN_DISCOGS="your_token_here"
```

The launcher loads `pyenv`, activates the `venv_tagger` environment, installs the dependencies from `requirements.txt` if needed, applies the `libbz2` workaround if it is needed (see [Troubleshooting](#troubleshooting)), and starts the application.

**Or directly with Python:**

```bash
source venv_tagger/bin/activate
python src/gui/tagger_gui.py
```

**Using the window:**

1. Choose the **audio folder** (required): type the path and press Enter, or use the **…** button. The track table, the album images and the **album type** refresh automatically, and the Log is cleared.
2. Enter the **barcode** (required), or click the **magnifier button** to [search for it on Discogs](#barcode-search-magnifier-button). Optionally set the genre, release ID, performer, album artist, **album title**, or tick *Ajouter le compositeur au titre* (add the composer to the title). Empty fields are ignored and the Discogs values are used.
3. Click **▶ Exécuter Tagger**. If a `MP3_SAVE` folder already exists, a dialog asks whether to delete it first (see the note below).
4. Follow the colour-coded log at the bottom. Errors are red, warnings orange.
5. When it finishes, the **track table** on the right and the **album images** on the left refresh automatically.
6. Check the result: the **Qualité** column is colour-coded from red (low) to green (excellent), and the **Artiste album** column warns you if the album artist is empty or different between tracks. **↻ Rafraîchir** clears the Log and reloads the table and the images at any time.
7. **Right-click** a track to see its details or to play it. **Double-click** a track to open its details. Click an image thumbnail to open it full size.
[![details](img/V2.8.2_Tagger_gui_détail.jpg)](img/V2.8.2_Tagger_gui_détail.jpg)
8. Click the green **Q** button, next to the folder field, to check the real quality of the MP3 files and get a [quality report](#audio-quality-check-q-button).[![qualité](img/V2.8.2_Tagger_gui_Qualité.jpg)](img/V2.8.2_Tagger_gui_Qualité.jpg)
9. To use another picture as cover art, **right-click an image thumbnail** (see [Changing the cover art](#changing-the-cover-art)).

### Option B – Command line

```bash
python src/tagger.py BARCODE -f "/path/to/album/folder" [options]
```

Examples:

```bash
# Simple case
python src/tagger.py 081227819781 -f "/home/me/Audio/MP3" --loglevel=DEBUG

# Barcodes with spaces must be quoted; add composer names to titles
python src/tagger.py "3 149020 949252" -f "/home/me/Audio/MP3" --compositeur

# Force genre, release and performer
python src/tagger.py "3 149020 949252" -f "/home/me/Audio/MP3" \
    --genre "Chanson Française" --release 30305858 --interprete "Michel Jonasz"

# Force the album title (used for the album tag and for the final folder name)
python src/tagger.py 081227819781 -f "/home/me/Audio/MP3" --album "My Album Title"

# Force the album artist (tag and final folder name), e.g. for a compilation
python src/tagger.py 081227819781 -f "/home/me/Audio/MP3" --artiste_album "Various Artists"

# Only detect the album type of a folder: no Discogs call, nothing is modified
python src/tagger.py --detect-type -f "/home/me/Audio/MP3"
```

Use `python src/tagger.py --help` for the built-in help.

> **Important:** each run needs a **clean folder**. The command line stops with an error if `MP3_SAVE` (or the final `Album artist -- Album` folder) already exists next to your audio folder.
>
> In the **GUI**, when `MP3_SAVE` already exists, a dialog asks whether to delete it. **Oui** deletes it and tagging starts; **Non** (the default) cancels the run so that you can handle it yourself. Deleting is permanent: `MP3_SAVE` holds the original files of the previous run. An existing `Album artist -- Album` folder must still be renamed or deleted by hand.

---

## Barcode search (magnifier button)

The green **magnifier** button, next to the *Code-Barre* field, opens the **Recherche Code-Barre** window. Use it when you do not have the CD barcode at hand.

[![barcode_search](img/V3.0.0_Barcode_search.jpg)](img/V3.0.0_Barcode_search.jpg)

**Search**

1. **Artiste de l'Album** and **Titre de l'album** are pre-filled when the audio folder is named `Artist -- Title` (`VA` becomes `Various`). Otherwise, type them. Both are required.
2. Click **Recherche ...** or press Enter. Only **CD** releases are searched.

**Results**

| Column | Content |
|--------|---------|
| **Code-barre** | EAN-13 or UPC-A code. Entries with a wrong check digit, and other markings stored by Discogs in the same field, are discarded. |
| **Release ID** | Discogs release number. |
| **Année** | Release year. |
| **Pays / Région** | Country or region of the edition. |
| **Nb Pistes** | Number of tracks of the release (all discs). |

- A row is **green** when the release has as many tracks as there are MP3 files in the audio folder (sub-folders included).
- Hover over a cell to see the release title and catalogue number. Click a column header to sort.
- **Double-click a row** to copy the barcode into *Code-Barre* and the release number into *DISCOGS Release ID*, then close the window. The tagger will then use exactly this edition.

**Good to know**

- Track counts are read one release at a time, in the background. After the first 30, the application waits about 1 second between requests to stay within the Discogs rate limit. If the limit is reached, it pauses for one minute, then resumes. `?` means the number is unavailable.
- At most **500 editions** (5 pages of 100) are read. If there are more, the window says the list is incomplete: make the search more precise.
- Errors (refused token, no network, rate limit) are shown in the status bar of the window and in the Log.
- The *Code-Barre* and *DISCOGS Release ID* fields are **not** cleared when you choose another folder. Check them before tagging the next album.

---

## Album type detection

Before changing any tag, `tagger.py` looks at the artist tags of the **original** files and decides which kind of album it is. The type changes how the artist tags and the final folder name are built.

| Type | Meaning | Colour in the GUI |
|------|---------|-------------------|
| `NORMAL` | One artist for the whole album | green |
| `MULTI` | Several artists, but one of them clearly dominates (for example an album with a few guests) | orange |
| `COMPILATION` | Many different artists, or the album is explicitly marked as a compilation | purple |

### How the type is decided

1. **Explicit signs of a compilation come first.** The album is a `COMPILATION` if:
   - an *album artist* tag is `Various Artists`, `Various`, `VA`, `V.A.`, `Divers`, `Artistes divers` or `Compilation`, or
   - the *Compilation* tag (`TCMP`) is `1` on at least one file, or
   - Discogs lists the release artist as "Various" (this is checked after the Discogs call and can switch the type).
2. **Otherwise the track artists are compared** (files without an artist are ignored):
   - only one artist for all tracks → `NORMAL`;
   - two or more artists, and the **dominant artist covers at least 60 % of the tracks** → `MULTI`;
   - otherwise → `COMPILATION`.

Co-artists are split before comparing (`A & B`, `A feat. B`, `A, B`, `A et B`, `A / B`…), so "Simon & Garfunkel" counts as two names. If no file has an artist at all, the album is treated as `NORMAL` and the artist is taken from Discogs.

### What changes for each type

| | `NORMAL` | `MULTI` | `COMPILATION` |
|---|---|---|---|
| **Track artist** (`artist`, TPE1) | Discogs artist, or `-i` | Artist of **each original file**; if empty, the Discogs artist of that track; otherwise the main release artist | Same as `MULTI` |
| **Album artist** (`albumartist`, TPE2) | Same as the track artist, or `-A` | `-A`, otherwise `-i`, otherwise the Discogs artist | `-A`, otherwise **`VA`** |
| **Compilation tag** (TCMP) | not set | not set | **`1`** |
| **`-i` option** | Applied to all tracks | Not applied to tracks (used as album artist if `-A` is absent) | Ignored (a warning is logged) |
| **Final folder name** | `Artist -- Album` | `Album artist -- Album` | `VA -- Album` |

### Detection only

```bash
python src/tagger.py --detect-type -f "/path/to/album/folder"
```

This prints two lines and exits, without calling Discogs and without modifying anything:

```text
ALBUM_TYPE = MULTI (3 artistes differents, artiste dominant 'X' sur 75 % des pistes (seuil 60 %) - 3 artiste(s) distinct(s) sur 12 fichier(s))
ALBUM_DOMINANT_ARTIST = X
```

The barcode is not needed in this mode.

### In the GUI

- The **Type d'album** label under the folder field shows the type in its colour. Hover it to see the reason.
- The type is detected automatically when you choose a folder, and each time you refresh the table. The result is also written to the Log.
- After a tagger run, the GUI shows the type detected on the **original** files (the tags have been rewritten since, so a new detection would give a different answer).
- The placeholders of the **Interprète** and **Artiste de l'album** fields adapt to the type (for example "conservé par piste" for `MULTI` and `COMPILATION`, `VA` for a compilation). They never overwrite what you typed.

---

## The graphical interface in detail

The window has three zones: the **parameters** and the **album images** on the left, the **track table** on the right, and the **Log** at the bottom. The music player appears under the Log when you play a track. The vertical handle between the left and right panels can be dragged to resize them (it turns blue when you point at it).

### Track table

Columns: **Fichier**, **N°**, **Titre**, **Artiste**, **Artiste album**, **Album**, **Genre**, **Qualité**.

- Columns are **resizable** with the mouse. Their width is fitted to the content at each refresh (up to 450 px), and you can then adjust it.
- **Artiste album** cells are highlighted: **red** with `(vide)` when the album artist is empty, **purple** when it differs between tracks. A message under the table summarises the check (green when consistent, orange with the list of differing values otherwise).
- **Qualité** is based on the declared bitrate:

  | Declared bitrate | Label | Colour |
  |------------------|-------|--------|
  | 300 kbps or more | Excellente | dark green |
  | 240 – 299 kbps | Très bonne | light green |
  | 180 – 239 kbps | Bonne | yellow |
  | 120 – 179 kbps | Moyenne | orange |
  | Under 120 kbps | Faible | red |

- The track being played shows a **▶ icon** and a **bold** file name.
- The table is sorted by track number. It also lists the MP3 files of sub-folders.

### Context menus

**Track table** (right-click on a track):

| Item | Action |
|------|--------|
| **Affiche détails** | Opens the [track details window](#track-details-window). Double-clicking a track does the same. |
| **▶ Jouer** | Plays the track in the [music player](#music-player). |

**Log** (right-click in the Log panel or in the large Log window):

| Item | Action |
|------|--------|
| **Copier** | Copies the selected text (plain text, no colours). Greyed out when nothing is selected. |
| **Exporter…** | Saves the selected text to a UTF-8 `.txt` file (default name `tagger_log.txt`). Greyed out when nothing is selected. |
| **Nettoyer** | Clears the Log. |
| **Agrandir** | Opens the [large Log window](#log-panel-and-large-log-window). |
| **Sélectionner tout** | Selects the whole Log. |

### Track details window

Opened from the track table (right-click → **Affiche détails**, or double-click). It is **non-modal**: you can open several of them and keep working in the main window.

- **Cover:** the front cover embedded in the file, with its size in pixels, type and weight. If the file has no cover, a message says so.
- **Technical information:** file name, folder, size, duration, bitrate (and CBR/VBR mode), sample rate, channels (stereo, joint stereo…), MPEG version and layer, and the encoder when known.
- **Cut-off and estimated quality:** computed in the background (the spectral analysis takes a moment), so the window opens immediately and shows "Calcul en cours…" until the result arrives. The estimate is the same as the one used by the [Q button](#audio-quality-check-q-button), including its alert if the track looks suspicious.
- **ID3 tags:** a table of every ID3 frame of the file (title, artist, album artist, album, track and disc number, genre, date, composer, website, custom tags…), except pictures. Main frames come first, with readable names. Long values (such as lyrics) are shortened in the table; the tooltip shows the full value.

You can close the window while the analysis is running; it finishes quietly in the background.

### Music player

A player bar sits at the bottom of the window. It is hidden until you play a track (right-click → **▶ Jouer**).


[![player](img/V3.0.0_MP3_Player.jpg)](img/V3.0.0_MP3_Player.jpg)

| Control | Action |
|---------|--------|
| ⏮ / ⏭ | Previous / next track, in the order of the table. Greyed out at the first and last track. |
| ▶ / ⏸ | Play / pause. The icon follows the state. |
| ⏹ | Stop and go back to the beginning of the track. |
| Position slider | Shows the progress. Drag it, or **click anywhere** on it to jump to that point. The time is shown as `elapsed / total`. |
| Volume slider | Perceptual (logarithmic) volume. The value is **remembered** between two launches. |
| ✕ | Stops the playback and hides the player. |

Good to know:

- The **space bar** toggles play/pause while the player is visible (except when you are typing in a text field).
- The player uses Qt's `QMediaPlayer` with the FFmpeg backend (Qt 6.5 or newer), so it behaves the same on Linux and Windows.
- When you click **▶ Exécuter Tagger** or choose another folder, playback is stopped and the file is released. This matters on Windows, where a file being played cannot be renamed or rewritten.
- Playback errors are shown in the Log in red, starting with `✗ Lecture`.

### Album images and image viewer

The **Images album** zone on the left shows every image of the folder (`.jpg`, `.jpeg`, `.png`, `.bmp`, `.gif`), such as the `album_image_N.jpg` files downloaded by the tagger. Images are sorted in natural order (`album_image_2` comes before `album_image_10`).


[![images_album](img/V2.8.2_Tagger_gui_Images_album.jpg)](img/V2.8.2_Tagger_gui_Images_album.jpg)

**Thumbnails**

- The grid is chosen automatically to show the images **as large as possible**, without scrolling, as long as each cell stays at least 100 px wide. If there are too many images, square cells and a vertical scroll bar are used instead.
- The layout follows the size of the panel when you resize the window or move the splitter.
- A thumbnail gets a blue frame when you point at it. Click it to open the viewer, or right-click it to [use it as cover art](#changing-the-cover-art).

**Viewer (carousel)**

[![carrousel](img/V3.0.0_carrousel_pochettes.jpg)](img/V3.0.0_carrousel_pochettes.jpg)

- Opens in its own window, at **80 % of the screen height** (and at most 95 % of the screen width), centred on the screen of the main window.
- The window is **resizable** (corners, edges, maximise button). The image always keeps its proportions.
- The **`<`** and **`>`** buttons, drawn on top of the image, go to the previous and next image of the album. They are greyed out on the first and last image. The title bar shows the file name and the position (for example `album_image_3.jpg (3/6)`).
- If you did not resize the window, each new image takes the default size; if you did, your size is kept.
- The viewer is **non-modal**: several images can be open at the same time. Clicking an image that is already open brings its window to the front.
- Press **Esc** or click the window's close button to close it.
- Viewers are closed when the images are refreshed (after a tagger run or a refresh), because the files may have changed.

### Changing the cover art

**Right-click a thumbnail** → **Choisir cette image comme pochette** (use this image as cover art). The chosen thumbnail gets a thick blue frame while the menu is open.

A confirmation shows the number of tracks concerned. If the tagged `Album artist -- Album` copy is found next to the audio folder, the box **Appliquer aussi au dossier** (also apply to that folder) is offered, ticked by default.

What happens:

- **All pictures** embedded in each MP3 are removed, and the chosen image is added as **front cover** (ID3v2.4). MP3 files in sub-folders are included.
- A JPEG or PNG of at most 1024 px on its longest side is used as it is. A larger image is reduced to 1024 px and saved as JPEG (the Log tells you); other formats are converted to JPEG. The image file in the folder is not modified.
- Playback is stopped, and the Log reports how many tracks were updated in each folder.
- It is not possible while the tagger or the quality check is running.

> **No backup is made and there is no undo:** the previous cover art is permanently replaced. `MP3_SAVE` is not modified.

### Log panel and large Log window

The Log shows what `tagger.py` prints, plus messages from the GUI, with colours: errors in red, warnings in orange, debug messages in grey, the launched command in blue.

- Right-click for the [Log menu](#context-menus).
- **Agrandir** opens a **large Log window** (1100 × 700, resizable, with maximise button). It starts with a copy of the Log and then stays **synchronised** with the panel: new lines appear in both, and clearing one clears the other. It has its own right-click menu (where **Agrandir** is greyed out because it is already open) and a **Fermer** button. Only one such window can be open; asking again brings it to the front.
- The Log is cleared at the start of each tagger run, when you choose another folder and when you click **↻ Rafraîchir**. The table refresh at the end of a tagger run does not clear it. While a quality check is running, **↻ Rafraîchir** is ignored.
- While the quality check runs, line wrapping is turned off so the results table stays aligned.

[![log](img/V2.8.2_Tagger_gui_Log.jpg)](img/V2.8.2_Tagger_gui_Log.jpg)

### Keyboard and mouse shortcuts

| Action | Shortcut |
|--------|----------|
| Play / pause | **Space** (when the player is visible and no text field has the focus) |
| Open track details | **Double-click** a track, or right-click → **Affiche détails** |
| Play a track | Right-click → **▶ Jouer** |
| Use an image as cover art | **Right-click** a thumbnail |
| Pick a barcode search result | **Double-click** the row |
| Start a barcode search | **Enter** in the search window |
| Jump in the track | **Click** on the position slider |
| Next / previous image | **`>`** / **`<`** buttons in the image viewer |
| Close the viewer or the large Log window | **Esc** |
| Resize the panels | Drag the **splitter handle** between left and right |
| Resize a table column | Drag the separator in the table header |

---

## Audio quality check (Q button)

The green **Q** button, next to the *Dossier audio* field, checks the MP3 files of that folder. While the analysis runs, a waiting window with an animated bar is displayed. The results are then shown in the [quality report window](#quality-report-window-and-pdf-export) and also printed in the **Log** area. Nothing is written to your tags, and **no CSV report is created**.

It does not change your files. You can use it before or after tagging.

[![Q](img/V2.9.0_Quality_Analisys_With_Suspects_Spectrograms.jpg)](img/V2.9.0_Quality_Analisys_With_Suspects_Spectrograms.jpg)


### Why it is useful

The *Qualité* column of the table only reads the **declared bitrate** (for example 320 kbps). But a low-quality file can be re-encoded at 320 kbps without gaining any quality: the label says "320" while the sound is not better than 128 kbps.

A low-quality MP3 has a typical sign: the sound **stops abruptly at a given pitch**, like a cut with scissors (for example at 16 kHz, where a real 320 kbps file goes up to about 20 kHz). The checker looks for this cut-off, and also measures how much high-frequency energy the track really contains.

### What it does

1. Reads the MP3 files directly in the *Dossier audio* folder (sub-folders are **not** scanned).
2. Reads the technical information of each file: bitrate, bitrate mode (CBR/VBR), sample rate, channels, duration.
3. Loads the **first 90 seconds** of each file once (mono, 44.1 kHz) and analyses **three segments of 20 seconds**: one at the beginning, one in the middle and one at the end of that 90-second excerpt. A track of 25 seconds or less is analysed as a single segment, and a track shorter than 8 seconds is reported as too short.
4. In each segment, looks for the **largest sudden drop in sound level** between 4,000 Hz and 21,500 Hz. If the drop is at least **15 dB**, it is a clear cut-off. The **lowest** cut-off found among the segments is kept (the most pessimistic one). Its frequency (`cutoff_hz`) is turned into an estimated quality.
5. Computes the **high-frequency ratio** (`hf_ratio`): the average level between 16 and 20 kHz divided by the average level between 2 and 8 kHz, as the median of the segments. A very low value means the top of the spectrum is almost empty.
6. Compares these measures with the declared bitrate and raises an alert if they do not match.
7. Computes a **global quality score from 0 to 100** with a label.
8. Creates a **spectrogram** (a picture of the sound by pitch over time) **only for doubtful tracks**.
9. Prints a table of results and a few statistics in the Log, and opens the report window.

The files are analysed in parallel (4 at a time), in the background. The waiting window cannot be closed before the end of the analysis, and the Q button is greyed out meanwhile. The Log colours help you read it: red for errors (`❌`), orange for warnings (`⚠️`), green for success (`✅`).

### Example of result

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

### Quality report window and PDF export

When the analysis ends, the **Analyse Qualité** window opens. You can keep it open while using the main window; a new analysis replaces it.

The report contains, in this order:

| Part | Content |
|------|---------|
| **Header** | Cover art (embedded in the files, otherwise `cover`, `folder`, `front` or `album_image_1` from the folder), album title, album artist, year, folder, date, number of files and drop threshold. |
| **Résultats** | One line per file: *Fichier, Débit, Mode, Coupure, Ratio HF, Score, Appréciation, Estimation, Alerte*. The score is colour-coded, doubtful tracks have an orange background and files that could not be analysed a red one. |
| **Signification des colonnes** | A short explanation of each column. |
| **Spectrogrammes** | One per doubtful track, with the reason why it was flagged and how to read the picture. |
| **Synthèse** | A verdict, the statistics and the list of tracks to check. |

Click **Sauvegarder en PDF…** to export it as an **A4 landscape** PDF. The file is proposed in the audio folder under the name `Analyse_Qualite_<folder name>.pdf`. The PDF has the same content as the window and needs no extra library. **Fermer** closes the window.

### How to read the results

| Column | Meaning |
|--------|---------|
| `bitrate_kbps` | Bitrate declared in the file. |
| `bitrate_mode` | `CBR` (constant) or `VBR`/`ABR` (variable). |
| `cutoff_hz` | Pitch where the sound is abruptly cut (lowest value over the segments). Empty if no clear cut-off was found. |
| `hf_ratio` | Share of high-frequency energy (16–20 kHz) compared with the mid range (2–8 kHz). Around 0.12 or more is healthy; below 0.05 is low; below 0.03 is very low. |
| `quality_score` | Global score from 0 to 100 (see below). |
| `quality_label` | Text label of the score. |
| `estimated_quality` | Quality deduced from the cut-off alone (table below). It is an **indication**, not a measurement. |
| `alerte` | A warning if the file looks worse than its declared bitrate. |

**Estimated quality from the cut-off:**

| Cut-off | Estimated quality |
|---------|-------------------|
| 19,800 Hz or more | Excellent (~320 kbps) |
| 19,500 – 19,799 Hz | Très bon (~256 kbps) |
| 18,500 – 19,499 Hz | Bon (~192 kbps) |
| 17,000 – 18,499 Hz | Moyen (~160 kbps) |
| 15,500 – 16,999 Hz | Faible (~128 kbps) |
| Below 15,500 Hz | Très faible (< 128 kbps) |
| No clear cut-off | "Pas de coupure franche détectée" |

> **No cut-off found does not mean "excellent".** It only means the checker saw no sharp drop. The file is then not suspected, but it is not certified either.

**Global quality score**

The score starts at 50 and is adjusted by four factors:

- the **cut-off** (a high cut-off adds points, a low one removes some; no cut-off adds a few points);
- the **consistency with the declared bitrate** (a cut-off at or above what the bitrate should give adds points; a cut-off far below it removes points);
- the **high-frequency ratio** (a healthy ratio adds points, a very low one removes some);
- a **penalty of 20 points** if the track is flagged as doubtful.

The result is limited to the range 0–100 and turned into a label:

| Score | Label |
|-------|-------|
| 85 – 100 | Excellent |
| 70 – 84 | Très bon |
| 55 – 69 | Bon |
| 40 – 54 | Moyen |
| 25 – 39 | Faible |
| 0 – 24 | Très faible |

An unreadable file gets a score of 0 and the label `Erreur`. The score measures how well the **real** quality matches the **declared** bitrate; it is a guide, not a lab measurement.

**Alerts** (a track is then marked as *doubtful* and gets a spectrogram):

| Alert | Condition |
|-------|-----------|
| ⚠️ FORT SUSPECT (320 kbps avec cutoff bas) | Declared bitrate ≥ 320 kbps and cut-off below 19,500 Hz |
| ⚠️ Suspect (haut bitrate + cutoff trop bas) | Declared bitrate ≥ 256 kbps and cut-off below 18,500 Hz |
| ⚠️ Qualité inférieure au bitrate annoncé | Declared bitrate ≥ 192 kbps and cut-off below 17,000 Hz |
| ⚠️ Énergie HF anormalement faible | Declared bitrate ≥ 192 kbps and `hf_ratio` below 0.025 |
| ℹ️ Débit faible (< 128 kbps) | Declared bitrate under 128 kbps (information only, not marked as doubtful) |
| ❌ Fichier illisible | The file cannot be read as an MP3 |


[![Quality](img/V2.9.0-Qualité_Faux_MP3.jpg)](img/V2.9.0-Qualité_Faux_MP3.jpg)

### Spectrograms

If at least one track is doubtful, a `spectrograms_suspects/` folder is created **inside the audio folder**. It contains one picture per doubtful track, named `<file name>_suspect.png`, built from the first 45 seconds of the track. A dashed line shows the detected cut-off. A healthy file shows sound up to about 20 kHz; a doubtful one shows an empty band above the cut-off.

If no track is doubtful, no folder and no picture is created.

[![spectogram](img/V2.9.0_Qualité_Faux_MP3_Spectrogramme.jpg)](img/V2.9.0_Qualité_Faux_MP3_Spectrogramme.jpg)

### Error messages

Problems are shown in **red** in the Log, and the application keeps working:

- no folder entered, folder not found, path that is not a folder, or access denied;
- no MP3 file in the folder;
- a missing Python library (the message gives the `pip install` command to run);
- an unreadable or too short MP3 file (reported in the table and at the end of the statistics, the other files are still analysed);
- any unexpected error.

### Use without the GUI

The checker is a normal Python module and can be tested alone:

```bash
python src/gui/analyse_qualite.py "/home/me/Audio/MP3/"
```

Its main function is `analyser_dossier(dossier, log=print, seuil_chute=15, jobs=4, on_report=None)`. It sends every line of output to the `log` function and returns `0` if all went well, `1` if there was an error. If `on_report` is given, it receives the structured data used to build the report window. The function `analyze_one(path)` analyses a single file and is also used by the [track details window](#track-details-window). On the command line there is no report window or PDF.

### Adjusting the sensitivity

The settings are constants at the top of `src/gui/analyse_qualite.py`:

| Constant | Default | Effect |
|----------|---------|--------|
| `DROP_DB_DEFAULT` | `15` | Minimal drop (in dB) to call it a cut-off. Raise it (e.g. 20) if you get too many false alarms, lower it (e.g. 10) to detect more. |
| `SEARCH_MIN_HZ` / `SEARCH_MAX_HZ` | `4000` / `21500` | Range of pitches where the cut-off is searched. |
| `LOW_BITRATE_KBPS` | `128` | Under this bitrate, an information message is shown. |
| `SEGMENT_DURATION` | `20.0` | Length in seconds of each analysed segment. |

---

## Parameters reference


[![ref](img/V2.8.2_Tagger_gui_parameters.jpg)](img/V2.8.2_Tagger_gui_parameters.jpg)

| GUI field | Command line | Description |
|-----------|--------------|-------------|
| Code-Barre * | `BARCODE` (positional) | The album barcode (EAN/UPC). Required, except with `--detect-type`. |
| **Magnifier** button | *(none, GUI only)* | Opens the [barcode search](#barcode-search-magnifier-button). |
| Dossier audio * | `-f`, `--audio_folder` | Folder containing the MP3 files. The default is a personal path, so always set it yourself. |
| Niveau de log | `--loglevel` | `DEBUG`, `INFO` (default), `WARNING` or `ERROR`. |
| Ajouter le compositeur au titre | `-c`, `--compositeur` | Appends the composer to the track title, e.g. `Title (Composer)`, when Discogs has one. |
| Genre | `-g`, `--genre` | Forces the genre for the whole album. In the GUI it is an editable list; a genre that is not in the list must be confirmed before it is added, and an empty field means "use the Discogs genre". |
| DISCOGS Release ID | `-r`, `--release` | Forces a specific Discogs release. Accepts `30305858` or `[r30305858]`. |
| Interprète (s) | `-i`, `--interprete` | Forces the artist name. Applied to all tracks on a `NORMAL` album; see [Album type detection](#album-type-detection) for `MULTI` and `COMPILATION`. |
| Artiste de l'album | `-A`, `--artiste_album` | Forces the **album artist** (tag `albumartist` and final folder name). Default: the track artist, or `VA` for a compilation. |
| Titre album | `-a`, `--album` | Forces the album title. Optional: if omitted or empty, the Discogs title is used. The value is written in the `album` tag of every track and is also used in the final folder name `Album artist -- Album title`. |
| *(none)* | `--detect-type` | Detects the album type of the `-f` folder, prints it and exits. No Discogs call, no change to the files. |
| Type d'album | *(automatic)* | Shows the detected type (`NORMAL`, `MULTI`, `COMPILATION`). Read-only. |
| DISCOGS Token | *(environment)* | See [Getting a Discogs token](#getting-a-discogs-token). |
| **Q** button | *(none, GUI only)* | Runs the [audio quality check](#audio-quality-check-q-button) on the *Dossier audio* folder and opens the report. The check alone is also available: `python src/gui/analyse_qualite.py FOLDER`. |
| **↻ Rafraîchir** | *(none, GUI only)* | Clears the Log and reloads the table, the album type and the images. |
| Right-click on a thumbnail | *(none, GUI only)* | [Changes the cover art](#changing-the-cover-art). |

---

## What gets written to your files

### ID3 tags

Tags are written as **ID3v2.4** (UTF-8). The old tags are erased first, but the **track number** and **disc number** are kept.

| Tag | Source |
|-----|--------|
| `artist` | `NORMAL`: first Discogs artist, or the value of `--interprete`. `MULTI` / `COMPILATION`: the artist of each original file (fallback: the Discogs artist of the track, then the main release artist) |
| `albumartist` | `NORMAL`: same as `artist`, or `--artiste_album`. `MULTI`: `--artiste_album`, else `--interprete`, else the Discogs artist. `COMPILATION`: `--artiste_album`, else `VA` |
| `compilation` | `1` for a `COMPILATION` album, not written otherwise |
| `album` | The `--album` value if given. Otherwise the release `title` from Discogs |
| `title` | Track title, prefixed by heading/sub-track name when present, plus the composer with `-c` |
| `genre` | The `--genre` value if given. Otherwise the first Discogs genre, shown as `Classique` for *Classical* releases and `Baroque` when the style is *Baroque* |
| `date` | Release `year` |
| `composer` | Credits with the role *Composed By*, *Written-By* or *Author* |
| `barcode` | The barcode you entered |
| `website` | Discogs page of the release (URL frames only accept Latin-1, so characters such as `Œ` are replaced) |
| `tracknumber`, `discnumber` | Kept from the original file |
| Cover picture | First image of the release (front cover). The GUI can [replace it](#changing-the-cover-art) afterwards |

### Extra files and folders

| Item | When | Purpose |
|------|------|---------|
| `MP3_SAVE/` | Before any change by the tagger | Backup of the original files |
| `album_image_N.jpg` | After tagging | All images of the release, saved inside the audio folder |
| `spectrograms_suspects/` | Q button, only if a track is doubtful | One spectrogram picture per doubtful MP3, inside the audio folder |
| `Analyse_Qualite_<folder>.pdf` | Only when you save the quality report | PDF report, proposed inside the audio folder |
| `Album artist -- Album/` | At the end | Copy of the tagged album with a clean name (`/` in names is replaced by `-`). The album artist is the `albumartist` tag value (`VA` for a compilation) and the album part is the `--album` value if given, otherwise the Discogs title |

---

## Discogs API documentation

The project uses the public **[Discogs REST API](https://www.discogs.com/developers/)**. All requests are `GET` requests to `https://api.discogs.com` and return JSON. The authentication and header details below describe `tagger.py`; the barcode search sends the token in the `Authorization` header only.

### Authentication and headers

Every request is authenticated with a **personal access token**, in two ways at once:

- an HTTP header: `Authorization: Discogs token=<YOUR_TOKEN>`
- a query parameter: `?token=<YOUR_TOKEN>` (on the search call and the image downloads)

Discogs requires a descriptive **`User-Agent`** header, so the script always sends one. All requests use a timeout of 10 seconds to connect and 30 seconds to read. The script also forces **IPv4** for its connections, to avoid long delays when IPv6 is not working.

### Endpoints used

| # | Endpoint | Used for | Called from |
|---|----------|----------|-------------|
| 1 | `GET /database/search` | Find releases from a barcode | `main()` |
| 2 | `GET /masters/{master_id}` | Resolve a *master* release into its main release | `select_release()` |
| 3 | `GET /releases/{release_id}` | Get the full details of one release | `get_release_data()` |
| 4 | Image URLs returned by `/releases/{id}` | Download the cover and every album image | `download_cover_art()`, `download_image()` |

The GUI barcode search (`barcode_search.py`) also uses:

| Endpoint | Used for |
|----------|----------|
| `GET /database/search?type=release&artist=…&release_title=…&format=CD&per_page=100` | List the CD editions of an album and their barcodes |
| `GET /releases/{release_id}` | Count the tracks of each edition |

#### 1. Search by barcode

```text
GET https://api.discogs.com/database/search?barcode=081227819781&page=1
```

Only the `resource_url` field of each result is kept. It points either to a release (`.../releases/123`) or to a master (`.../masters/456`).

#### 2. Master release (only if the barcode matches several results)

```text
GET https://api.discogs.com/masters/456
```

The field `main_release_url` gives the preferred release. If no master gives a usable result, the first valid standard release is used.

#### 3. Release details

```text
GET https://api.discogs.com/releases/123
```

If you pass `-r 123`, the search is skipped for the choice of release and this URL is used directly.

Fields of the response that the tagger reads (simplified):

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

How the `tracklist` is interpreted:

| `type_` | Meaning | How it is used |
|---------|---------|----------------|
| `track` | A normal track | Counts as one file and gives one title (and, if present, a track artist used on `MULTI` / `COMPILATION` albums when the file has none) |
| `heading` | A section title (e.g. a work or a disc name) | Not a track. Its title is added as a prefix to the following titles |
| `index` | A work divided into movements | Each entry of `sub_tracks` counts as one file. The index title is used as a prefix |

#### 4. Images

Image addresses come from the `images` list of the release. The cover is downloaded once to embed it in the MP3 files. Then every image is saved in the audio folder. Downloading images requires an authenticated request.

### Quick test with `curl`

You can check your token and a barcode without running the application:

```bash
curl -H "Authorization: Discogs token=YOUR_TOKEN" \
     -H "User-Agent: MyTaggerTest/1.0" \
     "https://api.discogs.com/database/search?barcode=081227819781"
```

### Rate limits and errors

- Discogs limits the number of requests per minute (about 60 for authenticated requests). Tagging a normal album uses only a handful of calls plus one call per image. A [barcode search](#barcode-search-magnifier-button) uses one call per result page plus one per release, and manages this limit itself. If you tag many albums in a row, leave a short pause between them.
- If the **search** call does not return HTTP 200 (for example `401` for an invalid token), the script logs the status code and stops.
- If a **release** call fails, the error is printed and the script stops with a message that no data was found.
- If an **image** download fails, it is logged and the script continues without that image.

For the official reference, see:

- Database search: <https://www.discogs.com/developers/#page:database,header:database-search>
- Release: <https://www.discogs.com/developers/#page:database,header:database-release>
- Master release: <https://www.discogs.com/developers/#page:database,header:database-master-release>
- Authentication and rate limiting: <https://www.discogs.com/developers/#page:authentication>

---

## Project layout

The code expects this layout (the GUI looks for `tagger.py` one folder above itself, and for the icon in `img/`):

```text
tagger_gui/
├── run_tagger_gui.sh        # Launcher (pyenv + venv + dependencies)
├── requirements.txt         # Python dependencies
├── README.md
├── README.fr.md
├── img/
│   └── icone2.png           # Application icon
└── src/
    ├── tagger.py            # Command-line tagging engine
    └── gui/
        ├── tagger_gui.py        # Qt6 graphical interface
        ├── analyse_qualite.py   # MP3 quality checker (Q button, track details)
        ├── rapport_qualite.py   # Quality report window and PDF export
        ├── barcode_search.py    # Discogs barcode search
        └── barcode_windows.py   # Barcode search window
```

The GUI starts `tagger.py` as a separate process and passes the token through an environment variable, so the token never appears in the command line or in the log. It also calls `tagger.py --detect-type` to find the album type of a folder, so the detection logic lives in one place only.

`analyse_qualite.py`, `rapport_qualite.py`, `barcode_search.py` and `barcode_windows.py` must stay in the same folder as `tagger_gui.py`: the GUI imports them from there when you use the corresponding feature.

The music player remembers the volume with Qt's `QSettings` (organisation `tagger`, application `tagger_gui`), stored in your user profile.

---

## Security notes

- **Never commit your token.** If a token was ever written in a file that you shared or pushed to Git, generate a new one on the Discogs developer page and revoke the old one.
- **Do not share `DEBUG` logs.** At the `DEBUG` level, the script logs the full search URL, which contains the token in its query string. Use `INFO` when you copy logs into a bug report, and check the text before using **Exporter…** on the Log.
- A `.gitignore` file is recommended:

  ```text
  __pycache__/
  *.pyc
  .pip_installed
  .env
  venv*/
  .vscode/
  ```

---

## Known limitations

- Only **MP3** files are tagged (the script lists `.flac` and `.m4a` as audio extensions, but tagging and sorting work on MP3 only). The table and the player also list only `.mp3` files.
- Files are matched to Discogs tracks by **track number**, so a wrongly numbered file will receive the wrong title. The script warns you when the number of files and the number of Discogs tracks differ.
- When tagging from a barcode, `tagger.py` reads **only the first page** of search results. The GUI barcode search covers **CD** releases only, up to 500 editions, and only those for which Discogs has a valid barcode.
- Changing the cover art has **no backup and no undo**.
- One folder must contain **one album**.
- The album type is **detected, not chosen**: there is no option to force it. If the detection is wrong, you can steer the result with `-A` (album artist) and `-i`, or fix the artist and compilation tags of the original files first.
- On `MULTI` and `COMPILATION` albums, a file with no artist tag gets the Discogs artist of that track, or the main release artist when Discogs gives none.
- The default audio folder in the command line and in the GUI is a personal path. Set your own each time, or edit it in the code.
- The log messages of `tagger.py` and of the quality check, and the labels of the GUI, are partly in French.
- The quality check gives an **estimate**. A very quiet or very low-pitched recording (some classical or acoustic music) may show no clear cut-off even if it is a poor file, and a good file can occasionally trigger a false alarm. A spectrogram helps to confirm.
- It only analyses the **first 90 seconds** of each track (three 20-second segments inside that excerpt) and does **not** scan sub-folders (whereas the track table, the cover change and the barcode track count include them). The "end" segment is therefore the end of that excerpt, not the end of the track.
- The *Qualité* colour column of the table is based on the **declared bitrate only**, whereas the Q button also looks at the **sound itself**. The two can disagree, and the Q result is the more reliable one.
- The track details window shows the cut-off and the estimated quality, but not the global score or the high-frequency ratio (those are in the Q button results and report).
- The music player plays one track at a time: it does not move on to the next track by itself when a track ends.

---

## Troubleshooting

| Problem | Likely cause and fix |
|---------|----------------------|
| `401` error in the log | The token is wrong or empty. Generate a new one and try again. |
| "Le dossier de sauvegarde existe déjà" | `MP3_SAVE` or `Album artist -- Album` already exists. Delete or rename it, then run again. For `MP3_SAVE`, the GUI offers to delete it. |
| "Pas de release trouvé avec ce barcode" | The barcode is not on Discogs, or is written differently. Find the release on the Discogs website and pass its ID with `-r`. |
| The number of files does not match the number of Discogs tracks | The release found is not the right edition. Try another release ID with `-r`. |
| "Impossible de determiner l'artiste" | Discogs has no artist for this release and `-i` is empty. Run again with `-i "Artist name"`, or with another release ID. Nothing was changed. |
| Wrong genre | Use `-g` to force the value (GUI: *Genre* list). |
| Wrong album title (or you prefer your own) | Use `-a "Album Title"` (GUI: *Titre album* field) to force the value. It is used for the `album` tag and for the final folder name. |
| Wrong album artist or folder name | Use `-A "Album artist"` (GUI: *Artiste de l'album* field). |
| Album type shown as `COMPILATION` (or `MULTI`) but you expected `NORMAL` | The original files have different artists, the *album artist* is "Various", or the *Compilation* tag is set. Check the **Artiste** and **Artiste album** columns, run `--detect-type` to read the reason, and fix the tags if needed. |
| `-i` seems ignored | On `MULTI` and `COMPILATION` albums the artist of each track is kept, and `-i` is not applied to the tracks (a warning is logged). |
| *Artiste album* cells are red or purple | The album artist is empty, or different between tracks. Run the tagger, or force it with `-A`. |
| The player does not play, or the Log shows `✗ Lecture` | Check that PyQt6 provides Qt 6.5 or newer, that the file still exists, and that a sound output device is available on your system. |
| The tagger fails to rewrite a file on Windows | The file is still open in the player. The GUI releases it before running; if you play files from another program, close it first. |
| The window does not open on Linux (`xcb` error) | Install the system library: `sudo apt install libxcb-cursor0`. |
| `run_tagger_gui.sh` says the virtualenv is not found | Create it with `pyenv virtualenv 3.11.13 venv_tagger`, or adapt `VENV_NAME` and `PYTHON_VERSION` at the top of the script. |
| Q button: "Bibliothèque manquante" in the log | A package of the quality check is not installed. Run `pip install -r requirements.txt` in the `venv_tagger` environment. |
| Q button: `libbz2.so.1.0: cannot open shared object file` | The system provides `libbz2.so.1` but Python looks for `libbz2.so.1.0`. `run_tagger_gui.sh` fixes this automatically. If you start the GUI directly, run: `mkdir -p ~/.local/lib && ln -s /lib64/libbz2.so.1 ~/.local/lib/libbz2.so.1.0 && export LD_LIBRARY_PATH="$HOME/.local/lib:$LD_LIBRARY_PATH"`. |
| Q button: "Aucun fichier MP3 trouvé" | The *Dossier audio* folder has no `.mp3` directly inside it (sub-folders are not scanned). Check the path. |
| Q button: "Fichier trop court pour être analysé" | The track is shorter than 8 seconds. It is reported as an error but does not stop the other files. |
| Magnifier: "Aucun CD avec code-barre trouvé" | Check the spelling of the artist and title, or shorten the title. Releases that are not CDs or have no valid barcode are not listed. |
| Magnifier: "Token Discogs refusé" | The token is wrong or has been revoked. Correct the **DISCOGS Token** field. |
| "Pochette : attendez la fin du traitement en cours" | Wait for the tagger or the quality check to finish, then try again. |
| Q button flags a file you think is good | Open its spectrogram in `spectrograms_suspects/`. If the sound really reaches high pitches, raise `DROP_DB_DEFAULT` (see [Adjusting the sensitivity](#adjusting-the-sensitivity)). |
| Cutoff stays on "Calcul en cours…" in the details window | The spectral analysis is still running (it can take a few seconds), or `librosa` is missing, in which case an error message replaces the text. |
| No token dialog appears when running `tagger.py` alone | Tkinter is not installed. The token is then requested in the terminal. |

---

## Credits

Album data and images are provided by [Discogs](https://www.discogs.com). This project is not affiliated with or endorsed by Discogs. Please follow the [Discogs API Terms of Use](https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use).


## **License**

This program is free software: you can redistribute it and/or modify it under the terms of the GNU General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more details.

You should have received a copy of the GNU General Public License along with this program.  If not, see <https://www.gnu.org/licenses/>.

Copyright (C) 2026 Jean-Marc DIGNE
