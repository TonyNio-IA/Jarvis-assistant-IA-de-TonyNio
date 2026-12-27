# -*- coding: utf-8 -*-
"""JARVIS 2 - les outils purs de la tablette (sortis de jarvis_tablette.py le 02/12/2026, sans rien changer) ; le reste demeure dans jarvis_tablette, qui re-importe ces noms."""
import base64
import difflib
import hashlib
import http.server
import os
import re
import secrets
import socket
import struct
import threading
import time
import unicodedata
import zlib
from jarvis_tablette_page import PAGE, _reacteur_svg


PAQUET = "fr.tonynio.jarvis"     # nom de l'application Android


TAILLE_MAX = 4_000_000           # octets : une demande parlée de 20 secondes pèse bien moins


LONGUEUR_MAX = 400               # caractères d'une demande écrite


DELAI_CLAUDE = 90                # secondes au plus pour une réponse


OUTILS = "WebSearch,WebFetch"    # depuis la tablette, Claude peut chercher sur le web, rien d'autre


PRINCIPAL = "_principal"         # nom, pour la tablette, du profil de la personne qui a installé Jarvis


DEFAUT = "_defaut"               # profil sans prénom (aucun profil donné à l'activation) : ton enfant, sans code


ESSAIS_CODE = 3                  # codes faux avant le blocage


BLOCAGE_CODE = 60                # secondes de blocage


DUREE_SESSION = 12 * 3600        # secondes sans demande : fin de la session d'un profil enfant (rouverte toute seule)


DUREE_SESSION_GARDEE = 30 * 86400   # un adulte reste sur son profil 30 jours sans retaper son code (sauf s'il en change)


DUREE_REGLAGE = 600              # secondes, après l'affichage du QR code, pendant lesquelles un code peut être choisi


REPOS_CLAUDE = 900               # secondes : la conversation d'un profil qui ne parle plus est fermée


MESSAGE_DONNEES = ("Tes données restent sur ton PC. Seuls le texte des questions et des réponses passent par Claude "
                   "et par la voix en ligne.")


PALETTES = {
    "vice city": ("#ff2e97", "#ff8c42", "#9d4dff"),
    "iron man": ("#ff3b2f", "#ffb52e", "#ffd75e"),
    "océan": ("#00b4d8", "#0077ff", "#48e5c2"),
    "forêt": ("#3ddc84", "#a3e635", "#14b8a6"),
    "paillettes": ("#ff5fb7", "#c77dff", "#ffd6f5"),
    "récré": ("#ffd23f", "#3fa9ff", "#4ade80"),
    "aurore": ("#3ddc84", "#00b4d8", "#9d4dff"),
    "galaxie": ("#5b6cff", "#c77dff", "#ff5fb7"),
}


PALETTE_DEFAUT = "vice city"


# Le micro de l'application : source Android (1 : micro simple, 5 : micro de la caméra, 6 : voix brute, 7 : voix traitée),
# « facteur » fois le bruit de la pièce = seuil de la voix, seuil minimal, silence (ms) qui termine une phrase.
# Se règle sans refaire l'application, en ajoutant "micro": {...} dans tablette.json.
# Mesuré sur une Galaxy Tab : 5 (micro de la caméra) donne une voix nette ; 6 et 9 presque rien ; 7 hache la voix.
# Avec la source 5, une voix arrive entre 0,02 et 0,09 ; les petits bruits de la pièce (objets, clavier) sous 0,008.
# « silence » : millièmes de seconde sans voix qui terminent une phrase (écoute permanente), « silence_rond » : après un appui.
MICRO = {"source": 5, "facteur": 4, "seuil": 0.004, "silence": 800, "silence_rond": 1000,
         # application 1.16 : anti-écho seulement pendant que Jarvis parle (1), seuil de « Jarvis » pour lui couper la parole
         "anti_echo": 1, "seuil_parole": 0.5}


_claudes = {}                    # profil -> sa conversation, séparée de celle du PC et de celles des autres profils


_verrou = threading.Lock()       # protège les réglages, les sessions et les conversations


_verrous = {}                    # profil -> une demande à la fois


_partiels = {}                   # tablette -> (début d'une phrase qui s'arrête sur « de », « et »..., moment) : la suite arrive


