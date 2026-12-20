"""Interruption vocale, signaux artificiels sans périphérique audio."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from jarvis_voix import ReferenceParole

def verifier():
    rng = np.random.default_rng(217)
    a = ReferenceParole()
    voix = rng.integers(-5000,5000,1600,dtype=np.int16)
    assert a.filtrer(voix.tobytes()) == voix.tobytes()
    son = rng.integers(-9000,9000,7200,dtype=np.int16)
    a.ajouter(son[:3000])
    assert a.filtrer(voix.tobytes()) == voix.tobytes()
    assert not a.confirme
    echo = (np.interp(np.arange(1600)*1.5+600,np.arange(len(son)),son)*.7).astype(np.int16)
    def filtre(x):
        return np.frombuffer(a.filtrer(x.tobytes()),np.int16)
    assert np.array_equal(filtre(echo),echo)
    a.ajouter(son[3000:5400])
    echo = (np.interp(np.arange(1600)*1.5+3000,np.arange(len(son)),son)*.7).astype(np.int16)
    assert np.max(np.abs(filtre(echo))) <= 2
    assert a.confirme
    assert np.std(filtre(echo+voix)-voix) < .1*np.std(voix)
    assert np.array_equal(filtre(voix),voix)
    print("8 contrôles réussis")

if __name__ == "__main__":
    verifier()

