# -*- coding: utf-8 -*-
"""JARVIS 2.23 - UNE SEULE façon de lire « quand » (heures, dates, durées, répétitions) pour les rappels et les réveils.

Avant, chaque règle lisait un morceau : « le 2 janvier à 9h » était enregistré pour le lendemain, « à 7 heures moins le
quart » pour 7 heures, « une heure et quart » pour une heure (n° 103, 117, 130, 186, 233, 234, 250, 253, 282, 298).

  analyser(phrase, maintenant) -> Quand(moment, jours, erreur, texte)
     moment : datetime du prochain passage, ou None
     jours  : jours répétés (0 = lundi), ou None pour une seule fois
     erreur : None, "heure ?" (aucune heure dite), ou la phrase à dire (heure ou date impossible, déjà passé, répétition
              que Jarvis ne sait pas encore faire). Avec une erreur, RIEN ne doit être enregistré.
     texte  : ce qu'il faut rappeler. L'heure et le jour ne sont jamais lus dedans (« d'aller à la messe de minuit »).
  duree(phrase) -> secondes, ou None : « une heure et quart », « 1h30 », « trois quarts d'heure », « 2 minutes et demie »
Aucun accès au PC, à l'horloge ni au réseau si « maintenant » est donné.
"""
import calendar
import datetime as dt
import re
from collections import namedtuple

Quand = namedtuple("Quand", "moment jours erreur texte")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
PASSE = "C'est déjà passé. Je n'ai rien enregistré : redis-moi le jour et l'heure."
PAS_REPETE = ("Je ne sais pas encore répéter un rappel comme ça. Je n'ai rien enregistré. Je sais faire tous les jours, "
              "en semaine, le week-end, ou certains jours de la semaine.")
PAS_HEURE = "Cette heure n'existe pas. Je n'ai rien enregistré."
PAS_ENSEMBLE = "Ce jour et ce numéro ne vont pas ensemble. Je n'ai rien enregistré : redis-moi la date."
PAS_DATE = "Cette date n'existe pas. Je n'ai rien enregistré."


def _nombres():
    unites = ["un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf"]
    d = {m: i for i, m in enumerate(unites, 1)}
    d.update({"une": 1, "zéro": 0, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
              "dix-sept": 17, "dix-huit": 18, "dix-neuf": 19})
    for base, n in (("vingt", 20), ("trente", 30), ("quarante", 40), ("cinquante", 50)):
        d[base] = n
        d[base + " et un"] = d[base + " et une"] = d[base + "-et-un"] = d[base + "-et-une"] = n + 1
        for i, u in enumerate(unites[1:], 2):
            d[base + "-" + u] = n + i
    d.update({k.replace("-", " "): v for k, v in list(d.items())})
    return d


NOMBRES = _nombres()
_N = r"(?:\d+|(?:" + "|".join(sorted(NOMBRES, key=len, reverse=True)) + r")\b)"
_J = "(?:" + "|".join(JOURS) + ")"
_M = "(?:" + "|".join(MOIS) + "|fevrier|aout|decembre)"
_FRACTION = r"et quart|et demie?|et trois quarts|moins le quart|moins " + _N
_HEURE = re.compile(
    rf"(?:\b(?:à|a|pour|vers|dès) )?(?:(?<![\w-])(midi|minuit)\b|(?<![\d,])({_N}) ?(?:h(?![a-zéè])|heures?\b))"
    rf"(?: ?({_FRACTION}|(?!une? )(?:{_N})(?: minutes?\b)?(?! ?(?:h\b|heures?\b|jours?\b|{_M}\b))))?"
    r"(?:,? ?(pile|précises?))?(?:,? ?(du matin|du soir|de l'apr[eè]s-midi|de la nuit))?")
_IMPOSSIBLE = re.compile(
    rf"\bun jour sur (?:deux|2)\b|\bune semaine sur {_N}|\bune fois par (?:semaine|mois|an)\b|\btous les {_N} (?:jours|semaines|mois|ans)\b"
    rf"|\btoutes les (?:{_N} )?(?:semaines|heures|minutes|demi-heures)\b|\btous les (?:mois|ans)\b|\bchaque (?:mois|année|heure)\b"
    rf"|\b(?:premier|deuxième|troisième|dernier) {_J} (?:du|de chaque) mois\b|\btous les {_N} du mois\b")
