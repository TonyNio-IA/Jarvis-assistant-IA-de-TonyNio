# -*- coding: utf-8 -*-
"""1.86 : la liste de courses dictée (rapport du PC 7bb1ca du 01/12/2026 : tout partait vers Claude, qui ne peut pas
écrire dans la liste). Rejoué dans le bac à sable : une copie de Jarvis, rien n'est touché sur le PC."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests"))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_caractere
jarvis_caractere.actif = lambda: False
import jarvis_pratique as P
import jarvis_liste_dictee as L
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if not cond else "")


def dire(phrase):
    traitee, reponse, _actions = b.essayer(phrase)
    return reponse if traitee else None


def liste():
    return [P._sans_article(x) for x in P._lire_listes().get("courses", [])]


P._ecrire_listes({"courses": []})
r = dire("peux-tu me faire une liste de courses ?")
verifier("« fais-moi une liste » : Jarvis écoute (plus Claude)", r and "je t'écoute" in r, r)
r = dire("du jambon blanc, des cornichons et deux baguettes")
verifier("dictée : trois articles notés", r and all(x in " ".join(liste()) for x in ("jambon blanc", "cornichons", "baguettes")), (r, liste()))
r = dire("et ajoute du camembert")
verifier("dictée : « et ajoute du camembert »", "camembert" in " ".join(liste()), (r, liste()))
r = dire("enlève les cornichons de la liste")
verifier("dictée : on peut corriger", "cornichons" not in " ".join(liste()), (r, liste()))
r = dire("mets un minuteur de 5 minutes")
verifier("dictée : une autre demande passe quand même", "minuteur" not in " ".join(liste()), liste())
r = dire("c'est tout")
verifier("« c'est tout » : fin et relecture", r and "C'est noté" in r and "camembert" in r and not L.etat["dictee"], r)
r = dire("des tomates")
verifier("après « c'est tout » : plus de dictée", "tomates" not in " ".join(liste()), liste())

P._ecrire_listes({"courses": []})
L.etat.update(dictee=False, contexte=0)
r = dire("c'est vrai qu'on ajoute à la liste jambon blanc et cornichons")
verifier("la liste AVANT les articles", "jambon blanc" in " ".join(liste()) and "cornichons" in " ".join(liste()), (r, liste()))
r = dire("Jarvis, ajoute du camembert.")
verifier("juste après : « ajoute du camembert » va sur la liste", "camembert" in " ".join(liste()), (r, liste()))
r = dire("Jarvis, relis-moi la !")
verifier("juste après : « relis-moi la » relit la liste", r and "camembert" in r, r)
r = dire("relis-la-moi")
verifier("« relis-la-moi »", r and "Sur ta liste" in r, r)
r = dire("Jarvis, ajoute un rappel demain à 9 h")
verifier("« ajoute un rappel » ne va pas sur la liste", "rappel" not in " ".join(liste()), liste())
L.etat["contexte"] = time.time() - 600
r = dire("Jarvis, ajoute du beurre")
verifier("longtemps après : « ajoute du beurre » n'est plus pour la liste", "beurre" not in " ".join(liste()), liste())
P._ecrire_listes({"courses": []})
r = dire("fais-moi une liste de courses avec du lait et des œufs")
verifier("« fais-moi une liste de courses avec du lait et des œufs »", "lait" in " ".join(liste()) and "oeufs" in
         P._cle(" ".join(liste())), (r, liste()))
r = dire("c'est bon")
verifier("« c'est bon » termine", not L.etat["dictee"], r)
r = dire("ajoute du lait à la liste")
verifier("l'ancienne phrase marche toujours", r and ("lait" in r or "déjà" in r), r)
print(f"\n{len(BONS)} OK, {len(RATES)} ECHEC")
sys.stdout.flush()
os._exit(1 if RATES else 0)
