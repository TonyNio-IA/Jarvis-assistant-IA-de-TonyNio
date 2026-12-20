"""Interdiction de relire une réponse ou un message du foyer au mauvais profil."""
from pathlib import Path
import contextlib, io, os, sys, tempfile
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_claude as J, jarvis_foyer as F, jarvis_profils as P, jarvis_extras as X

assert Path(F.FICHIER_MESSAGES).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
erreurs = []
def controle(valide, nom):
    if not valide:
        erreurs.append(nom)
with contextlib.redirect_stdout(io.StringIO()), patch("jarvis_coffre.retirer", return_value=True):
    ident = P._creer("Azura", False)
    P.activer(None)
    J.derniere_reponse = "Réponse fictive"
    P.activer(ident)
    controle(not J.derniere_reponse, "répétition après changement")
    J.derniere_reponse = "Autre réponse"
    P.activer(ident)
    controle(J.derniere_reponse == "Autre réponse", "même personne")
    F._ecrire(F.FICHIER_MESSAGES, [{"pour":ident, "de":"Test", "texte":"Secret fictif"}])
    X.commande_invite("active le mode invité")
    assert X.invite()
    controle(not J.derniere_reponse, "répétition invité")
    inter = Path(F.FICHIER_MESSAGES).read_bytes()
    controle(not F.messages_en_attente(), "lecture invité")
    controle(inter == Path(F.FICHIER_MESSAGES).read_bytes(), "consommation invité")
    J.derniere_reponse = "Conversation invité"
    X.commande_invite("désactive le mode invité")
    controle(not J.derniere_reponse, "sortie invité")
    controle("Secret fictif" in F.messages_en_attente(), "retour propriétaire")
    controle(not F.messages_en_attente(), "lecture unique")
    P.activer(None)
    F.commande_message("dis à Azura que la livraison est arrivée")
    assert F._lire(F.FICHIER_MESSAGES, [])
    P._supprimer(ident)
    ident = P._creer("Azura",False)
    P.activer(ident)
    controle(not F.messages_en_attente(), "homonyme recréé")
    P.activer(None)
    F.commande_message("dis à Azura que le repas est prêt")
    msg = F.messages_en_attente(ident)
    controle("repas" in msg and "livraison" not in msg, "destinataire tablette")
    controle(not F.messages_en_attente(ident), "lecture unique tablette")
    F._ecrire(F.FICHIER_MESSAGES, [{"pour":"", "de":"Test", "texte":f"message {i}"} for i in range(7)])
    premier, second = F.messages_en_attente(), F.messages_en_attente()
    controle(premier.count("Test") == 5 and second.count("Test") == 2, "troisième lot non perdu")
    controle(not F.messages_en_attente(), "tous lus")
print("Écarts", erreurs)
assert not erreurs
print("OK répétition, mode invité, destinataire et archivage")

