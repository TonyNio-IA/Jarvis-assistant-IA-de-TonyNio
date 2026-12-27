"""Essai : « est-ce que Gemini est connecté ? » est une question (réponse oui/non), pas un ordre qui rouvre le guide.
Les vrais ordres (« branche Gemini », « connecte Gemini ») ouvrent le guide seulement si le compte manque."""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_guide_ia as g
import jarvis_assistants

ouvertures = []
subprocess.Popen = lambda *a, **k: ouvertures.append(a)     # pas de vraie fenêtre pendant l'essai

ok = True
def verifier(nom, condition):
    global ok
    print(("BON   " if condition else "ECHEC ") + nom)
    ok = ok and bool(condition)

def avec(comptes):
    jarvis_assistants.charger = lambda: {"comptes": [dict(c, cle="fictive") for c in comptes], "consentement": True}

QUESTIONS = ["est-ce que Gemini est connecté ?", "Jarvis, Gemini est connecté ?", "ESC, Gemini et Connecté.",
             "est-ce que Gemini est branché", "j'ai connecté Gemini", "Gemini est déjà configuré ?"]
ORDRES = ["branche Gemini", "Jarvis, connecte Gemini", "je veux brancher une IA gratuite", "crée la clé Gemini",
          "est-ce que tu peux connecter Gemini ?", "aide-moi à connecter Gemini", "installe Gemini"]

avec([{"fournisseur": "gemini"}])
for q in QUESTIONS:
    ouvertures.clear()
    r = g.commande(q)
    verifier(f"connecté, question « {q} » : oui, sans guide", r and r.startswith("Oui") and not ouvertures)

avec([])
for q in QUESTIONS:
    ouvertures.clear()
    r = g.commande(q)
    verifier(f"pas connecté, question « {q} » : pas encore, sans guide", r and r.startswith("Pas encore") and not ouvertures)

for etat, comptes in (("connecté", [{"fournisseur": "gemini"}]), ("pas connecté", [])):
    avec(comptes)
    for o in ORDRES:
        ouvertures.clear()
        r = g.commande(o)
        if comptes:
            verifier(f"{etat}, ordre « {o} » : compte reconnu, aucun double guide", r and r.startswith("Oui") and "déjà" in r and not ouvertures)
        else:
            verifier(f"{etat}, ordre « {o} » : le guide s'ouvre", r and r.startswith("J'ouvre le guide") and len(ouvertures) == 1)

print("=== TOUT EST BON" if ok else "=== ECHEC")
sys.exit(0 if ok else 1)
