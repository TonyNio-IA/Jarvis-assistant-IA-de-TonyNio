"""Habitudes et routines de deux profils successifs portant le même prénom."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_profils as P
import jarvis_initiative as I
import jarvis_routines as R
import jarvis_routines_prog as RP

ok = []
def verifier(v, texte):
    ok.append(bool(v))
    print("OK" if v else "NON", texte)

with tempfile.TemporaryDirectory() as dossier:
    R.FICHIER = os.path.join(dossier, "r.json")
    RP.FICHIER = os.path.join(dossier, "p.json")
    I._chemin = lambda: os.path.join(dossier, "i.json")
    P._actif = P._auteur_actif = "alix"
    P._lire = lambda: {"alix": {"prenom": "Alix"}}
    R._garder("Alix", "routine", ["météo"])
    RP.programmer("Alix", "routine", heure="08:30")
    RP.regler_actif(True, "Alix")
    attente = []
    I.habitude = lambda *a: ("08:00", [0,1,2], "matin")
    I.apres("les actualités", "Réponse.", attente.append)
    verifier(len(attente)==1, "proposition en attente")
    verifier(I._notees("alix", I._now()), "habitude originale")
    P._auteur_actif = "alix:deux"
    verifier("aucune habitude" in (I.commande("qu'est-ce que je te demande le plus souvent") or "").lower(), "lecture séparée")
    verifier(not R.routines(), "routines séparées")
    verifier(not RP.actif() and not RP.taches(), "programmation séparée")
    if attente:
        attente[0]()
    verifier(not R.routines(), "confirmation tardive sans effet")
    verifier(I.oublier()==0, "oubli limité")
    I.apres("quelle est la météo", "Réponse.", attente.append)
    verifier(I.oublier()==1, "nouvelle habitude effaçable")
    P._auteur_actif = "alix"
    verifier(I._notees("alix", I._now()), "historique initial préservé")
    verifier(list(R.routines())==["routine"] and RP.actif() and list(RP.taches())==["routine"], "automatisations initiales préservées")
print(sum(ok), "/", len(ok))
sys.exit(int(not all(ok)))
