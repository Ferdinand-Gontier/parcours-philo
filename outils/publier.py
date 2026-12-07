#!/usr/bin/env python3
"""Prépare le site des élèves dans docs/ à partir d'index.html.

  python3 outils/publier.py

- copie index.html dans docs/index.html en ajoutant dans le <head> l'icône
  d'écran d'accueil, le manifest et le titre court pour iPhone ;
- écrit docs/manifest.webmanifest ;
- copie les icônes du dossier icone/ et crée docs/.nojekyll.

index.html lui-même n'est jamais modifié : il doit rester identique à l'artifact.
"""
import json
import shutil
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOURCE = RACINE / "index.html"
DOCS = RACINE / "docs"
ICONES = RACINE / "icone"

NOM = "Parcours de philosophie"
NOM_COURT = "Parcours philo"
COULEUR = "#1f5c58"
FOND = "#f6f2e9"

AJOUT = f"""<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/svg+xml" href="icon.svg">
<link rel="icon" type="image/png" sizes="192x192" href="icon-192.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="apple-mobile-web-app-title" content="{NOM_COURT}">
<meta name="mobile-web-app-capable" content="yes">
<meta name="theme-color" content="{COULEUR}">
"""

MANIFEST = {
    "name": NOM,
    "short_name": NOM_COURT,
    "lang": "fr",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "theme_color": COULEUR,
    "background_color": FOND,
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        {"src": "icon.svg", "sizes": "any", "type": "image/svg+xml"},
    ],
}


def main():
    html = SOURCE.read_text(encoding="utf-8")
    repere = "</title>\n"
    if html.count(repere) != 1:
        raise SystemExit("Erreur : impossible de trouver la balise <title> dans index.html.")
    if 'rel="manifest"' in html:
        raise SystemExit("Erreur : index.html contient déjà un manifest. Il doit rester identique à l'artifact.")
    i = html.index(repere) + len(repere)
    page = html[:i] + AJOUT + html[i:]

    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(page, encoding="utf-8")
    (DOCS / "manifest.webmanifest").write_text(
        json.dumps(MANIFEST, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for nom in ["apple-touch-icon.png", "icon-192.png", "icon-512.png", "icon.svg"]:
        shutil.copy2(ICONES / nom, DOCS / nom)
    (DOCS / ".nojekyll").write_text("", encoding="utf-8")

    for f in sorted(DOCS.iterdir()):
        print(f"  docs/{f.name} ({f.stat().st_size} octets)")
    print("docs/ est prêt.")


if __name__ == "__main__":
    main()
