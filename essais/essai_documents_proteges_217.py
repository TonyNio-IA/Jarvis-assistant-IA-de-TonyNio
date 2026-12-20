"""Vérifie sur des fichiers fictifs que les profils restreints ne consultent pas les documents Windows."""
import sys,time,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_pilotage_windows as w,jarvis_demandes175 as doc,jarvis_enfant as enfant,jarvis_extras as extras
base=Path(b.DOSSIER)
bureau=base/"Bureau"
bureau.mkdir(exist_ok=True)
(bureau/"archivefictive.txt").write_text("exemple")
ok=[]
for mode in ("invite","enfant","adulte"):
 with patch.object(enfant,"actif",return_value=mode=="enfant"),patch.object(extras,"invite",return_value=mode=="invite"),patch.object(w,"recents",return_value=[("archivefictive.txt",str(bureau/"archivefictive.txt.lnk"),time.time())]) as historique,patch.object(doc,"_racines",return_value=[str(bureau)]) as racines,patch("jarvis_complements._dossiers_du_lieu",return_value=[str(bureau)]) as autres,patch.object(extras,"_telechargements",return_value=str(bureau)) as telecharg:
    if mode != "adulte":
        import jarvis_complements as comp
        for demande in ("ouvre le gestionnaire des tâches", "ouvre le site YouTube", "ouvre la page assistants des réglages", "lance YouTube Kids", "ouvre archivefictive inconnue"):
            autres.reset_mock()
            res = comp.ouvrir_fichier(demande)
            ok.append(res is None and not autres.called)
            if res: print(mode, demande, res)
            if "gestionnaire" in demande or "YouTube" in demande:
                autres.reset_mock()
                reponse = b.essayer(demande)
                print("route",mode,demande,str(reponse)[:90])
                cible = ("taskmgr" if "gestionnaire" in demande else
                         "https://www.youtubekids.com" if mode == "enfant" or "Kids" in demande else "https://www.youtube.com")
                ok.append(reponse[0] and reponse[2] == ["ouvre : "+cible] and not autres.called)
        for demande in ("ouvre le fichier archivefictive", "ouvre mon document archivefictive", "dans mes documents ouvre archivefictive"):
            autres.reset_mock()
            res = comp.ouvrir_fichier(demande)
            ok.append(bool(res) and not autres.called)
            if not res: print(mode, demande, res)
    for phrase in ("ouvre mon dernier document","montre mes fichiers récents","retrouve-moi le fichier archivefictive","ouvre le fichier archivefictive"):
        historique.reset_mock()
        racines.reset_mock()
        autres.reset_mock()
        telecharg.reset_mock()
        r=b.essayer(phrase)
        lu=historique.called or racines.called or autres.called or telecharg.called
        bon=lu if mode=="adulte" else not lu and not r[2] and "archivefictive.txt" not in str(r[1]) and bool(r[1]) and not str(r[1]).startswith("ERREUR")
        ok.append(bon)
        print(mode,phrase,lu,str(r[1])[:65],r[2],bon)
    if mode!="adulte":
        for phrase in ("ouvre mes documents","ouvre le dernier téléchargement","ouvre mon dossier documents","ouvre mes images","ouvre le bureau","ouvre mes téléchargements","ouvre mon explorateur"):
            telecharg.reset_mock()
            r=b.essayer(phrase)
            bon=not r[2] and not telecharg.called and bool(r[1]) and "ERREUR" not in str(r[1])
            ok.append(bon)
            print(mode,phrase,str(r[1])[:55],r[2],bon)
        import jarvis_commandes_base as base_cmd
        with patch.object(base_cmd.os,"walk",return_value=[]) as parcours:
            r=base_cmd._commande_chercher_fichier("cherche les documents nommés archivefictive")
            ok.append(not parcours.called and bool(r))
        with patch.object(doc,"_choix_fichier",dict(liste=["secret"],profil="Adulte",quand=time.time())):
            r=doc.choix_fichier("le premier")
            ok.append(not doc._choix_fichier["liste"] and bool(r) and "secret" not in str(r))
print(sum(ok),"/",len(ok))
assert all(ok)
