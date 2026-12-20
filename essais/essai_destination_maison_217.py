"""Aiguillage maison sur un PC fictif sans installation domotique."""
import sys, os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_maison as h, jarvis_mails, jarvis_reglages, jarvis_appareils
os.environ["LOCALAPPDATA"]=b.DOSSIER
c=b.c
import jarvis_complements as comp, jarvis_demandes175 as fichiers175
ok=[]
def verifier(q,res):
    ok.append(bool(res))
    print("OK" if res else "RATÉ", q)
with patch.object(fichiers175,"chercher_par_nom",return_value=[]) as recherche, patch.object(comp,"trouver_fichiers",return_value=[]) as fichiers, patch.object(h,"charger",return_value=None), patch.object(h,"appel",side_effect=AssertionError("appareil réel interdit")),patch.object(jarvis_mails,"profil_actif",return_value="fictif"):
    for q in ["ouvre les volets du salon","lance l'aspirateur","mets le chauffage à 20 degrés","ouvre le portail","ouvre la fenêtre du salon","mets la climatisation à 19 degrés","ferme les volets de la cuisine","lance le robot aspirateur"]:
        fichiers.reset_mock()
        _, r, effets=b.essayer(q)
        verifier(q, isinstance(r,str) and "pilot" in r and not effets and not c.confirmation_en_attente())
        verifier("aucun fichier consulté",not fichiers.called)
    for q in ["ouvre le portail de la CAF","ouvre la fenêtre Chrome","lance le jeu Portal","mets une chanson sur les volets","ouvre le document chauffage","ouvre le volet de navigation","cherche un robot aspirateur","ouvre le dossier des volets"]:
        verifier(q,c._objet_physique(q) is None)
    recherche.reset_mock()
    for q in ["ouvre les volets du salon","lance le robot aspirateur"]:
        with patch.object(h,"commande",return_value="appareil associé") as associe:
            _, r, effets=b.essayer(q)
            verifier(q,r=="appareil associé" and associe.call_count==1 and not effets)
    _,r,_=b.essayer("ouvre le fichier budget annuel")
    verifier("recherche explicite de fichier",recherche.called and isinstance(r,str))
    import jarvis_apprentissage as auto
    import time
    for a,bis in [("ouvre la lumière du salon","ouvre la porte du salon"),
                  ("monte le son","baisse le son"),("mets le son à 30","mets le son à 70"),
                  ("allume la cuisine","allume le salon"),("ouvre Chrome","ouvre Discord"),
                  ("donne le code du wifi","active le wifi invité")]:
        attente=[]
        for i in range(2):
            auto._dernier.update(phrase=auto.normaliser(a), echec=True, echec_local=True, local=False, quand=time.time(), propose="")
            auto.noter([bis],"C'est fait.",demander_confirmation=attente.append)
        verifier(a,not attente and auto.normaliser(a) not in auto.appris())
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

