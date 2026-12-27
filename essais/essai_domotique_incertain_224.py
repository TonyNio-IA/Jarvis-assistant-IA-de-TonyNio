# -*- coding: utf-8 -*-
"""2.24 : ne jamais agir dans le doute. Anciennes associations télé/enceinte ambiguës ou contradictoires, et crans de volume de
l'Apple TV dont on ignore le sort. Logement FICTIF, faux serveur en mémoire, fausse Apple TV : aucun réseau, aucun appareil."""
import asyncio
import concurrent.futures
import json
import os
import sys
import types
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pyatv.exceptions as X                     # avant le bac à sable, qui remplace des fonctions de Windows ; rien n'est cherché
import pyatv.interface
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_appletv as atv
import jarvis_enfant
import jarvis_extras
import jarvis_mails
import jarvis_maison as h
import jarvis_rapports

ok, partie = [], [""]


def verifier(cond, nom, detail=""):
    ok.append((partie[0], bool(cond)))
    print(("OK    " if cond else "NON   ") + partie[0] + " | " + nom + (f"  → {str(detail)[:300]}" if not cond else ""), flush=True)


CFG, etat, ordres, lectures, questions, profil = {"appareils": {}}, {}, [], [], [], ["fictif"]
TV, SON, FLOU = "media_player.grand_ecran", "media_player.salon", "media_player.sans_type"
CLASSES = {TV: "tv", SON: "speaker", FLOU: None}


def monde(appareils, classes=None):
    CFG["appareils"] = dict(appareils)
    etat.clear()
    for i in appareils.values():
        c = (classes or CLASSES).get(i)
        etat[i] = {"entity_id": i, "state": "on", "attributes": {"volume_level": .2, **({"device_class": c} if c else {})}}
    for l in (ordres, lectures, questions):
        l.clear()
    profil[0] = "fictif"
    h._dernier.update(objet="", piece="", quand=0.0, profil=None)


def appel(cfg, chemin, donnees=None):
    if donnees is None:
        lectures.append(chemin)
        return json.loads(json.dumps(etat[chemin.split("/")[-1]]))
    service, ident = chemin.split("/")[-1], donnees["entity_id"]
    ordres.append((service, ident))
    if service == "volume_set":
        etat[ident]["attributes"]["volume_level"] = donnees["volume_level"]
    else:
        etat[ident]["state"] = "on" if service == "turn_on" else "off"
    return []


pieces = [patch.object(h, "appel", appel), patch.object(h, "charger", lambda p: CFG), patch.object(jarvis_mails, "profil_actif", lambda: profil[0]),
          patch.object(jarvis_enfant, "actif", lambda: False), patch.object(jarvis_extras, "invite", lambda: False), patch.object(jarvis_rapports, "diagnostic", lambda f, c: None),
          patch.object(h, "_demander", lambda action: questions.append(action) or True)]
for p in pieces: p.start()
f = h.fichier("fictif"); f.parent.mkdir(parents=True, exist_ok=True); f.write_text("fictif")

# =============================================================== 1. télé et enceinte
partie[0] = "télé et enceinte"
for phrase in ("éteins l'enceinte du salon", "éteins l'enceinte", "mets le volume de l'enceinte du salon à 30 %", "allume l'enceinte du salon"):
    monde({"tele salon": FLOU})
    r = str(h.commande(phrase))
    verifier(not ordres and len(questions) == 1 and "Dis oui" in r and "télé du salon" in r, f"type inconnu, « {phrase} » : demande avant d'agir", (r, ordres))
    ordres.clear()
    r = questions[0]() if questions else "pas de question"
    verifier(len(questions) == 1 and len(ordres) == 1 and ordres[0][1] == FLOU and ("télé du salon" in r), "   après le « oui » : un seul ordre, sur cet appareil", (r, ordres))
    verifier(CFG["appareils"] == {"tele salon": FLOU}, "   l'association n'est pas modifiée", CFG)
