# -*- coding: utf-8 -*-
"""JARVIS 2.23 - changer ou retirer un rappel, un réveil ou un minuteur DÉJÀ posé.

Avant : « décale mon réveil à 8h » en créait un deuxième et l'ancien sonnait quand même (n° 109) ; « ajoute 5 minutes au
minuteur » lançait un minuteur nommé « ajoute » (n° 110, 251) ; « annule le réveil de demain », « supprime le rappel du
garage » ne trouvaient rien (n° 5, 107, 111, 158).

Règles : un seul élément possible -> c'est fait et Jarvis dit lequel ; plusieurs -> il demande lequel et ne touche à rien ;
aucun -> il le dit. Tout supprimer demande un « oui ». L'ancien et le nouveau sont remplacés en UNE écriture. Chacun ne
touche qu'à ses propres rappels ; un invité n'en touche aucun (sauf les minuteurs).
"""
import datetime as dt
import re
import time
import unicodedata

import jarvis_quand

_CHANGER = re.compile(
    r"^(?:jarvis,? )?(?:(?:est-ce que )?(?:tu peux|peux-tu|tu pourrais|pourrais-tu|vous pouvez|pouvez-vous) (?:me )?|je veux |je voudrais |il faut )?"
    r"(décale[rsz]?|décalez|déplace[rsz]?|déplacez|change[rsz]?|changez|modifie[rsz]?|modifiez|repousse[rsz]?|repoussez|reporte[rsz]?|reportez|"
    r"avance[rsz]?|avancez|recule[rsz]?|reculez|retarde[rsz]?|retardez)(?:[- ]moi)? "
    r"(?:l'heure (?:du |de l'|de mon |de ma |de )|(?:mon |ma |le |la |l'|ce |cette )?)(?:prochaine? |dernier |dernière )?(réveil|alarme|rappel)\b(.*)$")
_RETIRER = re.compile(
    r"^(?:jarvis,? )?(?:(?:est-ce que )?(?:tu peux|peux-tu|tu pourrais|pourrais-tu|vous pouvez|pouvez-vous) (?:me )?)?"
    r"(?:annul|supprim|effac|enl[èe]v|retir|désactiv)(?:e|er|es|ez)(?:[- ]moi)? (.*?)\b(réveils?|alarmes?|rappels?)\b(.*)$")
_AJOUTER = r"(?:r?ajoute[rsz]?|r?ajoutez|prolonge[rsz]?|prolongez|rallonge[rsz]?|rallongez|augmente[rsz]?)"
_ENLEVER = r"(?:enl[èe]ve[rsz]?|enlevez|retire[rsz]?|retirez|raccourci[rst]?|réduis|diminue[rsz]?)"
_MINUTEUR = re.compile(rf"^(?:jarvis,? )?(?:{_AJOUTER}|{_ENLEVER})\b.*$")
_PAUSE = re.compile(r"^(?:jarvis,? )?(?:mets?|mettez|mettre) (?:le |mon |ce )?minuteur(?: \S+)? (?:en|sur) pause\W*$"
                    r"|^(?:jarvis,? )?(?:suspends?|suspendre|pause) (?:le |mon |ce )?minuteur\b.*$")
_VIDES = set("le la les un une mon ma mes ce cette pour par avec sur dans prevu prevue heure heures rappel rappels reveil "
             "reveils alarme alarmes des aux que qui est jarvis plait vous merci tous toutes stp svp".split())
_J = "(?:" + "|".join(jarvis_quand.JOURS) + ")"


def _sans_accents(t):
    t = unicodedata.normalize("NFD", t.lower().replace("œ", "oe"))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def _mots(t):
    return {re.sub(r"(?:er|ez|ees?|es?|s|x)$", "", m) for m in re.findall(r"[a-z0-9]{3,}", _sans_accents(t)) if m not in _VIDES} - {""}


def _c():
    import jarvis_commandes
    return jarvis_commandes


def _moment(r):
    return dt.datetime.fromtimestamp(r["quand"])


