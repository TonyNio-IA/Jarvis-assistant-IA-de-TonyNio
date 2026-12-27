"""
JARVIS - l'Apple TV, comme l'app Télécommande de l'iPhone.

  « Jarvis, allume l'Apple TV », « éteins l'Apple TV »
  « mets l'Apple TV en pause », « reprends l'Apple TV »
  « monte le son de l'Apple TV », « baisse le son de l'Apple TV »
  « qu'est-ce qui passe sur l'Apple TV ? »
  « lance Netflix sur l'Apple TV » (n'importe quelle app installée sur l'Apple TV)

Association une seule fois : « Jarvis, associe l'Apple TV » ouvre jarvis_associer_appletv.py (codes à 4 chiffres affichés sur la télé). Les clés
d'association sont rangées dans le Gestionnaire d'identification de Windows (« Jarvis-AppleTV-Companion »
et « Jarvis-AppleTV-AirPlay »), jamais dans un fichier ni sur GitHub. Module pyatv (licence MIT).
"""

import asyncio
import concurrent.futures
import difflib
import re
import threading
import time
import unicodedata

CIBLES = {"Companion": "Jarvis-AppleTV-Companion", "AirPlay": "Jarvis-AppleTV-AirPlay"}
_memo = {"ip": None, "quand": 0.0}
_APPLE_TV = re.compile(r"\b(?:apple|appel|apel|happy|apple's|polle|pôle|pole|appelle)[\s-]*"
                       r"(?:tv|t\.v\.?|tévé|tivi|télé|tele|t v)\b")


def adresse(forcer=False):
    """IP de l'Apple TV d'après la Freebox (gardée 10 minutes), ou None."""
    if _memo["ip"] and not forcer and time.time() - _memo["quand"] < 600:
        return _memo["ip"]
    import jarvis_freebox
    for h in jarvis_freebox._lire("lan/browser/pub/") or []:
        texte = ((h.get("vendor_name") or "") + " " + (h.get("primary_name") or "")).lower()
        if "apple" in texte and re.search(r"\btv\b|apple-tv|appletv", texte):
            ips = [c["addr"] for c in (h.get("l3connectivities") or []) if c.get("af") == "ipv4" and c.get("active")]
            if ips:
                _memo.update(ip=ips[0], quand=time.time())
                return ips[0]
    return None


def _cles():
    import jarvis_mails
    cles = {}
    for protocole, cible in CIBLES.items():
        ident = jarvis_mails.identifiants(cible)
        if ident and ident[1]:
            cles[protocole] = ident[1]
    return cles


def associe():
    return "Companion" in _cles()


def _sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


async def _connecter(ip):
    import pyatv
    from pyatv.const import Protocol
    loop = asyncio.get_running_loop()
    trouves = await pyatv.scan(loop, hosts=[ip], timeout=5)
    if not trouves:
        raise ConnectionError("Apple TV introuvable")
    conf = trouves[0]
    for protocole, cle in _cles().items():
        conf.set_credentials(getattr(Protocol, protocole), cle)
    return await pyatv.connect(conf, loop)


# ---------- Connexion gardée ouverte (plus rapide : pas de recherche ni de poignée de main à chaque ordre) ----------

_boucle = None
_lien = {"atv": None, "ip": None}
_applis = {"quand": 0.0, "liste": None}


def _boucle_fond():
    """Une boucle asyncio qui tourne en permanence dans un fil à part, pour garder la connexion."""
    global _boucle
    if _boucle is None:
        _boucle = asyncio.new_event_loop()
        threading.Thread(target=_boucle.run_forever, daemon=True, name="Apple TV").start()
    return _boucle


def _oublier_connexion():
    atv = _lien["atv"]
    _lien.update(atv=None, ip=None)
    if atv is not None:
        try:
            atv.close()
        except Exception:
            pass


async def _connexion(ip):
    if _lien["atv"] is not None and _lien["ip"] == ip:
        return _lien["atv"]
    _oublier_connexion()
    from pyatv.interface import DeviceListener

    class _Ecoute(DeviceListener):
        def connection_lost(self, exception):
            _lien.update(atv=None, ip=None)

        def connection_closed(self):
            _lien.update(atv=None, ip=None)

    atv = await _connecter(ip)
    atv.listener = _Ecoute()
    _lien.update(atv=atv, ip=ip)
    return atv


