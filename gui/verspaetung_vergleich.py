"""
Verspätungs-Vergleich zweier Zeiträume.

Vergleicht je Mitarbeiter die Anzahl und durchschnittliche Dauer der
Verspätungen zwischen zwei Monaten und zeigt an, ob sich die Pünktlichkeit
verbessert oder verschlechtert hat (Tabelle + Balkendiagramm + Excel-Export).
"""
import os
from collections import defaultdict
from datetime import date

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QFileDialog, QWidget, QScrollArea, QFrame, QSizePolicy,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QColor, QPainter

from functions.verspaetung_db import lade_verspaetungen

_MONATE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]

_EXCEL_STANDARD_DIR = (
    "C:\\Users\\DRKairport\\OneDrive - Deutsches Rotes Kreuz - Kreisverband Köln e.V\\"
    "Dateien von Erste-Hilfe-Station-Flughafen - DRK Köln e.V_ - !Gemeinsam.26\\"
    "Nesk\\Nesk3\\Daten\\Spät\\Monatsliste"
)

_FARBE_VERBESSERT     = "#1e7e34"
_FARBE_VERSCHLECHTERT = "#c0392b"
_FARBE_GLEICH         = "#757575"


def _monatsdaten(monat: int, jahr: int) -> dict[str, dict]:
    """Lädt alle echten Verspätungen (verspaetung_min > 0) eines Monats,
    aggregiert nach Mitarbeiter."""
    eintraege = lade_verspaetungen(monat=monat, jahr=jahr)
    gruppen: dict[str, list] = defaultdict(list)
    for e in eintraege:
        if (e.get("verspaetung_min") or 0) > 0:
            gruppen[e.get("mitarbeiter", "Unbekannt")].append(e)
    ergebnis = {}
    for ma, eintr in gruppen.items():
        minuten = [e.get("verspaetung_min") or 0 for e in eintr]
        ergebnis[ma] = {
            "anzahl": len(minuten),
            "avg": round(sum(minuten) / len(minuten), 1),
        }
    return ergebnis


def _vergleich_berechnen(monat1: int, jahr1: int, monat2: int, jahr2: int) -> list[dict]:
    """Baut die Vergleichszeilen (eine je Mitarbeiter, der in mind. einem
    der beiden Zeiträume mindestens eine Verspätung hatte)."""
    daten1 = _monatsdaten(monat1, jahr1)
    daten2 = _monatsdaten(monat2, jahr2)
    alle_ma = sorted(set(daten1) | set(daten2))

    zeilen = []
    for ma in alle_ma:
        d1 = daten1.get(ma, {"anzahl": 0, "avg": 0})
        d2 = daten2.get(ma, {"anzahl": 0, "avg": 0})
        delta = d1["anzahl"] - d2["anzahl"]  # positiv = weniger Verspätungen im 2. Zeitraum = Verbesserung

        if delta > 0:
            kategorie = "verbessert"
            trend_text = f"▼ Verbessert ({delta} weniger)"
            farbe = _FARBE_VERBESSERT
        elif delta < 0:
            kategorie = "verschlechtert"
            trend_text = f"▲ Verschlechtert (+{abs(delta)})"
            farbe = _FARBE_VERSCHLECHTERT
        else:
            if d2["avg"] < d1["avg"]:
                kategorie = "verbessert"
                trend_text = "▼ Verbessert (kürzere Dauer)"
                farbe = _FARBE_VERBESSERT
            elif d2["avg"] > d1["avg"]:
                kategorie = "verschlechtert"
                trend_text = "▲ Verschlechtert (längere Dauer)"
                farbe = _FARBE_VERSCHLECHTERT
            else:
                kategorie = "gleich"
                trend_text = "→ Unverändert"
                farbe = _FARBE_GLEICH

        zeilen.append({
            "mitarbeiter": ma,
            "anzahl1": d1["anzahl"], "avg1": d1["avg"],
            "anzahl2": d2["anzahl"], "avg2": d2["avg"],
            "delta": delta,
            "kategorie": kategorie,
            "trend_text": trend_text,
            "farbe": farbe,
        })

    # Größte Verbesserung zuerst, größte Verschlechterung zuletzt
    zeilen.sort(key=lambda z: (-z["delta"], z["mitarbeiter"]))
    return zeilen


