"""
Stapelerfassung von Verspätungen aus mehreren Dienstplan-Dateien.

Workflow (vom Nutzer Schritt für Schritt abarbeitbar):
  1) Mehrere Dienstplan-Excel-Dateien eines Zeitraums (z. B. eines Monats)
     auswählen. Jede Datei enthält die Dienste EINES Tages (Tag- + Nachtschicht).
  2) Für jede Datei wird automatisch versucht, das Datum zu erkennen –
     der Nutzer kann es vor dem Einlesen noch korrigieren.
  3) Aus allen Dateien wird eine gemeinsame Liste aller eingeteilten
     Mitarbeiter (Datum + Dienst + Soll-Beginn) gebildet.
  4) Der Nutzer arbeitet diese Liste Zeile für Zeile ab: pro Zeile entweder
     "Erfassen" (öffnet den normalen Verspätungs-Dialog vorbefüllt) oder
     "Kein Vorfall" (überspringen). Jede Erfassung wird SOFORT gespeichert –
     der Nutzer behält dadurch jederzeit volle Kontrolle und kann die Liste
     bei Bedarf unterbrechen und später fortsetzen.
"""
from datetime import datetime

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QLineEdit, QComboBox,
    QStackedWidget, QWidget, QDateEdit, QCheckBox, QFileDialog, QMenu,
    QCompleter,
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QFont, QColor

from config import FIORI_BLUE, FIORI_TEXT

from functions.dienstplan_parser import DienstplanParser
from functions.verspaetung_db import (
    verspaetung_speichern,
    verspaetung_aktualisieren,
    lade_verspaetungen_fuer_datum,
    lade_verspaetungen,
)
from functions.verspaetung_functions import (
    erstelle_verspaetungs_dokument,
    oeffne_dokument as oeffne_versp_dokument,
    dienstbeginn_fuer,
)


# ══════════════════════════════════════════════════════════════════════════════
#  Hilfsfunktionen
# ══════════════════════════════════════════════════════════════════════════════

def _kanonischer_dienst(kategorie: str | None, start_zeit: str | None) -> str:
    """Bildet ein beliebiges Dienstplan-Kürzel (T, T10, N, N10, DT, DN, NF, ...)
    auf eines der vier vom Verspätungs-Formular unterstützten Kürzel ab
    (T | T10 | N | N10), anhand der Soll-Startzeit."""
    kat = (kategorie or "").upper()
    if kat in ("T", "T10", "N", "N10"):
        return kat
    stunde = None
    if start_zeit and ":" in str(start_zeit):
        try:
            stunde = int(str(start_zeit).split(":")[0])
        except Exception:
            stunde = None
    ist_nacht = (
        kat.startswith("N") or kat.startswith("DN") or kat.startswith("S")
        or (stunde is not None and stunde >= 14)
    )
    if ist_nacht:
        return "N10" if (stunde is not None and stunde >= 20) else "N"
    return "T10" if (stunde is not None and stunde >= 8) else "T"


def _iso_aus_de_datum(datum_de: str) -> str | None:
    """'dd.MM.yyyy' -> 'yyyy-MM-dd'."""
    try:
        teile = datum_de.split(".")
        return f"{teile[2]}-{teile[1]}-{teile[0]}"
    except Exception:
        return None


def _datum_sortierschluessel(datum_de: str):
    try:
        return datetime.strptime(datum_de, "%d.%m.%Y")
    except Exception:
        return datetime.max


_DIENST_REIHENFOLGE = {"T": 0, "T10": 1, "N": 2, "N10": 3}

_STATUS_INFO = {
    "offen":         ("○ Offen",             "#ffffff"),
    "vorhanden":     ("🔵 Bereits in DB",     "#e3f2fd"),
    "erfasst":       ("✅ Erfasst",           "#e8f5e9"),
    "uebersprungen": ("➖ Kein Vorfall",       "#f0f0f0"),
}


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog
# ══════════════════════════════════════════════════════════════════════════════

