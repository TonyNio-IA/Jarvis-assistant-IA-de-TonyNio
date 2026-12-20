# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : la mémoire du PC demandée sans « vive » ni « RAM » (« combien de mémoire est utilisée ») partait à
l'IA. La mémoire de Jarvis, d'une clé USB ou du programme le plus gourmand n'est pas prise pour celle du PC."""
import os, sys, unicodedata
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_local as L
L._memoire = lambda: "MEMOIRE"
L._disque = lambda: "DISQUE"
ok = []
def verifier(cond, nom):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom)

def n(p):
    s = unicodedata.normalize("NFD", p.lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").replace("’", "'").split())

for p in ("combien de mémoire est utilisée", "ma RAM est pleine ?", "la mémoire du PC est pleine",
          "combien de mémoire il reste sur l'ordinateur", "combien de mémoire vive j'ai"):
    verifier(L._systeme(n(p)) == "MEMOIRE", f"mémoire du PC : « {p} »")
for p in ("combien de mémoire Jarvis utilise", "tu occupes combien de mémoire", "combien de mémoire a ma clé USB",
          "qu'est-ce qui consomme le plus de mémoire", "efface ta mémoire", "combien de mémoire a mon téléphone"):
    verifier(L._systeme(n(p)) != "MEMOIRE", f"pas la mémoire du PC : « {p} »")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
