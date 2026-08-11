"""
webnesk_export.py
Generiert eine statische, rein lokale Übersichtsseite (Mitarbeiter, Fahrzeuge,
Schulungen) für die Leitung - Daten/Webnesk/uebersicht.html.

Kein Server, kein Turso: liest ausschließlich aus den lokalen SQLite-Datenbanken
dieses PCs und schreibt eine einzelne, in sich geschlossene HTML-Datei, die
direkt per Doppelklick / file:// im Browser geöffnet werden kann.

Damit die Ansicht immer aktuell ist (nicht nur beim App-Start), wird
regenerieren() von den zentralen _push()-Helfern in mitarbeiter_functions.py,
fahrzeug_functions.py und schulungen_db.py nach jedem Schreibvorgang aufgerufen
(siehe trigger_regenerierung()).
"""
from __future__ import annotations

import os
import sqlite3
import sys
import threading
from datetime import date, datetime

_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _BASE_DIR)
import config as _cfg  # noqa: E402

_HTML_PATH = os.path.join(_BASE_DIR, "Daten", "Webnesk", "uebersicht.html")
_SCHULUNGEN_DB_PATH = os.path.join(_cfg._DB_DIR, "schulungen.db")


def html_pfad() -> str:
    """Gibt den absoluten Pfad der generierten HTML-Datei zurück."""
    return _HTML_PATH


def trigger_regenerierung() -> None:
    """Stößt regenerieren() nicht-blockierend in einem Hintergrund-Thread an."""
    threading.Thread(target=regenerieren, daemon=True).start()


