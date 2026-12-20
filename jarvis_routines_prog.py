# -*- coding: utf-8 -*-
"""
JARVIS - routines programmées (1.85, décidé avec Tonynio le 01/12/2026).

Une routine vocale (jarvis_routines) peut partir toute seule : à une heure précise, certains jours (tous, en semaine, le
week-end, un jour), au démarrage de Jarvis, ou à ton retour après un long silence.
- ÉTEINT PAR DÉFAUT : on l'allume dans les Réglages (Alertes), pour chaque profil séparément.
- Jarvis annonce toujours ce qu'il fait (« Je lance ta routine du matin »).
- Jarvis éteint à l'heure prévue : la routine part au démarrage seulement si le retard ne dépasse pas 1 heure ; sinon elle
  est sautée, et la raison est notée (« quelles routines ont été sautées ? »).
- Propres à chaque profil ; jamais en mode enfant ni invité. Pendant les heures calmes, elles partent quand même : ce que
  tu programmes toi-même sonne toujours (décision de Tonynio, 01/12/2026), comme un rappel.
- Programmée à la voix : Jarvis relit « tous les jours à 7 heures 30 » et attend ton « oui ». Annulable.
- Les garde-fous de jarvis_routines restent : jamais d'extinction, de suppression, d'envoi de message, d'installation.
À la voix :
  « programme la routine du matin à 7 h 30 tous les jours »   « lance la routine soirée en semaine à 19 h »
  « lance la routine travail au démarrage »   « lance la routine accueil après une heure de silence »
  « quelles routines sont programmées ? »   « retire la programmation de la routine du matin »
"""
import datetime
import json
import os
import re
import threading
import time

import jarvis_config
import jarvis_donnees
import jarvis_routines as R

FICHIER = jarvis_config.chemin("routines_prog.json")
ACTIF_AFFICHE = False            # valeur montrée dans les Réglages (le vrai état est par profil, dans routines_prog.json)
RETARD_MAX_S = 3600              # une routine ratée de plus d'une heure est sautée (et notée)
SILENCE_DEFAUT_MIN = 60
DEMARRAGE_ENTRE_S = 1800         # au démarrage : pas deux fois de suite en moins d'une demi-heure
DELAI_CONFIRMATION_S = 60
ATTENTE_DEMARRAGE_S = 75         # après le démarrage de Jarvis, avant de lancer les routines « au démarrage »
PAS_S = 15
MAX_NOTES = 20
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_verrou = threading.Lock()
_etat = {"attente": None, "dernier_echange": None, "en_cours": False, "lance": False}
_ctx = {"annoncer": None, "executer": None, "en_attente": lambda: False}


# ---------- le fichier (par profil) ----------

def _lire():
    try:
        d = jarvis_donnees.lire_json(FICHIER, signaler=False)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    tmp = FICHIER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FICHIER)


def _cle_profil(profil=None):
    p = R._profil() if profil is None else profil
    return R._cle_personne(p)


def _donnees(profil=None):
    d = _lire().get(_cle_profil(profil))
    return d if isinstance(d, dict) else {}


def _modifier(profil, fonction):
    with _verrou:
        d = _lire()
        p = d.setdefault(_cle_profil(profil), {})
        fonction(p)
        _ecrire(d)


def actif(profil=None):
    return bool(_donnees(profil).get("actif"))


def regler_actif(valeur, profil=None):
    global ACTIF_AFFICHE
    _modifier(profil, lambda p: p.__setitem__("actif", bool(valeur)))
    ACTIF_AFFICHE = bool(valeur)


def actualiser_affichage():
    """Au changement de profil : le réglage montré est celui de CE profil."""
    global ACTIF_AFFICHE
    ACTIF_AFFICHE = actif()


def taches(profil=None):
    t = _donnees(profil).get("taches")
    return t if isinstance(t, dict) else {}


def programmer(profil, cle, heure=None, jours=None, demarrage=False, silence=None):
    def f(p):
        p.setdefault("taches", {})[cle] = {"heure": heure, "jours": sorted(jours) if jours else list(range(7)),
                                           "demarrage": bool(demarrage), "silence": silence}
    _modifier(profil, f)


