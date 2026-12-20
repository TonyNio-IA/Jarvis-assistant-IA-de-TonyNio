"""Une précision est valable pour un seul tour. Rappels et actions simulés."""
import os,sys,time
from unittest.mock import patch
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_contexte
c=b.c
bons=[]
def check(n,v):
    bons.append(bool(v))
    if not v:print("RATÉ",n)
def liste():
    with c._verrou_rappels:
        return c._lire_rappels(strict=True)
def demander():
    with c._verrou_rappels:
        c._ecrire_rappels([])
    c._derniere_locale.clear()
    _,rep,actions=b.essayer("mets un minuteur de cinq minutes pour le riz, non trente pour cent")
    check("aucun départ", "unité" in str(rep) and not liste() and not actions)
demander()
b.essayer("douze minutes")
rs=liste()
check("minuteur corrigé une seule fois",len(rs)==1 and 700<rs[0]["quand"]-time.time()<=720 and rs[0].get("nom")=="riz")
b.essayer("douze minutes")
check("choix consommé",liste()==rs)
demander()
jarvis_contexte.invalider_choix()
b.essayer("douze minutes")
check("session",not liste())
demander()
with patch.object(c,"_profil_ctx",return_value="autre"):
    b.essayer("douze minutes")
check("autre profil",not liste())
demander()
with patch.object(time,"monotonic",return_value=time.monotonic()+120):
    b.essayer("douze minutes")
check("délai",not liste())
for texte in ["non merci","annule","quelle heure est-il","pas douze minutes","oui","ne le fais pas"]:
    demander()
    b.essayer(texte)
    b.essayer("douze minutes")
    check("interruption "+texte,not liste())
demander()
b.essayer("mets un minuteur de sept minutes pour le four")
rs=liste()
check("autre ordre",len(rs)==1 and rs[0].get("nom")=="four")
demander()
b.essayer("douze minutes ||| quinze minutes")
check("désaccord",not liste())
print(sum(bons),"/",len(bons))
sys.exit(0 if all(bons) else 1)
