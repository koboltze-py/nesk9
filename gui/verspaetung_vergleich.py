"""
Verspätungs-Vergleich mehrerer Zeiträume.

Vergleicht je Mitarbeiter die Anzahl und durchschnittliche Dauer der
Verspätungen über beliebig viele wählbare Monate und zeigt an, ob sich die
Pünktlichkeit verbessert oder verschlechtert hat (Tabelle + Balkendiagramm).
Der Excel-Export legt zusätzlich pro Zeitraum einen eigenen Tab mit den
Einzel-Verspätungen an.
"""
import os
import re
from collections import defaultdict
from datetime import date, date as _date

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QSpinBox, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox,
    QFileDialog, QWidget, QScrollArea, QFrame,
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

# Farbpalette für die Zeitraum-Balken im Diagramm (zyklisch, falls mehr
# Zeiträume als Farben gewählt werden)
_PALETTE = ["#1565a8", "#f4a300", "#6a1b9a", "#00897b", "#c0392b", "#5d4037", "#455a64", "#ad1457"]


def _monatsdaten(monat: int, jahr: int) -> tuple[dict[str, dict], list[dict]]:
    """Lädt alle echten Verspätungen (verspaetung_min > 0) eines Monats.
    Gibt (Aggregat je Mitarbeiter, Roheinträge) zurück."""
    eintraege = lade_verspaetungen(monat=monat, jahr=jahr)
    verspaetet = [e for e in eintraege if (e.get("verspaetung_min") or 0) > 0]
    gruppen: dict[str, list] = defaultdict(list)
    for e in verspaetet:
        gruppen[e.get("mitarbeiter", "Unbekannt")].append(e)
    aggregat = {}
    for ma, eintr in gruppen.items():
        minuten = [e.get("verspaetung_min") or 0 for e in eintr]
        aggregat[ma] = {
            "anzahl": len(minuten),
            "avg": round(sum(minuten) / len(minuten), 1),
        }
    return aggregat, verspaetet


def _bewertung(werte: list[dict]) -> tuple[str, str, str]:
    """Bestimmt Kategorie ("verbessert"/"verschlechtert"/"gleich"), Anzeigetext
    und Farbe für den Verlauf über die (chronologisch sortierten) Zeiträume.

    Bei genau 2 Zeiträumen ist ein einfacher direkter Vergleich aussagekräftig.
    Bei 3+ Zeiträumen reicht "erster vs. letzter Wert" allein nicht mehr aus –
    ein Mitarbeiter kann z. B. erst besser, dann wieder schlechter geworden
    sein, was eine reine Saldo-Betrachtung verschleiern würde. Deshalb wird
    zusätzlich geprüft, ob der Verlauf durchgehend in eine Richtung geht."""
    anzahlen = [w["anzahl"] for w in werte]
    avg_erste, avg_letzte = werte[0]["avg"], werte[-1]["avg"]
    anzahl_erste, anzahl_letzte = anzahlen[0], anzahlen[-1]
    delta = anzahl_erste - anzahl_letzte  # positiv = weniger Verspätungen im letzten Zeitraum

    if len(werte) == 2:
        if delta > 0:
            return "verbessert", f"▼ Verbessert ({delta} weniger)", _FARBE_VERBESSERT
        if delta < 0:
            return "verschlechtert", f"▲ Verschlechtert (+{abs(delta)})", _FARBE_VERSCHLECHTERT
        if avg_letzte < avg_erste:
            return "verbessert", "▼ Verbessert (kürzere Dauer)", _FARBE_VERBESSERT
        if avg_letzte > avg_erste:
            return "verschlechtert", "▲ Verschlechtert (längere Dauer)", _FARBE_VERSCHLECHTERT
        return "gleich", "→ Unverändert", _FARBE_GLEICH

    # 3 oder mehr Zeiträume: gesamten Verlauf betrachten
    diffs = [anzahlen[i + 1] - anzahlen[i] for i in range(len(anzahlen) - 1)]
    durchgehend_besser = all(d <= 0 for d in diffs) and any(d < 0 for d in diffs)
    durchgehend_schlechter = all(d >= 0 for d in diffs) and any(d > 0 for d in diffs)

    if durchgehend_besser:
        return "verbessert", f"▼ Durchgehend verbessert ({anzahl_erste} → {anzahl_letzte})", _FARBE_VERBESSERT
    if durchgehend_schlechter:
        return "verschlechtert", f"▲ Durchgehend verschlechtert ({anzahl_erste} → {anzahl_letzte})", _FARBE_VERSCHLECHTERT
    if all(d == 0 for d in diffs):
        return "gleich", "→ Unverändert (alle Zeiträume gleich)", _FARBE_GLEICH

    # Kein einheitlicher Trend (mal besser, mal schlechter) – Saldo entscheidet
    if delta > 0:
        return "verbessert", f"↕ Schwankend, per Saldo verbessert ({anzahl_erste} → {anzahl_letzte})", _FARBE_VERBESSERT
    if delta < 0:
        return "verschlechtert", f"↕ Schwankend, per Saldo verschlechtert ({anzahl_erste} → {anzahl_letzte})", _FARBE_VERSCHLECHTERT
    if avg_letzte < avg_erste:
        return "verbessert", "↕ Schwankend, im Saldo unverändert (aber kürzere Dauer)", _FARBE_VERBESSERT
    if avg_letzte > avg_erste:
        return "verschlechtert", "↕ Schwankend, im Saldo unverändert (aber längere Dauer)", _FARBE_VERSCHLECHTERT
    return "gleich", "↕ Schwankend, im Saldo unverändert", _FARBE_GLEICH