def retirer(profil, cle):
    avant = taches(profil).get(cle)

    def f(p):
        p.get("taches", {}).pop(cle, None)
        p.get("faits", {}).pop(cle, None)
    _modifier(profil, f)
    return avant


def _noter_saute(profil, cle, nom, raison, maintenant):
    def f(p):
        notes = p.setdefault("sautees", [])
        notes.append({"nom": nom, "quand": datetime.datetime.fromtimestamp(maintenant).strftime("%d/%m %H:%M"), "raison": raison})
        del notes[:-MAX_NOTES]
    _modifier(profil, f)


# ---------- dire une programmation ----------

def _heure_dite(h, m):
    if h == 0 and m == 0:
        return "minuit"
    if h == 12 and m == 0:
        return "midi"
    return f"{h} heure{'s' if h > 1 else ''}" + (f" {m}" if m else "")


def _jours_dits(jours):
    jours = sorted(set(jours or range(7)))
    if jours == list(range(7)):
        return "tous les jours"
    if jours == list(range(5)):
        return "en semaine"
    if jours == [5, 6]:
        return "le week-end"
    noms = [JOURS[j] + "s" for j in jours]
    return "tous les " + (noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1])


def _silence_dit(minutes):
    if minutes % 60 == 0:
        h = minutes // 60
        return f"après {'une heure' if h == 1 else str(h) + ' heures'} de silence"
    return f"après {minutes} minutes de silence"


def decrire(tache):
    morceaux = []
    if tache.get("heure"):
        h, m = (int(x) for x in tache["heure"].split(":"))
        morceaux.append(f"{_jours_dits(tache.get('jours'))} à {_heure_dite(h, m)}")
    if tache.get("demarrage"):
        morceaux.append("au démarrage de Jarvis")
    if tache.get("silence"):
        morceaux.append(_silence_dit(int(tache["silence"])))
    return " et ".join(morceaux) or "jamais"


# ---------- comprendre la demande ----------

_UNITES = {"zero": 0, "une": 1, "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
           "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
           "dix sept": 17, "dix huit": 18, "dix neuf": 19, "vingt": 20, "vingt et une": 21, "vingt et un": 21,
           "vingt deux": 22, "vingt trois": 23}
_MOT_NOMBRE = "|".join(sorted((re.escape(k) for k in _UNITES), key=len, reverse=True))
_H_CHIFFRES = re.compile(r"\b(\d{1,2})\s*(?:h|heures?)\s*(?:et\s+)?(\d{1,2}|demie|quart|moins le quart)?\b")
_H_MOTS = re.compile(r"\b(" + _MOT_NOMBRE + r")\s+heures?\s*(?:et\s+)?(demie|quart|moins le quart|\d{1,2}|trente|quinze|quarante cinq|"
                     r"quarante|vingt|dix|cinquante)?\b")
_MIDI = re.compile(r"\b(midi|minuit)\b(?:\s+(?:et\s+)?(demie|quart|\d{1,2}))?")
_MIN_MOTS = {"demie": 30, "trente": 30, "quart": 15, "quinze": 15, "quarante cinq": 45, "quarante": 40, "vingt": 20, "dix": 10,
             "cinquante": 50}


def _lire_heure(n):
    """(heure, minute) dits dans la phrase normalisée, ou None."""
    m = _H_CHIFFRES.search(n)
    h = mn = None
    if m:
        h, reste = int(m.group(1)), m.group(2)
    else:
        m = _H_MOTS.search(n)
        if m:
            h, reste = _UNITES[m.group(1)], m.group(2)
        else:
            m = _MIDI.search(n)
            if not m:
                return None
            h, reste = (12 if m.group(1) == "midi" else 0), m.group(2)
    if reste is None:
        mn = 0
    elif reste.isdigit():
        mn = int(reste)
    elif reste == "moins le quart":
        h, mn = (h - 1) % 24, 45
    else:
        mn = _MIN_MOTS.get(reste, 0)
    if not (0 <= h <= 23 and 0 <= mn <= 59):
        return None
    if re.search(r"\b(?:du soir|de l'apres midi)\b", n) and h < 12:
        h += 12
    return h, mn


_JOUR_RE = r"(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"


