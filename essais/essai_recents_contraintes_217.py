"""Classement et contraintes dans un dossier Windows Recent entièrement fictif."""
import datetime
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import jarvis_pilotage_windows as pw

with tempfile.TemporaryDirectory() as temporaire, \
        patch.object(pw, "_dossier_recent", return_value=temporaire), \
        patch.object(pw, "_ouvrir") as ouvrir:
    hier = datetime.datetime.now().replace(hour=10, minute=0, second=0, microsecond=0) - datetime.timedelta(days=1)
    def ajouter(nom, delta):
        cible = Path(temporaire) / (nom + ".lnk")
        cible.touch()
        instant = (hier + datetime.timedelta(hours=delta)).timestamp()
        os.utime(cible, (instant, instant))
        return str(cible)

    def demander(q, cible=None):
        ouvrir.reset_mock()
        r = pw.commande_recents(q)
        if cible:
            ouvrir.assert_called_once_with(cible)
        else:
            ouvrir.assert_not_called()
        assert r, q
        return r

    ancien = ajouter("Archive.PDF", -24)
    notes = ajouter("Notes.txt", 1)
    feuille = ajouter("Budget.xlsx", 0)
    film = ajouter("Clip.mp4", 2)
    assert [r[1] for r in pw.recents()] == [film, notes, feuille, ancien]
    demander("ouvre mon dernier PDF d'hier")
    demander("ouvre le dernier document Word")
    demander("ouvre mon dernier PDF", ancien)
    demander("ouvre mon dernier document", notes)
    demander("ouvre mon dernier fichier", film)
    demander("ouvre le dernier tableau Excel", feuille)
    demander("ouvre le dernier document Word ou PDF")
    ajouter("Autres notes.txt", 1)
    r = demander("ouvre mon dernier document")
    assert "Notes.txt" in r and "Autres notes.txt" in r
    print("OK classement, ordre, date, formats, absence et égalité")
