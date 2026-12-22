#!/usr/bin/python3
# -*- coding: utf-8 -*-
"""tagger_gui – Interface graphique Qt6 pour le script tagger.

Panneau gauche  : Paramètres correspondant aux arguments de la ligne de commande.
Panneau droit   : Tableau des pistes avec colonne « Qualité » codée en couleur
                  sur 5 niveaux (rouge → vert).
Section images  : Préaperçu des images d'album téléchargées par le tagger.

Exécution :
    pyenv activate venv_tagger
    python src/gui/tagger_gui.py
"""

import sys
import os
import re
import shutil
import subprocess
from pathlib import Path

from PyQt6.QtWidgets import (
    QApplication,
    QDialog,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMessageBox,
    QLineEdit,
    QPushButton,
    QProgressBar,
    QComboBox,
    QCheckBox,
    QTableWidget,
    QTableWidgetItem,
    QFileDialog,
    QTextEdit,
    QGroupBox,
    QFormLayout,
    QSplitter,
    QHeaderView,
    QScrollArea,
    QProxyStyle,
    QStyle,
    QMenu,
    QFrame,
    QSlider,
    QToolButton,
)
from PyQt6.QtCore import (
    Qt,
    QThread,
    pyqtSignal,
    QSize,
    QTimer,
    QPoint,
    QRect,
    QSettings,
    QUrl,
    QBuffer,
    QByteArray,
    QIODevice,
)
from PyQt6.QtGui import (
    QColor,
    QIcon,
    QPixmap,
    QImage,
    QPainter,
    QPen,
    QFont,
    QKeySequence,
    QShortcut,
    QTextCursor,
)
# V2.8.0  Lecteur de pistes (portable Linux / Windows : backend FFmpeg de Qt >= 6.5)
from PyQt6.QtMultimedia import QAudio, QAudioOutput, QMediaPlayer

from mutagen.easyid3 import EasyID3
from mutagen.id3 import APIC, ID3, ID3NoHeaderError
from mutagen.mp3 import MP3

# V2.6.0  Type d'album (variable globale, utilisable par les traitements futurs du GUI).
#   NORMAL / MULTI / COMPILATION, None tant que tagger.py ne l'a pas detecte.
#   Toute la detection est faite dans tagger.py (detect_album_type) : le GUI se contente
#   de lire la ligne "ALBUM_TYPE = ..." emise par tagger.py (execution normale ou --detect-type).
ALBUM_TYPE: str | None = None
ALBUM_TYPE_REASON: str = ""
# V2.6.1  Artiste dominant detecte dans les fichiers (renseigne pour MULTI, "" sinon)
ALBUM_DOMINANT_ARTIST: str = ""
_ALBUM_TYPE_COLORS = {"NORMAL": "#2E7D32", "MULTI": "#E65100", "COMPILATION": "#7B1FA2"}
# Ligne de log emise par tagger.py : "... ALBUM_TYPE = MULTI (...)"
_ALBUM_TYPE_RE = re.compile(r"ALBUM_TYPE\s*=\s*(NORMAL|MULTI|COMPILATION)\b(?:\s*\((.*)\))?")
# V2.6.1  Ligne emise par tagger.py : "ALBUM_DOMINANT_ARTIST = <artiste>" (peut etre vide)
_ALBUM_DOMINANT_RE = re.compile(r"ALBUM_DOMINANT_ARTIST\s*=\s*(.*?)\s*$")
# V2.6.1  Placeholders (texte grise) des champs Interprete / Artiste de l'album selon le type.
#   Ils n'ecrasent jamais une valeur saisie par l'utilisateur.
_PH_INTERPRETE_DEFAULT = "(optionnel)"
_PH_ALBUMARTIST_DEFAULT = "(optionnel – sinon = interprète / artiste Discogs)"
_PH_INTERPRETE_PER_TRACK = "(conservé par piste – artiste de chaque fichier)"


# ---------------------------------------------------------------------------
# Qualité audio – 5 niveaux ordonnés du meilleur au pire.
#   (seuil_min kbps, label, couleur_fond, couleur_texte)
# ---------------------------------------------------------------------------
_QUALITY_LEVELS: list[tuple[int, str, str, str]] = [
    (300, "Excellente", "#2E7D32", "#ffffff"),
    (240, "Très bonne", "#66BB6A", "#000000"),
    (180, "Bonne", "#FDD835", "#000000"),
    (120, "Moyenne", "#FF9800", "#ffffff"),
    (0, "Faible", "#D32F2F", "#ffffff"),
]


def _evaluate_quality(bitrate_kbps: float) -> tuple[str, str, str]:
    """Retourne (label, bg_hex, fg_hex) pour un bitrate en kbps."""
    for threshold, label, bg, fg in _QUALITY_LEVELS:
        if bitrate_kbps >= threshold:
            return label, bg, fg
    return "Faible", "#D32F2F", "#ffffff"

# Fix Issue #11
# ---------------------------------------------------------------------------
# Liste de valeurs proposées pour le champ Genre.
# L'utilisateur peut aussi saisir un genre absent de la liste (après
# confirmation) ou laisser le champ vide (le genre Discogs est alors utilisé).
# ---------------------------------------------------------------------------
_GENRES: list[str] = [
    "Balado",
    "Baroque",
    "Blues",
    "Chanson Française",
    "Chant Grégorien",
    "Classique",
    "Concert",
    "Country",
    "Folk",
    "Jazz",
    "Musique de Film",
    "Musique du Monde",
    "Pop",
    "Opéra",
    "Oriental",
    "R&B",
    "Reggae",
    "Rock",
    "Soul",
]


# Style des petits boutons verts (« Q » et loupe)
_GREEN_BUTTON_STYLE = (
    "QPushButton { background-color: #4CAF50; color: white; font-weight: bold;"
    " border: 1px solid #2E7D32; border-radius: 4px; }"
    "QPushButton:hover { background-color: #43A047; }"
    "QPushButton:pressed { background-color: #388E3C; }"
)


# ---------------------------------------------------------------------------
# Icône loupe blanche (dessinée : l'émoji 🔍 s'affiche en couleurs)
# ---------------------------------------------------------------------------
def _magnifier_icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#ffffff"), 8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)
    painter.drawEllipse(8, 8, 34, 34)
    painter.drawLine(39, 39, 55, 55)
    painter.end()
    return QIcon(pix)


# ---------------------------------------------------------------------------
# Token Discogs depuis l'environnement
# ---------------------------------------------------------------------------
def _token_from_env() -> str:
    """Retourne le token Discogs des variables d'environnement ("" si absent)."""
    return (
        os.environ.get("DISCOGS_TOKEN", "") or os.environ.get("TOKEN_DISCOGS", "")
    ).strip()


# ---------------------------------------------------------------------------
# Style : force le caractère '*' pour les champs QLineEdit en mode Password
# (par défaut, Qt affiche un point « ● » selon le style).
# ---------------------------------------------------------------------------
class _AsteriskStyle(QProxyStyle):
    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_LineEdit_PasswordCharacter:
            return ord("*")
        # V2.8.0  Un clic dans la rainure d'un curseur y place directement la poignée
        #         (curseur de position du lecteur : clic = saut à cet endroit)
        if hint == QStyle.StyleHint.SH_Slider_AbsoluteSetButtons:
            return Qt.MouseButton.LeftButton.value
        return super().styleHint(hint, option, widget, returnData)


# ---------------------------------------------------------------------------
# Worker – exécute tagger.py dans un thread séparé
# ---------------------------------------------------------------------------
class _TaggerWorker(QThread):
    log_line = pyqtSignal(str)  # une ligne émise en temps réel
    finished = pyqtSignal(int)  # code de retour du processus

    def __init__(self, args: list[str], script_path: str, env: dict | None = None):
        super().__init__()
        self._args = args
        self._script_path = script_path
        self._env = env  # environnement personnalisé transmis au subprocess

    def run(self):
        cmd = [sys.executable, self._script_path] + self._args
        self.log_line.emit(f"[CMD] {' '.join(cmd)}")
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # merge stderr → stdout
                text=True,
                bufsize=1,  # ligne par ligne
                env=self._env,
            )
            for line in iter(process.stdout.readline, ""):
                self.log_line.emit(line.rstrip("\n"))
            process.wait()
            self.finished.emit(process.returncode)
        except Exception as exc:
            self.log_line.emit(f"[ERREUR] {exc}")
            self.finished.emit(1)


# ---------------------------------------------------------------------------
# Worker – exécute l'analyse qualité (gui/analyse_qualite.py) dans un thread
# ---------------------------------------------------------------------------
class _QualityWorker(QThread):
    log_line = pyqtSignal(str)  # une ligne de résultat
    done = pyqtSignal(int)  # 0 = OK, 1 = erreur
    report = pyqtSignal(object)  # données de la fenêtre « Analyse Qualité »

    def __init__(self, folder: str):
        super().__init__()
        self._folder = folder

    def run(self):
        try:
            # Import ici : si une bibliothèque manque, l'erreur s'affiche dans le Log
            from analyse_qualite import analyser_dossier

            rc = analyser_dossier(
                self._folder, log=self.log_line.emit, on_report=self.report.emit
            )
        except Exception as exc:
            self.log_line.emit(f"❌ Erreur inattendue : {exc}")
            rc = 1
        self.done.emit(rc)


# ---------------------------------------------------------------------------
# Fenêtre d'attente affichée pendant l'analyse qualité
# ---------------------------------------------------------------------------
class _WaitDialog(QDialog):
    """Message et barre animée. Seule l'application la ferme (done)."""

    def __init__(self, message: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Analyse Qualité")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(message))
        bar = QProgressBar()
        bar.setRange(0, 0)  # durée inconnue : barre animée
        layout.addWidget(bar)

    def reject(self):
        pass  # Échap et la croix sont ignorés tant que l'analyse tourne


# ---------------------------------------------------------------------------
# Pochette choisie dans « Images album » et intégrée aux MP3
# ---------------------------------------------------------------------------
_COVER_MAX_SIDE = 1024  # au-delà, l'image est réduite avant d'être intégrée
# Ligne de log de tagger.py donnant le dossier « Artiste -- Album » créé
_FINAL_FOLDER_RE = re.compile(r"Sauvegarde finale dans\s+(.+?)\s*$")


def _prepare_cover(image_path: str) -> tuple[bytes, str, QSize, QSize]:
    """Retourne (données, type MIME, taille d'origine, taille intégrée).

    Une image JPEG ou PNG d'au plus 1024 px de côté est reprise telle quelle ;
    sinon elle est réduite (proportions conservées) et / ou convertie en JPEG.
    L'image du dossier n'est pas modifiée. Lève OSError ou ValueError.
    """
    with open(image_path, "rb") as fh:
        data = fh.read()
    image = QImage.fromData(data)
    if image.isNull():
        raise ValueError("image illisible")
    original = image.size()
    mime = None
    if data.startswith(b"\xff\xd8"):
        mime = "image/jpeg"
    elif data.startswith(b"\x89PNG"):
        mime = "image/png"
    too_big = max(original.width(), original.height()) > _COVER_MAX_SIDE
    if mime and not too_big:
        return data, mime, original, original

    if too_big:
        image = image.scaled(
            _COVER_MAX_SIDE,
            _COVER_MAX_SIDE,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    out = QByteArray()
    buffer = QBuffer(out)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.convertToFormat(QImage.Format.Format_RGB888).save(buffer, "JPEG", 90):
        raise ValueError("conversion en JPEG impossible")
    buffer.close()
    return bytes(out), "image/jpeg", original, image.size()


def _embed_cover(mp3_path: str, data: bytes, mime: str):
    """Supprime toutes les images intégrées au MP3 et ajoute la nouvelle pochette."""
    try:
        tags = ID3(mp3_path)
    except ID3NoHeaderError:
        tags = ID3()
    tags.delall("APIC")
    tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=data))
    tags.save(mp3_path, v2_version=4)  # même version que tagger.py


def _list_mp3(folder: str) -> list[str]:
    """MP3 du dossier, sous-dossiers inclus."""
    return sorted(
        os.path.join(root, name)
        for root, _, files in os.walk(folder)
        for name in files
        if name.lower().endswith(".mp3")
    )


# ---------------------------------------------------------------------------
# V2.8.1  Miniatures des images album, redimensionnées avec le panneau
# ---------------------------------------------------------------------------
_THUMB_MIN = 100  # en dessous de cette taille de case, on passe au défilement
_THUMB_SPACING = 4
_THUMB_BORDER = 1
# Plus grand côté conservé en mémoire (la visionneuse relit le fichier d'origine)
_THUMB_SOURCE_MAX = 1600


