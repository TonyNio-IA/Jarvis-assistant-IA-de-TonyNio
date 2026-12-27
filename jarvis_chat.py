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
import re
import subprocess
import tempfile
import threading
import time
import urllib.request

import jarvis_compte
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
        avant = set(d.get("lus", []))
        d["lus"] = [m.get("numero") for m in d["messages"] if m.get("sens") == "c"][-200:]
        nouveaux = [n for n in d["lus"] if n not in avant]
        _ecrire_fichier(d)
    if nouveaux:
        signaler_vu()


def signaler_vu(attendre=False):
    """Accusé « Lu » pour le créateur : prévient le dépôt, en arrière-plan, que ses messages ont été vus.
    Ne bloque jamais Jarvis ; une panne réseau est simplement ignorée."""
    ident = _mon_id()
    if len(ident) < 16:
        return False

    def envoi():
        try:
            return bool(_poster({"genre": "chat_vu", "id": ident}, delai=15).get("ok"))
        except Exception as erreur:
            print("(Tchat : accusé de lecture non envoyé,", type(erreur).__name__, ")")
            return False
    if attendre:
        return envoi()
    threading.Thread(target=envoi, daemon=True).start()
    return True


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
    with __import__("jarvis_rapports").ouvrir_relais(requete, timeout=delai) as r:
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
        r = _poster({"genre": "chat_envoyer", "id": ident, **jarvis_compte.pour_envoi(), "texte": texte, "version": _version()})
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
        r = _poster({"genre": "chat_envoyer", "id": ident, **jarvis_compte.pour_envoi(), "texte": m["texte"], "version": _version()})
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
    try:                                         # 2.20 : « liaison Discord validée » : l'état « relié » est noté sur ce PC
        if __import__("jarvis_liaison").noter_validations(distants):
            _prevenir()
    except Exception as erreur:
        print("(Tchat, liaison Discord :", type(erreur).__name__, ")")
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
    fiche = lire_marque_fiche(m["texte"])                 # 2.02 : une fiche d'aide : la marque n'est jamais dite
    if fiche:
        # on ne dit que l'introduction (le premier paragraphe), coupée à la fin d'une phrase : les étapes sont dans la note
        texte = " ".join(fiche[0].split("\n\n")[0].split())
        if len(texte) > 230:
            coupe = max(texte.rfind(". ", 0, 230), texte.rfind("! ", 0, 230), texte.rfind(" : ", 0, 230))
            texte = texte[:coupe + 1] if coupe > 60 else texte[:230].rsplit(" ", 1)[0] + "..."
        if ouvrir_fiche(fiche[0], fiche[1]):
            texte += " J'ai ouvert une note avec les étapes, une par une." + (" La ligne à coller est déjà copiée." if fiche[1] else "")
        else:
            texte += " La suite est dans les réglages, onglet Assistance."
    else:
        # 05/12/2026 : un message ordinaire n'est plus dit au hasard d'un moment calme (personne n'écoute peut-être) :
        # Jarvis le signale juste après avoir répondu à une demande (rappel_apres_reponse), quand on est devant le PC
        return
    try:
        import jarvis_annonces
        jarvis_annonces.signaler_local("chat-" + m["numero"], ("Message" if premier else "Réponse")
                                       + " du créateur de Jarvis : " + texte)
    except Exception as erreur:
        print("(Tchat, présentation :", type(erreur).__name__, ")")


# ----- 05/12/2026 : le message du créateur, signalé juste après une réponse de Jarvis -----
RAPPEL_S = 30 * 60               # tant qu'il n'est pas lu : rappelé au plus toutes les 30 minutes
_rappel = {"t": 0.0, "numero": ""}


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _derniers_non_lus():
    d = _lire_fichier()
    lus = set(d.get("lus", []))
    return [m for m in d["messages"] if m.get("sens") == "c" and m.get("numero") not in lus
            and not lire_marque_fiche(m.get("texte") or "")]


