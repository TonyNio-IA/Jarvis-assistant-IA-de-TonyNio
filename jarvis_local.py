# -*- coding: utf-8 -*-
"""
JARVIS - commandes locales de plus : tout ce qui se règle sans Claude (donc sans quota, et pour ceux
qui ont installé Jarvis sans Claude).

  - le hasard : « lance un dé », « pile ou face », « tire un nombre entre 1 et 100 », « tire au sort entre A et B » ;
  - le calendrier : « dans combien de jours c'est Noël », « quel jour sera-t-on dans dix jours »,
    « quel jour tombe le 14 juillet », « quelle est la date de demain », « quel est le numéro de la semaine » ;
  - le PC : place sur le disque, mémoire, batterie, depuis quand il est allumé, adresse IP, Internet, processeur,
    carte graphique, version de Windows, résolution de l'écran ;
  - le ciel : lever et coucher du soleil, phase de la lune ;
  - une météo plus fine : « va-t-il pleuvoir demain », « faut-il un parapluie », « quel temps ce soir »,
    « la météo de la semaine », « quel temps samedi », « y a-t-il du vent » ;
  - la conversation : « merci », « ça va », « qui es-tu », blagues, devinettes, proverbes, faits amusants ;
  - sans Claude : une question que Jarvis ne sait pas traiter lui-même peut être cherchée sur Google (après un « oui »).
Chaque fonction renvoie la phrase à dire, ou None si la demande ne la concerne pas.
Rien n'est envoyé nulle part, sauf la météo (Open-Meteo) et la recherche Google que tu acceptes.
"""

import ctypes
import datetime
import math
import os
import random
import re
from functools import lru_cache as _cache_motifs

# Réutiliser uniquement les motifs littéraux de ce module. Aucune phrase reçue en clé.
_motif_fixe = _cache_motifs(maxsize=69)(re.compile)
import shutil
import socket
import subprocess
import threading
import time
import unicodedata
import urllib.parse

import jarvis_config
import jarvis_pratique as _p

_SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]
_MOIS_SANS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout",
              "septembre", "octobre", "novembre", "decembre"]
_JOURS_SANS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def _sans_accents(t):
    t = unicodedata.normalize("NFD", t)
    return "".join(c for c in t if unicodedata.category(c) != "Mn").replace("œ", "oe")


def _phrase(t, accents=False):
    """La demande en minuscules et sans accents (sauf si on les garde), sans « Jarvis » au début ni politesse à la fin."""
    t = t.replace("’", "'").lower()
    if not accents:
        t = _sans_accents(t)
    t = _motif_fixe(r"^\W*(?:jarvis\W+)?").sub("", t)
    t = _motif_fixe(r"[\s,]*(?:s'il (?:te|vous) pla[iî]t|stp|jarvis)\W*$").sub("", t)
    return t.strip(" .!?")


def _vous():
    """Vrai si la personne vouvoie Jarvis (profil, sinon réglage d'accueil)."""
    try:
        import jarvis_personnalite
        v = jarvis_personnalite.vouvoiement()
        if v is not None:
            return bool(v)
    except Exception:
        pass
    try:
        import jarvis_accueil
        return jarvis_accueil.vouvoiement()
    except Exception:
        return False


def _tu(tutoie, vouvoie):
    return vouvoie if _vous() else tutoie


def _nombres(texte):
    """Tous les nombres d'un texte (chiffres ou lettres), dans l'ordre."""
    mots = _p._decouper(texte)
    trouves, i = [], 0
    while i < len(mots):
        valeur, j = _p._lire_nombre(mots, i)
        if valeur is None:
            i += 1
        else:
            trouves.append(valeur)
            i = j
    return trouves


def _maj(texte):
    return texte[:1].upper() + texte[1:]


def _date_longue(d, annee=True):
    jour = "premier" if d.day == 1 else str(d.day)
    return f"{JOURS[d.weekday()]} {jour} {MOIS[d.month - 1]}" + (f" {d.year}" if annee else "")


def _jour_mois(d, annee=None):
    """« 14 juillet » (avec l'année si ce n'est pas l'année en cours)."""
    jour = "premier" if d.day == 1 else str(d.day)
    avec = d.year != datetime.date.today().year if annee is None else annee
    return f"{jour} {MOIS[d.month - 1]}" + (f" {d.year}" if avec else "")


# ---------- Hasard ----------

_NB_DES = {"un": 1, "une": 1, "le": 1, "mon": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
           "1": 1, "2": 2, "3": 3, "4": 4, "5": 5, "6": 6}
_DE = re.compile(r"^(?:lance|lances|jette|jettes|lancer|jeter|fais rouler|roule|tire)(?:-moi| moi)? "
                 r"(?P<n>un|une|le|mon|deux|trois|quatre|cinq|six|[1-6]) des?(?: (?:a|de) (?P<f>.+?) faces?)?$")
_PILE = re.compile(r"\bpile ou face\b|^(?:lance|jette|tire|fais)\w*(?:-moi)? (?:une|la) piece$")
_NOMBRE = re.compile(r"^(?:tire|tires|choisis|choisi|donne|dis|genere|trouve|invente)(?:-moi| moi)?(?: un| une)? "
                     r"(?:nombre|chiffre|numero)(?: au hasard| aleatoire| quelconque)?"
                     r"(?:(?: compris)? (?:entre|de) (?P<a>.+?) (?:et|a|jusqu'a) (?P<b>.+))?$")
_TIRAGE = re.compile(r"^(?:tire|tires|tirer)(?:-moi)?(?: quelqu'un| un nom| un pr[ée]nom)? au sort(?: entre| parmi| dans)? (?P<l>.+)$|"
                     r"^(?:choisis|d[ée]cide|tranche)(?:-moi| moi)?(?: pour moi)? entre (?P<m>.+)$")


def _hasard(s, avec_accents=""):
    if _PILE.search(s):
        return random.choice(["Pile.", "Face."])
    m = _DE.match(s)
    if m:
        n = _NB_DES[m.group("n")]
        faces = 6
        if m.group("f"):
            trouves = _nombres(m.group("f"))
            if not trouves or not (2 <= trouves[0] <= 1000) or trouves[0] != int(trouves[0]):
                return None
            faces = int(trouves[0])
        tirages = [random.randint(1, faces) for _ in range(n)]
        quel = "Le dé" if faces == 6 else f"Le dé à {faces} faces"
        if n == 1:
            return f"{quel} tombe sur {tirages[0]}."
        return (f"{'Les dés donnent' if faces == 6 else f'Les dés à {faces} faces donnent'} "
                f"{', '.join(map(str, tirages[:-1]))} et {tirages[-1]} : ça fait {sum(tirages)}.")
    m = _NOMBRE.match(s)
    if m:
        bas, haut = 1, 100
        if m.group("a"):
            a, b = _nombres(m.group("a")), _nombres(m.group("b"))
            if not a or not b:
                return None
            bas, haut = int(min(a[0], b[0])), int(max(a[0], b[0]))
            if haut - bas > 10 ** 9 or bas == haut:
                return None
        return f"Je choisis {random.randint(bas, haut)}."
    m = _TIRAGE.match(s)
    if m and avec_accents:                       # les noms sont redits avec leurs accents (« pâtes »)
        m = _TIRAGE.match(avec_accents) or m
    if m:
        liste = m.group("l") or m.group("m")
        morceaux = [x.strip() for x in re.split(r",|;|\bet\b|\bou\b", liste) if x.strip()]
        morceaux = list(dict.fromkeys(morceaux))
        if not (2 <= len(morceaux) <= 12) or any(len(x.split()) > 5 for x in morceaux):
            return None
        return (f"Le sort a choisi : {random.choice(morceaux)}." if m.group("l")
                else f"Je choisis : {random.choice(morceaux)}.")
    return None


# ---------- Calendrier ----------

def _paques(annee):
    """Dimanche de Pâques (calendrier grégorien, méthode de Meeus)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois, jour = divmod(h + l - 7 * m + 114, 31)
    return datetime.date(annee, mois, jour + 1)


def _dimanche(annee, mois, rang):
    """Le « rang »-ième dimanche du mois (rang -1 : le dernier)."""
    if rang > 0:
        premier = datetime.date(annee, mois, 1)
        return premier + datetime.timedelta(days=(6 - premier.weekday()) % 7 + 7 * (rang - 1))
    dernier = datetime.date(annee, mois, calendar_jours(annee, mois))
    return dernier - datetime.timedelta(days=(dernier.weekday() + 1) % 7)


def calendar_jours(annee, mois):
    return [31, 29 if _bissextile(annee) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][mois - 1]


def _bissextile(annee):
    return annee % 4 == 0 and (annee % 100 != 0 or annee % 400 == 0)


def _fete_des_meres(a):
    d = _dimanche(a, 5, -1)
    return _dimanche(a, 6, 1) if d == _paques(a) + datetime.timedelta(days=49) else d


def _black_friday(a):
    jeudis = [datetime.date(a, 11, j) for j in range(1, 31) if datetime.date(a, 11, j).weekday() == 3]
    return jeudis[3] + datetime.timedelta(days=1)


# (motif sans accents, date selon l'année, comment on le dit)
_FETES = [
    (r"reveillon de noel|veille de noel", lambda a: datetime.date(a, 12, 24), "le réveillon de Noël"),
    (r"noel", lambda a: datetime.date(a, 12, 25), "Noël"),
    (r"reveillon du nouvel an|saint[- ]sylvestre|reveillon de la saint[- ]sylvestre|31 decembre",
     lambda a: datetime.date(a, 12, 31), "la Saint-Sylvestre"),
    (r"nouvel an|jour de l'an|bonne annee", lambda a: datetime.date(a, 1, 1), "le jour de l'an"),
    (r"saint[- ]valentin", lambda a: datetime.date(a, 2, 14), "la Saint-Valentin"),
    (r"fete nationale", lambda a: datetime.date(a, 7, 14), "la fête nationale"),
    (r"fete du travail", lambda a: datetime.date(a, 5, 1), "la fête du travail"),
    (r"armistice", lambda a: datetime.date(a, 11, 11), "l'armistice"),
    (r"toussaint", lambda a: datetime.date(a, 11, 1), "la Toussaint"),
    (r"assomption", lambda a: datetime.date(a, 8, 15), "l'Assomption"),
    (r"halloween", lambda a: datetime.date(a, 10, 31), "Halloween"),
    (r"lundi de paques", lambda a: _paques(a) + datetime.timedelta(days=1), "le lundi de Pâques"),
    (r"paques", _paques, "Pâques"),
    (r"ascension", lambda a: _paques(a) + datetime.timedelta(days=39), "l'Ascension"),
    (r"lundi de pentecote", lambda a: _paques(a) + datetime.timedelta(days=50), "le lundi de Pentecôte"),
    (r"pentecote", lambda a: _paques(a) + datetime.timedelta(days=49), "la Pentecôte"),
    (r"fete des meres", _fete_des_meres, "la fête des mères"),
    (r"fete des peres", lambda a: _dimanche(a, 6, 3), "la fête des pères"),
    (r"black friday", _black_friday, "le Black Friday"),
    # 2.23 (n° 52) : les saisons ; « été » seul est aussi un participe (« quand a été construit »)
    (r"(?:en |l'|d'|cet |prochain |a l')ete(?! \w+(?:e|es|it|is)\b)", lambda a: datetime.date(a, 6, 21), "l'été"),
    (r"(?:le |au |du |de |ce )printemps", lambda a: datetime.date(a, 3, 20), "le printemps"),
    (r"(?:en |l'|d'|cet )automne", lambda a: datetime.date(a, 9, 23), "l'automne"),
    (r"(?:en |l'|d'|cet )hiver", lambda a: datetime.date(a, 12, 21), "l'hiver"),
]
_NOMS_MOIS = "|".join(_MOIS_SANS)
_JOUR_DIT = (r"(?:premier|1er|\d{1,2}|(?:(?:vingt|trente|un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|"
             r"douze|treize|quatorze|quinze|seize|et)[ -]?)+)")
_DATE_DITE = re.compile(r"(?:le )?(?P<j>" + _JOUR_DIT + r")\s*(?P<m>" + _NOMS_MOIS + r")(?:\s+(?P<a>(?:19|20)\d\d))?\b")
_DATE_CHIFFRES = re.compile(r"\b(?P<j>\d{1,2})[/.](?P<m>\d{1,2})(?:[/.](?P<a>20\d\d|\d\d))?\b")


def _jour_en_nombre(j):
    j = j.strip()
    if j in ("premier", "1er"):
        return 1
    if j.isdigit():
        return int(j)
    trouves = _nombres(j)
    return int(trouves[0]) if trouves else None


def _prochaine(jour, mois, annee=None, aujourdhui=None):
    """La date (jour, mois) : celle de l'année demandée, sinon la prochaine à partir d'aujourd'hui."""
    aujourdhui = aujourdhui or datetime.date.today()
    annees = [annee] if annee else [aujourdhui.year, aujourdhui.year + 1, aujourdhui.year + 2]
    for a in annees:
        try:
            d = datetime.date(a, mois, jour)
        except ValueError:
            continue
        if annee or d >= aujourdhui:
            return d
    return None


