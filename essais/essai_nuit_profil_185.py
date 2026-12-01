"""Essai 1.85 : les heures calmes sont propres a chaque profil (le principal garde preferences.json)."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_config
import jarvis_memoire
import jarvis_profils
import jarvis_reglages_ui as ui

echecs = []


def verifier(nom, ok):
    print(("OK   " if ok else "ECHEC"), nom)
    if not ok:
        echecs.append(nom)


tmp = tempfile.mkdtemp(prefix="essai_nuit_")
vieux = (jarvis_profils.FICHIER, jarvis_profils.DOSSIER, ui.FICHIER, jarvis_config.HEURES_NUIT, jarvis_memoire.FICHIER)
try:
    jarvis_profils.FICHIER = os.path.join(tmp, "profils.json")
    jarvis_profils.DOSSIER = os.path.join(tmp, "profils")
    ui.FICHIER = os.path.join(tmp, "preferences.json")
    jarvis_memoire.FICHIER = os.path.join(tmp, "memoire.json")
    jarvis_profils._origine.clear()
    jarvis_profils._ecrire({"marie": {"prenom": "Marie"}, "leo": {"prenom": "Leo", "enfant": True}})

    # profil principal : comme avant (preferences.json)
    jarvis_profils.activer(None)
    ui.regler("nuit_auto", "22 h à 7 h")
    verifier("principal : plage appliquee", jarvis_config.HEURES_NUIT == (22, 7))
    verifier("principal : ecrite dans preferences.json", json.load(open(ui.FICHIER, encoding="utf-8")).get("nuit_auto") == "22 h à 7 h")

    # autre profil : desactivee tant qu'il n'a rien choisi, et ne touche pas au principal
    jarvis_profils.activer("marie")
    verifier("marie : desactivee par defaut", jarvis_config.HEURES_NUIT is None and ui.choix_actuel("nuit_auto") == "non")
    ui.regler("nuit_auto", "21 h à 7 h")
    verifier("marie : sa plage appliquee", jarvis_config.HEURES_NUIT == (21, 7))
    verifier("marie : rangee dans profils.json", jarvis_profils._lire()["marie"].get("nuit_auto") == "21 h à 7 h")
    verifier("preferences.json du principal inchange", json.load(open(ui.FICHIER, encoding="utf-8")).get("nuit_auto") == "22 h à 7 h")

    # profil enfant : sa propre plage (ici aucune)
    jarvis_profils.activer("leo")
    verifier("leo : desactivee", jarvis_config.HEURES_NUIT is None)

    # retours
    jarvis_profils.activer("marie")
    verifier("retour sur marie : 21 h a 7 h", jarvis_config.HEURES_NUIT == (21, 7))
    jarvis_profils.activer(None)
    verifier("retour sur le principal : 22 h a 7 h", jarvis_config.HEURES_NUIT == (22, 7))
    verifier("choix affiche du principal", ui.choix_actuel("nuit_auto") == "22 h à 7 h")
finally:
    try:
        jarvis_profils.activer(None)
    except Exception:
        pass
    jarvis_profils.FICHIER, jarvis_profils.DOSSIER, ui.FICHIER, jarvis_config.HEURES_NUIT, jarvis_memoire.FICHIER = vieux
    jarvis_profils._origine.clear()

print("RESULTAT :", "tout est bon" if not echecs else f"{len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
