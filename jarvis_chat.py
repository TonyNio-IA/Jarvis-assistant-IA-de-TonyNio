# -*- coding: utf-8 -*-
"""Tchat d'assistance (1.72) : écrire au créateur de Jarvis et recevoir ses réponses, ici, en direct.

Comment ça marche
  - L'utilisateur écrit dans Réglages, onglet Assistance, ou dit « Jarvis, envoie un message à ton créateur ».
  - Le message part vers le même dépôt Google que les rapports (genre « chat_envoyer »), avec le numéro du PC.
    Rien ne part sans que l'utilisateur l'ait écrit ou dicté lui-même.
  - Le PC ne peut lire QUE sa propre conversation. Jarvis ne la demande que s'il y a une conversation en cours :
    toutes les 30 secondes quand l'onglet Assistance est ouvert (ou juste après un envoi), sinon toutes les 30 minutes.
  - Une réponse du créateur s'affiche, est dite à voix haute une fois (comme une annonce), et reste dans l'onglet.
  - La conversation est gardée sur ce PC dans chat_assistance.json ; « Effacer ma conversation » l'efface ici et sur
    le dépôt. Jamais en mode enfant ni invité.
"""
import json
import os
import threading
import time
import urllib.request

import jarvis_config

FICHIER = jarvis_config.chemin("chat_assistance.json")
MAX_TEXTE = 1500
INTERVALLE_RAPIDE = 30           # onglet ouvert ou message envoyé il y a moins de 10 minutes
INTERVALLE_LENT = 30 * 60
DUREE_RAPIDE_APRES_ENVOI = 10 * 60
_verrou = threading.RLock()
_etat = {"onglet": False, "dernier_envoi": 0.0, "suivi": False, "reveil": None}
_ecouteurs = []                  # fonctions appelées (sans argument) quand la conversation change


def relais():
    return os.environ.get("JARVIS_CHAT_RELAIS") or __import__("jarvis_rapports").DEPOT


def actif():
    try:
        import jarvis_enfant
        import jarvis_extras
        return not (jarvis_enfant.actif() or jarvis_extras.invite())
    except Exception:
        return True


def _mon_id():
    try:
        return str(__import__("jarvis_rapports").valeur("id", "") or "")
    except Exception:
        return ""


def _version():
    try:
        return __import__("jarvis_maj").version_actuelle()
    except Exception:
        return ""


# ----- La conversation gardée sur ce PC -----

def _lire_fichier():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("messages", [])
            d.setdefault("en_attente", [])
            d.setdefault("vus", [])
            return d
    except (OSError, ValueError, TypeError):
        pass
    return {"messages": [], "en_attente": [], "vus": []}


