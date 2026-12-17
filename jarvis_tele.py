"""
JARVIS - la télé, par le Freebox Player POP (Android TV), comme la télécommande de l'application Google TV.

  « Jarvis, allume la télé », « éteins la télé »
  « monte le son de la télé », « baisse le son de la télé de 5 », « coupe le son de la télé »
  « mets la chaîne 6 », « mets France 2 », « chaîne suivante », « chaîne précédente »
  « mets la télé en pause », « reprends la télé »
  « lance Netflix sur la télé » (Netflix, YouTube, Disney+, Prime Video)

Association une seule fois : « Jarvis, associe la télé » ouvre jarvis_associer_tele.py ; la télé affiche un code, on le tape. Jarvis garde son
certificat dans le dossier « tele » (jamais publié). Le Player est trouvé par la Freebox.
Module androidtvremote2 (licence Apache 2.0).
"""

import asyncio
import concurrent.futures
import os
import re
import threading
import time

DOSSIER_CERT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tele")
CERT = os.path.join(DOSSIER_CERT, "cert.pem")
CLE = os.path.join(DOSSIER_CERT, "key.pem")
_memo = {"ip": None, "quand": 0.0}

# Chaînes dont le numéro est stable sur la Freebox (TNT) ; sinon, dire le numéro
CHAINES = {"tf1": 1, "tf un": 1, "france 2": 2, "france deux": 2, "france 3": 3, "france trois": 3,
           "canal plus": 4, "canal+": 4, "canal": 4, "france 5": 5, "france cinq": 5, "m6": 6, "m 6": 6,
           "aime six": 6, "arte": 7}
APPLIS = {"netflix": "com.netflix.ninja", "youtube": "com.google.android.youtube.tv",
          "disney": "com.disney.disneyplus", "prime video": "com.amazon.amazonvideo.livingroom",
          "amazon prime": "com.amazon.amazonvideo.livingroom"}
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
            "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
            "seize": 16, "vingt": 20, "trente": 30}
_TELE = re.compile(r"\b(?:télé|tele|télévision|television|téléviseur|televiseur|tv|téloche|player|freebox)\b")


# ---------- Plusieurs télés (facultatif) ----------
# Sans réglage, « la télé » est le Freebox Player. Pour piloter aussi d'autres télés Android TV de la maison, on les
# décrit dans tele/teles.json (dossier jamais publié : les noms des pièces restent sur ce PC) :
#   {"teles": [{"nom": "du salon", "mots": ["salon"], "appareil": "player", "defaut": true},
#              {"nom": "de la chambre", "mots": ["chambre"], "appareil": "Android TV"}]}
# « appareil » : « player » pour le Freebox Player, sinon le nom de la télé tel que la Freebox l'affiche.
# « mets France 2 sur la télé de la chambre » va à la télé dont un des « mots » est dans la phrase ; sinon à celle par défaut.
FICHIER_TELES = os.path.join(DOSSIER_CERT, "teles.json")
_memos = {}                     # appareil -> (ip, quand)


def _sans_accents(t):
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in a:
            t = t.replace(lettre, b)
    return t.lower()


def teles():
    """Les télés décrites dans tele/teles.json ([] s'il n'y en a pas : une seule télé, le Player)."""
    try:
        import jarvis_donnees                     # gardé en mémoire tant que le fichier ne change pas
        return [x for x in jarvis_donnees.lire_json(FICHIER_TELES, {}, signaler=False).get("teles", [])
                if x.get("nom") and x.get("appareil")]
    except (OSError, ValueError, AttributeError):
        return []


def tele_nommee(t):
    """(télé citée dans la phrase ou None, phrase sans le nom de la pièce). None : la télé par défaut."""
    simple = _sans_accents(t)
    for tele in teles():
        for mot in sorted(tele.get("mots") or [], key=len, reverse=True):
            m = re.search(r"\s*\b(?:(?:de|dans|à|a) (?:la |le |l')?|du |d')?" + re.escape(_sans_accents(mot)) + r"\b", simple)
            if m:
                reste = (t[:m.start()] + t[m.end():]).strip()
                return (None if tele.get("defaut") else tele), " ".join(reste.split())
    return None, t


