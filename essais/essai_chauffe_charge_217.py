"""Sondes, programmes et mémoire fictifs. Distinguer température et charge."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable
import jarvis_sante_pc as pc

def mesure(valeur):
    return SimpleNamespace(current=valeur)

with patch.object(pc, "processus", return_value=({"AtelierFictif": (61, 100)}, {"ram": 100, "claude_ram": 10})) as proc, \
        patch.object(pc.psutil, "virtual_memory", return_value=SimpleNamespace(total=1000, percent=40)), \
        patch.object(pc.psutil, "sensors_temperatures", create=True) as sondes:
    sondes.return_value = {"coretemp": [mesure(42), mesure(63)], "disque": [mesure(81)]}
    r = pc.commande("quelle est la température du processeur")
    assert "63 degrés" in r and "81" not in r, r
    proc.assert_not_called()
    r = pc.commande("mon ordinateur chauffe")
    assert "63 degrés" in r and "AtelierFictif" in r and "61 %" in r, r
    sondes.side_effect = OSError("sonde inaccessible")
    r = pc.commande("mon pc surchauffe")
    assert "ne peux pas lire" in r and "AtelierFictif" in r and "degrés" not in r, r
    sondes.reset_mock()
    r = pc.commande("quel processus utilise le plus de processeur")
    assert "AtelierFictif" in r, r
    assert "avec Claude" not in r, r
    assert "Claude, que je fais tourner" in pc.gourmands("ram")      # 2.23 (n° 270)
    sondes.assert_not_called()
print("OK température, charge, absence de capteur, processus")
