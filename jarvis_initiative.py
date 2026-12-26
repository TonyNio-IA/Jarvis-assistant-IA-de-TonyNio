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
                     r"|\bplus de (?:propositions?|suggestions?)\b"
                     # 2.17 (objectif 14) : « arrête de me proposer des routines », « cesse de me proposer des choses »
                     r"|\b(?:arrete|cesse)\w* de (?:me |nous )?proposer\b")
_SUGGESTIONS = re.compile(r"\b(?:tes|les|des|de) (?:propositions?|suggestions?|initiatives?)\b")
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
        return True
    except OSError as e:
        print("Initiative :", e)
        return False


def _profil():
    try:
        import jarvis_profils
        return jarvis_profils.auteur_memoire(jarvis_profils.actif()) or "_"
    except Exception:
        return None


def actif():
    return _lire().get("actif", True) is not False


def categorie(phrase):
    """L'habitude dont parle la phrase (« meteo », « meteo_demain », « infos », « agenda ») ou None."""
    t = _n(phrase)
    if re.search(r"\btaquin\w*",t):
        return None  # Une préférence de ton ne constitue pas une demande météo.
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


# Réutiliser uniquement les habitudes déjà autorisées. Aucun historique de navigation.
_CLINS = {
    "meteo": (" Je garde le parapluie à portée de main, par principe.", " Un petit rayon de soleil en prime, si je pouvais !"),
    "infos": (" Je vais finir par demander une carte de presse.", " On va finir par ouvrir notre propre rédaction !"),
}
def _clin(p, cat, vus, ts, reponse):
    import jarvis_caractere as c
    sujet = "meteo" if cat == "meteo_demain" else cat
    if (sujet not in _CLINS or not p.get("humour_habitudes") or sujet in p.get("sans_humour", [])
            or ts - p.get("dernier_clin", 0) < 86400 or len(vus) < 3
            or len({datetime.date.fromtimestamp(x) for x in vus if x <= ts}) < 3
            or not c.actif() or c.niveau() < 2
            or re.search(r"\?|alerte|danger|mort|décès|guerre|accident|inondation|impossible|désolé|erreur|indisponible|je ne",reponse,re.I)):
        return ""
    p.update(dernier_clin=ts, sujet_clin=sujet)
    return _CLINS[sujet][int(c.personnage()=="denise")]


def _humour(n):
    m = re.fullmatch(r"(tu peux me taquiner|arrete de me taquiner|ne me taquine plus|cesse de me taquiner) (?:sur (?:mes habitudes|la meteo|les (?:infos|actualites))|la dessus)",n)
    if not m:
        return None
    profil = _profil()
    if not profil or profil == "_" or _empeche():
        return "Je ne peux pas régler ces plaisanteries avec ce profil."
    oui = m[1].startswith("tu peux")
    with _verrou:
        d = _lire()
        p = d.setdefault("profils",{}).setdefault(profil,{})
        if n.endswith("habitudes"):
            p["humour_habitudes"] = oui
            msg = "D'accord pour quelques plaisanteries sur les habitudes." if oui else "Je ne plaisanterai plus sur les habitudes."
        else:
            dernier = n.endswith("dessus")
            sujet = p.get("sujet_clin") if dernier else ("meteo" if n.endswith("meteo") else "infos")
            if sujet not in _CLINS or (dernier and not 0 <= _now() - p.get("dernier_clin",0) <= 120):
                return "Sur quel sujet ? La météo ou les actualités ?"
            exclus = set(p.get("sans_humour",[]))
            (exclus.discard if oui else exclus.add)(sujet)
            p["sans_humour"] = sorted(exclus)
            nom = "ce sujet" if dernier else HABITUDES[sujet][1][0]
            msg = ("Je peux de nouveau plaisanter sur " if oui else "Je ne plaisanterai plus sur ") + nom + "."
        if _profil() != profil or not _ecrire(d):
            return "Je n'ai pas pu enregistrer ce réglage."
        return msg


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
    if not profil:
        return ""
    with _verrou:
        d = _lire()
        p = d.setdefault("profils", {}).setdefault(profil, {})
        if p.get("observer") is False:        # 2.17 (objectif 14) : ce profil a demandé qu'on ne note plus ses habitudes
            return ""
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
        clin = ""
        if not proposition and d.get("actif", True) and profil != "_" and _profil() == profil:
            clin = _clin(p, cat, vus, ts, reponse)
        # Une écriture ratée ne doit déclencher ni proposition ni confirmation.
        if _profil() != profil or not _ecrire(d):
            return ""
    if not proposition:
        return clin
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
    p = d.get("profils", {}).get(profil, {})
    phrase = p.get("phrases", {}).get(cat)
    if not profil or profil != _profil() or _empeche() or not phrase or p.get("observer") is False:
        return "Je n’ai rien programmé."
    prof = None if profil == "_" else profil
    R._garder(prof, nom, [phrase])
    RP.programmer(prof, R._n(nom), heure=heure, jours=jours)
    RP.regler_actif(True, prof)
    h, m = (int(x) for x in heure.split(":"))
    quand = f"{RP._jours_dits(jours)} à {RP._heure_dite(h, m)}"
    if _vous():
        return (f"C'est fait : {quand}, je lance la routine « {nom} ». Pour l'arrêter, dites : supprime la routine {nom}.")
    return f"C'est fait : {quand}, je lance la routine « {nom} ». Pour l'arrêter, dis : supprime la routine {nom}."


