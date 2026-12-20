"""Centre 2.17 : commandes naturelles et confidentialité, sans service réel."""
import os,sys,time
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).parent))
import bac_a_sable as b
import jarvis_mails as mail, jarvis_demandes175 as ins, jarvis_box as box
import jarvis_contexte as ctx, jarvis_web as web, jarvis_pilotage_windows as win
import jarvis_personnalite as pers, jarvis_locuteur as voix
ok=[]
def check(bon,nom):
    ok.append(bool(bon))
    if not bon:
        print("NON",nom)
def dire(s):
    b.bloque.clear()
    b.c._attente=None
    return str(b.c.commande_instantanee([s]) or "")
with patch.object(ins,"_premier_resultat",side_effect=lambda nom:(nom,"Editeur.Test")) as f, patch.object(ins,"_winget") as wing:
    for nom,phrase in [("discord","Peux-tu installer le programme de Discord ?"),("steam","Est-ce que tu peux m'installer le programme Steam ?"),("obs","Je voudrais que tu installes le logiciel OBS")]:
        rep=dire(phrase)
        check(f.called and f.call_args.args==(nom,) and "confirmer" in rep,(phrase,rep))
        ins._installation["id"]=None
    for s in ("ne m'installe pas Discord","je ne veux pas que tu installes Steam","comment installer le programme VLC"):
        f.reset_mock()
        ins.installer_programme(s.lower())
        check(not f.called,s)
    check(not wing.called,"aucune installation")
with patch.object(ins, "_premier_resultat", return_value=("Firefox", "Test.Firefox")), \
     patch.object(ins, "_winget") as catalogue, patch("threading.Thread.start") as lancer:
    import jarvis_permissions as permissions
    with patch.object(permissions, "session_historique", return_value=("test", "A")) as session:
        for cas in ("autre sujet", "autre profil", "refus", "normal"):
            session.return_value = ("test", "A")
            lancer.reset_mock()
            ins._installation["id"] = None
            check("confirmer" in dire("installe firefox"), "question " + cas)
            if cas == "autre sujet":
                dire("quelle heure est-il")
            if cas == "autre profil":
                session.return_value = ("test", "B")
            if cas == "refus":
                ins.installer_programme("non")
            ins.installer_programme("oui")
            ins.installer_programme("oui")
            check(lancer.call_count == int(cas == "normal") and not catalogue.called, "confirmation unique " + cas)
with patch.object(mail,"_connexion") as connexion:
    boite=connexion.return_value
    boite.search.return_value=("OK",[b"1 2 3 4"])
    boite.fetch.return_value=("OK",[(b"",b"Subject: "+s+b"\r\n\r\n") for s in (b"Facture Avril",b"Relance de facture",b"Paiement valide",b"Invitation privee")])
    for s in ("Organise mes mails et ma facturation","Montre-moi mes factures reçues par mail","Trie mes courriels"):
        r=dire(s)
        check("indicatif" in r and "1 facture" in r and "1 relance" in r and "1 paiement" in r and "Invitation" not in r,(s,r))
        check("BODY.PEEK" in boite.fetch.call_args.args[1] and boite.logout.called,"lecture seule")
    check(not boite.store.called and not boite.copy.called and not boite.expunge.called,"aucune modification")
    connexion.reset_mock()
    for e,i in [(True,False),(False,True)]:
        check(mail.tri_courrier("organise mes mails",e,i) and not connexion.called,"profil protégé")
    check(not mail.tri_courrier("ne classe pas mes mails") and not connexion.called,"refus de tri")
    boite.search.return_value=("NO",[])
    check("pas pu" in mail.tri_courrier("organise mes mails"),"erreur serveur")
with patch.object(box,"_passerelle_locale",return_value="192.168.10.1") as route,patch.object(web,"ouvrir_devant") as ouvrir,patch.object(box,"operateur",return_value="orange"):
    for s in ("Affiche-moi la page du routeur","Peux-tu aller sur ma Lightbox ?"):
        ouvrir.reset_mock()
        r=dire(s)
        check(ouvrir.called and ouvrir.call_args.args==("http://192.168.10.1/",),(s,r))
    ouvrir.reset_mock()
    check(box.acces_local("ouvre la page du routeur",True) and not ouvrir.called,"accès restreint")
    check(not box.acces_local("ne va pas sur la box",False) and not ouvrir.called,"refus")
    check("liste" in dire("Peux-tu me donner la liste des appareils connectés sur ma box") and not ouvrir.called,"pas de liste inventée")
    check("titre" in dire("lance-moi un film sur Netflix").lower() and not ouvrir.called,"choix manquant")
    r=dire("une comédie")
    check(ouvrir.called and "netflix.com" in ouvrir.call_args.args[0],("service précisé",r))
