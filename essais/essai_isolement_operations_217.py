"""Vérifier l'isolement sans jamais disposer d'une cible ou d'une clé réelle."""
import os,sys,socket,winreg
from unittest.mock import Mock
sys.path.insert(0,os.path.dirname(__file__))
# Ces doublures remplacent les accès AVANT l'import du bac, même en cas de régression.
sentinelle=Mock(side_effect=AssertionError("accès non intercepté"))
ops=[(socket.socket,"sendto")]
ops.extend((winreg,n) for n in ("CreateKey","CreateKeyEx","DeleteKey","DeleteKeyEx","SetValue","SetValueEx","DeleteValue","SaveKey","LoadKey"))
ops=[(obj,n) for obj,n in ops if hasattr(obj,n)]
for obj,n in ops:
    setattr(obj,n,sentinelle)
import bac_a_sable as b
ok=[]
for obj,n in ops:
    b.bloque.clear()
    sentinelle.reset_mock()
    try:
        getattr(obj,n)(None,"fictif")
    except OSError:
        pass
    except AssertionError:
        pass
    ok.append(not sentinelle.called and len(b.bloque)==1 and "fictif" not in b.bloque[0])
    if not ok[-1]:print("NON",n)
print(sum(ok),len(ok))
sys.exit(not all(ok))
