# Changelog-Zusammenfassung (v3.4.0 – v3.12.0)

> Vollständiger Changelog: `CHANGELOG.md` im Projektverzeichnis

---

## v3.12.0 (aktuell, 01.09.2026)

### Abhak-Feature für SL-Einsätze/Patienten Station + SL-Namen-Auswahl

**`gui/dienstplan.py`** (`ExportDialog`)
- Checkboxen bei "Letzte 3 Tage – Einsätze & Patienten Station" jetzt sichtbar
  (explizites `QCheckBox::indicator`-Styling, war vorher auf manchen Systemen
  unsichtbar).
- Warnung vor dem Export, falls noch nicht abgehakte Einträge vorhanden sind
  (ignorierbar oder zurück zum Abhaken).
- "SL Tag/Nacht (Name)" jetzt editierbare Auswahl mit zuletzt verwendeten Namen
  aus der Export-Historie statt reinem Textfeld.

**Git / Build**
- Branch `abhacken` per Fast-Forward in `main` gemergt, nach `nesk13`/`origin`
  gepusht
- Vollständiges ZIP-Backup erstellt, EXE neu gebaut (`dist/Nesk3.exe`)

---

## v3.11.0 (01.09.2026)

### Verspätungs-Vergleich mehrerer Monate je Mitarbeiter

**`gui/verspaetung_vergleich.py`** (neu)
- Neuer Button "🔀 Vergleich": dynamische Liste von Monat/Jahr-Zeiträumen (mind. 2,
  beliebig erweiterbar), Anzahl + Ø-Minuten echter Verspätungen je Mitarbeiter und
  Zeitraum, Bewertung (bei 2 Zeiträumen direkter Vergleich, ab 3 Zeiträumen wird der
  gesamte Verlauf betrachtet statt nur erster-vs-letzter Wert), eigenes
  QPainter-Balkendiagramm, KPI-Zeile.
- Excel-Export mit fixierter Kopfzeile (`freeze_panes`) und einem Tabellenblatt je
  Zeitraum mit den Einzel-Verspätungen.
- Button "📧 Per E-Mail senden": Excel automatisch erzeugt und per Outlook-Entwurf
  (kein Auto-Send) an die Erste-Hilfe-Station/Herrn Peters versendbar, nutzt
  bestehende `functions/handys_email.py`-Infrastruktur.

**Git / Build**
- Branch `verg` per Fast-Forward in `main` gemergt, nach `nesk13`/`origin` gepusht
- Vollständiges ZIP-Backup erstellt, EXE neu gebaut (`dist/Nesk3.exe`)

---

## v3.10.0 (23.08.2026)

### Stapelerfassung für Verspätungen + echter Fix des Tab-Wechsel-Einfrierens

**`gui/verspaetung_stapelerfassung.py`** (neu)
- Neuer Button "📚 Stapelerfassung": mehrere Dienstplan-Dateien eines Zeitraums einlesen,
  kombinierte Mitarbeiterliste im Workflow abarbeiten (pro Zeile "Erfassen" öffnet den
  bekannten Verspätungs-Dialog vorbefüllt, sofortiges Speichern), Schichtleiter-Feld für
  automatisches "Aufgenommen von", Duplikat-Erkennung gegen bestehende DB-Einträge.

**`functions/verspaetung_db.py`**
- Bugfix: App fror beim Tab-Wechsel Statistik → Verspätungs-Protokoll dauerhaft ein.
  Ursache 1: `_connect()` nutzte WAL-Modus ohne garantiertes `conn.close()` (OneDrive-Sync-
  Konflikt, gleiches Muster wie zuvor bei `schulungen_db.py`) → auf DELETE-Journal-Modus
  mit `@contextmanager` umgestellt.
  Ursache 2 (der eigentliche Auslöser): `_versp_table`/`_stat_table`/`_stat_detail_table`
  haben mehrere `ResizeToContents`-Spalten, die bei Massen-Befüllung während eines
  laufenden Tab-Wechsels zu einer O(Zeilen²)-Neuberechnung führten (`gui/mitarbeiter_dokumente.py`,
  Fix: Resize-Modi kurzzeitig auf `Fixed` umschalten).
