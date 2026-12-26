"""Commandes locales Home Assistant. Appareils explicitement associés par profil Windows/Jarvis."""
import json
import re
import unicodedata
import os
from pathlib import Path

_TYPES = {"light": ("lumiere", "lampe", "ampoule", "eclairage", "lumieres", "lampes"),
          "fan": ("ventilateur", "ventilo"), "switch": ("prise", "interrupteur"),
          "media_player": ("tele", "television", "tv", "televiseur", "enceinte")}
_NOMS = {nom: domaine for domaine, noms in _TYPES.items() for nom in noms}
_TYPE = "|".join(sorted(_NOMS, key=len, reverse=True))
_PREFIXE = (r"^(?:jarvis[ ,]+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|pourrais-tu|vous pouvez|pouvez-vous) )?")
_CIBLE = r"(?:la |le |les |ma |mon |mes |l')?(?P<objet>" + _TYPE + r")\b(?: (?:(?:du |de la |dans la |dans le |dans l'|de l'|des |de |d')?)(?P<piece>.+))?$"
_ACTIONS = r"(?P<action>r?allume[rz]?|eteins|eteint|eteindre|eteignez|coupe[rz]?|active[rz]?|desactive[rz]?)(?:[- ]moi)? "
_ORDRE = re.compile(_PREFIXE + _ACTIONS + _CIBLE)
_VOLUME = re.compile(_PREFIXE + r"(?:mets?|mettre|remets|regle[rz]?) (?:le )?(?:volume|son) (?:de |du |sur )" + _CIBLE)
# 2.17 : « mets la lumière du salon à 50 % », « baisse la lumière du salon » (lumières seulement)
_REGLER = re.compile(_PREFIXE + r"(?P<verbe>mets?|mettre|regle[rz]?|passe[rz]?|baisse[rz]?|monte[rz]?|augmente[rz]?|diminue[rz]?|tamise[rz]?)(?:[- ]moi)? " + _CIBLE)
# 2.17 : « à cinquante pour cent » dit en toutes lettres ; « baisse un peu la lumière du salon » (20 points, 10 avec « un peu »)
_EN_LETTRES = re.compile(r" (a|sur) ([a-z][a-z -]*?) ?(?:%|pour ?cent)$")
_UN_PEU = re.compile(r" ?\b(?:un petit peu|un peu|legerement|doucement)\b")
_PAS, _PETIT_PAS, _PLANCHER = 20, 10, 5
# 2.17 : « éteins toutes les lumières », « allume les lumières de la maison »
_TOUTES = re.compile(_PREFIXE + _ACTIONS + r"(?P<tout>toutes |tous )?les (?P<objet>[a-z]+?)s?(?P<ou> de la maison| partout)?$")
# 2.17 : « est-ce que la lumière du salon est allumée », « j'ai laissé la lumière du salon allumée ? » (lecture seule)
_ETAT = re.compile(r"^(?:jarvis[ ,]+)?(?:est-ce que |est ce que )?(?:(?:j'ai|on a|quelqu'un a) laisse )?(?:la |le |les |ma |mon |mes |l')?"
                   r"(?P<objet>" + _TYPE + r")\b(?: (?!(?:est|sont|reste|restent|restee?s?|bien|encore|toujours)\b)(?:du |de la |dans la |dans le |dans l'|de l'|des |de |d')?(?P<piece>.+?))?"
                   r"(?: (?:est|sont|reste|restent)(?:-elles?|-ils?| elles?| ils?)?)?(?: restee?s?)?(?: bien| encore| toujours)? (?:allumee?s?|eteinte?s?|en marche)$")
# 2.17 : « allume le salon » : seulement si une lumière est associée sous ce nom de pièce
_PIECE = re.compile(_PREFIXE + _ACTIONS + r"(?:le |la |l'|les )(?P<piece>[a-z' -]+)$")
_NIVEAU = re.compile(r" (?:a|sur) ([0-9]{1,3})\s*(%|pour ?cent)?$")
_LISTE = re.compile(r"^(?:jarvis )?(?:quels?|liste les|affiche les) appareils? .*(?:pilot\w*|command\w*|control\w*|associes?|domotiques?|home assistant)(?: .*)?$")
_AVEC_PIECE = re.compile(r"\b(?:" + _TYPE + r") (?:du |de la |dans la |dans le |dans l'|de l'|des |d')")
_PAS_LA_MAISON = re.compile(r"\b(?:pc|ordinateur|ordi|portable|ecran|clavier|souris|tour|boitier|connectees?|torche)\b")
_ALLUME = ("on", "playing", "paused", "idle")
# 2.19 : appareils que Jarvis ne pilote jamais (chauffage, cuisson, accès, sécurité, médical, froid, eau, gaz). Une seule
# liste pour les réglages, l'outil d'association et l'exécution : prudente, elle écarte aussi quelques noms sans danger.
INTERDIT = re.compile(r"chauff|radiat|chaudi|thermost|heat|boiler|poele|four|climat|serrur|alarme|"
                      r"garage|portail|porte|lock|medical|oxygen|pompe|frigo|congel|aquarium|security|alarm|"
                      r"stove|oven|kettle|bouilloire|repass|ironing|plaque|cuisini|cuisson|cooker|seche|dryer|"
                      r"lave|washer|convect|soufflant|sauna|chemine|fireplace|cafetiere|coffee|toaster|grille|"
                      r"friteuse|fryer|pump|fridge|freezer|cpap|respir|piscine|pool|cumulus|gaz|(?<![a-z])gas(?![a-z])")


def normaliser(s):
    s = unicodedata.normalize("NFD", s.casefold().replace("’", "'"))
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).strip(" .?!").split())


# 2.23 (n° 136) : « lumiere salon » se dit « la lumière du salon »
_ARTICLES = {"salon": "du salon", "sejour": "du séjour", "cuisine": "de la cuisine", "chambre": "de la chambre", "bureau": "du bureau", "salle de bain": "de la salle de bain",
             "salle de bains": "de la salle de bains", "salle d'eau": "de la salle d'eau", "entree": "de l'entrée", "couloir": "du couloir", "terrasse": "de la terrasse", "jardin": "du jardin",
             "balcon": "du balcon", "cave": "de la cave", "grenier": "du grenier", "buanderie": "de la buanderie", "toilettes": "des toilettes", "wc": "des WC", "escalier": "de l'escalier", "salle a manger": "de la salle à manger"}
_OBJETS = {"lumiere": "la lumière", "ventilateur": "le ventilateur", "prise": "la prise", "tele": "la télé"}


def nom_dit(alias):
    """Le nom d'un appareil associé, avec son article et ses accents ; les noms choisis par la personne restent tels quels."""
    objet, _, piece = str(alias).partition(" ")
    if objet not in _OBJETS:
        return str(alias)
    if not piece:
        return _OBJETS[objet]
    if piece in _ARTICLES:
        return f"{_OBJETS[objet]} {_ARTICLES[piece]}"
    m = re.match(r"(chambre|bureau) (.+)$", piece)
    return f"{_OBJETS[objet]} {_ARTICLES[m[1]]} {m[2]}" if m else f"{_OBJETS[objet]} « {piece} »"


