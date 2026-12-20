"""Les contraintes de service restent présentes pendant une demande composée."""
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
c = b.c
with patch.object(c.jarvis_web, "ouvrir_devant") as ouvrir:
    resultats = []
    def test(p, attendu, son=False):
        ouvrir.reset_mock()
        _, r, effets = b.essayer(p)
        urls = [unquote(a.args[0]).lower() for a in ouvrir.call_args_list]
        ok = len(urls) == 1 and attendu in urls[0] and bool(r) and not str(r).startswith("ERREUR")
        ok = ok and (any(str(e).startswith("son :") for e in effets) if son else not effets)
        resultats.append(ok)
        if not ok:
            print("NON",p,r,urls,str(effets)[:65])
    with patch.object(c, "_menu_demarrer",return_value={}), patch.object(c, "_store",{}), patch.object(c, "_application_windows",return_value=None), patch.object(c, "_programme_sans_raccourci",return_value=None), patch.object(c, "applications_connues",return_value={}):
        with patch("jarvis_musique._piloter_session", return_value="absent") as session:
            test("ouvre Spotify et mets de la musique","open.spotify.com")
            test("lance Deezer puis joue de la musique","deezer.com")
            resultats.append(not session.called)
        test("ouvre Spotify et joue Daft Punk","spotify.com/search/daft punk")
        test("ouvre Deezer puis cherche AC/DC","deezer.com/search/ac/dc")
        test("lance Deezer et mets Stromae","deezer.com/search/stromae")
        test("ouvre Spotify et cherche Bohemian Rhapsody","spotify.com/search/bohemian rhapsody")
        test("ouvre Netflix et mets le film Coco","netflix.com/search?q=coco")
        test("ouvre Spotify et mets le volume à 30","open.spotify.com",True)
    for x in ("ouvre Spotify et joue sur Deezer","ouvre Spotify et mets le PC en veille",
              "ouvre Deezer puis joue du jazz sur la télé","ouvre Spotify et mets un minuteur",
              "n'ouvre pas Spotify et joue du jazz","écris ouvre Spotify et joue du jazz",
              "ouvre Spotify et cherche Queen puis annule","ouvre Spotify et joue Daft Punk et ferme Chrome"):
        resultats.append(c._service_d_abord(x) is None)
    with patch.object(c.jarvis_enfant,"actif",return_value=True):
        ouvrir.reset_mock()
        _, r, effets = b.essayer("ouvre Spotify et cherche Daft Punk")
        resultats.append(not ouvrir.called and not effets and "mode enfant" in str(r))
print(sum(resultats), "/",len(resultats))
sys.exit(0 if all(resultats) else 1)

