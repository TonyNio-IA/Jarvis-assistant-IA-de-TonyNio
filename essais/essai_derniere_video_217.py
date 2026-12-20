"""Chaîne et ordre chronologique : aucun premier résultat assimilé à la dernière vidéo."""
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
import bac_a_sable as b
c=b.c
canal="UC"+"a"*22
nom="Moka"
q="mets la dernière vidéo de la chaîne Moka sur YouTube"
def demande(t,fiches,attendu):
    with patch.object(c,"_page_youtube",return_value="fictif") as requete,patch.object(c,"_fiches_youtube",return_value=fiches),patch.object(c.jarvis_web,"ouvrir_devant") as ouvrir:
        _,r,effets=b.essayer(t)
        if c.jarvis_enfant.actif():requete.assert_not_called()
        urls=[a.args[0] for a in ouvrir.call_args_list]
        print(t,r,urls)
        assert not effets and urls==attendu and r and not str(r).startswith("ERREUR")
        return str(r)
bon=("a"*11,"un titre",nom,canal)
autre=("b"*11,"Moka","Autre","UC"+"c"*22)
url="https://www.youtube.com/channel/"+canal+"/videos"
for t in (q,"affiche la vidéo la plus récente de Moka sur YouTube","sur YouTube montre la dernière vidéo de Moka"):
    assert "vérifier" in demande(t,[autre,bon,bon],[url])
for fiches in ([autre],[],[bon,("d"*11,"Copie",nom,"UC"+"b"*22)],[("e"*11,"x",nom,"invalide")]):
    demande(q,fiches,[])
with patch.object(c.jarvis_enfant,"actif",return_value=True),patch.object(c,"_page_youtube",side_effect=AssertionError):
    demande(q,[bon],[])
print("OK : ordre, chaîne, ambiguïté et mode enfant")
