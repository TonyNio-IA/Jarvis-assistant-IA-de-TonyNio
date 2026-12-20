"""Le verbe convertir est traité de la même façon dans les deux familles d'unités."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
ok=[]
for intro in ('peux-tu','pouvez-vous me','tu peux','pourrais-tu me','vous pouvez','pourriez-vous'):
    for n in (1,7,23,48):
        for a,z,f in [('heure','minutes',60),('minute','secondes',60),('kilomètre','mètres',1000),('jour','heures',24)]:
            p=f"{intro} convertir {n} {a}{'s' if n!=1 else ''} en {z}"
            local,r,act=b.essayer(p)
            ok.append(local and f"{n*f} {z}" in r and not act)
            if not ok[-1]:print("NON",p,r)
print(sum(ok),len(ok))
sys.exit(not all(ok))
