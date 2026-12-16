# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 10) - un essai réussi seulement au second essai n'efface plus son premier échec.
Le bilan de la suite les liste à part (« réussies seulement au second essai ») et outils\\suite.json les garde
(« instables »). Faux résultats : aucun essai n'est lancé, rien n'est écrit."""
import importlib.util, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("lanceur_essais", os.path.join(ICI, "tous_les_essais.py"))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


rate = {"nom": "essai_x.py", "bon": False, "bilan": "2 / 5 réussis", "echecs": ["RATÉ délai dépassé"], "sorte": "isolé"}
verifier(hasattr(L, "_premier") and hasattr(L, "instables"), "fonctions _premier et instables présentes")
if hasattr(L, "_premier"):
    reussi = {"nom": "essai_x.py", "bon": True, "bilan": "5 / 5 réussis", "echecs": [], "sorte": "isolé, réussi relancé seul",
              "premier_essai": L._premier(rate)}
    stable = {"nom": "essai_y.py", "bon": True, "bilan": "3 / 3", "echecs": [], "sorte": "isolé"}
    texte, mauvais, connus = L.resume([reussi, stable])
    verifier(not mauvais, "un essai réussi à la relance ne bloque pas la publication")
    verifier("SECOND ESSAI" in texte and "2 / 5 réussis" in texte and "délai dépassé" in texte,
             "le bilan garde le premier échec (bilan et détail)")
    verifier([r["nom"] for r in L.instables([reussi, stable])] == ["essai_x.py"], "seul l'essai instable est listé")
    texte2, _, _ = L.resume([stable])
    verifier("SECOND ESSAI" not in texte2, "rien d'affiché quand tout a réussi du premier coup")
print(f"{ok} / {total} essais réussis.")
sys.stdout.flush()
os._exit(0 if ok == total else 1)
