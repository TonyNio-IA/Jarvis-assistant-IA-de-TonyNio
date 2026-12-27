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

DOSSIER_CERT = __import__("jarvis_compte").chemin("tele")
CERT = os.path.join(DOSSIER_CERT, "cert.pem")
CLE = os.path.join(DOSSIER_CERT, "key.pem")
_memo = {"ip": None, "quand": 0.0}

# Chaînes dont le numéro est stable sur la Freebox (TNT) ; sinon, dire le numéro
CHAINES = {"tf1": 1, "tf un": 1, "france 2": 2, "france deux": 2, "france 3": 3, "france trois": 3,
           "france 5": 5, "france cinq": 5, "m6": 6, "m 6": 6,
           "aime six": 6, "arte": 7}
# 2.23 (n° 189) : numérotation de la TNT depuis le 6 juin 2025 (portail.free.fr) ; Canal+ est sur la 40 chez Free
_CHAINES_2025 = {"france 4": 4, "france quatre": 4, "canal plus": 40, "canal+": 40, "canal +": 40, "canal": 40, "lcp": 8, "public sénat": 8, "la chaîne parlementaire": 8, "w9": 9, "w 9": 9, "w neuf": 9, "tmc": 10, "tfx": 11,
                 "gulli": 12, "bfm tv": 13, "bfmtv": 13, "bfm": 13, "cnews": 14, "c news": 14, "lci": 15, "franceinfo": 16, "france info": 16, "cstar": 17, "c star": 17, "t18": 18, "t 18": 18, "novo19": 19,
                 "novo 19": 19, "tf1 séries films": 20, "tf1 séries": 20, "l'équipe": 21, "équipe": 21, "chaîne l'équipe": 21, "6ter": 22, "six ter": 22, "rmc story": 23, "rmc découverte": 24, "rmc life": 25}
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


_MARQUE_TV = re.compile(r"\b(?:sony|bravia|samsung|lg|philips|tcl|hisense|panasonic|xiaomi|toshiba|sharp|thomson|haier|grundig|jvc|schaub(?: lorenz)?)\b")


def _choix_tele(t):
    """Résout ensemble les précisions explicites. Une cible inconnue ne commande jamais le Player."""
    simple = _sans_accents(t)
    liste = teles()
    trouves = {}
    for i, tele in enumerate(liste):
        for mot in tele.get("mots") or []:
            if not isinstance(mot, str) or not mot.strip():
                continue
            motif = r"\b" + re.escape(_sans_accents(mot.strip())) + r"\b"
            for m in re.finditer(motif, simple):
                trouves.setdefault(m.span(), set()).add(i)
    # « chambre de Paul » prime sur « chambre » quel que soit l'ordre du fichier.
    plages = [ab for ab in trouves if not any(a <= ab[0] and b >= ab[1] and (a, b) != ab for a, b in trouves)]
    possibles = set.intersection(*(trouves[ab] for ab in plages)) if plages else set()
    if plages and len(possibles) != 1:
        return None, t, "Plusieurs téléviseurs correspondent à ta demande. Quelle télé veux-tu utiliser ?"
    reste = t
    for a, b in sorted(plages, reverse=True):
        prefixe = re.sub(r"\s*\b(?:(?:de|dans|à|a) (?:la |le |l')?|du |d')$", "", reste[:a])
        reste = prefixe + reste[b:]
    reste = " ".join(reste.split())
    net = _sans_accents(reste)
    if _TELE.search(net) and _MARQUE_TV.search(net):
        return None, t, "Je n'ai pas identifié cette télévision. Vérifie son nom dans les associations."
    tele = liste[next(iter(possibles))] if possibles else None
    return (None if tele and tele.get("defaut") else tele), reste, None


def tele_nommee(t):
    """Ancienne interface à deux valeurs pour l'affichage."""
    return _choix_tele(t)[:2]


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
    """IP de la télé : d'après la Freebox, sinon d'après ce que la télé annonce elle-même sur le réseau (2.23, n° 190)."""
    try:
        ip = _adresse_freebox(forcer, appareil)
    except Exception as erreur:
        print("Télé (Freebox) :", type(erreur).__name__)
        ip = None
    if ip:
        return ip
    import jarvis_tele_reseau
    return jarvis_tele_reseau.adresse(appareil, forcer)


