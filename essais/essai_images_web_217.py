# -*- coding: utf-8 -*-
"""2.17 (objectifs 2/9) : « montre-moi des images de chats » ouvre une recherche d'images (filtre familial), au lieu de
rien ou d'une recherche de FICHIERS ; « mes photos », « des photos de mon voyage » restent aux fichiers du PC ; jamais en
mode enfant. Bac à sable (le navigateur n'est pas ouvert : l'adresse est notée)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_web, jarvis_enfant
OUVERTES = []
jarvis_web.ouvrir_devant = lambda adresse, *a, **k: OUVERTES.append(adresse)
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del OUVERTES[:]
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", c.DERNIER_MODULE.get("nom", ""), list(OUVERTES)

CAS = [("montre-moi des images de chats", "chats"), ("cherche des images de chats", "chats"),
       ("cherche des photos de la tour Eiffel", "la%20tour%20eiffel"), ("montre-moi une photo de chien", "chien"),
       # inédites
       ("tu peux me montrer des images de pandas", "pandas"), ("affiche-moi quelques dessins de dragons", "dragons"),
       ("est-ce que tu pourrais me trouver des photos de la mer", "la%20mer"),
       ("trouve des illustrations de planètes sur internet", "plan%C3%A8tes")]
for p, sujet in CAS:
    r, m, o = dit(p)
    if sujet is None:            # forme non couverte, notée honnêtement (pas comptée comme réussie)
        print(f"info  « {p} » : {m or '-'} ({r[:60]})")
        continue
    verifier(m == "images_web" and o and "tbm=isch" in o[0] and "safe=active" in o[0] and sujet in o[0],
             f"« {p} » → recherche d'images « {sujet} »", (m, o))
for p in ("montre-moi mes photos", "cherche des photos de mon voyage", "ouvre la photo du bureau"):
    r, m, o = dit(p)
    verifier(m != "images_web" and not any("tbm=isch" in x for x in o), f"« {p} » : fichiers du PC, pas le web ({m})")
avant = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
try:
    r, m, o = dit("montre-moi des images de chats")
    verifier(m != "images_web" and not any("google.com/search" in x for x in o), "mode enfant : pas de recherche Google", (m, o))
finally:
    jarvis_enfant.actif = avant
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
