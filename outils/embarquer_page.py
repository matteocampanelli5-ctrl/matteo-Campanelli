"""Recopie page/index.html dans api/index.py (constante INDEX_HTML_B64).

La page est embarquée dans le code Python pour être sûre d'être déployée sur
Vercel avec la fonction. On modifie page/index.html, puis on lance :

    python outils/embarquer_page.py

Un test (tests/test_page.py) échoue si on oublie.
"""
import base64
import re
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


def page_encodee() -> str:
    return base64.b64encode((RACINE / "page" / "index.html").read_bytes()).decode("ascii")


def main() -> None:
    api = RACINE / "api" / "index.py"
    code = api.read_bytes().decode("utf-8")
    nouveau, n = re.subn(r'^INDEX_HTML_B64 = "[^"]*"', f'INDEX_HTML_B64 = "{page_encodee()}"', code, count=1, flags=re.M)
    if n != 1:
        raise SystemExit("INDEX_HTML_B64 introuvable dans api/index.py")
    api.write_bytes(nouveau.encode("utf-8"))
    print("Page embarquée dans api/index.py")


if __name__ == "__main__":
    main()
