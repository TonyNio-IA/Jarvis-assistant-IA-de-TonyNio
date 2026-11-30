"""Essai : Windows voit un micro mais refuse de l'ouvrir (MME error 1). Jarvis doit rester ouvert, afficher un
message, réessayer, puis continuer dès que le micro s'ouvre (avant : arrêt immédiat + relance sans fin)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_claude as jc

ok = True
def verifier(nom, condition):
    global ok
    print(("BON   " if condition else "ECHEC ") + nom)
    ok = ok and bool(condition)

class FauxFlux:
    def __init__(self): self.demarre = False
    def start(self): self.demarre = True
    def stop(self): pass
    def close(self): pass

appels = {"ouvrir": 0, "attente": 0}
messages = []
def faux_ouvrir():
    appels["ouvrir"] += 1
    if appels["ouvrir"] <= 4:
        raise OSError("Error opening RawInputStream: Unanticipated host error [PaErrorCode -9999]: MME error 1")
    return FauxFlux()

jc._ouvrir_micro = faux_ouvrir
jc._patienter = lambda s: appels.__setitem__("attente", appels["attente"] + 1)
jc.sous_titre = lambda t, *a, **k: messages.append(t)
jc.etat = lambda *a, **k: None
jc.rapport = lambda *a, **k: None

with jc._MicroRobuste() as micro:
    verifier("Jarvis ne s'arrête pas : le micro est ouvert après les refus", micro.flux is not None and micro.flux.demarre)
    verifier("il a réessayé 4 fois avant de réussir (1 ouverture + 3 essais refusés puis réussi)", appels["ouvrir"] == 5)
    verifier("il a patienté entre les essais", appels["attente"] >= 3)
    verifier("le message Windows s'est affiché, puis effacé", messages and "Windows refuse" in messages[0] and messages[-1] == "")

# micro qui s'ouvre du premier coup : rien ne change
appels["ouvrir"] = 100
messages.clear()
with jc._MicroRobuste() as micro:
    verifier("micro normal : ouvert directement, aucun message", micro.flux is not None and not messages)

print("=== TOUT EST BON" if ok else "=== ECHEC")
sys.exit(0 if ok else 1)