for nom, changement in (("profil enfant", lambda: patch.object(jarvis_enfant, "actif", lambda: True)), ("mode invité", lambda: patch.object(jarvis_extras, "invite", lambda: True)),
                        ("autre profil", lambda: patch.object(jarvis_mails, "profil_actif", lambda: "autre")), ("association changée", lambda: patch.dict(CFG, {"appareils": {"tele salon": TV}}))):
    monde({"tele salon": FLOU})
    h.commande("éteins l'enceinte du salon")
    with changement():
        r = questions[0]() if questions else "pas de question"
    verifier(questions and not ordres, f"« oui » après {nom} : aucun ordre", (r, ordres))
monde({"tele salon": FLOU})
h.commande("éteins l'enceinte du salon")
etat[FLOU]["attributes"]["device_class"] = "tv"
r = questions[0]() if questions else ""
verifier(questions and not ordres and "rien changé" in r, "« oui », mais Home Assistant annonce entre-temps une télé : aucun ordre", (r, ordres))
monde({"tele salon": FLOU})
with patch.object(h, "_demander", lambda action: False):
    r = str(h.commande("éteins l'enceinte du salon"))
verifier(not ordres and "rien changé" in r and "télé du salon" in r, "question impossible ici : aucun ordre, et dit quoi dire", (r, ordres))
for phrase in ("éteins la télé du salon", "mets le volume de la télé du salon à 30 %", "coupe la tv du salon"):
    monde({"tele salon": SON})
    r = str(h.commande(phrase))
    verifier(not ordres and "enceinte" in r and "rien changé" in r, f"ancienne « tele salon » qui est une enceinte, « {phrase} » : aucun ordre", (r, ordres))
    monde({"enceinte salon": TV})
    r = str(h.commande(phrase.replace("la télé", "l'enceinte").replace("la tv", "l'enceinte")))
    verifier(not ordres and "télé" in r and "rien changé" in r, "   nom « enceinte salon » mais télé annoncée : aucun ordre", (r, ordres))
for appareils, phrase, cible in (({"tele salon": SON}, "éteins l'enceinte du salon", SON), ({"tele salon": TV}, "éteins la télé du salon", TV), ({"tele salon": FLOU}, "éteins la télé du salon", FLOU),
                                 ({"tele salon": FLOU}, "éteins la télé", FLOU), ({"enceinte salon": FLOU}, "éteins l'enceinte du salon", FLOU), ({"tele enceinte salon": SON}, "éteins la télé enceinte salon", SON),
                                 ({"tele salon": FLOU, "enceinte salon": SON}, "éteins l'enceinte du salon", SON), ({"tele salon": SON}, "éteins la télé", None)):
    monde(appareils)
    r = h.commande(phrase)
    verifier([o[1] for o in ordres] == ([cible] if cible else []) and not questions, f"cas sûr, {sorted(appareils)}, « {phrase} » : {cible or 'laissé aux autres modules'}", (r, ordres, questions))
monde({"tele salon": FLOU})
r = str(h.commande("l'enceinte du salon est allumée ?"))
verifier("ne dit pas" in r and "télé du salon" in r and not questions, "état demandé, type inconnu : lu, mais le doute est dit", r)
monde({"tele salon": SON})
r = str(h.commande("la télé du salon est allumée ?"))
verifier("enceinte" in r and "est allumée" not in r, "état demandé pour une télé, c'est une enceinte : ne confond pas", r)
monde({"tele salon": FLOU, "tele chambre": TV})
demandes = []
r = str(h.commande("éteins l'enceinte", demander_piece=lambda c: demandes.append(c) or True))
verifier("pièce" in r and not ordres, "plusieurs candidats : la pièce est demandée", r)
r = str(h.completer_piece(demandes[0], ["la chambre"])) if demandes else ""
verifier(not ordres and "rien changé" in r, "réponse « la chambre », c'est une télé : aucun ordre", (r, ordres))
f.unlink(missing_ok=True)

