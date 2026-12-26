# -*- coding: utf-8 -*-
"""JARVIS 2 - les outils purs des commandes (sortis de jarvis_commandes.py le 02/12/2026, sans rien changer) : lire un nombre, une durée, une heure, nettoyer une phrase, la liste des applications et des sites, les villes, le micro... Aucun état ici : tout ce qui change pendant que Jarvis tourne (confirmation en attente, fichiers, volume, ville) et tout ce que les essais remplacent reste dans jarvis_commandes, qui ré-importe ces noms (jarvis_commandes.X marche toujours)."""
import ctypes
import datetime
import json
import os
import re
from functools import lru_cache as _cache_motifs

# Réutiliser uniquement les motifs littéraux de ce module. Aucune phrase reçue en clé.
_motif_fixe = _cache_motifs(maxsize=48)(re.compile)
import subprocess
import threading
import time
import difflib
import unicodedata
import jarvis_quand
import jarvis_config
import jarvis_corrections
import jarvis_enfant
import jarvis_extras
import jarvis_personnalite
import jarvis_profils
import jarvis_reglages_ui
import jarvis_fenetres
import jarvis_memoire
import jarvis_maj
import jarvis_pratique
import jarvis_comprendre
import jarvis_web
import urllib.request


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


PAS_VOLUME = 10   # pourcentage ajouté ou retiré par « monte le son » / « baisse le son »


DELAI_METEO = 5   # secondes maximum pour obtenir la météo, sinon la demande part à Claude


DOSSIER_PERSO = os.path.expanduser("~")


DELAI_EXTINCTION = 30    # secondes entre la confirmation et l'extinction (le temps d'annuler)


DELAI_CONFIRMATION = 20  # secondes pour répondre « oui » à une demande de confirmation


SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


PRENOM = jarvis_config.PRENOM      # se règle dans config.json


MUSIQUE_PAR_DEFAUT = "musique du moment playlist"   # lancée par « mets de la musique » sans précision


# applications que Jarvis peut fermer : mots-clés -> (programme, nom prononcé)
NAVIGATEUR = "@navigateur"     # le navigateur choisi dans Windows, trouvé au moment de la demande


A_FERMER = [
    (r"chrome", "chrome.exe", "Chrome"),
    (r"edge", "msedge.exe", "Edge"),
    (r"firefox", "firefox.exe", "Firefox"),
    (r"brave", "brave.exe", "Brave"),
    (r"opera", "opera.exe", "Opera"),
    (r"vivaldi", "vivaldi.exe", "Vivaldi"),
    (r"navigateur|internet|google", NAVIGATEUR, "le navigateur"),
    (r"calculatrice|calculette", "CalculatorApp.exe", "la calculatrice"),
    (r"bloc[- ]?notes?", "notepad.exe", "le bloc-notes"),
    (r"gestionnaire d(?:es|e|u) t[aâ]ches", "Taskmgr.exe", "le gestionnaire des tâches"),
    (r"param[eè]tres|r[eé]glages", "SystemSettings.exe", "les paramètres"),
]


_ETAT_PC = (r"\b(état|etat)\b.*\b(pc|ordinateur|ordi|système|systeme)\b"
            r"|comment va (le pc|l'ordinateur|l'ordi)"
            r"|\b(charge|utilisation) (du processeur|de la mémoire)\b"
            # 2.17 (objectif 17) : la même question dite autrement (« à combien est le processeur ? », « le processeur
            # est utilisé à combien ? », « est-ce que le PC est chargé ? ») partait vers un assistant externe
            r"|\b[àa] combien (est|tourne|en est|monte) (le processeur|le cpu)(?=\W*$| en ce moment| actuellement| maintenant)"
            r"|\b(le processeur|le cpu) (est|tourne)( utilisé| occupé| chargé| sollicité)? [àa] combien\b"
            r"|\b(le pc|l'ordinateur|l'ordi|le processeur|le cpu) est(-il)? (très |trop |beaucoup |bien )?"
            r"(chargé|occupé|sollicité|surchargé|saturé)\b"
            r"|pourquoi .*\b(rame|lent|ralenti\w*)\b"
            r"|qu'est-ce qui (rame|ralentit|consomme)")


_LIRE_NOTES = (
    r"(?:\b(?:lis|relis|lire|quelles sont|dis-moi)\b.*\bnotes?\b"
    r"|^(?:jarvis[ ,]+)?(?:qu['’]est[- ]ce que (?:j['’]ai|tu as|vous avez) "
    r"not[ée](?: pour moi)?|(?:j['’]ai|tu as|vous avez) not[ée] quoi|qu['’]ai[- ]je not[ée])[ ?.!,]*$)")


# mots-clés -> (ce qu'il faut ouvrir, nom prononcé)
APPLICATIONS = [
    (r"d[eé]marrage", "shell:startup", "le dossier de démarrage"),
    (r"chrome", "chrome", "Chrome"),
    (r"edge", "msedge", "Edge"),
    (r"firefox", "firefox", "Firefox"),
    (r"brave", "brave", "Brave"),
    (r"op[ée]ra", "opera", "Opera"),
    (r"vivaldi", "vivaldi", "Vivaldi"),
    # 05/12/2026 (rapport du PC 35565d) : « ouvre une page web » partait vers l'IA, qui demandait quel site
    (r"navigateur|internet|google|page (?:web|internet)|site (?:web|internet)", NAVIGATEUR, "le navigateur"),
    (r"calculatrice|calculette", "calc", "la calculatrice"),
    (r"bloc[- ]?notes?", "notepad", "le bloc-notes"),
    (r"gestionnaire d(?:es|e|u) t[aâ]ches", "taskmgr", "le gestionnaire des tâches"),
    # 15/12/2026 (Drive, PC da06b9) : « ouvre le gestionnaire de périphériques » ouvrait le gestionnaire des tâches
    (r"gestionnaire d(?:es|e|u) p[ée]riph[ée]riques?|p[ée]riph[ée]riques? (?:de|du) (?:windows|pc)",
     "devmgmt.msc", "le gestionnaire de périphériques"),
    (r"panneau de (?:configuration|contr[oô]le)", "control", "le panneau de configuration"),   # 2.17 : « de contrôle »
    # 12/12/2026 (Drive : « regle l'heur ») : les réglages de la date et de l'heure de Windows
    (r"(?:param[eè]tres|r[eé]glages) (?:de |de la |du )?(?:date|l'heure|heure|horloge)|date et heure|l'horloge",
     "ms-settings:dateandtime", "les réglages de la date et de l'heure"),
    (r"(?:microsoft|windows) store|magasin (?:de )?(?:microsoft|windows)", "ms-windows-store:", "le Microsoft Store"),   # 2.23 (n° 319)
    (r"param[eè]tres|r[eé]glages", "ms-settings:", "les paramètres"),
    (r"t[eé]l[eé]chargements?", os.path.join(DOSSIER_PERSO, "Downloads"), "tes téléchargements"),
    (r"documents?", os.path.join(DOSSIER_PERSO, "Documents"), "tes documents"),
    (r"images?|photos?", os.path.join(DOSSIER_PERSO, "Pictures"), "tes images"),
    (r"explorateur|mes fichiers|fichiers", "explorer", "l'explorateur de fichiers"),
    (r"bureau", None, "ton bureau"),                      # chemin lu dans Windows au moment de l'ouvrir
    (r"you ?tube music", "https://music.youtube.com", "YouTube Music"),
    (r"youtube", "https://www.youtube.com", "YouTube"),
    # 09/12/2026 (Drive, PC d8365c : « ouvre le player de Windows », dit deux fois) : le lecteur de Windows
    # (Lecteur multimédia sur Windows 11, Groove Musique sur Windows 10). « Windows Media Player » garde l'ancien.
    (r"(?:player|lecteur)(?: multim[ée]dia)? (?:de |d'|du )?windows|lecteur multim[ée]dia|windows player|"
     r"(?<!windows )media player|lecteur (?:vid[ée]o|de musique) de windows", "mswindowsmusic:", "le Lecteur multimédia"),
    # 12/12/2026 (Drive, PC 7ae507 : « ouvre Liaison avec le téléphone » refusé) : l'application Lien avec Windows
    (r"liaison avec (?:le |ton |mon |votre )?t[ée]l[ée]phone|lien (?:avec|vers) (?:le |mon )?(?:t[ée]l[ée]phone|windows)|"
     r"mobile connect[ée]|phone link|your phone|votre t[ée]l[ée]phone", r"shell:AppsFolder\Microsoft.YourPhone_8wekyb3d8bbwe!App",
     "Lien avec le téléphone"),
]


_VALEURS = {"zéro": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
            "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12,
            "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
            "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
            "cent": 100}


def _nombre_fin(mots):
    """Nombre situé à la fin d'une liste de mots (« ... vingt et une » -> 21)."""
    if not mots:
        return None
    if mots[-1].isdigit():
        return int(mots[-1])
    suite = []
    for mot in reversed(mots):
        if mot in _VALEURS or (mot == "et" and suite):
            suite.insert(0, mot)
        else:
            break
    total, vu = 0, False
    for mot in suite:
        if mot == "et":
            continue
        v = _VALEURS[mot]
        if v == 20 and total % 100 == 4:
            total += 76                  # quatre-vingt = 80
        else:
            total += v
        vu = True
    return total if vu else None


def _mots(t):
    return re.findall(r"\d+|[a-zàâäçéèêëîïôöùûüœ]+", t.replace("-", " "))


def _nombre(t):
    """Premier nombre trouvé dans la phrase, en chiffres ou en lettres."""
    mots = _mots(t)
    for i in range(1, len(mots) + 1):
        if mots[i - 1].isdigit() or mots[i - 1] in _VALEURS:
            j = i
            while j < len(mots) and (mots[j] in _VALEURS or mots[j] == "et"):
                j += 1
            return _nombre_fin(mots[:j])
    return None


def _heure():
    t = time.localtime()
    h, m = t.tm_hour, t.tm_min
    if h == 0:
        debut = "minuit"
    elif h == 12:
        debut = "midi"
    else:
        debut = f"{h} heure{'s' if h > 1 else ''}"
    return f"Il est {debut}{f' {m}' if m else ''}."


def _date():
    t = time.localtime()
    jour = "premier" if t.tm_mday == 1 else str(t.tm_mday)
    return f"Nous sommes le {JOURS[t.tm_wday]} {jour} {MOIS[t.tm_mon - 1]} {t.tm_year}."


_CIEL = {0: "ciel dégagé", 1: "ciel peu nuageux", 2: "ciel partiellement nuageux", 3: "ciel couvert",
         45: "brouillard", 48: "brouillard givrant", 51: "bruine légère", 53: "bruine",
         55: "bruine forte", 56: "bruine verglaçante", 57: "bruine verglaçante",
         61: "pluie faible", 63: "pluie", 65: "forte pluie", 66: "pluie verglaçante",
         67: "pluie verglaçante", 71: "neige faible", 73: "neige", 75: "fortes chutes de neige",
         77: "neige en grains", 80: "averses", 81: "averses", 82: "fortes averses",
         85: "averses de neige", 86: "fortes averses de neige", 95: "orages",
         96: "orages avec grêle", 99: "orages avec grêle"}


def _json(url):
    with urllib.request.urlopen(url, timeout=DELAI_METEO) as reponse:
        return json.load(reponse)


def _sans_accents(t):
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in a:
            t = t.replace(lettre, b)
    return _motif_fixe(r"[^a-z0-9]+").sub(" ", t.lower()).strip()


_INDICE = re.compile(r"^(.+?)(?:\s*,\s*|\s+dans\s+)(?:le |la |les |l')?(?:département |departement )?"
                     r"(?:du |de la |de l'|des |de )?(.+)$", re.I)


def _separer_indice(nom):
    """« Saint-Martin dans la Manche » -> (« Saint-Martin », « Manche »). Sans département : (nom, « »)."""
    m = _INDICE.match(nom or "")
    return (m.group(1).strip(" ,"), m.group(2).strip(" ,.")) if m else (nom, "")


def _commune_floue(nom, indice):
    """Une ville mal entendue (« Vergonois » pour « Vergonnois ») : comparée aux communes du département cité,
    qu'on retrouve lui aussi à peu près (« Loire et Chère » pour « Loir-et-Cher »). None si le doute reste."""
    deps = _json("https://geo.api.gouv.fr/departements?fields=nom,code")
    notes = sorted(((jarvis_fenetres.ressemblance(indice, d["nom"]), d["code"], d["nom"]) for d in deps), reverse=True)
    if not notes or notes[0][0] < 0.75 or (len(notes) > 1 and notes[0][0] - notes[1][0] < 0.05):
        return None
    _, code, nom_dep = notes[0]
    communes = _json(f"https://geo.api.gouv.fr/departements/{code}/communes?fields=nom,centre")
    notes = sorted(((jarvis_fenetres.ressemblance(nom, c["nom"]), c["nom"], c["centre"]["coordinates"])
                    for c in communes if c.get("centre")), reverse=True)
    if not notes or notes[0][0] < 0.7 or (len(notes) > 1 and notes[0][0] - notes[1][0] < 0.04):
        return None
    _, nom_commune, (lon, lat) = notes[0]
    return {"name": nom_commune, "latitude": lat, "longitude": lon, "admin1": nom_dep,
            "country": "France", "country_code": "FR"}


