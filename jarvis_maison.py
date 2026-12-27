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
# 2.24 : une télé et une enceinte de la même pièce ont chacune leur nom (« tele salon », « enceinte salon »). Avant, les deux
# s'appelaient « tele <pièce> » : ces associations restent valables, et le type lu sur l'appareil évite de viser l'autre.
_TELES, _ENCEINTES = ("tv", "projector"), ("speaker", "receiver")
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
_OBJETS = {"lumiere": "la lumière", "ventilateur": "le ventilateur", "prise": "la prise", "tele": "la télé", "enceinte": "l'enceinte",
           "porte": "la porte", "fenetre": "la fenêtre", "humidite": "l'humidité", "batterie": "la batterie", "mouvement": "le capteur de mouvement", "presence": "le capteur de présence"}


def nom_dit(alias):
    """Le nom d'un appareil associé, avec son article et ses accents ; les noms choisis par la personne restent tels quels."""
    objet, _, piece = str(alias).partition(" ")
    if objet not in _OBJETS:
        return str(alias)
    if not piece:
        return _OBJETS[objet]
    if piece in _ARTICLES:
        return f"{_OBJETS[objet]} {_ARTICLES[piece]}"
    if objet == "batterie" and piece.partition(" ")[0] in ("capteur", "detecteur") and piece.partition(" ")[2] in _ARTICLES:
        return f"la batterie du {'capteur' if piece[0] == 'c' else 'détecteur'} {_ARTICLES[piece.partition(' ')[2]]}"
    m = re.match(r"(chambre|bureau) (.+)$", piece)
    return f"{_OBJETS[objet]} {_ARTICLES[m[1]]} {m[2]}" if m else f"{_OBJETS[objet]} « {piece} »"


def nom_media(classe, piece, actuel=None):
    """2.24 : (type, pièce) du nom vocal d'une télé ou d'une enceinte à associer. Le type vient de Home Assistant ; s'il ne le
    dit pas, « enceinte salon » écrit comme pièce le précise, sinon le type déjà choisi, sinon « tele » comme avant."""
    if classe not in _TELES and piece.startswith("enceinte "):
        return "enceinte", piece[len("enceinte "):]
    return ("enceinte" if classe in _ENCEINTES else "tele" if classe in _TELES else actuel or "tele"), piece


_CONTRAIRE, _INCONNU = "contraire", "inconnu"


def _genre_lu(etat, alias, genre):
    """2.24 : l'appareil lu est-il du type demandé (« tele » ou « enceinte ») ? _CONTRAIRE si Home Assistant dit que non ;
    _INCONNU s'il ne le dit pas et que le nom ne correspond pas non plus (« l'enceinte » pour un ancien « tele salon ») ; sinon ""."""
    classe = etat.get("attributes", {}).get("device_class")
    if genre and classe in (_TELES if genre == "enceinte" else _ENCEINTES):
        return _CONTRAIRE
    return _INCONNU if genre == "enceinte" and not alias.startswith("enceinte ") and classe not in _ENCEINTES else ""


def _dire_contraire(alias, genre):
    if genre == "tele":
        return f"Sous ce nom, c'est une enceinte qui est associée, pas une télé. Pour elle, dis « {nom_dit('enceinte ' + alias.partition(' ')[2])} »."
    if alias.startswith("enceinte "):
        return f"D'après Home Assistant, {alias} est en fait une télé. Vérifie son nom dans les réglages, partie Home Assistant."
    return f"Sous ce nom, c'est {alias} qui est associée, pas une enceinte."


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


class SansReponse(TimeoutError):
    """2.24 : l'ordre est parti, mais Home Assistant n'a pas répondu à temps. Il ne faut pas le renvoyer."""


def appel(cfg, chemin, donnees=None):
    """Serveur choisi lors de l'association. Pas de redirection, proxy ou nouvel essai d'écriture."""
    _verifier_contexte()
    client = _connexion(cfg["url"])
    try:
        client.request("GET" if donnees is None else "POST", "/api/" + chemin,
                       body=None if donnees is None else json.dumps(donnees).encode(),
                       headers={"Authorization": "Bearer " + cfg["jeton"], "Content-Type": "application/json"})
        try:
            rep = client.getresponse()
            if rep.status != 200:
                raise OSError("Réponse du serveur domotique refusée.")
            return json.loads(rep.read(4_000_000))
        except TimeoutError as erreur:
            if donnees is None:
                raise
            raise SansReponse("Pas de réponse à temps.") from erreur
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
def _agir(cfg, alias, ident, domaine, allumer, n=None, vol=False, genre=None, confirme=False):
    """(confirmé ou non, phrase). Un seul ordre, relu ensuite sur l'appareil. genre : « tele » ou « enceinte » si l'appareil
    lu doit être de ce type ; sinon aucun ordre, et (None, _CONTRAIRE ou _INCONNU). confirme : la personne a dit « oui » au doute."""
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
    doute = _genre_lu(avant, alias, genre)
    if doute == _CONTRAIRE or doute and not confirme:
        return None, doute
    if domaine == "media_player" and allumer and not n:
        import jarvis_maison_tele
        refus = jarvis_maison_tele.refus_allumer(avant, alias)
        if refus:
            return False, refus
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
    if domaine == "media_player" and genre == "tele":
        import jarvis_maison_tele
        apres = jarvis_maison_tele.allumee_ou_eteinte(cfg, ident, allumer, apres)
    if apres["state"] not in (_ALLUME if allumer else ("off",)):
        return _bilan(False), "L'appareil n'a pas confirmé le changement."
    return _bilan(True), alias + (" : allumage confirmé." if allumer else " : extinction confirmée.")


