"""
Verspätungs-Datenbank
Protokollierung von Meldungen über unpünktlichen Dienstantritt.
"""
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from typing import Iterator
from config import BASE_DIR as _BASE_DIR

_DB_PFAD = Path(_BASE_DIR) / "database SQL" / "verspaetungen.db"

# Ablageort für angehängte Screenshots zu einzelnen Vorfällen
SCREENSHOT_DIR = Path(_BASE_DIR) / "Daten" / "Spät" / "Screenshots"

# Ablageort für allgemeine, an einen Mitarbeiter (statt an einen einzelnen Vorfall) angehängte Screenshots
MITARBEITER_SCREENSHOT_DIR = Path(_BASE_DIR) / "Daten" / "Spät" / "Screenshots_Mitarbeiter"


# verspaetungen.db liegt in einem OneDrive-synchronisierten Ordner. Der frühere
# WAL-Modus erzeugt zusätzliche "-wal"/"-shm"-Dateien, und die Verbindung wurde
# über "with _connect() as conn:" nie explizit geschlossen (der Context-Manager
# von sqlite3.Connection committet nur, schließt aber nicht) – das konnte dazu
# führen, dass OneDrive die Datei sperrt/synchronisiert, während die App kurz
# danach erneut eine Verbindung öffnen wollte (spürbar als kurzes "Einfrieren"
# der Oberfläche, z. B. beim Wechsel zwischen den Verspätungs-Tabs). Daher wie
# bei schulungen.db: klassischer Rollback-Journal-Modus (DELETE) statt WAL,
# und die Verbindung wird nach jedem Zugriff garantiert wieder geschlossen.
@contextmanager
def _connect() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(_DB_PFAD, timeout=5)
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute("PRAGMA synchronous  = FULL")
        conn.execute("PRAGMA busy_timeout  = 5000")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _push(table: str, row_id: int) -> None:
    try:
        from database.turso_sync import push_row
        conn = sqlite3.connect(_DB_PFAD, timeout=5)
        conn.row_factory = sqlite3.Row
        row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
        conn.close()
        if row:
            push_row(str(_DB_PFAD), table, dict(row))
    except Exception:
        pass


def _init_db():
    _DB_PFAD.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS verspaetungen (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            erstellt_am      TEXT NOT NULL,
            mitarbeiter      TEXT NOT NULL,
            datum            TEXT NOT NULL,          -- dd.MM.yyyy
            dienst           TEXT NOT NULL,          -- T | T10 | N | N10
            dienstbeginn     TEXT NOT NULL,          -- HH:MM
            dienstantritt    TEXT NOT NULL,          -- HH:MM
            verspaetung_min  INTEGER,
            begruendung      TEXT,
            aufgenommen_von  TEXT,
            dokument_pfad    TEXT
        )
        """)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS verspaetungen_screenshots (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            verspaetung_id   INTEGER NOT NULL,
            dateipfad        TEXT NOT NULL,
            erstellt_am      TEXT NOT NULL
        )
        """)
        conn.execute("""
        CREATE TABLE IF NOT EXISTS mitarbeiter_screenshots (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            mitarbeiter      TEXT NOT NULL,
            dateipfad        TEXT NOT NULL,
            erstellt_am      TEXT NOT NULL
        )
        """)
        conn.commit()


def verspaetung_speichern(daten: dict) -> int:
    """Neuen Eintrag speichern, gibt die neue ID zurück."""
    _init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO verspaetungen
              (erstellt_am, mitarbeiter, datum, dienst, dienstbeginn, dienstantritt,
               verspaetung_min, begruendung, aufgenommen_von, dokument_pfad)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                now,
                daten.get("mitarbeiter", ""),
                daten.get("datum", ""),
                daten.get("dienst", ""),
                daten.get("dienstbeginn", ""),
                daten.get("dienstantritt", ""),
                daten.get("verspaetung_min"),
                daten.get("begruendung", ""),
                daten.get("aufgenommen_von", ""),
                daten.get("dokument_pfad", ""),
            ),
        )
        conn.commit()
        new_id = cur.lastrowid
    _push("verspaetungen", new_id)
    return new_id


def verspaetung_aktualisieren(entry_id: int, daten: dict):
    """Bestehenden Eintrag aktualisieren."""
    _init_db()
    with _connect() as conn:
        conn.execute(
            """
            UPDATE verspaetungen
               SET mitarbeiter=?, datum=?, dienst=?, dienstbeginn=?, dienstantritt=?,
                   verspaetung_min=?, begruendung=?, aufgenommen_von=?, dokument_pfad=?
             WHERE id=?
            """,
            (
                daten.get("mitarbeiter", ""),
                daten.get("datum", ""),
                daten.get("dienst", ""),
                daten.get("dienstbeginn", ""),
                daten.get("dienstantritt", ""),
                daten.get("verspaetung_min"),
                daten.get("begruendung", ""),
                daten.get("aufgenommen_von", ""),
                daten.get("dokument_pfad", ""),
                entry_id,
            ),
        )
        conn.commit()
    _push("verspaetungen", entry_id)


