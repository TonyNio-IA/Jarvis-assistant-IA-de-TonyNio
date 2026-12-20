"""Les lanceurs dont la bibliothèque est inaccessible ne s'ouvrent qu'après un accord précis."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent))
import bac_a_sable as b
c=b.c
ok=[]
def verifier(t,v):
    ok.append(bool(v))
    if not v:print("RATÉ",t)
menu={}
def dire(t):
    b.bloque.clear()
    r=c.commande_instantanee([t],annoncer=lambda *a,**k:None)
    effets=list(b.bloque)
    verifier("aucun autre effet "+t,not effets)
    return str(r)
with patch.object(c,"_menu_demarrer",return_value=menu),patch.object(c,"_store",{}),patch.object(c.os,"startfile") as ouvre,patch.object(c,"applications_connues",return_value={}),patch.object(c.jarvis_extras,"invite",return_value=False) as invite,patch.object(c.jarvis_enfant,"actif",return_value=False) as enfant:
    for nom in ["EA app","Xbox","Battle.net"]:
        path=str(Path(b.DOSSIER,nom+".lnk"))
        Path(path).touch()
        menu.clear()
        menu[c._sans_accents(nom)]=(nom,path)
        phrase="lance le jeu nova sur "+nom.lower()
        def demander():
            c._annuler_confirmation()
            ouvre.reset_mock()
            msg=dire(phrase)
            verifier(nom+" proposé",c.confirmation_en_attente() and nom.lower() in msg.lower() and not ouvre.called)
        demander()
        dire("oui")
        verifier(nom+" ouvert",ouvre.call_count==1 and ouvre.call_args.args==(path,))
        dire("oui")
        verifier(nom+" une fois",ouvre.call_count==1)
        demander()
        dire("non")
        dire("oui")
        verifier(nom+" refus",not ouvre.called)
        demander()
        menu.clear()
        dire("oui")
        verifier(nom+" disparu",not ouvre.called)
        dire(phrase)
        verifier(nom+" indisponible",not c.confirmation_en_attente() and not ouvre.called)
        menu[c._sans_accents(nom)]=(nom,path)
        demander()
        with patch.object(c,"_profil_ctx",return_value="autre"):
            dire("oui")
        verifier(nom+" profil",not ouvre.called)
        demander()
        dire("oui mais non")
        verifier(nom+" accord incertain",not ouvre.called)
        demander()
        with patch.object(c.time,"monotonic",return_value=c.time.monotonic()+120):
            dire("oui")
        verifier(nom+" accord périmé",not ouvre.called)
        demander()
        with patch.object(c.os,"startfile",side_effect=OSError) as panne:
            message=dire("oui")
            verifier(nom+" échec annoncé",panne.call_count==1 and "pas pu" in message)
        demander()
        menu[c._sans_accents(nom)]=(nom,"https://exemple.invalid")
        dire("oui")
        verifier(nom+" cible non locale",not ouvre.called)
        menu[c._sans_accents(nom)]=(nom,path)
        for garde in (invite,enfant):
            demander()
            garde.return_value=True
            dire("oui")
            garde.return_value=False
            verifier(nom+" protection",not ouvre.called)
    menu.clear()
    c._store["xbox"]=("Xbox",r"shell:AppsFolder\Test.Editeur_123!Client")
    dire("lance nova via xbox")
    ouvre.reset_mock()
    dire("oui")
    verifier("application Windows",ouvre.call_count==1 and ouvre.call_args.args==(c._store["xbox"][1],))
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
