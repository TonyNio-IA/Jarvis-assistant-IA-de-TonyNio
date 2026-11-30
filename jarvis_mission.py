# -*- coding: utf-8 -*-
"""
JARVIS - missions en autonomie (1.74, priorité 3).

Tu donnes un objectif, Jarvis le découpe en étapes, te lit le plan, attend ton « oui », puis fait les étapes une par une
en arrière-plan (Claude Code, avec le garde-fou des permissions toujours actif) et te fait un compte rendu à la fin.

  « mission : range mon dossier Téléchargements »     « occupe-toi de trier mes photos de vacances »
  « en autonomie, cherche les prix des télés 55 pouces »    « lance une mission pour nettoyer mon bureau »
  « où en est la mission ? »   « arrête la mission »   « reprends la mission »   « fais-moi le compte rendu de la mission »

Règles de sécurité :
  - rien ne part sans ton « oui » après la lecture du plan ;
  - les actions sensibles (suppression, système, sécurité, envoi, installation) restent soumises à tes permissions :
    si une étape est bloquée, la mission se met en pause et te le dit ; « oui, j'autorise » puis « reprends la mission » ;
  - « arrête la mission » coupe tout de suite, même au milieu d'une étape ;
  - une seule mission à la fois ; une mission interrompue par un redémarrage de Jarvis reste en pause (jamais relancée seule).

L'état est gardé dans mission.json (fichier personnel) et le compte rendu complet dans mission_rapport.txt.
Claude et la voix sont « injectables » (_claude, _dire) : tout se teste sans Claude, sans micro et sans quota.
"""
import json
import os
import re
import threading
import time
import unicodedata

import jarvis_config

NB_ETAPES_MAX = 6
DELAI_PLAN = 90                 # secondes pour que Claude propose le plan
DELAI_ETAPE = 300               # secondes au plus pour une étape
VALIDITE_PLAN = 600             # un plan non confirmé est oublié après 10 minutes
SYNCHRONE = False               # True : les essais exécutent la mission sans fil séparé
_base_forcee = None             # essais : dossier des fichiers de la mission

CONSIGNES_MISSION = (
    "Tu travailles pour Jarvis, l'assistant vocal de l'utilisateur, sur son PC Windows. Réponds toujours en français, en une "
    "ou deux phrases courtes, sans mise en forme ni liste. N'invente rien : si tu n'as pas pu faire ou vérifier quelque "
    "chose, dis-le. Ne supprime, n'installe, n'envoie rien et ne touche pas à la sécurité du PC sans que la tâche le "
    "demande clairement ; si une action est refusée ou bloquée, n'insiste pas et ne la contourne pas.")

_verrou = threading.RLock()
_arret = threading.Event()
_fil = None                     # fil d'exécution de la mission en cours
_motif = "arret"                # pourquoi on coupe : "arret" ou "pause"


# ---------------------------------------------------------------- injection (essais)
def _claude(demande, delai=DELAI_ETAPE, outils=None):
    """(texte, erreur) : un appel à Claude Code, avec le garde-fou des permissions."""
    import jarvis_claude
    try:
        import jarvis_caractere
        import jarvis_contenu_externe
        consignes = CONSIGNES_MISSION + jarvis_caractere.consigne("mission") + jarvis_contenu_externe.consigne()
    except Exception:
        consignes = CONSIGNES_MISSION
    return jarvis_claude.demander_mission(demande, consignes, delai, outils)


def _arreter_claude():
    try:
        import jarvis_claude
        jarvis_claude.arreter_mission()
    except Exception as erreur:
        print("Mission (arrêt) :", erreur)


def _dire(texte):
    """Dit le texte quand Jarvis est disponible (annonces proactives)."""
    if not texte:
        return
    try:
        import jarvis_annonces
        jarvis_annonces.signaler_local("mission-" + str(int(time.time() * 1000)), texte)
    except Exception as erreur:
        print("Mission (annonce) :", erreur)


# ---------------------------------------------------------------- état
def _fichier(nom="mission.json"):
    return os.path.join(_base_forcee, nom) if _base_forcee else jarvis_config.chemin(nom)


