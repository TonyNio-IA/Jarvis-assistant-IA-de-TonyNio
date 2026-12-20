# -*- coding: utf-8 -*-
"""2.17 (objectif 13) : « quel est mon opérateur » et « redémarre la box » (opérateur inconnu) partaient à l'IA. Opérateur
SIMULÉ (aucun accès au réseau) ; données dans un dossier provisoire."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_box_")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_box as B
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

OP = {"v": "orange"}
B.operateur = lambda attendre=False: OP["v"]
B._noter = lambda cle: None
for p in ("quel est mon opérateur", "c'est quoi ma box", "qui est notre fournisseur internet", "chez quel opérateur je suis"):
    r = B.commande(p) or ""
    verifier("Livebox" in r, f"« {p} » → la Livebox", r)
OP["v"] = None
r = B.commande("quel est mon opérateur") or ""
verifier("pas réussi à reconnaître" in r, "opérateur inconnu : le dit et demande", r)
for p in ("redémarre la box", "relance ma box", "réinitialise le routeur"):
    r = B.commande(p) or ""
    verifier("quelle box tu as" in r, f"« {p} » sans opérateur connu : demande laquelle", r)
for p in ("connecte-toi à la box", "donne-moi les appareils connectés à la box"):
    verifier(B.commande(p, relancer=lambda x: "x") is None, f"« {p} » sans opérateur connu : laissé à la Freebox (comme avant)")
OP["v"] = "orange"
r = B.commande("redémarre la box") or ""
verifier("Livebox" in r and "pas encore la piloter" in r, "Livebox connue : limite dite (comme avant)", r)
for p in ("mets un match de boxe", "ouvre dropbox", "allume la xbox"):
    verifier(B.commande(p) is None, f"« {p} » : pas la box Internet")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