def _bien_dit(texte, appareils):
    """La même phrase avec les noms bien dits : « La lumière du salon est allumée. »"""
    for alias in sorted(appareils or {}, key=len, reverse=True):
        objet = alias.split(" ")[0]
        e = "" if objet == "ventilateur" else "e"
        nom = nom_dit(alias)
        for avant, apres in ((" : allumage confirmé.", f" est allumé{e}."), (" : extinction confirmée.", f" est éteint{e}.")):
            texte = texte.replace(alias + avant, nom + apres)
        texte = re.sub(rf"(?<![\w«]){re.escape(alias)}(?!\w)", lambda _m, n=nom: n, texte)
    return texte[:1].upper() + texte[1:]


_VARIANTES = ((r"^(jarvis[ ,]+)?a?l+umes?\b", r"\1allume"), (r"^(jarvis[ ,]+)?r?al+umes\b", r"\1rallume"), (r"^(jarvis[ ,]+)?(?:etteins?|etein|eteinds?)\b", r"\1eteins"))
_dernier = {"objet": "", "piece": "", "quand": 0.0, "profil": None}
_VERBE_LUM = r"(?:r?allume[rz]?|eteins|eteint|eteindre|eteignez|coupe[rz]?)"


def interdit(ident, nom=""):
    """2.19 : vrai pour un appareil que Jarvis ne doit ni proposer ni piloter (identifiant et nom affiché)."""
    return bool(INTERDIT.search(normaliser(str(ident) + " " + str(nom or ""))))


# ---------- Diagnostic technique (2.17) ----------
# Un code fixe par événement, jamais de texte libre : ni nom d'appareil, ni pièce, ni adresse, ni jeton, ni message
# d'erreur. jarvis_rapports.diagnostic décide seul de l'écrire (accord « complet », adulte, hors invité) et ne lève
# jamais ; l'appel se fait APRÈS l'action, dont il ne change ni le résultat ni la phrase.
_DIAGNOSTICS = {"maison": ("confirme", "non_confirme", "erreur"),
                "association": ("tv_injoignable", "tv_code", "tv_fermee", "tv_erreur", "apple_code", "apple_erreur", "maison_erreur")}
# Outils lancés dans leur propre fenêtre : un sous-processus ne connaît pas le mode invité de Jarvis (gardé en mémoire)
# et ne doit pas créer de préférences. Il ne note donc rien, sauf si Jarvis lui a transmis son accord au lancement.
MARQUE_ACCORD = "JARVIS_DIAGNOSTIC_ACCORD"
_OUTILS_AUTONOMES = ("jarvis_maison.py", "jarvis_associer_tele.py", "jarvis_associer_appletv.py")


def _outil_autonome():
    import sys
    principal = sys.modules.get("__main__")
    return os.path.basename(str(getattr(principal, "__file__", "") or "")).lower() in _OUTILS_AUTONOMES


def _preferences_rapports():
    import jarvis_config
    return jarvis_config.chemin("rapports.json")


def diagnostic(famille, code):
    """Note un code de diagnostic connu, si c'est permis. Ne renvoie rien, ne lève jamais, n'attend rien."""
    try:
        if code not in _DIAGNOSTICS.get(famille, ()):
            return
        if _outil_autonome():
            if not os.path.isfile(os.environ.get("JARVIS_DIAGNOSTIC_SESSION", "")):
                return
            if os.environ.get(MARQUE_ACCORD) != "complet":
                return                               # accord non transmis : rien n'est lu, rien n'est créé
            # Lu tel quel, AVANT de charger les rapports : leur chargement crée le fichier s'il manque et peut le
            # compléter. Un outil ne crée ni ne modifie jamais de préférences : sans « complet » déjà écrit, rien.
            with open(_preferences_rapports(), encoding="utf-8") as f:
                if json.load(f).get("niveau") != "complet":
                    return
            import jarvis_rapports
        else:
            import jarvis_rapports
        jarvis_rapports.diagnostic(famille, code)
    except Exception:
        pass


def _suivi_erreur(fonction):
    """Une commande envoyée à la maison qui échoue sur une erreur : code « erreur », puis la même erreur qu'avant."""
    import functools

    @functools.wraps(fonction)
    def enveloppe(*arguments, **options):
        try:
            return fonction(*arguments, **options)
        except Exception:
            diagnostic("maison", "erreur")
            raise
    return enveloppe


def _bilan(confirme):
    """Après un ordre réellement envoyé puis relu sur l'appareil : confirmé, ou non."""
    diagnostic("maison", "confirme" if confirme else "non_confirme")
    return confirme


def _verifier_contexte():
    import sys
    if ("bac_a_sable" in sys.modules or os.environ.get("JARVIS_DONNEES_ESSAI")
            or os.environ.get("JARVIS_BAC_SOURCE")):
        raise PermissionError("Accès à la maison réelle interdit pendant les essais.")


def fichier(profil):
    import hashlib
    dossier = Path(os.environ["LOCALAPPDATA"]) / "Jarvis" / "maison"
    return dossier / (hashlib.sha256(profil.encode()).hexdigest() + ".bin")


def origine(url):
    from urllib.parse import urlsplit
    u = urlsplit(url)
    if (u.scheme not in ("https", "http") or not u.hostname or u.username is not None or u.password is not None
            or u.query or u.fragment or u.path not in ("", "/") or not re.fullmatch(r"[a-z0-9.-]+", u.hostname)):
        raise ValueError("Adresse attendue : https://… ou, sur le réseau local, http://…:8123, sans chemin ni identifiants.")
    if u.scheme == "http":
        # 2.19 : la plupart des Home Assistant répondent en http sur le port 8123 du réseau local. Accepté seulement
        # vers une adresse locale (le jeton y circule en clair) ; appel() revérifie l'adresse réellement jointe.
        h = u.hostname
        try:
            local = _adresse_locale(h)
        except ValueError:
            local = "." not in h or h.endswith((".local", ".lan", ".home", ".internal", ".localdomain"))
        if not local:
            raise ValueError("En http, seule une adresse du réseau local est acceptée. Sinon, utilise https.")
        return h, u.port or 8123
    return u.hostname, u.port or 443


def _adresse_locale(ip):
    """Vrai pour une adresse du réseau local ou de ce PC. ValueError si ce n'est pas une adresse IP."""
    import ipaddress
    a = ipaddress.ip_address(ip)
    return a.is_private or a.is_loopback or a.is_link_local


def _connexion(url):
    """La connexion vers le serveur associé. En http : uniquement vers une adresse locale, vérifiée après résolution."""
    import http.client
    h, port = origine(url)
    if not url.strip().lower().startswith("http://"):
        import ssl
        return http.client.HTTPSConnection(h, port, timeout=3, context=ssl.create_default_context())
    import socket
    adresses = sorted({i[4][0] for i in socket.getaddrinfo(h, port, type=socket.SOCK_STREAM)}, key=lambda a: (":" in a, a))
    if not adresses or not all(_adresse_locale(a.split("%")[0]) for a in adresses):
        raise OSError("Adresse hors du réseau local refusée en http.")
    return http.client.HTTPConnection(adresses[0], port, timeout=3)


