# Changelog – Nesk3

Alle Änderungen in chronologischer Reihenfolge.  
Format: `[Datum] Beschreibung – betroffene Dateien`

---

## 01.09.2026 – v3.12.0 (Branch `abhacken`, gemergt in `main`)

### Verbesserung: Abhak-Feature für SL-Einsätze/Patienten Station + SL-Namen-Auswahl

#### `gui/dienstplan.py` (`ExportDialog`)
- Checkboxen bei "Letzte 3 Tage – Einsätze & Patienten Station" waren auf manchen
  Windows-Systemen unsichtbar (fehlendes `QCheckBox::indicator`-Styling) – jetzt
  explizit gestylt (weiß/grauer Rahmen, blau wenn gehakt, grün/deaktiviert wenn
  bereits gezählt), Klickfläche vergrößert.
- Vor dem Export wird jetzt geprüft, ob noch nicht abgehakte Einsätze/Patienten der
  letzten 3 Tage vorhanden sind – Warnung mit "Ignorieren" (Export trotzdem
  fortsetzen) oder "Abbrechen" (zurück zum Dialog zum Abhaken, Default).
- "SL Tag (Name)"/"SL Nacht (Name)" von reinem Textfeld auf editierbare Auswahl
  (Dropdown + Autovervollständigung) umgestellt, befüllt mit zuletzt verwendeten
  Namen aus der Export-Historie (Freitext für neue Namen weiterhin möglich).

#### `database/export_historie_db.py`
- Neue Funktion `lade_bekannte_sl_namen()`: liefert bisher verwendete SL-Tag/-Nacht-
  Namen aus allen Export-Historie-Einträgen, dedupliziert, neueste zuerst.

---

## 01.09.2026 – v3.11.0 (Branch `verg`, gemergt in `main`)

### Neu: Verspätungs-Vergleich mehrerer Monate je Mitarbeiter

#### `gui/verspaetung_vergleich.py` (neu)
- Neuer Button "🔀 Vergleich" neben "📚 Stapelerfassung" (Mitarbeiter → Verspätung), öffnet
  `VergleichDialog`.
- Dynamische Liste von Zeiträumen (Monat/Jahr) statt fix zwei Monaten: "➕ Weiteren Monat
  hinzufügen"-Button, Entfernen-Button je Zeile (aktiv ab dem 3. Zeitraum), Standard:
  Vormonat vs. aktueller Monat.
- Je Mitarbeiter Anzahl + Ø-Minuten der echten Verspätungen (verspaetung_min > 0) pro
  Zeitraum, plus Bewertung: bei genau 2 Zeiträumen einfacher direkter Vergleich
  ("▼ Verbessert (X weniger)"); ab 3 Zeiträumen wird der gesamte Verlauf betrachtet
  ("▼ Durchgehend verbessert"/"▲ Durchgehend verschlechtert" bei einheitlichem Trend,
  sonst "↕ Schwankend, per Saldo verbessert/verschlechtert").
- Eigenes QPainter-Balkendiagramm (kein QtCharts in PySide6 verfügbar) mit einem Balken
  je Zeitraum und Mitarbeiter, KPI-Zeile (Verbessert/Verschlechtert/Unverändert/Gesamt).
- Excel-Export: Übersichtsblatt "Vergleich" (Kopfzeile + Mitarbeiter-Spalte fixiert via
  `freeze_panes`) plus ein eigenes Tabellenblatt je Zeitraum mit den Einzel-Verspätungen.
- Neuer Button "📧 Per E-Mail senden": erzeugt die Excel-Datei automatisch und öffnet
  einen Outlook-Entwurf (kein Auto-Send) an `erste-hilfe-station-flughafen@drk-koeln.de`
  mit Anhang, adressiert an Herrn Peters. Nutzt bestehende Infrastruktur aus
  `functions/handys_email.py` (`_outlook_mail_oeffnen`, `_absender_name`) statt einer
  Neuimplementierung.

#### `gui/mitarbeiter_dokumente.py`
- Neuer `_btn_vergleich` in allen Sichtbarkeits-Umschaltungen (`_zeige_kategorie`,
  `_zeige_sonderkategorie`, `_zeige_laufzettel_kategorie`) verdrahtet.

---

## 23.08.2026 – v3.10.0 (Branch `stapel`, gemergt in `main`)

### Neu: Stapelerfassung für Verspätungen aus mehreren Dienstplänen

#### `gui/verspaetung_stapelerfassung.py` (neu)
- Neuer Button "📚 Stapelerfassung" neben "⏰ Verspätung erfassen" (Mitarbeiter → Verspätung)
- 2-stufiger Workflow-Dialog: 1) mehrere Dienstplan-Excel-Dateien eines Zeitraums auswählen
  (automatische Datumserkennung, korrigierbar), 2) kombinierte Liste aller eingeteilten
  Mitarbeiter (Tag- + Nachtschicht) mit Status (Offen/Bereits in DB/Erfasst/Kein Vorfall),
  Filter (Suche/Datum/"Nur offene anzeigen") und pro Zeile Button "✏ Erfassen", der den
  bekannten Verspätungs-Dialog vorbefüllt (Datum, Dienst, Soll-Beginn, Ist-Zeit aus dem
  Dienstplan, Notiz als Begründung) – jede Bestätigung speichert sofort, Nutzer bleibt
  jederzeit in Kontrolle.
- Zusätzliches Feld "Schichtleiter/in" befüllt "Aufgenommen von" automatisch für die
  gesamte Sitzung.
- Duplikat-Erkennung gegen bestehende DB-Einträge, automatische Zusammenführung bei
  vertauschtem Vor-/Nachnamen im Dienstplan.

#### `gui/mitarbeiter_dokumente.py`
- `_VerspaetungDialog`: Schnellauswahl-Button "+15 Minuten" ergänzt.

### Fix: verspaetungen.db fror App beim Tab-Wechsel Statistik → Protokoll dauerhaft ein

#### `functions/verspaetung_db.py`
- `_connect()` von WAL-Modus (Verbindung wurde über `with` nie explizit geschlossen) auf
  klassischen DELETE-Journal-Modus mit garantiertem `conn.close()` umgestellt (identisches
  Muster wie zuvor bei `schulungen_db.py`) – vermeidet Konflikte mit OneDrive-Sync.
- Neue Bulk-Funktionen `mitarbeiter_screenshot_anzahl_alle()` und
  `screenshot_anzahl_fuer_ids()` ersetzen ein N+1-Abfragemuster (bis zu ~200 einzelne
  DB-Verbindungen für Screenshot-Zählungen).

#### `gui/mitarbeiter_dokumente.py`
- Eigentliche Ursache des Einfrierens gefunden: `_versp_table`/`_stat_table`/
  `_stat_detail_table` haben mehrere `ResizeToContents`-Spalten, die bei Massen-Befüllung
  (hunderte Zeilen) während eines laufenden Tab-Wechsels zu einer O(Zeilen²)-Neuberechnung
  führten. Fix: Resize-Modi werden vor der Befüllung auf `Fixed` umgeschaltet und danach
  wiederhergestellt + einmalig `resizeColumnsToContents()`.

---

## 19.08.2026 – Branch `versp` (noch nicht in main gemergt)

### Verspätungs-Statistik: Excel-/PDF-Export + Screenshots je Vorfall

#### `functions/verspaetung_db.py`
- Neue Tabelle `verspaetungen_screenshots` (verspaetung_id, dateipfad, erstellt_am)
- Neue Funktionen: `screenshot_pfad_fuer()`, `screenshot_registrieren()`, `screenshots_laden()`, `screenshot_loeschen()`
- Screenshots werden als Dateien unter `Daten/Spät/Screenshots/` abgelegt, Turso-Sync wie bei den übrigen Tabellen (nur Metadaten/Pfad, keine Bilddaten)

#### `database/turso_sync.py`
- `TABLE_MAP` um `("verspaetungen.db", "verspaetungen_screenshots")` → `vers__screenshots` erweitert

