"""Historique et annulations entre personnes, sur profils fictifs sans commande système."""
import os, sys, tempfile, sqlite3
from pathlib import Path
from unittest.mock import patch
tmp=tempfile.TemporaryDirectory()
os.environ["JARVIS_DONNEES_ESSAI"]=tmp.name
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import jarvis_permissions as p
import jarvis_profils as pr
import jarvis_extras as ex
import jarvis_enfant as enf
p.BASE=str(Path(tmp.name,"historique_actions.db"))
pr.DOSSIER=str(Path(tmp.name,"profils"))
for ident in ["profil_a","profil_b"]:
    Path(pr.DOSSIER,ident).mkdir(parents=True)
ok=[]
def check(n,v):
    ok.append(bool(v))
    if not v:print("RATÉ",n)
def lignes():
    return str(p.dernieres(50))
p.activer_historique()
with patch.object(ex,"invite",return_value=False) as invite,patch.object(enf,"actif",return_value=False) as enfant,patch.object(pr,"actif",return_value=None) as actuel,patch.object(pr,"auteur_memoire",side_effect=lambda x:x):
    p.noter("local","","ouvre le profil exemple+un@example.invalid")
    p.noter("local","","ouvre le profil exemple arobase exemple point invalid")
    p.noter("local","","Volume principal")
    with sqlite3.connect(p.BASE) as db:
        brut=str(db.execute("SELECT resume FROM actions").fetchall())
        check("aucune adresse écrite","exemple" not in brut)
        db.execute("INSERT INTO actions(ts,source,categorie,resume,resultat) VALUES (10,'local','','profil ancien@example.invalid','fait')")
    db.close()
    check("ancienne adresse masquée","@" not in p.resume_historique())
    check("lecture sans toucher aux anciennes lignes","Volume principal" in lignes())
    effets=[]
    p.enregistrer_annulation("principal",lambda:effets.append("principal"))
    actuel.return_value="profil_a"
    check("autre personne","principal" not in lignes())
    p.annuler_derniere()
    check("retour interdit",not effets)
    p.noter("local","","volume profil_a")
    check("actions propres","profil_a" in lignes())
    p.enregistrer_annulation("fichier A",lambda:effets.append("A"),True)
    attente=[]
    p.annuler_derniere(attente.append)
    check("confirmation demandée",len(attente)==1)
    actuel.return_value="profil_b"
    p.noter("local","","volume profil_b")
    attente[0]()
    check("accord d'une autre personne refusé","A" not in effets)
    check("liste secondaire","profil_b" in lignes() and "profil_a" not in lignes())
    attente=[]
    p.commande("efface ton historique",attente.append)
    actuel.return_value="profil_a"
    attente[0]()
    check("effacement différé suspendu","profil_a" in lignes())
    p.enregistrer_annulation("fichier B",lambda:effets.append("B"),True)
    attente=[]
    p.annuler_derniere(attente.append)
    attente[0]()
    attente[0]()
    check("pas de double accord",effets.count("B")==1)
    for mode in (invite,enfant):
        mode.return_value=True
        check("accès bloqué",not p.dernieres())
        p.effacer_historique()
        mode.return_value=False
        check("absence d'effacement","profil_a" in lignes())
    p.effacer_historique()
    check("effacement propre",not p.dernieres())
    actuel.return_value="profil_b"
    check("autre historique intact","profil_b" in lignes())
    actuel.return_value=None
    check("principal intact","Volume principal" in lignes() and "profil_a" not in lignes())
    import jarvis_contexte
    attente=[]
    p.commande("efface ton historique",attente.append)
    jarvis_contexte.invalider_choix()
    attente[0]()
    check("nouvelle session", "principal" in lignes())
    attente=[]
    p.commande("efface ton historique",attente.append)
    attente[0]()
    check("accord accepté",not p.dernieres())
    p.noter("local","","nouvelle action")
    attente[0]()
    check("accord consommé","nouvelle action" in lignes())
    actuel.side_effect=RuntimeError()
    check("identité indisponible",not p.dernieres() and not p.effacer_historique())
tmp.cleanup()
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
