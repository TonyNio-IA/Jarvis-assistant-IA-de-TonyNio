# -*- coding: utf-8 -*-
"""2.24 : fiabilité de la maison. Lumière presque éteinte, télé et enceinte dans la même pièce, crans de volume de l'Apple TV,
volets et aspirateur dont l'état arrive en retard. Logement FICTIF, faux serveur en mémoire, fausse Apple TV, horloge simulée :
aucun réseau, aucun appareil, aucune fenêtre. À ranger dans essais/ avec le correctif."""
import asyncio
import concurrent.futures
import json
import os
import sys
import threading
import time
import types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyatv.exceptions                          # avant le bac à sable, qui remplace des fonctions de Windows ; rien n'est cherché ni ouvert
import pyatv.interface
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_appletv as atv
import jarvis_assistants
import jarvis_enfant
import jarvis_extras
import jarvis_mails
import jarvis_maison as h
import jarvis_maison_ui as ui
import jarvis_rapports

ok, partie = [], [""]


def verifier(cond, nom, detail=""):
    ok.append((partie[0], bool(cond)))
    print(("OK    " if cond else "NON   ") + partie[0] + " | " + nom + (f"  → {str(detail)[:300]}" if not cond else ""), flush=True)


# ---------- le temps simulé : dormir avance l'horloge, sans attendre pour de vrai ----------
avance, vrai_monotonic, vrai_sleep = [0.0], time.monotonic, time.sleep
dodos = []


def dormir(s):
    if threading.current_thread() is not threading.main_thread():
        return vrai_sleep(s)                                  # les fils de fond de Jarvis gardent leur vrai temps
    dodos.append(s)
    avance[0] += s


vrai_appel = h.appel


# ---------- le faux Home Assistant ----------
CFG = {"appareils": {}}
etat, ordres, lectures, prevus, codes = {}, [], [], [], []
retard, sans_reponse, muet_apres = [0.0], [False], [False]


def monde(appareils, **etats):
    CFG["appareils"] = dict(appareils)
    etat.clear()
    for ident in appareils.values():
        e = etats.get(ident.replace(".", "_"), "off")
        e = e if isinstance(e, dict) else {"state": e}
        etat[ident] = {"entity_id": ident, "state": e["state"], "attributes": {k: v for k, v in e.items() if k != "state"}}
    for l in (ordres, lectures, prevus, codes, dodos):
        l.clear()
    retard[0], sans_reponse[0], muet_apres[0] = 0.0, False, False
    h._dernier.update(objet="", piece="", quand=0.0, profil=None)


def appel(cfg, chemin, donnees=None):
    maintenant = time.monotonic()
    for p in [p for p in prevus if p[0] <= maintenant]:       # l'état annoncé par Home Assistant, avec son retard
        prevus.remove(p)
        etat[p[1]]["state"] = p[2]
        etat[p[1]]["attributes"].update(p[3])
    if donnees is None:
        ident = chemin.split("/")[-1]
        lectures.append(ident)
        if muet_apres[0] and ordres:
            raise OSError("simulé")
        return json.loads(json.dumps(etat[ident]))
    service, ident = chemin.split("/")[-1], donnees["entity_id"]
    ordres.append((service, ident, {k: v for k, v in donnees.items() if k != "entity_id"}))
    attrs = {}
    if "brightness_pct" in donnees:
        attrs["brightness"] = round(donnees["brightness_pct"] * 2.55)
    if "volume_level" in donnees:
        attrs["volume_level"] = donnees["volume_level"]
    if service == "set_cover_position":
        attrs["current_position"] = donnees["position"]
    fin = {"turn_on": "on", "turn_off": "off", "open_cover": "open", "close_cover": "closed", "stop_cover": "open", "start": "cleaning", "return_to_base": "returning",
           "stop": "idle", "pause": "paused", "set_cover_position": "open" if donnees.get("position") else "closed"}.get(service, etat[ident]["state"])
    if retard[0] is not None:
        prevus.append((maintenant + retard[0], ident, fin, attrs))
    if sans_reponse[0]:                                       # l'ordre est parti, la réponse n'arrive pas dans les 3 secondes
        raise getattr(h, "SansReponse", TimeoutError)("simulé")
    return []


