# -*- coding: utf-8 -*-
"""JARVIS 2.19 - la box du foyer, lue et pilotée depuis ce PC (box SFR, Livebox d'Orange, Bbox de Bouygues).

Sans mot de passe (lecture seule) :
  - box SFR (NB4 à NB6, « API REST 1.0 ») : état de la connexion, appareils connectés ;
  - Livebox (« sysbus », NMC.getWANStatus) : état de la connexion.
Avec le mot de passe d'administration de la box, donné une fois dans le guide (« connecte-toi à la box ») :
  - box SFR : redémarrage ;  Livebox : appareils connectés, redémarrage ;  Bbox : appareils connectés, redémarrage.
Le mot de passe est rangé dans le coffre de Windows (jamais dans un fichier, jamais dit, jamais envoyé ailleurs qu'à
la box). Jarvis ne parle qu'à la box du réseau local : la passerelle que Windows utilise déjà (SFR, Livebox) ou
mabbox.bytel.fr quand ce nom mène bien à une adresse locale (Bbox). Un redémarrage n'est jamais fait sans « oui ».
Si la box ne répond pas comme prévu (autre modèle, interface fermée), Jarvis ne dit rien d'inventé.

Sources des échanges : documentation « API REST » de SFR (auth.getToken, auth.checkToken, system.reboot) ; projets
rene-d/sysbus, jeedom/plugin-livebox et cyr-ius/aiosysbus pour la Livebox ; cyr-ius/bboxpy et HydrelioxGitHub/pybbox
pour la Bbox. Première version : écrite d'après ces documentations, à confirmer par les retours des utilisateurs.
"""
import json
import re

DELAI_S = 4
TAILLE_MAX = 600_000
CIBLE = "Jarvis-Box"                 # coffre de Windows : mot de passe d'administration de la box
NOMS = {"sfr": "la box SFR", "orange": "la Livebox", "bouygues": "la Bbox"}
HOTE_BBOX = "mabbox.bytel.fr"
_WS = "application/x-sah-ws-4-call+json"


# ---------- réseau : uniquement la box locale ----------

def _adresse():
    """(adresse, port) de la passerelle locale, ou None (pas de réseau local sûr, ou pendant les essais)."""
    import jarvis_box
    ip = jarvis_box._passerelle_locale()
    return (ip, 80) if ip else None


def _echange(client, methode, chemin, corps=None, entetes=None):
    """(corps, en-têtes Set-Cookie) pour une réponse 200, sinon (None, []). Une seule demande, sans redirection."""
    try:
        client.request(methode, chemin, body=corps, headers=entetes or {})
        reponse = client.getresponse()
        brut = reponse.read(TAILLE_MAX + 1)
        if reponse.status not in (200, 204) or len(brut) > TAILLE_MAX:
            return None, []
        return brut, [v for k, v in reponse.getheaders() if k.lower() == "set-cookie"]
    finally:
        client.close()


def _http(methode, chemin, corps=None, entetes=None, cookies=False):
    cible = _adresse()
    if not cible:
        return (None, []) if cookies else None
    import http.client
    resultat = _echange(http.client.HTTPConnection(cible[0], cible[1], timeout=DELAI_S), methode, chemin, corps, entetes)
    return resultat if cookies else resultat[0]


def _cookies(lignes):
    return "; ".join(l.split(";", 1)[0].strip() for l in lignes if "=" in l.split(";", 1)[0])


def secret():
    """Le mot de passe de la box rangé par le guide, ou "" (aucun, ou pas de réseau local sûr : jamais lu pendant les essais)."""
    if not _adresse():
        return ""
    import jarvis_coffre
    return jarvis_coffre.lire(CIBLE) or ""


# ---------- box SFR ----------

def _sfr(methode, poster=False):
    brut = _http("POST" if poster else "GET", "/api/1.0/?method=" + methode, b"" if poster else None,
                 {"Content-Length": "0"} if poster else None)
    if not brut or b"<!DOCTYPE" in brut.upper() or b"<!ENTITY" in brut.upper():
        return None
    import xml.etree.ElementTree as ET
    racine = ET.fromstring(brut)
    return racine if racine.tag == "rsp" and racine.get("stat") == "ok" else None


def etat_sfr():
    """True : connexion active ; False : coupée ; None : la box ne le dit pas."""
    racine = _sfr("wan.getInfo")
    wan = racine.find("wan") if racine is not None else None
    return {"up": True, "down": False}.get(wan.get("status") if wan is not None else None)


def _nom_propre(nom):
    nom = " ".join(str(nom or "").split())
    return nom[:30] if nom and nom.isprintable() and not re.fullmatch(r"[0-9a-fA-F:.\-]+", nom) else ""