def quand_dit(r, maintenant=None):
    """« demain à 7 heures », « du lundi au vendredi à 7 heures »."""
    c, q, auj = _c(), _moment(r), (maintenant or dt.datetime.now()).date()
    heure = "à " + c._heure_parlee(q.hour, q.minute)
    if r.get("repete"):
        return c._repetition_dite(r["repete"]) + " " + heure
    n = (q.date() - auj).days
    if n <= 0:
        return heure
    if n <= 2:
        return ("demain " if n == 1 else "après-demain ") + heure
    return f"{jarvis_quand.JOURS[q.weekday()]} {'1er' if q.day == 1 else q.day} {jarvis_quand.MOIS[q.month - 1]} " + heure


def _sujet(r):
    m = re.match(r"^rappel\s*:\s*(.+?)\W*$", str(r.get("message", "")), re.I)
    return m[1] if m else ""


def nommer(r, genre, le=True):
    s = _sujet(r)
    return ("l'" if genre == "alarme" and le else "le " if le else "") + genre + (f" « {s} »" if s else "")


def viser(suite, liste, maintenant=None):
    """Les éléments de la liste dont parle « suite » : par jour, par heure, sinon par un mot de leur texte."""
    now = maintenant or dt.datetime.now()
    t = " " + jarvis_quand.propre(suite) + " "
    restant, jour_dit, heure_dite = list(liste), None, None
    h = jarvis_quand._HEURE.search(t)
    if h:
        heure_dite = jarvis_quand.lire("à " + re.sub(r"^\s*(?:à|a|pour|vers|dès) ", "", h[0].strip()), now).moment
        t = t[:h.start()] + " " + t[h.end():]
    try:
        jour_dit = jarvis_quand._date(re.sub(r"\bde (?=\d|1er)", "le ", re.sub(rf"\bdu (?=\d|1er|{_J})", "le ", t)), now.date())[0]
    except (ValueError, OverflowError):
        return []
    mots = _mots(re.sub(rf"\b(?:demain|après-demain|aujourd'hui|ce (?:soir|matin|midi)|matin|soir|prochaine?|{_J}s?|\d+|1er|{'|'.join(jarvis_quand.MOIS)})\b", " ", t))
    if jour_dit:
        def ce_jour(r):
            q = _moment(r)
            return jour_dit.weekday() in r["repete"] if r.get("repete") else q.date() == jour_dit
        restant = [r for r in restant if ce_jour(r)]
    if heure_dite:
        restant = [r for r in restant if (_moment(r).hour, _moment(r).minute) == (heure_dite.hour, heure_dite.minute)]
    if mots:
        restant = [r for r in restant if mots <= _mots(_sujet(r) + " " + str(r.get("nom") or ""))] or \
            ([] if not (jour_dit or heure_dite) or len(restant) != 1 else [r for r in restant if mots & _mots(_sujet(r))])
    return restant


def _lesquels(liste, genre):
    une = genre == "alarme"
    dits = [(nommer(r, genre, le=False) + " " if _sujet(r) else "") + quand_dit(r) for r in sorted(liste, key=lambda r: r["quand"])[:4]]
    return f"J'en ai {len(liste)} : " + " ; ".join(dits) + f". Dis-moi l'heure de {'celle' if une else 'celui'} que tu veux."


def _miens(genre):
    """Les rappels de la personne qui parle (jamais ceux du foyer ni d'un autre), à venir."""
    c = _c()
    personne = c._pour_qui()
    return [r for r in c._lire_rappels(strict=True) if not r.get("foyer") and r.get("pour") == personne
            and r.get("quand", 0) > time.time() and c._categorie_rappel(r) == genre]


def _remplacer(ancien, neuf):
    """Ancien retiré et nouveau écrit ensemble. Faux si l'ancien n'est plus là (ou neuf=None : seulement retiré)."""
    c = _c()
    with c._verrou_rappels:
        tous = c._lire_rappels(strict=True)
        places = [i for i, r in enumerate(tous) if r == ancien]
        if not places:
            return False
        if neuf is None:
            tous.pop(places[0])
        else:
            tous[places[0]] = neuf
        c._ecrire_rappels(tous)
        c._dernier_ajout.update(quand=None, message=None, pose=0.0)
        return True