# ---------- la fausse Apple TV ----------
class FausseTele:
    """pannes : {numéro du cran, tous essais confondus : « avant », « perdu », « muet »}. recus : les crans vraiment appliqués."""
    recus, essais, connexions, pannes = 0, 0, 0, {}

    def __init__(self):
        FausseTele.connexions += 1
        self.audio, self.vivante = self, True

    def close(self):
        self.vivante = False

    async def _cran(self):
        import pyatv.exceptions as X
        T = FausseTele
        T.essais += 1
        panne = T.pannes.get(T.essais)
        if panne == "avant" or not self.vivante:              # la liaison était déjà tombée : rien n'est parti
            self.vivante = False
            raise X.ProtocolError("Command _hidC failed") from X.InvalidStateError("not connected")
        if panne == "silence":                                # vieille liaison morte sans le dire : écrit dans le vide, sans réponse
            self.vivante = False
            raise X.ProtocolError("Command _hidC failed") from TimeoutError()
        T.recus += 1
        if panne == "perdu":                                  # appliqué, mais la liaison coupe avant l'accusé
            self.vivante = False
            raise X.ConnectionLostError("simulé")
        if panne == "lent":                                   # appliqué et confirmé, mais au bout de dix secondes
            avance[0] += 10
        if panne == "muet":                                   # appliqué, mais l'Apple TV n'annonce pas le nouveau volume (son au maximum)
            raise TimeoutError()

    # La télémétrie ne change que si la touche est effectivement confirmée.
    volume = 50
    async def volume_up(self):
        await self._cran()
        self.volume += 1

    async def volume_down(self):
        await self._cran()
        self.volume -= 1


async def fausse_connexion(ip):
    return FausseTele()


def jouer(coroutine, boucle):
    """Le bac à sable bloque la boucle réseau d'asyncio : rien n'attend vraiment ici, la coroutine est menée d'un trait."""
    futur = concurrent.futures.Future()
    try:
        coroutine.send(None)
    except StopIteration as fin:
        futur.set_result(fin.value)
    except Exception as erreur:
        futur.set_exception(erreur)
    else:
        raise AssertionError("attente non simulée")
    return futur


def crans(phrase, pannes, gardee=True):
    atv._oublier_connexion()
    FausseTele.recus = FausseTele.essais = FausseTele.connexions = 0
    FausseTele.pannes = pannes
    if gardee:
        atv._lien.update(atv=FausseTele(), ip="192.0.2.20")
    r = atv.commande(phrase)
    return FausseTele.recus, r


pieces = [patch.object(h, "appel", appel), patch.object(h, "charger", lambda p: CFG), patch.object(jarvis_mails, "profil_actif", lambda: "fictif"),
          patch.object(jarvis_enfant, "actif", lambda: False), patch.object(jarvis_extras, "invite", lambda: False), patch.object(jarvis_rapports, "diagnostic", lambda f, c: codes.append(c)),
          patch.object(time, "sleep", dormir), patch.object(time, "monotonic", lambda: vrai_monotonic() + avance[0])]
for p in pieces: p.start()
f = h.fichier("fictif"); f.parent.mkdir(parents=True, exist_ok=True); f.write_text("fictif")

# =============================================================== 1. lumière déjà très basse
partie[0] = "lumière"
L = {"lumiere salon": "light.salon"}
for clair, dit in ((3, "1 %"), (5, "2 %"), (10, "4 %"), (13, "5 %")):
    for phrase in ("baisse la lumière du salon", "baisse un peu la lumière du salon", "tamise la lumière du salon", "diminue la lumière du salon"):
        monde(L, light_salon={"state": "on", "brightness": clair})
        r = h.commande(phrase)
        verifier(not ordres and "plus bas" in r and "rien changé" in r, f"déjà à {dit}, « {phrase} » : ne remonte jamais", (r, ordres))
for clair, phrase, voulu in ((15, "baisse la lumière du salon", 5), (128, "baisse la lumière du salon", 30), (128, "baisse un peu la lumière du salon", 40), (5, "monte la lumière du salon", 22),
                             (5, "monte un peu la lumière du salon", 12), (250, "monte la lumière du salon", 100)):
    monde(L, light_salon={"state": "on", "brightness": clair})
    r = h.commande(phrase)
    verifier([o[2].get("brightness_pct") for o in ordres] == [voulu] and "confirmé" in r, f"depuis {round(clair / 2.55)} %, « {phrase} » : {voulu} %", (r, ordres))
