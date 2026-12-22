"""2.20 : micro ENTIÈREMENT coupé par le clic droit (demande de TonyNio). Faux micro, faux réglages, bac à sable :
aucun périphérique réel n'est ouvert, aucun réglage réel n'est écrit."""
import ast
import sys
from pathlib import Path
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).parent.resolve()))
import bac_a_sable as b
assert b   # le bac à sable isole les données de cet essai
import jarvis_claude as J
import jarvis_reglages_ui as ui
import jarvis_commandes_base as base

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))


class FauxFlux:
    def __init__(self):
        self.arrets = self.fermetures = 0

    def stop(self):
        self.arrets += 1

    def close(self):
        self.fermetures += 1


with patch.object(ui, "regler") as sauver, patch("jarvis_profils.actif", return_value="principal"):
    # 1. les deux genres de coupure
    J.regler_micro(False)
    J.regler_micro(True)
    verifier(J.micro_coupe and not J.micro_total, "coupure à la voix : coupé, mais pas entièrement (« rallume le micro » reste possible)")
    J.regler_micro(False)
    J.regler_micro(True, total=True)
    verifier(J.micro_coupe and J.micro_total, "coupure par le menu : entièrement coupé")
    verifier(("micro_total", True) in [c.args for c in sauver.call_args_list], "le choix « entièrement » est enregistré (gardé après redémarrage)")
    J.regler_micro(False)
    verifier(not J.micro_coupe and not J.micro_total, "rallumé : plus rien de coupé")
    verifier(sauver.call_args_list[-1].args == ("micro_total", False), "rallumé : le choix « entièrement » est effacé")
    J.appliquer_micro(True)
    verifier(J.micro_coupe and not J.micro_total, "réglage retrouvé au démarrage sans « entièrement » : coupure simple")
    J.micro_total = True          # comme le fait le chargement des réglages
    J.appliquer_micro(True)
    verifier(J.micro_total, "le genre de coupure retrouvé n'est pas écrasé par le second réglage")
    J.appliquer_micro(False)
    verifier(not J.micro_total, "micro rallumé par les réglages : « entièrement » retombe")

    # 2. le menu du réacteur demande la coupure entière
    source_menu = (Path(J.__file__).parent / "jarvis_affichage.py").read_text("utf8")
    verifier("regler_micro(not jarvis_claude.micro_coupe, total=True)" in source_menu, "clic droit → « Couper le micro » : coupure entière")

    # 3. micro entièrement coupé : le micro de Windows est fermé, aucun son n'est rendu
    flux = FauxFlux()
    micro = J._MicroRobuste()
    micro.flux = flux
    J.regler_micro(True, total=True)
    J.audio_queue.put(b"ancien son")
    with patch.object(J, "_micro_actif", micro), patch.object(J.time, "sleep") as dormir:
        bloc = J._battement_micro_ferme()
        verifier(bloc == b"", "aucun son rendu à la boucle (bloc vide)", bloc)
        verifier(micro.flux is None and flux.arrets == 1 and flux.fermetures == 1, "le micro de Windows est arrêté et fermé")
        verifier(J.audio_queue.empty(), "le son déjà reçu est oublié")
        verifier(J.niveau_micro == 0.0, "le niveau affiché retombe à zéro")
        verifier(J._ferme_par_coupure[0] is True and dormir.called, "la boucle attend sans rien lire")
        J._battement_micro_ferme()
        verifier(flux.arrets == 1 and flux.fermetures == 1, "second battement : rien n'est rouvert ni refermé")

    # 4. au démarrage avec la coupure entière : rien n'est ouvert
    with patch.object(J, "_ouvrir_micro") as ouvrir:
        J._ferme_par_coupure[0] = False
        m2 = J._MicroRobuste()
        m2.__enter__()
        verifier(not ouvrir.called and m2.flux is None and J._ferme_par_coupure[0], "démarrage micro entièrement coupé : le micro de Windows n'est pas ouvert")
        m2.__exit__(None, None, None)

    # 5. rallumer : le micro est rouvert, l'écoute repart de zéro
    J.regler_micro(False)
    reco = Mock()
    m3 = Mock()
    m3.flux = None
    m3.rouvrir.return_value = b"bloc"
    with patch.object(J, "_micro_actif", m3):
        J._rouvrir_apres_coupure(reco)
    verifier(m3.rouvrir.called and reco.Reset.called and J._ferme_par_coupure[0] is False, "rallumé : micro rouvert, reconnaissance remise à zéro")
    m4 = Mock()
    m4.flux = None
    m4.rouvrir.return_value = None
    with patch.object(J, "_micro_actif", m4):
        J._rouvrir_apres_coupure(Mock())
    verifier(m4._attendre_ouverture.called, "si Windows refuse de rouvrir : Jarvis attend et réessaie, sans s'arrêter")

    # 6. à l'écrit, « rallume le micro » marche toujours (la voix, elle, n'est plus entendue)
    J.regler_micro(True, total=True)
    r = base.commande_micro("rallume le micro")
    verifier(r and not J.micro_coupe and not J.micro_total, "« rallume le micro » à l'écrit rallume aussi la coupure entière", r)
    J.regler_micro(False)

# 7. dans la boucle d'écoute : coupure entière = aucune reconnaissance, et le battement remplace la lecture du micro
arbre = (Path(J.__file__)).read_text("utf8")
i_total = arbre.find("if micro_total:                 # 2.20")
i_reco = arbre.find("if recognizer.AcceptWaveform(data):", i_total)
verifier(0 < i_total < i_reco and "continue" in arbre[i_total:i_reco], "boucle : « entièrement coupé » sort AVANT toute reconnaissance")
i_bat = arbre.find("data = _battement_micro_ferme()")
i_lit = arbre.find("data, premier_son_recu = _prochain_bloc(audio_queue, debut_ecoute, premier_son_recu)")
verifier(0 < i_bat < i_lit and "else:" in arbre[i_bat:i_lit], "boucle : micro entièrement coupé → battement, sinon lecture du micro")
ast.parse(arbre)

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