def _neuf(r, quand):
    n = dict(r, quand=quand)
    if str(r.get("message", "")).startswith("Il est ") and "c'est l'heure" in r["message"]:
        q = dt.datetime.fromtimestamp(quand)
        n["message"] = re.sub(r"^Il est .*?, c'est l'heure", f"Il est {_c()._heure_parlee(q.hour, q.minute)}, c'est l'heure", r["message"])
    return n


def _changer(m):
    c, now = _c(), dt.datetime.now()
    verbe, genre, suite = m[1], "rappel" if m[2] == "rappel" else "alarme", jarvis_quand.propre(m[3])
    miens = _miens(genre)
    if not miens:
        return "Tu n'as aucune alarme à changer." if genre == "alarme" else "Tu n'as aucun rappel à changer."
    ecart, neuf, cible = None, None, suite
    x = d = None                                           # « de 30 minutes », « d'une heure » : à la fin de la phrase
    for x in re.finditer(r"(?:^| )(?:de |d')(?=(.+?)(?: (?:plus tard|plus tôt))?$)", suite):
        d = jarvis_quand.lire_duree(x[1])
        if d and d[1] == len(x[1]):
            break
        d = None
    y = None if d else re.search(r"(?:^| )(.+?) (plus tard|plus tôt|avant|après)$", suite)
    if y and (e := jarvis_quand.duree(y[1])):
        signe = -1 if y[2] in ("plus tôt", "avant") else 1
        ecart = signe * e
        for i in re.finditer(r"(?<![\w'-])(?=\w)", y[1]):
            if jarvis_quand.lire_duree(y[1][i.start():]):
                cible = y[1][:i.start()]
                break
    elif d and d[1] == len(x[1]) and d[0] < 86400 and not re.search(r" (?:à|a|pour) \S*\d", suite):
        if verbe[:4] in ("chan", "modi"):                  # « change mon réveil de 7 heures » : lequel, mais pas en quoi
            return "Pour quelle heure ? Je n'ai rien changé."
        ecart, cible = (-1 if verbe.startswith("avanc") or suite.endswith("plus tôt") else 1) * d[0], suite[:x.start()]
    else:
        # « de 7h à 8h », « à 8h », « du garage à demain 10h », « pour 8h »
        z = re.match(r"^(.*?)(?:^| )(?:à|a|pour|au|en) ((?:(?!(?: à | pour )).)*(?: à .+)?)$", suite)
        morceaux = [k.start() for k in re.finditer(r"(?:^| )(?:à|a|pour|au) ", suite)]
        for k in morceaux:
            q = jarvis_quand.lire(re.sub(r"^ ?(?:à|a|pour|au) (?=demain|après|" + _J + ")", "", suite[k:]).strip(), now)
            if q.moment or q.erreur not in (None, "heure ?"):
                neuf, cible = q, suite[:k]
                break
        if neuf is None and z is None and (jarvis_quand.lire(suite, now).moment is None):
            return "Pour quelle heure ? Je n'ai rien changé."
        if neuf is None:
            return "Pour quelle heure ? Je n'ai rien changé."
        if neuf.moment is None:
            return neuf.erreur.replace("Je n'ai rien enregistré", "Je n'ai rien changé")
    vises = viser(cible, miens, now)
    if not vises:
        return ("Je ne trouve pas cette alarme. " if genre == "alarme" else "Je ne trouve pas ce rappel. ") + "Je n'ai rien changé."
    if len(vises) > 1:
        return _lesquels(vises, genre) + " Je n'ai rien changé."
    r = vises[0]
    avant = _moment(r)
    if ecart is not None:
        q = avant + dt.timedelta(seconds=ecart)
        if r.get("repete") and q.date() != avant.date():
            return "Ce changement passerait à un autre jour. Dis-moi plutôt la nouvelle heure. Je n'ai rien changé."
    elif r.get("repete"):
        if neuf.jours:
            r_neuf = dict(r, repete=neuf.jours)
        else:
            r_neuf = r
        q = dt.datetime.fromtimestamp(c._prochaine_fois(r_neuf["repete"], neuf.moment.hour, neuf.moment.minute, time.time()))
    else:
        dit = suite[len(cible):]
        jour_dit = re.search(rf"demain|aujourd'hui|ce (?:soir|matin)|\b{_J}\b|\ble \d|\ble 1er|\bdans ", dit)
        q = neuf.moment if jour_dit else dt.datetime.combine(avant.date(), neuf.moment.time())
        if not jour_dit and q <= now:
            q = neuf.moment
    if q <= now:
        return "Ce serait déjà passé. Je n'ai rien changé."
    n = _neuf(r_neuf if ecart is None and r.get("repete") else r, q.timestamp())
    if not _remplacer(r, n):
        return "Il vient de changer. Je n'ai rien touché : redis-le-moi."
    sujet = nommer(r, genre)
    return f"C'est changé : {sujet} passe de « {quand_dit(r)} » à « {quand_dit(n)} »."


