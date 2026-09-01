# GUI-Module – Dokumentation

## Übersicht Sidebar-Navigation

Die Sidebar ist links im Hauptfenster. Navigation via `QStackedWidget`. Seiten werden per Index adressiert.

| Index | Icon | Seitenname | Widget-Klasse |
|---|---|---|---|
| 0 | 🏠 | Dashboard | `DashboardWidget` |
| 1 | 📋 | Aufgaben | `AufgabenHauptWidget` |
| 2 | ⭐ | Sonderaufgaben | `SonderaufgabenWidget` |
| 3 | 🚑 | Fahrzeuge | `FahrzeugeWidget` |
| 4 | 👥 | Mitarbeiter | `MitarbeiterWidget` |
| 5 | 📅 | Dienstplan | `DienstplanWidget` |
| 6 | 🔄 | Übergabe | `UebergabeWidget` |
| 7 | ⚠️ | Vorkommnisse | `VorkommnisseWidget` |
| 8 | ✅ | Checklisten | `ChecklistenWidget` |
| 9 | 🎓 | Schulungen | `SchulungenKalenderWidget` |
| 10 | 📊 | Bericht | `BerichtWidget` |
| 11 | 🔀 | Workflow | `WorkflowWidget` |
| 12 | 📞 | Telefon | `TelefonnummernWidget` |
| 13 | 📁 | Dienstliches | `DienstlichesWidget` |
| 14 | 🩺 | SANMAT | _(sanmat/)_ |
| 15 | ✈️ | Passagiere | `PassagiereWidget` |
| 16 | ✉️ | Passagieranfragen | `PassagieranfragenWidget` |
| 17 | 📱 | Handys | `HandysWidget` |
| 18 | 📞 | Transkription | `CallTranscriptionWidget` |
| 19 | ⚙️ | Einstellungen | `EinstellungenWidget` |
| 20 | 💾 | Backup | `BackupWidget` |
| 21 | ❓ | Hilfe | `HilfeDialog` |

---

## `gui/main_window.py` – Hauptfenster

### Klasse: `MainWindow`

**Aufgaben:**
- Erstellt Sidebar + QStackedWidget
- Verwaltet Navigation (Sidebar-Buttons → Seitenwechsel)
- Fade-Animation bei Seitenwechsel (180ms, OutCubic)
- Zeigt animiertes `_NeskLogoWidget` oben in Sidebar
- Hintergrund-Thread für Turso-Sync

### Klasse: `_NeskLogoWidget`

- Animiertes NeSk-Logo mit Doppelring (Teal vorwärts, Gold rückwärts)
- QTimer 30ms (~33 FPS)
- Shimmer-Effekt auf „NeSk"-Schriftzug
- Doppelklick öffnet Slot-Machine (`gui/slot_machine.py`)

### Fade-Animation (Seitenwechsel)

```python
effect = QGraphicsOpacityEffect(widget)
widget.setGraphicsEffect(effect)
anim = QPropertyAnimation(effect, b"opacity")
anim.setDuration(180)
anim.setStartValue(0.0)
anim.setEndValue(1.0)
anim.setEasingCurve(QEasingCurve.Type.OutCubic)
anim.finished.connect(lambda: widget.setGraphicsEffect(None))
anim.start()
```

---

## `gui/dashboard.py` – Dashboard

### Klassen

| Klasse | Beschreibung |
|---|---|
| `DashboardWidget` | Haupt-Widget mit Statistiken, Kalender, Fahrzeugterminen |
| `StatCard` | Einzelne Statistik-Karte (Titel, Wert, Icon, Farbe) |
| `_TerminKalender` | QCalendarWidget mit farbigen Punkten für Termine/Notizen |
| `_SkyWidget` | Animierter Himmel mit Flugzeug-Animation (QPainter + QTimer) |

### StatCard-Verwendung
```python
card = StatCard(
    title="Mitarbeiter",
    value="47",
    icon="👥",
    color=FIORI_BLUE
)
card.set_value("48")  # Wert dynamisch aktualisieren
```

### Kalender-Punkte
- **Blauer Punkt**: Fahrzeug-Termin an diesem Tag
- **Grüner Punkt**: Notiz an diesem Tag
- Beide gleichzeitig: Blauer Punkt links, grüner Punkt rechts