def _inventaire(cfg):
    """2.17 : la liste dit aussi quels appareils répondent en ce moment (une seule lecture, aucun ordre)."""
    appareils = cfg["appareils"]
    texte = "Appareils associés à Home Assistant : " + ", ".join(sorted(appareils)) + "."
    if any(a.partition(" ")[0] in CAPTEURS for a in appareils):
        texte += " Les capteurs sont en lecture seule."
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


# 2.24 : l'état d'un volet ou d'un aspirateur arrive souvent une ou deux secondes après l'ordre. S'il n'est pas encore à jour, il
# est RELU quelques fois (jamais un second ordre), pendant 2 secondes au plus, une seule fois pour « tous les volets ». Un
# appareil confirmé dès la première lecture n'attend rien ; lumières, prises et télés ne sont pas concernées.
_RELIRE, _RELIRE_MAX = (0.4, 0.6, 1.0), 2.5


class _Envoye:
    """Un ordre transmis dont le résultat reste à lire. lire() : (fait, phrase, confirmé), ou None si l'état n'a pas suivi."""
    def __init__(self, alias, lire, echec, repondu):
        self.lire = lire
        self.echec = f"{alias} : ordre transmis, mais " + ("" if repondu else "Home Assistant n'a pas répondu à temps et ") + echec


def _envoyer(cfg, chemin, params):
    """L'ordre, une seule fois. False si Home Assistant n'a pas répondu à temps : il a pu l'exécuter, on ne le renvoie pas."""
    try:
        appel(cfg, chemin, params)
        return True
    except SansReponse:
        return False


def _conclure(ordres):
    """[(fait ou en cours, phrase)] : les réponses déjà connues, et celles des ordres transmis, relus sur l'appareil."""
    import time
    limite = time.monotonic() + _RELIRE_MAX
    lus = [None if isinstance(o, _Envoye) else (*o, None) for o in ordres]

    def relire(borne=None):
        for j, o in enumerate(ordres):
            if lus[j] is None and (borne is None or time.monotonic() < borne):
                try:
                    lus[j] = o.lire()
                except Exception:
                    pass                             # illisible pour l'instant : l'ordre, lui, est déjà parti
    relire()
    for pause in _RELIRE:
        if None not in lus or time.monotonic() + pause > limite:
            break
        time.sleep(pause)
        relire(limite)
    faits = []
    for o, lu in zip(ordres, lus):
        if isinstance(o, _Envoye) and (lu is None or lu[2]):
            _bilan(lu is not None)                   # « en mouvement » : ni confirmé ni échoué, aucun code
        faits.append((False, o.echec) if lu is None else lu[:2])
    return faits