# =============================================================== 2. crans de volume de l'Apple TV
partie[0] = "Apple TV"


class FausseTele:
    """pannes : {numéro du cran : panne}. recus : crans vraiment appliqués ; partis : crans envoyés, y compris dans le vide."""
    recus = essais = 0
    pannes = {}

    def __init__(self): self.audio, self.vivante = self, True

    def close(self): self.vivante = False

    async def _cran(self):
        T = FausseTele
        T.essais += 1
        panne = T.pannes.get(T.essais)
        if panne == "avant" or not self.vivante:              # déjà fermée sans que personne l'ait dit : rien n'est parti
            self.vivante = False
            raise X.ProtocolError("Command _hidC failed") from X.InvalidStateError("not connected")
        if panne == "bloquee":
            raise X.BlockedStateError("simulé")
        if panne == "vide":                                   # écrit sans accusé, jamais reçu
            self.vivante = False
            raise X.ProtocolError("Command _hidC failed") from TimeoutError()
        if panne == "interdit":
            raise X.AuthenticationError("simulé")
        T.recus += 1
        if panne == "accuse_perdu":                           # reçu et appliqué, mais l'accusé ne revient pas : vu d'ici, pareil que « vide »
            self.vivante = False
            raise X.ProtocolError("Command _hidC failed") from TimeoutError()
        if panne == "entre":                                  # touche enfoncée, puis coupure signalée avant de la relâcher
            self.vivante = False
            atv._lien.update(atv=None, ip=None)
            raise X.ProtocolError("Command _hidC failed") from X.InvalidStateError("not connected")
        if panne == "refus":                                  # l'enfoncement a pu passer, le relâchement est refusé
            raise X.ProtocolError("Command failed: simulé")
        if panne == "muet":
            raise TimeoutError()

    # La télémétrie ne change que si la touche est effectivement confirmée.
    volume = 50
    async def volume_up(self):
        await self._cran()
        self.volume += 1

    async def volume_down(self):
        await self._cran()
        self.volume -= 1


injoignable = [0]


async def connecter(ip):
    if injoignable[0]:
        injoignable[0] -= 1
        raise ConnectionError("simulé")
    return FausseTele()


def jouer(coroutine, boucle):
    futur = concurrent.futures.Future()
    try:
        coroutine.send(None)
    except StopIteration as fin:
        futur.set_result(fin.value)
    except Exception as erreur:
        futur.set_exception(erreur)
    return futur


for p in (patch.object(atv, "associe", lambda: True), patch.object(atv, "adresse", lambda forcer=False: "192.0.2.20"), patch.object(atv, "_connecter", connecter),
          patch.object(asyncio, "run_coroutine_threadsafe", jouer), patch.object(atv, "_boucle_fond", lambda: types.SimpleNamespace(call_soon_threadsafe=lambda f, *a: f(*a)))):
    p.start(); pieces.append(p)


def crans(phrase, pannes, gardee=True, coupures=0):
    atv._oublier_connexion()
    FausseTele.recus = FausseTele.essais = 0
    FausseTele.pannes, injoignable[0] = pannes, coupures
    if gardee:
        atv._lien.update(atv=FausseTele(), ip="192.0.2.20")
    r = str(atv.commande(phrase))
    return FausseTele.recus, FausseTele.essais, r


