"""Une divergence d'écoute ne vaut jamais permission de lancer un logiciel."""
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
    r=c.commande_instantanee([ph], annoncer=lambda *a,**k: None)
    return r
def alternative():
    return c.garder_alternative("Overtromme.","ouvre chrome","Ouvre Chrome !")
liens={"chrome":("Chrome","Chrome.lnk")}
with patch.object(c,"_menu_demarrer",return_value=liens), patch.object(c,"_store",{}), patch.object(profils,"profil_actif",return_value="A") as profil, patch.object(c,"_apprendre"), patch.object(c.os,"startfile") as ouvrir:
    for suite in ["oui","non","oui mais non","profil","expire","change"]:
        c._attente=None
        profil.return_value="A"
        liens["chrome"]=("Chrome","Chrome.lnk")
        ouvrir.reset_mock()
        r=tour(alternative())
        verifier(("question",suite,str(r)[:75]),"Chrome" in str(r) and c.confirmation_en_attente() and not ouvrir.called and not b.bloque)
        if suite=="change":liens["chrome"]=("Chrome","autre.lnk")
        if suite=="expire" and c._attente:c._attente=(c._attente[0],0)
        if suite=="profil":profil.return_value="B"
        r=tour(suite if suite.startswith(("oui","non")) else "oui")
        verifier(("effets",suite,str(r)[:50]),ouvrir.call_count==int(suite=="oui"))
        if ouvrir.called:verifier("lien précis",ouvrir.call_args.args==("Chrome.lnk",))
    for dernier in ["non","ne lance pas","jamais","pas lui","oui","mon code","ferme celui-là","change de profil","ouvre Chrome","si je lance Chrome"]:
        verifier(dernier,type(c.garder_alternative(dernier,"ouvre chrome","ouvre chrome")) is str)
    for v,p in [("ouvre chrome","ouvre chromium"),("ouvre Chrome pro","ouvre Chrome pro"),("lance","lance"),("lance team","lance steam")]:
        verifier((v,p),type(c.garder_alternative("bruit",v,p)) is str)
    for module,nom in [(c.jarvis_enfant,"actif"),(c.jarvis_extras,"invite"),(c,"_dictee_en_cours")]:
        with patch.object(module,nom,return_value=True):
            verifier(nom,not c._proposer_application(alternative()))
    for lien in ["chrome.url","chrome.exe",""]:
        liens["chrome"]=("Chrome",lien)
        verifier(lien,not c._proposer_application(alternative()))
    verifier("texte saisi",not c._proposer_application(str(alternative())))
    liens.clear()
    liens.update(steam=("Steam","Steam.lnk"),steve=("Steve","Steve.lnk"))
    c._attente=None
    ouvrir.reset_mock()
    r=tour(c.garder_alternative("Lance Steve,", "lance steam", "Lance Steam."))
    verifier("homonyme",c.confirmation_en_attente() and "Steam" in str(r) and not ouvrir.called)
    tour("non")
    verifier("refus",not ouvrir.called and not c.confirmation_en_attente())
    del liens["steam"]
    r=tour(c.garder_alternative("Lance Steve,", "lance steam", "Lance Steam."))
    verifier("absent",not c.confirmation_en_attente() and not ouvrir.called and "deux noms" in str(r))
    c._attente=None
    liens["chrome"]=("Chrome","Chrome.lnk")
    tour("Overtromme.")
    verifier("texte ordinaire",not c.confirmation_en_attente() and not ouvrir.called)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

