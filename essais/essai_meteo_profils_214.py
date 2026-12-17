# -*- coding: utf-8 -*-
"""2.14 (audit du 17/12) point 3 : le sujet « météo / date » d'un profil n'est jamais repris par un autre profil."""
import os, sys
ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ici)
sys.path.insert(0, os.path.dirname(ici))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_comprendre as K

ok = []


def verifier(bon, quoi):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + quoi)


courant = {"id": ""}
K._profil_en_cours = lambda: courant["id"]
propre = lambda x: str(x).lower()
K._sujet.update(nom=None, quand=0.0, profil="")

K.noter_sujet(["quel temps fait-il"], "Il fait beau.", propre)
verifier(K.suivi(["et demain"], propre) == ["quel temps fait-il demain"], "même profil : « et demain ? » après la météo")
courant["id"] = "marie"
verifier(K.suivi(["et demain"], propre) is None, "autre profil juste après : « et demain ? » n'est pas rattaché à la météo du premier")
verifier(K._sujet["profil"] == "", "le sujet reste noté au profil d'origine")
K.noter_sujet(["quelle est la date"], "Nous sommes le 17.", propre)
verifier(K.suivi(["et demain"], propre) == ["quelle est la date de demain"], "Marie : son propre sujet (date) fonctionne")
courant["id"] = ""
verifier(K.suivi(["et demain"], propre) is None, "retour au principal : le sujet de Marie n'est pas repris")
K.noter_sujet(["quel temps fait-il"], "Il pleut.", propre)
verifier(K.suivi(["et après-demain"], propre) == ["quel temps fait-il après-demain"], "principal : de nouveau son propre sujet")

print(f"{sum(ok)} / {len(ok)} essais réussis.")
sys.exit(0 if all(ok) else 1)
