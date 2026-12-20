"""Questions d'état sur un PC simulé sans titres de documents réels."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_fenetres as f, jarvis_complements as comp, jarvis_demandes175 as doc
c=b.c
fenetres=[(10,"Outlook - Google Chrome","chrome"),(11,"Feuille privée","chrome"),(12,"Musique - Edge","msedge"),(13,"notes","AzimutPro")]
import jarvis_logiciels as l, jarvis_enfant as enfant, jarvis_extras as extras
ok=[]
def check(q,v):
    ok.append(bool(v))
    if not v: print("RATÉ",q)
with patch.object(f,"fenetres",return_value=fenetres) as lire,patch.object(l,"_processus_ouverts",return_value=0) as compte,patch.object(comp,"trouver_fichiers",return_value=[]),patch.object(doc,"chercher_par_nom",return_value=[]),patch.object(c,"_menu_demarrer",return_value={}),patch.object(c,"_store",{}):
    for q,indice in [("est-ce que tu as déjà ouvert Outlook","aucune fenêtre"),("est-ce que Chrome est déjà ouvert","2 fenêtres"),("Chrome est-il lancé","2 fenêtres"),("est-ce que tu as lancé Chrome","qui l'a lancé"),("tu as ouvert Edge ?","une fenêtre"),("est-ce que l'application Azimut Pro est ouverte","une fenêtre"),("quelles applications sont ouvertes","Chrome"),("quelles fenêtres sont ouvertes","Edge"),("combien de fenêtres de Chrome sont ouvertes","2 fenêtres"),("est-ce que Firefox est fermé","aucune fenêtre")]:
        _,r,e=b.essayer(q)
        check(q,not e and indice in str(r) and "Google" not in str(r) and "privée" not in str(r) and c.DERNIER_MODULE.get("nom")=="logiciels")
    compte.return_value=1
    check("arrière-plan","arrière-plan" in l.etat_fenetres("Firefox est-il lancé ?"))
    check("pas de nom utilisateur dans commande système",all(call.args[0] in ("OUTLOOK","firefox") for call in compte.call_args_list))
    lire.reset_mock()
    for q in ["ouvre Chrome","Chrome marche bien","est-ce que la fenêtre de la cuisine est ouverte","le volet est-il fermé","est-ce que tu as lancé Chrome hier","ferme Firefox"]:
        check(q,l.etat_fenetres(q) is None)
    for module,nom in [(enfant,"actif"),(extras,"invite")]:
        with patch.object(module,nom,return_value=True):
            check(nom,"profil" in l.etat_fenetres("quelles fenêtres sont ouvertes"))
    check("pas de lecture",not lire.called)
    lire.side_effect=OSError()
    check("erreur explicite","vérifier" in l.etat_fenetres("est-ce que Chrome est ouvert"))
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

