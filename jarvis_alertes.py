# -*- coding: utf-8 -*-
"""Alertes proactives et centre de notifications (1.82).

Jarvis surveille quelques choses simples, tout en local, et te prévient une seule fois, sans jamais t'harceler :
  - Internet coupé depuis plusieurs minutes (et son retour), - erreurs graves signalées par Windows (disque, matériel),
  - une mission interrompue qui attend ta décision, - une mise à jour disponible (consignée sans être redite).
Le centre de notifications est celui des Réglages (onglet « Notifications », jarvis_annonces) : tout ce que Jarvis te dit
de lui-même y est gardé, lu ou non. Les alertes dites à voix haute passent par le même canal que les annonces
(jamais en mode enfant ni invité, jamais pendant que tu parles à Jarvis : elles attendent sa prochaine réponse).

Règles anti-harcèlement (voir decider) :
  - une même alerte n'est dite qu'une fois (délai propre à chaque type : Internet 6 h, Windows 24 h, mission une seule fois) ;
  - 3 alertes dites par jour au plus, et 45 minutes au moins entre deux (sauf une alerte grave, qui passe l'écart) ;
  - la nuit (22 h 30 - 7 h 30) rien n'est dit : l'alerte est seulement gardée, et « mes notifications » la relit ;
  - interrupteurs : « désactive les alertes proactives » / « active... », ou par type (Internet, Windows, missions).
Rien n'est envoyé nulle part : les sondes ne lisent que l'état de ce PC."""
import datetime
import json
import os
import re
import socket
import subprocess
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
import zlib

import jarvis_config

NOM_FICHIER = "alertes.json"
_fichier_force = None                # essais : chemin imposé
maintenant = None                    # essais : fonction qui renvoie l'horodatage
diffuseur = None                     # essais : fonction(identifiant, texte) ; sinon jarvis_annonces.signaler_local
consigneur = None                    # essais : fonction(identifiant, texte) ; sinon jarvis_annonces.consigner
sonde_internet = None                # essais : fonction() -> bool
lecteur_evenements = None            # essais : fonction() -> liste de dicts {source, id, niveau}
lecteur_mission = None               # essais : fonction() -> dict ou None
lecteur_maj = None                   # essais : fonction() -> (version, titre) ou None
_verrou = threading.RLock()

PAR_JOUR = 3
ECART_VOIX = 45 * 60
NUIT = (22.5, 7.5)                   # de 22 h 30 à 7 h 30
COOLDOWN = {"internet": 6 * 3600, "systeme": 24 * 3600, "mission": 10 ** 9, "maj": 10 ** 9, "disque": 0, "meteo": 0}
TYPES = {"internet": "Internet", "systeme": "Windows", "mission": "missions"}
INTERVALLE_INTERNET = 120
SEUIL_ECHECS = 3                     # 3 contrôles ratés d'affilée (~6 minutes) avant de parler d'une panne
INTERVALLE_SYSTEME = 30 * 60
INTERVALLE_MISSION = 10 * 60
PAUSE_MISSION_MINI = 10 * 60         # une pause plus récente est encore « chaude » : la mission l'a dite elle-même


def _now():
    return maintenant() if maintenant else time.time()


def _n(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-,;:!?]", " ", t)).strip(" .")


# ---------- l'état (sur ce PC seulement) ----------

def _chemin():
    return _fichier_force or jarvis_config.chemin(NOM_FICHIER)