# 2.17 (objectif 14) : l'apprentissage des habitudes se règle par profil, à la voix, et se consulte
_NOTER = r"(?:apprendre|retenir|noter|observer|surveiller|remarquer|enregistrer|memoriser)"
_NOTE = r"(?:apprends|retiens|note|observe|surveille|remarque|enregistre|memorise)"
_NE_PLUS_OBSERVER = re.compile(r"\b(?:arrete|cesse|stop)\w* (?:d'|de )" + _NOTER + r" (?:mes|nos) habitudes\b"
                               r"|\b(?:ne |n')?" + _NOTE + r" (?:plus|pas) (?:mes|nos) habitudes\b"
                               r"|\bje (?:ne )?veux (?:plus|pas) que tu " + _NOTE + r"s? (?:mes|nos) habitudes\b")
_OBSERVER = re.compile(r"^(?:tu peux |tu as le droit d'|tu as le droit de |je veux bien que tu |je t'autorise a |recommence a |remets toi a |oui )?"
                       r"(?:" + _NOTER + "|" + _NOTE + r"s?) (?:de nouveau |a nouveau |encore )?(?:mes|nos) habitudes(?: de nouveau| a nouveau)?$")
_LIRE_HABITUDES = re.compile(r"^(?:dis moi )?(?:qu'est ce que je te demande le plus(?: souvent)?|(?:quelles|quelle) habitudes? (?:tu as|as tu|avez vous|vous avez) "
                             r"(?:remarquee?s?|observee?s?|notee?s?|apprise?s?|retenue?s?)(?: chez moi| sur moi)?|qu'est ce que tu as (?:remarque|observe|note) "
                             r"(?:de|sur|dans|comme) (?:mes )?habitudes|est ce que tu (?:apprends|notes|observes|retiens) mes habitudes)$")
_PROPOSER_ROUTINE = re.compile(r"^(?:propose moi|suggere moi|tu as|as tu|tu aurais|aurais tu) une routine(?: a me proposer| pour moi)?$")
_HEURE_HABITUDE = re.compile(r"^(?:d'habitude |en general |habituellement )?(?:a quelle heure|vers quelle heure|quand) (?:est ce que )?(?:je |j')(?P<quoi>.+?)"
                             r"(?: d'habitude| habituellement| en general| le plus souvent| d'ordinaire)?$")
_NOMS = {"meteo": "la météo", "meteo_demain": "la météo du lendemain", "infos": "les actualités", "agenda": "l'agenda"}
CE_QUE_JE_NOTE = "je note seulement les moments où {tu} me {demandes} la météo, les actualités ou l'agenda"


def _note(vous):
    return CE_QUE_JE_NOTE.format(tu="vous" if vous else "tu", demandes="demandez" if vous else "demandes")


def _notees(profil, ts):
    """Pour ce profil : [(habitude, nombre de fois sur 14 jours, moment le plus fréquent, heure médiane)]."""
    p = _lire().get("profils", {}).get(profil, {})
    resume = []
    for cat, moments in p.get("vus", {}).items():
        recents = [x for x in moments if ts - FENETRE_JOURS * 86400 <= x <= ts]
        if not recents or cat not in _NOMS:
            continue
        heures = [datetime.datetime.fromtimestamp(x).hour for x in recents]
        parts = [_moment(h) for h in heures]
        resume.append((cat, len(recents), max(set(parts), key=parts.count), int(statistics.median(heures))))
    return sorted(resume, key=lambda x: -x[1])


def oublier(profil=None):
    """Efface ce qui a été noté pour ce profil (les moments et les phrases), pas les routines déjà créées. Rend le
    nombre de moments effacés."""
    profil = profil or _profil()
    if not profil:
        return 0
    with _verrou:
        d = _lire()
        p = d.get("profils", {}).get(profil)
        if not p:
            return 0
        n = sum(len(v) for v in p.get("vus", {}).values())
        if n or p.get("phrases") or p.get("sujet_clin"):
            p.pop("sujet_clin", None)
            p.pop("dernier_clin", None)
            p["vus"], p["phrases"] = {}, {}
            if not _ecrire(d):
                raise OSError("Impossible d’effacer les habitudes de ce profil.")
        return n


