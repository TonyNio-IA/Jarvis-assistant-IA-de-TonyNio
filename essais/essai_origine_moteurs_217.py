"""Origine effective après rattrapage. Aucun service réel."""
import sys, time, contextlib, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as j
    import jarvis_assistants as a
    import jarvis_rapports as r

def essayer():
    j._compte.update(quand=time.time(),etat="ok")
    j.CLAUDE_EXE="absent_fictif"
    j._secours_dernier["nom"]="Ancien moteur"
    with contextlib.ExitStack() as pile:
        def faux(module,nom,retour):
            return pile.enter_context(patch.object(module,nom,return_value=retour))
        faux(a,"essai_actif",False)
        faux(a,"utilisable_maintenant",True)
        faux(j,"_etat_compte_sans_erreur","ok")
        faux(j,"_raison_assistants","Aucun assistant disponible.")
        faux(j,"claude_indisponible",True)
        faux(j,"_etat_du_message","")
        c=faux(j.claude,"demander",("absent",True))
        secours=faux(a,"demander",("","", "indisponible"))
        local=faux(j,"rattrapage_local",None)
        action=faux(a,"reponse_action",None)
        web=faux(j,"recherche_seule",None)
        def tour(cle,erreur=False):
            rep,err=j.demander_avec_secours("question","question")
            assert bool(err)==erreur and rep
            assert j._origine_tour.moteur==cle,(j._origine_tour.moteur,cle)
        tour("secours",True)
        web.return_value="réponse du web"
        tour("wikipedia")
        secours.return_value=("ok","Google Gemini","")
        tour("gemini")
        secours.return_value=("ok","Ollama","")
        tour("locale")
        action.return_value="introuvable"
        tour("local")
        local.return_value="heure"
        tour("local")
        c.return_value=("réponse",False)
        tour("claude")
        assert secours.call_count==4
        stats=r._delais_moteurs([dict(par=m,duree_s=1) for m in ("locale","secours","wikipedia","aucun_nom_personnel")])
        assert set(stats)=={"locale","secours","wikipedia","autres"}
    print("TOUT EST BON")
essayer()