def _vergleich_berechnen(perioden: list[tuple[int, int]]) -> tuple[list[dict], list[tuple[str, list[dict]]]]:
    """Baut die Vergleichszeilen (eine je Mitarbeiter, der in mind. einem der
    Zeiträume mindestens eine Verspätung hatte). Gibt zusätzlich je Zeitraum
    die Roheinträge zurück (für den Excel-Export)."""
    aggregate: list[dict[str, dict]] = []
    rohdaten_je_periode: list[tuple[str, list[dict]]] = []
    for monat, jahr in perioden:
        aggregat, roh = _monatsdaten(monat, jahr)
        aggregate.append(aggregat)
        rohdaten_je_periode.append((f"{_MONATE[monat - 1]} {jahr}", roh))

    alle_ma = sorted(set().union(*(set(a) for a in aggregate))) if aggregate else []

    zeilen = []
    for ma in alle_ma:
        werte = [a.get(ma, {"anzahl": 0, "avg": 0}) for a in aggregate]
        delta = werte[0]["anzahl"] - werte[-1]["anzahl"]
        kategorie, trend_text, farbe = _bewertung(werte)

        zeilen.append({
            "mitarbeiter": ma,
            "perioden": werte,
            "delta": delta,
            "kategorie": kategorie,
            "trend_text": trend_text,
            "farbe": farbe,
        })

    # Größte Verbesserung zuerst, größte Verschlechterung zuletzt
    zeilen.sort(key=lambda z: (-z["delta"], z["mitarbeiter"]))
    return zeilen, rohdaten_je_periode


# ══════════════════════════════════════════════════════════════════════════════
#  Balkendiagramm (reines QPainter-Widget, keine zusätzliche Abhängigkeit)
# ══════════════════════════════════════════════════════════════════════════════

