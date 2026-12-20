"""Diagnostic local sans ouvrir ou modifier un périphérique."""
import sys,time,types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_local as local
ok=[]
def verifier(q, condition):
    ok.append(bool(condition))
    if not condition: print("RATÉ",q)
hote=types.SimpleNamespace(micro_coupe=False)
with patch.dict(sys.modules, {"jarvis_claude":hote}):
    for coupe, age, son, pertes, attendu in [
            (False, None, None, None, "confirmer"),
            (True, 0, 0, None, "coup"),
            (False, 50, 50, None, "récent"),
            (False, 0, 40, None, "silenc"),
            (False, 0, 0, 1, "perte"),
            (False, 0, 0, 90, "signal"),
            (False, 0, 0, None, "signal")]:
        hote.micro_coupe=coupe
        for phrase in ("est-ce que mon microphone fonctionne correctement", "vérifie mon micro", "mon micro marche"):
            instant=time.monotonic()
            hote._etat_capture=tuple(instant-x if x is not None else None for x in (age,son,pertes))
            _, r, effets=b.essayer(phrase)
            verifier((phrase,attendu,str(r)[:85],str(effets)[:45]), attendu in str(r).casefold() and not effets and hote.micro_coupe==coupe)
    for q in ("active mon micro","mon micro ne marche pas","le micro-ondes marche","quel micro tu utilises"):
        verifier(q,not local._conversation(local._phrase(q)))
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
