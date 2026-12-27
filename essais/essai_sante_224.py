"""Diagnostic partiel, panne et budget de temps. Aucun appel de matériel ou de service."""
import sys
import os
from pathlib import Path
from unittest.mock import patch
racine = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(racine), str(racine / "essais")]
import bac_a_sable
import jarvis_sante as s

def echec():
    raise RuntimeError("essai interrompu")

def tester():
    verifs = (("Micro", lambda: (s.OK,"bon")), ("Son", echec), ("Réseau", lambda: (s.ERREUR, "indisponible")))
    with patch.object(s,"VERIFICATIONS",verifs):
        liste = s.diagnostic()
        assert liste[1][1] == s.INCONNU and liste[0][1] == s.OK and liste[2][1] == s.ERREUR
    assert "Tout va bien" in s.resume(liste[:1])
    assert "Tout va bien" not in s.resume([])
    assert "Tout va bien" not in s.resume(liste[:2]) and "Son" in s.resume(liste[:2])
    assert "Réseau" in s.resume(liste) and "Son" in s.resume(liste)
    assert "À surveiller" in s.resume([("Jarvis", s.ATTENTION, "à vérifier")])
    class Lent:
        def __init__(self, **kw): pass
        def start(self): pass
        def join(self,timeout): durees.append(timeout)
    durees = []
    with patch.object(s, "VERIFICATIONS", verifs), patch.object(s.threading,"Thread",Lent), \
            patch.object(s.time,"monotonic",side_effect=[0,0,6,6]):
        assert all(e==s.INCONNU for n,e,d in s.diagnostic())
    assert durees == [6,0,0]
    print("Diagnostic incomplet signalé, erreurs et délais vérifiés.")
tester()
