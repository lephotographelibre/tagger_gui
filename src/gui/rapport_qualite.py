#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rapport_qualite – Fenêtre « Analyse Qualité » et export PDF du rapport.

Le même document (QTextDocument) sert à l'affichage et au PDF : les deux sont
donc toujours identiques, sans bibliothèque supplémentaire (PyQt6 suffit).

Les données viennent de analyse_qualite.analyser_dossier(..., on_report=...).
"""

import html
import os
from pathlib import Path

from PyQt6.QtCore import QBuffer, QByteArray, QIODevice, QMarginsF, QSizeF, Qt, QUrl
from PyQt6.QtGui import (
    QImage,
    QPageLayout,
    QPageSize,
    QPdfWriter,
    QTextCursor,
    QTextDocument,
)
from PyQt6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

_PDF_DPI = 96
_PDF_MARGIN_MM = 12
_IMAGE_WIDTH = 940  # largeur d'un spectrogramme (tient sur une page A4 paysage)
_COVER_SIZE = 130

_HEADER_BG = "#263238"
_ROW_ALT_BG = "#f5f7f8"
_SUSPECT_BG = "#fff3e0"
_ERROR_BG = "#ffebee"

# Libellé du score -> (fond, texte), mêmes couleurs que la légende du GUI
_SCORE_COLORS = {
    "Excellent": ("#2E7D32", "#ffffff"),
    "Très bon": ("#66BB6A", "#000000"),
    "Bon": ("#FDD835", "#000000"),
    "Moyen": ("#FF9800", "#000000"),
    "Faible": ("#D32F2F", "#ffffff"),
    "Très faible": ("#8E0000", "#ffffff"),
}

_COLUMNS_HELP = [
    ("Fichier", "Nom du fichier MP3 analysé."),
    ("Débit", "Débit (bitrate) annoncé par le fichier, en kbps. Il ne garantit pas la "
     "qualité : un MP3 128 kbps réencodé en 320 kbps affiche 320."),
    ("Mode", "CBR = débit constant, VBR = débit variable, ABR = débit moyen visé, "
     "UNKNOWN = non précisé dans le fichier."),
    ("Coupure", "Fréquence au-dessus de laquelle le son chute brutalement. Plus elle est "
     "haute, mieux c'est. « aucune » = pas de chute franche détectée."),
    ("Ratio HF", "Niveau moyen entre 16 et 20 kHz rapporté au niveau moyen entre 2 et "
     "8 kHz. Une valeur très faible indique peu d'aigus."),
    ("Score", "Note sur 100 combinant la coupure, sa cohérence avec le débit annoncé et "
     "le ratio HF, avec une pénalité de 20 points si la piste est suspecte."),
    ("Appréciation", "Traduction du score : Excellent (85 et +), Très bon (70), Bon (55), "
     "Moyen (40), Faible (25), Très faible (moins de 25)."),
    ("Estimation", "Débit « réel » probable, déduit de la seule fréquence de coupure."),
    ("Alerte", "Incohérence ou point d'attention détecté sur la piste."),
]


def _e(value) -> str:
    return html.escape(str(value))


def _is_analysed(row: dict) -> bool:
    """False si le fichier est illisible ou si l'analyse spectrale a échoué."""
    return not row.get("error") and not row.get("spectrum_error")


def _cell(text: str, align: str = "left", bg: str = "", fg: str = "", bold: bool = False) -> str:
    attrs = f" align='{align}'"
    if bg:
        attrs += f" bgcolor='{bg}'"
    style = f"color:{fg};" if fg else ""
    if bold:
        style += "font-weight:bold;"
    return f"<td{attrs}><span style='{style}'>{text}</span></td>"


def _table(headers: list[str], body: str, width: str = "100%") -> str:
    head = "".join(
        f"<th align='left' bgcolor='{_HEADER_BG}'><span style='color:#ffffff'>{h}</span></th>"
        for h in headers
    )
    return (
        f"<table width='{width}' cellspacing='0' cellpadding='5' border='1' "
        "style='border-collapse:collapse; border-color:#cfd8dc; border-style:solid;'>"
        f"<thead><tr>{head}</tr></thead>{body}</table>"
    )