DELAI_LIAISON = 10               # secondes pendant lesquelles la suite d'une phrase non finie est attendue


_envois = {}                     # profil -> moments des messages envoyés aux rapports (5 par heure au plus)


_verrou_historique = threading.Lock()


_sessions = {}                   # empreinte du jeton -> [profil, fin, gardée sur ce PC]


_echecs = {}                     # profil -> [codes faux, bloqué jusqu'à]


_applis = {}                     # tablette -> [{"nom", "paquet"}] : les applications installées sur cette tablette


_taches = {}                     # demandes envoyées par étapes : numéro -> ce que la tablette vient chercher


def adresse_locale():
    """L'adresse de ce PC sur le réseau de la maison (« » si le PC n'est relié à rien)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))          # aucun envoi : sert seulement à savoir par quelle carte on sort
        return s.getsockname()[0]
    except OSError:
        return ""
    finally:
        s.close()


def _couleurs(reglage):
    """{"palette", "couleurs"} pour le réglage gardé d'un profil (une palette, ou trois couleurs choisies)."""
    reglage = reglage if isinstance(reglage, dict) else {}
    perso = reglage.get("perso")
    if (isinstance(perso, list) and len(perso) == 3
            and all(isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c) for c in perso)):
        return {"palette": "perso", "couleurs": [c.lower() for c in perso]}
    gagnes = _palettes_gagnees()
    nom = reglage.get("palette") if reglage.get("palette") in PALETTES or reglage.get("palette") in gagnes else PALETTE_DEFAUT
    return {"palette": nom, "couleurs": list(PALETTES.get(nom) or gagnes[nom])}


def _palettes_gagnees():
    """Les thèmes que l'on gagne avec les étoiles des ateliers (le profil les a-t-il gagnés : voir regler_couleurs)."""
    try:
        import jarvis_ateliers
        return dict(jarvis_ateliers.RECOMPENSES)
    except Exception:
        return {}


def _hacher(code, sel):
    return hashlib.pbkdf2_hmac("sha256", code.encode("utf-8"), bytes.fromhex(sel), 120_000).hex()


def _empreinte_jeton(jeton):
    return hashlib.sha256(str(jeton or "").encode("utf-8")).hexdigest()


_MOT_FICHIERS = ("melspectrogram.onnx", "embedding_model.onnx", "jarvis.onnx")


SEUIL_MOT = 0.65


def _version_page():
    """Une empreinte de la page : une tablette restée ouverte se recharge toute seule quand la page a changé."""
    return hashlib.sha256(PAGE.encode("utf-8")).hexdigest()[:12]


def nouvelle_conversation(ident):
    with _verrou:
        conversation = _claudes.pop(ident, None)
    if conversation is not None:
        try:
            conversation.arreter()
        except Exception:
            pass
    return {"ok": True}


def _fermer_conversations():
    with _verrou:
        conversations = list(_claudes.values())
        _claudes.clear()
    for conversation in conversations:
        try:
            conversation.arreter()
        except Exception:
            pass


AMORCE = ("Demandes à l'assistant vocal Jarvis : Jarvis, quelle heure est-il ? Jarvis, raconte-moi une histoire. "
          "Jarvis, ouvre YouTube. Jarvis, pose-moi une devinette.")


def _amorce():
    """Quelques demandes types données à Whisper avant d'écouter : sans elles, « Jarvis » devient « J'arvisse » ; avec
    seulement « Jarvis, », il disparaît de la phrase ; avec le vocabulaire du PC (qui contient des prénoms), Whisper
    croit entendre ces prénoms. Mesuré sur de vraies demandes enregistrées par la tablette."""
    return AMORCE


# « Jarvis » tel que Whisper l'écrit parfois : Jarvis, Jervis, Javis, « J'avise », « J'arvisse », Gervais, Charvis...
_MOT_APPEL = re.compile(r"\b(?:d?j['’ ]?[ae]r?v[iy]s*e?\w{0,2}|d?jarv\w{0,4}|gerv(?:ais|is|aise)|[cs]harv[iy]s?)\b", re.I)


