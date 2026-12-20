"""Gestion des profils fictifs, aucune suppression réelle et aucun accès aux comptes."""
import os, sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_profils as p
import jarvis_enfant as e
import jarvis_extras as x

succes = []
def controle(nom, bon):
    succes.append(bool(bon))
    if not bon:
        print("NON",nom)

def dire(t):
    return str(b.c.commande_instantanee([t]) or "")

p.activer(None)
e._regler(False)
adulte = p._creer("Azura", False)
enfant = p._creer("Mistral", True)
assert adulte and enfant
with patch.object(p,"_supprimer",return_value="simulation") as sup, patch.object(p,"_creer",return_value=None) as ajout:
    for nom, ident in [("enfant",enfant), ("adulte",adulte)]:
        sup.reset_mock()
        p.activer(ident)
        b.c._attente = None
        r = dire("supprime le profil de Azura")
        if nom == "enfant":
            controle("aucune confirmation enfant",not b.c.confirmation_en_attente() and "enfant" in r)
            dire("oui")
            controle("aucune suppression",not sup.called)
            r = dire("crée un profil pour Iris")
            controle("aucune création",not ajout.called and "enfant" in r)
        else:
            controle("confirmation adulte",b.c.confirmation_en_attente())
            dire("non")
            controle("annulation",not sup.called)
            dire("supprime le profil de Azura")
            dire("oui")
            controle("confirmation positive adulte",sup.call_args is not None and sup.call_args.args==(adulte,))
p.activer(enfant)
with patch.object(p,"_ecrire",side_effect=AssertionError("écriture interdite")) as ecriture:
    controle("création directe bloquée", p._creer("AzuraB", False) is None and not ecriture.called)
    for cible in (adulte, enfant, "inconnu"):
        try:
            r = p._supprimer(cible)
        except AssertionError:
            r = ""
        controle("protection avant écriture",not ecriture.called and "enfant" in r)
        ecriture.reset_mock()
print(sum(succes),"/",len(succes))
sys.exit(0 if all(succes) else 1)