def _est_cet_appareil(h, appareil):
    if appareil and appareil.lower() != "player":
        return (h.get("primary_name") or "").strip().lower() == appareil.strip().lower()
    return h.get("host_type") == "freebox_pop" or "player" in (h.get("primary_name") or "").lower()


def joignable(appareil=None):
    """15/12/2026 : ce que la Freebox dit de la télé, sans s'y connecter : True (elle la joint), False (connue mais
    injoignable : éteinte, en veille profonde ou débranchée), None (inconnue de la Freebox, ou Freebox muette).
    Champ « reachable » de l'API Freebox (LanHostL3Connectivity) ; absent sur une vieille Freebox : on suppose joignable."""
    import jarvis_freebox
    hotes = jarvis_freebox._lire("lan/browser/pub/")
    if not hotes:
        return None
    for h in hotes:
        if _est_cet_appareil(h, appareil):
            ips = [c for c in (h.get("l3connectivities") or []) if c.get("af") == "ipv4" and c.get("active")]
            if not ips:
                return False
            return any(c.get("reachable", True) for c in ips)
    return None


def adresse(forcer=False, appareil=None):
    """IP de la télé d'après la Freebox (gardée 10 minutes), ou None. Sans « appareil » : le Freebox Player POP."""
    if appareil and appareil.lower() != "player":
        ip, quand = _memos.get(appareil, (None, 0.0))
        if ip and not forcer and time.time() - quand < 600:
            return ip
        import jarvis_freebox
        for h in jarvis_freebox._lire("lan/browser/pub/") or []:
            if _est_cet_appareil(h, appareil):
                ips = [c["addr"] for c in (h.get("l3connectivities") or []) if c.get("af") == "ipv4" and c.get("active")]
                if ips:
                    _memos[appareil] = (ips[0], time.time())
                    return ips[0]
        return None
    if _memo["ip"] and not forcer and time.time() - _memo["quand"] < 600:
        return _memo["ip"]
    import jarvis_freebox
    for h in jarvis_freebox._lire("lan/browser/pub/") or []:
        if _est_cet_appareil(h, None):
            ips = [c["addr"] for c in (h.get("l3connectivities") or []) if c.get("af") == "ipv4" and c.get("active")]
            if ips:
                _memo.update(ip=ips[0], quand=time.time())
                return ips[0]
    return None


def associe():
    return os.path.exists(CERT) and os.path.exists(CLE)


# ---------- Connexion gardée ouverte : les ordres partent tout de suite ----------

_boucle = None
_liens = {}                     # ip -> connexion ouverte (une par télé)


def _boucle_fond():
    global _boucle
    if _boucle is None:
        _boucle = asyncio.new_event_loop()
        threading.Thread(target=_boucle.run_forever, daemon=True, name="Télé").start()
    return _boucle


def _oublier_connexion(ip=None):
    """Ferme la connexion de cette télé (ou de toutes, sans adresse)."""
    for adresse_ip in ([ip] if ip else list(_liens)):
        tele = _liens.pop(adresse_ip, None)
        if tele is not None:
            try:
                tele.disconnect()
            except Exception:
                pass


async def _connexion(ip):
    if _liens.get(ip) is not None:
        return _liens[ip]
    from androidtvremote2 import AndroidTVRemote
    tele = AndroidTVRemote("Jarvis", CERT, CLE, ip)
    await asyncio.wait_for(tele.async_connect(), timeout=8)
    tele.keep_reconnecting()                           # se reconnecte tout seul si la télé redémarre
    await asyncio.sleep(0.4)                           # le temps de recevoir l'état (allumée ou non)
    _liens[ip] = tele
    return tele