def _apres_appel(texte):
    """Écoute permanente : la demande dite avec « Jarvis » (« » si on l'a seulement appelé), ou None si la phrase
    n'était pas pour lui."""
    m = _MOT_APPEL.search(texte)
    if not m:
        return None
    apres = texte[m.end():].strip(" ,.!?;:-")
    avant = texte[:m.start()].strip(" ,.!?;:-")
    return apres if len(apres) >= 2 else (avant if len(avant) >= 4 else "")


def _sans_appel(texte):
    """Une demande écoutée après le réveil (bip) : si elle commence quand même par « Jarvis », le mot est retiré
    (« » s'il n'y avait que lui)."""
    debut = texte.lstrip(" ,.!?;:-")
    m = _MOT_APPEL.match(debut)
    if not m:
        return texte
    reste = debut[m.end():].strip(" ,.!?;:-")
    return reste if len(reste) >= 2 else ""


# « quelle heure est-il », mais aussi « quel heure » (comme Whisper l'écrit parfois), « donne-moi l'heure », « il est quelle heure »
_HEURE = re.compile(r"\bquel(?:le)?s? heures?\b|\b(?:donne|dis)[- ]moi l'heure\b|\bl'heure qu'il est\b|^(?:c'est quoi )?l'heure\b")


SITES_INTERDITS = r"amazon|le ?bon ?coin|leboncoin|cdiscount|vinted|ebay|aliexpress|temu|shein|fnac"   # profils enfant


_OUVRIR = re.compile(r"^(?:tu peux |peux-tu |est-ce que tu peux )?(?:ouvre|ouvrir|ouvres|lance|lancer|lances|d[ée]marre|"
                     r"d[ée]marrer|mets|va sur|aller sur)(?:[- ]moi)?\s+(?P<appli>(?:l'|la |le |mon |ma )?"
                     r"(?:application|appli|app|jeu)\s+)?(?:(?:le|la|les)\s+|l')?(?P<nom>.{2,40})$")


_YOUTUBE = re.compile(r"^(?:cherche|recherche|trouve|mets|montre)(?:[- ]moi)?\s+(?P<q>.{2,100}?)\s+sur youtube(?: kids)?$")


_IMAGES = re.compile(r"^(?:montre|cherche|trouve|affiche)(?:[- ]moi)?\s+(?:une |des |les |l')?(?:images?|photos?|dessins?) "
                     r"(?:de la |de l'|du |des |de |d')(?P<q>.{2,80})$")


_RECETTE = re.compile(r"\brecettes? (?:de la |de l'|du |des |de |d'|pour (?:faire |pr[ée]parer )?(?:la |le |les |des |un |une |du )?)"
                      r"(?P<q>.{3,60})$")


_WEB = re.compile(r"^(?:cherche|recherche|trouve|regarde|google)(?:[- ]moi)?\s+(?P<q>.{2,120}?)\s+(?:sur|dans) "
                  r"(?:internet|google|le web|le net|le navigateur)$")


_CHERCHE = re.compile(r"^(?:cherche|recherche|fais une recherche sur|google)(?:[- ]moi)?\s+(?P<q>.{2,120})$")


def _net(texte):
    t = texte.lower().replace("’", "'").strip()
    t = re.sub(r"^\W*(?:dis\W+)?jarvis\W+", "", t)
    t = re.sub(r"\W*(?:s'il te pla[iî]t|s'il vous pla[iî]t|stp|merci)\W*$", "", t)
    return t.strip(" .!?,;:«»\"")


_MOTS_PAQUET = frozenset("com android google apps app samsung sec client mediaclient mobile view thirdpartyclient net fr org "
                         "www free lite".split())


_AUTRES_NOMS = {"reglages": "parametres", "reglage": "parametres", "camera": "appareilphoto", "photo": "appareilphoto",
                "navigateur": "chrome", "internet": "chrome", "reveil": "horloge", "alarme": "horloge", "minuteur": "horloge",
                "fichiers": "mesfichiers", "playstore": "playstore", "magasin": "playstore"}


