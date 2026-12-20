# -*- coding: utf-8 -*-
"""2.17 (objectif 3) : se reprendre et enchaîner sans tout redire.
« en fait 20 », « euh… attends, plutôt 8 minutes », « ah non, 50 » ; « combien de temps il reste » (minuteur) ;
« non, à 19 h » après un rappel (remplacé, jamais deux, le minuteur voisin intact) ; « annule » juste après un rappel ;
« non, Edge » après « ouvre Chrome » ; « et à New York ? », « et de chiens » (consultations seulement).
Bac à sable : rien n'est ouvert, rappels dans un dossier provisoire, aucune donnée réelle."""
import contextlib, io, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
# Comme la suite, comparer le texte naturel. Les deux tons sont testes par essai_tons_memoire_217.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_reprise as R
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

def rappels():
    return [r for r in c._lire_rappels() if r.get("quand", 0) > time.time()]

def vider():
    with c._verrou_rappels:
        c._ecrire_rappels([])

for type_, p in (("rappel","rappelle-moi demain à 16 heures de lire un livre"),("minuteur","mets un minuteur de 5 minutes")):
    for annulation in ("annule","non, annule"):
        vider()
        dit("mets un minuteur de 8 minutes")
        intacts = rappels()
        dit(p)
        verifier(len(rappels())==2,"deux avant "+type_)
        r=dit(annulation)
        verifier(rappels()==intacts and type_ in r,annulation+" "+type_,r)
        dit("annule")
        verifier(rappels()==intacts,"pas le voisin")
    for autre in ("quelle heure est-il", "non merci", "combien font 4 plus 5"):
        vider()
        dit(p)
        intacts=rappels()
        dit(autre)
        dit("non, annule")
        verifier(len(intacts)==1 and rappels()==intacts,"ancien "+type_+" après "+autre)
    vider()
    dit(p)
    c.commande_instantanee(["annule","continue"])
    verifier(len(rappels())==1,"deux lectures incompatibles "+type_)
print(sum(ok),len(ok))
sys.exit(0 if all(ok) else 1)