### Eigene Notizen + Schulungen-Übersicht _(neu, 28.07.2026)_
- Nebeneinander angeordnet (`QHBoxLayout`): links „Eigene Notizen“ (vertikal halbiert), rechts neue Kachel „Schulungen – bald ablaufend“
- `_lade_schulungen_uebersicht()`: gruppiert Mitarbeiter mit ablaufenden/abgelaufenen Schulungen nach `(Schulungstyp, Dringlichkeit)`
- Zeigt **Anzahl** statt Einzelnamen: `"{N} Mitarbeiter – {Anzeige} ({Dringlichkeit})"`
- Bereits informierte Mitarbeiter werden aus der Hauptzahl ausgeschlossen, aber separat als „· X bereits informiert“ angezeigt
- Farbkodierung wie im Schulungskalender (`abgelaufen`/`rot`/`orange`/`gelb`)
- Sortierung: Dringlichkeit → Anzahl absteigend → Name; max. 20 Einträge, Rest als „… und X weitere Einträge“
- Auto-Refresh alle 10 Minuten (`self._schulung_timer`) sowie bei jedem `refresh()`

---

## `gui/aufgaben.py` + `aufgaben_tag.py` + `aufgaben_haupt.py` – Aufgaben

### Aufgaben-Container (`aufgaben_haupt.py`)
- `AufgabenHauptWidget` enthält QTabWidget mit:
  - Tab 0: Tagdienst-Aufgaben (`aufgaben_tag.py`)
  - Tab 1: Nachtdienst-Aufgaben (`aufgaben.py`)

### Nachtdienst (`aufgaben.py`)
- Erfassung aller Aufgaben für die Nachtschicht
- Felder: Schichtleiter, Dispo, Betreuer, Service-Point, Bemerkungen
- Excel-Export nach `Daten/Aufgaben/`

### Tagdienst (`aufgaben_tag.py`)
- Wie Nacht, aber für Tagschicht (09:00–21:00)
- Zusätzlich: Frühschicht, Spätschicht

---

## `gui/sonderaufgaben.py` – Sonderaufgaben

### Funktionen

| Methode | Beschreibung |
|---|---|
| `_save_to_excel()` | Speichert Formular als Excel (`Daten/Sonderaufgaben/`) |
| `_print_dialog()` | Druckdialog: Anzahl pro Dokument wählbar |
| `_restore_last()` | Dropdown-Auswahl gespeicherter Dateien → Formular befüllen |
| `_load_from_excel(path)` | Liest alle Felder (Aufgaben, Service-Point, Bemerkung) aus Excel |
| `_open_archiv_ordner()` | Öffnet `Backup Data/Dokumente/Sonderaufgaben` im Explorer |

### Abschnitt „👷 Vorfeldmitarbeiter"
- 3 Gruppen (09:00–14:00, 14:00–19:00, 19:00–00:00)
- Je 3 Mitarbeiter-Slots als Dropdowns
- Befüllt aus aktuellem Dienstplan (Tag + Nacht dedupliziert)
- Suffix: Schichttyp (T/T10/N/N10), Bulmorfahrer (B), E-Mobby-Fahrer (EM)
- Excel-Export der Vorfeldmitarbeiterliste (Querformat A4, s/w)

### Druckdialog (PowerShell COM-Automation)
```python
# Drucken via Excel.Application COM:
# - Wartet auf Abschluss vor nächster Datei
# - Spinner: individuelle Kopienanzahl pro Dokument
# Standard: Sonderaufgaben = 2×, Vorfeldmitarbeiterliste = 3×
```

---

## `gui/fahrzeuge.py` – Fahrzeugverwaltung

**Funktionen:**
- Fahrzeugliste mit aktuellem Status
- Statushistorie (fahrbereit/defekt/werkstatt/ausser_dienst)
- Schadensmeldungen erfassen und per E-Mail senden
- Wartungstermine (TÜV, Service, HU)
- Kalenderansicht mit Terminen
- Schadensberichte als Word-Dokument exportieren (`gui/schadensbericht_dialog.py`)

**Status-Werte:**
- `fahrbereit` (Grün)
- `defekt` (Rot)
- `werkstatt` (Orange)
- `ausser_dienst` (Grau)
- `sonstiges` (Blau)

---

## `gui/mitarbeiter.py` – Mitarbeiterverwaltung

**Tabs:**
- 🗂️ Verwaltung: CRUD-Formular für Mitarbeiterstammdaten
- 📋 Übersicht: Tabellarische Ansicht aller Mitarbeiter

**Verbindung zu `mitarbeiter_dokumente.py`**: Sidebar enthält Kategorien + Sondereinträge (Ausdrucke, Krankmeldungen).