_JOURS_DUREE = rf"(?:quinze jours|une quinzaine|{_N} (?:jours?|semaines?|mois|ans?))"


def _n(x):
    return int(x) if x.isdigit() else NOMBRES[x]


def propre(t):
    t = re.sub(r"\s+", " ", str(t or "").lower().replace("’", "'")).strip(" .!?,")
    t = re.sub(r"\bapr[eè]s midi\b", "après-midi", t)
    t = re.sub(r"\bapr[eè]s demain\b", "après-demain", t)
    t = re.sub(r"\bdemi heure\b", "demi-heure", t)
    t = re.sub(r"(\d)(?:h|:)(\d\d)\b", r"\1 h \2", t)
    t = re.sub(r"\btout à l'heure\b ?", "", t)
    # « à 18h, enfin plutôt à 19h » : seule la dernière heure compte (n° 224)
    return re.sub(rf"\b(?:à |a |pour )?(?:midi|minuit|{_N} ?(?:h\b|heures?\b)(?: ?\d\d\b)?),? (?:(?:non|enfin|euh|plutôt|pardon|oups|en fait|je veux dire|"
                  rf"je voulais dire),? )+(?=(?:à |a |pour )?(?:midi|minuit|{_N} ?(?:h\b|heures?\b)))", "", t)


# ---------- durées ----------

def lire_duree(s):
    """Durée au DÉBUT de s : (secondes, longueur lue), ou None."""
    for motif, v in ((r"(?:une )?(?:petite |bonne )heure\b", 3600), (r"(?:une )?(?:petite |bonne )?demi-heure\b", 1800),
                     (r"(?:un )?(?:petit |bon )?quart d'heure\b", 900), (r"(?:trois|3) quarts d'heure\b", 2700)):
        m = re.match(motif, s)
        if m:
            return v, m.end()
    m = re.match(rf"({_N}) ?(heures?|h|minutes?|min|mn|secondes?)\b", s)
    if not m:
        return None
    unite = {"h": 3600, "m": 60, "s": 1}[m[2][0]]
    total, fin = _n(m[1]) * unite, m.end()
    x = re.match(r" (?:et )?(demie?|(?:un )?quart|(?:trois|3) quarts)\b(?! d'heure)", s[fin:])
    if x:
        part = 0.75 if "quarts" in x[1] else 0.25 if "quart" in x[1] else 0.5
        return int(total + unite * part), fin + x.end()
    x = re.match(rf" (?:et )?(?!une? )({_N}) ?(minutes?|min|mn|secondes?)?\b(?! ?(?:h|heures?)\b)", s[fin:])
    if x and unite > 1 and _n(x[1]) < 60 and (x[2] or unite == 3600 or "et" not in x[0]):
        plus = 1 if (x[2] or "").startswith("s") or (unite == 60 and not x[2]) else 60
        if not (unite == 60 and plus == 60):
            total, fin = total + _n(x[1]) * plus, fin + x.end()
            y = re.match(rf" (?:et )?({_N}) secondes?\b", s[fin:]) if plus == 60 else None
            if y:
                total, fin = total + _n(y[1]), fin + y.end()
    x = re.match(r" et (?:une )?demi-heure\b| et (?:un )?quart d'heure\b", s[fin:]) if unite == 3600 else None
    if x:
        total, fin = total + (1800 if "demi" in x[0] else 900), fin + x.end()
    return total, fin


def duree(phrase):
    """La première durée dite dans la phrase, en secondes, ou None."""
    s = propre(phrase)
    for m in re.finditer(r"(?<![\w-])(?=\w)", s):
        d = lire_duree(s[m.start():])
        if d and d[0] > 0:
            return d[0]
    return None


# ---------- le moment ----------