class VolumeIncomplet(Exception):
    """2.24 : une partie seulement des crans est partie ou confirmée. Le message est la phrase à dire."""


def _definitive(erreur):
    return any(m in type(erreur).__name__ for m in ("Auth", "Pairing", "NotSupported"))


def _pas_parti(erreur, atv):
    """Vrai seulement si le cran n'est sûrement pas parti : la liaison était déjà fermée avant l'envoi. Une coupure PENDANT
    l'envoi est signalée par pyatv et vide _lien : la touche a pu être enfoncée, le résultat est donc inconnu."""
    noms = {type(erreur).__name__, type(erreur.__cause__).__name__}
    return "BlockedStateError" in noms or "InvalidStateError" in noms and _lien["atv"] is atv


_volume = {"tentes": 0}                              # crans tentés par la commande en cours (une seule à la fois)


def _niveau_lisible(atv):
    """Le succès de la touche seule ne prouve pas une variation du son (TV, ampli ou HDMI)."""
    try:
        fonctions = getattr(atv, "features", None)
        if fonctions is not None:
            from pyatv.const import FeatureName, FeatureState
            if fonctions.get_feature(FeatureName.Volume).state != FeatureState.Available:
                return None
        valeur = atv.audio.volume
        if type(valeur) in (float, int) and 0 <= valeur <= 100:
            return valeur
    except Exception:
        # Certaines configurations autorisent uniquement les touches relatives.
        pass
    return None


async def _crans(ip, geste, voulus):
    """2.24 : les crans de volume, comptés un par un. Échec certain avant l'envoi : le cran est repris, après une reconnexion au
    plus. Résultat inconnu (accusé perdu, coupure pendant l'envoi) : le cran compte comme envoyé, il n'est JAMAIS renvoyé, et
    la réponse le dit."""
    envoyes = confirmes = muets = 0                  # muets : crans de suite partis sans que le nouveau volume soit annoncé
    reprise, erreur = False, None
    fin = time.monotonic() + DELAI_APPLETV_S - 7     # s'arrêter et le dire, plutôt qu'être coupé par le délai général
    while envoyes < voulus and (not envoyes or time.monotonic() < fin):
        gardee = not envoyes and _lien["atv"] is not None and _lien["ip"] == ip
        atv = None
        try:
            atv = await _connexion(ip)
            avant = _niveau_lisible(atv)
            _volume["tentes"] += 1
            await getattr(atv.audio, geste)()
            envoyes, muets = envoyes + 1, 0
            apres = _niveau_lisible(atv)
            if avant is not None and apres is not None and (apres > avant if geste == "volume_up" else apres < avant):
                confirmes += 1
            continue
        except Exception as e:
            erreur = e
        if _definitive(erreur):
            raise erreur
        if atv is not None and _pas_parti(erreur, atv):
            _volume["tentes"] -= 1
        elif atv is not None:
            envoyes += 1
            if isinstance(erreur, TimeoutError):     # volume déjà au bout, télé qui ne l'annonce pas, ou liaison morte
                muets += 1
                if muets > 1:
                    break
                if not gardee:
                    continue
        _oublier_connexion()
        if reprise:
            break
        reprise = True
    if not envoyes:
        raise erreur                                 # échec certain : aucun cran n'est parti
    s, doutes = "s" if envoyes > 1 else "", envoyes - confirmes
    if envoyes < voulus:
        raise VolumeIncomplet(f"J'ai envoyé {envoyes} cran{s} de volume sur {voulus}, puis l'Apple TV n'a plus répondu à temps. "
                              + (f"Le résultat n'est pas confirmé pour {doutes} d'entre eux. " if confirmes and doutes else
                                 "" if confirmes else "Le changement n'est pas confirmé. ") + "Je n'ai pas envoyé le reste.")
    if not confirmes:
        raise VolumeIncomplet(f"J'ai envoyé {envoyes} cran{s} de volume, mais l'Apple TV n'a pas confirmé le changement. "
                              + ("Je ne les ai pas renvoyés." if s else "Je ne l'ai pas renvoyé."))
    if doutes:
        raise VolumeIncomplet(("Je monte le son" if geste == "volume_up" else "Je baisse le son")
                              + (f", mais un cran sur {voulus} n'est pas confirmé. Je ne l'ai pas renvoyé." if doutes == 1 else
                                 f", mais {doutes} crans sur {voulus} ne sont pas confirmés. Je ne les ai pas renvoyés."))
    return True


