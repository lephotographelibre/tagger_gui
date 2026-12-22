#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""barcode_search – Recherche Discogs des codes-barres d'un album (sans interface).

Toutes les erreurs sont levées sous forme de BarcodeSearchError, avec un message
affichable tel quel.
"""

import re

import requests

SEARCH_URL = "https://api.discogs.com/database/search"
USER_AGENT = "JMClientRESTCli/1.0"
PER_PAGE = 100
MAX_PAGES = 5  # soit 500 éditions : au-delà, la recherche est trop vague


class BarcodeSearchError(Exception):
    """Erreur de recherche, avec un message destiné à l'utilisateur."""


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


def _appeler_api(params: dict, token: str) -> dict:
    headers = {"User-Agent": USER_AGENT, "Authorization": f"Discogs token={token}"}
    try:
        reponse = requests.get(SEARCH_URL, params=params, headers=headers, timeout=(10, 30))
    except requests.exceptions.Timeout as exc:
        raise BarcodeSearchError("Discogs ne répond pas (délai dépassé).") from exc
    except requests.exceptions.ConnectionError as exc:
        raise BarcodeSearchError(
            "Connexion à Discogs impossible : vérifiez votre accès internet."
        ) from exc
    except requests.exceptions.RequestException as exc:
        raise BarcodeSearchError(f"Erreur de requête : {exc}") from exc
    except UnicodeError as exc:  # caractère non latin-1 dans l'en-tête
        raise BarcodeSearchError("Token Discogs invalide (caractère interdit).") from exc

    code = reponse.status_code
    if code in (401, 403):
        raise BarcodeSearchError(f"Token Discogs refusé (HTTP {code}).")
    if code == 429:
        raise BarcodeSearchError(
            "Limite de requêtes Discogs atteinte : réessayez dans une minute."
        )
    if code != 200:
        raise BarcodeSearchError(f"Erreur de l'API Discogs (HTTP {code}).")
    try:
        donnees = reponse.json()
    except ValueError as exc:
        raise BarcodeSearchError("Réponse Discogs illisible.") from exc
    if not isinstance(donnees, dict):
        raise BarcodeSearchError("Réponse Discogs inattendue.")
    return donnees


def chercher_barcodes(
    artiste: str, titre: str, token: str, format_: str = "CD"
) -> tuple[list[dict], bool]:
    """Retourne (lignes, tronque).

    lignes : une par couple (code-barre, édition), groupées par code-barre :
             {"barcode", "release_id", "annee", "pays", "titre", "catno"}
    tronque : True s'il restait des pages après MAX_PAGES.
    """
    if not token:
        raise BarcodeSearchError("Token Discogs absent.")
    params = {
        "type": "release",
        "artist": artiste,
        "release_title": titre,
        "per_page": PER_PAGE,
        "page": 1,
    }
    if format_:
        params["format"] = format_

    groupes: dict[str, dict[str, dict]] = {}  # EAN-13 -> {release_id: ligne}
    while True:
        donnees = _appeler_api(params, token)
        for edition in donnees.get("results") or []:
            release_id = str(edition.get("id") or "")
            if not release_id:
                continue
            for brut in edition.get("barcode") or []:
                code = normaliser_barcode(str(brut))
                if not code:
                    continue
                # un UPC-A et le même EAN-13 (précédé d'un 0) ne font qu'un
                groupe = groupes.setdefault(code.zfill(13), {})
                affiche = next(iter(groupe.values()))["barcode"] if groupe else code
                groupe.setdefault(
                    release_id,
                    {
                        "barcode": affiche,
                        "release_id": release_id,
                        "annee": str(edition.get("year") or ""),
                        "pays": str(edition.get("country") or ""),
                        "titre": str(edition.get("title") or ""),
                        "catno": str(edition.get("catno") or ""),
                    },
                )

        pages = (donnees.get("pagination") or {}).get("pages", 1)
        if params["page"] >= min(pages, MAX_PAGES):
            break
        params["page"] += 1

    lignes = [ligne for groupe in groupes.values() for ligne in groupe.values()]
    return lignes, pages > MAX_PAGES
