"""
webnesk_export.py
Generiert eine statische, rein lokale Übersichtsseite (Daten/Webnesk/uebersicht.html)
mit (fast) allen Datenbereichen der Nesk3-App - für die Leitung, rein lesend.

Kein Server, kein Turso: liest ausschließlich aus den lokalen SQLite-Datenbanken
dieses PCs und schreibt eine einzelne, in sich geschlossene HTML-Datei, die
direkt per Doppelklick / file:// im Browser geöffnet werden kann.

Ausgenommen sind bewusst: Module deren einziger Zweck das Erzeugen eines Exports
ist (Dienstplan-Export, Bericht-Export, Code 19, Backup, Einstellungen) sowie
Excel-/Dateisystem-basierte Module ohne strukturierte DB (Aufgaben, Checklisten,
Mitarbeiter-Dokumente/Krankmeldungen).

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

_HEUTE = None  # wird pro regenerieren()-Lauf gesetzt (Testbarkeit/Konsistenz)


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
        "hoch", "verloren", "nein", "schwer", "0"}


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
             leer_text: str = "Keine Einträge gefunden.") -> str:
    """spalten: Liste von (Label, Key). Key ist entweder ein dict-Schlüssel
    (wird escaped dargestellt) oder eine Funktion row->HTML (bereits fertiges HTML)."""
    kopf = "".join(f"<th>{_esc(l)}</th>" for l, _ in spalten)
    zeilen = []
    for r in rows:
        zellen = []
        for _, key in spalten:
            wert = key(r) if callable(key) else _esc(r.get(key, ""))
            zellen.append(f"<td>{wert}</td>")
        zeilen.append(f"<tr>{''.join(zellen)}</tr>")
    body = "".join(zeilen) or f'<tr><td colspan="{len(spalten)}">{_esc(leer_text)}</td></tr>'
    return f'<table class="tabelle"><thead><tr>{kopf}</tr></thead><tbody>{body}</tbody></table>'


def _suchfeld(ziel_id: str, platzhalter: str = "Suchen …") -> str:
    return (f'<input type="text" class="suche" data-ziel="{ziel_id}" '
            f'placeholder="{_esc(platzhalter)}">')


def _filterleiste(ziel_id: str, optionen: list[str]) -> str:
    chips = [f'<a href="#" class="filter-chip aktiv" data-filter="alle">Alle</a>']
    for opt in optionen:
        chips.append(f'<a href="#" class="filter-chip" data-filter="{_esc(opt)}">{_esc(opt)}</a>')
    return f'<div class="filter-leiste" data-ziel="{ziel_id}">{"".join(chips)}</div>'


def _akkordeon(gruppen: list[tuple[str, str]], leer_text: str = "Keine Einträge.") -> str:
    """gruppen: Liste von (Kopf-HTML, Detail-HTML) - eine Zeile pro aufklappbarer Gruppe."""
    if not gruppen:
        return f'<p class="leer">{_esc(leer_text)}</p>'
    teile = ['<div class="akkordeon">']
    for kopf, inhalt in gruppen:
        teile.append(
            '<div class="akk-item">'
            f'<button type="button" class="akk-kopf"><span class="akk-kopf-text">{kopf}</span>'
            '<span class="akk-pfeil">▸</span></button>'
            f'<div class="akk-inhalt">{inhalt}</div>'
            '</div>'
        )
    teile.append('</div>')
    return "".join(teile)


def _abschnitt(titel: str, html: str) -> str:
    return f'<h3 class="unterabschnitt">{_esc(titel)}</h3>{html}'


# ══════════════════════════════════════════════════════════════════════════
#  MITARBEITER  (mitarbeiter.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_mitarbeiter() -> list[dict]:
    return _lese(
        _cfg.MITARBEITER_DB_PATH,
        "SELECT vorname, nachname, personalnummer, funktion, position, "
        "abteilung, status, eintrittsdatum FROM mitarbeiter "
        "ORDER BY nachname, vorname"
    )


def _tab_mitarbeiter(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Nachname", "nachname"), ("Vorname", "vorname"),
        ("Personalnr.", "personalnummer"), ("Funktion", "funktion"),
        ("Position", "position"), ("Abteilung", "abteilung"),
        ("Status", lambda r: _badge(r.get("status"))),
        ("Eintritt", "eintrittsdatum"),
    ], "Keine Mitarbeiter gefunden.")
    return (_suchfeld("tab-mitarbeiter", "Suche nach Name, Position, Abteilung …")
            + f'<div id="tabelle-mitarbeiter">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  FAHRZEUGE  (nesk3.db)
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

    gruppen = []
    for f in daten["fahrzeuge"]:
        fid = f["id"]
        aktueller_status = by_status.get(fid, [{}])[0].get("status", "unbekannt") if by_status.get(fid) else "unbekannt"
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
        gruppen.append((kopf, detail))
    return (_suchfeld("tab-fahrzeuge", "Suche nach Kennzeichen, Typ …")
            + f'<div id="tabelle-fahrzeuge">{_akkordeon(gruppen, "Keine Fahrzeuge gefunden.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  SCHULUNGEN  (schulungen.db)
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
        detail = _tabelle(eintraege_sortiert, [
            ("Schulungsart", "schulungstyp"), ("Absolviert", "datum_absolviert"),
            ("Gültig bis", "gueltig_bis"),
            ("Status", lambda r: _badge(r["anzeige_status"])),
        ], "Keine Schulungseinträge.")
        gruppen.append(((n_ab * 1000 + n_bald, kopf, detail)))

    gruppen.sort(key=lambda g: -g[0])
    gruppen_html = [(k, d) for _, k, d in gruppen]
    return (_suchfeld("tab-schulungen", "Suche nach Mitarbeiter …")
            + f'<div id="tabelle-schulungen">{_akkordeon(gruppen_html, "Keine Mitarbeiter gefunden.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  DIENSTLICHES / EINSÄTZE  (einsaetze.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_einsaetze() -> list[dict]:
    rows = _lese("einsaetze.db",
        "SELECT datum, uhrzeit, einsatzstichwort, ort, beschreibung, fahrzeug, "
        "personal, patienten_anzahl, massnahmen, besonderheiten FROM einsaetze")
    rows.sort(key=lambda r: (_parse_datum(r.get("datum")) or date.min, r.get("uhrzeit") or ""), reverse=True)
    return rows


def _tab_dienstliches(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Uhrzeit", "uhrzeit"), ("Stichwort", "einsatzstichwort"),
        ("Ort", "ort"), ("Fahrzeug", "fahrzeug"), ("Personal", "personal"),
        ("Patienten", "patienten_anzahl"), ("Maßnahmen", "massnahmen"),
        ("Besonderheiten", "besonderheiten"),
    ], "Keine Einsätze erfasst.")
    return (_suchfeld("tab-dienstliches", "Suche nach Stichwort, Ort, Personal …")
            + f'<div id="tabelle-dienstliches">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  ÜBERGABE / SCHICHTPROTOKOLL  (nesk3.db)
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
        gruppen.append((kopf, detail))
    return (_suchfeld("tab-uebergabe", "Suche nach Datum, Ersteller …")
            + f'<div id="tabelle-uebergabe">{_akkordeon(gruppen, "Keine Übergabeprotokolle gefunden.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  PASSAGIERE / EINSÄTZE (Tageszahlen)  (nesk3.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_passagiere() -> list[dict]:
    pax = {r["datum"]: r["pax_zahl"] for r in _lese(_cfg.DB_PATH, "SELECT datum, pax_zahl FROM tages_pax")}
    ein = {r["datum"]: r["einsaetze_zahl"] for r in _lese(_cfg.DB_PATH, "SELECT datum, einsaetze_zahl FROM tages_einsaetze")}
    daten = sorted(set(pax) | set(ein), reverse=True)[:180]
    return [{"datum": d, "pax_zahl": pax.get(d, 0), "einsaetze_zahl": ein.get(d, 0)} for d in daten]


def _tab_passagiere(rows: list[dict]) -> str:
    gesamt_pax = sum(r["pax_zahl"] for r in rows)
    gesamt_ein = sum(r["einsaetze_zahl"] for r in rows)
    hinweis = (f'<p class="hinweis">Summe der letzten {len(rows)} erfassten Tage: '
               f'{gesamt_pax:,} Passagiere · {gesamt_ein:,} Einsätze</p>').replace(",", ".")
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Passagiere", "pax_zahl"), ("Einsätze", "einsaetze_zahl"),
    ], "Keine Tageszahlen erfasst.")
    return hinweis + f'<div id="tabelle-passagiere">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  TELEFONNUMMERN  (telefonnummern.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_telefonnummern() -> list[dict]:
    return _lese("telefonnummern.db",
        "SELECT kategorie, bezeichnung, nummer, email, bemerkung, sheet "
        "FROM telefonnummern ORDER BY kategorie, bezeichnung")


def _tab_telefonnummern(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Kategorie", "kategorie"), ("Bezeichnung", "bezeichnung"), ("Nummer", "nummer"),
        ("E-Mail", "email"), ("Bemerkung", "bemerkung"),
    ], "Keine Telefonnummern erfasst.")
    return (_suchfeld("tab-telefonnummern", "Suche nach Name, Nummer …")
            + f'<div id="tabelle-telefonnummern">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  HANDYS  (handys.db) - PIN/PUK werden bewusst NICHT angezeigt (Secrets)
# ══════════════════════════════════════════════════════════════════════════

def _lese_handys() -> dict:
    handys = _lese("handys.db",
        "SELECT id, inventarnummer, hersteller, modell, rufnummer, standort, "
        "zustand, defekt_beschreibung, defekt_datum, anschaffungsdatum, notizen "
        "FROM handys ORDER BY inventarnummer")
    historie = _lese("handys.db",
        "SELECT handy_id, feld, alter_wert, neuer_wert, benutzer, geaendert_am "
        "FROM handys_historie ORDER BY handy_id, geaendert_am DESC")
    return {"handys": handys, "historie": historie}


def _tab_handys(daten: dict) -> str:
    by_hist: dict = {}
    for h in daten["historie"]:
        by_hist.setdefault(h["handy_id"], []).append(h)

    gruppen = []
    for h in daten["handys"]:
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
        detail += _abschnitt("Änderungshistorie", _tabelle(by_hist.get(h["id"], []), [
            ("Feld", "feld"), ("Alter Wert", "alter_wert"), ("Neuer Wert", "neuer_wert"),
            ("Von", "benutzer"), ("Am", "geaendert_am"),
        ], "Keine Änderungen erfasst."))
        gruppen.append((kopf, detail))
    return (_suchfeld("tab-handys", "Suche nach Inventarnummer, Standort …")
            + f'<div id="tabelle-handys">{_akkordeon(gruppen, "Keine Handys erfasst.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  VORKOMMNISSE  (vorkommnisse.db)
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
        gruppen.append((kopf, detail))
    return (_suchfeld("tab-vorkommnisse", "Suche nach Flug, Typ, Ort …")
            + f'<div id="tabelle-vorkommnisse">{_akkordeon(gruppen, "Keine Vorkommnisse erfasst.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  WORKFLOW / STÄRKEMELDUNG-ABGLEICH  (workflow.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_workflow() -> list[dict]:
    rows = _lese(_cfg.WORKFLOW_DB_PATH,
        "SELECT datum, sm_datei, dp_datei, abgeglichen_carmen, notiz FROM workflow_tag")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_workflow(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Stärkemeldung", "sm_datei"), ("Dienstplan", "dp_datei"),
        ("Carmen abgeglichen", lambda r: _badge("Ja" if _bool(r.get("abgeglichen_carmen")) else "Offen")),
        ("Notiz", "notiz"),
    ], "Keine Abgleich-Einträge erfasst.")
    return (_suchfeld("tab-workflow", "Suche nach Datum, Datei …")
            + f'<div id="tabelle-workflow">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  BESCHWERDEN  (beschwerden.db)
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
                f'{_badge(b.get("prioritaet"), "warn" if b.get("prioritaet") == "Hoch" else None)} '
                f'{_badge(b.get("status"))}')
        detail = _tabelle([b], [("Quelle", "quelle"), ("Beschwerdeführer", "name_beschwerdefuehrer")])
        detail += _abschnitt("Beschwerdetext", f'<p class="freitext">{_esc(b.get("originaltext") or "-")}</p>')
        detail += _abschnitt("Maßnahme", f'<p class="freitext">{_esc(b.get("massnahme") or "-")}</p>')
        detail += _abschnitt("Antworten", _tabelle(by_antw.get(b["id"], []), [
            ("Datum", "datum"), ("Empfänger", "empfaenger"),
            ("Betreff", "betreff"), ("Antwort", "antworttext"),
        ], "Keine Antworten erfasst."))
        gruppen.append((kopf, detail))
    return (_suchfeld("tab-beschwerden", "Suche nach Kategorie, Betroffener …")
            + _filterleiste("tabelle-beschwerden", ["Offen", "In Bearbeitung", "Erledigt"])
            + f'<div id="tabelle-beschwerden">{_akkordeon(gruppen, "Keine Beschwerden erfasst.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  PSA-VERSTÖSSE  (psa.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_psa() -> list[dict]:
    rows = _lese("psa.db",
        "SELECT mitarbeiter, datum, psa_typ, bemerkung, aufgenommen_von FROM psa_verstoss")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_psa(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Mitarbeiter", "mitarbeiter"), ("PSA-Typ", "psa_typ"),
        ("Bemerkung", "bemerkung"), ("Aufgenommen von", "aufgenommen_von"),
    ], "Keine PSA-Verstöße erfasst.")
    return (_suchfeld("tab-psa", "Suche nach Mitarbeiter …")
            + f'<div id="tabelle-psa">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  STELLUNGNAHMEN  (stellungnahmen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_stellungnahmen() -> list[dict]:
    rows = _lese("stellungnahmen.db",
        "SELECT datum_vorfall, verfasst_am, mitarbeiter, art, flugnummer, "
        "richtung, sachverhalt, beschwerde_text FROM stellungnahmen")
    rows.sort(key=lambda r: _parse_datum(r.get("datum_vorfall")) or date.min, reverse=True)
    return rows


def _tab_stellungnahmen(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Vorfall am", "datum_vorfall"), ("Verfasst am", "verfasst_am"),
        ("Mitarbeiter", "mitarbeiter"), ("Art", lambda r: _badge(r.get("art"), "info")),
        ("Flug", "flugnummer"), ("Richtung", "richtung"),
        ("Sachverhalt", lambda r: _esc((r.get("sachverhalt") or r.get("beschwerde_text") or "")[:200])),
    ], "Keine Stellungnahmen erfasst.")
    return (_suchfeld("tab-stellungnahmen", "Suche nach Mitarbeiter, Flugnummer …")
            + f'<div id="tabelle-stellungnahmen">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  PATIENTEN-STATION  (patienten_station.db)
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
        kopf = (f'{_esc(p.get("datum") or "")} '
                f'<span class="akk-neben">{_esc(name)} · {_esc(p.get("diagnose") or "-")}</span>'
                + (' ' + _badge("Arbeitsunfall", "warn") if _bool(p.get("arbeitsunfall")) else ""))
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
        gruppen.append((kopf, detail))
    return (_suchfeld("tab-patienten", "Suche nach Name, Diagnose …")
            + f'<div id="tabelle-patienten">{_akkordeon(gruppen, "Keine Patienten erfasst.")}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  ANRUF-PROTOKOLL (Call-Transcription)  (call_transcription.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_calls() -> list[dict]:
    rows = _lese("call_transcription.db",
        "SELECT datum, uhrzeit, anrufer, telefon, richtung, kategorie, betreff, "
        "notiz, erledigt FROM call_logs")
    rows.sort(key=lambda r: (_parse_datum(r.get("datum")) or date.min, r.get("uhrzeit") or ""), reverse=True)
    return rows


def _tab_calls(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Uhrzeit", "uhrzeit"), ("Richtung", lambda r: _badge(r.get("richtung"), "info")),
        ("Anrufer", "anrufer"), ("Telefon", "telefon"), ("Kategorie", "kategorie"),
        ("Betreff", "betreff"), ("Notiz", "notiz"),
        ("Erledigt", lambda r: _badge("Ja" if _bool(r.get("erledigt")) else "Offen")),
    ], "Keine Anrufe erfasst.")
    return (_suchfeld("tab-calls", "Suche nach Anrufer, Betreff …")
            + f'<div id="tabelle-calls">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  SANMAT / VERBRAUCHSMATERIAL  (sanmat.db)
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

    tabelle = _tabelle(daten["artikel"], [
        ("Kategorie", "kategorie"), ("Artikel", "bezeichnung"),
        ("Bestand", _bestand_badge), ("Mindestbestand", "min_menge"), ("Lagerort", "lagerort"),
    ], "Keine Artikel erfasst.")
    buchungen = _tabelle(daten["buchungen"], [
        ("Datum", "datum"), ("Artikel", "artikel_name"), ("Menge", "menge"),
        ("Typ", lambda r: _badge(r.get("typ"), "info")), ("Von", "von"), ("Bemerkung", "bemerkung"),
    ], "Keine Buchungen erfasst.")
    return (_suchfeld("tab-sanmat", "Suche nach Artikel, Kategorie …")
            + f'<div id="tabelle-sanmat">{tabelle}</div>'
            + _abschnitt("Letzte Buchungen", buchungen))


# ══════════════════════════════════════════════════════════════════════════
#  NOTIZEN  (notizen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_notizen() -> list[dict]:
    rows = _lese(_cfg.NOTIZEN_DB_PATH, "SELECT titel, text, datum, status FROM notizen")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_notizen(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Titel", "titel"), ("Text", "text"),
        ("Status", lambda r: _badge(r.get("status"))),
    ], "Keine Notizen erfasst.")
    return (_suchfeld("tab-notizen", "Suche nach Titel, Text …")
            + f'<div id="tabelle-notizen">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  DIENSTANWEISUNGEN  (dienstanweisungen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_dienstanweisungen() -> list[dict]:
    rows = _lese("dienstanweisungen.db", "SELECT erstellt_am, titel, ausrichtung FROM dienstanweisungen")
    rows.sort(key=lambda r: r.get("erstellt_am") or "", reverse=True)
    return rows


def _tab_dienstanweisungen(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Erstellt am", "erstellt_am"), ("Titel", "titel"), ("Ausrichtung", "ausrichtung"),
    ], "Keine Dienstanweisungen erfasst.")
    return f'<div id="tabelle-dienstanweisungen">{tabelle}</div>'


# ══════════════════════════════════════════════════════════════════════════
#  VERSPÄTUNGEN  (verspaetungen.db)
# ══════════════════════════════════════════════════════════════════════════

def _lese_verspaetungen() -> list[dict]:
    rows = _lese("verspaetungen.db",
        "SELECT mitarbeiter, datum, dienst, dienstbeginn, dienstantritt, "
        "verspaetung_min, begruendung FROM verspaetungen")
    rows.sort(key=lambda r: _parse_datum(r.get("datum")) or date.min, reverse=True)
    return rows


def _tab_verspaetungen(rows: list[dict]) -> str:
    tabelle = _tabelle(rows, [
        ("Datum", "datum"), ("Mitarbeiter", "mitarbeiter"), ("Dienst", "dienst"),
        ("Dienstbeginn", "dienstbeginn"), ("Antritt", "dienstantritt"),
        ("Verspätung (min)", "verspaetung_min"), ("Begründung", "begruendung"),
    ], "Keine Verspätungen erfasst.")
    return (_suchfeld("tab-verspaetungen", "Suche nach Mitarbeiter …")
            + f'<div id="tabelle-verspaetungen">{tabelle}</div>')


# ══════════════════════════════════════════════════════════════════════════
#  Sidebar-Navigation (Reihenfolge = Reihenfolge in der Desktop-App)
# ══════════════════════════════════════════════════════════════════════════

_NAV = [
    ("dashboard", "🏠", "Dashboard"),
    ("mitarbeiter", "👥", "Mitarbeiter"),
    ("fahrzeuge", "🚗", "Fahrzeuge"),
    ("schulungen", "🎓", "Schulungen"),
    ("dienstliches", "☕", "Dienstliches"),
    ("uebergabe", "📋", "Übergabe"),
    ("passagiere", "✈️", "Passagiere"),
    ("telefonnummern", "📞", "Telefonnummern"),
    ("handys", "📱", "Handys"),
    ("vorkommnisse", "⚠️", "Vorkommnisse"),
    ("workflow", "🔄", "Workflow"),
    ("beschwerden", "💬", "Beschwerden"),
    ("psa", "🦺", "PSA-Verstöße"),
    ("stellungnahmen", "📝", "Stellungnahmen"),
    ("patienten", "🏥", "Patienten-Station"),
    ("calls", "☎️", "Anruf-Protokoll"),
    ("sanmat", "💊", "SanMat"),
    ("notizen", "🗒️", "Notizen"),
    ("dienstanweisungen", "📄", "Dienstanweisungen"),
    ("verspaetungen", "⏰", "Verspätungen"),
]


# ══════════════════════════════════════════════════════════════════════════
#  CSS / JS (eigenes, modernes Design - kein Tailwind)
# ══════════════════════════════════════════════════════════════════════════

_CSS = """
:root {
  --blau:#0a6ed1; --blau-hell:#eef4fa; --text:#32363a; --rand:#e2e5e9;
  --ok:#12805c; --warn:#c96a13; --error:#c22b2b; --sidebar:#1f2937;
  --sidebar-hover:#2d3a4d; --karte:#ffffff; --bg:#f3f5f8; --schatten:0 1px 3px rgba(0,0,0,.08);
}
* { box-sizing:border-box; }
body { margin:0; font-family:"Segoe UI",Arial,sans-serif; color:var(--text); background:var(--bg); }
.layout { display:flex; min-height:100vh; }
.sidebar { width:250px; flex-shrink:0; background:var(--sidebar); color:#cfd8e3; display:flex; flex-direction:column;
           position:sticky; top:0; height:100vh; overflow-y:auto; }
