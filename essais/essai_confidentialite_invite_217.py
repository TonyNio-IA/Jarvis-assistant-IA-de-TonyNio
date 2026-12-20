"""Confidentialité des données fictives dans la chaîne de commandes, sans réseau ni effet réel."""
import contextlib, io, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_apprentissage as A, jarvis_memoire as M, jarvis_profils as P, jarvis_extras as X
c = b.c
assert Path(M.FICHIER).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
def dit(t):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([t]) or "")

with contextlib.redirect_stdout(io.StringIO()):
    ident = P._creer("Azura", False)
    P.activer(None)
appels = []
c.demander_confirmation(lambda: appels.append(1))
assert c.confirmation_en_attente()
P.activer(ident)
assert not c.confirmation_en_attente()
dit("oui")
assert not appels
P.activer(None)
dit("retiens que le code du portail est 4821")
dit("oui")
A.retenir("c'est trop fort", "baisse le son")
assert "4821" in dit("quel est le code du portail")
assert "c'est trop fort" in A.appris()
avant = (M.faits(), A.appris(), P._lire())
c.demander_confirmation(lambda: appels.append(2))
X.commande_invite("active le mode invité")
assert X.invite() and not c.confirmation_en_attente()
erreurs = []
assert M.retenir("donnée fictive du visiteur") is None
assert not M.tout_effacer()
assert not M.faits_dits() and not M.tous()
assert not A.oublier_phrase("c'est trop fort")
assert "invité" in A.retenir("vive la neige", "baisse le son")
assert not A.appris()
assert A.reecrire(["c'est trop fort"]) == ["c'est trop fort"]
assert "invité" in dit("quel est le code du portail").lower()
def controle(ok, etiquette):
    if not ok:
        erreurs.append(etiquette)

for demande in ("quel est le code du portail", "qu'est-ce que tu sais sur moi",
                "qu'est-ce que tu as appris", "liste les profils", "oublie ce que tu as appris",
                "crée un profil pour Iris", "passe sur le profil de Azura", "supprime le profil de Azura"):
    reponse = dit(demande).lower()
    controle(not any(s in reponse for s in ("4821", "trop fort", "azura")), demande)
    controle(not c.confirmation_en_attente(), "confirmation " + demande)
    controle(not P.actif(), "changement " + demande)
    dit("oui")
controle(not A.appris() and not M.faits(), "accès direct")
controle(not M.sur("portail"), "sujet")
controle(A.reecrire(["c'est trop fort"]) == ["c'est trop fort"], "réécriture")
from unittest.mock import patch
with patch.object(M, "_charger", side_effect=AssertionError("lecture privée")) as lecture:
    for phrase in ("cherche dans nos conversations le jardin", "quand on a parlé du jardin",
                   "efface nos conversations", "vide l'historique de nos conversations"):
        controle("invité" in dit(phrase).lower() and not c.confirmation_en_attente(), phrase)
    for phrase in ("qui suis-je", "tu sais qui je suis", "je suis né quand",
                   "je suis né le 3 mars 1990", "corrige ce souvenir : mon chat s'appelle Félix",
                   "oublie tout ce que je t'ai appris", "quel âge ai-je"):
        controle("invité" in dit(phrase).lower() and not c.confirmation_en_attente(), phrase)
    lecture.assert_not_called()
controle(bool(dit("quelle heure est-il")), "commande publique")
dit("désactive le mode invité")
assert not X.invite()
controle(avant == (M.faits(), A.appris(), P._lire()), "données après retour")
controle(not appels, "confirmation précédente")
print("Écarts", erreurs)
assert not erreurs
print("OK invité, retour au propriétaire et confirmations interprofils")

# Les prénoms de profils peuvent être réutilisés, y compris deux fois dans la même seconde.
from unittest.mock import patch
with patch("jarvis_coffre.retirer", return_value=True):
    auteurs = set()
    for gout in ("le violon", "la guitare", "le piano"):
        ident = P._creer("Azura", False)
        P.activer(ident)
        assert not M._gouts(), M._gouts()
        assert M.retenir("j'aime " + gout)
        auteurs.add(M._auteur())
        P.activer(None)
        P.activer(ident)
        assert M._gouts() == ["j'aime " + gout]
        assert M._prenom_de(M._auteur()) == "Azura"
        assert not M.sur_la_personne(ident, "Azura") or all(gout in s for s in M.sur_la_personne(ident, "Azura"))
        P._supprimer(ident)
    assert len(auteurs) == 3
    assert len(list((Path(P.DOSSIER) / "_supprimes").glob("azura-*"))) == 3
    assert all(any(gout in t for t in M.faits()) for gout in ("violon", "guitare", "piano"))
print("OK trois générations et souvenirs du foyer conservés")

