"""Corrections atomiques des rappels et minuteurs sur données uniquement en mémoire."""
import os,sys,tempfile,time,copy,threading
from pathlib import Path
from unittest.mock import patch
temp=tempfile.TemporaryDirectory()
os.environ["JARVIS_DONNEES_ESSAI"]=temp.name
os.environ["JARVIS_JOURNAL_ESSAI"]=str(Path(temp.name,"test.jsonl"))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jarvis_commandes as c
import jarvis_contexte
bons=[]
def check(n,v):
    bons.append(bool(v))
    if not v: print("RATÉ",n)
qui=["A"]
data=[]
ecritures=[]
def lire(strict=False):return copy.deepcopy(data)
def sauver(liste):
    ecritures.append(copy.deepcopy(liste))
    if erreur[0] and any(x.get("message")=="nouveau" or x.get("message","").startswith("Le minuteur de 12") for x in liste):
        raise OSError("indisponible")
    data[:]=copy.deepcopy(liste)
def nouveau(*a):
    try:c._ajouter_rappel(time.time()+600,"nouveau")
    except c.RappelNonEnregistre:return "indisponible"
    return "fait"
erreur=[False]
with patch.object(c,"_pour_qui",side_effect=lambda:qui[0]),patch.object(c,"_verrou_rappels",threading.RLock()),patch.object(c,"_lire_rappels",side_effect=lire),patch.object(c,"_ecrire_rappels",side_effect=sauver),patch.object(c,"commande_instantanee",side_effect=nouveau),patch.object(time,"sleep"):
    for minuteur in [False,True]:
        def init():
            qui[0]="A"
            erreur[0]=False
            data[:]=[{"quand":time.time()+300,"message":"autre","pour":"B"}]
            c._dernier_minuteur.clear()
            quand=time.time()+180
            message="Le minuteur de 3 minutes est terminé." if minuteur else "ancien"
            c._ajouter_rappel(quand,message,repete=None if minuteur else [2,4])
            if minuteur:c._dernier_minuteur.update(pose=time.time(),duree=180,quand=quand,message=message)
            ecritures.clear()
            return lire()
        def corriger():
            if minuteur:return c._commande_correction_minuteur("non 12 minutes")
            return c._corriger_rappel("nouvel horaire")
        avant=init()
        rep=corriger()
        check("seule écriture",len(ecritures)==1 and len(data)==2 and data[0]==avant[0] and data[1]["quand"]>avant[1]["quand"])
        check("jours conservés",data[1].get("repete")==avant[1].get("repete") if len(data)==2 else False)
        avant=init()
        erreur[0]=True
        rep=corriger()
        check("panne sans perte",data==avant and not any(len(l)<2 for l in ecritures))
        avant=init()
        qui[0]="B"
        corriger()
        check("changement",data==avant and not ecritures)
        avant=init()
        jarvis_contexte.invalider_choix()
        corriger()
        check("session",data==avant and not ecritures)
        avant=init()
        data.append(copy.deepcopy(data[-1]))
        corriger()
        check("doublon ambigu",not ecritures)
        avant=init()
        data[-1]["message"]="autre valeur"
        corriger()
        check("modifié",not ecritures)
print(sum(bons),"/",len(bons))
sys.exit(0 if all(bons) else 1)