def _noms_appli(appli):
    """Les façons d'appeler une application : son nom à l'écran, puis ce que dit son nom technique (l'application
    « YT Kids » s'appelle com.google.android.apps.youtube.kids : on la trouve aussi en disant « YouTube Kids »)."""
    import jarvis_profils as jp
    noms = [(jp._simple(appli["nom"]).replace("-", ""), 0.0)]
    mots = [m for m in re.split(r"[^a-z0-9]+", appli["paquet"].lower()) if m and m not in _MOTS_PAQUET]
    if mots:
        noms.append(("".join(mots), 0.03))
        noms.extend((m, 0.06) for m in mots if len(m) >= 4)
    return [(n, malus) for n, malus in noms if n]


def _trouver_appli(nom, applis):
    """L'application de la tablette dont le nom ressemble à ce qui est demandé (None si aucune)."""
    import jarvis_profils as jp
    cherche = jp._simple(nom).replace("-", "")
    cherche = _AUTRES_NOMS.get(cherche, cherche)
    if len(cherche) < 2:
        return None
    meilleure, note = None, 0.0
    for appli in applis:
        for n, malus in _noms_appli(appli):
            ecart = abs(len(n) - len(cherche)) * 0.005
            if n == cherche:
                r = 1.0
            elif n.startswith(cherche) or cherche.startswith(n):
                r = 0.9 - ecart
            elif len(cherche) >= 4 and cherche in n:
                r = 0.82 - ecart
            elif malus:
                continue                             # un nom technique doit correspondre franchement, pas « à peu près »
            else:
                r = max(difflib.SequenceMatcher(None, cherche, n).ratio(),
                        difflib.SequenceMatcher(None, jp._son(nom), jp._son(appli["nom"])).ratio())
            if r - malus > note:
                meilleure, note = appli, r - malus
    return meilleure if note >= 0.78 else None


_verrou_minuteurs = threading.Lock()


_ANNULER = r"\b(?:annule|annuler|arrête|arrete|supprime|stoppe|enlève|enleve|coupe)\b"


MINUTEURS_MAX = 6


contacts = {}                    # tablette -> {"profil", "quand", "pile"} : le dernier signe de vie (en mémoire)


def sante_tablette():
    """Ce que la tablette montre dans « Santé de Jarvis » : l'état des morceaux de Jarvis qui tournent sur le PC."""
    import jarvis_sante
    noms = {"Reconnaissance (Vosk)": "Reconnaissance rapide (PC)", "Reconnaissance précise (Whisper)": "Reconnaissance précise (PC)",
            "Claude": "Claude", "Connexion": "Internet du PC"}
    liste = [[noms[n], e, d] for n, e, d in jarvis_sante.diagnostic() if n in noms]
    try:
        import jarvis_maj
        nouvelle = jarvis_maj.disponible
        actuelle = jarvis_maj.version_actuelle()
        if nouvelle:
            liste.insert(0, ["Jarvis sur le PC", "attention", "version " + str(actuelle) + " ; la " + str(nouvelle[0]) + " est disponible"])
        else:
            liste.insert(0, ["Jarvis sur le PC", "ok", "version " + str(actuelle) + ", \u00e0 jour"])
    except Exception:
        pass
    return {"ok": True, "liste": liste}


_recettes = {}                   # profil -> {"plat", "debut", "etapes", "position", "date"} (en mémoire : oubliée au redémarrage)


_RECETTE_GUIDEE = re.compile(r"\brecettes?\b|\b(?:explique|apprends|montre|dis)[- ]moi comment (?:faire|pr[ée]parer|cuisiner|cuire)\b"
                             r"|^comment (?:on )?(?:fait|faire|pr[ée]parer|cuisiner|cuire)\b.*\b(?:pas à pas|[ée]tape par [ée]tape)\b")


CONSIGNE_RECETTE = ("(Recette pas à pas, lue à voix haute sur une tablette dans la cuisine : dis d'abord brièvement les "
                    "ingrédients et les quantités, puis la première étape seulement, puis : « Dis suivant quand tu es prêt. » "
                    "Termine OBLIGATOIREMENT ta réponse par une ligne seule qui commence par RECETTE: suivie du nom du plat, "
                    "puis de toutes les étapes dans l'ordre, séparées par ||, chacune en une ou deux phrases, à lire à voix "
                    "haute. Cette ligne ne sera pas lue.) ")


