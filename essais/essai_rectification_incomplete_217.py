"""Une correction sans cible ne presse pas une touche de lecture à l'aveugle."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_contexte as ctx
from unittest.mock import patch, MagicMock
ok=[]
for phrase in ("non, la suivante","en fait le précédent","euh non, pas ça","non pas celui-là","non, ce n'est pas ça","finalement l'autre","mais non pas celle-ci"):
    v=MagicMock()
    v.GetMasterVolumeLevelScalar.return_value=0.5
    with patch.object(b.c,"_volume",return_value=v):
        b.essayer("monte le son")
        v.reset_mock()
        local,rep,act=b.essayer(phrase)
        bon=local and "?" in rep and not act and not v.method_calls
        ok.append(bon)
        if not bon: print("NON",phrase,rep,act)
for p in ("la suivante","non, la chanson suivante","non merci","non baisse le son","note non pas ça","finalement ferme-la","non, pas ça mais ouvre le navigateur"):
    ok.append(ctx.precision_manquante(p) is None)
print(sum(ok),len(ok))
sys.exit(not all(ok))