# ---------- Préparation au démarrage (15/12/2026) ----------
# Avant : les télés étaient préparées l'une après l'autre (une télé éteinte faisait attendre les autres), chaque échec
# écrivait « Télé (préparation) : Télé TimeoutError » dans le journal à CHAQUE démarrage (235 fois en trois semaines sur
# le PC de TonyNio), sans dire pourquoi. Maintenant :
#   - chaque télé est préparée à part, en même temps que les autres ;
#   - une télé que la Freebox dit injoignable (éteinte) n'est pas essayée : pas d'attente de 8 secondes pour rien ;
#   - la cause est dite en clair, une seule fois tant qu'elle ne change pas ;
#   - après 3 démarrages de suite sans réussir, la préparation de cette télé attend 24 heures (elle reste pilotable :
#     la première demande s'y connecte) ; la moindre réussite remet tout à zéro.
FICHIER_PREPARATION = os.path.join(DOSSIER_CERT, "preparation.json")
ECHECS_AVANT_PAUSE = 3
PAUSE_PREPARATION = 24 * 3600


def cause_lisible(erreur):
    """Une erreur de connexion à une télé, dite en français (pour le journal et pour la personne)."""
    nom = type(erreur).__name__
    texte = str(erreur)
    if "InvalidAuth" in nom:
        return "elle ne reconnaît plus Jarvis : l'association est à refaire (« associe la télé »)"
    if isinstance(erreur, (asyncio.TimeoutError, TimeoutError)) or "Timeout" in nom:
        return "elle ne répond pas (éteinte, en veille profonde, ou son adresse a changé)"
    if isinstance(erreur, ConnectionRefusedError) or "refus" in texte.lower() or "10061" in texte:
        return "elle refuse la connexion (allumée, mais sa télécommande réseau est fermée : redémarre-la)"
    if "403" in texte:
        return "la Freebox refuse de donner la liste des appareils (autorisation de Jarvis sur la Freebox à vérifier)"
    if isinstance(erreur, PermissionError) or "10013" in texte:
        return "Windows bloque la connexion (pare-feu ou antivirus)"
    if isinstance(erreur, OSError):
        return f"le réseau ne la joint pas ({nom})"
    return f"erreur inattendue ({nom} {texte})".strip()


def _etat_preparation():
    try:
        import json
        with open(FICHIER_PREPARATION, encoding="utf-8") as f:
            etat = json.load(f)
        return etat if isinstance(etat, dict) else {}
    except (OSError, ValueError):
        return {}


def _noter_preparation(cle, reussi, cause=""):
    """Retient le résultat (sous verrou : plusieurs télés finissent en même temps). Renvoie la fiche de la télé."""
    import json
    with _verrou_preparation:
        etat = _etat_preparation()
        fiche = etat.get(cle) or {}
        if reussi:
            fiche = {}
        else:
            fiche = {"echecs": int(fiche.get("echecs", 0)) + 1, "cause": cause, "dit": fiche.get("dit", ""),
                     "quand": time.time()}
        if fiche:
            etat[cle] = fiche
        else:
            etat.pop(cle, None)
        try:
            os.makedirs(DOSSIER_CERT, exist_ok=True)
            provisoire = FICHIER_PREPARATION + ".tmp"
            with open(provisoire, "w", encoding="utf-8") as f:
                json.dump(etat, f, ensure_ascii=False)
            os.replace(provisoire, FICHIER_PREPARATION)
        except OSError:
            pass
        return fiche


def _marquer_dit(cle, cause):
    import json
    with _verrou_preparation:
        etat = _etat_preparation()
        if cle in etat:
            etat[cle]["dit"] = cause
            try:
                with open(FICHIER_PREPARATION, "w", encoding="utf-8") as f:
                    json.dump(etat, f, ensure_ascii=False)
            except OSError:
                pass


_verrou_preparation = threading.Lock()


