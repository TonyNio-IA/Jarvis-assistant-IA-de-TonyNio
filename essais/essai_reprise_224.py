"""Interruption de mise à jour et reprise unique. Arborescences et offres fictives."""
from pathlib import Path
import tempfile
import hashlib
import io
import json
import os
import sys
import importlib
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with tempfile.TemporaryDirectory() as espace:
    os.environ["JARVIS_DONNEES_ESSAI"] = espace
    import jarvis_maj_coupee as R
    import jarvis_maj as M
    racine = Path(espace)
    M.RESULTAT_DIRECTE = str(racine/R.RESULTAT)
    M.FICHIER_RETOUR = str(racine/"retour.json")
    M._testeur = lambda: False
    M.version_actuelle = lambda: "2.23"
    M.signature_refusee = lambda: ""
    M._forcee_entre = lambda *a: False
    def publication(version="2.24", test=False):
        offre = {"tag_name": "v"+version, "name":"Jarvis", "body":M.MARQUE_FORCEE, "prerelease":test}
        with patch.object(M.urllib.request, "urlopen", side_effect=lambda *a, **k: io.BytesIO(json.dumps(offre).encode())):
            return M.verifier()
    exemple = "jarvis_exemple.py"
    brouillon = "jarvis_nouveau.py"
    donnees = racine/"memoire.json"
    donnees.write_bytes(b'{"exemple":"intact"}')
    empreinte = hashlib.sha256(b"ancienne").hexdigest()
    temoin = racine/R.TEMOIN
    def panne(version="2.24"):
        sauvegarde = racine/R.SAUVEGARDE
        sauvegarde.mkdir(exist_ok=True)
        (sauvegarde/exemple).write_bytes(b"ancienne")
        (racine/exemple).write_bytes(b"nouvelle")
        (racine/brouillon).write_bytes(b"nouveau")
        temoin.write_text(json.dumps({"pid":42,"version":version,"remplaces":{exemple:empreinte},"nouveaux":[brouillon]}))
    def reparer():
        return R.reparer(espace, lambda _:None, lambda _:False)
    panne()
    assert R.reparer(espace,lambda _:None,lambda _:True)=="en cours"
    (racine/R.SAUVEGARDE/exemple).write_bytes(b"illisible")
    assert reparer()=="impossible" and temoin.exists() and not (racine/R.REPRISE).exists()
    panne()
    assert reparer()=="remis" and reparer()=="rien"
    assert (racine/exemple).read_bytes()==b"ancienne" and not (racine/brouillon).exists()
    assert R.etat_reprise(espace,"2.24")=="attente"
    assert publication() and M.forcee
    assert not publication(test=True) and M.disponible is None and not M.forcee
    assert not M._reprise_coupee("2.24",True)
    Path(M.FICHIER_RETOUR).write_text('{"refusee":"2.24"}')
    assert not publication()
    Path(M.FICHIER_RETOUR).unlink()
    with patch.object(M,"signature_refusee",return_value="2.24"):
        assert not publication()
    assert publication()
    assert M._reprise_coupee("2.24",True)
    assert not M._reprise_coupee("2.24",True)
    panne()
    assert reparer()=="remis"
    importlib.reload(R)
    assert R.etat_reprise(espace,"2.24")=="utilisee"
    assert not publication() and publication("2.25")
    assert R.etat_reprise(espace,"2.25")==""
    temoin.write_text(json.dumps({"pid":42,"version":"2.25","remplaces":{},"nouveaux":["memoire.json"]}))
    assert reparer()=="impossible"
    assert donnees.read_bytes()==b'{"exemple":"intact"}'
print("OK — sauvegarde, données, retrait, refus, interruption répétée, redémarrage et version suivante")