def _jours_repetes(t, sauf):
    """Les jours où le rappel revient, ou None s'il ne sonne qu'une fois."""
    p = re.search(rf"\bdu ({_J}) au ({_J})\b", t)
    jours = None
    if p:
        a, b = JOURS.index(p[1]), JOURS.index(p[2])
        jours = [(a + k) % 7 for k in range((b - a) % 7 + 1)]
    elif re.search(r"\b(?:tous les jours|chaque jour|tous les (?:matins|midis|soirs)|chaque (?:matin|midi|soir)|quotidiennement)\b", t):
        jours = list(range(7))
    elif re.search(r"\b(?:en semaine|jours de (?:la )?semaine|jours ouvr[ée]s)\b", t):
        jours = [0, 1, 2, 3, 4]
    elif re.search(r"\b(?:le|les|tous les|chaque) week[- ]?ends?\b", t):
        jours = [5, 6]
    elif (re.search(rf"\b(?:tous les|chaque|les) {_J}|\b{_J}s\b", t)
          or re.search(rf"\ble {_J}\b(?! (?:\d|1er|premier|prochain|en huit|qui vient))", t)):      # « le lundi » : une habitude
        jours = [JOURS.index(k) for k in re.findall(_J, t)]
    if sauf and (jours or not re.search(_J, t)):
        jours = [k for k in (jours or range(7)) if k not in sauf]
    return sorted(set(jours)) if jours is not None else None


def _plus_mois(d, k):
    m = d.month - 1 + k
    an, mois = d.year + m // 12, m % 12 + 1
    return dt.date(an, mois, min(d.day, calendar.monthrange(an, mois)[1]))


def _date(t, auj):
    """(date dite ou None, sorte). Lève ValueError si elle n'existe pas."""
    x = re.search(rf"\b(1er|premier|{_N}) ({_M})\b(?: (\d{{4}}))?", t)
    if x:
        jour = 1 if x[1] in ("1er", "premier") else _n(x[1])
        nu = x[2].replace("fevrier", "février").replace("aout", "août").replace("decembre", "décembre")
        mois, an = MOIS.index(nu) + 1, int(x[3]) if x[3] else auj.year
        if x[3]:
            return dt.date(an, mois, jour), "date"
        for a in range(an, an + 9):                      # le 29 février : la prochaine année qui en a un
            try:
                d = dt.date(a, mois, jour)
            except ValueError:
                if (jour, mois) != (29, 2):
                    raise
                continue
            if d >= auj:
                return d, "date"
        raise ValueError
    y = re.search(rf"\ble (?:{_J} )?(1er|premier|\d{{1,2}})\b|\b{_J} (\d{{1,2}})\b", t)
    semaines = 1 if re.search(r"\bsemaine prochaine\b", t) else 2 if re.search(r"\bdans (?:deux|2) semaines\b|\ben quinze\b", t) else 0
    w = re.search(rf"\b({_J})\b", t)
    if semaines and w:                                       # « jeudi de la semaine prochaine », « mardi dans deux semaines »
        return auj + dt.timedelta(days=JOURS.index(w[1]) - auj.weekday() + 7 * semaines), "date"
    if y:
        jour = 1 if (y[1] or y[2]) in ("1er", "premier") else int(y[1] or y[2])
        if not 1 <= jour <= 31:
            raise ValueError
        d = auj.replace(day=1)
        for k in range(13):
            e = _plus_mois(d, k)
            if jour <= calendar.monthrange(e.year, e.month)[1] and e.replace(day=jour) >= auj:
                e = e.replace(day=jour)
                if w and w[0] in y[0] and e.weekday() != JOURS.index(w[1]):
                    raise ValueError(PAS_ENSEMBLE)           # « mardi 6 » alors que le 6 est un mercredi
                return e, "jour du mois"
    z = re.search(rf"\b(?:dans|d'ici|sous) (?:environ )?({_JOURS_DUREE})", t)
    if z:
        if "quinz" in z[1]:
            return auj + dt.timedelta(days=15), "date"
        k, unite = re.match(rf"({_N}) (\w+)", z[1]).groups()
        k = _n(k)
        if unite.startswith("mois"):
            return _plus_mois(auj, k), "date"
        if unite.startswith("an"):
            return _plus_mois(auj, 12 * k), "date"
        return auj + dt.timedelta(days=k * (7 if unite.startswith("sem") else 1)), "date"
    if re.search(r"\bapr[eè]s-demain\b", t):
        return auj + dt.timedelta(days=2), "date"
    if re.search(r"\bdemain\b", t):
        return auj + dt.timedelta(days=1), "date"
    if re.search(r"\b(?:aujourd'hui|ce (?:matin|midi|soir)|cet apr[eè]s-midi)\b", t):
        return auj, "date"
    w = re.search(rf"\b({_J})\b( prochaine?| en huit| qui vient)?", t)
    if w:
        d = auj + dt.timedelta(days=(JOURS.index(w[1]) - auj.weekday()) % 7)
        if w[2] and "huit" in w[2]:
            return (d if d > auj else d + dt.timedelta(days=7)) + dt.timedelta(days=7), "date"
        return (d + dt.timedelta(days=7) if w[2] and d == auj else d), "jour"
    if re.search(r"\bce week-?end\b", t):
        return auj + dt.timedelta(days=(5 - auj.weekday()) % 7), "jour"
    return None, ""