def _chercher_ville(nom, indice=""):
    """La ville cherchée (dict avec name, latitude, longitude...) ou None. Lève une erreur si le service ne répond pas.
    Avec un département cité, on garde la ville de ce département ; sinon la plus proche de ton nom parmi ses communes."""
    url = ("https://geocoding-api.open-meteo.com/v1/search?count=10&language=fr&format=json&name="
           + urllib.parse.quote(nom))
    resultats = _json(url).get("results") or []
    if indice:
        bons = [r for r in resultats if max(jarvis_fenetres.ressemblance(indice, r.get("admin2") or ""),
                                            jarvis_fenetres.ressemblance(indice, r.get("admin1") or "")) >= 0.7]
        if bons:
            resultats = bons
        else:
            try:
                flou = _commune_floue(nom, indice)
            except Exception:
                flou = None
            if flou:
                return flou
    france = next((r for r in resultats if r.get("country_code") == "FR"), None)
    if france:
        return france
    if not indice:
        # 2.20 (rapports du 22/12/2026 : « ma ville et … » mal entendu, une ville des États-Unis proposée) : aucune ville
        # française sous ce nom : on regarde si une commune française lui ressemble de près. Elle sera confirmée.
        try:
            proche = _commune_proche(nom)
        except Exception:
            proche = None
        if proche:
            return proche
    return resultats[0] if resultats else None


def _commune_proche(nom):
    """La commune française dont le nom ressemble le plus au nom entendu (service public geo.api.gouv.fr), ou None si
    aucune n'est assez proche ou si deux communes différentes se valent. Marquée « à confirmer » si le nom diffère."""
    communes = _json("https://geo.api.gouv.fr/communes?fields=nom,centre,departement&boost=population&limit=5&nom="
                     + urllib.parse.quote(nom))
    notes = sorted(((jarvis_fenetres.ressemblance(nom, c.get("nom") or ""), c) for c in communes
                    if isinstance(c, dict) and c.get("centre")), key=lambda x: x[0], reverse=True)
    if not notes or notes[0][0] < 0.82:
        return None
    if len(notes) > 1 and notes[0][0] - notes[1][0] < 0.04 and notes[0][1].get("nom") != notes[1][1].get("nom"):
        return None
    note, commune = notes[0]
    lon, lat = commune["centre"]["coordinates"]
    return {"name": commune["nom"], "latitude": lat, "longitude": lon,
            "admin1": (commune.get("departement") or {}).get("nom") or "", "country": "France", "country_code": "FR",
            "a_confirmer": note < 0.999}


def _arrondi(x):
    return str(int(round(x)))


def _degres(x):
    """« 1 degré », « 12 degrés », « -1 degré » : le pluriel à partir de 2 seulement."""
    n = int(round(float(x)))
    return f"{n} degré" + ("s" if abs(n) >= 2 else "")


# Vosk et Whisper entendent souvent « ma ville et Toulouse » ou « mavile et Toulouse » : on les accepte aussi.
_VILLE = (r"\W*(?:jarvis\W+)?(?:ma ?vill?e(?: pour la météo)?,? (?:est|et|es|c'est|sera)|j'habite (?:à|a|au|aux|en)|"
          r"(?:règle|regle|change|mets|met|définis|choisis) (?:ma ville|la ville|la météo)(?: de la météo)? (?:sur|à|a|pour|par))"
          r"\s+(.+)")


_VILLE_INCONNUE = "\x00"          # marque interne : la ville entendue n'existe pas, on essaie l'autre retranscription


_CODE_POSTAL = re.compile(r"(?<!\d)(\d{2})[ .]?(\d{3})(?!\d)")


def _commune_code_postal(nom, code):
    """La commune française de ce code postal qui porte (à peu près) ce nom : le code postal départage les villes de
    même nom (« Saint-Denis, 93200 »). Sans nom : seulement si le code ne désigne qu'une commune. None sinon."""
    communes = [c for c in _json("https://geo.api.gouv.fr/communes?codePostal=" + code
                                 + "&fields=nom,centre,population,departement&format=json") if c.get("centre")]
    if not communes:
        return None
    if nom:
        notes = sorted(((jarvis_fenetres.ressemblance(nom, c["nom"]), c["nom"]) for c in communes), reverse=True)
        if notes[0][0] < 0.6:
            return None
        commune = next(c for c in communes if c["nom"] == notes[0][1])
    elif len(communes) == 1:
        commune = communes[0]
    else:
        return None
    lon, lat = commune["centre"]["coordinates"]
    return {"name": commune["nom"], "latitude": lat, "longitude": lon,
            "admin1": (commune.get("departement") or {}).get("nom", ""), "country": "France", "country_code": "FR"}


_PLUS_MOINS_FORT = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:mets|met|parle|parles|mets le son|mets le volume)\s+)?"
                              r"(?:un (?:peu|petit peu) |encore |beaucoup )?(plus|moins) fort\W*$")


def _duree(t):
    """Durée en secondes trouvée dans la phrase, ou None."""
    lue = jarvis_quand.duree(t)          # 2.23 : « une heure et quart », « trois quarts d'heure », « 2 minutes et demie »
    if lue is not None:
        return lue
    total, trouve = 0, False
    if _motif_fixe(r"\bdemi[- ]heure\b").search(t):
        total, trouve = total + 1800, True
    if _motif_fixe(r"\bquart d'heure\b").search(t):
        total, trouve = total + 900, True
    mots = _mots(t)
    for i, mot in enumerate(mots):
        unite = (3600 if mot in ("heure", "heures") else 60 if mot in ("minute", "minutes")
                 else 1 if mot in ("seconde", "secondes") else None)
        if unite and i > 0 and mots[i - 1] not in ("demi", "d"):
            n = _nombre_fin(mots[:i])
            if n is not None:
                total, trouve = total + n * unite, True
                if unite == 3600 and i + 1 < len(mots):
                    suite = mots[i + 1:]
                    if suite[:2] == ["et", "demie"] or suite[:2] == ["et", "demi"]:
                        total += 1800
                    elif (suite[0].isdigit() or suite[0] in _VALEURS) and not any(
                            m in ("minute", "minutes", "seconde", "secondes") for m in suite[:4]):
                        j = 1
                        while j < len(suite) and (suite[j] in _VALEURS or suite[j] == "et"):
                            j += 1
                        total += (_nombre_fin(suite[:j]) or 0) * 60
    return total if trouve and total > 0 else None


def _duree_parlee(s):
    h, reste = divmod(s, 3600)
    m, sec = divmod(reste, 60)
    parties = []
    if h:
        parties.append(f"{h} heure{'s' if h > 1 else ''}")
    if m:
        parties.append(f"{m} minute{'s' if m > 1 else ''}")
    if sec:
        parties.append(f"{sec} seconde{'s' if sec > 1 else ''}")
    return " et ".join(parties)


class _VerrouRappels:
    """15/12/2026 : le verrou des rappels vaut aussi entre programmes (Jarvis et la tâche de secours de Windows écrivent
    le même rappels.json) : un verrou de fil (réentrant) plus le verrou de fichier de jarvis_fichier_partage."""

    def __init__(self):
        self._fil = threading.RLock()
        self._profondeur = 0
        self._fichier = None

    def __enter__(self):
        self._fil.acquire()
        self._profondeur += 1
        if self._profondeur == 1:
            try:
                import sys
                import jarvis_fichier_partage
                c = sys.modules.get("jarvis_commandes")
                chemin = getattr(c, "FICHIER_RAPPELS", None) or jarvis_config.chemin("rappels.json")
                self._fichier = jarvis_fichier_partage.verrou(chemin)
                self._fichier.__enter__()
            except BaseException:
                self._fichier = None
                self._profondeur -= 1
                self._fil.release()
                raise
        return self

    def __exit__(self, *erreur):
        try:
            if self._profondeur == 1 and self._fichier is not None:
                fichier, self._fichier = self._fichier, None
                fichier.__exit__(*erreur)
        finally:
            self._profondeur -= 1
            self._fil.release()
        return False


_verrou_rappels = _VerrouRappels()


def _pour_qui():
    """Le prénom de la personne qui demande le rappel, quand plusieurs profils existent (sinon None)."""
    try:
        return (jarvis_profils.prenom_actif() or None) if jarvis_profils._lire() else None
    except Exception:
        return None


def _message_pour(r):
    """« Rappel pour Marie : ... » quand le rappel a été demandé par quelqu'un en particulier."""
    message, pour = r["message"], r.get("pour")
    if not pour or message.startswith("Le minuteur"):
        return message
    if message.startswith("Rappel : "):
        return f"Rappel pour {pour} : " + message[len("Rappel : "):]
    return f"{pour}, " + message[:1].lower() + message[1:]


def _heure_parlee(h, m):
    if h == 0 and m == 0:
        return "minuit"
    if h == 12 and m == 0:
        return "midi"
    return f"{h} heure{'s' if h > 1 else ''}{f' {m}' if m else ''}"


def _prochaine_fois(jours, h, m, apres):
    """Prochain moment (horodatage) après `apres`, à h:m, un des `jours` de la semaine (0 = lundi)."""
    base = datetime.datetime.fromtimestamp(apres)
    for ecart in range(0, 8):
        jour = base + datetime.timedelta(days=ecart)
        cible = jour.replace(hour=h, minute=m, second=0, microsecond=0)
        if cible.weekday() in jours and cible.timestamp() > apres:
            return cible.timestamp()
    return apres + 7 * 86400


def _repetition_dite(jours):
    jours = sorted(set(jours))
    if jours == list(range(7)):
        return "tous les jours"
    if jours == list(range(5)):
        return "du lundi au vendredi"
    if jours == [5, 6]:
        return "le week-end"
    noms = [JOURS[j] + "s" for j in jours]
    return "tous les " + (noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1])


_dernier_minuteur = {"pose": 0.0}     # mémoire vive : le minuteur qu'on vient de mettre (pour « non, 10 minutes »)


DUREE_CORRECTION = 120


_CORRECTION = re.compile(r"^\W*(?:jarvis\W+)?(?:non|pardon|oups|euh|en fait|plut[ôo]t|je me suis tromp[ée])\b", re.I)


_MOTS_VIDES_MINUTEUR = {"de", "d", "pour", "les", "le", "la", "l", "des", "du", "un", "une", "mets", "mettre", "met",
                        "lance", "lancer", "démarre", "fais", "moi", "dans", "et", "à", "a", "au", "sur", "s'il",
                        "te", "plaît", "stp", "jarvis", "nouveau", "autre", "deuxième", "second", "minuteur",
                        # 13/12/2026 : les mots de politesse ne sont pas le nom du minuteur
                        "merci", "peux", "peut", "pourrais", "pourrait", "peux-tu", "veux", "voudrais", "aimerais",
                        "tu", "vous", "pouvez", "plait", "svp", "ok", "oui", "alors", "bonjour", "salut", "est-ce",
                        "que", "qu", "il", "faut", "bien", "encore", "aussi", "maintenant", "vite"}


def _nom_minuteur(t):
    """« minuteur pâtes 10 minutes », « un minuteur de 25 minutes pour le four » : « pâtes », « four »."""
    if not _motif_fixe(r"\bminuteurs?\b").search(t):
        return None
    reste = _motif_fixe(r"\bdemi[- ]heure\b|\bquarts? d'heure\b|\b\d+ ?h ?\d*\b").sub(" ", t)
    mots = [m for m in re.split(r"[\s,.!?']+", reste.replace("-", " ")) if m]
    garde = []
    for i, mot in enumerate(mots):
        if mot.isdigit() or mot in _VALEURS or mot in ("heure", "heures", "minute", "minutes", "seconde", "secondes",
                                                        "demie", "demi", "quart", "et", "h", "min", "s"):
            continue
        if mot in _MOTS_VIDES_MINUTEUR or len(mot) < 3:
            continue
        garde.append(mot)
    if not garde or len(garde) > 3:
        return None
    return " ".join(garde)


def _heure_fixe(t):
    """Heure dite dans la phrase (« à 18h30 », « à sept heures et demie », « à midi ») -> (h, m)."""
    if _motif_fixe(r"\bmidi\b").search(t):
        h, m = 12, 30 if _motif_fixe(r"midi et demie?").search(t) else 0
    elif _motif_fixe(r"\bminuit\b").search(t):
        h, m = 0, 30 if _motif_fixe(r"minuit et demie?").search(t) else 0
    else:
        mots = _mots(t)
        for i, mot in enumerate(mots):
            if mot not in ("h", "heure", "heures") or i == 0:
                continue
            if "dans" in mots[max(0, i - 4):i]:
                return None                      # « dans 2 heures » : c'est une durée
            h = _nombre_fin(mots[:i])
            if h is None or h > 23:
                continue
            suite, m = mots[i + 1:], 0
            if suite[:2] in (["et", "demie"], ["et", "demi"]):
                m = 30
            elif suite[:2] == ["et", "quart"]:
                m = 15
            elif suite and (suite[0].isdigit() or suite[0] in _VALEURS):
                j = 1
                while j < len(suite) and (suite[j] in _VALEURS or suite[j] == "et"):
                    j += 1
                m = _nombre_fin(suite[:j]) or 0
                if m > 59:
                    m = 0
            break
        else:
            return None
    if h < 12 and _motif_fixe(r"\b(du soir|de l'après[- ]midi)\b").search(t):
        h += 12
    return h, m


_JOUR_RE = r"(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"


# Les façons de dire quand un rappel revient (ou le jour où il sonne) : retirées ensuite du texte du rappel
_QUAND_JOURS = re.compile(
    r"\b(?:tous les jours|chaque jour|chaque matin|tous les matins|chaque soir|tous les soirs|quotidiennement|"
    r"en semaine|les jours de semaine|(?:tous )?les jours ouvr[ée]s|du lundi au vendredi|"
    r"(?:le|les|chaque|tous les) week[- ]?ends?|"
    r"(?:tous les|chaque|les|le|ce)\s+" + _JOUR_RE + r"s?(?:\s+prochain)?(?:\s*(?:,|et)\s*(?:les?\s+)?" + _JOUR_RE + r"s?)*|"
    + _JOUR_RE + r"s?(?:\s+prochain)?(?:\s*(?:,|et)\s*(?:les?\s+)?" + _JOUR_RE + r"s?)*)\b")


