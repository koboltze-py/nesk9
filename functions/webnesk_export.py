"""
webnesk_export.py
Generiert eine statische, rein lokale Übersichtsseite (Daten/Webnesk/uebersicht.html)
mit (fast) allen Datenbereichen der Nesk3-App - für die Leitung, rein lesend.

Kein Server, kein Turso: liest ausschließlich aus den lokalen SQLite-Datenbanken
dieses PCs und schreibt eine einzelne, in sich geschlossene HTML-Datei, die
direkt per Doppelklick / file:// im Browser geöffnet werden kann.

Struktur/Design sind an die Desktop-App angelehnt:
  - Sidebar (oberste Ebene) = NAV_ITEMS aus gui/main_window.py (Auswahl, siehe unten).
  - Innerhalb jedes Sidebar-Punkts werden - wie in der App per QTabWidget - die
    echten Unter-Tabs des jeweiligen GUI-Moduls nachgebildet, z.B.
    Mitarbeiter → Übersicht/Schulungen/PSA-Verstöße/Verspätungen/Stellungnahmen/
    Dienstanweisungen (recherchiert aus gui/mitarbeiter.py + mitarbeiter_dokumente.py),
    Dienstliches → Einsätze/Patienten DRK Station/Sanitätsmaterial,
    Passagiere → Beschwerden/Statistik, Telefonnummern → Alle/Kontakte/
    Check-In (CIC)/Interne & Gate, Handys → Übersicht/Historie.
  - Farben: SAP-Fiori-Palette aus config.py (FIORI_*), Sidebar-Look wie
    gui/main_window.py SidebarButton, Tab-Leiste wie im echten QTabWidget-Design.
  - Filter je (Unter-)Tab entsprechen den tatsächlichen Filtern der jeweiligen GUI;
    Optionslisten werden dynamisch aus den Daten abgeleitet (nie veraltet).

Ausgenommen sind bewusst: Module deren einziger Zweck das Erzeugen eines Exports
ist (Dienstplan-Export, Bericht-Export, Code 19, Backup, Einstellungen), reine
Erfassungs-/Bearbeiten-Formulare (z.B. Handys "Details/Bearbeiten", Vorkommnisse
"Erfassung"), sowie Excel-/Dateisystem-basierte Module ohne strukturierte DB
(Aufgaben, Checklisten, Mitarbeiter-Dokumente-Dateibrowser/Krankmeldungen).
Anruf-Protokoll (Call-Transcription) ist in der App selbst nicht in die
Hauptnavigation eingebunden und wird deshalb hier ebenfalls nicht gezeigt.

Aktualität: regenerieren() wird von den zentralen _push()-Helfern in praktisch
allen Datenbank-Modulen nach jedem Schreib-/Löschvorgang aufgerufen (siehe
trigger_regenerierung()), plus ein Baseline-Aufruf beim App-Start und ein
periodischer Sicherheitsnetz-Timer (main.py) für die wenigen Module ohne
eigene Turso-Anbindung.
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import threading
from datetime import date, datetime

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _BASE_DIR)
import config as _cfg  # noqa: E402

_HTML_PATH = os.path.join(_BASE_DIR, "Daten", "Webnesk", "uebersicht.html")

_MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
           "August", "September", "Oktober", "November", "Dezember"]


def html_pfad() -> str:
    """Gibt den absoluten Pfad der generierten HTML-Datei zurück."""
    return _HTML_PATH


def trigger_regenerierung() -> None:
    """Stößt regenerieren() nicht-blockierend in einem Hintergrund-Thread an."""
    threading.Thread(target=regenerieren, daemon=True).start()


# ══════════════════════════════════════════════════════════════════════════
#  Generische Helfer
# ══════════════════════════════════════════════════════════════════════════

def _esc(text) -> str:
    if text is None:
        text = ""
    return (str(text)
            .replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _parse_datum(value):
    """Parst Datumswerte - je nach Tabelle ISO (YYYY-MM-DD) oder TT.MM.JJJJ."""
    if not value:
        return None
    text = str(value).strip()
    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").date()
    except ValueError:
        pass
    try:
        return datetime.strptime(text, "%d.%m.%Y").date()
    except ValueError:
        return None


def _jahr_monat(datum_wert) -> tuple[str, str]:
    d = _parse_datum(datum_wert)
    if d is None:
        return "", ""
    return str(d.year), f"{d.month:02d}"


def _bool(value) -> bool:
    """DB-Wahrheitswerte robust interpretieren (u.a. String-'0'-Truthy-Falle)."""
    return str(value).strip().lower() not in ("", "0", "none", "null", "false")


def _db_datei(name: str) -> str:
    return os.path.join(_cfg._DB_DIR, name)


def _lese(db_datei: str, sql: str, params: tuple = ()) -> list[dict]:
    """Führt ein SELECT read-only gegen eine lokale DB-Datei aus."""
    pfad = db_datei if os.path.isabs(db_datei) else _db_datei(db_datei)
    try:
        conn = sqlite3.connect(f"file:{pfad}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(sql, params).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []


def _json_liste(value) -> list:
    try:
        data = json.loads(value) if value else []
        return data if isinstance(data, list) else []
    except Exception:
        return []


_OK = {"aktiv", "fahrbereit", "gültig", "erledigt", "abgeschlossen", "ja",
       "gelesen", "behoben", "1"}
_WARN = {"bald ablaufend", "in bearbeitung", "offen", "ausstehend", "mittel",
         "werkstatt", "reserve", "beurlaubt", "gering"}
_AUS = {"abgelaufen", "defekt", "inaktiv", "ausser_dienst", "außer betrieb",
        "hoch", "kritisch", "verloren", "nein", "schwer", "abgewiesen", "0"}


def _badge_klasse(text) -> str:
    t = str(text or "").strip().lower()
    if t in _OK:
        return "ok"
    if t in _WARN:
        return "warn"
    if t in _AUS:
        return "aus"
    return "info"


def _badge(text, klasse: str | None = None) -> str:
    if text in (None, ""):
        return ""
    k = klasse or _badge_klasse(text)
    return f'<span class="badge badge-{k}">{_esc(text)}</span>'


def _tabelle(rows: list[dict], spalten: list[tuple[str, object]],
             leer_text: str = "Keine Einträge gefunden.",
             row_attrs=None) -> str:
    """spalten: Liste von (Label, Key). Key ist entweder ein dict-Schlüssel
    (wird escaped dargestellt) oder eine Funktion row->HTML (bereits fertiges HTML).
    row_attrs: optionale Funktion row->dict für zusätzliche data-*-Attribute (Filter)."""
    kopf = "".join(f"<th>{_esc(l)}</th>" for l, _ in spalten)
    zeilen = []
    for r in rows:
        attrs = row_attrs(r) if row_attrs else {}
        attr_str = "".join(f' data-{k}="{_esc(v)}"' for k, v in attrs.items() if v not in (None, ""))
        zellen = []
        for _, key in spalten:
            wert = key(r) if callable(key) else _esc(r.get(key, ""))
            zellen.append(f"<td>{wert}</td>")
        zeilen.append(f"<tr{attr_str}>{''.join(zellen)}</tr>")
    body = "".join(zeilen) or f'<tr><td colspan="{len(spalten)}">{_esc(leer_text)}</td></tr>'
    return f'<table class="tabelle"><thead><tr>{kopf}</tr></thead><tbody>{body}</tbody></table>'


def _akkordeon(gruppen: list, leer_text: str = "Keine Einträge.") -> str:
    """gruppen: Liste von (Kopf-HTML, Detail-HTML) oder (Kopf-HTML, Detail-HTML, attrs-dict)."""
    if not gruppen:
        return f'<p class="leer">{_esc(leer_text)}</p>'
    teile = ['<div class="akkordeon">']
    for g in gruppen:
        kopf, inhalt = g[0], g[1]
        attrs = g[2] if len(g) > 2 else {}
        attr_str = "".join(f' data-{k}="{_esc(v)}"' for k, v in (attrs or {}).items() if v not in (None, ""))
        teile.append(
            f'<div class="akk-item"{attr_str}>'
            f'<button type="button" class="akk-kopf"><span class="akk-kopf-text">{kopf}</span>'
            '<span class="akk-pfeil">▸</span></button>'
            f'<div class="akk-inhalt">{inhalt}</div>'
            '</div>'
        )
    teile.append('</div>')
    return "".join(teile)


def _abschnitt(titel: str, html: str) -> str:
    return f'<h3 class="unterabschnitt">{_esc(titel)}</h3>{html}'


def _dropdown(ziel_id: str, feld: str, label: str, optionen: list[str],
              anzeige: dict | None = None) -> str:
    """Baut ein <select>-Filter-Dropdown. optionen = tatsächlich vorkommende Werte
    (dynamisch aus den Daten), anzeige = optionale {wert: anzeigetext}-Zuordnung."""
    if not optionen:
        return ""
    opts = "".join(
        f'<option value="{_esc(o)}">{_esc((anzeige or {}).get(o, o))}</option>'
        for o in optionen
    )
    return (f'<select class="filter-dropdown" data-ziel="{ziel_id}" data-feld="{feld}">'
            f'<option value="">{_esc(label)} (alle)</option>{opts}</select>')


def _jahr_monat_dropdowns(ziel_id: str, jahre: list[str]) -> str:
    jahr_opts = "".join(f'<option value="{j}">{j}</option>' for j in jahre)
    monat_opts = "".join(f'<option value="{i + 1:02d}">{m}</option>' for i, m in enumerate(_MONATE))
    return (f'<select class="filter-dropdown" data-ziel="{ziel_id}" data-feld="jahr">'
            f'<option value="">Jahr (alle)</option>{jahr_opts}</select>'
            f'<select class="filter-dropdown" data-ziel="{ziel_id}" data-feld="monat">'
            f'<option value="">Monat (alle)</option>{monat_opts}</select>')


def _suchfeld(ziel_id: str, platzhalter: str = "Suchen …") -> str:
    return (f'<input type="text" class="suche" data-ziel="{ziel_id}" '
            f'placeholder="{_esc(platzhalter)}">')


def _filterzeile(*teile: str) -> str:
    return f'<div class="filterzeile">{"".join(t for t in teile if t)}</div>'


def _distinct(rows: list[dict], feld: str) -> list[str]:
    return sorted({str(r[feld]) for r in rows if r.get(feld)})


def _jahre_aus(rows: list[dict], datum_feld: str) -> list[str]:
    return sorted({j for r in rows if (j := _jahr_monat(r.get(datum_feld))[0])}, reverse=True)


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  →  Übersicht  (mitarbeiter.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_mitarbeiter() -> list[dict]:
    return _lese(
        _cfg.MITARBEITER_DB_PATH,
        "SELECT vorname, nachname, personalnummer, funktion, position, "
        "abteilung, status, eintrittsdatum FROM mitarbeiter "
        "ORDER BY nachname, vorname"
    )


def _tab_mitarbeiter_uebersicht(rows: list[dict]) -> str:
    ziel = "tabelle-mitarbeiter-uebersicht"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Name, Position, Abteilung …"),
        _dropdown(ziel, "status", "Status", _distinct(rows, "status")),
        _dropdown(ziel, "funktion", "Funktion", _distinct(rows, "funktion")),
        _dropdown(ziel, "abteilung", "Abteilung", _distinct(rows, "abteilung")),
    )
    tabelle = _tabelle(rows, [
        ("Nachname", "nachname"), ("Vorname", "vorname"),
        ("Personalnr.", "personalnummer"), ("Funktion", "funktion"),
        ("Position", "position"), ("Abteilung", "abteilung"),
        ("Status", lambda r: _badge(r.get("status"))),
        ("Eintritt", "eintrittsdatum"),
    ], "Keine Mitarbeiter gefunden.", row_attrs=lambda r: {
        "status": r.get("status"), "funktion": r.get("funktion"), "abteilung": r.get("abteilung"),
    })
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  →  Schulungen  (schulungen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_schulungen() -> dict:
    mitarbeiter = _lese("schulungen.db", "SELECT id, vorname, nachname, aktiv FROM mitarbeiter")
    eintraege = _lese("schulungen.db",
        "SELECT mitarbeiter_id, schulungstyp, datum_absolviert, gueltig_bis, "
        "laeuft_nicht_ab, status FROM schulungseintraege")
    heute = date.today()
    for e in eintraege:
        if _bool(e.get("laeuft_nicht_ab")):
            e["anzeige_status"] = "läuft nicht ab"
        else:
            gb = _parse_datum(e.get("gueltig_bis"))
            if gb is None:
                e["anzeige_status"] = e.get("status") or "-"
            else:
                tage = (gb - heute).days
                e["anzeige_status"] = "abgelaufen" if tage < 0 else ("bald ablaufend" if tage <= 60 else "gültig")
    return {"mitarbeiter": mitarbeiter, "eintraege": eintraege}


def _tab_schulungen(daten: dict) -> str:
    by_ma: dict = {}
    for e in daten["eintraege"]:
        by_ma.setdefault(e["mitarbeiter_id"], []).append(e)

    schulungstypen = sorted({e["schulungstyp"] for e in daten["eintraege"] if e.get("schulungstyp")})
    gruppen = []
    for m in daten["mitarbeiter"]:
        eintraege = by_ma.get(m["id"], [])
        n_ab = sum(1 for e in eintraege if e["anzeige_status"] == "abgelaufen")
        n_bald = sum(1 for e in eintraege if e["anzeige_status"] == "bald ablaufend")
        name = f'{m["vorname"]} {m["nachname"]}'
        kopf = (f'{_esc(name)} '
                f'{_badge(f"{n_ab} abgelaufen", "aus") if n_ab else ""} '
                f'{_badge(f"{n_bald} bald ablaufend", "warn") if n_bald else ""}')
        eintraege_sortiert = sorted(eintraege, key=lambda e: e["schulungstyp"] or "")
        typen_vorhanden = " ".join(sorted({e["schulungstyp"] or "" for e in eintraege}))
        detail = _tabelle(eintraege_sortiert, [
            ("Schulungsart", "schulungstyp"), ("Absolviert", "datum_absolviert"),
            ("Gültig bis", "gueltig_bis"),
            ("Status", lambda r: _badge(r["anzeige_status"])),
        ], "Keine Schulungseinträge.")
        gruppen.append((n_ab * 1000 + n_bald, kopf, detail,
                         {"status": "abgelaufen" if n_ab else ("bald ablaufend" if n_bald else "gültig"),
                          "schulungstyp": typen_vorhanden}))

    gruppen.sort(key=lambda g: -g[0])
    gruppen_html = [(k, d, a) for _, k, d, a in gruppen]

    ziel = "tabelle-mitarbeiter-schulungen"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Mitarbeiter …"),
        _dropdown(ziel, "status", "Status", ["gültig", "bald ablaufend", "abgelaufen", "läuft nicht ab"]),
        _dropdown(ziel, "schulungstyp", "Schulungsart", schulungstypen),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen_html, "Keine Mitarbeiter gefunden.")}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  →  PSA-Verstöße  (psa.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_psa() -> list[dict]:
    rows = _lese("psa.db",
        "SELECT mitarbeiter, datum, psa_typ, bemerkung, aufgenommen_von FROM psa_verstoss")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_psa(rows: list[dict]) -> str:
    ziel = "tabelle-mitarbeiter-psa"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Mitarbeiter …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum")),
        _dropdown(ziel, "psa_typ", "PSA-Typ", _distinct(rows, "psa_typ")),
    )
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Mitarbeiter", "mitarbeiter"), ("PSA-Typ", "psa_typ"),
        ("Bemerkung", "bemerkung"), ("Aufgenommen von", "aufgenommen_von"),
    ], "Keine PSA-Verstöße erfasst.", row_attrs=lambda r: {
        **dict(zip(("jahr", "monat"), _jahr_monat(r.get("datum")))), "psa_typ": r.get("psa_typ"),
    })
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  →  Verspätungs-Protokoll  (verspaetungen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_verspaetungen() -> list[dict]:
    rows = _lese("verspaetungen.db",
        "SELECT mitarbeiter, datum, dienst, dienstbeginn, dienstantritt, "
        "verspaetung_min, begruendung FROM verspaetungen")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_verspaetungen(rows: list[dict]) -> str:
    ziel = "tabelle-mitarbeiter-verspaetungen"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Mitarbeiter …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum")),
        _dropdown(ziel, "dienst", "Dienst", _distinct(rows, "dienst")),
    )
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Mitarbeiter", "mitarbeiter"), ("Dienst", "dienst"),
        ("Dienstbeginn", "dienstbeginn"), ("Antritt", "dienstantritt"),
        ("Verspätung (min)", "verspaetung_min"), ("Begründung", "begruendung"),
    ], "Keine Verspätungen erfasst.", row_attrs=lambda r: {
        **dict(zip(("jahr", "monat"), _jahr_monat(r.get("datum")))), "dienst": r.get("dienst"),
    })
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  →  Stellungnahmen (Datenbank-Suche)  (stellungnahmen.db)
# ══════════════════════════════════════════════════════════════════════════

_ART_ANZEIGE = {
    "flug": "✈️ Flug-Vorfall",
    "beschwerde": "🗣️ Passagierbeschwerde",
    "nicht_mitgeflogen": "🚶 Nicht mitgeflogen",
}


def _lese_stellungnahmen() -> list[dict]:
    rows = _lese("stellungnahmen.db",
        "SELECT datum_vorfall, verfasst_am, mitarbeiter, art, flugnummer, "
        "richtung, sachverhalt, beschwerde_text FROM stellungnahmen")
    rows.sort(key=lambda r: _parse_datum(r.get("datum_vorfall")) or date.min, reverse=True)
    return rows


def _tab_stellungnahmen(rows: list[dict]) -> str:
    ziel = "tabelle-mitarbeiter-stellungnahmen"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Mitarbeiter, Flugnummer …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum_vorfall")),
        _dropdown(ziel, "art", "Art", _distinct(rows, "art"), _ART_ANZEIGE),
    )
    tabelle = _tabelle(rows, [
        ("Vorfall am", "datum_vorfall"), ("Verfasst am", "verfasst_am"),
        ("Mitarbeiter", "mitarbeiter"), ("Art", lambda r: _badge(_ART_ANZEIGE.get(r.get("art"), r.get("art")), "info")),
        ("Flug", "flugnummer"), ("Richtung", "richtung"),
        ("Sachverhalt", lambda r: _esc((r.get("sachverhalt") or r.get("beschwerde_text") or "")[:200])),
    ], "Keine Stellungnahmen erfasst.", row_attrs=lambda r: {
        **dict(zip(("jahr", "monat"), _jahr_monat(r.get("datum_vorfall")))), "art": r.get("art"),
    })
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  →  Dienstanweisungen  (dienstanweisungen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_dienstanweisungen() -> list[dict]:
    rows = _lese("dienstanweisungen.db", "SELECT erstellt_am, titel, ausrichtung FROM dienstanweisungen")
    rows.sort(key=lambda r: r.get("erstellt_am") or "", reverse=True)
    return rows


def _tab_dienstanweisungen(rows: list[dict]) -> str:
    ziel = "tabelle-mitarbeiter-dienstanweisungen"
    filter_html = _filterzeile(
        _dropdown(ziel, "ausrichtung", "Ausrichtung", _distinct(rows, "ausrichtung"),
                   {"hoch": "Hochformat A4", "quer": "Querformat A4"}),
    )
    tabelle = _tabelle(rows, [
        ("Erstellt am", "erstellt_am"), ("Titel", "titel"), ("Ausrichtung", "ausrichtung"),
    ], "Keine Dienstanweisungen erfasst.", row_attrs=lambda r: {"ausrichtung": r.get("ausrichtung")})
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  FAHRZEUGE  (nesk3.db) - keine Unter-Tabs
# ══════════════════════════════════════════════════════════════════════════

def _lese_fahrzeuge() -> dict:
    fahrzeuge = _lese(_cfg.DB_PATH,
        "SELECT id, kennzeichen, typ, marke, modell, baujahr, tuev_datum, notizen "
        "FROM fahrzeuge WHERE aktiv=1 ORDER BY kennzeichen")
    status = _lese(_cfg.DB_PATH,
        "SELECT fahrzeug_id, status, von, bis, grund FROM fahrzeug_status "
        "ORDER BY fahrzeug_id, von DESC")
    schaeden = _lese(_cfg.DB_PATH,
        "SELECT fahrzeug_id, datum, beschreibung, schwere, kommentar, behoben "
        "FROM fahrzeug_schaeden ORDER BY fahrzeug_id, datum DESC")
    termine = _lese(_cfg.DB_PATH,
        "SELECT fahrzeug_id, termin_typ, faellig_am, notiz, erledigt "
        "FROM fahrzeug_termine ORDER BY fahrzeug_id, faellig_am")
    return {"fahrzeuge": fahrzeuge, "status": status, "schaeden": schaeden, "termine": termine}


def _tab_fahrzeuge(daten: dict) -> str:
    by_status: dict = {}
    for s in daten["status"]:
        by_status.setdefault(s["fahrzeug_id"], []).append(s)
    by_schaeden: dict = {}
    for s in daten["schaeden"]:
        by_schaeden.setdefault(s["fahrzeug_id"], []).append(s)
    by_termine: dict = {}
    for t in daten["termine"]:
        by_termine.setdefault(t["fahrzeug_id"], []).append(t)

    aktuelle_status = []
    gruppen = []
    for f in daten["fahrzeuge"]:
        fid = f["id"]
        aktueller_status = by_status.get(fid, [{}])[0].get("status", "unbekannt") if by_status.get(fid) else "unbekannt"
        aktuelle_status.append(aktueller_status)
        kopf = (f'{_esc(f["kennzeichen"])} '
                f'<span class="akk-neben">{_esc(f.get("typ") or "")} '
                f'{_esc(f.get("marke") or "")} {_esc(f.get("modell") or "")}</span> '
                f'{_badge(aktueller_status)}')
        detail = _abschnitt("Status-Historie", _tabelle(by_status.get(fid, []), [
            ("Status", lambda r: _badge(r.get("status"))), ("Von", "von"),
            ("Bis", "bis"), ("Grund", "grund"),
        ], "Keine Status-Einträge."))
        detail += _abschnitt("Schäden", _tabelle(by_schaeden.get(fid, []), [
            ("Datum", "datum"), ("Beschreibung", "beschreibung"),
            ("Schwere", lambda r: _badge(r.get("schwere"))),
            ("Kommentar", "kommentar"),
            ("Behoben", lambda r: _badge("Ja" if _bool(r.get("behoben")) else "Nein")),
        ], "Keine Schäden erfasst."))
        detail += _abschnitt("Termine (TÜV/Service)", _tabelle(by_termine.get(fid, []), [
            ("Typ", "termin_typ"), ("Fällig am", "faellig_am"), ("Notiz", "notiz"),
            ("Erledigt", lambda r: _badge("Ja" if _bool(r.get("erledigt")) else "Nein")),
        ], "Keine Termine erfasst."))
        detail += _abschnitt("Fahrzeugdaten", _tabelle([f], [
            ("Baujahr", "baujahr"), ("TÜV fällig", "tuev_datum"), ("Notizen", "notizen"),
        ]))
        gruppen.append((kopf, detail, {"status": aktueller_status}))

    ziel = "tabelle-fahrzeuge"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Kennzeichen, Typ …"),
        _dropdown(ziel, "status", "Status", sorted(set(aktuelle_status))),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen, "Keine Fahrzeuge gefunden.")}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  DIENSTLICHES  →  Einsätze  (einsaetze.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_einsaetze() -> list[dict]:
    rows = _lese("einsaetze.db",
        "SELECT datum, uhrzeit, einsatzstichwort, ort, beschreibung, fahrzeug, "
        "personal, patienten_anzahl, massnahmen, besonderheiten FROM einsaetze")
    rows.sort(key=lambda r: (_parse_datum(r.get("datum")) or date.min, r.get("uhrzeit") or ""), reverse=True)
    return rows


def _tab_einsaetze(rows: list[dict]) -> str:
    ziel = "tabelle-dienstliches-einsaetze"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Stichwort, Ort, Personal …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum")),
    )
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Uhrzeit", "uhrzeit"), ("Stichwort", "einsatzstichwort"),
        ("Ort", "ort"), ("Fahrzeug", "fahrzeug"), ("Personal", "personal"),
        ("Patienten", "patienten_anzahl"), ("Maßnahmen", "massnahmen"),
        ("Besonderheiten", "besonderheiten"),
    ], "Keine Einsätze erfasst.", row_attrs=lambda r: dict(zip(("jahr", "monat"), _jahr_monat(r.get("datum")))))
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  DIENSTLICHES  →  Patienten DRK Station  (patienten_station.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_patienten() -> dict:
    patienten = _lese("patienten_station.db",
        "SELECT id, datum, uhrzeit, patient_typ, patient_name, patient_alter, geschlecht, "
        "hergang_was, beschwerde_art, symptome, diagnose, massnahmen, arbeitsunfall, "
        "drk_ma1, drk_ma2 FROM patienten")
    patienten.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    medikamente = _lese("patienten_station.db",
        "SELECT patienten_id, medikament, dosis, applikation FROM medikamente")
    verbrauch = _lese("patienten_station.db",
        "SELECT patienten_id, material, menge, einheit FROM verbrauchsmaterial")
    return {"patienten": patienten, "medikamente": medikamente, "verbrauch": verbrauch}


def _tab_patienten(daten: dict) -> str:
    by_med: dict = {}
    for m in daten["medikamente"]:
        by_med.setdefault(m["patienten_id"], []).append(m)
    by_vb: dict = {}
    for v in daten["verbrauch"]:
        by_vb.setdefault(v["patienten_id"], []).append(v)

    gruppen = []
    for p in daten["patienten"]:
        pid = p["id"]
        name = p.get("patient_name") or p.get("patient_typ") or "Unbekannt"
        ist_au = _bool(p.get("arbeitsunfall"))
        kopf = (f'{_esc(p.get("datum") or "")} '
                f'<span class="akk-neben">{_esc(name)} · {_esc(p.get("diagnose") or "-")}</span>'
                + (' ' + _badge("Arbeitsunfall", "warn") if ist_au else ""))
        detail = _tabelle([p], [
            ("Uhrzeit", "uhrzeit"), ("Alter", "patient_alter"), ("Geschlecht", "geschlecht"),
            ("DRK-Personal", lambda r: ", ".join(filter(None, [r.get("drk_ma1"), r.get("drk_ma2")]))),
        ])
        detail += _abschnitt("Hergang / Beschwerdebild", f'<p class="freitext">'
            f'{_esc(p.get("hergang_was") or "-")}<br>{_esc(p.get("beschwerde_art") or "")} - {_esc(p.get("symptome") or "")}</p>')
        detail += _abschnitt("Maßnahmen", f'<p class="freitext">{_esc(p.get("massnahmen") or "-")}</p>')
        detail += _abschnitt("Medikamente", _tabelle(by_med.get(pid, []), [
            ("Medikament", "medikament"), ("Dosis", "dosis"), ("Applikation", "applikation"),
        ], "Keine Medikamente erfasst."))
        detail += _abschnitt("Verbrauchsmaterial", _tabelle(by_vb.get(pid, []), [
            ("Material", "material"), ("Menge", "menge"), ("Einheit", "einheit"),
        ], "Kein Verbrauchsmaterial erfasst."))
        jahr, monat = _jahr_monat(p.get("datum"))
        gruppen.append((kopf, detail, {"jahr": jahr, "monat": monat, "arbeitsunfall": "1" if ist_au else ""}))

    ziel = "tabelle-dienstliches-patienten"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Name, Diagnose …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(daten["patienten"], "datum")),
        _dropdown(ziel, "arbeitsunfall", "Arbeitsunfall", ["1"], {"1": "Nur Arbeitsunfälle"}),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen, "Keine Patienten erfasst.")}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  DIENSTLICHES  →  Sanitätsmaterial  (sanmat.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_sanmat() -> dict:
    artikel = _lese(_cfg.SANMAT_DB_PATH, """
        SELECT a.bezeichnung, a.kategorie, a.einheit,
               COALESCE(b.menge, 0) AS menge, COALESCE(b.min_menge, 0) AS min_menge,
               COALESCE(b.lagerort, '') AS lagerort
        FROM artikel a LEFT JOIN bestand b ON b.artikel_id = a.id
        WHERE a.aktiv = 1 ORDER BY a.kategorie, a.bezeichnung
    """)
    buchungen = _lese(_cfg.SANMAT_DB_PATH,
        "SELECT datum, artikel_name, menge, typ, von, bemerkung FROM buchungen "
        "ORDER BY datum DESC, id DESC LIMIT 150")
    return {"artikel": artikel, "buchungen": buchungen}


def _tab_sanmat(daten: dict) -> str:
    def _bestand_badge(r):
        knapp = r["menge"] <= r["min_menge"]
        return _badge(f'{r["menge"]} {r.get("einheit") or ""}', "aus" if knapp else "ok")

    ziel = "tabelle-dienstliches-sanmat"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Artikel, Kategorie …"),
        _dropdown(ziel, "kategorie", "Kategorie", _distinct(daten["artikel"], "kategorie")),
    )
    tabelle = _tabelle(daten["artikel"], [
        ("Kategorie", "kategorie"), ("Artikel", "bezeichnung"),
        ("Bestand", _bestand_badge), ("Mindestbestand", "min_menge"), ("Lagerort", "lagerort"),
    ], "Keine Artikel erfasst.", row_attrs=lambda r: {"kategorie": r.get("kategorie")})
    buchungen = _tabelle(daten["buchungen"], [
        ("Datum", "datum"), ("Artikel", "artikel_name"), ("Menge", "menge"),
        ("Typ", lambda r: _badge(r.get("typ"), "info")), ("Von", "von"), ("Bemerkung", "bemerkung"),
    ], "Keine Buchungen erfasst.")
    return filter_html + f'<div id="{ziel}">{tabelle}</div>' + _abschnitt("Verlauf (letzte Buchungen)", buchungen)


# ══════════════════════════════════════════════════════════════════════════
#  ÜBERGABE / SCHICHTPROTOKOLL  (nesk3.db) - keine Unter-Tabs
# ══════════════════════════════════════════════════════════════════════════

def _lese_uebergabe() -> dict:
    protokolle = _lese(_cfg.DB_PATH,
        "SELECT id, datum, schicht_typ, beginn_zeit, ende_zeit, patienten_anzahl, "
        "personal, ereignisse, massnahmen, uebergabe_notiz, ersteller, abzeichner, status "
        "FROM uebergabe_protokolle ORDER BY datum DESC, id DESC LIMIT 200")
    fahrzeug_notizen = _lese(_cfg.DB_PATH,
        "SELECT protokoll_id, kennzeichen, notiz FROM uebergabe_fahrzeug_notizen")
    handy_eintraege = _lese(_cfg.DB_PATH,
        "SELECT protokoll_id, handy_name, empfaenger, status FROM uebergabe_handy_eintraege")
    verspaetungen = _lese(_cfg.DB_PATH,
        "SELECT protokoll_id, mitarbeiter, dienstbeginn, verspaetung_min, grund "
        "FROM uebergabe_verspaetungen")
    return {"protokolle": protokolle, "fahrzeug_notizen": fahrzeug_notizen,
            "handy_eintraege": handy_eintraege, "verspaetungen": verspaetungen}


def _tab_uebergabe(daten: dict) -> str:
    by_fn: dict = {}
    for r in daten["fahrzeug_notizen"]:
        by_fn.setdefault(r["protokoll_id"], []).append(r)
    by_handy: dict = {}
    for r in daten["handy_eintraege"]:
        by_handy.setdefault(r["protokoll_id"], []).append(r)
    by_versp: dict = {}
    for r in daten["verspaetungen"]:
        by_versp.setdefault(r["protokoll_id"], []).append(r)

    gruppen = []
    for p in daten["protokolle"]:
        pid = p["id"]
        kopf = (f'{_esc(p["datum"])} '
                f'{_badge(p.get("schicht_typ"), "info")} '
                f'{_badge(p.get("status"))} '
                f'<span class="akk-neben">Ersteller: {_esc(p.get("ersteller") or "")}</span>')
        detail = _tabelle([p], [
            ("Beginn", "beginn_zeit"), ("Ende", "ende_zeit"),
            ("Patienten", "patienten_anzahl"), ("Personal", "personal"),
            ("Abzeichner", "abzeichner"),
        ])
        detail += _abschnitt("Ereignisse", f'<p class="freitext">{_esc(p.get("ereignisse") or "-")}</p>')
        detail += _abschnitt("Maßnahmen", f'<p class="freitext">{_esc(p.get("massnahmen") or "-")}</p>')
        detail += _abschnitt("Übergabe-Notiz", f'<p class="freitext">{_esc(p.get("uebergabe_notiz") or "-")}</p>')
        detail += _abschnitt("Fahrzeug-Notizen", _tabelle(by_fn.get(pid, []), [
            ("Kennzeichen", "kennzeichen"), ("Notiz", "notiz"),
        ], "Keine Einträge."))
        detail += _abschnitt("Handy-Einträge", _tabelle(by_handy.get(pid, []), [
            ("Handy", "handy_name"), ("Empfänger", "empfaenger"), ("Status", "status"),
        ], "Keine Einträge."))
        detail += _abschnitt("Verspätungen", _tabelle(by_versp.get(pid, []), [
            ("Mitarbeiter", "mitarbeiter"), ("Dienstbeginn", "dienstbeginn"),
            ("Verspätung (min)", "verspaetung_min"), ("Grund", "grund"),
        ], "Keine Einträge."))
        gruppen.append((kopf, detail, {"schicht_typ": p.get("schicht_typ"), "status": p.get("status")}))

    ziel = "tabelle-uebergabe"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Datum, Ersteller …"),
        _dropdown(ziel, "schicht_typ", "Schicht", ["tagdienst", "nachtdienst"]),
        _dropdown(ziel, "status", "Status", ["offen", "abgeschlossen"]),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen, "Keine Übergabeprotokolle gefunden.")}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  PASSAGIERE  →  Beschwerden  (beschwerden.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_beschwerden() -> dict:
    beschwerden = _lese(_cfg.BESCHWERDEN_DB_PATH,
        "SELECT id, datum_eingang, quelle, originaltext, betroffener, "
        "name_beschwerdefuehrer, kategorie, prioritaet, status, massnahme "
        "FROM beschwerden ORDER BY datum_eingang DESC")
    antworten = _lese(_cfg.BESCHWERDEN_DB_PATH,
        "SELECT beschwerde_id, datum, empfaenger, betreff, antworttext FROM beschwerde_antworten")
    return {"beschwerden": beschwerden, "antworten": antworten}


def _tab_beschwerden(daten: dict) -> str:
    by_antw: dict = {}
    for a in daten["antworten"]:
        by_antw.setdefault(a["beschwerde_id"], []).append(a)

    gruppen = []
    for b in daten["beschwerden"]:
        kopf = (f'{_esc(b.get("datum_eingang") or "")} '
                f'<span class="akk-neben">{_esc(b.get("kategorie") or "")} · {_esc(b.get("betroffener") or "")}</span> '
                f'{_badge(b.get("prioritaet"))} '
                f'{_badge(b.get("status"))}')
        detail = _tabelle([b], [("Quelle", "quelle"), ("Beschwerdeführer", "name_beschwerdefuehrer")])
        detail += _abschnitt("Beschwerdetext", f'<p class="freitext">{_esc(b.get("originaltext") or "-")}</p>')
        detail += _abschnitt("Maßnahme", f'<p class="freitext">{_esc(b.get("massnahme") or "-")}</p>')
        detail += _abschnitt("Antworten", _tabelle(by_antw.get(b["id"], []), [
            ("Datum", "datum"), ("Empfänger", "empfaenger"),
            ("Betreff", "betreff"), ("Antwort", "antworttext"),
        ], "Keine Antworten erfasst."))
        gruppen.append((kopf, detail, {
            "status": b.get("status"), "prioritaet": b.get("prioritaet"), "kategorie": b.get("kategorie"),
        }))

    ziel = "tabelle-passagiere-beschwerden"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Kategorie, Betroffener …"),
        _dropdown(ziel, "status", "Status", _distinct(daten["beschwerden"], "status")),
        _dropdown(ziel, "prioritaet", "Priorität", _distinct(daten["beschwerden"], "prioritaet")),
        _dropdown(ziel, "kategorie", "Kategorie", _distinct(daten["beschwerden"], "kategorie")),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen, "Keine Beschwerden erfasst.")}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  PASSAGIERE  →  Statistik (Tageszahlen)  (nesk3.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_passagiere() -> list[dict]:
    pax = {r["datum"]: r["pax_zahl"] for r in _lese(_cfg.DB_PATH, "SELECT datum, pax_zahl FROM tages_pax")}
    ein = {r["datum"]: r["einsaetze_zahl"] for r in _lese(_cfg.DB_PATH, "SELECT datum, einsaetze_zahl FROM tages_einsaetze")}
    daten = sorted(set(pax) | set(ein), reverse=True)[:180]
    return [{"datum": d, "pax_zahl": pax.get(d, 0), "einsaetze_zahl": ein.get(d, 0)} for d in daten]


def _tab_passagiere_statistik(rows: list[dict]) -> str:
    gesamt_pax = sum(r["pax_zahl"] for r in rows)
    gesamt_ein = sum(r["einsaetze_zahl"] for r in rows)
    hinweis = (f'<p class="hinweis">Summe der letzten {len(rows)} erfassten Tage: '
               f'{gesamt_pax:,} Passagiere · {gesamt_ein:,} Einsätze</p>').replace(",", ".")
    ziel = "tabelle-passagiere-statistik"
    filter_html = _filterzeile(_jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum")))
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Passagiere", "pax_zahl"), ("Einsätze", "einsaetze_zahl"),
    ], "Keine Tageszahlen erfasst.", row_attrs=lambda r: dict(zip(("jahr", "monat"), _jahr_monat(r.get("datum")))))
    return hinweis + filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  TELEFONNUMMERN  →  Alle / Kontakte / Check-In (CIC) / Interne & Gate
#  (telefonnummern.db) - Aufteilung wie gui/telefonnummern.py _TABS
# ══════════════════════════════════════════════════════════════════════════

def _lese_telefonnummern() -> list[dict]:
    return _lese("telefonnummern.db",
        "SELECT kategorie, bezeichnung, nummer, email, bemerkung, sheet "
        "FROM telefonnummern ORDER BY kategorie, bezeichnung")


def _tab_telefonnummern_alle(rows: list[dict]) -> str:
    ziel = "tabelle-telefonnummern-alle"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Name, Nummer …"),
        _dropdown(ziel, "sheet", "Quelle", _distinct(rows, "sheet")),
        _dropdown(ziel, "kategorie", "Kategorie", _distinct(rows, "kategorie")),
    )
    tabelle = _tabelle(rows, [
        ("Kategorie", "kategorie"), ("Bezeichnung", "bezeichnung"), ("Nummer", "nummer"),
        ("E-Mail", "email"), ("Bemerkung", "bemerkung"),
    ], "Keine Telefonnummern erfasst.", row_attrs=lambda r: {"sheet": r.get("sheet"), "kategorie": r.get("kategorie")})
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


def _tab_telefonnummern_teil(rows: list[dict], suffix: str, sheet_muster: list[str]) -> str:
    gefiltert = [r for r in rows
                 if any(m.lower() in (r.get("sheet") or "").lower() for m in sheet_muster)]
    ziel = f"tabelle-telefonnummern-{suffix}"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Name, Nummer …"),
        _dropdown(ziel, "kategorie", "Kategorie", _distinct(gefiltert, "kategorie")),
    )
    tabelle = _tabelle(gefiltert, [
        ("Kategorie", "kategorie"), ("Bezeichnung", "bezeichnung"), ("Nummer", "nummer"),
        ("E-Mail", "email"), ("Bemerkung", "bemerkung"),
    ], "Keine Telefonnummern in dieser Kategorie.", row_attrs=lambda r: {"kategorie": r.get("kategorie")})
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  HANDYS  →  Übersicht / Historie  (handys.db)
#  (Details/Bearbeiten und Berichte sind Erfassungs-/Export-Funktionen,
#   bleiben app-exklusiv - PIN/PUK werden bewusst NICHT angezeigt)
# ══════════════════════════════════════════════════════════════════════════

def _lese_handys() -> dict:
    handys = _lese("handys.db",
        "SELECT id, inventarnummer, hersteller, modell, rufnummer, standort, "
        "zustand, defekt_beschreibung, defekt_datum, anschaffungsdatum, notizen "
        "FROM handys ORDER BY inventarnummer")
    historie = _lese("handys.db",
        "SELECT handy_id, feld, alter_wert, neuer_wert, benutzer, geaendert_am "
        "FROM handys_historie ORDER BY geaendert_am DESC")
    return {"handys": handys, "historie": historie}


def _tab_handys_uebersicht(handys: list[dict]) -> str:
    gruppen = []
    for h in handys:
        kopf = (f'{_esc(h["inventarnummer"])} '
                f'<span class="akk-neben">{_esc(h.get("hersteller") or "")} {_esc(h.get("modell") or "")}</span> '
                f'{_badge(h.get("zustand"))}')
        detail = _tabelle([h], [
            ("Rufnummer", "rufnummer"), ("Standort", "standort"),
            ("Angeschafft", "anschaffungsdatum"), ("Notizen", "notizen"),
        ])
        if h.get("zustand") == "Defekt":
            detail += _abschnitt("Defekt", f'{_esc(h.get("defekt_beschreibung") or "-")} '
                                            f'(seit {_esc(h.get("defekt_datum") or "-")})')
        gruppen.append((kopf, detail, {"zustand": h.get("zustand"), "standort": h.get("standort")}))

    ziel = "tabelle-handys-uebersicht"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Inventarnummer, Standort …"),
        _dropdown(ziel, "zustand", "Zustand", _distinct(handys, "zustand")),
        _dropdown(ziel, "standort", "Standort", _distinct(handys, "standort")),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen, "Keine Handys erfasst.")}</div>'


def _tab_handys_historie(handys: list[dict], historie: list[dict]) -> str:
    namen = {h["id"]: h["inventarnummer"] for h in handys}
    rows = [{**h, "geraet": namen.get(h["handy_id"], "?")} for h in historie]

    ziel = "tabelle-handys-historie"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche …"),
        _dropdown(ziel, "geraet", "Gerät", sorted(set(namen.values()))),
    )
    tabelle = _tabelle(rows, [
        ("Gerät", "geraet"), ("Feld", "feld"), ("Alter Wert", "alter_wert"),
        ("Neuer Wert", "neuer_wert"), ("Von", "benutzer"), ("Am", "geaendert_am"),
    ], "Keine Änderungen erfasst.", row_attrs=lambda r: {"geraet": r.get("geraet")})
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  VORKOMMNISSE  →  Gespeicherte Vorkommnisse  (vorkommnisse.db)
#  ("Erfassung"-Tab ist ein reines Formular, bleibt app-exklusiv)
# ══════════════════════════════════════════════════════════════════════════

def _lese_vorkommnisse() -> list[dict]:
    rows = _lese(_cfg.VORKOMMNISSE_DB_PATH,
        "SELECT flug, typ, bereich, datum, ort, ursache, ergebnis, "
        "chronologie_json, erstellt_von FROM vorkommnisse")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_vorkommnisse(rows: list[dict]) -> str:
    gruppen = []
    for v in rows:
        kopf = (f'{_esc(v.get("datum") or "")} '
                f'<span class="akk-neben">{_esc(v.get("flug") or "")} · {_esc(v.get("typ") or "")}</span>')
        detail = _tabelle([v], [
            ("Bereich", "bereich"), ("Ort", "ort"), ("Erstellt von", "erstellt_von"),
        ])
        detail += _abschnitt("Ursache", f'<p class="freitext">{_esc(v.get("ursache") or "-")}</p>')
        detail += _abschnitt("Ergebnis", f'<p class="freitext">{_esc(v.get("ergebnis") or "-")}</p>')
        chronologie = _json_liste(v.get("chronologie_json"))
        if chronologie:
            eintraege = "".join(f'<li>{_esc(c if isinstance(c, str) else json.dumps(c, ensure_ascii=False))}</li>' for c in chronologie)
            detail += _abschnitt("Chronologie", f'<ul class="chronologie">{eintraege}</ul>')
        jahr, monat = _jahr_monat(v.get("datum"))
        gruppen.append((kopf, detail, {"typ": v.get("typ"), "bereich": v.get("bereich"), "jahr": jahr, "monat": monat}))

    ziel = "tabelle-vorkommnisse"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Flug, Typ, Ort …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum")),
        _dropdown(ziel, "typ", "Typ", _distinct(rows, "typ")),
        _dropdown(ziel, "bereich", "Bereich", _distinct(rows, "bereich")),
    )
    return filter_html + f'<div id="{ziel}">{_akkordeon(gruppen, "Keine Vorkommnisse erfasst.")}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  WORKFLOW / STÄRKEMELDUNG-ABGLEICH  (workflow.db) - keine Unter-Tabs
# ══════════════════════════════════════════════════════════════════════════

def _lese_workflow() -> list[dict]:
    rows = _lese(_cfg.WORKFLOW_DB_PATH,
        "SELECT datum, sm_datei, dp_datei, abgeglichen_carmen, notiz FROM workflow_tag")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_workflow(rows: list[dict]) -> str:
    ziel = "tabelle-workflow"
    filter_html = _filterzeile(
        _suchfeld(ziel, "Suche nach Datum, Datei …"),
        _jahr_monat_dropdowns(ziel, _jahre_aus(rows, "datum")),
        _dropdown(ziel, "abgeglichen", "Carmen-Abgleich", ["Ja", "Offen"]),
    )
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Stärkemeldung", "sm_datei"), ("Dienstplan", "dp_datei"),
        ("Carmen abgeglichen", lambda r: _badge("Ja" if _bool(r.get("abgeglichen_carmen")) else "Offen")),
        ("Notiz", "notiz"),
    ], "Keine Abgleich-Einträge erfasst.", row_attrs=lambda r: {
        **dict(zip(("jahr", "monat"), _jahr_monat(r.get("datum")))),
        "abgeglichen": "Ja" if _bool(r.get("abgeglichen_carmen")) else "Offen",
    })
    return filter_html + f'<div id="{ziel}">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  NOTIZEN  (notizen.db) - kein eigener Sidebar-Punkt (wie in der App Teil
#  des Dashboard-Kalenders), daher als kleiner Abschnitt im Dashboard gezeigt
# ══════════════════════════════════════════════════════════════════════════

def _lese_notizen() -> list[dict]:
    rows = _lese(_cfg.NOTIZEN_DB_PATH, "SELECT titel, text, datum, status FROM notizen")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


# ══════════════════════════════════════════════════════════════════════════
#  Sidebar-Navigation (oberste Ebene = NAV_ITEMS aus gui/main_window.py,
#  reduziert um Export-/Admin-/Excel-Module). Vierter Wert = Unter-Tabs
#  (sub_id, Anzeigename) oder None, wenn das Modul in der App keine Tabs hat.
# ══════════════════════════════════════════════════════════════════════════

_NAV = [
    ("dashboard", "🏠", "Dashboard", None),
    ("mitarbeiter", "👥", "Mitarbeiter", [
        ("uebersicht", "👥 Übersicht"),
        ("schulungen", "🎓 Schulungen"),
        ("psa", "🦺 PSA-Verstöße"),
        ("verspaetungen", "⏰ Verspätungs-Protokoll"),
        ("stellungnahmen", "🔍 Stellungnahmen"),
        ("dienstanweisungen", "📄 Dienstanweisungen"),
    ]),
    ("fahrzeuge", "🚗", "Fahrzeuge", None),
    ("dienstliches", "☕", "Dienstliches", [
        ("einsaetze", "🚑 Einsätze"),
        ("patienten", "🏥 Patienten DRK Station"),
        ("sanmat", "🩺 Sanitätsmaterial"),
    ]),
    ("uebergabe", "📋", "Übergabe", None),
    ("passagiere", "✈️", "Passagiere", [
        ("beschwerden", "📣 Beschwerden"),
        ("statistik", "📊 Statistik"),
    ]),
    ("telefonnummern", "📞", "Telefonnummern", [
        ("alle", "🔍 Alle"),
        ("kontakte", "📋 Kontakte"),
        ("checkin", "🏪 Check-In (CIC)"),
        ("intern", "🚪 Interne & Gate"),
    ]),
    ("handys", "📱", "Handys", [
        ("uebersicht", "📋 Übersicht"),
        ("historie", "🕐 Historie"),
    ]),
    ("vorkommnisse", "⚠️", "Vorkommnisse", None),
    ("workflow", "🔄", "Workflow", None),
]


# ══════════════════════════════════════════════════════════════════════════
#  CSS / JS - SAP-Fiori-Palette wie die Desktop-App (config.py FIORI_*,
#  gui/main_window.py SidebarButton), eigenes CSS (kein Tailwind)
# ══════════════════════════════════════════════════════════════════════════

_CSS = """
:root {
  --blau:#0a6ed1; --blau-hell:#eef4fa; --text:#32363a; --rand:#d9d9d9;
  --ok:#107e3e; --warn:#e9730c; --error:#bb0000; --sidebar:#354a5e;
  --tab-aktiv:#1565a8; --inhalt-bg:#f5f6f7; --karte:#ffffff; --schatten:0 1px 3px rgba(0,0,0,.08);
}
* { box-sizing:border-box; }
body { margin:0; font-family:"Segoe UI",Arial,sans-serif; color:var(--text); background:var(--inhalt-bg); }
.layout { display:flex; min-height:100vh; }
.sidebar { width:230px; flex-shrink:0; background:var(--sidebar); color:#cdd5e0; display:flex; flex-direction:column;
           position:sticky; top:0; height:100vh; overflow-y:auto; padding:8px; }