def lire(q, maintenant):
    """Quand(..., texte="") à partir de la seule partie « quand » de la demande."""
    rien = lambda erreur, jours=None: Quand(None, jours, erreur, "")
    if _IMPOSSIBLE.search(q):
        return rien(PAS_REPETE)
    if re.search(r"\b(?:hier|avant-hier|(?:la semaine|le mois|l'année) derni[èe]re?)\b", q):
        return rien(PASSE)
    avance = 0                                            # « 10 minutes avant midi »
    m = re.search(r"\bavant (?=(?:midi|minuit|" + _N + r" ?(?:h\b|heures?\b)))", q)
    if m:
        for i in re.finditer(r"(?<![\w'-])(?=\w)", q[:m.start()]):
            d = lire_duree(q[i.start():])
            if d and not q[i.start() + d[1]:m.start()].strip():
                avance, q = d[0], q[:i.start()] + "à " + q[m.end():]
                break
        else:
            return rien("heure ?")                        # « avant 18 h » : pas une heure précise
    m = re.search(rf"\b(?:dans|d'ici|sous) (?:environ |à peu près )?(?!{_JOURS_DUREE})", q)
    if m:
        d = lire_duree(q[m.end():])
        if d and d[0] > 0:
            return Quand(maintenant + dt.timedelta(seconds=d[0]), None, None, "")
    m, reste, h, mi = _HEURE.search(q), q, None, 0
    if m:
        reste = q[:m.start()] + " " + q[m.end():]
        h = 12 if m[1] == "midi" else 0 if m[1] else _n(m[2])
        x = m[3] or ""
        if x == "moins le quart":
            mi = -15
        elif x.startswith("moins"):
            mi = -_n(x[6:])
        elif x:
            mi = {"et quart": 15, "et demi": 30, "et demie": 30, "et trois quarts": 45}.get(x)
            mi = _n(re.sub(r" ?minutes?$", "", x)) if mi is None else mi
        if h > 24 or abs(mi) > 59 or (h == 24 and mi > 0):
            return rien(PAS_HEURE)
        moment_du_jour = m[5] or ""
        soir = re.search(r"\b(?:soirs?|soirée|apr[eè]s-midi)\b", reste) and not re.search(r"\bmatin\b", moment_du_jour)
        if not m[1] and 1 <= h <= 11 and (soir or moment_du_jour in ("du soir", "de l'après-midi", "de l'apres-midi")):
            h += 12
        if h == 12 and moment_du_jour == "du matin":
            h = 0
    t = reste
    x = re.search(r"\b(?:sauf|mais pas|à part|excepté)\b(.*)$", t)
    sauf = set()
    if x:
        sauf = {JOURS.index(k) for k in re.findall(_J, x[1])} | ({5, 6} if re.search(r"week[- ]?end", x[1]) else set())
        t = t[:x.start()]
    jours = _jours_repetes(t, sauf)
    try:
        d, sorte = (None, "") if jours is not None else _date(t, maintenant.date())
    except (ValueError, OverflowError) as e:
        return rien(PAS_ENSEMBLE if str(e) == PAS_ENSEMBLE else PAS_DATE)
    if h is None:
        return rien("heure ?", jours)
    if h == 0 and d is not None and re.search(r"\bsoirs?\b", t):       # « demain soir à minuit » : la fin de la soirée
        d += dt.timedelta(days=1)

    def a(e):
        return dt.datetime.combine(e, dt.time(0)) + dt.timedelta(minutes=h * 60 + mi, seconds=-avance)
    if jours is not None:
        if not jours:
            return rien(PAS_REPETE)
        for k in range(9):
            v = a(maintenant.date() + dt.timedelta(days=k))
            if (maintenant.date() + dt.timedelta(days=k)).weekday() in jours and v > maintenant:
                return Quand(v, jours, None, "")
    if d is not None:
        v = a(d)
        if v > maintenant:
            return Quand(v, None, None, "")
        if sorte == "jour":
            return Quand(v + dt.timedelta(days=7), None, None, "")
        if sorte == "jour du mois":
            e = maintenant.date() + dt.timedelta(days=1)
            while e.day != d.day:
                e += dt.timedelta(days=1)
            return Quand(a(e), None, None, "")
        return rien(PASSE)
    v = a(maintenant.date())
    return Quand(v if v > maintenant else v + dt.timedelta(days=1), None, None, "")