def _adresse_freebox(forcer=False, appareil=None):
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


async def _volume_precis(tele, cible, pourcent, suivi):
    """Jamais de rafale à l'aveugle. Un seul pas à la fois, état confirmé avant le suivant."""
    suivi["reponse"] = "La télé ne confirme pas son volume. Je m'arrête là."
    for _ in range(6):
        info = getattr(tele, "volume_info", None)
        if info:
            break
        await asyncio.sleep(.1)
    if not info or not tele.is_on:
        return
    maximum = info.get("max")
    actuel = info.get("level")
    if type(maximum) is not int or maximum <= 0 or type(actuel) is not int or not 0 <= actuel <= maximum:
        return
    if info.get("muted"):
        suivi["reponse"] = "La télé est en sourdine. Je n'ai pas réactivé le son."
        return
    but = int(maximum * cible / 100 + .5) if pourcent else cible
    if not 0 <= but <= maximum:
        suivi["reponse"] = f"Le volume de la télé va de 0 à {maximum}."
        return
    if abs(but-actuel) > 20:
        suivi["reponse"] = "Ce réglage demanderait plus de vingt crans. Je garde le volume actuel."
        return
    while actuel != but:
        pas = 1 if but > actuel else -1
        tele.send_key_command("KEYCODE_VOLUME_UP" if pas > 0 else "KEYCODE_VOLUME_DOWN")
        for _ in range(12):
            await asyncio.sleep(.05)
            info = getattr(tele, "volume_info", None) or {}
            if not tele.is_on or info.get("muted") or info.get("max") != maximum:
                return
            if info.get("level") != actuel:
                break
        if info.get("level") != actuel + pas:
            return
        actuel += pas
    suivi["reponse"] = f"Volume de la télé confirmé à {actuel} sur {maximum}."


# 2.17 (objectif 13) : ce que la télé dit de son volume avant et après un ordre de son. Les touches envoyées ne changent
# pas ; on lit seulement, pour dire « passé de 12 à 15 » au lieu de « je ne peux pas le confirmer » quand elle le dit.
_dernier_son = {"avant": None, "apres": None, "deja": False}


class _Sourdine(str):
    """La touche sourdine, avec l'état voulu (True : son coupé). Elle bascule : si la télé dit qu'elle est déjà dans
    cet état, la touche n'est pas envoyée (sinon « coupe le son » dit deux fois le remettait)."""
    voulu = None


def _son(tele):
    """(niveau, maximum, sourdine) annoncés par la télé, ou None si elle ne les donne pas proprement."""
    info = getattr(tele, "volume_info", None)
    if not isinstance(info, dict):
        return None
    niveau, maximum = info.get("level"), info.get("max")
    if type(niveau) is not int or type(maximum) is not int or maximum <= 0 or not 0 <= niveau <= maximum:
        return None
    return niveau, maximum, bool(info.get("muted"))