---

## `gui/mitarbeiter_dokumente.py` – Dokumentenbrowser

**Sidebar (Kategorien):**
- ● Verwaltung
- ● Ausbildung
- ● Sonstiges
- ────────────
- 🖨️ Ausdrucke → `DokumentBrowserWidget` für `Daten/Vordrucke/`
- 🤒 Krankmeldungen → `DokumentBrowserWidget` für `../../03_Krankmeldungen`

**6 Tabs** plus eingebettete DokumentBrowser-Instanzen für Ausdrucke und Krankmeldungen.

**Methode `_zeige_sonderkategorie(pfad)`**: Lädt DokumentBrowserWidget für den angegebenen Pfad.

### ZÜP-Antrag & Vorlagen _(neu, 28.07.2026)_
- Button „ZÜP Antrag“ (`_zuep_antrag_oeffnen()`) öffnet die offizielle Seite des Flughafens Köln/Bonn für den dauerhaften Zugang zum Sicherheitsbereich
- Button „Vorlagen“ (`_zuep_vorlagen_dialog()`) öffnet einen Dialog mit „Neuantrag“ (öffnet 2 PDF-Vorlagen aus `Daten/Züp/`) und „Verlängerung“ (Platzhalter ohne Funktion)

### Verspätungs-Protokoll – Filter & Sortierung _(neu, 28.07.2026)_
- `_VerspaetungExportDialog`: zusätzlicher Mitarbeiter-Filter für den Excel-Export (nur Verspätungen einer Person)
- Zweite Filterzeile im Tab „Verspätung“: Mitarbeiter-Dropdown (`_versp_combo_mitarbeiter`) + Sortier-Dropdown (`_versp_combo_sort`) mit 7 Optionen (Datum auf-/absteigend, Mitarbeiter A–Z/Z–A, Verspätung in Minuten auf-/absteigend, Anzahl Verspätungen je Mitarbeiter)
- `_versp_mitarbeiter_aktualisieren()` befüllt den Mitarbeiter-Filter aus allen bekannten Namen; Mitarbeiter-Zellen zeigen die Anzahl der Verspätungen im aktuellen Filter als Tooltip

### Stapelerfassung für Verspätungen _(neu, 23.08.2026, `gui/verspaetung_stapelerfassung.py`)_
- Button „📚 Stapelerfassung“ neben „⏰ Verspätung erfassen“ (nur bei Kategorie „Verspätung“ sichtbar)
- `StapelerfassungDialog`: 2-stufiger Workflow (QStackedWidget)
  1. Mehrfachauswahl von Dienstplan-Excel-Dateien eines Zeitraums, automatische
     Datumserkennung je Datei (editierbar via `QDateEdit`)
  2. Kombinierte, filterbare Liste aller eingeteilten Mitarbeiter (Tag- + Nachtschicht)
     mit Status ○ Offen / 🔵 Bereits in DB / ✅ Erfasst / ➖ Kein Vorfall; pro Zeile
     öffnet „✏ Erfassen“ die bestehende `_VerspaetungDialog`-Klasse vorbefüllt mit
     Datum/Dienst/Soll-Beginn und der im Dienstplan hinterlegten Zeit/Notiz – jede
     Bestätigung speichert sofort in die DB (kein separater Commit-Schritt)
  - Feld „Schichtleiter/in“ befüllt „Aufgenommen von“ automatisch für die gesamte Sitzung
  - Duplikat-Erkennung gegen bestehende `verspaetungen`-Einträge je Tag, inkl. Erkennung
    vertauschter Vor-/Nachnamen im Dienstplan (`_kanonischer_dienst()`,
    `_finde_kanonischen_namen`-ähnliche Logik direkt in der Datei)
- `_VerspaetungDialog` (in `gui/mitarbeiter_dokumente.py`): Schnellauswahl-Button
  „+15 Minuten“ ergänzt

### Verspätungs-Vergleich mehrerer Monate _(neu, 01.09.2026, `gui/verspaetung_vergleich.py`)_
- Button „🔀 Vergleich“ neben „📚 Stapelerfassung“ (nur bei Kategorie „Verspätung“ sichtbar)
- `VergleichDialog`: dynamische Liste von Monat/Jahr-Zeiträumen (mind. 2, „➕ Weiteren
  Monat hinzufügen“, Entfernen-Button je Zeile ab dem 3. Zeitraum aktiv); Standard:
  Vormonat vs. aktueller Monat
