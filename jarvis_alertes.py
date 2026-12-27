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
import jarvis_donnees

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
COOLDOWN = {"internet": 6 * 3600, "systeme": 24 * 3600, "mission": 10 ** 9, "maj": 10 ** 9, "disque": 0, "meteo": 0,
            "materiel": 3 * 3600}
TYPES = {"internet": "Internet", "systeme": "Windows", "mission": "missions", "materiel": "matériel"}
# 1.85 : alertes qui restent coupées tant que l'utilisateur ne les a pas activées lui-même (Réglages ou à la voix)
DEFAUT_COUPES = {"materiel"}
MATERIEL_AFFICHE = False             # valeur d'origine montrée dans les Réglages (l'état vrai est dans alertes.json)
PAR_JOUR_MATERIEL = 2                # deux alertes matériel dites par jour au plus
SEUIL_PROCESSEUR, MINUTES_PROCESSEUR = 90, 5      # processeur au-dessus de 90 % (strictement) pendant 5 minutes
SEUIL_MEMOIRE, MINUTES_MEMOIRE = 95, 3            # mémoire presque pleine (95 %) pendant 3 minutes
SEUIL_TEMPERATURE = 90                            # degrés Celsius (si Windows donne la température sans droits spéciaux)
lecteur_charge = None                # essais : fonction() -> {"cpu", "memoire", "temperature", "processus": [(nom, cpu, memoire)]}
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
    d = jarvis_donnees.lire_json(_chemin(), signaler=False)
    return d if isinstance(d, dict) else {}


def _ecrire(d):
    jarvis_donnees.ecrire_json(_chemin(), d)


def actif(genre=None):
    d = _lire()
    if d.get("coupe") is True:
        return False
    if genre in DEFAUT_COUPES:
        return d.get("types_actives", {}).get(genre) is True
    return genre is None or d.get("types_coupes", {}).get(genre) is not True


def regler(actif_=None, genre=None):
    with _verrou:
        d = _lire()
        if genre in DEFAUT_COUPES:
            d.setdefault("types_actives", {})[genre] = bool(actif_)
        elif genre:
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
        if genre == "materiel" and verdict == "dire":
            jour_m = datetime.datetime.fromtimestamp(ts).date()
            deja_m = [x for x in d.get("dites_materiel", []) if datetime.datetime.fromtimestamp(x).date() == jour_m]
            if len(deja_m) >= PAR_JOUR_MATERIEL:
                verdict = "noter"
            else:
                d["dites_materiel"] = deja_m + [ts]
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
    import jarvis_panne
    if jarvis_panne.signaler_connexion(_internet_joignable()):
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
        donnees = racine.find("e:EventData", ns)
        texte = " ".join((d.text or "") for d in donnees) if donnees is not None else ""
        sortie.append({"source": (prod.get("Name") if prod is not None else "") or "",
                       "id": int(ident.text) if ident is not None and (ident.text or "").isdigit() else 0,
                       "niveau": int(niveau.text) if niveau is not None and (niveau.text or "").isdigit() else 2,
                       "texte": texte})
    return sortie


_internes = {"quand": 0, "numeros": set()}


def _disques_internes():
    """Numéros Windows (Harddisk N) des disques INTERNES du PC (ni USB, ni amovibles), gardés 10 minutes ; vide si
    la liste est illisible."""
    if time.time() - _internes["quand"] < 600:
        return _internes["numeros"]
    numeros = set()
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-CimInstance Win32_DiskDrive | Where-Object { $_.InterfaceType -ne 'USB' -and $_.MediaType "
                            "-notmatch 'Removable|amovible|External' } | ForEach-Object { $_.Index }"],
                           capture_output=True, text=True, timeout=20, creationflags=0x08000000 | 0x00004000)
        numeros = {int(x) for x in r.stdout.split() if x.isdigit()}
    except Exception:
        pass
    _internes.update(quand=time.time(), numeros=numeros)
    return numeros


def _sur_disque_amovible(e):
    """Vrai si l'erreur ne concerne aucun disque interne : clé ou disque USB (branché, ou déjà retiré sans « éjecter »).
    02/12/2026 : sur le PC d'essai (Celeron), la clé USB d'essai a fait dire « Windows a signalé une erreur sur un disque ».
    Liste des disques illisible, ou erreur sans numéro de disque : on garde l'alerte (prudence)."""
    numeros = [int(n) for n in re.findall(r"Harddisk(\d+)", str(e.get("texte", "")), re.I)]
    internes = _disques_internes() if numeros else set()
    return bool(numeros) and bool(internes) and not any(n in internes for n in numeros)