async def _envoyer(tele, actions, faites=None):
    """actions : liste de ("touche", code) / ("appli", nom) / ("allumer", bool). Renvoie l'état allumé.
    faites : compteur partagé des actions déjà envoyées (celles-ci ne sont pas renvoyées)."""
    faites = {"n": 0} if faites is None else faites
    touches_son = [v for g, v in actions if g == "touche" and "VOLUME" in v]
    son_avant = None
    if touches_son and faites["n"] == 0:                 # après une reconnexion, l'état de départ n'est plus connu
        for _ in range(6):
            son_avant = _son(tele)
            if son_avant is not None:
                break
            await asyncio.sleep(0.05)
    if True:
        for genre, valeur in actions[faites["n"]:]:
            if genre == "volume_precis":
                faites["n"] += 1  # aucune répétition d'une touche après coupure
                await _volume_precis(tele, **valeur)
                continue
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
                voulu = getattr(valeur, "voulu", None)
                if voulu is not None and son_avant is not None and son_avant[2] == voulu:
                    faites["n"] += 1             # déjà dans l'état voulu : la touche l'inverserait
                    _dernier_son["deja"] = True
                    continue
                tele.send_key_command(valeur)
                faites["n"] += 1                 # envoyée : jamais renvoyée, même après une reconnexion
                await asyncio.sleep(0.12)
            elif genre == "appli":
                tele.send_launch_app_command(valeur)
                faites["n"] += 1
        await asyncio.sleep(0.1)
        if touches_son:
            apres = _son(tele)
            if son_avant is not None and not _dernier_son["deja"]:
                voulu = getattr(touches_son[0], "voulu", None)
                pas = sum(1 if v == "KEYCODE_VOLUME_UP" else -1 if v == "KEYCODE_VOLUME_DOWN" else 0 for v in touches_son)
                but = max(0, min(son_avant[1], son_avant[0] + pas))
                for _ in range(16):                     # la télé annonce son nouveau niveau : 0,8 s au plus
                    apres = _son(tele)
                    if apres is not None and (apres[2] == voulu if voulu is not None else apres[0] == but):
                        break
                    await asyncio.sleep(0.05)
            _dernier_son.update(avant=son_avant, apres=apres)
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
        return False, ("Je ne trouve pas la télé sur le réseau. Elle est peut-être éteinte, débranchée, ou sur un autre réseau que ce PC.")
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


def _dire_volume(sens, defaut):
    """La phrase après « monte » (sens 1) ou « baisse » (-1) : le niveau lu si la télé l'a donné avant et après."""
    avant, apres = _dernier_son["avant"], _dernier_son["apres"]
    if not avant or not apres or avant[1] != apres[1] or apres[2]:
        return defaut
    if (apres[0] - avant[0]) * sens > 0:
        return f"Le son de la télé est passé de {avant[0]} à {apres[0]} sur {apres[1]}."
    if avant[0] == (avant[1] if sens > 0 else 0):
        return "Le son de la télé est déjà au " + ("maximum." if sens > 0 else "minimum.")
    return "J'ai envoyé l'ordre, mais la télé n'indique aucun changement de volume."


def _dire_sourdine(voulu):
    avant, apres = _dernier_son["avant"], _dernier_son["apres"]
    if _dernier_son["deja"]:
        return "Le son de la télé est déjà " + ("coupé" if voulu else "actif") + ". Je n'ai rien changé."
    if not avant or not apres:
        return ("Je coupe le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer." if voulu else
                "J'ai appuyé sur la touche sourdine de la télé. Je ne peux pas confirmer que le son est remis.")
    if apres[2] == voulu:
        return "Le son de la télé est coupé." if voulu else "Le son de la télé est remis."
    return "J'ai envoyé l'ordre, mais la télé n'indique pas que le son est " + ("coupé." if voulu else "remis.")


_ETAT_TELE = re.compile(r"^(?:(?:est-ce que |est ce que |dis-moi si |dis moi si |tu sais si |sais-tu si |regarde si |vérifie si )"
                        r"(?:la |ma )(?:télé|tele|télévision|television|tv) (?:est|reste)|(?:la |ma )(?:télé|tele|télévision|television|tv) (?:est|reste)[- ]elle)"
                        r"(?: bien| encore| toujours)? (?:allumée?|allumee?|éteinte?|eteinte?|en marche|en veille)$")
