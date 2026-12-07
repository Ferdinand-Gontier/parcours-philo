#!/usr/bin/env python3
"""Vérifie le parcours dans un vrai navigateur (Playwright).

  .venv/bin/python outils/verifier.py index.html              # toutes les étapes
  .venv/bin/python outils/verifier.py docs/index.html --une   # une étape par niveau
  .venv/bin/python outils/verifier.py https://.../ --une --telephone

Contrôles :
  - aucune erreur JavaScript dans la page ;
  - buildDocument(published()) redonne exactement le fichier (index.html seulement) ;
  - le test de positionnement tire 12 questions ;
  - chaque étape testée se fait jusqu'au bout, avec toutes les réponses justes ;
  - en ligne : l'icône et le manifest sont servis.
"""
import json
import sys
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import sync_playwright

DIT = ["dit", "nedit", "contraire"]
ERREURS = []


def ouvrir(browser, url, telephone, pw):
    opts = dict(pw.devices["iPhone 13"]) if telephone else {}
    ctx = browser.new_context(**opts)
    # Ordre des réponses = ordre du fichier, pour connaître la bonne réponse
    ctx.add_init_script("Math.random = () => 0.9999;")
    page = ctx.new_page()
    page.on("pageerror", lambda e: ERREURS.append(f"erreur de page : {e}"))
    page.on("console", lambda m: m.type == "error" and ERREURS.append(f"console : {m.text}"))
    page.goto(url, wait_until="load")
    page.wait_for_selector("#app h1")
    return ctx, page


def suivant(page):
    page.locator("#next").last.click()


def repondre(page, q):
    t = q["type"]
    if t == "qcm":
        ok = next(j for j, o in enumerate(q["options"]) if o["ok"])
        page.locator("#app .opts").first.locator(".opt").nth(ok).click()
        if q.get("follow"):
            fok = next(j for j, o in enumerate(q["follow"]["options"]) if o["ok"])
            page.locator("#fopts .opt").nth(fok).click()
    elif t == "dit":
        page.locator(".opt").nth(DIT.index(q["answer"])).click()
    elif t == "juge":
        page.locator(".opt").nth(q["labels"].index(q["answer"])).click()
    elif t == "tap":
        page.locator('.tk[data-t="1"]').first.click()
    elif t == "tapall":
        vus = set()
        for b in page.locator('.tk[data-t="1"]').all():
            g = b.get_attribute("data-g")
            if g not in vus:
                vus.add(g)
                b.click()
        page.click("#check")
    elif t == "ordre":
        pool = [it["rank"] for it in q["items"]]
        while pool:
            i = pool.index(min(pool))
            page.locator("#pool .opt").nth(i).click()
            pool.pop(i)
        page.click("#check")
    elif t == "ecris":
        page.fill("#mine", "Ceci est une réponse écrite pour le test automatique.")
        page.click("#written")
    suivant(page)


def faire_etape(page, levels, li, si):
    lvl, st = levels[li], levels[li]["steps"][si]
    page.evaluate("window.__parcours.endPreview()")  # retour à l'accueil
    page.click(f'button.lvl[data-lvl="{lvl["n"]}"]')
    page.click(f'button.step[data-i="{si}"]')
    if st.get("full"):
        page.click("#read")
    for k, q in enumerate(st["questions"]):
        tete = page.locator(".qhead .small").inner_text()
        attendu = f"{k + 1} sur {len(st['questions'])}"
        if tete != attendu:
            raise AssertionError(f"{lvl['id']}/{st['id']} : « {tete} » au lieu de « {attendu} »")
        repondre(page, q)
    score = page.locator(".score").inner_text()
    total = sum(1 for q in st["questions"] if q["scored"])
    titre = page.locator("#app h2").inner_text()
    ok = score == f"{total}/{total}" and titre == "Étape réussie"
    print(f"  {'ok ' if ok else 'ÉCHEC'} niveau {lvl['n']} · {st['id']} : {score} ({titre})")
    if not ok:
        ERREURS.append(f"étape {lvl['id']}/{st['id']} : {score}, {titre}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    cible, une, telephone = args[0], "--une" in sys.argv, "--telephone" in sys.argv
    en_ligne = cible.startswith("http")
    url = cible if en_ligne else Path(cible).resolve().as_uri()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx, page = ouvrir(browser, url, telephone, pw)
        print(f"Page : {url}{' (téléphone)' if telephone else ''}")
        print(f"  titre : {page.title()}")

        if not en_ligne and Path(cible).name == "index.html" and Path(cible).parent.name != "docs":
            fichier = Path(cible).read_text(encoding="utf-8")
            refait = page.evaluate("window.__parcours.buildDocument(window.__parcours.published())")
            if refait == fichier:
                print("  ok  buildDocument redonne exactement le fichier")
            else:
                ERREURS.append("buildDocument ne redonne pas exactement le fichier")

        if en_ligne:
            r = ctx.request
            for rel in ["manifest.webmanifest", "apple-touch-icon.png", "icon-192.png", "icon-512.png", ".nojekyll"]:
                rep = r.get(urljoin(url, rel))
                print(f"  {'ok ' if rep.ok else 'ÉCHEC'} {rel} : {rep.status} {rep.headers.get('content-type', '')}")
                if not rep.ok and rel != ".nojekyll":
                    ERREURS.append(f"{rel} non servi ({rep.status})")
            liens = page.evaluate("""[...document.querySelectorAll('link[rel=manifest],link[rel=apple-touch-icon],link[rel=icon],meta[name=apple-mobile-web-app-title]')]
                .map(e => e.outerHTML)""")
            print("  balises du <head> :", *liens, sep="\n    ")

        # Test de positionnement
        page.click("#place")
        tete = page.locator(".qhead .small").inner_text()
        n = tete.split(" sur ")[-1]
        print(f"  {'ok ' if n == '12' else 'ÉCHEC'} test de positionnement : {n} questions")
        if n != "12":
            ERREURS.append(f"test de positionnement : {n} questions au lieu de 12")

        levels = page.evaluate("window.__parcours.parse(window.__parcours.published())")
        print(f"  {len(levels)} niveaux, {sum(len(l['steps']) for l in levels)} étapes")
        for li, lvl in enumerate(levels):
            etapes = range(len(lvl["steps"]))
            if une:  # l'étape qui a le plus de types de questions différents
                etapes = [max(etapes, key=lambda i: len({q["type"] for q in lvl["steps"][i]["questions"]}))]
            for si in etapes:
                try:
                    faire_etape(page, levels, li, si)
                except Exception as e:
                    ERREURS.append(f"étape {lvl['id']}/{lvl['steps'][si]['id']} : {e}")
                    print(f"  ÉCHEC niveau {lvl['n']} · {lvl['steps'][si]['id']} : {e}")
        # Progression bien enregistrée sous la bonne clé
        cle = page.evaluate("Object.keys(localStorage)")
        print(f"  clés localStorage : {cle}")
        if "parcours-philo-v6" not in cle:
            ERREURS.append("clé parcours-philo-v6 absente")
        if telephone:
            page.evaluate("window.__parcours.endPreview()")
            page.screenshot(path=str(Path(__file__).resolve().parent.parent / ".verif-telephone.png"), full_page=False)
        browser.close()

    if ERREURS:
        print("\nPROBLÈMES :")
        for e in ERREURS:
            print("  -", e)
        sys.exit(1)
    print("\nTout est bon.")


if __name__ == "__main__":
    main()