monde(L, light_salon={"state": "on", "brightness": 128})
r = h.commande("mets la lumière du salon à 2 %")
verifier([o[2].get("brightness_pct") for o in ordres] == [2], "« à 2 % » demandé clairement : 2 %", (r, ordres))
monde(L, light_salon={"state": "on", "brightness": 255})
verifier("maximum" in h.commande("monte la lumière du salon") and not ordres, "au maximum : aucun ordre")
monde(L)
verifier("éteinte" in h.commande("baisse la lumière du salon") and not ordres, "éteinte : reste éteinte")

# =============================================================== 2. télé et enceinte dans la même pièce
partie[0] = "télé et enceinte"
TV, SON = "media_player.grand_ecran", "media_player.salon"
CLASSES = {"media_player_grand_ecran": {"state": "on", "device_class": "tv", "volume_level": .2}, "media_player_salon": {"state": "on", "device_class": "speaker", "volume_level": .2},
           "media_player_cuisine": {"state": "on", "device_class": "speaker", "volume_level": .2}}


def association(anciens, etats):
    """La fenêtre d'association, sans fenêtre : la classe seule, avec un faux serveur."""
    f.unlink(missing_ok=True)
    CFG.clear(); CFG.update(url="https://maison.invalid:8123", jeton="fictif", appareils=dict(anciens))
    if anciens:
        f.write_text("fictif")
    with patch.object(ui, "_profil", lambda: "fictif"), patch.object(h, "appel", lambda cfg, chemin, donnees=None: etats):
        a = ui.Association()
        a.tester("https://maison.invalid:8123", "fictif")
    return a


def enregistrer(a):
    with patch.object(ui, "_profil", lambda: "fictif"), patch.object(jarvis_assistants, "chiffrer_cle", lambda s: s.encode().hex()):
        a.enregistrer()
    return json.loads(bytes.fromhex(f.read_text()).decode())["appareils"]


def autoriser(a, ident, piece):
    with patch.object(ui, "_profil", lambda: "fictif"):
        try:
            a.autoriser(ident, piece)
            return ""
        except ValueError as e:
            return str(e) or "refusé"


def ligne(ident, classe=None, nom=""):
    return {"entity_id": ident, "state": "on", "attributes": {**({"device_class": classe} if classe else {}), "friendly_name": nom}}


DEUX = [ligne(TV, "tv", "Grand écran"), ligne(SON, "speaker", "Salon")]
a = association({}, DEUX)
refus = autoriser(a, TV, "Salon") or autoriser(a, SON, "Salon")
nouveaux = {}
if not refus:
    nouveaux = enregistrer(a)
verifier(nouveaux == {"tele salon": TV, "enceinte salon": SON}, "les deux s'associent au salon, chacune sous son nom", refus or nouveaux)
a = association({}, list(reversed(DEUX)))
refus = autoriser(a, SON, "Salon") or autoriser(a, TV, "Salon")
verifier(not refus and enregistrer(a) == {"tele salon": TV, "enceinte salon": SON}, "pareil dans l'autre ordre", refus)
a = association({"tele salon": SON, "lumiere salon": "light.salon"}, DEUX + [ligne("light.salon")])
verifier(enregistrer(a) == {"tele salon": SON, "lumiere salon": "light.salon"}, "ancienne association : enregistrer sans rien changer garde ses noms")
a = association({"tele enceinte salon": SON}, DEUX)
verifier(enregistrer(a) == {"tele enceinte salon": SON}, "ancien nom « tele enceinte salon » : gardé tel quel")
a = association({"tele salon": SON}, DEUX)
refus = autoriser(a, TV, "Salon")
verifier("enceinte" in refus and "de nouveau" in refus, "ancienne enceinte nommée « tele salon » : dit comment libérer le nom", refus)
refus = autoriser(a, SON, "Salon") or autoriser(a, TV, "Salon")
verifier(not refus and enregistrer(a) == {"tele salon": TV, "enceinte salon": SON}, "enceinte autorisée de nouveau : les deux ont leur nom", refus)
a = association({}, [ligne("media_player.a", None, "Salon A"), ligne("media_player.b", None, "Salon B")])
refus = autoriser(a, "media_player.a", "salon") or autoriser(a, "media_player.b", "enceinte salon")
verifier(not refus and enregistrer(a) == {"tele salon": "media_player.a", "enceinte salon": "media_player.b"}, "type non annoncé : on peut écrire « enceinte salon »", refus)
a = association({}, [ligne("media_player.a", "speaker"), ligne("media_player.b", "speaker")])
verifier(not autoriser(a, "media_player.a", "salon") and "déjà pris" in autoriser(a, "media_player.b", "salon"), "deux enceintes dans la même pièce : toujours refusé")
for interdit in ("chauffage", "enceinte garage", "partout"):
    verifier(bool(autoriser(a, "media_player.b", interdit)), f"nom refusé comme avant : « {interdit} »")