def _evenement(s):
    """Ce que la phrase désigne : (date, nom dit, est une fête) ou None. Une fête ou une date précise."""
    aujourdhui = datetime.date.today()
    annee = _motif_fixe(r"\b((?:19|20)\d\d)\b").search(s)
    annee = int(annee.group(1)) if annee else None
    # 2.23 (n° 283) : « Noël l'année prochaine », « dans deux ans »
    if annee is None:
        dans = _motif_fixe(r"\bdans (\w+) ans\b").search(s)
        combien = _nombres(dans.group(1)) if dans else []
        plus = 1 if _motif_fixe(r"\b(?:l'annee|l'an) prochaine?\b|\bl'annee d'apres\b").search(s) else \
            int(combien[0]) if len(combien) == 1 and 0 < combien[0] < 100 else \
            -1 if _motif_fixe(r"\b(?:l'annee|l'an) (?:derniere?|passee?)\b").search(s) else 0
        annee = aujourdhui.year + plus if plus else None
    for motif, calcul, nom in _FETES:
        if re.search(r"(?<![a-z])(?:" + motif + r")(?![a-z])", s):
            for a in ([annee] if annee else [aujourdhui.year, aujourdhui.year + 1]):
                d = calcul(a)
                if annee or d >= aujourdhui:
                    return d, nom, True
    m = _DATE_DITE.search(s)
    if m:
        j = _jour_en_nombre(m.group("j"))
        mois = _MOIS_SANS.index(m.group("m")) + 1
        if j and 1 <= j <= 31:
            d = _prochaine(j, mois, int(m.group("a")) if m.group("a") else annee)
            if d:
                return d, "", False
    m = _DATE_CHIFFRES.search(s)
    if m:
        j, mois = int(m.group("j")), int(m.group("m"))
        a = m.group("a")
        a = (2000 + int(a) if len(a) == 2 else int(a)) if a else None
        if 1 <= mois <= 12 and 1 <= j <= 31:
            d = _prochaine(j, mois, a)
            if d:
                return d, "", False
    return None


def _distance(d):
    """« dans 31 jours », « demain », « aujourd'hui »..."""
    n = (d - datetime.date.today()).days
    if n == 0:
        return "aujourd'hui"
    if n == 1:
        return "demain"
    if n == -1:
        return "hier"
    if n < 0:
        return f"il y a {-n} jours"
    return f"dans {n} jours"


_COMBIEN = re.compile(r"^(?:dans combien de (?:jours?|semaines?|mois|temps)(?: (?:est[- ]ce que |est |sera |c'est |ce sera |on est |on fete |arrive ))*|"
                      r"combien (?:de )?(?:jours?|semaines?|mois|temps)(?: (?:il )?(?:me )?(?:reste|restent|faut[- ]il|y a[- ]t[- ]il))?"
                      r"(?: avant| jusqu'(?:a|au|aux)|jusqu'|pour|d'ici)?|"
                      r"(?:il )?(?:me )?reste(?:-t-il)? combien (?:de )?(?:jours?|semaines?|temps)(?: avant| jusqu'(?:a|au|aux)| pour)?)\s*")
_QUAND = re.compile(r"^(?:c'est quand|quand (?:est|tombe|sera|a lieu|arrive)|quelle est la date (?:de|du|des)|"
                    r"a quelle date (?:est|tombe|sera)|quel jour (?:est|tombe|sera|a lieu|on fete|est[- ]ce)|"
                    r"quel jour de la semaine (?:est|tombe|sera))\s*")
_DECALAGE = re.compile(r"\b(apres[- ]demain|avant[- ]hier|demain|hier)\b")
_DATE_INTENT = re.compile(r"\b(?:quel(?:le)? (?:est la )?(?:date|jour)|on (?:est|sera|etait)|nous (?:sommes|serons|etions)|"
                          r"sera[- ]t?[- ]?on|etait[- ]on|est[- ]on|sommes[- ]nous|serons[- ]nous|etions[- ]nous|"
                          # 2.17 (corpus E) : « c'est quoi la date de demain », « la date d'hier »
                          r"c'est quoi la date|(?:^|donne[- ]moi |dis[- ]moi )la date (?:de|d'))\b")
_NOMBRE_UNITE = re.compile(r"\b(?P<n>.+?)\s+(?P<u>jours?|semaines?|mois|ans?|annees?)\b")


def _ajouter_mois(d, n):
    mois = d.month - 1 + n
    annee, mois = d.year + mois // 12, mois % 12 + 1
    return datetime.date(annee, mois, min(d.day, calendar_jours(annee, mois)))


def _calendrier(s):
    aujourdhui = datetime.date.today()
    # la date d'aujourd'hui : « quelle est la date », « on est quel jour », « la date d'aujourd'hui »
    if re.fullmatch(r"(?:quelle est la date|quelle date (?:on est|sommes[- ]nous|est[- ]on)|la date(?: d'aujourd'hui)?|"
                    r"(?:on est|nous sommes|c'est) quel jour(?: aujourd'hui)?|quel jour (?:on est|est[- ]on|sommes[- ]nous|est[- ]ce)"
                    r"(?: aujourd'hui)?|quelle est la date d'aujourd'hui|quel jour (?:est[- ]ce )?aujourd'hui)", s):
        return f"Nous sommes le {_date_longue(aujourdhui)}."
    # le numéro de la semaine
    if re.search(r"\b(?:numero de (?:la )?semaine|quelle semaine (?:on est|sommes[- ]nous|est[- ]on)|"
                 r"on est (?:en|a) quelle semaine|semaine (?:numero|de l'annee))\b", s):
        annee, semaine, _ = aujourdhui.isocalendar()
        lundi = aujourdhui - datetime.timedelta(days=aujourdhui.weekday())
        dimanche = lundi + datetime.timedelta(days=6)
        debut = f"{lundi.day}" + (f" {MOIS[lundi.month - 1]}" if lundi.month != dimanche.month else "")
        return (f"Nous sommes en semaine {semaine}, du lundi {debut} au dimanche {dimanche.day} "
                f"{MOIS[dimanche.month - 1]}.")
    # année bissextile
    if _motif_fixe(r"\bbissextile").search(s):
        a = _motif_fixe(r"\b(\d{4})\b").search(s)
        a = int(a.group(1)) if a else aujourdhui.year
        return (f"Oui, {a} est une année bissextile : février a 29 jours." if _bissextile(a)
                else f"Non, {a} n'est pas une année bissextile.")
    # demain, hier... : « quelle est la date de demain », « on sera quel jour demain »
    m = _DECALAGE.search(s)
    if m and _DATE_INTENT.search(s) and not _motif_fixe(r"\b(?:meteo|temps|pluie|rendez|reunion|rappel|minuteur)\b").search(s):
        n = {"demain": 1, "hier": -1, "apres demain": 2, "apres-demain": 2, "avant hier": -2, "avant-hier": -2}[
            m.group(1).replace("  ", " ")]
        d = aujourdhui + datetime.timedelta(days=n)
        quand = {1: "Demain", 2: "Après-demain", -1: "Hier", -2: "Avant-hier"}[n]
        return f"{quand}, {'nous serons' if n > 0 else 'nous étions'} le {_date_longue(d)}."
    # « dans trois semaines », « il y a dix jours » + quel jour / quelle date
    if _DATE_INTENT.search(s):
        m = _motif_fixe(r"\b(dans|il y a)\s+(.+)").search(s)
        if m:
            u = _NOMBRE_UNITE.match(m.group(2))
            if u:
                nombres = _nombres(u.group("n"))
                if len(nombres) == 1 and nombres[0] == int(nombres[0]) and 0 < nombres[0] <= 1000:
                    n = int(nombres[0]) * (1 if m.group(1) == "dans" else -1)
                    unite = u.group("u")
                    if unite.startswith("jour"):
                        d = aujourdhui + datetime.timedelta(days=n)
                    elif unite.startswith("semaine"):
                        d = aujourdhui + datetime.timedelta(days=7 * n)
                    elif unite == "mois":
                        d = _ajouter_mois(aujourdhui, n)
                    else:
                        d = _ajouter_mois(aujourdhui, 12 * n)
                    return (f"Dans {abs(n)} {u.group('u')}, nous serons le {_date_longue(d)}." if n > 0
                            else f"Il y a {abs(n)} {u.group('u')}, nous étions le {_date_longue(d)}.")
    # « combien de jours dans un février de 2018 » : la durée d'un mois, pas un compte à rebours (voir jarvis_savoir)
    if re.search(r"\bcombien (?:y a[- ]t[- ]il )?(?:de )?jours? (?:y a[- ]t[- ]il |il y a )?(?:(?:dans|en) (?:le mois d[eu'] ?|un |le )?|d'un |d un )"
                 r"(?:janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)\b", s):
        return None
    # 2.23 (n° 120) : « combien de jours depuis le 1er janvier » comptait les jours AVANT le prochain
    m = re.match(r"^(?:il y a |ca fait )?combien (?:de )?(jours?|semaines?|mois|temps)(?: (?:se sont|sont) (?:ecoules?|passes?)| ont passe| se sont passes)? depuis (.+)$", s)
    if m:
        quoi = _evenement(m[2])
        if not quoi:
            return None
        d, nom, _ = quoi
        while d > aujourdhui:
            try:
                d = d.replace(year=d.year - 1) if not nom else next(c for mo, c, no in _FETES if no == nom)(d.year - 1)
            except ValueError:
                return None
        n = (aujourdhui - d).days
        suite = f", soit environ {n // 7} semaines" if n >= 21 else ""
        return f"{_maj(nom) + ', c' + chr(39) + 'était' if nom else 'C' + chr(39) + 'était'} le {_date_longue(d)} : il y a {n} jour{'s' if n > 1 else ''}{suite}."
    # « dans combien de jours c'est Noël », « combien de jours avant le 14 juillet »
    m = _COMBIEN.match(s)
    if m:
        quoi = _evenement(s[m.end():])
        if quoi:
            d, nom, _ = quoi
            n = (d - aujourdhui).days
            if n < 0:
                return f"C'était {_distance(d)}, le {_date_longue(d)}."
            if n == 0:
                return f"C'est aujourd'hui : {nom} !" if nom else "C'est aujourd'hui !"
            if n == 1:
                return f"C'est demain : {nom}, {_date_longue(d)}." if nom else f"C'est demain, {_date_longue(d)}."
            suite = f", soit environ {n // 7} semaines" if n >= 21 else ""
            cible = f"{nom}, le {_date_longue(d)}" if nom else f"le {_date_longue(d)}"
            return f"Il reste {n} jours avant {cible}{suite}."
        return None
    # « c'est quand Pâques », « quel jour tombe le 14 juillet »
    m = _QUAND.match(s)
    if m:
        quoi = _evenement(s[m.end():])
        if quoi:
            d, nom, _ = quoi
            if nom:
                return f"{_maj(nom)}, c'est le {_date_longue(d)} : {_distance(d)}."
            return f"Le {_jour_mois(d, annee=d.year != aujourdhui.year)}, {'c' + chr(39) + 'était' if d < aujourdhui else 'c' + chr(39) + 'est'} un {JOURS[d.weekday()]}."
    return None


