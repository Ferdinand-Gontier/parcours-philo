#!/usr/bin/env python3
"""Résume ce qui a changé dans les exercices entre deux versions de la page.

  python3 outils/changements.py ancien.html nouveau.html

Sans argument : compare docs/index.html (dernière publication enregistrée dans git)
avec index.html.
Les étapes sont comparées par identifiant, les questions par leur énoncé.
"""
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
OPEN = 'id="exercices">'


def bloc(html):
    i = html.index(OPEN) + len(OPEN)
    return html[i:html.index("</script>", i)]


def lire(texte):
    """Renvoie {id_etape: {"titre", "niveau", "questions": {enonce: lignes}, "entete": lignes}}."""
    etapes, niveau, etape, q = {}, None, None, None
    for ligne in bloc(texte).split("\n"):
        ligne = ligne.strip()
        if not ligne:
            continue
        if ligne.startswith("## "):
            tete = ligne[3:].split("|")[0].strip()
            sid = tete[1:tete.index("]")] if tete.startswith("[") else tete
            titre = tete[tete.index("]") + 1:].strip() if tete.startswith("[") else tete
            etape = etapes[f"{niveau}/{sid}"] = {"titre": titre, "niveau": niveau,
                                                 "ligne": ligne, "entete": [], "questions": {}}
            q = None
        elif ligne.startswith("# "):
            tete = ligne[2:].split("|")[0]
            niveau = tete[tete.index("[") + 1:tete.index("]")] if "[" in tete else tete.strip()
            etape = q = None
        elif etape is None:
            continue
        elif ligne.startswith("?") and not ligne.startswith("??"):
            q = ligne
            etape["questions"][q] = [ligne]
        elif q:
            etape["questions"][q].append(ligne)
        else:
            etape["entete"].append(ligne)
    return etapes


def court(s, n=90):
    s = s.lstrip("?").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def comparer(a, b):
    lignes = []
    for k in b:
        if k not in a:
            lignes.append(f"+ Étape ajoutée : {k} « {b[k]['titre']} » ({len(b[k]['questions'])} questions)")
    for k in a:
        if k not in b:
            lignes.append(f"- Étape supprimée : {k} « {a[k]['titre']} »")
    for k in b:
        if k not in a:
            continue
        ea, eb, det = a[k], b[k], []
        if ea["ligne"] != eb["ligne"]:
            det.append(f"    titre ou sous-titre modifié : {eb['ligne']}")
        if ea["entete"] != eb["entete"]:
            det.append("    texte, conseil ou passage d'ouverture modifié")
        qa, qb = ea["questions"], eb["questions"]
        for q in qb:
            if q not in qa:
                det.append(f"    + question ajoutée : {court(q)}")
            elif qa[q] != qb[q]:
                det.append(f"    ~ question modifiée : {court(q)}")
        for q in qa:
            if q not in qb:
                det.append(f"    - question supprimée : {court(q)}")
        if [q for q in qa if q in qb] != [q for q in qb if q in qa]:
            det.append("    ordre des questions modifié")
        if det:
            lignes.append(f"~ Étape {k} « {eb['titre']} » :")
            lignes += det
    if list(k for k in a if k in b) != list(k for k in b if k in a):
        lignes.append("~ Ordre des étapes modifié")
    return lignes


def main():
    if len(sys.argv) == 3:
        ancien = Path(sys.argv[1]).read_text(encoding="utf-8")
        nouveau = Path(sys.argv[2]).read_text(encoding="utf-8")
    else:
        ancien = subprocess.run(["git", "show", "HEAD:docs/index.html"], cwd=RACINE,
                                capture_output=True, text=True, check=True).stdout
        nouveau = (RACINE / "index.html").read_text(encoding="utf-8")
    lignes = comparer(lire(ancien), lire(nouveau))
    print("\n".join(lignes) if lignes else "Aucun changement dans les exercices.")


if __name__ == "__main__":
    main()