def classer_evenement(e):
    """(genre, phrase, grave) pour un événement qui mérite d'être signalé, sinon None."""
    source = str(e.get("source", "")).lower()
    if source in _DISQUE and _sur_disque_amovible(e):
        return None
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


# ---------- matériel : processeur, mémoire, température (1.85, coupées par défaut) ----------

_charge = {"cpu": [], "memoire": []}
_IGNORES = {"system idle process", "idle", "system", "memory compression", "registry"}


def _nom_programme(nom):
    nom = str(nom or "").strip()
    return nom[:-4] if nom.lower().endswith(".exe") else nom


def _lire_charge():
    """Lecture seule : charge du processeur, de la mémoire, programmes les plus gourmands, température si disponible."""
    import psutil
    coeurs = psutil.cpu_count() or 1
    processus = []
    for p in psutil.process_iter(["name", "cpu_percent", "memory_percent"]):
        nom = _nom_programme(p.info.get("name"))
        if not nom or nom.lower() in _IGNORES:
            continue
        processus.append((nom, (p.info.get("cpu_percent") or 0.0) / coeurs, p.info.get("memory_percent") or 0.0))
    temperature = None
    try:
        capteurs = psutil.sensors_temperatures()              # absent sur Windows : on ne devine rien
        valeurs = [x.current for liste in capteurs.values() for x in liste if x.current]
        temperature = max(valeurs) if valeurs else None
        if temperature is not None and 0 < temperature < 150:
            r = __import__("sys").modules.get("jarvis_rapports")
            if r is not None and hasattr(r, "_capteur"):
                r._capteur.update(valeur=round(temperature, 1), t=time.monotonic())
    except Exception:
        temperature = None
    return {"cpu": psutil.cpu_percent(interval=None), "memoire": psutil.virtual_memory().percent,
            "temperature": temperature, "processus": processus}


def _responsable(processus, colonne):
    """Le programme qui pèse le plus (regroupé par nom : Chrome a beaucoup de processus), ou None."""
    total = {}
    for p in processus or []:
        total[p[0]] = total.get(p[0], 0.0) + float(p[colonne])
    if not total:
        return None
    nom, valeur = max(total.items(), key=lambda x: x[1])
    return nom if valeur > 0 else None


def _fin_responsable(nom):
    return f" Le programme le plus gourmand est {nom}." if nom else " Je ne vois pas quel programme en est responsable."


def controle_materiel():
    """Une lecture par minute. Parle seulement après plusieurs minutes de suite ; dit le programme responsable,
    sans proposer de le fermer. Renvoie la liste des verdicts émis (jamais d'exception)."""
    try:
        e = lecteur_charge() if lecteur_charge else _lire_charge()
    except Exception as erreur:
        print("Alertes (matériel) :", type(erreur).__name__, erreur)
        return []
    verdicts = []
    _charge["cpu"] = (_charge["cpu"] + [float(e.get("cpu") or 0)])[-MINUTES_PROCESSEUR:]
    _charge["memoire"] = (_charge["memoire"] + [float(e.get("memoire") or 0)])[-MINUTES_MEMOIRE:]
    if len(_charge["cpu"]) >= MINUTES_PROCESSEUR and min(_charge["cpu"]) > SEUIL_PROCESSEUR:
        verdicts.append(emettre("materiel", "processeur", "Ton processeur est très sollicité depuis cinq minutes."
                                + _fin_responsable(_responsable(e.get("processus"), 1))))
    if len(_charge["memoire"]) >= MINUTES_MEMOIRE and min(_charge["memoire"]) >= SEUIL_MEMOIRE:
        verdicts.append(emettre("materiel", "memoire", "La mémoire de ton ordinateur est presque pleine."
                                + _fin_responsable(_responsable(e.get("processus"), 2))))
    temperature = e.get("temperature")
    if temperature is not None and float(temperature) >= SEUIL_TEMPERATURE:
        verdicts.append(emettre("materiel", "temperature", f"Ton ordinateur chauffe beaucoup : {float(temperature):.0f} degrés."
                                + _fin_responsable(_responsable(e.get("processus"), 1)),
                                grave=True))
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
    if actif("materiel") and not _mode_jeu():      # 2.04 : pendant un jeu, c'est le jeu qui occupe le PC
        controle_materiel()
    if tour % 15 == 7:
        controle_maj()


