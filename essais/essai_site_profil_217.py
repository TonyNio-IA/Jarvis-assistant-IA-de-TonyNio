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
    for q,programme,args in [
        ("ouvre Gmail dans Chrome avec mon profil pro","chrome",("--profile-directory=Profile 1","https://mail.google.com")),
        ("ouvre YouTube avec le profil perso de Chrome","chrome",("--profile-directory=Default","https://www.youtube.com")),
        ("ouvre Chrome avec mon profil boulot sur Wikipédia","chrome",("--profile-directory=Profile 1","https://fr.wikipedia.org")),
        ("ouvre le site de la CAF sur Firefox avec mon profil Léa","firefox",("-P","Léa","-no-remote","https://www.caf.fr")),
        ("ouvre Gmail avec mon profil pro","msedge",("--profile-directory=Profile 1","https://mail.google.com")),
        ("ouvre Netflix sur Edge avec le profil travail","msedge",("--profile-directory=Profile 1","https://www.netflix.com")),
        ("ouvre Gmail sur le profil Léa de mon navigateur","msedge",("--profile-directory=Profile 2","https://mail.google.com"))]:
        r,a,e,m=voyage(q)
        check((q,r,a),not e and a==[call(*args,programme=programme)] and "profil" in r)
    for q in ["ouvre le site Inconnu dans Chrome avec mon profil perso","ouvre Gmail avec mon compte pro","ouvre Gmail dans Chrome avec le profil absent","ouvre Gmail dans Chrome avec le profil Léa de Firefox"]:
        r,a,e,m=voyage(q)
        check((q,r),not a and not e and m=="profils_navigateur")
    with patch.object(p,"profils",return_value=[("Default","Travail"),("Profile 3","Travail")]):
        r,a,e,m=voyage("ouvre Gmail dans Chrome avec mon profil pro")
        check("homonymes",not a and not e)
    for module,nom in [(jarvis_enfant,"actif"),(jarvis_extras,"invite")]:
        with patch.object(module,nom,return_value=True),patch.object(p,"profils") as lire:
            for q in ["ouvre Chrome avec le profil Léa","ouvre Gmail avec le profil pro de Chrome","liste les profils de Chrome"]:
                lance.reset_mock()
                rep=p.commande(q)
                check((q,nom),bool(rep) and not lire.called and not lance.called)
    lance.reset_mock()
    check("dossier invalide",not p.lancer("chrome","../ailleurs","Léa") and not lance.called)
with patch.object(web,"navigateur_par_defaut",return_value={"programme":"chrome"}),patch.object(web,"navigateur_installe",return_value=None),patch.object(os,"startfile") as ouvrir,patch.object(subprocess,"Popen") as processus:
    check("pas de repli sans profil",not web.lancer_navigateur("--profile-directory=Default",programme="chrome") and not ouvrir.called and not processus.called)
    check("sans option inchangé",bool(web.lancer_navigateur(programme="chrome")) and ouvrir.called)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