def _ecrire_fichier(d):
    provisoire = FICHIER + ".tmp"
    try:
        with open(provisoire, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(provisoire, FICHIER)
    except OSError:
        pass


def messages():
    """La conversation, du plus ancien au plus récent : [{date (secondes), sens ('u' ou 'c'), texte, attente?}].
    Les messages pas encore partis (pas d'Internet) sont à la fin, avec attente=True."""
    with _verrou:
        d = _lire_fichier()
    liste = [dict(m) for m in d["messages"]]
    liste += [{"date": m["date"], "sens": "u", "texte": m["texte"], "attente": True} for m in d["en_attente"]]
    return liste


def a_une_conversation():
    d = _lire_fichier()
    return bool(d["messages"] or d["en_attente"])


def non_lus():
    """Réponses du créateur pas encore vues dans l'onglet."""
    d = _lire_fichier()
    lus = set(d.get("lus", []))
    return sum(1 for m in d["messages"] if m.get("sens") == "c" and m.get("numero") not in lus)


def marquer_lu():
    with _verrou:
        d = _lire_fichier()
        d["lus"] = [m.get("numero") for m in d["messages"] if m.get("sens") == "c"][-200:]
        _ecrire_fichier(d)


def ecouter(fonction):
    if fonction not in _ecouteurs:
        _ecouteurs.append(fonction)


def oublier(fonction):
    if fonction in _ecouteurs:
        _ecouteurs.remove(fonction)


def _prevenir():
    for f in list(_ecouteurs):
        try:
            f()
        except Exception:
            pass


# ----- Le dépôt -----

def _poster(donnees, delai=20):
    corps = json.dumps(donnees, ensure_ascii=False).encode("utf-8")
    requete = urllib.request.Request(relais(), data=corps, headers={"Content-Type": "application/json",
                                                                    "User-Agent": "Jarvis"})
    with urllib.request.urlopen(requete, timeout=delai) as r:
        return json.loads(r.read().decode("utf-8", "replace") or "{}")


def _nettoyer(texte):
    texte = str(texte or "").replace("\r\n", "\n").strip()
    try:
        texte = __import__("jarvis_rapports").anonymiser(texte, MAX_TEXTE)
    except Exception:
        texte = texte[:MAX_TEXTE]
    return texte.strip()


def envoyer(texte):
    """Envoie un message au créateur. Renvoie (resultat, texte_envoye) avec resultat :
    'envoye', 'attente' (pas d'Internet : il partira tout seul plus tard), 'bloque' (numéro bloqué par le créateur),
    'refuse', 'trop', 'vide' ou 'interdit'."""
    if not actif():
        return "interdit", ""
    texte = _nettoyer(texte)
    if not texte:
        return "vide", ""
    ident = _mon_id()
    if len(ident) < 16:
        return "refuse", texte
    _etat["dernier_envoi"] = time.time()
    try:
        r = _poster({"genre": "chat_envoyer", "id": ident, "texte": texte, "version": _version()})
    except Exception as erreur:
        print("(Tchat : pas envoyé maintenant,", type(erreur).__name__, "- il repartira tout seul.)")
        with _verrou:
            d = _lire_fichier()
            d["en_attente"].append({"date": time.time(), "texte": texte})
            d["en_attente"] = d["en_attente"][-20:]
            _ecrire_fichier(d)
        _prevenir()
        _reveiller()
        return "attente", texte
    if not r.get("ok"):
        return {"trop": "trop", "refuse": "bloque"}.get(r.get("raison"), "refuse"), texte
    with _verrou:
        d = _lire_fichier()
        if not any(m.get("numero") == r.get("numero") for m in d["messages"]):
            d["messages"].append({"date": time.time(), "sens": "u", "texte": texte, "numero": r.get("numero", "")})
        _ecrire_fichier(d)
    print("(Tchat : message envoyé au créateur.)")
    _prevenir()
    _reveiller()
    return "envoye", texte


def _renvoyer_en_attente(ident):
    with _verrou:
        attente = list(_lire_fichier()["en_attente"])
    for m in attente:
        r = _poster({"genre": "chat_envoyer", "id": ident, "texte": m["texte"], "version": _version()})
        with _verrou:
            d = _lire_fichier()
            d["en_attente"] = [x for x in d["en_attente"] if not (x["date"] == m["date"] and x["texte"] == m["texte"])]
            if r.get("ok"):
                d["messages"].append({"date": m["date"], "sens": "u", "texte": m["texte"], "numero": r.get("numero", "")})
            _ecrire_fichier(d)


def synchroniser():
    """Renvoie ce qui attendait, puis relit la conversation sur le dépôt. Renvoie les nouvelles réponses du créateur."""
    ident = _mon_id()
    if len(ident) < 16 or not actif():
        return []
    _renvoyer_en_attente(ident)
    r = _poster({"genre": "chat_lire", "id": ident})
    if not r.get("ok"):
        return []
    distants = [{"date": (m.get("date") or 0) / 1000.0, "sens": m.get("sens"), "texte": str(m.get("texte") or ""),
                 "numero": str(m.get("numero") or "")} for m in r.get("messages", []) if m.get("sens") in ("u", "c")]
    with _verrou:
        d = _lire_fichier()
        avant = [(m.get("numero"), m.get("texte")) for m in d["messages"]]
        vus = set(d["vus"])
        nouvelles = [m for m in distants if m["sens"] == "c" and m["numero"] not in vus]
        d["messages"] = distants
        d["vus"] = (d["vus"] + [m["numero"] for m in nouvelles])[-300:]
        _ecrire_fichier(d)
    if avant != [(m["numero"], m["texte"]) for m in distants]:
        _prevenir()
    premier = not any(m["sens"] == "u" for m in distants)  # 1.82 : le créateur peut écrire le premier
    for m in nouvelles:
        if time.time() - m["date"] < 7 * 86400:          # une vieille réponse retrouvée n'est pas redite
            _annoncer(m, premier)
    return nouvelles


def _annoncer(m, premier=False):
    texte = " ".join(m["texte"].split())
    if len(texte) > 240:
        texte = texte[:230].rsplit(" ", 1)[0] + "... La suite est dans les réglages, onglet Assistance."
    try:
        import jarvis_annonces
        jarvis_annonces.signaler_local("chat-" + m["numero"], ("Message" if premier else "Réponse")
                                       + " du créateur de Jarvis : " + texte)
    except Exception as erreur:
        print("(Tchat, présentation :", type(erreur).__name__, ")")


def effacer():
    """Efface la conversation sur ce PC et sur le dépôt. Renvoie True si le dépôt a confirmé."""
    ident = _mon_id()
    ok = False
    try:
        ok = bool(_poster({"genre": "chat_effacer", "id": ident}).get("ok")) if len(ident) >= 16 else False
    except Exception as erreur:
        print("(Tchat : effacement sur le dépôt impossible,", type(erreur).__name__, ")")
    with _verrou:
        d = _lire_fichier()
        _ecrire_fichier({"messages": [], "en_attente": [], "vus": d["vus"], "lus": d.get("lus", [])})
    _prevenir()
    return ok


# ----- Le suivi en arrière-plan -----

def onglet_ouvert(ouvert):
    """L'onglet Assistance s'ouvre (True) ou se ferme (False) : on relit plus souvent tant qu'il est ouvert."""
    _etat["onglet"] = bool(ouvert)
    if ouvert:
        _reveiller()


def _reveiller():
    ev = _etat.get("reveil")
    if ev:
        ev.set()


def _intervalle():
    if _etat["onglet"] or time.time() - _etat["dernier_envoi"] < DUREE_RAPIDE_APRES_ENVOI:
        return INTERVALLE_RAPIDE
    return INTERVALLE_LENT


def suivre_en_arriere_plan():
    """Un fil à part, jamais bloquant. Sans conversation en cours, il ne contacte pas le dépôt."""
    if _etat["suivi"]:
        return
    _etat["suivi"] = True
    _etat["reveil"] = threading.Event()

    def tache():
        while True:
            try:
                if actif() and a_une_conversation():
                    synchroniser()
            except Exception as erreur:     # pas d'Internet : normal, on réessaie plus tard
                print("(Tchat :", type(erreur).__name__, "- réessai plus tard.)")
            ev = _etat["reveil"]
            ev.wait(_intervalle())
            ev.clear()

    threading.Thread(target=tache, daemon=True, name="chat").start()