_debut_jarvis = time.time()


def _mode_jeu():
    try:
        import jarvis_mode_jeu
        return jarvis_mode_jeu.actif()
    except Exception:
        return False


def noter_consommation():
    """2.0 : toutes les 15 minutes, une ligne dans jarvis.log (rien n'est dit) : mémoire et processeur de Jarvis, pour
    voir sur les PC modestes si la mémoire se stabilise ou grimpe (essai sur le PC d'essai (Celeron) : 2,1 Go après l'installation)."""
    try:
        import psutil
        p = psutil.Process()
        minutes = (time.time() - _debut_jarvis) / 60
        print(f"(Consommation de Jarvis après {minutes:.0f} min : mémoire {p.memory_info().rss / 1048576:.0f} Mo, "
              f"processeur {sum(p.cpu_times()[:2]):.0f} s au total, {p.num_threads()} fils ; "
              f"mémoire libre du PC {psutil.virtual_memory().available / 1073741824:.1f} Go)")
    except Exception as erreur:
        print("Consommation de Jarvis :", erreur)


def raccourcir_journal(chemin=None, limite=2_000_000, garde=600_000):
    """2.23 (n° 222) : le journal n'était raccourci qu'au démarrage. Il l'est aussi pendant que Jarvis tourne : la fin est
    gardée. Vrai si quelque chose a été retiré. Le fichier reste ouvert « en ajout » par Jarvis : il continue à la suite."""
    import os
    try:
        if chemin is None:
            import jarvis_config
            chemin = jarvis_config.chemin("jarvis.log")
        if os.path.getsize(chemin) <= limite:
            return False
        with open(chemin, "r+b") as f:
            f.seek(-garde, 2)
            fin = f.read()
            fin = fin[fin.find(b"\n") + 1:]
            f.seek(0)
            f.write(fin)
            f.truncate()
        return True
    except OSError:
        return False


def surveiller():
    """Un fil léger : un passage par minute. Ne gêne jamais Jarvis ; chaque sonde est protégée."""
    def boucle():
        time.sleep(90)
        tour = 0
        while True:
            if tour % 15 == 0:
                noter_consommation()
                raccourcir_journal()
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
                  r"(?: (?:d'|de l'|de la |de |du |des |sur )?(internet|windows|systeme|missions?|mission|materiel|ordinateur))?\b", s)
    if m and (m.group(2) or m.group(3) or re.search(r"\balertes? proactives?\b", s)):
        coupe = m.group(1) in ("desactive", "coupe", "arrete", "stoppe")
        genre = {"internet": "internet", "windows": "systeme", "systeme": "systeme", "mission": "mission", "missions": "mission",
                  "materiel": "materiel", "ordinateur": "materiel"}.get(m.group(3) or "")
        regler(actif_=not coupe, genre=genre)
        if genre == "materiel":
            try:
                import jarvis_reglages_ui
                jarvis_reglages_ui.regler("alertes_materiel", not coupe)
            except Exception as erreur:
                print("Alertes (réglage) :", erreur)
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
    if re.search(r"\b(?:desactive|active|reactive|coupe|bloque|debloque|remets|rallume|retablis)\w*\b", s) \
            and not re.search(r"\bmes notifications\b", s):
        return None          # 2.17 : « réactive les notifications » parle de Windows (jarvis_pilotage_windows)
    A = _lues()
    if A and re.search(r"\b(?:mes notifications|les notifications|des notifications)\b", s):
        if re.search(r"\b(?:marque|mets|passe)\b.*\blues?\b|\btout est lu\b", s):
            A.marquer_lu()
            if any(not a.get("lu") for a in A.historique()):
                return "Je l\'ai lancé, mais des notifications ne sont pas marquées comme lues."
            return "C\'est fait, tout est marqué comme lu."
        if re.search(r"\b(?:efface|vide|supprime)\b", s):
            A.effacer()
            if A.historique():
                return "Je l\'ai lancé, mais le centre de notifications n\'est pas vide."
            return "C\'est fait, j\'ai vidé le centre de notifications."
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
