"""Lecture locale uniquement, base et lecteur fictifs. Aucun morceau lancé."""
from pathlib import Path
from unittest.mock import patch
import os
import sys
import tempfile
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_musique_locale as m
erreurs = []
with tempfile.TemporaryDirectory() as tmp:
    racine = Path(tmp) / "Aurore" / "Musique"
    for fichier in ("Zora/Concert 20.mp3","Zora/Concert 2.mp3","Imagination.flac","Étoiles.mp3","Göttingen.mp3","東京.flac"):
        cible = racine / fichier
        cible.parent.mkdir(parents=True,exist_ok=True)
        cible.touch()
    vlc = Path(tmp) / "VideoLAN" / "VLC" / "vlc.exe"
    vlc.parent.mkdir(parents=True)
    vlc.touch()
    with patch.object(m, "_dossiers_musique",return_value=[str(racine)]), \
         patch.object(m, "_liste_de_lecture",return_value=str(Path(tmp)/"test.m3u8")) as liste, \
         patch.object(os,"startfile") as ouvrir, patch.object(subprocess,"Popen") as processus, \
         patch.object(bac.c.jarvis_web,"_exe_installe",return_value=None), \
         patch.dict(os.environ,{"ProgramFiles":tmp,"ProgramFiles(x86)":tmp,"LOCALAPPDATA":tmp}):
        def teste(q, noms=(), lecteur=False, complet=False):
            liste.reset_mock()
            ouvrir.reset_mock()
            processus.reset_mock()
            if complet:
                _, r, effets = bac.essayer(q)
                assert not effets,effets
            else:
                r = m.commande(q)
            lus = sorted(Path(x).name for x in liste.call_args.args[0]) if liste.called else []
            if not r or lus != sorted(noms) or ouvrir.call_count != int(bool(noms) and not lecteur) or processus.call_count != int(lecteur):
                erreurs.append((q,lus,str(r)[:65]))
            if processus.called:
                assert processus.call_args.args[0] == [str(vlc),liste.return_value]
            return str(r)
        teste("mets Aurore de ma musique")
        teste("mets Imagine de ma musique")
        teste("mets Concert 2 de ma musique",["Concert 2.mp3"])
        teste("mets Etoiles de ma musique",["Étoiles.mp3"])
        teste("mets 東京 de ma musique",["東京.flac"])
        teste("mets Zora de ma musique",["Concert 2.mp3","Concert 20.mp3"])
        if "Göttingen" not in teste("mets Goettingen de ma musique"):
            erreurs.append(("aucune proposition",))
        teste("mets Zora de ma musique avec VLC",["Concert 2.mp3","Concert 20.mp3"],True)
        teste("mets Concert 2 de ma musique sur VLC",["Concert 2.mp3"],True,True)
        assert not m.commande("mets Zora de ma musique sur VLC",enfant=True)
        assert not m.commande("mets Zora de ma musique sur VLC",invite=True)
        assert not m.commande("mets Zora sur Spotify")
        with patch.object(subprocess,"Popen",side_effect=OSError("simulation")):
            ouvrir.reset_mock()
            if "pas à ouvrir" not in m.commande("mets Zora de ma musique avec VLC"):
                erreurs.append(("échec de VLC mal signalé",))
            ouvrir.assert_not_called()
        teste("mets Zora de ma musique sur VLC media player",["Concert 2.mp3","Concert 20.mp3"],True)
        teste("mets Concert 20 de ma musique",["Concert 20.mp3"])
        teste("mets Concert 3 de ma musique")
        teste("mets mp3 de ma musique")
        vlc.unlink()
        r = teste("mets Zora de ma musique avec VLC")
        if "VLC" not in r:
            erreurs.append(("lecteur absent",r))
for e in erreurs:
    print("ECHEC",e)
assert not erreurs,len(erreurs)
print("OK sélection dans la bibliothèque, proposition, profils et lecteur demandé")

