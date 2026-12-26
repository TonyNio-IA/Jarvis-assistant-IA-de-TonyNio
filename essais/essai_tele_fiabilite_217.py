"""2.17 (objectif 13) : fiabilité des ordres à la télé. Télé FICTIVE en mémoire, aucun réseau, aucun appareil.
On vérifie que les touches envoyées ne changent pas, que la réponse dit ce que la télé annonce (niveau, sourdine, état),
que la sourdine n'est plus inversée par erreur, et que les demandes sans équivalent reçoivent une limite claire."""
import asyncio, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_tele as tv
from unittest.mock import patch

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:260]})" if not cond else ""))
    sys.stdout.flush()


class Tele:
    """Fausse télé : garde les touches reçues et fait évoluer son niveau comme une vraie le ferait."""
    def __init__(self, niveau=10, maximum=100, muet=False, allumee=True, bavarde=True, sourde=False):
        self.niveau, self.maximum, self.muet, self.is_on = niveau, maximum, muet, allumee
        self.bavarde, self.sourde, self.touches = bavarde, sourde, []

    @property
    def volume_info(self):
        return {"level": self.niveau, "max": self.maximum, "muted": self.muet} if self.bavarde else None

    def send_key_command(self, touche):
        self.touches.append(str(touche))
        if self.sourde:
            return
        if touche == "KEYCODE_VOLUME_UP":
            self.niveau = min(self.maximum, self.niveau + 1)
        elif touche == "KEYCODE_VOLUME_DOWN":
            self.niveau = max(0, self.niveau - 1)
        elif touche == "KEYCODE_VOLUME_MUTE":
            self.muet = not self.muet
        elif touche == "KEYCODE_POWER":
            self.is_on = not self.is_on

    def send_launch_app_command(self, appli):
        self.touches.append("appli " + appli)


async def _sans_attente(duree):
    return None


def lancer(coro):
    """Déroule l'envoi sans boucle d'événements ni attente réelle (le bac à sable bloque tout réseau)."""
    with patch.object(tv.asyncio, 'sleep', _sans_attente):
        try:
            coro.send(None)
        except StopIteration as fin:
            return fin.value
    raise RuntimeError("l'envoi attend autre chose qu'une pause")


tele = [Tele()]
appels, panne = [], [None]


def executer(actions, cible=None):
    appels.append(list(actions))
    if panne[0]:
        return False, panne[0]
    etat = lancer(tv._envoyer(tele[0], actions))
    tv._dernier_etat["allumee"] = None if etat is None else bool(etat)
    return True, ""


def dire(q, **reglages):
    tele[0] = Tele(**reglages) if reglages is not None and not reglages.pop("garder", False) else tele[0]
    appels.clear()
    return tv.commande(q)