def rappel_apres_reponse(maintenant=None):
    """La phrase à dire juste après une réponse de Jarvis s'il y a un message du créateur pas encore lu (ou None).
    Le premier rappel d'un nouveau message est immédiat ; ensuite, au plus toutes les 30 minutes."""
    maintenant = time.time() if maintenant is None else maintenant
    try:
        attente = _derniers_non_lus()
    except Exception:
        return None
    if not attente:
        return None
    dernier = attente[-1].get("numero") or ""
    if dernier == _rappel["numero"] and maintenant - _rappel["t"] < RAPPEL_S:
        return None
    _rappel["t"], _rappel["numero"] = maintenant, dernier
    n = len(attente)
    if _vous():
        quoi = "un message" if n == 1 else f"{n} messages"
        return (f"Au fait, vous avez reçu {quoi} du créateur de Jarvis. Pour le lire, dites : Jarvis, ouvre mes messages.")
    quoi = "un message" if n == 1 else f"{n} messages"
    return f"Au fait, tu as reçu {quoi} du créateur de Jarvis. Pour le lire, dis : Jarvis, ouvre mes messages."


_LIRE = re.compile(r"\b(?:ouvr\w*|lis|lit|lire|montr\w*|affich\w*|voir|vois|regard\w*|consult\w*|ou est|où est|"
                   r"qu est ce que dit|que dit|c est quoi)\b.{0,40}\b(?:mes messages|mon message|messages? (?:du|de ton|de mon|de) "
                   r"(?:createur|créateur|tonynio|tony)|messagerie de jarvis|assistance)\b")
_ENVOYER = re.compile(r"\b(?:envoi\w*|envoy\w*|ecri\w*|écri\w*|transmet\w*|repon\w*|répon\w*)\b")
_AUTRE_MESSAGERIE = re.compile(r"\b(?:mail|mails|e-mail|gmail|outlook|sms|whatsapp|telegram|messenger|discord)\b")


def commande(t, ouvrir_reglages=None):
    """« ouvre mes messages », « lis le message du créateur » : ouvre les Réglages page Assistance (ou lit le message)."""
    s = str(t or "").lower().replace("'", " ").replace("’", " ")
    if not _LIRE.search(s) or _ENVOYER.search(s) or _AUTRE_MESSAGERIE.search(s):
        return None
    if "mes messages" in s and not re.search(r"\b(?:de jarvis|du createur|du créateur|assistance)\b", s) \
            and not a_une_conversation():
        return None                                   # « ouvre mes messages » sans conversation : une autre messagerie
    vous = _vous()
    d = _lire_fichier()
    du_createur = [m for m in d["messages"] if m.get("sens") == "c"]
    if re.search(r"\b(?:lis|lit|lire|qu est ce que dit|que dit|c est quoi)\b", s) and du_createur:
        texte = " ".join((lire_marque_fiche(du_createur[-1]["texte"]) or (du_createur[-1]["texte"],))[0].split())
        marquer_lu()
        if len(texte) > 600:
            texte = texte[:590].rsplit(" ", 1)[0] + "... La suite est dans les réglages, page Assistance."
        return "Voici le dernier message du créateur de Jarvis : " + texte
    try:
        (ouvrir_reglages or _ouvrir_assistance)()
    except Exception as erreur:
        print("(Tchat : réglages non ouverts :", type(erreur).__name__, ")")
    if not du_createur:
        return ("J'ouvre la page Assistance : vous n'avez pas de message du créateur pour l'instant." if vous
                else "J'ouvre la page Assistance : tu n'as pas de message du créateur pour l'instant.")
    return "J'ouvre mes réglages, page Assistance : le message du créateur est tout en bas."


