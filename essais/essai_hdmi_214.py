"""Essai 2.14 point 2 : changement de source HDMI compris en local (rien n'est envoyé à une vraie télé)."""
import os
import sys

ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ici))
sys.path.insert(0, os.path.join(os.path.dirname(ici), "tests"))
sys.path.insert(0, ici)
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
import jarvis_tele as T

ok = []


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK    " if bon else "ECHEC ") + texte)


envoyes = []
T.executer = lambda actions, tele=None: (envoyes.append(list(actions)), (True, ""))[1]


def dire(p, enfant=False):
    envoyes.clear()
    return T.commande(p, enfant=enfant)


for phrase, n in [("Passe sur HDMI 2", 2), ("Mets la télé sur HDMI 1", 1), ("Bascule en HDMI trois", 3),
                  ("Change la source pour HDMI quatre", 4), ("Passe la télé sur HDMI un", 1)]:
    rep = dire(phrase)
    verifier(envoyes == [[("touche", f"KEYCODE_TV_INPUT_HDMI_{n}")]] and rep and f"HDMI {n}" in rep,
             f"« {phrase} » -> HDMI {n}")

# rien ne doit partir pour une question, une entrée inexistante ou une phrase sans rapport
for phrase in ["C'est quoi HDMI 2 ?", "Passe sur HDMI 7", "Mets un câble HDMI", "Mets la musique", "Monte le son de cinq"]:
    rep = dire(phrase)
    verifier(not any(a[0][1].startswith("KEYCODE_TV_INPUT") for a in envoyes if a), f"« {phrase} » : pas de changement de source")

# les commandes de la télé existantes restent identiques
dire("Monte le son de la télé de cinq")
verifier(envoyes == [[("touche", "KEYCODE_VOLUME_UP")] * 5], "volume de la télé inchangé")
dire("Allume la télé")
verifier(envoyes == [[("allumer", True)]], "allumer la télé inchangé")

print(f"\n{sum(ok)}/{len(ok)} vérifications réussies")
sys.exit(0 if all(ok) else 1)