def _retirer(m, confirmer):
    """Seulement ce que la règle d'avant ne trouvait pas. None : elle garde la main."""
    avant, nom, suite = m[1], m[2], m[3]
    genre = "rappel" if nom.startswith("rappel") else "alarme"
    if re.search(r"\b(?:foyer|famille|tout le monde|ne|pas)\b", avant + suite):
        return None
    pluriel = nom.endswith("s")
    miens = _miens(genre)
    if pluriel and not _mots(suite) and re.search(r"\b(?:mes|les|tous|toutes)\b", avant) and not re.search(r"\d|demain|" + _J, suite):
        if len(miens) < 2 or confirmer is None:
            return None
        photo = [dict(r) for r in miens]
        personne = _c()._identite_rappel()

        def faire():
            if _c()._identite_rappel() != personne:
                return "Le profil a changé. Je n'ai rien supprimé."
            n = sum(1 for r in photo if _remplacer(r, None))
            return f"C'est fait, j'ai supprimé {n} {genre}{'s' if n > 1 else ''}."
        confirmer(faire)
        reveils = len(_miens("alarme")) if genre == "rappel" else 0
        reste = "" if not reveils else " Ton réveil reste." if reveils == 1 else f" Tes {reveils} réveils restent."
        return f"Tu as {len(miens)} {genre}s.{reste} Je les supprime {'tous' if genre == 'rappel' else 'toutes'} ? Dis oui pour confirmer."
    if pluriel or not (suite.strip() or miens):
        return None
    dernier = re.search(r"\b(?:derni(?:er|ère)|prochaine?)\b", avant)
    if dernier or not suite.strip(" .!?"):
        if len(miens) > 1 and not dernier:
            return _lesquels(miens, genre) + " Je n'ai rien annulé."
        return None
    vises = viser(suite, miens)
    if not vises:
        return None
    if len(vises) > 1:
        return _lesquels(vises, genre) + " Je n'ai rien annulé."
    r = vises[0]
    if r.get("repete") and re.search(rf"\bdemain\b|\baujourd'hui\b|\b{_J}\b", suite) and not re.search(rf"\b{_J}s\b", suite) \
            and not (len(r["repete"]) == 1):
        return (f"{nommer(r, genre).capitalize()} revient {quand_dit(r)}. Je ne sais pas en sauter un seul. Pour l'arrêter complètement, "
                f"dis « annule {'mon alarme' if genre == 'alarme' else 'le rappel'} de {_c()._heure_parlee(_moment(r).hour, _moment(r).minute)} ». Je n'ai rien annulé.")
    if not _remplacer(r, None):
        return None
    return f"J'ai annulé {nommer(r, genre)}, prévu{'e' if genre == 'alarme' else ''} {quand_dit(r)}."


