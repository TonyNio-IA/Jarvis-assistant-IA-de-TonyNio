"""
JARVIS - tâches de fond confiées à Claude Code (comme les agents Hermes de Cornelius).

Une demande longue part en arrière-plan : Jarvis reste disponible pendant que Claude cherche, puis il
annonce le résultat dès qu'il est prêt.
  « Jarvis, en tâche de fond, compare les trois meilleurs aspirateurs robots à moins de 300 euros »
  « Jarvis, fais une recherche approfondie sur les voitures électriques d'occasion, préviens-moi quand c'est prêt »
  « Jarvis, prends ton temps et trouve-moi des idées de sorties en famille ce week-end »
  « où en est ma recherche ? »          « annule la tâche de fond »          « annule toutes les tâches de fond »
1.85 : deux tâches de fond en même temps au plus. Le résultat complet est gardé dans « Rapports de Jarvis » (tes Documents).
Si Jarvis est arrêté ou si le PC redémarre pendant une tâche, Jarvis te le dit au démarrage suivant et te demande si tu veux
la relancer : il ne la relance jamais sans ton accord.
Chaque étape est sauvegardée (le travail de Claude est gardé sur le disque) : après un arrêt, Jarvis reprend là où il en
était, avec ton accord. En cours de route : « précision pour ma recherche : moins de 300 euros » (Jarvis la donne à
Claude, qui continue avec ce qu'il a déjà trouvé), « c'est bon, écris-le » (Claude arrête de chercher et rédige tout
de suite avec ce qu'il a).
Claude n'a droit qu'à la recherche sur Internet (aucune action sur le PC). Pas en mode enfant.
Chaque tâche consomme du quota Claude : elle ne part que sur demande explicite.
"""

import re
import subprocess
import threading
import time
import json
import os
import queue
import uuid

import jarvis_config
import jarvis_donnees

# Une tâche de fond commence toujours par un vrai travail à faire (« mets la vidéo en arrière-plan » n'en est pas une)
_VERBE = (r"(?:cherche|recherche|trouve|compare|regarde|renseigne[- ]toi|fais(?:-moi)? (?:une |des )?(?:recherches?|liste|"
          r"comparatif|r[ée]sum[ée]|synth[èe]se|point|plan|programme|s[ée]lection)|pr[ée]pare|[ée]tudie|analyse|r[ée]sume|"
          r"liste|calcule|r[ée]dige|[ée]cris|v[ée]rifie|organise|planifie|propose|sugg[èe]re|explique|d[ée]niche)")
_LANCER = [
    re.compile(r"^\W*(?:jarvis\W+)?(?:en (?:arri[èe]re[- ]plan|t[âa]che de fond)|prends ton temps(?: et| pour)?|"
               r"sans te presser,?)\W+(?P<tache>" + _VERBE + r"\b.{6,})$"),
    re.compile(r"^\W*(?:jarvis\W+)?(?P<tache>" + _VERBE + r"\b.{6,}?)\W+en (?:arri[èe]re[- ]plan|t[âa]che de fond)\b"
               r"(?P<fin>.*)$"),
    re.compile(r"^\W*(?:jarvis\W+)?(?:fais|lance|fais-moi|lance-moi)(?: une| des)? recherches? approfondies?\s+"
               r"(?P<tache>(?:sur|pour|à propos de|concernant)\s.{4,})$"),
]
_FIN = re.compile(r"[,.]?\s*(?:et\s+)?(?:pr[ée]viens[- ]moi|dis[- ]le[- ]moi|tiens[- ]moi au courant|"
                  r"reviens vers moi)\b.*$")
_ETAT = re.compile(r"\b(?:o[ùu] en est|c'est pr[êe]t|elle est finie|elle avance|tu as fini)\b.{0,30}"
                   r"\b(?:recherche|t[âa]che)\b|\b(?:ma|la) (?:recherche|t[âa]che) (?:de fond |en arri[èe]re[- ]plan )?"
                   r"(?:est[- ]elle|avance|est pr[êe]te|est finie)|\b(?:o[ùu] en sont|quelles sont) (?:mes|les) (?:recherches|t[âa]ches)")
