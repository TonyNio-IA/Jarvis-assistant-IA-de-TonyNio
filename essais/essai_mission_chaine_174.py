# -*- coding: utf-8 -*-
"""Chaîne réelle (bac à sable) : « mission ... » puis « oui » lance la mission (Claude simulé), sans quota."""
import os, sys, tempfile
TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)
import bac_a_sable as bs
c = bs.c
import jarvis_mission as M
M._base_forcee = tempfile.mkdtemp(prefix="chaine_mission_")
M.SYNCHRONE = True
dits = []
M._dire = dits.append
M._arreter_claude = lambda: None
def faux(demande, delai=300, outils=None):
    return ('["Regarder le dossier", "Le trier"]', False) if demande.startswith("Découpe") else ("Fait.", False)
M._claude = faux
ok = ko = 0
def v(nom, cond, d=""):
    global ok, ko
    if cond: ok += 1
    else: ko += 1; print("ÉCHEC", nom, d)
def dire(p): return c.commande_instantanee([p], annoncer=lambda *a, **k: None)
r = dire("jarvis mission range mon dossier téléchargements")
v("plan lu", r and ("Je lance ? Dis oui" in str(r) or "Je lance ? Dites oui" in str(r)), r)   # (15/12 : tutoiement ou vouvoiement selon les réglages)
v("attente d'un oui", c.confirmation_en_attente())
r = dire("oui")
v("oui lance", r and "C'est parti" in str(r), r)
v("terminée", M._lire()["etat"] == "terminee" and dits and dits[-1].startswith(("Mission terminée", "Mission exécutée")), str(dits))
r = dire("où en est la mission")
v("état", r and ("terminée" in str(r) or "exécutée" in str(r)), r)
r = dire("mission range mon dossier téléchargements")
r2 = dire("non")
v("non annule", "annule" in str(r2).lower() and not c.confirmation_en_attente(), r2)
v("l'autonomie de la batterie reste locale", "mission" not in str(dire("quelle est l'autonomie de la batterie")).lower())
print(f"Chaîne mission : {ok} bons, {ko} échecs")
sys.exit(1 if ko else 0)