# ---------- Le PC ----------

def _go(octets):
    x = octets / 2 ** 30
    return _p.dire_nombre(round(x, 1)) if x < 10 else str(round(x))


def _disques():
    resultat = []
    lecteurs = ctypes.windll.kernel32.GetLogicalDrives()
    for i in range(26):
        if lecteurs & (1 << i):
            racine = f"{chr(65 + i)}:\\"
            if ctypes.windll.kernel32.GetDriveTypeW(racine) == 3:           # disque fixe
                try:
                    u = shutil.disk_usage(racine)
                except OSError:
                    continue
                if u.total:
                    resultat.append((chr(65 + i), u.free, u.total))
    return resultat


def _disque():
    disques = _disques()
    if not disques:
        return None
    if len(disques) == 1:
        lettre, libre, total = disques[0]
        pct = round(libre * 100 / total)
        return (f"Il reste {_go(libre)} gigaoctets libres sur {_go(total)}, soit {pct} pour cent."
                + (" C'est peu : pense à faire de la place." if pct < 10 and not _vous()
                   else " C'est peu : pensez à faire de la place." if pct < 10 else ""))
    morceaux = [f"disque {l} : {_go(libre)} gigaoctets libres sur {_go(total)}" for l, libre, total in disques]
    return "Sur ton PC, " + ", ".join(morceaux[:-1]) + " et " + morceaux[-1] + "."


class _Memoire(ctypes.Structure):
    _fields_ = [("taille", ctypes.c_ulong), ("charge", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                ("libre", ctypes.c_ulonglong), ("total_swap", ctypes.c_ulonglong), ("libre_swap", ctypes.c_ulonglong),
                ("total_virtuel", ctypes.c_ulonglong), ("libre_virtuel", ctypes.c_ulonglong),
                ("etendue", ctypes.c_ulonglong)]


def _memoire():
    m = _Memoire()
    m.taille = ctypes.sizeof(_Memoire)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
        return None
    utilise = m.total - m.libre
    return (f"Ton PC a {_go(m.total)} gigaoctets de mémoire vive : {_go(utilise)} utilisés, {_go(m.libre)} libres, "
            f"soit {m.charge} pour cent d'utilisation.")


def _allume():
    ms = ctypes.windll.kernel32.GetTickCount64
    ms.restype = ctypes.c_ulonglong
    s = int(ms() // 1000)
    j, h, mn = s // 86400, s % 86400 // 3600, s % 3600 // 60
    if j:
        duree = f"{j} jour{'s' if j > 1 else ''} et {h} heure{'s' if h > 1 else ''}"
    elif h:
        duree = f"{h} heure{'s' if h > 1 else ''} et {mn} minute{'s' if mn > 1 else ''}"
    else:
        duree = f"{mn} minute{'s' if mn > 1 else ''}"
    return f"Ton PC est allumé depuis {duree}."


class _Alimentation(ctypes.Structure):
    _fields_ = [("secteur", ctypes.c_ubyte), ("drapeau", ctypes.c_ubyte), ("pourcent", ctypes.c_ubyte),
                ("etat", ctypes.c_ubyte), ("duree", ctypes.c_ulong), ("duree_pleine", ctypes.c_ulong)]


def _batterie():
    e = _Alimentation()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(e)):
        return None
    if e.drapeau == 255 or e.drapeau & 128 or e.pourcent == 255:
        return "Ce PC n'a pas de batterie : il est branché sur le secteur."
    texte = f"La batterie est à {e.pourcent} pour cent"
    if e.secteur == 1:
        texte += ", le PC est branché" + (" et la batterie est pleine." if e.pourcent >= 100 else " : elle se recharge.")
    else:
        texte += ", sur batterie"
        if e.duree != 0xFFFFFFFF and e.duree > 0:
            h, mn = e.duree // 3600, e.duree % 3600 // 60
            texte += f" : il reste environ {h} heure{'s' if h > 1 else ''} {mn}." if h else f" : il reste environ {mn} minutes."
        else:
            texte += "."
    return texte


def _adresse_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))             # rien n'est envoyé : on lit seulement la carte réseau choisie
        ip = s.getsockname()[0]
    except OSError:
        return "Je ne trouve pas d'adresse sur le réseau : le PC n'est peut-être pas connecté."
    finally:
        s.close()
    return f"L'adresse de ce PC sur ton réseau est {ip.replace('.', ' point ')}."


def _sites_trouves(noms=("www.google.com", "www.wikipedia.org"), attente=2.5):
    """2.23 (n° 339) : vrai si au moins un nom de site est trouvé (recherche faite à côté, 2,5 secondes au plus)."""
    trouve = threading.Event()

    def chercher(nom):
        try:
            socket.getaddrinfo(nom, 443)
            trouve.set()
        except OSError:
            pass
    fils = [threading.Thread(target=chercher, args=(n,), daemon=True) for n in noms]
    for f in fils:
        f.start()
    fin = time.monotonic() + attente
    while time.monotonic() < fin and not trouve.is_set() and any(f.is_alive() for f in fils):
        trouve.wait(0.05)
    return trouve.is_set()


def _internet():
    import jarvis_panne
    for hote, port in (("1.1.1.1", 443), ("8.8.8.8", 53), ("9.9.9.9", 443)):
        try:
            socket.create_connection((hote, port), timeout=3).close()
            jarvis_panne.signaler_connexion(True)
            if not _sites_trouves():
                return ("Ton PC est bien relié au réseau, mais il n'arrive pas à trouver les sites : c'est souvent une panne de la box "
                        "ou de l'opérateur. Éteins la box une minute, puis rallume-la.")
            return "Oui, tu es bien connecté à Internet."
        except OSError:
            continue
    jarvis_panne.signaler_connexion(False)
    return "Non, je n'arrive pas à joindre Internet. Vérifie ta box ou ton câble."


def _lire_registre(cle, nom):
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cle) as k:
        return winreg.QueryValueEx(k, nom)[0]


