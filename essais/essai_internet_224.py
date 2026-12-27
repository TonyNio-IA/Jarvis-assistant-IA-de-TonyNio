# -*- coding: utf-8 -*-
"""Réseau et assistant indisponibles, sans adresse distante ni ouverture réelle."""
import os
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
with tempfile.TemporaryDirectory() as espace:
    os.environ["JARVIS_DONNEES_ESSAI"] = espace
    import jarvis_panne as P
    import jarvis_local as L
    import jarvis_web as W
    import jarvis_notes_maj as N
    import jarvis_enfant, jarvis_extras, jarvis_assistants
    from contextlib import ExitStack
    import jarvis_souvenirs, jarvis_personnalite
    q = "quelle est la note du film annoncé hier"
    def interdit(*a, **k):
        raise AssertionError("Une action extérieure a été demandée")
    reponse = "Je n'ai pas accès à Internet pour vérifier les notes des films."
    ouvre, attente = [], []
    def demander():
        return L.proposer_google_apres_ia(q, reponse, attente.append, ouvre.append)
    with ExitStack() as controles:
        for module, nom, resultat in ((L, "_claude_installe", False), (L, "_vous", False),
                                      (jarvis_enfant, "actif", False), (jarvis_extras, "invite", False),
                                      (jarvis_assistants, "utilisable_maintenant", False),
                                      (jarvis_personnalite,"style_hors_ligne",None),(jarvis_souvenirs,"prive",False)):
            controles.enter_context(patch.object(module,nom,return_value=resultat))
        controles.enter_context(patch("socket.create_connection",side_effect=interdit))
        controles.enter_context(patch.object(W,"ouvrir_devant",side_effect=interdit))
        P.signaler_connexion(False)
        assert P.hors_ligne()
        assert "locales" in demander() and not attente and not ouvre
        assert "locales" in W._ouvrir_recherche("{}", "météo", "Google")
        assert "locales" in N.repondre("fais une recherche google", interdit, interdit)
        assert "locales" in L.sans_claude(q,q,interdit,interdit)
        for t in ("merci", "ouvre chrome", "comment ça va", "quoi de neuf"):
            assert L.sans_claude(t,t,interdit,interdit) is None, t
        P.signaler_connexion(True)
        assert "Google" in demander() and len(attente) == 1 and not ouvre
        P.signaler_connexion(False)
        assert "locales" in attente.pop()() and not ouvre
        P.signaler_connexion(True)
        assert "Google" in demander() and len(attente) == 1
        assert "recherche" in attente.pop()() and len(ouvre) == 1
        P.signaler_connexion(False)
        with patch.object(P.time,"monotonic",return_value=P._etat_reseau[0]+15):
            with patch("ctypes.windll.wininet.InternetGetConnectedState",return_value=1):
                assert not P.hors_ligne()
            with patch("ctypes.windll.wininet.InternetGetConnectedState",return_value=0):
                assert P.hors_ligne()
print("OK — coupure, distinction avec une panne du service, confirmation et reconnexion")