def _results_table(rows: list[dict]) -> str:
    body = ""
    for n, row in enumerate(rows):
        analysed = _is_analysed(row)
        bg = _ERROR_BG if not analysed else _SUSPECT_BG if row.get("douteux") else (
            _ROW_ALT_BG if n % 2 else "#ffffff"
        )
        bitrate = row.get("bitrate_kbps")
        cutoff = row.get("cutoff_hz")
        hf = row.get("hf_ratio")
        if analysed:
            cut_txt = f"{cutoff:,}&nbsp;Hz".replace(",", "&nbsp;") if cutoff else "aucune"
            hf_txt = f"{hf:.4f}" if hf is not None else "–"
            label = row.get("quality_label") or "–"
            s_bg, s_fg = _SCORE_COLORS.get(label, (bg, ""))
            score = _cell(_e(row.get("quality_score")), "center", s_bg, s_fg, True)
            estimation = row.get("estimated_quality") or "–"
            alert = row.get("alerte") or ""
        else:
            cut_txt = hf_txt = estimation = "–"
            label = "Non analysé"
            score = _cell("–", "center", bg)
            alert = "❌ " + str(row.get("error") or row.get("spectrum_error"))
        body += (
            "<tr>"
            + _cell(_e(row.get("fichier", "")), bg=bg)
            + _cell(f"{bitrate}" if bitrate else "–", "right", bg)
            + _cell(_e(str(row.get("bitrate_mode") or "–").replace("BitrateMode.", "")), "center", bg)
            + _cell(cut_txt, "right", bg)
            + _cell(hf_txt, "right", bg)
            + score
            + _cell(_e(label), bg=bg)
            + _cell(_e(estimation), bg=bg)
            + _cell(_e(alert), bg=bg)
            + "</tr>"
        )
    return _table([name for name, _ in _COLUMNS_HELP], body)


def _columns_help() -> str:
    body = "".join(
        f"<tr>{_cell(f'<b>{name}</b>', bg=_ROW_ALT_BG)}{_cell(text)}</tr>"
        for name, text in _COLUMNS_HELP
    )
    return _table(["Colonne", "Signification"], body)


def _spectrograms(spectros: list[dict]) -> str:
    if not spectros:
        return (
            "<h2>Spectrogrammes</h2><p>Aucune piste douteuse : aucun spectrogramme "
            "n'a été généré.</p>"
        )
    out = ""
    for n, spec in enumerate(spectros):
        # Une page par spectrogramme : l'explication reste avec son image
        out += "<div style='page-break-before:always'>"
        out += "<h2>Spectrogrammes</h2>" if not n else ""
        out += f"<h3>{_e(spec['fichier'])}</h3></div>"
        out += f"<p><b>Pourquoi ce spectrogramme ?</b> {_e(spec['raison'])}</p>"
        if spec.get("image"):
            out += f"<p><img src='spectro{n}' width='{_IMAGE_WIDTH}'></p>"
            out += (
                "<p style='color:#607d8b'>Lecture : le temps est horizontal, la fréquence "
                "verticale ; plus la couleur est claire, plus le son est fort. Une zone noire "
                "à bord net en haut de l'image signale une coupure (ligne pointillée cyan). "
                "L'image couvre les 45 premières secondes de la piste.</p>"
            )
        else:
            out += f"<p style='color:#c62828'>Image indisponible : {_e(spec.get('erreur', ''))}</p>"
    return out