@_suivi_erreur
def _ordre_volet(cfg, alias, ident, service, niveau=None):
    """Un seul ordre ; aucun si le volet est déjà dans l'état voulu ou ne sait pas le faire. (fait, phrase) ou _Envoye."""
    try:
        avant = _etat(cfg, ident)
    except Exception as erreur:
        erreur.rien_envoye = True
        raise
    if not _peut(avant, _PEUT_VOLET, service):
        return False, alias + " ne sait pas faire cela d'après Home Assistant. Je n'ai rien changé."
    if service == "open_cover" and avant["state"] == "open" or service == "close_cover" and avant["state"] == "closed":
        return True, alias + (" est déjà ouvert." if service == "open_cover" else " est déjà fermé.") + " Je n'ai rien changé."
    if service == "stop_cover" and avant["state"] not in ("opening", "closing"):
        return True, alias + " ne bouge pas. Je n'ai rien changé."
    params = {"entity_id": ident}
    if niveau is not None:
        params["position"] = niveau
    repondu = _envoyer(cfg, "services/cover/" + service, params)
    voulu, encours, nom = (("open", "opening", "ouverture") if service == "open_cover" else ("closed", "closing", "fermeture"))

    def lire():
        apres = _etat(cfg, ident)
        etat, bouge = apres["state"], apres["state"] in ("opening", "closing")
        if service == "stop_cover":
            return None if bouge else (True, alias + " : arrêt confirmé.", True)
        if service == "set_cover_position":
            if apres.get("attributes", {}).get("current_position") == niveau:
                return True, f"{alias} : position confirmée à {niveau} pour cent.", True
            return (True, f"{alias} : en mouvement vers {niveau} pour cent, je n'ai pas attendu la fin.", False) if bouge else None
        if etat == voulu:
            return True, f"{alias} : {nom} confirmée.", True
        return (True, f"{alias} : {nom} en cours, je n'ai pas attendu la fin.", False) if etat == encours else None
    return _Envoye(alias, lire, "l'arrêt n'est pas confirmé." if service == "stop_cover" else "la position demandée n'est pas confirmée."
                   if service == "set_cover_position" else "l'appareil n'a pas confirmé le changement.", repondu)


def _volet(cfg, alias, ident, service, niveau=None):
    """(fait ou en cours, phrase) pour un volet."""
    return _conclure([_ordre_volet(cfg, alias, ident, service, niveau)])[0]


@_suivi_erreur
def _ordre_aspirateur(cfg, alias, ident, service):
    avant = _etat(cfg, ident)
    if not _peut(avant, _PEUT_ASPI, service):
        return False, alias + " ne sait pas faire cela d'après Home Assistant. Je n'ai rien changé."
    if avant["state"] == "error":
        return False, alias + " signale une erreur. Je n'ai rien lancé."
    deja = {"start": ("cleaning",), "return_to_base": ("docked", "returning"), "stop": ("docked", "idle"), "pause": ("paused", "docked", "idle")}[service]
    if avant["state"] in deja:
        return True, f"{alias} {_ETATS_ASPI.get(avant['state'], 'est déjà dans cet état')} déjà. Je n'ai rien changé."
    depart = avant["state"]
    repondu = _envoyer(cfg, "services/vacuum/" + service, {"entity_id": ident})
    attendus = {"start": ("cleaning",), "return_to_base": ("returning", "docked"), "stop": ("idle", "docked", "returning"), "pause": ("paused",)}[service]

    def lire():
        apres = _etat(cfg, ident)["state"]           # l'état d'avant l'ordre ne prouve rien (arrêt pendant le retour à la base)
        return (True, f"{alias} : confirmé, il {_ETATS_ASPI[apres]}.", True) if apres in attendus and apres != depart else None
    return _Envoye(alias, lire, "l'appareil n'a pas confirmé le changement.", repondu)


def _aspirateur(cfg, alias, ident, service):
    return _conclure([_ordre_aspirateur(cfg, alias, ident, service)])[0][1]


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
                    ordres = []
                    for alias, ident in cibles:
                        if actuel["appareils"].get(alias) != ident:
                            ordres.append((False, alias + " n'est plus associé."))
                            continue
                        try:
                            ordres.append(_ordre_volet(actuel, alias, ident, service, niveau))
                        except Exception as erreur:
                            ordres.append((False, alias + (" : non confirmé, état illisible, aucun ordre envoyé."
                                                           if getattr(erreur, "rien_envoye", False) else " : non confirmé.")))
                    return " ".join(dit for _, dit in _conclure(ordres))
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


# ---------- 2.24 : autres capteurs associés (humidité, batterie, mouvement, présence, porte, fenêtre) ----------
# LECTURE SEULE, comme la température : aucun de ces capteurs n'a de chemin vers un ordre. Profil adulte, capteur explicitement
# associé sous le nom « <type> <pièce> », et type, unité et valeur vérifiés à chaque lecture. Un état absent est dit absent :
# jamais « fermé », « personne » ou « zéro » à la place. Un mouvement n'est jamais présenté comme une présence certaine.
_CLASSES_LUES = {("sensor", "humidity"): ("humidite",), ("sensor", "battery"): ("batterie",), ("binary_sensor", "battery"): ("batterie",),
                 ("binary_sensor", "motion"): ("mouvement",), ("binary_sensor", "occupancy"): ("presence",), ("binary_sensor", "presence"): ("presence",),
                 ("binary_sensor", "door"): ("porte",), ("binary_sensor", "window"): ("fenetre",),
                 ("binary_sensor", "opening"): ("porte", "fenetre")}      # « opening » ne dit pas lequel : la personne le précise
