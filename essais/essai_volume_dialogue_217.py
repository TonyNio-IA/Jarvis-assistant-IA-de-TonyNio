"""Les réglages successifs partent du niveau précédent. Pas d'accès au son physique."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_commandes as c
class Sortie:
    def __init__(self):
        self.niveau=50
        self.muet=False
    def GetMasterVolumeLevelScalar(self):
        return self.niveau/100
    def GetMute(self):
        return self.muet
    def SetMute(self,m,*args):
        self.muet=bool(m)
    def SetMasterVolumeLevelScalar(self,v,*args):
        self.niveau=round(v*100)
ok=[]
for dialogue in (
    (("baisse le volume de cinq pour cent",45),("encore un peu",43),("remets-le comme avant",45)),
    (("baisse le volume du pc de cinq points",45),("encore un peu",43),("remets-le comme avant",45)),
    (("baissez le volume du pc de cinq pour cent",45),("encore un peu",43)),
    (("augmente le son de l'ordinateur de sept points",57),),
    (("monte le volume du système à quarante pour cent",40),),
    (("monte le son à 65",65),("baisse-le de cinq",60)),
    (("monte le son de 5 %",55),("baisse-le de deux",53)),
    (("monte le son de 4",54),("encore vingt et un",75)),
    (("monte le son de 4",54),("encore 6 %",60)),
    (("monte le son de 10",60),("baisse-le de cinq",55)),
    (("monte le son",60),("augmente encore",70)),
    (("monte le volume à 65",65),("encore cinq",70)),
    (("baisse le son à 35 pour cent",35),("encore deux",33)),
    (("monte le son de 5 %",55),("encore cinq",60)),
    (("monte le son de vingt et un",71),("encore quatre",75)),
    (("mets le volume à 30 pour cent",30),("un peu plus fort",40)),
    (("mets le son à 20",20),("augmente encore de cinq",25)),
    (("baisse le son de 5",45),("encore",40),("annule ta dernière action",45)),
    (("augmente le volume de 5",55),("encore deux",57),("encore trois",60)),
    (("monte le volume à 95",95),("encore dix",100)),
    (("baisse le volume à 5",5),("encore dix",0)),
):
    v=Sortie()
    with patch.object(c,"_volume",return_value=v):
        for phrase,niveau in dialogue:
            local,rep,act=b.essayer(phrase)
            bon=local and v.niveau==niveau and not act
            ok.append(bon)
            print("OK" if bon else "RATE",phrase,niveau,v.niveau,rep,act)
import jarvis_contexte as ctx
for age,avant,apres in ((10,"p","q"),(999,"p","p")):
    ok.append(ctx.reecrire("encore cinq","monte le son à 60",age,avant,apres) is None)
for t in ("monte le son de la télé de vingt et un","monte le son de la télé à 60 %"):
    r=ctx.reecrire("encore cinq",t,2,"p","p")
    ok.append(r==("commande","monte le son de la télé de 5"))
    print(r)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)