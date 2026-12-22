"""Annonces automatiques, avec préférences temporaires et sans voix ni réseau."""
import ast, json, queue, sys, tempfile, re
from pathlib import Path
from unittest.mock import Mock, patch
from types import ModuleType

racine = Path(__file__).resolve().parents[1]
def extraire(fichier, noms, contexte):
    arbre = ast.parse((racine / (fichier+'.py')).read_text('utf-8-sig'))
    fonctions = [f for f in ast.walk(arbre) if isinstance(f,ast.FunctionDef) and f.name in noms]
    assert len(fonctions)==len(noms)
    exec(compile(ast.Module(fonctions,type_ignores=[]),fichier,'exec'),contexte)
    return arbre

with tempfile.TemporaryDirectory() as dossier:
    f=Path(dossier)/"test.json"
    pref=ModuleType("jarvis_rapports")
    pref.__dict__.update(_donnees={'annonces':True},FICHIER=str(f),os=__import__('os'),
                         _verrou=__import__('threading').RLock(),json=json)
    pref._lire=lambda:pref._donnees
    extraire('jarvis_rapports',{'valeur','regler','_ecrire'},vars(pref))
    maj=ModuleType("jarvis_maj")
    maj.re=re
    maj.disponible=('2.20','Jarvis 2.20')
    extraire('jarvis_maj',{'annonce','annonces_ecrites','regler_annonces_ecrites'},vars(maj))
    jeu=Mock()
    jeu.garder.return_value=False
    ui=Mock()
    ctx=dict(R=Mock(),queue=queue,point_pret=queue.Queue(),parler=Mock(return_value=True),
             sous_titre=Mock(),jarvis_maj=maj,_mode_jeu_actif=Mock(return_value=False))
    extraire('jarvis_reglages_pages',{'_option_annonces_maj'},ctx)
    arbre=extraire('jarvis_claude',{'_proposer_maj','_maj_hors_micro','_annoncer_maj','_prochaine_parole','_dire_forcee'},ctx)
    with patch.dict(sys.modules,jarvis_rapports=pref,jarvis_maj=maj,jarvis_mode_jeu=jeu):
        ctx['_option_annonces_maj'](ui)
        _,initial,changer=ui.interrupteur.call_args.args
        assert initial is True
        for ecrit in (True,False):
            changer(not ecrit)
            pref._donnees=json.loads(f.read_text('utf8'))
            assert maj.annonces_ecrites() is ecrit and pref.valeur('annonces')
            voix,texte=ctx['parler'],ctx['sous_titre']
            voix.reset_mock()
            texte.reset_mock()
            assert ctx['_annoncer_maj']("Version") is (not ecrit)
            texte.assert_called_once_with("Version",reponse=True)
            maj.premier_essai_forcee=Mock(side_effect=[True,False])
            ctx['_dire_forcee']("Installation")
            ctx['_dire_forcee']("Installation")
            assert voix.call_count==(0 if ecrit else 2)
            assert texte.call_count==2
            ctx['point_pret'].put(('Bilan','maj'))
            ctx['point_pret'].put(('Minuteur','rappel'))
            assert ctx['_prochaine_parole']()==(None if ecrit else ('Bilan',None))
            assert ctx['_prochaine_parole']()==('Minuteur','rappel')
            texte.assert_called_with('Bilan',reponse=True)
        commandes=Mock()
        commandes.confirmation_en_attente.return_value=False
        accueil=Mock()
        accueil.en_attente_de_reponse.return_value=False
        ctx.update(jarvis_commandes=commandes,jarvis_accueil=accueil)
        changer(False)
        voix.reset_mock()
        ctx['_proposer_maj']()
        assert 'mets-toi à jour' in texte.call_args.args[0]
        maj.echec_a_dire=Mock(side_effect=['Échec',None])
        maj.a_annoncer=Mock(return_value=True)
        ctx['_maj_hors_micro']()
        texte.assert_called_with('Échec',reponse=True)
        ctx['_maj_hors_micro']()
        assert 'mets-toi à jour' in texte.call_args.args[0]
        voix.assert_not_called()
        commandes.demander_confirmation.assert_not_called()
        changer(True)
        ctx['_proposer_maj']()
        commandes.demander_confirmation.assert_called_once_with("maj")
        voix.assert_called_once_with(maj.annonce())
        assert maj.annonce().endswith("Tu veux que je l'installe maintenant ?")
        ctx.update(re=re,derniers_textes=[],preparer_ecoute=Mock(),etat=Mock(),
                   baisser_son=Mock(),remonter_son=Mock())
        extraire('jarvis_maj',{'reponse_au_preavis','repousser'},vars(maj))
        extraire('jarvis_claude',{'_report_maj_demande','conversation','_traiter_ecrit_corps'},ctx)
        for noeud in arbre.body:
            if isinstance(noeud,ast.Assign) and getattr(noeud.targets[0],"id","") in ("_ATTENDS_SEUL","_STOP_SEUL"):
                exec(compile(ast.Module([noeud],type_ignores=[]),"expressions","exec"),ctx)
        maj.time=Mock()
        maj.time.time.return_value=1000
        maj.forcee=True
        maj._forcee_lancee=False
        maj.REPOUSSER_MAX=3
        maj.REPOUSSER_S=600
        changer(False)
        voix.reset_mock()
        for voie in ("conversation","_traiter_ecrit_corps"):
            maj._repousse_fois=0
            maj._preavis_le=980
            commandes.confirmation_en_attente.return_value=True
            assert not ctx["_report_maj_demande"]("attends")
            commandes.confirmation_en_attente.return_value=False
            assert not ctx["_report_maj_demande"]("attends mon ami")
            ctx[voie]("attends",None)
            assert maj._repousse_fois==1 and maj._repousse_jusqua==1600 and maj._preavis_le==0
            assert "dix minutes" in texte.call_args.args[0]
            assert not ctx["_report_maj_demande"]("attends")
            voix.assert_not_called()
        changer(True)
        ctx['_mode_jeu_actif'].return_value=True
        voix.reset_mock()
        assert not ctx['_annoncer_maj']("Échec")
        voix.assert_not_called()
        jeu.garder.return_value=True
        ctx['point_pret'].put(('Bilan','maj'))
        texte.reset_mock()
        assert ctx['_prochaine_parole']() is None
        texte.assert_not_called()
        jeu.garder.assert_called_with('Bilan','maj')
print("OK réglage, sauvegarde, annonce, installation, résultat, jeu et rappels")

env={"re":re}
arbre_maj=ast.parse((racine/'jarvis_maj.py').read_text('utf-8-sig'))
for n in arbre_maj.body:
    if isinstance(n,ast.Assign) and getattr(n.targets[0],"id","")=="_ATTENDRE":
        exec(compile(ast.Module([n],type_ignores=[]),"report","exec"),env)
for t in ("attends, je cherche mes clés", "repousse mon rendez-vous", "attends mon ami", "décale le réveil"):
    assert not env["_ATTENDRE"].search(t), t
for t in ("attends", "non attends, pas maintenant", "repousse la mise à jour", "attends un peu", "attends, s'il te plaît"):
    assert env["_ATTENDRE"].search(t), t
print("OK reports volontaires et phrases sans rapport")
