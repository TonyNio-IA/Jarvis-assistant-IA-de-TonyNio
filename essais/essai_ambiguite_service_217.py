"""Une heure isolée après un ordre d'ouverture peut être un nom mal transcrit."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_mails as profils
c=b.c
ok=[]
def verifier(q,res):
    ok.append(bool(res))
    if not res: print("RATÉ",q)
def tour(ph):
    b.bloque.clear()
    return c.commande_instantanee([ph], annoncer=lambda *a,**k: None)
liens={"deezer":("Deezer","Deezer.lnk"),"seezer":("Seezer","Seezer.lnk")}
with patch.object(c,"_menu_demarrer",return_value=liens), patch.object(c,"_store",{}), patch.object(profils,"profil_actif",return_value="A") as profil, patch.object(c,"_apprendre"), patch.object(c.os,"startfile") as ouvrir, patch.object(c,"_ajouter_rappel") as rappel:
    for phrase, nom in [("lance 10h","Deezer"),("ouvre dix heures","Deezer"),("lance-moi l'application 10 heures","Deezer"),("ouvrir dites heures",""),("ouvre six heures","Seezer")]:
        c._attente=None
        ouvrir.reset_mock()
        r=tour(phrase)
        verifier((phrase,str(r)[:75]), not ouvrir.called and not rappel.called and (nom in str(r) and c.confirmation_en_attente() if nom else True))
        if c.confirmation_en_attente():
            tour("non")
            verifier("refus",not ouvrir.called)
    for suite in ["oui","profil","changement","homonyme"]:
        c._attente=None
        ouvrir.reset_mock()
        profil.return_value="A"
        liens["deezer"]=("Deezer","Deezer.lnk")
        liens.pop("dizer",None)
        if suite=="homonyme": liens["dizer"]=("Dizer","Dizer.lnk")
        r=tour("ouvre 10 heures")
        if suite=="profil":profil.return_value="B"
        if suite=="changement":liens["deezer"]=("Deezer","Autre.lnk")
        if c.confirmation_en_attente():tour("oui")
        verifier(suite,ouvrir.call_count==int(suite=="oui"))
        if ouvrir.called:verifier("lien",ouvrir.call_args.args==("Deezer.lnk",))
    liens.pop("dizer",None)
    for q in ["réveille-moi à dix heures","lance un minuteur de 10 heures","ouvre chrome à dix heures","ne lance pas dix heures","il est dix heures","ouvre le document 10 heures","dix heures"]:
        c._attente=None
        ouvrir.reset_mock()
        r=tour(q)
        verifier(q,"deezer" not in str(r).casefold() and not any("deezer" in str(a).casefold() for a in ouvrir.call_args_list))
print(sum(ok), "/",len(ok))
sys.exit(0 if all(ok) else 1)
