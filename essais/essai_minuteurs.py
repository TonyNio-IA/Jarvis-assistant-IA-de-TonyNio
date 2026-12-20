# Minuteurs nommés : noms mal entendus, et « annule » ne supprime jamais les vrais rappels (fichier d'essai)
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys, os, time, tempfile
sys.path.insert(0, _RACINE); os.chdir(_RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_commandes as c
c.FICHIER_RAPPELS = os.path.join(tempfile.mkdtemp(), "rappels.json")
# 20/12/2026 : un vrai verdict. Avant, cet essai affichait ses résultats sans jamais pouvoir être rouge.
_notes = []
def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))
def dit(p):
    r = c.commande_instantanee([p]); print(f"{p!r:55} -> {r}"); return str(r)
def noms():
    return sorted(x.get("nom") or "" for x in c._lire_rappels() if x.get("nom"))
dit("rappelle-moi à 23 h 50 d'appeler le garage")
dit("rappele-moi à 23h58, d'appeler le plombier")
dit("minuteur pas 5 minutes")
dit("un minuteur de 8 minutes pour le faut")
dit("combien de temps pour les pattes")
verifier("noms mal entendus : pâtes et four", noms() == ["four", "pâtes"], noms())
dit("annule le minuteur du gâteau")
verifier("nom inconnu : aucun minuteur annulé", noms() == ["four", "pâtes"], noms())
dit("annule le minuteur du faux")
verifier("seul le four est annulé", noms() == ["pâtes"], noms())
dit("où en sont les minuteurs")
dit("annule les minuteurs")
dit("quels sont mes rappels")
verifier("annuler les minuteurs garde les deux rappels", noms() == [] and len(c._lire_rappels()) == 2, c._lire_rappels())
dit("minuteur riz 4 minutes")
dit("annule le minuteur")
dit("où en sont les minuteurs")
dit("minuteur four 6 minutes")
dit("combien de temps pour les pâtes")
dit("annule les minuteurs")
dit("quels sont mes rappels")
erreurs = 0
import json
reste = json.load(open(c.FICHIER_RAPPELS, encoding="utf-8"))
print("reste:", [r["message"] for r in reste])
print("garage garde:", any("garage" in r["message"] for r in reste))
verifier("à la fin : plus aucun minuteur, les deux rappels intacts", len(reste) == 2 and any("garage" in r["message"] for r in reste) and any("plombier" in r["message"] for r in reste), reste)
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
