"""Liaison reconnue, quota seul et refus, sans utiliser de compte."""
import sys,time
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable
import jarvis_claude as j
import jarvis_commandes as c
import jarvis_assistants as a
import jarvis_guide_ia as g
import jarvis_personnalite as pe
d={"consentement":True,"comptes":[]}
a.charger=lambda:d
j.jarvis_enfant.actif=lambda:False
j.jarvis_extras.invite=lambda:False
pe.vouvoiement=lambda:False
profil="a"
c._profil_ctx=lambda:profil
j._derniers_messages.clear()
v=0
def ok(valeur):
    global v
    v+=1
    assert valeur,v
with patch.object(g.subprocess,"Popen") as ouvrir:
    for nom in ["gemini","mistral"]:
        x={"fournisseur":nom,"actif":True,"cle":"fictive","id":"fictif"}
        d["comptes"]=[x]
        ok("connecté" in g.commande("je viens de te connecter"))
        if nom=="gemini":
            ok("déjà" in g.commande("branche Gemini"))
            d["consentement"]=False
            ok("accord" in g.commande("branche Gemini"))
            d["consentement"]=True
            x["actif"]=False
            ok("désactivé" in g.commande("branche Gemini"))
            x["actif"]=True
        ok("branche Gemini" not in j.message_sans_claude())
        x.update(pause_jusqua=time.time()+1800,derniere_erreur="limite atteinte")
        if nom=="gemini":
            ok("en pause" in g.commande("connecte Gemini"))
        r=j._raison_assistants(a)
        ok(nom.title() in r and "relais" in r and "gratuits" in r and "fictive" not in r)
        for k in range(3):
            ok("relais" not in j._raison_assistants(a))
        d["comptes"].append({"fournisseur":"groq","actif":True,"cle":"fictive","id":"autre"})
        ok(a.disponible() and j._raison_assistants(a)=="")
        profil="b"
    ouvrir.assert_not_called()
    d["comptes"]=[]
    profil="a"
    j._derniers_messages.clear()
    r=j.proposer_un_assistant(j.message_limite("limite"))
    ok("dis oui" in r)
    c._commande_alimentation("non")
    ok("dis oui" not in j.proposer_un_assistant(j.message_limite("sans_abonnement")))
    ok("Gemini" not in j.message_sans_claude() and j._proposition["action"] is None)
    profil="c"
    ok("branche Gemini" in j.message_sans_claude())
    ok("branche Gemini" not in j.message_sans_claude())
    ok("guide" in g.commande("branche Gemini") and ouvrir.call_count==1)
    j.jarvis_enfant.actif=lambda:True
    ok("adultes" in g.commande("branche Gemini") and ouvrir.call_count==1)
print(f"{v} réussis, 0 ratés")
