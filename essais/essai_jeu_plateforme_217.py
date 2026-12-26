"""Plateforme explicite, bibliothèques et actions fictives, sans lancement."""
import json
import os
import re
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_commandes as c

base = Path(bac.DOSSIER)
steam = base / "client"
autre = base / "autre"
apps = autre / "steamapps"
(apps / "common" / "Nova").mkdir(parents=True)
(steam / "steamapps").mkdir(parents=True)
(steam / "steamapps" / "libraryfolders.vdf").write_text(
    '"path"  ' + json.dumps(str(autre), ensure_ascii=False), encoding="utf-8")
epic = base / "Epic/EpicGamesLauncher/Data/Manifests"
epic.mkdir(parents=True)
fiche = dict(DisplayName="Nova", AppName="test", CatalogNamespace="jeu", CatalogItemId="id")
(epic / "jeu.item").write_text(json.dumps(fiche))


def installer(numero, ident, etat=4):
    (apps / f"appmanifest_{numero}.acf").write_text(
        f'"appid" "{ident}"\n"name" "Nova"\n"StateFlags" "{etat}"\n"installdir" "Nova"\n')


with patch.object(c, "_dossier_steam", return_value=str(steam)), \
        patch.dict(os.environ, {"ProgramData": str(base)}), \
        patch.object(os, "startfile", create=True) as lancer, \
        patch.object(c.jarvis_enfant, "actif", return_value=False) as enfant, \
        patch.object(c.jarvis_extras, "invite", return_value=False):
    installer(123, 123)
    def essai(phrase, cible=None):
        lancer.reset_mock()
        c._attente = None
        resultat = c._commande_ouvrir(phrase)
        if cible and cible.startswith("steam:"):                 # 2.23 (n° 385) : un « oui » avant de lancer un jeu Steam
            lancer.assert_not_called()
            c._attente[0]()
        if cible:
            lancer.assert_called_once_with(cible)
        else:
            lancer.assert_not_called()
        assert resultat, phrase
        print("OK", phrase)

    essai("lance nova sur steam", "steam://rungameid/123")
    essai("tu peux ouvrir le jeu nova avec steam ?", "steam://rungameid/123")
    essai("lance-moi nova sur epic games store", "com.epicgames.launcher://apps/jeu%3Aid%3Atest?action=launch&silent=true")
    essai("lance novaa sur epic")
    essai("lance autre sur steam")
    essai("lance finalement pas nova sur steam")
    installer(125, 125)
    essai("ouvre nova via steam")
    installer(125, 126)
    installer(123, 123, 2)
    essai("ouvre nova via steam")
    installer(123, 123)
    enfant.return_value = True
    essai("ouvre nova via steam")
    enfant.return_value = False
    for demande, client in [("lance nova sur steam", "Steam"), ("ouvre nova avec epic games", "Epic Games")]:
        lancer.reset_mock()
        _, reponse, effets = bac.essayer(demande)
        assert client in str(reponse) and re.search("lancer? Nova", str(reponse), re.I), (demande, reponse, effets)
        print("OK parcours", demande)
    lancer.side_effect = OSError()
    c._commande_ouvrir("lance nova sur steam")
    assert "pas pu" in c._attente[0]()
    print("OK client indisponible")