def _minuteur(t):
    """« ajoute 5 minutes (au minuteur) », « enlève 2 minutes au minuteur des pâtes », « prolonge le minuteur de 5 minutes »."""
    c = _c()
    s = jarvis_quand.propre(t)
    d = jarvis_quand.duree(s)
    if d is None:
        return None
    parle = "minuteur" in s or "compte à rebours" in s
    nu = re.fullmatch(rf"(?:jarvis,? )?(?:{_AJOUTER}|{_ENLEVER})(?:[- ](?:moi|y|lui))? (?:encore )?(?:de )?(.+?)(?: (?:de plus|en plus|supplémentaires?|dessus))?", s)
    lu = jarvis_quand.lire_duree(nu[1]) if nu else None
    if not parle and not (lu and lu[1] == len(nu[1])):
        return None
    liste = _miens("minuteur")
    if not liste:
        return "Aucun minuteur ne tourne en ce moment. Je n'en ai pas lancé." if parle or lu else None
    if len(liste) > 1:
        reste = _mots(re.sub(rf"\b(?:{_AJOUTER}|{_ENLEVER}|minuteurs?|minutes?|secondes?|heures?|demi-heure|quart|dessus|plus)\b|\d+", " ", s)) \
            - _mots(" ".join(jarvis_quand.NOMBRES))
        nommes = [r for r in liste if r.get("nom") and reste & _mots(r["nom"])]
        if len(nommes) != 1:
            noms = [str(r.get("nom") or "celui qui sonne dans " + c._duree_parlee(max(1, int(r["quand"] - time.time())))) for r in liste[:4]]
            return f"J'ai {len(liste)} minuteurs : " + " ; ".join(noms) + ". Dis-moi lequel. Je n'ai rien changé."
        liste = nommes
    r = liste[0]
    plus = not re.match(rf"^(?:jarvis,? )?{_ENLEVER}\b", s)
    quand = r["quand"] + (d if plus else -d)
    if quand - time.time() < 5:
        return f"Il reste moins que ça : le minuteur sonne dans {c._duree_parlee(max(1, int(r['quand'] - time.time())))}. Je n'ai rien changé."
    n = dict(r, quand=quand)
    if not r.get("nom") and str(r.get("message", "")).startswith("Le minuteur de "):
        n["message"] = "Le minuteur est terminé."
    if not _remplacer(r, n):
        return "Ce minuteur vient de se terminer."
    c._dernier_minuteur.clear()
    c._dernier_minuteur.update(pose=0.0)
    nom = f" {r['nom']}" if r.get("nom") else ""
    return f"D'accord, le minuteur{nom} sonnera dans {c._duree_parlee(max(1, int(round(quand - time.time()))))}."


def commande(t, confirmer=None):
    """La réponse, ou None si la demande n'est pas pour ce module."""
    p = jarvis_quand.propre(t)
    if not re.search(r"minuteur|rappel|réveil|alarme|compte à rebours|minutes?\b|secondes?\b|heure", p):
        return None
    if re.search(r"\b(?:rappelle|préviens|réveille)[- ](?:moi|nous)\b", p):
        return None
    c = _c()
    import jarvis_extras
    invite = jarvis_extras.invite()
    if _PAUSE.match(p):
        liste = _miens("minuteur")
        if not liste:
            return "Aucun minuteur ne tourne en ce moment."
        reste = c._duree_parlee(max(1, int(min(r["quand"] for r in liste) - time.time())))
        return f"Je ne sais pas mettre un minuteur en pause : il sonnera dans {reste}. Je peux lui ajouter du temps, dis par exemple « ajoute 5 minutes au minuteur »."
    try:
        if _MINUTEUR.match(p) and not re.search(r"\b(?:liste|courses|panier|agenda|rendez-vous)\b", p):
            r = _minuteur(p)
            if r:
                return r
        m = _CHANGER.match(p)
        if m:
            return jarvis_extras.REFUS_FOYER if invite else _changer(m)
        m = _RETIRER.match(p)
        if m and not invite:
            return _retirer(m, confirmer)
    except (OSError, c.RappelNonEnregistre):
        return "Je n'ai rien changé : le fichier des rappels est occupé. Redis-le-moi dans un instant."
    return None
