from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
import sys
# Isoler les données avant le premier import, y compris pour les contrôles de date.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_pilotage_windows as pw
assert Path(pw.__file__).resolve().parent == Path(bac.DOSSIER).resolve()

date = datetime(2026, 12, 19, 10)
for n, jour in enumerate(pw._JOURS):
    debut, fin, _ = pw._date_recente(jour, date)
    assert datetime.fromtimestamp(debut).weekday() == n
    assert datetime.fromtimestamp(debut) <= date
    assert datetime.fromtimestamp(fin) - datetime.fromtimestamp(debut) == timedelta(days=1)
a, b, _ = pw._date_recente("la semaine derniere", date)
assert datetime.fromtimestamp(a) == datetime(2026, 12, 7)
assert datetime.fromtimestamp(b) == datetime(2026, 12, 14)
now = datetime.now().timestamp()
a, b, _ = pw._date_recente("la semaine derniere")
with patch.object(pw, "recents", return_value=[("Budget.pdf","A",now),("Projet.pdf","B",a+500)]), patch.object(pw, "_ouvrir") as ouvrir:
    for s in ["comment ouvrir mon dernier PDF", "ouvre mon dernier PDF dans Documents",
              "ouvre mon dernier PDF nommé absent", "ouvre mon dernier PDF de janvier",
              "ouvre mon dernier PDF de lundi ou mardi", "ne pas ouvrir mon dernier PDF"]:
        assert pw.commande_recents(s)
        ouvrir.assert_not_called()
    for s, cible in [("ouvre mon dernier PDF nommé Projet","B"),
                       ("ouvre mon dernier PDF Projet","B"), ("rouvre mon dernier PDF de la semaine dernière","B"),
                       ("Peux-tu ouvrir mon dernier PDF s'il te plaît ?", "A")]:
        ouvrir.reset_mock()
        assert pw.commande_recents(s)
        ouvrir.assert_called_once_with(cible)
print("OK dates, nom, explication, ambiguïté et contraintes inconnues")

# Chaîne complète sur des données isolées. Les noms peuvent changer pendant
# la normalisation, avant même que commande_recents reçoive le texte.
import contextlib
import io
import jarvis_pilotage_windows as module
assert module is pw

debut = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
initial = bac.c.jarvis_comprendre._sujet.copy()
verifications = 0


def verifier(phrase, attendu):
    global verifications
    ouvrir.reset_mock()
    bac.c.jarvis_comprendre._sujet = initial.copy()
    with contextlib.redirect_stdout(io.StringIO()):
        _, reponse, effets = bac.essayer(phrase)
    assert not effets and reponse and not str(reponse).startswith("ERREUR"), (phrase, effets, reponse)
    if attendu is None:
        ouvrir.assert_not_called()
    else:
        ouvrir.assert_called_once_with(attendu)
    verifications += 1


with patch.object(module, "recents") as historique, patch.object(module, "_ouvrir") as ouvrir:
    for label, ext in (("PDF", "pdf"), ("document Word", "docx"),
                       ("tableau Excel", "xlsx"), ("fichier texte", "txt")):
        historique.return_value = [("Clip.mp4", "autre", debut.timestamp())] + [
            (f"Fiche{i}.{ext}", str(i), (debut - timedelta(days=i)).timestamp()) for i in range(8)]
        for periode, delta in (("", 0), (" d'hier", 1), (" d'avant-hier", 2), (" de lundi", debut.weekday())):
            for verbe in ("ouvre", "rouvre", "peux-tu ouvrir", "comment ouvrir", "je ne veux pas ouvrir"):
                attendu = None if verbe in ("comment ouvrir", "je ne veux pas ouvrir") else str(delta)
                verifier(f"{verbe} mon dernier {label}{periode}", attendu)
    historique.return_value = [("Budget.pdf", "B", debut.timestamp()), ("Projet.pdf", "P", debut.timestamp()-50)]
    verifier("ouvre mon dernier PDF nommé Projet", "P")
    verifier("ouvre mon dernier PDF dans Documents", None)
print(f"{verifications} parcours complets réussis")
