# -*- coding: utf-8 -*-
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, tempfile
sys.path.insert(0, _RACINE)
import jarvis_rapports as R
import jarvis_annonces as A

ok = ko = 0
def verif(nom, cond):
    global ok, ko
    if cond: ok += 1
    else: ko += 1; print("ECHEC :", nom)

A.FICHIER_VUES = os.path.join(tempfile.mkdtemp(), "v.json")
A.FICHIER_HISTORIQUE = os.path.join(tempfile.mkdtemp(), "h.json")
A._presenter_si_calme = lambda: None          # pas de voix pendant l'essai
# présence simulée : l'essai ne dépend plus du clavier de la personne devant le PC
R.secondes_sans_clavier = lambda: 10_000
R._session.update(ecoute_s=25 * 60, niveau_max=0.0005, phrase=0, jarvis=0)
verif("personne au clavier : rien", R.alerte_micro() is None)
R._session.update(ecoute_s=0, niveau_max=0.0, phrase=0, jarvis=0)
R.secondes_sans_clavier = lambda: 0
verif("rien au départ", R.alerte_micro() is None)
R._session.update(ecoute_s=25 * 60, niveau_max=0.0005, phrase=0, jarvis=0)
a = R.alerte_micro(); verif("micro muet", a and a[0].startswith("alerte-micro-muet-"))
R._session.update(niveau_max=0.05, phrase=45, ecoute_s=15 * 60)
a = R.alerte_micro(); verif("jamais Jarvis", a and a[0].startswith("alerte-micro-jarvis-"))
R._session.update(phrase=10); verif("peu de phrases", R.alerte_micro() is None)
R._session.update(phrase=45, jarvis=1); verif("Jarvis détecté : rien", R.alerte_micro() is None)
R._session.update(jarvis=0)
verif("signalée", A.signaler_local(*R.alerte_micro()) is True)
verif("une seule fois", A.signaler_local(*R.alerte_micro()) is False)
verif("dans la file", len(A._a_dire) == 1)
t = A.a_dire(); verif("dite", t and "Jarvis" in t)
verif("encore refusée après dite", A.signaler_local(*R.alerte_micro()) is False)
verif("dans l'historique", len(A.historique()) == 1)
print(f"{ok} réussis, {ko} échecs")
