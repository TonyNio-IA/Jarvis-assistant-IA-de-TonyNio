"""Applications Windows fictives, aucune exécution sur le poste."""
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac

c = bac.c
fiches = [{"Name": "Névalis", "AppID": "Fictif!App"},
          {"Name": "Désinstaller Névalis", "AppID": "Fictif!Retirer"},
          {"Name": "Sélune Pro", "AppID": "Lune!Pro"},
          {"Name": "Sélune Max", "AppID": "Lune!Max"}]
sortie = SimpleNamespace(stdout=json.dumps(fiches).encode(), returncode=0)
menu = {"nevaliss": ("Nevaliss", "voisin.lnk")}
with patch.object(c, "_store", None), patch.object(c.subprocess, "run", return_value=sortie) as lecture, \
        patch.object(c, "_menu_demarrer", return_value=menu), patch.object(c, "applications_connues", return_value={}), \
        patch.object(c, "_apprendre"), patch.object(os, "startfile", create=True) as ouvrir:
    assert len(c._applications_store()) == 3
    c._commande_ouvrir("ouvre nevalis")
    ouvrir.assert_called_once_with("shell:AppsFolder\\Fictif!App")
    ouvrir.reset_mock()
    c._commande_ouvrir("ouvre nevaliss")
    ouvrir.assert_called_once_with("voisin.lnk")
    ouvrir.reset_mock()
    reponse = c._commande_ouvrir("ouvre selune")
    ouvrir.assert_not_called()
    assert "Sélune Pro" in reponse and "Sélune Max" in reponse, reponse
    menu["selune studio"] = ("Sélune Studio", "studio.lnk")
    reponse = c._commande_ouvrir("ouvre selune")
    ouvrir.assert_not_called()
    assert all(n in reponse for n in ("Sélune Pro", "Sélune Max", "Sélune Studio")), reponse
    c._commande_ouvrir("ouvre selune max")
    ouvrir.assert_called_once_with("shell:AppsFolder\\Lune!Max")
    lecture.assert_called_once()
    print("OK Windows : nom exact, voisin, versions ambiguës, choix explicite, filtre et cache")