async def _agir_avec_reprise(ip, action, valeur=None):
    """Avec la connexion gardée ; si elle était tombée sans qu'on le sache, on se reconnecte une fois."""
    if action in ("plus", "moins"):                  # le seul ordre qui s'additionne : jamais rejoué en entier
        return await _crans(ip, "volume_up" if action == "plus" else "volume_down", valeur or 2)
    try:
        return await _agir(await _connexion(ip), action, valeur)
    except Exception as erreur:
        if _definitive(erreur):
            raise
        _oublier_connexion()
        return await _agir(await _connexion(ip), action, valeur)


def prechauffer():
    """Au démarrage de Jarvis : se connecter tout de suite, pour que le premier ordre soit rapide."""
    if not associe():
        return
    def connecter():
        try:
            ip = adresse()
            if ip:
                asyncio.run_coroutine_threadsafe(_connexion(ip), _boucle_fond()).result(timeout=20)
        except Exception as erreur:
            print("Apple TV (préparation) :", type(erreur).__name__, erreur)
    threading.Thread(target=connecter, daemon=True).start()


async def _agir(atv, action, valeur=None):
    if True:
        if action == "allumer":
            await atv.power.turn_on()
        elif action == "eteindre":
            await atv.power.turn_off()
        elif action == "pause":
            await atv.remote_control.pause()
        elif action == "lecture":
            await atv.remote_control.play()
        elif action == "menu":
            await atv.remote_control.home()
        elif action == "quoi":
            try:
                appli = atv.metadata.app
                nom_appli = appli.name if appli else ""
            except Exception:
                nom_appli = ""
            try:
                lecture = await atv.metadata.playing()
                titre = " — ".join(x for x in (lecture.title, lecture.artist or lecture.series_name) if x)
                etat = lecture.device_state.name
            except Exception:
                titre, etat = "", ""
            return nom_appli, titre, etat
        elif action == "appli":
            if _applis["liste"] is None or time.time() - _applis["quand"] > 3600:    # liste gardée une heure
                _applis.update(liste=await atv.apps.app_list(), quand=time.time())
            noms = {_sans_accents(a.name): a for a in _applis["liste"]}
            cherche = _sans_accents(valeur)
            choix = noms.get(cherche) or next((a for n, a in noms.items() if cherche in n), None)
            if not choix:
                proche = difflib.get_close_matches(cherche, list(noms), n=1, cutoff=0.7)
                choix = noms[proche[0]] if proche else None
            if not choix:
                return None
            try:
                from pyatv.const import PowerState
                if atv.power.power_state != PowerState.On:
                    await atv.power.turn_on()
            except Exception:
                await atv.power.turn_on()
            await atv.apps.launch_app(choix.identifier)
            return choix.name
        return True


