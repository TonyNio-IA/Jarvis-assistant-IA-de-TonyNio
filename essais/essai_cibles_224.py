"""Pas de fenêtre réelle, aucune exécution lors de la vérification d'une proposition."""
import sys
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable
import jarvis_commandes as c
import jarvis_demandes224 as d
import jarvis_actions_ia as actions
import jarvis_demandes
import jarvis_noms_logiciels
import jarvis_fenetres as f
n=0
def ok(x):
    global n
    n+=1
    assert x,n
with patch.object(actions,"_risque",return_value=False), patch.object(c,"_profil_ctx",return_value="a") as qui:
    exec_ = Mock(return_value="Fait")
    confirme=Mock()
    for cmd in ("ouvre un logiciel","lance l'application","afficher l'interface","chercher le mot","cherche sur Google"):
        txt,r=actions.executer("C'est fait.\nFAIRE: "+cmd,exec_,confirmer=confirme)
        ok(not txt and "?" in r and not exec_.called and not confirme.called)
    for cmd in ("ouvre Chrome","cherche le mot maison","montre ton interface de réglages"):
        ok(d.cible_incomplete(cmd) is None)
    phrase="FAIRE: ouvre Bidulator"
    for profil in ("a","b"):
        qui.return_value="a"
        exec_.reset_mock()
        txt,r=actions.executer("Bonne nouvelle, c'est fait.\n"+phrase,exec_,confirmer=confirme)
        ok(not txt and not exec_.called and "accord" in r)
        qui.return_value=profil
        fn=confirme.call_args[0][0]
        ok(fn()==("Fait" if profil=="a" else actions.REFUS_SANS_ACCORD))
        ok(fn()==actions.REFUS_SANS_ACCORD and exec_.call_count==int(profil=="a"))
    ok(actions.executer(phrase,exec_,bloque=True)[1]==actions.REFUS_EXTERIEUR)
p="Remets Chrome devant, il est déjà ouvert"
with patch.object(f,"fenetres",return_value=[(1,"Chrome","other.exe"),(2,"A","chrome.exe")]) as fs, patch.object(f,"active",return_value=None) as ac, patch.object(f,"premier_plan",side_effect=lambda h:setattr(ac,"return_value",h)) as devant:
    ok("premier plan" in c.commande_instantanee([p]))
    devant.assert_called_once_with(2)
    fs.return_value.append((3,"B","Chrome"))
    ok("Plusieurs" in d.repondre(p,lambda:False,f))
    fs.return_value=[]
    ok("aucune" in d.repondre(p,lambda:False,f))
    ok(d.repondre(p,lambda:True,f) is None)
    ok(d.repondre("ouvre Chrome sur l'écran trois",lambda:False,f) is None)
    ok(d.repondre("ferme Chrome",lambda:False,f) is None)
    devant.assert_called_once_with(2)
with patch.object(jarvis_demandes,"_ouvrir_reglages",return_value=True) as page:
    for phrase,attendu in (("ouvre tes préférences","Accueil"),("ouvre la page à propos","À propos"),("affiche tes réglages","Accueil")):
        ok("ouvre" in c.commande_instantanee([phrase]))
        page.assert_called_with(attendu)
    for phrase in ("ouvre les préférences de Word","ouvre les paramètres de Windows","ouvrir un site","ouvre ma messagerie"):
        ok(d.repondre(phrase,lambda:False,f) is None)
for mot in ("Roblox tout de suite","mon Roblox s'il te plaît","Roblox maintenant"):
    ok(jarvis_noms_logiciels.nom_seul(mot)=="Roblox")
for phrase,mot in (("tu m'entends mal","micro"),("guide-moi pour parler","Jarvis"),("tu m'entends ?","parvenue")):
    ok(mot in d.repondre(phrase,lambda:False,f))
print(f"{n} réussis, 0 ratés")
