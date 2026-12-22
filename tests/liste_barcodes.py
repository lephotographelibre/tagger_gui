#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Liste les codes-barres Discogs d'un album à partir de l'artiste et du titre.

Utilisation :
    export DISCOGS_TOKEN="votre_token"
    python liste_barcodes.py "Agnes Obel" "Aventine"
    python liste_barcodes.py "Agnes Obel" "Aventine" --format Vinyl
    python liste_barcodes.py "Agnes Obel" "Aventine" --format ""   (tous formats)
"""

import argparse
import os
import re
import sys
import time

import requests

SEARCH_URL = "https://api.discogs.com/database/search"


def normaliser_barcode(brut: str) -> str:
    """Retourne le code EAN-13 / UPC-A (chiffres seuls), ou "" si ce n'en est pas un.

    Le champ « barcode » de Discogs contient aussi d'autres inscriptions
    (matrice, société de droits...) : la clé de contrôle permet de les écarter.
    """
    if not re.fullmatch(r"[\d\s-]+", brut):
        return ""
    code = re.sub(r"\D", "", brut)
    if len(code) not in (12, 13):
        return ""
    chiffres = [int(c) for c in code.zfill(13)]
    total = sum(c * (3 if i % 2 else 1) for i, c in enumerate(chiffres))
    return code if total % 10 == 0 else ""


def chercher_barcodes(artiste: str, titre: str, token: str, format_: str = "CD") -> dict:
    """Retourne {barcode: [éditions]} pour toutes les éditions trouvées."""
    params = {
        "type": "release",
        "artist": artiste,
        "release_title": titre,
        "per_page": 100,
        "page": 1,
    }
    if format_:
        params["format"] = format_
    headers = {
        "User-Agent": "JMClientRESTCli/1.0",
        "Authorization": f"Discogs token={token}",
    }

    barcodes: dict[str, list[dict]] = {}
    cles = {}  # un UPC-A et le même EAN-13 (précédé d'un 0) ne font qu'un
    while True:
        reponse = requests.get(SEARCH_URL, params=params, headers=headers, timeout=(10, 30))
        if reponse.status_code == 429:  # limite de requêtes atteinte
            time.sleep(60)
            continue
        reponse.raise_for_status()
        donnees = reponse.json()

        for edition in donnees.get("results", []):
            for brut in edition.get("barcode", []):
                code = normaliser_barcode(brut)
                if not code:
                    continue
                code = cles.setdefault(code.zfill(13), code)
                editions = barcodes.setdefault(code, [])
                if all(e["id"] != edition["id"] for e in editions):
                    editions.append(edition)

        if params["page"] >= donnees.get("pagination", {}).get("pages", 1):
            return barcodes
        params["page"] += 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Codes-barres Discogs d'un album")
    parser.add_argument("artiste")
    parser.add_argument("titre")
    parser.add_argument("--format", default="CD", help="CD (défaut), Vinyl, ou \"\" pour tous")
    args = parser.parse_args()

    token = os.environ.get("DISCOGS_TOKEN", "").strip()
    if not token:
        print("Définissez la variable d'environnement DISCOGS_TOKEN.", file=sys.stderr)
        return 1

    try:
        barcodes = chercher_barcodes(args.artiste, args.titre, token, args.format)
    except requests.exceptions.RequestException as exc:
        print(f"Erreur API Discogs : {exc}", file=sys.stderr)
        return 1

    if not barcodes:
        print("Aucun code-barres trouvé.")
        return 0

    for code, editions in barcodes.items():
        print(code)
        for e in editions:
            print(
                f"    [r{e['id']}] {e.get('title', '')} – {e.get('year', '?')} – "
                f"{e.get('country', '?')} – {e.get('catno', '?')}"
            )
    print(f"\n{len(barcodes)} code(s)-barres distinct(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
