# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : quand l'IA ne répond pas, Jarvis distingue Internet coupé et service de l'IA en panne. Le réseau
est SIMULÉ (socket.create_connection remplacé) : aucune connexion réelle."""
import os, socket, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_panne as P
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

class _Conn:
    def __enter__(self): return self
    def __exit__(self, *a): return False
APPELS = []
def coupe(adresse, timeout=None):
    APPELS.append(adresse)
    raise OSError("réseau inaccessible")
def marche(adresse, timeout=None):
    APPELS.append(adresse)
    return _Conn()

socket.create_connection = coupe
for r in ("Je n'arrive pas à joindre Claude.", "Claude ne m'a pas répondu.",
          "Claude met trop de temps à répondre, j'abandonne cette demande."):
    del APPELS[:]
    t = P.preciser(r)
    verifier(t.startswith("Internet ne répond pas") and "commandes de l'ordinateur marchent" in t and len(APPELS) == 3,
             f"Internet coupé : « {r} » → Internet nommé", (t, APPELS))
verifier("vérifiez" in P.preciser("Claude ne m'a pas répondu.", tu=False), "vouvoiement respecté")
socket.create_connection = marche
t = P.preciser("Je n'arrive pas à joindre Claude.")
verifier(t.startswith("Internet marche") and "de son côté" in t, "Internet marche : panne du service dite", t)
t = P.preciser("Claude met trop de temps à répondre, j'abandonne cette demande.")
verifier("c'est le service de Claude qui est lent" in t, "lenteur : service lent dit", t)
del APPELS[:]
autre = "Claude a atteint sa limite d'utilisation : elle se remet à zéro toute seule."
verifier(P.preciser(autre) == autre and not APPELS, "autres messages (limite, compte…) inchangés, aucun essai réseau")
verifier(P.preciser("Il fait 12 degrés.") == "Il fait 12 degrés.", "réponse normale inchangée")
src = open(os.path.join(os.path.dirname(P.__file__), "jarvis_claude.py"), encoding="utf-8").read()
i = src.find('reponse, erreur = resultat.get("r"')
verifier(i > 0 and "jarvis_panne.preciser" in src[i:i + 500], "branché juste après la réponse de l'IA (après les secours)")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