def _ouvrir_assistance():
    import os
    if any(os.environ.get(v) for v in ("JARVIS_SANS_VOIX", "JARVIS_DONNEES_ESSAI")):
        print("(Tchat : Réglages non ouverts pendant un essai.)")
        return
    import jarvis_reglages_ui
    jarvis_reglages_ui._fenetre["page"] = "Assistance"
    jarvis_reglages_ui.ouvrir()


# ----- 2.02 : les fiches d'aide du créateur (une note qui s'ouvre sur le PC bloqué) -----

MARQUE_FICHE = re.compile(r"\s*\[fiche d'aide( \+ ligne)?\]\s*$", re.I)    # à la fin du message : jamais lue à voix haute
FICHIER_NOTE = jarvis_config.chemin("note_createur.txt")                  # la dernière note : « rouvre la note de Tonynio »
FICHE_MAX = 1500


def lire_marque_fiche(texte):
    """Un message du créateur qui finit par [fiche d'aide] (ou [fiche d'aide + ligne]) : renvoie (texte sans la marque,
    avec_ligne). Sinon None. La marque ne fait QUE montrer une note : aucune action n'est lancée par le message."""
    m = MARQUE_FICHE.search(texte or "")
    if not m:
        return None
    return texte[:m.start()].strip(), bool(m.group(1))


def texte_note(texte, avec_ligne=False):
    """La note telle qu'elle s'affiche : le texte du créateur, entouré de textes fixes écrits dans Jarvis (pas dans le message)."""
    import jarvis_maj
    pied = ("\n\n----------\n"
            "Rappel : ne colle jamais dans le Terminal une commande reçue par message, par mail ou trouvée sur un autre site. ")
    if avec_ligne:
        pied += ("La seule ligne officielle est celle ci-dessous, que Jarvis a déjà copiée (Contrôle V) ; elle ne contient qu'une "
                 "adresse, qui commence par https://github.com/" + jarvis_maj.DEPOT + "/ :\n\n" + jarvis_maj.LIGNE_INSTALLATION + "\n")
    else:
        pied += "Cette note ne te demande de coller aucune commande.\n"
    return ("Message de Tonynio, le créateur de Jarvis (reçu dans le chat de Jarvis)\n\n" + texte.strip()[:FICHE_MAX] + pied)


def _afficher_note(contenu, copier_ligne=False):
    """Écrit la note et l'ouvre dans le Bloc-notes (programme signé par Microsoft). Renvoie True si elle s'est ouverte."""
    try:
        with open(FICHIER_NOTE, "w", encoding="utf-8") as f:
            f.write(contenu)
    except OSError:
        pass
    chemin = os.path.join(tempfile.gettempdir(), "Jarvis-note-de-Tonynio.txt")
    try:
        with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
            f.write(contenu.replace("\n", "\r\n"))
        subprocess.Popen(["notepad.exe", chemin])
    except Exception as erreur:
        print("(Tchat : la note n'a pas pu s'ouvrir,", type(erreur).__name__, ")")
        return False
    if copier_ligne:
        try:
            import jarvis_maj
            copie = subprocess.Popen(["clip"], stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000))
            copie.communicate(jarvis_maj.LIGNE_INSTALLATION.encode("ascii"), timeout=10)
        except Exception:
            pass
    return True


def ouvrir_fiche(texte, avec_ligne=False):
    ok = _afficher_note(texte_note(texte, avec_ligne), avec_ligne)
    if ok:
        signaler_vu()
    return ok


def rouvrir_note():
    """« rouvre la note de Tonynio » : la dernière note reçue, ou une phrase si aucune."""
    try:
        with open(FICHIER_NOTE, encoding="utf-8") as f:
            contenu = f.read()
    except OSError:
        contenu = ""
    if not contenu.strip():
        return "Je n'ai reçu aucune note de ton créateur pour le moment."
    return "J'ouvre la note de Tonynio." if _afficher_note(contenu, "Contrôle V" in contenu) else \
        "Je n'arrive pas à ouvrir la note. Elle est dans les réglages, onglet Assistance."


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
