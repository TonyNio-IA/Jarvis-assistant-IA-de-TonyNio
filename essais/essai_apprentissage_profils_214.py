# -*- coding: utf-8 -*-
"""2.14 point 7.1 : l'apprentissage est propre à chaque profil (bac à sable : rien n'est fait sur le PC)."""
import json, os, sys
ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ici)
sys.path.insert(0, os.path.dirname(ici))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b
import jarvis_apprentissage as a

ok = []


def verifier(bon, quoi):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + quoi)


courant = {"id": None}
a._profil = lambda: courant["id"]
chemin = a.jarvis_donnees._plein(a.FICHIER)
if os.path.exists(chemin):
    os.remove(chemin)


def lire_fichier():
    return json.load(open(chemin, encoding="utf-8"))


# 0. données d'avant la 2.14 (à la racine) : toujours lues par le profil principal, rien n'est déplacé
json.dump({"appris": {"ancienne phrase": "baisse le son"}, "candidats": {}}, open(chemin, "w", encoding="utf-8"))
verifier(a.appris() == {"ancienne phrase": "baisse le son"}, "profil principal : l'ancien apprentissage est conservé")
courant["id"] = "marie"
verifier(a.appris() == {}, "profil de Marie : ne voit pas l'apprentissage du principal")

# 1. chacun apprend de son côté
a.retenir("c'est beaucoup trop fort", "baisse le son")
courant["id"] = None
verifier("c'est beaucoup trop fort" not in " ".join(a.appris()) and a.appris().get("c est beaucoup trop fort") is None,
         "le principal ne reçoit pas ce que Marie a appris")
a.retenir("mets du jazz chez moi", "mets du jazz")
courant["id"] = "marie"
verifier(list(a.appris().values()) == ["baisse le son"], "Marie garde seulement les siennes")
verifier(a.reecrire(["mets du jazz chez moi"]) == ["mets du jazz chez moi"], "une phrase du principal n'est pas réécrite pour Marie")
courant["id"] = None
verifier(a.reecrire(["mets du jazz chez moi"])[0] == "mets du jazz", "la même phrase est réécrite pour le principal")
brut = lire_fichier()
verifier("ancienne phrase" in brut["appris"] and "marie" in brut.get("profils", {}), "fichier : principal à la racine, Marie sous « profils »")

# 2. oublier tout chez Marie ne touche pas le principal
courant["id"] = "marie"
with a._verrou:
    d = a._lire()
    d["appris"], d["candidats"] = {}, {}
    a._ecrire(d)
verifier(a.appris() == {}, "Marie a tout oublié")
courant["id"] = None
verifier(len(a.appris()) == 2, "le principal n'a rien perdu")

# 3. une phrase ratée par un profil n'est pas reliée à la reformulation d'un autre
courant["id"] = None
a._dernier.update(profil=None, phrase="", echec=False, echec_local=False, local=True, quand=0.0, propose="")
a.noter(["baisse le volume du salon s il te plait"], None)
courant["id"] = "marie"
a.noter(["baisse le volume du salon"], "D'accord, j'ai baissé le volume.")
verifier(not a._lire()["candidats"], "changement de profil : aucun lien entre les deux phrases")
a.noter(["baisse le volume de la cuisine"], None)
a.noter(["baisse le volume de la cuisine ici"], "D'accord.")
verifier(a._lire()["candidats"] or a._lire()["appris"], "même profil : le lien est bien noté (témoin)")
courant["id"] = None
verifier(not any("cuisine" in k for k in a._lire()["candidats"]) and not any("cuisine" in k for k in a.appris()),
         "ce lien reste chez Marie")

print(f"{sum(ok)} / {len(ok)} essais réussis.")
sys.exit(0 if all(ok) else 1)
