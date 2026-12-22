"""Reprises sur profils fictifs, sans voix, réseau ni commande système."""
from unittest.mock import patch, Mock
import bac_a_sable as bac
import jarvis_commandes as c
import jarvis_demandes218 as d
import jarvis_locuteur as loc
import jarvis_web as web

action = Mock()
c.demander_confirmation(action)
assert "annule" in c._commande_alimentation("ferme quand même ?")
assert not c.confirmation_en_attente()
action.assert_not_called()
assert web.nom_youtube_epele("a l i a") == "alia"
assert web.nom_youtube_epele("a la maison") == "a la maison"
with patch.object(web, "ouvrir_devant") as ouvrir:
    rep = bac.c.commande_instantanee(["recherche a l i a sur youtube"])
    assert ouvrir.called and ouvrir.call_args.args[0].endswith("alia"), (rep, ouvrir.call_args)
with patch.object(d, "_fermer_en_cours", return_value="confirmation"):
    assert d.commande("ferme les programmes en cours d'utilisation") == "confirmation"
assert "tarif" in d.commande("combien coûte Claude Pro en euros ?")
assert "créé" in d.commande("ajoute un rendez-vous mardi 23 à 10 h, essai")
assert d.commande("ajoute un rendez-vous dans Google Agenda") is None
with patch.object(loc, "disponible", return_value=True), patch.object(loc, "_noter"), patch.object(loc, "_charger", return_value={}), patch.object(loc.jarvis_profils, "actif", return_value=""):
    loc.annuler_guide()
    loc.commande("ne mémorise pas ma voix")
    assert not loc.guide_demande()
    loc.commande("apprends ma voix")
    assert loc.guide_demande()
    loc._guide["vecteurs"].append("fictif")
    assert "en cours" in loc.commande("apprends ma voix")
    assert not loc.guide_demande() and loc._guide["vecteurs"] == ["fictif"]
    loc.annuler_guide()
print("Reprises 2.19 OK")

with patch.object(c, "_fiches_youtube") as fiches:
    fiches.return_value = [("a", "Autre titre", "X", "")]
    assert c._selection_youtube("Alia", "") is None
    fiches.return_value = [("a", "Alia", "X", ""), ("b", "Alia", "Y", "")]
    assert c._selection_youtube("Alia", "") is None
    fiches.return_value = fiches.return_value[:1]
    assert c._selection_youtube("Alia", "") == ("a", "Alia")

import jarvis_commandes_base as base
with patch.object(web, "ouvrir_devant") as ouvrir:
    assert "quel logiciel" in base._commande_site("va sur le site pour pouvoir télécharger le programme")
    ouvrir.assert_not_called()
    assert base._commande_site("va sur le site de la caf")
    ouvrir.assert_called_once()
