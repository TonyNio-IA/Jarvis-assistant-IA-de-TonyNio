# -*- coding: utf-8 -*-
"""Lot UI 2 : la fenêtre principale dit l'état réel. Sans rien lancer : « sans réseau » d'après la réponse de Windows
(simulée ici), vérifiée au plus toutes les 15 s ; les erreurs connues ont un nom ; « Micro coupé » reste prioritaire."""
import ctypes, io, os, sys, types
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if detail and not cond else "")


src = io.open(os.path.join(RACINE, "jarvis_affichage.py"), encoding="utf-8").read()
debut = src.index("    def _sans_reseau(self, t):")
code = src[debut:src.index("    def _panneau(", debut)]
espace = {}
exec("import time\nclass A:\n" + code, espace)
A = espace["A"]
reponses = []


class FauxWininet:
    def InternetGetConnectedState(self, drapeaux, reserve):
        reponses.append(1)
        return FauxWininet.connecte


vrai = ctypes.windll.__dict__.get("wininet")
ctypes.windll.wininet = FauxWininet()
a = A()
FauxWininet.connecte = 1
verifier("réseau présent : rien d'affiché", a._sans_reseau(100.0) is False)
FauxWininet.connecte = 0
verifier("réseau coupé : pas redemandé avant 15 s", a._sans_reseau(105.0) is False and len(reponses) == 1)
verifier("réseau coupé : affiché après 15 s", a._sans_reseau(116.0) is True and len(reponses) == 2)
ctypes.windll.wininet = types.SimpleNamespace(InternetGetConnectedState=lambda *x: (_ for _ in ()).throw(OSError("essai")))
b = A()
verifier("Windows ne répond pas : rien d'affiché (pas de fausse alerte)", b._sans_reseau(0.0) is False)
if vrai is not None:
    ctypes.windll.wininet = vrai
else:
    del ctypes.windll.wininet
verifier("vraie question à Windows : une réponse sans erreur", A()._sans_reseau(0.0) in (True, False))

bloc = src[src.index('        if self._micro_coupe:\n            titre = "Micro coupé"'):]
bloc = bloc[:bloc.index("self.couleur =")]
verifier("« Micro coupé » passe avant tout le reste", bloc.index("Micro coupé") < bloc.index("raison_erreur") < bloc.index("sans réseau"))
cl = io.open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("« Pas de micro » nommé (3 endroits)", cl.count('etat("erreur", "Pas de micro")') == 3)
verifier("« Mise à jour en cours » et « Problème avec Claude » nommés",
         'etat("erreur", "Mise à jour en cours")' in cl and 'etat("erreur", "Problème avec Claude")' in cl)
verifier("la raison est effacée dès qu'on quitte l'état d'erreur", 'raison_erreur = raison if nom == "erreur" else ""' in cl)
print(f"\n{len(BONS)} réussis, {len(RATES)} ratés.")
sys.stdout.flush()
os._exit(1 if RATES else 0)