def appel(cfg, chemin, donnees=None):
    """Serveur choisi lors de l'association. Pas de redirection, proxy ou nouvel essai d'écriture."""
    _verifier_contexte()
    client = _connexion(cfg["url"])
    try:
        client.request("GET" if donnees is None else "POST", "/api/" + chemin,
                       body=None if donnees is None else json.dumps(donnees).encode(),
                       headers={"Authorization": "Bearer " + cfg["jeton"], "Content-Type": "application/json"})
        rep = client.getresponse()
        if rep.status != 200:
            raise OSError("Réponse du serveur domotique refusée.")
        return json.loads(rep.read(4_000_000))
    finally:
        client.close()


def charger(profil):
    _verifier_contexte()
    import jarvis_assistants
    return json.loads(jarvis_assistants.dechiffrer_cle(fichier(profil).read_text("ascii")))


def _etat(cfg, ident):
    e = appel(cfg, "states/" + ident)
    if e.get("entity_id") != ident or e.get("state") in (None, "unavailable", "unknown"):
        raise ValueError()
    return e


@_suivi_erreur
def _agir(cfg, alias, ident, domaine, allumer, n=None, vol=False):
    """(confirmé ou non, phrase). Un seul ordre, relu ensuite sur l'appareil."""
    if domaine == "switch" and interdit(ident):   # 2.19 : une prise de chauffage associée avant le filtre reste refusée
        return False, "Par sécurité, je ne pilote pas cet appareil. Je n'ai rien changé."
    action = "turn_on" if allumer else "turn_off"
    params = {"entity_id": ident}
    if n:
        if not n[2] or int(n[1]) > 100 or (vol and domaine != "media_player") or (not vol and (not allumer or domaine != "light")):
            return False, "Ce réglage n'est pas pris en charge."
        if vol:
            action = "volume_set"
            params["volume_level"] = int(n[1]) / 100
        else:
            params["brightness_pct"] = int(n[1])
    avant = _etat(cfg, ident)
    if vol and (avant["state"] == "off" or "volume_level" not in avant.get("attributes", {})):
        return False, "Le volume de cet appareil n'est pas disponible."
    appel(cfg, "services/" + domaine + "/" + action, params)
    apres = _etat(cfg, ident)
    if n:
        cle, facteur = ("volume_level", 100) if vol else ("brightness", 100/255)
        mesure = apres.get("attributes", {}).get(cle)
        if not vol and int(n[1]) == 0 and apres["state"] == "off":
            mesure = 0
        if (not vol and int(n[1]) and apres["state"] != "on") or mesure is None or abs(mesure * facteur - int(n[1])) > 0.6:
            return _bilan(False), "Le niveau demandé n'est pas confirmé."
        return _bilan(True), f"{alias} : réglage confirmé à {int(n[1])} pour cent."
    if apres["state"] not in (_ALLUME if allumer else ("off",)):
        return _bilan(False), "L'appareil n'a pas confirmé le changement."
    return _bilan(True), alias + (" : allumage confirmé." if allumer else " : extinction confirmée.")


def _inventaire(cfg):
    """2.17 : la liste dit aussi quels appareils répondent en ce moment (une seule lecture, aucun ordre)."""
    appareils = cfg["appareils"]
    texte = "Appareils associés à Home Assistant : " + ", ".join(sorted(appareils)) + "."
    try:
        etats = {e.get("entity_id"): e.get("state") for e in appel(cfg, "states")}
    except Exception:
        return texte + " Home Assistant ne répond pas : je ne peux pas dire lesquels sont disponibles."
    muets = sorted(a for a, i in appareils.items() if etats.get(i) in (None, "unavailable", "unknown"))
    return texte + (" Sans réponse en ce moment : " + ", ".join(muets) + "." if muets else " Tous répondent en ce moment.")


# ---------- 2.17 : volets et aspirateur associés (domaines cover et vacuum de Home Assistant) ----------
# Mêmes règles que le reste : profil adulte, appareil explicitement associé, un seul ordre, relu ensuite. En plus :
# l'ouverture d'un volet attend un « oui » (confirmation commune de Jarvis), et la capacité annoncée par Home Assistant
# (supported_features) est vérifiée avant tout ordre quand elle est donnée.
_AUTRES_TYPES = {"cover": "volet", "vacuum": "aspirateur"}
_PIECE_OPT = r"(?: (?:du |de la |dans la |dans le |dans l'|de l'|des |d')(?P<piece>.+?))?"
_VOLET = re.compile(_PREFIXE + r"(?P<action>ouvre[rz]?|ouvrir|ferme[rz]?|fermer|(?:re)?monte[rz]?|(?:re)?leve[rz]?|descend[sz]?|descendre|"
                    r"r?abaisse[rz]?|baisse[rz]?|arrete[rz]?|stoppe[rz]?|mets?|regle[rz]?)(?:[- ]moi)? (?P<tout>tous |toutes )?"
                    r"(?:le |la |les |mon |mes |l')?(?P<objet>volets?|stores?)(?: roulants?)?" + _PIECE_OPT + "$")
_ETAT_VOLET = re.compile(r"^(?:jarvis[ ,]+)?(?:est-ce que |est ce que )?(?:(?:j'ai|on a|quelqu'un a) laisse )?(?:le |la |les |mon |mes )?"
                         r"(?P<objet>volets?|stores?)(?: roulants?)?(?: (?!(?:est|sont|reste|restent|restee?s?|bien|encore|toujours)\b)(?:du |de la |dans la |dans le |dans l'|de l'|des |d')(?P<piece>.+?))?"
                         r"(?: (?:est|sont|reste|restent)(?:-ils?| ils?)?)?(?: restes?)?(?: bien| encore| toujours)? (?:ouverts?|fermes?|baisses?|leves?)$")
_ASPI = r"(?:l'|le |mon |notre )(?:robot )?aspirateur(?: robot)?"
_ASPI_LANCER = re.compile(_PREFIXE + r"(?:lance[rz]?|demarre[rz]?|active[rz]?|mets? en route|mets? en marche|fais tourner|passe[rz]?)(?:[- ]moi)? " + _ASPI + _PIECE_OPT + "$")
_ASPI_RENTRER = re.compile(_PREFIXE + r"(?:renvoie|renvoyer|renvoyez|ramene[rz]?|rentre[rz]?|range[rz]?)(?:[- ]moi)? " + _ASPI + r"(?: (?:a|sur|dans) (?:sa|la) (?:base|station))?$")
_ASPI_ARRETER = re.compile(_PREFIXE + r"(?P<action>arrete[rz]?|stoppe[rz]?|mets? en pause)(?:[- ]moi)? " + _ASPI + "$")
_ASPI_ETAT = re.compile(r"^(?:jarvis[ ,]+)?(?:(?:ou en est|que fait) " + _ASPI + r"|(?:est-ce que |est ce que )?" + _ASPI + r" (?:tourne|est en marche|a fini|a termine|est rentre|est a sa base))$")
_PAS_UN_VOLET = re.compile(r"\b(?:navigation|apercu|visualisation|details|widgets?|notifications?|recherche|taches|windows|explorateur)\b")
_RIEN = object()
# Capacités annoncées par Home Assistant (attribut supported_features) : volets, puis aspirateur
_PEUT_VOLET = {"open_cover": 1, "close_cover": 2, "set_cover_position": 4, "stop_cover": 8}
_PEUT_ASPI = {"start": 8192, "return_to_base": 16, "stop": 8, "pause": 4}
_ETATS_ASPI = {"cleaning": "nettoie", "docked": "est à sa base", "returning": "rentre à sa base", "paused": "est en pause",
               "idle": "est à l'arrêt", "error": "signale une erreur"}