# ---------- quand / quoi ----------

_DEBUT = re.compile(
    r"^(?:jarvis,? )?(.*?)[, ]*\b(?:(?:rappelle|rappelez|réveille|reveille|réveillez|préviens|prévenez)-?(?:[ -]?(?:moi|nous))"
    r"|(?:(?:mets|met|mettre|ajoute|crée|programme|règle|pose)(?:[- ]moi)? )?(?:une? |mon |le )?(?:nouveau |nouvelle )?(?:réveil|alarme|rappel)\b)(.*)$")
_QUAND_FIN = re.compile(
    rf"(?:^| )(?:demain|après-demain|ce (?:matin|midi|soir|week)|cet après-midi|aujourd'hui|(?:le |ce |tous les |les |chaque )?{_J}s?\b|le \d|le 1er|"
    rf"dans (?:{_N}|une? |quinze)|(?:{_N} ?minutes?|un quart d'heure|une demi-heure|une heure) avant (?:midi|minuit|{_N} ?h)|d'ici |tous les |chaque |en semaine|le week|(?:à|vers|pour) (?:midi|minuit|{_N} ?(?:h\b|heures?\b))|{_N} ?(?:h|heures?)\b)")


def couper(t):
    """(partie « quand », texte à rappeler)."""
    m = _DEBUT.match(t)
    avant, apres = (m[1].strip(), m[2].strip(" ,:")) if m else ("", t)
    if avant and (_HEURE.search(avant) or re.search(r"\b(?:demain|dans)\b", avant) or re.search(_J, avant)):
        return avant, re.sub(r"^(?:de |d'|que |qu'il faut |pour )", "", apres)
    q = re.split(r" (?=(?:de (?!l'apr|la nuit|la semaine|chaque mois)|d'(?!heure|ici)|que |qu'|pour (?!demain|après-demain|ce |cet |le \d|le 1er|midi|minuit|"
                 + _J + "|" + _N + r" ?(?:h\b|heures?\b)))[a-zéèêàâîôûçœ0-9])", " " + apres, maxsplit=1)
    tete, reste = q[0].strip(" ,:"), re.sub(r"^(?:de |d'|que |qu'il faut (?:que je )?|qu'|pour )", "", q[1]) if len(q) > 1 else ""
    if tete and (_QUAND_FIN.search(tete) or not reste):
        return tete, reste
    # « de sortir le chien demain à 8h » : le quand est à la fin ; on prend la première indication suivie seulement de « quand »
    for m in _QUAND_FIN.finditer(reste):
        fin = reste[m.start():].strip()
        if (_HEURE.search(fin) or re.search(r"\bdans\b|\bd'ici\b", fin)) and not re.search(
                r"\b(?:de|du|des|la|un|et) [a-zéè]{3,}", re.sub(r"et (?:demie?|quart|trois quarts)|" + _HEURE.pattern
                + rf"|\b(?:dans|d'ici) {_JOURS_DUREE}|\bdu {_J} au {_J}|\bde (?:la semaine|l'après-midi)|et (?:le |les )?{_J}s?", " ", fin)):
            return (tete + " " + fin).strip(), reste[:m.start()].strip(" ,")
    m = _QUAND_FIN.search(reste)
    return ((tete + " " + reste[m.start():]).strip(), reste[:m.start()].strip(" ,")) if m else (tete, reste)