class _VergleichChart(QWidget):
    """Horizontales Balkendiagramm: je Mitarbeiter ein Balken pro Zeitraum."""

    _NAME_BREITE   = 180
    _BALKEN_MAX_B  = 260
    _BALKEN_HOEHE  = 9
    _BALKEN_ABSTAND = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self._daten: list[dict] = []
        self._labels: list[str] = []
        self.setMinimumWidth(600)
        self.setMinimumHeight(60)

    def setze_daten(self, daten: list[dict], labels: list[str]):
        self._daten = daten
        self._labels = labels
        block_hoehe = max(1, len(labels)) * (self._BALKEN_HOEHE + self._BALKEN_ABSTAND) + 10
        legenden_zeilen = 1
        self.setMinimumHeight(max(60, 20 + legenden_zeilen * 16 + len(daten) * block_hoehe))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#ffffff"))

        font_klein = QFont("Segoe UI", 8)
        font_name  = QFont("Segoe UI", 9)

        if not self._daten or not self._labels:
            painter.setFont(font_name)
            painter.setPen(QColor("#888888"))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Keine Daten für den gewählten Vergleich.")
            painter.end()
            return

        # ── Legende (bricht bei Platzmangel um) ─────────────────────────────
        painter.setFont(font_klein)
        max_x = max(self.width() - 10, self._NAME_BREITE + 100)
        lx, ly = self._NAME_BREITE, 4
        for i, label in enumerate(self._labels):
            farbe = _PALETTE[i % len(_PALETTE)]
            breite_text = painter.fontMetrics().horizontalAdvance(label)
            if lx + 16 + breite_text > max_x and lx > self._NAME_BREITE:
                lx = self._NAME_BREITE
                ly += 16
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(farbe))
            painter.drawRect(lx, ly, 10, 10)
            painter.setPen(QColor("#333333"))
            painter.drawText(lx + 14, ly + 9, label)
            lx += 14 + breite_text + 20
        y = ly + 20

        alle_anzahlen = [p["anzahl"] for z in self._daten for p in z["perioden"]]
        max_wert = max(1, max(alle_anzahlen) if alle_anzahlen else 1)

        n_perioden = len(self._labels)
        block_hoehe = n_perioden * (self._BALKEN_HOEHE + self._BALKEN_ABSTAND) + 10

        for z in self._daten:
            painter.setFont(font_name)
            painter.setPen(QColor(z["farbe"]))
            metrics = painter.fontMetrics()
            elided = metrics.elidedText(z["mitarbeiter"], Qt.TextElideMode.ElideRight, self._NAME_BREITE - 8)
            painter.drawText(4, y + 12, elided)

            for i, p in enumerate(z["perioden"]):
                breite = int((p["anzahl"] / max_wert) * self._BALKEN_MAX_B) if p["anzahl"] else 0
                bar_y = y + i * (self._BALKEN_HOEHE + self._BALKEN_ABSTAND)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(_PALETTE[i % len(_PALETTE)]))
                painter.drawRect(self._NAME_BREITE, bar_y, breite, self._BALKEN_HOEHE)
                painter.setFont(font_klein)
                painter.setPen(QColor("#555555"))
                painter.drawText(self._NAME_BREITE + breite + 6, bar_y + self._BALKEN_HOEHE, str(p["anzahl"]))

            y += block_hoehe

        painter.end()


# ══════════════════════════════════════════════════════════════════════════════
#  Excel-Export
# ══════════════════════════════════════════════════════════════════════════════

_UNGUELTIGE_BLATTZEICHEN = set(':\\/?*[]')


def _eindeutiger_blattname(label: str, vorhandene: set[str]) -> str:
    """Erzeugt einen gültigen, eindeutigen Excel-Tabblatt-Namen (max. 31 Zeichen)."""
    basis = "".join(c for c in label if c not in _UNGUELTIGE_BLATTZEICHEN).strip() or "Zeitraum"
    basis = basis[:31]
    name = basis
    zaehler = 2
    while name in vorhandene:
        suffix = f" ({zaehler})"
        name = basis[:31 - len(suffix)] + suffix
        zaehler += 1
    return name


