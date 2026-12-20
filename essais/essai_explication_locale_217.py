"""Une demande d'explication n'autorise aucune installation ni recherche."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_demandes175 as d
import jarvis_local as local
ok=[]
def verifier(q,res):
    ok.append(bool(res))
    if not res: print("RATÉ",q)
with patch.object(local,"_claude_installe",return_value=True):
    for q in ["Comment installer Steam ?", "comment faire pour installer le logiciel Orbe", "comment puis-je télécharger une application", "explique-moi comment installer Discord","comment installer Epic Games Store"]:
        _,r,effets=b.essayer(q)
        verifier(q,"Microsoft Store" in str(r) and not effets and not b.c.confirmation_en_attente() and not d._installation.get("id"))
for q in ["installe Steam","comment installer mon imprimante","comment installer home assistant","comment installer une étagère","comment installer une application sur android","comment installer jarvis","comment télécharger musique","comment installer demain"]:
    verifier(q,d.aide_installation(d._simple(q)) is None)
with patch.object(local,"_claude_installe",return_value=False), patch.object(local,"_astuce_ia",return_value=""):
    for vous in [True,False]:
        with patch.object(local,"_vous",return_value=vous):
            attente=[]
            appels=[]
            q="comment fonctionne un cadran solaire"
            r=local.sans_claude(q,q,attente.append,appels.append)
            verifier(q,not appels and len(attente)==1 and "Claude" not in str(r) and str(r).startswith(b.SECOURS))
            if attente: attente[0]()
            verifier("recherche seulement après accord",len(appels)==1)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
