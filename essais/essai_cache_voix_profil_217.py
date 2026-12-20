"""Cache des voix simulées. Aucun appel de synthèse, ni sortie audio."""
import sys, tempfile
from pathlib import Path
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable
import jarvis_voix as v
ok = []
def controle(n, cond):
    ok.append(bool(cond))
    if not cond: print("NON",n)
def son(t, varier=False, voix=None):
    if t=="changement":
        v.VOIX="Autre"
    if t=="vitesse":
        v.VITESSE="+10%"
    return np.array([1 if (voix or v.voix_du_moment())=="Adulte" else 2],dtype=np.float32)
with tempfile.TemporaryDirectory() as d, patch.multiple(v, av=True,MOTEUR="edge",DOSSIER_CACHE=d,
        _son_pour=son,VOIX="Adulte",VITESSE="+0%",_cache={}),patch.object(v,"voix_enfant_active",return_value=True) as enfant:
    cle = v.hashlib.md5(b"Adulte|+0%|bonjour").hexdigest()[:16]
    ancien = Path(d)/(cle+".npy")
    np.save(ancien,np.array([2],dtype=np.float32))
    v.preparer(["bonjour"])
    controle("ancien cache conservé", np.load(ancien)[0]==2)
    v._cache.clear()
    Path(v._fichier_phrase("bonjour",v.VOIX,v.VITESSE)).write_bytes(b"illisible")
    with patch.object(v, "_son_pour",side_effect=AssertionError("trop tôt")) as tot:
        reste = v.preparer(["bonjour","autre"],lecture_seule=True)
        controle("corruption différée sans appel",reste==["bonjour","autre"] and not tot.called)
    v.preparer(["bonjour"])
    controle("régénération après corruption",len(list(Path(d).iterdir()))==2)
    controle("préparation en mode enfant", v._cache["bonjour"][0]==1)
    enfant.return_value=False
    v._cache.clear()
    with patch.object(v,"_son_pour",side_effect=AssertionError("cache ignoré")) as fab:
        v.preparer(["bonjour"])
        controle("lecture adulte", not fab.called and v._cache.get("bonjour",[0])[0]==1)
    v.preparer(["changement"])
    controle("ancienne voix écartée", "changement" not in v._cache)
    v.VOIX="Adulte"
    v.preparer(["vitesse"])
    controle("ancien débit écarté", "vitesse" not in v._cache)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

