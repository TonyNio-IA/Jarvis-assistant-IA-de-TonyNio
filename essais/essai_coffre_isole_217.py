"""Les deux accès aux fonctions Windows utilisent le même filtre. Aucun accès au vrai coffre."""
import os, sys
from unittest.mock import Mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b

# Une bibliothèque fictive signale tout appel qui aurait atteint Windows.
cible = Mock()
filtre = b._Dll("advapi32", cible)
for nom in ("CredReadW", "CredWriteW", "CredDeleteW", "CredEnumerateW",
            "CredReadA", "CredWriteA", "CredDeleteA", "CredEnumerateA", "CredFree"):
    for f in (getattr(filtre, nom), filtre[nom]):
        avant = len(b.bloque)
        assert not f("fictif")
        assert len(b.bloque) == avant + 1 and nom in b.bloque[-1]
        assert "fictif" not in b.bloque[-1]
assert not cible.mock_calls
assert filtre.autre is cible.autre
print("OK coffre fictif, 18 interceptions et appel ordinaire conservé")