# l'outil d'association en console (configure Home Assistant sans la fenêtre)
rep, dits = iter(["https://maison.invalid:8123", "1", "salon", "2", "salon", "", "oui"]), []
f.unlink(missing_ok=True)
import builtins, getpass
with patch.object(builtins, "input", lambda *_: next(rep)), patch.object(getpass, "getpass", lambda *_: "fictif"), patch.object(h, "_verifier_contexte", lambda: None), \
        patch.object(h, "appel", lambda *_: DEUX), patch.object(jarvis_assistants, "chiffrer_cle", lambda s: s.encode().hex()), patch.object(builtins, "print", lambda *a, **k: dits.append(a)):
    h.associer()
console = json.loads(bytes.fromhex(f.read_text()).decode())["appareils"]
verifier(console == {"tele salon": TV, "enceinte salon": SON}, "outil en console : les deux au salon, chacune sous son nom", (console, dits))

CFG.clear(); f.write_text("fictif")
NEUF, ANCIEN_TV, ANCIEN_SON = {"tele salon": TV, "enceinte salon": SON}, {"tele salon": TV}, {"tele salon": SON}
for appareils, phrase, cible in (
        (NEUF, "éteins la télé du salon", TV), (NEUF, "éteins l'enceinte du salon", SON), (NEUF, "éteins la télé", TV), (NEUF, "éteins l'enceinte", SON),
        (NEUF, "mets le volume de l'enceinte du salon à 30 %", SON), (NEUF, "mets le volume de la télé du salon à 30 %", TV), (NEUF, "coupe la télévision du salon", TV),
        (ANCIEN_TV, "éteins la télé du salon", TV), (ANCIEN_TV, "éteins la télé", TV), (ANCIEN_SON, "éteins l'enceinte du salon", SON), (ANCIEN_SON, "éteins l'enceinte", SON),
        (ANCIEN_SON, "éteins la télé du salon", None), (ANCIEN_TV, "éteins l'enceinte du salon", None), (ANCIEN_TV, "éteins l'enceinte", None), (ANCIEN_TV, "mets le volume de l'enceinte du salon à 30 %", None),
        (ANCIEN_SON, "éteins la télé", None), ({"enceinte salon": SON}, "éteins la télé du salon", None), ({"enceinte salon": SON}, "éteins la télé", None),
        ({"tele salon": TV, "enceinte cuisine": "media_player.cuisine"}, "éteins l'enceinte de la cuisine", "media_player.cuisine"),
        ({"tele salon": TV, "enceinte cuisine": "media_player.cuisine"}, "éteins la télé de la cuisine", None),
        ({"tele salon": SON, "enceinte cuisine": "media_player.cuisine"}, "éteins l'enceinte", None)):
    monde(appareils, **CLASSES)
    r = h.commande(phrase)
    verifier([o[1] for o in ordres] == ([cible] if cible else []), f"{sorted(appareils)}, « {phrase} » : {cible or 'aucun ordre'}", (r, ordres))