def _recette_demandee(texte):
    t = _net(texte)
    return bool(_RECETTE_GUIDEE.search(t)) and not re.search(r"\b(?:quelle|combien|pourquoi|c'est quoi)\b", t) and len(t.split()) >= 3


def _garder_recette(ident, reponse):
    """Retire la ligne RECETTE: de la réponse de Claude et garde les étapes. Renvoie (réponse à lire, recette gardée ?)."""
    m = re.search(r"^\s*RECETTE\s*:(.*)$", reponse, re.M | re.S)
    if not m:
        return reponse, False
    morceaux = [" ".join(e.split()) for e in m.group(1).split("||") if e.strip()]
    debut = reponse[:m.start()].rstrip()
    if len(morceaux) < 3:
        return debut, False
    _recettes[ident] = {"plat": morceaux[0], "debut": debut, "etapes": morceaux[1:], "position": 0, "date": time.time()}
    return debut, True


def _etape_recette(texte, ident):
    """Pendant une recette : (ce que Jarvis dit, il écoute la suite ?) pour « suivant », « répète », « précédent »,
    « étape 3 », « les ingrédients », « arrête la recette ». None si la phrase est autre chose."""
    recette = _recettes.get(ident)
    if not recette or time.time() - recette["date"] > 6 * 3600:
        _recettes.pop(ident, None)
        return None
    t = _net(texte)
    if len(t.split()) > 7:
        return None
    etapes, position, total = recette["etapes"], recette["position"], len(recette["etapes"])
    if re.search(r"\b(?:arrête|arrete|stop|termine|annule|quitte|fini|finie)\b.*\brecette\b|^(?:stop|terminé|j'ai fini|c'est fini)$", t):
        _recettes.pop(ident, None)
        return "D'accord, j'arrête la recette. Bon appétit !", False
    if re.search(r"\bingr[ée]dients?\b", t):
        return recette["debut"], True
    numero = re.search(r"\b[ée]tape (?:num[ée]ro )?(\d{1,2})\b", t)
    if re.search(r"\b(?:suivante?s?|la suite|ensuite|prochaine|d'apr[eè]s|continue|next)\b|^(?:apr[eè]s|ok|okay|c'est fait|c'est bon|fait|oui)$", t):
        if position + 1 >= total:
            _recettes.pop(ident, None)
            return "C'était la dernière étape. Bon appétit !", False
        position += 1
    elif re.search(r"\b(?:pr[ée]c[ée]dente?|d'avant|retour|reviens)\b", t):
        position = max(0, position - 1)
    elif numero:
        position = max(0, min(total - 1, int(numero.group(1)) - 1))
    elif not re.search(r"\b(?:r[ée]p[eè]te|redis|relis|encore)\b|\bo[uù] j'en suis\b|^(?:pardon|comment)$", t):
        return None
    recette["position"], recette["date"] = position, time.time()
    if position == total - 1:
        return f"Étape {position + 1} sur {total}, la dernière : {etapes[position]} Bon appétit !", False
    return f"Étape {position + 1} sur {total} : {etapes[position]}", True


def _propre(reponse):
    """La réponse de Claude, sans mise en forme ni lignes réservées à Jarvis."""
    reponse = re.sub(r"(?m)^\s*(?:RETENIR|OUBLIER|HISTOIRE)\s*:.*$", "", reponse)
    return re.sub(r"\s*\n\s*", " ", re.sub(r"[*_#`>]", "", reponse)).strip()


CACHE_VOIX_LONGUEUR = 160        # au-delà, une phrase revient rarement mot pour mot


CACHE_VOIX_MAX = 400             # fichiers gardés au plus (les moins servis récemment partent d'abord)


def _garder_en_cache(chemin, son):
    try:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin + ".tmp", "wb") as f:
            f.write(son)
        os.replace(chemin + ".tmp", chemin)
        fichiers = sorted((os.path.join(os.path.dirname(chemin), n) for n in os.listdir(os.path.dirname(chemin))
                           if n.endswith(".mp3")), key=os.path.getmtime)
        for vieux in fichiers[:-CACHE_VOIX_MAX]:
            os.remove(vieux)
    except OSError as erreur:
        print("Tablette (cache de la voix) :", erreur)


