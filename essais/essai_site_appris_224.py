"""Le carnet de sites reste distinct de l'apprentissage des phrases."""
import bac_a_sable
from unittest.mock import patch, Mock
import jarvis_apprentissage as a
import jarvis_sites_perso as s

origine = "ouvre roblox"
carnet = {}
ouvrir = Mock()
adresse = "https://exemple.invalid/jeu"
for consigne in ("mémorise ce site comme Roblox", "retiens ce site comme Roblox", "enregistre la page comme Roblox",
                 "ce site c'est Roblox", "oublie le site Roblox", "tu peux mémoriser ce site comme Roblox"):
    b = a.normaliser(consigne)
    assert not a._compatible(origine,b) and not a._compatible(b,origine)
    with patch.object(a, "_invite", return_value=False), patch.object(a, "_lire", return_value={"appris":{origine:b}}):
        assert a.reecrire([origine]) == [origine]
        assert not a._apprenable(origine,b)
assert a._compatible("ouvre roblox","lance roblox")
assert not a._compatible(a.normaliser("ouvre notepad++"), a.normaliser("ouvre notepad"))
assert a.normaliser("ouvre notepad++")==a.normaliser("ouvre notepad plus plus")
with patch.object(s,"lire",return_value=carnet), patch.object(s,"_ecrire",return_value=True) as ecriture:
    assert s.commande("mémorise ce site comme Roblox",lambda:adresse,ouvrir)
    assert len(carnet)==1 and not ouvrir.called
    for commande in ("ouvre roblox", "ouvre-moi Roblox tout de suite", "ouvre roblox maintenant", "ouvre Roblox sur chrome"):
        ouvrir.reset_mock()
        rep=s.commande(commande,lambda:None,ouvrir)
        assert rep and "ouvre" in rep.lower(),(commande,rep)
        ouvrir.assert_called_once_with(adresse)
    assert ecriture.call_count==1
    carnet["roblox maintenant"]={"nom":"Roblox maintenant","adresse":"https://exemple.invalid/autre"}
    s.commande("ouvre roblox maintenant",lambda:None,ouvrir)
    ouvrir.assert_called_with("https://exemple.invalid/autre")
    ouvrir.reset_mock()
    assert s.commande("comment ouvrir roblox",lambda:None,ouvrir) is None and not ouvrir.called
print("OK carnet, correction automatique et apprentissages existants")