def _demander(action):
    """La confirmation commune de Jarvis (le prochain « oui »). False si elle n'est pas disponible : rien n'est alors fait."""
    import sys
    module = sys.modules.get("jarvis_commandes")
    if module is None or not hasattr(module, "demander_confirmation"):
        return False
    module.demander_confirmation(action)
    return True


def _peut(avant, table, service):
    """False seulement si Home Assistant annonce ses capacités et que celle-ci n'y est pas."""
    capacites = avant.get("attributes", {}).get("supported_features")
    return not isinstance(capacites, int) or bool(capacites & table[service])


@_suivi_erreur
def _volet(cfg, alias, ident, service, niveau=None):
    """(fait ou en cours, phrase). Un seul ordre ; aucun si le volet est déjà dans l'état voulu ou ne sait pas le faire."""
    avant = _etat(cfg, ident)
    if not _peut(avant, _PEUT_VOLET, service):
        return False, alias + " ne sait pas faire cela d'après Home Assistant. Je n'ai rien changé."
    if service == "open_cover" and avant["state"] == "open" or service == "close_cover" and avant["state"] == "closed":
        return True, alias + (" est déjà ouvert." if service == "open_cover" else " est déjà fermé.") + " Je n'ai rien changé."
    if service == "stop_cover" and avant["state"] not in ("opening", "closing"):
        return True, alias + " ne bouge pas. Je n'ai rien changé."
    params = {"entity_id": ident}
    if niveau is not None:
        params["position"] = niveau
    appel(cfg, "services/cover/" + service, params)
    apres = _etat(cfg, ident)
    etat, bouge = apres["state"], apres["state"] in ("opening", "closing")
    if service == "stop_cover":
        return _bilan(not bouge), alias + (" : arrêt confirmé." if not bouge else " : l'arrêt n'est pas confirmé.")
    if service == "set_cover_position":
        if apres.get("attributes", {}).get("current_position") == niveau:
            return _bilan(True), f"{alias} : position confirmée à {niveau} pour cent."
        if not bouge:
            _bilan(False)                            # « en mouvement » : ni confirmé ni échoué, aucun code
        return bouge, (f"{alias} : en mouvement vers {niveau} pour cent, je n'ai pas attendu la fin." if bouge
                       else "La position demandée n'est pas confirmée.")
    voulu, encours, nom = (("open", "opening", "ouverture") if service == "open_cover" else ("closed", "closing", "fermeture"))
    if etat == voulu:
        return _bilan(True), f"{alias} : {nom} confirmée."
    if etat == encours:
        return True, f"{alias} : {nom} en cours, je n'ai pas attendu la fin."
    return _bilan(False), "L'appareil n'a pas confirmé le changement."


@_suivi_erreur
def _aspirateur(cfg, alias, ident, service):
    avant = _etat(cfg, ident)
    if not _peut(avant, _PEUT_ASPI, service):
        return alias + " ne sait pas faire cela d'après Home Assistant. Je n'ai rien changé."
    if avant["state"] == "error":
        return alias + " signale une erreur. Je n'ai rien lancé."
    deja = {"start": ("cleaning",), "return_to_base": ("docked", "returning"), "stop": ("docked", "idle"), "pause": ("paused", "docked", "idle")}[service]
    if avant["state"] in deja:
        return f"{alias} {_ETATS_ASPI.get(avant['state'], 'est déjà dans cet état')} déjà. Je n'ai rien changé."
    appel(cfg, "services/vacuum/" + service, {"entity_id": ident})
    apres = _etat(cfg, ident)["state"]
    attendus = {"start": ("cleaning",), "return_to_base": ("returning", "docked"), "stop": ("idle", "docked", "returning"), "pause": ("paused",)}[service]
    if not _bilan(apres in attendus):
        return "L'appareil n'a pas confirmé le changement."
    return f"{alias} : confirmé, il {_ETATS_ASPI[apres]}."


def _associes(appareils, domaine):
    return sorted((a, i) for a, i in appareils.items() if re.fullmatch(domaine + r"\.[a-z0-9_]+", i or ""))