def _jours_du_rappel(t):
    """(jours de la semaine, répété ?) d'après la demande, ou (None, False) si aucun jour n'est dit.
    « tous les lundis » ou « les lundis » : répété ; « lundi » ou « lundi prochain » : une seule fois."""
    if _motif_fixe(r"\b(tous les jours|chaque jour|chaque matin|tous les matins|chaque soir|tous les soirs|quotidiennement)\b").search(t):
        return list(range(7)), True
    if _motif_fixe(r"\b(en semaine|les jours de semaine|jours ouvr[ée]s|du lundi au vendredi)\b").search(t):
        return list(range(5)), True
    # « le week-end », « le lundi » : une habitude ; « ce week-end », « lundi », « lundi prochain » : une seule fois
    if _motif_fixe(r"\b(?:le|les|chaque|tous les) week[- ]?ends?\b").search(t):
        return [5, 6], True
    if _motif_fixe(r"\bce week[- ]?end\b").search(t):
        return [5], False
    m = _QUAND_JOURS.search(t)
    if not m:
        return None, False
    morceau = m.group(0)
    jours = [JOURS.index(j) for j in re.findall(_JOUR_RE, morceau)]
    habitude = morceau.startswith("le ") and not _motif_fixe(r"\bprochain\b").search(morceau) \
        and not _motif_fixe(r"\s*\d").match(t[m.end():])      # « le lundi 23 » : une date, une seule fois
    repete = bool(_motif_fixe(r"\b(tous les|chaque)\b").search(morceau) or re.search(_JOUR_RE + r"s\b", morceau) or habitude)
    return sorted(set(jours)), repete


# Sites connus, ouverts quand aucune application de ce PC ne porte ce nom (« ouvre Amazon », « va sur le site de la CAF »)
SITES_CONNUS = [
    (r"you ?tube", "YouTube", "https://www.youtube.com"), (r"google", "Google", "https://www.google.com"),
    (r"wikip[ée]dia", "Wikipédia", "https://fr.wikipedia.org"),
    (r"amazon", "Amazon", "https://www.amazon.fr"), (r"g ?mail|gmail|gml|g m l|gemail|gémail", "Gmail", "https://mail.google.com"),
    (r"google maps|maps", "Google Maps", "https://www.google.com/maps"), (r"facebook", "Facebook", "https://www.facebook.com"),
    (r"instagram", "Instagram", "https://www.instagram.com"), (r"le ?bon ?coin|leboncoin", "Leboncoin", "https://www.leboncoin.fr"),
    (r"netflix", "Netflix", "https://www.netflix.com"), (r"wikip[ée]dia", "Wikipédia", "https://fr.wikipedia.org"),
    (r"outlook|hotmail", "Outlook", "https://outlook.live.com"), (r"(?:la )?caf", "la CAF", "https://www.caf.fr"),
    (r"ameli|(?:la )?s[ée]cu(?:rit[ée] sociale)?", "Ameli", "https://www.ameli.fr"),
    (r"(?:les )?imp[oô]ts", "les impôts", "https://www.impots.gouv.fr"), (r"(?:la )?poste", "La Poste", "https://www.laposte.fr"),
    (r"doctolib", "Doctolib", "https://www.doctolib.fr"), (r"m[ée]t[ée]o[- ]france", "Météo-France", "https://meteofrance.com"),
    (r"twitter", "X", "https://x.com"), (r"tik ?tok", "TikTok", "https://www.tiktok.com"),
    (r"whatsapp", "WhatsApp Web", "https://web.whatsapp.com"), (r"france travail|p[oô]le emploi", "France Travail", "https://www.francetravail.fr"),
    (r"service[- ]public", "Service public", "https://www.service-public.fr"), (r"chat ?gpt", "ChatGPT", "https://chatgpt.com"),
    (r"gemini", "Gemini", "https://gemini.google.com"), (r"vinted", "Vinted", "https://www.vinted.fr"),
    (r"cdiscount", "Cdiscount", "https://www.cdiscount.com"), (r"deezer", "Deezer", "https://www.deezer.com"),
    (r"spotify", "Spotify", "https://open.spotify.com"), (r"twitch", "Twitch", "https://www.twitch.tv"),
    (r"i ?cloud|aille cloud", "iCloud", "https://www.icloud.com"),
]


# 2.23 (n° 322) : les grands sites français. À part de SITES_CONNUS : on ne les reconnaît que quand TOUTE la demande est leur nom,
# jamais au milieu d'une phrase (« le monde », « orange », « free » sont aussi des mots de tous les jours).
GRANDS_SITES = [
    (r"sncf(?: connect)?|oui ?sncf", "SNCF Connect", "https://www.sncf-connect.com"),
    (r"linked ?in", "LinkedIn", "https://www.linkedin.com"),
    (r"pinterest", "Pinterest", "https://www.pinterest.fr"),
    (r"snapchat", "Snapchat", "https://www.snapchat.com"),
    (r"monde", "le Monde", "https://www.lemonde.fr"),
    (r"[ée]quipe", "L'Équipe", "https://www.lequipe.fr"),
    (r"fnac", "la Fnac", "https://www.fnac.com"),
    (r"bourso(?:rama)?(?: banque)?", "Boursorama", "https://www.boursorama.com"),
    (r"allo ?cin[ée]", "AlloCiné", "https://www.allocine.fr"),
    (r"marmiton", "Marmiton", "https://www.marmiton.org"),
    (r"we ?transfer", "WeTransfer", "https://wetransfer.com"),
    (r"canal ?(?:plus|\+)|canal", "Canal+", "https://www.canalplus.com"),
    (r"my ?canal", "Canal+", "https://www.canalplus.com"),
    (r"disney ?(?:plus|\+)|disney", "Disney+", "https://www.disneyplus.com"),
    (r"(?:amazon )?prime(?: vid[ée]o)?", "Prime Video", "https://www.primevideo.com"),
    (r"tf ?1(?: ?(?:plus|\+))?", "TF1", "https://www.tf1.fr"),
    (r"m ?6(?: ?(?:plus|\+))?", "M6", "https://www.m6.fr"),
    (r"france ?\.?(?:tv|t[ée]l[ée]visions?)", "France TV", "https://www.france.tv"),
    (r"arte", "Arte", "https://www.arte.tv/fr"),
    (r"molotov", "Molotov", "https://www.molotov.tv"),
    (r"crunchyroll", "Crunchyroll", "https://www.crunchyroll.com"),
    (r"adn|animation digital network", "ADN", "https://animationdigitalnetwork.com"),
    (r"paramount ?(?:plus|\+)", "Paramount+", "https://www.paramountplus.com"),
    (r"hbo ?max", "HBO Max", "https://www.hbomax.com"),
    (r"apple ?tv", "Apple TV", "https://tv.apple.com"),
    (r"google ?traduction", "Google Traduction", "https://translate.google.com"),
    (r"google ?agenda", "Google Agenda", "https://calendar.google.com"),
    (r"google ?photos", "Google Photos", "https://photos.google.com"),
    (r"google ?drive", "Google Drive", "https://drive.google.com"),
    (r"yahoo", "Yahoo", "https://fr.yahoo.com"),
    (r"france ?info", "Franceinfo", "https://www.franceinfo.fr"),
    (r"bfm(?: ?tv)?", "BFM TV", "https://www.bfmtv.com"),
    (r"figaro", "le Figaro", "https://www.lefigaro.fr"),
    (r"parisien", "le Parisien", "https://www.leparisien.fr"),
    (r"ouest[- ]france", "Ouest France", "https://www.ouest-france.fr"),
    (r"20 ?minutes", "20 Minutes", "https://www.20minutes.fr"),
    (r"lib[ée]ration", "Libération", "https://www.liberation.fr"),
    (r"darty", "Darty", "https://www.darty.com"),
    (r"boulanger", "Boulanger", "https://www.boulanger.com"),
    (r"leroy ?merlin", "Leroy Merlin", "https://www.leroymerlin.fr"),
    (r"castorama", "Castorama", "https://www.castorama.fr"),
    (r"ikea", "IKEA", "https://www.ikea.com/fr/fr"),
    (r"d[ée]cathlon", "Decathlon", "https://www.decathlon.fr"),
    (r"carrefour", "Carrefour", "https://www.carrefour.fr"),
    (r"(?:e\.? ?)?leclerc", "Leclerc", "https://www.e.leclerc"),
    (r"auchan", "Auchan", "https://www.auchan.fr"),
    (r"lidl", "Lidl", "https://www.lidl.fr"),
    (r"intermarch[ée]", "Intermarché", "https://www.intermarche.com"),
    (r"aliexpress", "AliExpress", "https://fr.aliexpress.com"),
    (r"temu", "Temu", "https://www.temu.com"),
    (r"shein", "Shein", "https://fr.shein.com"),
    (r"zalando", "Zalando", "https://www.zalando.fr"),
    (r"ebay", "eBay", "https://www.ebay.fr"),
    (r"back ?market", "Back Market", "https://www.backmarket.fr"),
    (r"se ?loger", "SeLoger", "https://www.seloger.com"),
    (r"booking", "Booking", "https://www.booking.com"),
    (r"air ?b ?(?:n|and|n') ?b", "Airbnb", "https://www.airbnb.fr"),
    (r"tripadvisor", "Tripadvisor", "https://www.tripadvisor.fr"),
    (r"bla ?bla ?car", "BlaBlaCar", "https://www.blablacar.fr"),
    (r"mappy", "Mappy", "https://fr.mappy.com"),
    (r"ratp", "la RATP", "https://www.ratp.fr"),
    (r"franceconnect", "FranceConnect", "https://franceconnect.gouv.fr"),
    (r"urssaf", "l'Urssaf", "https://www.urssaf.fr"),
    (r"mon ?compte ?formation", "Mon Compte Formation", "https://www.moncompteformation.gouv.fr"),
    (r"parcoursup", "Parcoursup", "https://www.parcoursup.fr"),
    (r"l[ée]gifrance", "Légifrance", "https://www.legifrance.gouv.fr"),
    (r"chronopost", "Chronopost", "https://www.chronopost.fr"),
    (r"colissimo", "Colissimo", "https://www.laposte.fr/outils/suivre-vos-envois"),
    (r"mondial ?relay", "Mondial Relay", "https://www.mondialrelay.fr"),
    (r"sfr", "SFR", "https://www.sfr.fr"),
    (r"bouygues ?telecom", "Bouygues Telecom", "https://www.bouyguestelecom.fr"),
    (r"edf", "EDF", "https://www.edf.fr"),
    (r"engie", "Engie", "https://particuliers.engie.fr"),
    (r"cr[ée]dit agricole", "Crédit Agricole", "https://www.credit-agricole.fr"),
    (r"banque ?postale", "la Banque Postale", "https://www.labanquepostale.fr"),
    (r"paypal", "PayPal", "https://www.paypal.com/fr"),
    (r"reddit", "Reddit", "https://www.reddit.com"),
    (r"threads", "Threads", "https://www.threads.com"),
    (r"bluesky", "Bluesky", "https://bsky.app"),
    (r"messenger", "Messenger", "https://www.messenger.com"),
    (r"soundcloud", "SoundCloud", "https://soundcloud.com"),
    (r"clubic", "Clubic", "https://www.clubic.com"),
    (r"01net", "01net", "https://www.01net.com"),
    (r"jeux ?vid[ée]os? ?(?:\.|point )com", "jeuxvideo.com", "https://www.jeuxvideo.com"),
    (r"instant ?gaming", "Instant Gaming", "https://www.instant-gaming.com/fr"),
    (r"canva", "Canva", "https://www.canva.com/fr_fr"),
    (r"github", "GitHub", "https://github.com"),
    (r"duo ?lingo", "Duolingo", "https://fr.duolingo.com"),
    (r"larousse", "Larousse", "https://www.larousse.fr"),
    (r"uber ?eats?", "Uber Eats", "https://www.ubereats.com/fr"),
    (r"deliveroo", "Deliveroo", "https://deliveroo.fr"),
    (r"just ?eat", "Just Eat", "https://www.just-eat.fr"),
    (r"uber", "Uber", "https://www.uber.com/fr/fr"),
    (r"too ?good ?to ?go", "Too Good To Go", "https://www.toogoodtogo.com/fr"),
    (r"waze", "Waze", "https://www.waze.com/fr"),
    (r"qwant", "Qwant", "https://www.qwant.com"),
    (r"google ?meet", "Google Meet", "https://meet.google.com"),
    (r"(?:pages? )?jaunes|pages jaunes", "les Pages jaunes", "https://www.pagesjaunes.fr"),
]


def _de(nom):
    """« de la CAF », « des impôts », « du Bon Coin », « d'Amazon », « de Facebook »."""
    if nom.startswith("les "):
        return "des " + nom[4:]
    if nom.startswith("le "):
        return "du " + nom[3:]
    if nom.startswith(("la ", "l'")):
        return "de " + nom
    # 2.17 : « de YouTube » (le Y de « You » se dit comme une consonne ; avant : « d'YouTube »)
    return ("d'" if _motif_fixe(r"[aeiouyéèêàâîôûAEIOUYÉ]").match(nom) and not _motif_fixe(r"[yY]o").match(nom) else "de ") + nom


def _colle(t):
    """« nette flix » → « netflix » pour comparer : sans accents, sans espaces ni tirets, lettres doublées réduites."""
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    t = _motif_fixe(r"[\s\-'.]+").sub("", t)
    # mêmes sons, mêmes lettres (appliqué des deux côtés) : « netflics » = « netflix », « tic toc » = « tiktok »
    t = _motif_fixe(r"[ck]s|cks").sub("x", t).replace("ph", "f").replace("qu", "k").replace("c", "k")
    return _motif_fixe(r"(.)\1+").sub(r"\1", t)