def _processeur():
    nom = _lire_registre(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
    nom = _motif_fixe(r"\((?:R|TM|tm|r)\)|\bCPU\b|\b\d+(?:st|nd|rd|th) Gen\b").sub("", nom)
    nom = _motif_fixe(r"\s*@.*$").sub("", nom)
    nom = " ".join(nom.split())
    return f"Ton processeur est un {nom}, avec {os.cpu_count()} threads."


def _carte_graphique():
    import jarvis_rapports
    cartes = jarvis_rapports._cartes_graphiques()
    noms = [c.get("nom") for c in cartes if c.get("nom")]
    if not noms:
        return "Je ne trouve pas ta carte graphique."
    if len(noms) == 1:
        return f"Ta carte graphique est une {noms[0]}." if not _motif_fixe(r"(?i)[aeiouy]").match(noms[0]) else \
            f"Ta carte graphique est une {noms[0]}."
    return f"Ton PC a {len(noms)} cartes graphiques : " + ", ".join(noms[:-1]) + " et " + noms[-1] + "."


def _windows():
    build = int(_lire_registre(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber"))
    nom = "Windows 11" if build >= 22000 else "Windows 10"
    try:
        version = _lire_registre(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "DisplayVersion")
    except OSError:
        version = ""
    return f"Tu as {nom}" + (f", version {version}" if version else "") + f", numéro de build {build}."


def _ecran():
    u = ctypes.windll.user32
    texte = f"Ton écran fait {u.GetSystemMetrics(0)} sur {u.GetSystemMetrics(1)} pixels"
    try:
        echelle = round(u.GetDpiForSystem() * 100 / 96)
        texte += f", avec un affichage à {echelle} pour cent"
    except Exception:
        pass
    nb = u.GetSystemMetrics(80)
    return texte + (f". Tu as {nb} écrans." if nb > 1 else ".")


_PC_VERBES = r"\b(?:ouvre|ferme|lance|nettoie|vide|supprime|formate|ejecte|cherche|trouve|deplace|copie|range)\b"


# 2.17 (objectif 17) : « est-ce que ton assistant marche », « tu es relié à une IA » : Internet et l'assistant distant
# sont deux choses, dites séparément. Aucune question n'est envoyée à l'assistant pour le savoir.
_ASSISTANT = r"(?:assistant(?: distant| externe| en ligne| de secours)?|ia|intelligence artificielle|claude|gemini|chatgpt|groq)"
_ETAT_ASSISTANT = re.compile(
    r"^(?:est[- ]ce que |dis[- ]moi si |sais[- ]tu si )?(?:ton |ta |l'|le |la |mon |notre |une? )?" + _ASSISTANT +
    r" (?:marche|fonctionne|repond|est (?:la|disponible|branchee?|connectee?|reliee?|en panne|joignable|en ligne|active?|installee?))"
    r"(?: encore| bien| en ce moment| actuellement| la| toujours)*$"
    r"|^(?:est[- ]ce que )?(?:tu es|es[- ]tu|t'es|tu as|as[- ]tu) (?:bien |toujours )?(?:reliee? a|connectee? a|branchee? a|acces a) ?"
    r"(?:une? |ton |ta |l'|la |le )?" + _ASSISTANT + r"$"
    r"|^(?:est[- ]ce que )?(?:tu as|as[- ]tu) (?:une? |ton |ta )" + _ASSISTANT + r"(?: de branchee?| branchee?| disponible| qui marche)?$")
_ETAT_MICRO = re.compile(r"^(?:est[- ]ce que |dis[- ]moi si |sais[- ]tu si )(?:mon |le |ton )?micro(?:phone)? (?:est |n'est pas )?(?:bien )?"
                         r"(?:coupe|desactive|bloque|autorise|refuse|interdit|active|eteint|muet)(?: par windows| dans windows)?$"
                         r"|^(?:est[- ]ce que )?windows (?:bloque|autorise|refuse|interdit) (?:mon |le |ton )?micro(?:phone)?$")
lecture_confidentialite_micro = None       # essais : fonction() -> « refuse », « autorise » ou None


def _etat_assistant():
    vous = _vous()
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Avec ce profil, je n'utilise aucun assistant : je réponds seul, avec ce que je sais faire sur ce PC."
    except Exception:
        pass
    claude = _claude_installe()
    try:
        import jarvis_assistants
        autre = bool(jarvis_assistants.disponible())
    except Exception:
        autre = False
    try:
        import jarvis_panne
        internet = bool(jarvis_panne.internet_ok())
    except Exception:
        internet = None
    reseau = "" if internet is None else " Internet marche." if internet else " Internet ne répond pas non plus."
    if not claude and not autre:
        return ("Aucun assistant n'est branché : je réponds seul, avec ce que je sais faire sur ce PC." + reseau +
                (" Pour en brancher un, ouvrez les Réglages." if vous else " Pour en brancher un, ouvre les Réglages."))
    nom = "Claude est branché" if claude else "Un assistant de secours est branché"
    if internet is False:
        return (nom + ", mais Internet ne répond pas : il ne peut pas me répondre pour l'instant. Les commandes de l'ordinateur "
                "marchent toujours.")
    return (nom + (" et Internet marche." if internet else ".") + " Je ne sais pas s'il répondra avant de lui poser une question : "
            + ("s'il ne répond pas, je vous dirai pourquoi." if vous else "s'il ne répond pas, je te dirai pourquoi."))


def _etat_micro():
    import sys
    lire = lecture_confidentialite_micro
    if lire is None and not ("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI")):
        lire = getattr(sys.modules.get("jarvis_claude"), "_confidentialite_micro", None)
    try:
        etat = lire() if lire else None
    except Exception:
        etat = None
    if etat == "refuse":
        return ("Windows bloque le micro pour les applications. Ouvre Paramètres, Confidentialité et sécurité, Microphone, et "
                "autorise les applications de bureau. Je n'y change rien moi-même.")
    if etat == "autorise":
        return ("Windows autorise le micro. Si je réponds quand tu me parles, c'est qu'il marche ; je ne vois pas l'état d'un "
                "bouton de coupure placé sur le micro ou le casque.")
    return "Je n'arrive pas à lire l'autorisation du micro dans Windows. Regarde dans Paramètres, Confidentialité et sécurité, Microphone."


def _systeme(s):
    if _ETAT_ASSISTANT.fullmatch(s):
        return _etat_assistant()
    if _ETAT_MICRO.fullmatch(s):
        return _etat_micro()
    if re.search(_PC_VERBES, s):
        return None
    if re.search(r"\b(?:combien (?:il (?:me |nous )?reste |(?:me |nous )?reste[- ]t[- ]il )?d(?:e place|'espace)"
                 r"(?: (?:me |nous )?reste(?:[- ]t[- ]il)?)? sur (?:mon|notre|le|cet?|l')\s*(?:ordinateur|ordi|pc|disque))\b", s):
        return _disque()
    if re.search(r"\b(?:espace disque|espace libre|place (?:libre|disponible|sur le disque|qu'il (?:me )?reste)|"
                 r"stockage|disque dur|disque c|le disque)\b", s) \
            and _motif_fixe(r"\b(?:reste|libre|disponible|combien|plein|occupe|quel(?:le)?)\b").search(s):
        return _disque()
    # 2.17 : « combien de mémoire est utilisée », « ma RAM est pleine ? » (sans « vive ») ; « ta mémoire » reste celle de Jarvis
    if (_motif_fixe(r"\b(?:memoire vive|ram)\b").search(s) or _motif_fixe(r"\b(?:combien de|la|de) memoire\b(?! de toi| que tu)").search(s)
            or _motif_fixe(r"\bmemoire (?:du|de l'|de mon) (?:pc|ordi\w*)\b").search(s)) \
            and _motif_fixe(r"\b(?:combien|utilise\w*|libre|j'ai|ai[- ]je|occupe\w*|reste|quelle?|taille|consomm\w*|plein\w*)\b").search(s) \
            and not _motif_fixe(r"\b(?:charge|temperature|ta memoire|tes souvenirs|retien\w*|souvien\w*|efface\w*|oublie\w*)\b").search(s) \
            and (_motif_fixe(r"\b(?:memoire vive|ram)\b").search(s) or not re.search(
                r"\b(?:tu|te|ta|tes|ton|jarvis|cle|usb|disque|telephone|portable|carte|sd|clef|qu'est[- ]ce qui|quel programme|"
                r"le plus)\b", s)):
        return _memoire()
    if _motif_fixe(r"\b(?:depuis (?:combien de temps|quand)|combien de temps)\b.*\b(?:pc|ordinateur|ordi|machine)\b.*\b(?:allume|demarre|marche|tourne)\b").search(s) \
            or _motif_fixe(r"\b(?:uptime|duree d'allumage)\b").search(s):
        return _allume()
    if _motif_fixe(r"\b(?:batterie|autonomie)\b").search(s) and _motif_fixe(r"\b(?:niveau|combien|reste|quel(?:le)?|charge|pourcentage|etat|est[- ]elle|%)\b").search(s) \
            and not _motif_fixe(r"\b(?:telephone|tablette|manette|casque|souris|clavier|telecommande|montre|capteurs?|detecteurs?|sondes?)\b").search(s):
        return _batterie()
    if _motif_fixe(r"\badresse ip\b|\bmon ip\b|\bip locale\b").search(s) and not _motif_fixe(r"\b(?:publique|externe|internet|exterieure)\b").search(s):
        return _adresse_ip()
    if _motif_fixe(r"\b(?:faire|lancer|effectuer|fais|lance|effectue) (?:une |la )?recherche (?:sur (?:l')?)?(?:internet|le web|google)\W*$").search(s):
        return "Que veux-tu chercher ? Dis « cherche sur Internet » suivi du sujet."
    if re.search(r"\b(?:suis[- ]je|je suis|on est|est[- ]ce que (?:je suis|on est|j'ai)|j'ai)\b.*\binternet\b|"
                 r"\binternet\b.*\b(?:marche|fonctionne|coupe|disponible)\b|\by a[- ]t[- ]il internet\b|\bconnexion internet\b|"
                 # 2.17 (objectif 17) : la question posée à Jarvis lui-même (« est-ce que tu as internet », « tu es connecté à internet »)
                 r"\b(?:tu as|as[- ]tu|tu captes|tu es|es[- ]tu|t'es)\b.{0,24}\binternet\b|\b(?:tu es|es[- ]tu|t'es) en ligne\b|"
                 # 2.17 (après le corpus C) : « le wifi ne marche plus », « mon wifi marche pas » : Jarvis vérifie la connexion
                 r"\b(?:le |mon |ma |notre )?(?:wi-?fi|wifi|connexion)\b.{0,12}\b(?:ne )?(?:marche|fonctionne|repond)\w* (?:pas|plus)\b|"
                 r"\b(?:le |mon |notre )?(?:wi-?fi|wifi)\b.{0,8}\b(?:est )?(?:coupe|en panne|mort|plante)\b", s) \
            and not _motif_fixe(r"\b(?:freebox|box|debit|vitesse|test|recherche|chercher|trouver)\b").search(s):
        return _internet()
    if _motif_fixe(r"\bquel(?:le)?\b.*\b(?:processeur|cpu)\b|\b(?:j'ai|ai[- ]je)\b.*\b(?:processeur|cpu)\b").search(s) \
            and not _motif_fixe(r"\b(?:charge|utilise|temperature|pour cent|%|sollicite)\b").search(s):
        return _processeur()
    if _motif_fixe(r"\b(?:quelle|quel|j'ai|ai[- ]je)\b.*\b(?:carte graphique|gpu|carte video)\b").search(s):
        return _carte_graphique()
    if _motif_fixe(r"\b(?:quelle?|sous quel(?:le)?|j'ai|ai[- ]je)\b.*\bwindows\b").search(s) and _motif_fixe(r"\b(?:version|windows 10|windows 11|quel windows|sous quel)\b").search(s):
        return _windows()
    if _motif_fixe(r"\b(?:resolution|taille)\b.*\becran\b|\becran\b.*\bresolution\b|\bquelle?\b.*\bresolution\b").search(s):
        return _ecran()
    if _motif_fixe(r"\b(?:nom|comment s'appelle)\b.*\b(?:mon|ce|cet|de mon|de ce)\b.*\b(?:pc|ordinateur|ordi)\b").search(s) \
            and not _motif_fixe(r"\b(?:change|renomme|appelle[- ]le|s'appelle (?:maintenant|desormais))\b").search(s):
        nom = os.environ.get("COMPUTERNAME")
        return f"Ce PC s'appelle {nom}." if nom else None
    if _motif_fixe(r"\bnom d'utilisateur\b|\bquel compte\b.*\bwindows\b|\bsous quel compte\b").search(s):
        nom = os.environ.get("USERNAME")
        return f"Tu es connecté à Windows avec le compte {nom}." if nom else None
    return None


# ---------- Le ciel : soleil et lune ----------

def _soleil_minutes(d, lat, lon):
    """(lever, coucher) en minutes depuis minuit, heure locale du PC ; None s'il n'y a ni lever ni coucher (formules de la NOAA)."""
    n = d.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    equation = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                         - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(lat)
    cos_h = math.cos(math.radians(90.833)) / (math.cos(phi) * math.cos(decl)) - math.tan(phi) * math.tan(decl)
    if not -1 <= cos_h <= 1:
        return None
    h = math.degrees(math.acos(cos_h))
    midi_local = datetime.datetime(d.year, d.month, d.day, 12).astimezone()
    decalage = midi_local.utcoffset().total_seconds() / 60
    return 720 - 4 * (lon + h) - equation + decalage, 720 - 4 * (lon - h) - equation + decalage


def _heure_dite(minutes):
    minutes = int(round(minutes)) % 1440
    h, m = divmod(minutes, 60)
    return f"{h} heure{'s' if h > 1 else ''}" + (f" {m}" if m else "")


def _ville():
    import jarvis_commandes
    return jarvis_commandes.VILLE_DEFAUT


def _soleil(s):
    lever = _motif_fixe(r"\b(?:se leve|lever|leve)\b").search(s)
    coucher = _motif_fixe(r"\b(?:se couche|coucher|couche)\b").search(s)
    if not (_motif_fixe(r"\bsoleil\b").search(s) and (lever or coucher)):
        return None
    nom, lat, lon = _ville()
    d = datetime.date.today()
    quand = "aujourd'hui"
    if _motif_fixe(r"\bapres[- ]demain\b").search(s):
        d, quand = d + datetime.timedelta(days=2), "après-demain"
    elif _motif_fixe(r"\bdemain\b").search(s):
        d, quand = d + datetime.timedelta(days=1), "demain"
    elif _motif_fixe(r"\bhier\b").search(s):
        d, quand = d - datetime.timedelta(days=1), "hier"
    heures = _soleil_minutes(d, lat, lon)
    if not heures:
        return f"À {nom}, le soleil ne se lève ou ne se couche pas {quand}."
    maintenant = datetime.datetime.now().hour * 60 + datetime.datetime.now().minute if d == datetime.date.today() else None
    morceaux = []
    if lever:
        verbe = "s'est levé" if maintenant is not None and maintenant > heures[0] else "se lève" if d >= datetime.date.today() else "s'était levé"
        morceaux.append(f"le soleil {verbe} vers {_heure_dite(heures[0])}")
    if coucher:
        verbe = "s'est couché" if maintenant is not None and maintenant > heures[1] else "se couche" if d >= datetime.date.today() else "s'était couché"
        morceaux.append(f"{'il' if lever else 'le soleil'} {verbe} vers {_heure_dite(heures[1])}")
    return f"À {nom}, {quand}, " + " et ".join(morceaux) + "."


_SYNODIQUE = 29.530588853
_PHASES = [(1.85, "nouvelle lune"), (5.54, "premier croissant"), (9.22, "premier quartier"),
           (12.91, "lune gibbeuse croissante"), (16.61, "pleine lune"), (20.30, "lune gibbeuse décroissante"),
           (23.99, "dernier quartier"), (27.68, "dernier croissant"), (99, "nouvelle lune")]


def _age_lune(moment=None):
    """Âge de la lune en jours depuis la dernière nouvelle lune (valeur moyenne : à un jour près)."""
    moment = moment or datetime.datetime.now(datetime.timezone.utc)
    reference = datetime.datetime(2000, 1, 6, 18, 14, tzinfo=datetime.timezone.utc)
    return ((moment - reference).total_seconds() / 86400) % _SYNODIQUE


def _lune(s):
    if not _motif_fixe(r"\blune\b").search(s):
        return None
    age = _age_lune()
    m = _motif_fixe(r"\bprochaine (pleine|nouvelle) lune\b|\bquand (?:est|sera) la (?:prochaine )?(pleine|nouvelle) lune\b").search(s)
    if m:
        cible = 14.765 if (m.group(1) or m.group(2)) == "pleine" else 0.0
        reste = (cible - age) % _SYNODIQUE
        nom_phase = f"{m.group(1) or m.group(2)} lune"
        if reste < 1 or reste > _SYNODIQUE - 1:
            return f"C'est la {nom_phase} aujourd'hui, à un jour près."
        d = datetime.date.today() + datetime.timedelta(days=round(reste))
        return f"La prochaine {nom_phase} sera vers le {_date_longue(d)}, dans environ {round(reste)} jours."
    if re.search(r"\b(?:phase|quelle lune|quelle est la lune|lune (?:ce soir|aujourd'hui|en ce moment)|age (?:de|a) la lune|"
                 r"quel age a la lune|c'est la pleine lune|est[- ]ce la pleine lune)\b", s):
        phase = next(nom for limite, nom in _PHASES if age < limite)
        eclairee = round((1 - math.cos(2 * math.pi * age / _SYNODIQUE)) / 2 * 100)
        return f"Phase de la lune aujourd'hui : {phase}, environ {eclairee} pour cent éclairée (à un jour près)."
    return None


# ---------- Météo plus fine (Open-Meteo, comme la météo de base) ----------

_CIEL = {0: "ciel dégagé", 1: "ciel peu nuageux", 2: "ciel partiellement nuageux", 3: "ciel couvert",
         45: "brouillard", 48: "brouillard givrant", 51: "bruine légère", 53: "bruine", 55: "bruine forte",
         56: "bruine verglaçante", 57: "bruine verglaçante", 61: "pluie faible", 63: "pluie", 65: "forte pluie",
         66: "pluie verglaçante", 67: "pluie verglaçante", 71: "neige faible", 73: "neige", 75: "fortes chutes de neige",
         77: "neige en grains", 80: "averses", 81: "averses", 82: "fortes averses", 85: "averses de neige",
         86: "fortes averses de neige", 95: "orages", 96: "orages avec grêle", 99: "orages avec grêle"}
_MOT_METEO = re.compile(r"\b(?:pleuvoir|pleut|pleuvra|parapluie|impermeable|pluie|neiger|neige|neigera|orage|orages|"
                        r"vent|rafales?|temperature|degres|froid|chaud|frais|ressenti|dehors|il (?:fait|fera|va faire) combien(?! (?:de |d')(?!degres))|"
                        r"combien (?:il|qu'il) (?:fait|fera|va faire)|meteo|quel temps|temps (?:fait|qu'il)|"
                        r"previsions?)\b")
_MOMENTS = {"apres-midi": (15, "cet après-midi", "demain après-midi"), "matin": (8, "ce matin", "demain matin"),
            "midi": (12, "à midi", "demain midi"), "soir": (21, "ce soir", "demain soir")}


def _jour_cible(s):
    """Nombre de jours à partir d'aujourd'hui, et comment le dire ; None si la demande vise plusieurs jours."""
    if _motif_fixe(r"\bapres[- ]demain\b").search(s):
        return 2, "Après-demain"
    if _motif_fixe(r"\bdemain\b").search(s):
        return 1, "Demain"
    aujourdhui = datetime.date.today()
    for i, nom in enumerate(_JOURS_SANS):
        if re.search(r"\b" + nom + r"\b", s):
            ecart = (i - aujourdhui.weekday()) % 7
            return ecart, ("Aujourd'hui" if ecart == 0 else _maj(nom))
    return 0, "Aujourd'hui"


def _meteo(s, brut):
    if not _MOT_METEO.search(s) or _motif_fixe(r"\b(?:ouvre|lance|cherche|recherche|site|page|rappelle|minuteur|reveil|musique)\b").search(s):
        return None
    # 2.17 (corpus C) : « la température de ma carte graphique » recevait la météo : le matériel n'est pas le temps qu'il fait
    if re.search(r"\b(?:carte graphique|gpu|processeur|cpu|puce|pc|ordinateur|ordi|disque|batterie|composants?|"
                 r"cuisson|four|frigo|congelateur|eau du bain|aquarium|bebe|fievre)\b", s) \
            and not _motif_fixe(r"\b(?:dehors|exterieur|meteo|quel temps|il fait|ville|demain|ce soir|aujourd'hui)\b").search(s):
        return None
    pluie = _motif_fixe(r"\b(?:pleuvoir|pleut|pleuvra|parapluie|impermeable|risque de pluie|de la pluie|neiger|neigera|orage|orages)\b").search(s)
    vent = _motif_fixe(r"\b(?:vent|rafales?)\b").search(s)
    temp = re.search(r"\b(?:temperature|ressenti|dehors|exterieur|il (?:fait|fera|va faire) combien(?! (?:de |d')(?!degres))|"
                     r"combien (?:il|qu'il) (?:fait|fera|va faire)|fait[- ]il (?:froid|chaud|frais|doux|bon))\b", s) \
        and not re.search(r"\b(?:meteo|quel temps|chauffage|clim|climatisation|pc|ordinateur|processeur|cpu|piece|salon|chambre|"
                          r"(?:ma|mon|sa|ta) temperature)\b", s)
    semaine = _motif_fixe(r"\b(?:semaine|week[- ]?end)\b").search(s) and _motif_fixe(r"\b(?:meteo|temps|previsions?|pluie|pleuvoir)\b").search(s)
    moment = next((k for k in _MOMENTS if re.search(r"\b" + k.replace("-", "[- ]") + r"\b", s)), None) \
        if re.search(r"\b(?:meteo|quel temps|temps (?:fait|qu'il)|pleuvoir|pleut|froid|chaud|il (?:fait|fera|va faire) combien(?! (?:de |d')(?!degres))|"
                     r"combien (?:il|qu'il) (?:fait|fera|va faire))\b", s) else None
    jour_precis = re.search(r"\b(?:" + "|".join(_JOURS_SANS) + r")\b", s) and _motif_fixe(r"\b(?:meteo|quel temps|temps)\b").search(s)
    if not (pluie or vent or temp or semaine or moment or jour_precis):
        return None
    if semaine and _motif_fixe(r"\bsemaine prochaine\b").search(s):
        return None                                   # au-delà des 7 jours prévus : pour Claude
    import jarvis_commandes as c
    import jarvis_comprendre
    ville = jarvis_comprendre._contexte_meteo(brut)[0] or None
    try:
        lieu = c._lieu(ville)
        if lieu is None:
            return None
        nom, lat, lon = lieu
        d = c._json("https://api.open-meteo.com/v1/forecast?" f"latitude={lat}&longitude={lon}"
                    "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,wind_gusts_10m"
                    "&hourly=temperature_2m,weather_code,precipitation_probability"
                    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
                    "precipitation_sum,snowfall_sum,wind_speed_10m_max,wind_gusts_10m_max"
                    "&timezone=auto&forecast_days=7")
    except Exception:
        return "Je n'arrive pas à joindre le service météo pour le moment. Réessaie dans un instant."
    q, jours = d["daily"], d["daily"]["time"]

    def val(cle, i):
        v = q[cle][i] if i < len(q[cle]) else None
        return v

    def jour_nom(i):
        return JOURS[datetime.date.fromisoformat(jours[i]).weekday()]

    if semaine:
        if _motif_fixe(r"\bweek[- ]?end\b").search(s):
            indices = [i for i in range(len(jours)) if datetime.date.fromisoformat(jours[i]).weekday() >= 5]
            debut = "Ce week-end"
        else:
            indices = list(range(len(jours)))
            debut = "Cette semaine"
        if not indices:
            return None
        parties = []
        for i in indices:
            ciel = _CIEL.get(val("weather_code", i), "temps variable")
            lib = "aujourd'hui" if i == 0 else "demain" if i == 1 else jour_nom(i)
            parties.append(f"{lib} {ciel}, de {c._arrondi(val('temperature_2m_min', i))} à "
                           f"{c._degres(val('temperature_2m_max', i))}")
        pire = max(indices, key=lambda i: val("precipitation_probability_max", i) or 0)
        probabilite = val("precipitation_probability_max", pire) or 0
        nom_pire = "aujourd'hui" if pire == 0 else "demain" if pire == 1 else jour_nom(pire)
        fin = (f" Le jour le plus pluvieux : {nom_pire}, "
               f"avec {c._arrondi(probabilite)} pour cent de risque de pluie.") if probabilite >= 50 else ""
        return f"{debut} à {nom} : " + " ; ".join(parties) + "." + fin
    n, quand = _jour_cible(s)
    if n >= len(jours):
        return None
    if moment:
        heure, ce, demain = _MOMENTS[moment]
        if n == 1 and "demain" not in ce:
            ce = demain
        elif n > 1:
            ce = f"{jour_nom(n)} {moment}"
        cle = f"{jours[n]}T{heure:02d}:00"
        try:
            i = d["hourly"]["time"].index(cle)
        except ValueError:
            return None
        pp = d["hourly"]["precipitation_probability"][i]
        reponse = (f"{_maj(ce)} à {nom}, vers {heure} heures : {_CIEL.get(d['hourly']['weather_code'][i], 'temps variable')}, "
                   f"{c._degres(d['hourly']['temperature_2m'][i])}")
        return reponse + (f". Risque de pluie de {c._arrondi(pp)} pour cent." if pp is not None else ".")
    cur = d["current"]
    if pluie:
        neige = _motif_fixe(r"\bneig").search(s)
        orage = _motif_fixe(r"\borage").search(s)
        if neige:
            cm = val("snowfall_sum", n) or 0
            return (f"{quand} à {nom}, oui, de la neige est prévue : environ {_p.dire_nombre(round(cm, 1))} centimètres."
                    if cm >= 0.1 else f"{quand} à {nom}, aucune neige n'est prévue.")
        if orage:
            code = val("weather_code", n)
            return (f"{quand} à {nom}, oui, des orages sont prévus." if code in (95, 96, 99)
                    else f"{quand} à {nom}, aucun orage n'est prévu.")
        pp = val("precipitation_probability_max", n)
        if pp is None:
            return "Je n'ai pas de prévision de pluie pour ce jour."
        mm = val("precipitation_sum", n) or 0
        cumul = f", environ {_p.dire_nombre(round(mm, 1))} millimètres" if mm >= 0.5 else ""
        verdict = "oui, il devrait pleuvoir" if pp >= 60 else "il pourrait pleuvoir" if pp >= 30 else "non, peu de risque de pluie"
        if _motif_fixe(r"\b(?:parapluie|impermeable)\b").search(s):
            conseil = ("Oui, prends un parapluie. " if pp >= 40 else "Pas besoin de parapluie. ") if not _vous() \
                else ("Oui, prenez un parapluie. " if pp >= 40 else "Pas besoin de parapluie. ")
            return f"{conseil}{quand} à {nom}, risque de pluie de {c._arrondi(pp)} pour cent{cumul}."
        return f"{quand} à {nom}, {verdict} : risque de pluie de {c._arrondi(pp)} pour cent{cumul}."
    if vent:
        if n == 0:
            v, r = cur["wind_speed_10m"], cur.get("wind_gusts_10m")
        else:
            v, r = val("wind_speed_10m_max", n), val("wind_gusts_10m_max", n)
        force = "faible" if v < 20 else "modéré" if v < 40 else "assez fort" if v < 60 else "fort"
        rafales = f", avec des rafales jusqu'à {c._arrondi(r)} kilomètres heure" if r and r - v >= 10 else ""
        return (f"{quand} à {nom}, le vent est {force} : {c._arrondi(v)} kilomètres heure{rafales}."
                if n == 0 else f"{quand} à {nom}, le vent sera {force}, jusqu'à {c._arrondi(v)} kilomètres heure{rafales}.")
    if n == 0 and (temp or jour_precis is None):
        t, r = cur["temperature_2m"], cur["apparent_temperature"]
        ressenti = r if r is not None else t
        qualite = ("très froid" if ressenti < 0 else "froid" if ressenti < 8 else "frais" if ressenti < 15
                   else "doux" if ressenti < 22 else "agréable" if ressenti < 28 else "chaud" if ressenti < 35 else "très chaud")
        suite = f", ressenti {c._arrondi(r)}" if r is not None and abs(r - t) >= 2 else ""
        return f"À {nom}, il fait {c._degres(t)}{suite}. C'est {qualite}."
    ciel = _CIEL.get(val("weather_code", n), "temps variable")
    pp = val("precipitation_probability_max", n)
    return (f"{quand} à {nom} : {ciel}, de {c._arrondi(val('temperature_2m_min', n))} à "
            f"{c._degres(val('temperature_2m_max', n))}."
            + (f" Risque de pluie de {c._arrondi(pp)} pour cent." if pp is not None else ""))


# ---------- Conversation ----------

_BLAGUES = [
    "Pourquoi les plongeurs plongent-ils toujours en arrière ? Parce que sinon, ils tombent dans le bateau.",
    "Que dit un geek quand il a froid ? Il ferme les fenêtres... enfin, les Windows.",
    "Quel est le comble pour un électricien ? De ne pas être au courant.",
    "Pourquoi l'ordinateur est-il allé chez le médecin ? Parce qu'il avait un virus.",
    "Quel est le comble pour un jardinier ? De raconter des salades.",
    "Que dit un zéro à un huit ? Sympa, ta ceinture !",
    "Pourquoi les astronautes n'ont-ils pas d'amis dans l'espace ? Parce qu'il manque d'atmosphère.",
    "Quel est l'animal le plus rapide ? Le pou, parce qu'il est toujours en tête.",
    "Pourquoi le livre de maths est-il triste ? Parce qu'il a trop de problèmes.",
    "Que fait une fraise sur un cheval ? Tagada, tagada.",
    "Comment appelle-t-on un boomerang qui ne revient pas ? Un bâton.",
    "Quel est le comble pour un cordonnier ? D'être mal chaussé.",
    "Que dit-on à un ordinateur qui fait des siennes ? Redémarre, ça ira mieux.",
    "Pourquoi les oiseaux volent-ils vers le sud ? Parce que c'est trop loin à pied.",
    "Que dit une maman kangourou quand il pleut ? Vite, tous les enfants dans la poche !",
    "Quel est le comble pour un boulanger ? De se faire rouler dans la farine.",
    "Qu'est-ce qui est jaune et qui attend ? Jonathan.",
    "Quel est le comble pour un informaticien ? De retrouver ses fichiers dans la corbeille.",
]
_DEVINETTES = [
    ("Je suis toujours devant toi, mais on ne peut jamais me voir. Qui suis-je ?", "L'avenir."),
    ("Plus on m'enlève, plus je deviens grand. Qui suis-je ?", "Un trou."),
    ("J'ai des villes mais pas de maisons, des montagnes mais pas d'arbres, de l'eau mais pas de poissons. Qui suis-je ?",
     "Une carte."),
    ("Je parle sans bouche et j'entends sans oreilles. Qui suis-je ?", "Un écho."),
    ("Qu'est-ce qui a des touches mais n'ouvre aucune porte ?", "Un clavier, ou un piano."),
    ("Plus il y en a, moins on voit. Qu'est-ce que c'est ?", "L'obscurité."),
    ("Qu'est-ce qui monte et qui descend sans bouger ?", "Un escalier."),
    ("Qu'est-ce qui appartient à toi, mais que les autres utilisent plus que toi ?", "Ton prénom."),
    ("Qu'est-ce qui est plein de trous et qui pourtant retient l'eau ?", "Une éponge."),
    ("Qu'est-ce qui court sans jamais avoir de jambes ?", "L'eau d'une rivière."),
]
_PROVERBES = [
    "Petit à petit, l'oiseau fait son nid.", "Qui ne tente rien n'a rien.", "Rome ne s'est pas faite en un jour.",
    "Les petits ruisseaux font les grandes rivières.", "Mieux vaut tard que jamais.", "Après la pluie, le beau temps.",
    "Tout vient à point à qui sait attendre.", "La nuit porte conseil.", "Aide-toi, le ciel t'aidera.",
    "C'est en forgeant qu'on devient forgeron.", "L'union fait la force.", "Chaque chose en son temps.",
    "Qui sème le vent récolte la tempête.", "Pierre qui roule n'amasse pas mousse.",
]
_FAITS = [
    "Le miel, bien conservé, ne se périme pratiquement pas : il contient très peu d'eau et il est naturellement acide.",
    "Les pieuvres ont trois cœurs : deux pour leurs branchies, un pour le reste du corps.",
    "Sur Vénus, un jour dure plus longtemps qu'une année : elle tourne sur elle-même en environ 243 jours terrestres, "
    "et fait le tour du Soleil en environ 225.",
    "Les wombats produisent des crottes en forme de cubes.",
    "La tour Eiffel peut s'allonger de quelques centimètres en été, à cause de la dilatation du métal.",
    "Une journée sur Mars dure environ 24 heures et 40 minutes.",
    "Le bananier n'est pas un arbre : c'est une immense plante herbacée.",
    "Les abeilles indiquent à leurs compagnes où trouver les fleurs en dansant.",
    "Les girafes ont sept vertèbres dans le cou, comme les humains, mais beaucoup plus longues.",
    "Le plus petit os du corps humain est l'étrier, dans l'oreille : il mesure environ trois millimètres.",
    "La lumière du Soleil met environ huit minutes et vingt secondes pour arriver jusqu'à la Terre.",
    "La peau de l'ours polaire est noire : sa fourrure paraît blanche, mais elle est en réalité translucide.",
]
_COMPLIMENTS = [
    "Tu as une qualité rare : tu te poses des questions et tu cherches à comprendre. C'est très bien.",
    "Tu prends le temps de faire les choses sérieusement, et ça se voit.",
    "Tu as le sens du détail, c'est une vraie force.",
    "Tu es persévérant : quand quelque chose ne marche pas, tu insistes jusqu'à ce que ça marche.",
    "Ta curiosité est contagieuse. Continue comme ça.",
]
_deja = {"blague": [], "devinette": [], "proverbe": [], "fait": [], "compliment": []}
_devinette_en_cours = {"reponse": None, "moment": 0.0}


def _piocher(nom, liste):
    """Un élément au hasard, sans répéter avant d'avoir tout vu."""
    vus = _deja[nom]
    restants = [i for i in range(len(liste)) if i not in vus] or list(range(len(liste)))
    if len(restants) == len(liste):
        vus.clear()
    i = random.choice(restants)
    vus.append(i)
    return liste[i]


def _compliment_vous(texte):
    return texte.replace("Tu as", "Vous avez").replace("Tu prends", "Vous prenez").replace("tu te poses", "vous vous posez") \
        .replace("tu cherches", "vous cherchez").replace("Tu es", "Vous êtes").replace("tu insistes", "vous insistez") \
        .replace("quand quelque chose ne marche pas, tu", "quand quelque chose ne marche pas, vous") \
        .replace("Ta curiosité", "Votre curiosité").replace("Continue", "Continuez")


def _conseil_capture(hote, instant):
    # L'aide se poursuit tant que les questions se suivent, sans stocker leur texte.
    dernier, tour = getattr(hote, "_aide_capture", (None, 0))
    if dernier is None or not 0 <= instant - dernier <= 180:
        tour = 0
    conseils = (
        "Dans les paramètres Son de Windows, sous Entrée, vérifier le micro choisi et la jauge en parlant.",
        "Vérifier le bouton de coupure du casque et le gain du micro, sans changer le volume des haut-parleurs.",
        "Faire un essai avec l’Enregistreur de sons de Windows pour comparer avec ce que je reçois.",
    )
    hote._aide_capture = (instant, tour + 1)
    return conseils[tour] if tour < len(conseils) else ""


def _diagnostic_capture():
    """Lecture passive, valable également quand la question est tapée au clavier."""
    import sys, time
    hote = sys.modules.get("__main__")
    if not hasattr(hote, "_etat_capture"):
        hote = sys.modules.get("jarvis_claude")
    if getattr(hote, "micro_coupe", False):
        return "Mon écoute est coupée. Je n'ai modifié aucun réglage."
    bloc, signal, perte = getattr(hote, "_etat_capture", (None, None, None))
    instant = time.monotonic()
    if bloc is None:
        return _tu("Je ne peux pas confirmer que ton micro fonctionne. Je n'ai pas encore de mesure.",
                   "Je ne peux pas confirmer que votre micro fonctionne. Je n'ai pas encore de mesure.")
    if not 0 <= instant - bloc <= 3:
        return "Je n'ai pas reçu de bloc audio récent. Vérifions le micro sélectionné et les autorisations Windows."
    faible = getattr(sys.modules.get("jarvis_conversation"), "derniere_voix_faible", None)
    aide = ""
    niveaux = getattr(hote, "_niveaux_capture", ())
    recents = [n for t, n in niveaux.copy() if 0 <= instant - t <= 10] if niveaux else []
    crete = max(recents, default=0)
    # Repère d'assistance uniquement. Une pièce silencieuse ne prouve pas une panne.
    if len(recents) >= 10 and 0 < crete <= 0.08:
        pourcent = f"{100 * crete:.1f}".replace(".", ",") if crete >= 0.001 else "moins de 0,1"
        aide = _tu(" Ton micro capte très faiblement.", " Votre micro capte très faiblement.")
        aide += f" Le pic récent atteint {pourcent} % du signal maximal. Ce chiffre ne mesure pas le volume réglé dans Windows."
    elif faible is not None and 0 <= instant - faible <= 30:
        aide = " La voix captée est faible."
    if aide and signal is not None and 0 <= instant - signal <= 10:
        aide = (aide + " " + _conseil_capture(hote, instant)).rstrip()
    if perte is not None and 0 <= instant - perte <= 30:
        return "Je reçois du son, mais j'ai détecté des pertes audio dans les 30 dernières secondes." + aide
    if aide and signal is not None and 0 <= instant - signal <= 10:
        return "Je reçois un signal." + aide
    if signal is None or not 0 <= instant - signal <= 10:
        return "Le micro envoie des données, mais le dernier échantillon est silencieux. Essaie de parler près du micro."
    return "Je reçois des données du micro et j'ai détecté un signal sonore dans les 10 dernières secondes."


def _conversation(s):
    if _devinette_en_cours["reponse"] and time.time() - _devinette_en_cours["moment"] < 300 \
            and re.fullmatch(r"(?:la reponse|donne[- ]moi la reponse|dis[- ]moi la reponse|je donne ma langue au chat|"
                             r"je (?:ne )?sais pas|aucune idee|j'abandonne|alors|et la reponse)", s):
        reponse = _devinette_en_cours["reponse"]
        _devinette_en_cours["reponse"] = None
        return f"La réponse : {reponse}"
    if re.fullmatch(r"(?:merci(?: beaucoup| bien| infiniment| mille fois)?(?: jarvis)?|je te remercie|je vous remercie|"
                    r"(?:ok|super|parfait|top|genial|d'accord|tres bien) merci|c'est gentil)", s):
        return random.choice(["Avec plaisir.", "De rien.", "Pas de souci."]) if not _vous() \
            else random.choice(["Avec plaisir.", "Je vous en prie.", "De rien."])
    if re.fullmatch(r"(?:comment (?:ca va|vas[- ]tu|tu vas|allez[- ]vous)|ca va(?: bien)?|tu vas bien|vous allez bien|"
                    r"ca va jarvis|la forme)(?: aujourd'hui| ce matin| ce soir)?", s):
        return _tu("Très bien, merci ! Et toi ?", "Très bien, merci ! Et vous ?")
    if re.fullmatch(r"(?:qui es[- ]tu|tu es qui|tu es quoi|qui est jarvis|c'est quoi jarvis|qu'est[- ]ce que tu es|"
                    r"comment tu t'appelles|comment t'appelles[- ]tu|tu t'appelles comment|quel est ton nom|presente[- ]toi|"
                    r"presentez[- ]vous|comment vous appelez[- ]vous|qui etes[- ]vous)", s):
        return __import__("jarvis_nom_appel").se_presenter(("Je m'appelle Jarvis, ton assistant vocal. Je tourne sur ton PC : je réponds à l'heure, à la météo, aux "
                "calculs, je gère tes minuteurs, tes rappels, ta musique, tes applications et tes fenêtres. "
                "Dis : qu'est-ce que tu sais faire, pour en savoir plus.") if not _vous() else (
                "Je m'appelle Jarvis, votre assistant vocal. Je tourne sur votre PC : je réponds à l'heure, à la météo, "
                "aux calculs, je gère vos minuteurs, vos rappels, votre musique, vos applications et vos fenêtres. "
                "Dites : qu'est-ce que tu sais faire, pour en savoir plus."))
    if _motif_fixe(r"bonne (?:journee|soiree|apres[- ]midi|matinee|semaine|fin de journee|week[- ]end)(?: jarvis)?").fullmatch(s):
        return _tu("Merci, à toi aussi !", "Merci, à vous aussi !")
    if re.fullmatch(r"(?:tu es la|t'es la|tu m'entends|tu m'entend|tu m'ecoutes|est[- ]ce que tu m'entends|"
                    r"tu es toujours la|allo|vous m'entendez|vous etes la)", s):
        return _tu("Oui, je suis là et je t'écoute.", "Oui, je suis là et je vous écoute.")
    # « as-tu réussi à activer mon micro ? », « est-ce que mon micro marche ? » (rapport du 30/11/2026) : Jarvis
    # peut avoir reçu la question par écrit. Aucune modification des réglages Windows.
    if (_motif_fixe(r"\bmicro(?:phone)?s?\b(?![- ]?ondes?)").search(s) and not _motif_fixe(r"\b(?:ne|pas|plus|coupe|change|choisi|regle|quel|autre|casque)\b").search(s)
            and _motif_fixe(r"\b(?:marche|marchent|fonctionne|fonctionnent|activ\w*|allum\w*|branch\w*)\b").search(s)
            and re.search(r"(?:\bas[- ]tu\b|\btu as\b|\bavez[- ]vous\b|\bvous avez\b|\best[- ]ce\b|\best[- ]il\b|"
                          r"\best bien\b|\bmarche\b|\bfonctionne\b|\breussi\b|\?$)", s)):
        return _diagnostic_capture()
    if _motif_fixe(r"(?:tu peux m'aider|peux[- ]tu m'aider|pouvez[- ]vous m'aider|j'ai besoin d'aide|j'ai besoin de toi)").fullmatch(s):
        return _tu("Bien sûr. Dis-moi ce dont tu as besoin, ou dis : qu'est-ce que tu sais faire, pour connaître mes commandes.",
                   "Bien sûr. Dites-moi ce dont vous avez besoin, ou dites : qu'est-ce que tu sais faire, pour connaître mes commandes.")
    if _motif_fixe(r"(?:je m'ennuie|je m'ennuis|y a rien a faire|j'ai rien a faire|je m'embete)").fullmatch(s):
        return _tu("Je peux te raconter une blague, te poser une devinette, te dire un fait amusant ou te mettre de la "
                   "musique. Dis par exemple : raconte-moi une blague.",
                   "Je peux vous raconter une blague, vous poser une devinette, vous dire un fait amusant ou vous mettre de "
                   "la musique. Dites par exemple : raconte-moi une blague.")
    if re.fullmatch(r"(?:tu es|t'es|vous etes) (?:genial|super|top|formidable|incroyable|excellent|le meilleur|trop fort|fort)|"
                    r"bravo|bien joue|felicitations|bon travail|beau travail|c'est super", s):
        return "Merci, ça me fait plaisir !"
    if _motif_fixe(r"(?:fais[- ]moi|dis[- ]moi|donne[- ]moi) un compliment|complimente[- ]moi").fullmatch(s):
        c = _piocher("compliment", _COMPLIMENTS)
        return _compliment_vous(c) if _vous() else c
    if re.search(r"\b(?:raconte|raconter|dis|dire|fais|faire|donne|donner|sors|sortir|balance|balancer)\b(?:-moi| moi)? "
                 r"(?:une |une petite |une bonne |une autre |encore une )?(?:autre )?"
                 r"(?:blague|histoire drole|plaisanterie|vanne)\b|^fais[- ]moi rire$|^(?:une |encore une )?(?:autre )?blague\W*$|"
                 r"\b(?:connais|sais)[- ]tu une (?:autre )?blague\b|\bune autre blague\b|"
                 r"\b(?:tu peux|peux[- ]tu|pourrais[- ]tu|tu pourrais|tu connais|tu as|t'as)\b.{0,12}\bblague\b", s) \
            and not _motif_fixe(r"\b(?:enfants?|fils|fille|c'est quoi|qu'est-ce qu|pourquoi)\b").search(s):
        return _piocher("blague", _BLAGUES)
    if re.search(r"\b(?:raconte|dis|pose|donne|fais)\b(?:-moi| moi)? (?:une |une petite |une autre )?devinette\b|^une devinette$|"
                 r"\bune autre devinette\b", s):
        question, reponse = _piocher("devinette", _DEVINETTES)
        _devinette_en_cours.update(reponse=reponse, moment=time.time())
        return question + " Dis : la réponse, quand tu veux que je te la donne." if not _vous() \
            else question + " Dites : la réponse, quand vous voulez que je vous la donne."
    if re.search(r"\b(?:dis|donne|raconte)\b(?:-moi| moi)? (?:un|une) (?:proverbe|citation|dicton|pensee|phrase (?:motivante|inspirante)|"
                 r"bonne parole)\b", s):
        return "Voici un proverbe : " + _piocher("proverbe", _PROVERBES)
    if re.search(r"\b(?:dis|donne|raconte)\b(?:-moi| moi)? (?:un |une )?(?:fait amusant|fait insolite|anecdote|truc surprenant|"
                 r"chose surprenante|info insolite|fait curieux)\b|\bsais[- ]tu que\b|^(?:surprends[- ]moi|apprends[- ]moi quelque chose)$", s):
        return _piocher("fait", _FAITS)
    if _motif_fixe(r"(?:dis|raconte)(?:-moi| moi) quelque chose").fullmatch(s):
        return random.choice([_piocher("fait", _FAITS), _piocher("blague", _BLAGUES), "Voici un proverbe : " + _piocher("proverbe", _PROVERBES)])
    m = _motif_fixe(r"epelle(?:-moi| moi)? (?:le mot )?([a-z][a-z'-]{1,24})").fullmatch(s)
    if m:
        lettres = [("tiret" if x == "-" else "apostrophe" if x == "'" else x.upper()) for x in m.group(1)]
        return f"{m.group(1)} s'écrit : " + ", ".join(lettres) + "."
    return None


# ---------- Point d'entrée ----------

def calendrier(t):
    """Les questions de date et de calendrier (aussi appelées avant le raccourci « quelle date »)."""
    try:
        import jarvis_savoir
        t = jarvis_savoir.annees_en_chiffres(t)   # « deux mille trente » -> 2030
    except Exception:
        pass
    return _calendrier(_phrase(t))


def commande(t, brut=""):
    """La réponse à dire, ou None si la demande n'est pas une de celles-ci."""
    s = _phrase(t)
    if not s or len(s.split()) > 22:
        return None
    reponse = _hasard(s, _phrase(t, accents=True))
    if reponse:
        return reponse
    try:                                             # 2.17 (objectif 17) : la sortie audio de la voix, demandée à la voix
        import jarvis_sortie_audio
        reponse = jarvis_sortie_audio.commande(t)
        if not reponse:                              # 2.17 : « éteins l'écran », « crée un dossier … sur le bureau »
            import jarvis_actions_bureau
            reponse = jarvis_actions_bureau.commande(t, brut or t)
        if not reponse:                              # 2.17 (objectif 8) : associations de fichiers et origine des applications, en lecture seule
            import jarvis_associations
            import jarvis_enfant
            reponse = jarvis_associations.commande(t, enfant=jarvis_enfant.actif())
        if not reponse:                              # 2.17 (objectif 8) : périphériques branchés et logiciels portables, en lecture seule
            import jarvis_peripheriques
            import jarvis_portables
            reponse = jarvis_peripheriques.commande(t) or jarvis_portables.commande(t)
    except Exception:
        reponse = None
    if reponse:
        return reponse
    for fonction in (_conversation, _calendrier, _soleil, _lune, _systeme):
        reponse = fonction(s)
        if reponse:
            return reponse
    return _meteo(s, brut or t)


# ---------- Sans Claude : chercher la réponse sur Google (après un « oui ») ----------

_QUESTION = re.compile(r"^(?:qui|en quel|que|quoi|qu'|quel|quelle|quels|quelles|combien|comment|pourquoi|ou |quand|lequel|laquelle|"
                       r"est[- ]ce|c'est (?:quoi|qui|quand|ou|combien)|definition|definis|explique|dis[- ]moi (?:qui|ce que|comment|"
                       r"pourquoi|ou|quand|combien|quel)|parle[- ]moi de|traduis|comment dit[- ]on|synonyme|contraire|conjugue|"
                       r"(?:fais|fait) (?:une |moi une )?recherche|cherche|recherche|trouve[- ]moi|ou (?:est|se trouve)|"
                       r"y a[- ]t[- ]il|(?:est|serait|sera)[- ]il (?:vraiment |encore |donc )?possible|peut[- ]on|pourrait[- ]on|existe[- ]t[- ]il|a[- ]t[- ]on|(?:donne|donne[- ]moi) (?:les |des |la |le )?(?:nouvelles|infos|actualites|resultats?|score))")
_ACTU = re.compile(r"\b(?:actualites?|nouvelles|infos du jour|informations du jour|a la une)\b")


FICHIER_ASTUCE = jarvis_config.chemin("astuce_ia.txt")
JOURS_ASTUCE = 7


def _astuce_ia(vous):
    """Une fois par semaine au plus : rappelle qu'une IA gratuite peut être branchée, et ce que cela implique."""
    try:
        if time.time() - os.path.getmtime(FICHIER_ASTUCE) < JOURS_ASTUCE * 86400:
            return ""
    except OSError:
        pass
    try:
        with open(FICHIER_ASTUCE, "w", encoding="utf-8") as f:
            f.write(time.strftime("%d/%m/%Y"))
    except OSError:
        return ""
    if vous:
        return (" Astuce : vous pouvez me brancher une IA gratuite, comme Gemini ou Groq, dans les Réglages, "
                "page Assistants, ou dites « branche une IA gratuite », et je vous guide pas à pas. Vos questions lui seront alors envoyées.")
    return (" Astuce : tu peux me brancher une IA gratuite, comme Gemini ou Groq, dans les Réglages, "
            "page Assistants, ou dis « branche une IA gratuite », et je te guide pas à pas. Tes questions lui seront alors envoyées.")


def _claude_installe():
    try:
        import jarvis_claude_reglages
        return bool(jarvis_claude_reglages.installe())
    except Exception:
        return False


# 1.82 : Gemini (ou un autre assistant) répond qu'il ne peut pas vérifier sur Internet : Jarvis propose Google
_SANS_INTERNET = re.compile(r"\b(?:pas (?:d'|de |)acces (?:a |aux |)(?:internet|web|informations? (?:recentes?|en temps reel|a jour))|"
                            r"pas de connexion (?:a |)internet|sans acces (?:a |)internet|"
                            r"(?:ne |n')(?:peux|puis|peut) pas (?:la |les |le |)(?:verifier|consulter|chercher|rechercher)\b"
                            r"(?:.{0,40}\b(?:internet|en ligne|web|site))?|"
                            r"je ne (?:dispose|dispos) pas (?:d'informations? )?(?:recentes?|a jour))")


def proposer_google_apres_ia(demande, reponse, demander_confirmation, ouvrir):
    """Si la réponse de l'assistant dit qu'il n'a pas Internet, Jarvis ajoute « Voulez-vous que je la cherche sur
    Google ? » et ouvre la recherche sur « oui ». Renvoie la réponse (inchangée sinon). Jamais en mode enfant ou invité."""
    texte = _phrase(str(reponse or ""))
    if not demande or not _SANS_INTERNET.search(texte):
        return reponse
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return reponse
    except Exception:
        pass
    question = re.sub(r"^\W*jarvis\W+", "", str(demande), flags=re.I).strip(" ?!.,;:«»\"")
    if len(question) < 3:
        return reponse
    import jarvis_panne
    if jarvis_panne.hors_ligne():
        return jarvis_panne.indisponible(_vous())
    adresse = "https://www.google.com/search?q=" + urllib.parse.quote_plus(question)

    def lancer():
        if jarvis_panne.hors_ligne():
            return jarvis_panne.indisponible(_vous())
        ouvrir(adresse)
        return "Je lance la recherche."
    lancer.recherche_google = True        # 2.04 : « recherche Google », « cherche-la » valent un oui (jarvis_commandes)
    demander_confirmation(lancer)
    fin = (" Voulez-vous que je la cherche sur Google ? Dites oui." if _vous()
           else " Veux-tu que je la cherche sur Google ? Dis oui.")
    return str(reponse).rstrip() + fin


_RIEN_A_ANNULER = re.compile(r"^(?:non[ ,]*|ah non[ ,]*|euh[ ,]*)?(?:annule(?:[- ]moi)?(?: ca| cela| tout| tout ca| cette demande| la demande| ma demande)?|"
                             r"finalement non|non finalement|non rien|rien finalement)$")


def _question_web_224(s):
    mots = s.split()
    if len(mots) < 3 or len(mots) > 25 or not _QUESTION.match(s):
        return False
    if _motif_fixe(r"(?:qu'est[- ]ce qu'il y a|qu'est[- ]ce que (?:c'est|tu dis|tu fais|ca)|comment (?:ca va|vas[- ]tu)|c'est quoi ca|quoi de neuf)").fullmatch(s):
        return False
    return True


def sans_claude(t, brut, demander_confirmation, ouvrir):
    """Sans Claude : une question que Jarvis ne sait pas traiter lui-même. Il propose de la chercher sur Google
    (ou les actualités) et ne le fait qu'après un « oui » (un bruit mal compris n'ouvre donc pas le navigateur)."""
    try:                                    # 2.17 (objectif 17) : ce que ni Jarvis ni un assistant ne fait (payer, acheter,
        import jarvis_limites               # piloter un appareil non relié…) est dit franchement, assistant branché ou non
        reponse = jarvis_limites.commande(t, brut)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Limites :", type(erreur).__name__, erreur)
    # 2.17 (objectif 3) : « non annule », « finalement non » alors que rien n'attend : on le dit, au lieu d'envoyer la phrase ailleurs
    if _RIEN_A_ANNULER.fullmatch(_phrase(t)):
        return "Il n'y a rien en cours à annuler."
    if _claude_installe():
        return None
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return None
    except Exception:
        pass
    try:                                    # un autre assistant est branché : c'est lui qui répondra, pas Google
        import jarvis_assistants
        if jarvis_assistants.utilisable_maintenant():
            return None
    except Exception:
        pass
    try:                                    # 2.17 (objectif 15) : un style que Jarvis n'a pas hors ligne (« parle comme un pirate »)
        import jarvis_personnalite
        reponse = jarvis_personnalite.style_hors_ligne(brut or t)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Style hors ligne :", type(erreur).__name__, erreur)
    try:                                    # 2.23 (n° 363) : « où sont mes clés » : jamais sur Google
        import jarvis_souvenirs
        if jarvis_souvenirs.prive(brut):
            return jarvis_souvenirs.pas_retenu(brut)
    except Exception as erreur:
        print("Souvenirs :", type(erreur).__name__, erreur)
    import jarvis_panne
    if jarvis_panne.hors_ligne():
        # Ne pas détourner une demande qui ne relève pas de la recherche.
        import jarvis_notes_maj
        s = _phrase(t)
        if jarvis_notes_maj.google_nu(brut) or jarvis_notes_maj.demande(brut) or _question_web_224(s):
            return jarvis_panne.indisponible(_vous())
        return None
    try:                                    # « résumé de la dernière mise à jour du jeu X », « fais une recherche google »
        import jarvis_notes_maj
        reponse = jarvis_notes_maj.repondre(brut, demander_confirmation, ouvrir, _vous())
        if reponse:
            return reponse
    except Exception as erreur:
        print("Notes de mise à jour :", type(erreur).__name__, erreur)
    try:                                    # capitale, hauteur, qui a inventé, comment ça marche... : la phrase qui répond
        import jarvis_recherche
        reponse = jarvis_recherche.repondre(brut)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Recherche :", type(erreur).__name__, erreur)
    try:                                    # « qui est... », « c'est quoi... » : le début de l'article de Wikipédia
        import jarvis_wikipedia
        reponse = jarvis_wikipedia.repondre(brut)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Wikipédia :", type(erreur).__name__, erreur)
    s = _phrase(t)
    if not _question_web_224(s):
        return None
    if _ACTU.search(s):
        adresse, quoi = "https://news.google.com/?hl=fr&gl=FR&ceid=FR:fr", "les actualités"
    else:
        question = re.sub(r"^\W*(?:jarvis\W+)?(?:fais(?:-moi)? une recherche (?:sur |a propos de |pour )?|cherche(?:-moi)?(?: sur (?:internet|google))? |"
                          r"recherche |trouve-moi )", "", brut.strip(" .!?«»\"'"), flags=re.I) or brut
        try:
            import jarvis_complements
            question = jarvis_complements.nettoyer_recherche(question)
        except Exception as erreur:
            print("Recherche :", erreur)
        adresse, quoi = "https://www.google.com/search?q=" + urllib.parse.quote(question.strip()), "cette question"

    # une recherche demandée en toutes lettres (« fais une recherche sur les tortues ») : lancée tout de suite
    if quoi == "cette question" and _motif_fixe(r"^(?:fais|fait|lance) (?:une |moi une )?recherche|^(?:cherche|recherche|trouve)").match(s):
        ouvrir(adresse)
        return "Je lance la recherche sur Google."

    def lancer():
        if jarvis_panne.hors_ligne():
            return jarvis_panne.indisponible(_vous())
        ouvrir(adresse)
        return "Je lance la recherche." if quoi == "cette question" else "J'ouvre les actualités."

    lancer.recherche_google = True        # 2.04 : « recherche Google », « cherche-la » valent un oui
    demander_confirmation(lancer)
    if _vous():
        return f"Je n'ai pas de réponse locale fiable.{_astuce_ia(True)} Voulez-vous que je cherche {quoi} sur Google ? Dites oui."
    return f"Je n'ai pas de réponse locale fiable.{_astuce_ia(False)} Veux-tu que je cherche {quoi} sur Google ? Dis oui."
