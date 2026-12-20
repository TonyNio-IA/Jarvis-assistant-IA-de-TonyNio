# -*- coding: utf-8 -*-
"""2.17 : « comment je m'appelle » répondait « Vous vous appelez. » dès la 2e fois : l'espacement du titre (le prénom n'est
dit qu'une réponse sur quatre) l'enlevait même quand il était la réponse. Le prénom-formule reste espacé ; le prénom-contenu
reste toujours. Prénom FICTIF."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_caractere as C
C.titre = lambda: "Camille"
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

C._depuis_titre[0] = C.ECART_TITRE
for i in range(4):
    r = C.espacer_titre("Vous vous appelez Camille.")
    verifier(r == "Vous vous appelez Camille.", f"« Vous vous appelez Camille. » (fois {i + 1}) garde le prénom", r)
for p in ("Tu t'appelles Camille.", "Je suis déjà sur le profil de Camille.", "Je parle avec Camille, sur le profil principal.",
          "Ton prénom est Camille."):
    verifier(C.espacer_titre(p) == p, f"contenu gardé : « {p} »", C.espacer_titre(p))
# La formule de politesse reste espacée : dite une fois, puis enlevée les fois suivantes
C._depuis_titre[0] = C.ECART_TITRE
dites = [C.espacer_titre("Bien entendu, Camille. J'ouvre Chrome.") for _ in range(C.ECART_TITRE + 2)]
verifier(dites[0] == dites[-1] == "Bien entendu, Camille. J'ouvre Chrome."
         and all(d == "Bien entendu. J'ouvre Chrome." for d in dites[1:-1]),
         "formule « Bien entendu, Camille » toujours espacée (dite, puis enlevée ECART_TITRE fois)", dites)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