def _lire():
    try:
        with open(_fichier(), encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except Exception:
        return None


def _ecrire(d):
    try:
        with open(_fichier(), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception as erreur:
        print("Mission (écriture) :", erreur)


def etat():
    """L'état courant, corrigé : une mission « en cours » sans fil actif a été interrompue (redémarrage de Jarvis)."""
    d = _lire()
    if not d:
        return None
    if d.get("etat") == "en cours" and not (_fil is not None and _fil.is_alive()):
        d["etat"] = "pause"
        d["raison"] = d.get("raison") or "Jarvis a été redémarré pendant la mission."
        _ecrire(d)
    if d.get("etat") == "plan" and time.time() - d.get("cree", 0) > VALIDITE_PLAN:
        d["etat"] = "annulee"
        _ecrire(d)
    return d


def effacer():
    for nom in ("mission.json", "mission_rapport.txt"):
        try:
            os.remove(_fichier(nom))
        except OSError:
            pass


# ---------------------------------------------------------------- texte
def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[-,;:]", " ", t)).strip(" .!?")


def _court(texte, n=160):
    texte = re.sub(r"\s+", " ", re.sub(r"[*_#`>]", "", str(texte or ""))).strip()
    return texte if len(texte) <= n else texte[:n].rsplit(" ", 1)[0] + "…"


_START = re.compile(
    r"^(?:jarvis )?(?:"
    r"(?:lance|demarre|commence|cree|ouvre) (?:moi )?(?:une |la )?mission (?:pour |de |d' ?|: ?|qui consiste a )?|"
    r"mission |"
    r"(?:occupe toi|charge toi|prends en charge|prend en charge|encharge toi) (?:de |du |des |d' ?)?|"
    r"(?:en|travaille en|fais (?:ca|le|la|les)? ?en|agis en) autonomie (?:pour |de |sur |: ?)?|"
    r"(?:je te confie|je te donne) (?:la |une )?(?:mission|tache) (?:de |d' ?|: ?)?)"
    r"(?P<objectif>.{8,})$")
_ETAT = re.compile(r"\b(?:ou en est|ou en es tu|ou tu en es|etat|avancement|avance|point sur|point de|situation)\b.*\bmission\b|"
                   r"\bmission\b.*\b(?:avance|en cours|ou en|termine)\b|^et (?:la|ta) mission$|\bqu'?est ce que tu fais en autonomie\b")
_STOP = re.compile(r"\b(?:arrete|annule|stoppe|stop|abandonne|interromps|coupe|termine)\b.*\bmission\b")
_REPRISE = re.compile(r"\b(?:reprends|reprend|continue|relance|poursuis|redemarre)\b.*\bmission\b")
_PAUSE = re.compile(r"\b(?:mets|met|passe)\b.*\bmission\b.*\bpause\b|\bmets en pause\b.*\bmission\b|\bpause\b.*\bmission\b")
_RAPPORT = re.compile(r"\b(?:compte rendu|rapport|bilan|resume|resultat|resultats)\b.*\bmission\b|"
                      r"\bmission\b.*\b(?:compte rendu|rapport|bilan|resume|resultat)\b")
_RAPPORT_SEUL = re.compile(r"^(?:jarvis )?(?:fais moi|donne moi|je veux|fais) (?:un |le |ton )?(?:compte rendu|bilan|rapport)"
                           r"(?: de ce que tu as fait| de ton travail| complet)?$")


def _lire_plan(texte):
    """Les étapes proposées par Claude : un tableau JSON, ou à défaut une liste numérotée."""
    etapes = []
    m = re.search(r"\[.*\]", str(texte or ""), re.S)
    if m:
        try:
            donnees = json.loads(m.group(0))
            etapes = [str(e).strip() for e in donnees if isinstance(e, (str, int, float)) and str(e).strip()]
        except Exception:
            etapes = []
    if not etapes:
        for ligne in str(texte or "").splitlines():
            m = re.match(r"\s*(?:\d+\s*[.)]|[-•*])\s*(.+)", ligne)
            if m:
                etapes.append(m.group(1).strip())
    etapes = [_court(re.sub(r"^\d+\s*[.)]\s*", "", e), 160) for e in etapes if len(e) > 3]
    return etapes[:NB_ETAPES_MAX]


def _lire_plan_verifs(texte):
    """(étapes, critères) : un critère de vérification par étape (dictionnaire propre, ou None quand l'étape ne laisse
    rien à contrôler sur le PC). Les anciens plans, faits de simples phrases, restent acceptés."""
    import jarvis_verif_mission as V
    etapes, verifs = [], []
    m = re.search(r"\[.*\]", str(texte or ""), re.S)
    donnees = None
    if m:
        try:
            donnees = json.loads(m.group(0))
        except Exception:
            donnees = None
    if isinstance(donnees, list):
        for e in donnees:
            if isinstance(e, dict):
                phrase = str(e.get("etape") or e.get("étape") or e.get("tache") or "").strip()
                critere = V.nettoyer(e.get("verification") or e.get("vérification") or e.get("verif"))
            elif isinstance(e, (str, int, float)):
                phrase, critere = str(e).strip(), None
            else:
                continue
            if len(phrase) > 3:
                etapes.append(_court(re.sub(r"^\d+\s*[.)]\s*", "", phrase), 160))
                verifs.append(critere)
    if not etapes:
        etapes = _lire_plan(texte)
        verifs = [None] * len(etapes)
    return etapes[:NB_ETAPES_MAX], verifs[:NB_ETAPES_MAX]


def _controler(critere):
    """(True|False|None, détail) : Jarvis regarde lui-même, en lecture seule, si le résultat de l'étape existe."""
    if not critere:
        return None, ""
    try:
        import jarvis_verif_mission as V
        return V.verifier(critere)
    except Exception as erreur:
        return None, f"contrôle impossible ({erreur})"


def _critere(d, i):
    v = d.get("verifs")
    return v[i] if isinstance(v, list) and 0 <= i < len(v) else None


def _entete_fin(d):
    """Comment parler d'une mission exécutée : « terminée » seulement quand Jarvis a tout vérifié lui-même."""
    v = d.get("verification")
    if v == "complete":
        return "terminée et vérifiée"
    if v == "partielle":
        return "exécutée, mais vérifiée en partie seulement"
    return "exécutée, mais non vérifiée"


# ---------------------------------------------------------------- exécution
def _rapport(d):
    morceaux = []
    ctrl = d.get("controles") or []
    for i, (e, r) in enumerate(zip(d["etapes"], d["resultats"]), 1):
        marque = " [vérifié par Jarvis]" if i - 1 < len(ctrl) and ctrl[i - 1] == "ok" else " [non vérifiable : repose sur Claude]"
        morceaux.append(f"Étape {i} ({e}) : {r}{marque}")
    return "\n".join(morceaux)


def _terminer(d, etat_final, phrase):
    d["etat"] = etat_final
    d["fin"] = time.time()
    d["rapport"] = _rapport(d)
    _ecrire(d)
    try:
        with open(_fichier("mission_rapport.txt"), "w", encoding="utf-8") as f:
            f.write(f"Mission : {d['objectif']}\nÉtat : {etat_final}\nVérification par Jarvis : "
                    f"{d.get('verification', 'non faite')}\n\n{d['rapport']}\n")
    except OSError:
        pass
    _dire(phrase)


def _fin_demandee(d):
    if _motif == "pause":
        d["etat"], d["raison"] = "pause", "Mise en pause à ta demande."
        _ecrire(d)
    else:
        _terminer(d, "arretee", "La mission est arrêtée.")


def _boucle():
    with _verrou:
        d = _lire()
    if not d:
        return
    d["etat"] = "en cours"
    d.pop("raison", None)
    _ecrire(d)
    n = len(d["etapes"])
    while d["i"] < n:
        if _arret.is_set():
            _fin_demandee(d)
            return
        i = d["i"]
        faites = " ".join(f"{k + 1}. {r}" for k, r in enumerate(d["resultats"])) or "rien pour l'instant"
        plan = " ".join(f"{k + 1}. {e}" for k, e in enumerate(d["etapes"]))
        demande = (f"Mission : {d['objectif']}\nPlan : {plan}\nDéjà fait : {faites}\n"
                   f"Fais UNIQUEMENT l'étape {i + 1} sur {n} : {d['etapes'][i]}\n"
                   "Réponds en une ou deux phrases : ce que tu as fait. Si une action est refusée ou bloquée, "
                   "commence ta réponse par BLOQUÉ : puis la raison.")
        texte, erreur = _claude(demande, DELAI_ETAPE)
        if _arret.is_set():
            _fin_demandee(d)
            return
        d["i"] = i
        if erreur or not texte:
            d["etat"], d["raison"] = "pause", _court(texte or "Claude n'a pas répondu.", 120)
            _ecrire(d)
            _dire(f"La mission est en pause à l'étape {i + 1} sur {n} : {d['raison']} Dis : reprends la mission.")
            return
        if re.match(r"\W*bloqu", _simple(texte)):
            d["etat"], d["raison"] = "pause", _court(re.sub(r"^\W*bloqu\w*\W*", "", texte, flags=re.I), 140)
            _ecrire(d)
            _dire(f"La mission est en pause à l'étape {i + 1} sur {n}. Une action est bloquée : {d['raison']} "
                  "Si tu es d'accord, dis : oui, j'autorise, puis : reprends la mission.")
            return
        controle, detail = _controler(_critere(d, i))
        if controle is False:
            texte2, erreur2 = _claude(
                demande + f"\nAttention : je viens de contrôler moi-même et ce n'est pas le cas : {detail}. Corrige-le "
                "maintenant, ou explique pourquoi c'est impossible (commence alors par BLOQUÉ :).", DELAI_ETAPE)
            if _arret.is_set():
                _fin_demandee(d)
                return
            if not erreur2 and texte2 and not re.match(r"\W*bloqu", _simple(texte2)):
                texte = texte2
                controle, detail = _controler(_critere(d, i))
            if controle is False:
                d["etat"], d["raison"] = "pause", f"Je ne retrouve pas le résultat de l'étape : {detail}."
                _ecrire(d)
                _dire(f"La mission est en pause à l'étape {i + 1} sur {n}. Claude dit avoir terminé, mais j'ai contrôlé : "
                      f"{detail}. Dis : reprends la mission, pour que je réessaie.")
                return
        ctrl = list(d.get("controles") or [])
        ctrl = (ctrl + ["nv"] * len(d["resultats"]))[:len(d["resultats"])]
        d["resultats"].append(_court(texte, 220))
        ctrl.append("ok" if controle else "nv")
        d["controles"] = ctrl
        d["i"] = i + 1
        _ecrire(d)
    resume = " ".join(f"Étape {k + 1} : {_court(r, 90)}" for k, r in enumerate(d["resultats"]))
    ctrl = d.get("controles") or []
    verifiees = sum(1 for c in ctrl if c == "ok")
    d["verification"] = "complete" if verifiees == n else ("partielle" if verifiees else "aucune")
    if verifiees == n:
        phrase = f"Mission terminée et vérifiée : {d['objectif']}. {resume}"
    elif verifiees:
        phrase = (f"Mission exécutée : {d['objectif']}. J'ai vérifié moi-même {verifiees} étape{'s' if verifiees > 1 else ''} "
                  f"sur {n} ; les autres reposent sur le compte rendu de Claude. {resume}")
    else:
        phrase = (f"Mission exécutée, mais je n'ai rien pu vérifier moi-même : {d['objectif']}. Les résultats reposent "
                  f"sur le compte rendu de Claude. {resume}")
    _terminer(d, "terminee", phrase)


def _demarrer_fil():
    global _fil
    _arret.clear()
    if SYNCHRONE:
        _fil = threading.current_thread()          # essais : le fil de l'essai joue le rôle du fil de la mission
        _boucle()
        return
    _fil = threading.Thread(target=_boucle, daemon=True, name="mission")
    _fil.start()


def _lancer():
    d = _lire()
    if not d or d.get("etat") != "plan":
        return "Il n'y a plus de plan à lancer."
    _demarrer_fil()
    return "C'est parti, je m'en occupe. Je te fais un compte rendu à la fin. Dis : où en est la mission, pour un point."


def _reprendre():
    d = etat()
    if not d or d.get("etat") != "pause":
        return "Aucune mission en pause."
    _demarrer_fil()
    return f"Je reprends la mission à l'étape {d['i'] + 1}."


# ---------------------------------------------------------------- commandes
def _preparer(objectif, demander_confirmation):
    try:
        import jarvis_modules
        if not jarvis_modules.actif("mission"):
            return "Le module missions est désactivé. Dis : active le module mission."
    except Exception:
        pass
    d = etat()
    if d and d.get("etat") in ("en cours", "pause"):
        return ("Une mission est déjà en cours : " + _court(d["objectif"], 90) +
                ". Dis : arrête la mission, ou attends son compte rendu.")
    texte, erreur = _claude(
        "Découpe cet objectif en 2 à 6 étapes courtes, concrètes et dans l'ordre, faisables sur un PC Windows. Ne fais "
        "rien maintenant : propose seulement le plan. Réponds uniquement par un tableau JSON. Chaque élément est une phrase "
        "ou, quand l'étape laisse un résultat visible sur le PC, un objet {\"etape\": \"phrase\", \"verification\": {...}} "
        "que Jarvis contrôlera lui-même. Types de verification : fichier_existe, dossier_existe, dossier_contient "
        "(avec min et motif), fichier_non_vide, fichier_contient (avec texte), absent ; le champ chemin peut commencer par "
        "{Bureau}, {Documents}, {Téléchargements}, {Images}, {Musique} ou {Vidéos} et utilise des barres obliques. Exemple : "
        '["Lister les photos", {"etape": "Ranger les photos dans un dossier Vacances", "verification": '
        '{"type": "dossier_contient", "chemin": "{Images}/Vacances", "min": 1}}].'
        f"\nObjectif : {objectif}", DELAI_PLAN, "Read")
    if erreur or not texte:
        return texte or "Je n'ai pas réussi à préparer le plan. Redis-le-moi dans un instant."
    etapes, verifs = _lire_plan_verifs(texte)
    if not etapes:
        return "Je n'ai pas compris comment découper cette mission. Redis-la-moi autrement."
    _ecrire({"objectif": _court(objectif, 200), "etapes": etapes, "verifs": verifs, "controles": [], "resultats": [],
             "i": 0, "etat": "plan", "cree": time.time()})
    lecture = " ".join(f"Étape {k + 1} : {e}." for k, e in enumerate(etapes))
    nb = sum(1 for v in verifs if v)
    if nb:
        lecture += f" Je vérifierai moi-même {nb} étape{'s' if nb > 1 else ''} sur le PC."
    if demander_confirmation:
        demander_confirmation(_lancer)
    return (f"Voici le plan en {len(etapes)} étape{'s' if len(etapes) > 1 else ''}. {lecture} "
            "Les actions sensibles resteront bloquées sans ton accord. Je lance ? Dis oui.")


def commande(t, demander_confirmation=None):
    """Renvoie la réponse à dire, ou None si la phrase ne parle pas d'une mission."""
    global _motif
    s = _simple(t)
    if not s or "mission" not in s and "autonomie" not in s and not _START.match(s) and not _RAPPORT_SEUL.match(s):
        return None
    m = _START.match(s)
    if m:
        objectif = m.group("objectif").strip()
        mots = objectif.split()
        if len(mots) >= 3 and mots[0] not in ("impossible", "ca", "de", "ce", "cela"):
            return _preparer(objectif, demander_confirmation)
    if _STOP.search(s):
        d = etat()
        if not d or d.get("etat") not in ("en cours", "pause", "plan"):
            return "Aucune mission en cours."
        if d["etat"] == "plan":
            d["etat"] = "annulee"
            _ecrire(d)
            return "D'accord, j'annule la mission."
        _motif = "arret"
        _arret.set()
        _arreter_claude()
        if d["etat"] == "pause":
            _terminer(d, "arretee", "")
        return "La mission est arrêtée."
    if _PAUSE.search(s):
        d = etat()
        if not d or d.get("etat") != "en cours":
            return "Aucune mission en cours."
        _motif = "pause"
        _arret.set()
        _arreter_claude()
        d["etat"], d["raison"] = "pause", "Mise en pause à ta demande."
        _ecrire(d)
        return "La mission est en pause. Dis : reprends la mission, quand tu veux."
    if _REPRISE.search(s):
        return _reprendre()
    if _RAPPORT.search(s) or _RAPPORT_SEUL.match(s):
        d = etat()
        if not d or not d.get("resultats"):
            return "Aucune mission à te raconter pour l'instant." if "mission" in s else None
        entete = {"terminee": "Mission " + _entete_fin(d), "arretee": "Mission arrêtée", "pause": "Mission en pause",
                  "en cours": "Mission en cours"}.get(d["etat"], "Mission")
        if d["etat"] == "terminee" and d.get("verification") == "complete":
            entete = "Mission terminée"
        return f"{entete} : {d['objectif']}. " + " ".join(
            f"Étape {k + 1} : {_court(r, 120)}" for k, r in enumerate(d["resultats"]))
    if _ETAT.search(s):
        d = etat()
        if not d or d.get("etat") in ("annulee", "plan"):
            return "Aucune mission en cours."
        n = len(d["etapes"])
        if d["etat"] == "terminee":
            return (f"La mission « {_court(d['objectif'], 80)} » est {_entete_fin(d)}. "
                    "Dis : fais-moi le compte rendu de la mission.")
        if d["etat"] == "arretee":
            return "La dernière mission a été arrêtée."
        if d["etat"] == "pause":
            return (f"La mission est en pause à l'étape {d['i'] + 1} sur {n} : {d.get('raison', '')} "
                    "Dis : reprends la mission.")
        return (f"La mission « {_court(d['objectif'], 80)} » est à l'étape {d['i'] + 1} sur {n} : "
                f"{_court(d['etapes'][min(d['i'], n - 1)], 90)}.")
    return None