def _habitudes(n):
    vous = _vous()
    regler = _NE_PLUS_OBSERVER.search(n) or _OBSERVER.fullmatch(n)
    lire = _LIRE_HABITUDES.fullmatch(n) or _PROPOSER_ROUTINE.fullmatch(n)
    heure = None if (regler or lire) else _HEURE_HABITUDE.fullmatch(n)
    if heure and not (re.search(r"\b(?:d'habitude|habituellement|en general|le plus souvent|d'ordinaire)\b", n)
                      and re.search(r"\b(?:demande|lance|ouvre|ecoute|regarde|mets|joue|utilise|consulte)\w*\b", heure.group("quoi"))):
        heure = None
    if not (regler or lire or heure):
        return None
    if _empeche():
        return "Je ne note aucune habitude en mode invité, enfant ou jeu."
    profil, ts = _profil(), _now()
    if not profil:
        return "Profil indisponible."
    if regler:
        observer = not _NE_PLUS_OBSERVER.search(n)
        with _verrou:
            d = _lire()
            d.setdefault("profils", {}).setdefault(profil, {})["observer"] = observer
            if _profil() != profil or not _ecrire(d):
                return "Je n'ai pas pu enregistrer ce réglage. Le suivi des habitudes reste inchangé."
        if not observer:
            return ("Entendu, je ne note plus vos habitudes sur ce profil. Ce que j'avais déjà noté reste sur ce PC : dites « oublie mes "
                    "habitudes » pour l'effacer." if vous else
                    "D'accord, je ne note plus tes habitudes sur ce profil. Ce que j'avais déjà noté reste sur ce PC : dis « oublie mes "
                    "habitudes » pour l'effacer.")
        return (("Entendu. Sur ce profil, " if vous else "D'accord. Sur ce profil, ") + _note(vous) + ", pour " +
                ("vous" if vous else "te") + " proposer de m'en occuper. Ça reste sur ce PC, et rien n'est programmé sans " +
                ("votre" if vous else "ton") + " accord.")
    if _lire().get("profils", {}).get(profil, {}).get("observer") is False:
        return ("Je ne note pas vos habitudes sur ce profil : vous me l'avez demandé. Dites « tu peux apprendre mes habitudes » pour "
                "que je recommence." if vous else
                "Je ne note pas tes habitudes sur ce profil : tu me l'as demandé. Dis « tu peux apprendre mes habitudes » pour que je "
                "recommence.")
    notees = _notees(profil, ts)
    if heure:
        cat = categorie(heure.group("quoi"))
        trouve = next((x for x in notees if x[0] == cat), None) if cat else None
        if trouve:
            return (f"D'habitude, {'vous me demandez' if vous else 'tu me demandes'} {_NOMS[cat]} plutôt le {trouve[2]}, vers {trouve[3]} "
                    f"heure{'s' if trouve[3] > 1 else ''} : {trouve[1]} fois sur les {FENETRE_JOURS} derniers jours.").replace("le après-midi", "l'après-midi").replace("le nuit", "la nuit")
        return "Je ne retiens pas ça : sur ce profil, " + _note(vous) + "."
    fin = ""
    if _PROPOSER_ROUTINE.fullmatch(n):
        fin = (f" Quand une demande revient au moins {JOURS_MINI} jours à la même heure, je propose de la programmer. "
               + ("Vous pouvez aussi dire « crée une routine »." if vous else "Tu peux aussi dire « crée une routine »."))
    if not notees:
        return "Je n'ai encore noté aucune habitude sur ce profil : " + _note(vous) + ", quand c'est souvent à la même heure." + fin
    detail = " ; ".join(f"{_NOMS[c]} {k} fois, plutôt {'l' + chr(39) if m == 'après-midi' else 'la ' if m == 'nuit' else 'le '}{m}" for c, k, m, _h in notees)
    return f"Sur ce profil, j'ai noté sur les {FENETRE_JOURS} derniers jours : {detail}. Ça reste sur ce PC." + fin


def commande(t):
    """« arrête tes propositions », « tu peux de nouveau me proposer des choses » ; 2.17 : « arrête d'apprendre mes
    habitudes », « qu'est-ce que je te demande le plus souvent »."""
    n = _n(t)
    reponse = _humour(n) or _habitudes(n)
    if reponse:
        return reponse
    remettre = _REMETTRE.search(n)
    sens = __import__("jarvis_nature").sens_mode(t) if remettre or _SUGGESTIONS.search(n) else ""      # 2.23 (n° 271)
    if remettre and sens == "rien":
        return "D'accord, je ne change rien."
    if _COUPER.search(n) or (sens == "couper" and _SUGGESTIONS.search(n)):
        with _verrou:
            d = _lire()
            d["actif"] = False
            if not _ecrire(d):
                return "Je n'ai pas pu enregistrer ce réglage. Les propositions restent inchangées."
        return ("Entendu, je ne vous proposerai plus rien de moi-même." if _vous() else
                "D'accord, je ne te proposerai plus rien de moi-même.")
    if remettre:
        with _verrou:
            d = _lire()
            d["actif"] = True
            if not _ecrire(d):
                return "Je n'ai pas pu enregistrer ce réglage. Les propositions restent inchangées."
        return ("Très bien : quand je remarquerai une habitude, je vous proposerai de m'en occuper."
                if _vous() else "D'accord : quand je remarquerai une habitude, je te proposerai de m'en occuper.")
    return None