- Je Mitarbeiter Anzahl + Ø-Minuten der echten Verspätungen pro Zeitraum; Bewertung bei
  genau 2 Zeiträumen als direkter Vergleich („▼ Verbessert (X weniger)“), ab 3 Zeiträumen
  wird der gesamte Verlauf betrachtet („▼/▲ Durchgehend verbessert/verschlechtert“ bei
  einheitlichem Trend, sonst „↕ Schwankend, per Saldo verbessert/verschlechtert“)
- Eigenes QPainter-Balkendiagramm (ein Balken je Zeitraum/Mitarbeiter, `_VergleichChart`),
  KPI-Zeile (Verbessert/Verschlechtert/Unverändert/Gesamt-Veränderung)
- Excel-Export (`_vergleich_als_excel_speichern`): Übersichtsblatt „Vergleich“ mit
  fixierter Kopfzeile + Mitarbeiter-Spalte (`freeze_panes="B2"`) plus ein eigenes
  Tabellenblatt je Zeitraum mit den Einzel-Verspätungen (`freeze_panes="A2"`)
- Button „📧 Per E-Mail senden“: erzeugt die Excel-Datei automatisch (fester Pfad in
  `Daten/Spät/Monatsliste`) und öffnet einen Outlook-Entwurf (kein Auto-Send) an
  `erste-hilfe-station-flughafen@drk-koeln.de` mit Anhang, adressiert an Herrn Peters;
  nutzt `functions/handys_email.py::_outlook_mail_oeffnen()`/`_absender_name()`

### Fix: Einfrieren beim Tab-Wechsel Statistik → Protokoll _(23.08.2026)_
- Ursache: `_versp_table`/`_stat_table`/`_stat_detail_table` haben mehrere
  `ResizeToContents`-Spalten; Massen-Befüllung (hunderte Zeilen) während eines laufenden
  Tab-Wechsels löste eine O(Zeilen²)-Spaltenbreiten-Neuberechnung aus
- Fix: Resize-Modi werden vor der Befüllung auf `Fixed` umgeschaltet, danach
  wiederhergestellt + einmalig `resizeColumnsToContents()` (in `_versp_lade()`,
  `_versp_statistik_lade()`, `_stat_ma_gewaehlt()`)
- Zusätzlich N+1-Query-Muster bei Screenshot-Zählungen durch Bulk-Abfragen ersetzt
  (`mitarbeiter_screenshot_anzahl_alle()`, `screenshot_anzahl_fuer_ids()` in
  `functions/verspaetung_db.py`)

---

## `gui/uebergabe.py` – Übergabeprotokolle

### Schichttypen
- **Tagdienst** (Orange `#e67e22`)
- **Nachtdienst** (Dunkelblau `#2c3e50`)

### Klassen
| Klasse | Beschreibung |
|---|---|
| `UebergabeWidget` | Hauptwidget mit Protokollliste + Formular |
| `_ProtokolListItem` | Listenelement in der Sidebar |

### Hauptfelder
- Datum, Schichttyp, Beginn/Ende
- Patienten-Anzahl, Personal
- Ereignisse, Massnahmen, Übergabe-Notiz
- Fahrzeug-Notizen (pro Fahrzeug)
- Handy-Einträge (Empfänger, Status)
- Verspätungen (Mitarbeiter, Minuten, Grund, Datum)

### E-Mail-Export
- HTML-E-Mail mit DRK-rotem Header-Banner
- Info-Tabelle: Datum, Schicht, Ersteller, Patienten-Anzahl
- Fahrzeuge-Sektion (KZ + Notiz)
- Verspätungen mit Datum
- Outlook-Entwurf via `win32com`

### Verspätungen-Logik
- Automatisches Laden aus `verspaetungen.db` für das Protokolldatum
- Blaue Einträge (aus Mitarbeiterdokumentation) immer angezeigt
- Datum-Feld bei manuellen Einträgen
- Dedup via `(mitarbeiter, dienstbeginn)`-Set

---

## `gui/vorkommnisse.py` – Vorkommnis-Berichte

### Vorkommnis-Typen
```python
VORKOMMNIS_TYPEN = [
    "PRM-Betreuung", "Medizinischer Notfall", "Sicherheitsvorfall",
    "Verspätung/Offblock", "Fahrzeugschaden", "Kommunikationsfehler", "Sonstiges"
]
```

### Bereich-Optionen
```python
BEREICH_OPTIONEN = ["Flüge", "Fahrzeuge", "Personal", "Sachschäden", "Infrastruktur", "Sonstiges"]
```