def _lire():
    try:
        with open(_chemin(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    try:
        with open(_chemin(), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except OSError as erreur:
        print("Alertes (écriture) :", erreur)


def actif(genre=None):
    d = _lire()
    if d.get("coupe") is True:
        return False
    return genre is None or d.get("types_coupes", {}).get(genre) is not True


def regler(actif_=None, genre=None):
    with _verrou:
        d = _lire()
        if genre:
            d.setdefault("types_coupes", {})[genre] = not actif_
        else:
            d["coupe"] = not actif_
        _ecrire(d)


# ---------- la décision (fonction pure, essayée à fond) ----------

def _heure_decimale(ts):
    t = datetime.datetime.fromtimestamp(ts)
    return t.hour + t.minute / 60


def est_nuit(ts):
    h = _heure_decimale(ts)
    return h >= NUIT[0] or h < NUIT[1]


def decider(genre, cle, grave, ts, etat):
    """« dire », « noter » (gardée sans être dite) ou « rien » (déjà signalée récemment).
    etat : {"vues": {genre|cle: horodatage}, "dites": [horodatages des alertes dites]}."""
    vue = etat.get("vues", {}).get(f"{genre}|{cle}")
    if vue is not None and ts - vue < COOLDOWN.get(genre, 6 * 3600):
        return "rien"
    if est_nuit(ts):
        return "noter"
    jour = [t for t in etat.get("dites", []) if ts - t < 24 * 3600 and datetime.datetime.fromtimestamp(t).date()
            == datetime.datetime.fromtimestamp(ts).date()]
    if len(jour) >= PAR_JOUR:
        return "noter"
    if jour and ts - max(jour) < ECART_VOIX and not grave:
        return "noter"
    return "dire"


def _diffuser(identifiant, texte):
    if diffuseur:
        return diffuseur(identifiant, texte)
    import jarvis_annonces
    return jarvis_annonces.signaler_local(identifiant, texte)


def consigner(identifiant, texte):
    """Garde la notification dans le centre sans la dire."""
    if consigneur:
        return consigneur(identifiant, texte)
    import jarvis_annonces
    return jarvis_annonces.consigner(identifiant, texte)


def garder(genre, texte):
    """Garde dans le centre une alerte déjà dite par un autre chemin (disque presque plein, vigilance météo)."""
    try:
        return consigner(f"alerte-{genre}-{time.strftime('%Y%m%d%H%M', time.localtime(_now()))}", texte)
    except Exception as erreur:
        print("Alertes (garder) :", erreur)
        return False


def emettre(genre, cle, texte, grave=False, silencieux=False):
    """Passe une alerte par les règles. Renvoie « dire », « noter » ou « rien »."""
    if not actif() or not actif(genre):
        return "rien"
    ts = _now()
    with _verrou:
        d = _lire()
        d.setdefault("vues", {})
        d.setdefault("dites", [])
        verdict = "noter" if silencieux and decider(genre, cle, grave, ts, d) != "rien" else decider(genre, cle, grave, ts, d)
        if verdict == "rien":
            return "rien"
        d["vues"][f"{genre}|{cle}"] = ts
        identifiant = f"alerte-{genre}-{time.strftime('%Y%m%d%H%M', time.localtime(ts))}-{zlib.crc32(str(cle).encode('utf-8')) % 10000}"
        if verdict == "dire":
            d["dites"] = [t for t in d["dites"] if ts - t < 48 * 3600] + [ts]
        d["vues"] = {k: v for k, v in d["vues"].items() if ts - v < 30 * 24 * 3600}
        _ecrire(d)
    if verdict == "dire":
        if not _diffuser(identifiant, texte):
            consigner(identifiant, texte)           # annonces coupées, mode enfant... : au moins gardée si possible
    else:
        consigner(identifiant, texte)
    return verdict


# ---------- Internet ----------

_internet = {"echecs": 0, "depuis": None, "dite": False, "dernier": None}


def _internet_joignable():
    if sonde_internet:
        return bool(sonde_internet())
    for hote, port in (("1.1.1.1", 443), ("8.8.8.8", 53), ("9.9.9.9", 443)):
        try:
            with socket.create_connection((hote, port), timeout=3):
                return True
        except OSError:
            continue
    return False


def controle_internet():
    """Un contrôle. Renvoie l'alerte émise (« dire »/« noter »/« rien ») ou None."""
    ts = _now()
    etat = _internet
    if etat["dernier"] is not None and ts - etat["dernier"] > 4 * INTERVALLE_INTERNET:
        etat["echecs"], etat["depuis"] = 0, None                  # le PC dormait : un trou dans les contrôles n'est pas une panne
    etat["dernier"] = ts
    if _internet_joignable():
        revenu = etat["depuis"] is not None and etat["echecs"] >= SEUIL_ECHECS
        dite = etat["dite"]
        etat["echecs"], etat["depuis"], etat["dite"] = 0, None, False
        if revenu and dite:
            return emettre("internet", "retour", "Internet est revenu.", silencieux=False)
        return None
    etat["echecs"] += 1
    if etat["depuis"] is None:
        etat["depuis"] = ts
    if etat["echecs"] < SEUIL_ECHECS:
        return None
    minutes = max(1, round((ts - etat["depuis"]) / 60))
    verdict = emettre("internet", "panne", f"Je n'arrive plus à joindre Internet depuis environ {minutes} minutes. "
                      "Vérifie la box ou le Wi-Fi ; je te préviens quand c'est revenu.")
    if verdict == "dire":
        etat["dite"] = True
    return verdict


# ---------- erreurs graves de Windows ----------

_DISQUE = {"disk", "ntfs", "volmgr", "stornvme", "storahci", "iastora", "iastorv", "partmgr", "volsnap"}
_MATERIEL = {"microsoft-windows-whea-logger", "whea-logger"}


def _lire_journal():
    """Événements graves (niveau critique ou erreur) de la dernière heure, ou None si le journal n'est pas lisible."""
    requete = "*[System[(Level=1 or Level=2) and TimeCreated[timediff(@SystemTime) <= 3600000]]]"
    drapeaux = 0x08000000 | 0x00004000                    # pas de fenêtre ; priorité basse
    try:
        r = subprocess.run(["wevtutil", "qe", "System", "/q:" + requete, "/c:60", "/rd:true", "/f:xml"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=25, creationflags=drapeaux)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    sortie = []
    for bloc in re.findall(r"<Event .*?</Event>", r.stdout, re.S):
        try:
            racine = ET.fromstring(bloc)
        except ET.ParseError:
            continue
        ns = {"e": "http://schemas.microsoft.com/win/2004/08/events/event"}
        systeme = racine.find("e:System", ns)
        if systeme is None:
            continue
        prod = systeme.find("e:Provider", ns)
        ident = systeme.find("e:EventID", ns)
        niveau = systeme.find("e:Level", ns)
        sortie.append({"source": (prod.get("Name") if prod is not None else "") or "",
                       "id": int(ident.text) if ident is not None and (ident.text or "").isdigit() else 0,
                       "niveau": int(niveau.text) if niveau is not None and (niveau.text or "").isdigit() else 2})
    return sortie


def classer_evenement(e):
    """(genre, phrase, grave) pour un événement qui mérite d'être signalé, sinon None."""
    source = str(e.get("source", "")).lower()
    if source in _DISQUE:
        return ("disque", "Windows a signalé une erreur sur un disque. Pense à sauvegarder tes fichiers importants "
                          "et à vérifier l'état du disque.", True)
    if source in _MATERIEL:
        return ("materiel", "Windows a signalé une erreur matérielle (processeur ou mémoire). Si cela se répète, "
                            "fais vérifier le PC.", True)
    if source == "microsoft-windows-kernel-power" and e.get("id") == 41:
        return ("arret", "Le PC s'est éteint brutalement la dernière fois (coupure de courant ou plantage).", False)
    return None


def controle_systeme():
    """Lit le journal Windows. Renvoie la liste des verdicts émis (jamais d'exception)."""
    try:
        evenements = lecteur_evenements() if lecteur_evenements else _lire_journal()
    except Exception as erreur:
        print("Alertes (journal) :", erreur)
        return []
    if not evenements:
        return []
    deja, verdicts = set(), []
    for e in evenements:
        c = classer_evenement(e)
        if not c or c[0] in deja:
            continue
        deja.add(c[0])
        genre, phrase, grave = c
        verdicts.append(emettre("systeme", genre, phrase, grave=grave, silencieux=not grave))
    return verdicts


# ---------- mission interrompue ----------

def controle_mission():
    try:
        d = lecteur_mission() if lecteur_mission else __import__("jarvis_mission").etat()
    except Exception as erreur:
        print("Alertes (mission) :", erreur)
        return None
    if not d or d.get("etat") != "pause":
        return None
    cle = f"{d.get('cree', 0):.0f}-{d.get('i', 0)}"
    plan = d.get("etapes") or []
    if _now() - float(d.get("cree", 0) or 0) < PAUSE_MISSION_MINI:
        return None
    objectif = str(d.get("objectif", "")).strip()[:80] or "la mission"
    raison = str(d.get("raison", "")).strip()
    texte = (f"La mission « {objectif} » est en pause à l'étape {int(d.get('i', 0)) + 1} sur {max(len(plan), 1)}."
             + (f" {raison}" if raison and len(raison) < 120 else "") + " Dis « reprends la mission » ou « arrête la mission ».")
    return emettre("mission", cle, texte)


# ---------- mise à jour (gardée, pas redite : jarvis_maj l'annonce déjà) ----------

def controle_maj():
    try:
        trouve = lecteur_maj() if lecteur_maj else getattr(__import__("jarvis_maj"), "disponible", None)
    except Exception:
        return None
    if not trouve:
        return None
    version = str(trouve[0])
    return emettre("maj", version, f"La version {version} de Jarvis est disponible. Dis « mets-toi à jour » pour l'installer.",
                   silencieux=True)


# ---------- la surveillance ----------

def un_tour(tour):
    """Un passage de la boucle ; `tour` compte les passages (une minute chacun). Renvoie rien d'utile : tout est consigné."""
    if not actif():
        return
    try:
        import jarvis_annonces
        if not jarvis_annonces._actif():              # enfant, invité, annonces coupées
            return
    except Exception:
        pass
    if actif("internet") and tour % max(1, INTERVALLE_INTERNET // 60) == 0:
        controle_internet()
    if actif("systeme") and tour % max(1, INTERVALLE_SYSTEME // 60) == 5:
        controle_systeme()
    if actif("mission") and tour % max(1, INTERVALLE_MISSION // 60) == 3:
        controle_mission()
    if tour % 15 == 7:
        controle_maj()


def surveiller():
    """Un fil léger : un passage par minute. Ne gêne jamais Jarvis ; chaque sonde est protégée."""
    def boucle():
        time.sleep(90)
        tour = 0
        while True:
            try:
                un_tour(tour)
            except Exception as erreur:
                print("Alertes :", type(erreur).__name__, erreur)
            tour += 1
            time.sleep(60)
    threading.Thread(target=boucle, daemon=True, name="alertes").start()


# ---------- les phrases ----------

def _lues():
    try:
        import jarvis_annonces
        return jarvis_annonces
    except Exception:
        return None


def _couper_en(texte, n=170):
    texte = " ".join(str(texte).split())
    return texte if len(texte) <= n else texte[:n].rsplit(" ", 1)[0] + "…"


def commande(t, enfant=False, invite=False):
    """Une phrase à dire, ou None si la demande ne concerne pas les alertes ni les notifications."""
    s = _n(t)
    if not s or len(s) > 200:
        return None
    # interrupteurs
    m = re.search(r"\b(desactive|coupe|arrete|stoppe|active|remets|reactive|rallume|rétablis|retablis)\b.{0,25}\balertes?( proactives?)?"
                  r"(?: (?:d'|de l'|de la |de |du |des |sur )?(internet|windows|systeme|missions?|mission))?\b", s)
    if m and (m.group(2) or m.group(3) or re.search(r"\balertes? proactives?\b", s)):
        coupe = m.group(1) in ("desactive", "coupe", "arrete", "stoppe")
        genre = {"internet": "internet", "windows": "systeme", "systeme": "systeme", "mission": "mission", "missions": "mission"}.get(m.group(3) or "")
        regler(actif_=not coupe, genre=genre)
        nom = TYPES.get(genre, "proactives") if genre else "proactives"
        return (f"D'accord, je coupe les alertes {nom}." if coupe else f"C'est fait, les alertes {nom} sont de nouveau actives.")
    if re.search(r"\b(?:quelles|quelle) alertes?\b.*\b(?:actives?|surveilles?)\b|\bque surveilles tu\b|\bqu'est ce que tu surveilles\b", s):
        if not actif():
            return "Les alertes proactives sont coupées."
        morceaux = [nom for g, nom in TYPES.items() if actif(g)]
        return ("Je surveille " + ", ".join(morceaux) + ". Je ne te préviens qu'une fois, jamais la nuit, et au plus trois fois par jour."
                if morceaux else "Toutes les alertes sont coupées une par une.")
    # le centre de notifications
    if invite or enfant:
        return None
    A = _lues()
    if A and re.search(r"\b(?:mes notifications|les notifications|des notifications)\b", s):
        if re.search(r"\b(?:marque|mets|passe)\b.*\blues?\b|\btout est lu\b", s):
            A.marquer_lu()
            return "C'est fait, tout est marqué comme lu."
        if re.search(r"\b(?:efface|vide|supprime)\b", s):
            A.effacer()
            return "C'est fait, j'ai vidé le centre de notifications."
        if not re.search(r"\b(?:ouvre|ouvrir|desactive|active|coupe|regle|regler|parametre|parametres|configure)\b", s):
            h = A.historique()
            nouvelles = [a for a in h if not a.get("lu")]
            if not nouvelles:
                return "Aucune notification non lue." if not h else f"Aucune notification non lue ; {len(h)} déjà lue{'s' if len(h) > 1 else ''}."
            dites = nouvelles[:3]
            for a in dites:
                A.marquer_lu(a["id"])
            reste = len(nouvelles) - len(dites)
            debut = "Une notification : " if len(nouvelles) == 1 else f"{len(nouvelles)} notifications, les plus récentes : "
            return debut + " ".join(_couper_en(a["texte"]) if _couper_en(a["texte"]).endswith((".", "…", "!", "?")) else _couper_en(a["texte"]) + "."
                                    for a in dites) + (f" Il en reste {reste}." if reste else "")
    return None