def _synthesis(rows: list[dict]) -> str:
    analysed = [r for r in rows if _is_analysed(r)]
    suspects = [r for r in analysed if r.get("douteux")]
    failed = len(rows) - len(analysed)

    if suspects:
        color, verdict = "#e65100", (
            f"⚠ {len(suspects)} piste(s) sur {len(analysed)} à vérifier."
        )
    elif not analysed:
        color, verdict = "#c62828", "❌ Aucune piste n'a pu être analysée."
    else:
        color, verdict = "#2e7d32", "✔ Aucune piste douteuse détectée."
    if failed and analysed:
        verdict += f" {failed} fichier(s) non analysé(s)."

    def mean(key: str):
        values = [r[key] for r in analysed if r.get(key) is not None]
        return sum(values) / len(values) if values else None

    stats = [("Fichiers trouvés", str(len(rows))), ("Fichiers analysés", str(len(analysed)))]
    for label, key, fmt in (
        ("Score qualité moyen", "quality_score", "{:.0f} / 100"),
        ("Débit moyen annoncé", "bitrate_kbps", "{:.0f} kbps"),
        ("Coupure moyenne (si détectée)", "cutoff_hz", "{:.0f} Hz"),
        ("Ratio HF moyen", "hf_ratio", "{:.4f}"),
    ):
        value = mean(key)
        stats.append((label, fmt.format(value) if value is not None else "–"))
    stats.append(("Sans coupure franche", str(sum(1 for r in analysed if not r.get("cutoff_hz")))))
    stats.append(("Pistes douteuses", str(len(suspects))))
    for label in _SCORE_COLORS:
        count = sum(1 for r in analysed if r.get("quality_label") == label)
        if count:
            stats.append((f"Pistes « {label} »", str(count)))

    body = "".join(
        f"<tr>{_cell(_e(k), bg=_ROW_ALT_BG)}{_cell(_e(v), 'right')}</tr>" for k, v in stats
    )
    out = "<div style='page-break-before:always'><h2>Synthèse</h2></div>"
    out += f"<p style='font-size:14pt; color:{color}'><b>{verdict}</b></p>"
    out += _table(["Indicateur", "Valeur"], body, width="50%")
    if suspects:
        out += "<p><b>Pistes à vérifier :</b></p><ul>"
        out += "".join(f"<li>{_e(r['fichier'])} : {_e(r.get('alerte', ''))}</li>" for r in suspects)
        out += "</ul>"
    out += (
        "<p style='color:#607d8b'>Ces résultats sont indicatifs : un enregistrement ancien "
        "ou une musique douce peut contenir peu d'aigus sans que l'encodage soit en cause.</p>"
    )
    return out


def _album_header(album: dict) -> str:
    """Pochette (si disponible) à gauche, titre, artiste et année à droite."""
    lines = "".join(
        f"<p style='font-size:13pt'><b>{label} :</b> {_e(album.get(key) or 'Non renseigné')}</p>"
        for label, key in (
            ("Titre", "titre"),
            ("Artiste de l'album", "artiste"),
            ("Année", "annee"),
        )
    )
    cover = QImage.fromData(album.get("pochette") or b"")
    if cover.isNull():
        return lines
    size = cover.size().scaled(_COVER_SIZE, _COVER_SIZE, Qt.AspectRatioMode.KeepAspectRatio)
    return (
        "<table cellspacing='0' cellpadding='6' border='0'><tr>"
        f"<td><img src='pochette' width='{size.width()}' height='{size.height()}'></td>"
        f"<td valign='middle'>{lines}</td></tr></table>"
    )


def build_html(report: dict) -> str:
    rows = report["resultats"]
    return (
        "<html><body>"
        "<h1>Analyse Qualité</h1>"
        + _album_header(report.get("album", {}))
        +
        f"<p><b>Dossier :</b> {_e(report['dossier'])}<br>"
        f"<b>Date :</b> {_e(report['date'])}<br>"
        f"<b>Fichiers :</b> {len(rows)} – <b>Seuil de chute :</b> {_e(report['seuil'])} dB</p>"
        "<h2>Résultats</h2>"
        + _results_table(rows)
        + "<div style='page-break-before:always'><h2>Signification des colonnes</h2></div>"
        + _columns_help()
        + _spectrograms(report["spectrogrammes"])
        + _synthesis(rows)
        + "</body></html>"
    )