def preparer_une(appareil=None, delai=15):
    """Prépare UNE télé (None : le Player). Renvoie (réussi, cause en clair, essayée). N'écrit dans le journal que
    quand la cause change, ou quand la préparation se met en pause."""
    cle = appareil or "player"
    nom = appareil or "Player"
    fiche = _etat_preparation().get(cle) or {}
    if int(fiche.get("echecs", 0)) >= ECHECS_AVANT_PAUSE and time.time() - float(fiche.get("quand", 0)) < PAUSE_PREPARATION:
        return False, fiche.get("cause", ""), False             # en pause : silence, la première demande s'y connectera
    try:
        etat_freebox = joignable(appareil)
        if etat_freebox is False:
            raise TimeoutError("injoignable d'après la Freebox")
        ip = adresse(appareil=appareil)
        if not ip:
            cause = "la Freebox ne la voit pas sur le réseau (débranchée, ou nom changé dans tele/teles.json)"
            raise LookupError(cause)
        asyncio.run_coroutine_threadsafe(_connexion(ip), _boucle_fond()).result(timeout=delai)
    except Exception as erreur:
        cause = str(erreur) if isinstance(erreur, LookupError) else (
            "éteinte ou en veille profonde (la Freebox ne la joint pas)" if str(erreur) == "injoignable d'après la Freebox"
            else cause_lisible(erreur))
        fiche = _noter_preparation(cle, False, cause)
        if fiche.get("dit") != cause:
            print(f"Télé (préparation) : {nom} : {cause}.")
            _marquer_dit(cle, cause)
        if fiche["echecs"] == ECHECS_AVANT_PAUSE:
            print(f"Télé (préparation) : {nom} : {ECHECS_AVANT_PAUSE} démarrages de suite sans réussir, je ne la prépare "
                  "plus pendant 24 heures (elle reste pilotable : la première demande s'y connectera).")
        return False, cause, True
    if fiche.get("echecs"):
        print(f"Télé (préparation) : {nom} : de nouveau joignable.")
    _noter_preparation(cle, True)
    return True, "", True


def prechauffer():
    """Au démarrage de Jarvis : se connecter tout de suite, pour que le premier ordre soit rapide
    (le Player, et les autres télés déjà associées) ; chaque télé à part, en même temps (15/12/2026)."""
    if not associe():
        return []
    fils = []
    for appareil in [None] + [x["appareil"] for x in teles() if not x.get("defaut") and x.get("associee")]:
        fil = threading.Thread(target=preparer_une, args=(appareil,), daemon=True,
                               name=f"Télé (préparation) {appareil or 'Player'}")
        fil.start()
        fils.append(fil)
    return fils


async def _envoyer_avec_reprise(ip, actions, faites=None):
    """faites : {"n": nombre d'actions déjà envoyées}. Après une reconnexion, on reprend APRÈS celles-ci (15/12/2026 :
    avant, tout était renvoyé : « monte le son de 5 » pouvait monter de 10, « allume » pouvait rééteindre)."""
    faites = {"n": 0} if faites is None else faites
    try:
        return await _envoyer(await _connexion(ip), actions, faites)
    except Exception as erreur:
        if "InvalidAuth" in type(erreur).__name__:
            raise
        _oublier_connexion(ip)
        return await _envoyer(await _connexion(ip), actions, faites)


async def _envoyer(tele, actions, faites=None):
    """actions : liste de ("touche", code) / ("appli", nom) / ("allumer", bool). Renvoie l'état allumé.
    faites : compteur partagé des actions déjà envoyées (celles-ci ne sont pas renvoyées)."""
    faites = {"n": 0} if faites is None else faites
    if True:
        for genre, valeur in actions[faites["n"]:]:
            if genre == "allumer":
                if bool(tele.is_on) != valeur:
                    tele.send_key_command("KEYCODE_POWER")
                    faites["n"] += 1           # appuyé : jamais rappuyé (sinon la télé se rééteindrait)
                    for _ in range(20):                 # la télé annonce son nouvel état : on l'attend (3 s au plus)
                        await asyncio.sleep(0.15)
                        if bool(tele.is_on) == valeur:
                            break
                    continue
                faites["n"] += 1                 # déjà dans le bon état : rien à envoyer
            elif genre == "touche":
                tele.send_key_command(valeur)
                faites["n"] += 1                 # envoyée : jamais renvoyée, même après une reconnexion
                await asyncio.sleep(0.12)
            elif genre == "appli":
                tele.send_launch_app_command(valeur)
                faites["n"] += 1
        await asyncio.sleep(0.1)
        return tele.is_on