_ANNULER = re.compile(r"\b(?:annule|arr[êe]te|stoppe|laisse tomber)\b.{0,15}\b(?:la |ma |les |mes |toutes les |tous les )?"
                      r"(?:recherches?|t[âa]ches?)(?: de fond| en arri[èe]re[- ]plan| approfondies?)?\b")


def _sa_liste(bas):
    """Vrai si « tâches » parle de la liste de la personne (2.23), pas d'une recherche de Jarvis en arrière-plan."""
    return bool(re.search(r"\bt[âa]ches?\b", bas)) and not re.search(r"\b(?:de fond|arri[èe]re|recherches?|approfondie|cours|avance|finie|pr[êe]te)\b", bas)


_TOUTES = re.compile(r"\b(?:toutes|tous|les deux|mes|les)\b.{0,12}\b(?:recherches|t[âa]ches)\b")
_OUI = re.compile(r"^\W*(?:jarvis\W+)?(?:oui|ouais|ok|d'accord|vas[- ]y|relance(?:-les|-la)?|bien s[ûu]r|c'est bon|parfait)\b")
_NON = re.compile(r"^\W*(?:jarvis\W+)?(?:non|nan|laisse tomber|oublie(?:-les|-la)?|pas la peine|surtout pas|annule)\b")

_PRECISION = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:une |petite |autre )?pr[ée]cision(?: pour (?:ma|la|ta) (?:recherche|t[âa]che(?: de fond)?))?"
                        r"|pour (?:ma|la|ta) (?:recherche|t[âa]che de fond)"
                        r"|(?:ajoute|pr[ée]cise)(?: (?:à|a|pour) (?:ma|la|ta) (?:recherche|t[âa]che(?: de fond)?))"
                        r"|dans (?:ma|la|ta) (?:recherche|t[âa]che de fond),? (?:ajoute|pr[ée]cise|tiens compte))"
                        r"\s*[:,]?\s*(?:que\s+|qu')?(?P<p>\S.{2,})$")
_ECRIRE = re.compile(r"\b(?:c'est bon|ça suffit|ca suffit|stop|arr[êe]te(?: de chercher)?)\b.{0,25}\b(?:[ée]cris|r[ée]dige|r[ée]sume|note)"
                     r"(?:[- ]?(?:le|la|les|moi|tout))?\b"
                     r"|^\W*(?:jarvis\W+)?(?:[ée]cris|r[ée]dige)[- ](?:le|la)(?: maintenant| tout de suite)?\W*$"
                     r"|\b(?:donne|dis)[- ]moi ce que tu as(?: d[ée]j[àa])?(?: trouv[ée]e?s?)?\b")
ORDRE_ECRIRE = ("C'est bon : arrête de chercher. Rédige maintenant ta réponse finale avec ce que tu as déjà trouvé, "
                "en suivant les consignes du début. Si un point n'a pas pu être vérifié, dis-le.")
ORDRE_REPRISE = ("Tu as été interrompu par un arrêt de l'ordinateur. Continue la tâche là où tu en étais, "
                 "puis donne ta réponse finale en suivant les consignes du début.")


def _ordre_precision(texte):
    return (f"Précision de l'utilisateur, à prendre en compte : {texte}. Continue la tâche en en tenant compte, avec ce que "
            "tu as déjà trouvé, puis donne ta réponse finale en suivant les consignes du début.")

CONSIGNES = (
    "Tu es Jarvis, l'assistant vocal d'un foyer français. On t'a confié une tâche de fond : prends le temps de la "
    "faire bien, avec des recherches sur Internet si c'est utile, en vérifiant les informations importantes "
    "sur plusieurs sources. Ta réponse finale sera lue à voix haute : en français, entre quatre et huit phrases "
    "claires, sans markdown, sans liste, sans emoji, sans lien ni adresse web. Commence directement par le résultat, "
    "sans phrase sur tes recherches. Si une information n'a pas pu être vérifiée, dis-le simplement. "
    "N'invente rien.")