def _parties_voix(texte):
    """La réponse coupée en deux pour la voix : la première phrase, fabriquée et jouée tout de suite, puis le reste,
    fabriqué pendant que la première est dite. Une réponse courte reste d'un seul morceau."""
    if len(texte) < 150:
        return [texte]
    for m in re.finditer(r"[.!?…](?=\s+\S)", texte):
        if 25 <= m.end() <= 240:
            return [texte[:m.end()].strip(), texte[m.end():].strip()]
        if m.end() > 240:
            break
    return [texte]


_EXTENSIONS = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a", "audio/mpeg": ".mp3",
               "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/aac": ".aac", "audio/3gpp": ".3gp"}


def _nouvelle_tache():
    """Une demande en cours de traitement : la tablette vient chercher sa réponse, puis sa voix."""
    maintenant = time.time()
    with _verrou:
        for vieille in [i for i, t in _taches.items() if maintenant - t["quand"] > 300]:
            del _taches[vieille]
        numero = secrets.token_urlsafe(12)
        _taches[numero] = {"quand": maintenant, "fini": threading.Event(), "resultat": None,
                           "voix_prete": threading.Event(), "voix": None,
                           "voix2_prete": threading.Event(), "voix2": None, "deux": False}
    return numero, _taches[numero]


def resultat(numero):
    """La réponse d'une demande envoyée par étapes (attend qu'elle soit prête)."""
    tache = _taches.get(str(numero or ""))
    if tache is None or not tache["fini"].wait(DELAI_CLAUDE + 30):
        return {"erreur": "Je n'ai pas réussi à répondre. Essaie encore."}
    return tache["resultat"]


def _ident_foyer(profil):
    """L'identifiant du profil pour le calendrier et les messages du foyer ("" = la personne qui a installé Jarvis)."""
    return "" if profil["id"] == PRINCIPAL else profil["id"]


def _message_profil(texte, profil):
    """« Dis à Léa que je rentre tard » : le message attend qu'elle parle à Jarvis (sur le PC ou sa tablette)."""
    try:                                             # (permis en mode essai : le message s'efface dès qu'il est dit)
        import jarvis_commandes as c
        import jarvis_foyer
        return jarvis_foyer.commande_message(c._propre(texte), _ident_foyer(profil))
    except Exception as erreur:
        print("Tablette (message) :", erreur)
        return None


_AIDE = re.compile(r"^(?:qu'est-ce que |qu'est ce que )?(?:tu sais|sais-tu|tu peux|peux-tu) faire\W*$"
                   r"|^que sais-tu faire|^(?:de l')?aide\W*$|^aide-moi\W*$|^comment (?:on |je )?(?:t'utilise|me sers de toi)"
                   r"|^qu'est-ce que je peux te demander|^(?:donne-moi|montre-moi) des (?:idées|exemples)")


_dernieres = {}                  # la dernière réponse de chaque profil, pour « répète »


_apres_atelier = {}              # profil -> (moment, dernière phrase d'un atelier) : note pour Claude juste après


_voix_enfant = {}                # tablette -> (profil enfant reconnu à la voix, moment) : il faut deux fois de suite


_REPETE = re.compile(r"^\W*(?:jarvis\W*)?(?:est-ce que |tu peux |peux-tu |tu pourrais |pourrais-tu )?(?:me |nous )?(?:le |la )?"
                     r"(?:r[ée]p[éè]t\w*|redi[st]\w*|redire)\b(?!\s+(?:à|a|au|aux)\s)"     # « répète à Léa que… » : un message
                     r"|j'ai (?:pas|rien) (?:compris|entendu)|je n'ai (?:pas|rien) (?:compris|entendu)"
                     r"|qu'est-ce que tu (?:as|a) dit|^\W*(?:quoi|pardon|hein)\W*$", re.I)


_CEST = re.compile(r"^(?:non\W+|mais\W+|euh\W+)*(?:c'est moi\W+|moi c'est|c'est|je suis|ici)\s+(?P<nom>[\w\-]{2,20})\W*$")


_PROFIL = re.compile(r"\b(?:passe|passer|repasse|mets|mettre|va|aller|change|changer|bascule|ouvre|ouvrir|prends|reviens|retourne)\b"
                     r".*\bprofils?\b(?:\s+(?:de|du|à|a)\s+|\s+d')?(?P<nom>[\w\-]{2,20})?\W*$")