- N+1-Query-Muster bei Screenshot-Zählungen durch Bulk-Funktionen
  `mitarbeiter_screenshot_anzahl_alle()`/`screenshot_anzahl_fuer_ids()` ersetzt.

**Datenqualität (verspaetungen.db + Nesk-Mitarbeiter-DB)**
- Mehrere Tippfehler-Dubletten im Feld `mitarbeiter` zusammengeführt (z. B. "Isa, Donica"/
  "Isa, Donika", "Hassainia, Anouar"/"Hassainai, Anouar" u. a.), lokal und in Turso.

---

## v3.9.2 (07.08.2026)

### Schulungen – "informiert" wird jetzt zuverlässig gespeichert (OneDrive-Sync-Fix) + Turso-Cloud-Sync

**`functions/schulungen_db.py`**
- Bugfix: `setze_informiert()` und alle anderen Schreibfunktionen speicherten Daten teils nicht zuverlässig über mehrere PCs hinweg (OneDrive + WAL-Modus-Konflikt bei `schulungen.db`)
- `_connect()` ist jetzt ein `@contextmanager`: `journal_mode = DELETE` (statt `WAL`), `synchronous = FULL`, Verbindung wird im `finally`-Block garantiert geschlossen
- Turso-Cloud-Sync für `schulungen.db` ergänzt (bisher einzige App-DB ohne Cloud-Anbindung): `mitarbeiter`, `schulungseintraege`, `fehlende_dokumente`, `schulungen_manuell`

**`database/turso_sync.py`**
- `TABLE_MAP` um die 4 neuen `schul__*`-Tabellen erweitert
- Entfernt: erzwungenes `PRAGMA journal_mode = WAL` in `pull_table()`/`pull_deletions()`, das den obigen Fix bei jedem Hintergrund-Sync rückgängig gemacht hätte

**Git / Build**
- Branch `fix` per Fast-Forward in `main` gemergt, nach `nesk13` gepusht
- Vollständiges ZIP-Backup erstellt, EXE neu gebaut (`dist/Nesk3.exe`)

---

## v3.9.1 (28.07.2026)

### ZÜP-Antrag, Bulmor-Einstellungen, ABCDE-Schnellauswahl, Verspätungs-Filter

**`gui/mitarbeiter_dokumente.py`**
- „Schulungen öffnen“-Button ersetzt durch „ZÜP Antrag“ (öffnet Köln/Bonn-Airport-Seite für dauerhaften Zugang) und „Vorlagen“ (Dialog mit „Neuantrag“ – 2 PDF-Vorlagen – und „Verlängerung“)
- Verspätungs-Export-Dialog (Excel): Mitarbeiter-Filter für Einzelexport
- Verspätungs-Protokoll: zweite Filterzeile mit Mitarbeiter-Filter + erweiterter Sortierung (Datum, Mitarbeiter A–Z/Z–A, Verspätung in Minuten, Anzahl je Mitarbeiter)

**`gui/dienstliches.py`**
- ABCDE-Schema: „✓ o.B.“-Schnellauswahl-Button je Zeile (A–E), Felder bleiben editierbar

**`functions/settings_functions.py`, `gui/einstellungen.py`, `gui/dienstplan.py`, `functions/staerkemeldung_dashboard_export.py`**
- Bulmor-Fahrzeuganzahl + Ampel-Schwellenwerte (rot/gelb) für Dienstplan-Word-Export jetzt über Einstellungen konfigurierbar

**`gui/dashboard.py`**
- Kachel „Schulungen – bald ablaufend“ blendet EH/Refresher aus

**Git / Build**
- Branch `28.7_anderung` in `main` gemergt und nach `nesk13` gepusht
- Vollständiges ZIP-Backup erstellt, EXE neu gebaut (`dist/Nesk3.exe`)

---

## v3.9.0 (28.07.2026)

### Schulungen – Einheitlicher E-Mail-Dialog & Dashboard-Übersicht

**`functions/schulungen_email.py`** _(neu)_
- `sende_schulung_ablauf_email(...)`: erstellt 2 Outlook-Entwürfe (Mitarbeiter + Herr Peters), inkl. ZÜP-Unterlagen-Info und fehlender Dokumente

