"""La recherche accélérée garde tous les points et l'ordre du classement."""
import os
import sys
import tempfile
from pathlib import Path
racine = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(racine))
with tempfile.TemporaryDirectory(prefix="recherche_mots_224_") as tmp:
    os.environ.update(JARVIS_DONNEES_ESSAI=tmp, JARVIS_ESSAI_DONNEES_VIERGES="1")
    import jarvis_recherche_reglages as R
    index = [("Micro et sons", "Son"), ("Fenêtres du réacteur", "Apparence"),
             ("Micros et casques", "Son"), ("Agenda", "Comptes"), ("Couleurs", "Apparence"),
             ("Ouvrir des fenêtres", "Aide"), ("Musique et casque", "Son")]
    index.extend([("Test du micro numéro "+str(i), "Son") for i in range(60)])
    fiches = [R.Fiche(t, p, "", t, t) for t, p in index]
    recherches = ["micro", "micros", "mirco", "mic", "test du micro", "micrô numéro", "micro micro",
                  "couler", "coleur", "fenetr", "fenêtre", "agenda", "AGENDA", "inexistant", "musique",
                  "casque micro", "réacteur", "0", "écran", "l'agenda", "maison"]
    for requete in recherches:
        v = R.mots(requete)
        notes, tailles = R._poids_224(v, index, fiches)
        for i, f in enumerate(fiches*2):
            assert notes.get(i,0) == sum(R._note(m, f.mots, f.racines) for m in v), (i,requete)
            assert tailles[i] == len(f.mots)
    assert len(R.chercher("micro", index, fiches=fiches)) >= 62
    for adulte in [True,False,True,False]:
        permis = [x for x in index if adulte or x[1]!="Comptes"]
        selection = [f for f in fiches if adulte or f.page!="Comptes"]
        assert bool(R.chercher("agenda", permis, fiches=selection)) == adulte
    print("OK  Classement, accents, fautes de frappe, doublons, changement de profil et recherche au-delà du 30e résultat.")
