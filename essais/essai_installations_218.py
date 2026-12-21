"""2.18 - Installation locale et contrôle des commandes externes sans exécution réelle."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_permissions as p
import jarvis_demandes175 as ins
import jarvis_obsidian_auto as obs

spotify = "winget install --id Spotify.Spotify -e"
vlc = "winget install --id VideoLAN.VLC -e"
oui = "oui, j'autorise"
with tempfile.TemporaryDirectory() as dossier, patch.object(p, "FICHIER", str(Path(dossier)/"permissions.json")), \
     patch.object(p, "_restreint", return_value=False), patch.object(p, "noter"):
    for texte in ("non", "oui mais non", "oui, j'autorise mais attends", "oui j'autorise l'installation de VLC",
                  "oui, j'autorise toutes les installations", "oui"):
        assert p.decision(spotify)
        assert p.commande(texte), texte
        assert p.commande(oui) is None
        assert p.decision(spotify)
    assert p.commande("oui j'autorise l'installation de Spotify")
    assert p.decision(vlc)
    assert p.decision(spotify)
    assert p.commande(oui)
    assert p.commande(oui) is None
    assert p.decision(spotify) is None
    assert p.decision(spotify)
    p.changer_session()
    assert p.commande(oui) is None
    assert p.decision(spotify)
    with patch.object(p.time, "time", return_value=p.time.time()+p.REFUS_RECENT_S+1):
        assert "expiré" in p.commande(oui)
    assert p.decision(spotify)
    assert p.commande(oui)
    p.changer_session()
    assert p.decision(spotify)
    with patch.object(ins, "_premier_resultat", side_effect=lambda n:(n, n.title()+"."+n.title())), \
         patch.object(ins, "_winget") as catalogue, patch("threading.Thread.start") as lancer, \
         patch.object(p, "session_historique", return_value=("essai", "A")):
        for cas in ("oui", "non", "oui mais non", "oui installe VLC", "expiration", "changement"):
            lancer.reset_mock()
            assert "confirmer" in ins.installer_programme("installe spotify")
            assert p.refus_recent() is None
            if cas == "expiration":
                ins._installation["quand"] -= 95
                assert "expiré" in ins.installer_programme("oui")
            elif cas == "changement":
                assert "confirmer" in ins.installer_programme("installe vlc")
                assert "vlc" in ins.installer_programme("oui").lower()
            else:
                assert ins.installer_programme(cas.lower())
            ins.installer_programme("oui")
            assert lancer.call_count == int(cas in ("oui", "changement")), cas
            assert not catalogue.called
print("OK - installations : accord ponctuel, refus, ambiguïté, expiration, cible, profil, double confirmation")

with patch.object(obs, "rattraper_installation"), patch.object(obs.O, "obsidian_installe", return_value=False), \
     patch.object(obs, "_lire", return_value={}), patch.object(obs.shutil, "which", return_value=None), \
     patch.object(obs, "attendre_calme") as attente, patch.object(obs, "installer") as installer, \
     patch.object(obs, "preparer_coffre") as coffre, patch.object(p, "niveau", return_value="confirmer"):
    assert obs.peut_installer() == (False, "winget absent")
    obs._travail(0)
    assert not installer.called and not attente.called
    coffre.assert_called_once()
print("OK - winget absent : démarrage sans Obsidian, aucune tentative d’installation")