def load_images(report: dict) -> dict[str, QImage]:
    """Charge une seule fois les images du document : {nom dans le HTML: image}."""
    images = {
        f"spectro{n}": QImage(s["image"])
        for n, s in enumerate(report["spectrogrammes"])
        if s.get("image")
    }
    images["pochette"] = QImage.fromData(report.get("album", {}).get("pochette") or b"")
    return images


def fill_document(doc: QTextDocument, content: str, images: dict[str, QImage]):
    doc.setDefaultStyleSheet(
        "body { font-size:10pt; color:#212121; } h1 { color:#263238; } "
        "h2 { color:#1565C0; } h3 { color:#263238; }"
    )
    for name, image in images.items():
        if not image.isNull():
            doc.addResource(
                QTextDocument.ResourceType.ImageResource.value, QUrl(name), image
            )
    doc.setHtml(content)


def export_pdf(path: str, content: str, images: dict[str, QImage], title: str):
    """Écrit le rapport en PDF (A4 paysage). Lève OSError si l'écriture échoue."""
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)

    writer = QPdfWriter(buffer)
    writer.setResolution(_PDF_DPI)
    writer.setTitle(title)
    writer.setPageLayout(
        QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4),
            QPageLayout.Orientation.Landscape,
            QMarginsF(*[_PDF_MARGIN_MM] * 4),
            QPageLayout.Unit.Millimeter,
        )
    )

    doc = QTextDocument()
    # Mise en page calculée pour le PDF, et non pour l'écran
    doc.documentLayout().setPaintDevice(writer)
    fill_document(doc, content, images)
    doc.setPageSize(QSizeF(writer.width(), writer.height()))
    doc.print(writer)
    buffer.close()

    with open(path, "wb") as fh:
        fh.write(bytes(data))


class QualityReportDialog(QDialog):
    """Fenêtre non modale « Analyse Qualité »."""

    def __init__(self, report: dict, parent: QWidget | None = None):
        super().__init__(parent)
        self._report = report
        self._html = build_html(report)
        self._images = load_images(report)

        self.setWindowTitle("Analyse Qualité")
        self.setWindowFlag(Qt.WindowType.WindowMinMaxButtonsHint, True)
        self.resize(1200, 800)

        layout = QVBoxLayout(self)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        fill_document(self.view.document(), self._html, self._images)
        layout.addWidget(self.view)
        self.view.moveCursor(QTextCursor.MoveOperation.Start)

        buttons = QHBoxLayout()
        self.lbl_status = QLabel("")
        buttons.addWidget(self.lbl_status, 1)
        btn_pdf = QPushButton("Sauvegarder en PDF…")
        btn_pdf.setAutoDefault(False)
        btn_pdf.clicked.connect(self._save_pdf)
        buttons.addWidget(btn_pdf)
        btn_close = QPushButton("Fermer")
        btn_close.setAutoDefault(False)
        btn_close.clicked.connect(self.close)
        buttons.addWidget(btn_close)
        layout.addLayout(buttons)

    def _save_pdf(self):
        folder = self._report["dossier"]
        name = f"Analyse_Qualite_{Path(folder).name}.pdf"
        dialog = QFileDialog(self, "Sauvegarder le rapport", folder)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setNameFilter("Documents PDF (*.pdf)")
        dialog.setDefaultSuffix("pdf")
        dialog.selectFile(name)
        if not dialog.exec():
            return
        path = dialog.selectedFiles()[0]
        try:
            export_pdf(path, self._html, self._images, f"Analyse Qualité – {Path(folder).name}")
        except OSError as exc:
            QMessageBox.warning(self, "Sauvegarde impossible", f"Impossible d'écrire le PDF :\n{exc}")
            return
        self.lbl_status.setText(f"✓ Rapport sauvegardé : {os.path.basename(path)}")
        self.lbl_status.setToolTip(path)
