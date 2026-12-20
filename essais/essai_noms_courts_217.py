# -*- coding: utf-8 -*-
"""2.17 (objectifs 10/20 : zéro mauvaise action) : « lance l'application EA » ouvrait « umath-validation-set-README »
(le mot « ea » était cherché au milieu des noms de fichiers). Un mot de 1 ou 2 lettres doit commencer ou finir un mot ;
« application / logiciel / jeu » désignent une application, pas un fichier. Dossiers FICTIFS ; rien n'est ouvert."""
import contextlib, io, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
base = tempfile.mkdtemp(prefix="essai_noms_courts_")
for nom in ("umath-validation-set-README.txt", "r3_beau.txt", "MonCV.pdf", "CV Martin.docx", "Facture EA 2026.pdf",
            "Lettre de motivation.docx"):
    open(os.path.join(base, nom), "w").close()
import jarvis_complements as jc, jarvis_demandes175 as d
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def noms(liste):
    return sorted(os.path.basename(x) for x in liste)

r = noms(jc.trouver_fichiers(["ea"], dossiers=[base]))
verifier(r == ["Facture EA 2026.pdf"], "complements : « ea » ne trouve plus README ni beau", r)
r = noms(jc.trouver_fichiers(["ea"], dossiers=[base], flou=True))
verifier(r == ["Facture EA 2026.pdf"], "complements (flou) : idem", r)
r = noms(jc.trouver_fichiers(["cv"], dossiers=[base]))
verifier(r == ["CV Martin.docx", "MonCV.pdf"], "complements : « cv » trouve toujours MonCV et CV Martin", r)
r = noms(jc.trouver_fichiers(["lettre", "motivation"], dossiers=[base]))
verifier(r == ["Lettre de motivation.docx"], "complements : mots longs inchangés", r)
OUVERTS = []
_sf = os.startfile
os.startfile = OUVERTS.append
jc._dossiers = lambda: [base]
verifier(jc.ouvrir_fichier("lance l'application ea") is None and not OUVERTS,
         "« lance l'application EA » : pas un fichier, rien ouvert", OUVERTS)
verifier(jc.ouvrir_fichier("ouvre le logiciel de facture") is None and not OUVERTS, "« ouvre le logiciel de facture » : idem")
os.startfile = _sf
d._racines = lambda: [base]
r = [os.path.basename(x[1]) for x in d.chercher_par_nom("ea", genre="document")]
verifier(r == ["Facture EA 2026.pdf"], "demandes175 : « ea » ne propose plus README ni beau", r)
r = sorted(os.path.basename(x[1]) for x in d.chercher_par_nom("cv", genre="document"))
verifier(set(r) >= {"MonCV.pdf", "CV Martin.docx"}, "demandes175 : « cv » trouve toujours les deux CV", r)
shutil.rmtree(base, ignore_errors=True)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