dire("effectue une recherche de mise à jour")
for s in ("je parle pas de toi mais de Windows","lance la recherche de mise à jour"):
    r=dire(s)
    check("Windows Update" in r and "github" not in str(b.bloque).lower(),(s,r))
with patch.object(pers,"_regler") as reg:
    check("bref" in dire("peux-tu répondre par des réponses plus simples") and reg.called,"bref")
    check("plus" in dire("arrête de dire mon nom après chaque phrase"),"titre")
check("accord" in dire("peux-tu identifier ma voix"),"accord vocal")
check(ctx.gestion_tour("montre-moi notre dernière conversation")=="repeter","répétition")
with patch.object(win,"recents",return_value=[("image.png","Z:/inexistant",time.time()-86400),("hors.pdf","",time.time()-86400)]):
    r=dire("retrouve mon image créée hier")
    check("image.png" in r and "hors.pdf" not in r and not b.bloque,r)
check("confirmation" in dire("peux-tu envoyer la recette"),"précision avant envoi")
with patch.object(mail,"_connexion") as cn, patch.object(mail,"cible",return_value="test"), \
        patch.object(mail,"identifiants",return_value=("test","")), patch.object(mail,"_serveur",return_value="test"):
    boite=cn.return_value
    boite.capabilities=("MOVE",)
    boite.response.return_value=("UIDVALIDITY",[b"1"])
    boite.list.return_value=("OK",[None])
    boite.create.return_value=("OK",[])
    def uid_test(cmd,*args):
        if cmd=="SEARCH": return "OK",[b"12 13 14"]
        if cmd=="FETCH": return "OK",[(b"1 (UID 12 BODY",b"Subject: Facture 123"),(b"2 (UID 13 BODY",b"Subject: Relance facture"),(b"3 (UID 14 BODY",b"Subject: Bonjour")]
        return "OK",[]
    boite.uid.side_effect=uid_test
    phrase="Range mes mails de factures dans le dossier Factures"
    actions=[]
    for e,i in [(True,False),(False,True)]:
        check(mail.tri_courrier(phrase,e,i,actions.append) and not cn.called,"protection")
    check("confirmer" in mail.tri_courrier(phrase,False,False,actions.append) and not boite.create.called and len(actions)==1,"attente")
    boite.response.return_value=("UIDVALIDITY",[b"2"])
    check("annulé" in actions.pop()() and not boite.create.called,"nouvelle boite")
    mail.tri_courrier(phrase,False,False,actions.append)
    check("effectué" in actions.pop()() and boite.uid.call_args.args==("MOVE",b"12","Factures"),"classement cible")
    boite.capabilities=()
    check("Aucun mail déplacé" in mail.tri_courrier(phrase,False,False,actions.append) and not actions,"serveur incompatible")
for phrase in ("Je non plutôt à Lyon.", "Non plutôt à Lyon", "Et à Lyon"):
    r=ctx.reecrire(phrase,"et à Toulouse",2,"a","a",True,"demain")
    check(r and "demain" in r[1] and "lyon" in r[1].lower(),(phrase,r))
with patch.object(web,"lancer_navigateur",return_value="Edge") as nav, patch.object(web,"navigateur_installe",return_value=True):
    for phrase in ("ouvre mon navigateur par défaut","ouvre le navigateur","ouvre Mozilla"):
        nav.reset_mock()
        r=dire(phrase)
        check(nav.called and nav.call_args.kwargs.get("programme")==("firefox" if "Mozilla" in phrase else None),(phrase,r,nav.call_args))
import jarvis_multi as multi
from urllib.parse import unquote
with patch.object(multi, "_navigateur_par_defaut", return_value="msedge"), patch.object(web, "ouvrir_devant") as defaut, patch.object(web, "lancer_navigateur") as cible:
    for nom in ("chrome", "firefox"):
        for present in (True, False):
            cible.reset_mock()
            cible.return_value = nom if present else None
            rep = dire("ouvre " + nom + " et cherche les fleurs bleues")
            check(cible.call_count == 1 and bool(cible.call_args.args) and cible.call_args.kwargs.get("programme") == nom and
                  unquote(cible.call_args.args[0]).endswith("q=les fleurs bleues") and not defaut.called
                  and (present or "aucune recherche" in rep.lower()), ("navigateur nommé", rep, cible.call_args))
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