def _site_connu(nom):
    nom = _motif_fixe(r"^(?:le site (?:de |d'|du |des )?)?(?:le |la |les |l')?").sub("", nom.replace("’", "'").strip(" .!?"), count=1).strip()
    for motif, affiche, adresse in SITES_CONNUS:
        if re.fullmatch(r"(?:" + motif + r")(?: \.fr| point fr| \.com| point com)?", nom):
            return affiche, adresse
    entier = nom.replace("’", "'")
    for motif, affiche, adresse in GRANDS_SITES:
        if re.fullmatch(r"(?:" + motif + r")(?:(?: |\.)fr| point fr|(?: |\.)com| point com)?", entier, re.I):
            return affiche, adresse
    # 2.17 (objectifs 4/11) : un nom de service mal découpé ou mal entendu (« nette flix », « dee zer », « spoti fy »,
    # « insta gram ») : comparé au nom collé du site, très proche seulement (en cas de doute : rien, comme avant).
    colle = _colle(nom)
    mots = len(_motif_fixe(r"\b(\w)\s+(?=\w\b)").sub(r"\1", nom).split())      # « chat g p t » = 2 mots (lettres épelées)
    if len(colle) >= 5 and mots <= 3:
        meilleur, score = None, 0.0
        for motif, affiche, adresse in SITES_CONNUS:
            ratio = difflib.SequenceMatcher(None, colle, _colle(affiche)).ratio()
            if ratio > score:
                meilleur, score = (affiche, adresse), ratio
        # un nom court proche peut être un prénom (« Amélie » / Ameli) : il faut alors presque le même nom
        if score >= (0.95 if len(colle) <= 6 else 0.86):
            return meilleur
    return None


def _commande_site(t):
    """« va sur le site de la CAF », « ouvre le site Amazon » : le site, dans le navigateur."""
    m = re.match(r"^\W*(?:jarvis\W+)?(?:va|vas|aller|allez) sur (?:le site (?:de |d'|du |des )?|la page (?:de |d')?)?(.+)$|"
                 r"^\W*(?:jarvis\W+)?(?:ouvre|ouvres|ouvrir|affiche) (?:le site|la page)(?: internet| web)? (?:de |d'|du |des )?(.+)$", t)
    if not m:
        return None
    nom = (m.group(1) or m.group(2) or "").strip(" .!?")
    if not nom:
        return None
    if re.fullmatch(r"pour (?:pouvoir )?(?:t[ée]l[ée]charger|installer)(?: (?:le programme|le logiciel|l'application|ça|ca))?", nom):
        return "De quel logiciel s’agit-il ? Donne-moi son nom pour que je puisse chercher son site officiel."
    # 2.17 (objectifs 1/11) : le nom du service au milieu d'une description (« va sur la plateforme de streaming musical
    # Deezer », « va sur le site officiel de la CAF », « ouvre la page d'accueil de YouTube ») : avant, rien ou une
    # recherche Google « site d'officiel de la caf ». Un seul site connu cité : on l'ouvre ; plusieurs : rien de deviné.
    connu = _site_connu(nom) or (_site_cite(nom) if len(nom.split()) <= 10 else None)
    if connu:
        jarvis_web.ouvrir_devant(connu[1])
        return f"J'ouvre le site {_de(connu[0])}."
    if len(nom.split()) > 5:
        return None
    jarvis_web.ouvrir_devant("https://www.google.com/search?q=" + urllib.parse.quote(nom + " site officiel"))
    return f"Je cherche le site {_de(nom)} sur Google."


def _site_cite(nom):
    """Le site connu cité dans une description, s'il n'y en a qu'un (« la plateforme de streaming musical Deezer »)."""
    trouves = {}
    for motif, affiche, adresse in SITES_CONNUS:
        if motif in (r"google", r"google maps|maps"):         # « Google » est aussi un verbe et un mot de tous les jours
            continue
        m = re.search(r"(?<![\w'])(?:" + motif + r")(?![\w])", nom)
        if m:
            # « la page Facebook DE LA MAIRIE » : une page précise du site, pas son accueil (cherchée, pas devinée)
            if _motif_fixe(r"\s+(?:de|du|des|d')\b").match(nom[m.end():]):
                return None
            trouves[affiche] = (affiche, adresse)
    return next(iter(trouves.values())) if len(trouves) == 1 else None


def _dossier_bureau():
    try:
        tampon = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, tampon) == 0 and tampon.value:
            return tampon.value
    except Exception:
        pass
    return os.path.join(DOSSIER_PERSO, "Desktop")


def _apparier(demande, liste):
    """2.23 : le choix d'_apparier_brut, seulement si le nom trouvé peut vraiment être celui demandé (jarvis_noms_logiciels)."""
    import jarvis_noms_logiciels as noms
    mots = noms.par_les_mots(demande, liste) if liste else []
    if len(mots) == 1:
        return liste[mots[0]]
    choix = _apparier_brut(demande, liste)
    return choix if choix and noms.convient(demande, choix if isinstance(choix, str) else choix[0]) else None


def _apparier_brut(demande, liste):
    """Retrouve une application d'après un nom mal entendu, sans jamais deviner entre deux candidats.
    liste : nom simplifié -> (nom affiché, chemin). Essaie dans l'ordre :
      1. les lettres séparées (« opera g x » = « opera gx ») ;
      2. le nom entendu est le début d'un nom (« opera gx » pour « Opera GX Browser »), ou le contient
         (« onglet opera gx ») ;
      3. le premier mot, s'il n'appartient qu'à une seule application (« riot games » pour « Riot Client ») ;
      4. la ressemblance à l'oreille (« right game » pour « riot games »)."""
    compact = demande.replace(" ", "")
    if not liste:
        return None
    # 13/12/2026 (Drive, PC 4b5f3a : « ouvre OBS », « lance obs », « ouvre obs64 » introuvables) : un nom très court
    # (« obs », « vlc », « gog ») ou suivi de 64 / 32 est le PREMIER MOT entier d'une seule application
    # (« OBS Studio (64bit) »). Mot entier seulement : « obs » n'est jamais « Obsidian ».
    court = _motif_fixe(r"(?<=[a-z])(?:64|32)(?:bits?)?$").sub("", compact)
    if 2 <= len(court) <= 3 or court != compact:
        memes = [c for c in liste if re.split(r"[^a-z0-9]+", c.strip())[0] == court]
        if len(memes) == 1:
            return liste[memes[0]]
        if memes:                       # « OBS Studio » et « OBS Studio (64bit) » : le nom le plus court
            memes.sort(key=len)
            if all(m.startswith(memes[0]) for m in memes):
                return liste[memes[0]]
    if len(compact) < 4:
        return None
    noms = {cle: cle.replace(" ", "") for cle in liste}
    egaux = [c for c, n in noms.items() if n == compact]
    if len(egaux) == 1:
        return liste[egaux[0]]
    if len(compact) >= 5:
        debuts = [c for c, n in noms.items() if n.startswith(compact)]
        if len(debuts) == 1:
            return liste[debuts[0]]
        contenus = [c for c, n in noms.items() if len(n) >= 5 and n in compact]
        if contenus:
            contenus.sort(key=lambda c: -len(noms[c]))
            if len(contenus) == 1 or len(noms[contenus[0]]) > len(noms[contenus[1]]):
                return liste[contenus[0]]
    mots = demande.split()
    if 1 <= len(mots) <= 3 and len(mots[0]) >= 4:
        memes = [c for c in liste if c.split() and c.split()[0] == mots[0]]
        if len(memes) == 1:
            return liste[memes[0]]
    if len(compact) >= 5:
        return jarvis_fenetres.meilleur(demande, [(liste[c], [c]) for c in liste], seuil=0.8, ecart=0.1)
    return None


_verrou_store = threading.Lock()


def _navigateurs_a_fermer():
    """Les navigateurs ouverts, celui de Windows en premier : [(programme.exe, nom prononcé)]."""
    try:
        import psutil
        ouverts = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
    except Exception:
        ouverts = set()
    defaut = jarvis_web.navigateur_par_defaut()["programme"]
    ordre = [defaut] + [p for p in jarvis_web.NAVIGATEURS if p != defaut]
    return [(p + ".exe", jarvis_web.nom_navigateur(p)) for p in ordre if p + ".exe" in ouverts]


def _fermer_une_fenetre(suite, motif, programme, nom):
    """Limiter la portée à une seule fenêtre identifiée par son programme, jamais par son titre."""
    prefixe = {"chrome.exe": "google ", "msedge.exe": "microsoft ", "firefox.exe": "mozilla "}.get(programme)
    if prefixe:
        motif = rf"(?:{prefixe})?(?:{motif})"
    if programme == NAVIGATEUR or not re.fullmatch(
            rf"(?:moi )?(?:(?:la|ma|une|cette) )?fen[eê]tre "
            rf"(?:(?:de |du |de la |de l'|d'))?(?:{motif})"
            r"(?: (?:stp|s'il te plait|s'il te plaît))?", suite.strip(" .!?,-")):
        return "Je n'ai pas pu identifier précisément la fenêtre. Aucune fermeture demandée."
    cible = os.path.splitext(programme)[0].casefold()
    try:
        choix = [h for h, _, exe in jarvis_fenetres.fenetres() if exe and exe.casefold() == cible]
        if not choix:
            return f"Je ne vois aucune fenêtre de {nom}."
        if len(choix) != 1:
            return f"Plusieurs fenêtres de {nom} sont ouvertes. Place celle à fermer au premier plan puis dis « ferme cette fenêtre »."
        h = choix[0]
        if (jarvis_fenetres._programme(h) or "").casefold() != cible:
            return "La fenêtre a changé. Je ne demande pas sa fermeture."
        if not jarvis_fenetres.user32.PostMessageW(h, 0x0010, 0, 0):
            return "Je n'ai pas pu demander la fermeture de cette fenêtre."
        return jarvis_fenetres.verifier_action(jarvis_fenetres.fermer, h, "la fenêtre", f"La fenêtre de {nom} est fermée.")
    except Exception:
        return "Je ne peux pas confirmer la fermeture de cette fenêtre."


def _commande_fermer(t):
    m = _motif_fixe(r"\b(ferme|fermer|fermes|quitte|quitter)\b(.*)").search(t)
    if not m:
        return None
    import jarvis_noms_logiciels
    nu = jarvis_noms_logiciels.nom_seul(m.group(2))
    for motif, programme, nom in A_FERMER:
        if re.search(rf"\b(?:{motif})\b", m.group(2)):
            # 2.23 (n° 372) : « ferme Google Earth » fermait le navigateur
            en_plus = [x for x in jarvis_noms_logiciels._mots(re.sub(rf"\b(?:{motif})\b", " ", nu)) if x not in jarvis_noms_logiciels.VAGUES]
            if en_plus and (re.match(r"google (?!chrome\b)\w", nu) or jarvis_fenetres.trouver_logiciel(nu)):
                continue
            if _motif_fixe(r"\bfen[eê]tres?\b").search(m.group(2)):
                return _fermer_une_fenetre(m.group(2), motif, programme, nom)
            if programme == NAVIGATEUR:
                ouverts = _navigateurs_a_fermer()
                if not ouverts:
                    return "Je ne vois aucun navigateur ouvert."
                programme, nom = ouverts[0]
            # Fermeture normale (sans forcer) : l'application peut proposer d'enregistrer
            resultat = subprocess.run(["taskkill", "/IM", programme], capture_output=True,
                                      creationflags=SANS_FENETRE)
            if programme in ("CalculatorApp.exe", "SystemSettings.exe"):      # 2.23 (n° 4) : Windows les garde parfois ouvertes
                titre = {"CalculatorApp.exe": r"calculatrice|calculator", "SystemSettings.exe": r"param[èe]tres|settings"}[programme]
                encore = lambda: next((h for h, x, p in jarvis_fenetres.fenetres() if (p or "").lower() in ("applicationframehost", programme[:-4].lower())
                                       and re.fullmatch(titre, x.strip(), re.I)), None)
                if encore() and jarvis_fenetres._constate(lambda: not encore()) is not True:
                    jarvis_fenetres.fermer(encore())
                    if jarvis_fenetres._constate(lambda: not encore()) is not True:
                        subprocess.run(["taskkill", "/F", "/IM", programme], capture_output=True, creationflags=SANS_FENETRE)
                    if jarvis_fenetres._constate(lambda: not encore()) is not True:
                        return f"Je l'ai demandé, mais {nom} est toujours à l'écran."
                    return f"Je ferme {nom}."
            if resultat.returncode and programme == "SystemSettings.exe" and re.search(r"r[ée]glages?", m.group(2)):
                return "Mes réglages ne sont pas ouverts, ceux de Windows non plus."
            return f"Je ferme {nom}." if resultat.returncode == 0 else f"Je ne vois pas {nom} parmi les applications ouvertes."
    return None