### PRM-Kategorien (IATA)
```python
PRM_KATEGORIEN = ["WCHS", "WCHR", "WCHC", "BLND", "DEAF", "DPNA", "UMNR", "STCR", "MEDA", "Sonstiges"]
```

### Word-Export
- DRK-Logo + Anschrift als Briefkopf
- Automatische Bereichs-Bezeichnung (z.B. „Flugnummer:", „Fahrzeug / Kennzeichen:")
- Mitarbeiter-Rollen-Tabelle

---

## `gui/passagieranfragen.py` – PRM-Passagieranfragen

### Features
- **Outlook-Posteingang**: Letzte 75 E-Mails (via `win32com`)
- **Automatische Extraktion** aus E-Mail-Text:
  - Name (5-Stufen-Strategie: Label, Anrede-Block, Fließtext, Von-Header)
  - E-Mail-Adresse, Flugnummer, Datum, Rückflug
  - Absender direkt aus `SenderEmailAddress` (Exchange-EX:/-Adressen werden übersprungen)
- **Anrede-Dropdown**: `–`, `Herr`, `Frau`
- **Bezug-Zeile**: `Bezug: Flug EW583, 19.03.2026`

### 4 Antwort-Szenarien
1. Alle Angaben vorhanden → Eintragungsbestätigung + Hinweise
2. Fehlende Informationen → Anforderung der 4 Pflichtfelder
3. Abholung am Parkplatz
4. Allgemeine PRM-Service-Info (5 Schritte)

### Outlook-Entwurf
```python
# create_outlook_draft()
# - DRK-Logo als CID-Inline-Bild
# - Outlook-Standardsignatur automatisch angehängt
# - Betreff: "PRM-Service – Flughafen Köln/Bonn | Name | Flug EW583 | 19.03.2026"
```

---

## `gui/schulungen_kalender.py` – Schulungskalender

### Tabs
- **📅 Kalender-Tab**: Jahresübersicht aller Schulungen
- **👥 Mitarbeiter-Liste**: Alle Mitarbeiter mit Schulungsstatus

### Mitarbeiter-Liste Features
- Freitextsuche nach Name (mit ✕-Löschen)
- Status-Filter: Alle / Abgelaufen / ≤1 Mon. / ≤2 Mon. / ≤3 Mon. / OK / Kein Eintrag
- Schulungs-Filter: Alle 14 Schulungstypen einzeln wählbar
- Matrix-Tabelle: EH, Refresher, ZÜP, Ärztl., FS-K. mit Farbkodierung
- MA ohne Einträge → grau ans Ende sortiert

### Dialoge
- **`_MitarbeiterDetailDialog`**: Doppelklick → alle 14 Schulungstypen in einer Tabelle
- **`_SchulungBearbeitenDialog`**: Datum-Picker + auto. Gültig-bis-Berechnung
  - `intervall`-Typen (EH +2J, Refresher +1J): auto-berechnet
  - `direkt`-Typen (ZÜP, Ärztl.): manuelles Gültig-bis-Feld
  - `einmalig`-Typen: kein Ablaufdatum

### E-Mail-Versand – einheitlicher Auswahl-Dialog _(neu, 28.07.2026)_
- Alle drei Auslösepunkte (Kalender-Tab, Mitarbeiter-Liste, `_MitarbeiterDetailDialog`) verwenden dieselbe Funktion `_schulung_email_erstellen(parent, ma)`
- `_SchulungAuswahlDialog`: Mehrfachauswahl der abgelaufenen/ablaufenden Schulungen eines Mitarbeiters
- ZÜP-Antragsart-Abfrage (Neuantrag/Verlängerung), Override bei fehlender Mitarbeiter-E-Mail
- Fehlende Dokumente werden erkannt und in die E-Mail aufgenommen
- Ruft `sende_schulung_ablauf_email(...)` aus `functions/schulungen_email.py` auf
- „Informiert am“-Datum wird nach Versand gespeichert und in Kalender, Mitarbeiter-Liste und Detaildialog konsistent angezeigt
- ZÜP-Zelle: Zeilenumbruch-Fix in der Matrix-Tabelle

---

## `gui/beschwerden.py` – Beschwerden

- Beschwerde-Erfassung mit Priorität, Status, Kategorie
- Antworten/Notizen je Beschwerde
- Statusverlauf (offen → in Bearbeitung → abgeschlossen)

---