CAPTEURS = ("humidite", "batterie", "mouvement", "presence", "porte", "fenetre")
_SANS_ETAT = {"humidite": "je ne connais pas la mesure", "batterie": "je ne connais pas son niveau", "mouvement": "je ne sais pas si quelque chose bouge",
              "presence": "je ne sais pas si quelqu'un est là", "porte": "je ne sais pas si elle est ouverte ou fermée", "fenetre": "je ne sais pas si elle est ouverte ou fermée"}
_MANQUE = {"humidite": "d'humidité", "batterie": "de batterie", "mouvement": "de mouvement", "presence": "de présence ni de mouvement",
           "porte": "d'ouverture de porte", "fenetre": "d'ouverture de fenêtre"}


def types_capteur(ident, attributs):
    """Les types vocaux possibles d'un capteur que Jarvis sait lire, d'après ce que Home Assistant annonce ; () sinon."""
    domaine = str(ident).split(".")[0]
    if domaine == "sensor" and attributs.get("unit_of_measurement") != "%":
        return ()
    classe = attributs.get("device_class")
    return _CLASSES_LUES.get((domaine, classe), ()) if isinstance(classe, str) else ()


def _sans_porte(texte):
    return re.sub(r"(?<![a-z])portes?(?![a-z])", " ", normaliser(texte))


def interdit_lecture(ident, nom=""):
    """Pour ces capteurs SEULEMENT, et en lecture : le mot « porte » est admis. Tout le reste de INTERDIT s'applique (garage,
    portail, serrure, alarme, gaz…). Le filtre des appareils pilotés, lui, ne change pas."""
    return bool(INTERDIT.search(_sans_porte(str(ident) + " " + str(nom or ""))))


def nom_capteur(types, piece, actuel=None):
    """(type, pièce) du nom vocal d'un capteur à associer. ValueError si Home Assistant ne dit pas porte ou fenêtre."""
    for genre in types:
        if piece.startswith(genre + " "):
            return genre, piece[len(genre) + 1:]
    if len(types) == 1:
        return types[0], piece
    if actuel in types:
        return actuel, piece
    raise ValueError("Ce capteur ne dit pas s’il est sur une porte ou une fenêtre. Écrivez par exemple « porte entrée » ou « fenêtre salon ».")


_DE = r"(?:dans (?:le |la |l'|les |ma |mon |mes |notre )?|du |de la |de l'|des |de |d'|au |a la |a l'|(?=chez (?:moi|nous)))"
_P = _DE + r"(?P<piece>[a-z0-9' -]+?)"
_IL_Y_A = r"(?:il y a|y a[- ]t[- ]il)"
_OU_TOUT = r"(?P<tout> (?:de la maison|de l'appartement|du logement|chez (?:moi|nous)|a la maison))"
_QUESTIONS = tuple((genre, re.compile(r"^(?:jarvis[ ,]+)?(?:dis[- ]moi )?(?:(?:si |est[- ]ce que |est[- ]ce qu'))?" + motif + r"(?: en ce moment| actuellement| maintenant)?$")) for genre, motif in (
    ("humidite", r"(?:quel(?:le)? est |c'est quoi |donne[- ]moi )?(?:l'|(?:le |un )?(?:taux|niveau|pourcentage) d')?humidite " + _P),
    ("humidite", r"quel (?:taux|niveau|pourcentage) d'humidite (?:il y a |y a[- ]t[- ]il )?" + _P),
    ("humidite", r"(?:il y a |y a[- ]t[- ]il )?(?:combien d'|quel(?:le)? )humidite (?:il y a |y a[- ]t[- ]il )?" + _P),
    ("batterie", r"(?:la |le (?:niveau|pourcentage) de (?:la )?)batterie " + _P + r" est (?:faible|basse|vide|presque vide|bonne|pleine|a combien)"),
    ("batterie", r"(?:quel(?:le)? est |donne[- ]moi )?(?:la |(?:le |l')?(?:niveau|etat|charge|pourcentage) de (?:la )?)?batterie " + _P),
    ("batterie", r"combien (?:de batterie )?(?:il )?(?:reste|a)(?:[- ]t[- ]il)?(?: de batterie)? " + _P),
    ("mouvement", _IL_Y_A + r" (?:du|un|des) mouvements? " + _P),
    ("mouvement", r"(?:ca|quelque chose) bouge " + _P),
    ("mouvement", r"le (?:capteur|detecteur)(?: de mouvement)? " + _P + r" (?:detecte|voit|capte)(?:[- ]t[- ]il)?(?: quelque chose| un mouvement| du mouvement)?"),
    ("presence", _IL_Y_A + r" (?:quelqu'un|du monde|une presence) " + _P),
    ("presence", r"quelqu'un est " + _P),
    ("presence", r"(?:le |la |l')(?P<piece>[a-z0-9' -]+?) est (?:occupee?|vide|inoccupee?)"),
    ("ouverture", r"(?:(?:j'ai|on a|quelqu'un a) laisse )?(?:la |ma )(?P<objet>porte|fenetre)(?: " + _P + r")?(?: (?:est|reste)(?:[- ]elle)?)?(?: restee)?(?: bien| encore| toujours)? (?:ouverte|fermee)"),
    ("ouvertures", r"quelles (?P<objet>porte|fenetre)s" + _OU_TOUT + r"? (?:sont|restent)(?: encore| toujours)? (?:ouvertes|fermees)"),
    ("ouvertures", r"(?:toutes )?les (?P<objet>porte|fenetre)s" + _OU_TOUT + r"? (?:sont|restent)(?:[- ]elles)?(?: bien| encore| toujours| toutes)? (?:ouvertes|fermees)"),
    ("ouvertures", _IL_Y_A + r" (?:une |des )(?P<objet>porte|fenetre)s? (?:encore |restees? )?ouvertes?" + _OU_TOUT + "?"),
))
_MOTS_VIDES = {"le", "la", "les", "l", "du", "de", "des", "d", "au", "a", "ma", "mon", "mes", "notre"}
_MOTS_CAPTEUR = {"capteur", "detecteur", "sonde"}