def _commande_capture(t):
    # 2.17 (après le corpus C) : « fais une capture de la fenêtre » ne faisait rien : Jarvis capture tout l'écran et le dit
    # (il ne sait pas encore isoler une seule fenêtre de façon sûre : la fenêtre devant peut être la sienne).
    une_fenetre = bool(_motif_fixe(r"\b(?:capture|copie)\w* (?:de )?(?:la |cette |ma )?fen[eê]tre\b").search(t))
    if not une_fenetre and not re.search(r"capture (d'|de l'|l'|de mon |de )?[ée]cran|copie d'[ée]cran|screenshot|"
                                         r"photo (?:de |d')(?:l'|mon |ton )?[ée]cran|"
                                         # 2.17 (corpus D) : « photographie mon écran », « fais une capture » (seule)
                                         r"photographie (?:l'|mon |ton )?[ée]cran|"
                                         r"^\W*(?:jarvis\W+)?(?:fais|prends)(?:-moi| moi)? une capture\W*$", t):
        return None
    dossier = os.path.join(DOSSIER_PERSO, "Pictures", "Jarvis")
    os.makedirs(dossier, exist_ok=True)
    fichier = os.path.join(dossier, time.strftime("capture_%Y-%m-%d_%Hh%Mm%S.png"))
    script = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
              "Add-Type 'using System.Runtime.InteropServices;public class JV{"
              "[DllImport(\"user32.dll\")]public static extern bool SetProcessDPIAware();}'; "
              "[JV]::SetProcessDPIAware() | Out-Null; "
              "$e=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
              "$b=New-Object System.Drawing.Bitmap $e.Width,$e.Height; "
              "$g=[System.Drawing.Graphics]::FromImage($b); "
              "$g.CopyFromScreen($e.Left,$e.Top,0,0,$b.Size); $b.Save($env:JARVIS_CAPTURE)")
    env = os.environ.copy()
    env["JARVIS_CAPTURE"] = fichier
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                   env=env, creationflags=SANS_FENETRE, timeout=20)
    if os.path.exists(fichier):
        if une_fenetre:
            return ("Je ne sais pas encore capturer une seule fenêtre : j'ai capturé tout l'écran. "
                    "La capture est dans tes images, dossier Jarvis.")
        return "Capture enregistrée dans tes images, dossier Jarvis."
    return "Je n'ai pas réussi à faire la capture."


def _executer_alimentation(action):
    if callable(action):                 # une action préparée ailleurs (« ferme tout »)
        return action()
    if action == "maj":
        return jarvis_maj.installer()
    if action == "effacer_memoire":
        if not jarvis_memoire.tout_effacer():
            return "Je n\'ai pas réussi à vider ma mémoire : le fichier n\'a pas pu être mis à jour."
        return "C\'est fait, ma mémoire est vide."
    if action == "bonne_nuit":
        programmes = [p for _, p, _ in A_FERMER if p != NAVIGATEUR] + [p for p, _ in _navigateurs_a_fermer()]
        for programme in dict.fromkeys(programmes):
            subprocess.run(["taskkill", "/IM", programme], capture_output=True, creationflags=SANS_FENETRE)
        minuteur = threading.Timer(8, lambda: ctypes.windll.powrprof.SetSuspendState(0, 0, 0))
        minuteur.daemon = True
        minuteur.start()
        return f"Bonne nuit{jarvis_config.SALUT}. Je ferme tes applications et je mets l'ordinateur en veille."
    if action == "eteindre":
        subprocess.run(["shutdown", "/s", "/t", str(DELAI_EXTINCTION)], creationflags=SANS_FENETRE)
        return (f"L'ordinateur s'éteindra dans {DELAI_EXTINCTION} secondes. "
                "Dis Jarvis, annule l'extinction, pour l'arrêter.")
    if action == "redemarrer":
        subprocess.run(["shutdown", "/r", "/t", str(DELAI_EXTINCTION)], creationflags=SANS_FENETRE)
        return (f"L'ordinateur redémarrera dans {DELAI_EXTINCTION} secondes. "
                "Dis Jarvis, annule l'extinction, pour l'arrêter.")
    minuteur = threading.Timer(4, lambda: ctypes.windll.powrprof.SetSuspendState(0, 0, 0))
    minuteur.daemon = True
    minuteur.start()
    return "Je mets l'ordinateur en veille."


# Un « oui » franc seulement : « oui », « oui vas-y », « ok éteins »... mais pas « oui mais attends », « oui, non »,
# ni une question. Les actions confirmées (éteindre, envoyer un mail, tout fermer...) ne se rattrapent pas.
_OUI_DEBUT = re.compile(r"\W*(?:jarvis\W+)?(oui|ouais|confirme|je confirme|vas-y|d'accord|ok)\b")


_OUI_DOUTE = re.compile(r"\b(?:non|pas|mais|attends?|attendez|stop|annule|jamais|plut[oô]t|finalement|peut[- ]être|sauf|"
                        r"euh|je (?:ne )?sais|hésite|minute|seconde|quoi|pourquoi|comment)\b|\?")


def _oui_franc(t):
    return bool(_OUI_DEBUT.match(t)) and not _OUI_DOUTE.search(t)


class _INFO_CORBEILLE(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("i64Size", ctypes.c_int64), ("i64NumItems", ctypes.c_int64)]


def _vider_corbeille():
    # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND : la question a déjà été posée par Jarvis
    resultat = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
    return "La corbeille est vidée." if resultat in (0, -2147418113) else "Windows n'a pas réussi à vider la corbeille."


def _commande_mode_avion(t):
    if not _motif_fixe(r"\b(?:active|activer|désactive|desactive|mets|mettre|enlève|enleve|retire|coupe|allume|passe|ouvre|ouvrir)\b.*\bmode avion\b").search(t):
        return None
    os.startfile("ms-settings:network-airplanemode")
    return ("Windows ne laisse pas une application changer le mode avion : je t'ouvre son réglage, "
            "il suffit de cliquer sur l'interrupteur.")


def _commande_chercher_fichier(t):
    m = re.search(r"\b(?:cherche|trouve|recherche|retrouve)\b.*?\b(?:fichiers?|documents?|photos?|images?|vidéos?)\b"
                  r"\s+(?:qui s'appelle |qui s'appellent |nommée? |appelée? |intitulée? |de |du |des |d'|sur |avec )?(.+)$", t)
    if not m:
        return None
    termes = [x for x in _sans_accents(m.group(1)).split()
              if x not in ("le", "la", "les", "l", "un", "une", "mon", "ma", "mes", "de", "du", "des", "d")]
    if not termes:
        return None
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        return refus
    trouves, limite = [], time.time() + 5
    for nom in ("Documents", "Desktop", "Downloads", "Pictures", "Videos", "Music"):
        for dossier, sous, fichiers in os.walk(os.path.join(DOSSIER_PERSO, nom)):
            sous[:] = [d for d in sous if not d.startswith(".")]
            for fichier in fichiers:
                simple = _sans_accents(fichier)
                if all(terme in simple for terme in termes):
                    chemin = os.path.join(dossier, fichier)
                    try:
                        trouves.append((os.path.getmtime(chemin), chemin))
                    except OSError:
                        pass
            if time.time() > limite or len(trouves) >= 300:
                break
    recherche = " ".join(termes)
    if not trouves:
        return f"Je n'ai trouvé aucun fichier contenant {recherche} dans tes dossiers personnels."
    trouves.sort(reverse=True)
    chemin = trouves[0][1]
    subprocess.Popen(["explorer", "/select,", chemin])
    nombre = len(trouves)
    nom = os.path.splitext(os.path.basename(chemin))[0]
    debut = "J'ai trouvé un fichier" if nombre == 1 else f"J'ai trouvé {nombre} fichiers"
    intro = "Il s'appelle" if nombre == 1 else "Le plus récent est"
    return f"{debut} contenant {recherche}. {intro} {nom}, je te le montre dans l'explorateur."


class _CLAVIER(ctypes.Structure):
    _fields_ = [("touche", ctypes.c_ushort), ("code", ctypes.c_ushort), ("drapeaux", ctypes.c_ulong),
                ("temps", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class _SOURIS(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("donnees", ctypes.c_ulong),
                ("drapeaux", ctypes.c_ulong), ("temps", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class _UNION(ctypes.Union):
    _fields_ = [("clavier", _CLAVIER), ("souris", _SOURIS)]


class _ENTREE(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _UNION)]


PAUSE_FRAPPE = 0.02     # secondes entre deux caractères tapés (10 ms suffisent au Bloc-notes : marge pour un PC occupé)


def taper(texte, pause=None):
    """Tape un texte dans la fenêtre active, caractère par caractère (accents compris).
    Une courte pause sépare chaque caractère : envoyés tous d'un coup, le Bloc-notes de Windows 11 n'en
    gardait que les 7 ou 8 premiers, puis répétait le dernier (« Bonjour Jarvis » devenait « Bonjour ssssss »)."""
    pause = PAUSE_FRAPPE if pause is None else pause
    code = texte.encode("utf-16-le")
    unites = [int.from_bytes(code[i:i + 2], "little") for i in range(0, len(code), 2)]
    envoyes = 0
    for unite in unites:
        entrees = (_ENTREE * 2)()
        for j, drapeaux in enumerate((0x0004, 0x0004 | 0x0002)):       # appui, puis relâchement
            entrees[j].type = 1
            entrees[j].u.clavier = _CLAVIER(0, unite, drapeaux, 0, 0)
        envoyes += ctypes.windll.user32.SendInput(2, entrees, ctypes.sizeof(_ENTREE))
        if pause:
            time.sleep(pause)
    return envoyes


_MOTS_MUSIQUE = r"\b(musiques?|chansons?|morceaux?|titre|clip|vidéos?|video|youtube|album|playlist|génériques?|generiques?)\b"


_PAS_UN_TITRE = (r"\b(applications?|applis?|fenêtres?|écran|ecran|ordinateur|ordi|pc|programmes?|logiciels?|dossiers?|"
                 r"fichiers?|onglets?|page|site|navigateur|chrome|bureau|souris|clavier|micro|mode|plein|grande?s?|"
                 r"petite?s?|taille|premier plan|côté|gauche|droite|jour|heure|réveil|rappel|alarme|minuteur|"
                 r"mémoire|note|notes|veille|pause|son|volume|luminosité|wifi|bluetooth|réacteur|reacteur)\b")


def _commande_etat_pc(t):
    if not re.search(_ETAT_PC, t):
        return None
    import jarvis_systeme
    return jarvis_systeme.rapport()


# Mots de politesse et tournures qui entourent une demande sans rien y changer : « ouvre Chrome s'il te plaît »,
# « tu peux ouvrir Chrome pour moi », « lance Spotify sur mon PC »... Jarvis les retire avant de chercher la commande.
_POLI_FIN = re.compile(r"(?:[\s,]+(?:s'il (?:te|vous) pla[iî]t|stp|svp|pour moi|merci(?: beaucoup| d'avance)?|"
                       r"si tu peux|si possible))+$")       # (pas « vite » ni « rapidement » : « parle plus vite »)


_POLI_DEBUT = re.compile(r"^(\W*(?:jarvis\W+)?)(?:(?:s'il (?:te|vous) pla[iî]t|stp|svp|euh|alors),?\s+)+(?=\S)")


_INFINITIFS = {"ouvrir": "ouvre", "lancer": "lance", "fermer": "ferme", "quitter": "quitte", "mettre": "mets",
               "chercher": "cherche", "rechercher": "recherche", "monter": "monte", "baisser": "baisse",
               "couper": "coupe", "éteindre": "éteins", "redémarrer": "redémarre", "démarrer": "démarre",
               "afficher": "affiche", "augmenter": "augmente", "diminuer": "diminue", "activer": "active",
               "désactiver": "désactive", "allumer": "allume", "verrouiller": "verrouille"}


_DEMANDE_POLIE = re.compile(r"^(\W*(?:jarvis\W+)?)(?:est[- ]ce que )?(?:tu peux|tu pourrais|peux[- ]tu|pourrais[- ]tu|"
                            r"tu veux bien|veux[- ]tu|vous pouvez|pouvez[- ]vous|vous pourriez|pourriez[- ]vous|"
                            r"j'aimerais|je voudrais|je veux) (?:m'|me |nous )?(" + "|".join(_INFINITIFS) + r")\b")


# 2.14 point 4 : « j'aimerais bien écouter de la musique » = « mets de la musique » (seulement pour de la musique, de la
# radio, un podcast... : « je voudrais écouter ma messagerie » reste une autre demande)
_ECOUTER_MUSIQUE = re.compile(r"^(\W*(?:jarvis\W+)?)(?:j'aimerais|je voudrais|je veux|j'ai envie d'|je souhaite|on pourrait)"
                              r"(?: bien)? (?:m'|me |nous )?(?:écouter|ecouter|entendre) ((?:de la |du |des |un |une |le |la |les )?"
                              r"(?:musique|chanson|radio|podcast|morceau|titre|playlist).*)$", re.I)


_SUR_LE_PC = re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|ouvres|lance|démarre|ferme|fermes|quitte)\b.+?)\s+(?:sur|dans) "
                        r"(?:mon |le |l'|cet |ce )(?:pc|ordinateur|ordi)$")


_SUBJONCTIFS = {"mettes": "mets", "ouvres": "ouvre", "lances": "lance", "fermes": "ferme", "baisses": "baisse",
                "montes": "monte", "coupes": "coupe", "éteignes": "éteins", "allumes": "allume", "cherches": "cherche",
                "joues": "joue", "actives": "active", "désactives": "désactive", "augmentes": "augmente",
                "diminues": "diminue", "remettes": "remets", "redémarres": "redémarre", "affiches": "affiche"}


_QUE_TU = re.compile(r"^(\W*(?:jarvis\W+)?)(?:j'aimerais|je voudrais|je veux|tu veux bien|est-ce que tu veux bien|peux-tu faire en sorte) "
                     r"que tu (" + "|".join(_SUBJONCTIFS) + r")\b")


# Les ordres au « vous » (« ouvrez Firefox », « baissez le son ») : ramenés au « tu », que les commandes connaissent
_VOUS = {"ouvrez": "ouvre", "lancez": "lance", "fermez": "ferme", "quittez": "quitte", "mettez": "mets",
         "montez": "monte", "baissez": "baisse", "coupez": "coupe", "éteignez": "éteins", "allumez": "allume",
         "cherchez": "cherche", "recherchez": "recherche", "démarrez": "démarre", "affichez": "affiche",
         "jouez": "joue", "activez": "active", "désactivez": "désactive", "augmentez": "augmente",
         "diminuez": "diminue", "remettez": "remets", "redémarrez": "redémarre", "réduisez": "réduis",
         "agrandissez": "agrandis", "passez": "passe", "lisez": "lis", "notez": "note", "ajoutez": "ajoute",
         "supprimez": "supprime", "annulez": "annule", "verrouillez": "verrouille", "videz": "vide",
         "rappelez-moi": "rappelle-moi", "dites-moi": "dis-moi", "donnez-moi": "donne-moi", "réveillez-moi": "réveille-moi",
         "parlez": "parle", "arrêtez": "arrête", "taisez-vous": "tais-toi", "mettez-vous": "mets-toi"}