def _autres(t, signaler_absence=False):
    """Volets et aspirateur : la phrase à dire, None (demande reconnue mais laissée aux autres modules), ou _RIEN."""
    n = _NIVEAU.search(t)
    base = t[:n.start()] if n else t
    v = _VOLET.fullmatch(base)
    ev = None if (v or n) else _ETAT_VOLET.fullmatch(t)
    lancer = rentrer = arreter = etat_aspi = None
    if not (v or ev or n):
        lancer, rentrer, arreter, etat_aspi = _ASPI_LANCER.fullmatch(t), _ASPI_RENTRER.fullmatch(t), _ASPI_ARRETER.fullmatch(t), _ASPI_ETAT.fullmatch(t)
    if not (v or ev or lancer or rentrer or arreter or etat_aspi):
        return _RIEN
    trouve = v or ev
    if trouve and (_PAS_UN_VOLET.search(t) or
                   (trouve["objet"] == "store" and not trouve["piece"])):
        return None
    # Une sonde directe reste silencieuse. Le parcours complet doit pouvoir
    # expliquer l'absence sans interroger un autre profil ou un assistant.
    manque = None
    if signaler_absence:
        objet = "volet" if trouve else "aspirateur"
        manque = f"Aucun {objet} n'est associé à ce profil. Je ne peux pas le piloter pour l'instant. Je n'ai rien changé."
    import jarvis_mails, jarvis_enfant, jarvis_extras
    try:
        profil = str(jarvis_mails.profil_actif() or "")
        if not fichier(profil).is_file():
            return manque
    except Exception:
        return "Je n'ai pas pu vérifier les appareils associés à ce profil." if signaler_absence else None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Le pilotage de la maison est réservé au profil adulte associé."
    try:
        cfg = charger(profil)
        appareils = cfg["appareils"]
        if v or ev:
            volets = _associes(appareils, "cover")
            trouve = v or ev
            piece, pluriel = trouve["piece"], trouve["objet"].endswith("s")
            if not volets:
                return manque
            if piece:
                cibles = [(a, i) for a, i in volets if a == "volet " + piece]
                if not cibles:
                    return "Ce volet n'est pas associé sous ce nom. Je n'ai rien changé."
            elif (v and v["tout"]) or pluriel or len(volets) == 1:
                cibles = volets
            else:
                return "Quel volet ? Précise la pièce avec ta commande."
            if ev:
                dits = []
                for alias, ident in cibles:
                    e = _etat(cfg, ident)
                    mot = {"open": "ouvert", "closed": "fermé", "opening": "en train de s'ouvrir", "closing": "en train de se fermer"}.get(e["state"])
                    position = e.get("attributes", {}).get("current_position")
                    dits.append(f"{alias} est {mot}" + (f", à {position} pour cent" if mot == "ouvert" and isinstance(position, int) and position < 100 else "")
                                if mot else f"{alias} : état illisible")
                return "D'après Home Assistant, " + " ; ".join(dits) + "."
            action = v["action"]
            if n:
                if not n[2] or int(n[1]) > 100:
                    return "Ce réglage n'est pas pris en charge."
                service, niveau = "set_cover_position", int(n[1])
            elif action.startswith(("met", "regl")):
                return "Dis-moi la position voulue en pour cent, par exemple 50 %. Je n'ai rien changé."
            else:
                niveau = None
                service = ("stop_cover" if action.startswith(("arret", "stopp")) else
                           "open_cover" if action.startswith(("ouvr", "remont", "mont", "relev", "lev")) else "close_cover")

            def faire(profil=profil, cibles=tuple(cibles), service=service, niveau=niveau):
                # relu au moment d'agir : le « oui » peut venir d'un autre profil ou après un passage en mode invité
                try:
                    if (jarvis_enfant.actif() or jarvis_extras.invite() or str(jarvis_mails.profil_actif() or "") != profil
                            or not fichier(profil).is_file()):
                        return "Je n'ouvre rien : la demande venait d'un autre profil."
                    actuel = charger(profil)
                    faits, autres = [], []
                    for alias, ident in cibles:
                        if actuel["appareils"].get(alias) != ident:
                            autres.append(alias + " n'est plus associé.")
                            continue
                        try:
                            autres.append(_volet(actuel, alias, ident, service, niveau)[1])
                        except Exception:
                            autres.append(alias + " : non confirmé.")
                    return " ".join(autres)
                except Exception:
                    return "Je n'ai pas pu confirmer la commande auprès de Home Assistant."
            ouvre = service == "open_cover" or (service == "set_cover_position" and niveau > 0)
            if not ouvre:
                return faire()
            noms = ", ".join(a for a, _ in cibles)
            if not _demander(faire):
                return "Je ne peux pas demander de confirmation ici, donc je n'ouvre pas. Je n'ai rien changé."
            return f"Ouvrir {noms}" + (f" à {niveau} pour cent" if niveau is not None else "") + " ? Dis oui pour confirmer."
        aspis = _associes(appareils, "vacuum")
        if not aspis:
            return manque
        piece = lancer["piece"] if lancer else None
        if piece and ("aspirateur " + piece) not in dict(aspis):
            return "Je ne sais pas envoyer l'aspirateur dans une pièce précise. Pour le lancer, dis : lance l'aspirateur. Je n'ai rien changé."
        if piece:
            aspis = [(a, i) for a, i in aspis if a == "aspirateur " + piece]
        if len(aspis) != 1:
            return "Quel aspirateur ? Plusieurs sont associés. Je n'ai rien changé."
        alias, ident = aspis[0]
        if etat_aspi:
            e = _etat(cfg, ident)["state"]
            return f"D'après Home Assistant, {alias} {_ETATS_ASPI.get(e, 'est dans un état que je ne sais pas lire')}."
        service = "start" if lancer else "return_to_base" if rentrer else "pause" if "pause" in arreter["action"] else "stop"
        return _aspirateur(cfg, alias, ident, service)
    except Exception:
        return "Je n'ai pas pu confirmer la commande auprès de Home Assistant."


# ---------- 2.17 (objectif 13) : capteurs de température associés (domaine sensor de Home Assistant) ----------
# LECTURE SEULE : aucun ordre, jamais de chauffage. Mêmes règles que le reste : profil adulte, capteur explicitement
# associé sous le nom « temperature <pièce> », une seule lecture, et la valeur n'est dite que si Home Assistant annonce
# bien une température (device_class), dans une unité connue et plausible. Sans pièce (« quelle température fait-il ? »)
# la question reste celle de la météo, comme avant.
_OU_PIECE = r"(?:dans (?:le |la |l'|les |ma |mon |notre )|du |de la |de l'|des |au |a la |a l')(?P<piece>[a-z' -]+?)"
_FAIT = r"(?:est[- ]ce qu'il fait|il fait|fait[- ]il|il y a|y a[- ]t[- ]il)"
_FIN_TEMP = r"(?: en ce moment| actuellement| maintenant| la)?$"
_TEMPERATURES = tuple(re.compile(r"^(?:jarvis[ ,]+)?(?:dis[- ]moi )?" + m + _FIN_TEMP) for m in (
    r"quelle temperature " + _FAIT + " " + _OU_PIECE,
    r"(?:quelle est|c'est quoi|donne[- ]moi|tu peux me dire|tu peux me donner)? ?la temperature " + _OU_PIECE,
    r"(?:il fait|fait[- ]il) (?:combien|quelle temperature)(?: de degres)? " + _OU_PIECE,
    r"combien (?:de degres )?" + _FAIT + " " + _OU_PIECE,
    r"a combien est la temperature " + _OU_PIECE))
_PIECES_MAISON = re.compile(r"(?:salon|sejour|cuisine|chambre(?: [a-z' -]{1,20})?|bureau|salle de bains?|salle d'eau|"
                            r"salle a manger|entree|couloir|garage|cave|grenier|veranda|buanderie|cellier|etage|"
                            r"rez-de-chaussee|maison|appartement|logement)")
_TOUTE_LA_MAISON = ("maison", "appartement", "logement")


def _piece_temperature(t):
    for motif in _TEMPERATURES:
        m = motif.fullmatch(t)
        if m:
            return m["piece"].strip()
    return None


def _lire_temperature(cfg, alias, ident):
    try:
        e = _etat(cfg, ident)
        attributs = e.get("attributes", {})
        unite = attributs.get("unit_of_measurement")
        valeur = float(e["state"])
        if attributs.get("device_class") != "temperature" or unite not in ("°C", "°F") or not -60 <= valeur <= 150:
            raise ValueError()
    except Exception:
        return f"{alias} : mesure illisible"
    dit = (f"{valeur:.1f}".rstrip("0").rstrip(".")).replace(".", ",")
    return f"{alias} : {dit} degré{'s' if abs(valeur) >= 2 else ''}" + (" Fahrenheit" if unite == "°F" else "")


