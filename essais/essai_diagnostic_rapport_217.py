"""Rapports fictifs uniquement."""
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_rapports as r
def essai():
    ev=[dict(genre="reponse",t=1,par="gemini",erreur=i==3,duree_s=i,categorie="test") for i in range(1,21)]
    ev+=[dict(genre="conversation",t=i,demande="x"*900,reponse="y") for i in range(405)]
    with patch.object(r,"_lire_journal",return_value=ev),patch.object(r,"valeur",return_value=False),patch.object(r,"journal_pour_rapport",return_value=""),patch.object(r,"_materiel",return_value={}),patch.object(r,"_reglages",return_value={}),patch.object(r,"_appareils",return_value={}),patch.object(r,"_micro",return_value={}),patch.object(r,"_contexte",return_value={}):
        for niveau in ("technique","aucun","complet"):
            with patch.object(r,"niveau",return_value=niveau):
                d,_=r.construire_rapport()
                if niveau!="complet":
                    assert "moteurs" not in d["temps"] and "conversations_disponibles" not in d
                    continue
                assert d["temps"]["moteurs"]=={"gemini":dict(mediane_s=10.5,p95_s=19,max_s=20,erreurs=1,reponses=20,mesures=20)}
                # 6afa998 : avec l'accord complet (adulte, hors invité), tout tient jusqu'au budget en octets ;
                # sans cet accord, toujours les 400 derniers au plus ; au-delà du budget, les plus anciens partent.
                assert d["conversations_disponibles"]==405 and len(d["conversations"])==405
                assert d["conversations"][-1]["t"]==404
                import json as _json
                poids=lambda x: len(_json.dumps(x,ensure_ascii=False).encode("utf-8"))
                assert poids(d)<=r._BUDGET_RAPPORT
                with patch.object(r,"_diagnostic_complet",return_value=False):
                    d,_=r.construire_rapport()
                    assert d["conversations_disponibles"]==405 and len(d["conversations"])==400
                    assert d["conversations"][0]["t"]==5 and d["conversations"][-1]["t"]==404 and "chronologie" not in d
                with patch.object(r,"_BUDGET_RAPPORT",300*1024):
                    d,_=r.construire_rapport()
                    assert d["conversations_disponibles"]==405 and 0<len(d["conversations"])<400
                    assert d["conversations"][-1]["t"]==404 and poids(d)<=300*1024
    assert r._delais_moteurs([])=={}
    assert r._delais_moteurs(ev[:19])["gemini"]["p95_s"] is None
    assert r._delais_moteurs([dict(par="nom privé",duree_s=-1)])=={"autres":dict(mediane_s=None,p95_s=None,max_s=None,erreurs=0,reponses=1,mesures=0)}
    import jarvis_extras, jarvis_enfant, tempfile, json
    with tempfile.TemporaryDirectory() as dossier, patch.object(r,"JOURNAL",str(Path(dossier)/"test")),patch.object(r,"_ecoute",dict(depuis=0,niveau_max=0)),patch.object(r,"_version_en_cours",return_value="2.17"):
        for niv,invite,enfant in (("technique",False,False),("aucun",False,False),("complet",True,False),("complet",False,True),("complet",False,False)):
            with patch.object(r,"niveau",return_value=niv),patch.object(jarvis_extras,"invite",return_value=invite),patch.object(jarvis_enfant,"actif",return_value=enfant):
                try:
                    raise ValueError("SECRET")
                except Exception as e:
                    r.arret_principal(e,"veille")
                r.perte_capture("demarrage",3)
                r.perte_capture("nom privé",10)
                r._vider_ecoute(force=True)
                if invite or enfant or niv!="complet":
                    assert not r._lire_journal()
                    continue
                lot=r._lire_journal()
                assert len(lot)==2 and "SECRET" not in json.dumps(lot)
                assert lot[0]["classe"]=="ValueError" and lot[1]["pertes_capture"]=={"demarrage":3}
                with patch.object(r,"valeur",return_value=False),patch.object(r,"journal_pour_rapport",return_value=""),patch.object(r,"_materiel",return_value={}),patch.object(r,"_reglages",return_value={}),patch.object(r,"_appareils",return_value={}),patch.object(r,"_micro",return_value={}),patch.object(r,"_contexte",return_value={}):
                    d,_=r.construire_rapport()
                    assert d["arrets_principaux"]["nombre"]==1 and d["ecoute"]["pertes_capture"]=={"demarrage":3}
                    with patch.object(r,"niveau",return_value="technique"):
                        d,_=r.construire_rapport()
                        assert "arrets_principaux" not in d and "pertes_capture" not in d["ecoute"]
                with patch.object(r,"MAX_EVENEMENTS",1):
                    ignores={}
                    assert len(r._lire_journal(ignores))==1 and ignores=={"arret_principal":1}
    print("TOUT EST BON")
essai()