def _lire_jours(n):
    if re.search(r"\b(tous les jours|chaque jour|chaque matin|tous les matins|chaque soir|tous les soirs|quotidien\w*)\b", n):
        return list(range(7))
    if re.search(r"\b(en semaine|jours? de semaine|jours? ouvres?|jours? ouvrables|du lundi au vendredi)\b", n):
        return list(range(5))
    if re.search(r"\b(?:le|les|chaque|tous les) week ?ends?\b", n):
        return [5, 6]
    trouves = re.findall(r"\b(?:le |les |chaque |tous les )?" + _JOUR_RE + r"s?\b", n)
    return sorted({JOURS.index(j) for j in trouves}) or None


def _lire_silence(n):
    if not re.search(r"\b(?:long silence|de silence|quand je reviens|a mon retour|quand je rentre|quand je suis de retour)\b", n):
        return None
    m = re.search(r"\b(\d+|une|un|deux|trois|quatre|cinq|six|dix|quinze|trente)\s*(heures?|minutes?|h|min)\b", n)
    if not m:
        return SILENCE_DEFAUT_MIN
    q = m.group(1)
    q = int(q) if q.isdigit() else _UNITES.get(q, 0) or {"trente": 30}.get(q, 1)
    return max(5, min(24 * 60, q * (60 if m.group(2).startswith("h") else 1)))


_DEMARRAGE = re.compile(r"\b(?:au demarrage|a l'allumage|au lancement|quand (?:je )?(?:demarre|lance|allume)\w* jarvis|"
                        r"quand jarvis (?:demarre|se lance|s'allume)|des que jarvis (?:demarre|se lance)|a chaque demarrage)\b")
_PROGRAMMER = re.compile(r"\b(?:programme|programmer|programmee|planifie|planifier|automatiquement|tout seul|toute seule|"
                         r"lance|lancer|declenche|declencher|execute|executer|mets|met|fais|fait)\b")
_RETIRER = re.compile(r"\b(?:supprime|supprimer|retire|retirer|enleve|enlever|efface|effacer|annule|annuler|arrete|arreter|"
                      r"desactive|desactiver|ne lance plus|ne declenche plus)\b")
_LA_PROG = re.compile(r"\b(?:programmation|planification|automatique|automatiquement|plus tout seul|tout seul|toute seule|"
                      r"programmee?)\b")
_LISTE = re.compile(r"\b(?:quelles?|liste|lis|montre|dis|donne|affiche)\b.*\broutines?\b.*\b(?:programmees?|automatiques?|"
                    r"planifiees?|toutes seules?)\b|\b(?:routines?)\s+(?:programmees?|automatiques?)\b.*\b(?:quelles?|liste)\b")
_SAUTEES = re.compile(r"\broutines?\b.*\b(?:sautees?|ratees?|manquees?|pas (?:lancees?|parties?))\b|\b(?:quelles?|qu'est ce)\b.*\b"
                      r"routines?\b.*\b(?:pas (?:ete )?lancees?|manque)\b")
_OUI = re.compile(r"^(?:oui|ouais|yes|ok|d'accord|vas y|c'est bon|parfait|exactement|bien sur|confirme|c'est ca|oui c'est bon|"
                  r"oui vas y)\b")
_NON = re.compile(r"^(?:non|nan|annule|laisse tomber|stop|surtout pas|pas du tout)\b")


def _trouver_routine(n, profil):
    """La clé de la routine nommée dans la phrase, ou None. Cherche d'abord le nom exact, puis souple."""
    r = R.routines(profil)
    if not r:
        return None
    for cle in sorted(r, key=len, reverse=True):
        if re.search(r"\b" + re.escape(cle) + r"\b", n):
            return cle
    morceau = re.search(r"\broutines?\s+(?:de |du |des |d'|la |le |l')?(.+)$", n)
    if morceau:
        mots = morceau.group(1)
        mots = re.split(r"\b(?:a|tous|chaque|en semaine|le week|au demarrage|apres|quand|automatiquement|tout seul|toute seule|"
                        r"du lundi|\d)\b", mots)[0].strip()
        if mots:
            return R._trouver(mots, profil)
    return None


