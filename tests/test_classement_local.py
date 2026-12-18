"""Tests du classement sans IA des phrases dictées (route /transcribe).
Aucun appel réseau : l'insertion en base est remplacée par une fonction locale.

Lancer : python -m pytest -q   (depuis la racine du dépôt)
"""
import os
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
os.environ.setdefault("SUPABASE_URL", "https://exemple.supabase.co")
os.environ.setdefault("SUPABASE_KEY", "cle-de-test")
os.environ["API_SECRET"] = "secret-de-test"

import api.index as matnot  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


def test_plus_aucune_dependance_a_l_api_anthropic():
    source = (RACINE / "api" / "index.py").read_text(encoding="utf-8")
    assert "anthropic" not in source.lower()
    assert "anthropic" not in (RACINE / "requirements.txt").read_text(encoding="utf-8").lower()


def test_note_simple():
    c = matnot._classify_locally("Appeler la banque")
    assert c["category"] == "note"
    assert c["text"] == "Appeler la banque"
    assert c["date"] is None


def test_note_avec_date_sans_heure():
    c = matnot._classify_locally("appeler la banque demain")
    assert c["category"] == "note"
    assert c["date"] == "demain"


def test_rendez_vous_quand_date_et_heure():
    c = matnot._classify_locally("dentiste jeudi à 17h30")
    assert c["category"] == "rendez-vous"
    assert c["date"] == "jeudi"
    assert c["heure"] == "17h30"


def test_liste_de_courses():
    c = matnot._classify_locally("courses : pain, nutella et œufs")
    assert c["category"] == "liste"
    assert c["title"] == "Courses"
    assert c["items"] == ["Pain", "Nutella", "Œufs"]


def test_liste_generique():
    c = matnot._classify_locally("liste de choses à faire: réviser RTOS; ranger le bureau")
    assert c["category"] == "liste"
    assert c["title"] == "Choses à faire"
    assert c["items"] == ["Réviser RTOS", "Ranger le bureau"]


def test_titre_precise_avant_les_deux_points():
    c = matnot._classify_locally("Les courses de demain : pain et beurre")
    assert c["title"] == "Courses — demain"
    assert c["items"] == ["Pain", "Beurre"]
    assert matnot._classify_locally("la liste des courses: lait")["title"] == "Courses"


def test_mot_liste_vide_devient_une_note():
    c = matnot._classify_locally("liste")
    assert c["category"] == "note"


def test_route_transcribe_cree_sans_appel_externe(monkeypatch):
    inserees = []

    def fausse_insertion(row):
        inserees.append(row)
        return {**row, "id": "id-test"}

    monkeypatch.setattr(matnot, "_insert_item_row", fausse_insertion)
    client = TestClient(matnot.app)
    reponse = client.post(
        "/transcribe",
        json={"text": "courses: lait, pain"},
        headers={"X-API-Key": "secret-de-test"},
    )
    assert reponse.status_code == 201, reponse.text
    assert inserees[0]["category"] == "liste"
    assert [e["text"] for e in inserees[0]["content"]] == ["Lait", "Pain"]
