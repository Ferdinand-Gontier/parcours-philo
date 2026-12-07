#!/usr/bin/env python3
"""Extrait ou réinjecte le bloc des exercices d'index.html.

  python3 outils/exercices.py extraire index.html exercices.txt
  python3 outils/exercices.py injecter index.html exercices.txt

Le bloc est le contenu de <script type="text/plain" id="exercices"> ... </script>.
"""
import sys

OPEN = 'id="exercices">'

def bornes(html):
    i = html.index(OPEN) + len(OPEN)
    j = html.index('</script>', i)
    return i, j

def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ('extraire', 'injecter'):
        print(__doc__); sys.exit(1)
    action, page, txt = sys.argv[1:]
    html = open(page, encoding='utf-8').read()
    i, j = bornes(html)
    if action == 'extraire':
        open(txt, 'w', encoding='utf-8').write(html[i:j])
        print(f'{txt} : {html[i:j].count(chr(10))} lignes')
    else:
        ex = open(txt, encoding='utf-8').read()
        if '</script' in ex.lower():
            sys.exit('Erreur : le texte contient « </script ».')
        open(page, 'w', encoding='utf-8').write(html[:i] + ex + html[j:])
        print(f'{page} mis à jour')

if __name__ == '__main__':
    main()
