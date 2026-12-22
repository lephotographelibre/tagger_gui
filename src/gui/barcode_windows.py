#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""barcode_windows – Fenêtre « Recherche Code-Barre » (voir barcode_search.py)."""

import html
import os

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from barcode_search import (
    AccesImpossible,
    BarcodeSearchError,
    LimiteAtteinte,
    chercher_barcodes,
    compter_pistes,
)

_HEADERS = ["Code-barre", "Release ID", "Année", "Pays / Région", "Nb Pistes"]
_COL_PISTES = 4
_MATCH_BG = "#C8E6C9"  # même nombre de pistes que de MP3 dans le dossier
_MATCH_FG = "#1B5E20"
# Discogs accepte 60 requêtes/minute : les premières partent sans délai, puis 1 par 1,1 s
_BURST = 30
_DELAY_MS = 1100
_PAUSE_429_S = 60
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


def compter_mp3(dossier: str) -> int:
    """MP3 du dossier audio, sous-dossiers inclus (0 si le dossier n'existe pas)."""
    dossier = (dossier or "").strip()
    if not os.path.isdir(dossier):
        return 0
    return sum(
        name.lower().endswith(".mp3") for _, _, files in os.walk(dossier) for name in files
    )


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


class _TrackCountWorker(QThread):
    """Demande à Discogs le nombre de pistes de chaque release, l'une après l'autre."""

    counted = pyqtSignal(str, int)  # release_id, nombre (-1 : indisponible)
    waiting = pyqtSignal()  # limite atteinte : pause
    failure = pyqtSignal(str)  # arrêt : token refusé ou réseau coupé

    def __init__(self, release_ids: list[str], token: str):
        super().__init__()
        self._ids = release_ids
        self._token = token

    def _sleep(self, ms: int) -> bool:
        """Attente interruptible ; False si l'arrêt a été demandé."""
        while ms > 0 and not self.isInterruptionRequested():
            self.msleep(min(ms, 100))
            ms -= 100
        return not self.isInterruptionRequested()

    def run(self):
        for n, release_id in enumerate(self._ids):
            if not self._sleep(_DELAY_MS if n >= _BURST else 0):
                return
            for essai in range(3):
                try:
                    nombre = compter_pistes(release_id, self._token)
                except LimiteAtteinte:
                    nombre = -1
                    if essai < 2:
                        self.waiting.emit()
                        if not self._sleep(_PAUSE_429_S * 1000):
                            return
                        continue
                except AccesImpossible as exc:
                    self.failure.emit(str(exc))
                    return
                except Exception:
                    nombre = -1  # release supprimée, réponse illisible...
                break
            self.counted.emit(release_id, nombre)


class BarcodeSearchDialog(QDialog):
    """Émet chosen(code-barre, release_id) au double-clic sur une ligne."""

    chosen = pyqtSignal(str, str)

    def __init__(self, dossier: str, token: str, log, parent: QWidget | None = None):
        super().__init__(parent)
        self._token = token
        self._log = log  # fonction d'écriture (HTML) dans le Log de l'application
        self._worker: _SearchWorker | None = None
        self._counter: _TrackCountWorker | None = None
        self._items: dict[str, list[QTableWidgetItem]] = {}  # cellules « Nb Pistes »
        self._counted = 0
        self._unknown = 0
        self._nb_mp3 = compter_mp3(dossier)
        self._matches = 0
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
        if self._nb_mp3:
            legende = QLabel(
                f"<span style='background-color:{_MATCH_BG}; color:{_MATCH_FG}'>&nbsp;Vert&nbsp;</span>"
                f" : même nombre de pistes que de MP3 dans le dossier audio ({self._nb_mp3})."
            )
            legende.setWordWrap(True)
            vbox.addWidget(legende)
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
        self._stop_counter()
        self._items = {}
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
            item = QTableWidgetItem("…")
            item.setToolTip("Nombre de pistes en cours de lecture")
            self.table.setItem(row, _COL_PISTES, item)
            # La cellule suit sa ligne, même après un tri
            self._items.setdefault(ligne["release_id"], []).append(item)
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
        if lignes:
            self._start_counter()

    # ── Nombre de pistes ──────────────────────────────────────────────
    def _start_counter(self):
        self._counted = self._unknown = self._matches = 0
        worker = _TrackCountWorker(list(self._items), self._token)
        worker.counted.connect(self._on_counted)
        worker.waiting.connect(self._on_waiting)
        worker.failure.connect(self._on_count_failure)
        worker.finished.connect(lambda w=worker: _WORKERS.discard(w))
        _WORKERS.add(worker)
        self._counter = worker
        worker.start()

    def _stop_counter(self):
        if self._counter is None:
            return
        self._counter.counted.disconnect(self._on_counted)
        self._counter.waiting.disconnect(self._on_waiting)
        self._counter.failure.disconnect(self._on_count_failure)
        self._counter.requestInterruption()
        self._counter = None

    def _set_count(self, item: QTableWidgetItem, nombre: int):
        if nombre < 0:
            item.setText("?")
            item.setToolTip("Nombre de pistes indisponible")
        else:
            item.setToolTip("")
            item.setData(Qt.ItemDataRole.DisplayRole, nombre)  # tri numérique

    def _highlight(self, row: int):
        for col in range(self.table.columnCount()):
            cell = self.table.item(row, col)
            cell.setBackground(QColor(_MATCH_BG))
            cell.setForeground(QColor(_MATCH_FG))

    def _on_counted(self, release_id: str, nombre: int):
        match = self._nb_mp3 > 0 and nombre == self._nb_mp3
        self._matches += match
        for item in self._items.get(release_id, []):
            self._set_count(item, nombre)
            if match:  # item.row() suit la ligne, même après un tri
                self._highlight(item.row())
        self._counted += 1
        self._unknown += nombre < 0
        if self._counted < len(self._items):
            self._show(f"Nombre de pistes : {self._counted}/{len(self._items)}…")
        elif self._unknown:
            self._show(
                f"Nombre de pistes indisponible pour {self._unknown} release(s).",
                "#fb8c00",
                log=True,
            )
        else:
            bilan = ""
            if self._nb_mp3:
                bilan = f" {self._matches} release(s) avec {self._nb_mp3} pistes."
            self._show(f"Recherche terminée.{bilan} Double-cliquez sur une ligne.", "#2E7D32")

    def _on_waiting(self):
        self._show(
            "Limite de requêtes Discogs atteinte : reprise dans une minute…",
            "#fb8c00",
            log=True,
        )

    def _on_count_failure(self, message: str):
        for items in self._items.values():
            for item in items:
                if item.text() == "…":
                    self._set_count(item, -1)
        self._show(f"Nombre de pistes : {message}", "#e53935", log=True)

    def _on_double_click(self, row: int, _column: int):
        self.chosen.emit(self.table.item(row, 0).text(), self.table.item(row, 1).text())
        self.accept()

    def done(self, result: int):
        # Fermeture pendant une recherche : le thread finit seul, sans la fenêtre
        if self._worker is not None:
            self._worker.success.disconnect(self._on_success)
            self._worker.failure.disconnect(self._on_failure)
            self._worker = None
        self._stop_counter()
        super().done(result)
