"""Cycle alarme, date, catégorie, sélection et propriétaire sur fichier simulé."""
import sys, datetime, time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
c = b.c
ok = []
def verif(condition, texte):
    ok.append(bool(condition))
    if not condition:
        print("RATÉ", texte)
def dire(texte):
    _, r, effets = b.essayer(texte)
    verif(not effets, texte)
    return str(r)
base = [dict(pour="B", message="Il est 9 heures, c'est l'heure de te réveiller.", quand=time.time()+18000),
        dict(pour="A", message="Rappel : garage.", quand=time.time()+12000)]
liste = []
with patch.object(c, "_pour_qui", return_value="A") as personne, patch.object(c, "_lire_rappels", side_effect=lambda strict=False: list(liste)), patch.object(c, "_ecrire_rappels", side_effect=lambda v: liste.__setitem__(slice(None),v)):
    for phrase, j, h, m, objet in [
            ("mets une alarme à sept heures demain matin",1,7,0,""),
            ("programme mon réveil demain matin à 7h30",1,7,30,""),
            ("réveille-moi à 8 heures après-demain matin",2,8,0,""),
            ("mets une alarme à sept heures demain soir",1,19,0,""),
            ("mets une alarme demain soir à 7 heures",1,19,0,""),
            ("mets une alarme demain à 8 heures pour sortir le pain",1,8,0,"sortir le pain"),
            ("mets une alarme à 7 heures demain matin pour sortir le pain",1,7,0,"sortir le pain")]:
        liste[:] = base
        cible = datetime.date.today()+datetime.timedelta(days=j)
        retour = dire(phrase)
        verif(len(liste)==3, (phrase,retour))
        if len(liste)!=3:
            continue
        a=liste[-1]
        date=datetime.datetime.fromtimestamp(a["quand"])
        verif((date.date(),date.hour,date.minute)==(cible,h,m), (phrase,date))
        verif(c._categorie_rappel(a)=="alarme" and a.get("pour")=="A", a)
        verif((objet or "réveiller") in a["message"] and "demain" not in a["message"], a)
        r=dire("quelles sont mes alarmes")
        verif("garage" not in r and "alarme" in r and (objet or "réveiller") in r,r)
        dire("supprime ma dernière alarme")
        verif(liste==base, liste)
    liste[:]=base
    dire("rappelle-moi demain de réparer le réveil")
    personne.return_value="B"
    dire("à 7 heures")
    verif(liste==base, "précision d'une autre personne")
print(sum(ok), "/", len(ok))
sys.exit(0 if all(ok) else 1)
