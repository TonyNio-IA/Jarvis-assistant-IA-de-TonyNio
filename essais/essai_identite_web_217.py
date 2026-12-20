"""Profils fictifs. Seule une identité sans ambiguïté autorise l'ouverture."""
import sys, tempfile, os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jarvis_profils_navigateur as p
ok=[]
def check(q,v):
    ok.append(bool(v))
    if not v: print("RATÉ",q)
with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"LOCALAPPDATA":tmp, "APPDATA":tmp}), \
        patch.object(p,"_restreint",return_value=False),patch.object(p.jarvis_web,"navigateur_installe",return_value="navigateur.exe"),patch.object(p,"lancer",return_value=True) as ouvrir:
    for n,mot in enumerate("un deux trois quatre cinq six sept huit neuf".split(),1):
        for k in range(1,10):
            check((mot,k),p._exact("travail "+mot,"Travail "+str(k)) == (n==k))
    with patch.object(p,"profils",return_value=[("Default","nom@example.invalid")]):
        check("unique","@" not in str(p.commande("ouvre Chrome avec mon profil")))
    for nom,voulu,permis in [
        ("Marine","Marin",False),("Anne Marie","Marie Anne",False),("Travail ancien","pro",False),
        ("Travail 2","travail un",False),("École 3","école",False),("Compte 2","deux",True),
        ("Professionnel","boulot",True),("Profil 1","un",True),("Profil 9","neuf",True),
        ("Maison","perso",True),("Léa","lea",True),("Test 1","test deux",False)]:
        with patch.object(p,"profils",return_value=[("Profile 3",nom)]):
            for modele in ["ouvre Chrome avec le profil ","ouvre Gmail dans Chrome avec le profil "]:
                ouvrir.reset_mock()
                rep=p.commande(modele+voulu)
                check((modele,nom,voulu),ouvrir.call_count==int(permis) and bool(rep))
    with patch.object(p,"profils",return_value=[("Default","nom@example.invalid"),("Profile 1","Travail")]):
        for q in ["liste les profils de Chrome","ouvre Chrome avec le profil xyz","ouvre Chrome avec mon profil"]:
            check(q,"@" not in str(p.commande(q)))
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