**`gui/schulungen_kalender.py`**
- Alle 3 E-Mail-Auslösepunkte (Kalender-Tab, Mitarbeiter-Liste, `_MitarbeiterDetailDialog`) nutzen jetzt denselben `_schulung_email_erstellen()`-Dialog mit Mehrfachauswahl
- „Informiert am"-Datum konsistent überall gepflegt/angezeigt
- ZÜP-Zelle: Zeilenumbruch-Fix in der Matrix-Tabelle
- Fehlende Dokumente werden in allen 3 E-Mail-Pfaden berücksichtigt

**`gui/dashboard.py`**
- „Eigene Notizen" vertikal halbiert, neue Kachel „Schulungen – bald ablaufend" daneben (statt darunter)
- Zeigt Anzahl Mitarbeiter pro Schulungstyp/Dringlichkeit (keine Einzelnamen), bereits informierte MA aus der Hauptzahl ausgeschlossen aber separat als Zusatz-Info angezeigt
- Auto-Refresh alle 10 Minuten

**Git**
- Branch `dashi2` (Dashboard-Feature) in `main` gemergt
- Neues Remote `nesk13` hinzugefügt und `main` dorthin gepusht
- Vollständiges ZIP-Backup erstellt (`C:\Daten\Backup Nesk3\`)

---

## v3.8.0 (23.06.2026)

Details in CHANGELOG.md.

---

## v3.7.0 (06.05.2026)

### Sonderaufgaben – Vorfeldmitarbeiter & verbesserter Druckdialog

**`gui/sonderaufgaben.py`**
- Neuer Abschnitt „👷 Vorfeldmitarbeiter": 3 Gruppen (09-14, 14-19, 19-00), je 3 Dropdowns
- Dropdowns aus aktuellem Dienstplan befüllt (Tag + Nacht dedupliziert)
- Suffix: Schichttyp (T/T10/N/N10), Bulmorfahrer (B), E-Mobby-Fahrer (EM)
- Excel-Export Vorfeldmitarbeiterliste: Querformat A4, s/w, Spalten: Datum/Uhrzeit | MA1 | MA2 | MA3
- Druckdialog überarbeitet: Anzahl-Spinner pro Dokument (Standard: SA=2×, VM-Liste=3×)
- Drucken via PowerShell COM-Automation (Excel.Application, wartet auf Abschluss)

---

## v3.6.0 (26.03.2026)

### Schulungen-Modul

**`functions/schulungen_db.py`**
- `lade_mitarbeiter_mit_schulungen()`: MA + aktuellste Einträge pro Typ

**`gui/schulungen_kalender.py`**
- Neuer Tab „👥 Mitarbeiter-Liste"
- Freitextsuche, Status-Filter (7 Optionen), Schulungs-Filter (14 Typen)
- Matrix-Tabelle mit Farbkodierung
- `_MitarbeiterDetailDialog` (Doppelklick)
- `_SchulungBearbeitenDialog`: auto Gültig-bis-Berechnung nach Typ

---

## v3.5.1 (21.03.2026)

### Tab-Design Harmonisierung

- Einheitliches Tab-Design `#1565a8` in allen 11 GUI-Dateien
- Full-Page-Tabs: `setDocumentMode(True)` + 3px Underline
- Nested-Tabs: 2px Underline + `#e8ecf0`-Hintergrund

### Fade-Animation

**`gui/main_window.py`**
- 180ms OutCubic Fade-In bei Seitenwechsel
- QGraphicsOpacityEffect + QPropertyAnimation (0→1)
- Effect nach Animation entfernt (kein Performance-Impact)

### Mitarbeiter-Reorganisation

**`gui/mitarbeiter.py`**
- Tab „Dokumente" → „🗂️ Verwaltung"
- Nur noch 2 Tabs: Verwaltung | Übersicht

**`gui/mitarbeiter_dokumente.py`**
- Sidebar: Emojis → Bullet Points
- Trennlinie + neue Einträge: 🖨️ Ausdrucke, 🤒 Krankmeldungen
- `_zeige_sonderkategorie()`: DokumentBrowserWidget für Ausdrucke/Krankmeldungen

### Sonderaufgaben – Ordner & Wiederherstellen

**`gui/sonderaufgaben.py`**
- Treeview-Überschrift: „Gespeicherte Aufgaben" → „📁 Dienstpläne"
- „📂 Ordner öffnen"-Button
- „↩️ Wiederherstellen"-Button: Dropdown + Formular-Befüllung
- `_restore_last()`, `_load_from_excel()`: liest alle Felder aus gespeicherter Excel

---

## v3.5.0 (21.03.2026)

### Passagieranfragen – Neues Sidebar-Modul

**`gui/passagieranfragen.py`** (neu)
- Outlook-Posteingang (letzte 75 E-Mails) direkt in der App
- Auto-Extraktion: Name, E-Mail, Flugnummer, Datum, Rückflug
- 4 Antwort-Szenarien (Bestätigung, Fehlend, Parkplatz, Info)
- Outlook-Entwurf via win32com, DRK-Logo als CID-Inline-Bild
- Betreff auto-erstellt: „PRM-Service – FH Köln/Bonn | Name | Flug | Datum"

**`gui/main_window.py`**
- PassagieranfragenWidget als Index 16 registriert

---

## v3.4.5 (20.03.2026)

### Sidebar – Animiertes Logo

**`gui/main_window.py`**
- `_NeskLogoWidget`: Teal-Ring (vorwärts) + Gold-Ring (rückwärts) + Shimmer
- QTimer 30ms (~33 FPS), Hintergrundfarbe exakt `#354a5e`
- Sidebar scrollbar (QScrollArea)

### Übergabe – HTML-E-Mail überarbeitet

**`gui/uebergabe.py`**
- HTML-E-Mail: DRK-roter Header-Banner, farbige Sektionen, Tabellen
- Info-Tabelle im Header: Datum, Schicht, Ersteller, Patienten
- Neue Sektion „Patienten DRK Station"
- Bugfix `NameError pat_html`

---

## v3.4.4 (14.03.2026)

### Dienstplan – Word-Export

**`gui/dienstplan.py`**
- Doppeltes Speichern entfernt
- Direkter Datei-Speicherdialog (kein Zwischen-Dialog)

---

## v3.4.3 (12.03.2026)

### Übergabe – Verspätungen

**`gui/uebergabe.py`**
- Nachtdienst: Vortag-Verspätungen nicht mehr automatisch angezeigt
- Blaue Einträge immer sichtbar (auch nach Speichern)
- Manueller ➕-Button speichert direkt in `verspaetungen.db`
- Datum-Feld, editierbare Sollzeit
- Bugfix: Duplikate nach `(mitarbeiter, dienstbeginn)` dedupliziert
- E-Mail: Datum pro Eintrag

### Backup-System

**`main.py`**
- Tages-Ordner `db_backups/YYYY-MM-DD/`
- Max. 5 Backups/DB/Tag
- Max. 7 Tages-Ordner

---

## v3.4.2 (12.03.2026)

### Übergabe – Bugfixes

- Auto-geladene Vortag-Verspätungen nach Speichern sichtbar
- Blaue Einträge werden in `uebergabe_verspaetungen` gespeichert
- Duplikate via `saved_keys`-Set verhindert
- E-Mail-Dialog: Datum-Filter für Verspätungen
- Sonderaufgaben: `_combo_to_line()` als eigenständige Methode

---

## v3.4.1 (11.03.2026)

### Hilfe-Dialog – Screenshots & Benutzeranleitung

**`gui/hilfe_dialog.py`**
- Tab „📸 Vorschau": 2-spaltige Kachelgalerie aller App-Seiten
- `_ScreenshotCard`, `_FullscreenPreview`
- Screenshots in `Daten/Hilfe/screenshots/{idx:02d}.png`

**`gui/main_window.py`**
- `grab_all_screenshots(callback)`: Timer-basierter Screenshot-Durchlauf (300ms/Seite)

**`docs/BENUTZERANLEITUNG.md`** (neu)
- Vollständige Benutzeranleitung (17 Abschnitte, Mermaid-Diagramme)

---

## v3.4.0 (11.03.2026)

### Dienstliches – Medikamentengabe als Tabelle

**`gui/dienstliches.py`**
- `medikamente`-Tabelle in `patienten_station.db` (id, patienten_id, medikament, dosis, applikation)
- `_build_grp_medikamente()`, Methoden für Hinzufügen/Entfernen
- Word-Export: Medikamenten-Tabelle in Abschnitt 7