with patch.object(tv, 'executer', executer), patch.object(tv, 'associe', lambda: True), patch.object(tv, 'teles', lambda: []):
    # --- volume : mêmes touches qu'avant, réponse lue sur la télé
    r = dire("monte le son de la télé")
    verifier(tele[0].touches == ["KEYCODE_VOLUME_UP"] * 3 and r == "Le son de la télé est passé de 10 à 13 sur 100.", "monter : 3 touches, niveau lu", (r, tele[0].touches))
    r = dire("baisse le son de la télé de 5")
    verifier(tele[0].touches == ["KEYCODE_VOLUME_DOWN"] * 5 and "de 10 à 5 sur 100" in r, "baisser de 5 : 5 touches, niveau lu", (r, tele[0].touches))
    r = dire("la télé est trop forte")
    verifier(tele[0].touches == ["KEYCODE_VOLUME_DOWN"] * 3 and "de 10 à 7" in r, "plainte « trop forte » : baisse lue", r)
    r = dire("monte le son de la télé", niveau=100)
    verifier("déjà au maximum" in r, "au maximum : dit, sans prétendre avoir monté", r)
    r = dire("baisse le son de la télé", niveau=0)
    verifier("déjà au minimum" in r, "au minimum : dit", r)
    r = dire("monte le son de la télé", niveau=99)
    verifier("de 99 à 100" in r, "butée atteinte en cours de route : niveau réel dit", r)
    r = dire("monte le son de la télé", sourde=True)
    verifier(len(tele[0].touches) == 3 and "aucun changement" in r and "passé" not in r, "télé qui ne suit pas : dit, jamais « passé de »", r)
    r = dire("monte le son de la télé", bavarde=False)
    verifier(tele[0].touches == ["KEYCODE_VOLUME_UP"] * 3 and r == "Je monte le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer.",
             "télé sans retour de niveau : comme avant", r)
    r = dire("monte le son de la télé", muet=True)
    verifier("passé" not in r and "confirmer" in r, "en sourdine : niveau non annoncé comme confirmé", r)
    # --- sourdine : plus d'inversion
    r = dire("coupe le son de la télé")
    verifier(tele[0].touches == ["KEYCODE_VOLUME_MUTE"] and tele[0].muet and r == "Le son de la télé est coupé.", "couper : une touche, sourdine lue", (r, tele[0].touches))
    verifier(appels[0] == [("touche", "KEYCODE_VOLUME_MUTE")], "l'action reste (« touche », sourdine) pour les essais existants", appels)
    r = dire("coupe le son de la télé", garder=True)
    verifier(len(tele[0].touches) == 1 and tele[0].muet and "déjà coupé" in r, "couper deux fois : pas de seconde touche, le son reste coupé", (r, tele[0].touches))
    r = dire("remets le son de la télé", garder=True)
    verifier(len(tele[0].touches) == 2 and not tele[0].muet and r == "Le son de la télé est remis.", "remettre : une touche, son remis lu", (r, tele[0].touches))
    r = dire("remets le son de la télé", garder=True)
    verifier(len(tele[0].touches) == 2 and not tele[0].muet and "déjà actif" in r, "remettre alors qu'il est actif : rien envoyé, le son n'est pas coupé", r)
    r = dire("coupe le son de la télé", bavarde=False)
    verifier(len(tele[0].touches) == 1 and "ne peux pas le confirmer" in r, "couper sans retour : comme avant", r)
    r = dire("remets le son de la télé", bavarde=False)
    verifier(len(tele[0].touches) == 1 and "Je coupe" not in r and "ne peux pas confirmer" in r, "remettre sans retour : ne dit plus « je coupe »", r)
    r = dire("coupe le son de la télé", sourde=True)
    verifier("n'indique pas" in r, "sourdine non suivie : dit", r)
    for q in ["ne coupe pas le son de la télé", "comment couper le son de la télé"]:
        r = dire(q)
        verifier(not tele[0].touches and not appels, f"« {q} » : rien envoyé", r)
    # --- après une reconnexion, pas de niveau annoncé
    t2 = Tele()
    tv._dernier_son.update(avant=None, apres=None, deja=False)
    lancer(tv._envoyer(t2, [("touche", "KEYCODE_VOLUME_UP")] * 3, {"n": 1}))
    verifier(len(t2.touches) == 2 and tv._dernier_son["avant"] is None, "reprise après coupure : touches restantes seulement, départ inconnu donc rien d'annoncé")
    # --- état, lecture seule
    r = dire("est-ce que la télé est allumée")
    verifier(appels == [[]] and not tele[0].touches and "est allumée" in r, "état : lu sans aucune touche (allumée)", (r, appels))
    r = dire("est-ce que la télé est éteinte", allumee=False)
    verifier(not tele[0].touches and "éteinte ou en veille" in r, "état : éteinte ou en veille", r)
    r = dire("la télé est-elle allumée")
    verifier(not tele[0].touches and "est allumée" in r, "« la télé est-elle allumée »", r)
    panne[0] = "La télé ne répond pas. Elle est peut-être éteinte ou débranchée."
    r = dire("est-ce que la télé est allumée")
    verifier(r == panne[0], "état, télé injoignable : l'échec est dit", r)
    panne[0] = None
    for q in ["la télé est allumée", "j'ai laissé la télé allumée", "la télé est éteinte depuis hier"]:
        r = dire(q)
        verifier(r is None and not appels, f"constat « {q} » : ni lecture ni ordre", r)
    # --- veille, chaînes, navigation
    r = dire("mets la télé en veille")
    verifier(tele[0].touches == ["KEYCODE_POWER"] and r == "C'est fait, la télé est éteinte.", "« mets la télé en veille » : éteinte, vérifié", (r, tele[0].touches))
    r = dire("mets la télé en veille", allumee=False)
    verifier(not tele[0].touches and "éteinte" in r, "déjà en veille : aucune touche", r)
    verifier(dire("mets le PC en veille") is None and not appels, "« mets le PC en veille » : pas la télé")
    for q, touches in [("change de chaîne", ["KEYCODE_CHANNEL_UP"]), ("zappe", ["KEYCODE_CHANNEL_UP"]), ("mets la 6", ["KEYCODE_6"]), ("mets la une", ["KEYCODE_1"]),
                       ("passe sur la 12", ["KEYCODE_1", "KEYCODE_2"]), ("mets la chaîne 27", ["KEYCODE_2", "KEYCODE_7"]),
                       ("reviens au menu de la télé", ["KEYCODE_HOME"]), ("retour sur la télé", ["KEYCODE_BACK"])]:
        r = dire(q)
        verifier(tele[0].touches == touches and ("ne peux pas le confirmer" in r or "demandée à la télé" in r), f"« {q} » : {touches}", (r, tele[0].touches))
    with patch.object(tv, 'associe', lambda: False):
        verifier(tv._chaine("mets la 6") is None and tv._chaine("mets la une") is None, "sans télé associée, « mets la 6 » n'est pas une chaîne")
    for q in ["mets la une de l'équipe", "mets la 6e symphonie", "ouvre les paramètres de la télé", "change de chaîne youtube préférée ?", "zappe cette chanson"]:
        r = dire(q)
        verifier(not tele[0].touches, f"« {q} » : aucune touche", (r, tele[0].touches))
    # --- limites dites
    for q in ["redémarre la télé", "tu peux redémarrer la télé", "réinitialise la télé"]:
        r = dire(q)
        verifier(r == "Je ne sais pas redémarrer la télé. Je n'ai rien changé." and not appels, f"« {q} » : limite dite, rien envoyé", r)
    for q in ["redémarre la freebox", "redémarre le pc", "redémarre"]:
        r = dire(q)
        verifier(r is None and not appels, f"« {q} » : pas la télé", r)
    # --- ce qui existait ne bouge pas
    r = dire("allume la télé", allumee=False)
    verifier(tele[0].touches == ["KEYCODE_POWER"] and r == "C'est fait, la télé est allumée.", "allumer : inchangé", r)
    r = dire("mets TF1")
    verifier(tele[0].touches == ["KEYCODE_1"] and "chaîne 1" in r.lower(), "mets TF1 : inchangé", r)
    r = dire("mets pause sur la télé")
    verifier(tele[0].touches == ["KEYCODE_MEDIA_PLAY_PAUSE"], "pause : inchangé", r)
    r = dire("éteins la télé dans dix minutes")
    verifier(not appels and "éteindrai la télé" in r, "ordre différé : programmé, rien envoyé tout de suite (2.23, n° 191)", r)
    r = dire("mets la télé en veille", allumee=True, bavarde=False)
    verifier(tele[0].touches == ["KEYCODE_POWER"], "veille sur une télé sans retour de volume", r)
    # --- enfant
    r = tv.commande("allume la télé", enfant=True)
    verifier("parent" in r, "enfant : allumer reste réservé", r)

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