def _temperature(t, signaler_absence=False):
    """La température d'une pièce d'après un capteur associé : la phrase à dire, None (reconnue mais laissée aux autres
    modules), ou _RIEN (ce n'est pas cette question)."""
    piece = _piece_temperature(t)
    if piece is None:
        return _RIEN
    connue = bool(_PIECES_MAISON.fullmatch(piece))
    manque = ("Aucun capteur de température n'est associé à ce profil : je ne peux pas lire la température de cette "
              "pièce pour l'instant.") if signaler_absence and connue else None
    import jarvis_mails, jarvis_enfant, jarvis_extras
    try:
        profil = str(jarvis_mails.profil_actif() or "")
        if not fichier(profil).is_file():
            return manque if connue else _RIEN
    except Exception:
        return ("Je n'ai pas pu vérifier les appareils associés à ce profil." if signaler_absence else None) if connue else _RIEN
    try:
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Le pilotage de la maison est réservé au profil adulte associé." if connue else _RIEN
        cfg = charger(profil)
        capteurs = [(a, i) for a, i in _associes(cfg["appareils"], "sensor") if a.startswith("temperature ")]
    except Exception:
        return "Je n'ai pas pu lire les appareils associés à ce profil." if connue else _RIEN
    cibles = [(a, i) for a, i in capteurs if a == "temperature " + piece]
    if not cibles and piece in _TOUTE_LA_MAISON:
        cibles = capteurs[:6]
    if not cibles:
        if not connue:
            return _RIEN                              # « la température du processeur », « à Paris » : pas ici
        if not capteurs:
            return manque
        return ("Aucun capteur de température n'est associé sous ce nom. Capteurs associés : "
                + ", ".join(a for a, _ in capteurs) + ".")
    return "D'après Home Assistant, " + " ; ".join(_lire_temperature(cfg, a, i) for a, i in cibles) + "."


def _chiffres(t):
    """« … a cinquante pour cent » -> « … a 50 % » ; la phrase inchangée si ce n'est pas un nombre entier en lettres."""
    m = _EN_LETTRES.search(t)
    if not m:
        return t
    import jarvis_commandes_base as base
    mots = ["zéro" if x == "zero" else x for x in m[2].replace("-", " ").split()]
    if not mots or mots[0] == "et" or any(x not in base._VALEURS and x != "et" for x in mots):
        return t
    valeur = base._nombre_fin(mots)
    return t if valeur is None else f"{t[:m.start()]} {m[1]} {valeur} %"


class _Niveau(tuple):
    """Même lecture qu'un niveau dit dans la phrase : [1] la valeur, [2] le signe pour cent."""


def _varier(cfg, alias, ident, monter, leger):
    """« baisse la lumière du salon » sans niveau : le niveau lu sur l'appareil, plus ou moins un pas, puis relu."""
    e = _etat(cfg, ident)
    clair = e.get("attributes", {}).get("brightness")
    if e["state"] != "on":
        if not monter:
            return alias + " est déjà éteinte. Je n'ai rien changé."
        clair = 0
    elif clair is None:
        return "Cette lumière ne donne pas son niveau. Dis-moi le niveau voulu en pour cent, par exemple 30 %. Je n'ai rien changé."
    actuel = round(clair * 100 / 255)
    voulu = max(_PLANCHER, min(100, actuel + (1 if monter else -1) * (_PETIT_PAS if leger else _PAS)))
    if voulu == actuel:
        return alias + (" est déjà au maximum." if monter else " est déjà au plus bas.") + " Je n'ai rien changé."
    return _agir(cfg, alias, ident, "light", True, _Niveau(("", str(voulu), "%")))[1]


def oublier(profil=None):
    """2.19 : efface l'association chiffrée (adresse et jeton) d'un profil supprimé, ou toutes à la désinstallation.
    Rien pendant les essais (les vrais fichiers du PC ne sont jamais touchés). Ne lève jamais."""
    try:
        _verifier_contexte()
        if profil is None:
            dossier = Path(os.environ["LOCALAPPDATA"]) / "Jarvis" / "maison"
            cibles = list(dossier.glob("*.bin")) if dossier.is_dir() else []
        else:
            cibles = [fichier(str(profil or ""))]
        for cible in cibles:
            try:
                cible.unlink()
            except FileNotFoundError:
                pass
        return True
    except Exception:
        return False


def _empreinte_association(profil):
    # L'association chiffrée inclut aussi le serveur. Ne conserver ni clé ni adresse.
    import hashlib
    return hashlib.sha256(fichier(profil).read_bytes()).digest()


def _pieces(appareils, domaine):
    prefixe = _TYPES[domaine][0] + " "
    return {a[len(prefixe):]: i for a, i in appareils.items()
            if a.startswith(prefixe) and re.fullmatch(domaine + r"\.[a-z0-9_]+", i or "")}


def _reponse_piece(choix, textes, *, verifier_mention=False):
    _, _, _, pieces = choix
    noms = set()
    for texte in textes:
        t = re.sub(r"[, ]+(?:stp|svp|s'il te plait|s'il vous plait)$", "", normaliser(texte or ""))
        if not t:
            continue
        sans = re.sub(r"^(?:(?:dans |de |pour )?(?:la |le |l'|les )|du |des |dans )", "", t)
        possibles = {x for x in (t, sans) if x in pieces and x}
        if verifier_mention:
            if possibles:
                return True
            continue
        if (len(possibles) != 1 or re.search(r"\b(?:oui|non|annule|stop|rien|aucun|aucune|pas|jamais|ou|et|puis|partout|toutes?|tous)\b", t)
                or re.match(_PREFIXE + _ACTIONS, t)):
            return None
        noms.update(possibles)
    return next(iter(noms)) if len(noms) == 1 else None


def completer_piece(choix, textes):
    import jarvis_nature
    if any(normaliser(x) in {"non", "annule", "stop", "rien"} or jarvis_nature.annule(x) for x in textes if x):
        return "D'accord, j'annule la demande pour la maison."
    piece = _reponse_piece(choix, textes)
    if piece:
        return commande(choix[0], precision=(choix, piece)) or "Association indisponible. Je n'ai rien changé."
    if _reponse_piece(choix, textes, verifier_mention=True):
        return "Je ne peux pas identifier une seule pièce. Je n'ai rien changé."
    return None


def _association():
    """(profil, appareils associés) ; ({} si rien n'est associé)."""
    try:
        import jarvis_mails
        profil = str(jarvis_mails.profil_actif() or "")
        return profil, (charger(profil)["appareils"] if fichier(profil).is_file() else {})
    except Exception:
        return None, {}


