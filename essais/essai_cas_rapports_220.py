"""2.20 : deux cas vus dans les rapports après la 2.19. Faux Windows : aucune fenêtre réelle n'est touchée, aucune page
de Windows n'est ouverte."""
import os
import sys
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).parent.resolve()))
import bac_a_sable as b
assert b   # le bac à sable isole les données de cet essai
import jarvis_claude as J
import jarvis_fenetres as F

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))


# 1. « ferme Discord » : la fenêtre est cachée près de l'horloge (elle existe encore, mais n'est plus affichée)
faux = Mock()
with patch.object(F, "user32", faux), patch.object(F, "_constate", side_effect=lambda v, attente=1.5: bool(v())):
    faux.IsWindow.return_value, faux.IsWindowVisible.return_value = 1, 0
    r = F.verifier_action(F.fermer, 42, "Discord", "Je ferme Discord.")
    verifier("fermée" in r and "arrière-plan" in r and "encore ouverte" not in r, "fenêtre cachée près de l'horloge : dit tel quel", r)
    faux.IsWindow.return_value, faux.IsWindowVisible.return_value = 0, 0
    r = F.verifier_action(F.fermer, 42, "Discord", "Je ferme Discord.")
    verifier(r == "Je ferme Discord.", "fenêtre vraiment disparue : phrase habituelle", r)
    faux.IsWindow.return_value, faux.IsWindowVisible.return_value = 1, 1
    r = F.verifier_action(F.fermer, 42, "le Bloc-notes", "Je ferme le Bloc-notes.")
    verifier("encore ouverte" in r, "fenêtre toujours affichée (elle propose d'enregistrer) : échec dit comme avant", r)
    faux.IsWindow.side_effect = OSError("Windows ne répond pas")
    verifier(F._fenetre_cachee(42) is False, "Windows illisible : jamais « cachée » par supposition")

# 2. micro refusé par la confidentialité de Windows : la page est ouverte une fois, jamais pendant un essai
verifier("Accès au microphone" in J.MICRO_REFUSE_OUVERT and "écrire" in J.MICRO_REFUSE_OUVERT, "le message dit quoi activer et qu'on peut écrire")
with patch.object(J.os, "startfile") as ouvrir:
    J._confidentialite_ouverte[0] = False
    verifier(J._ouvrir_confidentialite_micro() is False and not ouvrir.called, "pendant un essai : aucune page de Windows n'est ouverte")
    propre = {k: v for k, v in os.environ.items() if k not in ("JARVIS_JOURNAL_ESSAI", "JARVIS_DONNEES_ESSAI")}
    with patch.dict(os.environ, propre, clear=True), patch.object(J.sys, "argv", [os.path.join("dossier_de_jarvis", "jarvis_reacteur.py")]):
        J._confidentialite_ouverte[0] = False
        verifier(J._ouvrir_confidentialite_micro() is True and ouvrir.call_args.args == ("ms-settings:privacy-microphone",),
                 "Jarvis lancé pour de vrai : la page Confidentialité, Microphone s'ouvre")
        verifier(J._ouvrir_confidentialite_micro() is False and ouvrir.call_count == 1, "une seule fois par lancement")
        J._confidentialite_ouverte[0] = False
        ouvrir.side_effect = OSError("refus")
        verifier(J._ouvrir_confidentialite_micro() is False, "si Windows refuse d'ouvrir la page : Jarvis garde l'ancien message")
    with patch.dict(os.environ, propre, clear=True), patch.object(J.sys, "argv", ["essai_quelconque.py"]):
        J._confidentialite_ouverte[0] = False
        ouvrir.reset_mock(side_effect=True)
        verifier(J._ouvrir_confidentialite_micro() is False and not ouvrir.called, "programme qui n'est pas Jarvis : rien n'est ouvert")
J._confidentialite_ouverte[0] = False
verifier(J.message_micro_inouvrable("x", "refuse")[0] == J.MICRO_REFUSE_MESSAGE, "le refus reste reconnu comme avant")
verifier(J.message_micro_inouvrable("x", "autorise")[0] != J.MICRO_REFUSE_MESSAGE, "micro autorisé par Windows : la page n'est pas ouverte")

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