_dernier_etat = {"allumee": None}      # ce que la télé a dit de son état après le dernier ordre
# 16/12/2026 (audit 2.13) : délai d'une commande, et une seule commande à la fois par télé. Avant, quand le délai de
# 20 s était dépassé, Jarvis disait « elle ne répond pas » mais l'envoi continuait en arrière-plan : les touches
# pouvaient arriver plus tard, ou se mélanger avec celles d'une nouvelle demande.
DELAI_TELE_S = 20
_verrous_teles = {}
_verrou_verrous = threading.Lock()


def _verrou_de(appareil):
    with _verrou_verrous:
        return _verrous_teles.setdefault(appareil or "player", threading.Lock())


def _attendre(coro, delai):
    """Lance l'envoi sur la boucle de fond et attend « delai » secondes. Au-delà, l'envoi est ANNULÉ (aucune touche
    ne partira plus) et on attend qu'il soit vraiment arrêté avant de rendre la main."""
    futur = asyncio.run_coroutine_threadsafe(coro, _boucle_fond())
    try:
        return futur.result(timeout=delai)
    except concurrent.futures.TimeoutError:
        futur.cancel()
        try:
            concurrent.futures.wait([futur], timeout=3)
        except Exception:
            pass
        raise TimeoutError(f"pas de réponse en {delai:g} s (envoi arrêté)")


def executer(actions, tele=None):
    """Envoie les touches à la télé (sans « tele » : le Freebox Player). Renvoie (réussi, message d'erreur)."""
    nom = ("la télé " + tele["nom"]) if tele else "la télé"
    appareil = tele["appareil"] if tele else None
    if not associe() or (tele and not tele.get("associee")):
        return False, (f"{nom[0].upper() + nom[1:]} n'est pas encore associée à Jarvis. Dis-moi : associe {nom}, "
                       "puis tape le code qui s'affiche sur l'écran.")
    ip = adresse(appareil=appareil) or adresse(forcer=True, appareil=appareil)
    if not ip:
        if tele:
            return False, f"Je ne trouve pas {nom} sur le réseau. Elle est peut-être éteinte ou débranchée."
        return False, "Je ne trouve pas le Freebox Player sur le réseau. Il est peut-être débranché."
    faites = {"n": 0}                          # partagé par tous les essais de cette demande
    verrou = _verrou_de(appareil)
    if not verrou.acquire(timeout=DELAI_TELE_S + 5):      # une commande précédente à cette télé n'a pas fini
        return False, f"{nom[0].upper() + nom[1:]} est encore occupée par la commande précédente. Redemande-moi dans un instant."
    try:
        return _executer_sur(ip, actions, faites, tele, nom, appareil)
    finally:
        verrou.release()


def _executer_sur(ip, actions, faites, tele, nom, appareil):
    try:
        try:
            etat = _attendre(_envoyer_avec_reprise(ip, actions, faites), DELAI_TELE_S)
        except Exception as premiere:
            # 15/12/2026 : l'adresse gardée (10 minutes) a pu changer (la Freebox en a donné une autre à la télé) :
            # on redemande la bonne adresse et, si elle est différente, on réessaie une fois à la nouvelle
            if "InvalidAuth" in type(premiere).__name__:
                raise
            nouvelle = adresse(forcer=True, appareil=appareil)
            if not nouvelle or nouvelle == ip:
                raise
            print(f"Télé : {tele['nom'] if tele else 'Player'} a changé d'adresse sur le réseau : nouvel essai.")
            _boucle_fond().call_soon_threadsafe(_oublier_connexion, ip)
            ip = nouvelle
            etat = _attendre(_envoyer_avec_reprise(ip, actions, faites), DELAI_TELE_S)
        _dernier_etat["allumee"] = None if etat is None else bool(etat)
        if (_etat_preparation().get(appareil or "player") or {}).get("echecs"):
            _noter_preparation(appareil or "player", True)        # elle répond : la préparation reprend au démarrage
        return True, ""
    except Exception as erreur:
        print("Télé :", type(erreur).__name__, erreur, "-", cause_lisible(erreur))
        if tele:
            _memos.pop(appareil, None)
        else:
            _memo.update(ip=None, quand=0.0)
        _boucle_fond().call_soon_threadsafe(_oublier_connexion, ip)
        if "InvalidAuth" in type(erreur).__name__:
            return False, f"{nom[0].upper() + nom[1:]} ne reconnaît plus Jarvis. Dis-moi : associe {nom}, pour recommencer l'association."
        if tele:
            return False, f"{nom[0].upper() + nom[1:]} ne répond pas. Elle est peut-être éteinte ou débranchée."
        return False, "Le Freebox Player ne répond pas. Il est peut-être en veille profonde ou débranché."


