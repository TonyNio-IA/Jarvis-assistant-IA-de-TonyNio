"""Transferts de recherche entre services. Navigateur simulé, aucun compte ni réseau."""
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_contexte
c = bac.c
import jarvis_musique
jarvis_musique.joue_en_ce_moment = lambda: None        # 2.23 : jamais ce qui joue vraiment sur ce PC
defaut = []
with patch.object(c.jarvis_web, "ouvrir_devant") as ouvrir:
    def dire(q, attendu=None):
        ouvrir.reset_mock()
        _, r, effets = bac.essayer(q)
        urls = [unquote(a.args[0]).lower() for a in ouvrir.call_args_list]
        if (attendu and (len(urls) != 1 or attendu not in urls[0])) or (not attendu and urls) or effets or str(r).startswith("ERREUR"):
            defaut.append((q, urls, str(r)[:65], str(effets)[:75]))
    dire("mets Daft Punk sur Spotify", "spotify.com/search/daft punk")
    dire("plutôt sur Deezer", "deezer.com/search/daft punk")
    dire("et sur Spotify ?", "spotify.com/search/daft punk")
    dire("sur Netflix")
    dire("lance la série Lupin sur Netflix", "netflix.com/search?q=lupin")
    dire("non, sur Prime Video", "primevideo.com/search/?phrase=lupin")
    dire("sur Disney+", "disneyplus.com")
    dire("mets le film Coco sur Disney+", "disneyplus.com")
    dire("pas sur Netflix")
    dire("mets Daft Punk sur Deezer", "deezer.com/search/daft punk")
    dire("surtout pas sur Spotify")
    ouvrir.side_effect = OSError("navigateur indisponible")
    dire("mets Daft Punk sur Deezer", "deezer.com/search/daft punk")
    ouvrir.side_effect = None
    dire("sur Spotify")
    dire("mets Daft Punk sur Deezer", "deezer.com/search/daft punk")
    with patch.object(c.jarvis_extras, "invite", return_value=True):
        dire("sur Spotify")
    dire("mets Stromae sur Deezer", "deezer.com/search/stromae")
    c._derniere_locale["quand"] -= 500
    dire("sur Spotify")
    dire("mets Stromae sur Deezer", "deezer.com/search/stromae")
    with patch.object(jarvis_contexte,"profil_actuel",return_value="autre"):
        dire("sur Spotify")
    dire("mets Stromae sur Deezer", "deezer.com/search/stromae")
    dire("quelle heure est-il")
    dire("sur Spotify")
    dire("mets Stromae sur Deezer", "deezer.com/search/stromae")
    with patch.object(c.jarvis_enfant,"actif",return_value=True):
        dire("sur Spotify")
    dire("mets Stromae sur Deezer", "deezer.com/search/stromae")
    jarvis_contexte.invalider_choix()
    dire("sur Spotify")
for e in defaut:
    print("ECHEC",e)
assert not defaut, len(defaut)
print("OK changements de plateforme et expiration du contexte")