monde(ANCIEN_TV, **CLASSES)
r = h.commande("éteins l'enceinte du salon")
verifier("télé" in r and "rien changé" in r, "télé visée par le mot « enceinte » : le dit", r)
monde(NEUF, **CLASSES)
r = h.commande("éteins l'enceinte du salon")
verifier("L'enceinte du salon est éteinte" in r and len(lectures) == 2, "bien dit, et pas une lecture de plus qu'avant", (r, lectures))
r = h.commande("rallume-la")
verifier([o[:2] for o in ordres] == [("turn_off", SON), ("turn_on", SON)], "« rallume-la » : la même enceinte", (r, ordres))
r = h.commande("l'enceinte du salon est allumée ?")
verifier("enceinte du salon" in str(r).lower(), "état : l'enceinte, pas la télé", r)
monde(ANCIEN_TV, **CLASSES)
r = h.commande("l'enceinte du salon est allumée ?")
verifier("télé" in str(r) and "est allumée" not in str(r), "état demandé pour une enceinte, télé associée : ne confond pas", r)
monde({**NEUF, "tele cuisine": "media_player.cuisine"}, **CLASSES)
demandes = []
r = h.commande("éteins la télé", demander_piece=lambda c: demandes.append(c) or True)
verifier("pièce" in r and not ordres and demandes and sorted(demandes[0][3]) == ["cuisine", "salon"], "plusieurs télés : la pièce est demandée", r)
r = h.completer_piece(demandes[0], ["le salon"]) if demandes else ""
verifier([o[1] for o in ordres] == [TV], "réponse « le salon » : la télé du salon, pas l'enceinte", (r, ordres))
for module, cle in ((jarvis_enfant, "actif"), (jarvis_extras, "invite")):
    with patch.object(module, cle, lambda: True):
        monde(NEUF, **CLASSES)
        r = h.commande("éteins l'enceinte du salon")
        verifier("adulte" in r and not ordres and not lectures, f"{module.__name__} : refusé, rien lu", r)
monde(NEUF, **CLASSES)
b.c._attente = None
r = b.c.commande_instantanee(["éteins l'enceinte du salon"])
verifier([o[1] for o in ordres] == [SON], "par tout l'aiguillage de Jarvis : l'enceinte", (r, ordres))

# =============================================================== 3. crans de volume de l'Apple TV
partie[0] = "Apple TV"
for p in (patch.object(atv, "associe", lambda: True), patch.object(atv, "adresse", lambda forcer=False: "192.0.2.20"), patch.object(atv, "_connecter", fausse_connexion),
          patch.object(asyncio, "run_coroutine_threadsafe", jouer), patch.object(atv, "_boucle_fond", lambda: types.SimpleNamespace(call_soon_threadsafe=lambda f, *a: f(*a)))):
    p.start(); pieces.append(p)
M, B = "monte le son de l'apple tv de 5", "baisse le son de l'apple tv de 5"
for phrase in (M, B):
    n, r = crans(phrase, {})
    verifier(n == 5 and r.startswith("Je "), f"« {phrase} » sans panne : 5 crans", (n, r))
    n, r = crans(phrase, {4: "avant"})
    verifier(n == 5 and r.startswith("Je "), "la liaison tombe après 3 crans : 5 en tout, pas 8", (n, r))
    n, r = crans(phrase, {4: "perdu"})
    verifier(n <= 5, "la liaison coupe pendant le 4e cran : jamais plus de 5", (n, r))
    n, r = crans(phrase, {1: "avant"})
    verifier(n == 5 and r.startswith("Je "), "liaison gardée déjà morte : reconnexion et 5 crans, comme avant", (n, r))
    n, r = crans(phrase, {1: "silence"})
    verifier(n == 4 and "pas confirmé" in r and "renvoyé" in r, "un envoi incertain et quatre reçus, aucun double envoi", (n, r))
    n, r = crans(phrase, {i: "muet" for i in range(1, 20)})
    verifier(n <= 5 and "pas confirmé" in r, "aucune confirmation (son déjà au maximum) : jamais plus de 5, et le dit", (n, r))
    n, r = crans(phrase, {5: "muet"})
    verifier(n == 5 and r.startswith("Je "), "dernier cran sans confirmation : aucun de plus", (n, r))
    n, r = crans(phrase, {3: "avant", 4: "avant"})
    verifier(n == 2 and "2 crans" in r and "5" in r, "deux coupures : s'arrête et dit combien sont partis", (n, r))
    n, r = crans(phrase, {1: "muet"})
    verifier(n == 5 and r.startswith("Je "), "premier cran sans confirmation : pas renvoyé, 5 en tout", (n, r))
    n, r = crans(phrase, {i: "lent" for i in range(1, 20)})
    verifier(n == 2 and "2 crans" in r and "sur 5" in r, "Apple TV très lente : s'arrête avant le délai et dit où elle en est", (n, r))
    n, r = crans(phrase, {1: "avant", 2: "avant"})
    verifier(n == 0 and "ne répond pas" in r, "Apple TV injoignable : aucun cran, et le dit", (n, r))
    n, r = crans(phrase, {1: "perdu"}, gardee=False)
    verifier(n <= 5, "liaison toute neuve qui coupe au 1er cran : jamais plus de 5", (n, r))