_VOUS_RE = re.compile(r"^(\W*(?:jarvis\W+)?)(" + "|".join(sorted(map(re.escape, _VOUS), key=len, reverse=True)) + r")(?![\w-])")


# Les ordres au « nous » (« ouvrons le gestionnaire de tâches », « lançons Spotify ») : ramenés au « tu » (05/12/2026)
_NOUS = {"ouvrons": "ouvre", "lançons": "lance", "lancons": "lance", "fermons": "ferme", "quittons": "quitte",
         "mettons": "mets", "allumons": "allume", "éteignons": "éteins", "eteignons": "éteins", "baissons": "baisse",
         "montons": "monte", "coupons": "coupe", "cherchons": "cherche", "affichons": "affiche", "jouons": "joue",
         "passons": "passe", "redémarrons": "redémarre", "redemarrons": "redémarre", "démarrons": "démarre",
         "demarrons": "démarre", "activons": "active", "désactivons": "désactive", "desactivons": "désactive"}


_NOUS_RE = re.compile(r"^(\W*(?:jarvis\W+)?)(" + "|".join(sorted(map(re.escape, _NOUS), key=len, reverse=True)) + r")(?![\w-])")


# « ouvre, le gestionnaire » : la virgule entendue juste après le verbe ne change rien
_VERBE_VIRGULE = re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|lance|ferme|quitte|mets|allume|éteins|démarre|affiche|joue))\s*,\s*")


_VERBE_MOI = re.compile(r"\b(ouvre|lance|mets|joue|passe|affiche|monte|baisse|cherche|trouve|ferme)-moi\b")


def _sans_remplissage(t):
    """La demande sans ses mots de politesse ; inchangée si, sans eux, il ne resterait rien."""
    court = _POLI_FIN.sub("", t).strip(" ,.!?")
    court = _QUE_TU.sub(lambda m: m.group(1) + _SUBJONCTIFS[m.group(2)], court)
    court = _VOUS_RE.sub(lambda m: m.group(1) + _VOUS[m.group(2)], court)    # « ouvrez Firefox » -> « ouvre Firefox »
    court = _NOUS_RE.sub(lambda m: m.group(1) + _NOUS[m.group(2)], court)    # « ouvrons Firefox » -> « ouvre Firefox »
    court = _VERBE_VIRGULE.sub(r"\1 ", court)                               # « ouvre, Firefox » -> « ouvre Firefox »
    # mal entendus : « offrir Spotify » (ouvrir), « quel fait-il » (quel temps fait-il), « metteur à jour » (mets-toi à jour)
    court = _motif_fixe(r"^(\W*(?:jarvis\W+)?)(?:offrir|offre|offres|offrez)\s+(?=(?:l'application |le logiciel )?[\w'.-]+(?:\s+[\w'.-]+)?\W*$)").sub(                  r"\1ouvre ", court)
    court = _motif_fixe(r"^(\W*(?:jarvis\W+)?)quel fait[- ]?t[- ]?il\b").sub(r"\1quel temps fait-il", court)
    # « lors / lorses l'application Instagram » = « lance… » (jamais « lors de… », « lorsque… ») ; « los » seulement devant « l'application »
    court = _motif_fixe(r"^(\W*(?:jarvis\W+)?)(?:lors|lorses|lorsse|lorce)\s+(?!de\b|du\b|des\b|d'|qu)").sub(r"\1lance ", court)
    court = _motif_fixe(r"^(\W*(?:jarvis\W+)?)los\s+(?=l'appli|le jeu\b|le logiciel\b|le programme\b)").sub(r"\1lance ", court)
    court = _motif_fixe(r"^(\W*(?:jarvis\W+)?)(?:metteur|mettant|mets-toi|mets toi|met toi|mettre) (?:à|a) jour\W*$").sub(r"\1mets-toi à jour", court)
    court = _VERBE_MOI.sub(r"\1", court)                 # « lance-moi YouTube » -> « lance YouTube »
    court = _POLI_DEBUT.sub(r"\1", court)
    court = _DEMANDE_POLIE.sub(lambda m: m.group(1) + _INFINITIFS[m.group(2)], court)
    court = _ECOUTER_MUSIQUE.sub(lambda m: m.group(1) + "mets " + m.group(2), court)
    court = _SUR_LE_PC.sub(r"\1", court)
    return court if court.strip(" ,.!?") else t


_REACTEUR_ENTENDU = re.compile(r"\b(?:racteur|rappeur|raptor|rapteur|rateur|raqueteur|r\u00e9ateur|reateur|rack ?teur)s?\b")


_ORANGE_ENTENDU = re.compile(r"\b(?:orages?|range|oranges|ouange)\b")


def _reacteur_entendu(t):
    """« mets le racteur en range », « pour la couleur du raptor, je veux orage » : le réacteur et la couleur orange, mal entendus
    (1.80, vu chez une utilisatrice : la météo « aucun orage », ou un tracteur lancé à la place). Seulement quand la phrase parle
    clairement du réacteur ou de sa couleur ; ailleurs, « orage » reste la météo."""
    mal_entendu = _REACTEUR_ENTENDU.search(t)
    parle_couleur = _motif_fixe(r"\bcouleur\b").search(t) and _motif_fixe(r"\b(?:je veux|je voudrais|mets|met|mettes|passe|change)\b").search(t)
    if not (mal_entendu or _motif_fixe(r"\br\u00e9acteur\b").search(t) or parle_couleur):
        return t
    if mal_entendu and _motif_fixe(r"\b(?:en|un|au|couleur|passe|change)\b").search(t):
        t = _REACTEUR_ENTENDU.sub("r\u00e9acteur", t)
    return _ORANGE_ENTENDU.sub("orange", t)


# 2.17 (objectif 11, audit plateformes) : « nette flix », « netflics », « dee zer »... mal découpés ou mal entendus ne
# correspondaient ni à la recherche Netflix ni à celle de Deezer : la demande tombait sur YouTube. Les noms sont rétablis
# AVANT tout aiguillage (les services vidéo et audio, les sites, les applications). Variantes sans équivalent en français
# courant, ou seulement après « ouvre / lance / sur / dans / avec / via » (jamais « diseur » ni « net » seuls).
_NETFLIX_ENTENDU = re.compile(r"\b(?:net(?:te)?[ -]fli(?:x|ks|cs|cx)e?|nett?e?fli(?:x|ks|cs|cx|que)e?|n[ée]tfli(?:x|ks|cs)e?|nat[ -]?flix)\b")
_DEEZER_ENTENDU = re.compile(
    r"(?<![\w-])(?:de+[ -]?ze(?:r|ur|re)|di+[ -]?ze(?:r|ur|re)|dizzer|deezeur|dizeur|dizer)(?![\w-])")
_DEEZER_APRES_VERBE = re.compile(
    r"\b((?:ouvre|ouvrir|lance|lancer|d[ée]marre|sur|dans|avec|via|vers|application|appli|site|de)\s+(?:l'application |l'appli |le site (?:de )?)?)"
    r"(?:d[' ]?h?i+ze(?:ur|r|re)|di[ -]?z[eè]re?|dee?[ -]?z[eè]r?)(?![\w-])")


def _plateformes_entendues(t):
    """« ouvre nette flix » -> « ouvre netflix » ; « mets Stromae sur dee zer » -> « ... sur deezer »."""
    if not t or not re.match(
            r"^(?:jarvis[ ,]+)?(?:(?:tu peux|peux-tu|pourrais-tu|vous pouvez|pouvez-vous) )?"
            r"(?:ouvre|ouvrir|lance[rz]?|d[ée]marre[rz]?|mets?|mettre|joue[rz]?|passe[rz]?|"
            r"regarde[rz]?|cherche[rz]?|recherche[rz]?|va|sur|dans|avec)\b", t):
        return t
    t = _NETFLIX_ENTENDU.sub("netflix", t)
    t = _DEEZER_ENTENDU.sub("deezer", t)
    return _DEEZER_APRES_VERBE.sub(r"\1deezer", t)


_PROPRES = {}      # Jarvis 2 : _propre est demandé ~6 fois par phrase avec le même texte : calculé une fois


def _propre(brut):
    personnelles = tuple(jarvis_corrections._lire())          # les corrections apprises font partie de la clé
    cle = (brut, jarvis_corrections.ACTIVE, personnelles)
    if cle in _PROPRES:
        return _PROPRES[cle]
    if len(_PROPRES) > 500:
        _PROPRES.clear()
    _PROPRES[cle] = t = _propre_calcul(brut)
    return t


def _propre_calcul(brut):
    t = brut.lower().replace("’", "'").strip(" .!?")
    t = _reacteur_entendu(t)
    t = _sans_remplissage(t)
    # « désactive » est souvent entendu « des actives » (« des actives le Bluetooth ») : sans ça, Jarvis
    # ferait l'inverse de la demande
    t = _motif_fixe(r"\b(?:des|dés|d'est) ?actives? (?=(?:le|la|les|l'|mon|ma|mes)\b)").sub("désactive ", t)
    # « mets » est presque toujours entendu « mais » en début de demande (« mais la fenêtre en plein
    # écran », « mais un rappel à 14 h ») : on le rétablit, sauf devant « oui », « non »...
    t = _motif_fixe(r"^(\W*(?:jarvis\W+)?)(?:mais|m'est)\s+(?!oui\b|non\b|si\b|pourquoi\b|comment\b|qu|je\b|tu\b|il\b|c')").sub(              r"\1mets ", t)
    t = jarvis_corrections.corriger(t)            # erreurs habituelles de la reconnaissance vocale
    t = _plateformes_entendues(t)                  # « nette flix », « dee zer » -> « netflix », « deezer » (audit plateformes 2.17)
    t = jarvis_comprendre.normaliser(t)            # « un plus un ça fait quoi », « ouvre une YouTube », « éteint toi »...
    try:
        t = __import__("jarvis_demandes175").normaliser(t)   # 1.75 : « combien fond », « qui s'appelle », « mourir »...
    except Exception as erreur:
        print("Normalisation (1.75) :", erreur)
    try:
        t = __import__("jarvis_demandes1412").normaliser(t)  # 14/12/2026 : « olama », « epi game », « mes pauses la vidéo »
    except Exception as erreur:
        print("Normalisation (14/12) :", erreur)
    try:
        t = __import__("jarvis_demandes2212").normaliser(t)  # 2.20 : « manque le volume », « ferme complètement Discord »…
    except Exception as erreur:
        print("Normalisation (22/12) :", erreur)
    return t


_ACTIONS = (r"(?:ouvre|ouvres|ferme|fermes|lance|quitte|mets|cherche|recherche|trouve|monte|baisse|coupe|"
            r"éteins|redémarre|démarre|joue|affiche|envoie|écris|crée|supprime|télécharge)")


_DEUX_DEMANDES = re.compile(r"\b" + _ACTIONS + r"\b.*\b(?:et|puis|ensuite|par la suite|après)\b.*\b" + _ACTIONS + r"\b")


_TEXTE_LIBRE = re.compile(r"^\W*(?:jarvis\W+)?(?:dicte|dictée|écris|tape|note|retiens|retient|souviens-toi|"
                          r"rappelle-moi|rappelle-toi|n'oublie pas|mémorise)\b")


def deux_demandes(t):
    """Vrai pour une phrase qui contient deux actions (« ferme Imou et ouvre Chrome ») : elle est
    confiée en entier à Claude, sinon Jarvis n'en ferait que la moitié. Les phrases dictées,
    notées ou retenues ne comptent pas : leur texte est libre."""
    return bool(_DEUX_DEMANDES.search(t)) and not _TEXTE_LIBRE.match(t)


# Réponses très courtes : Whisper les comprend mal (« oui » devient « Où est-il ? »),
# alors que la première écoute (Vosk) les reconnaît bien. On garde donc sa version.
MOTS_COURTS = {"oui", "ouais", "non", "si", "ok", "d'accord", "quoi", "comment", "pardon", "vas-y", "oui vas-y",
               "exactement", "voilà", "bien sûr", "pas du tout", "c'est ça", "annule", "continue", "peut-être",
               "oui merci", "non merci", "oui s'il te plaît", "non c'est bon", "oui c'est ça", "non pas du tout",
               "pause", "lecture", "reprends", "suivant", "précédent"}


def mot_court(texte):
    """Vrai pour une demande d'un seul mot qui est pourtant un vrai ordre (« oui », « copie », « remonte »...)."""
    t = _propre(texte).strip(" ,;:")
    if len(t.split()) >= 2 and t != texte.lower().strip(" ,;:.!?"):
        return True                               # « Lisa » corrigé en « lis ça » : une vraie commande
    if t in MOTS_COURTS or jarvis_pratique.rapide(t) or jarvis_web.rapide(t):
        return True
    try:                                           # « orange. », « musique. » : vus sur le Drive le 01/12/2026 (1.85)
        return __import__("jarvis_demandes185").reecrire(t) is not None
    except Exception:
        return False


