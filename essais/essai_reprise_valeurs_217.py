"""Une correction orale garde l'unité de sa cible et les autres contraintes."""
import sys,os,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    os.environ["JARVIS_DONNEES_ESSAI"]=d
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    import jarvis_reprise as r
    bons=[]
    def test(avant,valeur,attendu):
        resultat=r.corriger(avant,valeur)
        bons.append(resultat==attendu)
        if not bons[-1]:print("RATÉ",avant,valeur,resultat)
    for sujet in ("volume","son","zoom","éclairage","vitesse","luminosité"):
        a=f"mets le {sujet} à 30 % à 18 heures"
        test(a,"40 %",a.replace("30","40"))
        test(a,"19 heures",a.replace("18","19"))
        test(a,"40",None)
        test(a,"19 h 45",a.replace("18 heures","19 h 45"))
        test(a,"12 minutes",None)
        test(a,"25 heures",None)
        test(a,"19 h 70",None)
        test(a,"0 %",a.replace("30","0"))
        b=f"augmente le {sujet} de 10 % dans 5 minutes"
        test(b,"15 minutes",b.replace("5 minutes","15 minutes"))
        test(b,"20 %",b.replace("10","20"))
        test(b,"15",None)
    test("rappelle-moi à 15 h 30 de partir","à 16 h 45","rappelle-moi à 16 h 45 de partir")
    test("rappelle-moi à 15 h 30 de partir","16 heures","rappelle-moi à 16 heures de partir")
    test("rappelle-moi à 15 h 30 de partir","40",None)
    test("minuteur de 90 minutes","100","minuteur de 100 minutes")
    test("minuteur de 2 heures","10 minutes","minuteur de 10 minutes")
    test("mets le son à 30","40","mets le son à 40")
    bons.append(r.apres_coup("non 9","minuteur de 5 minutes",100,99) is None)
    print(sum(bons),"/",len(bons))
    sys.exit(0 if all(bons) else 1)