def _nombre(texte, defaut):
    m = re.search(r"\b(\d{1,2})\b", texte)
    if m:
        return int(m.group(1))
    for mot, n in _NOMBRES.items():
        if re.search(r"\b" + mot + r"\b", texte):
            return n
    return defaut


def _chaine(t):
    """Numéro de chaîne demandé, ou None."""
    m = re.search(r"\bcha[îi]ne\s+(?:numéro\s+|n°\s*)?(\d{1,3}|[a-z]+)\b", t)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _NOMBRES.get(m.group(1))
        if n:
            return n
    # (« mets » est souvent entendu « mais » : accepté seulement si la suite est un nom de chaîne connu)
    m = re.search(r"\b(?:mets|met|mais|passe|zappe|change)\b(?:\s+(?:sur|la télé sur|moi))?\s+(.+?)\s*$", t)
    if m:
        nom = re.sub(r"^(?:la|le|l')\s*", "", m.group(1)).strip()
        nom = re.sub(r"\s+(?:sur|à) la (?:télé|tele|tv)$", "", nom)
        if nom in CHAINES:
            return CHAINES[nom]
    # « télé, France 2 », « la télé sur Arte » : le nom de la chaîne juste après « télé »
    m = re.search(r"\b(?:télé|tele|tv)\W+(?:sur\s+)?(?:la\s+|le\s+)?(.+?)\s*$", t)
    if m and m.group(1).strip() in CHAINES:
        return CHAINES[m.group(1).strip()]
    return None


_ASSOCIER = re.compile(r"\b(?:associe|associer|appaire|appairer|jumelle|jumeler|connecte|relie|apparie)\b.{0,25}"
                       r"\b(?:télé|tele|télévision|tv|player|apple)\b")
_CAMERAS = re.compile(r"\b(?:ajoute|ajouter|relie|associe|connecte|configure)\b.{0,15}\bcam[ée]ras?\b")


# 17/12/2026 (2.14, point 2) : changement de source HDMI compris en local (touche « entrée HDMI n » de la télé)
_HDMI_DEMANDE = re.compile(r"\b(?:passe|passer|mets|met|mais|bascule|basculer|change|changer|va|sélectionne|selectionne)\b"
                           r".{0,25}\bhdmi\s*(?:numéro\s*|n°\s*)?(\d|un|une|deux|trois|quatre)\b")
_HDMI_NUM = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4}


def _source_hdmi(t):
    """Numéro de l'entrée HDMI demandée (1 à 4), ou None. Une question (« c'est quoi HDMI ? ») n'en demande pas."""
    m = _HDMI_DEMANDE.search(t)
    if not m or "?" in t:
        return None
    n = int(m.group(1)) if m.group(1).isdigit() else _HDMI_NUM[m.group(1)]
    return n if 1 <= n <= 4 else None


# 17/12/2026 (2.14, point 4) : « on n'entend pas assez la télé », « la télé est trop forte » : une plainte vaut une demande
_PLAINTE_HAUT = re.compile(r"\bn'entend(?:s)?\s+(?:pas|rien)\b|\bentend(?:s)?\s+mal\b|\bpas assez fort\b|"
                           r"\btrop (?:bas|basse|faible|doux|douce)\b")