def appareils_sfr():
    """Les noms des appareils en ligne (« » pour un appareil sans nom), ou None si la box ne donne pas la liste."""
    racine = _sfr("lan.getHostsList")
    if racine is None:
        return None
    return [_nom_propre(h.get("name")) for h in racine.findall("host") if h.get("status", "online") == "online"]


def _hash_sfr(jeton, valeur):
    import hashlib
    import hmac
    return hmac.new(jeton.encode(), hashlib.sha256(valeur.encode("utf-8")).hexdigest().encode(), hashlib.sha256).hexdigest()


def jeton_sfr(mot_de_passe, identifiant="admin"):
    """Un jeton validé par identifiant et mot de passe, ou None (refusé, ou box sans cette interface)."""
    racine = _sfr("auth.getToken")
    auth = racine.find("auth") if racine is not None else None
    jeton = auth.get("token") if auth is not None else None
    if not jeton or not re.fullmatch(r"[0-9A-Za-z]{8,128}", jeton):
        return None
    racine = _sfr("auth.checkToken&token=" + jeton + "&hash=" + _hash_sfr(jeton, identifiant) + _hash_sfr(jeton, mot_de_passe))
    return jeton if racine is not None else None


def redemarrer_sfr(mot_de_passe):
    jeton = jeton_sfr(mot_de_passe)
    return bool(jeton) and _sfr("system.reboot&token=" + jeton, poster=True) is not None


# ---------- Livebox ----------

def etat_livebox():
    """True : connexion active ; False : coupée ; None : la Livebox ne le dit pas (ou pas sous cette forme)."""
    donnees = None
    for genre in (_WS, "application/x-sah-ws-1-call+json"):
        brut = _http("POST", "/ws", json.dumps({"service": "NMC", "method": "getWANStatus", "parameters": {}}),
                     {"Content-Type": genre})
        if not brut:
            continue
        d = json.loads(brut)
        if isinstance(d, dict):
            donnees = d.get("data")
            if not isinstance(donnees, dict) and isinstance(d.get("result"), dict):
                donnees = d["result"].get("data")
        if isinstance(donnees, dict):
            break
    if not isinstance(donnees, dict):
        return None
    lien = str(donnees.get("WanState") or donnees.get("LinkState") or "").lower()
    connexion = str(donnees.get("ConnectionState") or "").lower()
    if lien == "down" or connexion in ("disconnected", "unconfigured", "error"):
        return False
    if lien == "up" and connexion in ("bound", "connected"):
        return True
    return None


def session_livebox(mot_de_passe, identifiant="admin"):
    """Les en-têtes d'une session ouverte sur la Livebox, ou None (mot de passe refusé, autre modèle)."""
    corps = json.dumps({"service": "sah.Device.Information", "method": "createContext",
                        "parameters": {"applicationName": "so_sdkut", "username": identifiant, "password": mot_de_passe}})
    brut, lignes = _http("POST", "/ws", corps, {"Content-Type": _WS, "Authorization": "X-Sah-Login"}, cookies=True)
    if not brut:
        return None
    d = json.loads(brut)
    contexte = d.get("data", {}).get("contextID") if isinstance(d, dict) and isinstance(d.get("data"), dict) else None
    if not contexte or not re.fullmatch(r"[0-9A-Za-z+/=_-]{8,200}", str(contexte)):
        return None
    temoins = "; ".join(x for x in (_cookies(lignes), "sah/contextId=" + contexte) if x)
    return {"Content-Type": _WS, "X-Context": contexte, "Authorization": "X-Sah " + contexte, "Cookie": temoins}


def _livebox(session, service, methode, parametres):
    brut = _http("POST", "/ws", json.dumps({"service": service, "method": methode, "parameters": parametres}), session)
    d = json.loads(brut) if brut else None
    return d if isinstance(d, dict) and not d.get("errors") else None


def appareils_livebox(mot_de_passe):
    session = session_livebox(mot_de_passe)
    d = _livebox(session, "Devices", "get", {"expression": ".Active==true"}) if session else None
    liste = d.get("status") if d else None
    if not isinstance(liste, list):
        return None
    noms = []
    for e in liste:
        if not isinstance(e, dict):
            continue
        marques = str(e.get("Tags") or "").split()
        if "self" in marques or "interface" in marques or not ("physical" in marques or e.get("PhysAddress")):
            continue                                   # la Livebox elle-même, ses prises et ses réseaux : pas des appareils
        noms.append(_nom_propre(e.get("Name")))
    return noms


def redemarrer_livebox(mot_de_passe):
    session = session_livebox(mot_de_passe)
    return bool(session) and _livebox(session, "NMC", "reboot", {"reason": "GUI_Reboot"}) is not None


# ---------- Bbox ----------

