"""Reprises numériques par la vraie commande avec effets simulés."""
import os,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
bons=[]
for texte in ("mets le volume à 30 % à 18 heures non 40","mets la luminosité à 30 % à 18 heures non 25 heures","mets un minuteur de 5 minutes non 30 %"):
    traitee,reponse,actions=b.essayer(texte)
    bons.append(traitee and "unité" in str(reponse) and not actions)
    if not bons[-1]:print("RATÉ",texte,reponse,actions)
print(sum(bons),"/",len(bons))
sys.exit(0 if all(bons) else 1)