_SANS_FREEBOX = re.compile(r"\b(?:télé|tele|télévision|television|téléviseur|televiseur|tv|téloche)\b")
_RANG_CHAINE = re.compile(r"^(?:mets?|passe|zappe)(?:[- ]moi)?(?: sur)? la (\d{1,3}|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze)"
                          r"(?: (?:sur|à) la (?:télé|tele|tv))?$")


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
        if nom in _CHAINES_2025:                 # sans le mot « télé », seulement si une télé est associée (sinon : le site, la radio)
            try:
                if re.search(r"(?:la|ma) (?:télé|tele|télévision|television|tv)", t) or associe():
                    return _CHAINES_2025[nom]
            except Exception:
                pass
    # « télé, France 2 », « la télé sur Arte » : le nom de la chaîne juste après « télé »
    m = re.search(r"\b(?:télé|tele|tv)\W+(?:sur\s+)?(?:la\s+|le\s+)?(.+?)\s*$", t)
    if m and m.group(1).strip() in CHAINES:
        return CHAINES[m.group(1).strip()]
    if m and m.group(1).strip() in _CHAINES_2025:
        return _CHAINES_2025[m.group(1).strip()]
    m = _RANG_CHAINE.match(t)                  # 2.17 : « mets la 6 », « mets la une » : seulement si une télé est associée
    if m:
        try:
            if associe():
                return int(m.group(1)) if m.group(1).isdigit() else _NOMBRES.get(m.group(1))
        except Exception:
            pass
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


_accord_diagnostic = None


def revoquer_diagnostic():
    global _accord_diagnostic
    ancien, _accord_diagnostic = _accord_diagnostic, None
    if ancien is not None:
        try:
            ancien.close()
        except OSError:
            pass


def _autoriser_diagnostic(env):
    # Fichier vide supprimé à la fermeture ou au changement de personne.
    import tempfile
    global _accord_diagnostic
    if _accord_diagnostic is None:
        _accord_diagnostic = tempfile.NamedTemporaryFile(prefix="jarvis-accord-")
    env["JARVIS_DIAGNOSTIC_SESSION"] = _accord_diagnostic.name
    env["JARVIS_DIAGNOSTIC_ACCORD"] = "complet"