def verspaetung_loeschen(entry_id: int):
    """Eintrag aus der Datenbank löschen."""
    _init_db()
    with _connect() as conn:
        conn.execute("DELETE FROM verspaetungen WHERE id=?", (entry_id,))
        conn.commit()
    try:
        from database.turso_sync import push_delete
        push_delete(str(_DB_PFAD), "verspaetungen", entry_id)
    except Exception:
        pass
    try:
        from functions.webnesk_export import trigger_regenerierung
        trigger_regenerierung()
    except Exception:
        pass


def lade_verspaetungen(
    monat: int | None = None,
    jahr: int | None = None,
    suchtext: str | None = None,
) -> list[dict]:
    """Einträge laden; optionale Filterung nach Monat/Jahr/Suchtext."""
    _init_db()
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        q = "SELECT * FROM verspaetungen WHERE 1=1"
        params: list = []
        if monat:
            q += " AND substr(datum, 4, 2) = ?"
            params.append(f"{monat:02d}")
        if jahr:
            q += " AND substr(datum, 7, 4) = ?"
            params.append(str(jahr))
        if suchtext:
            q += " AND (mitarbeiter LIKE ? OR begruendung LIKE ? OR aufgenommen_von LIKE ?)"
            params += [f"%{suchtext}%"] * 3
        q += " ORDER BY datum DESC, erstellt_am DESC"
        rows = conn.execute(q, params).fetchall()
        return [dict(r) for r in rows]


def lade_verspaetungen_fuer_datum(datum_yyyymmdd: str) -> list[dict]:
    """Alle Verspätungen für einen bestimmten Tag zurückgeben (Format: yyyy-MM-dd)."""
    _init_db()
    try:
        teile = datum_yyyymmdd.split("-")
        datum_filter = f"{teile[2]}.{teile[1]}.{teile[0]}"
    except Exception:
        return []
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM verspaetungen WHERE datum = ? ORDER BY erstellt_am DESC",
            (datum_filter,)
        ).fetchall()
        return [dict(r) for r in rows]


def lade_verspaetungen_letzter_zeitraum(tage: int = 7) -> list[dict]:
    """Alle Verspätungen der letzten N Tage zurückgeben, neueste zuerst."""
    _init_db()
    from datetime import date, timedelta
    result: list[dict] = []
    seen_ids: set[int] = set()
    for i in range(tage):
        d = date.today() - timedelta(days=i)
        datum_filter = d.strftime("%d.%m.%Y")
        with _connect() as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM verspaetungen WHERE datum = ? ORDER BY erstellt_am DESC",
                (datum_filter,),
            ).fetchall()
            for row in rows:
                row_dict = dict(row)
                if row_dict["id"] not in seen_ids:
                    seen_ids.add(row_dict["id"])
                    result.append(row_dict)
    return result


def verfuegbare_jahre() -> list[int]:
    """Liste aller Jahre mit Einträgen zurückgeben."""
    _init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT DISTINCT CAST(substr(datum, 7, 4) AS INTEGER) AS j "
            "FROM verspaetungen WHERE length(datum) = 10 ORDER BY j DESC"
        ).fetchall()
        return [r[0] for r in rows if r[0]]


# ══════════════════════════════════════════════════════════════════════════════
#  Screenshots je Vorfall (verspaetungen_screenshots)
# ══════════════════════════════════════════════════════════════════════════════

def screenshot_pfad_fuer(verspaetung_id: int, erweiterung: str = ".png") -> Path:
    """Erzeugt einen neuen, eindeutigen Ziel-Dateipfad für einen Screenshot."""
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    if not erweiterung.startswith("."):
        erweiterung = "." + erweiterung
    ts = datetime.now().strftime("%Y%m%d_%H%M%S%f")
    return SCREENSHOT_DIR / f"vorfall_{verspaetung_id}_{ts}{erweiterung}"


def screenshot_registrieren(verspaetung_id: int, dateipfad: str) -> int:
    """Trägt einen bereits auf der Festplatte liegenden Screenshot in die DB ein."""
    _init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO verspaetungen_screenshots (verspaetung_id, dateipfad, erstellt_am) "
            "VALUES (?, ?, ?)",
            (verspaetung_id, str(dateipfad), now),
        )
        conn.commit()
        new_id = cur.lastrowid
    _push("verspaetungen_screenshots", new_id)
    return new_id