def commande(texte, *, signaler_absence=False, demander_piece=None, precision=None):
    """2.23 (n° 135, 136) : deux ordres dans la phrase, « rallume-la », petites fautes, et des réponses bien dites."""
    import time
    k = dict(signaler_absence=signaler_absence, demander_piece=demander_piece, precision=precision)
    s = normaliser(texte)
    if not re.search(r"lum|etei|ettei|coupe|active|" + _TYPE, s):
        return _commande(texte, **k)
    profil, appareils = _association()
    if not appareils:
        return _commande(texte, **k)
    for faux, vrai in _VARIANTES:
        s = re.sub(faux, vrai, s)
    deux = re.fullmatch(r"(.+?) (?:et|puis|et puis) (" + _VERBE_LUM + r" .+)", s)
    if deux and re.match(r"(?:jarvis[ ,]+)?" + _VERBE_LUM + r"\b", deux[1]):
        premier = _ORDRE.fullmatch(deux[1])
        second = re.sub(r"\b(?:celle|celui|celles|ceux)\b", ("la " if not premier or _NOMS[premier["objet"]] != "fan" else "le ") + (premier["objet"] if premier else "lumiere"), deux[2])
        if premier and _ORDRE.fullmatch(second):
            un, dit = _commande(deux[1], **k), None
            if un:
                dit = _commande(second, **k)
            if un and dit:
                return _bien_dit(un, appareils) + " " + _bien_dit(dit, appareils)
            if un:
                return _bien_dit(un, appareils)
    pronom = re.fullmatch(r"(?:jarvis[ ,]+)?(" + _VERBE_LUM + r")[- ](?:la|le|les)", s)
    if pronom:
        if _dernier["objet"] and _dernier["profil"] == profil and time.time() - _dernier["quand"] < 600:
            s = f"{pronom[1]} la {_dernier['objet']} {_dernier['piece']}".strip()
        else:
            return None
    vu = _ORDRE.fullmatch(s) or _VOLUME.fullmatch(_NIVEAU.sub("", s)) or _REGLER.fullmatch(_NIVEAU.sub("", s))
    if vu and not vu["piece"] and _NOMS[vu["objet"]] == "media_player":      # la seule télé associée
        seules = _pieces(appareils, "media_player")
        if len(seules) == 1:
            s = s.replace(vu["objet"], f"{vu['objet']} {next(iter(seules))}", 1)
    dit = _commande(s if pronom or s != normaliser(texte) else texte, **k)
    vu = _ORDRE.fullmatch(s) or _REGLER.fullmatch(_NIVEAU.sub("", s))
    if dit and vu and vu["piece"]:
        _dernier.update(objet=vu["objet"], piece=vu["piece"], quand=time.time(), profil=profil)
    return _bien_dit(dit, appareils) if isinstance(dit, str) else dit


def _commande(texte, *, signaler_absence=False, demander_piece=None, precision=None):
    t = _chiffres(re.sub(r"[, ]+(?:stp|svp|s'il te plait|s'il vous plait)$", "", normaliser(texte)))
    autre = _autres(t, signaler_absence)
    if autre is not _RIEN:
        return autre
    temperature = _temperature(t, signaler_absence)
    if temperature is not _RIEN:
        return temperature
    leger = bool(_UN_PEU.search(t))
    if leger:
        sans = " ".join(_UN_PEU.sub("", t).split())
        if _REGLER.fullmatch(sans) and re.match(_PREFIXE + r"(?:baisse|monte|augmente|diminue|tamise)", sans):
            t = sans
        else:
            leger = False
    n = _NIVEAU.search(t)
    base = t[:n.start()] if n else t
    m = _ORDRE.fullmatch(base)
    vol = _VOLUME.fullmatch(base) if n and n[2] else None
    inventaire = _LISTE.fullmatch(t)
    regler = None if (m or vol) else _REGLER.fullmatch(base)
    if regler and _NOMS[regler["objet"]] != "light":
        regler = None                                # la télé, le ventilateur : aux autres modules, comme avant
    toutes = None if n else _TOUTES.fullmatch(t)
    if toutes and (toutes["objet"] not in _NOMS or not (toutes["tout"] or toutes["ou"]) or _NOMS[toutes["objet"]] == "media_player"):
        toutes = None
    etat = None if (m or vol or regler or n) else _ETAT.fullmatch(t)
    seule = None if (m or vol or regler or toutes or etat or inventaire or n) else _PIECE.fullmatch(t)
    if not (m or vol or inventaire or regler or toutes or etat or seule):
        return None
    import jarvis_mails
    try:
        profil = str(jarvis_mails.profil_actif() or "")
        present = fichier(profil).is_file()
    except Exception:
        present = False
    if seule and not present:
        return None
    import jarvis_enfant, jarvis_extras
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return None if seule else "Le pilotage de la maison est réservé au profil adulte associé."
    try:
        if not present:
            return None                              # rien d'associé : voir sans_association, en fin d'aiguillage
        if precision:
            choix, piece_dite = precision
            if profil != choix[1] or _empreinte_association(profil) != choix[2]:
                return "L'association a changé. Je n'ai rien fait."
        cfg = charger(profil)
        appareils = cfg["appareils"]
        if inventaire:
            return _inventaire(cfg)
        if seule:
            alias = "lumiere " + seule["piece"]
            if not re.fullmatch(r"light\.[a-z0-9_]+", appareils.get(alias) or ""):
                return None
            return _agir(cfg, alias, appareils[alias], "light", seule["action"].lstrip("r").startswith(("allum", "activ")))[1]
        if m and toutes:                             # « les lumières de la maison » : une pièce nommée ainsi, sinon toutes
            if (_TYPES[_NOMS[m["objet"]]][0] + " " + (m["piece"] or "")) in appareils:
                toutes = None
            else:
                m = None
        trouve = m or vol or regler or toutes or etat
        obj = trouve["objet"]
        domaine = _NOMS[obj]
        piece = None if trouve is toutes else trouve["piece"]
        if etat and domaine == "media_player" and not piece:
            return None                              # « la télé est allumée ? » sans pièce : au module des télés
        if domaine == "media_player" and not any(k.startswith("media_player.") for k in appareils.values()):
            return None
        if toutes:
            allumer = toutes["action"].lstrip("r").startswith(("allum", "activ"))
            cibles = sorted((a, i) for a, i in appareils.items() if re.fullmatch(domaine + r"\.[a-z0-9_]+", i or ""))
            if not cibles:
                return "Aucun appareil de ce type n'est associé. Je n'ai rien changé."
            faits, rates = [], []
            for alias, ident in cibles:
                try:
                    ok = _agir(cfg, alias, ident, domaine, allumer)[0]
                except Exception:
                    ok = False
                (faits if ok else rates).append(alias)
            texte = ((("Allumage confirmé : " if allumer else "Extinction confirmée : ") + ", ".join(faits) + ".") if faits else "")
            return (texte + (" Non confirmé : " + ", ".join(rates) + "." if rates else "")).strip()
        if not piece and precision:
            if _empreinte_association(profil) != choix[2] or _pieces(appareils, domaine) != choix[3]:
                return "La liste des appareils a changé. Je n'ai rien fait."
            piece = piece_dite
        if not piece:
            if demander_piece and not etat and domaine in ("light", "fan", "switch", "media_player"):
                pieces = _pieces(appareils, domaine)
                if pieces and demander_piece((texte, profil, _empreinte_association(profil), pieces)):
                    return "Dans quelle pièce ?"
            return "Dans quelle pièce ? Précise la pièce avec ta commande."
        alias = _TYPES[domaine][0] + " " + piece
        ident = appareils.get(alias)
        if not ident or not re.fullmatch(domaine + r"\.[a-z0-9_]+", ident):
            if _PAS_LA_MAISON.search(t):
                return None                          # « la lumière du clavier » : pas un appareil de la maison
            return "Cet appareil n'est pas associé sous ce nom. Je n'ai rien changé."
        if etat:
            e = _etat(cfg, ident)["state"]
            accord = "" if domaine == "fan" else "e"
            if e in _ALLUME:
                return f"D'après Home Assistant, {alias} est allumé{accord}."
            if e == "off":
                return f"D'après Home Assistant, {alias} est éteint{accord}."
            return f"Home Assistant répond pour {alias}, mais je ne sais pas lire son état."
        if regler and not n:
            if regler["verbe"].startswith(("baisse", "diminue", "tamise", "monte", "augmente")):
                return _varier(cfg, alias, ident, regler["verbe"].startswith(("monte", "augmente")), leger)
            return "Dis-moi le niveau voulu en pour cent, par exemple 30 %. Je n'ai rien changé."
        allumer = bool(regler or (m and m["action"].lstrip("r").startswith(("allum", "activ"))))
        return _agir(cfg, alias, ident, domaine, allumer, n, bool(vol))[1]
    except Exception:
        return "Je n'ai pas pu confirmer la commande auprès de Home Assistant."


