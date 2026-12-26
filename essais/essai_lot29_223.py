# -*- coding: utf-8 -*-
"""2.23, lot 29 : noms de programmes connus de tous (17). Bac à sable, fenêtres inventées, rien ne se ferme."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
import jarvis_demandes218 as D, jarvis_fenetres as F, jarvis_sante_pc as S
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
F.nom_court = lambda h: {1: "Netflix", 2: "la fenêtre"}.get(h, "?")
r = D._noms_dits([(5, "notepad"), (1, "applicationframehost"), (6, "mspaint")]); v(r == "le Bloc-notes, Netflix et Paint", "noms connus, et le vrai nom d'une application du Store", r)
r = D._noms_dits([(2, "applicationframehost")]); v(r == "une application Windows", "nom inconnu : dit simplement", r)
r = D._noms_dits([(3, "monlogiciel")]); v(r == "Monlogiciel", "programme inconnu : comme avant", r)
v(S._nom_programme("Notepad.exe") == "le Bloc-notes" and S._nom_programme("chrome.exe") == "Chrome", "même liste pour la santé du PC")
F._constate = lambda f, *a: a == ()
F._fenetre_cachee = lambda h: True; F._programme = lambda h: "truc"
r = F.verifier_action(F.fermer, 7, "la fenêtre", "Fait."); v("fenêtre de la fenêtre" not in r and "cette application" in r, "plus de « fenêtre de la fenêtre »", r)
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