def _connexion_bbox():
    """Vers mabbox.bytel.fr seulement si ce nom mène à une adresse du réseau local (la Bbox), certificat vérifié."""
    if not _adresse():
        return None
    import http.client
    import ipaddress
    import socket
    import ssl
    adresses = {i[4][0] for i in socket.getaddrinfo(HOTE_BBOX, 443, type=socket.SOCK_STREAM)}
    if not adresses or not all(ipaddress.ip_address(a).is_private for a in adresses):
        return None
    return http.client.HTTPSConnection(HOTE_BBOX, 443, timeout=DELAI_S, context=ssl.create_default_context())


def _bbox(methode, chemin, temoin=None, corps=None):
    client = _connexion_bbox()
    if client is None:
        return None, []
    entetes = {"Cookie": temoin} if temoin else {}
    if corps is not None:
        entetes["Content-Type"] = "application/x-www-form-urlencoded"
    return _echange(client, methode, "/api/v1/" + chemin, corps, entetes)


def session_bbox(mot_de_passe):
    """Le témoin de session de la Bbox, ou None (mot de passe refusé, Bbox injoignable)."""
    from urllib.parse import quote
    brut, lignes = _bbox("POST", "login", corps="password=" + quote(mot_de_passe, safe=""))
    temoin = _cookies([l for l in lignes if l.strip().upper().startswith("BBOX_ID=")])
    return temoin if brut is not None and temoin else None


def appareils_bbox(mot_de_passe):
    temoin = session_bbox(mot_de_passe)
    brut = _bbox("GET", "hosts", temoin)[0] if temoin else None
    d = json.loads(brut) if brut else None
    try:
        liste = d[0]["hosts"]["list"]
    except (TypeError, KeyError, IndexError):
        return None
    if not isinstance(liste, list):
        return None
    return [_nom_propre(e.get("hostname")) for e in liste if isinstance(e, dict) and e.get("active") in (1, True, "1")]


def redemarrer_bbox(mot_de_passe):
    temoin = session_bbox(mot_de_passe)
    brut = _bbox("GET", "device/token", temoin)[0] if temoin else None
    d = json.loads(brut) if brut else None
    try:
        jeton = d[0]["device"]["token"]
    except (TypeError, KeyError, IndexError):
        return False
    if not re.fullmatch(r"[0-9A-Za-z._-]{8,200}", str(jeton)):
        return False
    return _bbox("POST", "device/reboot?btoken=" + jeton, temoin, corps="")[0] is not None


# ---------- vérifier un mot de passe (le guide) ----------

def verifier(cle, mot_de_passe):
    """True : la box accepte ce mot de passe ; False : refusé ou box injoignable. Une seule tentative par appel."""
    try:
        if cle == "sfr":
            return bool(jeton_sfr(mot_de_passe))
        if cle == "orange":
            return bool(session_livebox(mot_de_passe))
        if cle == "bouygues":
            return bool(session_bbox(mot_de_passe))
    except Exception as erreur:
        print("Box (vérification) :", type(erreur).__name__)
    return False


# ---------- les demandes ----------

_APPAREILS = re.compile(r"\bappareils?\b.{0,30}\b(?:connectes?|reseau|wi-?fi|box)\b|\bqui est connecte\b")
_ETAT = re.compile(r"\b(?:etat|statut)\b.{0,30}\b(?:box|boxe|live ?box|bbox|connexion|internet|ligne|fibre|routeur|modem)\b|"
                   r"\b(?:box|boxe|live ?box|bbox|routeur|modem)\b.{0,30}\b(?:connectee? a internet|a internet|synchronisee?|"
                   r"est connectee?|est en ligne)\b")
_UNE_BOX = r"(?:la |ma |notre |mon |le )?(?:box|boxe|live ?box|bbox|b box|box sfr|routeur|modem)"
_REDEMARRER = re.compile(r"\b(?:redemarre[rsz]?|relance[rsz]?|reboote[rsz]?|reinitialise[rsz]?)\b.{0,12}\b" + _UNE_BOX + r"\b")
_RELIER = re.compile(r"\b(?:connecte[- ]toi|connecte[rz]?|relie[rsz]?|associe[rsz]?|configure[rsz]?|branche[rsz]?)\b.{0,20}\b"
                     + _UNE_BOX + r"\b|\bmot de passe\b.{0,25}\b" + _UNE_BOX + r"\b")
_OUBLIER = re.compile(r"\b(?:deconnecte[- ]toi|deconnecte[rsz]?|oublie[rsz]?|supprime[rsz]?|retire[rsz]?|efface[rsz]?)\b.{0,30}\b"
                      + _UNE_BOX + r"\b")
