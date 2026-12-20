"""Volumes fictifs distincts. Une quantité ne doit jamais devenir le nom d'une application."""
import os, sys
from unittest.mock import patch, Mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_pratique as pratique

c = b.c
pc, session = Mock(), Mock()
pc.GetMasterVolumeLevelScalar.return_value = .8
pc.GetMute.return_value = False
app = session.SimpleAudioVolume
app.GetMasterVolume.return_value = .4
erreurs = []
with patch.object(c, "_volume", return_value=pc), patch.object(c, "_garder_volume"), \
     patch.object(pratique, "_sessions_son", return_value=[("spotify", session)]):
    def verifier(t, cible=None, niveau=None):
        pc.reset_mock()
        app.reset_mock()
        _, r, effets = b.essayer(t)
        mesures = [(nom, round(100*x.args[0])) for nom,m in (
            ("pc",pc.SetMasterVolumeLevelScalar), ("app",app.SetMasterVolume)) for x in m.call_args_list]
        if mesures != ([(cible,niveau)] if cible else []) or effets:
            erreurs.append((t, mesures, str(r)[:65], effets))
    for cible, objet, base in (("pc", "le son", 80), ("app", "le volume de spotify", 40)):
        for fraction, proportion in (("moitié", .5), ("un quart", .25), ("trois quarts", .75)):
            de = ("d'" if fraction.startswith("un") else "de ") + fraction
            verifier(f"baisse {objet} {de}", cible, round(base*(1-proportion)))
            verifier(f"augmente {objet} {de}", cible, min(100,round(base*(1+proportion))))
        verifier(f"mets {objet} à moitié", cible, 50)
        verifier(f"règle {objet} au quart", cible, 25)
        verifier(f"mets {objet} aux trois quarts", cible, 75)
    verifier("baisse la musique de moitié", "pc", 40)
    verifier("baisse le son de cinq", "pc", 75)
    verifier("mets le son de spotify à 20", "app", 20)
    verifier("baisse le volume de firefox de moitié")
    verifier("ne baisse pas le son de moitié")
    verifier("baisse le son de moitié, non merci")
for e in erreurs[:10]:
    print(e)
print("Écarts", len(erreurs))
assert not erreurs

