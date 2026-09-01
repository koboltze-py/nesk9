"""
Mitarbeiter-Dokumente Widget
Öffnen, Bearbeiten und Erstellen von Mitarbeiter-Dokumenten
mit einheitlicher DRK-Kopf-/Fußzeile
"""
import os
import sys
import webbrowser
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSplitter, QListWidget, QListWidgetItem, QTableWidget,
    QTableWidgetItem, QHeaderView, QDialog, QDialogButtonBox,
    QFormLayout, QLineEdit, QTextEdit, QComboBox, QDateEdit,
    QMessageBox, QFrame, QScrollArea, QSizePolicy, QInputDialog,
    QFileDialog, QGroupBox, QRadioButton, QButtonGroup, QCheckBox,
    QTimeEdit, QTabWidget, QSpinBox, QCompleter, QGridLayout
)
from PySide6.QtCore import Qt, QDate, QSize, QTime, QStringListModel
from PySide6.QtGui import QFont, QColor, QIcon, QPixmap

from config import FIORI_BLUE, FIORI_TEXT, FIORI_WHITE, FIORI_BORDER, BASE_DIR

# Tagesausweis-Konstanten
_TAGESAUSWEIS_URL = (
    "https://id.koeln-bonn-airport.de/form/?gtwname=lpfportal_40695311889"
    "&authtype=0&timeout=21600&uri=IekQNXxzz6VsKdBHmb705nJCLYoYe"
    "&login_hint=&lpfForceChoice="
)
_TAGESAUSWEIS_PDF = os.path.join(
    BASE_DIR, "Daten", "Tagesausweis", "ASR2990-Antrag_Tagesausweis.pdf"
)

from functions.mitarbeiter_dokumente_functions import (
    KATEGORIEN, DOKUMENTE_BASIS, VORLAGE_PFAD, STELLUNGNAHMEN_EXTERN_PFAD,
    lade_dokumente_nach_kategorie,
    erstelle_dokument_aus_vorlage,
    erstelle_stellungnahme,
    oeffne_datei,
    loesche_dokument,
    umbenennen_dokument,
    sicherungsordner,
    erstelle_dienstanweisung_freitext,
    dienstanweisung_text_passt,
)
from functions.stellungnahmen_db import (
    lade_alle as db_lade_alle,
    eintrag_loeschen as db_eintrag_loeschen,
    verfuegbare_jahre as db_jahre,
    get_eintrag as db_get_eintrag,
)
from functions.verspaetung_db import (
    verspaetung_speichern,
    verspaetung_aktualisieren,
    verspaetung_loeschen as vdb_loeschen,
    lade_verspaetungen,
    verfuegbare_jahre as vdb_jahre,
    screenshot_pfad_fuer,
    screenshot_registrieren,
    screenshots_laden,
    screenshot_loeschen,
    screenshot_anzahl_fuer_ids,
    mitarbeiter_screenshot_pfad_fuer,
    mitarbeiter_screenshot_registrieren,
    mitarbeiter_screenshots_laden,
    mitarbeiter_screenshot_loeschen,
    mitarbeiter_screenshot_anzahl_alle,
)
from functions.verspaetung_functions import (
    erstelle_verspaetungs_dokument,
    oeffne_dokument as oeffne_versp_dokument,
    berechne_verspaetung_min,
)
from functions.psa_db import (
    psa_speichern,
    psa_aktualisieren,
    psa_loeschen as pdb_loeschen,
    lade_psa_eintraege,
    verfuegbare_jahre as pdb_jahre,
)
from functions.schulungen_db import (
    schulung_speichern,
    schulung_aktualisieren,
    schulung_loeschen as sdb_loeschen,
    lade_schulungen,
    lade_jahre as sdb_jahre,
    SCHULUNGSARTEN,
    STATUS_OPTIONEN,
)


# ── Hilfsstile ────────────────────────────────────────────────────────────────
def _btn(text: str, color: str = FIORI_BLUE, hover: str = "#0057b8") -> QPushButton:
    btn = QPushButton(text)
    btn.setFixedHeight(32)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet(f"""
        QPushButton {{
            background: {color}; color: white; border: none;
            border-radius: 4px; padding: 4px 14px; font-size: 12px;
        }}
        QPushButton:hover {{ background: {hover}; }}
        QPushButton:disabled {{ background: #bbb; color: #888; }}
    """)
    return btn


def _btn_light(text: str) -> QPushButton:
    btn = QPushButton(text)
    btn.setFixedHeight(32)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.setStyleSheet("""
        QPushButton { background:#eee; color:#333; border:none;
            border-radius:4px; padding:4px 14px; font-size:12px; }
        QPushButton:hover { background:#ddd; }
        QPushButton:disabled { background:#f5f5f5; color:#bbb; }
    """)
    return btn


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog: Stellungnahme erstellen
# ══════════════════════════════════════════════════════════════════════════════

class _StellungnahmeDialog(QDialog):
    """Strukturierter Stellungnahme-Assistent mit kontextabhängigen Feldern."""

    _FIELD_STYLE = (
        "QLineEdit, QTextEdit, QTimeEdit, QComboBox {"
        "border:1px solid #ccc; border-radius:4px; padding:4px;"
        "font-size:12px; background:white;}"
    )
    _GROUP_STYLE = (
        "QGroupBox { font-weight:bold; font-size:12px; color:#1565a8;"
        "border:1px solid #c5d8f0; border-radius:6px;"
        "margin-top:6px; padding-top:10px; background:#f8fbff;}"
        "QGroupBox::title { subcontrol-origin:margin; left:12px;"
        "padding:0 4px; background:#f8fbff;}"
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📝 Stellungnahme erstellen")
        self.setMinimumWidth(580)
        self.setMinimumHeight(680)
        self.resize(620, 750)
        self._build_ui()
        self._update_visibility()

    # ── UI ──────────────────────────────────────────────────────────────────

    def _build_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(12, 12, 12, 8)
        main_layout.setSpacing(6)

        # Scrollbereich
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;}")
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(10)
        layout.setContentsMargins(4, 4, 4, 4)
        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

        # ── 1. Allgemeine Angaben ──────────────────────────────────────────────
        grp_allg = QGroupBox("📌 Allgemeine Angaben")
        grp_allg.setStyleSheet(self._GROUP_STYLE)
        fl = QFormLayout(grp_allg)
        fl.setSpacing(8)

        self._mitarbeiter = QLineEdit()
        self._mitarbeiter.setPlaceholderText("Vor- und Nachname")
        self._mitarbeiter.setStyleSheet(self._FIELD_STYLE)
        fl.addRow("Mitarbeiter:", self._mitarbeiter)

        self._datum_vorfall = QDateEdit()
        self._datum_vorfall.setCalendarPopup(True)
        self._datum_vorfall.setDisplayFormat("dd.MM.yyyy")
        self._datum_vorfall.setDate(QDate.currentDate())
        self._datum_vorfall.setStyleSheet(self._FIELD_STYLE)
        fl.addRow("Datum des Vorfalls:", self._datum_vorfall)

        self._datum_verfasst = QDateEdit()
        self._datum_verfasst.setCalendarPopup(True)
        self._datum_verfasst.setDisplayFormat("dd.MM.yyyy")
        self._datum_verfasst.setDate(QDate.currentDate())
        self._datum_verfasst.setStyleSheet(self._FIELD_STYLE)
        fl.addRow("Verfasst am:", self._datum_verfasst)

        layout.addWidget(grp_allg)

        # ── 2. Art der Stellungnahme ───────────────────────────────────────────
        grp_art = QGroupBox("ℹ️ Art der Stellungnahme")
        grp_art.setStyleSheet(self._GROUP_STYLE)
        art_layout = QVBoxLayout(grp_art)
        art_layout.setSpacing(6)

        self._art_group = QButtonGroup(self)
        self._radio_flug   = QRadioButton("✈️  Flug-bezogener Vorfall")
        self._radio_beschwerde  = QRadioButton("🗣️  Passagierbeschwerde")
        self._radio_nm     = QRadioButton("🚶  Passagier nicht mitgeflogen (kein PRM-Dienstverspätung)")
        self._radio_flug.setChecked(True)
        for rb in (self._radio_flug, self._radio_beschwerde, self._radio_nm):
            self._art_group.addButton(rb)
            art_layout.addWidget(rb)

        self._radio_flug.toggled.connect(self._update_visibility)
        self._radio_beschwerde.toggled.connect(self._update_visibility)
        self._radio_nm.toggled.connect(self._update_visibility)
        layout.addWidget(grp_art)

        # ── 3. Flugdaten ───────────────────────────────────────────────────────
        self._grp_flug = QGroupBox("✈️ Flugdaten")
        self._grp_flug.setStyleSheet(self._GROUP_STYLE)
        flug_layout = QFormLayout(self._grp_flug)
        flug_layout.setSpacing(8)

        self._flugnummer = QLineEdit()
        self._flugnummer.setPlaceholderText("z.B. LH1234 / EW987")
        self._flugnummer.setStyleSheet(self._FIELD_STYLE)
        flug_layout.addRow("Flugnummer:", self._flugnummer)

        # Verspätung
        self._verspaetung_cb = QCheckBox("Flug hat Verspätung")
        self._verspaetung_cb.toggled.connect(self._update_visibility)
        flug_layout.addRow("Verspätung:", self._verspaetung_cb)

        self._grp_verspaetung = QGroupBox("🕒 Verspätungszeiten")
        self._grp_verspaetung.setStyleSheet(
            "QGroupBox{font-weight:bold;font-size:11px;color:#555;"
            "border:1px dashed #ccc;border-radius:4px;margin-top:4px;padding-top:8px;}"
            "QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 3px;}"
        )
        vsp_fl = QFormLayout(self._grp_verspaetung)
        vsp_fl.setSpacing(6)
        self._onblock = QTimeEdit()
        self._onblock.setDisplayFormat("HH:mm")
        self._onblock.setStyleSheet(self._FIELD_STYLE)
        self._offblock = QTimeEdit()
        self._offblock.setDisplayFormat("HH:mm")
        self._offblock.setStyleSheet(self._FIELD_STYLE)
        vsp_fl.addRow("Onblock-Zeit (tatsächlich):", self._onblock)
        vsp_fl.addRow("Offblock-Zeit (geplant):", self._offblock)
        # _grp_verspaetung wird als separates Top-Level-Element eingefügt

        # Richtung
        richtung_lbl = QLabel("Flugrichtung:")
        richtung_lbl.setStyleSheet("font-size:12px;")
        richtung_widget = QWidget()
        rw = QHBoxLayout(richtung_widget)
        rw.setContentsMargins(0, 0, 0, 0)
        rw.setSpacing(16)
        self._richt_group = QButtonGroup(self)
        self._radio_inbound  = QRadioButton("Inbound 🛬")
        self._radio_outbound = QRadioButton("Outbound 🛫")
        self._radio_beides   = QRadioButton("Beides")
        self._radio_inbound.setChecked(True)
        for rb in (self._radio_inbound, self._radio_outbound, self._radio_beides):
            self._richt_group.addButton(rb)
            rw.addWidget(rb)
        rw.addStretch()
        self._radio_inbound.toggled.connect(self._update_visibility)
        self._radio_outbound.toggled.connect(self._update_visibility)
        self._radio_beides.toggled.connect(self._update_visibility)
        flug_layout.addRow(richtung_lbl, richtung_widget)

        layout.addWidget(self._grp_flug)
        layout.addWidget(self._grp_verspaetung)

        # ── 4. Inbound-Felder ─────────────────────────────────────────────────
        self._grp_inbound = QGroupBox("🛬 Inbound-Einsatz")
        self._grp_inbound.setStyleSheet(self._GROUP_STYLE)
        ib_fl = QFormLayout(self._grp_inbound)
        ib_fl.setSpacing(8)
        self._ankunft_lfz = QTimeEdit()
        self._ankunft_lfz.setDisplayFormat("HH:mm")
        self._ankunft_lfz.setStyleSheet(self._FIELD_STYLE)
        self._auftragsende = QTimeEdit()
        self._auftragsende.setDisplayFormat("HH:mm")
        self._auftragsende.setStyleSheet(self._FIELD_STYLE)
        ib_fl.addRow("Ankunft Luftfahrzeug:", self._ankunft_lfz)
        ib_fl.addRow("Auftragsende:", self._auftragsende)
        layout.addWidget(self._grp_inbound)

        # ── 5. Outbound-Felder ────────────────────────────────────────────────
        self._grp_outbound = QGroupBox("🛫 Outbound-Einsatz")
        self._grp_outbound.setStyleSheet(self._GROUP_STYLE)
        ob_fl = QFormLayout(self._grp_outbound)
        ob_fl.setSpacing(8)
        self._paxannahme_zeit = QTimeEdit()
        self._paxannahme_zeit.setDisplayFormat("HH:mm")
        self._paxannahme_zeit.setStyleSheet(self._FIELD_STYLE)
        ob_fl.addRow("Paxannahme-Zeit:", self._paxannahme_zeit)

        self._paxannahme_ort = QComboBox()
        self._paxannahme_ort.addItems(["C72", "Meetingpoint", "Sonstiges"])
        self._paxannahme_ort.setStyleSheet(self._FIELD_STYLE)
        self._paxannahme_ort.currentTextChanged.connect(self._update_visibility)
        ob_fl.addRow("Ort der Paxannahme:", self._paxannahme_ort)

        self._paxannahme_sonstiges = QLineEdit()
        self._paxannahme_sonstiges.setPlaceholderText("Bitte Ort angeben ...")
        self._paxannahme_sonstiges.setStyleSheet(self._FIELD_STYLE)
        ob_fl.addRow("Ort (Sonstiges):", self._paxannahme_sonstiges)
        layout.addWidget(self._grp_outbound)

        # ── 6. Sachverhalt (für Flug + Beschwerde + nicht_mitgeflogen) ────────
        self._grp_sachverhalt = QGroupBox("📝 Sachverhalt")
        self._grp_sachverhalt.setStyleSheet(self._GROUP_STYLE)
        sv_layout = QVBoxLayout(self._grp_sachverhalt)
        self._sachverhalt = QTextEdit()
        self._sachverhalt.setPlaceholderText(
            "Bitte den Sachverhalt vollständig und sachlich schildern ..."
        )
        self._sachverhalt.setMinimumHeight(120)
        self._sachverhalt.setStyleSheet(self._FIELD_STYLE)
        sv_layout.addWidget(self._sachverhalt)
        layout.addWidget(self._grp_sachverhalt)

        # ── 7. Beschwerde-Text ────────────────────────────────────────────────
        self._grp_beschwerde = QGroupBox("🗣️ Beschreibung der Beschwerde")
        self._grp_beschwerde.setStyleSheet(self._GROUP_STYLE)
        bw_layout = QVBoxLayout(self._grp_beschwerde)
        bw_fl = QFormLayout()
        bw_fl.setSpacing(8)
        self._flugnummer_beschwerde = QLineEdit()
        self._flugnummer_beschwerde.setPlaceholderText("z.B. LH1234 (optional)")
        self._flugnummer_beschwerde.setStyleSheet(self._FIELD_STYLE)
        bw_fl.addRow("Flugnummer (optional):", self._flugnummer_beschwerde)
        bw_layout.addLayout(bw_fl)
        self._beschwerde_text = QTextEdit()
        self._beschwerde_text.setPlaceholderText("Inhalt der Beschwerde schildern ...")
        self._beschwerde_text.setMinimumHeight(100)
        self._beschwerde_text.setStyleSheet(self._FIELD_STYLE)
        bw_layout.addWidget(self._beschwerde_text)
        layout.addWidget(self._grp_beschwerde)

        # ── 8. Nicht-mitgeflogen: Flugnummer ─────────────────────────────────
        self._grp_nm = QGroupBox("🚶 Passagier nicht mitgeflogen")
        self._grp_nm.setStyleSheet(self._GROUP_STYLE)
        nm_fl = QFormLayout(self._grp_nm)
        nm_fl.setSpacing(8)
        self._flugnummer_nm = QLineEdit()
        self._flugnummer_nm.setPlaceholderText("z.B. LH1234")
        self._flugnummer_nm.setStyleSheet(self._FIELD_STYLE)
        nm_fl.addRow("Flugnummer:", self._flugnummer_nm)
        layout.addWidget(self._grp_nm)

        layout.addStretch()

        # ── Speicherort-Hinweis ───────────────────────────────────────────────
        info = QLabel(
            f"💾 Wird gespeichert in:\n"
            f"  • Intern: Daten/Mitarbeiterdokumente/Stellungnahmen/\n"
            f"  • Extern: 97_Stellungnahmen/"
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "background:#e8f5e9; color:#256029; border-radius:4px;"
            "padding:8px 12px; font-size:11px;"
        )
        main_layout.addWidget(info)

        # ── Buttons ───────────────────────────────────────────────────────────
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("📝  Stellungnahme erstellen")
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        main_layout.addWidget(btns)

    # ── Sichtbarkeit aktualisieren ────────────────────────────────────────────

    def _update_visibility(self):
        is_flug  = self._radio_flug.isChecked()
        is_beschwerde = self._radio_beschwerde.isChecked()
        is_nm    = self._radio_nm.isChecked()
        is_verspaetung = self._verspaetung_cb.isChecked()
        be_inbound  = self._radio_inbound.isChecked()  or self._radio_beides.isChecked()
        be_outbound = self._radio_outbound.isChecked() or self._radio_beides.isChecked()
        is_sonstiges = self._paxannahme_ort.currentText() == "Sonstiges"

        self._grp_flug.setVisible(is_flug)
        self._grp_verspaetung.setVisible(is_flug and is_verspaetung)
        self._grp_inbound.setVisible(is_flug and be_inbound)
        self._grp_outbound.setVisible(is_flug and be_outbound)
        self._grp_sachverhalt.setVisible(True)  # immer sichtbar
        self._grp_beschwerde.setVisible(is_beschwerde)
        self._grp_nm.setVisible(is_nm)
        # Sonstiges-Eingabefeld
        for i in range(self._grp_outbound.layout().rowCount()):
            item = self._grp_outbound.layout().itemAt(i, QFormLayout.ItemRole.FieldRole)
            if item and item.widget() == self._paxannahme_sonstiges:
                item.widget().setVisible(is_sonstiges)
            lbl_item = self._grp_outbound.layout().itemAt(i, QFormLayout.ItemRole.LabelRole)
            if lbl_item and lbl_item.widget() and \
                    "Sonstiges" in lbl_item.widget().text():
                lbl_item.widget().setVisible(is_sonstiges)

    # ── Validierung + Accept ──────────────────────────────────────────────────

    def _on_accept(self):
        if not self._mitarbeiter.text().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte den Mitarbeiternamen eingeben.")
            return
        if self._radio_flug.isChecked() and not self._flugnummer.text().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte die Flugnummer eingeben.")
            return
        if self._radio_nm.isChecked() and not self._flugnummer_nm.text().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte die Flugnummer eingeben.")
            return
        if not self._sachverhalt.toPlainText().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte den Sachverhalt schildern.")
            return
        self.accept()

    # ── Daten auslesen ────────────────────────────────────────────────────────

    def get_daten(self) -> dict:
        art = ("flug" if self._radio_flug.isChecked()
               else "beschwerde" if self._radio_beschwerde.isChecked()
               else "nicht_mitgeflogen")
        richtung = ("inbound" if self._radio_inbound.isChecked()
                    else "outbound" if self._radio_outbound.isChecked()
                    else "beides")
        ort = self._paxannahme_ort.currentText()
        if ort == "Sonstiges":
            ort = self._paxannahme_sonstiges.text().strip() or "Sonstiges"
        return dict(
            mitarbeiter    = self._mitarbeiter.text().strip(),
            datum          = self._datum_vorfall.date().toString("dd.MM.yyyy"),
            verfasst_am    = self._datum_verfasst.date().toString("dd.MM.yyyy"),
            art            = art,
            flugnummer     = (self._flugnummer.text().strip() if art == "flug"
                             else self._flugnummer_beschwerde.text().strip() if art == "beschwerde"
                             else self._flugnummer_nm.text().strip()),
            verspaetung    = self._verspaetung_cb.isChecked(),
            onblock        = self._onblock.time().toString("HH:mm"),
            offblock       = self._offblock.time().toString("HH:mm"),
            richtung       = richtung,
            ankunft_lfz    = self._ankunft_lfz.time().toString("HH:mm"),
            auftragsende   = self._auftragsende.time().toString("HH:mm"),
            paxannahme_zeit = self._paxannahme_zeit.time().toString("HH:mm"),
            paxannahme_ort = ort,
            sachverhalt    = self._sachverhalt.toPlainText().strip(),
            beschwerde_text = self._beschwerde_text.toPlainText().strip(),
        )


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog: Neues Dokument erstellen
# ══════════════════════════════════════════════════════════════════════════════

