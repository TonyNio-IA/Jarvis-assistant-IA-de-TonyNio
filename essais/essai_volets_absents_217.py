"""Ordre et état d'un équipement sans association, chemin complet sur profil fictif."""
import os, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_maison as h, jarvis_mails, jarvis_enfant, jarvis_extras

resultats = []
def controle(q, attendu):
    _, r, effets = b.essayer(q)
    bon = attendu in str(r) and not effets and not b.c.confirmation_en_attente()
    resultats.append(bon)
    if not bon:
        print("RATÉ", q, r, effets)

with patch.object(h, "fichier") as fichier, patch.object(h, "charger") as lecture, \
     patch.object(h, "appel", side_effect=AssertionError("aucun contact")) as appel, \
     patch.object(jarvis_mails, "profil_actif", return_value="Fictif"):
    lecture.return_value = {"appareils": {"lampe": "light.un"}}
    for associe in (False, True):
        fichier.return_value.is_file.return_value = associe
        for q in ["ferme les volets", "ouvre le volet du salon", "les volets sont ouverts", "descends le store du salon", "les volets du salon sont fermés"]:
            controle(q, "Aucun volet")
        for q in ["renvoie l'aspirateur à sa base", "lance le robot aspirateur", "où en est l'aspirateur"]:
            controle(q, "Aucun aspirateur")
        if not associe:
            resultats.append(not lecture.called)
    lecture.return_value = {"appareils": {"volet chambre": "cover.chambre"}}
    controle("ferme le volet du salon", "pas associé sous ce nom")
    lecture.side_effect = OSError("illisible")
    controle("ferme le volet du salon", "pas pu confirmer")
    for mod, nom in [(jarvis_enfant, "actif"), (jarvis_extras, "invite")]:
        with patch.object(mod, nom, return_value=True):
            controle("ferme le volet du salon", "réservé")
    resultats.append(not appel.called)
print(sum(resultats), "/", len(resultats))
sys.exit(0 if all(resultats) else 1)