# Sur un PC lent, Whisper coûte environ 7 s par phrase (mesuré sur un petit portable), et Vosk comprenait mieux que
# lui ces commandes-là : « mets-toi à jour », « ma ville est Toulouse », « tu peux me tutoyer », « une voix d'homme »
_COMMANDES_LEGER = re.compile(
    r"\b(?:(?:mets|met|mette|mettes|metz|mettez)[- ]+(?:toi|toit|tois)\s+[àa]\s+jour|mettons(?:[- ]nous)?\s+[àa]\s+jour|mise à jour|ma ville est|j'habite à|tutoie|tutoyer|vouvoie|vouvoyer|"
    r"voix d'?\s?homme|voix de femme|change de voix|parle plus (?:vite|lentement|fort|doucement)|"
    r"monte le son|baisse le son|coupe le son|remets le son|volume|mode nuit|mode enfant|"
    r"quelle heure|quel jour|quelle date|météo|quel temps|minuteur|compte à rebours|rappelle[- ]moi|"
    r"stop|arrête|pause|reprends|suivante?|précédente?|ouvre les réglages|ferme les réglages|"
    r"où j'en étais|rouvre mes onglets|(?:ouvre|ferme) (?:le navigateur|internet|chrome|edge|firefox|brave|opera)|"
    r"qu'est[- ]ce qui (?:se )?(?:joue|passe)|c'est quoi cette (?:musique|chanson)|"
    r"relie (?:mes mails|ma bo[iî]te mail|mon agenda)|coupe (?:le|ton) micro|"
    r"signale un probl[eè]me)\b")


def _fenetre_claire(t, seuil):
    """Vrai si la demande vise la fenêtre active (aucun nom donné) ou une fenêtre ouverte reconnue."""
    try:
        hwnd, nom = jarvis_fenetres._cible(t, seuil)
        return hwnd is not None
    except Exception:
        return False


_MICRO_COUPER = re.compile(r"^(?:coupe|couper|coupez|éteins|eteins|éteint|eteint|éteindre|éteignez|ferme|fermer|désactive|"
                           r"desactive|désactiver|mets en pause|mets en muet|mute|arrête|arrete|stoppe|stop)"
                           r"(?: le| ton| mon| la| ta)? (?:micro(?:phone)?|écoute)\b"
                           r"|^(?:arrête|arrete) (?:d'|de m')[ée]couter\b|^(?:ne m'|n')[ée]coute plus\b"
                           r"|^(?:mets|met|passe|passes)(?: le| ton| mon)? micro(?:phone)? (?:en|sur) (?:muet|silence|sourdine|pause)\b")


# « comment couper le micro ? », « comment je fais pour éteindre ton micro », « comment on rallume le micro »
_MICRO_COMMENT = re.compile(r"^(?:comment|de quelle fa[çc]on|qu'est-ce qu'il faut faire pour|que faut-il faire pour)\s+"
                            r"(?:(?:je |on |tu )?(?:fais|fait|peux|peut|dois|doit) (?:pour )?|faire pour |est-ce qu'on |"
                            r"est-ce que je |je |on )?(?P<verbe>coupe\w*|[ée]tein\w*|d[ée]sactiv\w*|arr[êe]t\w*|"
                            r"mute\w*|rallum\w*|r[ée]activ\w*|r?allum\w*|remet\w*)"
                            r"(?: le| ton| mon| la| ta)? (?:micro(?:phone)?|écoute)\b")


_EXPLICATION_MICRO = ("Pour couper mon micro, dis « Jarvis, coupe le micro », ou fais un clic droit sur mon réacteur, puis "
                      "« Couper le micro » : un petit micro barré s'affiche et je n'écoute plus du tout. Ton micro reste "
                      "disponible pour le reste du PC. Pour me rallumer : clic droit sur le réacteur, puis "
                      "« Rallumer le micro ». Je ne le rallume jamais de moi-même.")
# 2.20 : phrase dite par Jarvis quand il coupe entièrement son micro (texte de TonyNio, 22/12/2026)
RALLUMER_MICRO_COUPE = ("Si tu veux rallumer mon micro, il te faut faire clic droit sur mon réacteur et rallumer le micro. "
                        "Je ne le rallumerai plus de moi-même.")


_MICRO_RALLUMER = re.compile(r"^(?:rallume|allume|réactive|reactive|remets|active)(?: le| ton| mon)? micro\b"
                             r"|^(?:recommence|reprends) (?:à|a) [ée]couter\b|^[ée]coute[- ]moi\W*$")


def _commande_rapports(t):
    """« Signale un problème », « propose une amélioration » : la fenêtre des rapports s'ouvre."""
    try:
        import jarvis_rapports_ui
        return jarvis_rapports_ui.commande(t)
    except Exception as erreur:
        print("Rapports :", erreur)
        return None