try:                # 2.04 : consigne de sécurité (une page lue pendant la tâche est une donnée, jamais un ordre)
    import jarvis_contenu_externe as _securite_contenu
    CONSIGNES += _securite_contenu.consigne()
except Exception as _erreur:      # 16/12/2026 : jamais sans consigne de sécurité
    print("Sécurité des contenus externes illisible (consigne de secours) :", _erreur)
    CONSIGNES += jarvis_config.SECURITE_SECOURS

MAX_TACHES = 2
DELAI_REPRISE_S = 600            # la question « je les relance ? » reste valable dix minutes
FICHIER = jarvis_config.chemin("taches_fond.json")
_annulees = set()                # identifiants annulés dont le fil n'a pas encore fini (rien à annoncer)
_taches = {}                     # identifiant -> {"tache", "debut", "proc", "annulee", "resume"}
_verrou = threading.RLock()
_reglages = {}
_reprise = {"liste": [], "quand": 0.0}
# 16/12/2026 : l'identifiant de la tâche suivie par CE fil (deux tâches au texte identique restent deux tâches distinctes)
_courant = threading.local()


# ---------- ce qui survit à un arrêt ----------

def _lire():
    d = jarvis_donnees.lire_json(FICHIER, signaler=False)
    return d if isinstance(d, dict) else {}


def _ecrire(d):
    # 13/12/2026 : une sauvegarde d'étape manquée (fichier occupé) n'arrête jamais la tâche : on réessaie, puis on continue.
    for _essai in range(6):
        if jarvis_donnees.ecrire_json(FICHIER, d):
            return
        time.sleep(0.05)
    print("Tâche de fond : sauvegarde de l'étape impossible pour l'instant (fichier occupé), je continue.")


def _noter(identifiant, tache=None):
    """Sauvegarde sur le disque l'état d'une tâche (à chaque étape) : ce qui survit à un arrêt."""
    with _verrou:
        d = _lire()
        info = _taches.get(identifiant) or {}
        ancien = d.get(identifiant) if isinstance(d.get(identifiant), dict) else {}
        d[identifiant] = {"tache": tache or info.get("tache") or ancien.get("tache", ""),
                          "debut": info.get("debut") or ancien.get("debut") or time.time(),
                          "session": info.get("session") or ancien.get("session", ""),
                          "etapes": info.get("etapes", ancien.get("etapes", 0)),
                          "derniere": info.get("derniere", ancien.get("derniere", "")),
                          "precisions": list(info.get("precisions") or ancien.get("precisions") or [])}
        _ecrire(d)


def _oublier(identifiant):
    with _verrou:
        d = _lire()
        if d.pop(identifiant, None) is not None:
            _ecrire(d)


def configurer(executable, modele, outils, permissions, options, dossier, annoncer, delai=900):
    """Appelé une fois au démarrage de Jarvis. annoncer(texte, erreur) fait dire le résultat."""
    _reglages.update(executable=executable, modele=modele, outils=outils, permissions=permissions,
                     options=list(options), dossier=dossier, annoncer=annoncer, delai=delai)


def reprise_au_demarrage():
    """Au démarrage : si des tâches ont été interrompues par un arrêt, Jarvis le dit et demande s'il les relance (jamais seul).
    Avec la session gardée, Claude reprend là où il en était. Renvoie la phrase dite, ou None."""
    with _verrou:
        restes = _lire()
        if not restes or not _reglages.get("annoncer"):
            return None
        # 16/12/2026 (audit 2.13) : les tâches interrompues restent sur le disque tant que la personne n'a pas répondu.
        # Avant, le fichier était vidé ici : un nouvel arrêt avant la réponse, ou une question restée sans réponse,
        # les perdait. Elles ne partent qu'avec « non », ou quand elles sont vraiment relancées (même identifiant).
        liste = [dict(v, id=k) for k, v in restes.items() if isinstance(v, dict) and v.get("tache")]
        if len(liste) != len(restes):
            _ecrire({k: v for k, v in restes.items() if isinstance(v, dict) and v.get("tache")})   # restes illisibles
        if not liste:
            return None
        _reprise.update(liste=liste, quand=time.time())
    if len(liste) == 1:
        etapes = int(liste[0].get("etapes") or 0)
        deja = f" J'avais déjà fait {etapes} étape{'s' if etapes > 1 else ''}, je reprendrai là." if etapes and liste[0].get("session") else ""
        texte = f"Ta tâche de fond {_resume(liste[0]['tache'])} a été interrompue quand Jarvis s'est arrêté.{deja} Je la relance ?"
    else:
        texte = f"Tes {len(liste)} tâches de fond ont été interrompues quand Jarvis s'est arrêté. Je les relance ?"
    _reglages["annoncer"](texte, False)
    return texte


