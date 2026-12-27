"""Reproductions hors ligne issues des vérifications sur téléviseur et console."""
import os
import sys
import types
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_appletv as apple
import jarvis_ps5 as ps
import jarvis_tele as tv

faits, echecs = 0, []
def verifie(ok, titre):
    global faits
    faits += 1
    if not ok:
        echecs.append(titre)
        print("NON", titre)

# Un silence réseau, y compris sans adresse, ne donne aucun état certain.
consoles = [("PS5-Salon", "192.0.2.2"), ("PS5-Chambre", None)]
with patch.object(ps, "_consoles", return_value=consoles), patch.object(ps, "_derniere_ip", {}), \
        patch.object(ps, "_demander", return_value=(None, {})) as lire:
    for nom in ("salon", "chambre"):
        r = ps.commande("La PS5 du " + nom + " est allumée ?") or ""
        verifie(nom in r.lower() and "éteinte" not in r and ("répond" in r or "vérifier" in r), "état inconnu " + nom)
    verifie(all(a.args[0] == "192.0.2.2" for a in lire.call_args_list), "jamais d'adresse inventée")
    with patch.object(ps, "pilotage_disponible", return_value=True), patch.object(ps, "allumer", return_value="action") as action:
        r = ps.commande("allume la PS5 du salon ou de la chambre")
        verifie(not action.called and "?" in (r or ""), "deux consoles citées")
        r = ps.commande("allume la PS5 du salon")
        verifie(action.call_count == 1 and action.call_args.args[0] == "PS5-Salon", "une console nommée")
with patch.object(ps, "etats", return_value=[("PS5", "allumee", {})]):
    r = ps.commande("quelle application est ouverte sur la PS5") or ""
    verifie("allumée" in r and "application" in r and "pas" in r, "pas de titre supposé")
with patch.object(ps, "etats", return_value=[("PS5", "allumee", {"running-app-name": "Jeu test"})]):
    verifie("Jeu test" in (ps.commande("quel jeu est lancé sur la PS5") or ""), "titre effectivement annoncé")
verifie("veille" in ps._phrase("PS5", "veille", {}, True), "veille explicite")
verifie("allumée" in ps._phrase("PS5", "allumee", {}, True), "allumage explicite")

# Une marque demandée ne doit pas retomber sur le Player par défaut.
player = dict(nom="du salon", mots=["salon"], appareil="player", defaut=True)
sony = dict(nom="Sony", mots=["sony", "chambre"], appareil="TeleTest", associee=True)
with patch.object(tv, "executer", return_value=(True, "")) as envoi, patch.object(tv, "teles", return_value=[player]) as liste:
    for marque in ("Sony", "LG", "Samsung", "Philips", "TCL", "Hisense", "Panasonic", "Bravia"):
        r = tv.commande("monte le son de la télé " + marque) or ""
        verifie(not envoi.called and ("identifi" in r or "associ" in r or "?" in r), "marque inconnue " + marque)
        envoi.reset_mock()
    liste.return_value = [player, sony]
    for demande, attendu in (("télé", None), ("télé du salon", None), ("télé Sony", sony), ("TV de la chambre", sony)):
        tv.commande("monte le son de la " + demande)
        verifie(envoi.call_count == 1 and (envoi.call_args.args[1:] or (None,))[0] == attendu, demande)
        envoi.reset_mock()
    for demande in ("la télé Sony ou celle du salon", "la télé du salon Sony", "la télé LG du salon"):
        r = tv.commande("monte le son de " + demande) or ""
        verifie(not envoi.called and r, "appareils contradictoires " + demande)
        envoi.reset_mock()
    liste.return_value = [sony, dict(sony, appareil="TeleTest2")]
    verifie(bool(tv.commande("baisse le son de la télé Sony")) and not envoi.called, "deux téléviseurs de même marque")
    liste.return_value = [dict(player, mots=["chambre"]), dict(sony, mots=["chambre de paul"])]
    tv.commande("baisse le son de la télé de la chambre de Paul")
    verifie(envoi.call_count == 1 and envoi.call_args.args[1]["appareil"] == "TeleTest", "nom complet prioritaire")

# Simulation synchrone, aucune boucle réseau ni lecture du trousseau de l'utilisateur.
class Audio:
    def __init__(self, mode):
        self.mode, self.n, self.niveau = mode, 0, 40
    @property
    def volume(self):
        if self.mode == "indisponible":
            raise NotImplementedError
        return self.niveau if self.mode != "invalide" else float("nan")
    async def volume_up(self):
        self.n += 1
        self.niveau += {"ok": 1, "inverse": -1, "partiel": self.n == 1}.get(self.mode, 0)
    async def volume_down(self):
        self.n += 1
        self.niveau -= 1

for mode in ("indisponible", "invalide", "stable", "inverse", "partiel", "ok", "baisse"):
    audio = Audio(mode)
    async def connexion(ip):
        return types.SimpleNamespace(audio=audio)
    with patch.object(apple, "_connexion", connexion), patch.object(apple, "_volume", {"tentes": 0}):
        c = apple._crans("192.0.2.7", "volume_down" if mode == "baisse" else "volume_up", 2)
        try:
            c.send(None)
        except StopIteration as fin:
            ok = fin.value
        except apple.VolumeIncomplet as erreur:
            ok = False
            verifie("pas confirmé" in str(erreur), "changement incertain annoncé " + mode)
        else:
            raise AssertionError("attente imprévue")
        verifie(ok == (mode in ("ok", "baisse")) and audio.n == 2, "2 crans, bonne réponse " + mode)
print(f"{faits-len(echecs)} réussis, {len(echecs)} ratés.")
sys.exit(int(bool(echecs)))
