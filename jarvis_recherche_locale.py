# -*- coding: utf-8 -*-
"""Recherche locale dans les rappels et dans la mission (1.78) : tout se fait sur le PC, sans passer par Claude.

  « est-ce que j'ai un rappel pour le médecin ? »   « cherche dans mes rappels le garage »
  « quand est mon rappel pour la voiture ? »        « mes rappels de demain », « mes rappels de la semaine prochaine »
  « qu'est-ce que j'ai comme rappel demain pour le garage ? »
  « ma dernière mission », « cherche dans ma mission le mot facture »

Les phrases qui créent un rappel (« rappelle-moi demain à 8 heures… ») ou le suppriment ne passent jamais ici.
Une demande sans mot ni jour (« quels sont mes rappels ? ») reste à la commande habituelle, qui liste les prochains."""
import datetime
import difflib
import re
import time
import unicodedata

lecteur = None            # remplaçable pour les essais : fonction qui renvoie la liste des rappels
maintenant = None         # remplaçable pour les essais : horodatage « actuel »
mission = None            # remplaçable pour les essais : fonction qui renvoie l'état de la mission

MAX_DITS = 3
_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _n(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("\u2019", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-,;:!?]", " ", t)).strip(" .")


def _now():
    return maintenant() if maintenant else time.time()


_NOM = r"(?:rappels?|minuteurs?|alarmes?)"
_CREER = re.compile(r"\brappelle(?: |-)?moi\b|\bprevien\w*\b|\breveille\b|\b(?:mets|met|programme|regle|ajoute|cree|fais)\b.{0,12}\b" + _NOM
                    + r"\b|\b(?:annule|supprime|efface|enleve|retire|desactive)\b")
_INDICE = re.compile(r"\b(?:cherche|chercher|trouve|retrouve|recherche|est ce que|ai je|j'ai|tu as|as tu|avez vous|vous avez|y a t il|il y a|quand|quel|quels|quelle|"
                     r"quelles|liste|lis|dis moi|montre|donne moi|mes|mon|comme|qu'est ce que)\b")
_QUESTION_MISSION = re.compile(r"\b(?:cherche|chercher|trouve|retrouve|recherche|qu'est ce que|quelle|quel|dernier|derniere|"
                               r"quand|dans|parle|parlait|donne|dit)\b")

_JOURS_FLOUS = {
    "ce soir": 0, "aujourd'hui": 0, "aujourdhui": 0, "ce jour": 0, "demain": 1, "apres demain": 2,
}
_VIDES = set("""
un une des de du d' le la les l' au aux et ou pour sur dans parmi avec sans par en y a t il elle je tu moi toi
mon ma mes ton ta tes notre nos ce cet cette ces que qui quoi quand quel quels quelle quelles est sont ai as j'ai
cherche chercher trouve retrouve recherche liste lis dis montre donne comme concernant propos sujet parle parlent
mes rappel rappels minuteur minuteurs alarme alarmes mission missions jarvis plait s'il te vous deja encore
aujourd'hui demain apres semaine prochaine pro week end weekend mois soir matin cette ca
mot mots avoir fait faire qu' c' n' s' contenant contient
derniere dernier passee precedente ancienne etait etais ete avait avais etat
""".split())


def _fenetre(t, ref):
    """(debut, fin, libellé) du jour ou de la période dite dans la phrase, ou None."""
    jour0 = datetime.datetime.fromtimestamp(ref).replace(hour=0, minute=0, second=0, microsecond=0)
    un = datetime.timedelta(days=1)
    if re.search(r"\bapres demain\b", t):
        return jour0 + 2 * un, jour0 + 3 * un, "après-demain"
    if re.search(r"\bdemain\b", t):
        return jour0 + un, jour0 + 2 * un, "demain"
    if re.search(r"\b(?:aujourd'?hui|ce jour|ce soir|ce matin)\b", t):
        return jour0, jour0 + un, "aujourd'hui"
    if re.search(r"\bsemaine (?:prochaine|pro|suivante)\b|\bla semaine d'apres\b", t):
        lundi = jour0 + (7 - jour0.weekday()) * un
        return lundi, lundi + 7 * un, "la semaine prochaine"
    if re.search(r"\b(?:cette semaine|de la semaine|sur la semaine)\b", t):
        lundi = jour0 - jour0.weekday() * un
        return jour0, lundi + 7 * un, "cette semaine"
    if re.search(r"\b(?:ce week ?end|ce weekend|le week ?end)\b", t):
        samedi = jour0 + ((5 - jour0.weekday()) % 7) * un
        if jour0.weekday() == 6:
            samedi = jour0 - un
        return max(samedi, jour0), samedi + 2 * un, "ce week-end"
    if re.search(r"\b(?:ce mois|ce mois ci|du mois)\b", t):
        fin = (jour0.replace(day=28) + 5 * un).replace(day=1)
        return jour0, fin, "ce mois-ci"
    for i, nom in enumerate(_JOURS):
        if re.search(r"\b" + nom + r"\b", t):
            d = jour0 + ((i - jour0.weekday()) % 7) * un
            return d, d + un, nom
    return None


def _mots_cles(t):
    """Les mots qui restent une fois retirés les mots de la demande : ce que la personne cherche."""
    mots = []
    for m in re.findall(r"[a-z0-9']+", t):
        m = re.sub(r"^(?:l|d|j|qu|s|c|n)'", "", m)
        if len(m) >= 3 and m not in _VIDES and not re.fullmatch(r"\d+", m) and m not in _JOURS:
            mots.append(m)
    return mots


def _racine(m):
    return re.sub(r"(?:s|x)$", "", m)


def _correspond(mot, texte_mots):
    r = _racine(mot)
    for x in texte_mots:
        rx = _racine(x)
        if rx == r:
            return True
        if len(r) >= 4 and len(rx) >= 4 and (rx.startswith(r) or r.startswith(rx)):
            return True
        if len(r) >= 5 and len(rx) >= 5 and difflib.SequenceMatcher(None, r, rx).ratio() >= 0.84:
            return True
    return False


def _rappels():
    if lecteur:
        return list(lecteur())
    import jarvis_commandes
    import jarvis_extras
    import jarvis_profils
    if jarvis_extras.invite():
        return []
    # Même sans profil secondaire, un ancien rappel nommé peut appartenir
    # à une autre personne. Conserver les rappels du principal et du foyer.
    ident = jarvis_profils.actif()
    personne = jarvis_profils.prenom_actif() or None
    rappels = jarvis_commandes._lire_rappels()
    if jarvis_extras.invite() or jarvis_profils.actif() != ident:
        return []
    return [r for r in rappels if isinstance(r, dict) and r.get("pour") in (None, personne)]


def _dans_fenetre(r, debut, fin):
    q = r.get("quand", 0)
    if debut.timestamp() <= q < fin.timestamp():
        return True
    jours = r.get("repete") or []
    d = debut
    while d < fin and jours:
        if d.weekday() in jours:
            return True
        d += datetime.timedelta(days=1)
    return False


def _jour_dit(q, ref):
    d, auj = datetime.datetime.fromtimestamp(q), datetime.datetime.fromtimestamp(ref)
    delta = (d.date() - auj.date()).days
    if delta == 0:
        return "aujourd'hui"
    if delta == 1:
        return "demain"
    if 1 < delta < 7:
        return _JOURS[d.weekday()]
    return f"le {d.day} {_MOIS[d.month - 1]}"


def _heure_dite(q):
    d = datetime.datetime.fromtimestamp(q)
    if d.hour == 0 and d.minute == 0:
        return "minuit"
    if d.hour == 12 and d.minute == 0:
        return "midi"
    return f"{d.hour} heure{'s' if d.hour > 1 else ''}" + (f" {d.minute}" if d.minute else "")


def _un_rappel(r, ref):
    message = re.sub(r"^Rappel(?: pour [^:]+)? : ", "", str(r.get("message", "")))
    if r.get("repete"):
        try:
            import jarvis_commandes
            quand = jarvis_commandes._repetition_dite(r["repete"]) + " à " + _heure_dite(r["quand"])
        except Exception:
            quand = "chaque semaine à " + _heure_dite(r["quand"])
    else:
        quand = _jour_dit(r["quand"], ref) + " à " + _heure_dite(r["quand"])
    return f"{quand} : {message}"


def _chercher_rappels(t, ref):
    fen = _fenetre(t, ref)
    mots = _mots_cles(t)
    if not fen and not mots:
        return None                                   # « quels sont mes rappels ? » : la commande habituelle s'en charge
    tous = [r for r in _rappels() if isinstance(r, dict) and r.get("quand")]
    trouves = []
    for r in sorted(tous, key=lambda x: x["quand"]):
        if fen and not _dans_fenetre(r, fen[0], fen[1]):
            continue
        if mots:
            texte = _n(str(r.get("message", "")) + " " + str(r.get("nom", "")))
            lus = re.findall(r"[a-z0-9']+", texte)
            if not any(_correspond(m, lus) for m in mots):
                continue
        trouves.append(r)
    quoi = " ".join(mots[:3])
    cadre = (f" pour « {quoi} »" if mots else "") + (f" {fen[2]}" if fen else "")
    if not tous:
        return "Tu n'as aucun rappel."
    if not trouves:
        return f"Je n'ai aucun rappel{cadre}."
    n = len(trouves)
    dits = " ".join(_un_rappel(r, ref) + "." for r in trouves[:MAX_DITS])
    reste = f" Et {n - MAX_DITS} autre{'s' if n - MAX_DITS > 1 else ''}." if n > MAX_DITS else ""
    if n == 1:
        return f"Oui, j'ai un rappel{cadre} : {_un_rappel(trouves[0], ref)}."
    return f"J'ai {n} rappels{cadre}. {dits}{reste}"


def _etat_mission():
    if mission:
        return mission()
    import jarvis_mission
    return jarvis_mission.etat()


def _court(texte, n=200):
    texte = re.sub(r"\s+", " ", re.sub(r"[*_#`>]", "", str(texte or ""))).strip()
    return texte if len(texte) <= n else texte[:n].rsplit(" ", 1)[0] + "."


def _chercher_mission(t):
    d = _etat_mission()
    mots = _mots_cles(t)
    if not d or not d.get("objectif"):
        return "Je n'ai aucune mission enregistrée."
    etat = {"en cours": "en cours", "pause": "en pause", "terminee": "terminée", "annulee": "annulée", "plan": "en attente de ton accord",
            "arretee": "arrêtée"}.get(d.get("etat"), d.get("etat") or "terminée")
    etapes, resultats = list(d.get("etapes") or []), list(d.get("resultats") or [])
    if not mots or re.search(r"\b(?:derniere|dernier|quelle|quel)\b.*\bmission\b", t) and not mots:
        faites = len(resultats)
        return (f"Ta dernière mission : {_court(d['objectif'], 160)}. Elle est {etat}"
                + (f", {faites} étape{'s' if faites > 1 else ''} sur {len(etapes)} faite{'s' if faites > 1 else ''}." if etapes else "."))
    trouves = []
    for i, e in enumerate(etapes):
        r = resultats[i] if i < len(resultats) else ""
        lus = re.findall(r"[a-z0-9']+", _n(f"{e} {r}"))
        if any(_correspond(m, lus) for m in mots):
            trouves.append((i + 1, e, r))
    if not trouves:
        lus = re.findall(r"[a-z0-9']+", _n(d["objectif"]))
        if any(_correspond(m, lus) for m in mots):
            return f"La mission « {_court(d['objectif'], 120)} » parle de ça, mais aucune étape ne le mentionne."
        return f"Je ne trouve rien sur « {' '.join(mots[:3])} » dans ta dernière mission."
    n = len(trouves)
    i, e, r = trouves[0]
    suite = f" Et {n - 1} autre étape{'s' if n > 2 else ''}." if n > 1 else ""
    return f"Dans ta dernière mission, étape {i} ({_court(e, 80)}) : {_court(r, 200) or 'pas encore de résultat'}.{suite}"


def commande(t, enfant=False, invite=False):
    """Une phrase à dire, ou None si la demande ne concerne pas la recherche dans les rappels ou la mission."""
    if invite:
        return None
    t = _n(t)
    if not t or len(t) > 220:
        return None
    ref = _now()
    if re.search(r"\bmissions?\b", t) and not _CREER.search(t):
        if re.search(r"\b(?:ou en est|etat|avancement|rapport|compte rendu|bilan|resume|arrete|stop|pause|reprends|relance|annule|lance|demarre|commence)\b", t):
            return None                                # ce sont les commandes de la mission elle-même
        if _QUESTION_MISSION.search(t) and re.search(r"\b(?:ma|la|mes|les|dans|de la|de ma)\b.*\bmissions?\b|\bmissions?\b.*\b(?:sur|parle|parlait|concernant)\b", t):
            return _chercher_mission(t)
        return None
    if not re.search(r"\b" + _NOM + r"\b", t) or _CREER.search(t) or not _INDICE.search(t):
        return None
    if re.search(r"\b(?:minuteurs?|alarmes?)\b", t) and not re.search(r"\brappels?\b", t):
        return None                                    # les minuteurs nommés ont leur propre commande
    if re.search(r"\b(?:combien de temps|reste|il reste|encore combien)\b", t):
        return None
    return _chercher_rappels(t, ref)