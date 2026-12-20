"""Consentement et refus des taquineries par profil. Horloge et personnes fictives."""
from pathlib import Path
import sys, tempfile, atexit
sys.path.insert(0,str(Path(__file__).parent))
import bac_a_sable as b
import jarvis_initiative as i
import jarvis_caractere as c
dossier=tempfile.TemporaryDirectory(prefix="humour217-")
atexit.register(dossier.cleanup)
i._fichier_force=str(Path(dossier.name)/"initiative.json")
profil=["alice"]
jour=[20000]
i._profil=lambda:profil[0]
i._now=lambda:jour[0]*86400+40000
i._empeche=lambda enfant=False,invite=False:enfant or invite
i._deja_programmee=lambda *a:True
c.niveau=lambda:3
c.actif=lambda:True
c.personnage=lambda:"henri"
def tour(t="météo",**kw):
    jour[0]+=1
    return i.apres(t,"Temps sec.",lambda f:None,**kw)
def dire(t):
    return str(b.essayer(t)[1])
for _ in range(5):assert not tour()
assert "habitudes" in dire("tu peux me taquiner sur mes habitudes").lower()
assert not i.categorie("arrête de me taquiner sur la météo")
assert not i.apres("météo","Alerte orange.",lambda f:None)
assert "parapluie" in tour()
assert not i.apres("météo","Temps sec.",lambda f:None)
assert not tour(invite=True)
assert "quel sujet" in dire("ne me taquine plus là-dessus").lower()
assert not tour(enfant=True)
c.personnage=lambda:"denise"
assert "soleil" in tour()
assert "météo" in dire("arrête de me taquiner sur la météo").lower()
assert not tour()
profil[0]="bob"
for _ in range(5):assert not tour()
assert "habitudes" in dire("tu peux me taquiner sur mes habitudes").lower()
assert "soleil" in tour()
c.niveau=lambda:0
assert not tour()
c.niveau=lambda:3
assert "soleil" in tour()  # nouveau clin après la journée en mode sobre
assert "ce sujet" in dire("ne me taquine plus là-dessus").lower()
assert not tour()
profil[0]="alice"
for _ in range(3):tour("les actualités")
assert tour("les actualités")
assert "habitudes" in dire("arrête de me taquiner sur mes habitudes").lower()
assert not tour("les actualités")
assert not tour()
print("OK : deux profils, voix, restrictions, refus et fréquence")
