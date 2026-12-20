"""Une correction courte désapprend seulement la dernière association du même profil."""
import os,sys,time
from unittest.mock import patch
sys.path.insert(0,os.path.dirname(__file__))
import bac_a_sable as b, jarvis_apprentissage as a
ok=[]
for mode in ('direct','autre','expire','profil','invite','suite'):
    a._applique.update(phrase="essai fictif",quand=time.time()-(999 if mode=='expire' else 0),profil="autre" if mode=="profil" else a._profil())
    a._dernier["phrase"]="autre commande" if mode=="autre" else "essai fictif"
    with patch.object(a,'oublier_phrase',return_value=True) as oubli,patch.object(a,'_invite',return_value=mode=='invite'):
        local,r,act=b.essayer('non la suivante' if mode=='suite' else 'non pas ça')
        ok.append(local and not act and oubli.call_count==int(mode=='direct'))
        if not ok[-1]:print("NON",mode,r,oubli.call_count)
        b.essayer("non pas ça")
        ok.append(oubli.call_count==int(mode=='direct'))
print(sum(ok),len(ok))
sys.exit(not all(ok))