class _Thumbnail(QWidget):
    """Miniature cliquable : le cadre épouse l'image, émet clicked(chemin)."""

    clicked = pyqtSignal(str)
    cover_requested = pyqtSignal(str)  # « Choisir cette image comme pochette »

    def __init__(self, image_path: str, pixmap: QPixmap, parent: QWidget | None = None):
        super().__init__(parent)
        self._image_path = image_path
        if max(pixmap.width(), pixmap.height()) > _THUMB_SOURCE_MAX:
            pixmap = pixmap.scaled(
                QSize(_THUMB_SOURCE_MAX, _THUMB_SOURCE_MAX),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        self._pixmap = pixmap
        self._cache = QPixmap()  # image à la taille affichée
        self._selected = False
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)  # redessin au survol

    def fitted_size(self, cell: QSize) -> QSize:
        """Taille de la miniature (cadre compris) tenant dans « cell », sans déformation."""
        border = 2 * _THUMB_BORDER
        size = self._pixmap.size().scaled(
            cell - QSize(border, border), Qt.AspectRatioMode.KeepAspectRatio
        )
        return size + QSize(border, border)

    def paintEvent(self, _ev):
        b = _THUMB_BORDER
        target = self.rect().adjusted(b, b, -b, -b)
        # Taille en pixels réels : image nette sur un écran à 125 %, 150 %…
        ratio = self.devicePixelRatioF()
        wanted = QSize(round(target.width() * ratio), round(target.height() * ratio))
        if wanted.isEmpty():
            return
        if self._cache.size() != wanted:
            self._cache = self._pixmap.scaled(
                wanted,
                Qt.AspectRatioMode.IgnoreAspectRatio,  # proportions déjà respectées
                Qt.TransformationMode.SmoothTransformation,
            )
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        active = self._selected or self.underMouse()
        painter.fillRect(self.rect(), QColor("#2196F3" if active else "#cccccc"))
        painter.drawPixmap(target, self._cache)
        if self._selected:  # cadre épais sur l'image désignée par le clic droit
            painter.setPen(QPen(QColor("#2196F3"), 6))
            painter.drawRect(self.rect().adjusted(3, 3, -3, -3))

    def contextMenuEvent(self, ev):
        self._selected = True
        self.update()
        menu = QMenu(self)
        action = menu.addAction("Choisir cette image comme pochette")
        chosen = menu.exec(ev.globalPos())
        self._selected = False
        self.update()
        menu.deleteLater()
        if chosen is action:
            self.cover_requested.emit(self._image_path)

    # V2.6.6  Fix Issue #9 : l'appui ET le relâchement sont traités par la miniature
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MouseButton.LeftButton:
            ev.accept()
        else:
            super().mousePressEvent(ev)

    def mouseReleaseEvent(self, ev):
        if (
            ev.button() == Qt.MouseButton.LeftButton
            and self.rect().contains(ev.position().toPoint())
        ):
            ev.accept()
            self.clicked.emit(self._image_path)
        else:
            super().mouseReleaseEvent(ev)


