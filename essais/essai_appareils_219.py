"""Appareils et connexion simulés sans service réel."""
import sys
from unittest.mock import patch, Mock
import bac_a_sable as bac
import jarvis_tablette as tab
import jarvis_ps5 as ps
import jarvis_maison as maison
import jarvis_demandes185 as demandes
import jarvis_claude_reglages as guide

for texte in ("pourquoi t’arrives pas à te connecter sur la tablette", "la tablette marche pas", "ma tablette ne se connecte plus"):
    assert "même réseau" in tab.commande(texte)
    assert "adulte" in tab.commande(texte, invite=True)
with patch.object(ps,"etats",return_value=[]) as etats:
    assert ps.commande("as-tu accès à ma PS5 ?")
    etats.assert_called_once()
assert not maison.commande("allume lampe bureau")
for ok, change in [(False,False),(True,False),(True,True)]:
    principal=Mock()
    profils=Mock()
    profils.actif.return_value="a"
    def simuler(interdit):
        assert not interdit()
        if change:
            profils.actif.return_value="b"
        return ok, "information privée"
    with patch.dict(sys.modules,jarvis_claude=principal,jarvis_profils=profils,
            jarvis_enfant=Mock(actif=lambda:False),jarvis_extras=Mock(invite=lambda:False)), \
            patch.object(guide,'installe',return_value=True),patch.object(guide,'connecte',return_value=False), \
            patch.object(guide,'connecter',side_effect=simuler) as liaison,patch("threading.Thread") as fil:
        assert "Je lance" in demandes._relier_claude(None)
        fil.call_args.kwargs["target"]()
        liaison.assert_called_once()
        resultat=principal.point_pret.put
        assert resultat.call_count==int(not change)
        if not change:
            msg, erreur=resultat.call_args.args[0]
            assert "privée" not in msg and erreur== (not ok)
print("OK appareils et changement de profil")

import ast
from pathlib import Path
src=Path(__file__).resolve().parents[1]/"jarvis_claude.py"
arbre=ast.parse(src.read_text("utf-8-sig"))
ctx=dict(jarvis_commandes=Mock(),jarvis_accueil=Mock())
for node in arbre.body:
    if (isinstance(node,ast.FunctionDef) and node.name=="_reverifier_sans_appel") or (
        isinstance(node,ast.Assign) and getattr(node.targets[0],"id","")=="SUITE_MOTS_MIN"):
        exec(compile(ast.Module([node],type_ignores=[]),str(src),"exec"),ctx)
for conf,acc in [(False,False),(False,True),(True,False)]:
    ctx["jarvis_commandes"].confirmation_en_attente.return_value=conf
    ctx["jarvis_accueil"].en_attente_de_reponse.return_value=acc
    verifier=ctx["_reverifier_sans_appel"]
    assert verifier("mets le PC en veille") == (not conf and not acc)
    assert not verifier("monte le son")

with patch.object(ps,"etats",return_value=[]) as lecture:
    for phrase in ("détectes-tu la playstation 5 qui est connectée sur le réseau ?",
                   "détectes-tu la playstation 5 sur le réseau ?", "tu vois la PS5 ?",
                   "tu trouves ma PS5 ?", "la PS5 est-elle connectée ?"):
        lecture.reset_mock()
        rep=bac.c.commande_instantanee([phrase])
        assert rep and "aucune PS5" in rep,(phrase,rep)
        lecture.assert_called_once()
    lecture.reset_mock()
    assert ps.commande("lance un jeu sur la PS5") is None
    lecture.assert_not_called()

import jarvis_conversation, re
ctx.update(jarvis_conversation=jarvis_conversation,re=re)
for node in arbre.body:
    if isinstance(node,ast.FunctionDef) and node.name in ("_mot_isole_incertain","_normaliser"):
        exec(compile(ast.Module([node],type_ignores=[]),str(src),"exec"),ctx)
incertain=ctx["_mot_isole_incertain"]
assert incertain("Ah",["ah","ah"])
assert incertain("Pizza",["Pizza"])
assert incertain("Pizza",["Pizza","prise"])
assert not incertain("Deezer",["Deezer !","deezer"])