def _icone(taille=192):
    """L'icône de l'application (PNG) : un petit réacteur, dessiné ici pour n'avoir aucun fichier à fournir."""
    import numpy as np
    y, x = np.mgrid[0:taille, 0:taille]
    d = np.hypot(x - taille / 2 + 0.5, y - taille / 2 + 0.5) / (taille / 2)
    force = (np.clip(1 - np.abs(d - 0.62) / 0.07, 0, 1) + np.clip(1 - d / 0.2, 0, 1)
             + 0.25 * np.clip(1 - np.abs(d - 0.62) / 0.25, 0, 1))
    force = np.clip(force, 0, 1)[..., None]
    image = (np.array((5, 9, 14)) * (1 - force) + np.array((79, 242, 220)) * force).astype(np.uint8)
    lignes = b"".join(b"\x00" + image[i].tobytes() for i in range(taille))

    def bloc(nom, donnees):
        return struct.pack(">I", len(donnees)) + nom + donnees + struct.pack(">I", zlib.crc32(nom + donnees) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", taille, taille, 8, 2, 0, 0, 0))
            + bloc(b"IDAT", zlib.compress(lignes, 9)) + bloc(b"IEND", b""))


def _silence():
    """Un dixième de seconde de silence (WAV) : joué au premier appui, il autorise ensuite la page à parler."""
    son = b"\x80" * 800
    entete = (b"RIFF" + struct.pack("<I", 36 + len(son)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 8000, 1, 8)
              + b"data" + struct.pack("<I", len(son)))
    return "data:audio/wav;base64," + base64.b64encode(entete + son).decode("ascii")


