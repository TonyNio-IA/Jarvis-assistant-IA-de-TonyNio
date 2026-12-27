# -*- coding: utf-8 -*-
"""
JARVIS - routines vocales de l'utilisateur (1.78).

Une routine = un nom + une liste de demandes que Jarvis sait déjà faire (« ouvre Chrome », « mets la météo »...).
Pas d'IA : la liste est dite par l'utilisateur, relue par Jarvis et gardée seulement après un « oui ».

À la voix :
  « crée une routine mode travail »            -> Jarvis demande les actions une par une (« c'est tout » pour finir)
  « crée la routine mode travail avec ouvre Chrome puis ouvre le bloc-notes »   -> d'un seul coup
  « lance la routine mode travail », « mode travail »                          -> exécute les actions dans l'ordre
  « quelles sont mes routines ? », « que fait la routine mode travail ? »
  « supprime la routine mode travail » (après un « oui »), « supprime toutes mes routines »
Chaque profil a ses routines (fichier routines.json, sur ce PC seulement, exclu de GitHub).
Garde-fous : jamais d'action qui éteint le PC, supprime, envoie un message, installe ou touche aux mots de passe ;
8 actions au plus ; 20 routines au plus ; une étape qui pose une question (confirmation) arrête la routine.
"""

import json
import os
import re
import threading
import time
import unicodedata
from difflib import SequenceMatcher
import jarvis_donnees

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER = __import__("jarvis_compte").chemin("routines.json")
MAX_ACTIONS = 8
MAX_ROUTINES = 20
DELAI_DICTEE_S = 90
DELAI_OUI_S = 60
_verrou = threading.Lock()
_profondeur = 0
_etat = {"phase": None, "nom": None, "actions": [], "quand": 0.0, "profil": "", "cible": None}