.sidebar-titel { padding:20px 18px 10px; font-weight:600; color:#fff; font-size:1.05rem; border-bottom:1px solid rgba(255,255,255,.08); }
.sidebar-titel small { display:block; font-weight:400; color:#8b98a8; font-size:0.78rem; margin-top:2px; }
.nav-btn { display:flex; align-items:center; gap:10px; width:100%; background:none; border:none; color:#cfd8e3;
           padding:11px 18px; text-align:left; cursor:pointer; font-size:0.92rem; border-left:3px solid transparent; }
.nav-btn:hover { background:var(--sidebar-hover); color:#fff; }
.nav-btn.aktiv { background:var(--sidebar-hover); color:#fff; border-left-color:var(--blau); font-weight:600; }
.nav-icon { width:20px; text-align:center; }
main.inhalt { flex:1; padding:28px 32px; max-width:1300px; }
.tab-inhalt { display:none; }
.tab-inhalt.aktiv { display:block; animation:einblenden .15s ease; }
@keyframes einblenden { from{opacity:0;} to{opacity:1;} }
h1 { font-size:1.5rem; color:var(--sidebar); margin:0 0 18px; }
h3.unterabschnitt { font-size:0.95rem; color:var(--sidebar); margin:18px 0 8px; }
.kacheln { display:grid; grid-template-columns:repeat(auto-fill, minmax(210px,1fr)); gap:14px; }
.kachel { background:var(--karte); border-radius:10px; padding:16px 18px; box-shadow:var(--schatten); border-left:4px solid var(--blau); }
.kachel-warn { border-left-color:var(--warn); } .kachel-error { border-left-color:var(--error); }
.kachel-zahl { font-size:1.9rem; font-weight:700; color:var(--sidebar); }
.kachel-label { color:#697180; margin-top:4px; font-size:0.86rem; }
.tabelle { width:100%; border-collapse:collapse; background:var(--karte); border-radius:8px; overflow:hidden;
           box-shadow:var(--schatten); margin-bottom:6px; }
.tabelle th, .tabelle td { text-align:left; padding:9px 12px; border-bottom:1px solid var(--rand); font-size:0.87rem; vertical-align:top; }
.tabelle th { background:#f7f9fb; color:var(--sidebar); font-weight:600; position:sticky; top:0; }
.tabelle tr:hover td { background:#f7fafd; }
.badge { display:inline-block; padding:2px 10px; border-radius:12px; font-size:0.78rem; color:#fff; white-space:nowrap; }
.badge-ok { background:var(--ok); } .badge-warn { background:var(--warn); }
.badge-aus { background:var(--error); } .badge-info { background:#5b6b81; }
.suche { padding:9px 12px; border:1px solid var(--rand); border-radius:8px; min-width:280px; margin-bottom:14px;
         font-size:0.9rem; background:#fff; }
.filter-leiste { display:flex; gap:8px; margin-bottom:14px; flex-wrap:wrap; }
.filter-chip { padding:5px 14px; border-radius:14px; border:1px solid var(--rand); background:#fff; color:var(--text);
               text-decoration:none; font-size:0.85rem; }
.filter-chip.aktiv { background:var(--blau); color:#fff; border-color:var(--blau); }
.akkordeon { display:flex; flex-direction:column; gap:8px; }
.akk-item { background:var(--karte); border-radius:8px; box-shadow:var(--schatten); overflow:hidden; }
.akk-kopf { width:100%; display:flex; justify-content:space-between; align-items:center; gap:10px; background:none;
            border:none; padding:12px 16px; text-align:left; cursor:pointer; font-size:0.92rem; color:var(--text); }
.akk-kopf:hover { background:#f7fafd; }
.akk-neben { color:#697180; font-weight:400; font-size:0.85rem; margin-left:6px; }
.akk-pfeil { transition:transform .15s ease; color:#9aa4b2; }
.akk-item.akk-offen .akk-pfeil { transform:rotate(90deg); }
.akk-inhalt { display:none; padding:4px 16px 16px; border-top:1px solid var(--rand); }
.akk-item.akk-offen .akk-inhalt { display:block; }
.freitext { white-space:pre-wrap; background:#f7f9fb; border-radius:6px; padding:10px 12px; font-size:0.88rem; }
.chronologie { margin:0; padding-left:20px; font-size:0.88rem; }
.hinweis { color:#556; font-size:0.88rem; margin-bottom:10px; }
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
document.querySelectorAll('.suche').forEach(function(feld){
  feld.addEventListener('input', function(){
    var q = feld.value.trim().toLowerCase();
    var ziel = document.getElementById(feld.dataset.ziel);
    if(!ziel) return;
    ziel.querySelectorAll(':scope > table > tbody > tr, :scope .akkordeon > .akk-item').forEach(function(el){
      el.style.display = (!q || el.textContent.toLowerCase().indexOf(q) !== -1) ? '' : 'none';
    });
  });
});
document.querySelectorAll('.filter-leiste').forEach(function(leiste){
  var ziel = document.getElementById(leiste.dataset.ziel);
  leiste.querySelectorAll('.filter-chip').forEach(function(chip){
    chip.addEventListener('click', function(ev){
      ev.preventDefault();
      leiste.querySelectorAll('.filter-chip').forEach(function(c){ c.classList.remove('aktiv'); });
      chip.classList.add('aktiv');
      var f = chip.dataset.filter;
      if(!ziel) return;
      ziel.querySelectorAll(':scope > table > tbody > tr').forEach(function(tr){
        var status = tr.querySelector('.badge') ? tr.querySelector('.badge').textContent.trim() : '';
        tr.style.display = (f === 'alle' || status === f) ? '' : 'none';
      });
    });
  });
});
document.querySelectorAll('.akk-kopf').forEach(function(btn){
  btn.addEventListener('click', function(){ btn.parentElement.classList.toggle('akk-offen'); });
});
"""


# ══════════════════════════════════════════════════════════════════════════
#  Zusammenbau
# ══════════════════════════════════════════════════════════════════════════

def regenerieren() -> str:
    """Liest alle lokalen DBs und schreibt Daten/Webnesk/uebersicht.html neu."""
    mitarbeiter = _lese_mitarbeiter()
    fahrzeuge = _lese_fahrzeuge()
    schulungen = _lese_schulungen()
    einsaetze = _lese_einsaetze()
    uebergabe = _lese_uebergabe()
    passagiere = _lese_passagiere()
    telefonnummern = _lese_telefonnummern()
    handys = _lese_handys()
    vorkommnisse = _lese_vorkommnisse()
    workflow = _lese_workflow()
    beschwerden = _lese_beschwerden()
    psa = _lese_psa()
    stellungnahmen = _lese_stellungnahmen()
    patienten = _lese_patienten()
    calls = _lese_calls()
    sanmat = _lese_sanmat()
    notizen = _lese_notizen()
    dienstanweisungen = _lese_dienstanweisungen()
    verspaetungen = _lese_verspaetungen()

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
    notizen_offen = sum(1 for n in notizen if n.get("status") == "offen")
    verspaetungen_monat = sum(1 for v in verspaetungen if _im_monat(v.get("datum")))
    patienten_jahr = sum(1 for p in patienten["patienten"] if _im_jahr(p.get("datum")))
    einsaetze_jahr = sum(1 for e in einsaetze if _im_jahr(e.get("datum")))
    stellungnahmen_jahr = sum(1 for s in stellungnahmen if _im_jahr(s.get("datum_vorfall")))
    uebergabe_offen = sum(1 for p in uebergabe["protokolle"] if p.get("status") == "offen")
    sanmat_knapp = sum(1 for a in sanmat["artikel"] if a["menge"] <= a["min_menge"])

    dashboard_html = f"""
<div class="kacheln">
  <div class="kachel"><div class="kachel-zahl">{mitarbeiter_aktiv}</div><div class="kachel-label">Aktive Mitarbeiter</div></div>
  <div class="kachel"><div class="kachel-zahl">{fahrzeuge_fahrbereit} / {fahrzeuge_gesamt}</div><div class="kachel-label">Fahrzeuge fahrbereit</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{schulungen_bald}</div><div class="kachel-label">Schulungen bald ablaufend</div></div>
  <div class="kachel kachel-error"><div class="kachel-zahl">{schulungen_ab}</div><div class="kachel-label">Schulungen abgelaufen</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{beschwerden_offen}</div><div class="kachel-label">Offene Beschwerden</div></div>
  <div class="kachel"><div class="kachel-zahl">{vorkommnisse_jahr}</div><div class="kachel-label">Vorkommnisse ({heute.year})</div></div>
  <div class="kachel"><div class="kachel-zahl">{psa_monat}</div><div class="kachel-label">PSA-Verstöße ({monat_str})</div></div>
  <div class="kachel kachel-error"><div class="kachel-zahl">{handys_defekt}</div><div class="kachel-label">Defekte Handys</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{notizen_offen}</div><div class="kachel-label">Offene Notizen</div></div>
  <div class="kachel"><div class="kachel-zahl">{verspaetungen_monat}</div><div class="kachel-label">Verspätungen ({monat_str})</div></div>
  <div class="kachel"><div class="kachel-zahl">{patienten_jahr}</div><div class="kachel-label">Patienten ({heute.year})</div></div>
  <div class="kachel"><div class="kachel-zahl">{einsaetze_jahr}</div><div class="kachel-label">Einsätze ({heute.year})</div></div>
  <div class="kachel"><div class="kachel-zahl">{stellungnahmen_jahr}</div><div class="kachel-label">Stellungnahmen ({heute.year})</div></div>
  <div class="kachel kachel-warn"><div class="kachel-zahl">{uebergabe_offen}</div><div class="kachel-label">Offene Übergabeprotokolle</div></div>
  <div class="kachel kachel-error"><div class="kachel-zahl">{sanmat_knapp}</div><div class="kachel-label">SanMat unter Mindestbestand</div></div>
</div>"""

    tab_inhalte = {
        "dashboard": dashboard_html,
        "mitarbeiter": _tab_mitarbeiter(mitarbeiter),
        "fahrzeuge": _tab_fahrzeuge(fahrzeuge),
        "schulungen": _tab_schulungen(schulungen),
        "dienstliches": _tab_dienstliches(einsaetze),
        "uebergabe": _tab_uebergabe(uebergabe),
        "passagiere": _tab_passagiere(passagiere),
        "telefonnummern": _tab_telefonnummern(telefonnummern),
        "handys": _tab_handys(handys),
        "vorkommnisse": _tab_vorkommnisse(vorkommnisse),
        "workflow": _tab_workflow(workflow),
        "beschwerden": _tab_beschwerden(beschwerden),
        "psa": _tab_psa(psa),
        "stellungnahmen": _tab_stellungnahmen(stellungnahmen),
        "patienten": _tab_patienten(patienten),
        "calls": _tab_calls(calls),
        "sanmat": _tab_sanmat(sanmat),
        "notizen": _tab_notizen(notizen),
        "dienstanweisungen": _tab_dienstanweisungen(dienstanweisungen),
        "verspaetungen": _tab_verspaetungen(verspaetungen),
    }

    nav_buttons = "".join(
        f'<button class="nav-btn{" aktiv" if tid == "dashboard" else ""}" id="btn-{tid}" data-tab="{tid}">'
        f'<span class="nav-icon">{icon}</span><span>{_esc(label)}</span></button>'
        for tid, icon, label in _NAV
    )
    tab_divs = "".join(
        f'<div class="tab-inhalt{" aktiv" if tid == "dashboard" else ""}" id="tab-{tid}">'
        f'<h1>{_esc(label)}</h1>{tab_inhalte[tid]}</div>'
        for tid, _icon, label in _NAV
    )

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
