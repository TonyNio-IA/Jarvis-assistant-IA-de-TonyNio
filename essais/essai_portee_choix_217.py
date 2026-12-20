"""Comptes et confirmations fictifs. Bloque toute ouverture et tout envoi."""
import sys
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as bac
import jarvis_demandes175 as doc
import jarvis_profils_navigateur as nav
import jarvis_profils as profils
import jarvis_extras as extras
import jarvis_enfant as enfant
import jarvis_permissions
import jarvis_comprendre as comprendre

c = bac.c

def proposer():
    doc._proposer("fictif", [(2.1, "fictif.txt", False)], True)


with patch.object(profils, "actif", return_value="A") as profil, \
        patch.object(doc, "_ouvrir_chemin") as ouvrir, \
        patch.object(jarvis_permissions, "retirer_autorisations"), \
        patch.object(enfant, "_lire", return_value={"actif": False}), \
        patch.object(enfant, "_ecrire"):
    proposer()
    profil.return_value = "B"
    doc.choix_fichier("oui")
    ouvrir.assert_not_called()
    profil.return_value = "A"
    doc.choix_fichier("oui")
    ouvrir.assert_not_called()
    proposer()
    doc.choix_fichier("oui")
    ouvrir.assert_called_once_with("fictif.txt")
    ouvrir.reset_mock()
    for changer in (lambda: extras.commande_invite("active le mode invité"),
                    lambda: extras.commande_invite("désactive le mode invité"),
                    lambda: enfant._regler(True), lambda: enfant._regler(False)):
        proposer()
        action = Mock()
        c.demander_confirmation(action)
        c._derniere_locale.update(texte="ouvre un document", quand=1)
        comprendre._sujet.update(nom="meteo", ville="Villefictive")
        changer()
        assert not c.confirmation_en_attente()
        assert not c._derniere_locale["texte"] and not comprendre._sujet["nom"]
        doc.choix_fichier("oui")
        ouvrir.assert_not_called()
        action.assert_not_called()

liste = [("a", "Travail Nord"), ("b", "Travail Est"), ("c", "Atelier 1")]
for q in ("travail sud", "atelier 2", "atelier 10", "travail 2", "boulot ouest"):
    assert nav.choisir(liste, q) == [], q
assert nav.choisir(liste, "bureau nord") == liste[:1]
assert nav.choisir(liste, "professionnel") == liste[:2]
assert nav.choisir(liste, "atelier 1") == liste[2:]
with patch.object(nav, "profils", return_value=liste), \
        patch.object(nav.jarvis_web, "navigateur_installe", return_value="fictif.exe"), \
        patch.object(nav, "lancer", return_value=True) as lancer:
    for q in ("travail sud", "atelier 2", "travail"):
        assert nav.commande("ouvre chrome avec mon profil " + q)
        lancer.assert_not_called()
    nav.commande("ouvre chrome avec mon profil bureau nord")
    lancer.assert_called_once_with("chrome", "a", "Travail Nord")
print("OK confirmations, profils, changement de mode, numéros et qualificatifs")