def analyser(t, profil=None):
    """Ce que la phrase demande : {"cle", "heure", "jours", "demarrage", "silence"} ou None si ce n'est pas une
    programmation de routine. Les éléments manquants sont à None."""
    n = R._n(t)
    if "routine" not in n:
        return None
    sans_silence = re.sub(r"\b(?:\d+|une|un|deux|trois|quatre|cinq|six|dix|quinze|trente)\s*(?:heures?|h|minutes?|min)\s+de silence\b",
                          " ", n)
    heure = _lire_heure(sans_silence)
    demarrage = bool(_DEMARRAGE.search(n))
    silence = _lire_silence(n)
    jours = _lire_jours(n) if (heure or _lire_jours(n)) else None
    if not (heure or demarrage or silence):
        return None
    return {"cle": _trouver_routine(n, profil if profil is not None else R._profil()), "heure": heure,
            "jours": jours, "demarrage": demarrage, "silence": silence, "n": n}


# ---------- l'entrée vocale ----------

def _tv(tu, vous):
    return R._tv(tu, vous)


def _adulte_seulement(enfant, invite):
    if enfant or invite:
        return _tv("Demande à un adulte de programmer une routine.", "Demandez à un adulte de programmer une routine.")
    return None


def _expirer():
    a = _etat["attente"]
    if a and time.time() - a["quand"] > DELAI_CONFIRMATION_S:
        _etat["attente"] = None


def commande(t, enfant=False, invite=False):
    """La phrase à dire si la demande concerne la programmation des routines, sinon None. À appeler avant jarvis_routines."""
    if not _etat["en_cours"]:
        echange()
    n = R._n(t)
    if not n or len(n) > 300:
        return None
    _expirer()
    profil = R._profil()
    a = _etat["attente"]
    if a and a["profil"] == profil:
        if _OUI.match(n):
            _etat["attente"] = None
            programmer(profil, a["cle"], a["heure"], a["jours"], a["demarrage"], a["silence"])
            nom = R.routines(profil)[a["cle"]]["nom"]
            try:
                import jarvis_permissions
                jarvis_permissions.enregistrer_annulation(f"la routine {nom} n'est plus programmée", lambda: retirer(profil, a["cle"]))
            except Exception as erreur_incident:
                __import__("jarvis_incidents").noter('annulation non retenue', 'annuler la dernière action', erreur_incident,
                                                    "« Annule ça » ne pourra pas défaire cette action : elle n'a pas pu être retenue.")
            return f"C'est noté : je lancerai la routine {nom} {decrire(a)}, en te disant ce que je fais."
        if _NON.match(n):
            _etat["attente"] = None
            return "D'accord, je ne programme rien."
    if "routine" not in n:
        return None
    if _LISTE.search(n):
        return _lister(profil)
    if _SAUTEES.search(n):
        return _sautees(profil)
    if _RETIRER.search(n) and (_LA_PROG.search(n) or re.search(r"\bplus\b", n)):
        pas = _adulte_seulement(enfant, invite)
        if pas:
            return pas
        cle = _trouver_routine(n, profil)
        if not cle:
            return "Je ne trouve pas cette routine."
        avant = retirer(profil, cle)
        nom = R.routines(profil).get(cle, {}).get("nom", cle)
        if not avant:
            return f"La routine {nom} n'était pas programmée."
        try:
            import jarvis_permissions
            jarvis_permissions.enregistrer_annulation(
                f"la routine {nom} est de nouveau programmée",
                lambda: programmer(profil, cle, avant.get("heure"), avant.get("jours"), avant.get("demarrage"), avant.get("silence")))
        except Exception as erreur_incident:
            __import__("jarvis_incidents").noter('annulation non retenue', 'annuler la dernière action', erreur_incident,
                                                "« Annule ça » ne pourra pas défaire cette action : elle n'a pas pu être retenue.")
        return f"J'ai retiré la programmation de la routine {nom}. La routine existe toujours : tu peux la lancer à la voix."
    if _RETIRER.search(n) and "routine" in n and not _PROGRAMMER.search(n):
        return None
    p = analyser(t, profil)
    if not p or not (_PROGRAMMER.search(p["n"]) or p["heure"] or p["demarrage"] or p["silence"]):
        return None
    pas = _adulte_seulement(enfant, invite)
    if pas:
        return pas
    if not p["cle"]:
        if R.routines(profil):
            return "Je ne trouve pas cette routine. Dis « quelles sont mes routines » pour entendre leurs noms."
        return "Tu n'as encore aucune routine. Crée-en une d'abord, par exemple « crée une routine du matin »."
    if not actif(profil):
        return ("Les routines programmées sont éteintes. Allume-les dans les Réglages, rubrique Mon PC, partie Alertes et automatismes, "
                "puis redis-le-moi.")
    n_actions = len(R.routines(profil)[p["cle"]]["actions"])
    if p["heure"] is None and not p["demarrage"] and not p["silence"]:
        return None
    jours = p["jours"] or list(range(7))
    if len(taches(profil)) >= R.MAX_ROUTINES and p["cle"] not in taches(profil):
        return "Tu as déjà beaucoup de routines programmées : retires-en une d'abord."
    heure = f"{p['heure'][0]:02d}:{p['heure'][1]:02d}" if p["heure"] else None
    voulu = {"profil": profil, "cle": p["cle"], "heure": heure, "jours": jours, "demarrage": p["demarrage"],
             "silence": p["silence"], "quand": time.time()}
    _etat["attente"] = voulu
    nom = R.routines(profil)[p["cle"]]["nom"]
    return (f"Je lancerai la routine {nom} ({n_actions} action{'s' if n_actions > 1 else ''}) {decrire(voulu)}, en te disant ce que "
            f"je fais. C'est bon ? Dis oui pour confirmer.")


