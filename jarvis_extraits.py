"""Extraits volontaires d'un tour micro (audio des demandes ratées). Jamais de recherche dans les anciens WAV.

2.19 : module POSÉ MAIS ÉTEINT (décision de Tonynio du 21/12/2026 : mise en place en 2.19, confirmation et activation en 2.20).
Tant que ACTIF vaut False : aucun accord ne peut être donné, rien n'est capturé, rien n'est gardé, rien n'est envoyé.
Il n'est appelé par aucun autre module dans la 2.19. Prototype de Codex, gardé à part."""
import base64
import collections
import json
import re
import secrets
import struct
import threading
import time
import urllib.request

ACTIF = False              # 2.19 : éteint. Ne passer à True qu'après la décision de la 2.20.
_verrou = threading.RLock()
_local = threading.local()
_attente = collections.OrderedDict()
_dernier = None
_generation = 0
_CLE = "accord_extraits219"
# Format canonique uniquement : aucun bloc de métadonnées ni son additionnel.
_ENTETE = struct.Struct("<4sI4s4sIHHIIHH4sI")
_CONFIDENTIEL = re.compile(
    r"\b(?:mot de passe|identifiant|code|pin|secret|jeton|clé|clef|dictée|dicte|"
    r"adresse|téléphone|numéro|bancaire|banque|carte|santé|médecin|médicament|"
    r"contact|souvenir|mémoire|note|rappelle|rappel|sms|message|facture|dossier|"
    r"fichier|apprends ma voix|mon nom|je m'appelle|ma voix)\b|@|https?://|\d(?:[\s.-]*\d){3}", re.I)
_RATE = re.compile(r"^(?:désolé[,. ]+)?(?:je (?:ne (?:comprends|trouve) pas|n['’]ai pas (?:bien )?(?:compris|entendu|reconnu)|n['’]arrive pas)|aucune commande reconnue|commande inconnue)\b", re.I)


def profil():
    try:
        import jarvis_liaison
        return jarvis_liaison.profil()
    except Exception:
        return None


def _contexte():
    import jarvis_rapports as r
    if r.niveau() != "complet":
        return None
    p = profil()
    ident = r.valeur("id")
    if p and isinstance(ident, str) and re.fullmatch("[0-9a-f]{16,32}", ident):
        return p, ident
    return None


def _accord():
    if not ACTIF:
        return None
    import jarvis_rapports as r
    c = _contexte()
    if c and r.valeur(_CLE) == list(c):
        return c, _generation
    return None


def actif():
    try:
        return bool(_accord())
    except Exception:
        return False


def effacer():
    global _generation, _dernier
    with _verrou:
        _generation += 1
        _dernier = None
        _attente.clear()
        _local.tour = None
    return True


def autoriser(oui, *, attendu=None):
    import jarvis_rapports as r
    try:
        c = _contexte() if oui is True and ACTIF else None
        if oui is True and (not c or (attendu is not None and c[0] != attendu)):
            return False
        effacer()
        r.regler(_CLE, list(c) if c else None)
        with open(r.FICHIER, encoding="utf-8-sig") as f:
            if json.load(f).get(_CLE) != (list(c) if c else None):
                raise ValueError()
        return actif() if c else not actif()
    except Exception:
        r.regler(_CLE, None)
        return False


def sensible(texte):
    try:
        import jarvis_rapports as r
        t = str(texte or "").replace("’", "'")
        return any(m.search(t) for m in (_CONFIDENTIEL, r._SECRET, r._SOUTIEN,
                                          r._SUJET_PRIVE, r._REPONSE_PRIVEE))
    except Exception:
        return True


def debut():
    global _dernier
    _local.tour = None
    with _verrou:
        _dernier = None
    try:
        accord = _accord()
        if accord:
            _local.tour = (accord, time.monotonic(), None)
    except Exception:
        pass


def capturer(wav_bytes):
    try:
        tour = getattr(_local, "tour", None)
        _local.tour = None
        if not tour or tour[0] != _accord():
            return False
        n = len(wav_bytes) - 44
        if n < 3200 or n > 320000 or n % 2:
            return False
        if _ENTETE.unpack_from(wav_bytes) != (b"RIFF", n+36, b"WAVE", b"fmt ", 16, 1, 1,
                                             16000, 32000, 2, 16, b"data", n):
            return False
        if not any(memoryview(wav_bytes)[44:]):
            return False
        _local.tour = (tour[0], tour[1], bytes(wav_bytes))
        return True
    except Exception:
        return False


def _purger():
    global _dernier
    t = time.monotonic()
    if _dernier and t - _dernier[1] > 300:
        _dernier = None
    while _attente and t - next(iter(_attente.values()))[1] > 3600:
        _attente.popitem(last=False)


def terminer(demande, reponse, echec=False):
    global _dernier
    tour = getattr(_local, "tour", None)
    _local.tour = None
    try:
        if not tour or not tour[2] or time.monotonic() - tour[1] > 180:
            return False
        if sensible(demande) or sensible(reponse) or tour[0] != _accord():
            return False
        with _verrou:
            _purger()
            if tour[0][1] != _generation:
                return False
            ident = secrets.token_hex(16)
            _dernier = (tour[0], time.monotonic(), tour[2], ident)
            if echec is True or _RATE.search(str(reponse or "").strip()):
                if len(_attente) >= 10:
                    return False
                _attente[ident] = _dernier + ("echec",)
                return True
    except Exception:
        pass
    return False


def signaler():
    try:
        accord = _accord()
        with _verrou:
            _purger()
            if not _dernier or not accord or _dernier[0] != accord:
                return False
            ident = _dernier[3]
            if ident not in _attente and len(_attente) >= 10:
                return False
            if ident not in _attente:
                _attente[ident] = _dernier + ("signale",)
            return True
    except Exception:
        return False


def en_attente():
    try:
        accord = _accord()
        with _verrou:
            _purger()
            return any(v[0] == accord for v in _attente.values())
    except Exception:
        return False


def envoyer(apres_rapport):
    """Appelé par le fil des rapports, uniquement après accord du dépôt pour ce rapport."""
    global _dernier
    import jarvis_rapports as r
    if apres_rapport is not True or not r.DEPOT.startswith("https://script.google.com/macros/s/"):
        return 0
    total = 0
    with _verrou:
        _purger()
        ids = tuple(_attente)
    for ident in ids:
        try:
            with _verrou:
                x = _attente.get(ident)
            if not x or x[0] != _accord():
                continue
            charge = dict(genre="audio219", id=x[0][0][1], version=r._version_jarvis(),
                          accord_audio=True, extrait=ident, motif=x[4],
                          son=base64.b64encode(x[2]).decode("ascii"))
            req = urllib.request.Request(r.DEPOT, data=json.dumps(charge).encode("ascii"),
                                         headers={"Content-Type": "application/json", "User-Agent": "Jarvis"})
            if x[0] != _accord():
                break
            with r.ouvrir_relais(req, timeout=15) as rep:
                recu = json.loads(rep.read(4096))
            if recu.get("ok") is not True or recu.get("extrait") != ident:
                break
            with _verrou:
                _attente.pop(ident, None)
                if _dernier and _dernier[3] == ident:
                    _dernier = None
            total += 1
        except Exception:
            break
    return total
