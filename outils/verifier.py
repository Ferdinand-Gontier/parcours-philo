#!/usr/bin/env python3
"""Vérifie le parcours dans un vrai navigateur (Playwright).

  .venv/bin/python outils/verifier.py index.html              # toutes les étapes
  .venv/bin/python outils/verifier.py docs/index.html --une   # une étape par niveau
  .venv/bin/python outils/verifier.py https://.../ --une --telephone

Contrôles :
  - aucune erreur JavaScript dans la page ;
  - buildDocument(published()) redonne exactement le fichier (index.html seulement) ;
  - le test de positionnement tire 12 questions, aucune des repères (niveaux 11 et plus) ;
  - la section des repères apparaît sur l'accueil ;
  - une étape quittée à la question 3 se reprend à la question 3 après rechargement ;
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


def repondre_au_hasard(page):
    """Répond n'importe quoi à la question affichée (on ne connaît pas encore la question)."""
    if page.locator("#mine").count():
        page.fill("#mine", "Ceci est une réponse écrite pour le test automatique.")
        page.click("#written")
    elif page.locator("#pool").count():
        while page.locator("#pool .opt").count():
            page.locator("#pool .opt").first.click()
        page.click("#check")
    elif page.locator(".tk").count():
        page.locator(".tk").first.click()
        if page.locator("#check").count():
            page.click("#check")
    else:
        page.locator(".opt").first.click()
        if page.locator("#fopts .opt").count():
            page.locator("#fopts .opt").first.click()


def etat(page):
    return page.evaluate("JSON.parse(localStorage.getItem('parcours-philo-v6') || '{}')")


def test_positionnement(page, levels):
    page.evaluate("window.__parcours.endPreview()")
    page.click("#place")
    if page.locator("#restart").count():
        page.click("#restart")
    tete = page.locator(".qhead .small").inner_text()
    n = tete.split(" sur ")[-1]
    print(f"  {'ok ' if n == '12' else 'ÉCHEC'} test de positionnement : {n} questions")
    if n != "12":
        ERREURS.append(f"test de positionnement : {n} questions au lieu de 12")
    # Après une réponse, la progression enregistrée donne le niveau de chacune des questions tirées
    repondre_au_hasard(page)
    locs = etat(page).get("progress", {}).get("p", {}).get("locs")
    if locs:
        niveaux = sorted({l[0] for l in locs})
        reperes = [l for l in locs if l[0] >= 11]
        print(f"  {'ok ' if not reperes else 'ÉCHEC'} niveaux du test de positionnement : {niveaux}")
        if reperes:
            ERREURS.append(f"le test de positionnement contient {len(reperes)} question(s) des repères")
    page.click("#quit")


def test_reprise(page, levels, url):
    """Quitter une étape à la question 3, recharger, reprendre : on doit repartir à la question 3."""
    li = next((i for i, l in enumerate(levels) if l["n"] >= 11), 0)
    lvl, si = levels[li], 0
    st = lvl["steps"][si]
    page.evaluate("window.__parcours.endPreview()")
    page.click(f'button.lvl[data-lvl="{lvl["n"]}"]')
    page.click(f'button.step[data-i="{si}"]')
    if page.locator("#restart").count():
        page.click("#restart")
    if st.get("full"):
        page.click("#read")
    for q in st["questions"][:2]:
        repondre(page, q)
    tete = page.locator(".qhead .small").inner_text()
    page.click("#quit")
    page.reload(wait_until="load")
    page.wait_for_selector("#app h1")
    page.click(f'button.lvl[data-lvl="{lvl["n"]}"]')
    page.click(f'button.step[data-i="{si}"]')
    titre = page.locator("#app h2").first.inner_text() if page.locator("#app h2").count() else ""
    ok_ecran = titre == "Tu avais commencé"
    page.click("#resume")
    apres = page.locator(".qhead .small").inner_text()
    ok = ok_ecran and tete.startswith("3 sur") and apres == tete
    print(f"  {'ok ' if ok else 'ÉCHEC'} reprise ({lvl['id']}/{st['id']}) : quitté à « {tete} », écran « {titre} », repris à « {apres} »")
    if not ok:
        ERREURS.append(f"reprise d'étape : quitté à « {tete} », écran « {titre} », repris à « {apres} »")
    # On finit l'étape pour ne rien laisser en cours
    k = int(apres.split(" sur ")[0]) - 1
    for q in st["questions"][k:]:
        repondre(page, q)


def faire_etape(page, levels, li, si):
    lvl, st = levels[li], levels[li]["steps"][si]
    page.evaluate("window.__parcours.endPreview()")  # retour à l'accueil
    page.click(f'button.lvl[data-lvl="{lvl["n"]}"]')
    page.click(f'button.step[data-i="{si}"]')
    if page.locator("#restart").count():
        page.click("#restart")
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

        levels = page.evaluate("window.__parcours.parse(window.__parcours.published())")
        print(f"  {len(levels)} niveaux, {sum(len(l['steps']) for l in levels)} étapes")
        if any(l["n"] >= 11 for l in levels):
            vu = "Les repères du programme" in page.locator("#app").inner_text()
            print(f"  {'ok ' if vu else 'ÉCHEC'} section « Les repères du programme » sur l'accueil")
            if not vu:
                ERREURS.append("section des repères absente de l'accueil")
        test_positionnement(page, levels)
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
        test_reprise(page, levels, url)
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
