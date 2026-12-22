# -*- coding: utf-8 -*-
"""2.19 (pistes du Centre) : « vérifie la stabilité de ma connexion », « ping, pertes de paquets », « pourquoi mon jeu
rame ». Mesures FICTIVES injectées : aucun accès au réseau, rien n'est changé sur le PC, données provisoires seulement."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_stabilite_219_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_demandes175
import jarvis_sante_pc
import jarvis_wifi as W

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


CABLE = "Il n'existe aucune interface sans fil sur le système."
WIFI = "    Nom : Wi-Fi\n    État : connecté\n    SSID : Reseau-Fictif\n    Signal : {} %\n"
appels = []


def mesures(valeurs):
    def rendre():
        appels.append(1)
        return list(valeurs)
    return rendre


with patch.object(W, "lecteur", lambda: CABLE):
    for phrase in ("vérifie la stabilité de ma connexion", "teste la stabilité du wifi", "quel est mon ping",
                   "est-ce que ma connexion internet est stable", "mesure la latence de ma connexion",
                   "est-ce que j'ai des pertes de paquets sur ma connexion",
                   "analyse ce que tu peux depuis windows : ping, stabilité du wi-fi, pertes de paquets",
                   "je ne te demande pas de piloter ma livebox, analyse le ping et la stabilité du wi-fi",
                   "est-ce que j'ai des micro-coupures internet", "vérifie si ma connexion est instable"):
        with patch.object(W, "mesureur", mesures([20.0, 22.0, 19.0, 21.0] * 3)):
            r = W.commande(phrase)
        verifier(r and "12 fois" in r and "moyen de 20 ou 21".split()[0] in r and "stable" in r and "rien changé" in r, f"« {phrase} » : mesure dite", r)
    with patch.object(W, "mesureur", mesures([20.0, 22.0, 19.0, 21.0] * 3)):
        r = W.commande("vérifie la stabilité de ma connexion")
    verifier(r and "moyen de 20 millisecondes, de 19 à 22" in r and "Aucun essai raté : la connexion est stable" in r
             and "Signal" not in r and "pas un suivi pendant une partie" in r, "connexion stable, PC relié par câble", r)
    with patch.object(W, "mesureur", mesures([20.0, None, 25.0, None, 22.0, 21.0, 20.0, 23.0, 22.0, 21.0, 20.0, 22.0])):
        r = W.commande("vérifie la stabilité de ma connexion")
    verifier(r and "2 essais sur 12 ont échoué" in r and "décroche par moments" in r and "stable." not in r, "essais ratés : dits", r)
    with patch.object(W, "mesureur", mesures([20.0, None] + [21.0] * 10)):
        r = W.commande("vérifie la stabilité de ma connexion")
    verifier(r and "1 essai sur 12 a échoué" in r, "un seul essai raté : accord correct", r)
    with patch.object(W, "mesureur", mesures([20.0, 21.0, 400.0, 22.0, 20.0, 21.0, 19.0, 20.0, 22.0, 21.0, 20.0, 21.0])):
        r = W.commande("vérifie la stabilité de ma connexion")
    verifier(r and "varie beaucoup" in r and "irrégulière" in r, "temps de réponse très variable : dit", r)
    for nom, valeurs in (("rien ne passe", [None, None, None]), ("aucune mesure", [])):
        with patch.object(W, "mesureur", mesures(valeurs)):
            r = W.commande("vérifie la stabilité de ma connexion")
        verifier(r == "Internet ne répond pas depuis ce PC : aucun de mes essais n'est passé. Je n'ai rien changé.", nom, r)

    def panne():
        raise OSError("fictif")
    with patch.object(W, "mesureur", panne):
        verifier("ne répond pas" in (W.commande("vérifie la stabilité de ma connexion") or ""), "mesure en panne : rien d'inventé")
    del appels[:]
    with patch.object(W, "mesureur", mesures([20.0] * 12)):
        for phrase in ("comment améliorer la stabilité de ma connexion", "comment baisser mon ping", "le ping-pong est un sport stable",
                       "cette version est-elle stable", "quel est le mot de passe du wifi", "à quel wifi est connecté le pc",
                       "teste le débit", "la stabilité politique du pays"):
            r = W.commande(phrase)
            verifier(not (r and "fois de suite" in r), f"« {phrase} » : pas une mesure de stabilité", r)
    verifier(not appels, "ces phrases ne lancent aucune mesure")
for signal, attendu, absent in ((82, "Signal Wi-Fi : 82 %.", "faible"), (35, "Il est faible", "zzz")):
    with patch.object(W, "lecteur", lambda s=signal: WIFI.format(s)), patch.object(W, "mesureur", mesures([20.0] * 12)):
        r = W.commande("vérifie la stabilité de mon wifi")
    verifier(r and f"Signal Wi-Fi : {signal} %" in r and attendu in r and absent not in r, f"en Wi-Fi, signal {signal} %", r)
# sans mesure injectée, le réseau est coupé pendant l'essai : trois essais au plus, puis la phrase honnête
with patch.object(W, "lecteur", lambda: CABLE), patch.object(W.socket, "create_connection", side_effect=OSError("coupé")) as prise, \
        patch.object(W.time, "sleep", lambda s: None):
    r = W.commande("vérifie la stabilité de ma connexion")
verifier("ne répond pas" in r and prise.call_count == 3, "réseau coupé : trois essais seulement, pas d'attente", f"{prise.call_count} {r}")
with patch.object(W, "lecteur", lambda: WIFI.format(70)):
    verifier("Reseau-Fictif" in (W.commande("à quel wifi est connecté le pc") or ""), "l'ancienne question du Wi-Fi répond toujours")
# « pourquoi mon jeu rame » : le bilan du PC, plus la phrase sur la lenteur de Jarvis
for phrase in ("pourquoi mon jeu rame", "pourquoi fivem rame", "pourquoi ma partie rame"):
    verifier(jarvis_demandes175.blague_et_lenteur(phrase) is None, f"« {phrase} » : plus la réponse sur la lenteur de Jarvis")
verifier("presque instantané" in (jarvis_demandes175.blague_et_lenteur("pourquoi tu es si lent") or ""), "« pourquoi tu es si lent » : réponse d'avant gardée")
with patch.object(jarvis_sante_pc, "bilan", lambda: "BILAN FICTIF"):
    for phrase in ("pourquoi mon jeu rame", "pourquoi fivem bugue", "mon jeu bug tout le temps", "mon jeu se fige", "mon jeu freeze"):
        verifier(jarvis_sante_pc.commande(phrase) == "BILAN FICTIF", f"« {phrase} » : bilan du PC")
    verifier(jarvis_sante_pc.commande("mon jeu rame à cause du wifi") != "BILAN FICTIF", "jeu qui rame à cause du Wi-Fi : pas le bilan du PC")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