class _NeuesDokumentDialog(QDialog):
    """Formulardialog zum Erstellen eines neuen Mitarbeiter-Dokuments."""

    def __init__(self, vorkategorie: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neues Dokument erstellen")
        self.setMinimumWidth(500)
        self.setMinimumHeight(500)
        layout = QVBoxLayout(self)
        fl = QFormLayout()
        fl.setSpacing(8)

        # Kategorie
        self._kategorie = QComboBox()
        for kat in KATEGORIEN:
            self._kategorie.addItem(kat)
        if vorkategorie in KATEGORIEN:
            self._kategorie.setCurrentText(vorkategorie)
        fl.addRow("Kategorie:", self._kategorie)

        # Titel
        self._titel = QLineEdit()
        self._titel.setPlaceholderText("z.B. Stellungnahme zum Diensteinsatz")
        fl.addRow("Titel des Dokuments:", self._titel)

        # Mitarbeiter
        self._mitarbeiter = QLineEdit()
        self._mitarbeiter.setPlaceholderText("Vor- und Nachname")
        fl.addRow("Mitarbeiter:", self._mitarbeiter)

        # Datum
        self._datum = QDateEdit()
        self._datum.setCalendarPopup(True)
        self._datum.setDisplayFormat("dd.MM.yyyy")
        self._datum.setDate(QDate.currentDate())
        fl.addRow("Datum:", self._datum)

        layout.addLayout(fl)

        # Inhalt
        layout.addWidget(QLabel("Inhalt / Text des Dokuments:"))
        self._inhalt = QTextEdit()
        self._inhalt.setPlaceholderText(
            "Hier den vollständigen Text eingeben...\n\n"
            "Alle Absätze werden automatisch mit der DRK-Kopf-/Fußzeile formatiert."
        )
        self._inhalt.setMinimumHeight(180)
        self._inhalt.setStyleSheet(
            "QTextEdit { border:1px solid #ccc; border-radius:4px; "
            "padding:6px; font-size:13px; }"
        )
        layout.addWidget(self._inhalt)

        # Info-Box Vorlage
        vorlage_ok = os.path.isfile(VORLAGE_PFAD)
        info = QLabel(
            "✅ Kopf-/Fußzeile aus DRK-Vorlage wird übernommen."
            if vorlage_ok else
            "⚠ Vorlage nicht gefunden! Dokument ohne DRK-Kopf-/Fußzeile erstellt.\n"
            f"Erwartet: {VORLAGE_PFAD}"
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            f"background:{'#e8f5e9' if vorlage_ok else '#fff3e0'};"
            f"color:{'#256029' if vorlage_ok else '#7f5000'};"
            "border-radius:4px; padding:6px 10px; font-size:11px;"
        )
        layout.addWidget(info)

        # Buttons
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("📄 Erstellen")
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _on_accept(self):
        if not self._titel.text().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte einen Titel eingeben.")
            return
        if not self._mitarbeiter.text().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte einen Mitarbeiternamen eingeben.")
            return
        self.accept()

    def get_data(self) -> dict:
        return dict(
            kategorie   = self._kategorie.currentText(),
            titel       = self._titel.text().strip(),
            mitarbeiter = self._mitarbeiter.text().strip(),
            datum       = self._datum.date().toString("dd.MM.yyyy"),
            inhalt      = self._inhalt.toPlainText(),
        )


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog: Dokument bearbeiten (Text-Popup)
# ══════════════════════════════════════════════════════════════════════════════

class _DokumentBearbeitenDialog(QDialog):
    """
    Öffnet ein bestehendes .docx/.txt als editierbares Popup.
    Bei .docx werden die Absätze ausgelesen; bei .txt der Rohtext.
    Beim Speichern wird das Dokument neu über die Vorlage erstellt.
    """

    def __init__(self, eintrag: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Bearbeiten – {eintrag['name']}")
        self.setMinimumWidth(620)
        self.setMinimumHeight(520)
        self._eintrag = eintrag
        layout = QVBoxLayout(self)

        # Originalinhalt laden
        pfad = eintrag["pfad"]
        original = ""
        try:
            if pfad.lower().endswith(".docx"):
                from docx import Document as _Doc
                doc = _Doc(pfad)
                original = "\n".join(p.text for p in doc.paragraphs)
            elif pfad.lower().endswith(".txt"):
                with open(pfad, encoding="utf-8", errors="replace") as f:
                    original = f.read()
        except Exception as e:
            original = f"[Fehler beim Laden: {e}]"

        # Meta-Zeile
        meta = QLabel(f"📄  {eintrag['name']}   |   Zuletzt geändert: {eintrag['geaendert']}")
        meta.setStyleSheet("color:#555; font-size:11px; padding:2px 0 8px 0;")
        layout.addWidget(meta)

        # Textbereich
        self._editor = QTextEdit()
        self._editor.setPlainText(original)
        self._editor.setStyleSheet(
            "QTextEdit { border:1px solid #ccc; border-radius:4px; "
            "padding:8px; font-size:13px; }"
        )
        layout.addWidget(self._editor, 1)

        # Hinweis
        hint = QLabel(
            "ℹ️  Beim Übernehmen wird das Dokument mit diesem Text und der DRK-Vorlage neu erstellt."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "background:#e3f2fd; color:#154360; border-radius:4px; "
            "padding:6px 10px; font-size:11px;"
        )
        layout.addWidget(hint)

        # Buttons
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Save).setText("💾 Übernehmen & neu erstellen")
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def get_inhalt(self) -> str:
        return self._editor.toPlainText()


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog: Verspätung erfassen
# ══════════════════════════════════════════════════════════════════════════════

class _VerspaetungDialog(QDialog):
    """Dialog zum Erfassen einer Meldung über unpünktlichen Dienstantritt."""

    _DIENST_ITEMS = [
        ("T – Tagdienst (06:00)",   "T",   "06:00"),
        ("T10 – Tagdienst (09:00)", "T10", "09:00"),
        ("N – Nachtdienst (18:00)", "N",   "18:00"),
        ("N10 – Nachtdienst (21:00)", "N10", "21:00"),
    ]

    def __init__(self, daten: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("⏰ Verspätungsmeldung erfassen")
        self.setMinimumWidth(520)
        self.resize(560, 590)
        self._vorlage_daten = daten or {}
        self._build_ui()
        if daten:
            self._prefill(daten)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 16)

        title = QLabel("🕐 Meldung über unpünktlichen Dienstantritt")
        title.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        title.setStyleSheet(f"color:{FIORI_BLUE};")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Mitarbeiter
        self._ma_combo = QComboBox()
        self._ma_combo.setEditable(True)
        self._ma_combo.setMinimumWidth(260)
        self._ma_combo.lineEdit().setPlaceholderText("Nachname, Vorname")
        self._ma_namen: list[str] = []
        try:
            from functions.mitarbeiter_functions import lade_mitarbeiter_namen
            self._ma_namen = lade_mitarbeiter_namen()
        except Exception:
            try:
                from database.models import Mitarbeiter as _MA
                from database.connection import get_session
                with get_session() as s:
                    mas = s.query(_MA).filter(_MA.status == "aktiv").order_by(_MA.nachname).all()
                    self._ma_namen = [f"{m.nachname}, {m.vorname}" for m in mas]
            except Exception:
                pass
        for name in self._ma_namen:
            self._ma_combo.addItem(name)
        # Completer: findet Namen egal ob Vorname oder Nachname vorn eingegeben wird
        _completer = QCompleter(self._ma_namen, self._ma_combo)
        _completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        _completer.setFilterMode(Qt.MatchFlag.MatchContains)
        _completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self._ma_combo.setCompleter(_completer)
        form.addRow("Mitarbeiter *:", self._ma_combo)

        # Datum
        self._datum = QDateEdit(QDate.currentDate())
        self._datum.setCalendarPopup(True)
        self._datum.setDisplayFormat("dd.MM.yyyy")
        form.addRow("Datum *:", self._datum)

        # Dienstart
        self._dienst_combo = QComboBox()
        for label, code, _ in self._DIENST_ITEMS:
            self._dienst_combo.addItem(label, code)
        self._dienst_combo.currentIndexChanged.connect(self._on_dienst_changed)
        form.addRow("Dienstart *:", self._dienst_combo)

        # Dienstbeginn (Sollwert) – schreibgeschützt, nur nach Warnung änderbar
        self._beginn = QTimeEdit(QTime(6, 0))
        self._beginn.setDisplayFormat("HH:mm")
        self._beginn.setReadOnly(True)
        self._beginn.setStyleSheet("background:#f0f0f0; color:#555;")
        self._beginn.timeChanged.connect(self._update_verspaetung)
        self._btn_beginn_unlock = QPushButton("🔒 Ändern")
        self._btn_beginn_unlock.setFixedWidth(90)
        self._btn_beginn_unlock.setToolTip("Sollwert des Dienstbeginns anpassen")
        self._btn_beginn_unlock.clicked.connect(self._on_beginn_unlock)
        beginn_widget = QWidget()
        beginn_row = QHBoxLayout(beginn_widget)
        beginn_row.setContentsMargins(0, 0, 0, 0)
        beginn_row.setSpacing(6)
        beginn_row.addWidget(self._beginn)
        beginn_row.addWidget(self._btn_beginn_unlock)
        form.addRow("Dienstbeginn (Soll):", beginn_widget)

        # Dienstantritt – startet mit Sollwert; individuelle Eingabe möglich
        self._antritt = QTimeEdit(QTime(6, 0))
        self._antritt.setDisplayFormat("HH:mm")
        self._antritt.timeChanged.connect(self._update_verspaetung)
        form.addRow("Tatsächlicher Antritt *:", self._antritt)

        # Schnellauswahl: +N Minuten auf den tatsächlichen Antritt addieren
        schnell_widget = QWidget()
        schnell_layout = QHBoxLayout(schnell_widget)
        schnell_layout.setContentsMargins(0, 0, 0, 0)
        schnell_layout.setSpacing(4)
        for _min in [10, 15, 20, 30, 40, 50, 60]:
            _b = QPushButton(f"+{_min}")
            _b.setFixedWidth(42)
            _b.setToolTip(f"+{_min} Minuten zum tatsächlichen Antritt addieren")
            _b.clicked.connect(lambda checked, n=_min: self._on_add_minutes(n))
            schnell_layout.addWidget(_b)
        schnell_layout.addStretch()
        form.addRow("+ Minuten:", schnell_widget)

        # Verspätung (readonly)
        self._versp_lbl = QLabel("0 Minuten")
        self._versp_lbl.setStyleSheet(
            "font-weight:bold; color:#c00; font-size:13px; padding:2px 0;"
        )
        form.addRow("Verspätung:", self._versp_lbl)

        # Begründung
        self._begruendung = QTextEdit()
        self._begruendung.setPlaceholderText("Begründung des Mitarbeiters …")
        self._begruendung.setMinimumHeight(80)
        self._begruendung.setMaximumHeight(130)
        form.addRow("Begründung:", self._begruendung)

        # Aufgenommen von
        self._aufgenommen_von = QLineEdit()
        self._aufgenommen_von.setPlaceholderText("Name Schichtleiter/in")
        form.addRow("Aufgenommen von:", self._aufgenommen_von)

        layout.addLayout(form)

        hint = QLabel(
            "ℹ️  Das Dokument wird im Ordner <b>Daten/Spät/Protokoll/</b> gespeichert "
            "und kann direkt geöffnet und gedruckt werden."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(
            "background:#fff8e1; color:#5a3e00; border-radius:4px;"
            "padding:8px 12px; font-size:11px;"
        )
        layout.addWidget(hint)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_nur_speichern = _btn_light("💾  Nur speichern")
        btn_nur_speichern.clicked.connect(self._on_nur_speichern)
        btn_erstellen = _btn("📄  Dokument erstellen", FIORI_BLUE)
        btn_erstellen.clicked.connect(self._on_accept)
        btn_abbrechen = _btn_light("Abbrechen")
        btn_abbrechen.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(btn_nur_speichern)
        btn_row.addWidget(btn_erstellen)
        btn_row.addWidget(btn_abbrechen)
        layout.addLayout(btn_row)

        self._nur_speichern = False
        self._update_verspaetung()

    def _on_dienst_changed(self, idx: int):
        _, code, beginn = self._DIENST_ITEMS[idx]
        h, m = map(int, beginn.split(":"))
        self._beginn.setTime(QTime(h, m))
        # Tatsächlichen Antritt ebenfalls auf Sollwert zurücksetzen
        self._antritt.setTime(QTime(h, m))
        # Schloss wieder schließen
        self._beginn.setReadOnly(True)
        self._beginn.setStyleSheet("background:#f0f0f0; color:#555;")
        self._btn_beginn_unlock.setText("🔒 Ändern")

    def _on_beginn_unlock(self):
        if self._beginn.isReadOnly():
            antwort = QMessageBox.warning(
                self,
                "Sollwert ändern",
                "Du bist dabei, den Sollwert des Dienstbeginns zu ändern.\n"
                "Das sollte nur in Ausnahmefällen nötig sein.\n\n"
                "Möchtest du den Sollwert wirklich anpassen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if antwort == QMessageBox.StandardButton.Yes:
                self._beginn.setReadOnly(False)
                self._beginn.setStyleSheet("")
                self._btn_beginn_unlock.setText("🔓 Gesperrt")
        else:
            self._beginn.setReadOnly(True)
            self._beginn.setStyleSheet("background:#f0f0f0; color:#555;")
            self._btn_beginn_unlock.setText("🔒 Ändern")

    def _on_add_minutes(self, minuten: int):
        """Addiert N Minuten zum tatsächlichen Dienstantritt."""
        t = self._antritt.time()
        total = t.hour() * 60 + t.minute() + minuten
        total = total % (24 * 60)  # Tagesüberlauf abfangen
        self._antritt.setTime(QTime(total // 60, total % 60))

    def _update_verspaetung(self):
        b = self._beginn.time()
        a = self._antritt.time()
        diff = (a.hour() * 60 + a.minute()) - (b.hour() * 60 + b.minute())
        if diff > 0:
            self._versp_lbl.setText(f"⚠ {diff} Minuten zu spät")
            self._versp_lbl.setStyleSheet(
                "font-weight:bold; color:#c00; font-size:13px; padding:2px 0;"
            )
        elif diff < 0:
            self._versp_lbl.setText(f"✅ {abs(diff)} Minuten zu früh")
            self._versp_lbl.setStyleSheet(
                "font-weight:bold; color:#2d6a2d; font-size:13px; padding:2px 0;"
            )
        else:
            self._versp_lbl.setText("✅ Pünktlich (0 Minuten)")
            self._versp_lbl.setStyleSheet(
                "font-weight:bold; color:#2d6a2d; font-size:13px; padding:2px 0;"
            )

    def _normalise_ma_name(self, eingabe: str) -> str:
        """Gibt den kanonischen 'Nachname, Vorname'-Eintrag zurück,
        wenn die Eingabe (case-insensitiv) einem Listeneintrag entspricht.
        Ansonsten wird die Originaleingabe unverändert zurückgegeben."""
        low = eingabe.lower()
        for name in self._ma_namen:
            if name.lower() == low:
                return name
        # Auch "Vorname Nachname" akzeptieren und in Kanoniform umkehren
        teile = eingabe.strip().split()
        if len(teile) >= 2:
            # Probiere "Vorname Nachname" -> "Nachname, Vorname"
            umgekehrt = f"{teile[-1]}, {' '.join(teile[:-1])}"
            for name in self._ma_namen:
                if name.lower() == umgekehrt.lower():
                    return name
        return eingabe

    def _valide_ma_format(self, ma: str) -> bool:
        """Prüft ob der Name im Format 'Nachname, Vorname' vorliegt."""
        if "," not in ma:
            return False
        teile = [t.strip() for t in ma.split(",", 1)]
        return all(teile)

    def _on_nur_speichern(self):
        ma = self._normalise_ma_name(self._ma_combo.currentText().strip())
        if not ma:
            QMessageBox.warning(self, "Pflichtfeld", "Bitte Mitarbeiter angeben.")
            return
        if not self._valide_ma_format(ma):
            QMessageBox.warning(
                self, "Format ungültig",
                "Bitte den Namen im Format\u00a0\u00bb Nachname, Vorname \u00ab eingeben.\n"
                "Beispiel: Müller, Thomas"
            )
            return
        self._ma_combo.setCurrentText(ma)
        self._nur_speichern = True
        self.accept()

    def _on_accept(self):
        ma = self._normalise_ma_name(self._ma_combo.currentText().strip())
        if not ma:
            QMessageBox.warning(self, "Pflichtfeld", "Bitte Mitarbeiter angeben.")
            return
        if not self._valide_ma_format(ma):
            QMessageBox.warning(
                self, "Format ungültig",
                "Bitte den Namen im Format\u00a0\u00bb Nachname, Vorname \u00ab eingeben.\n"
                "Beispiel: Müller, Thomas"
            )
            return
        self._ma_combo.setCurrentText(ma)
        self._nur_speichern = False
        self.accept()

    def _prefill(self, daten: dict):
        if daten.get("mitarbeiter"):
            idx = self._ma_combo.findText(daten["mitarbeiter"])
            if idx >= 0:
                self._ma_combo.setCurrentIndex(idx)
            else:
                self._ma_combo.setCurrentText(daten["mitarbeiter"])
        if daten.get("datum"):
            parts = daten["datum"].split(".")
            if len(parts) == 3:
                self._datum.setDate(QDate(int(parts[2]), int(parts[1]), int(parts[0])))
        if daten.get("dienst"):
            for i, (_, code, _) in enumerate(self._DIENST_ITEMS):
                if code == daten["dienst"]:
                    self._dienst_combo.setCurrentIndex(i)
                    break
        if daten.get("dienstbeginn"):
            h, m = map(int, daten["dienstbeginn"].split(":"))
            self._beginn.setTime(QTime(h, m))
        if daten.get("dienstantritt"):
            h, m = map(int, daten["dienstantritt"].split(":"))
            self._antritt.setTime(QTime(h, m))
        if daten.get("begruendung"):
            self._begruendung.setPlainText(daten["begruendung"])
        if daten.get("aufgenommen_von"):
            self._aufgenommen_von.setText(daten["aufgenommen_von"])

    def get_daten(self) -> dict:
        b = self._beginn.time()
        a = self._antritt.time()
        beginn_str  = f"{b.hour():02d}:{b.minute():02d}"
        antritt_str = f"{a.hour():02d}:{a.minute():02d}"
        diff = (a.hour() * 60 + a.minute()) - (b.hour() * 60 + b.minute())
        idx = self._dienst_combo.currentIndex()
        dienst_code = self._dienst_combo.itemData(idx) or "T"
        return {
            "mitarbeiter":     self._normalise_ma_name(self._ma_combo.currentText().strip()),
            "datum":           self._datum.date().toString("dd.MM.yyyy"),
            "dienst":          dienst_code,
            "dienstbeginn":    beginn_str,
            "dienstantritt":   antritt_str,
            "verspaetung_min": diff,
            "begruendung":     self._begruendung.toPlainText().strip(),
            "aufgenommen_von": self._aufgenommen_von.text().strip(),
        }


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog: PSA-Verstoß erfassen
# ══════════════════════════════════════════════════════════════════════════════

class _PsaDialog(QDialog):
    """Dialog zum Erfassen eines PSA-Verstoßes (fehlende Schutzausrüstung)."""

    _PSA_TYPEN = [
        "Oberteil",
        "Hose",
        "Sicherheitsschuhe",
        "Warnweste",
    ]

    def __init__(self, daten: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🦺 PSA-Verstoß erfassen")
        self.setMinimumWidth(480)
        self.resize(520, 420)
        self._build_ui()
        if daten:
            self._prefill(daten)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 16)

        title = QLabel("🦺 PSA-Verstoß erfassen")
        title.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        title.setStyleSheet(f"color:{FIORI_BLUE};")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._ma_combo = QComboBox()
        self._ma_combo.setEditable(True)
        self._ma_combo.setMinimumWidth(260)
        self._ma_combo.lineEdit().setPlaceholderText("Name eingeben …")
        try:
            from functions.mitarbeiter_functions import lade_mitarbeiter_namen
            for name in lade_mitarbeiter_namen():
                self._ma_combo.addItem(name)
        except Exception:
            pass
        form.addRow("Mitarbeiter *:", self._ma_combo)

        self._datum = QDateEdit(QDate.currentDate())
        self._datum.setCalendarPopup(True)
        self._datum.setDisplayFormat("dd.MM.yyyy")
        form.addRow("Datum *:", self._datum)

        self._psa_typ = QComboBox()
        self._psa_typ.setEditable(True)
        self._psa_typ.addItems(self._PSA_TYPEN)
        self._psa_typ.lineEdit().setPlaceholderText("Auswählen oder eigenen Typ eingeben …")
        form.addRow("PSA-Typ *:", self._psa_typ)

        self._bemerkung = QTextEdit()
        self._bemerkung.setPlaceholderText("Beschreibung des Verstoßes, Beobachtung …")
        self._bemerkung.setMinimumHeight(80)
        self._bemerkung.setMaximumHeight(130)
        form.addRow("Bemerkung:", self._bemerkung)

        self._aufgenommen_von = QLineEdit()
        self._aufgenommen_von.setPlaceholderText("Name Schichtleiter/in")
        form.addRow("Aufgenommen von:", self._aufgenommen_von)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_speichern = _btn("💾  Speichern", FIORI_BLUE)
        btn_speichern.clicked.connect(self._on_accept)
        btn_abbrechen = _btn_light("Abbrechen")
        btn_abbrechen.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(btn_speichern)
        btn_row.addWidget(btn_abbrechen)
        layout.addLayout(btn_row)

    def _on_accept(self):
        if not self._ma_combo.currentText().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte Mitarbeiter angeben.")
            return
        self.accept()

    def _prefill(self, daten: dict):
        if daten.get("mitarbeiter"):
            idx = self._ma_combo.findText(daten["mitarbeiter"])
            if idx >= 0:
                self._ma_combo.setCurrentIndex(idx)
            else:
                self._ma_combo.setCurrentText(daten["mitarbeiter"])
        if daten.get("datum"):
            parts = daten["datum"].split(".")
            if len(parts) == 3:
                self._datum.setDate(QDate(int(parts[2]), int(parts[1]), int(parts[0])))
        if daten.get("psa_typ"):
            idx = self._psa_typ.findText(daten["psa_typ"])
            if idx >= 0:
                self._psa_typ.setCurrentIndex(idx)
        if daten.get("bemerkung"):
            self._bemerkung.setPlainText(daten["bemerkung"])
        if daten.get("aufgenommen_von"):
            self._aufgenommen_von.setText(daten["aufgenommen_von"])

    def get_daten(self) -> dict:
        return {
            "mitarbeiter":     self._ma_combo.currentText().strip(),
            "datum":           self._datum.date().toString("dd.MM.yyyy"),
            "psa_typ":         self._psa_typ.currentText(),
            "bemerkung":       self._bemerkung.toPlainText().strip(),
            "aufgenommen_von": self._aufgenommen_von.text().strip(),
        }


class _SchulungDialog(QDialog):
    """Dialog zum Erfassen / Bearbeiten einer Schulung."""

    def __init__(self, daten: dict | None = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🎓 Schulung erfassen")
        self.setMinimumWidth(480)
        self.resize(520, 480)
        self._build_ui()
        if daten:
            self._prefill(daten)

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 16)

        title = QLabel("🎓 Schulung erfassen")
        title.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        title.setStyleSheet("color:#2e7d32;")
        layout.addWidget(title)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self._ma_combo = QComboBox()
        self._ma_combo.setEditable(True)
        self._ma_combo.setMinimumWidth(260)
        self._ma_combo.lineEdit().setPlaceholderText("Name eingeben …")
        try:
            from functions.mitarbeiter_functions import lade_mitarbeiter_namen
            for name in lade_mitarbeiter_namen():
                self._ma_combo.addItem(name)
        except Exception:
            pass
        form.addRow("Mitarbeiter *:", self._ma_combo)

        self._schulungsart = QComboBox()
        self._schulungsart.setEditable(True)
        self._schulungsart.addItems(SCHULUNGSARTEN)
        self._schulungsart.lineEdit().setPlaceholderText("Auswählen oder eingeben …")
        form.addRow("Schulungsart *:", self._schulungsart)

        self._datum = QDateEdit(QDate.currentDate())
        self._datum.setCalendarPopup(True)
        self._datum.setDisplayFormat("dd.MM.yyyy")
        form.addRow("Datum *:", self._datum)

        self._gueltig_bis = QDateEdit()
        self._gueltig_bis.setCalendarPopup(True)
        self._gueltig_bis.setDisplayFormat("dd.MM.yyyy")
        self._gueltig_bis.setSpecialValueText("—  (kein Ablaufdatum)")
        self._gueltig_bis.setMinimumDate(QDate(2000, 1, 1))
        self._gueltig_bis.setDate(QDate(2000, 1, 1))
        form.addRow("Gültig bis:", self._gueltig_bis)

        self._status = QComboBox()
        self._status.addItems(STATUS_OPTIONEN)
        form.addRow("Status *:", self._status)

        self._bemerkung = QTextEdit()
        self._bemerkung.setPlaceholderText("Weitere Informationen zur Schulung …")
        self._bemerkung.setMinimumHeight(70)
        self._bemerkung.setMaximumHeight(110)
        form.addRow("Bemerkung:", self._bemerkung)

        self._aufgenommen_von = QLineEdit()
        self._aufgenommen_von.setPlaceholderText("Name Schichtleiter/in")
        form.addRow("Aufgenommen von:", self._aufgenommen_von)

        layout.addLayout(form)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_speichern = _btn("💾  Speichern", "#2e7d32", "#1b5e20")
        btn_speichern.clicked.connect(self._on_accept)
        btn_abbrechen = _btn_light("Abbrechen")
        btn_abbrechen.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(btn_speichern)
        btn_row.addWidget(btn_abbrechen)
        layout.addLayout(btn_row)

    def _on_accept(self):
        if not self._ma_combo.currentText().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte Mitarbeiter angeben.")
            return
        if not self._schulungsart.currentText().strip():
            QMessageBox.warning(self, "Pflichtfeld", "Bitte Schulungsart angeben.")
            return
        self.accept()

    def _prefill(self, daten: dict):
        if daten.get("mitarbeiter"):
            idx = self._ma_combo.findText(daten["mitarbeiter"])
            if idx >= 0:
                self._ma_combo.setCurrentIndex(idx)
            else:
                self._ma_combo.setCurrentText(daten["mitarbeiter"])
        if daten.get("schulungsart"):
            idx = self._schulungsart.findText(daten["schulungsart"])
            if idx >= 0:
                self._schulungsart.setCurrentIndex(idx)
            else:
                self._schulungsart.setCurrentText(daten["schulungsart"])
        if daten.get("datum"):
            parts = daten["datum"].split(".")
            if len(parts) == 3:
                self._datum.setDate(QDate(int(parts[2]), int(parts[1]), int(parts[0])))
        if daten.get("gueltig_bis"):
            parts = daten["gueltig_bis"].split(".")
            if len(parts) == 3:
                self._gueltig_bis.setDate(QDate(int(parts[2]), int(parts[1]), int(parts[0])))
        if daten.get("status"):
            idx = self._status.findText(daten["status"])
            if idx >= 0:
                self._status.setCurrentIndex(idx)
        if daten.get("bemerkung"):
            self._bemerkung.setPlainText(daten["bemerkung"])
        if daten.get("aufgenommen_von"):
            self._aufgenommen_von.setText(daten["aufgenommen_von"])

    def get_daten(self) -> dict:
        gueltig_bis = self._gueltig_bis.date()
        gueltig_bis_str = (
            gueltig_bis.toString("dd.MM.yyyy")
            if gueltig_bis > QDate(2000, 1, 1)
            else ""
        )
        return {
            "mitarbeiter":     self._ma_combo.currentText().strip(),
            "schulungsart":    self._schulungsart.currentText().strip(),
            "datum":           self._datum.date().toString("dd.MM.yyyy"),
            "gueltig_bis":     gueltig_bis_str,
            "status":          self._status.currentText(),
            "bemerkung":       self._bemerkung.toPlainText().strip(),
            "aufgenommen_von": self._aufgenommen_von.text().strip(),
        }


# ══════════════════════════════════════════════════════════════════════════════
#  Excel-Export Hilfsfunktionen
# ══════════════════════════════════════════════════════════════════════════════

_EXCEL_STANDARD_DIR = (
    "C:\\Users\\DRKairport\\OneDrive - Deutsches Rotes Kreuz - Kreisverband Köln e.V\\"
    "Dateien von Erste-Hilfe-Station-Flughafen - DRK Köln e.V_ - !Gemeinsam.26\\"
    "Nesk\\Nesk3\\Daten\\Spät\\Monatsliste"
)
_EXCEL_AUTO_DIR = os.path.join(_EXCEL_STANDARD_DIR, "Auto Liste")


def _verspaetungen_als_excel_speichern(eintraege: list[dict], pfad: str) -> None:
    """Speichert eine Liste von Verspätungs-Einträgen als Excel-Datei."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Verspätungs-Protokoll"

    # ── Kopfzeile ────────────────────────────────────────────────────────────
    header_font  = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    header_fill  = PatternFill("solid", fgColor="1565A8")
    center_align = Alignment(horizontal="center", vertical="center", wrap_text=False)
    left_align   = Alignment(horizontal="left",   vertical="center")
    thin_border  = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    spalten = [
        ("Datum",          14),
        ("Mitarbeiter",    28),
        ("Dienst",         10),
        ("Dienstbeginn",   14),
        ("Dienstantritt",  15),
        ("Verspätung",     14),
        ("Aufgenommen von", 20),
        ("Begründung",     40),
        ("ID",              8),
    ]
    for col_idx, (titel, breite) in enumerate(spalten, start=1):
        cell = ws.cell(row=1, column=col_idx, value=titel)
        cell.font   = header_font
        cell.fill   = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        ws.column_dimensions[get_column_letter(col_idx)].width = breite

    ws.row_dimensions[1].height = 22

    # ── Datum-Parser für echte Excel-Datumswerte (sortierbar) ──────────────────
    import re as _re_versp; from datetime import date as _excel_d
    def _d(s):
        if not s: return s
        mv = _re_versp.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", str(s).strip())
        if mv:
            try: return _excel_d(int(mv.group(3)), int(mv.group(2)), int(mv.group(1)))
            except ValueError: pass
        return s

    # ── Datenzeilen ──────────────────────────────────────────────────────────
    fill_gelb  = PatternFill("solid", fgColor="FFF3CD")
    fill_gruen = PatternFill("solid", fgColor="D4EDDA")
    fill_white = PatternFill("solid", fgColor="FFFFFF")
    fill_alt   = PatternFill("solid", fgColor="F5F5F5")

    for row_idx, e in enumerate(eintraege, start=2):
        vmin = e.get("verspaetung_min") or 0
        if vmin > 0:
            versp_text = f"{vmin} Min. zu spät"
            row_fill   = fill_gelb
        elif vmin < 0:
            versp_text = f"{abs(vmin)} Min. früh"
            row_fill   = fill_gruen
        else:
            versp_text = "Pünktlich"
            row_fill   = fill_gruen

        zeile = [
            _d(e.get("datum", "")),
            e.get("mitarbeiter", ""),
            e.get("dienst", ""),
            e.get("dienstbeginn", ""),
            e.get("dienstantritt", ""),
            versp_text,
            e.get("aufgenommen_von", "") or "",
            e.get("begruendung", "") or "",
            e.get("id", ""),
        ]
        alt_fill = fill_alt if row_idx % 2 == 0 else fill_white
        for col_idx, wert in enumerate(zeile, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=wert)
            if col_idx == 1 and isinstance(wert, _excel_d):
                cell.number_format = "DD.MM.YYYY"
            cell.border    = thin_border
            cell.alignment = center_align if col_idx in (1, 3, 4, 5, 6, 9) else left_align
            # Verspätungsspalte bekommt eigene Farbe, Rest Zebrastreifen
            if col_idx == 6:
                cell.fill = row_fill
            else:
                cell.fill = alt_fill

        ws.row_dimensions[row_idx].height = 17

    # ── Auto-Filter aktivieren ───────────────────────────────────────────────
    ws.auto_filter.ref = f"A1:{get_column_letter(len(spalten))}1"

    # ── Statistik-Blatt ───────────────────────────────────────────────────────
    from collections import defaultdict, Counter
    from datetime import datetime as _dt

    def _parse_datum(d):
        try:
            return _dt.strptime(d, "%d.%m.%Y")
        except ValueError:
            return None

    nur_verspaetet = [e for e in eintraege if (e.get("verspaetung_min") or 0) > 0]

    gruppen: dict[str, list] = defaultdict(list)
    for e in nur_verspaetet:
        gruppen[e.get("mitarbeiter", "Unbekannt")].append(e)

    stat_zeilen = []
    for ma, eintr in gruppen.items():
        minuten = [e.get("verspaetung_min") or 0 for e in eintr if (e.get("verspaetung_min") or 0) > 0]
        if not minuten:
            continue
        avg = round(sum(minuten) / len(minuten), 1)
        dienste = Counter(e.get("dienst", "") for e in eintr)
        haeufigster = dienste.most_common(1)[0][0] if dienste else "—"
        daten = sorted(
            [p for e in eintr if (p := _parse_datum(e.get("datum", "")))],
            reverse=True,
        )
        letztes = daten[0].strftime("%d.%m.%Y") if daten else "—"
        stat_zeilen.append((ma, len(minuten), avg, min(minuten), max(minuten), haeufigster, letztes))
    stat_zeilen.sort(key=lambda x: x[1], reverse=True)

    alle_min = [e.get("verspaetung_min") or 0 for e in nur_verspaetet]

    ws2 = wb.create_sheet("Statistik")

    # KPI-Überschrift
    kpi_titel_fill = PatternFill("solid", fgColor="1565A8")
    kpi_titel_font = Font(name="Calibri", bold=True, color="FFFFFF", size=12)
    ws2.merge_cells("A1:B1")
    ws2["A1"] = "Kennzahlen"
    ws2["A1"].font = kpi_titel_font
    ws2["A1"].fill = kpi_titel_fill
    ws2["A1"].alignment = center_align

    kpi_label_font = Font(name="Calibri", bold=True, size=11)
    kpi_val_font   = Font(name="Calibri", size=11)
    kpi_fill       = PatternFill("solid", fgColor="E3F2FD")
    kpi_daten = [
        ("Verspätungen gesamt",   len(alle_min)),
        ("Betroffene Mitarbeiter", len(gruppen)),
        ("Ø Minuten",              round(sum(alle_min) / len(alle_min), 1) if alle_min else 0),
        ("Max. Minuten",           max(alle_min) if alle_min else 0),
    ]
    for row_off, (name, wert) in enumerate(kpi_daten, start=2):
        lbl = ws2.cell(row=row_off, column=1, value=name)
        lbl.font = kpi_label_font
        lbl.fill = kpi_fill
        lbl.border = thin_border
        lbl.alignment = left_align
        val = ws2.cell(row=row_off, column=2, value=wert)
        val.font = kpi_val_font
        val.fill = kpi_fill
        val.border = thin_border
        val.alignment = center_align
    ws2.column_dimensions["A"].width = 26
    ws2.column_dimensions["B"].width = 16

    # Leerzeile
    trenn_row = len(kpi_daten) + 3  # 2 (Start) + len + 1 Leerzeile

    # Statistik-Tabellenkopf
    stat_spalten = [
        ("Mitarbeiter",        28),
        ("Anzahl",             10),
        ("Ø Min.",             10),
        ("Min. Min.",          11),
        ("Max. Min.",          11),
        ("Häufigster Dienst",  18),
        ("Letztes Datum",      15),
    ]
    for col_idx, (titel, breite) in enumerate(stat_spalten, start=1):
        cell = ws2.cell(row=trenn_row, column=col_idx, value=titel)
        cell.font      = header_font
        cell.fill      = header_fill
        cell.alignment = center_align
        cell.border    = thin_border
        ws2.column_dimensions[get_column_letter(col_idx)].width = breite
    ws2.row_dimensions[trenn_row].height = 22

    # Statistik-Datenzeilen
    farbe_hoch   = PatternFill("solid", fgColor="FFF8E1")
    farbe_mittel = PatternFill("solid", fgColor="FFECB3")
    for row_idx, (ma, anz, avg, mn, mx, dienst, letztes) in enumerate(stat_zeilen, start=trenn_row + 1):
        row_farbe = farbe_hoch if anz >= 5 else (farbe_mittel if anz >= 3 else fill_white)
        werte = [ma, anz, avg, mn, mx, dienst, letztes]
        for col_idx, wert in enumerate(werte, start=1):
            cell = ws2.cell(row=row_idx, column=col_idx, value=wert)
            cell.border    = thin_border
            cell.fill      = row_farbe
            cell.alignment = left_align if col_idx in (1, 6) else center_align
        ws2.row_dimensions[row_idx].height = 17

    # Auto-Filter für Statistiktabelle
    if stat_zeilen:
        ws2.auto_filter.ref = (
            f"A{trenn_row}:{get_column_letter(len(stat_spalten))}{trenn_row}"
        )

    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    wb.save(pfad)


def _verspaetungen_als_pdf_speichern(
    eintraege: list[dict], pfad: str, zeitraum_text: str, mitarbeiter_filter: str | None,
) -> None:
    """
    Erstellt ein PDF mit der Verspätungs-Statistik (Kennzahlen + Übersicht je Mitarbeiter)
    sowie allen Einzelvorfällen. Zu Vorfällen mit angehängten Screenshots werden
    diese direkt darunter eingefügt.
    """
    from collections import defaultdict, Counter
    from datetime import datetime as _dt
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.utils import ImageReader
    from reportlab.platypus import (
        SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer,
        Image as RLImage, PageBreak, HRFlowable,
    )
    from functions.verspaetung_db import screenshots_laden

    def _parse_datum(d):
        try:
            return _dt.strptime(d, "%d.%m.%Y")
        except ValueError:
            return None

    nur_verspaetet = [e for e in eintraege if (e.get("verspaetung_min") or 0) > 0]

    gruppen: dict[str, list] = defaultdict(list)
    for e in nur_verspaetet:
        gruppen[e.get("mitarbeiter", "Unbekannt")].append(e)

    stat_zeilen = []
    for ma, eintr in gruppen.items():
        minuten = [e.get("verspaetung_min") or 0 for e in eintr if (e.get("verspaetung_min") or 0) > 0]
        if not minuten:
            continue
        avg = round(sum(minuten) / len(minuten), 1)
        dienste = Counter(e.get("dienst", "") for e in eintr)
        haeufigster = dienste.most_common(1)[0][0] if dienste else "—"
        daten = sorted(
            [p for e in eintr if (p := _parse_datum(e.get("datum", "")))],
            reverse=True,
        )
        letztes = daten[0].strftime("%d.%m.%Y") if daten else "—"
        stat_zeilen.append((ma, len(minuten), avg, min(minuten), max(minuten), haeufigster, letztes))
    stat_zeilen.sort(key=lambda x: x[1], reverse=True)

    alle_min = [e.get("verspaetung_min") or 0 for e in nur_verspaetet]

    styles = getSampleStyleSheet()
    titel_style = ParagraphStyle(
        "Titel", parent=styles["Title"], textColor=colors.HexColor("#1565a8"), fontSize=18,
    )
    unter_style = ParagraphStyle(
        "Unter", parent=styles["Normal"], textColor=colors.HexColor("#555555"), fontSize=10,
    )
    abschnitt_style = ParagraphStyle(
        "Abschnitt", parent=styles["Heading2"], textColor=colors.HexColor("#1565a8"), fontSize=13,
        spaceBefore=14, spaceAfter=6,
    )
    vorfall_style = ParagraphStyle(
        "Vorfall", parent=styles["Heading3"], textColor=colors.HexColor("#154360"), fontSize=11,
        spaceBefore=10, spaceAfter=2,
    )
    normal_style = styles["Normal"]

    story = []
    story.append(Paragraph("Verspätungs-Statistik", titel_style))
    ma_text = f" &nbsp;·&nbsp; Mitarbeiter: {mitarbeiter_filter}" if mitarbeiter_filter else ""
    story.append(Paragraph(f"Zeitraum: {zeitraum_text}{ma_text}", unter_style))
    story.append(Spacer(1, 0.4 * cm))

    # ── Kennzahlen ────────────────────────────────────────────────────────────
    kpi_daten = [
        ["Verspätungen gesamt", "Betroffene Mitarbeiter", "Ø Minuten", "Max. Minuten"],
        [
            str(len(alle_min)),
            str(len(gruppen)),
            str(round(sum(alle_min) / len(alle_min), 1)) if alle_min else "—",
            str(max(alle_min)) if alle_min else "—",
        ],
    ]
    kpi_table = Table(kpi_daten, colWidths=[4.3 * cm] * 4)
    kpi_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565a8")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#e3f2fd")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(kpi_table)

    # ── Statistik je Mitarbeiter ──────────────────────────────────────────────
    story.append(Paragraph("Übersicht je Mitarbeiter", abschnitt_style))
    if stat_zeilen:
        header = ["Mitarbeiter", "Anzahl", "Ø Min.", "Min.", "Max.", "Häufigster Dienst", "Letztes Datum"]
        rows = [header] + [
            [ma, str(anz), str(avg), str(mn), str(mx), dienst, letztes]
            for ma, anz, avg, mn, mx, dienst, letztes in stat_zeilen
        ]
        col_widths = [4.2 * cm, 1.8 * cm, 1.8 * cm, 1.6 * cm, 1.6 * cm, 3.2 * cm, 2.6 * cm]
        stat_table = Table(rows, colWidths=col_widths, repeatRows=1)
        stil = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1565a8")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cccccc")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]
        for i, (_ma, anz, *_rest) in enumerate(stat_zeilen, start=1):
            farbe = "#fff8e1" if anz >= 5 else ("#ffecb3" if anz >= 3 else "#f9f9f9")
            stil.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor(farbe)))
        stat_table.setStyle(TableStyle(stil))
        story.append(stat_table)
    else:
        story.append(Paragraph("Keine Verspätungen im gewählten Zeitraum.", normal_style))

    # ── Einzelvorfälle ────────────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("Einzelvorfälle", abschnitt_style))

    vorfaelle_sortiert = sorted(
        eintraege,
        key=lambda e: (_parse_datum(e.get("datum", "")) or _dt.min),
        reverse=True,
    )

    max_bild_breite = 14 * cm
    max_bild_hoehe = 9 * cm

    if not vorfaelle_sortiert:
        story.append(Paragraph("Keine Einträge im gewählten Zeitraum.", normal_style))

    for e in vorfaelle_sortiert:
        vmin = e.get("verspaetung_min") or 0
        versp_text = f"{vmin} Min. zu spät" if vmin > 0 else ("Pünktlich" if vmin == 0 else f"{abs(vmin)} Min. früh")

        story.append(Paragraph(
            f"{e.get('mitarbeiter', '')} — {e.get('datum', '')} ({e.get('dienst', '')})",
            vorfall_style,
        ))
        detail_rows = [
            ["Dienstbeginn", e.get("dienstbeginn", ""), "Dienstantritt", e.get("dienstantritt", "")],
            ["Verspätung", versp_text, "Aufgenommen von", e.get("aufgenommen_von", "") or "—"],
        ]
        detail_table = Table(detail_rows, colWidths=[2.8 * cm, 4.2 * cm, 3.2 * cm, 4.8 * cm])
        detail_table.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#dddddd")),
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fafafa")),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(detail_table)

        begruendung = (e.get("begruendung") or "").strip()
        if begruendung:
            story.append(Paragraph(f"<b>Begründung:</b> {begruendung}", normal_style))

        # ── Angehängte Screenshots einbetten ────────────────────────────────
        vorfall_id = e.get("id")
        screenshots = screenshots_laden(vorfall_id) if vorfall_id else []
        for s in screenshots:
            bild_pfad = s.get("dateipfad", "")
            if not bild_pfad or not os.path.isfile(bild_pfad):
                continue
            try:
                ir = ImageReader(bild_pfad)
                iw, ih = ir.getSize()
                scale = min(max_bild_breite / iw, max_bild_hoehe / ih, 1.0)
                story.append(Spacer(1, 0.15 * cm))
                story.append(RLImage(bild_pfad, width=iw * scale, height=ih * scale))
            except Exception:
                continue

        story.append(Spacer(1, 0.2 * cm))
        story.append(HRFlowable(width="100%", color=colors.HexColor("#dddddd"), thickness=0.5))
        story.append(Spacer(1, 0.15 * cm))

    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    doc = SimpleDocTemplate(
        pfad, pagesize=A4,
        leftMargin=1.5 * cm, rightMargin=1.5 * cm, topMargin=1.5 * cm, bottomMargin=1.5 * cm,
    )
    doc.build(story)


# ══════════════════════════════════════════════════════════════════════════════
#  Namens-Ähnlichkeits-Prüfung für Statistik
# ══════════════════════════════════════════════════════════════════════════════

def _pruefe_aehnliche_namen(eintraege: list[dict], schwellwert: float = 0.82) -> list[tuple]:
    """
    Vergleicht alle Mitarbeiter-Namen miteinander und gibt Paare zurück,
    die sich sehr ähnlich sind (mögliche Tippfehler / Duplikate).
    Rückgabe: [(name_a, name_b, ähnlichkeit), ...]
    """
    import difflib
    namen = sorted({e.get("mitarbeiter", "").strip() for e in eintraege if e.get("mitarbeiter", "").strip()})
    paare = []
    for i, a in enumerate(namen):
        for b in namen[i + 1:]:
            ratio = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
            if ratio >= schwellwert:
                paare.append((a, b, round(ratio * 100)))
    return paare


class _AehnlicheNamenDialog(QDialog):
    """
    Zeigt ähnliche Namenspaare und lässt den Nutzer auswählen,
    ob Namen zusammengeführt werden sollen. Gibt ein Namens-Mapping zurück.
    """

    def __init__(self, paare: list[tuple], parent=None):
        super().__init__(parent)
        self.setWindowTitle("⚠️  Ähnliche Namen gefunden")
        self.setMinimumWidth(600)
        self.setMinimumHeight(300)
        self._paare  = paare
        self._combos: list[QComboBox] = []
        self._build_ui()

    def _build_ui(self):
        v = QVBoxLayout(self)
        v.setSpacing(10)
        v.setContentsMargins(18, 16, 18, 14)

        titel = QLabel("⚠️  Mögliche Duplikate in der Statistik")
        titel.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        titel.setStyleSheet("color:#b71c1c;")
        v.addWidget(titel)

        hinweis = QLabel(
            "Folgende Namen ähneln sich stark und könnten dieselbe Person sein.\n"
            "Bitte für jedes Paar festlegen, ob sie zusammengeführt werden sollen:"
        )
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet("color:#444; font-size:11px;")
        v.addWidget(hinweis)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setMaximumHeight(320)
        inner = QWidget()
        grid = QGridLayout(inner)
        grid.setSpacing(8)
        grid.setContentsMargins(4, 4, 4, 4)

        # Kopfzeile
        for col, txt in enumerate(["Name A", "Name B", "Ähnlichkeit", "Zusammenführen als"]):
            lbl = QLabel(txt)
            lbl.setFont(QFont("Arial", 10, QFont.Weight.Bold))
            lbl.setStyleSheet("color:#1565c0;")
            grid.addWidget(lbl, 0, col)

        for row, (a, b, pct) in enumerate(self._paare, start=1):
            grid.addWidget(QLabel(a), row, 0)
            grid.addWidget(QLabel(b), row, 1)
            pct_lbl = QLabel(f"{pct} %")
            pct_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            grid.addWidget(pct_lbl, row, 2)

            cb = QComboBox()
            cb.addItems(["— Getrennt lassen —", f"→ {a}", f"→ {b}"])
            cb.setProperty("paar_idx", row - 1)
            grid.addWidget(cb, row, 3)
            self._combos.append(cb)

        scroll.setWidget(inner)
        v.addWidget(scroll)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)
        btn_ok = QPushButton("✅  Weiter")
        btn_ok.setStyleSheet(
            "QPushButton{background:#2e7d32;color:white;border-radius:4px;"
            "padding:6px 18px;font-weight:bold;}"
            "QPushButton:hover{background:#1b5e20;}"
        )
        btn_ok.clicked.connect(self.accept)
        btn_ab = QPushButton("Abbrechen")
        btn_ab.setStyleSheet(
            "QPushButton{background:#546e7a;color:white;border-radius:4px;"
            "padding:6px 14px;}"
            "QPushButton:hover{background:#455a64;}"
        )
        btn_ab.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(btn_ok)
        btn_row.addWidget(btn_ab)
        v.addLayout(btn_row)

    def get_name_mapping(self) -> dict[str, str]:
        """Gibt {alter_name: neuer_name} zurück für alle Zusammenführungs-Entscheidungen."""
        mapping: dict[str, str] = {}
        for idx, cb in enumerate(self._combos):
            auswahl = cb.currentIndex()
            if auswahl == 0:
                continue  # getrennt lassen
            a, b, _ = self._paare[idx]
            if auswahl == 1:
                mapping[b] = a   # b → a
            else:
                mapping[a] = b   # a → b
        return mapping


def _wende_name_mapping_an(eintraege: list[dict], mapping: dict[str, str]) -> list[dict]:
    """Ersetzt Mitarbeiter-Namen in den Einträgen entsprechend dem Mapping."""
    if not mapping:
        return eintraege
    result = []
    for e in eintraege:
        ma = e.get("mitarbeiter", "")
        if ma in mapping:
            e = dict(e)
            e["mitarbeiter"] = mapping[ma]
        result.append(e)
    return result


# ══════════════════════════════════════════════════════════════════════════════
#  Excel-Export-Dialog
# ══════════════════════════════════════════════════════════════════════════════

class _VerspaetungExportDialog(QDialog):
    """Dialog zur Auswahl des Datumsbereichs und Speicherpfads für den Excel-Export."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📊 Excel-Export – Verspätungs-Protokoll")
        self.setMinimumWidth(480)
        from datetime import datetime as _dt
        heute = _dt.today()
        # Standard: aktueller Monat
        self._von  = _dt(heute.year, heute.month, 1)
        self._bis  = heute
        self._pfad = ""
        self._build_ui()

    def _build_ui(self):
        from datetime import datetime as _dt
        vl = QVBoxLayout(self)
        vl.setSpacing(12)
        vl.setContentsMargins(20, 20, 20, 16)

        titel = QLabel("📊 Verspätungs-Protokoll als Excel exportieren")
        titel.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        titel.setStyleSheet("color:#1565a8;")
        vl.addWidget(titel)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        # Datum von
        from PySide6.QtCore import QDate
        self._de_von = QDateEdit()
        self._de_von.setCalendarPopup(True)
        self._de_von.setDisplayFormat("dd.MM.yyyy")
        self._de_von.setDate(QDate(self._von.year, self._von.month, self._von.day))
        self._de_von.setFixedWidth(140)
        form.addRow("Datum von:", self._de_von)

        self._de_bis = QDateEdit()
        self._de_bis.setCalendarPopup(True)
        self._de_bis.setDisplayFormat("dd.MM.yyyy")
        self._de_bis.setDate(QDate(self._bis.year, self._bis.month, self._bis.day))
        self._de_bis.setFixedWidth(140)
        form.addRow("Datum bis:", self._de_bis)

        # Mitarbeiter-Filter (optional: nur ein einzelner Mitarbeiter)
        self._combo_mitarbeiter = QComboBox()
        self._combo_mitarbeiter.setEditable(True)
        self._combo_mitarbeiter.addItem("— Alle Mitarbeiter —")
        try:
            namen = sorted({
                e.get("mitarbeiter", "").strip()
                for e in lade_verspaetungen()
                if e.get("mitarbeiter", "").strip()
            })
        except Exception:
            namen = []
        self._combo_mitarbeiter.addItems(namen)
        self._combo_mitarbeiter.setCurrentIndex(0)
        self._combo_mitarbeiter.currentIndexChanged.connect(self._dateiname_aktualisieren)
        form.addRow("Mitarbeiter:", self._combo_mitarbeiter)

        # Schnellauswahl-Buttons
        schnell_row = QHBoxLayout()
        for label, monate in [("Aktueller Monat", 0), ("Letzter Monat", -1), ("Letztes Quartal", -3)]:
            btn = _btn_light(label)
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda checked, m=monate: self._schnell_setzen(m))
            schnell_row.addWidget(btn)
        schnell_row.addStretch()
        form.addRow("Schnellauswahl:", schnell_row)

        # Speicherpfad
        pfad_row = QHBoxLayout()
        self._pfad_edit = QLineEdit()
        pfad_row.addWidget(self._pfad_edit, 1)
        btn_browse = _btn_light("📂 …")
        btn_browse.setFixedWidth(40)
        btn_browse.clicked.connect(self._pfad_auswaehlen)
        pfad_row.addWidget(btn_browse)
        form.addRow("Speicherpfad:", pfad_row)

        # Datumfelder beobachten → Dateiname automatisch anpassen
        # (nach _pfad_edit-Erstellung verbinden, damit der Slot sofort aufrufbar ist)
        self._de_von.dateChanged.connect(self._dateiname_aktualisieren)
        self._de_bis.dateChanged.connect(self._dateiname_aktualisieren)
        self._dateiname_aktualisieren()  # initialen Dateinamen setzen

        vl.addLayout(form)

        # Trennlinie
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color:#ddd;")
        vl.addWidget(line)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        ok_btn = _btn("📊  Exportieren", "#1d6f42", "#155230")
        ok_btn.clicked.connect(self._accept)
        abbruch_btn = _btn_light("Abbrechen")
        abbruch_btn.clicked.connect(self.reject)
        btn_row.addWidget(ok_btn)
        btn_row.addWidget(abbruch_btn)
        vl.addLayout(btn_row)

    def _schnell_setzen(self, monate_offset: int):
        """Setzt den Datumsbereich auf aktuellen (0) oder vergangene Monate (-n)."""
        from datetime import datetime as _dt
        from PySide6.QtCore import QDate
        heute = _dt.today()
        monat = heute.month + monate_offset
        jahr  = heute.year
        while monat < 1:
            monat += 12
            jahr  -= 1
        while monat > 12:
            monat -= 12
            jahr  += 1
        import calendar
        letzter_tag = calendar.monthrange(jahr, monat)[1]
        if monate_offset == 0:
            von = _dt(jahr, monat, 1)
            bis = heute
        elif monate_offset == -1:
            von = _dt(jahr, monat, 1)
            bis = _dt(jahr, monat, letzter_tag)
        else:
            von = _dt(jahr, monat, 1)
            bis = heute
        # Setzen löst dateChanged → _dateiname_aktualisieren automatisch aus
        self._de_von.setDate(QDate(von.year, von.month, von.day))
        self._de_bis.setDate(QDate(bis.year, bis.month, bis.day))

    def _ausgewaehlter_mitarbeiter(self) -> str | None:
        """Gibt den gewählten Mitarbeiternamen zurück, oder None bei 'Alle Mitarbeiter'."""
        text = self._combo_mitarbeiter.currentText().strip()
        if not text or text == "— Alle Mitarbeiter —":
            return None
        return text

    def _dateiname_aktualisieren(self):
        """Setzt den Dateinamen automatisch auf den gewählten Zeitraum (+ Mitarbeiter)."""
        verzeichnis = os.path.dirname(self._pfad_edit.text()) or _EXCEL_STANDARD_DIR
        von_q = self._de_von.date()
        bis_q = self._de_bis.date()
        von_str = f"{von_q.year():04d}-{von_q.month():02d}-{von_q.day():02d}"
        bis_str = f"{bis_q.year():04d}-{bis_q.month():02d}-{bis_q.day():02d}"
        ma = self._ausgewaehlter_mitarbeiter()
        ma_suffix = f"_{ma.replace(' ', '_').replace(',', '')}" if ma else ""
        if von_str == bis_str:
            datei_name = f"Verspaetungen{ma_suffix}_{von_str}.xlsx"
        else:
            datei_name = f"Verspaetungen{ma_suffix}_{von_str}_bis_{bis_str}.xlsx"
        self._pfad_edit.setText(os.path.join(verzeichnis, datei_name))

    def _pfad_auswaehlen(self):
        from PySide6.QtWidgets import QFileDialog
        pfad, _ = QFileDialog.getSaveFileName(
            self, "Excel speichern unter",
            self._pfad_edit.text() or _EXCEL_STANDARD_DIR,
            "Excel-Datei (*.xlsx)",
        )
        if pfad:
            self._pfad_edit.setText(pfad)

    def _accept(self):
        from datetime import datetime as _dt
        von_q = self._de_von.date()
        bis_q = self._de_bis.date()
        self._von  = _dt(von_q.year(), von_q.month(), von_q.day())
        self._bis  = _dt(bis_q.year(), bis_q.month(), bis_q.day(), 23, 59, 59)
        # Dateiname nochmals auf aktuellen Zeitraum setzen (falls Nutzer ihn nicht manuell geändert hat)
        self._dateiname_aktualisieren()
        self._pfad = self._pfad_edit.text().strip()
        if not self._pfad:
            QMessageBox.warning(self, "Kein Pfad", "Bitte einen Speicherpfad angeben.")
            return
        if not self._pfad.lower().endswith(".xlsx"):
            self._pfad += ".xlsx"
            self._pfad_edit.setText(self._pfad)
        if self._von > self._bis:
            QMessageBox.warning(self, "Ungültiger Zeitraum", "Das Von-Datum darf nicht nach dem Bis-Datum liegen.")
            return
        self._mitarbeiter = self._ausgewaehlter_mitarbeiter()
        self.accept()

    def get_werte(self):
        """Gibt (datum_von, datum_bis, pfad, mitarbeiter) zurück. mitarbeiter ist None für 'Alle'."""
        return self._von, self._bis, self._pfad, self._mitarbeiter


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog: Screenshots zu einem einzelnen Verspätungs-Vorfall verwalten
# ══════════════════════════════════════════════════════════════════════════════

class _ScreenshotsDialog(QDialog):
    """Zeigt/verwaltet Screenshots, die an einen Vorfall ODER an einen Mitarbeiter angehängt sind.

    Die Datenzugriffe werden per Callable übergeben, damit derselbe Dialog sowohl für
    Verspätungs-Vorfälle als auch für allgemeine Mitarbeiter-Screenshots genutzt werden kann.
    """

    _BILD_FILTER = "Bilder (*.png *.jpg *.jpeg *.bmp *.webp)"

    def __init__(self, titel: str, lade_fn, pfad_fn, registrieren_fn, loeschen_fn, parent=None):
        super().__init__(parent)
        self._lade_fn = lade_fn
        self._pfad_fn = pfad_fn
        self._registrieren_fn = registrieren_fn
        self._loeschen_fn = loeschen_fn
        self.setWindowTitle(f"📷  Screenshots – {titel}")
        self.setMinimumSize(600, 440)
        self._build_ui()
        self._lade()

    def _build_ui(self):
        vl = QVBoxLayout(self)
        vl.setSpacing(10)
        vl.setContentsMargins(16, 16, 16, 12)

        hinweis = QLabel(
            "💡 Screenshot direkt aus der Zwischenablage einfügen (z. B. nach "
            "<b>Windows-Taste + Umschalt + S</b>) oder eine Bilddatei auswählen."
        )
        hinweis.setWordWrap(True)
        hinweis.setStyleSheet("color:#555;font-size:11px;")
        vl.addWidget(hinweis)

        self._liste = QListWidget()
        self._liste.setViewMode(QListWidget.ViewMode.IconMode)
        self._liste.setIconSize(QSize(160, 120))
        self._liste.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._liste.setSpacing(10)
        self._liste.setStyleSheet("QListWidget{border:1px solid #ddd;background:#fafafa;}")
        self._liste.itemDoubleClicked.connect(self._oeffnen)
        vl.addWidget(self._liste, 1)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        btn_clip = _btn("📋  Aus Zwischenablage einfügen", "#1d6f42", "#155230")
        btn_clip.clicked.connect(self._aus_zwischenablage)
        btn_row.addWidget(btn_clip)

        btn_datei = _btn_light("📎  Datei auswählen")
        btn_datei.clicked.connect(self._datei_hinzufuegen)
        btn_row.addWidget(btn_datei)

        btn_row.addStretch()

        btn_oeffnen = _btn_light("👁  Öffnen")
        btn_oeffnen.clicked.connect(self._oeffnen)
        btn_row.addWidget(btn_oeffnen)

        btn_loeschen = _btn_light("🗑  Entfernen")
        btn_loeschen.setStyleSheet(
            "QPushButton{background:#eee;color:#333;border:none;"
            "border-radius:4px;padding:4px 14px;font-size:12px;}"
            "QPushButton:hover{background:#ffcccc;color:#a00;}"
        )
        btn_loeschen.clicked.connect(self._entfernen)
        btn_row.addWidget(btn_loeschen)

        vl.addLayout(btn_row)

        schliessen_row = QHBoxLayout()
        schliessen_row.addStretch()
        schliessen = _btn("Schließen", FIORI_BLUE)
        schliessen.clicked.connect(self.accept)
        schliessen_row.addWidget(schliessen)
        vl.addLayout(schliessen_row)

    def _lade(self):
        self._liste.clear()
        for s in self._lade_fn():
            pfad = s.get("dateipfad", "")
            item = QListWidgetItem(os.path.basename(pfad))
            if pfad and os.path.isfile(pfad):
                pix = QPixmap(pfad)
                if not pix.isNull():
                    item.setIcon(QIcon(pix.scaled(
                        160, 120, Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )))
            else:
                item.setText(f"{os.path.basename(pfad)}\n(Datei fehlt)")
            item.setData(Qt.ItemDataRole.UserRole, s["id"])
            item.setData(Qt.ItemDataRole.UserRole + 1, pfad)
            self._liste.addItem(item)

    def hat_screenshots(self) -> bool:
        return self._liste.count() > 0

    def _datei_hinzufuegen(self):
        pfade, _ = QFileDialog.getOpenFileNames(
            self, "Screenshot(s) auswählen", "", self._BILD_FILTER
        )
        if not pfade:
            return
        import shutil
        for quelle in pfade:
            try:
                ext = os.path.splitext(quelle)[1] or ".png"
                ziel = self._pfad_fn(ext)
                shutil.copy2(quelle, str(ziel))
                self._registrieren_fn(str(ziel))
            except Exception as exc:
                QMessageBox.warning(self, "Fehler", f"Screenshot konnte nicht angehängt werden:\n{exc}")
        self._lade()

    def _aus_zwischenablage(self):
        from PySide6.QtWidgets import QApplication
        img = QApplication.clipboard().image()
        if img.isNull():
            QMessageBox.information(
                self, "Zwischenablage leer",
                "Es befindet sich kein Bild in der Zwischenablage.\n\n"
                "Erstelle zuerst einen Screenshot, z. B. mit\n"
                "Windows-Taste + Umschalt + S.",
            )
            return
        try:
            ziel = self._pfad_fn(".png")
            if not img.save(str(ziel)):
                raise RuntimeError("Bild konnte nicht gespeichert werden.")
            self._registrieren_fn(str(ziel))
        except Exception as exc:
            QMessageBox.warning(self, "Fehler", f"Screenshot konnte nicht angehängt werden:\n{exc}")
            return
        self._lade()

    def _aktuelles_item(self):
        items = self._liste.selectedItems()
        return items[0] if items else None

    def _oeffnen(self):
        item = self._aktuelles_item()
        if not item:
            QMessageBox.information(self, "Kein Screenshot gewählt", "Bitte zuerst einen Screenshot auswählen.")
            return
        pfad = item.data(Qt.ItemDataRole.UserRole + 1)
        if pfad and os.path.isfile(pfad):
            try:
                os.startfile(pfad)
            except Exception as exc:
                QMessageBox.warning(self, "Fehler", str(exc))
        else:
            QMessageBox.warning(self, "Datei fehlt", "Die Bilddatei wurde nicht gefunden.")

    def _entfernen(self):
        item = self._aktuelles_item()
        if not item:
            QMessageBox.information(self, "Kein Screenshot gewählt", "Bitte zuerst einen Screenshot auswählen.")
            return
        antwort = QMessageBox.question(
            self, "Screenshot entfernen", "Diesen Screenshot wirklich entfernen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort != QMessageBox.StandardButton.Yes:
            return
        try:
            self._loeschen_fn(item.data(Qt.ItemDataRole.UserRole))
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", str(exc))
            return
        self._lade()


# ══════════════════════════════════════════════════════════════════════════════
#  Haupt-Widget
# ══════════════════════════════════════════════════════════════════════════════

class MitarbeiterDokumenteWidget(QWidget):
    """
    Haupt-Widget für den Mitarbeiter-Dokumente-Bereich.
    Links: Kategorieliste
    Rechts: Dateiliste der gewählten Kategorie + Aktions-Buttons
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._akt_kategorie: str = KATEGORIEN[0]
        self._dokumente: dict[str, list[dict]] = {}
        self._db_eintraege: list[dict] = []
        self._build_ui()
        self.refresh()

    # ── UI aufbauen ───────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── Titelleiste ────────────────────────────────────────────────────────
        header = QFrame()
        header.setFixedHeight(52)
        header.setStyleSheet(f"background:{FIORI_BLUE}; border:none;")
        hl = QHBoxLayout(header)
        hl.setContentsMargins(20, 0, 20, 0)
        lbl = QLabel("👥  Mitarbeiter-Dokumente")
        lbl.setFont(QFont("Arial", 16, QFont.Weight.Bold))
        lbl.setStyleSheet("color:white; background:transparent;")
        hl.addWidget(lbl)
        hl.addStretch()

        btn_ordner = QPushButton("📂 Ordner öffnen")
        btn_ordner.setFixedHeight(30)
        btn_ordner.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ordner.setToolTip("Mitarbeiterdokumente-Ordner im Explorer öffnen")
        btn_ordner.setStyleSheet(
            "QPushButton{background:rgba(255,255,255,38);color:white;"
            "border:1px solid rgba(255,255,255,77);border-radius:4px;padding:4px 10px;}"
            "QPushButton:hover{background:rgba(255,255,255,64);}"
        )
        btn_ordner.clicked.connect(self._ordner_oeffnen)
        hl.addWidget(btn_ordner)

        btn_refresh = QPushButton("🔄")
        btn_refresh.setFixedSize(30, 30)
        btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_refresh.setToolTip("Dateiliste aktualisieren")
        btn_refresh.setStyleSheet(
            "QPushButton{background:rgba(255,255,255,38);color:white;"
            "border:1px solid rgba(255,255,255,77);border-radius:4px;}"
            "QPushButton:hover{background:rgba(255,255,255,64);}"
        )
        btn_refresh.clicked.connect(self.refresh)
        hl.addWidget(btn_refresh)
        layout.addWidget(header)

        # ── Splitter (Links + Rechts) ──────────────────────────────────────────
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setStyleSheet("QSplitter::handle { background:#ddd; width:1px; }")
        layout.addWidget(splitter, 1)

        splitter.addWidget(self._build_sidebar())
        splitter.addWidget(self._build_hauptbereich())
        splitter.setSizes([220, 800])

    def _build_sidebar(self) -> QWidget:
        """Linke Spalte: Kategorie-Liste."""
        w = QWidget()
        w.setMinimumWidth(180)
        w.setMaximumWidth(280)
        w.setStyleSheet("background:#f0f2f5;")
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        lbl = QLabel("  Kategorien")
        lbl.setFixedHeight(36)
        lbl.setStyleSheet(
            "background:#e0e4ea; color:#444; font-weight:bold; "
            "font-size:12px; padding-left:12px;"
        )
        layout.addWidget(lbl)

        self._kat_list = QListWidget()
        self._kat_list.setStyleSheet("""
            QListWidget {
                background:#f0f2f5;
                border: none;
                font-size: 13px;
            }
            QListWidget::item {
                padding: 10px 14px;
                border-bottom: 1px solid #e0e0e0;
                color: #333;
            }
            QListWidget::item:selected {
                background: #1565a8;
                color: white;
                font-weight: bold;
            }
            QListWidget::item:hover:!selected {
                background: #dce8f8;
            }
        """)
        for kat in KATEGORIEN:
            self._kat_list.addItem(f"●  {kat}")
        # Trennlinie
        _sep = QListWidgetItem("─" * 24)
        _sep.setFlags(Qt.ItemFlag.NoItemFlags)
        from PySide6.QtGui import QColor
        _sep.setForeground(QColor("#bbb"))
        self._kat_list.addItem(_sep)
        self._kat_list.addItem("🦺  PSA")
        self._kat_list.addItem("🖨️  Ausdrucke")
        self._kat_list.addItem("📋  Laufzettel")
        self._kat_list.setCurrentRow(0)
        self._kat_list.currentRowChanged.connect(self._kategorie_gewaehlt)
        layout.addWidget(self._kat_list, 1)

        # Vorlage-Info
        vorlage_ok = os.path.isfile(VORLAGE_PFAD)
        status_lbl = QLabel(
            "  ✅ Vorlage gefunden" if vorlage_ok else "  ⚠ Vorlage fehlt"
        )
        status_lbl.setFixedHeight(28)
        status_lbl.setStyleSheet(
            f"background:{'#e8f5e9' if vorlage_ok else '#fff3e0'};"
            f"color:{'#2d6a2d' if vorlage_ok else '#7a5000'};"
            "font-size:10px; padding-left:10px;"
        )
        status_lbl.setToolTip(VORLAGE_PFAD)
        layout.addWidget(status_lbl)

        return w

    def _build_hauptbereich(self) -> QWidget:
        """Rechte Spalte: Dateiliste + Aktionsleiste (+ DB-Browser für Stellungnahmen)."""
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(8)

        # Aktions-Buttons (immer sichtbar)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self._btn_neu = _btn("＋  Neues Dokument", FIORI_BLUE)
        self._btn_neu.setToolTip("Neues Dokument mit DRK-Kopf-/Fußzeile aus Vorlage erstellen")
        self._btn_neu.clicked.connect(lambda: self._neues_dokument())
        btn_row.addWidget(self._btn_neu)

        self._btn_stellungnahme = _btn("📝  Stellungnahme", "#107e3e", "#0a5c2e")
        self._btn_stellungnahme.setToolTip("Strukturierte Stellungnahme erstellen (Flug, Beschwerde, nicht mitgeflogen)")
        self._btn_stellungnahme.setVisible(False)
        self._btn_stellungnahme.clicked.connect(self._stellungnahme_erstellen)
        btn_row.addWidget(self._btn_stellungnahme)

        self._btn_web = _btn("🌐  Web-Ansicht", "#5c35cc", "#4a2aa0")
        self._btn_web.setToolTip("Lokale Web-Ansicht der Stellungnahmen-Datenbank im Browser öffnen")
        self._btn_web.setVisible(False)
        self._btn_web.clicked.connect(self._web_ansicht_oeffnen)
        btn_row.addWidget(self._btn_web)

        self._btn_verspaetung = _btn("⏰  Verspätung erfassen", "#b05a00", "#7a3d00")
        self._btn_verspaetung.setToolTip("Neue Meldung über unpünktlichen Dienstantritt erstellen")
        self._btn_verspaetung.setVisible(False)
        self._btn_verspaetung.clicked.connect(self._verspaetung_erfassen)
        btn_row.addWidget(self._btn_verspaetung)

        self._btn_stapelerfassung = _btn("📚  Stapelerfassung", "#5c3d00", "#3d2900")
        self._btn_stapelerfassung.setToolTip(
            "Mehrere Dienstpläne eines Zeitraums einlesen und die Verspätungen "
            "passend zum jeweiligen Datum abarbeiten"
        )
        self._btn_stapelerfassung.setVisible(False)
        self._btn_stapelerfassung.clicked.connect(self._verspaetung_stapelerfassung)
        btn_row.addWidget(self._btn_stapelerfassung)

        self._btn_vergleich = _btn("🔀  Vergleich", "#1565a8", "#0d4c85")
        self._btn_vergleich.setToolTip(
            "Verspätungen zweier Monate je Mitarbeiter vergleichen "
            "(Verbesserung/Verschlechterung, Diagramm, Excel-Export)"
        )
        self._btn_vergleich.setVisible(False)
        self._btn_vergleich.clicked.connect(self._verspaetung_vergleich)
        btn_row.addWidget(self._btn_vergleich)

        self._btn_psa = _btn("🦺  PSA-Verstoß erfassen", "#6a1a1a", "#4a1010")
        self._btn_psa.setToolTip("Neuen PSA-Verstoß erfassen")
        self._btn_psa.setVisible(False)
        self._btn_psa.clicked.connect(self._psa_erfassen)
        btn_row.addWidget(self._btn_psa)

        self._btn_word_druck = _btn("🖨️  Dienstanweisung erstellen", "#1565a8", "#0d47a1")
        self._btn_word_druck.setToolTip("Neue Dienstanweisung als Freitext erstellen – Ausrichtung und Schriftgröße wählbar")
        self._btn_word_druck.setVisible(False)
        self._btn_word_druck.clicked.connect(self._dienstanweisung_word_druck)
        btn_row.addWidget(self._btn_word_druck)

        self._btn_zuep_antrag = _btn("🪪  ZÜP Antrag", "#2e7d32", "#1b5e20")
        self._btn_zuep_antrag.setToolTip("ZÜP-Antragsformular auf koeln-bonn-airport.de öffnen")
        self._btn_zuep_antrag.setVisible(False)
        self._btn_zuep_antrag.clicked.connect(self._zuep_antrag_oeffnen)
        btn_row.addWidget(self._btn_zuep_antrag)

        self._btn_zuep_vorlagen = _btn("📄  Vorlagen", "#00695c", "#004d40")
        self._btn_zuep_vorlagen.setToolTip("ZÜP-Vorlagen (Neuantrag / Verlängerung) öffnen")
        self._btn_zuep_vorlagen.setVisible(False)
        self._btn_zuep_vorlagen.clicked.connect(self._zuep_vorlagen_dialog)
        btn_row.addWidget(self._btn_zuep_vorlagen)

        self._btn_laufzettel = _btn("📋  Laufzettel erstellen", "#5c35cc", "#4a2aa0")
        self._btn_laufzettel.setToolTip("Laufzettel (Onboarding-Checkliste) als Word-Dokument erstellen")
        self._btn_laufzettel.setVisible(False)
        self._btn_laufzettel.clicked.connect(self._laufzettel_dialog_oeffnen)
        btn_row.addWidget(self._btn_laufzettel)

        btn_row.addStretch()
        outer.addLayout(btn_row)

        # Kategorie-Titel
        self._kat_label = QLabel()
        self._kat_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self._kat_label.setStyleSheet(f"color:{FIORI_TEXT}; padding:4px 0;")
        outer.addWidget(self._kat_label)

        # ── QTabWidget: Tab 0 = Dateien, Tab 1 = Datenbank ───────────────────
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(True)
        self._tabs.setStyleSheet("""
            QTabBar::tab {
                padding: 10px 16px;
                font-size: 12px;
                min-width: 100px;
                font-family: 'Segoe UI';
                color: #666;
                background: transparent;
                border-bottom: 3px solid transparent;
                margin-right: 4px;
            }
            QTabBar::tab:selected {
                color: #1565a8;
                font-weight: bold;
                border-bottom: 3px solid #1565a8;
            }
            QTabBar::tab:hover:!selected {
                color: #1565a8;
                border-bottom: 3px solid #ccddf5;
            }
        """)
        outer.addWidget(self._tabs, 1)

        # ── TAB 0: Datei-Browser ──────────────────────────────────────────────
        tab_dateien = QWidget()
        tl = QVBoxLayout(tab_dateien)
        tl.setContentsMargins(0, 8, 0, 0)
        tl.setSpacing(6)

        # ── Datei-Filter (nur Stellungnahmen) ─────────────────────────────────
        self._datei_filter_frame = QFrame()
        self._datei_filter_frame.setStyleSheet(
            "QFrame{background:#f0f4ff;border:1px solid #c0ccee;"
            "border-radius:4px;padding:2px;}"
        )
        self._datei_filter_frame.setVisible(False)
        dff = QHBoxLayout(self._datei_filter_frame)
        dff.setContentsMargins(8, 4, 8, 4)
        dff.setSpacing(8)
        dff.addWidget(QLabel("Jahr:"))
        self._datei_combo_jahr = QComboBox()
        self._datei_combo_jahr.setFixedWidth(80)
        self._datei_combo_jahr.currentIndexChanged.connect(self._datei_filter_changed)
        dff.addWidget(self._datei_combo_jahr)
        dff.addWidget(QLabel("Monat:"))
        self._datei_combo_monat = QComboBox()
        self._datei_combo_monat.setFixedWidth(110)
        for i, m in enumerate([
            "Alle","Januar","Februar","März","April","Mai","Juni",
            "Juli","August","September","Oktober","November","Dezember"
        ]):
            self._datei_combo_monat.addItem(m, None if i == 0 else i)
        self._datei_combo_monat.currentIndexChanged.connect(self._datei_filter_changed)
        dff.addWidget(self._datei_combo_monat)
        dff.addStretch()
        tl.addWidget(self._datei_filter_frame)

        # ── Tagesausweis / Anträge-Panel (nur bei Bescheinigungen und Anträge) ─
        self._antraege_panel = QFrame()
        self._antraege_panel.setStyleSheet(
            "QFrame{background:#e8f4fd;border:1px solid #90caf9;"
            "border-radius:6px;padding:4px;}"
        )
        self._antraege_panel.setVisible(False)
        ap_layout = QVBoxLayout(self._antraege_panel)
        ap_layout.setContentsMargins(12, 10, 12, 10)
        ap_layout.setSpacing(8)

        ap_title = QLabel("🪪  Tagesausweis – Schnellzugriff")
        ap_title.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        ap_title.setStyleSheet("color:#0d47a1; border:none; background:transparent;")
        ap_layout.addWidget(ap_title)

        ap_btn_row = QHBoxLayout()
        ap_btn_row.setSpacing(10)

        self._btn_ta_portal = _btn("🌐  Ausweisportal öffnen", "#0078d4", "#005a9e")
        self._btn_ta_portal.setToolTip("Tagesausweis-Portal im Browser öffnen")
        self._btn_ta_portal.clicked.connect(self._tagesausweis_portal_oeffnen)
        ap_btn_row.addWidget(self._btn_ta_portal)

        self._btn_ta_pdf = _btn("📄  Antragsformular öffnen", "#107e3e", "#0a5c2e")
        self._btn_ta_pdf.setToolTip("PDF-Antrag Tagesausweis öffnen")
        self._btn_ta_pdf.clicked.connect(self._tagesausweis_pdf_oeffnen)
        ap_btn_row.addWidget(self._btn_ta_pdf)

        self._btn_ta_mail = _btn("📧  E-Mail an Registration", "#6d1a7a", "#4a1155")
        self._btn_ta_mail.setToolTip("Tagesausweis-Antrag per E-Mail an registration@koeln-bonn-airport.de senden")
        self._btn_ta_mail.clicked.connect(self._tagesausweis_email_senden)
        ap_btn_row.addWidget(self._btn_ta_mail)

        ap_btn_row.addStretch()
        ap_layout.addLayout(ap_btn_row)
        tl.addWidget(self._antraege_panel)

        self._table = QTableWidget()
        self._table.setColumnCount(3)
        self._table.setHorizontalHeaderLabels(["Dateiname", "Zuletzt geändert", "Typ"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setAlternatingRowColors(True)
        self._table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        self._table.verticalHeader().setVisible(False)
        self._table.itemSelectionChanged.connect(self._auswahl_geaendert)
        self._table.itemDoubleClicked.connect(lambda _: self._dokument_oeffnen())
        self._table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._table_kontextmenu)
        tl.addWidget(self._table, 1)

        info = QLabel(
            "💡 <b>Doppelklick</b> öffnet ein Dokument direkt.  "
            "\"<b>Bearbeiten</b>\" ermöglicht Textänderungen im Popup – "
            "das Dokument wird anschließend mit der DRK-Vorlage neu erstellt."
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "background:#e3f2fd; color:#154360; border-radius:4px;"
            "padding:8px 12px; font-size:11px;"
        )
        tl.addWidget(info)
        self._tabs.addTab(tab_dateien, "📂  Dateien")

        # ── TAB 1: Datenbank-Suche ────────────────────────────────────────────
        self._tabs.addTab(self._build_db_browser(), "🔍  Datenbank-Suche")
        self._tabs.setTabVisible(1, False)  # nur bei Stellungnahmen sichtbar

        # ── TAB 2: Verspätungs-Protokoll ──────────────────────────────────────
        self._tabs.addTab(self._build_verspaetungen_tab(), "⏰  Verspätungs-Protokoll")
        self._tabs.setTabVisible(2, False)  # nur bei Verspätung sichtbar

        # ── TAB 3: Verspätungs-Statistik ──────────────────────────────────────
        self._tabs.addTab(self._build_versp_statistik_tab(), "📊  Statistik")
        self._tabs.setTabVisible(3, False)  # nur bei Verspätung sichtbar

        # ── TAB 4: PSA-Protokoll ──────────────────────────────────────────────
        self._tabs.addTab(self._build_psa_tab(), "🦺  PSA-Protokoll")
        self._tabs.setTabVisible(4, False)  # nur bei PSA sichtbar

        # ── TAB 5: Ausdrucke (DokumentBrowser) ───────────────────────────────
        from gui.dokument_browser import DokumentBrowserWidget
        _ausdrucke_path = os.path.join(BASE_DIR, "Daten", "Vordrucke")
        self._ausdrucke_browser = DokumentBrowserWidget(
            "🦺  PSA – Vordrucke", _ausdrucke_path
        )
        self._tabs.addTab(self._ausdrucke_browser, "🦺  PSA")
        self._tabs.setTabVisible(5, False)

        # ── TAB 6: Krankmeldungen (DokumentBrowser) ──────────────────────────
        _krankmeld_path = os.path.join(
            os.path.dirname(os.path.dirname(BASE_DIR)), "03_Krankmeldungen"
        )
        self._krankmeldungen_browser = DokumentBrowserWidget(
            "🖨️  Ausdrucke", _krankmeld_path, allow_subfolders=True
        )
        self._tabs.addTab(self._krankmeldungen_browser, "🖨️  Ausdrucke")
        self._tabs.setTabVisible(6, False)

        # ── TAB 7: Schulungen ─────────────────────────────────────────────────
        self._tabs.addTab(self._build_schulungen_tab(), "🎓  Schulungen")
        self._tabs.setTabVisible(7, False)

        self._tabs.currentChanged.connect(self._on_tab_changed)

        return w

    def _build_db_browser(self) -> QWidget:
        """DB-Browser-Tab: Filter + Ergebnistabelle + Details."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        # ── Filter-Zeile ──────────────────────────────────────────────────────
        filter_frame = QFrame()
        filter_frame.setStyleSheet(
            "QFrame{background:#f8f9fa;border:1px solid #ddd;"
            "border-radius:4px;padding:4px;}"
        )
        fl = QHBoxLayout(filter_frame)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(10)

        fl.addWidget(QLabel("Jahr:"))
        self._db_combo_jahr = QComboBox()
        self._db_combo_jahr.setFixedWidth(80)
        self._db_combo_jahr.addItem("Alle", None)
        self._db_combo_jahr.currentIndexChanged.connect(self._db_filter_changed)
        fl.addWidget(self._db_combo_jahr)

        fl.addWidget(QLabel("Monat:"))
        self._db_combo_monat = QComboBox()
        self._db_combo_monat.setFixedWidth(110)
        _MONATE = [
            "Alle", "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        for i, m in enumerate(_MONATE):
            self._db_combo_monat.addItem(m, None if i == 0 else i)
        self._db_combo_monat.currentIndexChanged.connect(self._db_filter_changed)
        fl.addWidget(self._db_combo_monat)

        fl.addWidget(QLabel("Art:"))
        self._db_combo_art = QComboBox()
        self._db_combo_art.setFixedWidth(160)
        self._db_combo_art.addItem("Alle", None)
        self._db_combo_art.addItem("✈️  Flug-Vorfall",       "flug")
        self._db_combo_art.addItem("🗣️  Passagierbeschwerde", "beschwerde")
        self._db_combo_art.addItem("🚶  Nicht mitgeflogen",  "nicht_mitgeflogen")
        self._db_combo_art.currentIndexChanged.connect(self._db_filter_changed)
        fl.addWidget(self._db_combo_art)

        fl.addWidget(QLabel("Suche:"))
        self._db_suche = QLineEdit()
        self._db_suche.setPlaceholderText("Name, Flugnummer, Sachverhalt …")
        self._db_suche.setMinimumWidth(200)
        self._db_suche.textChanged.connect(self._db_filter_changed)
        fl.addWidget(self._db_suche, 1)

        btn_reset = _btn_light("✖ Zurücksetzen")
        btn_reset.setFixedHeight(28)
        btn_reset.clicked.connect(self._db_filter_reset)
        fl.addWidget(btn_reset)

        layout.addWidget(filter_frame)

        # ── Ergebnis-Tabelle ──────────────────────────────────────────────────
        self._db_table = QTableWidget()
        self._db_table.setColumnCount(7)
        self._db_table.setHorizontalHeaderLabels(
            ["Datum Vorfall", "Mitarbeiter", "Art", "Flugnummer", "Verfasst am", "Erstellt am", "ID"]
        )
        hh = self._db_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self._db_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._db_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._db_table.setAlternatingRowColors(True)
        self._db_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        self._db_table.verticalHeader().setVisible(False)
        self._db_table.itemSelectionChanged.connect(self._db_auswahl_geaendert)
        self._db_table.itemDoubleClicked.connect(lambda _: self._db_dokument_oeffnen())
        self._db_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._db_table.customContextMenuRequested.connect(self._db_kontextmenu)
        layout.addWidget(self._db_table, 1)

        # ── Aktions-Buttons DB ────────────────────────────────────────────────
        db_btn_row = QHBoxLayout()
        db_btn_row.setSpacing(8)

        self._db_btn_oeffnen = _btn("📂  Dokument öffnen", FIORI_BLUE)
        self._db_btn_oeffnen.setEnabled(False)
        self._db_btn_oeffnen.setToolTip("Verknüpftes Word-Dokument öffnen")
        self._db_btn_oeffnen.clicked.connect(self._db_dokument_oeffnen)
        db_btn_row.addWidget(self._db_btn_oeffnen)

        self._db_btn_details = _btn_light("🔎  Details")
        self._db_btn_details.setEnabled(False)
        self._db_btn_details.setToolTip("Alle gespeicherten Felder anzeigen")
        self._db_btn_details.clicked.connect(self._db_details_anzeigen)
        db_btn_row.addWidget(self._db_btn_details)

        self._db_btn_loeschen = _btn_light("🗑  DB-Eintrag löschen")
        self._db_btn_loeschen.setEnabled(False)
        self._db_btn_loeschen.setToolTip(
            "Eintrag aus der Datenbank entfernen (Word-Datei bleibt erhalten)"
        )
        self._db_btn_loeschen.setStyleSheet(
            "QPushButton{background:#eee;color:#333;border:none;"
            "border-radius:4px;padding:4px 14px;font-size:12px;}"
            "QPushButton:hover{background:#ffcccc;color:#a00;}"
            "QPushButton:disabled{background:#f5f5f5;color:#bbb;}"
        )
        self._db_btn_loeschen.clicked.connect(self._db_eintrag_loeschen)
        db_btn_row.addWidget(self._db_btn_loeschen)

        db_btn_row.addStretch()
        self._db_treffer_lbl = QLabel()
        self._db_treffer_lbl.setStyleSheet("color:#666; font-size:11px;")
        db_btn_row.addWidget(self._db_treffer_lbl)

        layout.addLayout(db_btn_row)
        return w

    def _build_verspaetungen_tab(self) -> QWidget:
        """TAB 2: Verspätungs-Protokoll – Filterzeile, Tabelle, Aktionen."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        # ── Filter-Zeile ──────────────────────────────────────────────────────
        filter_frame = QFrame()
        filter_frame.setStyleSheet(
            "QFrame{background:#fff8e1;border:1px solid #ffe082;"
            "border-radius:4px;padding:4px;}"
        )
        fl = QHBoxLayout(filter_frame)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(10)

        fl.addWidget(QLabel("Jahr:"))
        self._versp_combo_jahr = QComboBox()
        self._versp_combo_jahr.setFixedWidth(80)
        self._versp_combo_jahr.addItem("Alle", None)
        self._versp_combo_jahr.currentIndexChanged.connect(self._versp_filter_changed)
        fl.addWidget(self._versp_combo_jahr)

        fl.addWidget(QLabel("Monat:"))
        self._versp_combo_monat = QComboBox()
        self._versp_combo_monat.setFixedWidth(110)
        _MONATE = [
            "Alle", "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]
        for i, m in enumerate(_MONATE):
            self._versp_combo_monat.addItem(m, None if i == 0 else i)
        self._versp_combo_monat.currentIndexChanged.connect(self._versp_filter_changed)
        fl.addWidget(self._versp_combo_monat)

        fl.addWidget(QLabel("Suche:"))
        self._versp_suche = QLineEdit()
        self._versp_suche.setPlaceholderText("Name, Begründung, Aufgenommen von …")
        self._versp_suche.setMinimumWidth(200)
        self._versp_suche.textChanged.connect(self._versp_filter_changed)
        fl.addWidget(self._versp_suche, 1)

        btn_reset = _btn_light("✖ Zurücksetzen")
        btn_reset.setFixedHeight(28)
        btn_reset.clicked.connect(self._versp_filter_reset)
        fl.addWidget(btn_reset)

        layout.addWidget(filter_frame)

        # ── 2. Filter-Zeile: Mitarbeiter-Filter + Sortierung ──────────────────
        filter_frame2 = QFrame()
        filter_frame2.setStyleSheet(
            "QFrame{background:#f0f4ff;border:1px solid #c0ccee;"
            "border-radius:4px;padding:4px;}"
        )
        fl2 = QHBoxLayout(filter_frame2)
        fl2.setContentsMargins(8, 6, 8, 6)
        fl2.setSpacing(10)

        fl2.addWidget(QLabel("Mitarbeiter:"))
        self._versp_combo_mitarbeiter = QComboBox()
        self._versp_combo_mitarbeiter.setEditable(True)
        self._versp_combo_mitarbeiter.setMinimumWidth(200)
        self._versp_combo_mitarbeiter.addItem("— Alle Mitarbeiter —")
        self._versp_combo_mitarbeiter.currentIndexChanged.connect(self._versp_filter_changed)
        fl2.addWidget(self._versp_combo_mitarbeiter)

        fl2.addWidget(QLabel("Sortieren nach:"))
        self._versp_combo_sort = QComboBox()
        self._versp_combo_sort.setMinimumWidth(260)
        self._versp_combo_sort.addItems([
            "🕒 Datum (neueste zuerst)",
            "🕒 Datum (älteste zuerst)",
            "🔤 Mitarbeiter (A–Z)",
            "🔤 Mitarbeiter (Z–A)",
            "⏱ Verspätung (meiste Minuten zuerst)",
            "⏱ Verspätung (wenigste Minuten zuerst)",
            "🔢 Anzahl Verspätungen je Mitarbeiter (meiste zuerst)",
        ])
        self._versp_combo_sort.currentIndexChanged.connect(self._versp_filter_changed)
        fl2.addWidget(self._versp_combo_sort)
        fl2.addStretch()

        layout.addWidget(filter_frame2)

        # ── Ergebnis-Tabelle ──────────────────────────────────────────────────
        self._versp_table = QTableWidget()
        self._versp_table.setColumnCount(8)
        self._versp_table.setHorizontalHeaderLabels([
            "Datum", "Mitarbeiter", "Dienst",
            "Dienstbeginn", "Dienstantritt", "Verspätung",
            "Aufgenommen von", "ID",
        ])
        hh = self._versp_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self._versp_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._versp_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._versp_table.setAlternatingRowColors(True)
        self._versp_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        self._versp_table.verticalHeader().setVisible(False)
        self._versp_table.itemSelectionChanged.connect(self._versp_auswahl_geaendert)
        self._versp_table.itemDoubleClicked.connect(lambda _: self._verspaetung_oeffnen())
        self._versp_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._versp_table.customContextMenuRequested.connect(self._versp_kontextmenu)
        layout.addWidget(self._versp_table, 1)

        # ── Aktions-Buttons ───────────────────────────────────────────────────
        vbtn_row = QHBoxLayout()
        vbtn_row.setSpacing(8)

        self._versp_btn_oeffnen = _btn("📂  Dokument öffnen", FIORI_BLUE)
        self._versp_btn_oeffnen.setEnabled(False)
        self._versp_btn_oeffnen.setToolTip("Gespeichertes Word-Dokument öffnen / drucken")
        self._versp_btn_oeffnen.clicked.connect(self._verspaetung_oeffnen)
        vbtn_row.addWidget(self._versp_btn_oeffnen)

        self._versp_btn_bearbeiten = _btn_light("✏  Bearbeiten")
        self._versp_btn_bearbeiten.setEnabled(False)
        self._versp_btn_bearbeiten.setToolTip("Eintrag bearbeiten und Dokument neu erstellen")
        self._versp_btn_bearbeiten.clicked.connect(self._verspaetung_bearbeiten)
        vbtn_row.addWidget(self._versp_btn_bearbeiten)
        self._versp_btn_ordner = _btn_light("📁  Ordner öffnen")
        self._versp_btn_ordner.setToolTip("Word-Ordner mit den Verspätungs-Dokumenten öffnen")
        self._versp_btn_ordner.clicked.connect(self._verspaetung_ordner_oeffnen)
        vbtn_row.addWidget(self._versp_btn_ordner)

        self._versp_btn_excel = _btn("📊  Excel-Export", "#1d6f42", "#155230")
        self._versp_btn_excel.setToolTip("Verspätungs-Liste als Excel-Datei exportieren (Datumsbereich wählbar)")
        self._versp_btn_excel.clicked.connect(self._verspaetung_excel_export)
        vbtn_row.addWidget(self._versp_btn_excel)

        self._versp_btn_excel_mail = _btn("📧  Excel per Mail", "#5c35cc", "#4a2aa0")
        self._versp_btn_excel_mail.setToolTip("Excel-Datei auswählen und direkt als E-Mail in Outlook öffnen")
        self._versp_btn_excel_mail.clicked.connect(self._verspaetung_excel_mail_senden)
        vbtn_row.addWidget(self._versp_btn_excel_mail)

        self._versp_btn_loeschen = _btn_light("🗑  Löschen")
        self._versp_btn_loeschen.setEnabled(False)
        self._versp_btn_loeschen.setToolTip("Eintrag aus Protokoll löschen (Dokument bleibt erhalten)")
        self._versp_btn_loeschen.setStyleSheet(
            "QPushButton{background:#eee;color:#333;border:none;"
            "border-radius:4px;padding:4px 14px;font-size:12px;}"
            "QPushButton:hover{background:#ffcccc;color:#a00;}"
            "QPushButton:disabled{background:#f5f5f5;color:#bbb;}"
        )
        self._versp_btn_loeschen.clicked.connect(self._verspaetung_loeschen)
        vbtn_row.addWidget(self._versp_btn_loeschen)

        vbtn_row.addStretch()
        self._versp_treffer_lbl = QLabel()
        self._versp_treffer_lbl.setStyleSheet("color:#666; font-size:11px;")
        vbtn_row.addWidget(self._versp_treffer_lbl)

        layout.addLayout(vbtn_row)
        return w

    def _build_versp_statistik_tab(self) -> QWidget:
        """TAB 3: Verspätungs-Statistik – Zeitraum + MA-Auswahl + Übersichtstabelle."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        # ── Filter-Zeile ──────────────────────────────────────────────────────
        filter_frame = QFrame()
        filter_frame.setStyleSheet(
            "QFrame{background:#e8f5e9;border:1px solid #a5d6a7;"
            "border-radius:4px;padding:4px;}"
        )
        fl = QHBoxLayout(filter_frame)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(10)

        from PySide6.QtCore import QDate
        from datetime import datetime as _dt
        heute = _dt.today()

        fl.addWidget(QLabel("Von:"))
        self._stat_de_von = QDateEdit()
        self._stat_de_von.setCalendarPopup(True)
        self._stat_de_von.setDisplayFormat("dd.MM.yyyy")
        self._stat_de_von.setDate(QDate(heute.year, 1, 1))
        self._stat_de_von.setFixedWidth(115)
        fl.addWidget(self._stat_de_von)

        fl.addWidget(QLabel("Bis:"))
        self._stat_de_bis = QDateEdit()
        self._stat_de_bis.setCalendarPopup(True)
        self._stat_de_bis.setDisplayFormat("dd.MM.yyyy")
        self._stat_de_bis.setDate(QDate(heute.year, heute.month, heute.day))
        self._stat_de_bis.setFixedWidth(115)
        fl.addWidget(self._stat_de_bis)

        fl.addWidget(QLabel("Mitarbeiter:"))
        self._stat_combo_ma = QComboBox()
        self._stat_combo_ma.setMinimumWidth(180)
        self._stat_combo_ma.addItem("Alle", None)
        fl.addWidget(self._stat_combo_ma)

        # Schnellauswahl
        for label, tage in [("Dieser Monat", 0), ("Letzter Monat", -1), ("Dieses Jahr", -99)]:
            btn = _btn_light(label)
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda checked, t=tage: self._stat_schnell_setzen(t))
            fl.addWidget(btn)

        fl.addStretch()

        btn_aktualisieren = _btn("🔄  Aktualisieren", "#1565a8", "#0d47a1")
        btn_aktualisieren.setFixedHeight(28)
        btn_aktualisieren.clicked.connect(self._versp_statistik_lade)
        fl.addWidget(btn_aktualisieren)

        btn_stat_excel = _btn("📊  Excel-Export", "#1d6f42", "#155230")
        btn_stat_excel.setFixedHeight(28)
        btn_stat_excel.setToolTip("Statistik (aktueller Filter) als Excel-Datei exportieren")
        btn_stat_excel.clicked.connect(self._versp_statistik_excel_export)
        fl.addWidget(btn_stat_excel)

        btn_stat_pdf = _btn("📄  PDF-Export", "#b71c1c", "#8e1515")
        btn_stat_pdf.setFixedHeight(28)
        btn_stat_pdf.setToolTip(
            "Statistik + Einzelvorfälle (aktueller Filter) als PDF exportieren – "
            "vorhandene Screenshots werden mit eingefügt"
        )
        btn_stat_pdf.clicked.connect(self._versp_statistik_pdf_export)
        fl.addWidget(btn_stat_pdf)

        layout.addWidget(filter_frame)

        # ── Kennzahlen-Zeile ──────────────────────────────────────────────────
        self._stat_kpi_frame = QFrame()
        self._stat_kpi_frame.setStyleSheet(
            "QFrame{background:#f1f8e9;border:1px solid #c5e1a5;"
            "border-radius:4px;padding:6px;}"
        )
        kpi_row = QHBoxLayout(self._stat_kpi_frame)
        kpi_row.setSpacing(24)
        kpi_row.setContentsMargins(16, 6, 16, 6)

        def _kpi_lbl(titel):
            frame = QFrame()
            frame.setStyleSheet("QFrame{border:none;background:transparent;}")
            vl = QVBoxLayout(frame)
            vl.setSpacing(2)
            vl.setContentsMargins(0, 0, 0, 0)
            lbl_wert = QLabel("—")
            lbl_wert.setFont(QFont("Arial", 20, QFont.Weight.Bold))
            lbl_wert.setStyleSheet("color:#1565a8;")
            lbl_wert.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_titel = QLabel(titel)
            lbl_titel.setStyleSheet("color:#555;font-size:11px;")
            lbl_titel.setAlignment(Qt.AlignmentFlag.AlignCenter)
            vl.addWidget(lbl_wert)
            vl.addWidget(lbl_titel)
            return frame, lbl_wert

        kpi_row.addStretch()
        self._stat_kpi_gesamt_f,  self._stat_kpi_gesamt  = _kpi_lbl("Verspätungen gesamt")
        self._stat_kpi_ma_f,      self._stat_kpi_ma      = _kpi_lbl("Betroffene Mitarbeiter")
        self._stat_kpi_avg_f,     self._stat_kpi_avg     = _kpi_lbl("Ø Verspätung (Min.)")
        self._stat_kpi_max_f,     self._stat_kpi_max     = _kpi_lbl("Max. Verspätung (Min.)")
        for f in (self._stat_kpi_gesamt_f, self._stat_kpi_ma_f,
                  self._stat_kpi_avg_f, self._stat_kpi_max_f):
            kpi_row.addWidget(f)
        kpi_row.addStretch()
        layout.addWidget(self._stat_kpi_frame)

        # ── Statistik-Tabelle ─────────────────────────────────────────────────
        self._stat_table = QTableWidget()
        self._stat_table.setColumnCount(8)
        self._stat_table.setHorizontalHeaderLabels([
            "Mitarbeiter", "Anzahl", "Ø Min.", "Min. Min.", "Max. Min.",
            "Häufigster Dienst", "Letztes Datum", "Screenshots",
        ])
        hh = self._stat_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, 8):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self._stat_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._stat_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._stat_table.setAlternatingRowColors(True)
        self._stat_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        self._stat_table.verticalHeader().setVisible(False)
        self._stat_table.setSortingEnabled(True)
        self._stat_table.itemSelectionChanged.connect(self._stat_ma_gewaehlt)
        layout.addWidget(self._stat_table, 1)

        ma_btn_row = QHBoxLayout()
        ma_btn_row.setSpacing(8)
        ma_btn_row.addStretch()
        self._stat_btn_ma_screenshots = _btn_light("📷  Screenshots (Mitarbeiter) verwalten")
        self._stat_btn_ma_screenshots.setEnabled(False)
        self._stat_btn_ma_screenshots.setToolTip(
            "Allgemeine Screenshots zum gewählten Mitarbeiter anhängen, ansehen oder entfernen "
            "(unabhängig von einem einzelnen Vorfall)"
        )
        self._stat_btn_ma_screenshots.clicked.connect(self._stat_mitarbeiter_screenshots_verwalten)
        ma_btn_row.addWidget(self._stat_btn_ma_screenshots)
        layout.addLayout(ma_btn_row)

        # ── Detail-Tabelle (Einzelvorfälle des gewählten MA) ──────────────────
        self._stat_detail_label = QLabel("Alle Vorfälle des gewählten Mitarbeiters:")
        self._stat_detail_label.setStyleSheet("color:#444;font-size:11px;font-weight:bold;padding-top:4px;")
        self._stat_detail_label.setVisible(False)
        layout.addWidget(self._stat_detail_label)

        self._stat_detail_table = QTableWidget()
        self._stat_detail_table.setColumnCount(7)
        self._stat_detail_table.setHorizontalHeaderLabels([
            "Datum", "Dienst", "Dienstbeginn", "Dienstantritt", "Verspätung (Min.)",
            "Aufgenommen von", "Screenshots",
        ])
        dhh = self._stat_detail_table.horizontalHeader()
        dhh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        dhh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        dhh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        dhh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        dhh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        dhh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        dhh.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self._stat_detail_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._stat_detail_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._stat_detail_table.setAlternatingRowColors(True)
        self._stat_detail_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:11px;}")
        self._stat_detail_table.verticalHeader().setVisible(False)
        self._stat_detail_table.setMaximumHeight(180)
        self._stat_detail_table.setVisible(False)
        self._stat_detail_table.itemSelectionChanged.connect(self._stat_detail_auswahl_geaendert)
        self._stat_detail_table.itemDoubleClicked.connect(lambda _: self._stat_screenshots_verwalten())
        layout.addWidget(self._stat_detail_table)

        detail_btn_row = QHBoxLayout()
        detail_btn_row.setSpacing(8)
        detail_btn_row.addStretch()
        self._stat_btn_screenshots = _btn_light("📷  Screenshots verwalten")
        self._stat_btn_screenshots.setEnabled(False)
        self._stat_btn_screenshots.setToolTip(
            "Screenshots zum gewählten Vorfall anhängen, ansehen oder entfernen"
        )
        self._stat_btn_screenshots.clicked.connect(self._stat_screenshots_verwalten)
        detail_btn_row.addWidget(self._stat_btn_screenshots)
        self._stat_detail_btn_row = QWidget()
        self._stat_detail_btn_row.setLayout(detail_btn_row)
        self._stat_detail_btn_row.setVisible(False)
        layout.addWidget(self._stat_detail_btn_row)

        self._stat_eintraege: list[dict] = []
        return w

    def _stat_schnell_setzen(self, kennung: int):
        from datetime import datetime as _dt
        from PySide6.QtCore import QDate
        import calendar
        heute = _dt.today()
        if kennung == 0:  # Dieser Monat
            von = _dt(heute.year, heute.month, 1)
            bis = heute
        elif kennung == -1:  # Letzter Monat
            m = heute.month - 1 or 12
            j = heute.year if heute.month > 1 else heute.year - 1
            von = _dt(j, m, 1)
            bis = _dt(j, m, calendar.monthrange(j, m)[1])
        else:  # Dieses Jahr
            von = _dt(heute.year, 1, 1)
            bis = heute
        self._stat_de_von.setDate(QDate(von.year, von.month, von.day))
        self._stat_de_bis.setDate(QDate(bis.year, bis.month, bis.day))
        self._versp_statistik_lade()

    def _versp_statistik_lade(self):
        """Statistik-Tab befüllen: alle Einträge laden und aggregieren."""
        from datetime import datetime as _dt
        from collections import defaultdict, Counter

        von_q = self._stat_de_von.date()
        bis_q = self._stat_de_bis.date()
        datum_von = _dt(von_q.year(), von_q.month(), von_q.day())
        datum_bis = _dt(bis_q.year(), bis_q.month(), bis_q.day(), 23, 59, 59)

        try:
            alle = lade_verspaetungen()
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return

        def _parse(d):
            try:
                return _dt.strptime(d, "%d.%m.%Y")
            except ValueError:
                return None

        gefiltert = [
            e for e in alle
            if (p := _parse(e.get("datum", ""))) is not None
            and datum_von <= p <= datum_bis
            and (e.get("verspaetung_min") or 0) > 0  # nur echte Verspätungen
        ]

        # MA-Filter-Combobox befüllen
        aktuell_ma = self._stat_combo_ma.currentData()
        self._stat_combo_ma.blockSignals(True)
        self._stat_combo_ma.clear()
        self._stat_combo_ma.addItem("Alle", None)
        alle_ma = sorted({e.get("mitarbeiter", "") for e in gefiltert if e.get("mitarbeiter")})
        for ma in alle_ma:
            self._stat_combo_ma.addItem(ma, ma)
        # Vorherige Auswahl wiederherstellen
        for i in range(self._stat_combo_ma.count()):
            if self._stat_combo_ma.itemData(i) == aktuell_ma:
                self._stat_combo_ma.setCurrentIndex(i)
                break
        self._stat_combo_ma.blockSignals(False)

        # MA-Filter anwenden
        filter_ma = self._stat_combo_ma.currentData()
        if filter_ma:
            gefiltert = [e for e in gefiltert if e.get("mitarbeiter") == filter_ma]

        self._stat_eintraege = gefiltert

        # ── Aggregieren pro Mitarbeiter ───────────────────────────────────────
        gruppen: dict[str, list[dict]] = defaultdict(list)
        for e in gefiltert:
            gruppen[e.get("mitarbeiter", "Unbekannt")].append(e)

        zeilen = []
        for ma, eintr in gruppen.items():
            minuten = [e.get("verspaetung_min") or 0 for e in eintr]
            minuten_pos = [m for m in minuten if m > 0]
            if not minuten_pos:
                continue
            avg = round(sum(minuten_pos) / len(minuten_pos), 1)
            dienste = Counter(e.get("dienst", "") for e in eintr)
            haeufigster = dienste.most_common(1)[0][0] if dienste else "—"
            daten = sorted(
                [p for e in eintr if (p := _parse(e.get("datum", "")))],
                reverse=True,
            )
            letztes = daten[0].strftime("%d.%m.%Y") if daten else "—"
            zeilen.append((ma, len(minuten_pos), avg, min(minuten_pos), max(minuten_pos), haeufigster, letztes))

        # Nach Anzahl absteigend sortieren
        zeilen.sort(key=lambda x: x[1], reverse=True)

        # ── Tabelle befüllen ──────────────────────────────────────────────────
        # Screenshot-Anzahl für ALLE Mitarbeiter in EINER Abfrage laden (statt
        # einer eigenen DB-Verbindung je Zeile - vermeidet Verbindungsstau bei
        # vielen Mitarbeitern auf dem OneDrive-synchronisierten DB-Ordner).
        try:
            ma_screenshot_anzahl = mitarbeiter_screenshot_anzahl_alle()
        except Exception:
            ma_screenshot_anzahl = {}

        self._stat_table.setSortingEnabled(False)
        self._stat_table.setUpdatesEnabled(False)
        stat_hh = self._stat_table.horizontalHeader()
        _stat_resize_modes = [stat_hh.sectionResizeMode(c) for c in range(self._stat_table.columnCount())]
        for c in range(self._stat_table.columnCount()):
            stat_hh.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        self._stat_table.setRowCount(len(zeilen))
        farben = [QColor("#fff8e1"), QColor("#ffecb3"), QColor("#ffe082")]
        for row, (ma, anz, avg, mn, mx, dienst, letztes) in enumerate(zeilen):
            farbe = farben[0] if anz >= 5 else (farben[1] if anz >= 3 else QColor("#f9f9f9"))
            anzahl_ma_screenshots = ma_screenshot_anzahl.get(ma, 0)
            werte = [
                ma, str(anz), str(avg), str(mn), str(mx), dienst, letztes,
                f"📷 {anzahl_ma_screenshots}" if anzahl_ma_screenshots else "—",
            ]
            for col, wert in enumerate(werte):
                item = QTableWidgetItem(wert)
                item.setBackground(farbe)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter if col != 0
                    else Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                # Numerische Sortierung für Zahlenspalten
                if col in (1, 2, 3, 4):
                    try:
                        item.setData(Qt.ItemDataRole.UserRole, float(wert))
                    except ValueError:
                        pass
                self._stat_table.setItem(row, col, item)
        for c, modus in enumerate(_stat_resize_modes):
            stat_hh.setSectionResizeMode(c, modus)
        self._stat_table.resizeColumnsToContents()
        self._stat_table.setUpdatesEnabled(True)
        self._stat_table.setSortingEnabled(True)
        self._stat_btn_ma_screenshots.setEnabled(False)

        # ── KPI-Zeile aktualisieren ───────────────────────────────────────────
        alle_min = [e.get("verspaetung_min") or 0 for e in gefiltert if (e.get("verspaetung_min") or 0) > 0]
        self._stat_kpi_gesamt.setText(str(len(alle_min)))
        self._stat_kpi_ma.setText(str(len(gruppen)))
        self._stat_kpi_avg.setText(str(round(sum(alle_min) / len(alle_min), 1)) if alle_min else "—")
        self._stat_kpi_max.setText(str(max(alle_min)) if alle_min else "—")

        # Detail-Tabelle leeren
        self._stat_detail_table.setRowCount(0)
        self._stat_detail_table.setVisible(False)
        self._stat_detail_label.setVisible(False)
        self._stat_detail_btn_row.setVisible(False)

    def _stat_ma_gewaehlt(self):
        """Zeigt die Einzelvorfälle des in der Statistik-Tabelle selektierten MA."""
        from datetime import datetime as _dt
        row = self._stat_table.currentRow()
        ma_item = self._stat_table.item(row, 0)
        if not ma_item:
            self._stat_btn_ma_screenshots.setEnabled(False)
            return
        ma_name = ma_item.text()
        self._stat_btn_ma_screenshots.setEnabled(True)
        vorfaelle = [e for e in self._stat_eintraege if e.get("mitarbeiter") == ma_name]
        vorfaelle.sort(
            key=lambda e: (
                lambda d: _dt.strptime(d, "%d.%m.%Y") if d else _dt.min
            )(e.get("datum", "")),
            reverse=True,
        )
        self._stat_detail_label.setText(f"Alle Vorfälle: {ma_name}")
        self._stat_detail_label.setVisible(True)
        self._stat_detail_table.setVisible(True)
        self._stat_detail_btn_row.setVisible(True)
        self._stat_btn_screenshots.setEnabled(False)
        self._stat_detail_table.setUpdatesEnabled(False)
        detail_hh = self._stat_detail_table.horizontalHeader()
        _detail_resize_modes = [detail_hh.sectionResizeMode(c) for c in range(self._stat_detail_table.columnCount())]
        for c in range(self._stat_detail_table.columnCount()):
            detail_hh.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        self._stat_detail_table.setRowCount(len(vorfaelle))
        # Screenshot-Anzahl für ALLE Vorfälle in EINER Abfrage laden (statt einer
        # eigenen DB-Verbindung je Vorfall - vermeidet Verbindungsstau bei vielen
        # Vorfällen auf dem OneDrive-synchronisierten DB-Ordner).
        try:
            screenshot_anzahl = screenshot_anzahl_fuer_ids([e["id"] for e in vorfaelle])
        except Exception:
            screenshot_anzahl = {}
        for row, e in enumerate(vorfaelle):
            vmin = e.get("verspaetung_min") or 0
            anzahl_screenshots = screenshot_anzahl.get(e["id"], 0)
            zeile = [
                e.get("datum", ""),
                e.get("dienst", ""),
                e.get("dienstbeginn", ""),
                e.get("dienstantritt", ""),
                str(vmin),
                e.get("aufgenommen_von", "") or "—",
                f"📷 {anzahl_screenshots}" if anzahl_screenshots else "—",
            ]
            farbe = QColor("#fff3cd") if vmin > 0 else QColor("#d4edda")
            for col, wert in enumerate(zeile):
                item = QTableWidgetItem(wert)
                item.setBackground(farbe)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 0:
                    item.setData(Qt.ItemDataRole.UserRole, e["id"])
                self._stat_detail_table.setItem(row, col, item)
        for c, modus in enumerate(_detail_resize_modes):
            detail_hh.setSectionResizeMode(c, modus)
        self._stat_detail_table.resizeColumnsToContents()
        self._stat_detail_table.setUpdatesEnabled(True)

    def _stat_detail_auswahl_geaendert(self):
        hat_auswahl = self._stat_detail_table.currentRow() >= 0
        self._stat_btn_screenshots.setEnabled(hat_auswahl)

    def _stat_detail_aktueller_eintrag(self) -> dict | None:
        row = self._stat_detail_table.currentRow()
        if row < 0:
            return None
        datum_item = self._stat_detail_table.item(row, 0)
        if not datum_item:
            return None
        vorfall_id = datum_item.data(Qt.ItemDataRole.UserRole)
        for e in self._stat_eintraege:
            if e.get("id") == vorfall_id:
                return e
        return None

    def _stat_screenshots_verwalten(self):
        """Öffnet den Screenshots-Dialog für den in der Detail-Tabelle gewählten Vorfall."""
        e = self._stat_detail_aktueller_eintrag()
        if not e:
            return
        vorfall_id = e["id"]
        titel = f"{e.get('mitarbeiter', '')} – {e.get('datum', '')}"
        dlg = _ScreenshotsDialog(
            titel,
            lade_fn=lambda: screenshots_laden(vorfall_id),
            pfad_fn=lambda ext: screenshot_pfad_fuer(vorfall_id, ext),
            registrieren_fn=lambda p: screenshot_registrieren(vorfall_id, p),
            loeschen_fn=screenshot_loeschen,
            parent=self,
        )
        dlg.exec()
        self._stat_ma_gewaehlt()  # Screenshot-Anzahl aktualisieren

    def _stat_mitarbeiter_screenshots_verwalten(self):
        """Öffnet den Screenshots-Dialog für den in der Statistik-Tabelle gewählten Mitarbeiter."""
        row = self._stat_table.currentRow()
        ma_item = self._stat_table.item(row, 0)
        if not ma_item:
            return
        ma_name = ma_item.text()
        dlg = _ScreenshotsDialog(
            ma_name,
            lade_fn=lambda: mitarbeiter_screenshots_laden(ma_name),
            pfad_fn=lambda ext: mitarbeiter_screenshot_pfad_fuer(ma_name, ext),
            registrieren_fn=lambda p: mitarbeiter_screenshot_registrieren(ma_name, p),
            loeschen_fn=mitarbeiter_screenshot_loeschen,
            parent=self,
        )
        dlg.exec()
        self._versp_statistik_ma_screenshots_spalte_aktualisieren()

    def _versp_statistik_ma_screenshots_spalte_aktualisieren(self):
        """Aktualisiert nur die Screenshot-Anzahl-Zelle der aktuell gewählten Mitarbeiter-Zeile."""
        row = self._stat_table.currentRow()
        ma_item = self._stat_table.item(row, 0)
        if not ma_item:
            return
        try:
            anzahl = len(mitarbeiter_screenshots_laden(ma_item.text()))
        except Exception:
            anzahl = 0
        item = self._stat_table.item(row, 7)
        if item:
            item.setText(f"📷 {anzahl}" if anzahl else "—")

    def _versp_statistik_excel_export(self):
        """Exportiert die aktuell gefilterte Statistik (Von/Bis/Mitarbeiter) als Excel-Datei."""
        if not self._stat_eintraege:
            QMessageBox.information(
                self, "Keine Daten", "Für den gewählten Zeitraum liegen keine Verspätungen vor."
            )
            return
        von_q = self._stat_de_von.date()
        bis_q = self._stat_de_bis.date()
        von_str = f"{von_q.year():04d}-{von_q.month():02d}-{von_q.day():02d}"
        bis_str = f"{bis_q.year():04d}-{bis_q.month():02d}-{bis_q.day():02d}"
        ma = self._stat_combo_ma.currentData()
        ma_suffix = f"_{ma.replace(' ', '_').replace(',', '')}" if ma else ""
        standard_name = f"Verspaetungen_Statistik{ma_suffix}_{von_str}_bis_{bis_str}.xlsx"
        standard_pfad = os.path.join(_EXCEL_STANDARD_DIR, standard_name)

        pfad, _ = QFileDialog.getSaveFileName(
            self, "Statistik als Excel speichern", standard_pfad, "Excel-Datei (*.xlsx)"
        )
        if not pfad:
            return
        if not pfad.lower().endswith(".xlsx"):
            pfad += ".xlsx"

        try:
            _verspaetungen_als_excel_speichern(self._stat_eintraege, pfad)
        except Exception as exc:
            QMessageBox.critical(self, "Excel-Export fehlgeschlagen", str(exc))
            return

        antwort = QMessageBox.question(
            self, "Excel-Export erfolgreich",
            f"✅ Statistik wurde exportiert:\n\n📄 {pfad}\n\nDatei jetzt öffnen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                os.startfile(pfad)
            except Exception as exc:
                QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))

    def _versp_statistik_pdf_export(self):
        """Exportiert Statistik + Einzelvorfälle (mit Screenshots) als PDF."""
        if not self._stat_eintraege:
            QMessageBox.information(
                self, "Keine Daten", "Für den gewählten Zeitraum liegen keine Verspätungen vor."
            )
            return
        von_q = self._stat_de_von.date()
        bis_q = self._stat_de_bis.date()
        von_str = f"{von_q.year():04d}-{von_q.month():02d}-{von_q.day():02d}"
        bis_str = f"{bis_q.year():04d}-{bis_q.month():02d}-{bis_q.day():02d}"
        ma = self._stat_combo_ma.currentData()
        ma_suffix = f"_{ma.replace(' ', '_').replace(',', '')}" if ma else ""
        standard_name = f"Verspaetungen_Statistik{ma_suffix}_{von_str}_bis_{bis_str}.pdf"
        standard_pfad = os.path.join(_EXCEL_STANDARD_DIR, standard_name)

        pfad, _ = QFileDialog.getSaveFileName(
            self, "Statistik als PDF speichern", standard_pfad, "PDF-Datei (*.pdf)"
        )
        if not pfad:
            return
        if not pfad.lower().endswith(".pdf"):
            pfad += ".pdf"

        zeitraum_text = f"{von_q.toString('dd.MM.yyyy')} – {bis_q.toString('dd.MM.yyyy')}"

        try:
            _verspaetungen_als_pdf_speichern(
                self._stat_eintraege, pfad, zeitraum_text, ma,
            )
        except Exception as exc:
            QMessageBox.critical(self, "PDF-Export fehlgeschlagen", str(exc))
            return

        antwort = QMessageBox.question(
            self, "PDF-Export erfolgreich",
            f"✅ Statistik wurde exportiert:\n\n📄 {pfad}\n\nDatei jetzt öffnen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                os.startfile(pfad)
            except Exception as exc:
                QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))


    def _build_psa_tab(self) -> QWidget:
        """TAB 4: PSA-Protokoll – Filterzeile, Tabelle, Aktionen."""
        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(8)

        filter_frame = QFrame()
        filter_frame.setStyleSheet(
            "QFrame{background:#fce4ec;border:1px solid #f48fb1;"
            "border-radius:4px;padding:4px;}"
        )
        fl = QHBoxLayout(filter_frame)
        fl.setContentsMargins(8, 6, 8, 6)
        fl.setSpacing(10)

        fl.addWidget(QLabel("Jahr:"))
        self._psa_combo_jahr = QComboBox()
        self._psa_combo_jahr.setFixedWidth(80)
        self._psa_combo_jahr.addItem("Alle", None)
        self._psa_combo_jahr.currentIndexChanged.connect(self._psa_filter_changed)
        fl.addWidget(self._psa_combo_jahr)

        fl.addWidget(QLabel("Monat:"))
        self._psa_combo_monat = QComboBox()
        self._psa_combo_monat.setFixedWidth(110)
        for i, m in enumerate([
            "Alle", "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ]):
            self._psa_combo_monat.addItem(m, None if i == 0 else i)
        self._psa_combo_monat.currentIndexChanged.connect(self._psa_filter_changed)
        fl.addWidget(self._psa_combo_monat)

        fl.addWidget(QLabel("Suche:"))
        self._psa_suche = QLineEdit()
        self._psa_suche.setPlaceholderText("Name, PSA-Typ, Bemerkung …")
        self._psa_suche.setMinimumWidth(200)
        self._psa_suche.textChanged.connect(self._psa_filter_changed)
        fl.addWidget(self._psa_suche, 1)

        btn_reset = _btn_light("✖ Zurücksetzen")
        btn_reset.setFixedHeight(28)
        btn_reset.clicked.connect(self._psa_filter_reset)
        fl.addWidget(btn_reset)

        layout.addWidget(filter_frame)

        self._psa_table = QTableWidget()
        self._psa_table.setColumnCount(7)
        self._psa_table.setHorizontalHeaderLabels([
            "Datum", "Mitarbeiter", "PSA-Typ", "Bemerkung", "Aufgenommen von", "Versendet", "ID",
        ])
        hh = self._psa_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        self._psa_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._psa_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._psa_table.setAlternatingRowColors(True)
        self._psa_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        self._psa_table.verticalHeader().setVisible(False)
        self._psa_table.itemSelectionChanged.connect(self._psa_auswahl_geaendert)
        self._psa_table.itemDoubleClicked.connect(lambda _: self._psa_bearbeiten())
        self._psa_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._psa_table.customContextMenuRequested.connect(self._psa_kontextmenu)
        layout.addWidget(self._psa_table, 1)

        pbtn_row = QHBoxLayout()
        pbtn_row.setSpacing(8)

        self._psa_btn_bearbeiten = _btn_light("✏  Bearbeiten")
        self._psa_btn_bearbeiten.setEnabled(False)
        self._psa_btn_bearbeiten.setToolTip("Eintrag bearbeiten")
        self._psa_btn_bearbeiten.clicked.connect(self._psa_bearbeiten)
        pbtn_row.addWidget(self._psa_btn_bearbeiten)

        self._psa_btn_loeschen = _btn_light("🗑  Löschen")
        self._psa_btn_loeschen.setEnabled(False)
        self._psa_btn_loeschen.setStyleSheet(
            "QPushButton{background:#eee;color:#333;border:none;"
            "border-radius:4px;padding:4px 14px;font-size:12px;}"
            "QPushButton:hover{background:#ffcccc;color:#a00;}"
            "QPushButton:disabled{background:#f5f5f5;color:#bbb;}"
        )
        self._psa_btn_loeschen.clicked.connect(self._psa_loeschen)
        pbtn_row.addWidget(self._psa_btn_loeschen)

        pbtn_row.addStretch()
        self._psa_treffer_lbl = QLabel()
        self._psa_treffer_lbl.setStyleSheet("color:#666; font-size:11px;")
        pbtn_row.addWidget(self._psa_treffer_lbl)

        layout.addLayout(pbtn_row)
        return w

    # ── PSA: Filter / Laden ───────────────────────────────────────────────────

    def _psa_jahre_aktualisieren(self):
        current = self._psa_combo_jahr.currentData()
        self._psa_combo_jahr.blockSignals(True)
        self._psa_combo_jahr.clear()
        self._psa_combo_jahr.addItem("Alle", None)
        for j in pdb_jahre():
            self._psa_combo_jahr.addItem(str(j), j)
        for i in range(self._psa_combo_jahr.count()):
            if self._psa_combo_jahr.itemData(i) == current:
                self._psa_combo_jahr.setCurrentIndex(i)
                break
        self._psa_combo_jahr.blockSignals(False)

    def _psa_filter_reset(self):
        for w in (self._psa_combo_jahr, self._psa_combo_monat):
            w.blockSignals(True)
            w.setCurrentIndex(0)
            w.blockSignals(False)
        self._psa_suche.blockSignals(True)
        self._psa_suche.clear()
        self._psa_suche.blockSignals(False)
        self._psa_lade()

    def _psa_filter_changed(self):
        self._psa_lade()

    def _psa_lade(self):
        jahr  = self._psa_combo_jahr.currentData()
        monat = self._psa_combo_monat.currentData()
        suche = self._psa_suche.text().strip() or None
        try:
            eintraege = lade_psa_eintraege(monat=monat, jahr=jahr, suchtext=suche)
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return
        self._psa_eintraege = eintraege
        self._psa_table.setRowCount(len(eintraege))
        for row, e in enumerate(eintraege):
            gesendet = bool(e.get("gesendet"))
            row_data = [
                e.get("datum", ""),
                e.get("mitarbeiter", ""),
                e.get("psa_typ", ""),
                e.get("bemerkung", "") or "—",
                e.get("aufgenommen_von", "") or "—",
                "✅ Ja" if gesendet else "⬜ Nein",
                str(e.get("id", "")),
            ]
            for col, text in enumerate(row_data):
                item = QTableWidgetItem(text)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter if col in (0, 2, 5, 6)
                    else Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
                )
                if gesendet:
                    item.setBackground(QColor("#e8f5e9"))
                self._psa_table.setItem(row, col, item)
        n = len(eintraege)
        self._psa_treffer_lbl.setText(f"{n} Eintrag{'e' if n != 1 else ''}")
        self._psa_auswahl_geaendert()

    def _psa_auswahl_geaendert(self):
        hat = bool(self._psa_aktuell_eintrag())
        for btn in (self._psa_btn_bearbeiten, self._psa_btn_loeschen):
            btn.setEnabled(hat)

    def _psa_aktuell_eintrag(self) -> dict | None:
        row = self._psa_table.currentRow()
        try:
            return self._psa_eintraege[row]
        except (AttributeError, IndexError):
            return None

    # ── PSA: Aktionen ─────────────────────────────────────────────────────────

    def _psa_erfassen(self):
        dlg = _PsaDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        daten = dlg.get_daten()
        try:
            psa_speichern(daten)
            self._psa_lade()
            QMessageBox.information(
                self, "PSA-Verstoß erfasst",
                f"Der Eintrag wurde gespeichert.\n\n"
                f"Mitarbeiter: {daten['mitarbeiter']}\n"
                f"PSA-Typ: {daten['psa_typ']}\n"
                f"Datum: {daten['datum']}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim Speichern", str(exc))

    def _psa_bearbeiten(self):
        e = self._psa_aktuell_eintrag()
        if not e:
            return
        dlg = _PsaDialog(daten=dict(e), parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        daten = dlg.get_daten()
        try:
            psa_aktualisieren(e["id"], daten)
            self._psa_lade()
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim Bearbeiten", str(exc))

    def _psa_loeschen(self):
        e = self._psa_aktuell_eintrag()
        if not e:
            return
        antwort = QMessageBox.question(
            self, "Eintrag löschen",
            f"PSA-Eintrag wirklich löschen?\n\n"
            f"Mitarbeiter: {e.get('mitarbeiter', '')}\n"
            f"Datum: {e.get('datum', '')}\n"
            f"PSA-Typ: {e.get('psa_typ', '')}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                pdb_loeschen(e["id"])
                self._psa_lade()
            except Exception as exc:
                QMessageBox.critical(self, "Fehler", str(exc))

    # ── Schulungen: Tab aufbauen ──────────────────────────────────────────────

    def _build_schulungen_tab(self) -> QWidget:
        """TAB 6: Schulungen – Großer Kalender mit Ablaufwarnungen + Stammdaten-Import."""
        from gui.schulungen_kalender import SchulungenKalenderWidget
        self._schulungen_kalender = SchulungenKalenderWidget()
        return self._schulungen_kalender

    # ── Schulungen-Tab-Aktionen (durch Kalender abgelöst, Stubs für Compat.) ──

    def _schulung_tab_oeffnen(self):
        """Schaltet zum Schulungen-Tab (Tab 6) im Haupt-Tab-Widget."""
        if hasattr(self, '_tabs'):
            # Tab 6 = Schulungen (0-basiert)
            schulungen_idx = 7
            if self._tabs.count() > schulungen_idx:
                self._tabs.setCurrentIndex(schulungen_idx)

    # ── ZÜP: Antrag-Link & Vorlagen ────────────────────────────────────────

    _ZUEP_URL = "https://www.koeln-bonn-airport.de/b2b/zugang-sicherheitsbereich/dauerhafter-zugang.html"
    _ZUEP_PDF_NEUANTRAG = [
        os.path.join(BASE_DIR, "Daten", "Züp", "ASR3067_ZUEP_ausgefuellt_Demo.pdf"),
        os.path.join(BASE_DIR, "Daten", "Züp", "Checkliste_Unterlagen_Antragsteller_ASR3067.pdf"),
    ]

    def _zuep_antrag_oeffnen(self):
        """Öffnet die ZÜP-Antragsseite des Flughafens Köln/Bonn im Standardbrowser."""
        webbrowser.open(self._ZUEP_URL)

    def _zuep_vorlagen_dialog(self):
        """Dialog mit Vorlagen-Buttons (Neuantrag / Verlängerung) für ZÜP-Dokumente."""
        dlg = QDialog(self)
        dlg.setWindowTitle("📄 ZÜP-Vorlagen")
        dlg.setMinimumWidth(320)
        v = QVBoxLayout(dlg)
        v.setSpacing(10)
        v.setContentsMargins(16, 16, 16, 16)

        info = QLabel("Vorlage auswählen:")
        info.setStyleSheet("font-weight:bold; color:#333;")
        v.addWidget(info)

        btn_neuantrag = QPushButton("📝  Neuantrag")
        btn_neuantrag.setStyleSheet(
            "QPushButton{background:#2e7d32;color:white;border:none;border-radius:4px;"
            "padding:10px;font-size:12px;} QPushButton:hover{background:#1b5e20;}"
        )
        btn_neuantrag.clicked.connect(lambda: self._zuep_neuantrag_oeffnen(dlg))
        v.addWidget(btn_neuantrag)

        btn_verlaengerung = QPushButton("🔄  Verlängerung")
        btn_verlaengerung.setStyleSheet(
            "QPushButton{background:#607d8b;color:white;border:none;border-radius:4px;"
            "padding:10px;font-size:12px;} QPushButton:hover{background:#455a64;}"
        )
        v.addWidget(btn_verlaengerung)

        btn_schliessen = QPushButton("Schließen")
        btn_schliessen.clicked.connect(dlg.reject)
        v.addWidget(btn_schliessen)

        dlg.exec()

    def _zuep_neuantrag_oeffnen(self, dlg: QDialog | None = None):
        """Öffnet die beiden PDF-Vorlagen für einen ZÜP-Neuantrag."""
        for pfad in self._ZUEP_PDF_NEUANTRAG:
            if os.path.isfile(pfad):
                if hasattr(os, "startfile"):
                    os.startfile(pfad)
                else:
                    webbrowser.open(pfad)
            else:
                QMessageBox.warning(self, "Datei nicht gefunden", f"Datei nicht gefunden:\n{pfad}")
        if dlg is not None:
            dlg.accept()

    def _schulung_jahre_aktualisieren(self):
        if hasattr(self, '_schulungen_kalender'):
            self._schulungen_kalender._aktualisieren()

    def _schulung_lade(self):
        if hasattr(self, '_schulungen_kalender'):
            self._schulungen_kalender._aktualisieren()

    # ─────────────────────────────────────────────────────────────────────────

    def _versp_jahre_aktualisieren(self):
        from datetime import datetime as _dt
        current = self._versp_combo_jahr.currentData()
        self._versp_combo_jahr.blockSignals(True)
        self._versp_combo_jahr.clear()
        self._versp_combo_jahr.addItem("Alle", None)
        for j in vdb_jahre():
            self._versp_combo_jahr.addItem(str(j), j)
        # Standardmäßig aktuelles Jahr vorauswählen (sofern kein anderes aktiv ist)
        aktuelles_jahr = _dt.today().year
        ziel = current if current is not None else aktuelles_jahr
        for i in range(self._versp_combo_jahr.count()):
            if self._versp_combo_jahr.itemData(i) == ziel:
                self._versp_combo_jahr.setCurrentIndex(i)
                break
        self._versp_combo_jahr.blockSignals(False)
        self._versp_mitarbeiter_aktualisieren()

    def _versp_mitarbeiter_aktualisieren(self):
        """Befüllt die Mitarbeiter-Filter-Auswahl mit allen bekannten Namen."""
        current = self._versp_combo_mitarbeiter.currentText()
        try:
            namen = sorted({
                e.get("mitarbeiter", "").strip()
                for e in lade_verspaetungen()
                if e.get("mitarbeiter", "").strip()
            })
        except Exception:
            namen = []
        self._versp_combo_mitarbeiter.blockSignals(True)
        self._versp_combo_mitarbeiter.clear()
        self._versp_combo_mitarbeiter.addItem("— Alle Mitarbeiter —")
        self._versp_combo_mitarbeiter.addItems(namen)
        idx = self._versp_combo_mitarbeiter.findText(current)
        self._versp_combo_mitarbeiter.setCurrentIndex(idx if idx >= 0 else 0)
        self._versp_combo_mitarbeiter.blockSignals(False)

    def _versp_filter_reset(self):
        for w in (self._versp_combo_jahr, self._versp_combo_monat,
                  self._versp_combo_mitarbeiter, self._versp_combo_sort):
            w.blockSignals(True)
            w.setCurrentIndex(0)
            w.blockSignals(False)
        self._versp_suche.blockSignals(True)
        self._versp_suche.clear()
        self._versp_suche.blockSignals(False)
        self._versp_lade()

    def _versp_filter_changed(self):
        self._versp_lade()

    def _versp_lade(self):
        """Verspätungs-DB abfragen, filtern, sortieren und Tabelle befüllen."""
        jahr   = self._versp_combo_jahr.currentData()
        monat  = self._versp_combo_monat.currentData()
        suche  = self._versp_suche.text().strip() or None
        try:
            eintraege = lade_verspaetungen(monat=monat, jahr=jahr, suchtext=suche)
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return

        # Mitarbeiter-Filter (einzelner Mitarbeiter statt "Alle")
        ma_filter = self._versp_combo_mitarbeiter.currentText().strip()
        if ma_filter and ma_filter != "— Alle Mitarbeiter —":
            eintraege = [e for e in eintraege if e.get("mitarbeiter", "").strip() == ma_filter]

        def _datum_key(e):
            try:
                from datetime import datetime as _dt
                return _dt.strptime(e.get("datum", "01.01.1900"), "%d.%m.%Y")
            except ValueError:
                from datetime import datetime as _dt
                return _dt.min

        # Anzahl Verspätungen (verspaetung_min > 0) je Mitarbeiter vorab berechnen
        # (wird sowohl für die Sortierung "Anzahl je Mitarbeiter" als auch als
        # Tooltip-Information genutzt).
        anzahl_je_mitarbeiter: dict[str, int] = {}
        for e in eintraege:
            if (e.get("verspaetung_min") or 0) > 0:
                name = e.get("mitarbeiter", "")
                anzahl_je_mitarbeiter[name] = anzahl_je_mitarbeiter.get(name, 0) + 1

        sort_idx = self._versp_combo_sort.currentIndex()
        if sort_idx == 0:      # Datum, neueste zuerst
            eintraege.sort(key=_datum_key, reverse=True)
        elif sort_idx == 1:    # Datum, älteste zuerst
            eintraege.sort(key=_datum_key, reverse=False)
        elif sort_idx == 2:    # Mitarbeiter A-Z
            eintraege.sort(key=lambda e: (e.get("mitarbeiter", "").lower(), _datum_key(e)), reverse=False)
        elif sort_idx == 3:    # Mitarbeiter Z-A
            eintraege.sort(key=lambda e: e.get("mitarbeiter", "").lower(), reverse=True)
        elif sort_idx == 4:    # Verspätung Minuten absteigend
            eintraege.sort(key=lambda e: e.get("verspaetung_min") or 0, reverse=True)
        elif sort_idx == 5:    # Verspätung Minuten aufsteigend
            eintraege.sort(key=lambda e: e.get("verspaetung_min") or 0, reverse=False)
        elif sort_idx == 6:    # Anzahl Verspätungen je Mitarbeiter, meiste zuerst
            eintraege.sort(
                key=lambda e: (
                    -anzahl_je_mitarbeiter.get(e.get("mitarbeiter", ""), 0),
                    e.get("mitarbeiter", "").lower(),
                    -_datum_key(e).toordinal(),
                )
            )
        else:
            eintraege.sort(key=_datum_key, reverse=True)

        self._versp_eintraege = eintraege
        # Updates waehrend der Massen-Befuellung aussetzen: mit mehreren
        # ResizeToContents-Spalten wuerde sonst jede einzelne setItem()-Zeile
        # eine Spaltenbreiten-Neuberechnung ueber die GESAMTE Tabelle ausloesen
        # (O(Zeilen^2)) - das fuehrte bei vielen Eintraegen dazu, dass die App
        # beim Tab-Wechsel minutenlang eingefroren wirkte. setUpdatesEnabled()
        # allein reicht NICHT, da QHeaderView.ResizeToContents unabhaengig vom
        # Viewport-Repaint auf jede Modelländerung reagiert - daher zusaetzlich
        # kurzzeitig auf Fixed umschalten und am Ende einmalig neu berechnen.
        versp_hh = self._versp_table.horizontalHeader()
        _versp_resize_modes = [versp_hh.sectionResizeMode(c) for c in range(self._versp_table.columnCount())]
        self._versp_table.setUpdatesEnabled(False)
        for c in range(self._versp_table.columnCount()):
            versp_hh.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
        self._versp_table.setRowCount(len(eintraege))
        for row, e in enumerate(eintraege):
            vmin = e.get("verspaetung_min") or 0
            if vmin > 0:
                versp_text = f"⚠ {vmin} Min."
                color = QColor("#fff3cd")
            elif vmin < 0:
                versp_text = f"✅ {abs(vmin)} Min. früh"
                color = QColor("#d4edda")
            else:
                versp_text = "✅ Pünktlich"
                color = QColor("#d4edda")
            row_data = [
                e.get("datum", ""),
                e.get("mitarbeiter", ""),
                e.get("dienst", ""),
                e.get("dienstbeginn", ""),
                e.get("dienstantritt", ""),
                versp_text,
                e.get("aufgenommen_von", "") or "—",
                str(e.get("id", "")),
            ]
            for col, text in enumerate(row_data):
                item = QTableWidgetItem(text)
                if col == 5:
                    item.setBackground(color)
                if col == 1:
                    anz = anzahl_je_mitarbeiter.get(e.get("mitarbeiter", ""), 0)
                    if anz:
                        item.setToolTip(f"{anz} Verspätung{'en' if anz != 1 else ''} im aktuellen Filter")
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter if col in (2, 3, 4, 5, 7) else Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft)
                self._versp_table.setItem(row, col, item)
        for c, modus in enumerate(_versp_resize_modes):
            versp_hh.setSectionResizeMode(c, modus)
        self._versp_table.resizeColumnsToContents()
        self._versp_table.setUpdatesEnabled(True)
        n = len(eintraege)
        self._versp_treffer_lbl.setText(f"{n} Eintrag{'e' if n != 1 else ''}")
        self._versp_auswahl_geaendert()

    def _versp_auswahl_geaendert(self):
        hat = bool(self._versp_aktuell_eintrag())
        for btn in (self._versp_btn_oeffnen, self._versp_btn_bearbeiten,
                    self._versp_btn_loeschen):
            btn.setEnabled(hat)

    def _versp_aktuell_eintrag(self) -> dict | None:
        row = self._versp_table.currentRow()
        try:
            return self._versp_eintraege[row]
        except (AttributeError, IndexError):
            return None

    # ── Verspätungen: Aktionen ────────────────────────────────────────────────

    def _verspaetung_erfassen(self):
        """Neuen Verspätungseintrag erfassen und Dokument erstellen."""
        dlg = _VerspaetungDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        daten = dlg.get_daten()
        if not daten.get("mitarbeiter"):
            return
        try:
            if dlg._nur_speichern:
                verspaetung_speichern(daten)
                self._versp_lade()
                QMessageBox.information(self, "Gespeichert", "Verspätungsmeldung wurde gespeichert (kein Dokument erstellt).")
            else:
                dokument_pfad = erstelle_verspaetungs_dokument(daten)
                daten["dokument_pfad"] = dokument_pfad
                verspaetung_speichern(daten)
                self._versp_lade()
                antwort = QMessageBox.question(
                    self,
                    "Verspätungsmeldung erstellt",
                    f"Das Dokument wurde erstellt und gespeichert:\n\n📄 {dokument_pfad}\n\n"
                    "Dokument jetzt öffnen (drucken)?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if antwort == QMessageBox.StandardButton.Yes:
                    try:
                        oeffne_versp_dokument(dokument_pfad)
                    except Exception as exc:
                        QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim Erstellen", str(exc))

    def _verspaetung_stapelerfassung(self):
        """Mehrere Dienstpläne einlesen und Verspätungen im Workflow abarbeiten."""
        from gui.verspaetung_stapelerfassung import StapelerfassungDialog
        dlg = StapelerfassungDialog(parent=self)
        dlg.exec()
        # Protokoll-Tabelle unabhängig vom Dialog-Ergebnis aktualisieren,
        # da Einträge im Workflow bereits direkt gespeichert wurden.
        self._versp_jahre_aktualisieren()
        self._versp_lade()

    def _verspaetung_vergleich(self):
        """Verspätungen zweier Monate je Mitarbeiter vergleichen."""
        from gui.verspaetung_vergleich import VergleichDialog
        dlg = VergleichDialog(parent=self)
        dlg.exec()

    def _verspaetung_bearbeiten(self):
        """Bestehenden Eintrag bearbeiten und Dokument neu erstellen."""
        e = self._versp_aktuell_eintrag()
        if not e:
            return
        dlg = _VerspaetungDialog(daten=dict(e), parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        daten = dlg.get_daten()
        try:
            if dlg._nur_speichern:
                verspaetung_aktualisieren(e["id"], daten)
                self._versp_lade()
                QMessageBox.information(self, "Gespeichert", "Eintrag wurde gespeichert (kein Dokument erstellt).")
            else:
                dokument_pfad = erstelle_verspaetungs_dokument(daten)
                daten["dokument_pfad"] = dokument_pfad
                verspaetung_aktualisieren(e["id"], daten)
                self._versp_lade()
                antwort = QMessageBox.question(
                    self,
                    "Eintrag aktualisiert",
                    f"Dokument wurde neu erstellt:\n\n📄 {dokument_pfad}\n\nJetzt öffnen?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if antwort == QMessageBox.StandardButton.Yes:
                    try:
                        oeffne_versp_dokument(dokument_pfad)
                    except Exception as exc:
                        QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim Bearbeiten", str(exc))

    def _verspaetung_loeschen(self):
        e = self._versp_aktuell_eintrag()
        if not e:
            return
        antwort = QMessageBox.question(
            self, "Eintrag löschen",
            f"Protokoll-Eintrag wirklich löschen?\n\n"
            f"Mitarbeiter:  {e.get('mitarbeiter', '')}\n"
            f"Datum:         {e.get('datum', '')}\n\n"
            "⚠ Das Word-Dokument wird NICHT gelöscht.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                vdb_loeschen(e["id"])
                self._versp_lade()
            except Exception as exc:
                QMessageBox.critical(self, "Fehler", str(exc))

    def _verspaetung_oeffnen(self):
        e = self._versp_aktuell_eintrag()
        if not e:
            return
        pfad = e.get("dokument_pfad", "")
        if pfad and os.path.isfile(pfad):
            try:
                oeffne_versp_dokument(pfad)
            except Exception as exc:
                QMessageBox.warning(self, "Fehler", str(exc))
        else:
            # Kein Dokument oder Datei fehlt → Bearbeiten-Dialog zum Neu-Erstellen
            self._verspaetung_bearbeiten()

    def _verspaetung_ordner_oeffnen(self):
        from functions.verspaetung_functions import PROTOKOLL_DIR
        ordner = str(PROTOKOLL_DIR)
        os.makedirs(ordner, exist_ok=True)
        try:
            os.startfile(ordner)
        except Exception as exc:
            QMessageBox.warning(self, "Fehler", f"Ordner konnte nicht geöffnet werden:\n{exc}")

    def _verspaetung_excel_export(self):
        """Öffnet den Export-Dialog, lässt den Nutzer einen Datumsbereich wählen und speichert Excel."""
        from datetime import datetime as _dt
        dlg = _VerspaetungExportDialog(parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        datum_von, datum_bis, speicherpfad, mitarbeiter_filter = dlg.get_werte()

        try:
            eintraege = lade_verspaetungen()
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return

        # Filter nach Datumsbereich
        def _parse(d):
            try:
                return _dt.strptime(d, "%d.%m.%Y")
            except ValueError:
                return None

        gefiltert = [
            e for e in eintraege
            if (p := _parse(e.get("datum", ""))) is not None
            and datum_von <= p <= datum_bis
        ]
        if mitarbeiter_filter:
            gefiltert = [e for e in gefiltert if e.get("mitarbeiter", "").strip() == mitarbeiter_filter]
        gefiltert.sort(key=lambda e: _parse(e.get("datum", "")) or _dt.min, reverse=True)

        # ── Namens-Ähnlichkeits-Prüfung ───────────────────────────────────
        paare = _pruefe_aehnliche_namen(gefiltert)
        if paare:
            namen_dlg = _AehnlicheNamenDialog(paare, self)
            if namen_dlg.exec() != QDialog.DialogCode.Accepted:
                return
            mapping = namen_dlg.get_name_mapping()
            gefiltert = _wende_name_mapping_an(gefiltert, mapping)

        try:
            _verspaetungen_als_excel_speichern(gefiltert, speicherpfad)
        except Exception as exc:
            QMessageBox.critical(self, "Excel-Export fehlgeschlagen", str(exc))
            return

        antwort = QMessageBox.question(
            self, "Excel-Export erfolgreich",
            f"✅ {len(gefiltert)} Einträge wurden exportiert:\n\n📄 {speicherpfad}\n\nDatei jetzt öffnen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                os.startfile(speicherpfad)
            except Exception as exc:
                QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))

    def _verspaetung_excel_mail_senden(self):
        """Excel-Datei via Explorer auswählen und direkt als E-Mail in Outlook öffnen."""
        from PySide6.QtWidgets import QFileDialog
        from datetime import datetime as _dt

        # ── Namens-Ähnlichkeits-Prüfung gegen aktuelle DB-Einhalte ──────────
        try:
            alle = lade_verspaetungen()
        except Exception:
            alle = []
        if alle:
            paare = _pruefe_aehnliche_namen(alle)
            if paare:
                namen_dlg = _AehnlicheNamenDialog(paare, self)
                namen_dlg.setWindowTitle("⚠️  Ähnliche Namen in den aktuellen Daten")
                # Hinweis ergänzen: Datei wurde bereits erstellt, nur Warnung
                hinweis_extra = QLabel(
                    "Hinweis: Da eine bereits gespeicherte Excel-Datei versendet wird,\n"
                    "kann die Statistik darin nicht mehr geändert werden.\n"
                    "Zum Korrigieren zuerst einen neuen Excel-Export durchführen."
                )
                hinweis_extra.setWordWrap(True)
                hinweis_extra.setStyleSheet(
                    "color:#b71c1c; font-size:11px; font-style:italic;"
                    "background:#fff3e0; padding:6px; border-radius:4px;"
                )
                namen_dlg.layout().insertWidget(2, hinweis_extra)
                if namen_dlg.exec() != QDialog.DialogCode.Accepted:
                    return

        # ── Excel-Datei auswählen ─────────────────────────────────────────────
        start_dir = _EXCEL_STANDARD_DIR if os.path.isdir(_EXCEL_STANDARD_DIR) else ""
        excel_pfad, _ = QFileDialog.getOpenFileName(
            self,
            "Excel-Datei auswählen",
            start_dir,
            "Excel-Dateien (*.xlsx *.xls)",
        )
        if not excel_pfad:
            return

        datei_name = os.path.basename(excel_pfad)

        # ── Mail-Dialog ───────────────────────────────────────────────────────
        dlg = QDialog(self)
        dlg.setWindowTitle("📧 Verspätungs-Übersicht per E-Mail senden")
        dlg.setMinimumWidth(540)
        vl = QVBoxLayout(dlg)
        vl.setSpacing(10)
        vl.setContentsMargins(20, 20, 20, 16)

        form = QFormLayout()
        form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        emp_edit = QLineEdit("erste-hilfe-station-flughafen@drk-koeln.de")
        form.addRow("Empfänger:", emp_edit)

        betr_edit = QLineEdit(f"Verspätungs-Übersicht – {datei_name}")
        form.addRow("Betreff:", betr_edit)

        absender_edit = QLineEdit()
        absender_edit.setPlaceholderText("Vor- und Nachname …")
        form.addRow("Absender (Grüße):", absender_edit)

        body_edit = QTextEdit()
        body_edit.setMinimumHeight(160)

        def _aktualisiere_body():
            absender = absender_edit.text().strip()
            gruss_zeile = f"\n{absender}" if absender else ""
            body_edit.setPlainText(
                "Guten Tag,\n\n"
                "mit dieser E-Mail wird eine Übersicht über die Verspätungen gesendet.\n"
                f"Die Excel-Datei befindet sich im Anhang: {datei_name}\n\n"
                "Bei Rückfragen stehe ich gerne zur Verfügung.\n"
                "\nMit freundlichen Grüßen\n"
                f"{gruss_zeile}"
            )

        absender_edit.textChanged.connect(_aktualisiere_body)
        _aktualisiere_body()

        form.addRow("E-Mail-Text:", body_edit)

        anhang_lbl = QLabel(f"📎 {datei_name}")
        anhang_lbl.setStyleSheet("color:#555; font-size:11px;")
        form.addRow("Anhang:", anhang_lbl)

        vl.addLayout(form)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color:#ddd;")
        vl.addWidget(line)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        send_btn = _btn("📧  E-Mail öffnen", "#5c35cc", "#4a2aa0")
        send_btn.clicked.connect(dlg.accept)
        close_btn = _btn_light("Abbrechen")
        close_btn.clicked.connect(dlg.reject)
        btn_row.addWidget(send_btn)
        btn_row.addWidget(close_btn)
        vl.addLayout(btn_row)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            from functions.mail_functions import create_outlook_draft
            create_outlook_draft(
                to=emp_edit.text().strip(),
                subject=betr_edit.text().strip(),
                body_text=body_edit.toPlainText(),
                attachments=[excel_pfad],
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim E-Mail-Erstellen", str(exc))

    def _verspaetung_mail_senden(self):
        """E-Mail mit dem Verspätungsdokument als Anhang direkt in Outlook öffnen."""
        e = self._versp_aktuell_eintrag()
        if not e:
            return
        pfad = e.get("dokument_pfad", "")
        if not pfad or not os.path.isfile(pfad):
            QMessageBox.warning(
                self, "Kein Dokument",
                "Es ist kein Dokument für diesen Eintrag vorhanden.\n"
                "Bitte zuerst bearbeiten, um ein neues Dokument zu erstellen."
            )
            return
        # Mail-Dialog
        dlg = QDialog(self)
        dlg.setWindowTitle("📧 Verspätungsmeldung per E-Mail senden")
        dlg.setMinimumWidth(520)
        vl = QVBoxLayout(dlg)
        vl.setSpacing(10)
        vl.setContentsMargins(20, 20, 20, 16)

        form = QFormLayout()
        form.setSpacing(8)

        emp_edit = QLineEdit()
        emp_edit.setPlaceholderText("z.B. bereichsleitung@drk-koeln.de")
        form.addRow("Empfänger:", emp_edit)

        betr_edit = QLineEdit()
        betr_edit.setText(
            f"Verspätungsmeldung – {e.get('mitarbeiter', '')} – {e.get('datum', '')}"
        )
        form.addRow("Betreff:", betr_edit)

        body_edit = QTextEdit()
        vmin = e.get("verspaetung_min") or 0
        body_edit.setPlainText(
            f"Guten Tag,\n\n"
            f"anbei die Meldung über unpünktlichen Dienstantritt:\n\n"
            f"  Mitarbeiter:    {e.get('mitarbeiter', '')}\n"
            f"  Datum:          {e.get('datum', '')}\n"
            f"  Dienst:         {e.get('dienst', '')}\n"
            f"  Dienstbeginn:   {e.get('dienstbeginn', '')}\n"
            f"  Dienstantritt:  {e.get('dienstantritt', '')}\n"
            f"  Verspätung:     {vmin} Minuten\n\n"
            f"Mit freundlichen Grüßen\n"
            f"Erste-Hilfe-Station CGN"
        )
        body_edit.setMinimumHeight(180)
        form.addRow("Text:", body_edit)

        anhang_lbl = QLabel(f"📎 {os.path.basename(pfad)}")
        anhang_lbl.setStyleSheet("color:#555; font-size:11px;")
        form.addRow("Anhang:", anhang_lbl)

        vl.addLayout(form)

        btns_row = QHBoxLayout()
        btns_row.setSpacing(8)
        send_btn = _btn("📧  E-Mail öffnen", "#5c35cc", "#4a2aa0")
        send_btn.clicked.connect(dlg.accept)
        close_btn = _btn_light("Abbrechen")
        close_btn.clicked.connect(dlg.reject)
        btns_row.addStretch()
        btns_row.addWidget(send_btn)
        btns_row.addWidget(close_btn)
        vl.addLayout(btns_row)

        if dlg.exec() != QDialog.DialogCode.Accepted:
            return

        try:
            from functions.mail_functions import create_outlook_draft
            create_outlook_draft(
                to=emp_edit.text().strip(),
                subject=betr_edit.text().strip(),
                body_text=body_edit.toPlainText(),
                attachments=[pfad],
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim E-Mail-Erstellen", str(exc))

    # ── Refresh / Laden ───────────────────────────────────────────────────────

    def refresh(self):
        """Dateiliste neu laden."""
        sicherungsordner()
        self._dokumente = lade_dokumente_nach_kategorie()
        self._kat_liste_aktualisieren()
        self._zeige_kategorie(self._akt_kategorie)

    def _kat_liste_aktualisieren(self):
        """Sidebar: Anzahl der Dateien je Kategorie aktualisieren."""
        for row, kat in enumerate(KATEGORIEN):
            anzahl = len(self._dokumente.get(kat, []))
            item = self._kat_list.item(row)
            if item:
                if kat in ("Verspätung", "PSA", "Schulungen"):
                    item.setText(f"●  {kat}")
                else:
                    item.setText(f"●  {kat}  ({anzahl})")

    def _zeige_kategorie(self, kategorie: str):
        """Tabelle mit Dateien der gewählten Kategorie befüllen."""
        self._akt_kategorie = kategorie
        self._kat_label.setText(f"●  {kategorie}")
        is_stell  = (kategorie == "Stellungnahmen")
        is_versp  = (kategorie == "Verspätung")
        is_psa    = (kategorie == "PSA")
        is_schulung = (kategorie == "Schulungen")
        is_antrag = (kategorie == "Bescheinigungen und Anträge")
        is_dienstanw = (kategorie == "Dienstanweisungen")
        self._btn_stellungnahme.setVisible(is_stell)
        self._btn_web.setVisible(is_stell)
        self._tabs.setTabVisible(1, is_stell)
        self._btn_verspaetung.setVisible(is_versp)
        self._btn_stapelerfassung.setVisible(is_versp)
        self._btn_vergleich.setVisible(is_versp)
        self._btn_psa.setVisible(is_psa)
        self._btn_zuep_antrag.setVisible(is_schulung)
        self._btn_zuep_vorlagen.setVisible(is_schulung)
        self._btn_word_druck.setVisible(is_dienstanw)
        self._btn_neu.setVisible(not is_versp and not is_psa and not is_schulung and not is_stell and not is_antrag and not is_dienstanw)
        self._tabs.setTabVisible(0, not is_versp and not is_psa and not is_schulung)  # Dateien-Tab ausblenden
        self._tabs.setTabVisible(2, is_versp)
        self._tabs.setTabVisible(3, is_versp)
        self._tabs.setTabVisible(4, is_psa)
        self._tabs.setTabVisible(5, False)
        self._tabs.setTabVisible(6, False)
        self._tabs.setTabVisible(7, is_schulung)
        self._antraege_panel.setVisible(is_antrag)
        if is_psa:
            self._tabs.setCurrentIndex(4)
            self._psa_jahre_aktualisieren()
            self._psa_lade()
        elif is_versp:
            self._tabs.setCurrentIndex(2)
            self._versp_jahre_aktualisieren()
            self._versp_lade()
        elif is_schulung:
            self._tabs.setCurrentIndex(7)
            self._schulung_jahre_aktualisieren()
            self._schulung_lade()
        else:
            self._tabs.setCurrentIndex(0)

        # Filter-Bar für Dateien-Tab bei Stellungnahmen
        self._datei_filter_frame.setVisible(is_stell)
        if is_stell:
            # Jahre aus vorhandenen Dateien befüllen
            dateien = self._dokumente.get("Stellungnahmen", [])
            jahre = sorted(
                {
                    d["geaendert"].split(".")[2].split(" ")[0]
                    for d in dateien
                    if len(d.get("geaendert", "").split(".")) >= 3
                },
                reverse=True
            )
            self._datei_combo_jahr.blockSignals(True)
            self._datei_combo_jahr.clear()
            self._datei_combo_jahr.addItem("Alle", None)
            for j in jahre:
                self._datei_combo_jahr.addItem(j, j)
            self._datei_combo_jahr.blockSignals(False)
            self._datei_combo_monat.setCurrentIndex(0)

        self._datei_filter_changed()
        self._auswahl_geaendert()

    # ── Ereignis-Handler ──────────────────────────────────────────────────────

    def _kategorie_gewaehlt(self, row: int):
        if 0 <= row < len(KATEGORIEN):
            self._zeige_kategorie(KATEGORIEN[row])
        elif row == len(KATEGORIEN) + 1:  # PSA (nach Trennlinie)
            self._zeige_sonderkategorie(4, "🦺  PSA")
        elif row == len(KATEGORIEN) + 2:  # Ausdrucke
            self._zeige_sonderkategorie(5, "🖨️  Ausdrucke")
        elif row == len(KATEGORIEN) + 3:  # Laufzettel
            self._zeige_laufzettel_kategorie()

    def _zeige_sonderkategorie(self, tab_index: int, titel: str):
        """Sonderkategorie: DokumentBrowser direkt im rechten Bereich zeigen."""
        self._kat_label.setText(titel)
        self._btn_neu.setVisible(False)
        self._btn_stellungnahme.setVisible(False)
        self._btn_web.setVisible(False)
        self._btn_verspaetung.setVisible(False)
        self._btn_stapelerfassung.setVisible(False)
        self._btn_vergleich.setVisible(False)
        self._btn_psa.setVisible(False)
        self._btn_zuep_antrag.setVisible(False)
        self._btn_zuep_vorlagen.setVisible(False)
        self._btn_word_druck.setVisible(False)
        self._btn_laufzettel.setVisible(False)
        self._antraege_panel.setVisible(False)
        self._datei_filter_frame.setVisible(False)
        for i in range(7):
            self._tabs.setTabVisible(i, False)
        self._tabs.setTabVisible(tab_index, True)
        self._tabs.setCurrentIndex(tab_index)

    def _zeige_laufzettel_kategorie(self):
        """Laufzettel-Kategorie: Button anzeigen, alle anderen Elemente ausblenden."""
        self._kat_label.setText("📋  Laufzettel")
        self._btn_neu.setVisible(False)
        self._btn_stellungnahme.setVisible(False)
        self._btn_web.setVisible(False)
        self._btn_verspaetung.setVisible(False)
        self._btn_stapelerfassung.setVisible(False)
        self._btn_vergleich.setVisible(False)
        self._btn_psa.setVisible(False)
        self._btn_zuep_antrag.setVisible(False)
        self._btn_zuep_vorlagen.setVisible(False)
        self._btn_word_druck.setVisible(False)
        self._btn_laufzettel.setVisible(True)
        self._antraege_panel.setVisible(False)
        self._datei_filter_frame.setVisible(False)
        for i in range(7):
            self._tabs.setTabVisible(i, False)

    def _auswahl_geaendert(self):
        pass  # Öffnen/Bearbeiten/Umbenennen/Löschen nur über Rechtsklick-Menü

    def _aktueller_eintrag(self) -> dict | None:
        row = self._table.currentRow()
        dateien = self._dokumente.get(self._akt_kategorie, [])
        if 0 <= row < len(dateien):
            return dateien[row]
        return None

    # ── Aktionen ──────────────────────────────────────────────────────────────

    def _laufzettel_dialog_oeffnen(self):
        """Öffnet den Laufzettel-Dialog."""
        from gui.laufzettel_dialog import LaufzettelDialog
        dlg = LaufzettelDialog(self)
        dlg.exec()

    def _ordner_oeffnen(self):
        import subprocess
        subprocess.Popen(["explorer", DOKUMENTE_BASIS], shell=False)

    # ── Tagesausweis / Anträge ────────────────────────────────────────────────

    def _tagesausweis_portal_oeffnen(self):
        webbrowser.open(_TAGESAUSWEIS_URL)

    def _tagesausweis_pdf_oeffnen(self):
        if not os.path.isfile(_TAGESAUSWEIS_PDF):
            QMessageBox.warning(
                self, "Datei nicht gefunden",
                f"Das Antragsformular wurde nicht gefunden:\n{_TAGESAUSWEIS_PDF}\n\n"
                "Bitte die Datei unter Daten/Tagesausweis/ ablegen."
            )
            return
        oeffne_datei(_TAGESAUSWEIS_PDF)

    def _tagesausweis_email_senden(self):
        name, ok = QInputDialog.getText(
            self, "Mitarbeitername", "Name des Mitarbeiters:"
        )
        if not ok or not name.strip():
            return
        name = name.strip()

        # Datei-Auswahl für den Anhang
        start_dir = os.path.dirname(_TAGESAUSWEIS_PDF) if os.path.isfile(_TAGESAUSWEIS_PDF) else BASE_DIR
        anhang_pfad, _ = QFileDialog.getOpenFileName(
            self,
            "Anhang auswählen",
            start_dir,
            "Alle Dateien (*.*);;PDF-Dateien (*.pdf);;Word-Dokumente (*.docx *.doc)",
        )
        # Anhang ist optional – leerer String = kein Anhang
        if anhang_pfad == "":
            antwort = QMessageBox.question(
                self, "Ohne Anhang senden?",
                "Es wurde keine Datei ausgewählt.\nE-Mail trotzdem ohne Anhang erstellen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if antwort != QMessageBox.StandardButton.Yes:
                return

        try:
            import win32com.client  # noqa
            try:
                outlook = win32com.client.GetActiveObject("Outlook.Application")
            except Exception:
                outlook = win32com.client.Dispatch("Outlook.Application")

            mail = outlook.CreateItem(0)
            mail.Display()                     # Outlook lädt Standardsignatur
            signature = mail.HTMLBody          # enthält die geladene Signatur

            mail.To      = "registration@koeln-bonn-airport.de"
            mail.Subject = f"Tagesausweisantrag – {name}"

            body_html = (
                "<html><body style='font-family:Calibri,Arial,sans-serif;font-size:11pt;'>"
                "<p>Sehr geehrte Damen und Herren,</p>"
                f"<p>anbei der Tagesausweisantrag für Mitarbeiter <strong>{name}</strong>.</p>"
                "<p>Mit freundlichen Grüßen</p>"
                "</body></html>"
            )
            mail.HTMLBody = body_html + signature

            if anhang_pfad and os.path.isfile(anhang_pfad):
                mail.Attachments.Add(anhang_pfad)

        except ImportError:
            QMessageBox.critical(
                self, "Outlook nicht verfügbar",
                "pywin32 ist nicht installiert. Bitte mit `pip install pywin32` nachrüsten."
            )
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", str(exc))

    def _dokument_oeffnen(self):
        eintrag = self._aktueller_eintrag()
        if eintrag:
            oeffne_datei(eintrag["pfad"])

    def _dokument_bearbeiten(self):
        eintrag = self._aktueller_eintrag()
        if not eintrag:
            return
        pfad = eintrag["pfad"]
        ext = os.path.splitext(pfad)[1].lower()
        if ext not in (".docx", ".doc", ".txt"):
            QMessageBox.information(
                self, "Bearbeiten nicht möglich",
                f"Nur .docx und .txt können im Popup bearbeitet werden.\n"
                f"Bitte öffne die Datei direkt: {pfad}"
            )
            return
        dlg = _DokumentBearbeitenDialog(eintrag, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            neuer_inhalt = dlg.get_inhalt()
            try:
                # Alten Dateinamen behalten, mit neuem Inhalt neu erstellen
                alter_name = os.path.basename(pfad)
                # Kurzen Titel aus Dateinamen ableiten
                titel = os.path.splitext(alter_name)[0]
                neuer_pfad = erstelle_dokument_aus_vorlage(
                    kategorie=self._akt_kategorie,
                    titel=titel,
                    mitarbeiter="(Bearbeitung)",
                    datum=__import__("datetime").datetime.now().strftime("%d.%m.%Y"),
                    inhalt=neuer_inhalt,
                    dateiname=alter_name,
                )
                QMessageBox.information(
                    self, "Gespeichert",
                    f"Dokument wurde aktualisiert:\n{neuer_pfad}"
                )
                self.refresh()
            except Exception as e:
                QMessageBox.critical(self, "Fehler beim Speichern", str(e))

    def _neues_dokument(self, vorkategorie: str = ""):
        dlg = _NeuesDokumentDialog(vorkategorie or self._akt_kategorie, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            d = dlg.get_data()
            try:
                pfad = erstelle_dokument_aus_vorlage(
                    kategorie=d["kategorie"],
                    titel=d["titel"],
                    mitarbeiter=d["mitarbeiter"],
                    datum=d["datum"],
                    inhalt=d["inhalt"],
                )
                self.refresh()
                # Zur richtigen Kategorie wechseln
                idx = KATEGORIEN.index(d["kategorie"]) if d["kategorie"] in KATEGORIEN else 0
                self._kat_list.setCurrentRow(idx)

                antwort = QMessageBox.question(
                    self, "Dokument erstellt",
                    f"Dokument wurde erfolgreich erstellt:\n{pfad}\n\nJetzt öffnen?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                if antwort == QMessageBox.StandardButton.Yes:
                    oeffne_datei(pfad)
            except Exception as e:
                QMessageBox.critical(self, "Fehler beim Erstellen", str(e))

    def _stellungnahme_erstellen(self):
        """Öffnet den Stellungnahme-Assistenten und erstellt das Word-Dokument."""
        dlg = _StellungnahmeDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        daten = dlg.get_daten()
        try:
            intern_pfad, extern_pfad = erstelle_stellungnahme(daten)
            self.refresh()
            # Zur Stellungnahmen-Kategorie wechseln
            if "Stellungnahmen" in KATEGORIEN:
                idx = KATEGORIEN.index("Stellungnahmen")
                self._kat_list.setCurrentRow(idx)
            antwort = QMessageBox.question(
                self,
                "Stellungnahme erstellt",
                f"Die Stellungnahme wurde erfolgreich gespeichert:\n\n"
                f"📂 Intern:  {intern_pfad}\n"
                f"📂 Extern:  {extern_pfad}\n\n"
                f"Dokument jetzt öffnen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if antwort == QMessageBox.StandardButton.Yes:
                oeffne_datei(intern_pfad)
        except Exception as exc:
            QMessageBox.critical(
                self, "Fehler beim Erstellen der Stellungnahme", str(exc)
            )

    def _table_kontextmenu(self, pos):
        """Rechtsklick-Menü auf Datei-Tabelle."""
        from PySide6.QtWidgets import QMenu
        import subprocess
        row = self._table.rowAt(pos.y())
        if row < 0:
            return
        dateien = [
            d for d in self._dokumente.get(self._akt_kategorie, [])
            if self._table.item(row, 0) and
            d["name"] in (self._table.item(row, 0).text() or "")
        ]
        if not dateien:
            # Fallback: Ordner der Kategorie öffnen
            pfad = os.path.join(DOKUMENTE_BASIS, self._akt_kategorie)
        else:
            pfad = dateien[0]["pfad"]

        self._table.setCurrentCell(row, 0)
        menu = QMenu(self)
        act_explorer   = menu.addAction("📂  Im Explorer anzeigen")
        act_oeffnen    = menu.addAction("📄  Öffnen")
        menu.addSeparator()
        act_bearbeiten = menu.addAction("✏  Bearbeiten")
        act_umbenennen = menu.addAction("🔤  Umbenennen")
        act_loeschen   = menu.addAction("🗑  Löschen")
        action = menu.exec(self._table.viewport().mapToGlobal(pos))
        if action == act_explorer:
            subprocess.Popen(["explorer", "/select,", pfad])
        elif action == act_oeffnen:
            oeffne_datei(pfad)
        elif action == act_bearbeiten:
            self._dokument_bearbeiten()
        elif action == act_umbenennen:
            self._dokument_umbenennen()
        elif action == act_loeschen:
            self._dokument_loeschen()

    def _db_kontextmenu(self, pos):
        """Rechtsklick-Menü auf DB-Suche (Stellungnahmen)-Tabelle."""
        from PySide6.QtWidgets import QMenu
        row = self._db_table.rowAt(pos.y())
        if row < 0:
            return
        self._db_table.selectRow(row)

        menu = QMenu(self)
        act_oeffnen  = menu.addAction("📂  Dokument öffnen")
        act_details  = menu.addAction("🔎  Details anzeigen")
        menu.addSeparator()
        act_loeschen = menu.addAction("🗑  DB-Eintrag löschen")

        action = menu.exec(self._db_table.viewport().mapToGlobal(pos))
        if action == act_oeffnen:
            self._db_dokument_oeffnen()
        elif action == act_details:
            self._db_details_anzeigen()
        elif action == act_loeschen:
            self._db_eintrag_loeschen()

    def _versp_kontextmenu(self, pos):
        """Rechtsklick-Menü auf Verspätungs-Protokoll-Tabelle."""
        from PySide6.QtWidgets import QMenu
        row = self._versp_table.rowAt(pos.y())
        if row < 0:
            return
        self._versp_table.selectRow(row)

        menu = QMenu(self)
        act_oeffnen     = menu.addAction("📂  Dokument öffnen")
        act_bearbeiten  = menu.addAction("✏  Bearbeiten")
        menu.addSeparator()
        act_loeschen    = menu.addAction("🗑  Löschen")

        action = menu.exec(self._versp_table.viewport().mapToGlobal(pos))
        if action == act_oeffnen:
            self._verspaetung_oeffnen()
        elif action == act_bearbeiten:
            self._verspaetung_bearbeiten()
        elif action == act_loeschen:
            self._verspaetung_loeschen()

    def _psa_kontextmenu(self, pos):
        """Rechtsklick-Menü auf PSA-Protokoll-Tabelle."""
        from PySide6.QtWidgets import QMenu
        row = self._psa_table.rowAt(pos.y())
        if row < 0:
            return
        self._psa_table.selectRow(row)

        menu = QMenu(self)
        act_bearbeiten  = menu.addAction("✏  Bearbeiten")
        menu.addSeparator()
        act_loeschen    = menu.addAction("🗑  Löschen")

        action = menu.exec(self._psa_table.viewport().mapToGlobal(pos))
        if action == act_bearbeiten:
            self._psa_bearbeiten()
        elif action == act_loeschen:
            self._psa_loeschen()

    def _datei_filter_changed(self):
        """Dateitabelle nach Jahr/Monat filtern und neu befüllen."""
        kategorie = self._akt_kategorie
        alle_dateien = self._dokumente.get(kategorie, [])

        if self._datei_filter_frame.isVisible():
            jahr_filter  = self._datei_combo_jahr.currentData()
            monat_filter = self._datei_combo_monat.currentData()
            dateien = []
            for d in alle_dateien:
                g = d.get("geaendert", "")
                # Format: dd.MM.yyyy HH:mm oder dd.MM.yyyy
                parts = g.replace(" ", ".").split(".")
                try:
                    d_monat = int(parts[1]) if len(parts) > 1 else 0
                    d_jahr  = parts[2] if len(parts) > 2 else ""
                except (ValueError, IndexError):
                    d_monat, d_jahr = 0, ""
                if jahr_filter and d_jahr != jahr_filter:
                    continue
                if monat_filter and d_monat != monat_filter:
                    continue
                dateien.append(d)
        else:
            dateien = alle_dateien

        is_stell = (kategorie == "Stellungnahmen")
        if is_stell:
            self._table.setColumnCount(7)
            self._table.setHorizontalHeaderLabels(["Dateiname", "Art", "Mitarbeiter", "Flugnummer", "Erstellt am", "Zuletzt geändert", "Typ"])
            self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
            self._table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
            self._table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
            self._table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
            try:
                alle_db = db_lade_alle()
                db_lookup = {os.path.basename(e.get("pfad_intern", "")): e for e in alle_db}
            except Exception:
                db_lookup = {}
        else:
            self._table.setColumnCount(3)
            self._table.setHorizontalHeaderLabels(["Dateiname", "Zuletzt geändert", "Typ"])
            self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
            self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
            db_lookup = {}

        icon_map = {".docx": "📝", ".doc": "📝", ".pdf": "📕", ".txt": "📄"}
        self._table.setRowCount(len(dateien))
        for row, d in enumerate(dateien):
            ext = os.path.splitext(d["name"])[1].lower()
            self._table.setItem(row, 0, QTableWidgetItem(
                f"{icon_map.get(ext, '📄')}  {d['name']}"
            ))
            if is_stell:
                db_e = db_lookup.get(d["name"], {})
                self._table.setItem(row, 1, QTableWidgetItem(db_e.get("art_label", "—")))
                self._table.setItem(row, 2, QTableWidgetItem(db_e.get("mitarbeiter", "—")))
                fn = db_e.get("flugnummer", "") or "—"
                self._table.setItem(row, 3, QTableWidgetItem(fn))
                erstellt = db_e.get("erstellt_am", "") or "—"
                # Nur das Datum anzeigen (ohne Uhrzeit)
                self._table.setItem(row, 4, QTableWidgetItem(erstellt[:10] if erstellt != "—" else "—"))
                self._table.setItem(row, 5, QTableWidgetItem(d["geaendert"]))
                self._table.setItem(row, 6, QTableWidgetItem(ext.upper().lstrip(".")))
            else:
                self._table.setItem(row, 1, QTableWidgetItem(d["geaendert"]))
                self._table.setItem(row, 2, QTableWidgetItem(ext.upper().lstrip(".")))
        self._auswahl_geaendert()

    def _web_ansicht_oeffnen(self):
        """Öffnet die lokale Web-Ansicht im Standard-Browser."""
        try:
            from functions.stellungnahmen_html_export import generiere_html, html_pfad
            generiere_html()
            pfad = html_pfad()
            url = "file:///" + pfad.replace("\\", "/")
            webbrowser.open(url)
        except Exception as exc:
            QMessageBox.warning(self, "Web-Ansicht", f"Fehler beim Öffnen der Web-Ansicht:\n{exc}")

    # ── Datenbank-Browser ─────────────────────────────────────────────────────

    def _on_tab_changed(self, idx: int):
        if idx == 1:
            self._db_jahre_aktualisieren()
            self._db_lade()
        elif idx == 2:
            self._versp_jahre_aktualisieren()
            self._versp_lade()
        elif idx == 3:
            self._versp_statistik_lade()
        elif idx == 4:
            self._psa_jahre_aktualisieren()
            self._psa_lade()

    def _db_jahre_aktualisieren(self):
        """Jahr-Combobox mit vorhandenen Werten aus der DB befüllen."""
        current = self._db_combo_jahr.currentData()
        self._db_combo_jahr.blockSignals(True)
        self._db_combo_jahr.clear()
        self._db_combo_jahr.addItem("Alle", None)
        for j in db_jahre():
            self._db_combo_jahr.addItem(str(j), j)
        for i in range(self._db_combo_jahr.count()):
            if self._db_combo_jahr.itemData(i) == current:
                self._db_combo_jahr.setCurrentIndex(i)
                break
        self._db_combo_jahr.blockSignals(False)

    def _db_filter_reset(self):
        self._db_combo_jahr.blockSignals(True)
        self._db_combo_monat.blockSignals(True)
        self._db_combo_art.blockSignals(True)
        self._db_suche.blockSignals(True)
        self._db_combo_jahr.setCurrentIndex(0)
        self._db_combo_monat.setCurrentIndex(0)
        self._db_combo_art.setCurrentIndex(0)
        self._db_suche.clear()
        self._db_combo_jahr.blockSignals(False)
        self._db_combo_monat.blockSignals(False)
        self._db_combo_art.blockSignals(False)
        self._db_suche.blockSignals(False)
        self._db_lade()

    def _db_filter_changed(self):
        self._db_lade()

    def _db_lade(self):
        """Datenbank abfragen und Tabelle befüllen."""
        jahr   = self._db_combo_jahr.currentData()
        monat  = self._db_combo_monat.currentData()
        art    = self._db_combo_art.currentData()
        suche  = self._db_suche.text().strip() or None

        try:
            eintraege = db_lade_alle(monat=monat, jahr=jahr, art=art, suchtext=suche)
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return

        self._db_table.setRowCount(len(eintraege))
        self._db_eintraege = eintraege
        for row, e in enumerate(eintraege):
            self._db_table.setItem(row, 0, QTableWidgetItem(e.get("datum_vorfall", "")))
            self._db_table.setItem(row, 1, QTableWidgetItem(e.get("mitarbeiter", "")))
            self._db_table.setItem(row, 2, QTableWidgetItem(e.get("art_label", "")))
            fn = e.get("flugnummer", "")
            self._db_table.setItem(row, 3, QTableWidgetItem(fn if fn else "\u2014"))
            self._db_table.setItem(row, 4, QTableWidgetItem(e.get("verfasst_am", "")))
            erstellt = e.get("erstellt_am", "") or ""
            self._db_table.setItem(row, 5, QTableWidgetItem(erstellt[:10] if erstellt else "\u2014"))
            id_item = QTableWidgetItem(str(e.get("id", "")))
            id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._db_table.setItem(row, 6, id_item)

        n = len(eintraege)
        self._db_treffer_lbl.setText(f"{n} Eintrag{'e' if n != 1 else ''} gefunden")
        self._db_auswahl_geaendert()

    def _db_auswahl_geaendert(self):
        hat_auswahl = bool(self._db_aktuell_eintrag())
        self._db_btn_oeffnen.setEnabled(hat_auswahl)
        self._db_btn_details.setEnabled(hat_auswahl)
        self._db_btn_loeschen.setEnabled(hat_auswahl)

    def _db_aktuell_eintrag(self) -> dict | None:
        rows = self._db_table.selectedItems()
        if not rows:
            return None
        row = self._db_table.currentRow()
        try:
            return self._db_eintraege[row]
        except (AttributeError, IndexError):
            return None

    def _db_dokument_oeffnen(self):
        e = self._db_aktuell_eintrag()
        if not e:
            return
        pfad = e.get("pfad_intern", "")
        if os.path.isfile(pfad):
            oeffne_datei(pfad)
        else:
            pfad_ext = e.get("pfad_extern", "")
            if os.path.isfile(pfad_ext):
                antwort = QMessageBox.question(
                    self, "Datei nicht gefunden",
                    f"Die interne Datei wurde nicht gefunden:\n{pfad}\n\n"
                    f"Soll stattdessen die externe Kopie ge\u00f6ffnet werden?\n{pfad_ext}",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if antwort == QMessageBox.StandardButton.Yes:
                    oeffne_datei(pfad_ext)
            else:
                QMessageBox.warning(
                    self, "Datei nicht gefunden",
                    f"Das verkn\u00fcpfte Dokument wurde nicht gefunden:\n\n{pfad}\n\n"
                    "M\u00f6glicherweise wurde es verschoben oder gel\u00f6scht."
                )

    def _db_details_anzeigen(self):
        e = self._db_aktuell_eintrag()
        if not e:
            return
        _ART_MAP = {
            "flug": "\u2708\ufe0f Flug-Vorfall",
            "beschwerde": "\U0001f5e3\ufe0f Passagierbeschwerde",
            "nicht_mitgeflogen": "\U0001f6b6 Nicht mitgeflogen",
        }
        zeilen = [
            ("ID",               str(e.get("id", ""))),
            ("Erstellt am",      e.get("erstellt_am", "")),
            ("Datum Vorfall",    e.get("datum_vorfall", "")),
            ("Verfasst am",      e.get("verfasst_am", "")),
            ("Mitarbeiter",      e.get("mitarbeiter", "")),
            ("Art",              _ART_MAP.get(e.get("art", ""), e.get("art", ""))),
            ("Flugnummer",       e.get("flugnummer", "") or "\u2014"),
            ("Versp\u00e4tung",  "\u2705 Ja" if e.get("verspaetung") else "\u274c Nein"),
            ("Onblock",          e.get("onblock", "") or "\u2014"),
            ("Offblock",         e.get("offblock", "") or "\u2014"),
            ("Flugrichtung",     e.get("richtung", "") or "\u2014"),
            ("Ankunft LFZ",      e.get("ankunft_lfz", "") or "\u2014"),
            ("Auftragsende",     e.get("auftragsende", "") or "\u2014"),
            ("Paxannahme-Zeit",  e.get("paxannahme_zeit", "") or "\u2014"),
            ("Paxannahme-Ort",   e.get("paxannahme_ort", "") or "\u2014"),
            ("Sachverhalt",      e.get("sachverhalt", "") or "\u2014"),
            ("Beschwerde-Text",  e.get("beschwerde_text", "") or "\u2014"),
            ("Datei (intern)",   e.get("pfad_intern", "")),
            ("Datei (extern)",   e.get("pfad_extern", "") or "\u2014"),
        ]
        text = "\n".join(f"{k:<22} {v}" for k, v in zeilen)

        dlg = QDialog(self)
        dlg.setWindowTitle(
            f"\U0001f50e Details \u2013 {e.get('mitarbeiter', '')} ({e.get('datum_vorfall', '')})"
        )
        dlg.resize(700, 540)
        vl = QVBoxLayout(dlg)
        te = QTextEdit()
        te.setReadOnly(True)
        te.setFont(QFont("Courier New", 10))
        te.setPlainText(text)
        vl.addWidget(te)
        btns = QHBoxLayout()
        btn_oeffnen = _btn("\U0001f4c2  Dokument \u00f6ffnen", FIORI_BLUE)
        btn_oeffnen.clicked.connect(lambda: (dlg.accept(), self._db_dokument_oeffnen()))
        btns.addWidget(btn_oeffnen)
        btns.addStretch()
        close_btn = _btn_light("Schlie\u00dfen")
        close_btn.clicked.connect(dlg.accept)
        btns.addWidget(close_btn)
        vl.addLayout(btns)
        dlg.exec()

    def _db_eintrag_loeschen(self):
        e = self._db_aktuell_eintrag()
        if not e:
            return
        antwort = QMessageBox.question(
            self, "DB-Eintrag l\u00f6schen",
            f"Datensatz wirklich aus der Datenbank entfernen?\n\n"
            f"Mitarbeiter:  {e.get('mitarbeiter', '')}\n"
            f"Datum:         {e.get('datum_vorfall', '')}\n"
            f"Art:           {e.get('art_label', '')}\n\n"
            f"\u26a0 Das Word-Dokument wird NICHT gel\u00f6scht.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                db_eintrag_loeschen(e["id"])
                self._db_lade()
            except Exception as exc:
                QMessageBox.critical(self, "Fehler", str(exc))

    def _dokument_loeschen(self):
        eintrag = self._aktueller_eintrag()
        if not eintrag:
            return
        antwort = QMessageBox.question(
            self, "Dokument löschen",
            f"Dokument wirklich dauerhaft löschen?\n\n📄 {eintrag['name']}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if antwort == QMessageBox.StandardButton.Yes:
            if loesche_dokument(eintrag["pfad"]):
                self.refresh()
            else:
                QMessageBox.warning(self, "Fehler", "Datei konnte nicht gelöscht werden.")

    def _dokument_umbenennen(self):
        eintrag = self._aktueller_eintrag()
        if not eintrag:
            return
        alter_name = eintrag["name"]
        neuer_name, ok = QInputDialog.getText(
            self, "Umbenennen", "Neuer Dateiname:",
            text=alter_name
        )
        if ok and neuer_name.strip() and neuer_name.strip() != alter_name:
            neuer_name = neuer_name.strip()
            if not any(neuer_name.lower().endswith(ext)
                       for ext in (".docx", ".doc", ".pdf", ".txt")):
                neuer_name += ".docx"
            try:
                umbenennen_dokument(eintrag["pfad"], neuer_name)
                self.refresh()
            except Exception as e:
                QMessageBox.critical(self, "Fehler beim Umbenennen", str(e))

    # ── Word-Ausdruck Dienstanweisung (Freitext) ───────────────────────────

    def _dienstanweisung_word_druck(self):
        """Freitext-Dienstanweisung erstellen, in Word öffnen."""
        dlg = _DienstanweisungFreitextDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            pfad = erstelle_dienstanweisung_freitext(
                dlg.get_titel(),
                dlg.get_inhalt(),
                dlg.ausrichtung(),
                dlg.schriftgroesse(),
            )
            import subprocess
            subprocess.Popen(["start", "", pfad], shell=True)
            self.refresh()
        except Exception as exc:
            QMessageBox.critical(self, "Fehler", str(exc))


class _DienstanweisungFreitextDialog(QDialog):
    """Dialog zum Erstellen einer Dienstanweisung als Freitext."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neue Dienstanweisung erstellen")
        self.setMinimumSize(600, 580)
        self._build_ui()
        self._aktualisiere_fit()

    def _build_ui(self):
        vl = QVBoxLayout(self)
        vl.setSpacing(10)
        vl.setContentsMargins(16, 14, 16, 14)

        # Kopfzeile
        kopf = QLabel("🖨️  Neue Dienstanweisung")
        kopf.setFont(QFont("Arial", 13, QFont.Weight.Bold))
        kopf.setStyleSheet("color:#1565a8;")
        vl.addWidget(kopf)

        # Formular: Titel + Formatierung
        form = QFormLayout()
        form.setSpacing(8)

        self._edit_titel = QLineEdit()
        self._edit_titel.setPlaceholderText("z. B.  Verhalten am Flugsteig")
        self._edit_titel.textChanged.connect(self._aktualisiere_fit)
        form.addRow("Titel:", self._edit_titel)

        self._combo_ausrichtung = QComboBox()
        self._combo_ausrichtung.addItem("Hochformat A4", "hoch")
        self._combo_ausrichtung.addItem("Querformat A4", "quer")
        self._combo_ausrichtung.currentIndexChanged.connect(self._aktualisiere_fit)
        form.addRow("Ausrichtung:", self._combo_ausrichtung)

        self._spin_groesse = QSpinBox()
        self._spin_groesse.setRange(8, 20)
        self._spin_groesse.setValue(11)
        self._spin_groesse.setSuffix(" pt")
        self._spin_groesse.valueChanged.connect(self._aktualisiere_fit)
        form.addRow("Schriftgröße:", self._spin_groesse)

        vl.addLayout(form)

        # Textfeld
        lbl_text = QLabel("Inhalt der Dienstanweisung:")
        lbl_text.setStyleSheet("font-weight:bold; font-size:12px;")
        vl.addWidget(lbl_text)

        self._edit_inhalt = QTextEdit()
        self._edit_inhalt.setPlaceholderText(
            "Text hier eingeben ...\n"
            "Jede neue Zeile wird als eigener Absatz übernommen."
        )
        self._edit_inhalt.setMinimumHeight(220)
        self._edit_inhalt.textChanged.connect(self._aktualisiere_fit)
        vl.addWidget(self._edit_inhalt, stretch=1)

        # A4-Passt-Anzeige
        self._lbl_fit = QLabel()
        self._lbl_fit.setWordWrap(True)
        self._lbl_fit.setStyleSheet(
            "background:#f5f5f5; border:1px solid #ddd; "
            "border-radius:4px; padding:7px; font-size:12px;"
        )
        vl.addWidget(self._lbl_fit)

        # Hinweis
        hint = QLabel(
            "Word wird vor dem Drucken geöffnet. "
            "Das Dokument wird in 'Dienstanweisungen' gespeichert."
        )
        hint.setStyleSheet("color:#666; font-size:11px;")
        hint.setWordWrap(True)
        vl.addWidget(hint)

        # Buttons
        btns = QHBoxLayout()
        ok_btn = QPushButton("✅  In Word öffnen")
        ok_btn.setStyleSheet(
            "background:#1565a8; color:white; font-weight:bold; "
            "padding:7px 18px; border-radius:5px; font-size:12px;"
        )
        ok_btn.clicked.connect(self.accept)
        ab_btn = QPushButton("Abbrechen")
        ab_btn.setStyleSheet("padding:7px 14px; border-radius:5px; font-size:12px;")
        ab_btn.clicked.connect(self.reject)
        btns.addStretch()
        btns.addWidget(ok_btn)
        btns.addWidget(ab_btn)
        vl.addLayout(btns)

    def _aktualisiere_fit(self):
        text = self._edit_inhalt.toPlainText()
        passt, hinweis, _, _ = dienstanweisung_text_passt(
            text,
            self.ausrichtung(),
            self.schriftgroesse(),
        )
        farbe = "#1b5e20" if passt else "#b71c1c"
        self._lbl_fit.setStyleSheet(
            f"background:#f5f5f5; border:1px solid #ddd; "
            f"border-radius:4px; padding:7px; font-size:12px; color:{farbe};"
        )
        self._lbl_fit.setText(hinweis)

    def get_titel(self) -> str:
        return self._edit_titel.text().strip()

    def get_inhalt(self) -> str:
        return self._edit_inhalt.toPlainText()

    def ausrichtung(self) -> str:
        return self._combo_ausrichtung.currentData()

    def schriftgroesse(self) -> int:
        return self._spin_groesse.value()
