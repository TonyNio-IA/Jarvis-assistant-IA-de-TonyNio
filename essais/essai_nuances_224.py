"""Vérification de la couleur demandée, de la permission et de la sauvegarde, sans interface réelle."""
import sys
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import tempfile
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable
import jarvis_extras as x
import jarvis_demandes as d
app=SimpleNamespace(COULEURS_VEILLE=())
retours=[]
profil='adulte'
def dire(texte):
    retours.clear()
    return x.nuance_reacteur(texte,retours.append,lambda:profil,lambda:profil in ('enfant','invité'))
n=0
def verifier(cond):
    global n
    assert cond, n+1
    n+=1
with tempfile.TemporaryDirectory() as dossier, patch.object(x,'FICHIER_APPARENCE',str(Path(dossier)/"test.json")), patch.object(x,'_reacteur',return_value=app), patch.object(d,'_ouvrir_reglages',return_value=True) as page:
    for nom,attendu in [('rouge','rouge'),('bleu ciel','bleu'),('vert émeraude','vert'),('violette','violet'),('orange','orange'),('bleu pastel','bleu')]:
        r=dire("Jarvis, mets le réacteur en "+nom)
        verifier(attendu in r and x.theme_actuel()==attendu)
        verifier(tuple(x.PALETTES[attendu])==app.COULEURS_VEILLE)
        verifier(len(retours)==int(' ' in nom))
        app.COULEURS_VEILLE=()
        verifier(x.appliquer_couleur()==attendu and bool(app.COULEURS_VEILLE))
    verifier("Apparence" in retours[0]())
    page.assert_called_once_with("Apparence")
    page.reset_mock()
    for texte in ("mets le réacteur en jaune Pikachu","mets-toi en vert ou bleu","change les effets du réacteur","mets-toi en bleu avec un halo"):
        verifier("garde" in dire(texte) and len(retours)==1 and x.theme_actuel()=="bleu")
    profil="autre"
    verifier("changé" in retours[0]())
    profil="enfant"
    verifier("pas disponibles" in dire("mets-toi en vert") and not retours)
    page.assert_not_called()
    profil="adulte"
    for txt in ("mets la lampe en rouge","passe en veille","mets-toi en pause","mets-toi en vert puis ouvre le jeu","ne mets pas le réacteur en violet"):
        verifier(dire(txt) is None and not retours)
    verifier(x.enregistrer_theme("vert forêt",["#235417","#99FF4A","#127231"])[0])
    verifier("vert forêt" in dire("mets-toi en vert forêt") and not retours and x.theme_actuel()=="vert forêt")
    with patch.object(x,'_ecrire_apparence',return_value=False):
        verifier("pas pu enregistrer" in dire("mets-toi en rouge") and x.theme_actuel()=="vert forêt")
    with patch.object(x,'_reacteur',return_value=None):
        verifier("vérifier" in dire("mets-toi en orange"))
print(f"{n} réussis, 0 ratés")