class StapelerfassungDialog(QDialog):
    """Mehrstufiger Workflow-Dialog für die Stapelerfassung von Verspätungen."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📚 Stapelerfassung – Verspätungen aus Dienstplänen")
        self.resize(1150, 720)

        # Dateien (Seite 1): {'pfad','name','parse','datum_edit'(QDateEdit),'fehler'}
        self._dateien: list[dict] = []
        # Master-Zeilenliste (Seite 2), Schlüssel (datum, mitarbeiter, kategorie) -> dict
        self._alle_zeilen: dict[tuple, dict] = {}
        # Aktuell sichtbare (gefilterte) Zeilen, Index == Tabellenzeile
        self._sichtbare_zeilen: list[dict] = []

        self._build_ui()

    # ── UI-Aufbau ─────────────────────────────────────────────────────────────

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 14)
        layout.setSpacing(10)

        title = QLabel("📚 Stapelerfassung – Verspätungen aus mehreren Dienstplänen")
        title.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        title.setStyleSheet(f"color:{FIORI_BLUE};")
        layout.addWidget(title)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_seite_dateien())
        self._stack.addWidget(self._build_seite_liste())
        layout.addWidget(self._stack, 1)

    # ── Seite 1: Dienstplan-Dateien auswählen ────────────────────────────────

    def _build_seite_dateien(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(10)

        info = QLabel(
            "1️⃣ Wähle die Dienstplan-Excel-Dateien eines Zeitraums aus "
            "(z. B. alle Tage eines Monats). Jede Datei enthält die Dienste "
            "<b>eines</b> Tages – Tag- und Nachtschicht zusammen. "
            "Das Datum je Datei wird automatisch erkannt und kann unten "
            "korrigiert werden."
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "background:#e3f2fd; color:#154360; border-radius:4px;"
            "padding:8px 12px; font-size:12px;"
        )
        v.addWidget(info)

        btn_row = QHBoxLayout()
        btn_auswaehlen = QPushButton("📂  Dienstplan-Dateien auswählen …")
        btn_auswaehlen.setFixedHeight(32)
        btn_auswaehlen.setStyleSheet(
            f"QPushButton{{background:{FIORI_BLUE};color:white;border:none;"
            "border-radius:4px;padding:4px 14px;font-size:12px;}"
            "QPushButton:hover{background:#0057b8;}"
        )
        btn_auswaehlen.clicked.connect(self._dateien_hinzufuegen)
        btn_row.addWidget(btn_auswaehlen)

        btn_leeren = QPushButton("🗑  Alle entfernen")
        btn_leeren.setFixedHeight(32)
        btn_leeren.setStyleSheet(
            "QPushButton{background:#eee;color:#333;border:none;"
            "border-radius:4px;padding:4px 14px;font-size:12px;}"
            "QPushButton:hover{background:#ddd;}"
        )
        btn_leeren.clicked.connect(self._dateien_leeren)
        btn_row.addWidget(btn_leeren)
        btn_row.addStretch()
        v.addLayout(btn_row)

        self._datei_table = QTableWidget()
        self._datei_table.setColumnCount(4)
        self._datei_table.setHorizontalHeaderLabels(
            ["Datei", "Datum", "Gefundene Mitarbeiter", ""]
        )
        hh = self._datei_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._datei_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._datei_table.verticalHeader().setVisible(False)
        self._datei_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        v.addWidget(self._datei_table, 1)

        nav = QHBoxLayout()
        nav.addStretch()
        btn_abbrechen = QPushButton("Abbrechen")
        btn_abbrechen.setFixedHeight(32)
        btn_abbrechen.clicked.connect(self.reject)
        nav.addWidget(btn_abbrechen)
        self._btn_weiter = QPushButton("Weiter – Einlesen  ▶")
        self._btn_weiter.setFixedHeight(32)
        self._btn_weiter.setStyleSheet(
            f"QPushButton{{background:{FIORI_BLUE};color:white;border:none;"
            "border-radius:4px;padding:4px 18px;font-size:12px;font-weight:bold;}"
            "QPushButton:hover{background:#0057b8;}"
            "QPushButton:disabled{background:#bbb;color:#888;}"
        )
        self._btn_weiter.setEnabled(False)
        self._btn_weiter.clicked.connect(self._weiter_zu_liste)
        nav.addWidget(self._btn_weiter)
        v.addLayout(nav)

        return w

    def _dateien_hinzufuegen(self):
        pfade, _ = QFileDialog.getOpenFileNames(
            self, "Dienstplan-Dateien auswählen", "",
            "Excel-Dateien (*.xlsx)"
        )
        if not pfade:
            return
        bekannte_pfade = {d["pfad"] for d in self._dateien}
        for pfad in pfade:
            if pfad in bekannte_pfade:
                continue
            import os
            eintrag = {"pfad": pfad, "name": os.path.basename(pfad), "fehler": None}
            try:
                ergebnis = DienstplanParser(pfad, alle_anzeigen=False).parse()
                eintrag["parse"] = ergebnis
                if not ergebnis.get("success"):
                    eintrag["fehler"] = ergebnis.get("error") or "Unbekannter Fehler"
            except Exception as exc:
                eintrag["parse"] = {"success": False, "betreuer": [], "dispo": [], "datum": None}
                eintrag["fehler"] = str(exc)
            gefundenes_datum = (eintrag["parse"] or {}).get("datum")
            qdate = QDate.currentDate()
            if gefundenes_datum:
                try:
                    t = gefundenes_datum.split(".")
                    qdate = QDate(int(t[2]), int(t[1]), int(t[0]))
                except Exception:
                    pass
            eintrag["datum_erkannt"] = bool(gefundenes_datum)
            de = QDateEdit(qdate)
            de.setCalendarPopup(True)
            de.setDisplayFormat("dd.MM.yyyy")
            eintrag["datum_edit"] = de
            self._dateien.append(eintrag)
        self._datei_tabelle_neu_aufbauen()

    def _datei_entfernen(self, pfad: str):
        self._dateien = [d for d in self._dateien if d["pfad"] != pfad]
        self._datei_tabelle_neu_aufbauen()

    def _dateien_leeren(self):
        self._dateien = []
        self._datei_tabelle_neu_aufbauen()

    def _datei_tabelle_neu_aufbauen(self):
        self._datei_table.setRowCount(len(self._dateien))
        for row, d in enumerate(self._dateien):
            item_name = QTableWidgetItem(d["name"])
            if d["fehler"]:
                item_name.setForeground(QColor("#a00"))
                item_name.setToolTip(f"Fehler beim Einlesen:\n{d['fehler']}")
            self._datei_table.setItem(row, 0, item_name)

            self._datei_table.setCellWidget(row, 1, d["datum_edit"])
            if not d["datum_erkannt"] and not d["fehler"]:
                d["datum_edit"].setStyleSheet("background:#fff3cd;")
                d["datum_edit"].setToolTip(
                    "Datum konnte nicht automatisch erkannt werden – bitte prüfen."
                )

            if d["fehler"]:
                anzahl_text = "⚠ Fehler beim Einlesen"
            else:
                p = d.get("parse") or {}
                anzahl = len(p.get("betreuer", [])) + len(p.get("dispo", []))
                anzahl_text = f"{anzahl} Mitarbeiter"
            item_anzahl = QTableWidgetItem(anzahl_text)
            if d["fehler"]:
                item_anzahl.setForeground(QColor("#a00"))
            self._datei_table.setItem(row, 2, item_anzahl)

            btn_entfernen = QPushButton("✖")
            btn_entfernen.setFixedWidth(30)
            btn_entfernen.setToolTip("Datei aus der Auswahl entfernen")
            btn_entfernen.clicked.connect(
                lambda checked=False, p=d["pfad"]: self._datei_entfernen(p)
            )
            self._datei_table.setCellWidget(row, 3, btn_entfernen)

        gueltige = [d for d in self._dateien if not d["fehler"]]
        self._btn_weiter.setEnabled(len(gueltige) > 0)

    # ── Seite 2: Liste abarbeiten ─────────────────────────────────────────────

    def _build_seite_liste(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(8)

        info = QLabel(
            "2️⃣ Arbeite die Liste ab: Für jede Zeile entweder <b>✏ Erfassen</b> "
            "(öffnet den bekannten Verspätungs-Dialog vorbefüllt mit Datum, "
            "Dienst und Soll-Beginn – Ist-Zeit und Begründung trägst du dort ein) "
            "oder <b>➖ Kein Vorfall</b>, wenn der Mitarbeiter pünktlich war. "
            "Jede Erfassung wird sofort gespeichert."
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "background:#fff8e1; color:#5a3e00; border-radius:4px;"
            "padding:8px 12px; font-size:12px;"
        )
        v.addWidget(info)

        schicht_row = QHBoxLayout()
        schicht_row.addWidget(QLabel("Schichtleiter/in (für »Aufgenommen von«):"))
        self._schichtleiter_edit = QLineEdit()
        self._schichtleiter_edit.setPlaceholderText("Name Schichtleiter/in – gilt für die gesamte Sitzung")
        self._schichtleiter_edit.setMinimumWidth(260)
        try:
            bekannte_namen = sorted({
                e.get("aufgenommen_von", "").strip()
                for e in lade_verspaetungen()
                if e.get("aufgenommen_von", "").strip()
            })
        except Exception:
            bekannte_namen = []
        if bekannte_namen:
            completer = QCompleter(bekannte_namen, self._schichtleiter_edit)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            self._schichtleiter_edit.setCompleter(completer)
        schicht_row.addWidget(self._schichtleiter_edit)
        schicht_row.addStretch()
        v.addLayout(schicht_row)

        filter_row = QHBoxLayout()
        filter_row.addWidget(QLabel("Suche:"))
        self._filter_suche = QLineEdit()
        self._filter_suche.setPlaceholderText("Mitarbeiter …")
        self._filter_suche.setMinimumWidth(180)
        self._filter_suche.textChanged.connect(self._tabelle_neu_aufbauen)
        filter_row.addWidget(self._filter_suche)

        filter_row.addWidget(QLabel("Datum:"))
        self._filter_datum = QComboBox()
        self._filter_datum.setMinimumWidth(120)
        self._filter_datum.currentIndexChanged.connect(self._tabelle_neu_aufbauen)
        filter_row.addWidget(self._filter_datum)

        self._filter_nur_offene = QCheckBox("Nur offene Einträge anzeigen")
        self._filter_nur_offene.setChecked(True)
        self._filter_nur_offene.setToolTip(
            "Blendet bereits erfasste und übersprungene Zeilen aus dieser Sitzung aus.\n"
            "Bereits in der Datenbank vorhandene Einträge (🔵) werden trotzdem\n"
            "immer angezeigt, damit sie nicht übersehen werden."
        )
        self._filter_nur_offene.toggled.connect(self._tabelle_neu_aufbauen)
        filter_row.addWidget(self._filter_nur_offene)
        filter_row.addStretch()

        self._fortschritt_lbl = QLabel()
        self._fortschritt_lbl.setStyleSheet("color:#555; font-size:11px;")
        filter_row.addWidget(self._fortschritt_lbl)
        v.addLayout(filter_row)

        self._liste_table = QTableWidget()
        self._liste_table.setColumnCount(8)
        self._liste_table.setHorizontalHeaderLabels([
            "Status", "Datum", "Dienst", "Mitarbeiter", "Beginn (Soll)",
            "Zeit (Dienstplan)", "Notiz", "Aktionen",
        ])
        hh = self._liste_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        self._liste_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._liste_table.verticalHeader().setVisible(False)
        self._liste_table.setAlternatingRowColors(True)
        self._liste_table.setStyleSheet("QTableWidget{border:1px solid #ddd;font-size:12px;}")
        self._liste_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._liste_table.customContextMenuRequested.connect(self._kontextmenu)
        v.addWidget(self._liste_table, 1)

        nav = QHBoxLayout()
        btn_zurueck = QPushButton("◀  Zurück (Dateien ändern)")
        btn_zurueck.setFixedHeight(32)
        btn_zurueck.clicked.connect(lambda: self._stack.setCurrentIndex(0))
        nav.addWidget(btn_zurueck)
        nav.addStretch()
        btn_schliessen = QPushButton("Schließen")
        btn_schliessen.setFixedHeight(32)
        btn_schliessen.setStyleSheet(
            f"QPushButton{{background:{FIORI_BLUE};color:white;border:none;"
            "border-radius:4px;padding:4px 18px;font-size:12px;font-weight:bold;}"
            "QPushButton:hover{background:#0057b8;}"
        )
        btn_schliessen.clicked.connect(self._schliessen)
        nav.addWidget(btn_schliessen)
        v.addLayout(nav)

        return w

    # ── Schritt: Dateien einlesen → Liste bilden ─────────────────────────────

    def _weiter_zu_liste(self):
        gueltige = [d for d in self._dateien if not d["fehler"]]
        if not gueltige:
            QMessageBox.warning(self, "Keine gültigen Dateien", "Es wurden keine gültigen Dienstplan-Dateien gefunden.")
            return

        # Doppelte Datumswerte über mehrere Dateien erkennen
        daten_zaehler: dict[str, int] = {}
        for d in gueltige:
            ds = d["datum_edit"].date().toString("dd.MM.yyyy")
            daten_zaehler[ds] = daten_zaehler.get(ds, 0) + 1
        doppelte = [ds for ds, c in daten_zaehler.items() if c > 1]
        if doppelte:
            antwort = QMessageBox.question(
                self, "Doppeltes Datum",
                "Folgende Datumswerte sind mehreren Dateien zugeordnet:\n\n"
                + "\n".join(f"  • {ds}" for ds in sorted(doppelte))
                + "\n\nTrotzdem fortfahren?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if antwort != QMessageBox.StandardButton.Yes:
                return

        neue_zeilen: dict[tuple, dict] = {}
        for d in gueltige:
            datum_str = d["datum_edit"].date().toString("dd.MM.yyyy")
            ergebnis = d.get("parse") or {}
            personen = list(ergebnis.get("betreuer", [])) + list(ergebnis.get("dispo", []))
            for person in personen:
                kategorie = person.get("dienst_kategorie")
                if not kategorie:
                    continue
                start_zeit = person.get("start_zeit")
                canon = _kanonischer_dienst(kategorie, start_zeit)
                # Soll-Beginn = offizielle Standardzeit der Dienstart (nicht der
                # rohe Excel-Wert, der bereits eine dokumentierte Abweichung sein kann)
                soll_beginn = dienstbeginn_fuer(canon)
                mitarbeiter = f"{person.get('nachname', '').strip()}, {person.get('vorname', '').strip()}"
                schluessel = (datum_str, mitarbeiter.lower(), canon)

                # Bereits bekannte Zeile (z. B. beim erneuten Einlesen) wiederverwenden,
                # damit ein bereits erfasster/übersprungener Status erhalten bleibt.
                vorhandene = self._alle_zeilen.get(schluessel)
                if vorhandene:
                    neue_zeilen[schluessel] = vorhandene
                    continue

                neue_zeilen[schluessel] = {
                    "datum": datum_str,
                    "kategorie": kategorie,
                    "dienst_kanonisch": canon,
                    "mitarbeiter": mitarbeiter,
                    "soll_beginn": soll_beginn,
                    "excel_beginn": start_zeit,
                    "notiz": (person.get("notiz") or "").strip(),
                    "status": "offen",
                    "versp_id": None,
                    "bestehender_eintrag": None,
                    "quelle_datei": d["name"],
                }

        # Bereits in der DB vorhandene Einträge erkennen (je Datum einmal abfragen)
        for datum_str in {z["datum"] for z in neue_zeilen.values()}:
            iso = _iso_aus_de_datum(datum_str)
            if not iso:
                continue
            try:
                vorhandene_eintraege = lade_verspaetungen_fuer_datum(iso)
            except Exception:
                vorhandene_eintraege = []
            nach_name = {}
            for e in vorhandene_eintraege:
                nach_name.setdefault(e.get("mitarbeiter", "").strip().lower(), e)
            for schluessel, zeile in neue_zeilen.items():
                if zeile["datum"] != datum_str or zeile["status"] != "offen":
                    continue
                treffer = nach_name.get(zeile["mitarbeiter"].lower())
                if treffer:
                    zeile["status"] = "vorhanden"
                    zeile["versp_id"] = treffer["id"]
                    zeile["bestehender_eintrag"] = treffer

        self._alle_zeilen = neue_zeilen
        self._filter_datum_befuellen()
        self._stack.setCurrentIndex(1)
        self._tabelle_neu_aufbauen()

    def _filter_datum_befuellen(self):
        aktuell = self._filter_datum.currentData()
        daten_sortiert = sorted(
            {z["datum"] for z in self._alle_zeilen.values()},
            key=_datum_sortierschluessel,
        )
        self._filter_datum.blockSignals(True)
        self._filter_datum.clear()
        self._filter_datum.addItem("Alle Tage", None)
        for ds in daten_sortiert:
            self._filter_datum.addItem(ds, ds)
        idx = self._filter_datum.findData(aktuell)
        self._filter_datum.setCurrentIndex(idx if idx >= 0 else 0)
        self._filter_datum.blockSignals(False)

    # ── Tabelle (Seite 2) ─────────────────────────────────────────────────────

    def _gefilterte_zeilen(self) -> list[dict]:
        zeilen = sorted(
            self._alle_zeilen.values(),
            key=lambda z: (
                _datum_sortierschluessel(z["datum"]),
                _DIENST_REIHENFOLGE.get(z["dienst_kanonisch"], 9),
                z["mitarbeiter"],
            ),
        )
        suchtext = self._filter_suche.text().strip().lower()
        datum_filter = self._filter_datum.currentData()
        nur_offene = self._filter_nur_offene.isChecked()
        ergebnis = []
        for z in zeilen:
            if suchtext and suchtext not in z["mitarbeiter"].lower():
                continue
            if datum_filter and z["datum"] != datum_filter:
                continue
            # Bereits in der DB vorhandene Einträge ("vorhanden") bleiben trotz
            # aktivem Filter sichtbar - nur wirklich in dieser Sitzung abgeschlossene
            # Zeilen (erfasst/übersprungen) werden ausgeblendet.
            if nur_offene and z["status"] not in ("offen", "vorhanden"):
                continue
            ergebnis.append(z)
        return ergebnis

    def _tabelle_neu_aufbauen(self):
        self._sichtbare_zeilen = self._gefilterte_zeilen()
        self._liste_table.setRowCount(len(self._sichtbare_zeilen))
        for row, z in enumerate(self._sichtbare_zeilen):
            status_text, bg = _STATUS_INFO.get(z["status"], ("○ Offen", "#ffffff"))
            for col, text in enumerate([
                status_text, z["datum"], z["kategorie"], z["mitarbeiter"],
            ]):
                item = QTableWidgetItem(text)
                item.setBackground(QColor(bg))
                if col == 3:
                    item.setToolTip(f"Quelle: {z['quelle_datei']}")
                self._liste_table.setItem(row, col if col < 3 else 3, item)

            beginn_item = QTableWidgetItem(z["soll_beginn"] or "?")
            beginn_item.setBackground(QColor(bg))
            self._liste_table.setItem(row, 4, beginn_item)

            excel_zeit = z.get("excel_beginn")
            excel_item = QTableWidgetItem(excel_zeit or "–")
            excel_item.setBackground(QColor(bg))
            if excel_zeit and excel_zeit != z["soll_beginn"]:
                excel_item.setForeground(QColor("#b05a00"))
                excel_item.setToolTip(
                    "Weicht vom Soll-Beginn ab – im Dienstplan hinterlegte Zeit "
                    "(evtl. bereits die tatsächliche Ankunftszeit)."
                )
            elif not excel_zeit:
                excel_item.setToolTip("Kein Wert im Dienstplan hinterlegt.")
            self._liste_table.setItem(row, 5, excel_item)

            notiz_item = QTableWidgetItem(z.get("notiz") or "")
            notiz_item.setBackground(QColor(bg))
            if z.get("notiz"):
                notiz_item.setToolTip(z["notiz"])
            self._liste_table.setItem(row, 6, notiz_item)

            aktionen = QWidget()
            al = QHBoxLayout(aktionen)
            al.setContentsMargins(2, 2, 2, 2)
            al.setSpacing(4)
            erfassen_text = "✏ Bearbeiten" if z["status"] in ("erfasst", "vorhanden") else "✏ Erfassen"
            btn_erfassen = QPushButton(erfassen_text)
            btn_erfassen.setStyleSheet(
                f"QPushButton{{background:{FIORI_BLUE};color:white;border:none;"
                "border-radius:3px;padding:3px 8px;font-size:11px;}"
                "QPushButton:hover{background:#0057b8;}"
            )
            btn_erfassen.clicked.connect(lambda checked=False, r=row: self._zeile_bearbeiten(r))
            al.addWidget(btn_erfassen)

            if z["status"] not in ("erfasst", "vorhanden"):
                btn_ueberspringen = QPushButton("➖ Kein Vorfall")
                btn_ueberspringen.setStyleSheet(
                    "QPushButton{background:#eee;color:#333;border:none;"
                    "border-radius:3px;padding:3px 8px;font-size:11px;}"
                    "QPushButton:hover{background:#ddd;}"
                )
                btn_ueberspringen.clicked.connect(lambda checked=False, r=row: self._zeile_ueberspringen(r))
                al.addWidget(btn_ueberspringen)
            self._liste_table.setCellWidget(row, 7, aktionen)

        self._fortschritt_aktualisieren()

    def _fortschritt_aktualisieren(self):
        gesamt = len(self._alle_zeilen)
        offen = sum(1 for z in self._alle_zeilen.values() if z["status"] == "offen")
        erfasst = sum(1 for z in self._alle_zeilen.values() if z["status"] == "erfasst")
        vorhanden = sum(1 for z in self._alle_zeilen.values() if z["status"] == "vorhanden")
        uebersprungen = sum(1 for z in self._alle_zeilen.values() if z["status"] == "uebersprungen")
        self._fortschritt_lbl.setText(
            f"Gesamt: {gesamt}   ○ Offen: {offen}   ✅ Erfasst: {erfasst}   "
            f"🔵 Bereits in DB: {vorhanden}   ➖ Kein Vorfall: {uebersprungen}"
        )

    def _kontextmenu(self, pos):
        row = self._liste_table.rowAt(pos.y())
        if row < 0 or row >= len(self._sichtbare_zeilen):
            return
        z = self._sichtbare_zeilen[row]
        menu = QMenu(self)
        reset_action = menu.addAction("↺ Workflow-Status auf 'Offen' zurücksetzen")
        reset_action.setEnabled(z["status"] == "uebersprungen")
        gewaehlt = menu.exec(self._liste_table.viewport().mapToGlobal(pos))
        if gewaehlt == reset_action:
            z["status"] = "offen"
            self._tabelle_neu_aufbauen()

    # ── Zeilen-Aktionen ───────────────────────────────────────────────────────

    def _zeile_bearbeiten(self, row: int):
        if row < 0 or row >= len(self._sichtbare_zeilen):
            return
        z = self._sichtbare_zeilen[row]
        from gui.mitarbeiter_dokumente import _VerspaetungDialog

        soll = z["soll_beginn"] or dienstbeginn_fuer(z["dienst_kanonisch"])
        vorbefuellung = {
            "mitarbeiter": z["mitarbeiter"],
            "datum": z["datum"],
            "dienst": z["dienst_kanonisch"],
            "dienstbeginn": soll,
            # Im Dienstplan hinterlegte Zeit ist oft schon die tatsächliche Ankunft
            "dienstantritt": z.get("excel_beginn") or soll,
        }
        if z.get("notiz"):
            vorbefuellung["begruendung"] = z["notiz"]
        schichtleiter = self._schichtleiter_edit.text().strip()
        if schichtleiter:
            vorbefuellung["aufgenommen_von"] = schichtleiter
        bestehend = z.get("bestehender_eintrag")
        if bestehend:
            vorbefuellung.update({
                "dienst": bestehend.get("dienst") or vorbefuellung["dienst"],
                "dienstbeginn": bestehend.get("dienstbeginn") or vorbefuellung["dienstbeginn"],
                "dienstantritt": bestehend.get("dienstantritt") or vorbefuellung["dienstantritt"],
                "begruendung": bestehend.get("begruendung", ""),
                "aufgenommen_von": bestehend.get("aufgenommen_von", ""),
            })

        dlg = _VerspaetungDialog(daten=vorbefuellung, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        daten = dlg.get_daten()
        try:
            if dlg._nur_speichern:
                if z["versp_id"] is not None:
                    verspaetung_aktualisieren(z["versp_id"], daten)
                else:
                    z["versp_id"] = verspaetung_speichern(daten)
            else:
                dokument_pfad = erstelle_verspaetungs_dokument(daten)
                daten["dokument_pfad"] = dokument_pfad
                if z["versp_id"] is not None:
                    verspaetung_aktualisieren(z["versp_id"], daten)
                else:
                    z["versp_id"] = verspaetung_speichern(daten)
                antwort = QMessageBox.question(
                    self, "Dokument erstellt",
                    f"Das Dokument wurde erstellt und gespeichert:\n\n📄 {dokument_pfad}\n\n"
                    "Dokument jetzt öffnen (drucken)?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if antwort == QMessageBox.StandardButton.Yes:
                    try:
                        oeffne_versp_dokument(dokument_pfad)
                    except Exception as exc:
                        QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))
            z["status"] = "erfasst"
            z["bestehender_eintrag"] = daten
        except Exception as exc:
            QMessageBox.critical(self, "Fehler beim Speichern", str(exc))
            return
        self._tabelle_neu_aufbauen()

    def _zeile_ueberspringen(self, row: int):
        if row < 0 or row >= len(self._sichtbare_zeilen):
            return
        self._sichtbare_zeilen[row]["status"] = "uebersprungen"
        self._tabelle_neu_aufbauen()

    # ── Abschluss ─────────────────────────────────────────────────────────────

    def _schliessen(self):
        offen = sum(1 for z in self._alle_zeilen.values() if z["status"] == "offen")
        if offen > 0:
            antwort = QMessageBox.question(
                self, "Noch offene Einträge",
                f"Es sind noch {offen} Einträge offen (weder erfasst noch als "
                "'Kein Vorfall' markiert).\n\nStapelerfassung trotzdem schließen?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if antwort != QMessageBox.StandardButton.Yes:
                return
        self.accept()