def _lister(profil):
    t = taches(profil)
    r = R.routines(profil)
    if not t:
        return "Aucune routine n'est programmée."
    lignes = [f"{r.get(c, {}).get('nom', c)} {decrire(v)}" for c, v in t.items() if c in r]
    etat = "" if actif(profil) else " Mais les routines programmées sont éteintes dans les Réglages."
    return "Routines programmées : " + " ; ".join(lignes) + "." + etat


def _sautees(profil):
    notes = _donnees(profil).get("sautees") or []
    if not notes:
        return "Aucune routine n'a été sautée."
    return "Routines sautées : " + " ; ".join(f"{x['nom']} le {x['quand']} ({x['raison']})" for x in notes[-5:]) + "."


# ---------- le déclenchement ----------

def _moment(maintenant):
    return datetime.datetime.fromtimestamp(maintenant)


def echeance(tache, cle, maintenant, faits):
    """"lancer", "saute" ou None, pour une programmation à heure précise."""
    if not tache.get("heure"):
        return None
    d = _moment(maintenant)
    if d.weekday() not in (tache.get("jours") or range(7)):
        return None
    h, m = (int(x) for x in tache["heure"].split(":"))
    prevu = d.replace(hour=h, minute=m, second=0, microsecond=0)
    if d < prevu or faits.get(cle) == d.strftime("%Y-%m-%d"):
        return None
    return "saute" if (d - prevu).total_seconds() > RETARD_MAX_S else "lancer"