n, r = crans("monte le son de l'apple tv", {1: "muet", 2: "muet"})
verifier(n == 2 and "pas confirmé" in r, "réglage habituel (2 crans) sans confirmation : 2, pas 4", (n, r))
atv._oublier_connexion()

# =============================================================== 4. volets et aspirateur : état en retard
partie[0] = "volet et aspirateur"
V = {"volet salon": "cover.salon", "volet chambre": "cover.chambre", "aspirateur maison": "vacuum.robot"}
OUVERTS = {"cover_salon": {"state": "open", "current_position": 100}, "cover_chambre": {"state": "open", "current_position": 100}, "vacuum_robot": "docked"}


def scene(phrase, secondes, attendu, dit, nom, etats=OUVERTS, sans=False, muet=False, attente=None, non=""):
    monde(V, **etats)
    retard[0], sans_reponse[0], muet_apres[0] = secondes, sans, muet
    r = str(h.commande(phrase))
    verifier([o[:2] for o in ordres] == attendu and dit in r and (not non or non not in r) and (attente is None or attente[0] <= sum(dodos) <= attente[1]),
             nom, (r, ordres, round(sum(dodos), 1)))
    return r


FERME = [("close_cover", "cover.salon")]
scene("ferme le volet du salon", 0, FERME, "fermeture confirmée", "état à jour tout de suite : confirmé, sans aucune attente", attente=(0, 0))
scene("ferme le volet du salon", 1, FERME, "fermeture confirmée", "état en retard d'une seconde : confirmé, un seul ordre", attente=(.5, 2))
verifier(codes == ["confirme"], "retard d'une seconde : un seul code « confirme »", codes)
scene("ferme le volet du salon", None, FERME, "ordre transmis", "jamais confirmé : « ordre transmis », un seul ordre, attente courte", attente=(.5, 2.5))
verifier(codes == ["non_confirme"], "jamais confirmé : un seul code « non_confirme »", codes)
scene("ferme le volet du salon", None, FERME, "pas confirmé", "jamais confirmé : ne prétend pas que c'est fait", non="fermeture confirmée")
scene("ferme le volet du salon", 1, FERME, "fermeture confirmée", "Home Assistant répond trop tard à l'ordre : relu, confirmé, pas répété", sans=True)
scene("ferme le volet du salon", None, FERME, "pas répondu", "aucune réponse à l'ordre : le dit, pas répété", sans=True)
scene("ferme le volet du salon", 0, FERME, "ordre transmis", "état illisible après l'ordre : transmis, pas « échoué »", muet=True)
scene("ferme tous les volets", 1, [("close_cover", "cover.chambre"), ("close_cover", "cover.salon")], "volet salon : fermeture confirmée", "deux volets en retard : un ordre chacun, une seule attente pour les deux", attente=(.5, 2))
scene("ferme tous les volets", None, [("close_cover", "cover.chambre"), ("close_cover", "cover.salon")], "volet chambre : ordre transmis", "deux volets muets : l'attente ne s'additionne pas", attente=(.5, 2.5))
scene("arrête le volet du salon", 1, [("stop_cover", "cover.salon")], "arrêt confirmé", "arrêt confirmé en retard", {**OUVERTS, "cover_salon": "closing"})
scene("arrête le volet du salon", None, [("stop_cover", "cover.salon")], "l'arrêt n'est pas confirmé", "arrêt jamais confirmé : le dit clairement", {**OUVERTS, "cover_salon": "closing"})
scene("mets le volet du salon à 0 %", 1, [("set_cover_position", "cover.salon")], "position confirmée à 0", "position confirmée en retard")
scene("lance l'aspirateur", 0, [("start", "vacuum.robot")], "confirmé", "aspirateur à jour tout de suite : aucune attente", attente=(0, 0))
scene("lance l'aspirateur", 1, [("start", "vacuum.robot")], "confirmé, il nettoie", "aspirateur en retard : confirmé, un seul ordre", attente=(.5, 2))
scene("lance l'aspirateur", None, [("start", "vacuum.robot")], "ordre transmis", "aspirateur jamais confirmé : « ordre transmis »", attente=(.5, 2.5))
scene("lance l'aspirateur", 1, [("start", "vacuum.robot")], "confirmé, il nettoie", "aspirateur, réponse trop tardive : relu, pas répété", sans=True)
scene("renvoie l'aspirateur à sa base", 1, [("return_to_base", "vacuum.robot")], "confirmé, il rentre", "retour à la base en retard", {**OUVERTS, "vacuum_robot": "cleaning"})
scene("arrête l'aspirateur", 1, [("stop", "vacuum.robot")], "à l'arrêt", "arrêt pendant le retour : l'ancien état ne vaut pas confirmation", {**OUVERTS, "vacuum_robot": "returning"})


