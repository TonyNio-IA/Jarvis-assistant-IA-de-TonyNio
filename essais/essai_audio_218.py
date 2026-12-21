# -*- coding: utf-8 -*-
"""2.18 — Récupération du micro, réveil et reconnexion de Claude, sans appareil ni compte."""
import contextlib
import io
import os
import sys
from unittest.mock import Mock, patch

sys.stdout.reconfigure(encoding="utf-8")
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable
    import jarvis_claude as J
    import jarvis_parakeet as P
    import jarvis_claude_reglages as C

import jarvis_demandes185 as D
for phrase in ("Aide-moi à me connecter à Claude", "Claude Pro déjà connecté, problème de connexion",
               "Est-ce que tu peux me guider pour la connexion de Claude ?"):
    local, reponse, actions = bac_a_sable.essayer(phrase)
    assert local and "Connecter mon compte" in reponse and not actions
for phrase in ("Aide-moi à régler mon microphone", "Problème de micro"):
    local, reponse, actions = bac_a_sable.essayer(phrase)
    assert local and "change de micro" in reponse and not actions
assert not D.commande("Aide-moi à choisir un micro-ondes")
assert D.reecrire("connecte Claude")[0] == "claude"
print("OK guides locaux")
for phrase in ("Non, je veux que tu me dises comment je peux modifier le nom d'un programme.",
               "Non, je te disais comment changer le nom d'une application.",
               "Je veux changer le nom d'une application, dis-moi comment faire.",
               "Comment renommer un logiciel sous Windows 11 ?", "Comment modifier le nom d’une appli ?"):
    local, reponse, actions = bac_a_sable.essayer(phrase)
    assert local and "F2" in reponse and not actions, (phrase, reponse, actions)
for phrase in ("Tu peux parler son accent ?", "Peux-tu prendre un accent québécois ?"):
    local, reponse, actions = bac_a_sable.essayer(phrase)
    assert local and "accent" in reponse and not actions, (phrase, reponse, actions)
for phrase in ("Traduis-moi la phrase comment changer le nom d'un programme.",
               "Comment changer mon prénom ?", "Ne change pas mon nom", "Tu peux parler ?"):
    assert not D._AIDE_RENOMMER_APPLI.fullmatch(D._sa(D._propre(phrase)))
    assert not D._AIDE_ACCENT.fullmatch(D._sa(D._propre(phrase)))
print("OK aide sur les applications et accents")
J.whisper = None
J.rapport = Mock()
for phrase in ("djarvis", "D Jarvis", "d-jarvis"):
    assert J.chercher_reveil({"text": phrase + " bonjour"}, b"") == "bonjour"
    assert P.corriger(phrase) == "Jarvis"
for phrase in ("je parle de djarvis", "djarvison", "on parle de jarvis", "j'arrive"):
    assert J.chercher_reveil({"text": phrase}, b"") is None
print("OK réveil en tête et phrases ambiantes")
J.MICRO_ABANDON = 0
J.MICRO_ESSAIS = 1
J.derniere_activite = 0
J.sous_titre = Mock()
J.etat = Mock()
J._essayer_micro_de_secours = Mock(return_value=None)
J.sd = Mock()
J._peripheriques_changes = Mock(side_effect=[False, False, True])
J._sans_micro_traiter = Mock()
with patch.object(J.time, "sleep"):
    J._patienter(30)
assert J._sans_micro_traiter.call_count == 2  # clavier servi jusqu’au branchement
J._patienter = Mock(side_effect=[None, None, AssertionError("attente excessive")])
J._micro_actif = micro = J._MicroRobuste.__new__(J._MicroRobuste)
micro.fermer = Mock()
J._ouvrir_micro = Mock(side_effect=[RuntimeError("Invalid device -9996")] * 2 + [Mock()])
J.audio_queue = Mock()
J.audio_queue.empty.return_value = True
J.audio_queue.get_nowait.side_effect = J.queue.Empty
J.audio_queue.get.return_value = b"son"
with contextlib.redirect_stdout(io.StringIO()):
    assert J._retablir_micro() == b"son"
assert [a.args[0] for a in J._patienter.call_args_list] == [6, 30]
assert not micro.peripherique_indisponible
J._ouvrir_micro.side_effect = RuntimeError("Error querying device -1")
with contextlib.redirect_stdout(io.StringIO()):
    assert micro.rouvrir(True, 1) is None and micro.peripherique_indisponible
J.etat.assert_called_with("veille")
print("OK perte de périphérique, attente espacée puis reprise")
# Exécuter uniquement le gestionnaire réel de la boucle principale, sans
# charger les modèles ni démarrer de programme ou de fenêtre.
import ast
import inspect
arbre = ast.parse(inspect.getsource(J.main))
bloc = next(b for b in arbre.body[0].body if isinstance(b, ast.Try)
            and any("arret_principal" in ast.unparse(h) for h in b.handlers))
bloc.body = ast.parse("raise RuntimeError('micro muet')").body
garde = ast.Module(body=[bloc], type_ignores=[])
try:
    exec(compile(garde, "<essai isolé>", "exec"), vars(J))
except RuntimeError as erreur:
    assert str(erreur) == "micro muet"
    assert J.rapport.call_args.args[0] == "arret_principal"
else:
    raise AssertionError("Une panne ne doit pas être signalée comme une sortie volontaire")
print("OK arrêt distingué d’un retour volontaire")
C.installe = lambda: True
C.connecte = lambda: False
with patch.object(C.subprocess, "Popen") as lancer:
    p = lancer.return_value
    p.poll.return_value = 1
    ok, message = C.connecter()
    assert not ok and "code 1" in message and "Terminal" in message
    p.poll.return_value = None
    C.DELAI_CONNEXION_S = 0
    assert "dépassé" in C.connecter()[1]
    p.terminate.assert_called_once()
    assert "annulée" in C.connecter(lambda: True)[1]
    J._compte.update(quand=J.time.time(), etat='deconnecte')
    C.connecte = lambda: True
    p.poll.return_value = 0
    assert C.connecter()[0] and C._EN_CACHE["relie"]
    assert not J._compte['quand']
    lancer.side_effect = OSError(5, "secret")
    assert "secret" not in C.connecter()[1]
print("OK connexion, délai, annulation et confidentialité", flush=True)
os._exit(0)
