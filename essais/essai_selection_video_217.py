"""Fiches multimédias fictives. Aucune connexion ni lecture réelle."""
from itertools import permutations
import io
import json
from pathlib import Path
import sys
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
c = bac.c
def fiche(n, titre, auteur, ident=None):
    f = {"videoId":str(n).zfill(11), "title":{"runs":[{"text":titre}]},
         "ownerText":{"runs":[{"text":auteur,"navigationEndpoint":{"browseEndpoint":{
             "browseId":"UC"+str(ident if ident is not None else n).zfill(22)}}}]}}
    return {"videoRenderer": f}

def page(items):
    return io.BytesIO(json.dumps(items, separators=(",",":")).encode())

bruit = fiche(1, "Compilation des fans de Nova 7", "Archives")
bon = fiche(2, "Un autre voyage", "Nova7")
autre = fiche(3, "Le retour", "Nova 7")
titre = fiche(4, "Le Phare", "Orbite")
faux = fiche(5, "Le Phare", "Phare Club")
vide = {"videoRenderer":{"videoId":"00000000006"}}
erreurs = []
with patch.object(c.urllib.request, "urlopen") as lire, patch.object(c.jarvis_web,"ouvrir_devant") as ouvrir:
    def verifier(demande, items, cible=None):
        lire.side_effect = lambda *a, **k:page(items)
        ouvrir.reset_mock()
        _, r, effets = bac.essayer(demande)
        adresses = [a.args[0] for a in ouvrir.call_args_list]
        attendu = "https://www.youtube.com/" + (f"watch?v={cible:011d}" if cible else "results?search_query=")
        if len(adresses)!=1 or not adresses[0].startswith(attendu) or effets or not r or str(r).startswith("ERREUR"):
            erreurs.append((demande,cible,adresses,str(r)[:65]))
    for ordre in permutations([bruit,bon]):
        verifier("mets une vidéo de Nova 7 sur youtube",ordre,2)
    for ordre in permutations([bruit,bon,autre]):
        verifier("mets une vidéo de Nova 7 sur youtube",ordre)
    verifier("mets une vidéo de Nova 7 sur youtube",[bruit])
    verifier("mets une vidéo de Nova 8 sur youtube",[bon])
    verifier("mets une vidéo de Nova 7 sur youtube",[vide,bon],2)
    verifier("mets une vidéo de Nova 7 sur youtube",[bon,bon],2)
    verifier("mets la vidéo Le Phare sur youtube",[bruit,titre],4)
    verifier("mets la vidéo Le Phare sur youtube",[titre,faux])
    verifier("mets la vidéo Le Phare sur youtube",[bruit])
    verifier("mets la vidéo Le Phare sur youtube",[])
    # Même chaîne mais deux épisodes : distinguer « une » de « la ».
    second = fiche(7, "Un autre voyage 2", "Nova7", ident=2)
    verifier("mets la vidéo de Nova 7 sur youtube",[bon,second])
    verifier("mets une vidéo de Nova 7 sur youtube",[bon,second],2)
    verifier("mets une vidéo de Éclipse sur youtube",[fiche(8, "Intro", "Éclipse")],8)
    verifier("mets une vidéo de Nova 7 sur youtube",[fiche(9,"Intro","Nova 七 7")])
    verifier("mets une vidéo de Nova 7 sur youtube",[fiche(10,"Essai","Nova 70")])
    verifier("mets la chanson Le Phare de Orbite sur youtube",
             [fiche(11,"Le Phare de Orbite","Compilation"),fiche(12,"Orbite - Le Phare (Official Audio)","Orbite")],12)
    verifier("mets la chanson Le Phare de Orbite sur youtube",[fiche(11,"Le Phare de Orbite","Compilation")])
    verifier("mets la chanson Le Phare de Orbite sur youtube",[fiche(12,"Orbite - Le Phare 2","Orbite")])
    verifier("mets une vidéo de Nova 7 sur youtube",[{"videoRenderer":{"videoId":"!"*11}},bon],2)
    interdit = fiche(13, "Départ", "Nova7")
    interdit["videoRenderer"]["ownerText"]["runs"][0].pop("navigationEndpoint")
    verifier("mets une vidéo de Nova 7 sur youtube",[interdit])
    verifier("mets une vidéo de Nova 7 sur youtube",[fiche(14,"Départ","Nova7 fans")])
    verifier("mets une vidéo de Nova 7 sur youtube",[fiche(15,"Départ","Nova7"),fiche(16,"Départ","nova7")])
    verifier("mets une vidéo d'Éclipse sur youtube",[fiche(17,"Le départ","Eclipse")],17)
    verifier("mets la vidéo d'Orbite sur youtube",[titre],4)
    variantes = fiche(18,"Test","Les étoiles")
    variantes["videoRenderer"]["longBylineText"] = variantes["videoRenderer"].pop("ownerText")
    verifier("mets une vidéo de Les étoiles sur youtube",[variantes],18)
    # La présence d'un objet incomplet ne doit jamais emprunter les données du suivant.
    suites = [{"videoRenderer": {"videoId":"00000000001","title":None}}, {"videoRenderer": {}}, bruit]
    verifier("mets une vidéo de Nova 7 sur youtube",suites)
    verifier("mets la vidéo Le Phare sur youtube",[fiche(19,"Le Phare 2","Orbite")])
    verifier("mets la vidéo Le Phare sur youtube",[fiche(20,"Le Phare","Orbite"),fiche(21,"Le Phare","Orbite")])
    verifier("mets une vidéo de Nova 7 sur youtube",[fiche(22,"Départ","Nova7")],22)
    verifier("mets une vidéo de Nova 7 sur youtube",[fiche(23,"Nova7","Réactions")])
for e in erreurs:
    print("ECHEC",e)
assert not erreurs,len(erreurs)
print("OK créateurs, homonymes, numéros, titres, doublons et fiches incomplètes")