def _cle_piece(piece, genre):
    """« la salle de bain » et « salle de bain » : le même nom. Pour une batterie, « capteur de l'entrée » vaut « entrée »."""
    mots = [m for m in re.split(r"[ '-]+", piece) if m and m not in _MOTS_VIDES]
    return " ".join([m for m in mots if m not in _MOTS_CAPTEUR] if genre == "batterie" else mots)


def _question_capteur(t):
    """(type, pièce ou None, toute la maison ?) ou None."""
    for genre, motif in _QUESTIONS:
        m = motif.fullmatch(t)
        if m:
            g = m.groupdict()
            if genre == "ouverture":
                return g["objet"], g["piece"], False
            if genre == "ouvertures":
                # « quelles fenêtres sont ouvertes » sans lieu : celles de Windows, comme avant
                return None if g["objet"] == "fenetre" and not g["tout"] else (g["objet"], None, True)
            piece = re.sub(r"^chez (?:moi|nous)$", "maison", g["piece"].strip())
            return genre, piece, piece in _TOUTE_LA_MAISON
    return None


def _lire_capteur(cfg, alias, ident, quelquun=False):
    """(état : « on », « off », nombre, ou None si rien de sûr, phrase). Une seule lecture. OSError : serveur injoignable."""
    genre, nom = alias.partition(" ")[0], nom_dit(alias)
    rien = None, f"{nom} : aucun état disponible, {_SANS_ETAT[genre]}"
    try:
        e = appel(cfg, "states/" + ident)
    except OSError as erreur:
        if type(erreur) is OSError and erreur.errno is None:         # le serveur répond, mais refuse : capteur supprimé, par exemple
            return rien
        raise
    a = e.get("attributes") if isinstance(e, dict) else None
    if (not isinstance(a, dict) or e.get("entity_id") != ident or e.get("state") in (None, "", "unavailable", "unknown")
            or a.get("restored") or a.get("assumed_state")):         # « restauré » ou « supposé » : pas une mesure
        return rien
    if genre not in types_capteur(ident, a) or interdit_lecture(ident, a.get("friendly_name")):
        return None, f"{nom} : Home Assistant n'annonce plus un capteur de ce type, je ne lis pas sa valeur"
    etat = e["state"]
    if ident.startswith("sensor."):
        try:
            valeur = float(etat)
        except (TypeError, ValueError):
            return rien
        if not 0 <= valeur <= 100:                    # écarte aussi « nan »
            return rien
        dit = f"{valeur:.1f}".rstrip("0").rstrip(".").replace(".", ",") + " pour cent"
        return valeur, nom + (" est de " if genre == "humidite" else " est à ") + dit
    if etat not in ("on", "off"):
        return rien
    actif = etat == "on"
    if genre in ("porte", "fenetre"):
        return etat, nom + (" est ouverte" if actif else " est fermée")
    if genre == "batterie":
        return etat, nom + (" est signalée faible" if actif else " n'est pas signalée faible")
    if genre == "mouvement":
        return etat, nom + (" détecte un mouvement" + (", ce qui ne prouve pas que quelqu'un est là" if quelquun else "") if actif else
                            " ne détecte aucun mouvement" + (", mais quelqu'un peut être là sans bouger" if quelquun else ""))
    return etat, nom + (" indique une présence" if actif else " n'indique aucune présence") + (", sans certitude" if quelquun else "")


