"""Essai 2.14 point 4 : français naturel (plaintes sur le son, « téléviseur », « légèrement », « j'aimerais écouter de la musique »).
Rien n'est envoyé à une vraie télé ni exécuté : on vérifie ce que Jarvis décide."""
import os
import sys

ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ici))
sys.path.insert(0, os.path.join(os.path.dirname(ici), "tests"))
sys.path.insert(0, ici)
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
import jarvis_tele as T
import jarvis_contexte as C
import jarvis_commandes_base as B

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + texte)


envoyes = []
T.executer = lambda actions, tele=None: (envoyes.append(list(actions)), (True, ""))[1]


def tele(p):
    envoyes.clear()
    rep = T.commande(p)
    return envoyes[0] if envoyes else None


UP, DOWN = ("touche", "KEYCODE_VOLUME_UP"), ("touche", "KEYCODE_VOLUME_DOWN")
# --- la télé : plaintes et variantes
for p in ["On n'entend pas assez la télé", "On n'entend rien sur la télé", "Je n'entends pas bien la télé",
          "On entend mal la télé", "La télé est trop basse"]:
    verifier(tele(p) == [UP] * 3, f"« {p} » : la télé monte")
for p in ["La télé est trop forte", "Ça fait trop de bruit, la télé", "Le son de la télé est trop fort"]:
    verifier(tele(p) == [DOWN] * 3, f"« {p} » : la télé baisse")
verifier(tele("Augmente légèrement le volume du téléviseur") == [UP] * 2, "« augmente légèrement… téléviseur » : 2 crans")
verifier(tele("Baisse doucement le son de la télé") == [DOWN] * 2, "« baisse doucement » : 2 crans")
verifier(tele("Monte le son de la télé") == [UP] * 3, "sans précision : 3 crans comme avant")
# --- rien ne doit partir : remarques sur autre chose, négations
for p in ["La télé est trop forte chez mon voisin", "À la télé ils parlent trop fort",
          "Je n'entends pas la différence", "La télé est allumée"]:
    verifier(tele(p) is None, f"« {p} » : rien n'est envoyé à la télé")
# --- le PC : plaintes (sans contexte = le son de l'ordinateur, avec la télé tout juste utilisée = la télé)
for p, attendu in [("C'est trop fort", "baisse le son"), ("Ça fait trop de bruit", "baisse le son"),
                   ("Ce n'est pas assez fort", "monte le son"), ("On n'entend pas assez", "monte le son"),
                   ("Je n'entends pas assez", "monte le son"), ("Le son est trop fort", "baisse le son")]:
    v = C.reecrire(p, "", None, "", "")
    verifier(v == ("commande", attendu), f"« {p} » : {attendu}")
v = C.reecrire("C'est trop fort", "Allume la télé", 20, "", "")
verifier(v == ("commande", "baisse le son de la télé"), "« c'est trop fort » juste après la télé : la télé")
v = C.reecrire("C'est trop fort", "Allume la télé", 300, "", "")
verifier(v == ("commande", "baisse le son"), "« c'est trop fort » longtemps après la télé : le PC")
for p in ["Il fait trop de bruit dehors", "Le bruit est trop fort chez le voisin", "C'est trop cher", "Ça fait trop de bruit chez nous"]:
    verifier(C.reecrire(p, "", None, "", "") is None, f"« {p} » : simple remarque, rien")
# --- « j'aimerais bien écouter de la musique » = « mets de la musique », mais pas autre chose
verifier(B._ECOUTER_MUSIQUE.sub(lambda m: m.group(1) + "mets " + m.group(2), "j'aimerais bien écouter de la musique")
         == "mets de la musique", "« j'aimerais bien écouter de la musique »")
verifier(B._ECOUTER_MUSIQUE.sub(lambda m: m.group(1) + "mets " + m.group(2), "je voudrais écouter la radio")
         == "mets la radio", "« je voudrais écouter la radio »")
phrase = "je voudrais écouter ma messagerie"
verifier(B._ECOUTER_MUSIQUE.sub(lambda m: m.group(1) + "mets " + m.group(2), phrase) == phrase, "« écouter ma messagerie » inchangé")
# --- le volume d'une application ne prend plus la télé pour une application
import jarvis_pratique as P
verifier(P.commande_volume_appli("augmente légèrement le volume du téléviseur") is None, "« volume du téléviseur » n'est pas une application")
verifier(P.commande_volume_appli("baisse le son de la télé") is None, "« son de la télé » n'est pas une application")

print(f"\n{sum(ok)}/{len(ok)} vérifications réussies")
sys.exit(0 if all(ok) else 1)