class _ThumbnailArea(QScrollArea):
    """Zone « Images album » : choisit la grille qui affiche les images au plus grand.

    Toutes les images sont visibles sans défilement, tant que les cases mesurent
    au moins _THUMB_MIN pixels ; sinon un défilement vertical apparaît.
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._thumbs: list[_Thumbnail] = []
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._container = QWidget()
        self.setWidget(self._container)

    def clear(self):
        for thumb in self._thumbs:
            thumb.hide()
            thumb.deleteLater()
        self._thumbs = []
        self._relayout()

    def add(self, thumb: _Thumbnail):
        """Ajoute une miniature ; appeler refresh() après la dernière."""
        thumb.setParent(self._container)
        thumb.show()
        self._thumbs.append(thumb)

    def refresh(self):
        self._relayout()

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._relayout()

    def _best_columns(self, width: int, height: int) -> int:
        """Nombre de colonnes donnant la plus grande surface d'image (0 : aucun ne tient)."""
        best_cols, best_area = 0, 0
        count = len(self._thumbs)
        for cols in range(1, count + 1):
            rows = (count + cols - 1) // cols
            cell = QSize(
                (width - (cols - 1) * _THUMB_SPACING) // cols,
                (height - (rows - 1) * _THUMB_SPACING) // rows,
            )
            if min(cell.width(), cell.height()) < _THUMB_MIN:
                continue
            sizes = [t.fitted_size(cell) for t in self._thumbs]
            area = sum(s.width() * s.height() for s in sizes)
            if area > best_area:
                best_cols, best_area = cols, area
        return best_cols

    def _relayout(self):
        # Taille disponible sans barre de défilement : stable, donc pas d'oscillation
        avail = self.maximumViewportSize()
        width, height = avail.width(), avail.height()
        count = len(self._thumbs)
        if not count:
            self._container.resize(width, height)
            return

        cols = self._best_columns(width, height)
        if cols:
            rows = (count + cols - 1) // cols
            cell = QSize(
                (width - (cols - 1) * _THUMB_SPACING) // cols,
                (height - (rows - 1) * _THUMB_SPACING) // rows,
            )
        else:  # trop d'images : cases carrées et défilement vertical
            width -= self.verticalScrollBar().sizeHint().width()
            cols = max(1, (width + _THUMB_SPACING) // (_THUMB_MIN + _THUMB_SPACING))
            cols = min(cols, count)
            rows = (count + cols - 1) // cols
            side = max(1, (width - (cols - 1) * _THUMB_SPACING) // cols)
            cell = QSize(side, side)

        sizes = [t.fitted_size(cell) for t in self._thumbs]
        # Colonnes et lignes ajustées aux images : pas de vide entre elles
        col_w = [max(s.width() for s in sizes[c::cols]) for c in range(cols)]
        row_h = [max(s.height() for s in sizes[r * cols : (r + 1) * cols]) for r in range(rows)]
        total_w = sum(col_w) + (cols - 1) * _THUMB_SPACING
        total_h = sum(row_h) + (rows - 1) * _THUMB_SPACING
        x0 = max(0, (width - total_w) // 2)

        for i, (thumb, size) in enumerate(zip(self._thumbs, sizes)):
            r, c = divmod(i, cols)
            x = x0 + sum(col_w[:c]) + c * _THUMB_SPACING
            y = sum(row_h[:r]) + r * _THUMB_SPACING
            thumb.setGeometry(
                x + (col_w[c] - size.width()) // 2,
                y + (row_h[r] - size.height()) // 2,
                size.width(),
                size.height(),
            )
        self._container.resize(width, total_h)


# ---------------------------------------------------------------------------
# V2.6.6  Fix Issue #9 : visionneuse d'image redimensionnable
# ---------------------------------------------------------------------------
_VIEWER_HEIGHT_RATIO = 0.80  # hauteur par défaut : 80 % de l'écran
_VIEWER_MAX_WIDTH_RATIO = 0.95  # limite pour les images très larges (dos, livret)


# V2.6.6  Boutons « < » et « > » superposés à l'image (grisés en butée)
_NAV_WIDTH = 44
_NAV_HEIGHT = 64
_NAV_MARGIN = 8
_NAV_STYLE = (
    "QPushButton { background: rgba(0, 0, 0, 150); color: #ffffff;"
    " border: 1px solid rgba(255, 255, 255, 180); border-radius: 6px;"
    " font-size: 26px; font-weight: bold; }"
    "QPushButton:hover { background: rgba(33, 150, 243, 220); }"
    "QPushButton:disabled { background: rgba(128, 128, 128, 110);"
    " color: rgba(210, 210, 210, 150); border-color: rgba(200, 200, 200, 90); }"
)


class _ScaledImage(QWidget):
    """Dessine l'image à la taille du widget, en conservant ses proportions.

    Contrairement à un QLabel avec setPixmap(), ce widget n'impose pas la taille
    de l'image comme taille minimale : la fenêtre peut donc être réduite.
    """

    def __init__(self, pixmap: QPixmap, parent: QWidget | None = None):
        super().__init__(parent)
        self._pixmap = pixmap
        self.setMinimumSize(150, 150)
        # V2.6.6  Boutons de défilement, enfants du widget : ils sont SUR l'image
        self.btn_prev = self._make_nav_button("<", "Image précédente")
        self.btn_next = self._make_nav_button(">", "Image suivante")

    def _make_nav_button(self, text: str, tooltip: str) -> QPushButton:
        button = QPushButton(text, self)
        button.setFixedSize(_NAV_WIDTH, _NAV_HEIGHT)
        button.setToolTip(tooltip)
        button.setAutoDefault(False)  # la touche Entrée ne doit pas le déclencher
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        button.setStyleSheet(_NAV_STYLE)
        return button

    def set_pixmap(self, pixmap: QPixmap):
        self._pixmap = pixmap
        self._place_buttons()
        self.update()

    def image_rect(self) -> QRect:
        """Zone du widget réellement occupée par l'image."""
        size = self._pixmap.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRect(QPoint(0, 0), size)
        target.moveCenter(self.rect().center())
        return target

    def _place_buttons(self):
        """Bords gauche et droit de l'image, à mi-hauteur."""
        rect = self.image_rect()
        y = rect.center().y() - _NAV_HEIGHT // 2
        self.btn_prev.move(rect.left() + _NAV_MARGIN, y)
        self.btn_next.move(rect.right() + 1 - _NAV_MARGIN - _NAV_WIDTH, y)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._place_buttons()

    def paintEvent(self, _ev):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.drawPixmap(self.image_rect(), self._pixmap)


class _ImageViewer(QDialog):
    """Fenêtre non modale affichant une image, redimensionnable par ses coins.

    V2.6.6  Les boutons « < » et « > » font défiler les images de l'album.
    """

    def __init__(
        self,
        image_paths: list[str],
        index: int,
        pixmap: QPixmap,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._paths = list(image_paths)
        self._index = index
        self.setWindowFlag(Qt.WindowType.Window)
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        # Poignée dans le coin inférieur droit, en plus des bords de la fenêtre
        self.setSizeGripEnabled(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.image = _ScaledImage(pixmap)
        self.image.btn_prev.clicked.connect(lambda: self._step(-1))
        self.image.btn_next.clicked.connect(lambda: self._step(1))
        layout.addWidget(self.image)
        self._update_controls()

    @property
    def image_path(self) -> str:
        """Chemin de l'image actuellement affichée."""
        return self._paths[self._index]

    def _update_controls(self):
        self.setWindowTitle(
            f"{os.path.basename(self.image_path)} ({self._index + 1}/{len(self._paths)})"
        )
        self.image.btn_prev.setEnabled(self._index > 0)
        self.image.btn_next.setEnabled(self._index < len(self._paths) - 1)

    def _step(self, delta: int):
        index = self._index + delta
        if not 0 <= index < len(self._paths):
            return
        pixmap = QPixmap(self._paths[index])
        if pixmap.isNull():
            return  # fichier supprimé ou illisible depuis le chargement des miniatures
        # Fenêtre non redimensionnée par l'utilisateur : chaque image reprend la
        # taille par défaut. Sinon la taille choisie est conservée.
        default_size = self.size() == self._default_size and not self.isMaximized()
        self._index = index
        self.image.set_pixmap(pixmap)
        self._update_controls()
        if default_size:
            self.resize_for_screen(pixmap, self.screen().availableGeometry())

    def resize_for_screen(self, pixmap: QPixmap, available: QRect):
        """Taille initiale (80 % de la hauteur de l'écran) et centrage."""
        size = pixmap.size().scaled(
            QSize(
                int(available.width() * _VIEWER_MAX_WIDTH_RATIO),
                int(available.height() * _VIEWER_HEIGHT_RATIO),
            ),
            Qt.AspectRatioMode.KeepAspectRatio,
        )
        self.resize(size)
        self._default_size = self.size()  # taille réellement appliquée
        frame = QRect(QPoint(0, 0), size)
        frame.moveCenter(available.center())
        self.move(frame.topLeft())


# ---------------------------------------------------------------------------
# V2.6.4  Fenêtre Log détachée (menu contextuel « Agrandir »)
# ---------------------------------------------------------------------------
class _LogWindow(QDialog):
    """Fenêtre non modale affichant une copie synchronisée du Log.

    Son contenu initial est un clone du document du panneau « Log » ; la suite
    est tenue à jour par MainWindow (_append_log / _clear_log).
    """

    def __init__(self, source: QTextEdit, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Log")
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        self.resize(1100, 700)

        layout = QVBoxLayout(self)

        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        # Document propre à cette fenêtre : un document partagé imposerait la même
        # largeur de retour à la ligne aux deux vues.
        self.view.setDocument(source.document().clone(self.view))
        self.view.setFont(source.font())
        self.view.setLineWrapMode(source.lineWrapMode())
        layout.addWidget(self.view)

        # Bouton « Fermer » dans le coin inférieur droit
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.btn_close = QPushButton("Fermer")
        self.btn_close.setAutoDefault(False)
        self.btn_close.clicked.connect(self.close)
        buttons.addWidget(self.btn_close)
        layout.addLayout(buttons)

    def scroll_to_end(self):
        """Affiche les dernières lignes (à appeler une fois la fenêtre visible)."""
        self.view.moveCursor(QTextCursor.MoveOperation.End)
        self.view.ensureCursorVisible()
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())


# ---------------------------------------------------------------------------
# V2.7.0  Détails d'une piste (menu contextuel du tableau « Pistes audio »)
# ---------------------------------------------------------------------------
# Libellés des principales trames ID3v2 (les autres gardent leur identifiant).
_ID3_FRAME_NAMES: dict[str, str] = {
    "TIT2": "Titre",
    "TPE1": "Artiste",
    "TPE2": "Artiste album",
    "TALB": "Album",
    "TRCK": "N° de piste",
    "TPOS": "N° de disque",
    "TCON": "Genre",
    "TDRC": "Date / année",
    "TYER": "Année",
    "TCOM": "Compositeur",
    "TPE3": "Chef d'orchestre",
    "TPUB": "Éditeur / label",
    "TCMP": "Compilation",
    "TSRC": "ISRC",
    "TBPM": "BPM",
    "TKEY": "Tonalité",
    "TLAN": "Langue",
    "TENC": "Encodé par",
    "TSSE": "Logiciel d'encodage",
    "TLEN": "Durée (ms)",
    "COMM": "Commentaire",
    "USLT": "Paroles",
    "TXXX": "Tag personnalisé",
    "WXXX": "URL personnalisée",
    "WOAR": "URL artiste",
    "WOAS": "URL source",
    "POPM": "Popularimètre",
    "PRIV": "Données privées",
    "UFID": "Identifiant unique",
}
_ID3_FRAME_ORDER = ["TIT2", "TPE1", "TPE2", "TALB", "TRCK", "TPOS", "TCON", "TDRC", "TYER"]
_MAX_VALUE_CHARS = 300  # au-delà (paroles…), le tableau tronque ; l'info-bulle garde tout

# Workers d'analyse dont la fenêtre a été fermée avant la fin du calcul : on les
# garde en vie jusqu'à leur terminaison (détruire un QThread actif fait planter Qt).
_ORPHAN_WORKERS: set = set()


def _frame_text(frame) -> str:
    """Valeur lisible d'une trame ID3 (texte, URL ou, à défaut, sa description)."""
    text = getattr(frame, "text", None)
    if isinstance(text, (list, tuple)):
        return " / ".join(str(t) for t in text)
    if text is not None:
        return str(text)
    url = getattr(frame, "url", None)
    if url is not None:
        return str(url)
    return str(frame.pprint()).split("=", 1)[-1]


def _format_size(n_bytes: int) -> str:
    if n_bytes >= 1024 * 1024:
        return f"{n_bytes / (1024 * 1024):.2f} Mo"
    return f"{n_bytes / 1024:.1f} Ko"


def _format_duration(seconds: float) -> str:
    total = int(round(seconds))
    return f"{total // 60}:{total % 60:02d}"


def _read_track_details(path: str) -> dict:
    """Lit les tags ID3, les infos techniques et la cover d'un MP3 (rapide).

    Le cutoff n'est PAS calculé ici (analyse spectrale lente) : voir
    _TrackAnalysisWorker.
    Retourne {"tags": [(libellé, valeur)], "tech": [(libellé, valeur)],
              "cover": bytes | None, "cover_info": str, "error": str}.
    """
    details: dict = {"tags": [], "tech": [], "cover": None, "cover_info": "", "error": ""}

    try:
        audio = MP3(path)
    except Exception as exc:
        details["error"] = f"Fichier illisible : {exc}"
        return details

    # ── Informations techniques ───────────────────────────────────────
    info = audio.info
    bm = getattr(info, "bitrate_mode", None)
    bm_name = getattr(bm, "name", "")
    bitrate = f"{round(info.bitrate / 1000)} kbps"
    if bm_name and bm_name != "UNKNOWN":
        bitrate += f" ({bm_name})"
    mode_map = {0: "Stéréo", 1: "Joint stéréo", 2: "Double mono", 3: "Mono"}
    tech = [
        ("Fichier", os.path.basename(path)),
        ("Dossier", os.path.dirname(path)),
        ("Taille", _format_size(os.path.getsize(path))),
        ("Durée", _format_duration(info.length)),
        ("Bitrate", bitrate),
        ("Fréquence d'échantillonnage", f"{info.sample_rate} Hz"),
        ("Canaux", f"{info.channels} – {mode_map.get(int(getattr(info, 'mode', -1)), '?')}"),
        ("Format", f"MPEG {info.version} Layer {info.layer}"),
    ]
    encoder = getattr(info, "encoder_info", "")
    if encoder:
        tech.append(("Encodeur", str(encoder)))
    details["tech"] = tech

    # ── Tags ID3 (toutes les trames sauf les images) ──────────────────
    tags = audio.tags if isinstance(audio.tags, ID3) else None
    if tags is None:
        return details

    rows: list[tuple[str, str]] = []
    for frame in tags.values():
        fid = frame.FrameID
        if fid == "APIC":
            continue
        label = _ID3_FRAME_NAMES.get(fid, fid)
        desc = getattr(frame, "desc", "")
        if desc and fid in ("TXXX", "WXXX", "COMM", "USLT"):
            label = f"{label} ({desc})" if fid in ("TXXX", "WXXX") else f"{label} [{desc}]"
        rows.append((fid, label, _frame_text(frame)))
    rows.sort(
        key=lambda r: (
            _ID3_FRAME_ORDER.index(r[0]) if r[0] in _ID3_FRAME_ORDER else len(_ID3_FRAME_ORDER),
            r[1].lower(),
        )
    )
    details["tags"] = [(label, value) for _, label, value in rows]

    # ── Cover : image « face avant » (type 3) sinon la première ───────
    covers = tags.getall("APIC")
    if covers:
        front = next((c for c in covers if int(c.type) == 3), covers[0])
        details["cover"] = bytes(front.data)
        extra = f" ({len(covers)} images dans le fichier)" if len(covers) > 1 else ""
        details["cover_info"] = f"{front.mime} – {_format_size(len(front.data))}{extra}"
    return details


class _TrackAnalysisWorker(QThread):
    """Calcule le cutoff d'un MP3 (analyse_qualite.analyze_one) hors du thread GUI."""

    result = pyqtSignal(dict)

    def __init__(self, path: str):
        super().__init__()
        self._path = path

    def run(self):
        try:
            # Import ici : si librosa manque, l'erreur s'affiche dans la fenêtre
            from analyse_qualite import analyze_one

            self.result.emit(analyze_one(Path(self._path)))
        except Exception as exc:
            self.result.emit({"spectrum_error": str(exc)})


def _make_kv_table(rows: list[tuple[str, str]], headers: tuple[str, str]) -> QTableWidget:
    """Tableau à deux colonnes (propriété / valeur), en lecture seule."""
    table = QTableWidget(len(rows), 2)
    table.setHorizontalHeaderLabels(list(headers))
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setAlternatingRowColors(True)
    table.setWordWrap(True)
    hdr = table.horizontalHeader()
    hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
    hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
    for r, (key, value) in enumerate(rows):
        k_item = QTableWidgetItem(key)
        k_item.setFont(QFont("Sans", 10, QFont.Weight.Bold))
        shown = value if len(value) <= _MAX_VALUE_CHARS else value[:_MAX_VALUE_CHARS] + "…"
        v_item = QTableWidgetItem(shown)
        v_item.setToolTip(value)
        table.setItem(r, 0, k_item)
        table.setItem(r, 1, v_item)
    table.resizeRowsToContents()
    return table


class _TrackDetailsDialog(QDialog):
    """Fenêtre non modale : tags MP3, bitrate, cutoff et cover d'une piste."""

    _COVER_SIZE = 320

    def __init__(self, path: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle(f"Détails – {os.path.basename(path)}")
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.resize(1000, 640)
        self._path = path
        self._worker: _TrackAnalysisWorker | None = None

        details = _read_track_details(path)

        root = QVBoxLayout(self)
        body = QHBoxLayout()
        root.addLayout(body, 1)

        # ── Colonne gauche : cover ────────────────────────────────────
        left = QVBoxLayout()
        left.addWidget(_make_label("Cover", size=11, bold=True))
        self.lbl_cover = QLabel()
        self.lbl_cover.setFixedSize(self._COVER_SIZE, self._COVER_SIZE)
        self.lbl_cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_cover.setFrameShape(QFrame.Shape.Box)
        pix = QPixmap()
        if details["cover"] and pix.loadFromData(details["cover"]):
            self.lbl_cover.setPixmap(
                pix.scaled(
                    QSize(self._COVER_SIZE, self._COVER_SIZE),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            caption = f"{pix.width()} × {pix.height()} px – {details['cover_info']}"
        else:
            self.lbl_cover.setText("Aucune cover\nintégrée dans ce fichier")
            self.lbl_cover.setStyleSheet("color:#999; font-style:italic;")
            caption = ""
        left.addWidget(self.lbl_cover)
        lbl_caption = QLabel(caption)
        lbl_caption.setWordWrap(True)
        lbl_caption.setMaximumWidth(self._COVER_SIZE)
        lbl_caption.setStyleSheet("color:#666;")
        left.addWidget(lbl_caption)
        left.addStretch()
        body.addLayout(left)

        # ── Colonne droite : infos techniques + tags ──────────────────
        right = QVBoxLayout()
        body.addLayout(right, 1)

        if details["error"]:
            err = QLabel(f"❌ {details['error']}")
            err.setWordWrap(True)
            right.addWidget(err)
        else:
            tech_rows = list(details["tech"])
            # Le cutoff demande une analyse spectrale : ligne mise à jour plus tard
            self._cutoff_row = len(tech_rows)
            tech_rows.append(("Cutoff", "Calcul en cours…"))
            tech_rows.append(("Qualité estimée", "Calcul en cours…"))

            right.addWidget(_make_label("Informations techniques", size=11, bold=True))
            self.tbl_tech = _make_kv_table(tech_rows, ("Propriété", "Valeur"))
            # Hauteur ajustée au contenu (le tableau des tags prend le reste)
            h = self.tbl_tech.horizontalHeader().height() + 2 * self.tbl_tech.frameWidth()
            h += sum(self.tbl_tech.rowHeight(r) for r in range(self.tbl_tech.rowCount()))
            self.tbl_tech.setFixedHeight(h + 4)
            self.tbl_tech.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            right.addWidget(self.tbl_tech)

            right.addWidget(_make_label("Tags MP3 (ID3)", size=11, bold=True))
            if details["tags"]:
                right.addWidget(_make_kv_table(details["tags"], ("Tag", "Valeur")), 1)
            else:
                none = QLabel("Aucun tag ID3 dans ce fichier.")
                none.setStyleSheet("color:#999; font-style:italic;")
                right.addWidget(none)
                right.addStretch()

            self._start_analysis()

        # ── Bouton Fermer ─────────────────────────────────────────────
        buttons = QHBoxLayout()
        buttons.addStretch()
        btn_close = QPushButton("Fermer")
        btn_close.setAutoDefault(False)
        btn_close.clicked.connect(self.close)
        buttons.addWidget(btn_close)
        root.addLayout(buttons)

    # ── Cutoff (asynchrone) ───────────────────────────────────────────
    def _start_analysis(self):
        self._worker = _TrackAnalysisWorker(self._path)
        self._worker.result.connect(self._on_analysis)
        self._worker.start()

    def _set_tech_value(self, row: int, text: str, tooltip: str = ""):
        item = self.tbl_tech.item(row, 1)
        item.setText(text)
        item.setToolTip(tooltip or text)

    def _on_analysis(self, res: dict):
        cutoff_row, quality_row = self._cutoff_row, self._cutoff_row + 1
        if res.get("spectrum_error"):
            self._set_tech_value(cutoff_row, f"Indisponible : {res['spectrum_error']}")
            self._set_tech_value(quality_row, "–")
            return
        cutoff = res.get("cutoff_hz")
        if cutoff is None:
            self._set_tech_value(cutoff_row, "Pas de coupure franche détectée")
        else:
            self._set_tech_value(cutoff_row, f"≈ {cutoff:,} Hz".replace(",", " "))
        quality = res.get("estimated_quality") or "–"
        alert = res.get("alerte") or ""
        self._set_tech_value(quality_row, f"{quality}  {alert}".strip())

    def closeEvent(self, ev):
        # Fenêtre fermée pendant le calcul : le thread finit seul en arrière-plan
        worker = self._worker
        if worker is not None and worker.isRunning():
            worker.result.disconnect(self._on_analysis)
            _ORPHAN_WORKERS.add(worker)
            worker.finished.connect(lambda w=worker: _ORPHAN_WORKERS.discard(w))
        super().closeEvent(ev)


# ---------------------------------------------------------------------------
# V2.8.0  Lecteur de pistes (barre en bas de la fenêtre principale)
# ---------------------------------------------------------------------------
_SETTINGS_ORG = "tagger"
_SETTINGS_APP = "tagger_gui"
_DEFAULT_VOLUME = 80  # 0..100, mémorisé entre deux lancements (QSettings)


class _PlayerBar(QFrame):
    """Barre de lecture : précédent / lecture-pause / stop / suivant, position, volume, ✕.

    Masquée par défaut. Le moteur est QMediaPlayer (backend FFmpeg de Qt >= 6.5),
    identique sous Linux et Windows. La barre ne connaît pas le tableau des pistes :
    MainWindow lui donne les fichiers à jouer et traite « précédent / suivant ».
    """

    track_changed = pyqtSignal(str)  # chemin de la piste chargée ("" si libérée)
    prev_requested = pyqtSignal()
    next_requested = pyqtSignal()
    error = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self._path = ""
        self._seeking = False  # True pendant que l'utilisateur déplace le curseur
        self._settings = QSettings(_SETTINGS_ORG, _SETTINGS_APP)

        self._audio = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)

        sp = QStyle.StandardPixmap
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(6)

        self.btn_prev = self._make_button(sp.SP_MediaSkipBackward, "Piste précédente")
        self.btn_play = self._make_button(sp.SP_MediaPlay, "Lecture / pause (espace)")
        self.btn_stop = self._make_button(sp.SP_MediaStop, "Stop")
        self.btn_next = self._make_button(sp.SP_MediaSkipForward, "Piste suivante")
        for btn in (self.btn_prev, self.btn_play, self.btn_stop, self.btn_next):
            layout.addWidget(btn)

        # Position dans la piste (en millisecondes)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.slider, 1)

        self.lbl_time = QLabel("0:00 / 0:00")
        self.lbl_time.setMinimumWidth(
            self.lbl_time.fontMetrics().horizontalAdvance("00:00 / 00:00") + 8
        )
        self.lbl_time.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.lbl_time)

        # Volume
        lbl_vol = QLabel()
        lbl_vol.setPixmap(self.style().standardIcon(sp.SP_MediaVolume).pixmap(18, 18))
        layout.addWidget(lbl_vol)
        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 100)
        self.vol_slider.setFixedWidth(110)
        self.vol_slider.setToolTip("Volume")
        self.vol_slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.vol_slider)

        # Fermeture (extrémité droite)
        self.btn_close = QToolButton()
        self.btn_close.setText("✕")
        self.btn_close.setAutoRaise(True)
        self.btn_close.setToolTip("Fermer le lecteur")
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.btn_close)

        # Volume mémorisé
        try:
            volume = int(self._settings.value("player/volume", _DEFAULT_VOLUME, type=int))
        except (TypeError, ValueError):
            volume = _DEFAULT_VOLUME
        self.vol_slider.setValue(max(0, min(100, volume)))
        self._apply_volume(self.vol_slider.value(), save=False)
        self.vol_slider.valueChanged.connect(self._apply_volume)

        # Boutons
        self.btn_prev.clicked.connect(self.prev_requested)
        self.btn_next.clicked.connect(self.next_requested)
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_stop.clicked.connect(self._player.stop)
        self.btn_close.clicked.connect(self._on_close_clicked)
        self.set_nav_enabled(False, False)

        # Position
        self.slider.sliderPressed.connect(self._on_seek_pressed)
        self.slider.sliderMoved.connect(self._show_time)
        self.slider.sliderReleased.connect(self._on_seek_released)

        # Lecteur
        self._player.positionChanged.connect(self._on_position)
        self._player.durationChanged.connect(self._on_duration)
        self._player.playbackStateChanged.connect(self._on_state)
        self._player.errorOccurred.connect(
            lambda _err, msg: self.error.emit(msg or "erreur de lecture")
        )

    # ── Construction ─────────────────────────────────────────────────
    def _make_button(self, pixmap: QStyle.StandardPixmap, tooltip: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(self.style().standardIcon(pixmap))
        button.setIconSize(QSize(20, 20))
        button.setToolTip(tooltip)
        button.setAutoRaise(True)
        # Pas de focus : la barre d'espace reste dédiée au raccourci lecture / pause
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    # ── API pour MainWindow ──────────────────────────────────────────
    @property
    def current_path(self) -> str:
        """Chemin de la piste chargée ("" si aucune)."""
        return self._path

    def play_file(self, path: str):
        """Charge et joue la piste ; affiche la barre si elle était masquée."""
        self._path = path
        self.setToolTip(os.path.basename(path))
        self._player.setSource(QUrl.fromLocalFile(path))
        self._player.play()
        self.show()
        self.track_changed.emit(path)

    def toggle_play(self):
        if not self._path:
            return
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self._player.pause()
        else:
            self._player.play()

    def release(self):
        """Arrête la lecture et libère le fichier (verrouillé sous Windows tant qu'il est ouvert)."""
        self._player.stop()
        self._player.setSource(QUrl())
        self._path = ""
        self.setToolTip("")
        self.track_changed.emit("")

    def set_nav_enabled(self, prev_enabled: bool, next_enabled: bool):
        self.btn_prev.setEnabled(prev_enabled)
        self.btn_next.setEnabled(next_enabled)

    # ── Slots internes ───────────────────────────────────────────────
    def _on_close_clicked(self):
        self.release()
        self.hide()

    def _apply_volume(self, value: int, save: bool = True):
        # Le curseur est « perceptuel » : conversion vers le volume linéaire de Qt
        linear = QAudio.convertVolume(
            value / 100.0,
            QAudio.VolumeScale.LogarithmicVolumeScale,
            QAudio.VolumeScale.LinearVolumeScale,
        )
        self._audio.setVolume(linear)
        if save:
            self._settings.setValue("player/volume", value)

    def _on_seek_pressed(self):
        self._seeking = True

    def _on_seek_released(self):
        self._seeking = False
        self._player.setPosition(self.slider.sliderPosition())

    def _on_position(self, position_ms: int):
        if not self._seeking:  # sinon le curseur lutterait contre la souris
            self.slider.setValue(position_ms)
            self._show_time(position_ms)

    def _on_duration(self, duration_ms: int):
        self.slider.setRange(0, max(0, duration_ms))
        self._show_time(self.slider.value())

    def _show_time(self, position_ms: int):
        self.lbl_time.setText(
            f"{_format_duration(position_ms / 1000)} / "
            f"{_format_duration(self._player.duration() / 1000)}"
        )

    def _on_state(self, state: QMediaPlayer.PlaybackState):
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        icon = QStyle.StandardPixmap.SP_MediaPause if playing else QStyle.StandardPixmap.SP_MediaPlay
        self.btn_play.setIcon(self.style().standardIcon(icon))
        if state == QMediaPlayer.PlaybackState.StoppedState:
            # Stop, fin de piste ou changement de piste : retour au début
            self.slider.setValue(0)
            self._show_time(0)


# ---------------------------------------------------------------------------
# Fenêtre principale
# ---------------------------------------------------------------------------
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(1400, 820)
        self._worker: _TaggerWorker | None = None
        self._quality_worker: _QualityWorker | None = None
        # V2.6.4  Fenêtre Log détachée (None tant qu'elle n'est pas ouverte)
        self._log_window: _LogWindow | None = None
        # Fenêtre « Analyse Qualité » (None tant qu'aucune analyse n'est terminée)
        self._quality_report: QDialog | None = None
        self._quality_wait: _WaitDialog | None = None
        # V2.6.6  Images affichées en miniatures et visionneuses ouvertes
        self._image_paths: list[str] = []
        self._image_viewers: list[_ImageViewer] = []
        # V2.6.0  Type d'album detecte par tagger.py AVANT tagging (None = a calculer depuis les tags)
        self._tagger_album_type: str | None = None
        self._tagger_album_reason: str = ""
        self._tagger_album_dominant: str | None = None  # V2.6.1
        # Dossier actuellement affiché (détecte le choix d'un nouveau dossier)
        self._shown_folder: str = ""
        # Dossier « Artiste -- Album » créé par la dernière exécution du tagger
        self._final_folder: str = ""

        # tagger.py est dans src/ ; ce fichier est dans src/gui/
        self._script_path = os.path.normpath(
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tagger.py")
        )

        # Titre de la fenêtre avec le numéro de version lu dans tagger.py
        version = _read_tagger_version(self._script_path)
        title = "Tagger GUI – Discogs Audio Tagger"
        self.setWindowTitle(f"{title} – tagger {version}" if version else title)
        self._build_ui()
        # Le dossier par défaut ne compte pas comme un nouveau choix
        self._shown_folder = self._current_folder_key()

    # ------------------------------------------------------------------
    # Construction de l'interface
    # ------------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(6)

        # ── Splitter : panneau gauche | panneau droit ──────────────────
        splitter = QSplitter(Qt.Orientation.Horizontal)
        # Poignée large (8 px) : facile à viser ; l'apparence (trait au repos,
        # ligne bleue au survol / pendant le glissement) est dans la feuille de
        # style globale de main() : « QSplitter::handle:horizontal ».
        splitter.setHandleWidth(8)
        splitter.setChildrenCollapsible(False)  # un panneau ne peut pas être réduit à 0
        splitter.setStretchFactor(0, 1)  # gauche
        splitter.setStretchFactor(1, 3)  # droite
        root.addWidget(splitter, stretch=1)

        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_right_panel())

        # ── Zone de log en bas ─────────────────────────────────────────
        log_group = QGroupBox("Log")
        log_vbox = QVBoxLayout(log_group)
        log_vbox.setContentsMargins(4, 4, 4, 4)
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setMaximumHeight(180)
        self.log_edit.setFont(QFont("Courier", 9))
        # V2.6.2  Menu contextuel du Log (clic droit), en français
        self.log_edit.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.log_edit.customContextMenuRequested.connect(self._show_log_context_menu)
        log_vbox.addWidget(self.log_edit)
        root.addWidget(log_group)

        # V2.8.0  Lecteur de pistes : masqué tant qu'aucune piste n'est jouée,
        #         sur toute la largeur de la fenêtre, sous le Log
        self.player_bar = _PlayerBar()
        self.player_bar.hide()
        self.player_bar.track_changed.connect(self._on_player_track_changed)
        self.player_bar.prev_requested.connect(lambda: self._play_adjacent(-1))
        self.player_bar.next_requested.connect(lambda: self._play_adjacent(1))
        self.player_bar.error.connect(self._on_player_error)
        root.addWidget(self.player_bar)
        # Barre d'espace : lecture / pause quand le lecteur est affiché
        # (les champs de saisie gardent la barre d'espace pour le texte)
        self._play_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        self._play_shortcut.activated.connect(self._on_space_pressed)

        # Information si le token a été lu depuis l'environnement
        if self._token_from_env_loaded:
            self._append_log(
                "<b style='color:#4CAF50'>✓ Token Discogs lu depuis "
                "la variable d'environnement.</b>"
            )

    # ── Panneau gauche ────────────────────────────────────────────────
    @staticmethod
    def _make_bold_label(text: str) -> QLabel:
        """Libellé de champ en gras (police par défaut conservée) : champs obligatoires."""
        lbl = QLabel(text)
        font = lbl.font()
        font.setBold(True)
        lbl.setFont(font)
        return lbl

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        panel.setMinimumWidth(380)
        vbox = QVBoxLayout(panel)
        vbox.setSpacing(8)

        # --- Groupe : Paramètres ---
        grp = QGroupBox("Paramètres")
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Barcode
        self.inp_barcode = QLineEdit()
        self.inp_barcode.setPlaceholderText("Obligatoire ex : 081227819781")
        barcode_w = QWidget()
        barcode_h = QHBoxLayout(barcode_w)
        barcode_h.setContentsMargins(0, 0, 0, 0)
        barcode_h.addWidget(self.inp_barcode)
        # Bouton loupe : même taille et même couleur que le bouton « Q »
        self.btn_barcode = QPushButton()
        self.btn_barcode.setIcon(_magnifier_icon())
        self.btn_barcode.setFixedWidth(36)
        self.btn_barcode.setStyleSheet(_GREEN_BUTTON_STYLE)
        self.btn_barcode.setToolTip("Rechercher le code-barre sur Discogs")
        self.btn_barcode.clicked.connect(self._open_barcode_search)
        barcode_h.addWidget(self.btn_barcode)
        # Même hauteur que le champ, quelle que soit la police ou la mise à l'échelle
        self.btn_barcode.setFixedHeight(self.inp_barcode.sizeHint().height())
        form.addRow(self._make_bold_label("Code-Barre * :"), barcode_w)

        # Dossier audio + bouton Browse
        folder_w = QWidget()
        folder_h = QHBoxLayout(folder_w)
        folder_h.setContentsMargins(0, 0, 0, 0)
        self.inp_folder = QLineEdit("/home/jm/Audio/MP3/")
        btn_browse = QPushButton("…")
        btn_browse.setFixedWidth(36)
        btn_browse.clicked.connect(self._browse_folder)
        # Bouton Qualité (fond vert, "Q" blanc, même taille que le bouton "…")
        self.btn_quality = QPushButton("Q")
        self.btn_quality.setFixedWidth(36)
        self.btn_quality.setStyleSheet(_GREEN_BUTTON_STYLE)
        self.btn_quality.setToolTip("Vérifier la qualité des fichiers MP3")
        self.btn_quality.clicked.connect(self._check_quality)
        # V2.6.0  Nouveau dossier : la valeur detectee par tagger.py n'est plus valable
        self.inp_folder.textChanged.connect(self._reset_tagger_album_type)
        # V2.6.1  Detection du type d'album quand la saisie du dossier est validee
        #         (Entree / perte de focus) ; apres « … » : voir _browse_folder()
        self.inp_folder.editingFinished.connect(self._on_folder_changed)
        folder_h.addWidget(self.inp_folder)
        folder_h.addWidget(btn_browse)
        folder_h.addWidget(self.btn_quality)
        # « … » et « Q » : même hauteur que le champ, comme la loupe
        for button in (btn_browse, self.btn_quality):
            button.setFixedHeight(self.inp_folder.sizeHint().height())
        form.addRow(self._make_bold_label("Dossier audio * :"), folder_w)

        # V2.6.1  Type d'album detecte par tagger.py (NORMAL / MULTI / COMPILATION)
        self.lbl_album_type = QLabel("(non détecté)")
        self.lbl_album_type.setWordWrap(True)
        self.lbl_album_type.setStyleSheet("color:#999; font-style:italic;")
        form.addRow("Type d'album :", self.lbl_album_type)

        # Niveau de log
        self.cmb_loglevel = QComboBox()
        self.cmb_loglevel.addItems(["INFO", "DEBUG", "WARNING", "ERROR"])
        form.addRow("Niveau de log :", self.cmb_loglevel)

        # Compositeur
        self.chk_compositeur = QCheckBox("Ajouter le compositeur au titre")
        form.addRow("", self.chk_compositeur)

        # Genre
        # Liste de valeurs modifiable : choix dans la liste, saisie libre
        # possible (confirmée à l'exécution) ou champ vide (genre Discogs).
        self.cmb_genre = QComboBox()
        self.cmb_genre.setEditable(True)
        self.cmb_genre.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.cmb_genre.addItem("")  # entrée vide = non renseigné
        self.cmb_genre.addItems(_GENRES)
        self.cmb_genre.setCurrentIndex(0)
        self.cmb_genre.lineEdit().setPlaceholderText(
            "(optionnel – sinon genre DISCOGS)"
        )
        form.addRow("Genre :", self.cmb_genre)

        # Release ID
        self.inp_release = QLineEdit()
        self.inp_release.setPlaceholderText("(optionnel – ex: 30305858 ou [r30305858])")
        form.addRow("DISCOGS Release ID :", self.inp_release)

        # Interprète
        self.inp_interprete = QLineEdit()
        self.inp_interprete.setPlaceholderText("(optionnel – sinon artiste(s) DISCOGS)")
        form.addRow("Interprète (s) :", self.inp_interprete)

        # V2.5.6  Artiste de l'album (optionnel : sinon = interprète / artiste Discogs)
        self.inp_albumartist = QLineEdit()
        self.inp_albumartist.setPlaceholderText(
            "(optionnel – sinon artiste de l'album DISCOGS)"
        )
        form.addRow("Artiste de l'album :", self.inp_albumartist)

        # Titre de l'album (optionnel : sinon titre Discogs)
        self.inp_album = QLineEdit()
        self.inp_album.setPlaceholderText("(optionnel – sinon titre Discogs)")
        form.addRow("Titre album :", self.inp_album)

        # Discogs Token
        # Si le token est présent dans l'environnement (DISCOGS_TOKEN ou
        # TOKEN_DISCOGS), le champ est pré-rempli : en mode Password, il
        # s'affiche sous forme d'astérisques pour indiquer que le token a
        # bien été lu.
        self.inp_token = QLineEdit()
        self.inp_token.setEchoMode(QLineEdit.EchoMode.Password)
        env_token = _token_from_env()
        self._token_from_env_loaded = bool(env_token)
        if env_token:
            self.inp_token.setText(env_token)
            self.inp_token.setToolTip(
                "Token lu depuis la variable d'environnement "
                "(DISCOGS_TOKEN / TOKEN_DISCOGS)"
            )
        else:
            self.inp_token.setPlaceholderText("(demandé au lancement si vide)")
        form.addRow("DISCOGS Token :", self.inp_token)

        grp.setLayout(form)
        vbox.addWidget(grp)

        # --- Boutons action ---
        self.btn_run = QPushButton("▶  Exécuter Tagger")
        self.btn_run.setFixedHeight(38)
        self.btn_run.setStyleSheet(
            "QPushButton          { background:#4CAF50; color:#fff; font-weight:bold;"
            "                       border-radius:5px; font-size:13px; }"
            "QPushButton:hover    { background:#45a049; }"
            "QPushButton:disabled { background:#aaa; color:#ccc; }"
        )
        self.btn_run.clicked.connect(self._run_tagger)
        vbox.addWidget(self.btn_run)

        btn_refresh = QPushButton("↻  Rafraîchir ")
        btn_refresh.setFixedHeight(32)
        # V2.5.9  Le clic vide le Log puis rafraîchit le tableau
        btn_refresh.clicked.connect(self._on_refresh_clicked)
        vbox.addWidget(btn_refresh)

        # --- Groupe : Images album ---
        img_grp = QGroupBox("Images album")
        img_vbox = QVBoxLayout(img_grp)
        img_vbox.setContentsMargins(4, 4, 4, 4)

        self._thumbnails = _ThumbnailArea()  # V2.8.1
        img_vbox.addWidget(self._thumbnails)

        img_grp.setLayout(img_vbox)
        vbox.addWidget(img_grp, stretch=1)
        return panel

    # ── Panneau droit ─────────────────────────────────────────────────
    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        vbox = QVBoxLayout(panel)
        vbox.setSpacing(4)

        # Titre
        vbox.addWidget(_make_label("Pistes audio", size=12, bold=True))

        # Tableau
        # V2.5.6  Colonne "Artiste album" ajoutée (index 4) : Qualité passe à l'index 7
        headers = [
            "Fichier",
            "N°",
            "Titre",
            "Artiste",
            "Artiste album",
            "Album",
            "Genre",
            "Qualité",
        ]
        self.table = QTableWidget()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)

        # V2.8.2  Colonnes redimensionnables à la souris (mode Interactive).
        #         Stretch / ResizeToContents imposent la largeur et bloquent le glisser.
        #         Les largeurs sont ajustées au contenu à chaque rafraîchissement
        #         (_fit_table_columns) puis restent modifiables par l'utilisateur.
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setMinimumSectionSize(40)
        hdr.setStretchLastSection(True)  # la dernière colonne (Qualité) comble l'espace libre

        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        # V2.7.0  Menu contextuel (clic droit) sur une piste : Affiche détails / Jouer
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_track_context_menu)
        # Double clic sur une piste : même action que « Affiche détails »
        self.table.cellDoubleClicked.connect(self._on_track_double_clicked)
        vbox.addWidget(self.table)

        # Légende : du pire (rouge) au meilleur (vert)
        legend = QWidget()
        lh = QHBoxLayout(legend)
        lh.setContentsMargins(0, 2, 0, 2)
        lh.addWidget(_make_label("Qualité :"))
        for _, label, bg, _ in reversed(_QUALITY_LEVELS):
            swatch = QLabel()
            swatch.setFixedSize(14, 14)
            swatch.setStyleSheet(
                f"background:{bg}; border:1px solid #888; border-radius:2px;"
            )
            lh.addWidget(swatch)
            lh.addWidget(_make_label(label, size=9))
            lh.addSpacing(6)
        lh.addStretch()
        vbox.addWidget(legend)

        # V2.5.6  Contrôle de l'artiste de l'album (vide / différent selon les pistes)
        self.lbl_albumartist_check = QLabel("")
        self.lbl_albumartist_check.setWordWrap(True)
        vbox.addWidget(self.lbl_albumartist_check)

        return panel

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------
    def _browse_folder(self):
        cur = self.inp_folder.text()
        path = QFileDialog.getExistingDirectory(
            self, "Choisir le dossier audio", cur if os.path.isdir(cur) else ""
        )
        if path:
            self.inp_folder.setText(path)
            # V2.6.1  setText() n'emet pas editingFinished : detection explicite
            self._on_folder_changed()

    # ── Recherche du code-barre ───────────────────────────────────────
    def _open_barcode_search(self):
        """Loupe : ouvre la fenêtre « Recherche Code-Barre »."""
        token = self.inp_token.text().strip() or _token_from_env()
        if not token:
            token, ok = QInputDialog.getText(
                self,
                "Token Discogs",
                "Saisissez votre token Discogs :\n"
                "(https://www.discogs.com/settings/developers)",
                QLineEdit.EchoMode.Password,
            )
            token = token.strip()
            if not ok or not token:
                self._append_log(
                    "<b style='color:red'>Recherche Code-Barre : le token Discogs "
                    "est obligatoire.</b>"
                )
                return
            self.inp_token.setText(token)
        try:
            from barcode_windows import BarcodeSearchDialog

            dialog = BarcodeSearchDialog(
                self.inp_folder.text(), token, self._append_log, self
            )
        except Exception as exc:
            esc = str(exc).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            self._append_log(f"<b style='color:#e53935'>✗ Recherche Code-Barre : {esc}</b>")
            return
        dialog.chosen.connect(self._on_barcode_chosen)
        dialog.exec()
        dialog.deleteLater()

    def _on_barcode_chosen(self, barcode: str, release_id: str):
        self.inp_barcode.setText(barcode)
        self.inp_release.setText(release_id)
        self._append_log(
            f"<b style='color:#4CAF50'>✓ Code-barre {barcode} sélectionné "
            f"(Release ID {release_id}).</b>"
        )

    def _on_refresh_clicked(self):
        """Bouton « Rafraîchir tableau » : vide le Log puis rafraîchit le tableau et les images.

        V2.5.9  Slot dédié au clic uniquement : _refresh_table() reste appelée
        telle quelle par _on_finished() (le Log du tagger n'est donc pas effacé
        après une exécution).
        Le clic est ignoré tant que l'analyse qualité (bouton « Q ») tourne.
        """
        if self._quality_worker is not None and self._quality_worker.isRunning():
            return  # analyse qualité en cours : on ne touche pas au Log

        self._clear_log()
        self._append_log("<b style='color:#2196F3'>↻ Tableau rafraîchi</b>")
        self._refresh_table()
        self._refresh_images()

    def _check_quality(self):
        """Bouton Qualité : analyse les MP3 du « Dossier audio » (résultats dans le Log)."""
        if self._quality_worker is not None and self._quality_worker.isRunning():
            return  # analyse déjà en cours

        self._append_log(
            "<b style='color:#4CAF50'>✓ Lancement vérification de la qualité des fichiers MP3 dans le dossier Audio"
        )

        # Tableau aligné : pas de retour à la ligne automatique dans le Log
        self._set_log_wrap_mode(QTextEdit.LineWrapMode.NoWrap)
        self.btn_quality.setEnabled(False)

        self._quality_worker = _QualityWorker(self.inp_folder.text().strip())
        self._quality_worker.log_line.connect(self._on_quality_line)
        self._quality_worker.done.connect(self._on_quality_done)
        self._quality_worker.report.connect(self._show_quality_report)
        self._quality_wait = _WaitDialog(
            "Génération du rapport d'analyse qualité en cours ....", self
        )
        self._quality_wait.show()
        self._quality_worker.start()

    def _on_quality_line(self, line: str):
        esc = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if line.startswith("❌"):
            color = "#e53935"
        elif "⚠️" in line:
            color = "#fb8c00"
        elif line.startswith("✅"):
            color = "#4CAF50"
        else:
            color = "#212121"
        # <pre> : conserve les espaces, donc l'alignement du tableau
        self._append_log(f"<pre style='margin:0; color:{color}'>{esc}</pre>")

    def _on_quality_done(self, rc: int):
        self._close_quality_wait()  # aussi en cas d'erreur (aucun rapport)
        self.btn_quality.setEnabled(True)
        self._set_log_wrap_mode(QTextEdit.LineWrapMode.WidgetWidth)

    def _show_quality_report(self, report: dict):
        """Ouvre la fenêtre « Analyse Qualité » (remplace celle de l'analyse précédente)."""
        try:
            from rapport_qualite import QualityReportDialog

            dialog = QualityReportDialog(report, self)
        except Exception as exc:
            esc = str(exc).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            self._append_log(f"<b style='color:#e53935'>✗ Rapport qualité : {esc}</b>")
            return
        if self._quality_report is not None:
            self._quality_report.close()
            self._quality_report.deleteLater()
        self._quality_report = dialog
        dialog.show()
        self._close_quality_wait()  # remplacée par la fenêtre du rapport

    def _close_quality_wait(self):
        if self._quality_wait is not None:
            self._quality_wait.done(0)
            self._quality_wait.deleteLater()
            self._quality_wait = None

    def _resolve_genre(self) -> str | None:
        """Valide le genre saisi.

        Retourne :
          - ""   si le champ est vide (le genre Discogs sera utilisé) ;
          - le genre de la liste (casse de la liste respectée) s'il existe ;
          - le nouveau genre s'il est absent de la liste ET que l'utilisateur
            confirme son ajout (il est alors ajouté à la liste) ;
          - None si l'utilisateur refuse le nouveau genre (exécution annulée).
        """
        genre = self.cmb_genre.currentText().strip()
        if not genre:
            return ""

        # Recherche insensible à la casse : « rock » → « Rock »
        for idx in range(self.cmb_genre.count()):
            existing = self.cmb_genre.itemText(idx)
            if existing and existing.casefold() == genre.casefold():
                self.cmb_genre.setCurrentIndex(idx)
                return existing

        # Genre inconnu : demande de confirmation
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Nouveau genre")
        box.setText("Ce genre n'existe pas dans la liste, Confirmez-vous l'ajout de ce genre ?")
        box.setInformativeText(f"Genre saisi : « {genre} »")
        btn_yes = box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_no = box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        box.setDefaultButton(btn_no)
        box.exec()

        if box.clickedButton() is not btn_yes:
            self._append_log(
                "<b style='color:#fb8c00'>Exécution annulée : "
                "genre non confirmé.</b>"
            )
            return None

        # Ajout à la liste (pour la session en cours) et sélection
        self.cmb_genre.addItem(genre)
        self.cmb_genre.setCurrentIndex(self.cmb_genre.count() - 1)
        return genre

    def _build_args(self) -> list[str] | None:
        barcode = self.inp_barcode.text().strip()
        if not barcode:
            self._append_log(
                "<b style='color:red'>Erreur : le code-barre est obligatoire.</b>"
            )
            return None

        # Genre : validé avant de construire la commande
        genre = self._resolve_genre()
        if genre is None:
            return None  # l'utilisateur a refusé le nouveau genre

        args = [
            barcode,
            "-f",
            self.inp_folder.text().strip(),
            "--loglevel",
            self.cmb_loglevel.currentText(),
        ]
        if self.chk_compositeur.isChecked():
            args.append("-c")
        if genre:
            args.extend(["-g", genre])
        if r := self.inp_release.text().strip():
            args.extend(["-r", r])
        if i := self.inp_interprete.text().strip():
            args.extend(["-i", i])
        # V2.5.6  Artiste de l'album
        if aa := self.inp_albumartist.text().strip():
            args.extend(["-A", aa])
        if a := self.inp_album.text().strip():
            args.extend(["-a", a])
        return args

    # ── Dossier de sauvegarde MP3_SAVE (V2.9.1) ───────────────────────
    def _mp3_save_path(self) -> str:
        """Chemin de MP3_SAVE : à côté du « Dossier audio » (même règle que tagger.py)."""
        folder = self.inp_folder.text().strip()
        if not folder:
            return ""
        return os.path.join(str(Path(folder).parent), "MP3_SAVE")

    def _confirm_remove_mp3_save(self) -> bool:
        """Si MP3_SAVE existe, demande s'il faut le supprimer avant le tagging.

        Retourne True si on peut continuer (pas de MP3_SAVE, ou supprimé après OUI),
        False si l'exécution doit s'arrêter (NON, ou suppression impossible).
        """
        save_path = self._mp3_save_path()
        if not save_path or not os.path.lexists(save_path):
            return True

        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Dossier MP3_SAVE détecté")
        box.setText("Dossier MP3_SAVE a été détecté")
        box.setInformativeText(
            "Voulez vous le supprimer avant la modification des tags MP3 ?\n\n"
            f"{save_path}"
        )
        btn_yes = box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_no = box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        box.setDefaultButton(btn_no)  # choix prudent par défaut
        box.setEscapeButton(btn_no)
        box.exec()

        if box.clickedButton() is not btn_yes:
            self._append_log(
                "<b style='color:#fb8c00'>Exécution annulée : le dossier MP3_SAVE "
                "est conservé. Faites vos modifications à la main puis relancez "
                "le tagging.</b>"
            )
            return False

        try:
            if os.path.isdir(save_path) and not os.path.islink(save_path):
                shutil.rmtree(save_path)
            else:
                os.remove(save_path)
        except OSError as exc:
            esc = str(exc).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            self._append_log(
                f"<b style='color:#e53935'>✗ Suppression de MP3_SAVE impossible : {esc}</b>"
            )
            QMessageBox.warning(
                self, "Suppression impossible", f"Impossible de supprimer :\n{save_path}\n\n{exc}"
            )
            return False

        self._append_log(
            f"<b style='color:#4CAF50'>✓ Dossier MP3_SAVE supprimé : {save_path}</b>"
        )
        return True

    # ── Exécution ─────────────────────────────────────────────────────
    def _run_tagger(self):
        args = self._build_args()
        if args is None:
            return

        # Token Discogs : 1) champ du formulaire (pré-rempli si l'environnement
        # contient DISCOGS_TOKEN / TOKEN_DISCOGS), 2) variable d'environnement
        # (au cas où elle aurait été définie après le lancement du GUI),
        # 3) boîte de dialogue de saisie
        token = self.inp_token.text().strip()
        if not token:
            token = _token_from_env()
            if token:
                self.inp_token.setText(token)
        if not token:
            token, ok = QInputDialog.getText(
                self,
                "Token Discogs",
                "Saisissez votre token Discogs :\n"
                "(https://www.discogs.com/settings/developers)",
                QLineEdit.EchoMode.Password,
            )
            token = token.strip()
            if not ok or not token:
                self._append_log(
                    "<b style='color:red'>Erreur : le token Discogs est obligatoire.</b>"
                )
                return
            # Mémorisé dans le champ pour les exécutions suivantes (session en cours)
            self.inp_token.setText(token)

        # V2.8.0  Le tagger réécrit / renomme les MP3 : la lecture est arrêtée et le
        #         fichier libéré (sous Windows, un fichier en lecture est verrouillé).
        #         Le lecteur reste affiché.
        self.player_bar.release()

        # V2.9.1  Dossier MP3_SAVE déjà présent : tagger.py s'arrêterait (sécurité).
        #         Le GUI propose de le supprimer ; NON = on s'arrête (modifs à la main).
        #         Le mode ligne de commande (tagger.py) n'est pas modifié.
        if not self._confirm_remove_mp3_save():
            return

        self.btn_run.setEnabled(False)
        self._tagger_album_type = None  # V2.6.0
        self._tagger_album_dominant = None  # V2.6.1
        self._final_folder = ""
        self._clear_log()
        self._append_log("<b style='color:#2196F3'>▶ Démarrage du tagger…</b>")

        # Environnement : on propage le token via une var env
        env = os.environ.copy()
        env["DISCOGS_TOKEN"] = token

        self._worker = _TaggerWorker(args, self._script_path, env=env)
        self._worker.log_line.connect(self._on_log_line)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_log_line(self, line: str):
        # V2.6.0  Memorise le type d'album detecte par tagger.py (derniere valeur emise)
        m = _ALBUM_TYPE_RE.search(line)
        if m:
            self._tagger_album_type = m.group(1)
            # la ligne de correction Discogs n'a pas de detail entre parentheses
            self._tagger_album_reason = m.group(2) or "Discogs indique Various"
        if mf := _FINAL_FOLDER_RE.search(line):
            self._final_folder = mf.group(1)
        # V2.6.1  Artiste dominant detecte par tagger.py (derniere valeur emise)
        md = _ALBUM_DOMINANT_RE.search(line)
        if md:
            self._tagger_album_dominant = md.group(1)
        esc = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        if "- ERROR -" in line:
            color = "#e53935"
        elif "- WARNING -" in line:
            color = "#fb8c00"
        elif "- DEBUG -" in line:
            color = "#757575"
        elif line.startswith("[CMD]"):
            color = "#2196F3"
        else:
            color = "#212121"

        self._append_log(f"<span style='color:{color}'>{esc}</span>")

    def _on_finished(self, rc: int):
        self.btn_run.setEnabled(True)
        if rc == 0:
            self._append_log("<b style='color:#4CAF50'>✓ Terminé avec succès.</b>")
        else:
            self._append_log(
                f"<b style='color:#e53935'>✗ Terminé avec erreur (code {rc}).</b>"
            )
        # Rafraîchir tableau et images automatiquement après exécution
        self._refresh_table()
        self._refresh_images()

    # ── Tableau ───────────────────────────────────────────────────────
    def _refresh_table(self):
        folder = self.inp_folder.text().strip()
        self._shown_folder = self._current_folder_key()
        self.table.setRowCount(0)
        if not folder or not os.path.isdir(folder):
            self._update_albumartist_check([])
            return

        tracks = _collect_tracks(folder)
        self.table.setRowCount(len(tracks))
        # V2.5.6  Contrôle de l'artiste de l'album (étiquette sous le tableau)
        inconsistent = self._update_albumartist_check(tracks)
        # V2.6.0  Type d'album (affiche dans le Log)
        self._update_album_type(tracks)

        for row, track in enumerate(tracks):
            # Colonnes 0-6 : fichier, N°, titre, artiste, artiste de l'album, album, genre
            for col, val in enumerate(
                [
                    track["filename"],
                    track["tracknumber"],
                    track["title"],
                    track["artist"],
                    track["albumartist"],
                    track["album"],
                    track["genre"],
                ]
            ):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if col == 0:
                    item.setToolTip(track["path"])  # chemin complet en tooltip
                    # V2.7.0  Chemin conservé pour le menu contextuel
                    item.setData(Qt.ItemDataRole.UserRole, track["path"])
                elif col == 4:
                    # V2.5.6  Artiste de l'album : rouge si vide, violet si différent
                    self._mark_albumartist_item(item, val, inconsistent)
                self.table.setItem(row, col, item)

            # Colonne 7 : qualité avec code couleur
            label, bg, fg = track["quality"]
            q_item = QTableWidgetItem(label)
            q_item.setFlags(q_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            q_item.setBackground(QColor(bg))
            q_item.setForeground(QColor(fg))
            self.table.setItem(row, 7, q_item)

        # V2.8.0  Le tableau vient d'être reconstruit : remettre le ▶ sur la piste jouée
        self._mark_playing_row(self.player_bar.current_path)
        # V2.8.2  Largeurs ajustées au contenu (modifiables ensuite par l'utilisateur)
        self._fit_table_columns()

    # V2.8.2  Largeur initiale des colonnes ────────────────────────────
    _COL_MAX_WIDTH = 450  # plafond de l'ajustement automatique (noms de fichier / titres longs)

    def _fit_table_columns(self):
        """Ajuste chaque colonne à son contenu, plafonnée à _COL_MAX_WIDTH.

        Appelée après chaque reconstruction du tableau ; l'utilisateur peut ensuite
        modifier les largeurs en tirant sur les séparateurs de l'en-tête.
        """
        self.table.resizeColumnsToContents()
        for col in range(self.table.columnCount() - 1):  # la dernière est étirée
            if self.table.columnWidth(col) > self._COL_MAX_WIDTH:
                self.table.setColumnWidth(col, self._COL_MAX_WIDTH)

    # V2.6.0  Type d'album ───────────────────────────────────────────
    def _reset_tagger_album_type(self, _text: str = ""):
        self._tagger_album_type = None

    def _current_folder_key(self) -> str:
        """Chemin du « Dossier audio » normalisé, pour comparer deux dossiers."""
        folder = self.inp_folder.text().strip()
        return os.path.normpath(folder) if folder else ""

    def _on_folder_changed(self):
        """Dossier validé (Entrée / perte de focus / bouton « … ») : rafraîchit les panneaux.

        Ne fait rien si le dossier n'a pas changé (editingFinished est aussi émis
        à chaque simple perte de focus).
        """
        if self._current_folder_key() == self._shown_folder:
            return

        self._final_folder = ""
        # Efface le type d'album du dossier précédent (recalculé par _refresh_table)
        self._set_album_type_display(None)
        # V2.8.0  La piste jouée appartient au dossier précédent : lecture arrêtée
        self.player_bar.release()

        busy = any(
            w is not None and w.isRunning() for w in (self._worker, self._quality_worker)
        )
        if busy:
            # Tagger ou analyse qualité en cours : rafraîchir sans effacer le Log
            self._refresh_table()
            self._refresh_images()
        else:
            self._on_refresh_clicked()

    def _update_album_type(self, tracks: list[dict]):
        """Appelee a chaque rafraichissement du tableau (voir _detect_album_type)."""
        if not tracks:
            return
        self._detect_album_type()

    def _detect_album_type(self):
        """Memorise ALBUM_TYPE (variable globale), l'affiche (Log + etiquette) et adapte les champs.

        Le type est toujours detecte par tagger.py :
          - apres une execution du tagger : valeur detectee sur les MP3 initiaux
            (lue dans son log ; les tags ayant ete reecrits depuis, un nouveau calcul
            donnerait NORMAL) ;
          - sinon : « tagger.py --detect-type » analyse les tags actuels du dossier.
        """
        global ALBUM_TYPE, ALBUM_TYPE_REASON, ALBUM_DOMINANT_ARTIST

        if self._tagger_album_type:
            ALBUM_TYPE = self._tagger_album_type
            ALBUM_TYPE_REASON = self._tagger_album_reason
            ALBUM_DOMINANT_ARTIST = self._tagger_album_dominant or ""
            source = "détecté par tagger.py avant tagging"
        else:
            # Dossier pas encore tagué par cette session : tagger.py --detect-type
            ALBUM_TYPE, ALBUM_TYPE_REASON, ALBUM_DOMINANT_ARTIST = self._run_detect_type()
            source = "détecté par tagger.py"
            if ALBUM_TYPE is None:
                self._set_album_type_display(None)
                return

        color = _ALBUM_TYPE_COLORS.get(ALBUM_TYPE, "#212121")
        reason = (
            ALBUM_TYPE_REASON.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        )
        self._append_log(
            f"<b style='color:{color}'>♫ Type d'album : {ALBUM_TYPE}</b> "
            f"({reason} – {source})"
        )
        self._set_album_type_display(ALBUM_TYPE, ALBUM_TYPE_REASON, ALBUM_DOMINANT_ARTIST)

    def _set_album_type_display(
        self, album_type: str | None, reason: str = "", dominant: str = ""
    ):
        """V2.6.1  Met a jour l'etiquette « Type d'album » et les placeholders des champs.

        - NORMAL      : placeholders habituels.
        - MULTI       : Interprete = « conserve par piste » ; Artiste de l'album = artiste Discogs
                        de la release (ou -A / -i), l'artiste dominant des fichiers est indique.
        - COMPILATION : Interprete = « conserve par piste » ; Artiste de l'album = « VA ».
        Seuls les placeholders (texte grise) changent : une valeur saisie n'est jamais modifiee.
        """
        if album_type is None:
            self.lbl_album_type.setText("(non détecté)")
            self.lbl_album_type.setStyleSheet("color:#999; font-style:italic;")
            self.lbl_album_type.setToolTip("")
            ph_interprete = _PH_INTERPRETE_DEFAULT
            ph_albumartist = _PH_ALBUMARTIST_DEFAULT
            tip_interprete = ""
        else:
            color = _ALBUM_TYPE_COLORS.get(album_type, "#212121")
            self.lbl_album_type.setText(album_type)
            self.lbl_album_type.setStyleSheet(f"color:{color}; font-weight:bold;")
            self.lbl_album_type.setToolTip(reason)
            if album_type == "MULTI":
                ph_interprete = _PH_INTERPRETE_PER_TRACK
                ph_albumartist = "(sinon artiste Discogs de la release" + (
                    f" – dominant dans les fichiers : {dominant})" if dominant else ")"
                )
                tip_interprete = (
                    "Album MULTI : l'artiste de chaque piste est conservé. "
                    "Si renseigné, l'interprète sert uniquement d'artiste de l'album."
                )
            elif album_type == "COMPILATION":
                ph_interprete = _PH_INTERPRETE_PER_TRACK
                ph_albumartist = "VA"
                tip_interprete = (
                    "Album COMPILATION : l'artiste de chaque piste est conservé "
                    "(l'interprète saisi serait ignoré)."
                )
            else:  # NORMAL
                ph_interprete = _PH_INTERPRETE_DEFAULT
                ph_albumartist = _PH_ALBUMARTIST_DEFAULT
                tip_interprete = ""
        self.inp_interprete.setPlaceholderText(ph_interprete)
        self.inp_interprete.setToolTip(tip_interprete)
        self.inp_albumartist.setPlaceholderText(ph_albumartist)

    def _run_detect_type(self) -> tuple[str | None, str, str]:
        """Lance « tagger.py --detect-type -f <dossier> » et lit les lignes ALBUM_TYPE = ... /
        ALBUM_DOMINANT_ARTIST = ...

        Retourne (type, raison, artiste dominant) ou (None, "", "") en cas d'erreur
        (signalée dans le Log).
        """
        folder = self.inp_folder.text().strip()
        try:
            res = subprocess.run(
                [sys.executable, self._script_path, "--detect-type", "-f", folder],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except Exception as exc:
            self._append_log(
                f"<b style='color:#e53935'>✗ Type d'album : lancement de tagger.py impossible ({exc})</b>"
            )
            return None, "", ""

        m = _ALBUM_TYPE_RE.search(res.stdout or "")
        if res.returncode != 0 or not m:
            err = (res.stderr or res.stdout or "").strip().splitlines()
            detail = err[-1] if err else f"code {res.returncode}"
            detail = detail.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            self._append_log(
                f"<b style='color:#e53935'>✗ Type d'album : détection impossible ({detail})</b>"
            )
            return None, "", ""
        dominant = ""
        for line in (res.stdout or "").splitlines():
            md = _ALBUM_DOMINANT_RE.search(line)
            if md:
                dominant = md.group(1)
        return m.group(1), (m.group(2) or ""), dominant

    # V2.5.6  Contrôle de l'artiste de l'album ───────────────────────
    @staticmethod
    def _mark_albumartist_item(item: QTableWidgetItem, value: str, inconsistent: bool):
        """Colore la cellule « Artiste album » : rouge si vide, violet si différent selon les pistes."""
        if not value.strip():
            item.setText("(vide)")
            item.setBackground(QColor("#D32F2F"))
            item.setForeground(QColor("#ffffff"))
            item.setToolTip("Artiste de l'album vide ou absent")
        elif inconsistent:
            item.setBackground(QColor("#7B1FA2"))
            item.setForeground(QColor("#ffffff"))
            item.setToolTip("Artiste de l'album différent selon les pistes")

    def _update_albumartist_check(self, tracks: list[dict]) -> bool:
        """Met à jour l'étiquette de contrôle sous le tableau.

        Alerte si l'artiste de l'album est vide/absent sur au moins une piste,
        ou s'il est différent selon les pistes.

        Retourne True si l'artiste de l'album diffère selon les pistes.
        """
        if not tracks:
            self.lbl_albumartist_check.setText("")
            self.lbl_albumartist_check.setStyleSheet("")
            return False

        values = [t.get("albumartist", "").strip() for t in tracks]
        distinct = sorted({v for v in values if v})
        nb_empty = sum(1 for v in values if not v)
        inconsistent = len(distinct) > 1

        messages = []
        if nb_empty:
            messages.append(
                f"⚠ Artiste de l'album vide ou absent pour {nb_empty} piste(s) "
                f"sur {len(tracks)}."
            )
        if inconsistent:
            messages.append(
                "⚠ Artiste de l'album différent selon les pistes : "
                + " | ".join(distinct)
            )

        if messages:
            self.lbl_albumartist_check.setText("\n".join(messages))
            self.lbl_albumartist_check.setStyleSheet(
                "color:#E65100; font-weight:bold;"
            )
        else:
            self.lbl_albumartist_check.setText(
                f"✓ Artiste de l'album cohérent : {distinct[0]}"
            )
            self.lbl_albumartist_check.setStyleSheet(
                "color:#2E7D32; font-weight:bold;"
            )
        return inconsistent

    # ── Images ────────────────────────────────────────────────────────
    def _refresh_images(self):
        # V2.6.6  Les fichiers ont pu changer : fermer les visionneuses ouvertes
        for viewer in list(self._image_viewers):
            viewer.close()

        # Vider les images précédentes
        self._thumbnails.clear()
        self._image_paths = []

        folder = self.inp_folder.text().strip()
        if not folder or not os.path.isdir(folder):
            return

        img_exts = (".jpg", ".jpeg", ".png", ".bmp", ".gif")
        # V2.6.6  Tri naturel : album_image_2 avant album_image_10
        img_files = sorted(
            (f for f in os.listdir(folder) if f.lower().endswith(img_exts)),
            key=_natural_key,
        )

        for name in img_files:
            full_path = os.path.join(folder, name)
            pix = QPixmap(full_path)
            if pix.isNull():
                continue
            self._image_paths.append(full_path)
            thumb = _Thumbnail(full_path, pix)
            thumb.setToolTip(f"{name}\n(clic : ouvrir – clic droit : choisir comme pochette)")
            thumb.cover_requested.connect(self._apply_cover)
            thumb.clicked.connect(self._open_image_viewer)
            self._thumbnails.add(thumb)
        self._thumbnails.refresh()

    # ── Pochette des MP3 ──────────────────────────────────────────────
    def _find_final_folder(self, folder: str, files: list[str]) -> str:
        """Copie « Artiste -- Album » créée par tagger.py à côté du dossier audio ("" sinon).

        Lue dans le log de la dernière exécution, sinon déduite des tags.
        """
        candidate = self._final_folder
        if not candidate and files:
            try:
                tags = EasyID3(files[0])
                name = " -- ".join(
                    tags[key][0].replace("/", "-") for key in ("albumartist", "album")
                )
                candidate = os.path.join(str(Path(folder).parent), name)
            except Exception:
                return ""
        if (
            candidate
            and os.path.isdir(candidate)
            and not os.path.samefile(candidate, folder)
        ):
            return candidate
        return ""

    def _apply_cover(self, image_path: str):
        """Remplace la pochette intégrée de tous les MP3 par l'image choisie."""
        def esc(value) -> str:
            return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

        def fail(message: str):
            self._append_log(f"<b style='color:#e53935'>✗ Pochette : {esc(message)}</b>")

        if any(w is not None and w.isRunning() for w in (self._worker, self._quality_worker)):
            fail("attendez la fin du traitement en cours.")
            return
        folder = self.inp_folder.text().strip()
        files = _list_mp3(folder) if os.path.isdir(folder) else []
        if not files:
            fail("aucun fichier MP3 dans le dossier audio.")
            return
        try:
            data, mime, original, size = _prepare_cover(image_path)
        except (OSError, ValueError) as exc:
            fail(f"{os.path.basename(image_path)} : {exc}")
            return

        # Confirmation : les pochettes actuelles sont définitivement remplacées
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle("Remplacer la pochette")
        box.setText(
            f"Remplacer la pochette des {len(files)} morceaux par "
            f"« {os.path.basename(image_path)} » ?"
        )
        box.setInformativeText(folder)
        final = self._find_final_folder(folder, files)
        chk = None
        if final:
            chk = QCheckBox(f"Appliquer aussi au dossier « {os.path.basename(final)} »")
            chk.setChecked(True)
            box.setCheckBox(chk)
        btn_yes = box.addButton("Oui", QMessageBox.ButtonRole.YesRole)
        btn_no = box.addButton("Non", QMessageBox.ButtonRole.NoRole)
        box.setDefaultButton(btn_yes)
        box.setEscapeButton(btn_no)
        box.exec()
        if box.clickedButton() is not btn_yes:
            return

        if size != original:
            self._append_log(
                f"<b style='color:#fb8c00'>⚠ Image réduite de "
                f"{original.width()}×{original.height()} à {size.width()}×{size.height()} px "
                f"avant intégration.</b>"
            )
        targets = [folder] + ([final] if chk is not None and chk.isChecked() else [])
        self.player_bar.release()  # sous Windows, un fichier en lecture est verrouillé
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            for target in targets:
                mp3s = _list_mp3(target)
                done = 0
                for mp3 in mp3s:
                    try:
                        _embed_cover(mp3, data, mime)
                        done += 1
                    except Exception as exc:
                        fail(f"{os.path.basename(mp3)} : {exc}")
                color = "#4CAF50" if done == len(mp3s) else "#e53935"
                self._append_log(
                    f"<b style='color:{color}'>♫ Pochette « {esc(os.path.basename(image_path))} » "
                    f"appliquée à {done}/{len(mp3s)} morceau(x) : {esc(target)}</b>"
                )
        finally:
            QApplication.restoreOverrideCursor()

    # ── Visionneuse image ─────────────────────────────────────────────
    def _open_image_viewer(self, image_path: str):
        """Ouvre l'image dans une fenêtre séparée (80 % de la hauteur de l'écran).

        V2.6.6  Fenêtre non modale : plusieurs images peuvent être ouvertes à la
        fois. Si une fenêtre affiche déjà cette image, elle revient au premier plan.
        """
        viewer = next(
            (v for v in self._image_viewers if v.image_path == image_path), None
        )
        if viewer is None:
            pix = QPixmap(image_path)
            if pix.isNull() or image_path not in self._image_paths:
                return

            viewer = _ImageViewer(
                self._image_paths, self._image_paths.index(image_path), pix, self
            )
            # Écran sur lequel se trouve la fenêtre principale
            viewer.resize_for_screen(pix, self.screen().availableGeometry())
            viewer.finished.connect(
                lambda _result, v=viewer: self._on_image_viewer_closed(v)
            )
            self._image_viewers.append(viewer)
            viewer.show()
        else:
            viewer.showNormal()
        viewer.raise_()
        viewer.activateWindow()

    def _on_image_viewer_closed(self, viewer: _ImageViewer):
        """Croix de la fenêtre ou touche Échap : l'image pourra être rouverte."""
        if viewer in self._image_viewers:
            self._image_viewers.remove(viewer)
            viewer.deleteLater()

    # ── Menu contextuel du tableau des pistes (V2.7.0) ────────────────
    def _show_track_context_menu(self, pos: QPoint):
        """Clic droit sur une piste : « Affiche détails » et « Jouer »."""
        item = self.table.itemAt(pos)
        if item is None:
            return  # clic dans une zone vide du tableau
        row = item.row()
        if row not in {i.row() for i in self.table.selectedItems()}:
            self.table.selectRow(row)  # la ligne cliquée devient la piste sélectionnée

        path = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self.table)
        act_details = menu.addAction("Affiche détails")
        act_details.triggered.connect(lambda: self._show_track_details(path))

        # V2.8.0  Issue #21 : lecture dans le lecteur en bas de la fenêtre
        act_play = menu.addAction("▶ Jouer")
        act_play.triggered.connect(lambda: self._play_track(path))

        menu.exec(self.table.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def _on_track_double_clicked(self, row: int, _column: int):
        """Double clic sur une cellule : ouvre les détails de la piste de la ligne."""
        path = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
        self._show_track_details(path)

    def _show_track_details(self, path: str):
        """Ouvre (non modale) la fenêtre de détails de la piste."""
        if not path or not os.path.isfile(path):
            QMessageBox.warning(self, "Piste introuvable", f"Fichier introuvable :\n{path}")
            return
        dlg = _TrackDetailsDialog(path, self)
        dlg.show()

    # ── Lecteur de pistes (V2.8.0) ────────────────────────────────────
    def _play_track(self, path: str):
        """« Jouer » : charge la piste dans le lecteur (qui apparaît s'il était masqué)."""
        if not path or not os.path.isfile(path):
            QMessageBox.warning(self, "Piste introuvable", f"Fichier introuvable :\n{path}")
            return
        self.player_bar.play_file(path)

    def _row_of_path(self, path: str) -> int:
        """Ligne du tableau correspondant au fichier (-1 si absent)."""
        if path:
            for row in range(self.table.rowCount()):
                item = self.table.item(row, 0)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == path:
                    return row
        return -1

    def _mark_playing_row(self, path: str):
        """▶ et gras devant le nom de la piste en cours ; rien si path est vide."""
        play_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_MediaPlay)
        playing_row = self._row_of_path(path)
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item is None:
                continue
            is_playing = row == playing_row
            item.setIcon(play_icon if is_playing else QIcon())
            font = item.font()
            font.setBold(is_playing)
            item.setFont(font)

    def _on_player_track_changed(self, path: str):
        """Piste chargée ou libérée : marque la ligne et règle « précédent / suivant »."""
        self._mark_playing_row(path)
        row = self._row_of_path(path)
        self.player_bar.set_nav_enabled(row > 0, 0 <= row < self.table.rowCount() - 1)

    def _play_adjacent(self, delta: int):
        """Boutons « précédent / suivant » : piste voisine dans l'ordre du tableau."""
        current = self._row_of_path(self.player_bar.current_path)
        if current < 0:
            return
        row = current + delta
        if not 0 <= row < self.table.rowCount():
            return
        self.table.selectRow(row)
        self._play_track(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole))

    def _on_space_pressed(self):
        if self.player_bar.isVisible():
            self.player_bar.toggle_play()

    def _on_player_error(self, message: str):
        esc = message.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self._append_log(f"<b style='color:#e53935'>✗ Lecture : {esc}</b>")

    # ── Menu contextuel du Log (V2.6.2) ───────────────────────────────
    def _build_log_menu(self, view: QTextEdit | None = None) -> QMenu:
        """Menu : Copier, Exporter, Nettoyer, Agrandir, Sélectionner tout.

        V2.6.4  « view » est la vue sur laquelle porte le menu : panneau « Log »
        (par défaut) ou fenêtre détachée.

        « Copier » et « Exporter » portent sur le texte en surbrillance :
        ils sont grisés tant que rien n'est sélectionné.
        """
        view = view or self.log_edit
        menu = QMenu(view)
        has_selection = view.textCursor().hasSelection()
        has_text = not view.document().isEmpty()

        act_copy = menu.addAction("Copier")
        act_copy.setShortcut(QKeySequence.StandardKey.Copy)
        act_copy.setEnabled(has_selection)
        act_copy.triggered.connect(lambda: self._copy_log_selection(view))

        act_export = menu.addAction("Exporter…")
        act_export.setEnabled(has_selection)
        act_export.triggered.connect(lambda: self._export_log_selection(view))

        act_clear = menu.addAction("Nettoyer")
        act_clear.setEnabled(has_text)
        act_clear.triggered.connect(self._clear_log)

        # V2.6.4  Grisé dans la fenêtre détachée : elle est déjà ouverte
        act_enlarge = menu.addAction("Agrandir")
        act_enlarge.setEnabled(view is self.log_edit)
        act_enlarge.triggered.connect(self._open_log_window)

        menu.addSeparator()

        act_select_all = menu.addAction("Sélectionner tout")
        act_select_all.setShortcut(QKeySequence.StandardKey.SelectAll)
        act_select_all.setEnabled(has_text)
        act_select_all.triggered.connect(view.selectAll)

        return menu

    def _show_log_context_menu(self, pos, view: QTextEdit | None = None):
        view = view or self.log_edit
        menu = self._build_log_menu(view)
        menu.exec(view.viewport().mapToGlobal(pos))
        menu.deleteLater()

    def _selected_log_text(self, view: QTextEdit | None = None) -> str:
        """Texte brut (sans couleurs ni HTML) de la sélection du Log."""
        view = view or self.log_edit
        return view.textCursor().selection().toPlainText()

    def _copy_log_selection(self, view: QTextEdit | None = None):
        text = self._selected_log_text(view)
        if text:
            QApplication.clipboard().setText(text)

    def _export_log_selection(self, view: QTextEdit | None = None):
        """Enregistre la sélection du Log dans un fichier texte (UTF-8)."""
        # Lu avant l'ouverture du sélecteur : le Log peut évoluer entre-temps
        text = self._selected_log_text(view)
        if not text:
            return

        path = self._ask_export_path()
        if not path:
            return  # annulé par l'utilisateur

        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.rstrip("\n") + "\n")
        except OSError as exc:
            QMessageBox.warning(
                view.window() if view else self, "Exporter le Log", f"Impossible d'écrire le fichier :\n{exc}"
            )
            return

        self.statusBar().showMessage(f"Log exporté : {path}", 5000)

    def _ask_export_path(self) -> str:
        """Sélecteur de fichier ouvert sur le « Dossier audio » ("" si annulé).

        Si ce dossier n'existe plus (renommé par le tagger, par exemple),
        le sélecteur s'ouvre sur le premier dossier parent existant.
        """
        folder = self.inp_folder.text().strip()
        folder = os.path.abspath(folder) if folder else os.path.expanduser("~")
        while not os.path.isdir(folder) and os.path.dirname(folder) != folder:
            folder = os.path.dirname(folder)

        dialog = QFileDialog(self, "Exporter le Log", folder)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilters(["Fichiers texte (*.txt)", "Tous les fichiers (*)"])
        dialog.setDefaultSuffix("txt")  # extension ajoutée si non saisie
        dialog.selectFile("tagger_log.txt")
        if not dialog.exec():
            return ""
        return dialog.selectedFiles()[0]

    # ── Fenêtre Log détachée (V2.6.4) ─────────────────────────────────
    def _open_log_window(self):
        """Ouvre la fenêtre détachée, ou la ramène au premier plan si déjà ouverte."""
        if self._log_window is None:
            window = _LogWindow(self.log_edit, self)
            window.view.customContextMenuRequested.connect(
                lambda pos: self._show_log_context_menu(pos, window.view)
            )
            window.finished.connect(self._on_log_window_closed)
            self._log_window = window
            window.show()
            # Différé : la mise en page n'est faite qu'après l'affichage
            QTimer.singleShot(0, window.scroll_to_end)
        else:
            self._log_window.showNormal()
        self._log_window.raise_()
        self._log_window.activateWindow()

    def _on_log_window_closed(self, _result: int = 0):
        """Bouton « Fermer », touche Échap ou croix de la fenêtre."""
        if self._log_window is not None:
            self._log_window.deleteLater()
            self._log_window = None

    def _log_views(self) -> list[QTextEdit]:
        """Vues du Log à tenir synchronisées."""
        views = [self.log_edit]
        if self._log_window is not None:
            views.append(self._log_window.view)
        return views

    # ── Helper ────────────────────────────────────────────────────────
    # V2.6.4  Toute écriture dans le Log doit passer par ces trois méthodes
    def _append_log(self, html: str):
        for view in self._log_views():
            view.append(html)

    def _clear_log(self):
        for view in self._log_views():
            view.clear()

    def _set_log_wrap_mode(self, mode: QTextEdit.LineWrapMode):
        for view in self._log_views():
            view.setLineWrapMode(mode)