def _n(t):
    t = unicodedata.normalize("NFD", (t or "").lower().replace("\u2019", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[-_]", " ", t)
    t = re.sub(r"[^\w' ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _tv(tu, vous):
    try:
        import jarvis_demandes175
        return jarvis_demandes175._tv(tu, vous)
    except Exception:
        return tu


def _profil():
    try:
        import jarvis_profils
        return (jarvis_profils.prenom_actif() or "") if jarvis_profils._lire() else ""
    except Exception:
        return ""


# ---------- le fichier ----------

def _lire():
    try:
        d = jarvis_donnees.lire_json(FICHIER, signaler=False)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    jarvis_donnees.ecrire_json_ou_erreur(FICHIER, d)


def _cle_personne(profil):
    """Les anciennes clés sont des prénoms. Un prénom réattribué reçoit une clé distincte."""
    if not profil or profil == "_" or ":" in profil:
        return profil or "_"
    import jarvis_profils as P
    ident = P._simple(profil)
    auteur = P.auteur_memoire(ident)
    return auteur if auteur and auteur != ident else profil


def routines(profil=None):
    """{nom_normalise: {"nom": ..., "actions": [...]}} du profil."""
    profil = _profil() if profil is None else profil
    r = _lire().get(_cle_personne(profil), {})
    return r if isinstance(r, dict) else {}


def _garder(profil, nom, actions):
    with _verrou:
        d = _lire()
        r = d.setdefault(_cle_personne(profil), {})
        r[_n(nom)] = {"nom": nom, "actions": list(actions)}
        _ecrire(d)


def _retirer(profil, cle=None):
    with _verrou:
        d = _lire()
        r = d.get(_cle_personne(profil), {})
        cles = list(r) if cle is None else [cle]
        if cle is None:
            r.clear()
        else:
            r.pop(cle, None)
        d[_cle_personne(profil)] = r
        _ecrire(d)
    try:                        # Jarvis 2 : sa programmation part avec elle (avant, elle restait orpheline)
        import jarvis_routines_prog
        for k in cles:
            if k in jarvis_routines_prog.taches(profil):
                jarvis_routines_prog.retirer(profil, k)
    except Exception as erreur:
        print("Routines programmées :", erreur)


# ---------- ce que Jarvis comprend ----------

_RESERVES = {"bonjour", "bonsoir", "salut", "merci", "oui", "non", "stop", "aide", "heure", "date", "meteo", "musique",
             "volume", "rappel", "minuteur", "calcul", "jarvis", "ok", "routine", "routines"}
_INTERDIT = re.compile(
    r"\b(?:eteins|eteindre|eteint|redemarre|redemarrer|veille|hiberne|hibernation|deconnecte|verrouille|"
    r"supprime|supprimer|efface|effacer|vide|vider|formate|desinstalle|installe|installer|telecharge|"
    r"envoie|envoyer|ecris a|appelle|achete|acheter|paie|payer|virement|mot de passe|cle api|code pin|"
    r"routine|routines|annule|abandonne)\b")
_CREER = re.compile(r"\b(?:cree|creer|ajoute|ajouter|enregistre|enregistrer|nouvelle|programme|programmer|configure|"
                    r"configurer|prepare|preparer|veux faire|voudrais faire|fabrique)\b")
_SUPPR = re.compile(r"\b(?:supprime|supprimer|efface|effacer|retire|retirer|enleve|enlever|oublie|oublier|detruis)\b")
_LANCER = re.compile(r"^(?:lance|lancer|active|activer|demarre|demarrer|execute|executer|fais|declenche|mets|passe|passe en|"
                     r"va|vas|joue)\s+")
_FIN = re.compile(r"^(?:(?:et )?(?:c'est|ca y est|voila)\s+)?(?:tout|fini|termine|fait|bon)$|^(?:ca suffit|c'est tout|"
                  r"j'ai (?:fini|termine)|termine|fini|valide|enregistre|garde(?: la)?|fin)$")
# 2.23 (n° 139) : « c'est tout, merci », « non c'est bon », « stop », « rien d'autre »
_FIN_PLUS = re.compile(r"^(?:non )?(?:c'est tout|c'est bon|c'est fini|voila|termine|fini|j'ai (?:fini|termine)|rien d'autre|ca suffit|stop|c'est parfait|pas d'autre)"
                       r"(?: merci| jarvis| pour l'instant| pour le moment)*$")
_ANNULE = re.compile(r"^(?:annule(?: tout)?|abandonne|laisse tomber|oublie (?:ca|tout)|non laisse tomber|je ne veux plus|"
                     r"finalement non|non annule)$")
_DERNIERE = re.compile(r"^(?:efface|enleve|retire|supprime|annule)\s+(?:la |l')?derniere(?: etape| action)?$")
_OUI = re.compile(r"^(?:oui|ouais|yes|ok|d'accord|vas y|garde la|garde les|c'est bon|parfait|exactement|bien sur|"
                  r"tout a fait|je confirme|confirme|supprime)\b")
_NON = re.compile(r"^(?:non|nan|annule|pas du tout|laisse tomber|surtout pas|stop)\b")
_LISTE = re.compile(r"^(?:(?:quelles? sont|liste|montre|dis|donne|affiche|lis|rappelle)(?: moi)? )?"
                    r"(?:mes|les|toutes mes|toutes les) routines(?: (?:que j'ai|enregistrees|existantes|disponibles))?$"
                    r"|\bquelles routines\b|\bcombien de routines\b|\bai je des routines\b|\bj'ai (?:des|quelles) routines\b")
_DETAIL = re.compile(r"\b(?:que fait|ce que fait|c'est quoi|qu'est ce (?:qu'il y a dans|que contient|que fait)|"
                     r"detail(?:le)?|contenu de|contient)\b.*\broutine\b")
_ENTETE_NOM = re.compile(r"^(?:(?:qui )?(?:s'appelle|appelee|nommee|intitulee|appelle|nomme)\s+|pour\s+|de\s+|du\s+|"
                         r"la\s+|le\s+|ma\s+|mon\s+|une\s+|un\s+)+")
_SEPARATEURS = ("avec", "qui fait", "contenant", "contenant les actions", "qui")     # 2.23 : « qui coupe le son », « qui ouvre la calculatrice » (le verbe est gardé)
_ETAPES = ("puis", "ensuite", "et ensuite", "et puis", "apres ca", "apres cela", "et")


def _mots(t):
    """Les mots de la phrase (accents gardés) et leur forme normalisée, une à une."""
    brut = re.findall(r"[\w'\u2019-]+", (t or "").lower())
    return brut, [_n(m) for m in brut]


def _decouper(mots_t, mots_n):
    """Coupe « ouvre chrome puis ouvre le bloc-notes » en étapes (accents gardés)."""
    etapes, cur = [], []
    i = 0
    while i < len(mots_n):
        m = mots_n[i]
        suivant = " ".join(mots_n[i:i + 2])
        if suivant in ("et ensuite", "et puis", "apres ca", "apres cela"):
            sep, avance = True, 2
        elif m in ("puis", "ensuite"):
            sep, avance = True, 1
        else:
            sep, avance = False, 1
        if sep:
            if cur:
                etapes.append(" ".join(cur))
            cur = []
            i += avance
            continue
        cur.append(mots_t[i])
        i += 1
    if cur:
        etapes.append(" ".join(cur))
    return [e for e in etapes if e.strip()]


def _nom_valide(nom):
    n = _n(nom)
    if not n or len(n) < 3 or len(n.split()) > 4:
        return False
    return n not in _RESERVES and not _INTERDIT.search(n)


def _etape_valide(phrase):
    """None si l'étape est acceptable, sinon la raison du refus."""
    n = _n(phrase)
    if not n or len(n.split()) > 14:
        return "trop longue"
    if _INTERDIT.search(n):
        return _tv("c'est une action que je ne mets pas dans une routine : elle éteint, supprime, envoie, installe ou touche à "
                   "des secrets",
                   "c'est une action que je ne mets pas dans une routine : elle éteint, supprime, envoie, installe ou touche à "
                   "des secrets")
    return None


def _lire_phrase_liste(actions):
    if not actions:
        return "aucune action"
    morceaux = []
    for i, a in enumerate(actions):
        morceaux.append(("D'abord " if i == 0 else "ensuite ") + a)
    return ", ".join(morceaux)


def _a_expire():
    if not _etat["phase"]:
        return False
    limite = DELAI_OUI_S if _etat["phase"] in ("valider", "supprimer", "tout_supprimer") else DELAI_DICTEE_S
    return time.time() - _etat["quand"] > limite


def _remise_a_zero():
    _etat.update({"phase": None, "nom": None, "actions": [], "quand": 0.0, "cible": None})


def _toucher():
    _etat["quand"] = time.time()


def _trouver(n_nom, profil, souple=True):
    """La clé de la routine qui s'appelle (à peu près) ainsi, ou None."""
    r = routines(profil)
    if n_nom in r:
        return n_nom
    if souple and r and len(n_nom) >= 4:
        meilleur, score = None, 0.0
        for cle in r:
            s = SequenceMatcher(None, n_nom, cle).ratio()
            if s > score:
                meilleur, score = cle, s
        if score >= 0.84:
            return meilleur
    return None


# ---------- création ----------

def _demarrer_creation(t, profil):
    mots_t, mots_n = _mots(t)
    if "routine" not in mots_n:
        return None
    i = mots_n.index("routine")
    reste_t, reste_n = mots_t[i + 1:], mots_n[i + 1:]
    # saute « qui s'appelle », « pour », « de »...
    texte_n = " ".join(reste_n)
    m = _ENTETE_NOM.match(texte_n)
    if m:
        saute = len(m.group(0).split())
        reste_t, reste_n = reste_t[saute:], reste_n[saute:]
    # sépare le nom des actions
    coupe = None
    for k in range(len(reste_n)):
        for sep in _SEPARATEURS:
            ns = len(sep.split())
            if " ".join(reste_n[k:k + ns]) == sep and k > 0:
                coupe, ns_coupe = k, ns
                break
        if coupe is not None:
            break
    if coupe is None:
        nom_t, etapes_t, etapes_n = reste_t, [], []
    else:
        nom_t = reste_t[:coupe]
        etapes_t, etapes_n = reste_t[coupe + ns_coupe:], reste_n[coupe + ns_coupe:]
        if etapes_n[:1] == ["met"]:
            etapes_t, etapes_n = ["mets"] + etapes_t[1:], ["mets"] + etapes_n[1:]
    nom = " ".join(nom_t).strip()
    _remise_a_zero()
    _etat.update({"profil": profil, "quand": time.time()})
    if not nom:
        _etat["phase"] = "nom"
        return _tv("D'accord. Comment s'appelle ta routine ?", "D'accord. Comment s'appelle votre routine ?")
    if not _nom_valide(nom):
        _etat["phase"] = "nom"
        return _tv("Ce nom est trop court ou déjà pris par une de mes commandes. Choisis-en un autre, par exemple mode travail ?",
                   "Ce nom est trop court ou déjà pris par une de mes commandes. Choisissez-en un autre, par exemple mode travail ?")
    _etat["nom"] = nom
    if etapes_t:
        return _ajouter_etapes(etapes_t, etapes_n, premier=True)
    _etat["phase"] = "etapes"
    return _tv(f"D'accord, la routine {nom}. Dis-moi la première action, par exemple ouvre Chrome ?",
               f"D'accord, la routine {nom}. Dites-moi la première action, par exemple ouvre Chrome ?")


def _ajouter_etapes(mots_t, mots_n, premier=False):
    etapes = _decouper(mots_t, mots_n)
    if not etapes:
        return _tv("Je n'ai pas compris l'action. Redis-la ?", "Je n'ai pas compris l'action. Redites-la ?")
    refus = None
    for e in etapes:
        raison = _etape_valide(e)
        if raison:
            refus = f"« {e} » : {raison}."
            break
        if len(_etat["actions"]) >= MAX_ACTIONS:
            _etat["phase"] = "etapes"
            return _valider_ou_continuer(plein=True)
        _etat["actions"].append(e)
    _etat["phase"] = "etapes"
    _toucher()
    if refus:
        return refus + _tv(" Donne-moi une autre action, ou dis c'est tout ?", " Donnez-moi une autre action, ou dites c'est tout ?")
    if premier:
        return _demander_validation()
    n = len(_etat["actions"])
    if n >= MAX_ACTIONS:
        return _demander_validation(True)              # 2.23 (n° 264) : au maximum, on passe tout de suite à la question
    return _tv(f"Noté, {n} action{'s' if n > 1 else ''}. Et ensuite ?", f"Noté, {n} action{'s' if n > 1 else ''}. Et ensuite ?")


def _valider_ou_continuer(plein=False):
    return _demander_validation(plein)


def _demander_validation(plein=False):
    if not _etat["actions"]:
        _etat["phase"] = "etapes"
        return _tv("Il n'y a encore aucune action. Dis-m'en une, ou dis annule ?", "Il n'y a encore aucune action. Dites-m'en une, ou dites annule ?")
    _etat["phase"] = "valider"
    _toucher()
    debut = "Ça fait huit actions, c'est le maximum. " if plein else ""
    existe = _n(_etat["nom"]) in routines(_etat["profil"])
    fin = " Elle existe déjà : je la remplace ?" if existe else " Je la garde ?"
    return f"{debut}Routine {_etat['nom']} : {_lire_phrase_liste(_etat['actions'])}.{fin}"


def _suite_creation(t, n):
    """Une phrase arrive pendant la création : nom, action, fin, annulation ou oui/non."""
    ph = _etat["phase"]
    # une demande sur les routines elles-mêmes (liste, suppression, détail, nouvelle création) : on laisse la création
    # en cours et on traite cette demande, au lieu de la prendre pour une action de la routine
    if re.search(r"\broutines?\b", n) and (_SUPPR.search(n) or _LISTE.search(n) or _DETAIL.search(n) or _CREER.search(n)):
        _remise_a_zero()
        return None
    if ph == "nom":
        if _ANNULE.match(n):
            _remise_a_zero()
            return "C'est annulé."
        nom = re.sub(r"^(?:(?:elle )?s'appelle|appelee|nommee|c'est|ce sera|ca s'appelle|la routine)\s+", "", n).strip()
        if not _nom_valide(nom):
            return _tv("Ce nom ne convient pas. Essaie un nom de deux mots, par exemple mode travail ?",
                       "Ce nom ne convient pas. Essayez un nom de deux mots, par exemple mode travail ?")
        mots_t, _ = _mots(t)
        brut = " ".join(mots_t)
        brut = re.sub(r"^(?:(?:elle )?s'appelle|appelee|nommee|c'est|ce sera|ca s'appelle|la routine)\s+", "", brut).strip()
        _etat["nom"] = brut
        _etat["phase"] = "etapes"
        _toucher()
        return _tv(f"D'accord, la routine {brut}. Dis-moi la première action ?", f"D'accord, la routine {brut}. Dites-moi la première action ?")
    if ph == "valider":
        if _OUI.match(n):
            nom, actions, profil = _etat["nom"], list(_etat["actions"]), _etat["profil"]
            if len(routines(profil)) >= MAX_ROUTINES and _n(nom) not in routines(profil):
                _remise_a_zero()
                return f"Tu as déjà {MAX_ROUTINES} routines : supprime-en une d'abord."
            _garder(profil, nom, actions)
            _remise_a_zero()
            return _tv(f"C'est gardé. Dis {nom} pour la lancer.", f"C'est gardé. Dites {nom} pour la lancer.")
        if _NON.match(n) or _ANNULE.match(n):
            _remise_a_zero()
            return "D'accord, je ne la garde pas."
        if _DERNIERE.match(n):
            if _etat["actions"]:
                _etat["actions"].pop()
            _etat["phase"] = "etapes"
            _toucher()
            return _tv("J'ai enlevé la dernière action. Et ensuite ?", "J'ai enlevé la dernière action. Et ensuite ?")
        if _FIN_PLUS.match(n):
            return _demander_validation()
        if len(_etat["actions"]) >= MAX_ACTIONS or _sans_rapport(t):
            return None                                # 2.23 (n° 264) : une autre demande reçoit sa réponse ; « oui » la garde encore
        _etat["phase"] = "etapes"                      # ni oui ni non : c'est une action de plus
        ph = "etapes"
    if ph == "etapes":
        if _ANNULE.match(n):
            _remise_a_zero()
            return "C'est annulé, je ne garde rien."
        if _FIN.match(n) or _FIN_PLUS.match(n) or (n in ("non", "non merci") and _etat["actions"]):
            return _demander_validation()
        if _DERNIERE.match(n):
            if _etat["actions"]:
                _etat["actions"].pop()
            _toucher()
            return _tv("J'ai enlevé la dernière action. Et ensuite ?", "J'ai enlevé la dernière action. Et ensuite ?")
        if re.match(r"^(?:oui|non|ok|ouais|nan)$", n):
            return _tv("Dis-moi une action à ajouter, ou dis c'est tout ?", "Dites-moi une action à ajouter, ou dites c'est tout ?")
        if _sans_rapport(t):
            return None                                # 2.23 (n° 264) : plus de cent demandes avaient été avalées comme des actions
        mots_t, mots_n = _mots(t)
        return _ajouter_etapes(mots_t, mots_n)
    return None


def _sans_rapport(t):
    """Une question, ou une parole adressée à Jarvis, n'est pas une action de routine (« donne-moi la météo » en est une)."""
    s = re.sub(r"^\W*(?:jarvis\W+)?", "", str(t or "").lower().replace("’", "'")).strip()
    if s.endswith("?") and not re.match(r"(?:quel temps|quelle est la m[ée]t[ée]o|quelle heure)", s):
        return True
    return bool(re.match(r"(?:est-ce que|est-ce qu'|qui (?:est|a|es)|pourquoi|combien|comment|o[uù] (?:est|sont|se)|c'est quoi|qu'est-ce|tu (?:es|as|sais|connais|m'entends)|es-tu|as-tu|"
                         r"bonjour|bonsoir|merci|apprends ma voix|mets-toi [àa] jour|r[ée]p[èe]te)\b", s))


def fin_de_creation(t):
    """Vrai si une création est en cours et que cette phrase la termine : elle passe avant les petites réponses (n° 139)."""
    n = _n(t).strip()
    return bool(_etat["phase"] in ("etapes", "valider") and not _a_expire() and (_FIN.match(n) or _FIN_PLUS.match(n)))


# ---------- suppression, liste, détail ----------

def _nom_apres_routine(t):
    mots_t, mots_n = _mots(t)
    if "routine" not in mots_n:
        return "", ""
    i = mots_n.index("routine")
    reste_n = " ".join(mots_n[i + 1:])
    reste_n = _ENTETE_NOM.sub("", reste_n).strip()
    return reste_n, " ".join(mots_t[i + 1:])


def _suppression(t, n, profil):
    r = routines(profil)
    if re.search(r"\btoutes\b", n):
        if not r:
            return "Tu n'as aucune routine."
        _remise_a_zero()
        _etat.update({"phase": "tout_supprimer", "profil": profil, "quand": time.time()})
        return _tv(f"Je supprime tes {len(r)} routines ?", f"Je supprime vos {len(r)} routines ?")
    nom_n, _ = _nom_apres_routine(t)
    if not nom_n:
        return _tv("Quelle routine veux-tu supprimer ?", "Quelle routine voulez-vous supprimer ?")
    cle = _trouver(nom_n, profil)
    if not cle:
        return _tv(f"Je ne trouve pas de routine {nom_n}. Dis « mes routines » pour les entendre.",
                   f"Je ne trouve pas de routine {nom_n}. Dites « mes routines » pour les entendre.")
    _remise_a_zero()
    _etat.update({"phase": "supprimer", "cible": cle, "profil": profil, "quand": time.time()})
    return _tv(f"Je supprime la routine {r[cle]['nom']} ?", f"Je supprime la routine {r[cle]['nom']} ?")


def _suite_suppression(n):
    ph, profil, cible = _etat["phase"], _etat["profil"], _etat["cible"]
    if _OUI.match(n):
        _remise_a_zero()
        if ph == "tout_supprimer":
            _retirer(profil, None)
            return "C'est fait, toutes tes routines sont supprimées."
        nom = routines(profil).get(cible, {}).get("nom", cible)
        _retirer(profil, cible)
        return f"C'est fait, la routine {nom} est supprimée."
    if _NON.match(n) or _ANNULE.match(n):
        _remise_a_zero()
        return "D'accord, je ne supprime rien."
    _remise_a_zero()
    return None                                   # autre chose : on laisse la phrase continuer


def _lister(profil):
    r = routines(profil)
    if not r:
        return _tv("Tu n'as encore aucune routine. Dis « crée une routine » pour en faire une.",
                   "Vous n'avez encore aucune routine. Dites « crée une routine » pour en faire une.")
    noms = [v["nom"] for v in r.values()]
    if len(noms) == 1:
        return f"Tu as une routine : {noms[0]}."
    return f"Tu as {len(noms)} routines : " + ", ".join(noms[:-1]) + " et " + noms[-1] + "."


def _detail(t, profil):
    nom_n, _ = _nom_apres_routine(t)
    cle = _trouver(nom_n, profil) if nom_n else None
    if not cle:
        return _tv("Je ne trouve pas cette routine. Dis « mes routines » pour les entendre.",
                   "Je ne trouve pas cette routine. Dites « mes routines » pour les entendre.")
    v = routines(profil)[cle]
    return f"La routine {v['nom']} : {_lire_phrase_liste(v['actions'])}."


# ---------- lancement ----------

def _lancer(nom, actions, executer, en_attente):
    global _profondeur
    if _profondeur >= 2:
        return "Une routine ne peut pas en lancer une autre à l'infini."
    _profondeur += 1
    reponses, ratees, arret = [], [], None
    try:
        for i, a in enumerate(actions):
            try:
                r = executer(a)
            except Exception as erreur:
                print("Routine :", type(erreur).__name__, erreur)
                r = None
            if r:
                reponses.append(str(r).strip())
            else:
                ratees.append(a)
            if en_attente():
                arret = i
                break
            if i < len(actions) - 1:
                time.sleep(0.8)
    finally:
        _profondeur -= 1
    texte = " ".join(reponses)
    if arret is not None:
        return texte + _tv(" Je m'arrête là : réponds-moi d'abord.", " Je m'arrête là : répondez-moi d'abord.")
    if len(texte) > 240 or not reponses:
        texte = f"La routine {nom} est lancée." if not ratees or reponses else ""
    if ratees:
        texte = (texte + " " if texte else "") + "Je n'ai pas compris : " + " ; ".join(ratees) + "."
    return texte.strip() or f"La routine {nom} est lancée."


def _demande_de_lancement(n, profil):
    """La clé de la routine demandée par cette phrase, ou None."""
    r = routines(profil)
    if not r:
        return None
    sans = _LANCER.sub("", n)
    avec_verbe = sans != n
    sans = re.sub(r"^(?:la |ma |mon |le |l')\s*", "", sans)
    avec_mot = bool(re.match(r"^routine\b", sans))
    sans = re.sub(r"^routine\s+(?:(?:qui )?(?:s'appelle|appelee|nommee)\s+)?(?:la |ma |mon |le |l')?\s*", "", sans)
    if n.startswith("routine ") and not avec_mot:
        sans = re.sub(r"^routine\s+", "", n)
        avec_mot = True
    if not sans:
        return None
    if sans in r:
        return sans
    if avec_verbe or avec_mot:
        return _trouver(sans, profil)
    return None


# ---------- l'entrée ----------

def commande(t, executer=None, en_attente=None, enfant=False, invite=False):
    """La phrase à dire si la demande concerne les routines, sinon None."""
    n = _n(t)
    if not n or len(n) > 400:
        return None
    if _a_expire():
        _remise_a_zero()
    if not _etat["phase"] and re.search(r"\bquand je (?:te )?dis\b.{3,60}\b(?:ca|cela|je) (?:veut|veux) dire\b", n):
        return None                              # 2.23 : un autre mot pour la même demande (jarvis_apprentissage), pas une routine
    profil = _profil()
    # une création ou une suppression est en cours
    if _etat["phase"] and _etat["profil"] == profil:
        if _etat["phase"] in ("supprimer", "tout_supprimer"):
            retour = _suite_suppression(n)
            if retour:
                return retour
        else:
            retour = _suite_creation(t, n)
            if retour:
                return retour
    if "routine" in n or routines(profil):
        if "routine" in n and _CREER.search(n) and not _SUPPR.search(n) \
                and (not re.search(r"\bmatin\b", n) or re.match(r"(?:je (?:veux|voudrais) )?(?:cree|creer|fais|ajoute|prepare)(?: moi)? (?:une|la|ma) (?:nouvelle )?routine\b", n)) \
                and not _DETAIL.search(n):
            if enfant or invite:
                return _tv("Demande à un adulte de créer une routine.", "Demandez à un adulte de créer une routine.")
            return _demarrer_creation(t, profil)
        if "routine" in n and _SUPPR.search(n):
            if enfant or invite:
                return _tv("Demande à un adulte de supprimer une routine.", "Demandez à un adulte de supprimer une routine.")
            return _suppression(t, n, profil)
        if _DETAIL.search(n):
            return _detail(t, profil)
        if _LISTE.search(n) and not invite:
            return _lister(profil)
        if executer is not None and not invite:
            cle = _demande_de_lancement(n, profil)
            if cle:
                v = routines(profil)[cle]
                return _lancer(v["nom"], v["actions"], executer, en_attente or (lambda: False))
    return None