"""Le service peut précéder ou suivre le titre. Aucun site ou lecteur réel."""
from pathlib import Path
import sys
from unittest.mock import patch
from urllib.parse import unquote
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
c=b.c
ok=[]
with patch.object(c.jarvis_web,"ouvrir_devant") as ouvrir, patch.object(c,"_menu_demarrer",return_value={}), patch.object(c,"_store",{}), patch.object(c,"applications_connues",return_value={}), patch.object(c,"_programme_sans_raccourci",return_value=None), patch.object(c,"_application_windows",return_value=None):
    def essayer(q,attendu):
        ouvrir.reset_mock()
        _,r,effets=b.essayer(q)
        urls=[unquote(a.args[0]).lower() for a in ouvrir.call_args_list]
        bon=not effets and len(urls)==1 and urls[0].endswith(attendu) and bool(r)
        ok.append(bon)
        if not bon: print("RATÉ",q,urls,str(r)[:65],str(effets)[:60])
    for service,objet,cible in [("Spotify","Daft Punk","spotify.com/search/daft punk"),("Deezer","AC/DC","deezer.com/search/ac/dc"),("Netflix","Lupin","netflix.com/search?q=lupin"),("Prime Video","Coco","primevideo.com/search/?phrase=coco")]:
        for patron in ["sur {s}, mets {o}","dans {s} cherche {o}","cherche {o} sur {s}","mets sur {s} {o}","je voudrais que tu cherches {o} sur {s}","tu peux mettre {o} sur {s} ?"]:
            essayer(patron.format(s=service,o=objet),cible)
    for phrase in ["sur Spotify, ne joue pas Queen","sur Spotify, joue Queen puis ferme Chrome","sur Spotify joue Mozart sur Deezer","si tu cherches Coco sur Netflix","sur Deezer, baisse le volume","sur Netflix, mets en pause","cherche la météo sur Netflix puis arrête","sur Spotify joue ça","sur Spotify, mets mon PC en veille","ouvre Spotify et mets un minuteur"]:
        ok.append(c._service_d_abord(phrase) is None)
        if not ok[-1]:print("RATÉ",phrase)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