#### `gui/mitarbeiter_dokumente.py`
- Statistik-Tab (Mitarbeiter → Verspätung → Statistik): neue Buttons "📊 Excel-Export" und "📄 PDF-Export", die genau den aktuell gefilterten Zeitraum/Mitarbeiter exportieren
- Neue Funktion `_verspaetungen_als_pdf_speichern()` (reportlab): PDF mit Kennzahlen, Übersicht je Mitarbeiter und allen Einzelvorfällen; angehängte Screenshots werden direkt unter dem jeweiligen Vorfall eingebettet
- "Alle Vorfälle"-Tabelle im Statistik-Tab: neue Spalte "Screenshots" (Anzahl) + Button "📷 Screenshots verwalten" (auch per Doppelklick), öffnet neuen Dialog `_ScreenshotsDialog` zum Anhängen (Datei-Auswahl oder direkt aus der Zwischenablage einfügen), Ansehen und Entfernen von Screenshots je Vorfall

#### `requirements.txt`
- `reportlab` ergänzt (für PDF-Export)

### Nachtrag: Screenshots auch direkt am Mitarbeiter anheften (nicht nur je Vorfall)

#### `functions/verspaetung_db.py`
- Neue Tabelle `mitarbeiter_screenshots` (mitarbeiter, dateipfad, erstellt_am) + Funktionen
  `mitarbeiter_screenshot_pfad_fuer()`, `mitarbeiter_screenshot_registrieren()`,
  `mitarbeiter_screenshots_laden()`, `mitarbeiter_screenshot_loeschen()`
- Dateien liegen unter `Daten/Spät/Screenshots_Mitarbeiter/`

#### `database/turso_sync.py`
- `TABLE_MAP` um `("verspaetungen.db", "mitarbeiter_screenshots")` → `vers__ma_screenshots` erweitert

#### `gui/mitarbeiter_dokumente.py`
- `_ScreenshotsDialog` generalisiert (nimmt jetzt `lade_fn`/`pfad_fn`/`registrieren_fn`/`loeschen_fn`
  statt fest verdrahteter Vorfall-Funktionen), damit derselbe Dialog für Vorfälle UND Mitarbeiter nutzbar ist
- Statistik-Tabelle (obere, aggregierte Mitarbeiter-Übersicht) hat jetzt Spalte "Screenshots" +
  Button "📷 Screenshots (Mitarbeiter) verwalten" – erlaubt allgemeine Screenshots pro Mitarbeiter,
  unabhängig von einem einzelnen Verspätungs-Vorfall

---

## 07.08.2026 – v3.9.2

### Schulungen – "informiert" wird jetzt zuverlässig gespeichert (OneDrive-Sync-Fix) + Turso-Cloud-Sync

#### `functions/schulungen_db.py`
- **Bugfix**: `setze_informiert()` (und alle anderen Schreibfunktionen der Schulungen-Datenbank) speicherten Daten teils nicht zuverlässig über mehrere PCs hinweg, wenn `schulungen.db` per OneDrive synchronisiert wurde
- Ursache: `PRAGMA journal_mode = WAL` erzeugte `schulungen.db-wal`/`-shm`-Sidecar-Dateien; Datenbankverbindungen wurden nie explizit geschlossen (`with _connect() as conn:` committet nur, schließt aber nicht) → OneDrive konnte die WAL/SHM-Dateien nicht zuverlässig synchronisieren
- Fix: `_connect()` ist jetzt ein `@contextmanager`, der `journal_mode` auf `DELETE` umstellt (statt `WAL`), `synchronous = FULL` setzt und die Verbindung im `finally`-Block garantiert schließt
- Neu: Turso-Cloud-Sync für `schulungen.db` ergänzt (bisher als einzige App-Datenbank ohne Cloud-Anbindung) – `mitarbeiter`, `schulungseintraege`, `fehlende_dokumente`, `schulungen_manuell` werden nun nach jeder Änderung zusätzlich in die Turso-Cloud gepusht

#### `database/turso_sync.py`
- `TABLE_MAP` um die 4 neuen `schul__*`-Tabellen erweitert
- Entfernt: hart erzwungenes `PRAGMA journal_mode = WAL` in `pull_table()`/`pull_deletions()`, das den obigen Fix bei jedem Hintergrund-Sync (alle 30s) wieder rückgängig gemacht hätte