# ---------------------------------------------------------------------------
# Fonctions utilitaires (hors classe)
# ---------------------------------------------------------------------------
def _collect_tracks(folder: str) -> list[dict]:
    """Lit tous les fichiers MP3 du dossier et retourne la liste triée par piste."""
    tracks: list[dict] = []

    for root, _, files in os.walk(folder):
        for fname in files:
            if not fname.lower().endswith(".mp3"):
                continue

            fp = os.path.join(root, fname)
            info: dict = {"path": fp, "filename": fname}

            # Tags via EasyID3
            try:
                tags = EasyID3(fp)
                for key in ("tracknumber", "title", "artist", "albumartist", "album", "genre"):
                    vals = tags.get(key)
                    info[key] = vals[0] if vals else ""
            except Exception:
                for key in ("tracknumber", "title", "artist", "albumartist", "album", "genre"):
                    info.setdefault(key, "")

            # Clé de tri numérique (gère le format "3/12")
            try:
                info["_sort"] = int(info["tracknumber"].split("/")[0])
            except (ValueError, AttributeError):
                info["_sort"] = 0

            # Analyse qualité audio
            info["quality"] = _analyze_quality(fp)

            tracks.append(info)

    tracks.sort(key=lambda t: t["_sort"])
    return tracks


def _natural_key(name: str) -> list:
    """V2.6.6  Clé de tri : les nombres sont comparés comme des nombres."""
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", name)]