for sens in ("monte", "baisse"):
    P5, P1 = f"{sens} le son de l'apple tv de 5", f"{sens} le son de l'apple tv de 1"
    for panne, quoi in (("accuse_perdu", "accusé perdu"), ("entre", "coupure entre appui et relâchement"), ("refus", "relâchement refusé")):
        for rang in (1, 3, 5):
            for gardee in (True, False):
                recus, partis, r = crans(P5, {rang: panne}, gardee)
                verifier(recus <= 5 and partis <= 5, f"{sens}, {quoi} au cran {rang}{'' if gardee else ', connexion neuve'} : jamais renvoyé", (recus, partis, r))
        recus, partis, r = crans(P5, {1: panne})
        verifier(recus == 5 and "pas confirmé" in r and "renvoyé" in r, f"   {quoi} : les 4 autres partent, et le doute est dit", (recus, r))
        recus, partis, r = crans(P1, {1: panne})
        verifier(recus == partis == 1 and "pas confirmé" in r and "ne répond pas" not in r, f"   un seul cran, {quoi} : résultat inconnu, pas « échec »", (recus, partis, r))
    recus, partis, r = crans(P5, {1: "vide"})
    verifier(partis == 5 and recus == 4 and "pas confirmé" in r, f"{sens}, cran parti dans le vide : pas renvoyé (4 reçus), et le dit", (recus, partis, r))
    for panne in ("avant", "bloquee"):
        recus, partis, r = crans(P5, {1: panne})
        verifier(recus == 5 and "pas confirmé" not in r, f"{sens}, échec certain avant envoi ({panne}) : repris, 5 crans", (recus, r))
        recus, partis, r = crans(P1, {1: panne, 2: panne})
        verifier(recus == 0 and "ne répond pas" in r and "envoyé" not in r, "   deux fois de suite : échec certain, aucun cran", (recus, r))
    recus, partis, r = crans(P5, {}, False, 1)
    verifier(recus == 5 and "pas confirmé" not in r, "connexion ratée une fois : rien n'était parti, 5 crans", (recus, r))
    recus, partis, r = crans(P5, {}, False, 2)
    verifier(recus == 0 and "ne répond pas" in r, "injoignable : échec certain", (recus, r))
    recus, partis, r = crans(P5, {3: "accuse_perdu"}, True, 1)
    verifier(recus == 3 and "3 crans" in r and "sur 5" in r and "pas envoyé le reste" in r, "accusé perdu, puis injoignable : 3 crans, et le dit", (recus, r))
    recus, partis, r = crans(P5, {1: "interdit"})
    verifier(recus == 0 and "ne reconnaît plus Jarvis" in r, "association refusée : message d'association, comme avant", (recus, r))
    recus, partis, r = crans(P5, {})
    verifier(recus == 5 and r == f"Je {sens} le son.", "sans panne : 5 crans, réponse inchangée", (recus, r))


class Lent(concurrent.futures.Future):
    def result(self, timeout=None): raise concurrent.futures.TimeoutError()


def trop_long(coroutine, boucle):
    jouer(coroutine, boucle)                                  # un cran est parti, puis le délai général tombe
    return Lent()


with patch.object(asyncio, "run_coroutine_threadsafe", trop_long), patch.object(concurrent.futures, "wait", lambda *a, **k: None):
    recus, partis, r = crans(M := "monte le son de l'apple tv de 5", {})
    verifier("ne sais pas" in r and "ne répond pas" not in r, "délai général pendant les crans : résultat inconnu", r)
    recus, partis, r = crans(M, {}, False, 2)
    verifier("ne répond pas" in r and "ne sais pas" not in r, "délai général avant tout cran : échec certain", r)
    r = str(atv.commande("mets l'apple tv en pause"))
    verifier("ne répond pas" in r, "autre ordre : message inchangé", r)
r = atv.commande("monte le son de l'apple tv", enfant=True)
verifier(r, "profil enfant : le volume reste traité comme avant", r)
atv._oublier_connexion()

for p in reversed(pieces): p.stop()
for nom in dict.fromkeys(p for p, _ in ok):
    n = [c for p, c in ok if p == nom]
    print(f"BILAN {nom} : {sum(n)} sur {len(n)}")
print(f"{sum(c for _, c in ok)} réussis, {len(ok) - sum(c for _, c in ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(c for _, c in ok) else 1)