def executer(action, valeur=None):
    """(réussi, résultat ou message d'erreur)."""
    if not associe():
        return False, ("L'Apple TV n'est pas encore associée à Jarvis. Dis-moi : associe l'Apple TV, puis tape les "
                       "codes qui s'affichent sur la télé.")
    ip = adresse() or adresse(forcer=True)
    if not ip:
        return False, "Je ne trouve pas l'Apple TV sur le réseau."
    # 16/12/2026 (audit 2.13) : une seule commande à la fois, et au-delà du délai l'envoi est ANNULÉ (avant, il
    # continuait en arrière-plan alors que Jarvis avait déjà dit « l'Apple TV ne répond pas »)
    if not _verrou_commande.acquire(timeout=30):
        return False, "L'Apple TV est encore occupée par la commande précédente. Redemande-moi dans un instant."
    futur = None
    _volume["tentes"] = 0
    try:
        futur = asyncio.run_coroutine_threadsafe(_agir_avec_reprise(ip, action, valeur), _boucle_fond())
        return True, futur.result(timeout=DELAI_APPLETV_S)
    except VolumeIncomplet as bilan:
        return False, str(bilan)
    except Exception as erreur:
        inconnu = futur is not None and not futur.done() and _volume["tentes"] > 0
        if futur is not None and not futur.done():
            futur.cancel()
            try:
                concurrent.futures.wait([futur], timeout=3)
            except Exception:
                pass
        print("Apple TV :", type(erreur).__name__)
        _memo.update(ip=None, quand=0.0)
        _boucle_fond().call_soon_threadsafe(_oublier_connexion)     # fermée dans son propre fil
        if "Auth" in type(erreur).__name__ or "Pairing" in type(erreur).__name__:
            return False, "L'Apple TV ne reconnaît plus Jarvis. Dis-moi : associe l'Apple TV, pour recommencer."
        if "NotSupported" in type(erreur).__name__:
            return False, "L'Apple TV ne permet pas de faire ça à distance."
        if inconnu:
            return False, "L'Apple TV n'a pas répondu à temps. Je ne sais pas si le son a changé, et je n'ai rien renvoyé."
        return False, "L'Apple TV ne répond pas."
    finally:
        _verrou_commande.release()


DELAI_APPLETV_S = 25
_verrou_commande = threading.Lock()


def _nombre(t, defaut):
    m = re.search(r"\b(\d{1,2})\b", t)
    return min(int(m.group(1)), 15) if m else defaut


def commande(t, enfant=False):
    t = t.replace("’", "'").lower().strip(" .!?")
    if not _APPLE_TV.search(t):
        return None
    if re.search(r"\b(?:éteins|eteins|éteindre|arrête|ferme)\b", t) and not re.search(r"\bson\b", t):
        action, valeur, reponse = "eteindre", None, "J'éteins l'Apple TV."
    elif re.search(r"\b(?:allume|allumer|réveille)\b", t):
        if enfant:
            return "Pour allumer l'Apple TV, demande à un parent."
        action, valeur, reponse = "allumer", None, "J'allume l'Apple TV."
    elif re.search(r"\bpause\b", t):
        action, valeur, reponse = "pause", None, "C'est en pause."
    elif re.search(r"\b(?:reprends|reprendre|relance|play|lecture)\b", t):
        action, valeur, reponse = "lecture", None, "C'est reparti."
    elif re.search(r"\b(?:monte|augmente|plus fort)\b", t):
        action, valeur, reponse = "plus", _nombre(t, 2), "Je monte le son."
    elif re.search(r"\b(?:baisse|diminue|moins fort)\b", t):
        action, valeur, reponse = "moins", _nombre(t, 2), "Je baisse le son."
    elif re.search(r"\b(?:accueil|menu)\b", t):
        action, valeur, reponse = "menu", None, "Retour à l'accueil."
    elif re.search(r"qu'est-ce qui (?:passe|joue)|qu'est-ce qu'on regarde|c'est quoi (?:ce|le) (?:film|programme)|"
                   r"il y a quoi|qu'est-ce qu'il y a", t):
        ok, resultat = executer("quoi")
        if not ok:
            return resultat
        appli, titre, etat = resultat
        if titre:
            return f"Sur l'Apple TV : {titre}" + (f", dans {appli}" if appli else "") + \
                (", en pause." if etat == "Paused" else ".")
        if appli:
            return f"L'Apple TV est sur {appli}, mais elle ne dit pas ce qui passe."
        return "Rien ne passe sur l'Apple TV en ce moment."
    else:
        m = re.search(r"\b(?:lance|lances|ouvre|mets|met|mes|mais)\s+(.+?)\s+(?:sur|à|dans)\s+(?:l'|la\s+)?\s*"
                      r"(?:apple|appel|apel|happy|polle|pôle|pole|appelle)", t)
        if not m:
            return None
        ok, nom = executer("appli", m.group(1).strip())
        if not ok:
            return nom
        return f"Je lance {nom} sur l'Apple TV." if nom else f"Je ne trouve pas {m.group(1)} sur l'Apple TV."
    ok, erreur = executer(action, valeur)
    return reponse if ok else erreur