def _commande_agenda_relier(t):
    """« Relie mon agenda » : la fenêtre pour relier un agenda Google, Outlook, iCloud ou autre."""
    try:
        import jarvis_agenda_ui
        return jarvis_agenda_ui.commande(t, enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
    except Exception as erreur:
        print("Agenda (fenêtre) :", erreur)
        return None


def _commande_mails_relier(t):
    """« Relie mes mails » : la fenêtre pour relier une boîte mail (Gmail, Orange, Free, La Poste, Yahoo, iCloud…)."""
    try:
        import jarvis_mails_ui
        return jarvis_mails_ui.commande(t, enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
    except Exception as erreur:
        print("Mails (fenêtre) :", erreur)
        return None


def _commande_musique_en_cours(t):
    """« Qu'est-ce qui joue ? » : le titre en cours, quelle que soit l'application (jarvis_musique.py)."""
    try:
        import jarvis_musique
        return jarvis_musique.commande(t)
    except Exception as erreur:
        print("Musique :", erreur)
        return None


def _commande_appareil_inconnu(t, teles_seulement=False):
    """Un appareil que Jarvis ne sait pas encore piloter (télé Samsung, Livebox, volets…) : il le dit et le note."""
    try:
        import jarvis_appareils
        return jarvis_appareils.commande(t, teles_seulement)
    except Exception as erreur:
        print("Appareils :", erreur)
        return None


def _commande_nom_pc(brut):
    """« Nomme ce PC … » : un nom donné par l'utilisateur lui-même, envoyé avec le compteur anonyme."""
    try:
        import jarvis_rapports
        return jarvis_rapports.commande_nom_pc(brut)
    except Exception as erreur:
        print("Rapports (nom du PC) :", erreur)
        return None


def _commande_premiers_pas(t):
    """« Jarvis, premiers pas » : la fenêtre qui montre comment lui parler et quoi essayer."""
    try:
        import jarvis_premiers_pas
        return jarvis_premiers_pas.commande(t)
    except Exception as erreur:
        print("Premiers pas :", erreur)
        return None


_MICRO_REGLER = re.compile(r"\b(?:r[èe]gles?|calibres?|ajustes?|[ée]talonnes?)\b.{0,25}\bmicro(?:phone)?s?\b|"
                           r"\b(?:calibrage|calibration|r[ée]glage|[ée]talonnage) (?:du|de (?:mon|ton)) micro(?:phone)?\b")


ATTENTE_MESURE_MICRO = 9       # secondes : le temps que Jarvis finisse sa phrase avant de mesurer


DUREE_MESURE_MICRO = 6         # secondes de mesure


_mesure_micro = {"en_cours": False}


def reglage_selon_bruit(niveaux):
    """(réglage, phrase à dire) d'après les niveaux du micro mesurés dans le silence (0 à 1).
    Même calcul que l'écoute : le seuil suit le double du bruit de fond (ici, le cinquième le plus calme des mesures)."""
    niveaux = sorted(float(n) for n in niveaux)
    if not niveaux or niveaux[-1] <= 0:
        return None, ("Je ne reçois aucun son de mon micro. Vérifie qu'il est branché et qu'il n'est pas coupé "
                      "dans les paramètres de son de Windows, puis redemande-le-moi.")
    fond = niveaux[int(len(niveaux) * 0.2)]
    cible = 2 * fond
    choix = "calme" if cible < 0.0065 else "normale" if cible < 0.0135 else "bruyante"
    piece = {"calme": "une pièce calme", "normale": "un bruit de fond ordinaire", "bruyante": "une pièce bruyante"}[choix]
    phrase = f"C'est réglé. J'ai mesuré {piece} : mon micro est maintenant sur le réglage {choix}."
    if fond > 0.05:
        phrase += (" Il y a quand même beaucoup de bruit : je risque de mal entendre. Rapproche le micro, "
                   "ou baisse son niveau dans les paramètres de son de Windows.")
    return choix, phrase


def _commande_reglage_micro(t, annoncer):
    if not _MICRO_REGLER.search(t):
        return None
    import jarvis_claude
    if getattr(jarvis_claude, "micro_coupe", False):
        return "Mon micro est coupé. Rallume-le d'abord, puis redemande-moi de le régler."
    if _mesure_micro["en_cours"]:
        return "La mesure est en cours, encore quelques secondes de silence."
    _mesure_micro["en_cours"] = True

    def mesurer():
        try:
            time.sleep(ATTENTE_MESURE_MICRO)
            niveaux, fin = [], time.time() + DUREE_MESURE_MICRO
            while time.time() < fin:
                niveaux.append(float(getattr(jarvis_claude, "niveau_micro", 0.0)))
                time.sleep(0.05)
            choix, phrase = reglage_selon_bruit(niveaux)
            if choix:
                jarvis_reglages_ui.regler("micro", choix, annulable=True)
                print(f"(Micro réglé sur « {choix} » d'après le bruit de la pièce.)")
        except Exception as erreur:
            print("Réglage du micro :", type(erreur).__name__, erreur)
            phrase = "Je n'ai pas réussi à mesurer mon micro. Tu peux le régler à la main dans les Réglages, page Son."
        finally:
            _mesure_micro["en_cours"] = False
        (annoncer or print)(phrase)

    threading.Thread(target=mesurer, daemon=True, name="reglage-micro").start()
    return ("Je règle mon micro sur le bruit de la pièce. Ne parle pas pendant une dizaine de secondes, "
            "je te dis quand c'est fini.")


# 05/12/2026 (rapports des PC 80271e et 4c2f22) : « j'ai coupé le micro et tu réponds toujours », « comment ça se fait
# que tu m'entends malgré le micro coupé ? ». La personne a coupé un autre micro (son casque, une autre application) :
# Jarvis dit par quel micro il entend, et comment couper le sien.
# (toujours un état, « coupé », jamais un ordre, « coupe » : l'accent fait la différence)
_MICRO_ETAT_COUPE = re.compile(r"\bmicro(?:phone)?s?\b.{0,40}\b(?:coupée?s?|[ée]teint|d[ée]branchée?|fermée?|muet|mutée?|"
                               r"d[ée]sactivée?)(?!\w)|\b(?:coupé|[ée]teint|d[ée]branché|fermé|muté|d[ée]sactivé)"
                               r"(?!\w).{0,25}\bmicro(?:phone)?\b")
_MICRO_ENTEND = re.compile(r"\btu (?:m'|nous |me )?(?:entends?|[ée]coutes?|r[ée]ponds?|captes?|comprends?)\b|"
                           r"\b(?:à|a) m'entendre\b|\btu continues\b")


def _nom_du_micro():
    """Le nom du micro par lequel Jarvis écoute (celui choisi dans ses réglages, sinon celui de Windows), ou « »."""
    try:
        import sounddevice as sd
        import jarvis_audio_choix
        index = jarvis_audio_choix.index_micro()
        infos = sd.query_devices(index, "input") if index is not None else sd.query_devices(kind="input")
        return _motif_fixe(r"\s+").sub(" ", str(infos.get("name") or "")).strip()
    except Exception as erreur:
        print("Nom du micro :", type(erreur).__name__, erreur)
        return ""


def _micro_encore_entendu(t):
    """« J'ai coupé le micro et tu réponds toujours ? » : l'explication, ou None si ce n'est pas la question."""
    if not (_MICRO_ETAT_COUPE.search(t) and _MICRO_ENTEND.search(t)):
        return None
    if _MICRO_COUPER.search(t) or _MICRO_RALLUMER.search(t) or _MICRO_COMMENT.search(t):
        return None                                 # un ordre ou « comment couper le micro » : traités comme avant
    nom = _nom_du_micro()
    par = f"par le micro « {nom} »" if nom else "par le micro que Windows me donne"
    return (f"Je t'entends {par}. Si tu as coupé un autre micro, celui d'un casque par exemple, celui-ci est resté "
            "allumé. Pour que je n'écoute plus, dis « Jarvis, coupe le micro ». Pour choisir mon micro, ouvre mes "
            "réglages, page Voix et son.")


def _temps_micro(suite):
    """0 pour une coupure manuelle, None si la précision est ambiguë."""
    suite = _motif_fixe(r"(?:^|[ ,]+)(?:s'il (?:te|vous) pla[iî]t|merci|stp|svp)$").sub("", suite.strip(" ,.!?"))
    if suite in ("", "maintenant", "tout de suite", "immédiatement", "immediatement"):
        return 0
    suite = _motif_fixe(r"^(?:pendant|pour|durant) ").sub("", suite).strip()
    if len(suite) > 120:
        return None
    if suite in ("une demi-heure", "une demi heure", "un quart d'heure", "une heure et demie"):
        return _duree(suite)
    total, precedent = 0, 3601
    while suite:
        m = _motif_fixe(r"(\d{1,5}|[a-zé]+(?:[ -][a-zé]+)*?) (heure|minute|seconde)s?\b").match(suite)
        if not m:
            return None
        mots = _mots(m[1])
        if not m[1].isdigit() and any(x not in _VALEURS and x != "et" for x in mots):
            return None
        n = _nombre_fin(mots)
        if not m[1].isdigit():
            from jarvis_ateliers import en_lettres
            # Refuser une juxtaposition (« deux cinq ») que l'addition seule accepterait.
            normal = ["un" if x == "une" else x for x in mots]
            if not n or n > 100 or normal != _mots(en_lettres(n)):
                return None
        unite = {"heure": 3600, "minute": 60, "seconde": 1}[m[2]]
        if not n or unite >= precedent or (precedent != 3601 and n >= 60):
            return None
        total += n * unite
        precedent = unite
        suite = suite[m.end():].strip()
        if suite.startswith("et "):
            suite = suite[3:]
    return total if 0 < total <= 86400 else None


def commande_micro(t):
    """Questions, coupure manuelle ou temporaire et remise en écoute."""
    import jarvis_claude
    t = _motif_fixe(r"^\W*jarvis\W+").sub("", t)             # « Jarvis, éteins le micro » : le nom devant ne gêne pas
    encore = _micro_encore_entendu(t)
    if encore:
        return encore
    if _MICRO_COMMENT.search(t):                    # une question : on explique
        return _EXPLICATION_MICRO
    couper = _MICRO_COUPER.search(t.replace("’", "'"))
    if couper:
        secondes = _temps_micro(t[couper.end():].replace("’", "'"))
        if secondes is None:
            return "Je n'ai pas modifié le micro. Pour combien de secondes, de minutes ou d'heures veux-tu couper l'écoute ?"
        if secondes:
            if jarvis_claude.pause_micro(secondes):
                return f"Écoute en pause pendant {_duree_parlee(secondes)}. Pour reprendre avant, dis « Jarvis, rallume le micro »."
            return "Mon micro est déjà coupé. Je ne change pas la coupure en cours." if jarvis_claude.micro_coupe else "Impossible de programmer la pause. Je n’ai pas modifié le micro."
        # 2.20 (TonyNio, 22/12/2026) : « coupe le micro » dit à la voix coupe ENTIÈREMENT, comme le clic droit : le micro
        # de Windows est fermé, Jarvis n'entend plus rien, même pas « rallume le micro », et ne se rallume jamais seul.
        # Il le dit avant (la phrase est de TonyNio) ; le réacteur affiche ensuite en permanence comment rallumer.
        # Une pause avec durée (« coupe le micro dix minutes ») reste une pause : elle reprend seule.
        if jarvis_claude.micro_coupe and getattr(jarvis_claude, "micro_total", False):
            return "Mon micro est déjà entièrement coupé. " + RALLUMER_MICRO_COUPE
        avant = jarvis_claude.micro_coupe
        jarvis_claude.regler_micro(True, total=True)
        if not jarvis_claude.micro_coupe:
            return "J'ai essayé de couper mon micro, mais ça n'a pas marché."
        print("(Micro entièrement coupé à la voix.)")
        return ("Mon micro reste coupé, entièrement cette fois. " if avant else "C'est fait, je n'écoute plus du tout. ") \
            + RALLUMER_MICRO_COUPE
    if _MICRO_RALLUMER.search(t):
        deja = not jarvis_claude.micro_coupe
        jarvis_claude.regler_micro(False)
        print("(Micro rallumé.)")
        reponse = ("Mon micro est déjà allumé, je t'écoute." if deja else
                   ("C'est fait, je t'écoute de nouveau." if not jarvis_claude.micro_coupe else
                    "Je l'ai lancé, mais le micro est toujours coupé : ça n'a pas marché."))
        import jarvis_voix
        if jarvis_voix.mode_nuit():
            reponse += " Je réponds par écrit parce que je suis en mode nuit : dis « désactive le mode nuit » pour que je reparle."
        return reponse
    return None


_MICRO_CHOISIR = re.compile(
    r"\b(?:change[rz]?|choisi[rsz]?|choisis|prends?|prendre|utilise[rz]?|s[ée]lectionne[rz]?|passe[rz]?) (?:de |d'|un |une |"
    r"l'|le |la |ton |mon |sur (?:un |l'|le |mon )?|(?:un |une )?autre |bon |vrai |même |meme )*(?:autre )?micro(?:phone)?s?\b"
    r"|\b(?:r[ée]glages?|param[èe]tres?|options?) (?:du |de |des |de mon |de ton )?(?:micro(?:phone)?s?|son|audio|entr[ée]e audio)\b"
    r"|\b(?:r[ée]glages?|param[èe]tres?) audio\b"
    r"|\b(?:mon|le|ton) micro(?:phone)? (?:ne )?(?:marche|fonctionne|capte) (?:pas|plus|mal)\b"
    r"|\b(?:mon|le) micro(?:phone)? (?:est )?(?:cass[ée]|en panne|muet|mort)\b"
    r"|\bquel micro(?:phone)?\b|\b(?:c'est quoi|comment s'appelle) (?:ton|le|mon) micro(?:phone)?\b"
    r"|\btu (?:ne )?m'entends (?:pas|plus|mal)\b|\btu n'entends (?:rien|pas)\b")


_ENTREE_AUDIO = re.compile(r"\bmicro(?:phone)?s?\b(?![- ]?ondes?)")
_PANNE_ENTREE = re.compile(
    r"\b(?:aucun|pas de|plus de) micro(?:phone)?s?\b"
    r"|\b(?:probl[èe]me|panne|souci)\b.{0,30}\bmicro(?:phone)?s?\b"
    r"|\bmicro(?:phone)?s?\b.{0,50}\b(?:ne (?:semble |para[iî]t )?(?:toujours |encore )?(?:pas |plus )?(?:fonctionner|marcher|capter)|"
    r"(?:marche|fonctionne|capte) (?:pas|plus|mal)|trop (?:bas|faible)|inaudible|introuvable)\b"
    r"|\b(?:ne |n')?(?:s'affiche|apparait|apparaît) (?:pas|plus)\b.{0,32}\bmicros?\b")
_NIVEAU_ENTREE = re.compile(r"\b(?:volume|son|niveau|gain) (?:du|de mon|de ton|de ce) micro(?:phone)?\b")


def commande_choix_micro(t):
    """« change de micro », « quel micro tu utilises », « mon micro ne marche pas », « ouvre les réglages du micro »...
    Jarvis prend toujours le micro par défaut de Windows : il le nomme et ouvre les paramètres du son de Windows (sauf
    pour une simple question). Il suit tout de suite le nouveau micro choisi."""
    entree = _ENTREE_AUDIO.search(t)
    panne = (entree and _PANNE_ENTREE.search(t)) or re.search(
        r"\btu (?:ne )?m'entends? (?:(?:toujours|encore) )?(?:pas|plus|mal)\b"
        r"|\btu (?:ne )?r[ée]agis (?:pas|plus) (?:quand|lorsque) je t'appelle\b", t)
    niveau = entree and _NIVEAU_ENTREE.search(t)
    mobile = (entree and _motif_fixe(r"\b(?:mobile|t[ée]l[ée]phone|smartphone)\b").search(t)
              and _motif_fixe(r"\b(?:comme|en|pour) (?:un |le )?micro(?:phone)?\b").search(t))
    if mobile:
        return ("Pour utiliser le téléphone comme micro, il faut d'abord le connecter au PC avec une application compatible. "
                "Une fois son entrée visible dans les paramètres Son de Windows, la sélectionner et vérifier le niveau en parlant.")
    if not (panne or niveau or _MICRO_CHOISIR.search(t)):
        return None
    vous = bool(jarvis_personnalite.vouvoiement())
    try:
        import jarvis_rapports
        import sounddevice as sd
        nom = str(jarvis_rapports._nom_complet_micro(sd)).strip()
    except Exception:
        nom = ""
    actuel = (f"J'utilise le micro par défaut de Windows : « {nom} »." if nom
              else "J'utilise le micro par défaut de Windows.")
    import sys
    hote = sys.modules.get("__main__")
    if not hasattr(hote, "_nom_micro_utilise"):
        hote = sys.modules.get("jarvis_claude")
    try:
        actif = hote._nom_micro_utilise() if hote else ""
    except Exception:
        actif = ""
    if actif and (not nom or not nom.startswith(actif)):
        actuel = f"Le micro sélectionné dans Jarvis est « {actif} »."
    if panne or niveau:
        import jarvis_local
        if not actif:
            actuel = f"Entrée Windows par défaut : « {nom} »." if nom else ""
        if niveau:
            return (actuel + " Le volume du micro se règle dans Paramètres, Système, Son, Entrée. "
                    "Vérifier le niveau en parlant normalement. Je n'ai modifié aucun volume.").strip()
        diagnostic = jarvis_local._diagnostic_capture()
        if re.search(r"\b(?:s'affiche|appara[iî]t) (?:pas|plus)\b|\bintrouvable\b", t):
            return (actuel + " " + diagnostic + " Une entrée absente de Windows doit d'abord être reconnectée ou reconnue par son pilote.").strip()
        if "sous Entrée" not in diagnostic and "faible" not in diagnostic:
            diagnostic += (" Dans Paramètres, Système, Son, Entrée, vérifier le micro choisi et si la jauge bouge en parlant. "
                           "Si l'appareil est absent, vérifier sa connexion à Windows.")
        return (actuel + " " + diagnostic).strip()
    if _motif_fixe(r"\bquel micro|\bc'est quoi (?:ton|le|mon) micro|\bcomment s'appelle").search(t) and not re.search(
            r"\b(?:change|choisi|prend|utilise[rz]|mets|passe|ouvre)", t):
        return actuel + (" Pour en changer, dites : change de micro." if vous else " Pour en changer, dis : change de micro.")
    try:
        os.startfile("ms-settings:sound")
    except Exception as erreur:
        print("Paramètres du son :", erreur)
        return actuel + (" Pour en changer : Paramètres de Windows, Son, Entrée." if vous else
                         " Pour en changer : Paramètres de Windows, Son, Entrée.")
    if vous:
        return actuel + " J'ouvre les paramètres du son de Windows : dans « Entrée », choisissez le micro. Je le prends aussitôt."
    return actuel + " J'ouvre les paramètres du son de Windows : dans « Entrée », choisis le micro. Je le prends aussitôt."


_ENSEMBLE_HEURE = re.compile(r"\b(?:quelle heure|l'heure|l heure|heure qu'il est)\b|\bet\s+(?:leur|l'heur|l'eur|leurre|l'heures)\s*$")


_ENSEMBLE_DATE = re.compile(r"\b(?:quel jour|quelle date|la date|le jour)\b")


_ENSEMBLE_METEO = re.compile(r"\b(?:météo|meteo|quel temps|temps qu'il fait)\b")


_CREATEUR = (r"(?:ton|votre|son) (?:créateur|createur|concepteur|développeur|developpeur|inventeur)|tony ?nio|"
             r"(?:le|au) (?:créateur|createur|concepteur|développeur|developpeur) de jarvis")


_MESSAGE_CREATEUR = re.compile(
    r"\b(?:envoie|envoies|envoyer|envoyez|écris|écrit|écrits|écri|ecris|ecrit|écrire|ecrire|écrivez|transmets|transmettre|laisse|laisser|fais passer|"
    r"faire passer|dis|dire|signale|préviens|previens)\b[^.?!]*?\b(?:un |une |le )?(?:message|mot|petit mot|"
    r"remarque|question)?\b[^.?!]*?\b(?:à|a|au)\s+(?:" + _CREATEUR + r")")


_SUITE_MESSAGE = re.compile(r"(?:" + _CREATEUR + r")\s*(?:pour lui dire\s+|pour dire\s+|que\s+|qu'|:|,)\s*(.+)$")


_ANNULE_DICTEE = re.compile(r"^(?:annule|annuler|laisse tomber|laisse|non|stop|oublie|c'est bon|finalement|"
                            r"pas maintenant|plus tard|tant pis)\b|^rien(?: finalement)?$")


DELAI_DICTEE = 30          # secondes pour dicter le message après « Oui, je t'écoute. »


DERNIER_MODULE = {"nom": ""}      # 1.85 : quelle partie de Jarvis a répondu (pour le rapport complet)


_NOMS_ETAPES = {}


def _nom_etape(fonction):
    """Jarvis 2 : le nom de l'étape de la cascade qui a répondu (« mails.envoi », « minuteur »…), lu dans le code de
    sa petite fonction, au lieu de « commandes » pour presque tout : les rapports disent enfin qui a répondu."""
    code = getattr(fonction, "__code__", None)
    if code is None:
        return "commandes"
    nom = _NOMS_ETAPES.get(code)
    if nom is None:
        noms = [n for n in code.co_names if n != "__import__"]
        modules = [c for c in code.co_consts if isinstance(c, str) and c.startswith("jarvis_")]
        if modules:                                  # lambda: __import__("jarvis_disque").commande(t)
            module, f = modules[0], (noms[0] if noms else "commande")
        elif len(noms) >= 2 and noms[0].startswith("jarvis_"):
            module, f = noms[0], noms[1]             # lambda: jarvis_mails.commande_envoi(...)
        else:
            module, f = "", (noms[0] if noms else "commandes")   # lambda: _commande_minuteur(t, annoncer)
        f = _motif_fixe(r"^_?commande_?").sub("", f) or ""
        nom = ".".join(x for x in (module.replace("jarvis_", ""), f) if x) or "commandes"
        _NOMS_ETAPES[code] = nom
    return nom


_PROFONDEUR = __import__("threading").local()   # Jarvis 2, par fil : commande_instantanee peut se rappeler elle-même (« oui » -> la commande proposée)


_ETAPES = re.compile(r"\s*,?\s*\b(?:et ensuite|et puis|et après|et apres|puis|ensuite|après ça|après cela)\b\s*,?\s*")


# ces demandes dépendent de ce qui vient d'apparaître à l'écran ou d'un texte libre : Claude les fait mieux, en entier
_ETAPE_DELICATE = re.compile(r"\b(?:cherche|recherche|clique|clic|clique|premier|première|deuxième|dernier|résultat|lien|"
                             r"écris|tape|dicte|envoie|réponds|lis|résume|explique|traduis|copie|colle)\b")