def _capteurs(t, signaler_absence=False):
    """La réponse d'un capteur associé : la phrase à dire, None (reconnue mais laissée aux autres modules), ou _RIEN."""
    question = _question_capteur(t)
    if question is None:
        return _RIEN
    genre, piece, partout = question
    connue = (partout or piece is not None and bool(_PIECES_MAISON.fullmatch(piece))) if genre != "batterie" else (
        piece.split(" ")[0] in _MOTS_CAPTEUR)         # « la batterie du téléphone », « du PC » : pas ici
    absent = f"Aucun capteur {_MANQUE[genre]} n'est associé à ce profil : je ne peux pas répondre pour l'instant."
    manque = absent if signaler_absence and connue else None if connue else _RIEN
    import jarvis_mails, jarvis_enfant, jarvis_extras
    try:
        profil = str(jarvis_mails.profil_actif() or "")
        if not fichier(profil).is_file():
            return manque
    except Exception:
        return ("Je n'ai pas pu vérifier les appareils associés à ce profil." if signaler_absence else None) if connue else _RIEN
    try:
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return "Le pilotage de la maison est réservé au profil adulte associé." if connue else _RIEN
        cfg = charger(profil)
        genres = ("presence", "mouvement") if genre == "presence" else (genre,)
        tous = [(a, i) for g in genres for a, i in sorted(cfg["appareils"].items())
                if a.startswith(g + " ") and re.fullmatch(r"(?:binary_)?sensor\.[a-z0-9_]+", i or "")]
    except Exception:
        return "Je n'ai pas pu lire les appareils associés à ce profil." if connue else _RIEN
    if partout:
        cibles = tous
    elif piece is None:                               # « la porte est ouverte ? » : la seule associée, sinon laquelle ; une fenêtre
        if genre != "porte" or not tous:              # sans pièce peut être celle d'un logiciel : aux autres modules
            return _RIEN
        if len(tous) > 1:
            return "Quelle porte ? Capteurs associés : " + ", ".join(nom_dit(a) for a, _ in tous) + "."
        cibles = tous
    else:
        cibles = [x for x in tous if x[0].partition(" ")[2] == piece]
        cibles = cibles or [x for x in tous if _cle_piece(x[0].partition(" ")[2], genre) == _cle_piece(piece, genre)]
        if any(sum(a.startswith(g + " ") for a, _ in cibles) > 1 for g in genres):
            return "Plusieurs capteurs correspondent : " + ", ".join(f"« {a} »" for a, _ in cibles) + ". Redis le nom exact."
    if not cibles:
        if not tous or not connue:
            return manque
        return f"Aucun capteur {_MANQUE[genre]} n'est associé sous ce nom. Capteurs associés : " + ", ".join(nom_dit(a) for a, _ in tous) + "."
    try:
        lus = [_lire_capteur(cfg, a, i, genre == "presence") for a, i in cibles]
    except Exception:                                 # serveur coupé : une seule attente, et aucun état inventé
        return f"Home Assistant ne répond pas : {_SANS_ETAT[genre] if len(cibles) == 1 else 'je ne connais aucun état'}."
    if partout and genre in ("porte", "fenetre"):
        noms = lambda etat: ", ".join(nom_dit(a) for (a, _), (e, _d) in zip(cibles, lus) if e == etat)
        listes = [(titre, noms(etat)) for titre, etat in (("ouvertes : ", "on"), ("fermées : ", "off"), ("état inconnu : ", None))]
        return (f"D'après Home Assistant, pour les {'portes' if genre == 'porte' else 'fenêtres'} associées, "
                + " ; ".join(titre + quoi for titre, quoi in listes if quoi) + ".")
    return "D'après Home Assistant, " + " ; ".join(dit for _, dit in lus) + "."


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
    pas = _PETIT_PAS if leger else _PAS
    voulu = min(100, actuel + pas) if monter else max(_PLANCHER, actuel - pas)
    if voulu <= actuel if monter else voulu >= actuel:   # 2.24 : à 2 %, « baisse » remontait au plancher de 5 %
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