_PLAINTE_BAS = re.compile(r"\btrop (?:fort|forte|haut|haute|bruyant|bruyante)\b|\btrop de bruit\b")
_AILLEURS = re.compile(r"\bchez\b|\bvoisin|\b(?:à|a) la t[ée]l[ée]\b|\bdans la t[ée]l[ée]\b|\bau (?:film|journal|match)\b")
_LEGER = re.compile(r"\b(?:légèrement|legerement|doucement|un cran)\b")


def _lancer_outil(nom, *arguments):
    """Ouvre un petit outil (association de la télé, de l'Apple TV, des caméras) dans sa propre fenêtre :
    il faut y taper un code, que Jarvis ne voit jamais."""
    import subprocess
    import sys
    dossier = os.path.dirname(os.path.abspath(__file__))
    python = os.path.join(os.path.dirname(sys.executable), "python.exe")
    if not os.path.exists(python):
        python = sys.executable
    subprocess.Popen([python, os.path.join(dossier, nom), *arguments], cwd=dossier,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def commande_associer(t, enfant=False):
    """« associe la télé », « associe l'Apple TV », « ajoute les caméras » : ouvre l'outil d'association."""
    t = t.replace("’", "'").lower()
    arguments = ()
    if _CAMERAS.search(t):
        outil, texte = "jarvis_ajouter_camera.py", ("J'ouvre la fenêtre des caméras. Tape le code de sécurité de chaque "
                                                   "caméra, celui écrit sous la caméra ; je ne le vois jamais.")
    elif _ASSOCIER.search(t):
        if re.search(r"\b(?:apple|appel|apel|polle|pôle|pole)\b", t):
            outil, texte = "jarvis_associer_appletv.py", ("J'ouvre la fenêtre d'association. Un code à quatre chiffres "
                                                         "va s'afficher deux fois sur la télé : tape-le dans la fenêtre.")
        else:
            outil, texte = "jarvis_associer_tele.py", ("J'ouvre la fenêtre d'association. Allume la télé : un code de six "
                                                      "caractères va s'y afficher, tape-le dans la fenêtre.")
            cible = tele_nommee(t)[0]                      # « associe la télé de la chambre » : une autre télé
            if cible:
                arguments = (cible["appareil"],)
                texte = (f"J'ouvre la fenêtre d'association. Allume la télé {cible['nom']} : un code de six "
                         "caractères va s'y afficher, tape-le dans la fenêtre.")
    else:
        return None
    if enfant:
        return "Ça, c'est pour les parents."
    try:
        _lancer_outil(outil, *arguments)
    except Exception as erreur:
        print("Outil d'association :", erreur)
        return "Je n'arrive pas à ouvrir la fenêtre d'association."
    return texte


def commande(t, enfant=False):
    t = t.replace("’", "'").lower().strip(" .!?")
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", t)
    reponse = commande_associer(t, enfant)
    if reponse:
        return reponse
    if re.search(r"\b(?:apple|appel|apel|happy|polle|pôle|pole|appelle)[\s-]*(?:tv|t\.v|tévé|tivi|télé|tele)\b", t):
        return None                                      # l'Apple TV a son propre module (jarvis_appletv)
    cible, t = tele_nommee(t)                            # « … sur la télé de la chambre » : quelle télé ?
    tele = bool(_TELE.search(t))
    actions, reponse = None, None
    if tele and re.search(r"\b(?:allume|allumer|démarre|mets en route)\b", t):
        actions, reponse = [("allumer", True)], "ALLUMER"
    elif tele and re.search(r"\b(?:éteins|eteins|éteindre|coupe la télé|arrête la télé|ferme la télé)\b", t) \
            and not re.search(r"\bson\b", t):
        actions, reponse = [("allumer", False)], "ETEINDRE"
    elif _source_hdmi(t):
        h = _source_hdmi(t)
        actions, reponse = [("touche", f"KEYCODE_TV_INPUT_HDMI_{h}")], f"Je passe la télé sur HDMI {h}. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and not _AILLEURS.search(t) and not re.search(r"\b(?:ne|n')\s*(?:monte|baisse|augmente|diminue)\b", t) and _PLAINTE_HAUT.search(t):
        actions, reponse = [("touche", "KEYCODE_VOLUME_UP")] * 3, "Je monte le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and not _AILLEURS.search(t) and not re.search(r"\b(?:ne|n')\s*(?:monte|baisse|augmente|diminue)\b", t) and _PLAINTE_BAS.search(t):
        actions, reponse = [("touche", "KEYCODE_VOLUME_DOWN")] * 3, "Je baisse le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:coupe|couper|remets|rétablis)\b.*\bson\b|\bmuet\b", t):
        actions, reponse = [("touche", "KEYCODE_VOLUME_MUTE")], "Je coupe le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:monte|augmente|plus fort|hausse)\b", t):
        n = min(_nombre(t, 2 if _LEGER.search(t) else 3), 20)
        actions, reponse = [("touche", "KEYCODE_VOLUME_UP")] * n, "Je monte le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:baisse|diminue|moins fort)\b", t):
        n = min(_nombre(t, 2 if _LEGER.search(t) else 3), 20)
        actions, reponse = [("touche", "KEYCODE_VOLUME_DOWN")] * n, "Je baisse le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif re.search(r"\bcha[îi]ne\s+(?:suivante|d'après)\b", t):
        actions, reponse = [("touche", "KEYCODE_CHANNEL_UP")], "Chaîne suivante. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif re.search(r"\bcha[îi]ne\s+(?:précédente|d'avant)\b", t):
        actions, reponse = [("touche", "KEYCODE_CHANNEL_DOWN")], "Chaîne précédente. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:pause|reprends|reprendre|relance la lecture|play)\b", t):
        actions, reponse = [("touche", "KEYCODE_MEDIA_PLAY_PAUSE")], "Je mets la télé en pause ou je relance la lecture. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:lance|ouvre|mets)\b", t) and any(a in t for a in APPLIS):
        nom = next(a for a in APPLIS if a in t)
        actions, reponse = [("allumer", True), ("appli", APPLIS[nom])], f"Je lance {nom.title()} sur la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    else:
        n = _chaine(t)
        if n and (tele or re.search(r"\bcha[îi]ne\b", t) or re.search(r"\b(?:mets|passe|zappe)\b", t)):
            actions = [("allumer", True)] + [("touche", f"KEYCODE_{c}") for c in str(n)]
            reponse = f"Je mets la chaîne {n}. Je l'ai lancé, mais je ne peux pas le confirmer."
    if not actions:
        return None
    if enfant and actions[0] == ("allumer", True) and len(actions) == 1:
        return "Pour allumer la télé, demande à un parent."
    _dernier_etat["allumee"] = None
    ok, erreur = executer(actions) if cible is None else executer(actions, cible)
    if not ok:
        return erreur
    if reponse in ("ALLUMER", "ETEINDRE"):                 # vérifié : la télé dit elle-même si elle est allumée
        voulu, etat = reponse == "ALLUMER", _dernier_etat["allumee"]
        if etat is None:
            reponse = ("J'allume la télé. " if voulu else "J'éteins la télé. ") + "Je l'ai lancé, mais je ne peux pas le confirmer."
        elif etat == voulu:
            reponse = "C'est fait, la télé est allumée." if voulu else "C'est fait, la télé est éteinte."
        else:
            reponse = ("Échec : j'ai envoyé l'ordre, mais la télé ne s'est pas allumée." if voulu
                       else "Échec : j'ai envoyé l'ordre, mais la télé est toujours allumée.")
    if cible is None:
        return reponse
    if "la télé" in reponse:
        return reponse.replace("la télé", "la télé " + cible["nom"], 1)
    premiere, _, reste = reponse.partition(". ")
    return premiere.rstrip(".") + f", sur la télé {cible['nom']}." + (" " + reste if reste else "")
