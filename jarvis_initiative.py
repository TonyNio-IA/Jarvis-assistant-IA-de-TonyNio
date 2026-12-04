# -*- coding: utf-8 -*-
"""
JARVIS 2 - l'initiative : Jarvis remarque une habitude et propose, UNE seule fois, de s'en occuper tout seul.

Exemple : tu demandes la météo presque chaque matin vers 8 h. Le 4e jour (dont 2 dans la semaine), après la réponse,
Jarvis ajoute : « Au fait, tu me demandes la météo presque chaque matin : tu veux que je te la donne tout seul, tous
les jours à 8 heures ? Dis oui pour confirmer. » Sur « oui », il crée la routine (« météo du matin ») et la programme
(jarvis_routines + jarvis_routines_prog). Sinon, rien : la proposition n'est jamais refaite pour cette habitude.
Seulement en semaine ? Jarvis attend d'avoir vu passer un week-end sans la demande, puis propose « en semaine ».

Le bon moment : juste après la demande elle-même (la personne est là, elle vient de parler de ce sujet), jamais au
milieu d'autre chose, jamais en mode enfant ni invité, une proposition par jour au plus.
« arrête tes propositions » / « ne me propose plus rien » coupe tout ; « tu peux de nouveau me proposer » remet.

Ce qui est gardé (initiative.json, sur ce PC seulement, jamais envoyé) : pour chaque habitude, les moments où elle a
été demandée (60 jours au plus) et la dernière phrase dite, pour la rejouer telle quelle dans la routine.
"""
import datetime
import os
import re
import statistics
import threading
import time
import unicodedata

import jarvis_config
import jarvis_donnees

FICHIER = jarvis_config.chemin("initiative.json")
_fichier_force = None          # essais : chemin imposé
maintenant = None              # essais : fonction qui renvoie l'horodatage
_verrou = threading.Lock()

GARDE_JOURS = 60
FENETRE_JOURS = 14             # l'habitude se regarde sur les 14 derniers jours
JOURS_MINI = 4                 # au moins 4 jours différents à la même heure (à 1 h près)...
RECENTS_MINI = 2               # ...dont 2 dans les 7 derniers jours
ECART_HEURE = 1.0              # heures
PAR_JOUR = 1                   # une proposition par jour au plus, toutes habitudes confondues

# habitude -> (motif de la demande, ce qu'elle est (tu, vous), pronom, nom de la routine)
HABITUDES = {
    "meteo": (r"\b(?:meteo|quel temps|temps qu'il fait|temps fait il|il va pleuvoir|va t il pleuvoir|temperature dehors)\b",
              ("la météo", "la météo"), "la", "météo"),
    "infos": (r"^(?:(?:donne|dis|lis)[- ]moi |quelles sont |c'est quoi )?(?:les |des )?(?:actualites|actus|infos|informations|"
              r"nouvelles)(?: du jour| d'aujourd'hui| de ce matin| du moment)?$",
              ("les actualités", "les actualités"), "les", "actualités"),
    "agenda": (r"\b(?:mon agenda|mes rendez[- ]vous|qu'est[- ]ce que j'ai (?:aujourd'hui|de prevu|au programme)|"
               r"mon programme (?:du jour|d'aujourd'hui))\b",
               ("ton agenda", "votre agenda"), "le", "agenda"),
}
_COMPILEES = {k: re.compile(v[0]) for k, v in HABITUDES.items()}
_COUPER = re.compile(r"\b(?:arrete|cesse|stop)\w*\b.{0,20}\b(?:propositions?|suggestions?|initiatives?)\b"
                     r"|\bne me propose plus\b|\bdesactive\w*\b.{0,15}\b(?:propositions?|suggestions?|initiatives?)\b"
                     r"|\bplus de (?:propositions?|suggestions?)\b")
_REMETTRE = re.compile(r"\b(?:tu peux (?:de nouveau|a nouveau|encore) me proposer|reactive\w*\b.{0,15}\b(?:propositions?|"
                       r"suggestions?|initiatives?)|remets? (?:tes|les) (?:propositions?|suggestions?)|active\w*\b.{0,15}\b"
                       r"(?:propositions?|suggestions?|initiatives?))\b")


def _now():
    return maintenant() if maintenant else time.time()