.sidebar-titel { padding:12px 10px 14px; font-weight:600; color:#fff; font-size:1.05rem; }
.sidebar-titel small { display:block; font-weight:400; color:#9fb0c3; font-size:0.76rem; margin-top:2px; }
.nav-btn { display:flex; align-items:center; gap:10px; width:100%; background:transparent; border:none;
           color:#cdd5e0; padding:8px 16px; text-align:left; cursor:pointer; font-size:0.92rem;
           border-radius:4px; margin-bottom:2px; }
.nav-btn:hover { background:rgba(255,255,255,.1); color:#fff; }
.nav-btn.aktiv { background:var(--blau); color:#fff; font-weight:bold; }
.nav-icon { width:20px; text-align:center; }
main.inhalt { flex:1; padding:26px 30px; max-width:1300px; }
.tab-inhalt { display:none; }
.tab-inhalt.aktiv { display:block; }
h1 { font-size:1.4rem; color:var(--sidebar); margin:0 0 16px; border-bottom:3px solid var(--tab-aktiv); padding-bottom:8px; }
h3.unterabschnitt { font-size:0.92rem; color:var(--tab-aktiv); margin:16px 0 8px; text-transform:uppercase; letter-spacing:.03em; }
.subtabs { display:flex; gap:2px; border-bottom:2px solid var(--rand); margin-bottom:18px; flex-wrap:wrap; }
.subtab-btn { background:none; border:none; padding:9px 16px; font-size:0.87rem; color:#5b6b81;
              cursor:pointer; border-bottom:3px solid transparent; margin-bottom:-2px; white-space:nowrap; }
.subtab-btn:hover { color:var(--tab-aktiv); }
.subtab-btn.aktiv { color:var(--tab-aktiv); border-bottom-color:var(--tab-aktiv); font-weight:600; }
.subtab-inhalt { display:none; }
.subtab-inhalt.aktiv { display:block; }
.kacheln { display:grid; grid-template-columns:repeat(auto-fill, minmax(210px,1fr)); gap:14px; }
.kachel { background:var(--karte); border-radius:6px; padding:16px 18px; box-shadow:var(--schatten); border-left:4px solid var(--blau); }
.kachel-warn { border-left-color:var(--warn); } .kachel-error { border-left-color:var(--error); }
.kachel-zahl { font-size:1.9rem; font-weight:700; color:var(--sidebar); }
.kachel-label { color:#666; margin-top:4px; font-size:0.85rem; }
.tabelle { width:100%; border-collapse:collapse; background:var(--karte); border:1px solid var(--rand);
           border-radius:4px; overflow:hidden; margin-bottom:6px; }
.tabelle th, .tabelle td { text-align:left; padding:8px 12px; border-bottom:1px solid var(--rand); font-size:0.87rem; vertical-align:top; }
.tabelle th { background:var(--blau-hell); color:var(--sidebar); font-weight:600; }
.tabelle tr:hover td { background:#f5f9fd; }
.badge { display:inline-block; padding:2px 10px; border-radius:3px; font-size:0.78rem; color:#fff; white-space:nowrap; }
.badge-ok { background:var(--ok); } .badge-warn { background:var(--warn); }
.badge-aus { background:var(--error); } .badge-info { background:var(--tab-aktiv); }
.filterzeile { display:flex; gap:8px; margin-bottom:14px; flex-wrap:wrap; align-items:center; }
.suche, .filter-dropdown { padding:7px 10px; border:1px solid var(--rand); border-radius:4px;
         font-size:0.87rem; background:#fff; color:var(--text); }
.suche { min-width:260px; }
.checkbox-label { font-size:0.87rem; display:flex; align-items:center; gap:6px; color:var(--text); }
.akkordeon { display:flex; flex-direction:column; gap:6px; }
.akk-item { background:var(--karte); border:1px solid var(--rand); border-radius:4px; overflow:hidden; }
.akk-kopf { width:100%; display:flex; justify-content:space-between; align-items:center; gap:10px; background:none;
            border:none; padding:11px 14px; text-align:left; cursor:pointer; font-size:0.9rem; color:var(--text); }
.akk-kopf:hover { background:var(--blau-hell); }
.akk-neben { color:#697180; font-weight:400; font-size:0.84rem; margin-left:6px; }
.akk-pfeil { transition:transform .15s ease; color:var(--tab-aktiv); }
.akk-item.akk-offen .akk-pfeil { transform:rotate(90deg); }
.akk-inhalt { display:none; padding:2px 16px 16px; border-top:1px solid var(--rand); }
.akk-item.akk-offen .akk-inhalt { display:block; }
.freitext { white-space:pre-wrap; background:var(--blau-hell); border-radius:4px; padding:10px 12px; font-size:0.88rem; }
.chronologie { margin:0; padding-left:20px; font-size:0.88rem; }
.hinweis { color:#556; font-size:0.87rem; margin-bottom:10px; }
.leer { color:#9aa4b2; font-style:italic; }
.footer { text-align:center; color:#9aa4b2; font-size:0.8rem; padding:18px; }
"""

_JS = """
document.querySelectorAll('.nav-btn').forEach(function(btn){
  btn.addEventListener('click', function(){
    document.querySelectorAll('.tab-inhalt').forEach(function(el){ el.classList.remove('aktiv'); });
    document.querySelectorAll('.nav-btn').forEach(function(el){ el.classList.remove('aktiv'); });
    document.getElementById('tab-' + btn.dataset.tab).classList.add('aktiv');
    btn.classList.add('aktiv');
  });
});
document.querySelectorAll('.subtab-btn').forEach(function(btn){
  btn.addEventListener('click', function(){
    var gruppe = btn.closest('.tab-inhalt');
    if (!gruppe) return;
    gruppe.querySelectorAll(':scope > .subtabs > .subtab-btn').forEach(function(b){ b.classList.remove('aktiv'); });
    gruppe.querySelectorAll(':scope > .subtab-inhalt').forEach(function(el){ el.classList.remove('aktiv'); });
    btn.classList.add('aktiv');
    document.getElementById('subtab-' + btn.dataset.subtab).classList.add('aktiv');
  });
});

function _webneskFilterAnwenden(zielId) {
  var ziel = document.getElementById(zielId);
  if (!ziel) return;
  var steuerelemente = document.querySelectorAll('[data-ziel="' + zielId + '"]');
  var suchtext = '';
  var feldwerte = {};
  steuerelemente.forEach(function(c){
    if (c.classList.contains('suche')) {
      suchtext = c.value.trim().toLowerCase();
    } else if (c.type === 'checkbox') {
      if (c.checked) feldwerte[c.dataset.feld] = c.dataset.zielwert;
    } else if (c.value) {
      feldwerte[c.dataset.feld] = c.value;
    }
  });
  var zeilen = ziel.querySelectorAll(':scope > table > tbody > tr, :scope > .akkordeon > .akk-item');
  zeilen.forEach(function(row){
    var sichtbar = true;
    if (suchtext && row.textContent.toLowerCase().indexOf(suchtext) === -1) sichtbar = false;
    Object.keys(feldwerte).forEach(function(feld){
      if ((row.dataset[feld] || '') !== feldwerte[feld]) sichtbar = false;
    });
    row.style.display = sichtbar ? '' : 'none';
  });
}
var _webneskZiele = new Set();
document.querySelectorAll('[data-ziel]').forEach(function(c){ _webneskZiele.add(c.dataset.ziel); });
_webneskZiele.forEach(function(zielId){
  document.querySelectorAll('[data-ziel="' + zielId + '"]').forEach(function(c){
    c.addEventListener('input', function(){ _webneskFilterAnwenden(zielId); });
    c.addEventListener('change', function(){ _webneskFilterAnwenden(zielId); });
  });
});

document.querySelectorAll('.akk-kopf').forEach(function(btn){
  btn.addEventListener('click', function(){ btn.parentElement.classList.toggle('akk-offen'); });
});
"""


def _baue_tab(tid: str, icon: str, label: str, subtabs, inhalte: dict) -> str:
    aktiv = " aktiv" if tid == "dashboard" else ""
    if subtabs is None:
        return f'<div class="tab-inhalt{aktiv}" id="tab-{tid}"><h1>{_esc(label)}</h1>{inhalte[tid]}</div>'
    knoepfe, bodies = [], []
    for i, (sid, slabel) in enumerate(subtabs):
        voll = f"{tid}-{sid}"
        s_aktiv = " aktiv" if i == 0 else ""
        knoepfe.append(f'<button type="button" class="subtab-btn{s_aktiv}" data-subtab="{voll}">{_esc(slabel)}</button>')
        bodies.append(f'<div class="subtab-inhalt{s_aktiv}" id="subtab-{voll}">{inhalte[voll]}</div>')
    return (f'<div class="tab-inhalt{aktiv}" id="tab-{tid}"><h1>{_esc(label)}</h1>'
            f'<div class="subtabs">{"".join(knoepfe)}</div>{"".join(bodies)}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  Zusammenbau
# ══════════════════════════════════════════════════════════════════════════

def regenerieren() -> str:
    """Liest alle lokalen DBs und schreibt Daten/Webnesk/uebersicht.html neu."""
    mitarbeiter = _lese_mitarbeiter()
    schulungen = _lese_schulungen()
    psa = _lese_psa()
    verspaetungen = _lese_verspaetungen()
    stellungnahmen = _lese_stellungnahmen()
    dienstanweisungen = _lese_dienstanweisungen()
    fahrzeuge = _lese_fahrzeuge()
    einsaetze = _lese_einsaetze()
    patienten = _lese_patienten()
    sanmat = _lese_sanmat()
    uebergabe = _lese_uebergabe()
    beschwerden = _lese_beschwerden()
    passagiere = _lese_passagiere()
    telefonnummern = _lese_telefonnummern()
    handys = _lese_handys()
    vorkommnisse = _lese_vorkommnisse()
    workflow = _lese_workflow()
    notizen = _lese_notizen()

    heute = date.today()
    monat_str = f"{heute.month:02d}.{heute.year}"

    def _im_monat(datum_str):
        d = _parse_datum(datum_str)
        return d is not None and d.month == heute.month and d.year == heute.year

    def _im_jahr(datum_str):
        d = _parse_datum(datum_str)
        return d is not None and d.year == heute.year

    mitarbeiter_aktiv = sum(1 for m in mitarbeiter if m.get("status") == "aktiv")
    fahrzeuge_gesamt = len(fahrzeuge["fahrzeuge"])
    letzter_status = {}
    for s in fahrzeuge["status"]:
        letzter_status.setdefault(s["fahrzeug_id"], s["status"])
    fahrzeuge_fahrbereit = sum(1 for f in fahrzeuge["fahrzeuge"] if letzter_status.get(f["id"]) == "fahrbereit")
    schulungen_bald = sum(1 for e in schulungen["eintraege"] if e["anzeige_status"] == "bald ablaufend")
    schulungen_ab = sum(1 for e in schulungen["eintraege"] if e["anzeige_status"] == "abgelaufen")
    beschwerden_offen = sum(1 for b in beschwerden["beschwerden"] if b.get("status") == "Offen")
    vorkommnisse_jahr = sum(1 for v in vorkommnisse if _im_jahr(v.get("datum")))
    psa_monat = sum(1 for p in psa if _im_monat(p.get("datum")))
    handys_defekt = sum(1 for h in handys["handys"] if h.get("zustand") == "Defekt")
    verspaetungen_monat = sum(1 for v in verspaetungen if _im_monat(v.get("datum")))
    patienten_jahr = sum(1 for p in patienten["patienten"] if _im_jahr(p.get("datum")))
    einsaetze_jahr = sum(1 for e in einsaetze if _im_jahr(e.get("datum")))
    stellungnahmen_jahr = sum(1 for s in stellungnahmen if _im_jahr(s.get("datum_vorfall")))
    uebergabe_offen = sum(1 for p in uebergabe["protokolle"] if p.get("status") == "offen")
    sanmat_knapp = sum(1 for a in sanmat["artikel"] if a["menge"] <= a["min_menge"])
    notizen_offen = [n for n in notizen if n.get("status") == "offen"]

    kacheln_html = f"""
<div class="kacheln">
  <div class="kachel"><div class="kachel-zahl">{mitarbeiter_aktiv}</div><div class="kachel-label">Aktive Mitarbeiter</div></div>
  <div class="kachel"><div class="kachel-zahl">{fahrzeuge_fahrbereit} / {fahrzeuge_gesamt}</div><div class="kachel-label">Fahrzeuge fahrbereit</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{schulungen_bald}</div><div class="kachel-label">Schulungen bald ablaufend</div></div>
  <div class="kachel kachel-error"><div class="kachel-zahl">{schulungen_ab}</div><div class="kachel-label">Schulungen abgelaufen</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{beschwerden_offen}</div><div class="kachel-label">Offene Beschwerden</div></div>
  <div class="kachel"><div class="kachel-zahl">{vorkommnisse_jahr}</div><div class="kachel-label">Vorkommnisse ({heute.year})</div></div>
  <div class="kachel"><div class="kachel-zahl">{psa_monat}</div><div class="kachel-label">PSA-Verstöße ({monat_str})</div></div>
  <div class="kachel kachel-error"><div class="kachel-zahl">{handys_defekt}</div><div class="kachel-label">Defekte Handys</div></div>
  <div class="kachel"><div class="kachel-zahl">{verspaetungen_monat}</div><div class="kachel-label">Verspätungen ({monat_str})</div></div>
  <div class="kachel"><div class="kachel-zahl">{patienten_jahr}</div><div class="kachel-label">Patienten ({heute.year})</div></div>
  <div class="kachel"><div class="kachel-zahl">{einsaetze_jahr}</div><div class="kachel-label">Einsätze ({heute.year})</div></div>
  <div class="kachel"><div class="kachel-zahl">{stellungnahmen_jahr}</div><div class="kachel-label">Stellungnahmen ({heute.year})</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{uebergabe_offen}</div><div class="kachel-label">Offene Übergabeprotokolle</div></div>
  <div class="kachel kachel-error"><div class="kachel-zahl">{sanmat_knapp}</div><div class="kachel-label">SanMat unter Mindestbestand</div></div>
</div>"""
    notizen_tabelle = _tabelle(notizen_offen, [
        ("Datum", "datum"), ("Titel", "titel"), ("Text", "text"),
    ], "Keine offenen Notizen.")
    dashboard_html = kacheln_html + _abschnitt("Offene Notizen", notizen_tabelle)

    inhalte = {
        "dashboard": dashboard_html,
        "mitarbeiter-uebersicht": _tab_mitarbeiter_uebersicht(mitarbeiter),
        "mitarbeiter-schulungen": _tab_schulungen(schulungen),
        "mitarbeiter-psa": _tab_psa(psa),
        "mitarbeiter-verspaetungen": _tab_verspaetungen(verspaetungen),
        "mitarbeiter-stellungnahmen": _tab_stellungnahmen(stellungnahmen),
        "mitarbeiter-dienstanweisungen": _tab_dienstanweisungen(dienstanweisungen),
        "fahrzeuge": _tab_fahrzeuge(fahrzeuge),
        "dienstliches-einsaetze": _tab_einsaetze(einsaetze),
        "dienstliches-patienten": _tab_patienten(patienten),
        "dienstliches-sanmat": _tab_sanmat(sanmat),
        "uebergabe": _tab_uebergabe(uebergabe),
        "passagiere-beschwerden": _tab_beschwerden(beschwerden),
        "passagiere-statistik": _tab_passagiere_statistik(passagiere),
        "telefonnummern-alle": _tab_telefonnummern_alle(telefonnummern),
        "telefonnummern-kontakte": _tab_telefonnummern_teil(telefonnummern, "kontakte", ["Kontakte"]),
        "telefonnummern-checkin": _tab_telefonnummern_teil(telefonnummern, "checkin", ["Check-In", "CIC"]),
        "telefonnummern-intern": _tab_telefonnummern_teil(telefonnummern, "intern", ["Intern", "Gate"]),
        "handys-uebersicht": _tab_handys_uebersicht(handys["handys"]),
        "handys-historie": _tab_handys_historie(handys["handys"], handys["historie"]),
        "vorkommnisse": _tab_vorkommnisse(vorkommnisse),
        "workflow": _tab_workflow(workflow),
    }

    nav_buttons = "".join(
        f'<button class="nav-btn{" aktiv" if tid == "dashboard" else ""}" id="btn-{tid}" data-tab="{tid}">'
        f'<span class="nav-icon">{icon}</span><span>{_esc(label)}</span></button>'
        for tid, icon, label, _sub in _NAV
    )
    tab_divs = "".join(_baue_tab(tid, icon, label, sub, inhalte) for tid, icon, label, sub in _NAV)

    aktualisiert = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<title>WebNesk – Übersicht</title>
<style>{_CSS}</style>
</head>
<body>
<div class="layout">
  <nav class="sidebar">
    <div class="sidebar-titel">WebNesk<small>DRK Flughafen Köln</small></div>
    {nav_buttons}
  </nav>
  <main class="inhalt">
    {tab_divs}
    <footer class="footer">Stand: {aktualisiert} Uhr &middot; wird automatisch bei jeder Änderung in Nesk3 neu erzeugt</footer>
  </main>
</div>
<script>{_JS}</script>
</body>
</html>"""

    os.makedirs(os.path.dirname(_HTML_PATH), exist_ok=True)
    with open(_HTML_PATH, "w", encoding="utf-8") as fh:
        fh.write(html)
    return _HTML_PATH


if __name__ == "__main__":
    pfad = regenerieren()
    print(f"Geschrieben: {pfad}")
