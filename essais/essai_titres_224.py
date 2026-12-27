"""Titres fictifs et marques publiques, sans adresse ou extrait d'un utilisateur."""
import sys
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_noms_logiciels as noms
import jarvis_commandes as c
import jarvis_sites_perso as sites
compte=0
def verifier(bon):
    global compte
    assert bon, compte+1
    compte += 1
jeu={"roblox":("Roblox","fictif.lnk")}
for nom in ("reblox","ro blox","roblocks","robloxe","roblocs","rob locks"):
    verifier(noms.titre_entendu(nom,{},jeu)==("roblox",[]))
    verifier(noms.titre_entendu(nom,{nom:("Exact","exact.lnk")},jeu)==(None,[]))
    verifier(noms.titre_entendu(nom,{},{} )==(None,[]))
for nom in ("bloc","cloud","obs","roblox","site","bloque","robe","ouvre roblox studio","roblox 2"):
    verifier(noms.titre_entendu(nom,{},jeu)==(None,[]))
semblables={"galaxie":("Galaxie","a"),"galaxio":("Galaxio","b")}
verifier(len(noms.voisins_ambigus("galaxia",semblables))==2)
verifier(not noms.voisins_ambigus("galaxie",semblables))
with patch.object(c,"_menu_demarrer",return_value=jeu),patch.object(c,"_store",{}),\
     patch.object(c,"_apprendre"),patch.object(c.os,"startfile") as ouvrir:
    for phrase in ("ouvre reblox","lance robloxe","ouvre-moi roblox tout de suite"):
        ouvrir.reset_mock()
        rep=c._commande_ouvrir(phrase)
        verifier(rep and "roblox" in rep.lower())
        ouvrir.assert_called_once_with("fictif.lnk")
    jeu["reblox"]=("Reblox","distinct.lnk")
    c._commande_ouvrir("ouvre reblox")
    ouvrir.assert_called_with("distinct.lnk")
    jeu.clear()
    jeu.update(semblables)
    ouvrir.reset_mock()
    rep=c._commande_ouvrir("ouvre galaxia")
    verifier(rep and "Galaxie" in rep and "Galaxio" in rep and "?" in rep and not ouvrir.called)
carnet={"roblox":{"nom":"Roblox","adresse":"https://exemple.invalid/a"}}
appel=Mock()
with patch.object(sites,"lire",return_value=carnet),patch.object(sites,"_ecrire") as memoriser:
    verifier(sites.commande("ouvre le site reblox",ouvrir=appel))
    appel.assert_called_once_with(carnet["roblox"]["adresse"])
    appel.reset_mock()
    verifier(sites.commande("ouvre reblox",ouvrir=appel) is None and not appel.called)
    carnet["reblox"]={"nom":"Reblox","adresse":"https://exemple.invalid/b"}
    verifier(sites.commande("ouvre le site reblox",ouvrir=appel))
    appel.assert_called_once_with(carnet["reblox"]["adresse"])
    verifier(not memoriser.called)
print(compte,"contrôles réussis, titres et sites en simulation")