def screenshots_laden(verspaetung_id: int) -> list[dict]:
    """Alle Screenshots zu einem Vorfall zurückgeben (neueste zuerst)."""
    _init_db()
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM verspaetungen_screenshots "
            "WHERE verspaetung_id = ? ORDER BY erstellt_am DESC",
            (verspaetung_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def screenshot_anzahl_fuer_ids(verspaetung_ids: list[int]) -> dict[int, int]:
    """Anzahl Screenshots je Vorfall-ID in EINER Abfrage (statt einer Verbindung
    je Vorfall) – wichtig für Listen mit vielen Einträgen (Statistik-Tab)."""
    ids = [i for i in dict.fromkeys(verspaetung_ids) if i is not None]
    if not ids:
        return {}
    _init_db()
    with _connect() as conn:
        platzhalter = ",".join("?" * len(ids))
        rows = conn.execute(
            f"SELECT verspaetung_id, COUNT(*) FROM verspaetungen_screenshots "
            f"WHERE verspaetung_id IN ({platzhalter}) GROUP BY verspaetung_id",
            ids,
        ).fetchall()
        return {r[0]: r[1] for r in rows}


def screenshot_loeschen(screenshot_id: int) -> None:
    """Screenshot-Eintrag (und die zugehörige Datei) löschen."""
    _init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT dateipfad FROM verspaetungen_screenshots WHERE id = ?",
            (screenshot_id,),
        ).fetchone()
        conn.execute("DELETE FROM verspaetungen_screenshots WHERE id = ?", (screenshot_id,))
        conn.commit()
    if row:
        try:
            Path(row[0]).unlink(missing_ok=True)
        except Exception:
            pass
    try:
        from database.turso_sync import push_delete
        push_delete(str(_DB_PFAD), "verspaetungen_screenshots", screenshot_id)
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  Screenshots je Mitarbeiter (mitarbeiter_screenshots) – unabhängig von einem
#  einzelnen Vorfall, z. B. für allgemeine Notizen/Belege zu einem Mitarbeiter
# ══════════════════════════════════════════════════════════════════════════════

def mitarbeiter_screenshot_pfad_fuer(mitarbeiter: str, erweiterung: str = ".png") -> Path:
    """Erzeugt einen neuen, eindeutigen Ziel-Dateipfad für einen Mitarbeiter-Screenshot."""
    MITARBEITER_SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    if not erweiterung.startswith("."):
        erweiterung = "." + erweiterung
    name_slug = "".join(c if c.isalnum() else "_" for c in mitarbeiter).strip("_") or "unbekannt"
    ts = datetime.now().strftime("%Y%m%d_%H%M%S%f")
    return MITARBEITER_SCREENSHOT_DIR / f"{name_slug}_{ts}{erweiterung}"


def mitarbeiter_screenshot_registrieren(mitarbeiter: str, dateipfad: str) -> int:
    """Trägt einen bereits auf der Festplatte liegenden Screenshot für einen Mitarbeiter in die DB ein."""
    _init_db()
    now = datetime.now().isoformat(timespec="seconds")
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO mitarbeiter_screenshots (mitarbeiter, dateipfad, erstellt_am) "
            "VALUES (?, ?, ?)",
            (mitarbeiter, str(dateipfad), now),
        )
        conn.commit()
        new_id = cur.lastrowid
    _push("mitarbeiter_screenshots", new_id)
    return new_id


def mitarbeiter_screenshots_laden(mitarbeiter: str) -> list[dict]:
    """Alle Screenshots zu einem Mitarbeiter zurückgeben (neueste zuerst)."""
    _init_db()
    with _connect() as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM mitarbeiter_screenshots "
            "WHERE mitarbeiter = ? ORDER BY erstellt_am DESC",
            (mitarbeiter,),
        ).fetchall()
        return [dict(r) for r in rows]


def mitarbeiter_screenshot_anzahl_alle() -> dict[str, int]:
    """Anzahl Screenshots je Mitarbeiter in EINER Abfrage (statt einer Verbindung
    je Mitarbeiter) – wichtig für die Statistik-Tabelle mit vielen Mitarbeitern."""
    _init_db()
    with _connect() as conn:
        rows = conn.execute(
            "SELECT mitarbeiter, COUNT(*) FROM mitarbeiter_screenshots GROUP BY mitarbeiter"
        ).fetchall()
        return {r[0]: r[1] for r in rows}


def mitarbeiter_screenshot_loeschen(screenshot_id: int) -> None:
    """Mitarbeiter-Screenshot-Eintrag (und die zugehörige Datei) löschen."""
    _init_db()
    with _connect() as conn:
        row = conn.execute(
            "SELECT dateipfad FROM mitarbeiter_screenshots WHERE id = ?",
            (screenshot_id,),
        ).fetchone()
        conn.execute("DELETE FROM mitarbeiter_screenshots WHERE id = ?", (screenshot_id,))
        conn.commit()
    if row:
        try:
            Path(row[0]).unlink(missing_ok=True)
        except Exception:
            pass
    try:
        from database.turso_sync import push_delete
        push_delete(str(_DB_PFAD), "mitarbeiter_screenshots", screenshot_id)
    except Exception:
        pass