def _read_tagger_version(script_path: str) -> str:
    """Lit la variable VERSION de tagger.py sans l'importer (retourne "" si introuvable)."""
    try:
        with open(script_path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                m = re.match(r"""\s*VERSION\s*=\s*['"]([^'"]+)['"]""", line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return ""


def _analyze_quality(filepath: str) -> tuple[str, str, str]:
    """Retourne (label, bg_hex, fg_hex) pour un fichier MP3."""
    try:
        audio = MP3(filepath)
        if hasattr(audio, "info") and hasattr(audio.info, "bitrate"):
            return _evaluate_quality(audio.info.bitrate / 1000)
    except Exception:
        pass
    return "N/A", "#cccccc", "#333333"


def _make_label(text: str, size: int = 10, bold: bool = False) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(QFont("Sans", size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
    return lbl


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    app = QApplication(sys.argv)
    # Style Fusion + affichage de '*' (au lieu de '●') dans les champs mot de passe
    app.setStyle(_AsteriskStyle("Fusion"))

    # Icône de l'application (img/ à la racine du projet)
    icon_path = os.path.normpath(
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "..",
            "..",
            "img",
            "icone2.png",
        )
    )
    app.setWindowIcon(QIcon(icon_path))
    app.setStyleSheet(
        """
        QGroupBox {
            font-weight: bold;
            border: 1px solid #bbb;
            border-radius: 6px;
            margin-top: 12px;
            padding-top: 4px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 10px;
            padding: 0 6px;
            color: #333;
        }
        QLineEdit, QComboBox {
            padding: 3px 6px;
            border: 1px solid #ccc;
            border-radius: 4px;
        }
        QLineEdit:focus, QComboBox:focus {
            border-color: #2196F3;
        }
        QTableWidget {
            border: 1px solid #ccc;
        }
        QTableWidget::item {
            padding: 3px 6px;
        }
        /* Poignée du splitter (8 px) : seul le trait central est dessiné,
           les marges gardent la zone de saisie large. */
        QSplitter::handle:horizontal {
            width: 8px;
            background: #c8c8c8;          /* repos : trait gris discret (1 px) */
            margin: 0 4px 0 3px;
        }
        QSplitter::handle:horizontal:hover {
            background: #2196F3;          /* survol : ligne bleue (3 px) */
            margin: 0 2px 0 3px;
        }
        QSplitter::handle:horizontal:pressed {
            background: #1565C0;          /* glissement : bleu plus foncé */
            margin: 0 2px 0 3px;
        }
    """
    )

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