## `gui/telefonnummern.py` – Telefonverzeichnis

- Telefonbuch für DRK-interne + externe Nummern
- Kategorien, Suchfunktion
- Import aus Excel/CSV möglich

---

## `gui/dienstplan.py` – Dienstplan

- Schichtplanung (Tagdienst, Nachtdienst, 10h-Schichten)
- Bulmorfahrer-Kennzeichnung
- E-Mobby-Fahrer-Kennzeichnung
- Word-Export (Stärkemeldung)
- HTML-Export
- Parser für bestehende Word-Dokumente (`functions/dienstplan_parser.py`)
- Bulmor-Fahrzeuganzahl im Word-Export-Dialog (SpinBox) wird jetzt aus `get_bulmor_gesamt()` geladen statt hartcodiert 5 _(neu, 28.07.2026)_
- Abschnitt "Letzte 3 Tage – Einsätze & Patienten Station" im Export-Dialog: Einträge abhakbar (zählen zu SL-Einsätze, Persistenz in `json/sl_gezaehlt.json`), Checkboxen jetzt sichtbar gestylt, Warnung vor Export bei nicht abgehakten Einträgen (ignorierbar) _(neu, 01.09.2026)_
- "SL Tag/Nacht (Name)": editierbare Auswahl mit zuletzt verwendeten Namen aus der Export-Historie (`database/export_historie_db.py::lade_bekannte_sl_namen()`) statt reinem Textfeld _(neu, 01.09.2026)_

---

## `gui/splash_screen.py` – Ladebildschirm

- Gleiche Animationslogik wie `_NeskLogoWidget`
- Zeigt sich beim App-Start
- Verschwindet nach Initialisierung aller Module

---

## `gui/einstellungen.py` – Einstellungen

- Konfigurierbare App-Parameter
- Speichert in `settings`-Tabelle der `nesk3.db`
- Dark/Light Mode-Option, Farbschema
- Gruppe „🚐 Bulmor-Fahrzeuge (Word-Export Dienstplan)“: Gesamtanzahl + Ampel-Schwellenwerte rot/gelb, konfigurierbar über `get_bulmor_gesamt()`/`set_bulmor_gesamt()` und `get_bulmor_schwellen()`/`set_bulmor_schwellen()` aus `functions/settings_functions.py` _(neu, 28.07.2026)_

---

## `gui/dienstliches.py` – Dienstliche Dokumente

- Patienten erfassen (Formular inkl. ABCDE-Schema, Medikamentengabe-Tabelle)
- ABCDE-Schema: je Zeile (A–E) ein „✓ o.B.“-Button, der einen Standardtext einträgt (z.B. „frei, unauffällig“), Felder bleiben editierbar _(neu, 28.07.2026)_

---

## `gui/backup_widget.py` – Backup-UI

- Manuelle Backups auslösen
- Backup-Liste anzeigen
- ZIP-Backup des gesamten Nesk3-Ordners erstellen
- Restore-Funktion

---

## `gui/handys_widget.py` – Handy-Verwaltung

- Übersicht aller DRK-Handys mit Status
- Zuweisung an Mitarbeiter
- Ausgabe-/Rückgabe-Protokoll
- Excel-Export
- E-Mail-Bericht

---

## `gui/call_transcription.py` – Anruf-Transkription

- Aufnahme oder Import von Audiodateien
- Transkription via Google Gemini API (`GEMINI_API_KEY`)
- Datenextraktion aus Transkript
- Speicherung in `call_transcription.db`

---

## `gui/workflow.py` – Workflow

- Aufgaben-Tracking mit Status (offen, in Bearbeitung, erledigt)
- Zuweisung an Mitarbeiter
- Fälligkeitsdaten

---

## `gui/laufzettel_dialog.py` – Laufzettel

- Dialog für Laufzettel-Generierung
- Mitarbeiter-Auswahl
- PDF-Export

---

## `gui/dokument_browser.py` – Datei-Browser

- Generisches Datei-Browser-Widget für beliebige Ordner
- Dateivorschau (PDF, Bilder, Office)
- Doppelklick öffnet Datei mit Standardprogramm

---

## Gemeinsame Styles (Tab-Leisten)

Alle Tab-Leisten verwenden einheitlich:

```python
tab_style = """
    QTabBar::tab {
        min-width: 160px;
        padding: 8px 16px;
        font-size: 12px;
        font-family: 'Segoe UI';
        color: #666;
        background: transparent;
        border-bottom: 3px solid transparent;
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
"""
```
