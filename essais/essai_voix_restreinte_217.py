"""Les droits de voix dépendent du profil, les restrictions protègent aussi un adulte en mode enfant."""
import sys, os, io, contextlib
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_enfant as E, jarvis_profils as P, jarvis_voix as V, jarvis_extras as X

erreurs = []
def controle(nom, attendu):
    entendu = V.voix_du_moment()
    if entendu != attendu:
        erreurs.append(nom)
def parler(t):
    return str(b.c.commande_instantanee([t]) or "")

with contextlib.redirect_stdout(io.StringIO()):
    P.activer(None)
    E._regler(False)
    grand = P._creer("Azura", False)
    petit = P._creer("Mistral", True)
    autre = P._creer("Bois", True)
    for ident in (None, grand):
        P.activer(ident)
        parler("active le mode enfant")
        assert E.actif()
        controle("adulte sous filtre", V.VOIX)
        parler("désactive le mode enfant")
        assert not E.actif()
    P.activer(petit)
    controle("profil enfant", V.VOIX_ENFANT)
    for demande in ("désactive le mode enfant", "coupe le mode enfant", "quitte le mode enfant"):
        reponse = parler(demande)
        if not E.actif() or "désactivé" in reponse:
            erreurs.append(demande)
        E._regler(True)
    with patch.object(E, "_lire", return_value={}):
        if not E.actif():
            erreurs.append("fichier de réglage indisponible")
    P.activer(autre)
    controle("autre enfant", V.VOIX_ENFANT)
    with patch.object(V, "VOIX_ENFANT_ACTIVE", False):
        controle("option coupée", V.VOIX)
    with patch.object(X, "invite", return_value=True):
        controle("invité", V.VOIX)
        assert E.actif()
    P.activer(grand)
    assert not E.actif()
    E._regler(True)
    P.activer(petit)
    P.activer(grand)
    assert E.actif()
    controle("retour filtre actif", V.VOIX)
    with patch.object(E, "_ecrire", return_value=None):
        if "désactivé" in E.commande("désactive le mode enfant"):
            erreurs.append("échec écriture annoncé comme réussi")
    E._regler(False)
    with patch.object(E, "_ecrire", return_value=None):
        if "mode enfant activé" in E.commande("active le mode enfant").lower():
            erreurs.append("activation annoncée à tort")
print("Écarts", erreurs)
assert not erreurs
print("OK voix et protections distinctes, profils, invité, retour et panne de réglage")