def _pieces(appareils, domaine, objet=None):
    """{pièce: appareil}. Pour « l'enceinte » : les enceintes, puis les anciennes associations « tele <pièce> » sans enceinte
    à ce nom (le type lu sur l'appareil tranchera avant tout ordre)."""
    trouves = {}
    for prefixe in ("tele ", "enceinte ") if objet == "enceinte" else (_TYPES[domaine][0] + " ",):
        trouves.update({a[len(prefixe):]: i for a, i in appareils.items()
                        if a.startswith(prefixe) and re.fullmatch(domaine + r"\.[a-z0-9_]+", i or "")})
    return trouves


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
    if not re.search(r"lum|etei|ettei|coupe|active|samsung|\blg\b|\bhdmi\b|\bchaine\b|" + _TYPE, s):
        return _commande(texte, **k)
    profil, appareils = _association()
    if not appareils:
        return _commande(texte, **k)
    for faux, vrai in _VARIANTES:
        s = re.sub(faux, vrai, s)
    if precision is None and _pieces(appareils, "media_player", "tele"):       # 2.24 : télés Samsung, LG et autres
        import jarvis_maison_tele
        dit = jarvis_maison_tele.commande(_chiffres(s), appareils, profil)
        if dit:
            return _bien_dit(dit, appareils)
        autrement, dit = jarvis_maison_tele.reformuler(s, appareils)
        if dit:
            import jarvis_enfant, jarvis_extras
            return "Le pilotage de la maison est réservé au profil adulte associé." if jarvis_enfant.actif() or jarvis_extras.invite() else _bien_dit(dit, appareils)
        s = autrement or s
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
    devinee = False
    vu = _ORDRE.fullmatch(s) or _VOLUME.fullmatch(_NIVEAU.sub("", s)) or _REGLER.fullmatch(_NIVEAU.sub("", s))
    if vu and not vu["piece"] and _NOMS[vu["objet"]] == "media_player":      # la seule télé associée
        seules = _pieces(appareils, "media_player", vu["objet"])
        if len(seules) == 1:
            devinee = True
            s = s.replace(vu["objet"], f"{vu['objet']} {next(iter(seules))}", 1)
    dit = _commande(s if pronom or s != normaliser(texte) else texte, devinee=devinee, **k)
    vu = _ORDRE.fullmatch(s) or _REGLER.fullmatch(_NIVEAU.sub("", s))
    if dit and vu and vu["piece"]:
        _dernier.update(objet=vu["objet"], piece=vu["piece"], quand=time.time(), profil=profil)
    return _bien_dit(dit, appareils) if isinstance(dit, str) else dit