#### Git / Build
- Branch `fix` per Fast-Forward in `main` gemergt, nach `nesk13` gepusht
- Vollständiges ZIP-Backup erstellt (`C:\Daten\Backup Nesk3\`)
- EXE mit PyInstaller neu gebaut (Ausgabe: `dist/Nesk3.exe`)

---

## 28.07.2026 – v3.9.1

### ZÜP-Antrag, Bulmor-Einstellungen, ABCDE-Schnellauswahl, Verspätungs-Filter

#### `gui/mitarbeiter_dokumente.py`
- „Schulungen öffnen"-Button ersetzt durch **„ZÜP Antrag"** (öffnet die offizielle Köln/Bonn-Airport-Seite für den dauerhaften Zugang) und **„Vorlagen"** (Dialog mit „Neuantrag" – öffnet zwei ZÜP-PDF-Vorlagen – und „Verlängerung")
- Verspätungs-Export-Dialog (Excel): neuer Mitarbeiter-Filter, um nur die Verspätungen einer einzelnen Person zu exportieren
- Verspätungs-Protokoll-Tab: zweite Filterzeile mit Mitarbeiter-Filter (Dropdown) und erweiterter Sortierung (Datum auf-/absteigend, Mitarbeiter A–Z/Z–A, Verspätung nach Minuten, Anzahl Verspätungen je Mitarbeiter)

#### `gui/dienstliches.py`
- ABCDE-Schema (Patienten erfassen): „✓ o.B."-Button je Zeile (A–E) füllt einen Standardtext („frei, unauffällig" usw.) in das jeweilige Feld, bleibt weiterhin frei editierbar

#### `functions/settings_functions.py`, `gui/einstellungen.py`, `gui/dienstplan.py`, `functions/staerkemeldung_dashboard_export.py`
- Bulmor-Fahrzeuganzahl und Ampel-Schwellenwerte (rot/gelb) für den Word-Export „Dienstplan" sind jetzt in den Einstellungen konfigurierbar statt hartcodiert

#### `gui/dashboard.py`
- Kachel „Schulungen – bald ablaufend" zeigt keine EH-/Refresher-Einträge mehr an

#### Git / Build
- Branch `28.7_anderung` in `main` gemergt, nach `nesk13` gepusht
- Vollständiges ZIP-Backup erstellt (`C:\Daten\Backup Nesk3\`, Kopie in `Backup Neu ab 20.03\`)
- EXE mit PyInstaller neu gebaut (Ausgabe: `dist/Nesk3.exe`)

---

## 28.07.2026 – v3.9.0

### Schulungen – Einheitlicher E-Mail-Dialog, Dashboard-Übersicht

#### `functions/schulungen_email.py` _(neu)_
- `sende_schulung_ablauf_email(ma, schulungen, antragsart, informiert_am, absender_name, ma_email_override, fehlende_dokumente)`: erstellt zwei Outlook-Entwürfe (Mitarbeiter + Herr Peters) für eine oder mehrere abgelaufene/ablaufende Schulungen
- Berücksichtigt ZÜP-Antragsart, fehlende Mitarbeiter-E-Mail (Override), fehlende Dokumente

#### `gui/schulungen_kalender.py`
- **Einheitlicher E-Mail-Workflow**: `_MitarbeiterDetailDialog._sende_email()` und `_MitarbeiterListeWidget._sende_email()` nutzen jetzt denselben `_schulung_email_erstellen()`-Dialog wie der Kalender-Tab (Mehrfachauswahl der Schulungen)
- „Informiert am"-Datum wird konsistent in Kalender, Mitarbeiter-Liste und Detaildialog gepflegt und angezeigt
- ZÜP-Zelle: Zeilenumbruch-Fix in der Matrix-Tabelle
- Fehlende Dokumente werden in allen 3 E-Mail-Auslösepunkten berücksichtigt

#### `gui/dashboard.py`
- „Eigene Notizen" vertikal halbiert; neue Kachel „Schulungen – bald ablaufend" rechts daneben (statt darunter)
- Übersicht zeigt Anzahl Mitarbeiter je Schulungstyp/Dringlichkeit (keine Einzelnamen)
- Bereits informierte Mitarbeiter werden aus der Hauptzahl ausgeschlossen, aber zusätzlich als „· X bereits informiert" angezeigt
- Farbkodierung wie im Schulungskalender (abgelaufen/rot/orange/gelb), Sortierung nach Dringlichkeit, Auto-Refresh alle 10 Minuten

---

## 06.05.2026 – v3.7.0

### Sonderaufgaben – Vorfeldmitarbeiter & verbesserter Druckdialog

#### `gui/sonderaufgaben.py`
- **Neuer Abschnitt „👷 Vorfeldmitarbeiter"** im Sonderaufgaben-Formular:
  - 3 Gruppen (09:00–14:00, 14:00–19:00, 19:00–00:00), je 3 Mitarbeiter-Slots
  - Dropdowns aus dem aktuellen Dienstplan befüllt (Tag + Nacht dedupliziert)
  - Jeder Eintrag zeigt Schichttyp (T/T10/N/N10), Bulmorfahrer (B) und E-Mobby-Fahrer (EM) als Suffix
- **Excel-Export Vorfeldmitarbeiterliste** (`Daten/vorfeldmit/`):
  - Querformat A4, schwarz-weiß optimiert (kein Farbhintergrund)
  - Spalten: Datum/Uhrzeit | Mitarbeiter 1 | Mitarbeiter 2 | Mitarbeiter 3
  - Namen mit Schichttyp-Abkürzungen: `Müller [T10, B]`
  - Fußzeile: Bearbeitung (Groß) / Version / Datum
- **Druckdialog komplett überarbeitet**:
  - Individuelle Anzahl pro Dokument: Sonderaufgaben `×` Spinner, Vorfeldmitarbeiterliste `×` Spinner
  - Standardwerte: Sonderaufgaben = 2×, Vorfeldmitarbeiterliste = 3×
  - Spinner deaktiviert wenn zugehörige Checkbox abgehakt
  - Drucken via PowerShell COM-Automation (Excel.Application) – wartet auf Abschluss vor nächster Datei

---

## 26.03.2026 – v3.6.0

### Schulungen-Modul – Mitarbeiter-Liste, Suche/Filter und Datum-Bearbeitung

#### `functions/schulungen_db.py`
- Neue Funktion `lade_mitarbeiter_mit_schulungen()`: Alle Mitarbeiter mit aktuellsten Schulungseinträgen pro Typ
- DB-Reset + Neu-Import aus Excel (176 Mitarbeiter, 0 Duplikate)

#### `gui/schulungen_kalender.py`
- **Neuer Tab „👥 Mitarbeiter-Liste"** neben dem Kalender-Tab:
  - Freitextsuche nach Name (mit ✕-Löschen)
  - Status-Filter: Alle / Abgelaufen / ≤1 Mon. / ≤2 Mon. / ≤3 Mon. / OK / Kein Eintrag
  - Schulungs-Filter: alle 14 Schulungstypen einzeln wählbar
  - Matrix-Tabelle: EH, Refresher, ZÜP, Ärztl., FS-K. mit Farbkodierung
  - Mitarbeiter ohne Einträge grau ans Ende sortiert, Anzahl in Statusleiste
- **`_MitarbeiterDetailDialog`** (Doppelklick auf MA):
  - Alle 14 Schulungstypen in einer Tabelle
  - Fehlende Einträge grau / leer (keine Fehlinformation)
  - Warnung wenn MA überhaupt keine Einträge hat
- **`_SchulungBearbeitenDialog`** (✏️-Button oder Doppelklick pro Zeile):
  - Datum-Picker „Absolviert am" + automatische Berechnung von „Gültig bis"
  - `intervall`-Typen (EH +2J, Refresher +1J): Gültig-bis auto-berechnet
  - `direkt`-Typen (ZÜP, Ärztl.): manuelles Gültig-bis-Feld
  - `einmalig`-Typen: kein Ablaufdatum
  - Speichert direkt per UPDATE/INSERT in `schulungseintraege`
  - Status wird automatisch neu berechnet; Dialog + Liste aktualisieren sofort

---

## 21.03.2026 – v3.5.1

### Tab-Design – Harmonisierung aller GUI-Tabs

#### 11 GUI-Dateien
- **Einheitliches Tab-Design** über alle Module: `#1565a8` als Primärfarbe, konsistente Hover-States, einheitliche Schriftart Segoe UI
- **Full-Page-Tabs** (Aufgaben, Passagiere, Mitarbeiter, Dienstliches, Telefonnummern, Dokumente): `setDocumentMode(True)` + 3px Underline
- **Nested/Dialog-Tabs** (Aufgaben Nacht, Aufgaben Tag, Fahrzeuge, Beschwerden, Hilfe): 2px Underline mit `#e8ecf0`-Hintergrund
- Ersetzt drei verschiedene Blautöne (`#1565a8`, `#0a6ed1`, `#0a73c4`) durch einheitliches Blau

### Seitennavigation – Fade-Animation

#### `gui/main_window.py`
- **Sanfte Fade-In-Animation** (180ms, OutCubic) bei jedem Seitenwechsel
- `QGraphicsOpacityEffect` + `QPropertyAnimation` – Opacity 0→1
- GraphicsEffect wird nach Animation automatisch entfernt (kein Performance-Impact)

### Mitarbeiter – Verwaltung & Sidebar-Reorganisation

#### `gui/mitarbeiter.py`
- Tab „Dokumente“ umbenannt in **„🗂️ Verwaltung“**
- Tabs „Ausdrucke“ und „Krankmeldungen“ als Top-Level-Tabs entfernt
- Nur noch 2 Tabs: Verwaltung | Übersicht
- Nicht mehr benötigte Imports entfernt (DokumentBrowserWidget, os, BASE_DIR)

#### `gui/mitarbeiter_dokumente.py`
- Sidebar: 📁-Emojis durch **● Bullet Points** ersetzt
- **Trennlinie** nach Kategorien + 2 neue Einträge: 🖨️ Ausdrucke, 🤒 Krankmeldungen
- **Tab 4 + Tab 5**: Eingebettete `DokumentBrowserWidget`-Instanzen für Ausdrucke (Daten/Vordrucke) und Krankmeldungen (03_Krankmeldungen)
- Neue Methode `_zeige_sonderkategorie()` für DokumentBrowser-Anzeige

### Sonderaufgaben – Ordner & Wiederherstellen

#### `gui/sonderaufgaben.py`
- Treeview-Überschrift: „Gespeicherte Aufgaben“ → **„📁 Dienstpläne“**
- **„📂 Ordner öffnen“**-Button: öffnet `Backup Data/Dokumente/Sonderaufgaben` im Explorer
- **„↩️ Wiederherstellen“**-Button: Dropdown-Auswahl aller gespeicherten Sonderaufgaben-Dateien, lädt Werte zurück ins Formular
- Neue Methoden `_restore_last()`, `_load_from_excel()` – liest alle Felder (Aufgaben, Service Point, Bemerkung) aus gespeicherter Excel

---

## 21.03.2026 – v3.5.0

### Passagieranfragen – Neues Sidebar-Modul

#### `gui/passagieranfragen.py` (neu)
- **Neues Widget** „✉️ Passagieranfragen" als eigene Sidebar-Seite (Index 16)
- **Outlook-Posteingang direkt in der App**: Button „📬 Posteingang" öffnet Dialog mit den letzten 75 E-Mails (Datum, Von, Betreff), Doppelklick lädt E-Mail ins Eingabefeld
- **Automatische Datenextraktion** aus dem E-Mail-Text: Name (5-Stufen-Strategie: Vorname/Nachname-Labels, Anrede-Block, Fließtext, Von-Header), E-Mail-Adresse, Flugnummer, Datum, Rückflug
- **Absender-E-Mail direkt aus Outlook** (`SenderEmailAddress`-Eigenschaft) – nicht aus dem Body-Text; Exchange-interne Adressen (EX:/O=) werden automatisch übersprungen
- **Anrede-Dropdown** (–, Herr, Frau) – wird aus E-Mail extrahiert oder manuell gesetzt
- **Personalisierte Begrüßung**: „Sehr geehrter Herr Müller," / „Sehr geehrte Frau Müller,"
- **Bezug-Zeile** nach der Anrede: „Bezug: Flug EW583, 19.03.2026"
- **4 Antwort-Szenarien** (einheitliche Dunkelblau-Buttons `#1e5799`):
  - Szenario 1: Alle Angaben vorhanden – Eintragungsbestätigung + Hinweise
  - Szenario 2: Fehlende Informationen – Anforderung der 4 Pflichtfelder
  - Szenario 3: Abholung am Parkplatz
  - Szenario 4: Allgemeine PRM-Service-Info (5 Schritte)
- **„+ Flugdaten anfordern"-Checkbox**: fügt bei allen Szenarien Bullet-Liste der fehlenden Daten vor der Signatur ein
- **Outlook-Entwurf via win32com** (`create_outlook_draft()`): DRK-Logo als CID-Inline-Bild, Outlook-Standardsignatur automatisch angehängt
- **Betreff** wird automatisch zusammengestellt: „PRM-Service – Flughafen Köln/Bonn | Name | Flug EW583 | 19.03.2026"

#### `gui/main_window.py`
- Import `PassagieranfragenWidget` ergänzt
- `NAV_ITEMS` Index 16: `("✉️", "Passagieranfragen", 16)`
- Seite im Stack und Refresh-Map registriert

---

## 20.03.2026 – v3.4.5

### Sidebar – Animiertes Logo

#### `gui/main_window.py`
- **`_NeskLogoWidget`** (neue Klasse): ersetzt das statische Logo durch eine animierte Widget-Darstellung mit `QTimer` (30 ms / ~33 FPS)
- **Teal-Ring** (vorwärts) + **Gold-Ring** (rückwärts) + **Shimmer-Effekt** auf dem NeSk-Schriftzug
- **Hintergrundfarbe exakt `#354a5e`** (identisch zur Sidebar) – keine Farbdifferenz mehr, keine Zierstreifen
- **Sidebar scrollbar**: `QScrollArea` (4 px, halbtransparent) damit Logo und Buttons auch bei kleinem Fenster sichtbar bleiben
- Logo sitzt randlos (keine seitlichen Margins) im äußeren Container

### Übergabe – HTML-E-Mail komplett überarbeitet

#### `gui/uebergabe.py`
- **HTML-E-Mail**: vollständiges Redesign mit DRK-rotem Header-Banner, farbigen Abschnitts-Boxen und HTML-Tabellen
- **Info-Tabelle im Header**: Datum, Schicht, Ersteller, Anzahl Patienten – ersetzt den alten Plaintext-Header
- **Fahrzeuge**: E-Mail zeigt jetzt nur KZ + Notiz-Spalte (Status entfernt)
- **Neue Sektion „Patienten DRK Station“**: eigene Checkboxen im Dialog; Patienten mit Uhrzeiten wie Einzätze anzeigbar
- **Bugfix**: `NameError pat_html` behoben – der Aufbau-Block fehlte im `_senden()`-Ablauf

---

## 14.03.2026 – v3.4.4

### Dienstplan – Word-Export bereinigt

#### `gui/dienstplan.py`
- **Doppeltes Speichern entfernt**: Der zweite „Kopie speichern unter…“-Dialog nach dem Export wurde entfernt
- **Speicherort-Button entfernt**: Der „Speicherort wählen…“-Button im Export-Dialog entfällt; der Datei-Speicherdialog öffnet sich jetzt direkt beim Klick auf „Exportieren“

#### `functions/staerkemeldung_export.py`
- Kleinere Anpassungen im Zuge des Export-Refactorings

---

## 12.03.2026 – v3.4.3 / Version 1.1

### Übergabe – Verspätungen komplett überarbeitet

#### `gui/uebergabe.py`
- **Nachtdienst**: Vortag-Verspätungen werden nicht mehr automatisch angezeigt (weder im Formular noch in der E-Mail)
- **Blaue Einträge** aus Mitarbeiter-Dokumentation werden jetzt **immer** angezeigt – auch nach dem Speichern eines Protokolls
- **Manuell hinzufügen** (➕-Button) speichert direkt in `verspaetungen.db` inkl. Datum-Feld
- **Datum-Feld** im Erfassungsdialog: Datum des Vorfalls auswählbar (Standard = Protokolldatum)
- **Sollzeit editierbar** mit oranger Warnmeldung bei manueller Änderung
- **Bugfix Dopplungen**: `db_eintraege` nach `(mitarbeiter, dienstbeginn)` dedupliziert
- **E-Mail**: Datum (📅 dd.MM.yyyy) pro Verspätungseintrag in der E-Mail
- **E-Mail**: DB-Einträge werden bevorzugt (haben Datum), Legacy-Tupel nur als Fallback

### Backup-System

#### `main.py`
- **Neue Backup-Struktur**: Tages-Ordner `db_backups/YYYY-MM-DD/` statt flacher Dateiablage
- **Max. 5 Backups** je Datenbank pro Tag (automatische Bereinigung)
- **Max. 7 Tages-Ordner** – ältere Ordner beim App-Start automatisch gelöscht

---

## 12.03.2026 – v3.4.2

### Übergabe – Verspätungs-Bugfixes & Verbesserungen

#### `gui/uebergabe.py`
- **Bugfix**: Auto-geladene Vortag-Verspätungen beim Nachtdienst wurden nach Speichern nicht mehr angezeigt → `protokoll_id is None`-Guard entfernt; Vortag wird immer geladen
- **Bugfix**: Automatisch angezeigte blaue Einträge wurden nicht in `uebergabe_verspaetungen` gespeichert → `_speichern()` persistiert jetzt auch `_verspaetungen_db_entries`
- **Bugfix**: Duplikate nach Reload → Dedup-Logik via `saved_keys`-Set
- **E-Mail-Dialog**: Datum-von/bis-Filter (`QDateEdit`) für verspätete Mitarbeiter; Default Tagdienst=heute, Nachtdienst=Vortag→heute
- **„Aus Verspätungen wählen"**: letzte 7 Tage mit `[dd.MM.yyyy]`-Datum-Prefix

#### `gui/sonderaufgaben.py`
- **Bugfix**: `_combo_to_line()` war unreachable Code hinter `return` von `_bulmor_status_style` → als eigenständige Methode wiederhergestellt; Namen aus ComboBoxen werden korrekt auf Vorlage übertragen

#### `functions/verspaetung_db.py`
- **Neue Funktion** `lade_verspaetungen_letzter_zeitraum(tage: int = 7)`: lädt alle Verspätungseinträge der letzten N Tage (Dedup, sortiert neueste zuerst)

### Einsätze & Patienten DRK Station

#### `gui/dienstliches.py`
- **Sortierung Einsätze**: von `DESC` auf `ASC` → neue Einträge werden am Ende der Liste angereiht
- **Sortierung Patienten**: gleiches Prinzip – chronologisch aufsteigend
- **Keine Pflichtfelder**: Validierung im Einsatz-Dialog (`_on_accept`) und Patienten-Dialog (`_validate`) entfernt – alle Felder optional

---

## 11.03.2026 – v3.4.1

### Hilfe-Dialog: Live-Screenshot-Galerie + Benutzeranleitung

#### `gui/hilfe_dialog.py`
- **Neuer Tab "📸 Vorschau"**: 2-spaltige Kachelgalerie aller 14 App-Seiten als Screenshots
- **`_ScreenshotCard`**: Kachel mit Thumbnail (430×210 px), Hover-Highlight, Klick öffnet Vollbild
- **`_FullscreenPreview`**: Modaler Vollbild-Dialog (maximierbar, Scrollbar, dunkler Hintergrund)
- **Schaltfläche „Screenshots erstellen / aktualisieren“**: durchläuft alle Seiten, zeigt Fortschritt
- Screenshots werden in `Daten/Hilfe/screenshots/{idx:02d}.png` gespeichert
- Status-Label: zeigt Anzahl vorhandener Screenshots und Speicherpfad
- Platzhalter-Kacheln (Emoji) wenn noch kein Bild vorhanden

#### `gui/main_window.py`
- **`grab_all_screenshots(callback=None)`**: Neue Methode navigt timer-basiert (300 ms/Seite) alle 14 Seiten durch, speichert `QStackedWidget.grab()` als PNG, ruft danach `callback(paths)` auf

#### `docs/BENUTZERANLEITUNG.md` _(neu)_
- Vollständige deutschsprachige Benutzeranleitung (17 Abschnitte)
- ASCII-UI-Mockups aller Module, Mermaid-Ablaufdiagramme, Tabellen
- Abdeckung: alle 14 nav-Bereiche inkl. Tagesausweis-Panel, ABCDE-Schema, Backup-Typen

---

## 11.03.2026 – v3.4.0

### Medikamentengabe als Tabelle, Sonderaufgaben-Erweiterungen, Dienstplan-Verbesserungen

#### `gui/dienstliches.py`
- **Medikamentengabe** komplett neu als Tabelle (wie Verbrauchsmaterial):
  - Neue DB-Tabelle `medikamente (id, patienten_id, medikament, dosis, applikation)` mit CASCADE-FK
  - Neue Funktion `lade_medikamente(patienten_id)`
  - `patient_speichern()` / `patient_aktualisieren()` speichern Medikamenteneinträge aus `daten["_medikamente"]`
  - `_build_grp_medikamente()`: neue Gruppe mit Tabelle (Medikament / Dosis / Applikation) und „➕ Medikament hinzufügen"-Button
  - `_medikament_hinzufuegen()`, `_aktualisiere_medikament_tabelle()`, `_medikament_entfernen()` als neue Methoden
  - `_befuellen()` lädt beim Bearbeiten Medikamente aus DB
  - `export_patient_word()`: neuer Parameter `medikamente`, Abschnitt 7 zeigt Medikamenten-Tabelle
  - `_word_protokoll()` / `_mail_protokoll()` laden und übergeben Medikamente

#### `gui/sonderaufgaben.py`
- **Bulmor-Dropdowns**: Option „a.D." immer verfügbar (auch ohne Dienstplan)
- **Fahrzeugstatus-Spalte**: jede Bulmor-Zeile zeigt aktuellen Status (fahrbereit/defekt/Werkstatt/a.D.) aus der Fahrzeug-DB mit Farb-Badge
- **„📋 Dienstplan öffnen"-Button**: nach Laden des Dienstplans wird Datei direkt in Excel geöffnet

#### `gui/dienstplan.py`
- **„📊 In Excel öffnen"-Button** in jedem Dienstplan-Pane-Header (aktiv nach Laden)
- **Nach Stärkemeldungs-Export**: Ja/Nein-Dialog „Jetzt in Word öffnen?" + „Kopie speichern unter…"-Dialog

---

## 11.03.2026 – v3.3.0

### Patienten DRK Station – vollständiges medizinisches Protokoll

#### `gui/dienstliches.py`
- **Erweitertes DB-Schema** mit 35+ Feldern + automatische Migration (ALTER TABLE) bestehender Datenbanken
- **`_PatientenDialog`** komplett neu: 12 Abschnitte
  - 1 │ Zeit & Dauer
  - 2 │ Patient (Typ: Fluggast / Mitarbeiter / Besucher / Handwerker / Sonstiges, Abteilung, Name, Alter, Geschlecht)
  - 3 │ Ereignis (Was / Wie / Ort)
  - 4 │ Beschwerdebild (Beschwerdeart, Symptome)
  - 5 │ ABCDE-Schema (Airway / Breathing / Circulation / Disability / Exposure)
  - 6 │ Monitoring (BZ / RR / SpO2 / HF)
  - 7 │ Vorerkrankungen & Medikamente des Patienten
  - 8 │ Behandlung (Diagnose, Maßnahmen, Medikamentengabe)
  - 9 │ Verbrauchsmaterial (Tabelle mit Material, Menge, Einheit)
  - 10 │ Arbeitsunfall / BG-Fall
  - 11 │ Personal & Abschluss (DRK MA 1/2, Weitergeleitet an)
  - 12 │ Bemerkung
- **`_PatientenTab`**: 13 Spalten, BG-Fall rot hervorgehoben
- **`export_patient_word()`**: Erstellt formatiertes Word-Protokoll (.docx) mit DRK-Logo, DRK-Rot/Blau-Formatierung, allen 11 Abschnitten
- **`_PatientenMailDialog`**: Outlook-Entwurf mit .docx-Anhang, vorausgefüllter Betreff/Body
- **Buttons in `_PatientenTab`**: `📄 Word-Protokoll` + `📧 Per E-Mail senden`
- **`_PATIENTEN_PROTO_DIR`**: Speicherort `Daten/Patienten Station/Protokolle/`

#### `functions/dienstplan_parser.py`
- PermissionError-Fix beim Öffnen der Dienstplan-Excel-Datei

#### `gui/backup_widget.py` _(neu)_
- Backup-Widget für die GUI

#### `.gitignore`
- `demo/`, `Daten/Patienten Station/`, `Daten/Einsatz/Protokolle/`, `Daten/AOCC/*.xlsm`, `build_log.txt` aus Tracking ausgeschlossen

---

## 08.03.2026 – v3.2.0

### Telefonnummern-Verzeichnis (neues Modul)

Neuer Sidebar-Button **📞 Telefonnummern** bei Index 11.  
Liest Excel-Dateien aus `Daten/Telefonnummern/` in eine SQLite-Datenbank ein und stellt sie in einer tab-basierten GUI dar.

#### `functions/telefonnummern_db.py` _(neu)_
- SQLite-Datenbank `database SQL/telefonnummern.db` (WAL-Modus)
- Tabellen: `telefonnummern` (id, erstellt_am, quelle, sheet, kategorie, bezeichnung, nummer, email, bemerkung), `tel_import_log`
- `_CAT_NORMIERUNG`: Normalisiert rohe Excel-Spaltennamen auf saubere Kategorienamen
  - z.B. `"Check In Nummern (02203 40-)"` → `"Check In B"`, `"Checkin C"` → `"Check In C"` usw.
- `_parse_kontaktliste()`: Parst Kontaktsheets (Abt/Name/Tel/E-Mail-Format)
- `_parse_grid_sheet()`: Parst Raster-Sheets (CIC, int Gate) mit Kategorienormalisierung
- `importiere_aus_excel(clear_first=True)`: Importiert beide Excel-Dateien, gibt Anzahl zurück
- `lade_telefonnummern(suchtext, kategorie, quelle, sheet)`: Gefiltertes SELECT
- `lade_kategorien()`, `lade_sheets()`, `letzter_import()`: Hilfsfunktionen
- `ist_db_leer()`, `hat_veraltete_daten()`: Zustandsprüfung (triggert Auto-Reimport)
- `eintrag_speichern(daten)`: INSERT
- `eintrag_aktualisieren(entry_id, daten)`: UPDATE
- `eintrag_loeschen(entry_id)`: DELETE

#### `gui/telefonnummern.py` _(neu)_
- **4 Tabs**: 🔍 Alle · 📋 Kontakte · 🏪 Check-In (CIC) · 🚪 Interne & Gate
- **Aktionsleiste**: 📥 Excel neu einlesen · ＋ Neu · ✏ Bearbeiten · 🗑 Löschen · 📋 Nummer kopieren · Suchfeld
- **`_EintragDialog`**: Funktioniert für Neu-Anlage und Bearbeiten
  - Bereich-Dropdown (`QComboBox`, editierbar): alle vorhandenen Sheets
  - Kategorie-Dropdown (`QComboBox`, editierbar): Kategorien des gewählten Bereichs zuerst → logisches Einsortieren neuer Einträge
  - Bearbeiten-Modus füllt alle Felder vor
- Manuell eingetragene Zeilen gelb hervorgehoben (`#fff8e1`)
- Doppelklick auf Zeile öffnet Bearbeiten-Dialog
- Auto-Import beim ersten Start oder wenn veraltete Kategorienamen erkannt werden

#### `gui/main_window.py`
- `TelefonnummernWidget` eingehängt bei Index 11
- Backup → 12, Einstellungen → 13

---

### PSA / Einsätze – Versendet-Tracking

#### `functions/psa_db.py`
- Spalte `gesendet` in Tabelle `psa_verstoss` ergänzt
- `markiere_psa_gesendet(entry_id)`: Setzt `gesendet=1` + Zeitstempel

#### `gui/dienstliches.py`
- Spalte `gesendet` in Tabelle `einsaetze` ergänzt
- `markiere_einsatz_gesendet(entry_id)`: Setzt `gesendet=1` + Zeitstempel
- PSA-Tabelle: neue Spalte „Versendet" sichtbar
- Einsatz-Tabelle: neue Spalte „Versendet" sichtbar

#### `gui/uebergabe.py`
- PSA-Verstöße werden im Übergabe-E-Mail-Dialog angezeigt (eigener Abschnitt)
- Nach Versand: `markiere_psa_gesendet()` / `markiere_einsatz_gesendet()` wird aufgerufen

#### `gui/mitarbeiter_dokumente.py` / `functions/mitarbeiter_dokumente_functions.py`
- Kleinere Anpassungen im Zusammenhang mit PSA-Tracking

---



### WAL-Modus für alle Datenbanken

Alle 5 SQLite-Datenbanken heizen jetzt `WAL` + `synchronous=NORMAL` + `busy_timeout=5000ms`.

| DB | Datei | WAL vorher | WAL jetzt |
|---|---|---|---|
| `nesk3.db` | `database/connection.py` | ✅ | ✅ |
| `archiv.db` | `functions/archiv_functions.py` | ✅ | ✅ |
| `stellungnahmen.db` | `functions/stellungnahmen_db.py` | ❌ | ✅ |
| `einsaetze.db` | `gui/dienstliches.py` | ❌ | ✅ |
| `verspaetungen.db` | `functions/verspaetung_db.py` | ❌ | ✅ |

- **`functions/stellungnahmen_db.py`**: `_ensured_db()` + `_db()` – WAL-Pragmas ergänzt
- **`gui/dienstliches.py`**: `_ensured_db()` + `_db()` – WAL-Pragmas ergänzt
- **`functions/verspaetung_db.py`**: neue `_connect()`-Hilfsfunktion mit WAL; alle `sqlite3.connect`-Aufrufe ersetzt
- Backup vor Änderung: `Backup Data/db_backups/pre_wal_<ts>/`

---

## 05.03.2026 – v3.1.0

### Datenbank-Konsolidierung: alle DBs in `database SQL/`

Alle 5 SQLite-Datenbanken liegen jetzt im zentralen Ordner `database SQL/`.

| DB-Datei | Vorher | Jetzt |
|---|---|---|
| `nesk3.db` | `database SQL/` | `database SQL/` _(unverändert)_ |
| `archiv.db` | `database SQL/` | `database SQL/` _(unverändert)_ |
| `stellungnahmen.db` | `Daten/Mitarbeiterdokumente/Datenbank/` | `database SQL/` |
| `einsaetze.db` | `Daten/Einsatz/` | `database SQL/` |
| `verspaetungen.db` | `Daten/Spät/` | `database SQL/` |

- **`functions/stellungnahmen_db.py`**: `DB_ORDNER` → `database SQL`
- **`gui/dienstliches.py`**: `_EINSATZ_DB_DIR` → `database SQL`; `_PROTOKOLL_DIR` (Excel-Exporte) bleibt in `Daten/Einsatz/Protokolle/`
- **`functions/verspaetung_db.py`**: `_DB_PFAD` → `database SQL/verspaetungen.db`
- Bestehende DB-Dateien physisch verschoben; Backup in `Backup Data/db_backups/pre_consolidation_<ts>/`

---

## 03.03.2026 – v3.0.0

### Verspätungs-Modul (Unpünktlicher Dienstantritt)

Neue Kategorie **„Verspätung"** in Mitarbeiterdokumente ersetzt „Lob & Anerkennung".

#### Datenbank & Dokumentenerstellung
- **`functions/mitarbeiter_dokumente_functions.py`**: Kategorie umbenannt
- **`functions/verspaetung_db.py`** _(neu)_: SQLite-Protokoll (`verspaetungen.db`) mit allen Feldern (Mitarbeiter, Datum, Dienst, Dienstbeginn, Dienstantritt, Verspätung Min., Begründung, Aufgenommen von, Dokument-Pfad)
- **`functions/verspaetung_functions.py`** _(neu)_: Füllt Word-Vorlage `FO_CGN_27_Unpünktlicher Dienstantritt.docx`, speichert in `Daten/Spät/Protokoll/`

#### GUI – `gui/mitarbeiter_dokumente.py`
- Neue Klasse `_VerspaetungDialog`: Dienst-Dropdown (T/T10/N/N10), Mitarbeiter, Datum, Auto-Dienstbeginn, QTimeEdit für Antritt, Live-Verspätungsanzeige (rot/grün), Begründung, Aufgenommen von
- Button „⏰ Verspätung erfassen" (nur bei Kategorie Verspätung sichtbar)
- Tab „⏰ Verspätungs-Protokoll" mit Filterleiste (Jahr/Monat/Suche), 8-Spalten-Tabelle, CRUD-Aktionen, Öffnen, Bearbeiten, Löschen, Mail-Versand per Outlook-Entwurf

---

### Modul „Dienstliches" – Einsatzprotokoll

Neuer Sidebar-Button **„Dienstliches"** bei Index 2 (alle Folge-Indizes +1).

#### `gui/dienstliches.py` _(neu)_
- **Tab „🚑 Einsätze"** (`_EinsaetzeTab`): Einsatzprotokoll nach Vorlage FKB
  - SQLite `einsaetze.db` mit Feldern: Datum, Uhrzeit (Alarmierung), Dauer, Einsatzstichwort, Einsatzort, Einsatznr. DRK, MA 1/2, Angenommen J/N, Grund, Bemerkung
  - 6 Einsatzstichwörter: Intern 1, Intern 2, Chirurgisch 1, Chirurgisch 2, Sandienst, Pat. Station
  - Filter: Jahr, Monat, Freitext-Suche
  - Excel-Export (`openpyxl`) in `Daten/Einsatz/Protokolle/` mit Datumszeitraum-Dialog
  - E-Mail-Versand (Outlook-Entwurf mit Excel-Anhang)
- **Tab „📊 Übersicht"** (`_UebersichtTab`): KPI-Kacheln (Gesamt, Angenommen, Abgelehnt, Ø-Dauer), Monatstabelle, Stichwort-Ranking, Mitarbeiter-Tabelle

#### `gui/main_window.py`
- `DienstlichesWidget` bei Index 2 eingehängt; alle Folgeseiten Index +1

---

### Stellungnahmen-Fixes

- **`gui/mitarbeiter_dokumente.py`**: ON/Offblock-Felder für Passagierbeschwerde nicht mehr angezeigt
- **`gui/mitarbeiter_dokumente.py`**: Flugnummer ist optional bei Passagierbeschwerde
- **`gui/mitarbeiter_dokumente.py`**: Hauptübersicht zeigt nun Flugnummer + Erstellungsdatum

---

### HTML-Dienstplan-Ansicht

- **`functions/dienstplan_html_export.py`** _(neu)_: Generiert statische HTML nach `WebNesk/dienstplan_aktuell.html`
  - Tagdienst, Nachtdienst, Krank/Abwesend als Cards
  - Dispo/Betreuer-Unterkategorien pro Card
  - Responsiv, DRK-Farbschema, Live-Zeitstempel (JS)

---

## 26.02.2026 – v2.9.4

### Erklär-Boxen und Tooltips in der gesamten App

#### Mitarbeiter: Export-Info-Box
- **`gui/mitarbeiter.py`**
  - Gelbe Info-Box unter den Aktions-Buttons erklärt den Unterschied zwischen „ausschließen" (kein Export) und „löschen"
  - Text: „Export-Spalte (✅/🚫): Zeigt ob Mitarbeiter in Stärkemeldungs-Word erscheint – bleibt in der Datenbank"

#### Aufgaben Tag – Code 19: Zeitraum-Info-Box
- **`gui/aufgaben_tag.py`**
  - Blaue Info-Box im Zeitraum-Abschnitt erklärt welche Excel-Zeilen ausgelesen werden
  - Text: „Zeitraum: Legt fest welche Dienstplaneinträge aus der Excel in die E-Mail übernommen werden. Standard: letzte 7 Tage bis heute."

#### Übergabe: Button-Tooltips + Abschluss-Info-Box
- **`gui/uebergabe.py`**
  - Tooltip auf „💾 Speichern": „Protokoll zwischenspeichern – bleibt als 'offen' bearbeitbar"
  - Tooltip auf „✓ Abschließen": „Endgültig abschließen – kein Bearbeiten mehr möglich. Abzeichner-Name wird benötigt."
  - Tooltip auf „📧 E-Mail": „Erstellt einen Outlook-Entwurf mit den Protokolldaten"
  - Tooltip auf „🗑 Löschen": „Protokoll dauerhaft aus der Datenbank löschen (nicht wiederherstellbar)"
  - Blaue Info-Box unter den Buttons fasst Speichern / Abschließen / E-Mail zusammen

#### Einstellungen: E-Mobby Beschreibung erweitert
- **`gui/einstellungen.py`**
  - Beschreibungstext der E-Mobby-GroupBox präzisiert: „… in der Übergabe-Ansicht als E-Mobby-Fahrer markiert. Nur Nachnamen – Groß-/Kleinschreibung wird ignoriert."

### HilfeDialog stark erweitert (v2.9.1 → v2.9.3 → v2.9.4 kumuliert)
- **`gui/hilfe_dialog.py`**
  - Tab „📦 Module": Jedes Modul mit 6–11 detaillierten Bullet-Points und genauen Schaltflächennamen
  - Tab „🔄 Workflow": 8 Schritte (war 6), jeder mit ausführlicher Beschreibung + neuer „Sondersituationen"-Abschnitt (4 _TipCard's)
  - Tab „💡 Tipps & FAQ": 14 Tipps (war 8) + 5 FAQ-Einträge + Versionsinfo
  - **Neuer Tab „📖 Anleitungen"**: 5 vollständige Schritt-für-Schritt-Anleitungen mit je 6–7 _StepCard's

### Dienstplan: UI-Verbesserungen
- **`gui/dienstplan.py`**
  - Button-Text bei inaktivem Export: `'Hier klicken um Datei als Wordexport auszuwählen'`
  - Button-Text bei aktivem Export: `'✓  Für Wordexport gewählt'`
  - Info-Banner oben erklärt: „Bis zu 4 Dienstpläne gleichzeitig öffnen"
  - Stärkemeldungs-Dateiname: `Staerkemeldung` → `Stärkemeldung` (Umlaut korrigiert)

### Aufgaben Tag: Template- und Umbenennen-Info-Boxen
- **`gui/aufgaben_tag.py`** (bereits in v2.9.3 dokumentiert, hier nochmals gruppiert)
  - Blauer Info-Kasten nach Template-Buttons: erklärt Checklisten- und Checks-Template
  - Gelber Info-Kasten nach Umbenennen-Checkbox: erklärt `JJJJ_MM_TT`-Umbenennung

---

## 26.02.2026 – v2.9.3

### HilfeDialog: Animationen
- **`gui/hilfe_dialog.py`** – Komplett neu geschrieben mit Animationen:
  - Fade+Slide-In beim Tab-Wechsel (`QPropertyAnimation` auf Opacity + Geometry)
  - Puls-Icon auf dem Hilfe-Button (`QSequentialAnimationGroup`)
  - Laufbanner mit aktuellem Datum + Versionsnummer
  - Workflow-Progress-Bar mit Step-Navigation

---

## 26.02.2026 – v2.9.1 / v2.9.2

### Tooltips in der gesamten App
- **`gui/main_window.py`** – Hilfe-Button + alle Nav-Buttons mit Tooltip
- **`gui/dashboard.py`** – Statistik-Karten + Flugzeug-Widget mit Tooltip
- **`gui/dienstplan.py`** – Export-Button, Close-Button, Word-Export-Button, Reload-Button
- **`gui/einstellungen.py`** – Alle Browse-Buttons, E-Mobby Add/Remove, Protokoll-Buttons
- **`gui/fahrzeuge.py`** – Edit/Delete/Status/Schaden/Termin-Buttons
- **`gui/mitarbeiter.py`** – Ausschluss-Button, Refresh-Button
- **`gui/aufgaben_tag.py`** – Template-Buttons, Anhang-Buttons, Send-Buttons, Code19-Buttons
- **`gui/sonderaufgaben.py`** – Reload-Tree-Button
- **`gui/uebergabe.py`** – Protokoll-Buttons, Such- und Filter-Felder

### HilfeDialog (v2.9.2)
- **`gui/hilfe_dialog.py`** – Neues Hilfe-Fenster mit 4 Tabs:
  - 🏠 Übersicht, 📦 Module, 🔄 Workflow, 💡 Tipps
- **`gui/main_window.py`** – Hilfe-Button oben rechts in Sidebar

---

## 26.02.2026 – v2.8

### Code-19-Button: Uhr-Symbol
- **`gui/main_window.py`** – NAV_ITEMS Code-19-Eintrag: Icon von `\ufffd` (defekt) auf `🕐` geändert

### Dashboard: Animiertes Flugzeug-Widget
- **`gui/dashboard.py`**
  - Neue Klasse `_SkyWidget(QWidget)`: QPainter-Animation – Himmelsgradient, Wolken, Landebahn, fliegendes `✈`-Emoji (~33 FPS, QTimer 30ms)
  - Neue Klasse `FlugzeugWidget(QFrame)`: Klickbare Karte mit hochzählendem Verspätungs-Ticker (jede Sekunde), `QMessageBox` beim Klick
  - Import ergänzt: `QPainter, QLinearGradient, QColor, QEvent, QTimer, QMessageBox`

### Code-19-Seite: Alice-im-Wunderland Taschenuhr
- **`gui/code19.py`** – Komplett neu geschrieben
  - Neue Klasse `_PocketWatchWidget(QWidget)` (240×300 px):
    - `_swing_timer` (25 ms) → Pendelschwingung ±14° via `sin()`
    - `_tick_timer` (1000 ms) → Sekundenzeiger-Ticking + Blink-Punkt
    - `paintEvent`: Goldenes Gehäuse (Radial-Gradient), Kette, Krone, Zifferblatt, römische Ziffern (XII/III/VI/IX), Echtzeit-Uhrzeiger, roter Blink-Punkt
  - Titelleiste: `🕐 Code 19`; Zitat: „Ich bin spät! Ich bin spät!"

### Code-19-Mail Tab → Aufgaben Nacht
- **`gui/aufgaben.py`** – Import `_Code19MailTab` aus `aufgaben_tag.py` + Tab 4 „📋 Code 19 Mail" in Aufgaben Nacht

### Sonderaufgaben: E-Mobby Fahrer Erkennung
- **`functions/emobby_functions.py`** – Neue Datei:
  - `get_emobby_fahrer()`: Liest `Daten/E-Mobby/mobby.txt`, synct neue Namen in DB (`settings`-Tabelle, Key `emobby_fahrer`)
  - `is_emobby_fahrer(name)`: Case-insensiver Substring-Match gegen DB-Liste
  - `add_emobby_fahrer(name)`: Fügt Namen zur DB-JSON-Liste hinzu (Duplikat-Check)
- **`gui/sonderaufgaben.py`**
  - `_dienstplan_geladen: bool` Flag in `__init__` (wird nach Laden auf `True` gesetzt)
  - E-Mobby-Combo: Zeigt ⚠ Warnung in Orange wenn Dienstplan geladen aber kein Fahrer erkannt
  - Erfolgsdialog enthält jetzt E-Mobby-Anzahl pro Schicht
  - Dienstplan-Abgleich: `tag_emobby` / `nacht_emobby` via `is_emobby_fahrer()`

### Einstellungen: E-Mobby-Fahrer Verwaltung
- **`gui/einstellungen.py`**
  - `QListWidget` zu Imports ergänzt
  - Neue GroupBox „🛵 E-Mobby Fahrer" mit:
    - `QListWidget` zeigt aktuelle Einträge aus DB (33 Fahrer initial aus `mobby.txt`)
    - `QLineEdit` + „+ Hinzufügen" Button (auch Enter-Taste)
    - „🗑 Entfernen" Button für markierten Eintrag mit Bestätigungsdialog
    - Zähler-Label
  - Methoden: `_load_emobby_list()`, `_add_emobby_entry()`, `_remove_emobby_entry()`
  - `_load_settings()` ruft `_load_emobby_list()` auf

### Aufgaben Tag: Checklisten-Tab Symbol
- **`gui/aufgaben_tag.py`** – Tab-Titel `"📋 Checklisten"` (Encoding-Fehler behoben)

### Übergabe: Vereinfachung
- **`gui/uebergabe.py`**
  - Abschnitt „Personal im Dienst" komplett entfernt (Textfeld, Label, Formzeile)
  - Beginn/Ende werden beim Klick auf Tagdienst/Nachtdienst-Button automatisch befüllt: Tag 07:00–19:00, Nacht 19:00–07:00

---

## 25.02.2026


### Backup ZIP + Restore
- **`backup/backup_manager.py`**
  - Neue Funktion `create_zip_backup()`: Erstellt ZIP des gesamten Nesk3-Ordners unter `Backup Data/Nesk3_backup_YYYYMMDD_HHMMSS.zip`
  - Neue Funktion `list_zip_backups()`: Listet alle vorhandenen ZIP-Backups auf
  - Neue Funktion `restore_from_zip(zip_path)`: Stellt Dateien aus ZIP wieder her (ohne `Backup Data/` zu überschreiben)
  - Import von `shutil` und `zipfile` ergänzt

### Backup-Ausschlüsse erweitert

**Problem:** ZIP-Backup enthielt `build_tmp/` (65 MB) und `Exe/` (59 MB) → Backup wuchs auf >360 MB.

- **`backup/backup_manager.py`**
  - `_ZIP_EXCLUDE_DIRS` um `'build_tmp'` und `'Exe'` erweitert
  - Backup-Größe: ~360 MB → **8,3 MB**
  - Aktuellstes Backup: `Nesk3_backup_20260225_222303.zip` (8,3 MB)

---

### Krank-Aufschlüsselung nach Tagdienst / Nachtdienst / Sonderdienst

**Problem:** Alle kranken Mitarbeiter erschienen in einem einzigen undifferenzierten Abschnitt.  
**Lösung:** Klassifizierung anhand der Von/Bis-Zeiten aus der Excel-Datei.

- **`functions/dienstplan_parser.py`**
  - Neue Methode `_ermittle_krank_typ(start_zeit, end_zeit, vollname)`:
    - Leitet `krank_schicht_typ` (`'tagdienst'` / `'nachtdienst'` / `'sonderdienst'`) ab
    - Leitet `krank_ist_dispo` (bool) ab
    - Leitet `krank_abgeleiteter_dienst` (z.B. `'T'`, `'DT'`, `'N'`, `'DN(?)') ab
    - Exakte Zeitbereiche: 06:00–18:00 → T, 07:00–19:00 → DT, 18:00–06:00 → N, 19:00–07:00 → DN usw.
    - Fallback: `T(?)`, `N(?)`, `S(?)` wenn kein exakter Treffer
  - Return-Dict um 3 Felder erweitert: `krank_schicht_typ`, `krank_ist_dispo`, `krank_abgeleiteter_dienst`

- **`gui/dienstplan.py`**
  - `_TAG_DIENSTE` um `T8` erweitert
  - `_render_table_parsed()` komplett überarbeitet:
    - 5 Krank-Listen je Typ: `krank_tag_dispo`, `krank_tag_betr`, `krank_nacht_dispo`, `krank_nacht_betr`, `krank_sonder`
    - 3 neue Tabellenabschnitte: „Krank – Tagdienst", „Krank – Nachtdienst", „Krank – Sonderdienst"
    - Neue Farbe `KrankDispo` (`#f0d0d0` / `#7a0000`) für kranke Disponenten
    - Spalte 2 (Dienst) zeigt bei Kranken das abgeleitete Kürzel
    - Spalte 0 (Kategorie) zeigt `Dispo` oder `Betreuer` auch bei Kranken

---

### Dispo-Abschnitt aus Excel-Header erkennen

**Problem:** Lytek (23.02.2026) steht unter dem `Dispo`-Abschnittsheader in der Excel, hat aber Kürzel `Krank`. Er wurde fälschlicherweise als Betreuer-Krank klassifiziert.  
**Lösung:** Abschnitts-Tracking beim Zeileniterieren.

- **`functions/dienstplan_parser.py`**
  - Neue Methode `_detect_abschnitt_header(row_list)`:
    - Erkennt `Dispo`-Zeilen → gibt `'dispo'` zurück
    - Erkennt `[Stamm FH]`/`Stamm`/`Betreuer`-Zeilen → gibt `'betreuer'` zurück
    - Normale Datenzeilen (Name-Spalte befüllt) → gibt `None` zurück
  - `parse()`: Variable `aktueller_abschnitt` trackt den aktuellen Excel-Abschnitt
  - Personen im Dispo-Abschnitt: `ist_dispo=True` wird gesetzt (auch bei Krank)
  - Kranke Disponenten: `_betr_zu_dispo_kuerzel()` wandelt Kürzel um
  - Neue Modul-Funktion `_betr_zu_dispo_kuerzel(kuerzel)`: `N→DN`, `T→DT`, `T10→DT`, `N10→DN`

---

### Zeiten für Dispo-Krankmeldungen auf Stunde runden

**Problem:** CareMan exportiert Disponenten-Zeiten mit Minutenabweichungen (`07:15`, `19:45`), die für die Anzeige korrigiert werden sollen.

- **`functions/dienstplan_parser.py`**
  - Neue Modul-Funktion `_runde_auf_volle_stunde(zeit_str)`:
    - Setzt Minutenanteil auf `00`: `07:15` → `07:00`, `19:45` → `19:00`
    - Nur für kranke Disponenten (aus Abschnitt-Kontext) angewendet
    - Betreuer-Kranke behalten Originalzeiten

---

### Statuszeile: Dispo/Betreuer-Trennung in allen Blöcken

**Problem:** Statuszeile zeigte nur Gesamtzahlen ohne Unterscheidung nach Funktion.

- **`gui/dienstplan.py`**
  - Tagdienst-Zählung: `tag_dispo_n` + `tag_betr_n` getrennt
  - Nachtdienst-Zählung: `nacht_dispo_n` + `nacht_betr_n` getrennt
  - Krank-Block: Getrennte Betreuer/Dispo-Anzeige mit Tag/Nacht-Aufschlüsselung
  - **Ausgabeformat:**
    ```
    14 Tagdienst (Betreuer 11, Dispo 3)  |  8 Nachtdienst (Betreuer 6, Dispo 2)  |  9 Krank  –  Betreuer 8 (5 Tag / 2 Nacht / 1 Sonder) | Dispo 1 (1 Nacht)
    ```

---

## Vorherige Versionen

Ältere Änderungen (vor 25.02.2026) sind in den ZIP-Backups dokumentiert:

| Backup | Datum | Größe | Hinweis |
|---|---|---|---|
| `Nesk3_backup_20260225_222303.zip` | 25.02.2026 22:23 | 8,3 MB | aktuell |
| `Nesk3_backup_20260225_205927.zip` | 25.02.2026 20:59 | 8,3 MB | |
| `Nesk3_backup_20260225_205232.zip` | 25.02.2026 20:52 | 361 MB | alt (mit Exe) |
| `Nesk3_backup_20260225_204119.zip` | 25.02.2026 20:41 | 181 MB | alt |
| `Nesk3_backup_20260225_203321.zip` | 25.02.2026 20:33 | 90 MB | alt |
| `Nesk3_Backup_20260222_181824.zip` | 22.02.2026 18:18 | 8,3 MB | |