class _Serveur(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False          # sur Windows, « réutiliser » laisserait un autre programme prendre le port

    def handle_error(self, request, client_address):
        pass                             # liaison refusée ou coupée par la tablette : rien à noter


_TABLETTE = re.compile(r"\b(?:la|ma|sa|une|ta|cette|l'accès (?:à|de) la|l'acces (?:a|de) la) ?tablette\b")


_PAS_POUR_MOI = re.compile(r"\b(?:chocolat|liste|courses|ach[èe]te|acheter|prix|cherche|recherche|vid[ée]o|youtube)\b")


_COUPER = re.compile(r"\b(?:d[ée]sactive[rs]?|coupe[rs]?|retire[rs]?|supprime[rs]?|oublie[rs]?|d[ée]connecte[rs]?|"
                     r"enl[èe]ve[rs]?|arr[êe]te[rs]?|ferme[rs]?)\b")


_ACTIVER = re.compile(r"\b(?:active[rs]?|autorise[rs]?|connecte[rs]?|relie[rs]?|associe[rs]?|installe[rs]?|branche[rs]?|"
                      r"ouvre|ouvrir)\b")


_MONTRER = re.compile(r"\b(?:montre[rs]?|affiche[rs]?|redonne|r[ée]affiche|donne)\b|\bqr\b|\bq r\b")


_QUESTION = re.compile(r"\best-ce que\b|\best[- ]elle\b|\best (?:activ|reli|connect|branch)")


# 2.24 : « connecte mon téléphone », « Jarvis sur mon téléphone », « le QR code du téléphone » : le même accès que la tablette
_APPAREIL = r"(?:telephone|smartphone|portable|mobile|iphone|android|samsung|xiaomi|huawei|pixel)(?: (?:portable|mobile|android|samsung|xiaomi|huawei|iphone))*"
_FIN_TEL = r"(?: (?:a|avec|sur) (?:toi|jarvis))?(?: pour (?P<pour>[a-z\-]+))?(?: (?:s'il te plait|s'il vous plait|stp|maintenant))?"
_POLI_TEL = (r"(?:(?:jarvis|ok|bon|alors|dis|euh) )*(?:(?:est-ce que )?(?:tu peux|peux-tu|tu pourrais|pourrais-tu|vous pouvez|pouvez-vous) (?:me |m')?|"
             r"(?:je (?:veux|voudrais|souhaite)|j'aimerais|il faut|on va|aide-moi a|comment (?:je peux |je fais pour |on fait pour |faire pour |puis-je )?) ?)?")
_TEL_RELIER = re.compile(_POLI_TEL + r"(?:(?:te |t'|me |nous )?(?:connecte[rz]?|relie[rz]?|lie[rz]?|branche[rz]?|active[rz]?|associe[rz]?|autorise[rz]?|appaire[rz]?|jumele[rz]?))"
                         r"(?:-moi|-toi| toi| jarvis)? (?:(?:a|avec|sur) )?(?:mon|le|un|ton|son|notre) (?P<app>" + _APPAREIL + r")" + _FIN_TEL)
_TEL_JARVIS = re.compile(_POLI_TEL + r"(?:(?:mets|met|mettre|avoir|utiliser|ouvrir|ouvre|active|activer) )?jarvis (?:sur|avec|depuis) (?:mon|le|un|notre) (?P<app>" + _APPAREIL + r")" + _FIN_TEL)
_TEL_QR = re.compile(_POLI_TEL + r"(?:(?:montre|affiche|donne|redonne|remontre|reaffiche|montrer|afficher|donner)(?:-moi| moi)? )?(?:le |un )?(?:qr|q r) ?code "
                     r"(?:du|de mon|pour le|pour mon|de l'|pour l'|pour un|sur mon|pour) ?(?P<app>" + _APPAREIL + r")" + _FIN_TEL)
_TEL_COUPER = re.compile(r"(?:jarvis )?(?:desactive[rz]?|coupe[rz]?|retire[rz]?|supprime[rz]?|deconnecte[rz]?)(?:-toi)? (?:l'acces (?:du|de mon|au) |de mon |du )(?:" + _APPAREIL
                         + r")(?: s'il te plait)?|(?:jarvis )?desactive[rz]? (?:mon|le) (?:" + _APPAREIL + r")(?: s'il te plait)?")
_TEL_ECHEC = re.compile(r"(?=.*\b(?:" + _APPAREIL + r")\b)(?=.*(?:\bjarvis\b|\bqr\b|\b[at]\s?toi\b))(?=.*\b(?:impossible|probleme|echec|(?:n')?arrive (?:pas|plus)|connecte (?:pas|plus)|"
                        r"(?:marche|fonctionne|repond|affiche) (?:pas|plus|rien)|deconnecte)\b).{8,120}")


def telephone_demande(t):
    """2.24 : (« ouvrir », « couper » ou « echec », appareil, prénom) quand on demande Jarvis sur un téléphone, sinon None.
    Une phrase entière, jamais un mot attrapé au passage : « connecte mon téléphone en Bluetooth » n'est pas pour nous."""
    s = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"\s+", " ", re.sub(r"[,.;:!?«»\"]+", " ", s)).strip()
    if len(s) > 140:
        return None
    for motif in (_TEL_RELIER, _TEL_JARVIS, _TEL_QR):
        m = motif.fullmatch(s)
        if m:
            return "ouvrir", appareil_cite(m["app"]), m["pour"] or ""
    if _TEL_COUPER.fullmatch(s):
        return "couper", "telephone", ""
    if _TEL_ECHEC.fullmatch(s):
        return "echec", appareil_cite(s), ""
    return None


def appareil_cite(s):
    """« iphone », « android », « telephone » ou « tablette », d'après les mots employés (le guide s'ouvre sur les bons dessins)."""
    s = str(s or "").lower().replace("é", "e")
    if re.search(r"\biphone\b", s):
        return "iphone"
    if re.search(r"\btablette|\bipad\b", s):
        return "tablette"
    if re.search(r"\b(?:android|samsung|xiaomi|huawei|pixel)\b", s):
        return "android"
    return "telephone" if re.search(r"\b(?:telephone|smartphone|portable|mobile)\b", s) else "tablette"


_PAREFEU = re.compile(r"\b(?:autorise[rs]?|d[ée]bloque[rs]?|laisse[rs]? passer)\b.*\btablettes\b"   # pluriel : « autorise la tablette » reste « active la tablette »
                      r"|\bpare[- ]feu\b.*\btablettes?\b|\btablettes?\b.*\bpare[- ]feu\b")