_VIDE_DEBUT = re.compile(rf"^[ ,:]*(?:demain|après-demain|aujourd'hui|(?:ce |du |demain )?(?:matin|soir|midi)|(?:cet |de l')après-midi|"
                         rf"(?:le |ce |tous les |les |chaque )?{_J}s?(?: prochain| matin| soir)?(?: {_N} {_M})?|le {_N} {_M}|tous les jours|"
                         rf"chaque jour|en semaine|(?:ce |le |tous les )week-?ends?|pile|précises?|pour|de|d'|que|avec|et|stp|svp|merci|jarvis|"
                         rf"s'il (?:te|vous) pla[iî]t|le|la|les|mon|ma|mes)(?=[ ,:]|$|(?<='))")
_PAS_UN_NOM = re.compile(r"^(?:bien|aussi|encore|vite|nouveau|environ|à|a|un|une|moi|nous|important|urgent|ok|oui|non)$")


def _nom_dit(q):
    """« rappel demain à 9 heures dentiste », « rappel dentiste demain à 9 heures » : (la partie « quand », « dentiste »).
    Rien n'est deviné : si ce qui reste contient encore un jour, une heure ou un nombre, le texte reste vide."""
    def nom(x):
        articles = ""
        while True:
            m = _VIDE_DEBUT.match(x)
            if not m or not m.end():
                break
            articles = m[0].strip(" ,:") if re.fullmatch(r"le|la|les|mon|ma|mes", m[0].strip(" ,:")) else ""
            x = x[m.end():]
        x = re.sub(r"[ ,]*(?:s'il (?:te|vous) pla[iî]t|stp|svp|merci)$", "", x).strip(" ,.:")
        if len(x) < 3 or _PAS_UN_NOM.match(x) or not re.match(r"[a-zéèêàâîôûçœ]", x) or _HEURE.search(x) or _QUAND_FIN.search(" " + x) \
                or re.match(rf"{_N}\b", x) or re.search(rf"\b{_N} (?:minutes?|heures?|secondes?|jours?|semaines?|mois)\b", x):
            return ""
        return (articles + " " + x).strip()
    m = re.search(r"\b(?:dans|d'ici|sous) (?:environ |à peu près )?", q)
    d = lire_duree(q[m.end():]) if m else None
    if d:
        debut, fin = m.start(), m.end() + d[1]
    else:
        m = _HEURE.search(q)
        if not m:
            return q, ""
        debut, fin = m.start(), m.end()
    apres = nom(q[fin:])
    if apres:
        return q[:q.rfind(apres)].strip(), apres
    x = _QUAND_FIN.search(q)
    avant = nom(q[:min(debut, x.start()) if x else debut])
    return q, avant


def analyser(phrase, maintenant=None):
    """Voir en haut du fichier."""
    quoi_quand, texte = couper(propre(phrase))
    if texte.endswith(" avant") and _HEURE.search(quoi_quand):            # « faire les devoirs avant 18 h » : pas une heure précise
        return Quand(None, None, "heure ?", texte)
    if not texte:                                          # « rappel à 18 h appeler maman » : le verbe suit l'heure
        m = _HEURE.search(quoi_quand) or re.search(r"\b(?:dans|d'ici) .*?(?:heures?|minutes?|min|secondes?)\b(?: et (?:demie?|quart))?", quoi_quand)
        v = re.search(r" (?!(?:soir|heure|hier|quatre|septembre|octobre|novembre|décembre|vers|sur|mais|puis)\b)([a-zéèêàâîôûç]{2,}(?:er|ir|re)\b.*)$",
                      quoi_quand[m.end():]) if m else None
        if v:
            quoi_quand, texte = quoi_quand[:m.end() + v.start()], v[1]
    if not texte and re.search(r"\brappel(?:le[zr]?)?\b", propre(phrase)):
        quoi_quand, texte = _nom_dit(quoi_quand)
    return lire(quoi_quand, maintenant or dt.datetime.now())._replace(texte=re.sub(r" (?:de|du|des|pour|à)$", "", texte.strip(" ,.:")))


def lire_seulement_duree(phrase):
    """Vrai pour « dans 20 minutes » (un minuteur) ; faux pour « dans 2 jours à 10 h » (un rappel)."""
    q, _ = couper(propre(phrase))
    m = re.search(rf"\b(?:dans|d'ici|sous) (?:environ |à peu près )?(?!{_JOURS_DUREE})", q)
    d = lire_duree(q[m.end():]) if m else None
    return bool(d and d[0] > 0)