def _schreibe_perioden_tabelle(ws, eintraege: list[dict], header_font, header_fill, center_align, left_align, thin_border) -> None:
    """Schreibt die Einzel-Verspätungen eines Zeitraums in ein eigenes Tabellenblatt."""
    from openpyxl.styles import PatternFill
    from openpyxl.utils import get_column_letter

    spalten = [
        ("Datum",              14),
        ("Mitarbeiter",        28),
        ("Dienst",             10),
        ("Dienstbeginn",       14),
        ("Dienstantritt",      15),
        ("Verspätung (Min.)",  17),
        ("Aufgenommen von",    20),
        ("Begründung",         40),
    ]
    for col_idx, (titel, breite) in enumerate(spalten, start=1):
        cell = ws.cell(row=1, column=col_idx, value=titel)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
        cell.border = thin_border
        ws.column_dimensions[get_column_letter(col_idx)].width = breite
    ws.row_dimensions[1].height = 22

    def _datumswert(s):
        mv = re.match(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$", str(s or "").strip())
        if mv:
            try:
                return _date(int(mv.group(3)), int(mv.group(2)), int(mv.group(1)))
            except ValueError:
                pass
        return s

    def _sortkey(e):
        d = _datumswert(e.get("datum", ""))
        return (d if isinstance(d, _date) else _date.min, e.get("mitarbeiter", ""))

    fill_white = PatternFill("solid", fgColor="FFFFFF")
    fill_alt   = PatternFill("solid", fgColor="F5F5F5")

    for row_idx, e in enumerate(sorted(eintraege, key=_sortkey), start=2):
        werte = [
            _datumswert(e.get("datum", "")), e.get("mitarbeiter", ""), e.get("dienst", ""),
            e.get("dienstbeginn", ""), e.get("dienstantritt", ""), e.get("verspaetung_min") or 0,
            e.get("aufgenommen_von", "") or "", e.get("begruendung", "") or "",
        ]
        alt_fill = fill_alt if row_idx % 2 == 0 else fill_white
        for col_idx, wert in enumerate(werte, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=wert)
            if col_idx == 1 and isinstance(wert, _date):
                cell.number_format = "DD.MM.YYYY"
            cell.border = thin_border
            cell.fill = alt_fill
            cell.alignment = center_align if col_idx in (1, 3, 4, 5, 6) else left_align
        ws.row_dimensions[row_idx].height = 17

    if eintraege:
        ws.auto_filter.ref = f"A1:{get_column_letter(len(spalten))}{len(eintraege) + 1}"

    # Kopfzeile bleibt beim Scrollen sichtbar
    ws.freeze_panes = "A2"


def _vergleich_als_excel_speichern(
    zeilen: list[dict],
    perioden_labels: list[str],
    rohdaten_je_periode: list[tuple[str, list[dict]]],
    pfad: str,
) -> None:
    """Speichert den Monatsvergleich als Excel-Datei: eine Übersichtstabelle
    ("Vergleich") plus je Zeitraum ein eigener Tab mit den Einzel-Verspätungen."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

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

    spalten = [("Mitarbeiter", 28)]
    for label in perioden_labels:
        spalten.append((f"{label} – Anzahl", 20))
        spalten.append((f"{label} – Ø Min.", 15))
    spalten.append(("Bewertung", 30))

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

    letzte_spalte = len(spalten)
    for row_idx, z in enumerate(zeilen, start=2):
        farbe = (
            fill_gruen if z["kategorie"] == "verbessert"
            else fill_rot if z["kategorie"] == "verschlechtert"
            else fill_grau
        )
        werte = [z["mitarbeiter"]]
        for p in z["perioden"]:
            werte.append(p["anzahl"])
            werte.append(p["avg"] or 0)
        werte.append(z["trend_text"])
        for col_idx, wert in enumerate(werte, start=1):
            cell = ws.cell(row=row_idx, column=col_idx, value=wert)
            cell.border = thin_border
            cell.fill = farbe
            cell.alignment = left_align if col_idx in (1, letzte_spalte) else center_align
        ws.row_dimensions[row_idx].height = 17

    if zeilen:
        ws.auto_filter.ref = f"A1:{get_column_letter(letzte_spalte)}{len(zeilen) + 1}"

    # Kopfzeile + Mitarbeiter-Spalte bleiben beim Scrollen sichtbar
    ws.freeze_panes = "B2"

    # ── Ein Tab je Zeitraum mit den Einzel-Verspätungen ─────────────────────
    vorhandene_namen = {ws.title}
    for label, eintraege in rohdaten_je_periode:
        blattname = _eindeutiger_blattname(label, vorhandene_namen)
        vorhandene_namen.add(blattname)
        ws_periode = wb.create_sheet(blattname)
        _schreibe_perioden_tabelle(ws_periode, eintraege, header_font, header_fill, center_align, left_align, thin_border)

    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    wb.save(pfad)


def _vergleich_email_text(
    absender: str,
    label_erste: str,
    label_letzte: str,
    anzahl_perioden: int,
    verbessert: int,
    verschlechtert: int,
    gleich: int,
) -> str:
    """Baut den E-Mail-Text für den Versand des Verspätungs-Vergleichs an Herrn Peters."""
    linie = "─" * 42
    zeitraum_txt = (
        label_erste if anzahl_perioden == 1 or label_erste == label_letzte
        else f"{label_erste} bis {label_letzte} ({anzahl_perioden} Zeiträume)"
    )
    return (
        f"Sehr geehrter Herr Peters,\n\n"
        f"anbei erhalten Sie den Verspätungs-Vergleich der Mitarbeiter der\n"
        f"DRK Erste-Hilfe-Station Flughafen Köln/Bonn für den Zeitraum\n"
        f"{zeitraum_txt}.\n\n"
        f"Die beigefügte Excel-Datei enthält:\n"
        f"  \u2022 Eine Übersichtstabelle mit Anzahl und durchschnittlicher Dauer der "
        f"Verspätungen je Mitarbeiter und Zeitraum sowie einer Bewertung "
        f"(verbessert/verschlechtert/unverändert)\n"
        f"  \u2022 Je Zeitraum ein eigenes Tabellenblatt mit den jeweiligen Einzel-Verspätungen\n\n"
        f"Kurzübersicht:\n"
        f"  \u2022 Verbessert: {verbessert} Mitarbeiter\n"
        f"  \u2022 Verschlechtert: {verschlechtert} Mitarbeiter\n"
        f"  \u2022 Unverändert: {gleich} Mitarbeiter\n\n"
        f"Bitte um Kenntnisnahme.\n\n"
        f"Mit freundlichen Grüßen\n\n"
        f"{absender}\n"
        f"Schichtleiter | DRK Kreisverband Köln e.V.\n"
        f"Erste-Hilfe-Station Flughafen Köln/Bonn\n\n"
        f"{linie}\n"
        f"Deutsches Rotes Kreuz\n"
        f"Kreisverband Köln e.V.\n"
        f"Erste-Hilfe-Station Flughafen Köln/Bonn\n"
        f"Terminal 2 | 51147 Köln\n"
        f"E-Mail: erste-hilfe-station-flughafen@drk-koeln.de\n"
        f"{linie}"
    )


# ══════════════════════════════════════════════════════════════════════════════
#  Dialog
# ══════════════════════════════════════════════════════════════════════════════

class VergleichDialog(QDialog):
    """Vergleicht die Verspätungen mehrerer (mind. 2) Monate je Mitarbeiter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Verspätungs-Vergleich")
        self.resize(1040, 760)
        self._zeilen: list[dict] = []
        self._perioden: list[tuple[int, int]] = []
        self._perioden_labels: list[str] = []
        self._rohdaten_je_periode: list[tuple[str, list[dict]]] = []
        self._perioden_zeilen: list[tuple[QWidget, QComboBox, QSpinBox, QPushButton]] = []
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        titel = QLabel("🔀  Verspätungs-Vergleich mehrerer Zeiträume")
        titel.setStyleSheet("font-size:16px; font-weight:bold; color:#1565a8;")
        layout.addWidget(titel)

        # ── Zeitraum-Auswahl (dynamische Liste) ─────────────────────────────
        layout.addWidget(QLabel("Zu vergleichende Zeiträume (mind. 2):"))
        self._perioden_container = QVBoxLayout()
        self._perioden_container.setSpacing(4)
        layout.addLayout(self._perioden_container)

        heute = date.today()
        vormonat_monat = heute.month - 1 or 12
        vormonat_jahr  = heute.year if heute.month > 1 else heute.year - 1
        self._periode_hinzufuegen(vormonat_monat, vormonat_jahr)
        self._periode_hinzufuegen(heute.month, heute.year)

        aktionen = QHBoxLayout()
        btn_hinzufuegen = QPushButton("➕  Weiteren Monat hinzufügen")
        btn_hinzufuegen.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_hinzufuegen.setStyleSheet(
            "QPushButton{background:#f5f6f7;color:#1565a8;border:1px solid #1565a8;"
            "border-radius:4px;padding:5px 14px;font-weight:bold;}"
            "QPushButton:hover{background:#e3f0ff;}"
        )
        btn_hinzufuegen.clicked.connect(lambda: self._periode_hinzufuegen())
        aktionen.addWidget(btn_hinzufuegen)

        btn_vergleichen = QPushButton("🔍  Vergleichen")
        btn_vergleichen.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_vergleichen.setStyleSheet(
            "QPushButton{background:#1565a8;color:white;border:none;"
            "border-radius:4px;padding:6px 16px;font-weight:bold;}"
            "QPushButton:hover{background:#0d4c85;}"
        )
        btn_vergleichen.clicked.connect(self._vergleichen)
        aktionen.addWidget(btn_vergleichen)
        aktionen.addStretch()
        layout.addLayout(aktionen)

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
        self._table = QTableWidget(0, 4)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.verticalHeader().setVisible(False)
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

        btn_email = QPushButton("📧  Per E-Mail senden")
        btn_email.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_email.setStyleSheet(
            "QPushButton{background:#0a6ed1;color:white;border:none;"
            "border-radius:4px;padding:6px 16px;font-weight:bold;}"
            "QPushButton:hover{background:#085ca8;}"
        )
        btn_email.clicked.connect(self._email_senden)
        fuss.addWidget(btn_email)
        fuss.addStretch()
        btn_schliessen = QPushButton("Schließen")
        btn_schliessen.clicked.connect(self.reject)
        fuss.addWidget(btn_schliessen)
        layout.addLayout(fuss)

        # Direkt mit den vorbelegten Zeiträumen (Vormonat vs. aktueller Monat) befüllen
        self._vergleichen()

    # ── Zeitraum-Zeilen verwalten ────────────────────────────────────────────

    def _periode_hinzufuegen(self, monat: int | None = None, jahr: int | None = None):
        heute = date.today()
        monat = monat or heute.month
        jahr = jahr or heute.year

        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(6)

        combo = QComboBox()
        combo.addItems(_MONATE)
        combo.setCurrentIndex(monat - 1)
        spin = QSpinBox()
        spin.setRange(2020, 2100)
        spin.setValue(jahr)
        btn_entfernen = QPushButton("✕")
        btn_entfernen.setFixedSize(26, 26)
        btn_entfernen.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_entfernen.setToolTip("Diesen Zeitraum entfernen")
        btn_entfernen.setStyleSheet(
            "QPushButton{background:#f5f6f7;color:#c0392b;border:1px solid #d9d9d9;"
            "border-radius:4px;font-weight:bold;}"
            "QPushButton:hover{background:#f8d7da;}"
            "QPushButton:disabled{color:#bbbbbb;}"
        )
        btn_entfernen.clicked.connect(lambda: self._periode_entfernen(row_widget))

        row_layout.addWidget(QLabel("Monat:"))
        row_layout.addWidget(combo)
        row_layout.addWidget(spin)
        row_layout.addWidget(btn_entfernen)
        row_layout.addStretch()

        self._perioden_container.addWidget(row_widget)
        self._perioden_zeilen.append((row_widget, combo, spin, btn_entfernen))
        self._entfernen_buttons_aktualisieren()

    def _periode_entfernen(self, row_widget: QWidget):
        if len(self._perioden_zeilen) <= 2:
            return
        for i, (w, _combo, _spin, _btn) in enumerate(self._perioden_zeilen):
            if w is row_widget:
                self._perioden_container.removeWidget(w)
                w.deleteLater()
                del self._perioden_zeilen[i]
                break
        self._entfernen_buttons_aktualisieren()

    def _entfernen_buttons_aktualisieren(self):
        aktiv = len(self._perioden_zeilen) > 2
        for _w, _combo, _spin, btn in self._perioden_zeilen:
            btn.setEnabled(aktiv)

    # ── Vergleich durchführen ────────────────────────────────────────────────

    def _vergleichen(self):
        perioden_roh = [
            (combo.currentIndex() + 1, spin.value())
            for (_w, combo, spin, _btn) in self._perioden_zeilen
        ]

        if len(perioden_roh) < 2:
            QMessageBox.information(self, "Zu wenige Zeiträume", "Bitte mindestens zwei Zeiträume auswählen.")
            return
        if len(set(perioden_roh)) != len(perioden_roh):
            QMessageBox.information(
                self, "Doppelter Zeitraum",
                "Bitte für jeden Zeitraum eine andere Monat/Jahr-Kombination wählen."
            )
            return

        # Chronologisch sortieren: der Vergleich (verbessert/verschlechtert)
        # bezieht sich immer auf den ältesten vs. den neuesten Zeitraum.
        perioden = sorted(perioden_roh, key=lambda p: (p[1], p[0]))

        try:
            zeilen, rohdaten_je_periode = _vergleich_berechnen(perioden)
        except Exception as exc:
            QMessageBox.critical(self, "Datenbankfehler", str(exc))
            return

        self._zeilen = zeilen
        self._perioden = perioden
        self._perioden_labels = [f"{_MONATE[m - 1]} {j}" for (m, j) in perioden]
        self._rohdaten_je_periode = rohdaten_je_periode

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
            f"({self._perioden_labels[0]} → {self._perioden_labels[-1]})"
        )

        # Chart
        self._chart.setze_daten(zeilen, self._perioden_labels)

        # Tabelle: Spalten hängen von der Anzahl der Zeiträume ab
        spalten_labels = ["Mitarbeiter"]
        for label in self._perioden_labels:
            spalten_labels += [f"{label} – Anzahl", f"{label} – Ø Min."]
        spalten_labels.append("Bewertung")

        self._table.setColumnCount(len(spalten_labels))
        self._table.setHorizontalHeaderLabels(spalten_labels)
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, len(spalten_labels)):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)

        self._table.setRowCount(len(zeilen))
        for row, z in enumerate(zeilen):
            werte = [z["mitarbeiter"]]
            for p in z["perioden"]:
                werte += [str(p["anzahl"]), f'{p["avg"] or 0}']
            werte.append(z["trend_text"])

            for col, wert in enumerate(werte):
                item = QTableWidgetItem(wert)
                if col > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if col == len(werte) - 1:
                    item.setForeground(QColor(z["farbe"]))
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                self._table.setItem(row, col, item)

    def _excel_export(self):
        if not self._zeilen:
            QMessageBox.information(self, "Keine Daten", "Bitte zuerst einen Vergleich durchführen.")
            return
        zeitraum_suffix = "_".join(f"{j}-{m:02d}" for (m, j) in self._perioden)
        standard_name = f"Verspaetungen_Vergleich_{zeitraum_suffix}.xlsx"
        standard_pfad = os.path.join(_EXCEL_STANDARD_DIR, standard_name)

        pfad, _ = QFileDialog.getSaveFileName(
            self, "Vergleich als Excel speichern", standard_pfad, "Excel-Datei (*.xlsx)"
        )
        if not pfad:
            return
        if not pfad.lower().endswith(".xlsx"):
            pfad += ".xlsx"

        try:
            _vergleich_als_excel_speichern(
                self._zeilen, self._perioden_labels, self._rohdaten_je_periode, pfad
            )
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

    def _email_senden(self):
        """Erstellt die Excel-Datei und öffnet einen Outlook-Entwurf mit Anhang
        an die Erste-Hilfe-Station (Herrn Peters) – der Versand selbst erfolgt
        erst nach Prüfung/Bestätigung durch den Nutzer in Outlook."""
        if not self._zeilen:
            QMessageBox.information(self, "Keine Daten", "Bitte zuerst einen Vergleich durchführen.")
            return

        zeitraum_suffix = "_".join(f"{j}-{m:02d}" for (m, j) in self._perioden)
        pfad = os.path.join(_EXCEL_STANDARD_DIR, f"Verspaetungen_Vergleich_{zeitraum_suffix}.xlsx")

        try:
            _vergleich_als_excel_speichern(
                self._zeilen, self._perioden_labels, self._rohdaten_je_periode, pfad
            )
        except Exception as exc:
            QMessageBox.critical(self, "Excel-Erstellung fehlgeschlagen", str(exc))
            return

        verbessert = sum(1 for z in self._zeilen if z["kategorie"] == "verbessert")
        verschlechtert = sum(1 for z in self._zeilen if z["kategorie"] == "verschlechtert")
        gleich = sum(1 for z in self._zeilen if z["kategorie"] == "gleich")

        betreff = f"Verspätungs-Vergleich – {self._perioden_labels[0]} bis {self._perioden_labels[-1]}"

        try:
            from functions.handys_email import _outlook_mail_oeffnen, _absender_name
            from config import HANDYS_EMAIL_EMPFAENGER
            text = _vergleich_email_text(
                _absender_name(), self._perioden_labels[0], self._perioden_labels[-1],
                len(self._perioden_labels), verbessert, verschlechtert, gleich,
            )
            _outlook_mail_oeffnen(HANDYS_EMAIL_EMPFAENGER, betreff, text, pfad)
            QMessageBox.information(
                self, "E-Mail vorbereitet",
                f"Outlook wurde mit der Excel-Datei als Anhang geöffnet.\n\n"
                f"📄 {pfad}\n\nBitte die E-Mail in Outlook prüfen und senden."
            )
        except ImportError:
            QMessageBox.warning(
                self, "Outlook nicht verfügbar",
                f"Die Excel-Datei wurde gespeichert, konnte aber nicht automatisch an "
                f"eine E-Mail angehängt werden (Outlook/pywin32 nicht verfügbar):\n\n"
                f"📄 {pfad}\n\nBitte manuell an erste-hilfe-station-flughafen@drk-koeln.de senden."
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "E-Mail konnte nicht erstellt werden",
                f"{exc}\n\nDie Excel-Datei wurde aber gespeichert unter:\n📄 {pfad}"
            )