def _esc(text) -> str:
    return (str(text if text is not None else "")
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


# ─── Datenzugriff (rein lesend, direkt auf den lokalen .db-Dateien) ──────────

def _lese_mitarbeiter() -> list[dict]:
    try:
        conn = sqlite3.connect(f"file:{_cfg.MITARBEITER_DB_PATH}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT vorname, nachname, personalnummer, funktion, position, "
            "abteilung, status, eintrittsdatum FROM mitarbeiter "
            "ORDER BY nachname, vorname"
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []


def _lese_fahrzeuge() -> list[dict]:
    try:
        conn = sqlite3.connect(f"file:{_cfg.DB_PATH}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        fahrzeuge = [dict(r) for r in conn.execute(
            "SELECT id, kennzeichen, typ, marke, modell, baujahr, tuev_datum, notizen "
            "FROM fahrzeuge WHERE aktiv=1 ORDER BY kennzeichen"
        ).fetchall()]
        status_rows = conn.execute(
            "SELECT fahrzeug_id, status, von, grund FROM fahrzeug_status "
            "ORDER BY fahrzeug_id, von DESC"
        ).fetchall()
        conn.close()
    except Exception:
        return []

    letzter: dict = {}
    for r in status_rows:
        letzter.setdefault(r["fahrzeug_id"], r)
    for f in fahrzeuge:
        st = letzter.get(f["id"])
        f["status"] = st["status"] if st else "unbekannt"
        f["status_grund"] = st["grund"] if st else ""
    return fahrzeuge


def _lese_schulungen() -> list[dict]:
    try:
        conn = sqlite3.connect(f"file:{_SCHULUNGEN_DB_PATH}?mode=ro", uri=True, timeout=5)
        conn.row_factory = sqlite3.Row
        ma = {r["id"]: f'{r["vorname"]} {r["nachname"]}' for r in conn.execute(
            "SELECT id, vorname, nachname FROM mitarbeiter"
        ).fetchall()}
        eintraege = [dict(r) for r in conn.execute(
            "SELECT mitarbeiter_id, schulungstyp, datum_absolviert, gueltig_bis, "
            "laeuft_nicht_ab, status FROM schulungseintraege"
        ).fetchall()]
        conn.close()
    except Exception:
        return []

    heute = date.today()
    for e in eintraege:
        e["mitarbeiter_name"] = ma.get(e["mitarbeiter_id"], "Unbekannt (gelöscht)")
        if e.get("laeuft_nicht_ab"):
            e["anzeige_status"] = "läuft nicht ab"
        else:
            gb = _parse_datum(e.get("gueltig_bis"))
            if gb is None:
                e["anzeige_status"] = e.get("status") or "-"
            else:
                tage = (gb - heute).days
                if tage < 0:
                    e["anzeige_status"] = "abgelaufen"
                elif tage <= 60:
                    e["anzeige_status"] = "bald ablaufend"
                else:
                    e["anzeige_status"] = "gültig"
    eintraege.sort(key=lambda e: (e["mitarbeiter_name"], e["schulungstyp"] or ""))
    return eintraege


# ─── HTML-Bausteine ───────────────────────────────────────────────────────────

def _badge(text: str, art: str) -> str:
    return f'<span class="badge badge-{art}">{_esc(text)}</span>'


def _status_art(status: str) -> str:
    if status in ("aktiv", "fahrbereit", "gültig", "läuft nicht ab"):
        return "ok"
    if status == "bald ablaufend":
        return "warn"
    return "aus"


def _mitarbeiter_tabelle(rows: list[dict]) -> str:
    kacheln = "".join(
        f'<tr data-suche="{_esc(f"{r["vorname"]} {r["nachname"]} {r.get("position") or ""} {r.get("abteilung") or ""}").lower()}">'
        f'<td>{_esc(r["nachname"])}</td><td>{_esc(r["vorname"])}</td>'
        f'<td>{_esc(r.get("personalnummer") or "")}</td>'
        f'<td>{_esc(r.get("funktion") or "")}</td>'
        f'<td>{_esc(r.get("position") or "")}</td>'
        f'<td>{_esc(r.get("abteilung") or "")}</td>'
        f'<td>{_badge(r.get("status") or "", _status_art(r.get("status")))}</td>'
        f'<td>{_esc(r.get("eintrittsdatum") or "")}</td></tr>\n'
        for r in rows
    )
    return f"""
<input type="text" class="suche" data-ziel="tab-mitarbeiter" placeholder="Suche nach Name, Position, Abteilung …">
<table class="tabelle">
<thead><tr><th>Nachname</th><th>Vorname</th><th>Personalnr.</th><th>Funktion</th>
<th>Position</th><th>Abteilung</th><th>Status</th><th>Eintritt</th></tr></thead>
<tbody>{kacheln or '<tr><td colspan="8">Keine Mitarbeiter gefunden.</td></tr>'}</tbody>
</table>"""


def _fahrzeuge_tabelle(rows: list[dict]) -> str:
    zeilen = "".join(
        f'<tr><td>{_esc(f["kennzeichen"])}</td><td>{_esc(f.get("typ") or "")}</td>'
        f'<td>{_esc(f.get("marke") or "")} {_esc(f.get("modell") or "")}</td>'
        f'<td>{_esc(f.get("baujahr") or "")}</td><td>{_esc(f.get("tuev_datum") or "")}</td>'
        f'<td>{_badge(f["status"], _status_art(f["status"]))}</td>'
        f'<td>{_esc(f.get("status_grund") or "")}</td></tr>\n'
        for f in rows
    )
    return f"""
<table class="tabelle">
<thead><tr><th>Kennzeichen</th><th>Typ</th><th>Marke / Modell</th><th>Baujahr</th>
<th>TÜV</th><th>Status</th><th>Grund</th></tr></thead>
<tbody>{zeilen or '<tr><td colspan="7">Keine Fahrzeuge gefunden.</td></tr>'}</tbody>
</table>"""


def _schulungen_tabelle(rows: list[dict]) -> str:
    zeilen = "".join(
        f'<tr data-status="{_esc(e["anzeige_status"])}">'
        f'<td>{_esc(e["mitarbeiter_name"])}</td><td>{_esc(e["schulungstyp"])}</td>'
        f'<td>{_esc(e.get("datum_absolviert") or "")}</td>'
        f'<td>{_esc(e.get("gueltig_bis") or "")}</td>'
        f'<td>{_badge(e["anzeige_status"], _status_art(e["anzeige_status"]))}</td></tr>\n'
        for e in rows
    )
    return f"""
<div class="filter-leiste">
<a class="filter-chip aktiv" data-filter="alle" href="#">Alle</a>
<a class="filter-chip" data-filter="gültig" href="#">Gültig</a>
<a class="filter-chip" data-filter="bald ablaufend" href="#">Bald ablaufend</a>
<a class="filter-chip" data-filter="abgelaufen" href="#">Abgelaufen</a>
</div>
<table class="tabelle" id="tabelle-schulungen">
<thead><tr><th>Mitarbeiter</th><th>Schulungsart</th><th>Absolviert</th>
<th>Gültig bis</th><th>Status</th></tr></thead>
<tbody>{zeilen or '<tr><td colspan="5">Keine Schulungseinträge gefunden.</td></tr>'}</tbody>
</table>"""


_CSS = """
:root { --blau:#0a6ed1; --blau-hell:#eef4fa; --text:#32363a; --rand:#d9d9d9;
        --ok:#107e3e; --warn:#e9730c; --error:#bb0000; --sidebar:#354a5e; }
* { box-sizing: border-box; }
body { margin:0; font-family:"Segoe UI",Arial,sans-serif; color:var(--text); background:var(--blau-hell); }
header.topbar { display:flex; align-items:center; gap:24px; background:var(--sidebar); color:#fff; padding:12px 24px; }
header.topbar .titel { font-weight:600; font-size:1.1rem; }
.tabs { display:flex; gap:8px; flex:1; }
.tab-btn { background:none; border:none; color:#dfe6ee; padding:8px 14px; border-radius:4px; cursor:pointer; font-size:0.95rem; }
.tab-btn:hover { background:rgba(255,255,255,.15); color:#fff; }
.tab-btn.aktiv { background:var(--blau); color:#fff; }
main.inhalt { padding:24px; max-width:1100px; margin:0 auto; }
.tab-inhalt { display:none; }
.tab-inhalt.aktiv { display:block; }
h1 { font-size:1.4rem; color:var(--sidebar); margin-bottom:16px; }
.kacheln { display:flex; gap:16px; flex-wrap:wrap; }
.kachel { background:#fff; border:1px solid var(--rand); border-left:4px solid var(--blau); border-radius:6px; padding:16px 20px; min-width:220px; }
.kachel-warn { border-left-color:var(--warn); }
.kachel-error { border-left-color:var(--error); }
.kachel-zahl { font-size:2rem; font-weight:700; color:var(--sidebar); }
.kachel-label { color:#666; margin-top:4px; }
.tabelle { width:100%; border-collapse:collapse; background:#fff; border:1px solid var(--rand); }
.tabelle th, .tabelle td { text-align:left; padding:8px 12px; border-bottom:1px solid var(--rand); font-size:0.92rem; }
.tabelle th { background:var(--blau-hell); color:var(--sidebar); }
.tabelle tr:hover td { background:#f5f9fd; }
.badge { display:inline-block; padding:2px 10px; border-radius:12px; font-size:0.82rem; color:#fff; }
.badge-ok { background:var(--ok); }
.badge-warn { background:var(--warn); }
.badge-aus { background:var(--error); }
.suche { padding:8px 10px; border:1px solid var(--rand); border-radius:4px; min-width:280px; margin-bottom:16px; }
.filter-leiste { display:flex; gap:8px; margin-bottom:16px; }
.filter-chip { padding:6px 14px; border-radius:16px; border:1px solid var(--rand); background:#fff; color:var(--text); text-decoration:none; font-size:0.9rem; }
.filter-chip.aktiv { background:var(--blau); color:#fff; border-color:var(--blau); }
.footer { text-align:center; color:#888; font-size:0.82rem; padding:16px; }
"""

_JS = """
function zeigeTab(name) {
  document.querySelectorAll('.tab-inhalt').forEach(function(el){ el.classList.remove('aktiv'); });
  document.querySelectorAll('.tab-btn').forEach(function(el){ el.classList.remove('aktiv'); });
  document.getElementById('tab-' + name).classList.add('aktiv');
  document.getElementById('btn-' + name).classList.add('aktiv');
}
document.querySelectorAll('.tab-btn').forEach(function(btn){
  btn.addEventListener('click', function(){ zeigeTab(btn.dataset.tab); });
});
document.querySelectorAll('.suche').forEach(function(feld){
  feld.addEventListener('input', function(){
    var q = feld.value.trim().toLowerCase();
    document.querySelectorAll('#' + feld.dataset.ziel + ' tbody tr').forEach(function(tr){
      tr.style.display = (!q || (tr.dataset.suche || '').indexOf(q) !== -1) ? '' : 'none';
    });
  });
});
document.querySelectorAll('.filter-chip').forEach(function(chip){
  chip.addEventListener('click', function(ev){
    ev.preventDefault();
    document.querySelectorAll('.filter-chip').forEach(function(c){ c.classList.remove('aktiv'); });
    chip.classList.add('aktiv');
    var f = chip.dataset.filter;
    document.querySelectorAll('#tabelle-schulungen tbody tr').forEach(function(tr){
      tr.style.display = (f === 'alle' || tr.dataset.status === f) ? '' : 'none';
    });
  });
});
"""


def regenerieren() -> str:
    """Liest die lokalen DBs und schreibt Daten/Webnesk/uebersicht.html neu.
    Gibt den Pfad der geschriebenen Datei zurück."""
    mitarbeiter = _lese_mitarbeiter()
    fahrzeuge = _lese_fahrzeuge()
    schulungen = _lese_schulungen()

    mitarbeiter_aktiv = sum(1 for m in mitarbeiter if m.get("status") == "aktiv")
    fahrzeuge_fahrbereit = sum(1 for f in fahrzeuge if f["status"] == "fahrbereit")
    bald_ablaufend = sum(1 for e in schulungen if e["anzeige_status"] == "bald ablaufend")
    abgelaufen = sum(1 for e in schulungen if e["anzeige_status"] == "abgelaufen")

    aktualisiert = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    html = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<title>WebNesk – Übersicht</title>
<style>{_CSS}</style>
</head>
<body>
<header class="topbar">
  <div class="titel">WebNesk – DRK Flughafen Köln</div>
  <div class="tabs">
    <button class="tab-btn aktiv" id="btn-dashboard" data-tab="dashboard">Dashboard</button>
    <button class="tab-btn" id="btn-mitarbeiter" data-tab="mitarbeiter">Mitarbeiter</button>
    <button class="tab-btn" id="btn-fahrzeuge" data-tab="fahrzeuge">Fahrzeuge</button>
    <button class="tab-btn" id="btn-schulungen" data-tab="schulungen">Schulungen</button>
  </div>
</header>
<main class="inhalt">
  <div class="tab-inhalt aktiv" id="tab-dashboard">
    <h1>Dashboard</h1>
    <div class="kacheln">
      <div class="kachel"><div class="kachel-zahl">{mitarbeiter_aktiv}</div><div class="kachel-label">Aktive Mitarbeiter</div></div>
      <div class="kachel"><div class="kachel-zahl">{fahrzeuge_fahrbereit} / {len(fahrzeuge)}</div><div class="kachel-label">Fahrzeuge fahrbereit</div></div>
      <div class="kachel kachel-warn"><div class="kachel-zahl">{bald_ablaufend}</div><div class="kachel-label">Schulungen bald ablaufend (60 Tage)</div></div>
      <div class="kachel kachel-error"><div class="kachel-zahl">{abgelaufen}</div><div class="kachel-label">Schulungen abgelaufen</div></div>
    </div>
  </div>
  <div class="tab-inhalt" id="tab-mitarbeiter">
    <h1>Mitarbeiter</h1>
    {_mitarbeiter_tabelle(mitarbeiter)}
  </div>
  <div class="tab-inhalt" id="tab-fahrzeuge">
    <h1>Fahrzeuge</h1>
    {_fahrzeuge_tabelle(fahrzeuge)}
  </div>
  <div class="tab-inhalt" id="tab-schulungen">
    <h1>Schulungen</h1>
    {_schulungen_tabelle(schulungen)}
  </div>
</main>
<footer class="footer">Stand: {aktualisiert} Uhr &middot; wird automatisch bei jeder Änderung in Nesk3 neu erzeugt</footer>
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
