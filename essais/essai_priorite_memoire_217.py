"""L'état mémoire est lu hors audio et réutilisé entre deux relevés."""
import os, sys, contextlib, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as j
ok=[]
with patch.object(j,"memoire_occupee",side_effect=[94,87,79,98,None,91,84]) as lire, patch.object(j,"_ecrire_mode_leger") as ecrire:
    for t,etat,n in [(0,True,1),(1,True,1),(4.9,True,1),(5,True,2),(10,False,3),
                     (15,True,4),(20,False,5),(21,False,5),(25,True,6),(90,False,7)]:
        actif=j._memoire_sous_pression(t)
        j._ajuster_priorite(t,0,actif)
        bon=actif==etat and lire.call_count==n and (not etat or j._ecoute_prioritaire(t))
        ok.append(bon)
        if not bon: print("RATÉ",t,actif,lire.call_count)
    ok.append(not ecrire.called)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