def _commande(texte, *, signaler_absence=False, demander_piece=None, precision=None, devinee=False):
    t = _chiffres(re.sub(r"[, ]+(?:stp|svp|s'il te plait|s'il vous plait)$", "", normaliser(texte)))
    autre = _autres(t, signaler_absence)
    if autre is not _RIEN:
        return autre
    temperature = _temperature(t, signaler_absence)
    if temperature is not _RIEN:
        return temperature
    capteur = _capteurs(t, signaler_absence)
    if capteur is not _RIEN:
        return capteur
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
        if domaine == "media_player" and not _pieces(appareils, domaine, obj):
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
            if _empreinte_association(profil) != choix[2] or _pieces(appareils, domaine, obj) != choix[3]:
                return "La liste des appareils a changé. Je n'ai rien fait."
            piece = piece_dite
        if not piece:
            if demander_piece and not etat and domaine in ("light", "fan", "switch", "media_player"):
                pieces = _pieces(appareils, domaine, obj)
                if pieces and demander_piece((texte, profil, _empreinte_association(profil), pieces)):
                    return "Dans quelle pièce ?"
            return "Dans quelle pièce ? Précise la pièce avec ta commande."
        alias, genre = _TYPES[domaine][0] + " " + piece, None
        if domaine == "media_player":
            # le type lu sur l'appareil doit être celui qui est dit : une association ancienne ou devenue fausse n'agit pas
            genre = "enceinte" if obj == "enceinte" else None if piece.startswith("enceinte ") else "tele"
            if obj == "enceinte" and "enceinte " + piece in appareils:
                alias = "enceinte " + piece
        ident = appareils.get(alias)
        if not ident or not re.fullmatch(domaine + r"\.[a-z0-9_]+", ident):
            if _PAS_LA_MAISON.search(t):
                return None                          # « la lumière du clavier » : pas un appareil de la maison
            return "Cet appareil n'est pas associé sous ce nom. Je n'ai rien changé."
        if etat:
            lu = _etat(cfg, ident)
            doute = _genre_lu(lu, alias, genre)
            if doute == _CONTRAIRE:
                return _dire_contraire(alias, genre)
            e = lu["state"]
            accord = "" if domaine == "fan" else "e"
            reserve = " Il ne dit pas si c'est une enceinte ou une télé." if doute else ""
            if e in _ALLUME:
                return f"D'après Home Assistant, {alias} est allumé{accord}." + reserve
            if e == "off":
                return f"D'après Home Assistant, {alias} est éteint{accord}." + reserve
            return f"Home Assistant répond pour {alias}, mais je ne sais pas lire son état."
        if regler and not n:
            if regler["verbe"].startswith(("baisse", "diminue", "tamise", "monte", "augmente")):
                return _varier(cfg, alias, ident, regler["verbe"].startswith(("monte", "augmente")), leger)
            return "Dis-moi le niveau voulu en pour cent, par exemple 30 %. Je n'ai rien changé."
        allumer = bool(regler or (m and m["action"].lstrip("r").startswith(("allum", "activ"))))
        fait, dit = _agir(cfg, alias, ident, domaine, allumer, n, bool(vol), genre)
        if fait is not None:
            return dit
        if dit == _CONTRAIRE:                        # « la télé » dite seule, aucune n'est associée ici : aux autres modules
            return None if devinee and genre == "tele" else _dire_contraire(alias, genre) + " Je n'ai rien changé."

        def quand_meme():
            # relu au moment d'agir, comme pour un volet : profil, mode invité et association ont pu changer
            try:
                if (jarvis_enfant.actif() or jarvis_extras.invite() or str(jarvis_mails.profil_actif() or "") != profil
                        or not fichier(profil).is_file()):
                    return "Je ne change rien : la demande venait d'un autre profil."
                actuel = charger(profil)
                if actuel["appareils"].get(alias) != ident:
                    return "L'association a changé. Je n'ai rien changé."
                fait, dit = _agir(actuel, alias, ident, domaine, allumer, n, bool(vol), genre, True)
                return _bien_dit(_dire_contraire(alias, genre) + " Je n'ai rien changé." if fait is None else dit, actuel["appareils"])
            except Exception:
                return "Je n'ai pas pu confirmer la commande auprès de Home Assistant."
        doute = f"Home Assistant ne dit pas si {alias} est une enceinte ou une télé."
        if _demander(quand_meme):
            return doute + f" C'est bien {alias} que tu veux ? Dis oui pour confirmer."
        return doute + f" Je n'ai rien changé. Si c'est bien elle, dis « {nom_dit(alias)} » dans ta commande."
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
    if _question_capteur(t):                         # un autre capteur, sans rien d'associé
        dit = _capteurs(t, signaler_absence=True)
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
    etats = appel(cfg, "states")
    classes = {e["entity_id"]: (e.get("attributes") or {}).get("device_class") for e in etats}
    disponibles = sorted(e["entity_id"] for e in etats
                         if (e["entity_id"].split(".")[0] in _TYPES or e["entity_id"].split(".")[0] in _AUTRES_TYPES
                             # 2.17 : capteurs de température (lecture seule), et aucun autre capteur
                             or (e["entity_id"].split(".")[0] == "sensor"
                                 and (e.get("attributes") or {}).get("device_class") == "temperature"))
                         and e["state"] not in ("unknown", "unavailable")
                         # 2.19 : même filtre que les réglages, sur l'identifiant et le nom affiché
                         and not interdit(e["entity_id"], (e.get("attributes") or {}).get("friendly_name")))
    types = {e["entity_id"]: types_capteur(e["entity_id"], e.get("attributes") or {}) for e in etats
             if e["state"] not in ("unknown", "unavailable") and not interdit_lecture(e["entity_id"], (e.get("attributes") or {}).get("friendly_name"))}
    disponibles = sorted(disponibles + [i for i, t in types.items() if t])      # 2.24 : capteurs, en lecture seule
    for j, ident in enumerate(disponibles, 1):
        print(j, ident, *(["(" + " ou ".join(types[ident]) + ", lecture seule)"] if types.get(ident) else []))
    print("Associez uniquement des appareils sans danger. Aucune serrure, chauffage, alarme ou prise critique.")
    print("Les appareils dont le nom évoque le chauffage, la cuisson, un accès ou la sécurité ne sont pas proposés.")
    while True:
        choix = input("Numéro à ajouter, ou Entrée pour terminer : ").strip()
        if not choix:
            break
        if not choix.isdecimal() or not 1 <= int(choix) <= len(disponibles):
            print(f"Ce numéro n'est pas dans la liste : tapez un numéro de 1 à {len(disponibles)}, ou Entrée pour terminer."
                  if disponibles else "Aucun appareil à associer : appuyez sur Entrée pour terminer.")
            continue
        ident = disponibles[int(choix)-1]
        domaine = ident.split(".")[0]
        piece = normaliser(input("Nom de pièce distinctif (ex. salon, cuisine) : "))
        genre = "temperature" if domaine in ("sensor", "binary_sensor") else _AUTRES_TYPES.get(domaine) or _TYPES[domaine][0]
        if domaine == "media_player":
            genre, piece = nom_media(classes[ident], piece)
        if types.get(ident):
            try:
                genre, piece = nom_capteur(types[ident], piece)
            except ValueError as refus:
                print(refus)
                continue
            if interdit_lecture(piece):
                print("Nom de pièce refusé.")
                continue
        alias = genre + " " + piece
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