# ══════════════════════════════════════════════════════════════════════════════
#  Balkendiagramm (reines QPainter-Widget, keine zusätzliche Abhängigkeit)
# ══════════════════════════════════════════════════════════════════════════════

class _VergleichChart(QWidget):
    """Horizontales Balkendiagramm: je Mitarbeiter zwei Balken (Zeitraum 1/2)."""

    _ZEILE_HOEHE   = 30
    _NAME_BREITE   = 180
    _BALKEN_MAX_B  = 260

    def __init__(self, parent=None):
        super().__init__(parent)
        self._daten: list[dict] = []
        self._label1 = ""
        self._label2 = ""
        self.setMinimumWidth(600)
        self.setMinimumHeight(60)

    def setze_daten(self, daten: list[dict], label1: str, label2: str):
        self._daten = daten
        self._label1 = label1
        self._label2 = label2
        self.setMinimumHeight(max(60, len(daten) * self._ZEILE_HOEHE + 36))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#ffffff"))

        font_klein = QFont("Segoe UI", 8)
        font_name  = QFont("Segoe UI", 9)

        if not self._daten:
            painter.setFont(font_name)
            painter.setPen(QColor("#888888"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Keine Daten für den gewählten Vergleich.")
            painter.end()
            return

        # Legende
        painter.setFont(font_klein)
        painter.setPen(QColor("#333333"))
        painter.setBrush(QColor("#1565a8"))
        painter.drawRect(self._NAME_BREITE, 2, 12, 12)
        painter.drawText(self._NAME_BREITE + 16, 12, self._label1)
        breite_label1 = painter.fontMetrics().horizontalAdvance(self._label1)
        legende2_x = self._NAME_BREITE + 16 + breite_label1 + 24
        painter.setBrush(QColor("#9e9e9e"))
        painter.drawRect(legende2_x, 2, 12, 12)
        painter.drawText(legende2_x + 16, 12, self._label2)

        max_wert = max(1, max(max(z["anzahl1"], z["anzahl2"]) for z in self._daten))
        y = 26

        for z in self._daten:
            painter.setFont(font_name)
            painter.setPen(QColor("#212121"))
            metrics = painter.fontMetrics()
            elided = metrics.elidedText(z["mitarbeiter"], Qt.TextElideMode.ElideRight, self._NAME_BREITE - 8)
            painter.drawText(4, y + 12, elided)

            breite1 = int((z["anzahl1"] / max_wert) * self._BALKEN_MAX_B) if z["anzahl1"] else 0
            breite2 = int((z["anzahl2"] / max_wert) * self._BALKEN_MAX_B) if z["anzahl2"] else 0

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#1565a8"))
            painter.drawRect(self._NAME_BREITE, y, breite1, 10)
            painter.setBrush(QColor(z["farbe"]))
            painter.drawRect(self._NAME_BREITE, y + 12, breite2, 10)

            painter.setFont(font_klein)
            painter.setPen(QColor("#555555"))
            text_x = self._NAME_BREITE + max(breite1, breite2) + 6
            painter.drawText(text_x, y + 9,  str(z["anzahl1"]))
            painter.drawText(text_x, y + 21, str(z["anzahl2"]))

            y += self._ZEILE_HOEHE

        painter.end()


# ══════════════════════════════════════════════════════════════════════════════
#  Excel-Export
# ══════════════════════════════════════════════════════════════════════════════

def _vergleich_als_excel_speichern(zeilen: list[dict], label1: str, label2: str, pfad: str) -> None:
    """Speichert den Monatsvergleich als Excel-Datei inkl. eingebettetem Balkendiagramm."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.chart import BarChart, Reference

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Vergleich"

    header_font  = Font(name="Calibri", bold=True, color="FFFFFF", size=11)
    header_fill  = PatternFill("solid", fgColor="1565A8")
    center_align = Alignment(horizontal="center", vertical="center")
    left_align   = Alignment(horizontal="left", vertical="center")
    thin_border  = Border(
        left=Side(style="thin", color="CCCCCC"),
        right=Side(style="thin", color="CCCCCC"),
        top=Side(style="thin", color="CCCCCC"),
        bottom=Side(style="thin", color="CCCCCC"),
    )

    spalten = [
        ("Mitarbeiter",              28),
        (f"{label1} – Anzahl",       20),
        (f"{label1} – Ø Min.",       15),
        (f"{label2} – Anzahl",       20),
        (f"{label2} – Ø Min.",       15),
        ("Veränderung (Anzahl)",     20),
        ("Bewertung",                26),
    ]
    for col_idx, (titel, breite) in enumerate(spalten, start=1):
        cell = ws.cell(row=1, column=col_idx, value=titel)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        ws.column_dimensions[get_column_letter(col_idx)].width = breite
    ws.row_dimensions[1].height = 24

    fill_gruen = PatternFill("solid", fgColor="D4EDDA")
    fill_rot   = PatternFill("solid", fgColor="F8D7DA")
    fill_grau  = PatternFill("solid", fgColor="F0F0F0")

    for row_idx, z in enumerate(zeilen, start=2):
        farbe = (
            fill_gruen if z["kategorie"] == "verbessert"
            else fill_rot if z["kategorie"] == "verschlechtert"
            else fill_grau
        )
        werte = [
            z["mitarbeiter"], z["anzahl1"], z["avg1"] or 0,
            z["anzahl2"], z["avg2"] or 0, z["delta"], z["trend_text"],
        ]
        for col_idx, wert in enumerate(werte, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=wert)
            cell.border = thin_border
            cell.fill = farbe
            cell.alignment = left_align if col_idx in (1, 7) else center_align
        ws.row_dimensions[row_idx].height = 17

    letzte_zeile = len(zeilen) + 1
    ws.auto_filter.ref = f"A1:{get_column_letter(len(spalten))}{letzte_zeile}"

    # ── Natives Excel-Balkendiagramm ─────────────────────────────────────────
    if zeilen:
        chart = BarChart()
        chart.type = "col"
        chart.title = f"Verspätungen je Mitarbeiter: {label1} vs. {label2}"
        chart.y_axis.title = "Anzahl Verspätungen"
        chart.x_axis.title = "Mitarbeiter"
        chart.height = 12
        chart.width = max(20, len(zeilen) * 1.2)

        kategorien_ref = Reference(ws, min_col=1, min_row=2, max_row=letzte_zeile)
        serie1_ref = Reference(ws, min_col=2, min_row=1, max_row=letzte_zeile)
        serie2_ref = Reference(ws, min_col=4, min_row=1, max_row=letzte_zeile)
        chart.add_data(serie1_ref, titles_from_data=True)
        chart.add_data(serie2_ref, titles_from_data=True)
        chart.set_categories(kategorien_ref)
        chart.series[0].graphicalProperties.solidFill = "1565A8"
        chart.series[1].graphicalProperties.solidFill = "F4A300"
        ws.add_chart(chart, f"I2")

    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    wb.save(pfad)


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog
# ══════════════════════════════════════════════════════════════════════════════

class VergleichDialog(QDialog):
    """Vergleicht die Verspätungen zweier Monate je Mitarbeiter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Verspätungs-Vergleich")
        self.resize(980, 720)
        self._zeilen: list[dict] = []
        self._label1 = ""
        self._label2 = ""
        self._monat1 = self._jahr1 = self._monat2 = self._jahr2 = 0
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        titel = QLabel("🔀  Verspätungs-Vergleich zweier Zeiträume")
        titel.setStyleSheet("font-size:16px; font-weight:bold; color:#1565a8;")
        layout.addWidget(titel)

        # ── Auswahlzeile ─────────────────────────────────────────────────────
        auswahl = QHBoxLayout()
        auswahl.setSpacing(6)

        heute = date.today()
        vormonat_monat = heute.month - 1 or 12
        vormonat_jahr  = heute.year if heute.month > 1 else heute.year - 1

        auswahl.addWidget(QLabel("Zeitraum 1:"))
        self._combo_monat1 = QComboBox()
        self._combo_monat1.addItems(_MONATE)
        self._combo_monat1.setCurrentIndex(vormonat_monat - 1)
        auswahl.addWidget(self._combo_monat1)
        self._spin_jahr1 = QSpinBox()
        self._spin_jahr1.setRange(2020, 2100)
        self._spin_jahr1.setValue(vormonat_jahr)
        auswahl.addWidget(self._spin_jahr1)

        auswahl.addSpacing(20)
        auswahl.addWidget(QLabel("Zeitraum 2:"))
        self._combo_monat2 = QComboBox()
        self._combo_monat2.addItems(_MONATE)
        self._combo_monat2.setCurrentIndex(heute.month - 1)
        auswahl.addWidget(self._combo_monat2)
        self._spin_jahr2 = QSpinBox()
        self._spin_jahr2.setRange(2020, 2100)
        self._spin_jahr2.setValue(heute.year)
        auswahl.addWidget(self._spin_jahr2)

        auswahl.addSpacing(20)
        btn_vergleichen = QPushButton("🔍  Vergleichen")
        btn_vergleichen.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_vergleichen.setStyleSheet(
            "QPushButton{background:#1565a8;color:white;border:none;"
            "border-radius:4px;padding:6px 16px;font-weight:bold;}"
            "QPushButton:hover{background:#0d4c85;}"
        )
        btn_vergleichen.clicked.connect(self._vergleichen)
        auswahl.addWidget(btn_vergleichen)
        auswahl.addStretch()
        layout.addLayout(auswahl)

        # ── KPI-Zeile ────────────────────────────────────────────────────────
        self._kpi_frame = QFrame()
        self._kpi_frame.setStyleSheet(
            "QFrame{background:#f5f6f7;border:1px solid #d9d9d9;border-radius:4px;}"
        )
        kpi_layout = QHBoxLayout(self._kpi_frame)
        kpi_layout.setContentsMargins(12, 8, 12, 8)
        self._lbl_verbessert = QLabel("Verbessert: —")
        self._lbl_verschlechtert = QLabel("Verschlechtert: —")
        self._lbl_gleich = QLabel("Unverändert: —")
        self._lbl_gesamt = QLabel("Gesamt-Veränderung: —")
        for lbl in (self._lbl_verbessert, self._lbl_verschlechtert, self._lbl_gleich, self._lbl_gesamt):
            lbl.setStyleSheet("font-size:12px; font-weight:bold;")
            kpi_layout.addWidget(lbl)
            kpi_layout.addSpacing(24)
        kpi_layout.addStretch()
        layout.addWidget(self._kpi_frame)

        # ── Balkendiagramm (scrollbar) ───────────────────────────────────────
        self._chart = _VergleichChart()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self._chart)
        scroll.setMinimumHeight(220)
        scroll.setMaximumHeight(280)
        scroll.setFrameShape(QFrame.Shape.StyledPanel)
        layout.addWidget(scroll)

        # ── Tabelle ──────────────────────────────────────────────────────────
        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels([
            "Mitarbeiter", "Anzahl 1", "Ø Min. 1", "Anzahl 2", "Ø Min. 2", "Bewertung",
        ])
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setVisible(False)
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, 6):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        layout.addWidget(self._table, stretch=1)

        # ── Fußzeile ─────────────────────────────────────────────────────────
        fuss = QHBoxLayout()
        btn_excel = QPushButton("📊  Excel-Export")
        btn_excel.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_excel.setStyleSheet(
            "QPushButton{background:#107e3e;color:white;border:none;"
            "border-radius:4px;padding:6px 16px;font-weight:bold;}"
            "QPushButton:hover{background:#0a5c2e;}"
        )
        btn_excel.clicked.connect(self._excel_export)
        fuss.addWidget(btn_excel)
        fuss.addStretch()
        btn_schliessen = QPushButton("Schließen")
        btn_schliessen.clicked.connect(self.reject)
        fuss.addWidget(btn_schliessen)
        layout.addLayout(fuss)

        # Direkt mit den vorbelegten Zeiträumen (Vormonat vs. aktueller Monat) befüllen
        self._vergleichen()

    def _vergleichen(self):
        monat1 = self._combo_monat1.currentIndex() + 1
        jahr1  = self._spin_jahr1.value()
        monat2 = self._combo_monat2.currentIndex() + 1
        jahr2  = self._spin_jahr2.value()

        if (monat1, jahr1) == (monat2, jahr2):
            QMessageBox.information(
                self, "Gleicher Zeitraum",
                "Bitte zwei unterschiedliche Zeiträume für den Vergleich wählen."
            )
            return

        try:
            zeilen = _vergleich_berechnen(monat1, jahr1, monat2, jahr2)
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return

        self._zeilen = zeilen
        self._monat1, self._jahr1 = monat1, jahr1
        self._monat2, self._jahr2 = monat2, jahr2
        self._label1 = f"{_MONATE[monat1 - 1]} {jahr1}"
        self._label2 = f"{_MONATE[monat2 - 1]} {jahr2}"

        # KPIs
        verbessert = sum(1 for z in zeilen if z["kategorie"] == "verbessert")
        verschlechtert = sum(1 for z in zeilen if z["kategorie"] == "verschlechtert")
        gleich = sum(1 for z in zeilen if z["kategorie"] == "gleich")
        gesamt_delta = sum(z["delta"] for z in zeilen)
        self._lbl_verbessert.setText(f"🟢 Verbessert: {verbessert}")
        self._lbl_verschlechtert.setText(f"🔴 Verschlechtert: {verschlechtert}")
        self._lbl_gleich.setText(f"⚪ Unverändert: {gleich}")
        richtung = "weniger" if gesamt_delta > 0 else ("mehr" if gesamt_delta < 0 else "unverändert")
        self._lbl_gesamt.setText(
            f"Gesamt: {abs(gesamt_delta)} Verspätungen {richtung} "
            f"({self._label1} → {self._label2})"
        )

        # Chart
        self._chart.setze_daten(zeilen, self._label1, self._label2)

        # Tabelle
        self._table.setRowCount(len(zeilen))
        for row, z in enumerate(zeilen):
            werte = [
                z["mitarbeiter"], str(z["anzahl1"]), f'{z["avg1"] or 0}',
                str(z["anzahl2"]), f'{z["avg2"] or 0}', z["trend_text"],
            ]
            for col, wert in enumerate(werte):
                item = QTableWidgetItem(wert)
                if col > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == 5:
                    item.setForeground(QColor(z["farbe"]))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self._table.setItem(row, col, item)

    def _excel_export(self):
        if not self._zeilen:
            QMessageBox.information(self, "Keine Daten", "Bitte zuerst einen Vergleich durchführen.")
            return
        standard_name = (
            f"Verspaetungen_Vergleich_{self._jahr1}-{self._monat1:02d}"
            f"_vs_{self._jahr2}-{self._monat2:02d}.xlsx"
        )
        standard_pfad = os.path.join(_EXCEL_STANDARD_DIR, standard_name)

        pfad, _ = QFileDialog.getSaveFileName(
            self, "Vergleich als Excel speichern", standard_pfad, "Excel-Datei (*.xlsx)"
        )
        if not pfad:
            return
        if not pfad.lower().endswith(".xlsx"):
            pfad += ".xlsx"

        try:
            _vergleich_als_excel_speichern(self._zeilen, self._label1, self._label2, pfad)
        except Exception as exc:
            QMessageBox.critical(self, "Excel-Export fehlgeschlagen", str(exc))
            return

        antwort = QMessageBox.question(
            self, "Excel-Export erfolgreich",
            f"✅ Vergleich wurde exportiert:\n\n📄 {pfad}\n\nDatei jetzt öffnen?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if antwort == QMessageBox.StandardButton.Yes:
            try:
                os.startfile(pfad)
            except Exception as exc:
                QMessageBox.warning(self, "Öffnen fehlgeschlagen", str(exc))