def _n(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", t)
    return re.sub(r"\s+", " ", re.sub(r"[^\w' ]", " ", t)).strip()


def _chemin():
    if _fichier_force:
        return _fichier_force
    if os.environ.get("JARVIS_JOURNAL_ESSAI"):     # suite d'essais : jamais dans le vrai fichier (comme le journal des rapports)
        return os.path.join(os.path.dirname(os.environ["JARVIS_JOURNAL_ESSAI"]), "initiative.json")
    return FICHIER


def _lire():
    d = jarvis_donnees.lire_json(_chemin(), signaler=False) if os.path.exists(_chemin()) else {}
    return d if isinstance(d, dict) else {}


def _ecrire(d):
    try:
        jarvis_donnees.ecrire_json_ou_erreur(_chemin(), d, indent=1)
    except OSError as e:
        print("Initiative :", e)


def _profil():
    try:
        import jarvis_profils
        return jarvis_profils.actif() or "_"
    except Exception:
        return "_"


def actif():
    return _lire().get("actif", True) is not False


def categorie(phrase):
    """L'habitude dont parle la phrase (« meteo », « meteo_demain », « infos », « agenda ») ou None."""
    t = _n(phrase)
    if not t or len(t.split()) > 12 or re.search(r"\b(?:a|en|au|aux)\s+[a-z]{3,}", t) and "meteo" in t \
            and not re.search(r"\b(?:a la maison|chez moi|ici|dehors)\b", t):
        return None                           # « la météo à Paris » : une autre ville, pas l'habitude d'ici
    for cle, rx in _COMPILEES.items():
        if rx.search(t):
            if cle == "meteo" and re.search(r"\bdemain\b", t):
                return "meteo_demain"
            if cle == "meteo" and re.search(r"\b(?:semaine|week end|weekend|hier|lundi|mardi|mercredi|jeudi|vendredi|samedi|"
                                            r"dimanche)\b", t):
                return None
            return cle
    return None


def _moment(h):
    return "matin" if 5 <= h < 11 else "midi" if h < 14 else "après-midi" if h < 18 else "soir" if h < 23 else "nuit"


def habitude(vus, ts):
    """(heure "HH:MM", jours, moment) si les moments vus forment une habitude à l'heure de ts, sinon None."""
    debut = ts - FENETRE_JOURS * 86400
    heure_ts = datetime.datetime.fromtimestamp(ts)
    h_now = heure_ts.hour + heure_ts.minute / 60
    proches = []
    for x in vus:
        if debut <= x <= ts:
            d = datetime.datetime.fromtimestamp(x)
            h = d.hour + d.minute / 60
            if abs(h - h_now) <= ECART_HEURE:
                proches.append((d.date(), h, d.weekday(), x))
    jours = {p[0] for p in proches}
    recents = {p[0] for p in proches if p[3] >= ts - 7 * 86400}
    if len(jours) < JOURS_MINI or len(recents) < RECENTS_MINI:
        return None
    par_jour = {}
    for date, h, wd, _ in sorted(proches):
        par_jour.setdefault(date, (h, wd))            # la première demande de chaque jour
    heures = [h for h, _ in par_jour.values()]
    semaine = [wd for _, wd in par_jour.values()]
    hm = statistics.median(heures)
    minutes = int(hm * 60) // 15 * 15                 # au quart d'heure, un peu avant l'heure habituelle
    if all(w < 5 for w in semaine):
        dates = sorted(par_jour)
        vus_jours = {(dates[0] + datetime.timedelta(days=i)).weekday() for i in range((dates[-1] - dates[0]).days + 1)}
        if not vus_jours & {5, 6}:
            return None           # pas encore de week-end entre deux demandes : on ne sait pas si c'est « en semaine »
        js = list(range(5))
    elif all(w >= 5 for w in semaine):
        js = [5, 6]
    else:
        js = list(range(7))
    return f"{minutes // 60:02d}:{minutes % 60:02d}", js, _moment(minutes // 60)


def _vous():
    try:
        import jarvis_caractere
        return jarvis_caractere.vouvoie()
    except Exception:
        return False


def _empeche(enfant=False, invite=False):
    if enfant or invite:
        return True
    try:                                     # 2.04 : pas de proposition pendant le mode jeu
        import jarvis_mode_jeu
        if jarvis_mode_jeu.actif():
            return True
    except Exception:
        pass
    try:
        import jarvis_enfant
        import jarvis_extras
        return bool(jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return False


def apres(phrase, reponse, demander_confirmation, enfant=False, invite=False):
    """Après une réponse locale de Jarvis : note la demande si c'est une habitude possible, et renvoie la phrase de
    proposition à ajouter (en préparant le « oui »), ou « »."""
    if not reponse or not isinstance(reponse, str) or _empeche(enfant, invite):
        return ""
    cat = categorie(phrase)
    if not cat:
        return ""
    ts = _now()
    profil = _profil()
    with _verrou:
        d = _lire()
        p = d.setdefault("profils", {}).setdefault(profil, {})
        vus = [x for x in p.get("vus", {}).get(cat, []) if ts - x < GARDE_JOURS * 86400] + [ts]
        p.setdefault("vus", {})[cat] = vus[-120:]
        p.setdefault("phrases", {})[cat] = str(phrase).strip()[:120]
        proposition = None
        if d.get("actif", True) is not False and cat not in p.get("proposes", {}):
            aujourd_hui = datetime.date.fromtimestamp(ts).isoformat()
            if sum(1 for x in d.get("dites", []) if x == aujourd_hui) < PAR_JOUR:
                proposition = habitude(vus, ts)
                if proposition and _deja_programmee(cat, profil):
                    p.setdefault("proposes", {})[cat] = ts        # déjà automatisée par la personne : on ne propose rien
                    proposition = None
                if proposition:
                    p.setdefault("proposes", {})[cat] = ts
                    d["dites"] = [x for x in d.get("dites", []) if x >= aujourd_hui] + [aujourd_hui]
        _ecrire(d)
    if not proposition:
        return ""
    heure, jours, moment = proposition
    nom = _nom_routine(cat, moment)
    texte = _texte(cat, heure, jours, moment)
    demander_confirmation(lambda: accepter(cat, heure, jours, nom, profil))
    return " " + texte


def _nom_routine(cat, moment):
    base = HABITUDES["meteo" if cat == "meteo_demain" else cat][3]
    if cat == "meteo_demain":
        base = "prévisions"        # « météo de demain du soir » : 5 mots, trop long pour « supprime la routine … »
    return f"{base} du {moment}" if moment in ("matin", "midi", "soir") else f"{base} de l'{moment}" if moment == "après-midi" \
        else base


def _texte(cat, heure, jours, moment):
    import jarvis_routines_prog as RP
    h, m = (int(x) for x in heure.split(":"))
    quand = f"{RP._jours_dits(jours)} à {RP._heure_dite(h, m)}"
    vous = _vous()
    base = "meteo" if cat == "meteo_demain" else cat
    objet = HABITUDES[base][1][1 if vous else 0] + (" de demain" if cat == "meteo_demain" else "")
    pronom = HABITUDES[base][2]
    pr = {"la": "la", "le": "le", "les": "les"}[pronom]
    chaque = {"matin": "chaque matin", "midi": "chaque midi", "après-midi": "chaque après-midi", "soir": "chaque soir"}.get(
        moment, "souvent à cette heure-ci")
    if vous:
        return (f"Au fait, vous me demandez {objet} presque {chaque} : voulez-vous que je vous {pr} donne tout seul, "
                f"{quand} ? Dites oui pour confirmer.")
    return f"Au fait, tu me demandes {objet} presque {chaque} : tu veux que je te {pr} donne tout seul, {quand} ? Dis oui pour confirmer."


def _deja_programmee(cat, profil):
    """La personne a déjà une routine programmée qui fait cette demande : rien à proposer."""
    try:
        import jarvis_routines as R
        import jarvis_routines_prog as RP
        prof = None if profil == "_" else profil
        taches = RP.taches(prof)
        for cle, v in R.routines(prof).items():
            if cle in taches and any(categorie(a) == cat for a in v.get("actions", [])):
                return True
    except Exception:
        pass
    return False


def accepter(cat, heure, jours, nom, profil):
    """Le « oui » : crée la routine avec la phrase habituelle, la programme et allume les routines programmées."""
    import jarvis_routines as R
    import jarvis_routines_prog as RP
    d = _lire()
    phrase = d.get("profils", {}).get(profil, {}).get("phrases", {}).get(cat) or "quelle est la météo"
    prof = None if profil == "_" else profil
    R._garder(prof, nom, [phrase])
    RP.programmer(prof, R._n(nom), heure=heure, jours=jours)
    RP.regler_actif(True, prof)
    h, m = (int(x) for x in heure.split(":"))
    quand = f"{RP._jours_dits(jours)} à {RP._heure_dite(h, m)}"
    if _vous():
        return (f"C'est fait : {quand}, je lance la routine « {nom} ». Pour l'arrêter, dites : supprime la routine {nom}.")
    return f"C'est fait : {quand}, je lance la routine « {nom} ». Pour l'arrêter, dis : supprime la routine {nom}."


def commande(t):
    """« arrête tes propositions », « tu peux de nouveau me proposer des choses »."""
    n = _n(t)
    if _COUPER.search(n):
        with _verrou:
            d = _lire()
            d["actif"] = False
            _ecrire(d)
        return ("Entendu, je ne vous proposerai plus rien de moi-même." if _vous() else
                "D'accord, je ne te proposerai plus rien de moi-même.")
    if _REMETTRE.search(n):
        with _verrou:
            d = _lire()
            d["actif"] = True
            _ecrire(d)
        return ("Très bien : quand je remarquerai une habitude, je vous proposerai de m'en occuper."
                if _vous() else "D'accord : quand je remarquerai une habitude, je te proposerai de m'en occuper.")
    return None