def sans_association(texte):
    """2.17 : en toute fin d'aiguillage (jarvis_appareils), quand rien d'autre n'a pris la demande : un ordre ou une
    question sur une lumière, un ventilateur ou une prise alors que ce profil n'a rien associé. La phrase à dire, ou None.
    Pareil pour l'aspirateur (« renvoie l'aspirateur à sa base » partait sinon vers l'IA, qui ne peut rien y faire)."""
    t = re.sub(r"[, ]+(?:stp|svp|s'il te plait|s'il vous plait)$", "", normaliser(texte))
    if _ASPI_LANCER.fullmatch(t) or _ASPI_RENTRER.fullmatch(t) or _ASPI_ARRETER.fullmatch(t) or _ASPI_ETAT.fullmatch(t):
        try:
            import jarvis_mails
            if fichier(str(jarvis_mails.profil_actif() or "")).is_file():
                return None
        except Exception:
            return None
        return "Aucun aspirateur n'est associé à ce profil : je ne peux pas le piloter pour l'instant. Je n'ai rien changé."
    if _piece_temperature(t) is not None:            # la température d'une pièce, sans rien d'associé
        dit = _temperature(t, signaler_absence=True)
        return None if dit is _RIEN else dit
    n = _NIVEAU.search(t)
    base = t[:n.start()] if n else t
    toutes = _TOUTES.fullmatch(t)
    if toutes and (toutes["objet"] not in _NOMS or not (toutes["tout"] or toutes["ou"])):
        toutes = None
    trouve = toutes or _ORDRE.fullmatch(base) or _REGLER.fullmatch(base) or _ETAT.fullmatch(t)
    if not trouve or _NOMS[trouve["objet"]] == "media_player" or _PAS_LA_MAISON.search(t):
        return None
    piece_courte = (not toutes and _ORDRE.fullmatch(base) and
                    re.fullmatch(r"(?:salon|bureau|cuisine|chambre|garage|entree|couloir|terrasse|jardin|salle de bain)",
                                 trouve["piece"] or ""))
    if not toutes and trouve["piece"] and not piece_courte and not _AVEC_PIECE.search(t):
        return None                                  # « la prise en charge de… » : pas une pièce
    try:
        import jarvis_mails
        if fichier(str(jarvis_mails.profil_actif() or "")).is_file():
            return None
    except Exception:
        return None
    return ("Aucun appareil de la maison n'est associé à ce profil : je ne peux ni piloter ni consulter de lumière, "
            "de ventilateur ou de prise pour l'instant. Je n'ai rien changé. "
            "Pour en associer avec Home Assistant, la commande est « configure Home Assistant ».")


def associer():
    """Configuration volontaire depuis le PC. Un échec après le contrôle du profil adulte laisse le code de diagnostic
    « maison_erreur » (rien d'autre : ni adresse, ni jeton, ni message), puis la même erreur qu'avant."""
    etape = {"adulte": False}
    try:
        return _associer(etape)
    except Exception:
        if etape["adulte"]:
            diagnostic("association", "maison_erreur")
        raise


def _associer(etape):
    _verifier_contexte()
    """Configuration volontaire depuis le PC, sans transmettre de jeton dans la ligne de commande."""
    import getpass
    import jarvis_assistants, jarvis_mails, jarvis_enfant, jarvis_extras
    if jarvis_enfant.actif() or jarvis_extras.invite():
        raise ValueError("Profil adulte requis.")
    etape["adulte"] = True
    profil = str(jarvis_mails.profil_actif() or "")
    chemin = fichier(profil)
    url = input("Adresse de votre serveur Home Assistant (https://… ou, sur le réseau local, http://…:8123) : ").strip()
    origine(url)
    cfg = {"url": url, "jeton": getpass.getpass("Jeton Home Assistant : "), "appareils": {}}
    disponibles = sorted(e["entity_id"] for e in appel(cfg, "states")
                         if (e["entity_id"].split(".")[0] in _TYPES or e["entity_id"].split(".")[0] in _AUTRES_TYPES
                             # 2.17 : capteurs de température (lecture seule), et aucun autre capteur
                             or (e["entity_id"].split(".")[0] == "sensor"
                                 and (e.get("attributes") or {}).get("device_class") == "temperature"))
                         and e["state"] not in ("unknown", "unavailable")
                         # 2.19 : même filtre que les réglages, sur l'identifiant et le nom affiché
                         and not interdit(e["entity_id"], (e.get("attributes") or {}).get("friendly_name")))
    for j, ident in enumerate(disponibles, 1):
        print(j, ident)
    print("Associez uniquement des appareils sans danger. Aucune serrure, chauffage, alarme ou prise critique.")
    print("Les appareils dont le nom évoque le chauffage, la cuisson, un accès ou la sécurité ne sont pas proposés.")
    while True:
        choix = input("Numéro à ajouter, ou Entrée pour terminer : ").strip()
        if not choix:
            break
        if not choix.isdigit() or not 1 <= int(choix) <= len(disponibles):
            continue
        ident = disponibles[int(choix)-1]
        domaine = ident.split(".")[0]
        piece = normaliser(input("Nom de pièce distinctif (ex. salon, cuisine) : "))
        alias = ("temperature" if domaine == "sensor" else _AUTRES_TYPES.get(domaine) or _TYPES[domaine][0]) + " " + piece
        if not piece or alias in cfg["appareils"]:
            print("Pièce absente ou déjà utilisée pour ce type.")
            continue
        cfg["appareils"][alias] = ident
        print(alias, "→", ident)
    if not cfg["appareils"] or input("Enregistrer et remplacer les associations de ce profil ? (oui) : ").strip().lower() != "oui":
        return
    chiffre = jarvis_assistants.chiffrer_cle(json.dumps(cfg))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(dir=chemin.parent, delete=False) as f:
        f.write(chiffre.encode("ascii"))
    os.replace(f.name, chemin)
    print("Associations enregistrées.")


if __name__ == "__main__":
    associer()