_GUIDE = "dis « connecte-toi à la box » : je te guide pas à pas"


def _adulte():
    try:
        import jarvis_enfant
        import jarvis_extras
        return not (jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return False


def ouvrir_guide(cle):
    """Ouvre le guide dans sa propre fenêtre (remplacé dans les essais : aucune fenêtre)."""
    import os
    import subprocess
    import sys
    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    guide = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_box_ui.py")
    subprocess.Popen([pythonw if os.path.exists(pythonw) else sys.executable, guide, cle],
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return True


def _liste(nom, noms):
    if not noms:
        return f"D'après {nom}, aucun appareil n'est connecté en ce moment."
    dits = [n for n in noms if n][:8]
    reste = len(noms) - len(dits)
    phrase = (f"D'après {nom}, un appareil est connecté" if len(noms) == 1
              else f"D'après {nom}, {len(noms)} appareils sont connectés")
    if dits:
        phrase += " : " + ", ".join(dits) + (f", et {reste} autre{'s' if reste > 1 else ''}" if reste else "")
    return phrase + "."


def commande(s, cle, confirmer=None, guide=None):
    """s : la demande, en minuscules et sans accents ; cle : « sfr », « orange » ou « bouygues ».
    confirmer(action) : le prochain « oui » lance l'action. Renvoie la phrase à dire, ou None quand ce module n'a
    rien de sûr à dire (la réponse habituelle de Jarvis reste alors)."""
    if cle not in NOMS or not _adresse():
        return None
    nom = NOMS[cle]
    if not _adulte():
        if _REDEMARRER.search(s) or _RELIER.search(s) or _OUBLIER.search(s):
            return "Le pilotage de la box est réservé aux adultes de la maison."
        return None
    try:
        if _OUBLIER.search(s):
            import jarvis_coffre
            if not jarvis_coffre.lire(CIBLE):
                return f"Je n'ai aucun mot de passe enregistré pour {nom}."
            jarvis_coffre.retirer(CIBLE)
            return f"C'est fait : j'ai oublié le mot de passe de {nom}. Je ne peux plus la redémarrer."
        if _REDEMARRER.search(s):
            mot = secret()
            if not mot:
                return f"Pour redémarrer {nom}, il me faut son mot de passe d'administration, une seule fois : {_GUIDE}."
            if confirmer is None:
                return None

            def redemarrer():
                try:
                    fait = {"sfr": redemarrer_sfr, "orange": redemarrer_livebox, "bouygues": redemarrer_bbox}[cle](mot)
                except Exception as erreur:
                    print("Box (redémarrage) :", type(erreur).__name__)
                    fait = False
                if fait:
                    return (f"C'est demandé : {nom} redémarre. Internet revient dans deux à trois minutes, "
                            "et je ne pourrai pas répondre aux questions qui ont besoin d'Internet d'ici là.")
                return (f"{nom.capitalize()} n'a pas accepté le redémarrage. Le mot de passe a peut-être changé : "
                        f"{_GUIDE}. Je n'ai rien changé.")
            confirmer(redemarrer)
            return (f"Redémarrer {nom} coupe Internet et le Wi-Fi de toute la maison pendant deux à trois minutes. "
                    "Dis oui pour confirmer.")
        if _RELIER.search(s) and not _APPAREILS.search(s):
            if not (guide or ouvrir_guide)(cle):
                return None
            if secret():
                return f"Un mot de passe est déjà enregistré pour {nom}. J'ouvre le guide si tu veux le changer ou l'oublier."
            return (f"J'ouvre le guide pour {nom} et je te guide pas à pas : il explique où trouver le mot de passe de la box, "
                    "tu le tapes une seule fois, je le vérifie et je le range dans le coffre de Windows. "
                    "Ensuite tu pourras me dire « redémarre la box ».")
        if _APPAREILS.search(s) and not re.search(r"\binvites?\b|\bcode wi-?fi\b", s):
            if cle == "sfr":
                noms = appareils_sfr()
            else:
                mot = secret()
                if not mot:
                    return (f"Pour lister les appareils connectés à {nom}, il me faut son mot de passe d'administration, "
                            f"une seule fois : {_GUIDE}.")
                noms = (appareils_livebox if cle == "orange" else appareils_bbox)(mot)
            return None if noms is None else _liste(nom, noms)
        if _ETAT.search(s) and cle in ("sfr", "orange"):
            actif = etat_sfr() if cle == "sfr" else etat_livebox()
            if actif is None:
                return None
            return (f"D'après {nom}, la connexion à Internet est active." if actif
                    else f"D'après {nom}, la connexion à Internet est coupée en ce moment. Je n'ai rien changé.")
    except Exception as erreur:
        print("Box (lecture locale) :", type(erreur).__name__)
    return None
