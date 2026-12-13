"""Tests de l'agenda : lecture du flux des cours (.ics), dates dites en français,
page embarquée à jour. Aucun appel réseau ni à Supabase.

Lancer : python -m pytest -q   (depuis la racine du dépôt)
"""
import base64
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("SUPABASE_URL", "https://exemple.supabase.co")
os.environ.setdefault("SUPABASE_KEY", "cle-de-test")
os.environ["API_SECRET"] = "secret-de-test"

import api.index as matnot  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

PARIS = ZoneInfo("Europe/Paris")
LUNDI = datetime(2026, 12, 14, tzinfo=PARIS)
SEMAINE_SUIVANTE = datetime(2026, 12, 21, tzinfo=PARIS)

ICS = "\r\n".join([
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "BEGIN:VEVENT",
    "DTSTART:20261214T070000Z",            # 8 h à Paris (heure d'hiver)
    "DTEND:20261214T090000Z",
    "SUMMARY:Robotique mobile",
    "LOCATION:Amphi E+131\\, Templiers",
    "DESCRIPTION:Groupe 2\\nProf : M. X",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "DTSTART;TZID=Europe/Paris:20261215T140000",
    "DTEND;TZID=Europe/Paris:20261215T153000",
    "SUMMARY:Vision par ordinateur et apprentissage profond pour la robot",
    " ique",                                # ligne repliée (RFC 5545)
    "END:VEVENT",
    "BEGIN:VEVENT",
    "DTSTART;VALUE=DATE:20261218",
    "DTEND;VALUE=DATE:20261219",
    "SUMMARY:Journée projets",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "DTSTART;TZID=Europe/Paris:20261130T100000",
    "DTEND;TZID=Europe/Paris:20261130T120000",
    "RRULE:FREQ=WEEKLY;COUNT=6",
    "EXDATE;TZID=Europe/Paris:20261214T100000",
    "SUMMARY:ROS2 TP",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "DTSTART:20261216T080000Z",
    "DTEND:20261216T100000Z",
    "SUMMARY:Cours annulé",
    "STATUS:CANCELLED",
    "END:VEVENT",
    "BEGIN:VEVENT",
    "DTSTART:20261222T080000Z",
    "DTEND:20261222T100000Z",
    "SUMMARY:Semaine d'après",
    "END:VEVENT",
    "END:VCALENDAR",
])


def _cours():
    return matnot._parse_ics(ICS, LUNDI, SEMAINE_SUIVANTE)


def test_cours_de_la_semaine():
    titres = [c["titre"] for c in _cours()]
    assert "Robotique mobile" in titres
    assert "Vision par ordinateur et apprentissage profond pour la robotique" in titres
    assert "Journée projets" in titres
    assert "Cours annulé" not in titres          # STATUS:CANCELLED
    assert "Semaine d'après" not in titres       # hors période


def test_heures_et_texte():
    robo = next(c for c in _cours() if c["titre"] == "Robotique mobile")
    assert robo["debut"].startswith("2026-12-14T08:00:00+01:00")
    assert robo["fin"].startswith("2026-12-14T10:00:00+01:00")
    assert robo["lieu"] == "Amphi E+131, Templiers"
    assert robo["details"] == "Groupe 2\nProf : M. X"
    vision = next(c for c in _cours() if c["titre"].startswith("Vision"))
    assert vision["debut"].startswith("2026-12-15T14:00:00+01:00")


def test_journee_entiere():
    jour = next(c for c in _cours() if c["titre"] == "Journée projets")
    assert jour["journee"] is True


def test_repetition_hebdomadaire_et_exception():
    tp_semaine = [c for c in _cours() if c["titre"] == "ROS2 TP"]
    assert tp_semaine == []  # le 14/12 est exclu (EXDATE)
    tous = matnot._parse_ics(ICS, datetime(2026, 11, 1, tzinfo=PARIS), datetime(2027, 2, 1, tzinfo=PARIS))
    dates = [c["debut"][:10] for c in tous if c["titre"] == "ROS2 TP"]
    assert dates == ["2026-11-30", "2026-12-07", "2026-12-21", "2026-12-28", "2027-01-04"]


def test_route_cours_sans_configuration(monkeypatch):
    monkeypatch.setattr(matnot, "COURS_ICS_URL", "")
    client = TestClient(matnot.app)
    assert client.get("/cours?debut=2026-12-14").status_code == 401
    r = client.get("/cours?debut=2026-12-14", headers={"X-API-Key": "secret-de-test"})
    assert r.json() == {"configure": False, "cours": []}


def test_route_cours_avec_flux(monkeypatch):
    monkeypatch.setattr(matnot, "COURS_ICS_URL", "https://exemple/edt.ics")
    monkeypatch.setattr(matnot, "_lire_flux_cours", lambda: ICS)
    client = TestClient(matnot.app)
    r = client.get("/cours?debut=2026-12-14&jours=7", headers={"X-API-Key": "secret-de-test"})
    assert r.status_code == 200 and r.json()["configure"] is True
    assert len(r.json()["cours"]) == 3
    assert client.get("/cours?debut=14-12-2026", headers={"X-API-Key": "secret-de-test"}).status_code == 422


# --- Dates dites en français (rendez-vous) ----------------------------------------
@pytest.mark.parametrize("texte, attendu", [
    ("10h", (10, 0)), ("15h30", (15, 30)), ("17:45", (17, 45)), ("9 heures", (9, 0)),
    ("25h", None), ("midi et quart", None),
])
def test_heures_francaises(texte, attendu):
    assert matnot._parse_french_hour(texte) == attendu


@pytest.mark.parametrize("texte, attendu", [
    ("demain", "2026-12-15"), ("après demain", "2026-12-16"), ("après-demain", "2026-12-16"),
    ("lundi prochain", "2026-12-21"), ("vendredi", "2026-12-18"),
])
def test_dates_francaises(texte, attendu):
    resultat = matnot._resolve_french_calendar_date(texte, LUNDI)
    assert resultat is not None and resultat.strftime("%Y-%m-%d") == attendu


# --- La page embarquée correspond au fichier source -------------------------------
def test_page_embarquee_a_jour():
    source = (RACINE / "page" / "index.html").read_bytes()
    assert base64.b64decode(matnot.INDEX_HTML_B64) == source, (
        "page/index.html a changé : lancer python outils/embarquer_page.py"
    )
    assert b'data-filter="week"' in source
