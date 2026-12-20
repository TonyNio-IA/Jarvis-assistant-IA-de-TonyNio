"""Même voix simulée par du texte sur quatre configurations fictives, sans réseau."""
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_box as box
import jarvis_profils_navigateur as profils
import jarvis_web

c = bac.c
for numero, (operateur, attendu) in enumerate((
        ("orange", "Livebox"), ("bouygues", "Bbox"), ("sfr", "SFR"), ("free", "Freebox")), 1):
    local = Path(bac.DOSSIER) / f"poste{numero}"
    dossier = local / "Google" / "Chrome" / "User Data"
    dossier.mkdir(parents=True)
    cible = f"Profile {numero}"
    donnees = {"Default": {"name": "Personnel"}, cible: {"name": "Travail"}}
    (dossier / "Local State").write_text(json.dumps({"profile": {"info_cache": donnees}}), encoding="utf-8")
    chemin = f"poste{numero}.lnk"
    programme = {"veloria": ("Veloria", chemin)}
    with patch.dict(os.environ, {"LOCALAPPDATA": str(local), "APPDATA": str(local)}), \
            patch.object(box, "operateur", return_value=operateur), patch.object(box, "_noter"), \
            patch.object(profils, "lancer", return_value=True) as profil, \
            patch.object(jarvis_web, "navigateur_installe", return_value=str(local / "chrome.exe")), \
            patch.object(c, "_store", programme if numero % 2 else {}), \
            patch.object(c, "_menu_demarrer", return_value={} if numero % 2 else programme), \
            patch.object(c, "_apprendre"), patch.object(os, "startfile", create=True) as lancement:
        def demander(phrase):
            traite, reponse, effets = bac.essayer(phrase)
            assert traite and not str(reponse).startswith("ERREUR"), (phrase, reponse, effets)
            return str(reponse)

        assert attendu in demander("quel est mon opérateur")
        demander("ouvre chrome avec mon profil travail")
        assert profil.call_count == 1 and profil.call_args.args[:2] == ("chrome", cible), profil.call_args
        demander("ouvre veloria")
        lancement.assert_called_once_with(chemin)
        print("OK", numero, attendu, cible, chemin)
