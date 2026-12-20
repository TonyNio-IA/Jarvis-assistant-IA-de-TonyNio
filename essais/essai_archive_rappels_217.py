"""Suppression puis recréation : aucun rappel privé hérité. Uniquement des fichiers fictifs."""
import json
from pathlib import Path
import sys
import tempfile
import time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_profils as p
import jarvis_coffre as coffre

c = b.c
for chemin in (p.FICHIER, p.DOSSIER, c.FICHIER_RAPPELS):
    assert Path(chemin).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
p.PRINCIPAL.update(prenom="Iris", nom="Iris")
quand = time.time() + 7200
famille = {"quand": quand, "foyer": True, "message": "pain"}
autre = {"quand": quand, "pour": "Iris", "message": "course"}
prives = [{"quand": quand, "pour": "Lina", "message": "visite", "repete": [1]},
          {"quand": quand, "pour": "Lina", "message": "Le minuteur du thé", "nom": "thé"}]
initial = [famille, *prives, autre]
with patch.object(coffre, "retirer") as retirer, patch.object(c.jarvis_rappels_windows, "a_change"):
    ident = p._creer("Lina", False)
    assert ident
    c._ecrire_rappels(initial)
    with patch.object(c, "_lire_rappels", side_effect=PermissionError()):
        refus = p._supprimer(ident)
    assert ident in p._lire() and not retirer.called, "profil supprimé malgré un fichier inaccessible"
    assert c._lire_rappels() == initial
    with patch.object(p.os, "fsync", side_effect=OSError("écriture impossible")):
        refus = p._supprimer(ident)
    assert ident in p._lire() and c._lire_rappels() == initial and not retirer.called
    with patch.object(p, "_ecrire", side_effect=PermissionError()):
        refus = p._supprimer(ident)
    assert ident in p._lire() and c._lire_rappels() == initial and not retirer.called
    p._supprimer(ident)
    assert ident not in p._lire()
    assert c._lire_rappels() == [famille, autre]
    archives = list((Path(p.DOSSIER)/"_supprimes").glob("lina-*/rappels_prives*.json"))
    assert archives and all(json.loads(f.read_bytes()) == prives for f in archives)
    assert p._creer("Lina", False) == ident
    p.activer(ident)
    assert c.prochain_rappel()[2] == "pain"
    assert c._lire_rappels() == [famille, autre]
print("OK : verrou, retour sur échec, archivage, conservation du foyer et recréation.")

