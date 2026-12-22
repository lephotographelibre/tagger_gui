#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""barcode_windows – Fenêtre « Recherche Code-Barre » (voir barcode_search.py)."""

import html
import os

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from barcode_search import BarcodeSearchError, chercher_barcodes

_HEADERS = ["Code-barre", "Release ID", "Année", "Pays / Région"]
# Recherches en cours : gardées en vie même si la fenêtre est fermée
_WORKERS: set = set()


def artiste_titre_depuis_dossier(dossier: str) -> tuple[str, str]:
    """« .../Artiste -- Titre » -> (artiste, titre) ; ("", "") si non conforme."""
    dossier = (dossier or "").strip()
    if not dossier:
        return "", ""
    artiste, separateur, titre = os.path.basename(os.path.normpath(dossier)).partition(" -- ")
    artiste, titre = artiste.strip(), titre.strip()
    if not separateur or not artiste or not titre:
        return "", ""
    # « VA » est le nom donné par le tagger ; Discogs dit « Various »
    return ("Various" if artiste.upper() == "VA" else artiste), titre


class _SearchWorker(QThread):
    success = pyqtSignal(object, bool)  # lignes, résultats tronqués
    failure = pyqtSignal(str)

    def __init__(self, artiste: str, titre: str, token: str):
        super().__init__()
        self._args = (artiste, titre, token)

    def run(self):
        try:
            lignes, tronque = chercher_barcodes(*self._args)
        except BarcodeSearchError as exc:
            self.failure.emit(str(exc))
        except Exception as exc:
            self.failure.emit(f"Erreur inattendue : {exc}")
        else:
            self.success.emit(lignes, tronque)


class BarcodeSearchDialog(QDialog):
    """Émet chosen(code-barre, release_id) au double-clic sur une ligne."""

    chosen = pyqtSignal(str, str)

    def __init__(self, dossier: str, token: str, log, parent: QWidget | None = None):
        super().__init__(parent)
        self._token = token
        self._log = log  # fonction d'écriture (HTML) dans le Log de l'application
        self._worker: _SearchWorker | None = None
        self.setWindowTitle("Recherche Code-Barre")
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        self.resize(900, 460)

        root = QVBoxLayout(self)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)
        root.addWidget(splitter, 1)

        # ── Paramètres de la recherche ────────────────────────────────
        gauche = QGroupBox("Paramètres de la recherche")
        vbox = QVBoxLayout(gauche)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        artiste, titre = artiste_titre_depuis_dossier(dossier)
        self.inp_artiste = QLineEdit(artiste)
        self.inp_titre = QLineEdit(titre)
        form.addRow("Artiste de l'Album :", self.inp_artiste)
        form.addRow("Titre de l'album :", self.inp_titre)
        vbox.addLayout(form)
        vbox.addStretch()
        bas = QHBoxLayout()
        bas.addStretch()
        self.btn_search = QPushButton("Recherche ...")
        self.btn_search.setDefault(True)  # touche Entrée
        self.btn_search.clicked.connect(self._search)
        bas.addWidget(self.btn_search)
        vbox.addLayout(bas)
        splitter.addWidget(gauche)

        # ── Résultats ─────────────────────────────────────────────────
        droite = QGroupBox("Résultats")
        vbox = QVBoxLayout(droite)
        self.table = QTableWidget(0, len(_HEADERS))
        self.table.setHorizontalHeaderLabels(_HEADERS)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.cellDoubleClicked.connect(self._on_double_click)
        vbox.addWidget(self.table)
        splitter.addWidget(droite)
        splitter.setSizes([320, 580])

        self.status = QStatusBar()
        root.addWidget(self.status)
        self.status.showMessage(
            "Vérifiez les champs puis lancez la recherche (CD uniquement)."
            if artiste
            else "Saisissez l'artiste et le titre de l'album."
        )

    # ── Messages ──────────────────────────────────────────────────────
    def _show(self, message: str, color: str = "", log: bool = False):
        self.status.setStyleSheet(f"QStatusBar {{ color:{color}; }}" if color else "")
        self.status.showMessage(message)
        self.status.setToolTip(message)
        if log:
            self._log(
                f"<b style='color:{color or '#212121'}'>🔍 Recherche Code-Barre : "
                f"{html.escape(message)}</b>"
            )

    # ── Recherche ─────────────────────────────────────────────────────
    def _search(self):
        if self._worker is not None:
            return  # recherche déjà en cours
        artiste = self.inp_artiste.text().strip()
        titre = self.inp_titre.text().strip()
        if not artiste or not titre:
            self._show("L'artiste et le titre sont obligatoires.", "#e53935", log=True)
            return
        self.table.setRowCount(0)
        self.btn_search.setEnabled(False)
        self._show("Recherche en cours sur Discogs…")

        worker = _SearchWorker(artiste, titre, self._token)
        worker.success.connect(self._on_success)
        worker.failure.connect(self._on_failure)
        worker.finished.connect(lambda w=worker: _WORKERS.discard(w))
        _WORKERS.add(worker)
        self._worker = worker
        worker.start()

    def _end_search(self):
        self._worker = None
        self.btn_search.setEnabled(True)

    def _on_failure(self, message: str):
        self._end_search()
        self._show(message, "#e53935", log=True)

    def _on_success(self, lignes: list, tronque: bool):
        self._end_search()
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(lignes))
        for row, ligne in enumerate(lignes):
            values = (ligne["barcode"], ligne["release_id"], ligne["annee"], ligne["pays"])
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(f"{ligne['titre']} – {ligne['catno']}")
                self.table.setItem(row, col, item)
        self.table.setSortingEnabled(True)  # tri par clic sur un en-tête
        self.table.horizontalHeader().setSortIndicatorShown(True)

        if not lignes:
            self._show("Aucun CD avec code-barre trouvé.", "#fb8c00", log=True)
        elif tronque:
            self._show(
                f"{len(lignes)} résultat(s), liste incomplète : précisez la recherche.",
                "#fb8c00",
                log=True,
            )
        else:
            self._show(f"{len(lignes)} résultat(s). Double-cliquez sur une ligne.", "#2E7D32")

    def _on_double_click(self, row: int, _column: int):
        self.chosen.emit(self.table.item(row, 0).text(), self.table.item(row, 1).text())
        self.accept()

    def done(self, result: int):
        # Fermeture pendant une recherche : le thread finit seul, sans la fenêtre
        if self._worker is not None:
            self._worker.success.disconnect(self._on_success)
            self._worker.failure.disconnect(self._on_failure)
            self._worker = None
        super().done(result)
