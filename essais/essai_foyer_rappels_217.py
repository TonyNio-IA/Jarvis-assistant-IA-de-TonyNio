"""Rappels du foyer, du profil et d'une autre personne. Aucun fichier réel."""
from pathlib import Path
import sys,time
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_foyer as F
import jarvis_profils as P
c=b.c
ok=[]
def verifier(v, msg):
    ok.append(bool(v))
    if not v: print("RATÉ", msg)
def dire(texte):
    _,r,effets=b.essayer(texte)
    verifier(not effets,(texte,effets,str(r)[:75]))
    return str(r)
liste=[dict(quand=time.time()+18000,message="Rappel : ancien.")]
with patch.object(F,"_joueurs",return_value=[("","Alix",False),("sam","Sam",False)]), patch.object(c,"_pour_qui",return_value="Alix") as personne, patch.object(c,"_lire_rappels",side_effect=lambda strict=False:list(liste)), patch.object(c,"_ecrire_rappels",side_effect=lambda v:liste.__setitem__(slice(None),v)):
    r=dire("rappelle-moi demain à 8 heures de téléphoner")
    verifier(len(liste)==2 and liste[-1].get("pour")=="Alix",r)
    r=dire("rappelle-nous demain à 9 heures de sortir le pain")
    verifier(len(liste)==3 and liste[-1].get("foyer") and not liste[-1].get("pour") and "pain" in liste[-1]["message"],r)
    r=dire("rappelle à Sam demain à 10 heures de prendre le train")
    verifier(len(liste)==4 and liste[-1].get("pour")=="Sam" and "train" in c._message_pour(liste[-1]) and "Sam" in c._message_pour(liste[-1]),r)
    r=dire("rappelle à toute la famille demain de sortir le chien")
    verifier("heure" in r and len(liste)==4,r)
    r=dire("à 11 heures")
    verifier(len(liste)==5 and liste[-1].get("foyer") and "chien" in liste[-1]["message"],r)
    personne.return_value="Sam"
    r=dire("liste mes rappels")
    verifier(all(m in r for m in ("ancien","train","pain","chien")) and "téléphoner" not in r,r)
    avant=list(liste)
    dire("rappelle à Zola demain à 8 heures de partir")
    verifier(liste==avant,"inconnu")
    dire("rappelle-nous demain de ranger les outils")
    personne.return_value="Alix"
    dire("à 12 heures")
    verifier(liste==avant,"changement de profil")
    for qui in ("-nous", " à Sam"):
        r=dire("rappelle"+qui+" demain à 13 heures de sortir la poubelle")
        verifier(len(liste)==len(avant)+1,r)
        r=dire("annule")
        verifier(liste==avant,("annulation",r))
    with patch.object(c.jarvis_extras,"invite",return_value=True):
        dire("rappelle-nous demain à 9 heures de partir")
        verifier(liste==avant,"invité")
    with patch.object(c.jarvis_enfant,"actif",return_value=True):
        dire("rappelle à Sam demain à 9 heures de partir")
        verifier(liste==avant,"enfant")
print(sum(ok),"/",len(ok))
sys.exit(int(not all(ok)))