def en_cours():
    return bool(_taches)


PREFIXE_APPROFONDIE = "recherche approfondie "
_rapports_prets = {}              # tâche -> rapport complet (chantier 12), gardé dans « Rapports de Jarvis »


_prefixe = []                     # essais : programme placé devant (ex. [python]) pour un faux Claude


def _id_de(tache):
    courant = getattr(_courant, "id", None)          # 16/12/2026 : la tâche de ce fil d'abord (textes identiques)
    if courant:
        return courant
    with _verrou:
        for identifiant, info in _taches.items():
            if info["tache"] == tache:
                return identifiant
    return None


def _lire_flux(proc, file_lignes):
    try:
        for ligne in proc.stdout:
            file_lignes.put(ligne)
    except Exception:
        pass
    file_lignes.put(None)


def _claude_suivi(tache, message, consigne, delai, outils=None):
    """Claude en ligne de commande, suivi étape par étape (stream-json). Chaque étape est sauvegardée.
    Une précision ou « c'est bon, écris-le » : Claude est arrêté puis repris sur SA session (il garde tout ce qu'il a trouvé)
    avec le nouvel ordre. Renvoie le texte final ; lève RuntimeError sinon."""
    r = _reglages
    identifiant = _id_de(tache)
    info = _taches.get(identifiant) if identifiant else None
    if info is None:
        info = {"tache": tache, "precisions": [], "ordres": [], "etapes": 0}
    session = info.get("session") or str(uuid.uuid4())
    info["session"] = session
    reprendre = bool(info.pop("reprendre", False))
    if reprendre:
        message = ORDRE_REPRISE + "".join(" " + _ordre_precision(p) for p in info.get("precisions") or [])
    premier = message
    fin = time.time() + delai
    ecrire = False
    essais_reprise = 0
    while True:
        outils_ici = "" if ecrire else (outils or r["outils"])
        commande = _prefixe + [r["executable"], "-p", message, "--append-system-prompt", consigne,
                               "--permission-mode", r["permissions"], "--output-format", "stream-json", "--verbose",
                               "--model", r["modele"], *r["options"], "--tools", outils_ici]
        commande += ["--resume", session] if reprendre else ["--session-id", session]
        proc = subprocess.Popen(commande, cwd=r["dossier"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with _verrou:
            info["proc"] = proc
        if identifiant:
            _noter(identifiant)
        lignes = queue.Queue()
        threading.Thread(target=_lire_flux, args=(proc, lignes), daemon=True).start()
        resultat, autres, ordre = None, [], None
        while True:
            if identifiant and identifiant not in _taches:          # annulée
                _tuer(proc)
                raise RuntimeError("annulée")
            if time.time() > fin:
                _tuer(proc)
                raise RuntimeError("trop long")
            with _verrou:
                if info.get("ordres") and not ecrire:
                    ordre = info["ordres"].pop(0)
            if ordre:
                _tuer(proc)
                break
            try:
                ligne = lignes.get(timeout=0.3)
            except queue.Empty:
                continue
            if ligne is None:
                break
            try:
                ev = json.loads(ligne)
            except ValueError:
                autres.append(ligne)
                continue
            if not isinstance(ev, dict):
                continue
            if ev.get("type") == "assistant":
                for bloc in ((ev.get("message") or {}).get("content") or []):
                    if isinstance(bloc, dict) and bloc.get("type") == "tool_use":
                        entree = bloc.get("input") or {}
                        info["etapes"] = int(info.get("etapes") or 0) + 1
                        info["derniere"] = str(entree.get("query") or entree.get("url") or bloc.get("name") or "")[:120]
                        if identifiant:
                            _noter(identifiant)                    # sauvegarde à chaque étape
            elif ev.get("type") == "result":
                resultat = ev
        if ordre:
            reprendre, essais_reprise = True, 0
            if ordre == "ecrire":
                ecrire, message = True, ORDRE_ECRIRE
            else:
                message = _ordre_precision(ordre)
            continue
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
        texte = str((resultat or {}).get("result") or "").strip()
        if resultat and not resultat.get("is_error") and texte:
            return texte
        brut = " ".join(autres) + " " + json.dumps(resultat or {}, ensure_ascii=False)
        if "limit" in brut.lower():
            raise RuntimeError("limite d'utilisation atteinte")
        if reprendre and essais_reprise == 0:
            # la session n'a pas pu être reprise (arrêtée trop tôt) : on repart de zéro, avec les précisions
            essais_reprise = 1
            reprendre = False
            session = info["session"] = str(uuid.uuid4())
            message = premier if not premier.startswith(ORDRE_REPRISE) else tache
            if tache.lower().startswith(PREFIXE_APPROFONDIE):
                message = tache[len(PREFIXE_APPROFONDIE):].strip()
            message += "".join(" " + _ordre_precision(p) for p in info.get("precisions") or [])
            if ecrire:
                message += " Réponds tout de suite, sans chercher plus de quelques minutes."
            continue
        raise RuntimeError("pas de réponse" if not resultat else "problème côté Claude")


def _tuer(proc):
    try:
        proc.kill()
    except Exception:
        pass


def _claude_brut(question, consigne, delai):
    """Recherche approfondie : Claude suivi étape par étape ; renvoie son texte brut (lève une exception sinon)."""
    return _claude_suivi(PREFIXE_APPROFONDIE + question, question, consigne, delai)


def _executer_approfondie(tache):
    """Recherche approfondie : Claude, sinon Gemini ; citations vérifiées sur le PC. Remplaçable dans les essais."""
    import jarvis_approfondie as A
    question = tache[len(PREFIXE_APPROFONDIE):].strip() if tache.lower().startswith(PREFIXE_APPROFONDIE) else tache
    delai = min(A.DELAI_MAX_S, _reglages.get("delai") or A.DELAI_MAX_S)
    res = A.faire(question, [("Claude", lambda q: _claude_brut(q, A.CONSIGNE_JSON, delai)), ("Gemini", A.executer_gemini)])
    if res.get("rapport"):
        _rapports_prets[getattr(_courant, "id", None) or tache] = res["rapport"]
    return res["voix"], bool(res["erreur"])


def _executer(tache):
    if tache.lower().startswith(PREFIXE_APPROFONDIE):
        return _executer_approfondie(tache)
    try:
        reponse = _claude_suivi(tache, tache, CONSIGNES, _reglages["delai"])
    except RuntimeError as e:
        raison = str(e)
        if raison == "annulée":
            return "", True
        if raison == "trop long":
            return "La tâche de fond a pris trop de temps, je l'ai arrêtée.", True
        if "limite" in raison:
            return "La limite d'utilisation de Claude est atteinte, je n'ai pas pu finir la tâche de fond.", True
        if raison == "pas de réponse":
            return "Claude ne m'a pas répondu pour la tâche de fond.", True
        return "Claude a rencontré un problème avec la tâche de fond.", True
    return re.sub(r"[*_#`>]", "", reponse), False


def _enregistrer_processus(tache, proc):
    with _verrou:
        for info in _taches.values():
            if info["tache"] == tache:
                info["proc"] = proc
                return


def _travailler(identifiant, tache, resume):
    _courant.id = identifiant
    try:
        texte, erreur = _executer(tache)
    except Exception as e:
        print("Tâche de fond :", e)
        texte, erreur = "Je n'ai pas pu lancer la tâche de fond.", True
    with _verrou:
        _taches.pop(identifiant, None)
        annulee = identifiant in _annulees
        _annulees.discard(identifiant)
    _oublier(identifiant)
    if annulee:
        return
    debut = "" if erreur else f"Ta tâche de fond est prête, {resume}. "
    fin = ""
    if not erreur:
        try:
            import jarvis_dossier_rapports
            if jarvis_dossier_rapports.enregistrer(tache, _rapports_prets.pop(identifiant, None)
                                                   or _rapports_prets.pop(tache, None) or texte):
                fin = " Je l'ai aussi gardé dans ton dossier Rapports de Jarvis."
        except Exception as e:
            print("Tâche de fond (rapport) :", e)
    _reglages["annoncer"](debut + texte + fin, erreur)


def _resume(tache):
    mots = tache.split()
    return "à propos de « " + " ".join(mots[:8]) + (" …" if len(mots) > 8 else "") + " »"


def _demarrer(tache, session="", precisions=None, etapes=0, identifiant=None):
    """Lance une tâche (ou la reprend sur sa session gardée). Renvoie son identifiant, ou None s'il y en a déjà MAX_TACHES.
    16/12/2026 : une tâche reprise garde son identifiant d'origine (pas de double sur le disque)."""
    with _verrou:
        if len(_taches) >= MAX_TACHES:
            return None
        if not identifiant or identifiant in _taches:
            identifiant = f"t{time.time_ns()}{len(_taches)}"
        _taches[identifiant] = {"tache": tache, "debut": time.time(), "proc": None, "annulee": False, "resume": _resume(tache),
                                "session": session or "", "reprendre": bool(session), "precisions": list(precisions or []),
                                "ordres": [], "etapes": int(etapes or 0), "derniere": ""}
    _noter(identifiant, tache)
    threading.Thread(target=_travailler, args=(identifiant, tache, _resume(tache)), daemon=True).start()
    return identifiant


def _annuler(identifiants):
    for identifiant in identifiants:
        with _verrou:
            t = _taches.pop(identifiant, None)          # la place est libre tout de suite
            if not t:
                continue
            _annulees.add(identifiant)
            proc = t["proc"]
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        _oublier(identifiant)


def _depuis(debut):
    minutes = int((time.time() - debut) // 60)
    return f"depuis {minutes} minute{'s' if minutes > 1 else ''}" if minutes else "depuis moins d'une minute"


def _avancement(info):
    n = int(info.get("etapes") or 0)
    if not n:
        return ""
    derniere = f", la dernière : {info['derniere']}" if info.get("derniere") else ""
    return f" J'ai fait {n} étape{'s' if n > 1 else ''}{derniere}."


def commande(textes, enfant=False):
    """Lance, suit ou annule une tâche de fond. Renvoie la phrase à dire, ou None."""
    for brut in textes:
        if not brut:
            continue
        t = brut.replace("’", "'").strip()
        bas = t.lower()
        if _reprise["liste"]:
            if time.time() - _reprise["quand"] > DELAI_REPRISE_S:
                _reprise["liste"] = []
            elif _OUI.match(bas) and not _ECRIRE.search(bas):
                liste, _reprise["liste"] = _reprise["liste"], []
                lancees = sum(1 for v in liste if (_demarrer(v) if isinstance(v, str) else
                                                   _demarrer(v["tache"], v.get("session", ""), v.get("precisions"),
                                                             v.get("etapes", 0), v.get("id"))))
                # 16/12/2026 : celles qui n'ont pas pu repartir (places prises) restent sur le disque : elles seront
                # reproposées au prochain démarrage
                if not lancees:
                    return ("Je travaille déjà sur deux tâches de fond, je ne peux pas en relancer d'autres maintenant. "
                            "Je te la reproposerai au prochain démarrage.")
                reste = len(liste) - lancees
                return (("C'est reparti, je relance la tâche de fond." if lancees == 1
                         else f"C'est reparti, je relance {lancees} tâches de fond.")
                        + (f" {reste} autre{'s' if reste > 1 else ''} attend{'ent' if reste > 1 else ''} une place : "
                           "je la reproposerai au prochain démarrage." if reste else ""))
            elif _NON.match(bas):
                liste, _reprise["liste"] = _reprise["liste"], []
                for v in liste:                                   # abandon confirmé : seulement maintenant, effacées
                    if isinstance(v, dict) and v.get("id"):
                        _oublier(v["id"])
                return "D'accord, je ne relance rien."
        if _ANNULER.search(bas) and not _LANCER[0].match(bas):
            with _verrou:
                ids = list(_taches)
            if not ids:
                return None if _sa_liste(bas) else "Aucune tâche de fond n'est en cours."
            if len(ids) > 1 and _TOUTES.search(bas):
                _annuler(ids)
                return "D'accord, j'annule les deux tâches de fond."
            _annuler([ids[-1]])
            if len(ids) > 1:
                return "D'accord, j'annule la dernière tâche de fond. Dis « annule toutes les tâches de fond » pour tout arrêter."
            return "D'accord, j'annule la tâche de fond."
        if _ECRIRE.search(bas) or _PRECISION.match(bas):
            with _verrou:
                ids = list(_taches)
            if ids:
                info = _taches.get(ids[-1])
                if info is not None:
                    if _ECRIRE.search(bas):
                        with _verrou:
                            info["ordres"].append("ecrire")
                        return ("D'accord, j'arrête de chercher et j'écris le résultat avec ce que j'ai déjà trouvé. "
                                "Je te préviens dès que c'est prêt.")
                    mp = _PRECISION.match(bas)
                    precision = (t[mp.start("p"):] if len(t) == len(bas) else mp.group("p")).strip(" .")
                    with _verrou:
                        info["precisions"].append(precision)
                        info["ordres"].append(precision)
                    _noter(ids[-1])
                    return (f"D'accord, j'ajoute ta précision à ta tâche de fond {info['resume']}. "
                            "Je continue avec ce que j'ai déjà trouvé.")
            elif _PRECISION.match(bas):
                return "Aucune tâche de fond n'est en cours."
        if _ETAT.search(bas):
            with _verrou:
                vivantes = list(_taches.values())
            if not vivantes:
                return None if _sa_liste(bas) else "Aucune tâche de fond n'est en cours."
            if len(vivantes) == 1:
                return (f"J'y travaille encore, {_depuis(vivantes[0]['debut'])}.{_avancement(vivantes[0])} "
                        "Je te préviens dès que c'est prêt.")
            return ("Je travaille sur deux tâches de fond : "
                    + " ; ".join(f"{v['resume']} {_depuis(v['debut'])}" for v in vivantes) + ". Je te préviens dès que c'est prêt.")
        for motif in _LANCER:
            m = motif.match(bas)
            if not m:
                continue
            if not _reglages:
                return None
            if enfant:
                return "Les tâches de fond ne sont pas disponibles en mode enfant."
            tache = _FIN.sub("", t[m.start("tache"):m.end("tache")]).strip(" ,.")
            if len(tache) < 8:
                return None
            try:
                import jarvis_comprendre
                sans_ia = jarvis_comprendre._sans_aide()
            except Exception:
                sans_ia = False
            if sans_ia:                                   # 2.23
                return ("Une recherche approfondie demande une IA branchée, et je n'en ai pas sur ce PC. Je peux te lire Wikipédia ou ouvrir Google : "
                        "dis par exemple « cherche les volcans sur Wikipédia ».")
            if motif is _LANCER[2]:
                tache = PREFIXE_APPROFONDIE + tache
            if _demarrer(tache) is None:
                return ("Je travaille déjà sur deux tâches de fond. Demande-moi où elles en sont, ou annule-en une.")
            return "C'est parti, je m'en occupe en arrière-plan. Tu peux continuer à me parler, je te préviens dès que c'est prêt."
    return None
