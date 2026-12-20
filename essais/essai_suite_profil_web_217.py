"""Site et profil dans le même ordre. Navigation, catalogues et profils fictifs."""
from pathlib import Path
import sys
from unittest.mock import patch, call
import os,subprocess
ok=[]
def check(q,v):
    ok.append(bool(v))
    if not v: print("RATÉ",q)
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_profils_navigateur as p, jarvis_web as web, jarvis_complements as comp, jarvis_demandes175 as doc
import jarvis_enfant,jarvis_extras
c=b.c
def voyage(q):
    c._attente=None
    lance.reset_mock()
    _,r,e=b.essayer(q)
    return r or "",list(lance.call_args_list),e,c.DERNIER_MODULE.get("nom")
liste=[("Default","Maison"),("Profile 1","Travail"),("Profile 2","Léa")]
with patch.object(p,"profils",return_value=liste),patch.object(web,"navigateur_installe",return_value="fictif.exe"),patch.object(web,"navigateur_par_defaut",return_value={"programme":"msedge","exe":"msedge.exe"}),patch.object(web,"lancer_navigateur",return_value=True) as lance,patch.object(doc,"chercher_par_nom",return_value=[]),patch.object(comp,"trouver_fichiers",return_value=[]),patch.object(c,"_menu_demarrer",return_value={}),patch.object(c,"_store",{}):
    import jarvis_contexte as ctx
    with patch.object(ctx,"profil_actuel",return_value="A") as personne:
        for demande,rectif,prog,dossier,url in [
            ("ouvre Gmail dans Chrome avec mon profil pro","non, le perso","chrome","Default","https://mail.google.com"),
            ("ouvre Chrome avec mon profil pro","plutôt le profil Léa","chrome","Profile 2",None),
            ("ouvre le profil Maison dans Edge","le profil boulot","msedge","Profile 1",None),
            ("ouvre Firefox avec mon profil","le perso","firefox","Maison",None)]:
            voyage(demande)
            r,a,e,m=voyage(rectif)
            args=["-P",dossier,"-no-remote"] if prog=="firefox" else ["--profile-directory="+dossier]
            if url:args.append(url)
            check((demande,rectif,r,a,m),a==[call(*args,programme=prog)] and not e)
        for demande, url in [
            ("ouvre Gmail avec mon profil pro","https://mail.google.com"),
            ("ouvre mon navigateur avec le profil pro",None)]:
            web.navigateur_par_defaut.return_value["programme"]="chrome"
            r,a,e,m=voyage(demande)
            check(("première",demande,r,a,m),len(a)==1 and a[0].kwargs["programme"]=="chrome")
            web.navigateur_par_defaut.return_value["programme"]="msedge"
            r,a,e,m=voyage("non le perso")
            args=["--profile-directory=Default"]+([url] if url else [])
            check(("même navigateur",demande,r,a,m),a==[call(*args,programme="chrome")] and not e)
        voyage("ouvre Chrome avec mon profil pro")
        r,a,e,m=voyage("Léa")
        check("pas de nom seul après une ouverture réussie",not a)
        for cause in ["après délai","autre personne","profil disparu"]:
            personne.return_value="A"
            voyage("ouvre Gmail dans Chrome avec mon profil inconnu")
            if cause=="après délai": c._derniere_locale["quand"]-=25
            if cause=="autre personne": personne.return_value="B"
            with patch.object(p,"profils",return_value=liste[:-1] if cause=="profil disparu" else liste):
                r,a,e,m=voyage("Léa")
                check(cause,not a)
        personne.return_value="A"
        voyage("ouvre Chrome avec mon profil")
        r,a,e,m=voyage("Léa")
        check(("nom demandé",r,a,m),a==[call("--profile-directory=Profile 2",programme="chrome")] and not e)
        voyage("ouvre Gmail dans Chrome avec mon profil inconnu")
        r,a,e,m=voyage("Léa")
        check(("site conservé",r,a,m),a==[call("--profile-directory=Profile 2","https://mail.google.com",programme="chrome")] and not e)
        for cas in ["changement","retard","autre demande","refus","ambigu"]:
            personne.return_value="A"
            voyage("ouvre Chrome avec le profil travail")
            if cas=="changement": personne.return_value="B"
            if cas=="retard": c._derniere_locale["quand"]-=25
            if cas=="autre demande": voyage("quelle heure est-il")
            with patch.object(c,"_refaire_corrige",return_value="inattendu") as reprise:
                r,a,e,m=voyage({"refus":"non pas le perso","ambigu":"le profil inexistant"}.get(cas,"non le perso"))
            check((cas,r),not a and not e and not reprise.called)
        personne.return_value="B"
        c._derniere_locale.update(profil="A",texte="mets un minuteur de 15 minutes",quand=__import__("time").time())
        with patch.object(c,"_refaire_corrige",return_value="inattendu") as reprise:
            voyage("non douze")
            check("aucune correction du minuteur d'une autre personne",not reprise.called)
    check("aucun changement sur un mot isolé",p.suite_profil("bureau","ouvre Chrome avec le profil perso",2,True) is None)
    check("réponse courte après question",p.suite_profil("bureau","ouvre Chrome avec mon profil",2,True) is not None)
    check("hors délai",p.suite_profil("non le perso","ouvre Chrome avec le profil travail",21,True) is None)
    check("refus explicite",p.suite_profil("pas le perso","ouvre Chrome avec le profil travail",2,True) is None)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

