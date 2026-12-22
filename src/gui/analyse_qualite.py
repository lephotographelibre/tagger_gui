#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""analyse_qualite – Analyse de la qualité des fichiers MP3 d'un dossier.

Améliorations Fix Issue #39 : Analyse multi-segments + ratio HF + score global
  - Analyse multi-segments (début / milieu / fin)
  - Ratio d'énergie haute fréquence (HF)
  - Score de qualité global 0-100 + libellé
  - Pas de rapport CSV
  - Spectrogrammes uniquement pour les pistes douteuses
  - Tout affichage passe par la fonction log()
  - Données structurées transmises à on_report() pour la fenêtre « Analyse Qualité »

Utilisation :
    python analyse_qualite.py "/chemin/vers/dossier"
"""

import io
import sys
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Callable

warnings.filterwarnings("ignore")

# ============================================================
# RÉGLAGES
# ============================================================

DROP_DB_DEFAULT = 15          # chute minimale (dB) pour parler de "coupure franche"
SEARCH_MIN_HZ = 4000
SEARCH_MAX_HZ = 21500
LOW_BITRATE_KBPS = 128
SPECTRO_DIRNAME = "spectrograms_suspects"

# Nouveaux réglages
HF_RATIO_THRESHOLD = 0.08
SEGMENT_DURATION = 20.0       # durée d'un segment (secondes)


# ============================================================
# FONCTIONS D'ANALYSE
# ============================================================

def estimate_quality(cutoff_hz: float | None) -> str:
    """Traduit la hauteur de coupure en une appréciation (indicative)."""
    if cutoff_hz is None:
        return "Pas de coupure franche détectée"
    if cutoff_hz >= 19800:
        return "Excellent (~320 kbps)"
    elif cutoff_hz >= 19500:
        return "Très bon (~256 kbps)"
    elif cutoff_hz >= 18500:
        return "Bon (~192 kbps)"
    elif cutoff_hz >= 17000:
        return "Moyen (~160 kbps)"
    elif cutoff_hz >= 15500:
        return "Faible (~128 kbps)"
    else:
        return "Très faible (<128 kbps)"


def compute_quality_score(
    cutoff_hz: float | None,
    bitrate_kbps: float | None,
    hf_ratio: float | None,
    douteux: bool,
) -> tuple[int, str]:
    """
    Retourne (score 0-100, libellé).
    Plus le score est haut, meilleure est la cohérence qualité réelle / bitrate déclaré.
    """
    score = 50  # base neutre

    # --- Contribution du cutoff ---
    if cutoff_hz is None:
        score += 15
    else:
        if cutoff_hz >= 19800:
            score += 40
        elif cutoff_hz >= 19500:
            score += 32
        elif cutoff_hz >= 18500:
            score += 22
        elif cutoff_hz >= 17000:
            score += 10
        elif cutoff_hz >= 15500:
            score -= 5
        else:
            score -= 20

    # --- Cohérence avec le bitrate déclaré ---
    if bitrate_kbps is not None and bitrate_kbps > 0:
        if bitrate_kbps >= 320:
            expected_min = 19500
        elif bitrate_kbps >= 256:
            expected_min = 18500
        elif bitrate_kbps >= 192:
            expected_min = 17000
        else:
            expected_min = 15500

        if cutoff_hz is not None:
            if cutoff_hz >= expected_min:
                score += 15
            else:
                gap = expected_min - cutoff_hz
                score -= min(35, int(gap / 150))

    # --- Ratio haute fréquence ---
    if hf_ratio is not None:
        if hf_ratio >= 0.12:
            score += 12
        elif hf_ratio >= 0.08:
            score += 6
        elif hf_ratio < 0.03:
            score -= 15
        elif hf_ratio < 0.05:
            score -= 8

    # --- Malus si suspect ---
    if douteux:
        score -= 20

    score = max(0, min(100, score))

    if score >= 85:
        label = "Excellent"
    elif score >= 70:
        label = "Très bon"
    elif score >= 55:
        label = "Bon"
    elif score >= 40:
        label = "Moyen"
    elif score >= 25:
        label = "Faible"
    else:
        label = "Très faible"

    return score, label


def get_basic_info(filepath: Path) -> dict:
    from mutagen.mp3 import MP3

    info = {
        "fichier": filepath.name,
        "chemin": str(filepath),
        "bitrate_kbps": None,
        "sample_rate": None,
        "channels": None,
        "duration_s": None,
        "mode": None,
        "bitrate_mode": None,
        "cutoff_hz": None,
        "estimated_quality": None,
        "hf_ratio": None,
        "quality_score": None,
        "quality_label": None,
        "segments_ok": 0,
        "alerte": "",
        "douteux": False,
        "raison": "",
        "spectrum_error": None,
        "error": None,
    }
    try:
        audio = MP3(filepath)
        info["bitrate_kbps"] = round(audio.info.bitrate / 1000)
        info["sample_rate"] = audio.info.sample_rate
        info["channels"] = audio.info.channels
        info["duration_s"] = round(audio.info.length, 1)

        mode_map = {0: "Stereo", 1: "Joint-Stereo", 2: "Dual", 3: "Mono"}
        info["mode"] = mode_map.get(int(getattr(audio.info, "mode", -1)), "?")

        bm = getattr(audio.info, "bitrate_mode", None)
        info["bitrate_mode"] = getattr(bm, "name", str(bm)) if bm is not None else "?"
    except Exception as e:
        info["error"] = str(e)
    return info


def read_album_info(files: list[Path]) -> dict:
    """Identification de l'album d'après les tags : titre, artiste, année, pochette.

    Pochette : image intégrée (face avant de préférence), sinon image du dossier
    (cover, folder, front ou album_image_1). Les valeurs absentes restent vides.
    """
    from mutagen.id3 import ID3

    titres, artistes_album, artistes, annees = [], [], [], []
    pochette = None

    def add(values: list, tags, frame_id: str, length: int | None = None):
        frame = tags.get(frame_id)
        value = str(frame.text[0]).strip()[:length] if frame and frame.text else ""
        if value and value not in values:
            values.append(value)

    for filepath in files:
        try:
            tags = ID3(filepath)
        except Exception:
            continue  # fichier sans tags ou illisible
        add(titres, tags, "TALB")
        add(artistes_album, tags, "TPE2")
        add(artistes, tags, "TPE1")
        add(annees, tags, "TDRC", 4)
        covers = tags.getall("APIC")
        if pochette is None and covers:
            front = next((c for c in covers if int(c.type) == 3), covers[0])
            pochette = bytes(front.data)

    if pochette is None and files:
        folder = files[0].parent
        for name in ("cover", "folder", "front", "album_image_1"):
            found = next(
                (
                    p for p in sorted(folder.iterdir())
                    if p.stem.lower() == name and p.suffix.lower() in (".jpg", ".jpeg", ".png")
                ),
                None,
            )
            if found:
                try:
                    pochette = found.read_bytes()
                    break
                except OSError:
                    pass

    noms = artistes_album or artistes
    return {
        "titre": " / ".join(titres),
        "artiste": noms[0] if len(noms) == 1 else "Divers artistes" if noms else "",
        "annee": " / ".join(sorted(annees)),
        "pochette": pochette,
    }


def analyze_cutoff(filepath: Path, drop_db: float = DROP_DB_DEFAULT) -> dict:
    """
    Analyse multi-segments (début / milieu / fin) + calcul du ratio HF.
    On conserve le cutoff le plus bas (le plus pessimiste).
    """
    import numpy as np
    import librosa

    result = {
        "cutoff_hz": None,
        "estimated_quality": None,
        "hf_ratio": None,
        "spectrum_error": None,
        "segments_ok": 0,
    }

    try:
        # Chargement une seule fois (max ~90 s)
        y_full, sr = librosa.load(str(filepath), sr=44100, mono=True, duration=90)
        total_dur = len(y_full) / sr

        if total_dur < 8:
            raise ValueError("Fichier trop court pour être analysé")

        n_fft = 4096
        hop = 1024
        cutoffs = []
        hf_ratios = []

        # Positions des segments
        if total_dur <= 25:
            positions = [0.0]
        else:
            positions = [
                0.0,
                max(0.0, (total_dur - SEGMENT_DURATION) / 2),
                max(0.0, total_dur - SEGMENT_DURATION - 0.5),
            ]

        for start in positions:
            end = min(start + SEGMENT_DURATION, total_dur)
            start_sample = int(start * sr)
            end_sample = int(end * sr)
            y = y_full[start_sample:end_sample]

            if len(y) < n_fft:
                continue

            S = np.abs(librosa.stft(y, n_fft=n_fft, hop_length=hop))
            freqs = librosa.fft_frequencies(sr=sr, n_fft=n_fft)

            # Niveau moyen par bande de fréquence
            level_db = librosa.amplitude_to_db(
                np.mean(S, axis=1), ref=1.0, amin=1e-10, top_db=None
            )

            # Lissage
            k = 40
            padded = np.pad(level_db, (k // 2, k - 1 - k // 2), mode="edge")
            smooth = np.convolve(padded, np.ones(k) / k, mode="valid")

            # Recherche de la plus forte chute
            step = 47
            i_min = int(np.searchsorted(freqs, SEARCH_MIN_HZ))
            i_max = int(np.searchsorted(freqs, SEARCH_MAX_HZ))
            i_max = min(i_max, len(smooth) - step)

            if i_max > i_min:
                drops = smooth[i_min:i_max] - smooth[i_min + step : i_max + step]
                best = int(np.argmax(drops))
                if drops[best] >= drop_db:
                    cutoff = float(freqs[i_min + best + step // 2])
                    cutoffs.append(cutoff)

            # Ratio énergie haute fréquence (>16 kHz) / bande moyenne (2-8 kHz)
            mask_mid = (freqs >= 2000) & (freqs <= 8000)
            mask_hf = (freqs >= 16000) & (freqs <= 20000)

            energy_mid = np.mean(S[mask_mid, :]) if np.any(mask_mid) else 1e-12
            energy_hf = np.mean(S[mask_hf, :]) if np.any(mask_hf) else 1e-12

            ratio = float(energy_hf / (energy_mid + 1e-12))
            hf_ratios.append(ratio)

        result["segments_ok"] = len(hf_ratios)

        if cutoffs:
            # On prend le cutoff le plus bas (pessimiste)
            result["cutoff_hz"] = round(min(cutoffs))
            result["estimated_quality"] = estimate_quality(result["cutoff_hz"])
        else:
            result["cutoff_hz"] = None
            result["estimated_quality"] = estimate_quality(None)

        if hf_ratios:
            result["hf_ratio"] = round(float(np.median(hf_ratios)), 4)

    except Exception as e:
        result["spectrum_error"] = str(e)

    return result


def generate_spectrogram(
    filepath: Path,
    output_dir: Path,
    cutoff: float | None = None,
    suffix: str = "_suspect",
) -> str:
    import numpy as np
    import pandas as pd
    import librosa
    import librosa.display
    import matplotlib.pyplot as plt

    try:
        y, sr = librosa.load(str(filepath), sr=None, mono=True, duration=45)

        plt.figure(figsize=(14, 5.5))
        D = librosa.amplitude_to_db(
            np.abs(librosa.stft(y, n_fft=2048, hop_length=512)), ref=np.max
        )
        librosa.display.specshow(D, sr=sr, x_axis="time", y_axis="hz", cmap="magma")
        plt.colorbar(format="%+2.0f dB")

        has_cutoff = cutoff is not None and not pd.isna(cutoff)
        plt.title(
            f"{filepath.name}  |  Cutoff ≈ {cutoff:.0f} Hz"
            if has_cutoff
            else filepath.name
        )
        if has_cutoff:
            plt.axhline(
                y=cutoff,
                color="cyan",
                linestyle="--",
                lw=1.5,
                label=f"Cutoff {cutoff:.0f} Hz",
            )
            plt.legend(loc="upper right")
        plt.ylim(0, min(22050, sr // 2))
        plt.tight_layout()

        out_path = output_dir / f"{filepath.stem}{suffix}.png"
        plt.savefig(out_path, dpi=130, bbox_inches="tight")
        plt.close()
        return str(out_path)
    except Exception as e:
        plt.close("all")
        return f"Erreur: {e}"


def analyze_one(filepath: Path, drop_db: float = DROP_DB_DEFAULT) -> dict:
    info = get_basic_info(filepath)
    if info["error"]:
        info["alerte"] = "❌ Fichier illisible"
        info["quality_score"] = 0
        info["quality_label"] = "Erreur"
        return info

    # Analyse spectrale multi-segments + ratio HF
    info.update(analyze_cutoff(filepath, drop_db))

    bitrate = info.get("bitrate_kbps") or 0
    cutoff = info.get("cutoff_hz")
    cutoff_cmp = cutoff if cutoff is not None else 99999
    hf_ratio = info.get("hf_ratio")

    # --- Règles de suspicion ---
    if bitrate >= 320 and cutoff_cmp < 19500:
        info["alerte"] = "⚠️ FORT SUSPECT (320 kbps avec cutoff bas)"
        info["raison"] = f"Débit annoncé de {bitrate} kbps, mais le son est coupé à {cutoff} Hz alors qu'au moins 19500 Hz sont attendus. Le fichier vient probablement d'une source de débit inférieur réencodée."
        info["douteux"] = True
    elif bitrate >= 256 and cutoff_cmp < 18500:
        info["alerte"] = "⚠️ Suspect (haut bitrate + cutoff trop bas)"
        info["raison"] = f"Débit annoncé de {bitrate} kbps, mais le son est coupé à {cutoff} Hz alors qu'au moins 18500 Hz sont attendus."
        info["douteux"] = True
    elif bitrate >= 192 and cutoff_cmp < 17000:
        info["alerte"] = "⚠️ Qualité inférieure au bitrate annoncé"
        info["raison"] = f"Débit annoncé de {bitrate} kbps, mais le son est coupé à {cutoff} Hz alors qu'au moins 17000 Hz sont attendus."
        info["douteux"] = True
    elif hf_ratio is not None and hf_ratio < 0.025 and bitrate >= 192:
        info["alerte"] = "⚠️ Énergie HF anormalement faible"
        info["raison"] = f"Ratio haute fréquence de {hf_ratio:.4f}, inférieur au seuil de 0.025, pour un débit annoncé de {bitrate} kbps : les aigus sont presque absents."
        info["douteux"] = True
    elif 0 < bitrate < LOW_BITRATE_KBPS:
        info["alerte"] = f"ℹ️ Débit faible (< {LOW_BITRATE_KBPS} kbps)"
        info["douteux"] = False
    else:
        info["alerte"] = ""
        info["douteux"] = False

    # --- Score global ---
    score, label = compute_quality_score(
        cutoff_hz=cutoff,
        bitrate_kbps=bitrate if bitrate > 0 else None,
        hf_ratio=hf_ratio,
        douteux=info["douteux"],
    )
    info["quality_score"] = score
    info["quality_label"] = label

    return info


# ============================================================
# POINT D'ENTRÉE POUR L'INTERFACE
# ============================================================

def analyser_dossier(
    dossier: str,
    log: Callable[[str], None] = print,
    seuil_chute: float = DROP_DB_DEFAULT,
    jobs: int = 4,
    on_report: Callable[[dict], None] | None = None,
) -> int:
    """Analyse les MP3 de `dossier` (sans les sous-dossiers) et écrit les
    résultats ligne par ligne via `log`.

    Si `on_report` est fourni, il reçoit en fin d'analyse un dictionnaire :
    {"dossier", "album": {"titre", "artiste", "annee", "pochette"}, "date", "seuil", "resultats": [dict par fichier],
     "spectrogrammes": [{"fichier", "raison", "image", "erreur"}]}.

    Les lignes d'erreur commencent par « ❌ ».
    Retourne 0 si l'analyse s'est bien passée, 1 sinon.
    """
    # --- Vérifications du dossier ---------------------------------
    dossier = (dossier or "").strip()
    if not dossier:
        log("❌ Aucun dossier audio renseigné.")
        return 1

    try:
        path = Path(dossier).expanduser().resolve()
    except Exception as e:
        log(f"❌ Chemin invalide : {dossier} ({e})")
        return 1

    if not path.exists():
        log(f"❌ Dossier introuvable : {path}")
        return 1
    if not path.is_dir():
        log(f"❌ Ce chemin n'est pas un dossier : {path}")
        return 1

    try:
        files = sorted(
            p for p in path.iterdir() if p.is_file() and p.suffix.lower() == ".mp3"
        )
    except PermissionError:
        log(f"❌ Accès refusé au dossier : {path}")
        return 1
    except OSError as e:
        log(f"❌ Impossible de lire le dossier {path} : {e}")
        return 1

    if not files:
        log(f"❌ Aucun fichier MP3 trouvé dans : {path}")
        return 1

    # --- Bibliothèques nécessaires --------------------------------
    try:
        import matplotlib
        matplotlib.use("Agg")  # pas de fenêtre, indispensable hors thread principal
        import pandas as pd
        from tqdm import tqdm
        import librosa  # noqa: F401
        import mutagen  # noqa: F401
    except ImportError as e:
        log(
            f"❌ Bibliothèque manquante : {e}. "
            "Installez-la avec : pip install mutagen librosa soundfile "
            "matplotlib numpy pandas tqdm"
        )
        return 1

    # --- En-tête ---------------------------------------------------
    log(f"🔍 Analyse de {len(files)} fichier(s) MP3...")
    log(f"📁 Dossier de l'album : {path}")
    log(f"🎚️  Seuil de chute     : {seuil_chute} dB")
    log(f"🧩 Segments analysés   : début / milieu / fin ({SEGMENT_DURATION:.0f} s)")
    log("")

    # --- Analyse en parallèle -------------------------------------
    results = []
    barre = io.StringIO()
    try:
        with ThreadPoolExecutor(max_workers=jobs) as executor:
            futures = {
                executor.submit(analyze_one, f, seuil_chute): f for f in files
            }
            for future in tqdm(
                as_completed(futures),
                total=len(files),
                desc="Analyse",
                unit="fichier",
                file=barre,
                ncols=100,
                ascii=False,
            ):
                results.append(future.result())
    except Exception as e:
        log(f"❌ Erreur pendant l'analyse : {e}")
        return 1

    # tqdm écrit avec des retours chariot : on garde la dernière ligne (100 %)
    derniere = barre.getvalue().split("\r")[-1].strip()
    if derniere:
        log(derniere)
    log("")

    df = pd.DataFrame(results).sort_values("fichier").reset_index(drop=True)

    # --- Spectrogrammes : uniquement pour les pistes douteuses -----
    spectros = []
    suspects = df[df["douteux"] == True]  # noqa: E712

    if len(suspects) > 0:
        spec_dir = path / SPECTRO_DIRNAME
        try:
            spec_dir.mkdir(exist_ok=True)
        except OSError as e:
            log(f"❌ Impossible de créer {spec_dir} : {e}")
            spectros = [
                {"fichier": r["fichier"], "raison": r["raison"], "image": "", "erreur": str(e)}
                for _, r in suspects.iterrows()
            ]
        else:
            log(f"📊 Génération de {len(suspects)} spectrogramme(s)...")
            for _, row in suspects.iterrows():
                res = generate_spectrogram(
                    Path(row["chemin"]),
                    spec_dir,
                    row.get("cutoff_hz"),
                    "_suspect",
                )
                failed = res.startswith("Erreur")
                if failed:
                    log(f"❌ Spectrogramme impossible pour {row['fichier']} : {res}")
                spectros.append(
                    {
                        "fichier": row["fichier"],
                        "raison": row["raison"],
                        "image": "" if failed else res,
                        "erreur": res if failed else "",
                    }
                )
            log(f"✅ Spectrogrammes sauvegardés dans : {spec_dir}")
    else:
        log("✅ Aucune piste douteuse détectée → pas de spectrogramme généré.")

    # --- Tableau des résultats -------------------------------------
    colonnes = [
        "fichier",
        "bitrate_kbps",
        "bitrate_mode",
        "cutoff_hz",
        "hf_ratio",
        "quality_score",
        "quality_label",
        "estimated_quality",
        "alerte",
    ]
    colonnes = [c for c in colonnes if c in df.columns]

    log("")
    log("=" * 120)
    log("RÉSULTATS DE L'ANALYSE")
    log("=" * 120)
    with pd.option_context(
        "display.max_columns", None,
        "display.width", 240,
        "display.max_colwidth", 55,
    ):
        for ligne in df[colonnes].to_string(index=False).split("\n"):
            log(ligne)

    # --- Statistiques ------------------------------------------------
    log("")
    log("-" * 60)
    log("STATISTIQUES")
    log("-" * 60)

    br = df["bitrate_kbps"].dropna()
    if len(br):
        log(f"Bitrate moyen déclaré        : {br.mean():.0f} kbps")

    co = df["cutoff_hz"].dropna()
    if len(co):
        log(f"Cutoff moyen (si détecté)    : {co.mean():.0f} Hz")

    if "hf_ratio" in df.columns:
        hf = df["hf_ratio"].dropna()
        if len(hf):
            log(f"Ratio HF moyen               : {hf.mean():.4f}")

    if "quality_score" in df.columns:
        qs = df["quality_score"].dropna()
        if len(qs):
            log(f"Score qualité moyen          : {qs.mean():.0f}/100")

    log(f"Sans coupure franche         : {int(df['cutoff_hz'].isna().sum())}")
    log(f"Pistes douteuses             : {len(suspects)}")

    n_err = int(df["error"].notna().sum() + df["spectrum_error"].notna().sum())
    if n_err:
        log(f"❌ Erreurs de lecture/analyse : {n_err} fichier(s) concerné(s)")
        for _, row in df.iterrows():
            for champ in ("error", "spectrum_error"):
                if isinstance(row.get(champ), str) and row[champ]:
                    log(f"   - {row['fichier']} : {row[champ]}")

    if on_report is not None:
        # `results` et non `df` : pandas remplace les valeurs None par NaN
        on_report(
            {
                "dossier": str(path),
                "album": read_album_info(files),
                "date": datetime.now().strftime("%d/%m/%Y %H:%M"),
                "seuil": seuil_chute,
                "resultats": sorted(results, key=lambda r: r["fichier"]),
                "spectrogrammes": spectros,
            }
        )

    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage : python analyse_qualite.py <dossier>")
        sys.exit(2)
    sys.exit(analyser_dossier(sys.argv[1]))