def _contexte_ok():
    """Faux si ce n'est pas le moment : enfant, invité."""
    try:
        import jarvis_enfant
        import jarvis_extras
        return not (jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True


def _heures_calmes():
    try:
        import jarvis_voix
        return bool(jarvis_voix.mode_nuit())
    except Exception:
        return False


def lancer(profil, cle, annoncer=None, executer=None, en_attente=None):
    """Annonce, puis lance la routine. Renvoie la phrase dite."""
    annoncer = annoncer or _ctx["annoncer"]
    executer = executer or _ctx["executer"]
    en_attente = en_attente or _ctx["en_attente"]
    v = R.routines(profil).get(cle)
    if not v or not annoncer or not executer:
        return ""
    _etat["en_cours"] = True
    try:
        annoncer(f"Je lance ta routine {v['nom']}.")
        texte = R._lancer(v["nom"], v["actions"], executer, en_attente) or ""
    finally:
        _etat["en_cours"] = False
    if texte and not (texte.startswith("La routine ") and texte.endswith("est lancée.")):
        annoncer(texte)
    return texte


def un_tour(maintenant=None, profil=None, annoncer=None, executer=None, en_attente=None, contexte_ok=None, calmes=None):
    """Un coup d'œil aux routines de l'heure. Renvoie la liste des (clé, "lancer"/"saute"/"calmes") traitées."""
    maintenant = time.time() if maintenant is None else maintenant
    profil = R._profil() if profil is None else profil
    if not actif(profil) or not (contexte_ok() if contexte_ok else _contexte_ok()):
        return []
    en_attente = en_attente or _ctx["en_attente"]
    faits = dict(_donnees(profil).get("faits") or {})
    traitees = []
    for cle, tache in list(taches(profil).items()):
        if cle not in R.routines(profil):
            continue
        quoi = echeance(tache, cle, maintenant, faits)
        if not quoi:
            continue
        nom = R.routines(profil)[cle]["nom"]
        jour = _moment(maintenant).strftime("%Y-%m-%d")
        if quoi == "saute":
            _modifier(profil, lambda p, c=cle: p.setdefault("faits", {}).__setitem__(c, jour))
            _noter_saute(profil, cle, nom, "Jarvis n'était pas là à l'heure prévue (plus d'une heure de retard)", maintenant)
            traitees.append((cle, "saute"))
            continue
        if en_attente():
            continue                                  # une question attend ta réponse : on réessaie au tour suivant
        _modifier(profil, lambda p, c=cle: p.setdefault("faits", {}).__setitem__(c, jour))
        lancer(profil, cle, annoncer, executer, en_attente)
        traitees.append((cle, "lancer"))
    return traitees


def au_demarrage(maintenant=None, profil=None, annoncer=None, executer=None, en_attente=None, contexte_ok=None, calmes=None):
    maintenant = time.time() if maintenant is None else maintenant
    profil = R._profil() if profil is None else profil
    if not actif(profil) or not (contexte_ok() if contexte_ok else _contexte_ok()):
        return []
    vus = _donnees(profil).get("demarre") or {}
    faits = []
    for cle, tache in list(taches(profil).items()):
        if not tache.get("demarrage") or cle not in R.routines(profil):
            continue
        if maintenant - float(vus.get(cle, 0)) < DEMARRAGE_ENTRE_S:
            continue
        _modifier(profil, lambda p, c=cle: p.setdefault("demarre", {}).__setitem__(c, maintenant))
        lancer(profil, cle, annoncer, executer, en_attente)
        faits.append(cle)
    return faits


def echange(maintenant=None, profil=None, annoncer=None, executer=None, en_attente=None, contexte_ok=None, calmes=None,
            attendre=8.0):
    """Une demande vient d'être faite. Si Jarvis n'avait rien entendu depuis longtemps, les routines « après un long
    silence » partent quelques secondes après (jamais avant ta demande). Renvoie les clés lancées (ou programmées)."""
    maintenant = time.time() if maintenant is None else maintenant
    avant, _etat["dernier_echange"] = _etat["dernier_echange"], maintenant
    if avant is None:
        return []
    profil = R._profil() if profil is None else profil
    if not actif(profil) or not (contexte_ok() if contexte_ok else _contexte_ok()):
        return []
    ecart_min = (maintenant - avant) / 60.0
    voulues = [c for c, t in taches(profil).items() if t.get("silence") and ecart_min >= int(t["silence"]) and c in R.routines(profil)]
    if not voulues:
        return []

    def partir():
        time.sleep(attendre)
        for cle in voulues:
            lancer(profil, cle, annoncer, executer, en_attente)
    if attendre <= 0:
        partir()
    else:
        threading.Thread(target=partir, daemon=True).start()
    return voulues


def surveiller(annoncer, executer, en_attente=None):
    """Lancé une fois par Jarvis. annoncer(texte) : Jarvis le dit ; executer(phrase) : fait une demande ; en_attente() : vrai
    quand une question attend une réponse."""
    _ctx.update(annoncer=annoncer, executer=executer, en_attente=en_attente or (lambda: False))
    actualiser_affichage()
    if _etat["lance"]:
        return
    _etat["lance"] = True

    def boucle():
        time.sleep(ATTENTE_DEMARRAGE_S)
        try:
            au_demarrage()
        except Exception as erreur:
            print("Routines programmées (démarrage) :", type(erreur).__name__, erreur)
        while True:
            try:
                un_tour()
            except Exception as erreur:
                print("Routines programmées :", type(erreur).__name__, erreur)
            time.sleep(PAS_S)
    threading.Thread(target=boucle, daemon=True, name="routines-programmees").start()