class FauxClient:
    """Le vrai appel() de Jarvis, avec une connexion factice : le délai tombe à la connexion ou à la réponse."""
    envois = 0

    def __init__(self, ou): self.ou = ou

    def request(self, *a, **k):
        if self.ou == "connexion":
            raise TimeoutError()
        FauxClient.envois += 1

    def getresponse(self): raise TimeoutError()

    def close(self): pass


for ou, donnees, attendu in (("réponse", {}, "SansReponse"), ("réponse", None, "TimeoutError"), ("connexion", {}, "TimeoutError")):
    FauxClient.envois = 0
    with patch.object(h, "_verifier_contexte", lambda: None), patch.object(h, "_connexion", lambda url: FauxClient(ou)):
        try:
            vrai_appel({"url": "https://maison.invalid", "jeton": "fictif"}, "x", donnees); leve = ""
        except Exception as e:
            leve = type(e).__name__
    verifier(leve == attendu and FauxClient.envois <= 1, f"délai à la {ou}, {'lecture' if donnees is None else 'ordre'} : {attendu}, jamais renvoyé", leve)
r = scene("ferme le volet du salon", 0, [], "aucun ordre", "volet injoignable avant l'ordre : rien d'envoyé, et le dit", {**OUVERTS, "cover_salon": "unavailable"}, attente=(0, 0))
monde(V, **{**OUVERTS, "cover_salon": "closed"})
retard[0] = 1
questions = []
with patch.object(h, "_demander", lambda action: questions.append(action) or True):
    r = h.commande("ouvre le volet du salon")
verifier(not ordres and len(questions) == 1 and "Dis oui" in r, "ouverture : toujours un « oui » d'abord", r)
r = questions[0]()
verifier([o[0] for o in ordres] == ["open_cover"] and "ouverture confirmée" in r, "après le « oui », état en retard : confirmé, un seul ordre", (r, ordres))
for phrase, allume in (("éteins la lumière du salon", "on"), ("allume la lumière du salon", "off")):
    monde(L, light_salon=allume)
    retard[0] = None
    r = h.commande(phrase)
    verifier(len(ordres) == 1 and not dodos and "pas confirmé" in r, f"commande ordinaire « {phrase} » : aucune attente ajoutée", (r, dodos))

f.unlink(missing_ok=True)
for p in reversed(pieces): p.stop()
for nom in dict.fromkeys(p for p, _ in ok):
    n = [c for p, c in ok if p == nom]
    print(f"BILAN {nom} : {sum(n)} sur {len(n)}")
print(f"{sum(c for _, c in ok)} réussis, {len(ok) - sum(c for _, c in ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(c for _, c in ok) else 1)