def _lancer_outil(nom, *arguments):
    """Ouvre un petit outil (association de la télé, de l'Apple TV, des caméras) dans sa propre fenêtre :
    il faut y taper un code, que Jarvis ne voit jamais."""
    import subprocess
    import sys
    dossier = os.path.dirname(os.path.abspath(__file__))
    python = os.path.join(os.path.dirname(sys.executable), "python.exe")
    if not os.path.exists(python):
        python = sys.executable
    env = os.environ.copy()
    env.pop("JARVIS_DIAGNOSTIC_ACCORD", None)
    env.pop("JARVIS_DIAGNOSTIC_SESSION", None)
    if nom in ("jarvis_associer_appletv.py", "jarvis_associer_tele.py"):
        try:
            rapports = sys.modules.get("jarvis_rapports")
            if rapports and rapports._diagnostic_complet():
                _autoriser_diagnostic(env)
        except Exception:
            pass  # Une erreur de diagnostic ne bloque pas l’association.
    subprocess.Popen([python, os.path.join(dossier, nom), *arguments], cwd=dossier, env=env,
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
            cible, _, doute = _choix_tele(t)
            if doute:
                return "Ça, c'est pour les parents." if enfant else doute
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


_extinction = {"minuteur": None, "quand": 0.0}


def _plus_tard(t, cible, enfant):
    """« éteins la télé dans une heure », « annule l'extinction de la télé », et ce que Jarvis ne sait pas faire sur la télé."""
    m = re.fullmatch(r"(?:éteins|eteins|coupe|arrête|arrete) (?:la |ma )(?:télé|tele|télévision|television|tv) dans (.+)|dans (.+?),? (?:éteins|eteins|coupe|arrête|arrete) (?:la |ma )(?:télé|tele|télévision|television|tv)", t)
    if m:
        import jarvis_quand
        try:
            duree = int(jarvis_quand.duree(_sans_accents(m.group(1) or m.group(2))) or 0)
        except Exception:
            duree = 0
        if not 30 <= duree <= 6 * 3600:
            return "Dis-moi dans combien de temps, six heures au plus : par exemple « éteins la télé dans une heure »."
        if not associe():
            return "Aucune télé n'est associée à Jarvis. Dis d'abord : associe la télé."
        if _extinction["minuteur"]:
            _extinction["minuteur"].cancel()

        def eteindre():
            _extinction["minuteur"] = None
            ok, erreur = executer([("allumer", False)]) if cible is None else executer([("allumer", False)], cible)
            print("Extinction programmée de la télé :", "faite" if ok else erreur)
        minuteur = threading.Timer(duree, eteindre)
        minuteur.daemon = True
        minuteur.start()
        _extinction.update(minuteur=minuteur, quand=time.time() + duree)
        heure = time.localtime(time.time() + duree)
        return f"D'accord, j'éteindrai la télé à {heure.tm_hour} heure{'s' if heure.tm_hour > 1 else ''}{' ' + str(heure.tm_min) if heure.tm_min else ''}, si le PC reste allumé. Pour changer d'avis : annule l'extinction de la télé."
    if re.search(r"\b(?:annule|n'éteins (?:pas|plus)|laisse)\b.*\b(?:extinction de la (?:télé|tele|tv)|la (?:télé|tele|tv)(?: allumée)?)$", t):
        if _extinction["minuteur"]:
            _extinction["minuteur"].cancel()
            _extinction["minuteur"] = None
            return "D'accord, la télé ne s'éteindra pas toute seule."
        return "Aucune extinction de la télé n'était prévue." if "extinction" in t else None
    if re.search(r"\bsous[- ]titres?\b", t):
        return "Je ne sais pas régler les sous-titres de la télé. Sur sa télécommande : pendant le programme, appuie sur OK ou sur la touche des options, puis « Sous-titres »."
    if re.fullmatch(r"(?:mets|passe|affiche) (?:la |ma )?(?:console|ps5|xbox|switch|playstation|lecteur dvd|ordinateur|pc) (?:sur|à) la (?:télé|tele|tv)", t):
        return "Sur quelle prise de la télé est-elle branchée ? Dis par exemple : mets la télé sur HDMI 1."
    if re.fullmatch(r"(?:appuie sur |fais |touche |valide )?(?:ok|valider|entrée)?(?: (?:sur|de|avec) la (?:télé|tele|tv))", t) and re.search(r"\bok\b|valid", t):
        ok, erreur = executer([("touche", "KEYCODE_DPAD_CENTER")]) if cible is None else executer([("touche", "KEYCODE_DPAD_CENTER")], cible)
        return "OK envoyé à la télé." if ok else erreur
    return None


def commande(t, enfant=False):
    t = t.replace("’", "'").lower().strip(" .!?")
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", t)
    reponse = commande_associer(t, enfant)
    if reponse:
        return reponse
    if re.search(r"\b(?:apple|appel|apel|happy|polle|pôle|pole|appelle)[\s-]*(?:tv|t\.v|tévé|tivi|télé|tele)\b", t):
        return None                                      # l'Apple TV a son propre module (jarvis_appletv)
    # 2.17 (objectif 13) : « quelle télé est associée », « est-ce que la télé est associée » partaient à l'IA
    if re.search(r"\b(?:télés?|teles?|télévisions?|televisions?|tv|téléviseurs?|televiseurs?)\b.{0,25}\b(?:associ|appair|jumel|configur)\w*", t) \
            and re.search(r"\b(?:quelles?|est-ce que|est ce que|combien|y a-t-il|il y a)\b|\bsont[- ]elles\b|\best[- ]elle\b", t):
        if enfant:
            return "Seul un adulte peut consulter les associations de la télé."
        noms = [str(x["nom"]) for x in teles()]
        if not associe():
            return "Aucune télé n'est associée à Jarvis pour l'instant. Pour en associer une, dis-moi : associe la télé."
        return ("Une association de télé est enregistrée" + (" ; télés décrites : " + ", ".join(noms) if noms else "")
                + ". Je n'ai pas vérifié si elle répond en ce moment.")
    cible, t, doute = _choix_tele(t)
    if doute and _TELE.search(t):
        return doute
    tele = bool(_TELE.search(t))
    dit = _plus_tard(t, cible, enfant) if tele else None      # 2.23 (n° 191)
    if dit:
        return dit
    # 2.17 : « éteins la télé dans dix minutes » passait pour une pièce inconnue ; rien n'est programmé, on le dit
    if tele and re.search(r"\b(?:dans|d'ici) (?:\d+|une?|deux|trois|quatre|cinq|six|dix|quinze|vingt|trente|quelques|un quart d') ?"
                          r"(?:minutes?|heures?|secondes?|min|h)\b|\btout à l'heure\b|\bplus tard\b", t) \
            and re.search(r"\b(?:allume|éteins|eteins|coupe|arrête|arrete|mets|lance|ferme)\b", t):
        return "Je ne sais pas programmer la télé à l'avance. Je n'ai rien changé."
    # Ne pas utiliser la TV par défaut quand une pièce inconnue est explicitement demandée.
    if tele and re.search(r"\b(?:télé|tele|télévision|television|tv|téléviseur|televiseur) (?:du |de la |dans |de l')", t):
        return "Je n'ai pas identifié cette télévision. Vérifie le nom de la pièce dans les associations."
    # Seul le retour de niveau de la TV permet de régler une valeur absolue.
    if tele and re.search(r"\b(?:son|volume)\b", t):
        if re.search(r"\b(?:pc|ordinateur|ordi)\b", t):
            return "Quel appareil veux-tu régler, le PC ou la télévision ? Je n'ai changé aucun volume."
        if re.search(r"\b(?:pas|jamais|sans|comment|pourquoi)\b", t):
            return "Je n'ai pas modifié le son de la télévision."
        niveau = re.search(r"\b(?:[àa]|sur|au niveau)\s+(?!la |ma |le |mon |cette |une |l'|un volume )(.+)$", t)
        if niveau:
            if not re.search(r"\b(?:met|mets|mettre|mettes|remets|règle|regle|régler|regler|passe|monte|baisse|augmente|diminue|fixe|volume à|son à)\b", t) or re.search(r"\b(?:était|déjà|hier|pensais|demandé|si|est à|savais|dois-je)\b", t):
                return "Je n'ai pas changé le volume de la télévision."
            import jarvis_commandes_base as base
            brut = re.sub(r"\s*(?:%|pour\s*cent|s'il te pla[iî]t|stp)\s*$", "", niveau[1]).strip()
            valeur = base._nombre(brut)
            if (valeur is None or (not brut.isdigit() and any(mot not in base._VALEURS and mot != "et" for mot in base._mots(brut))) or not re.fullmatch(r"\d{1,3}|[a-zéèûî -]+", brut)
                    or re.search(r"\b(?:ou|puis|non|moins|virgule|finalement|plutôt)\b", brut)
                    or not 0 <= valeur <= 100):
                return "Quel niveau veux-tu pour la télé ?"
            suivi = {"reponse": "Le réglage du son de la télé n'est pas confirmé."}
            demande = dict(cible=valeur, pourcent=bool(re.search(r"%|pour\s*cent", t)), suivi=suivi)
            ok, erreur = executer([("volume_precis", demande)], cible)
            return suivi["reponse"] if ok else erreur
    # 2.17 (objectif 13) : l'état de la télé se lit sans rien envoyer ; ce que Jarvis ne sait pas faire est dit
    if _ETAT_TELE.match(t):
        _dernier_etat["allumee"] = None
        ok, erreur = executer([]) if cible is None else executer([], cible)
        nom = "la télé" + (" " + cible["nom"] if cible else "")
        if not ok:
            return erreur
        if _dernier_etat["allumee"] is None:
            return f"Je n'arrive pas à lire l'état de {nom}."
        return f"D'après elle, {nom} est " + ("allumée." if _dernier_etat["allumee"] else "éteinte ou en veille.")
    if _SANS_FREEBOX.search(t) and re.match(r"(?:tu peux |peux-tu )?(?:red[ée]marre[rz]?|r[ée]initialise[rz]?|reboote[rz]?) (?:la |ma )(?:télé|tele|télévision|television|tv)$", t):
        return "Je ne sais pas redémarrer la télé. Je n'ai rien changé."
    actions, reponse = None, None
    if tele and re.search(r"\b(?:allume|allumer|démarre|mets en route)\b", t):
        actions, reponse = [("allumer", True)], "ALLUMER"
    elif tele and re.search(r"\b(?:éteins|eteins|éteindre|coupe la télé|arrête la télé|ferme la télé)\b|\bmets? .{0,25}\ben veille\b", t) \
            and not re.search(r"\bson\b", t):
        actions, reponse = [("allumer", False)], "ETEINDRE"
    elif _source_hdmi(t):
        h = _source_hdmi(t)
        actions, reponse = [("touche", f"KEYCODE_TV_INPUT_HDMI_{h}")], f"Je passe la télé sur HDMI {h}. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and not _AILLEURS.search(t) and not re.search(r"\b(?:ne|n')\s*(?:monte|baisse|augmente|diminue)\b", t) and _PLAINTE_HAUT.search(t):
        actions, reponse = [("touche", "KEYCODE_VOLUME_UP")] * 3, "Je monte le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and not _AILLEURS.search(t) and not re.search(r"\b(?:ne|n')\s*(?:monte|baisse|augmente|diminue)\b", t) and _PLAINTE_BAS.search(t):
        actions, reponse = [("touche", "KEYCODE_VOLUME_DOWN")] * 3, "Je baisse le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:coupe|couper|remets|rétablis|réactive)\b.*\bson\b|\bmuet\b|\bsourdine\b", t):
        touche = _Sourdine("KEYCODE_VOLUME_MUTE")
        touche.voulu = not re.search(r"\b(?:remets|rétablis|réactive|enlève|enleve|retire|désactive|desactive|arrête|arrete)\b", t)
        actions, reponse = [("touche", touche)], "SOURDINE"
    elif tele and re.search(r"\b(?:monte|augmente|plus fort|hausse)\b", t):
        n = min(_nombre(t, 2 if _LEGER.search(t) else 3), 20)
        actions, reponse = [("touche", "KEYCODE_VOLUME_UP")] * n, "Je monte le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:baisse|diminue|moins fort)\b", t):
        n = min(_nombre(t, 2 if _LEGER.search(t) else 3), 20)
        actions, reponse = [("touche", "KEYCODE_VOLUME_DOWN")] * n, "Je baisse le son de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif re.fullmatch(r"(?:(?:tu peux |peux-tu )?change[rz]? de cha[îi]ne|zappe[rz]?)(?: (?:sur |de |à )?la (?:télé|tele|tv))?", t) and not _chaine(t):
        actions, reponse = [("touche", "KEYCODE_CHANNEL_UP")], "Chaîne suivante. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.search(r"\b(?:menu|accueil)\b", t) and re.match(r"(?:reviens|retourne|va|affiche|ouvre|mets)\b", t) \
            and not re.search(r"\b(?:paramètres|parametres|réglages|reglages)\b", t):
        actions, reponse = [("touche", "KEYCODE_HOME")], "J'affiche l'accueil de la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
    elif tele and re.fullmatch(r"(?:(?:fais|appuie sur) )?retour(?: en arrière)? (?:sur|de) la (?:télé|tele|tv)|(?:reviens|retourne) en arrière sur la (?:télé|tele|tv)", t):
        actions, reponse = [("touche", "KEYCODE_BACK")], "Retour en arrière sur la télé. Je l'ai lancé, mais je ne peux pas le confirmer."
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
            reponse = f"Chaîne {n} demandée à la télé."
    if not actions:
        return None
    if enfant and actions[0] == ("allumer", True) and len(actions) == 1:
        return "Pour allumer la télé, demande à un parent."
    _dernier_etat["allumee"] = None
    _dernier_son.update(avant=None, apres=None, deja=False)
    ok, erreur = executer(actions) if cible is None else executer(actions, cible)
    if not ok:
        return erreur
    if reponse == "SOURDINE":
        reponse = _dire_sourdine(actions[0][1].voulu)
    elif actions[0][1] in ("KEYCODE_VOLUME_UP", "KEYCODE_VOLUME_DOWN"):
        reponse = _dire_volume(1 if actions[0][1] == "KEYCODE_VOLUME_UP" else -1, reponse)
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
