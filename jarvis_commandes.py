"""
JARVIS - commandes instantanées.

Ces demandes simples sont traitées directement sur le PC, sans passer par Claude :
la réponse est immédiate et ton quota Claude est économisé.
  - l'heure et la date ;
  - la météo (aujourd'hui, demain, après-demain), par le service gratuit Open-Meteo ;
  - le volume (monter, baisser, régler à un pourcentage, couper, remettre) ;
  - la musique ou la vidéo en cours (pause, lecture, suivant, précédent) ;
  - les minuteurs et rappels (« rappelle-moi dans 20 minutes de sortir le linge ») ;
  - ouvrir une application ou un dossier courant, verrouiller le PC ;
  - l'état du PC (processeur, mémoire, programme le plus gourmand, place sur le disque) ;
  - les notes (« note que le plombier passe jeudi », « lis mes notes ») ;
  - les rappels à heure fixe (« rappelle-moi à 18 h d'appeler le garage »,
    « réveille-moi demain à 7 h »), gardés même si le PC redémarre ;
  - fermer une application, faire une capture d'écran, chercher un fichier ;
  - éteindre, redémarrer ou mettre en veille le PC, toujours après confirmation ;
  - les routines « bonjour » (date, météo, rappels du jour, état du PC) et « bonne nuit » ;
  - la dictée (« dicte : je serai là dans dix minutes ») dans la fenêtre active ;
  - la musique et les vidéos sur YouTube (« mets Get Lucky de Daft Punk ») ;
  - la mémoire durable (« retiens que... », « qu'est-ce que tu as retenu ? », « oublie que... ») ;
  - les fenêtres (« mets Imou en plein écran », « réduis la fenêtre », « mets Chrome à gauche »,
    « ferme la fenêtre », « affiche le bureau »), voir jarvis_fenetres.py ;
  - les calculs, conversions, chronomètre, listes, raccourcis clavier, l'avance dans une vidéo,
    le volume d'une seule application et le mode sombre, voir jarvis_pratique.py ;
  - le navigateur (« clique sur … », défilement, retour, lire une page, chercher sur un site),
    voir jarvis_web.py ;
  - le mode nuit, la voix et sa vitesse, la luminosité et le Bluetooth, voir jarvis_reglages.py ;
  - les prix des carburants, les vacances scolaires et jours fériés, l'éphéméride et les jours
    de ramassage des poubelles, voir jarvis_infos.py.
Les applications que tu ouvres souvent sont retenues (applications.json) : Jarvis les reconnaît
ensuite même quand leur nom est mal entendu (« immo » pour Imou).
Tout ce qui n'est pas reconnu ici est envoyé à Claude, comme avant.
"""

import ctypes
import datetime
import difflib
import json
import os
import re
import subprocess
import threading
import time

import jarvis_config
import jarvis_corrections
import jarvis_sante
import jarvis_ecran
import jarvis_enfant
import jarvis_tablette
import jarvis_mails
import jarvis_vigilance
import jarvis_extras
import jarvis_infos
import jarvis_freebox
import jarvis_agenda
import jarvis_imprimante
import jarvis_ps5
import jarvis_tele
import jarvis_appletv
import jarvis_local
import jarvis_personnalite
import jarvis_accueil
import jarvis_profils
import jarvis_locuteur
import jarvis_famille
import jarvis_foyer
import jarvis_reglages_ui
import jarvis_fenetres
import jarvis_memoire
import jarvis_maj
import jarvis_pratique
import jarvis_savoir
import jarvis_eventail
import jarvis_rappels_windows
import jarvis_comprendre
import jarvis_reglages
import jarvis_web
import urllib.parse
import urllib.request

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]

PAS_VOLUME = 10   # pourcentage ajouté ou retiré par « monte le son » / « baisse le son »

# Ville utilisée quand tu demandes la météo sans préciser d'endroit.
# Elle se règle dans le fichier ville.txt (dans le dossier de Jarvis), qui reste sur ce PC (jamais envoyé sur GitHub) :
#   ligne 1 : Nom;latitude;longitude        (exemple : Paris;48.8566;2.3522)
#   ligne 2 : précision facultative          (exemple : en Île-de-France)
#   ligne 3 : noms de lieux à bien reconnaître, séparés par des virgules (facultatif)
FICHIER_VILLE = jarvis_config.chemin("ville.txt")


def _charger_ville():
    ville, precision, lieux = ("Paris", 48.8566, 2.3522), "", ""
    try:
        with open(FICHIER_VILLE, encoding="utf-8-sig") as f:
            lignes = [ligne.strip() for ligne in f.read().splitlines()]
        nom, latitude, longitude = [morceau.strip() for morceau in lignes[0].split(";")]
        ville = (nom, float(latitude.replace(",", ".")), float(longitude.replace(",", ".")))
        precision = lignes[1] if len(lignes) > 1 else ""
        lieux = lignes[2] if len(lignes) > 2 else ""
    except (OSError, ValueError, IndexError):
        pass
    return ville, precision, lieux


VILLE_DEFAUT, VILLE_PRECISION, LIEUX_CONNUS = _charger_ville()
DELAI_METEO = 5   # secondes maximum pour obtenir la météo, sinon la demande part à Claude

DOSSIER_PERSO = os.path.expanduser("~")
FICHIER_NOTES = jarvis_config.chemin("notes.txt")
FICHIER_RAPPELS = jarvis_config.chemin("rappels.json")
DELAI_EXTINCTION = 30    # secondes entre la confirmation et l'extinction (le temps d'annuler)
DELAI_CONFIRMATION = 20  # secondes pour répondre « oui » à une demande de confirmation
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
PRENOM = jarvis_config.PRENOM      # se règle dans config.json
MUSIQUE_PAR_DEFAUT = "musique du moment playlist"   # lancée par « mets de la musique » sans précision

# applications que Jarvis peut fermer : mots-clés -> (programme, nom prononcé)
NAVIGATEUR = "@navigateur"     # le navigateur choisi dans Windows, trouvé au moment de la demande
A_FERMER = [
    (r"chrome", "chrome.exe", "Chrome"),
    (r"edge", "msedge.exe", "Edge"),
    (r"firefox", "firefox.exe", "Firefox"),
    (r"brave", "brave.exe", "Brave"),
    (r"opera", "opera.exe", "Opera"),
    (r"vivaldi", "vivaldi.exe", "Vivaldi"),
    (r"navigateur|internet|google", NAVIGATEUR, "le navigateur"),
    (r"calculatrice|calculette", "CalculatorApp.exe", "la calculatrice"),
    (r"bloc[- ]?notes?", "notepad.exe", "le bloc-notes"),
    (r"gestionnaire des t[aâ]ches", "Taskmgr.exe", "le gestionnaire des tâches"),
    (r"param[eè]tres|r[eé]glages", "SystemSettings.exe", "les paramètres"),
]

_ETAT_PC = (r"\b(état|etat)\b.*\b(pc|ordinateur|ordi|système|systeme)\b"
            r"|comment va (le pc|l'ordinateur|l'ordi)"
            r"|\b(charge|utilisation) (du processeur|de la mémoire)\b"
            r"|pourquoi .*\b(rame|lent|ralenti\w*)\b"
            r"|qu'est-ce qui (rame|ralentit|consomme)")
_LIRE_NOTES = r"\b(lis|relis|lire|quelles sont|dis-moi)\b.*\bnotes?\b"

# mots-clés -> (ce qu'il faut ouvrir, nom prononcé)
APPLICATIONS = [
    (r"d[eé]marrage", "shell:startup", "le dossier de démarrage"),
    (r"chrome", "chrome", "Chrome"),
    (r"edge", "msedge", "Edge"),
    (r"firefox", "firefox", "Firefox"),
    (r"brave", "brave", "Brave"),
    (r"op[ée]ra", "opera", "Opera"),
    (r"vivaldi", "vivaldi", "Vivaldi"),
    (r"navigateur|internet|google", NAVIGATEUR, "le navigateur"),
    (r"calculatrice|calculette", "calc", "la calculatrice"),
    (r"bloc[- ]?notes?", "notepad", "le bloc-notes"),
    (r"gestionnaire des t[aâ]ches", "taskmgr", "le gestionnaire des tâches"),
    (r"panneau de configuration", "control", "le panneau de configuration"),
    (r"param[eè]tres|r[eé]glages", "ms-settings:", "les paramètres"),
    (r"t[eé]l[eé]chargements?", os.path.join(DOSSIER_PERSO, "Downloads"), "tes téléchargements"),
    (r"documents?", os.path.join(DOSSIER_PERSO, "Documents"), "tes documents"),
    (r"images?|photos?", os.path.join(DOSSIER_PERSO, "Pictures"), "tes images"),
    (r"explorateur|mes fichiers|fichiers", "explorer", "l'explorateur de fichiers"),
    (r"bureau", None, "ton bureau"),                      # chemin lu dans Windows au moment de l'ouvrir
    (r"youtube", "https://www.youtube.com", "YouTube"),
]

# ---------- Nombres dits en toutes lettres ----------

_VALEURS = {"zéro": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
            "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12,
            "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20,
            "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60,
            "cent": 100}


def _nombre_fin(mots):
    """Nombre situé à la fin d'une liste de mots (« ... vingt et une » -> 21)."""
    if not mots:
        return None
    if mots[-1].isdigit():
        return int(mots[-1])
    suite = []
    for mot in reversed(mots):
        if mot in _VALEURS or (mot == "et" and suite):
            suite.insert(0, mot)
        else:
            break
    total, vu = 0, False
    for mot in suite:
        if mot == "et":
            continue
        v = _VALEURS[mot]
        if v == 20 and total % 100 == 4:
            total += 76                  # quatre-vingt = 80
        else:
            total += v
        vu = True
    return total if vu else None


def _mots(t):
    return re.findall(r"\d+|[a-zàâäçéèêëîïôöùûüœ]+", t.replace("-", " "))


def _nombre(t):
    """Premier nombre trouvé dans la phrase, en chiffres ou en lettres."""
    mots = _mots(t)
    for i in range(1, len(mots) + 1):
        if mots[i - 1].isdigit() or mots[i - 1] in _VALEURS:
            j = i
            while j < len(mots) and (mots[j] in _VALEURS or mots[j] == "et"):
                j += 1
            return _nombre_fin(mots[:j])
    return None


# ---------- Heure et date ----------

def _heure():
    t = time.localtime()
    h, m = t.tm_hour, t.tm_min
    if h == 0:
        debut = "minuit"
    elif h == 12:
        debut = "midi"
    else:
        debut = f"{h} heure{'s' if h > 1 else ''}"
    return f"Il est {debut}{f' {m}' if m else ''}."


def _date():
    t = time.localtime()
    jour = "premier" if t.tm_mday == 1 else str(t.tm_mday)
    return f"Nous sommes le {JOURS[t.tm_wday]} {jour} {MOIS[t.tm_mon - 1]} {t.tm_year}."


# ---------- Météo (Open-Meteo, gratuit, sans clé) ----------

_CIEL = {0: "ciel dégagé", 1: "ciel peu nuageux", 2: "ciel partiellement nuageux", 3: "ciel couvert",
         45: "brouillard", 48: "brouillard givrant", 51: "bruine légère", 53: "bruine",
         55: "bruine forte", 56: "bruine verglaçante", 57: "bruine verglaçante",
         61: "pluie faible", 63: "pluie", 65: "forte pluie", 66: "pluie verglaçante",
         67: "pluie verglaçante", 71: "neige faible", 73: "neige", 75: "fortes chutes de neige",
         77: "neige en grains", 80: "averses", 81: "averses", 82: "fortes averses",
         85: "averses de neige", 86: "fortes averses de neige", 95: "orages",
         96: "orages avec grêle", 99: "orages avec grêle"}


def _json(url):
    with urllib.request.urlopen(url, timeout=DELAI_METEO) as reponse:
        return json.load(reponse)


def _sans_accents(t):
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in a:
            t = t.replace(lettre, b)
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


_INDICE = re.compile(r"^(.+?)(?:\s*,\s*|\s+dans\s+)(?:le |la |les |l')?(?:département |departement )?"
                     r"(?:du |de la |de l'|des |de )?(.+)$", re.I)


def _separer_indice(nom):
    """« Saint-Martin dans la Manche » -> (« Saint-Martin », « Manche »). Sans département : (nom, « »)."""
    m = _INDICE.match(nom or "")
    return (m.group(1).strip(" ,"), m.group(2).strip(" ,.")) if m else (nom, "")


def _commune_floue(nom, indice):
    """Une ville mal entendue (« Vergonois » pour « Vergonnois ») : comparée aux communes du département cité,
    qu'on retrouve lui aussi à peu près (« Loire et Chère » pour « Loir-et-Cher »). None si le doute reste."""
    deps = _json("https://geo.api.gouv.fr/departements?fields=nom,code")
    notes = sorted(((jarvis_fenetres.ressemblance(indice, d["nom"]), d["code"], d["nom"]) for d in deps), reverse=True)
    if not notes or notes[0][0] < 0.75 or (len(notes) > 1 and notes[0][0] - notes[1][0] < 0.05):
        return None
    _, code, nom_dep = notes[0]
    communes = _json(f"https://geo.api.gouv.fr/departements/{code}/communes?fields=nom,centre")
    notes = sorted(((jarvis_fenetres.ressemblance(nom, c["nom"]), c["nom"], c["centre"]["coordinates"])
                    for c in communes if c.get("centre")), reverse=True)
    if not notes or notes[0][0] < 0.7 or (len(notes) > 1 and notes[0][0] - notes[1][0] < 0.04):
        return None
    _, nom_commune, (lon, lat) = notes[0]
    return {"name": nom_commune, "latitude": lat, "longitude": lon, "admin1": nom_dep,
            "country": "France", "country_code": "FR"}


def _chercher_ville(nom, indice=""):
    """La ville cherchée (dict avec name, latitude, longitude...) ou None. Lève une erreur si le service ne répond pas.
    Avec un département cité, on garde la ville de ce département ; sinon la plus proche de ton nom parmi ses communes."""
    url = ("https://geocoding-api.open-meteo.com/v1/search?count=10&language=fr&format=json&name="
           + urllib.parse.quote(nom))
    resultats = _json(url).get("results") or []
    if indice:
        bons = [r for r in resultats if max(jarvis_fenetres.ressemblance(indice, r.get("admin2") or ""),
                                            jarvis_fenetres.ressemblance(indice, r.get("admin1") or "")) >= 0.7]
        if bons:
            resultats = bons
        else:
            try:
                flou = _commune_floue(nom, indice)
            except Exception:
                flou = None
            if flou:
                return flou
    if not resultats:
        return None
    return next((r for r in resultats if r.get("country_code") == "FR"), resultats[0])


def _lieu(nom):
    """Renvoie (nom, latitude, longitude), ou None si la ville n'est pas trouvée."""
    defaut = _sans_accents(VILLE_DEFAUT[0])
    if not nom or _sans_accents(nom) in (defaut, defaut[:-1]):   # la dernière lettre est parfois mal entendue
        return VILLE_DEFAUT
    if jarvis_fenetres.ressemblance(nom, VILLE_DEFAUT[0]) >= 0.85:      # « foie » entendu pour « Foix »
        return VILLE_DEFAUT
    # Un lieu que tu as noté dans ville.txt (3e ligne), même mal entendu
    connus = [x.strip() for x in re.split(r"[,;]", LIEUX_CONNUS) if x.strip()]
    notes = sorted(((jarvis_fenetres.ressemblance(nom, x), x) for x in connus), reverse=True)
    if notes and notes[0][0] >= 0.82 and (len(notes) == 1 or notes[0][0] - notes[1][0] >= 0.1):
        nom = notes[0][1]
    nom, indice = _separer_indice(nom)
    choix = _chercher_ville(nom, indice)
    return (choix["name"], choix["latitude"], choix["longitude"]) if choix else None


def _arrondi(x):
    return str(int(round(x)))


def _degres(x):
    """« 1 degré », « 12 degrés », « -1 degré » : le pluriel à partir de 2 seulement."""
    n = int(round(float(x)))
    return f"{n} degré" + ("s" if abs(n) >= 2 else "")


# Vosk et Whisper entendent souvent « ma ville et Toulouse » ou « mavile et Toulouse » : on les accepte aussi.
_VILLE = (r"\W*(?:jarvis\W+)?(?:ma ?vill?e(?: pour la météo)?,? (?:est|et|es|c'est|sera)|j'habite (?:à|a|au|aux|en)|"
          r"(?:règle|regle|change|mets|met|définis|choisis) (?:ma ville|la ville|la météo)(?: de la météo)? (?:sur|à|a|pour|par))"
          r"\s+(.+)")
_conseil_ville_donne = False
_VILLE_INCONNUE = "\x00"          # marque interne : la ville entendue n'existe pas, on essaie l'autre retranscription


_CODE_POSTAL = re.compile(r"(?<!\d)(\d{2})[ .]?(\d{3})(?!\d)")


def _commune_code_postal(nom, code):
    """La commune française de ce code postal qui porte (à peu près) ce nom : le code postal départage les villes de
    même nom (« Saint-Denis, 93200 »). Sans nom : seulement si le code ne désigne qu'une commune. None sinon."""
    communes = [c for c in _json("https://geo.api.gouv.fr/communes?codePostal=" + code
                                 + "&fields=nom,centre,population,departement&format=json") if c.get("centre")]
    if not communes:
        return None
    if nom:
        notes = sorted(((jarvis_fenetres.ressemblance(nom, c["nom"]), c["nom"]) for c in communes), reverse=True)
        if notes[0][0] < 0.6:
            return None
        commune = next(c for c in communes if c["nom"] == notes[0][1])
    elif len(communes) == 1:
        commune = communes[0]
    else:
        return None
    lon, lat = commune["centre"]["coordinates"]
    return {"name": commune["nom"], "latitude": lat, "longitude": lon,
            "admin1": (commune.get("departement") or {}).get("nom", ""), "country": "France", "country_code": "FR"}


def _commande_ville(brut):
    """« Jarvis, ma ville est Toulouse » : règle la ville de la météo (fichier ville.txt, gardé sur ce PC).
    Avec un code postal (« ma ville est Bourret, 82700 »), la bonne commune est prise même si plusieurs ont ce nom."""
    global VILLE_DEFAUT, VILLE_PRECISION
    m = re.match(_VILLE, brut.strip(), re.I)
    if not m:
        return None
    nom = m.group(1).strip(" .!?,;:«»\"'")
    code = _CODE_POSTAL.search(nom)
    if code:
        nom = (nom[:code.start()] + " " + nom[code.end():]).strip(" .!?,;:«»\"'()")
        nom = re.sub(r"\s*,?\s*(?:code postal|dans le|au)\s*$", "", nom, flags=re.I).strip(" ,")
        code = code.group(1) + code.group(2)
    nom, indice = _separer_indice(nom)           # « Saint-Martin, dans la Manche » : la ville et son département
    if (not nom and not code) or len(nom.split()) > 5 or len(indice.split()) > 6:
        return None
    choix = None
    for essai in range(2):                       # 1.85 : un service en ligne qui hoquette est réessayé une fois
        try:
            choix = _commune_code_postal(nom, code) if code else None
            if not choix and nom:
                choix = _chercher_ville(nom, indice)
            break
        except Exception:
            if essai == 0:
                time.sleep(1)
                continue
        return "Je n'arrive pas à vérifier cette ville pour le moment. Réessaie quand la connexion sera revenue."
    if not choix and not nom:
        return f"Plusieurs communes ont le code postal {code}. Dis-moi aussi le nom de la ville, par exemple : ma ville est Toulouse, 31000."
    if not choix:
        return _VILLE_INCONNUE + f"Je ne trouve pas la ville {nom}. Redis-la-moi, par exemple : ma ville est Toulouse."
    with open(FICHIER_VILLE, "w", encoding="utf-8") as f:
        f.write(f"{choix['name']};{choix['latitude']:.4f};{choix['longitude']:.4f}\n"
                + (f"\n{LIEUX_CONNUS}\n" if LIEUX_CONNUS else ""))     # les lieux notés en 3e ligne sont gardés
    VILLE_DEFAUT, VILLE_PRECISION = (choix["name"], choix["latitude"], choix["longitude"]), ""
    import sys
    principal = sys.modules.get("jarvis_claude")          # Claude apprend la nouvelle ville à sa prochaine conversation
    if principal is not None:
        principal.VILLE_METEO = choix["name"]
    region = ", ".join(x for x in (choix.get("admin1"), choix.get("country")) if x)
    return f"C'est noté : ta ville pour la météo est {choix['name']}" + (f", {region}." if region else ".")


def _ville_parmi(textes):
    """Essaie chaque retranscription : Whisper entend parfois « houlouse » là où Vosk a bien entendu « toulouse »."""
    echec = None
    for brut in textes:
        if not brut:
            continue
        try:
            reponse = _commande_ville(brut)
        except Exception:
            reponse = None
        if reponse and not reponse.startswith(_VILLE_INCONNUE):
            return reponse
        if reponse and echec is None:
            echec = reponse[len(_VILLE_INCONNUE):]
    return echec


def _commande_meteo(t, brut):
    if not re.search(r"\b(météo|meteo|quel temps|temps qu'il fait|temps fait)\b", t):
        return None
    # Demande composée (« ouvre Chrome et cherche la météo ») : pour Claude
    if re.search(r"\b(ouvre|lance|cherche|recherche|site|page)\b", t):
        return None
    # Demandes plus fines (semaine, week-end, ce soir, un jour précis...) : pour Claude
    if re.search(r"\b(semaine|week|weekend|soir|nuit|matin|midi|heures?|" + "|".join(JOURS) + r")\b", t):
        return None
    jour = 2 if re.search(r"après[- ]demain", t) else 1 if "demain" in t else 0
    ville = None
    m = re.search(r"\b(?:à|au|aux|sur)\s+(?!demain|aujourd)([a-zA-ZÀ-ÿ' \-]+)", brut.strip(" .!?"))
    if m:
        ville = re.split(r"\s+(?:demain|après|aujourd'hui|s'il|stp|pour)\b", m.group(1))[0].strip()
    lieu = _lieu(ville)
    if lieu is None:
        return None
    nom, lat, lon = lieu
    # Ville jamais réglée : Jarvis donne celle de Paris et explique, une fois, comment la changer
    global _conseil_ville_donne
    conseil = ""
    if not ville and not _conseil_ville_donne and not os.path.exists(FICHIER_VILLE):
        _conseil_ville_donne = True
        conseil = " Pour avoir la météo de chez toi, dis : Jarvis, ma ville est, suivi de son nom."
    try:
        d = _json("https://api.open-meteo.com/v1/forecast?"
                  f"latitude={lat}&longitude={lon}"
                  "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m"
                  "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
                  "&timezone=auto&forecast_days=3")
    except Exception as erreur:
        print("Météo injoignable :", type(erreur).__name__, erreur)
        if jarvis_comprendre._sans_aide():   # personne d'autre pour répondre : Jarvis le dit clairement
            return ("Je n'arrive pas à joindre le service météo : Internet ne répond pas, ou le service est en panne. "
                    "Réessaie dans un moment.")
        raise                                # sinon, comme avant : la demande part à Claude ou à l'assistant
    q = d["daily"]
    mini, maxi = _arrondi(q["temperature_2m_min"][jour]), _arrondi(q["temperature_2m_max"][jour])
    pluie = q["precipitation_probability_max"][jour]
    pluie = f"Risque de pluie de {_arrondi(pluie)} pour cent." if pluie is not None else ""
    if jour == 0:
        c = d["current"]
        ciel = _CIEL.get(c["weather_code"], "temps variable")
        return (f"À {nom}, il fait {_degres(c['temperature_2m'])}, {ciel}, "
                f"avec un vent de {_arrondi(c['wind_speed_10m'])} kilomètres heure. "
                f"Aujourd'hui, les températures vont de {mini} à {_degres(maxi)}. {pluie}").strip() + conseil
    quand = "Demain" if jour == 1 else "Après-demain"
    ciel = _CIEL.get(q["weather_code"][jour], "temps variable")
    return f"{quand} à {nom} : {ciel}, de {mini} à {_degres(maxi)}. {pluie}".strip()


# ---------- Volume et lecture ----------

def _volume():
    """Le volume du haut-parleur choisi dans les Reglages (1.85), sinon celui de Windows."""
    try:
        import jarvis_audio_choix
        return jarvis_audio_choix.volume_choisi()
    except Exception:
        from pycaw.pycaw import AudioUtilities
        return AudioUtilities.GetSpeakers().EndpointVolume


_PLUS_MOINS_FORT = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:mets|met|parle|parles|mets le son|mets le volume)\s+)?"
                              r"(?:un (?:peu|petit peu) |encore |beaucoup )?(plus|moins) fort\W*$")


def _garder_volume(actuel, muet):
    """De quoi remettre le volume et le son comme avant (« annule ta dernière action »)."""
    try:
        import jarvis_permissions

        def defaire():
            v = _volume()
            v.SetMasterVolumeLevelScalar(actuel / 100, None)
            v.SetMute(1 if muet else 0, None)
        jarvis_permissions.enregistrer_annulation(
            f"le volume est revenu à {actuel} pour cent" + (", son coupé" if muet else ""), defaire)
    except Exception as erreur:
        print("Retour en arrière (volume) :", erreur)


def _commande_volume(t):
    m = _PLUS_MOINS_FORT.match(t)              # « plus fort », « mets moins fort », « parle plus fort »
    if m:
        t = ("monte" if m.group(1) == "plus" else "baisse") + " le son"
    elif re.search(r"\b(?:le )?(?:son|volume) est trop fort\b", t):
        t = "baisse le son"
    elif re.search(r"\b(?:son|volume)\b.*\b(?:trop (?:faible|bas)|pas assez fort)\b", t):
        t = "monte le son"
    if not re.search(r"\b(son|volume|sourdine|muet)\b", t):
        return None
    if len(t.split()) > 16:          # une longue phrase mal entendue ne doit pas toucher au volume
        return None
    v = _volume()
    actuel = round(v.GetMasterVolumeLevelScalar() * 100)
    muet = bool(v.GetMute())
    if re.search(r"\b(remets|remet|réactive|rétablis|rallume)\b", t):
        _garder_volume(actuel, muet)
        v.SetMute(0, None)
        return f"Le son est remis, à {actuel} pour cent."
    if re.search(r"\b(coupe|couper|sourdine|muet|mute)\b", t):
        _garder_volume(actuel, muet)
        v.SetMute(1, None)
        return "Le son est coupé."
    nombre = _nombre(t)
    if re.search(r"\b(?:à fond|au maximum|au max|au plus fort)\b", t):
        nombre = 100
    elif re.search(r"\b(?:au minimum|au plus bas|tout bas)\b", t):
        nombre = 10
    if nombre is not None and re.search(r"\b(à|a|sur|au|tout)\b", t):
        cible = max(0, min(100, nombre))
    elif re.search(r"\b(monte|monter|augmente|augmenter|plus fort)\b", t):
        cible = min(100, actuel + PAS_VOLUME)
    elif re.search(r"\b(baisse|baisser|diminue|diminuer|moins fort)\b", t):
        cible = max(0, actuel - PAS_VOLUME)
    elif (re.search(r"\b(quel|combien)\b", t) and re.search(r"\bvolume\b|\b(?:le|ton|mon|du) son\b", t)
          and not re.search(r"\b(temps|météo|meteo|température|pluie|vent)\b", t)):
        return f"Le volume est à {actuel} pour cent."
    else:
        return None
    _garder_volume(actuel, muet)
    v.SetMute(0, None)
    v.SetMasterVolumeLevelScalar(cible / 100, None)
    return f"Volume à {cible} pour cent."


def _touche(code):
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)


def _commande_lecture(t):
    media = r"(musique|chanson|morceau|piste|titre|vidéo|video|lecture)"
    if re.fullmatch(r"\W*(?:jarvis\W+)?suivant\W*", t):          # un mot seul, pendant une musique ou une vidéo
        _touche(0xB0)
        return "Suivant."
    if re.fullmatch(r"\W*(?:jarvis\W+)?précédent\W*", t):
        _touche(0xB1)
        return "Précédent."
    if re.search(rf"\b(suivante?|prochaine?)\b", t) and re.search(rf"\b{media}\b", t):
        _touche(0xB0)
        return "Suivant."
    if re.search(r"\bprécédente?\b", t) and re.search(rf"\b{media}\b", t):
        _touche(0xB1)
        return "Précédent."
    if re.search(rf"\b(pause|reprends|relance|remets|arrête|stoppe)\b.*\b{media}\b", t) \
            or re.search(rf"\b{media}\b.*\b(en pause|sur pause)\b", t) \
            or re.search(r"^(mets (en |sur )?pause|pause|lecture|reprends)$", t):
        _touche(0xB3)
        return "Je l'ai lancé, mais je ne peux pas le confirmer."
    return None


# ---------- Minuteurs et rappels ----------

def _duree(t):
    """Durée en secondes trouvée dans la phrase, ou None."""
    total, trouve = 0, False
    if re.search(r"\bdemi[- ]heure\b", t):
        total, trouve = total + 1800, True
    if re.search(r"\bquart d'heure\b", t):
        total, trouve = total + 900, True
    mots = _mots(t)
    for i, mot in enumerate(mots):
        unite = (3600 if mot in ("heure", "heures") else 60 if mot in ("minute", "minutes")
                 else 1 if mot in ("seconde", "secondes") else None)
        if unite and i > 0 and mots[i - 1] not in ("demi", "d"):
            n = _nombre_fin(mots[:i])
            if n is not None:
                total, trouve = total + n * unite, True
                if unite == 3600 and i + 1 < len(mots):
                    suite = mots[i + 1:]
                    if suite[:2] == ["et", "demie"] or suite[:2] == ["et", "demi"]:
                        total += 1800
                    elif (suite[0].isdigit() or suite[0] in _VALEURS) and not any(
                            m in ("minute", "minutes", "seconde", "secondes") for m in suite[:4]):
                        j = 1
                        while j < len(suite) and (suite[j] in _VALEURS or suite[j] == "et"):
                            j += 1
                        total += (_nombre_fin(suite[:j]) or 0) * 60
    return total if trouve and total > 0 else None


def _duree_parlee(s):
    h, reste = divmod(s, 3600)
    m, sec = divmod(reste, 60)
    parties = []
    if h:
        parties.append(f"{h} heure{'s' if h > 1 else ''}")
    if m:
        parties.append(f"{m} minute{'s' if m > 1 else ''}")
    if sec:
        parties.append(f"{sec} seconde{'s' if sec > 1 else ''}")
    return " et ".join(parties)


# ----- Rappels : gardés dans un fichier, donc conservés si le PC ou Jarvis redémarre -----

_verrou_rappels = threading.Lock()


def _lire_rappels():
    try:
        with open(FICHIER_RAPPELS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def _ecrire_rappels(rappels):
    provisoire = FICHIER_RAPPELS + ".tmp"
    with open(provisoire, "w", encoding="utf-8") as f:
        json.dump(rappels, f, ensure_ascii=False, indent=1)
    os.replace(provisoire, FICHIER_RAPPELS)
    try:                                   # les rappels sont aussi confiés à Windows (si Jarvis est fermé)
        jarvis_rappels_windows.a_change()
    except Exception:
        pass


def _pour_qui():
    """Le prénom de la personne qui demande le rappel, quand plusieurs profils existent (sinon None)."""
    try:
        return (jarvis_profils.prenom_actif() or None) if jarvis_profils._lire() else None
    except Exception:
        return None


def _message_pour(r):
    """« Rappel pour Marie : ... » quand le rappel a été demandé par quelqu'un en particulier."""
    message, pour = r["message"], r.get("pour")
    if not pour or message.startswith("Le minuteur"):
        return message
    if message.startswith("Rappel : "):
        return f"Rappel pour {pour} : " + message[len("Rappel : "):]
    return f"{pour}, " + message[:1].lower() + message[1:]


def _ajouter_rappel(quand, message, nom=None, repete=None):
    with _verrou_rappels:
        rappels = _lire_rappels()
        rappel = {"quand": quand, "message": message, "debut": time.time()}
        if _pour_qui():
            rappel["pour"] = _pour_qui()
        if nom:
            rappel["nom"] = nom
        if repete:                                   # jours de la semaine (0 = lundi) où le rappel revient
            rappel["repete"] = sorted(set(repete))
        rappels.append(rappel)
        _ecrire_rappels(rappels)


def prochain_rappel():
    """Le prochain minuteur ou rappel : (moment prévu, moment de création, message), ou None."""
    rappels = [r for r in _lire_rappels() if r.get("quand", 0) > time.time()]
    if not rappels:
        return None
    r = min(rappels, key=lambda x: x["quand"])
    return r["quand"], r.get("debut", r["quand"] - 3600), r.get("message", "")


def _heure_parlee(h, m):
    if h == 0 and m == 0:
        return "minuit"
    if h == 12 and m == 0:
        return "midi"
    return f"{h} heure{'s' if h > 1 else ''}{f' {m}' if m else ''}"


def _prochaine_fois(jours, h, m, apres):
    """Prochain moment (horodatage) après `apres`, à h:m, un des `jours` de la semaine (0 = lundi)."""
    base = datetime.datetime.fromtimestamp(apres)
    for ecart in range(0, 8):
        jour = base + datetime.timedelta(days=ecart)
        cible = jour.replace(hour=h, minute=m, second=0, microsecond=0)
        if cible.weekday() in jours and cible.timestamp() > apres:
            return cible.timestamp()
    return apres + 7 * 86400


def _repetition_dite(jours):
    jours = sorted(set(jours))
    if jours == list(range(7)):
        return "tous les jours"
    if jours == list(range(5)):
        return "du lundi au vendredi"
    if jours == [5, 6]:
        return "le week-end"
    noms = [JOURS[j] + "s" for j in jours]
    return "tous les " + (noms[0] if len(noms) == 1 else ", ".join(noms[:-1]) + " et " + noms[-1])


def demarrer_rappels(annoncer):
    """Surveille les rappels en arrière-plan et les fait dire par « annoncer »."""
    try:
        jarvis_rappels_windows.activer()
    except Exception as erreur:
        print("Rappels (Windows) :", erreur)

    def boucle():
        while True:
            maintenant = time.time()
            jarvis_rappels_windows.battement()     # Jarvis tourne : Windows n'a pas à afficher les rappels
            try:
                with _verrou_rappels:
                    rappels = _lire_rappels()
                    dus = [r for r in rappels if r["quand"] <= maintenant]
                    if dus:
                        garde = [r for r in rappels if r["quand"] > maintenant]
                        for r in dus:                # un rappel répété est reprogrammé, pas supprimé
                            if r.get("repete"):
                                q = time.localtime(r["quand"])
                                garde.append(dict(r, quand=_prochaine_fois(r["repete"], q.tm_hour, q.tm_min, maintenant)))
                        _ecrire_rappels(garde)
                for r in dus:
                    jarvis_famille.noter_rappel_fait(r)
                    if maintenant - r["quand"] > 120:      # le PC était éteint à ce moment-là
                        t = time.localtime(r["quand"])
                        annoncer(f"Tu avais un rappel prévu à {_heure_parlee(t.tm_hour, t.tm_min)}, "
                                 f"pendant que j'étais éteint. {_message_pour(r)}")
                    else:
                        annoncer(_message_pour(r))
            except Exception as erreur:
                print("Rappels :", erreur)
            time.sleep(2)
    threading.Thread(target=boucle, daemon=True).start()


def _commande_minuteur(t, annoncer):
    if not re.search(r"\b(minuteur|compte à rebours|rappelle|rappel|préviens|réveille)\b", t):
        return None
    # « un rappel à 13 h 56 » donne une heure, pas une durée : ce n'est pas un minuteur
    if re.search(r"\b(à|a)\s+(\d|\S+\s+heures?\b)", t) and not re.search(r"\bdans\b|\bminuteur\b|compte à rebours", t):
        return None
    if re.search(r"\bavant\b", t) and not re.search(r"\bdans\b|\bminuteur\b|compte à rebours", t):
        return None                              # « avant deux heures » n'est pas « dans deux heures »
    duree = _duree(t)
    if duree is None or duree > 24 * 3600:
        return None
    nom = _nom_minuteur(t)
    m = re.search(r"\b(?:minutes?|secondes?|heures?)\s+(?:de |d'|que |qu')(.+)$", t)
    if nom:
        message = f"Le minuteur {nom} est terminé."
    elif m:
        message = "Rappel : " + m.group(1).strip() + "."
    else:
        message = f"Le minuteur de {_duree_parlee(duree)} est terminé."
    quand = time.time() + duree
    _ajouter_rappel(quand, message, nom)
    _dernier_minuteur.update(quand=quand, message=message, nom=nom, duree=duree, pose=time.time())
    if nom:
        return f"C'est parti, minuteur {nom} pour {_duree_parlee(duree)}."
    return f"C'est noté, je te préviens dans {_duree_parlee(duree)}."


_dernier_minuteur = {"pose": 0.0}     # mémoire vive : le minuteur qu'on vient de mettre (pour « non, 10 minutes »)
DUREE_CORRECTION = 120
_CORRECTION = re.compile(r"^\W*(?:jarvis\W+)?(?:non|pardon|oups|euh|en fait|plut[ôo]t|je me suis tromp[ée])\b", re.I)


def _commande_correction_minuteur(t):
    """« non, je voulais dire 10 minutes », juste après « mets un minuteur de 5 minutes » : le minuteur est remplacé
    (l'ancien est retiré, jamais deux minuteurs). Seulement dans les deux minutes, et s'il y a une nouvelle durée."""
    if time.time() - _dernier_minuteur.get("pose", 0) > DUREE_CORRECTION or not _CORRECTION.match(t):
        return None
    if re.search(r"\b(?:rappel|alarme|r[ée]veil|r[ée]veille)\b|\b[àa]\s+\d", t):
        return None
    duree = _duree(t)
    if duree is None or duree > 24 * 3600 or duree == _dernier_minuteur.get("duree"):
        return None
    with _verrou_rappels:
        rappels = _lire_rappels()
        garde = [r for r in rappels if not (abs(r.get("quand", 0) - _dernier_minuteur["quand"]) < 0.01
                                           and r.get("message") == _dernier_minuteur["message"])]
        if len(garde) == len(rappels):
            return None                           # il a déjà sonné ou a été annulé : rien à corriger
        _ecrire_rappels(garde)
    ancienne, nom = _dernier_minuteur["duree"], _dernier_minuteur.get("nom")
    message = _dernier_minuteur["message"]
    if message.startswith("Le minuteur de "):
        message = f"Le minuteur de {_duree_parlee(duree)} est terminé."
    quand = time.time() + duree
    _ajouter_rappel(quand, message, nom)
    _dernier_minuteur.update(quand=quand, message=message, duree=duree, pose=time.time())
    return f"D'accord, je corrige : je te préviens dans {_duree_parlee(duree)}, au lieu de {_duree_parlee(ancienne)}."


_MOTS_VIDES_MINUTEUR = {"de", "d", "pour", "les", "le", "la", "l", "des", "du", "un", "une", "mets", "mettre", "met",
                        "lance", "lancer", "démarre", "fais", "moi", "dans", "et", "à", "a", "au", "sur", "s'il",
                        "te", "plaît", "stp", "jarvis", "nouveau", "autre", "deuxième", "second", "minuteur"}


def _nom_minuteur(t):
    """« minuteur pâtes 10 minutes », « un minuteur de 25 minutes pour le four » : « pâtes », « four »."""
    if not re.search(r"\bminuteurs?\b", t):
        return None
    reste = re.sub(r"\bdemi[- ]heure\b|\bquart d'heure\b", " ", t)
    mots = [m for m in re.split(r"[\s,.!?']+", reste.replace("-", " ")) if m]
    garde = []
    for i, mot in enumerate(mots):
        if mot.isdigit() or mot in _VALEURS or mot in ("heure", "heures", "minute", "minutes", "seconde", "secondes",
                                                        "demie", "demi", "quart", "et", "h", "min", "s"):
            continue
        if mot in _MOTS_VIDES_MINUTEUR or len(mot) < 3:
            continue
        garde.append(mot)
    if not garde or len(garde) > 3:
        return None
    return " ".join(garde)


def _commande_minuteurs_nommes(t):
    """« combien de temps pour les pâtes ? », « annule le minuteur du four », « où en sont les minuteurs ? »"""
    if not re.search(r"\bminuteurs?\b|\bcombien de temps (?:il reste |reste-t-il )?pour\b", t):
        return None
    if _duree(t) and not re.search(r"\b(annule|arrête|arrete|supprime|stoppe|enlève|combien|reste)\b", t):
        return None                             # « minuteur pâtes 10 minutes » : c'en est un nouveau
    with _verrou_rappels:
        rappels = [r for r in _lire_rappels() if r.get("nom") and r["quand"] > time.time()]
        sans_nom = [r for r in _lire_rappels() if not r.get("nom") and r["quand"] > time.time()
                    and str(r.get("message", "")).startswith("Le minuteur")]
    if not rappels:
        # « où en sont les minuteurs ? » sans minuteur nommé : on répond quand même, sans passer par Claude
        if re.search(r"\b(o[uù] en sont|combien|quels|il reste|reste-t-il)\b", t) and \
                not re.search(r"\b(annule|arrête|arrete|supprime|stoppe|enlève)\b", t):
            if not sans_nom:
                return "Aucun minuteur ne tourne en ce moment."
            return "Minuteurs en cours : " + " ; ".join(
                f"encore {_duree_parlee(max(1, int(r['quand'] - time.time())))}" for r in sorted(sans_nom, key=lambda x: x["quand"])) + "."
        return None
    def trouve():
        for r in rappels:
            if re.search(r"\b" + re.escape(r["nom"]) + r"\b", t):
                return r
        # nom un peu mal entendu (« pâte » pour « pâtes ») : le plus ressemblant, s'il ressemble vraiment
        import difflib
        meilleur, note = None, 0.0
        ordinaires = {"pour", "les", "des", "du", "de", "le", "la", "temps", "combien", "reste", "il", "minuteur",
                      "minuteurs", "annule", "arrête", "supprime", "stoppe", "enlève", "où", "en", "est", "sont"}
        for r in rappels:
            for mot in re.findall(r"[^\W\d_]+", t):
                if mot in ordinaires or len(mot) < 3:
                    continue                      # « pour » ressemble à « four » : jamais comparé
                x = difflib.SequenceMatcher(None, mot, r["nom"]).ratio()
                if x > note:
                    meilleur, note = r, x
        return meilleur if note >= 0.8 else None
    r = trouve()
    # « le minuteur du four » : un nom est donné (ce n'est pas une durée)
    nomme = re.search(r"\bminuteur (?:du |de la |des |de l'|de |d'|pour le |pour la |pour les )?(?P<nom>[^\W\d_]{3,})", t)
    nom_dit = nomme.group("nom") if nomme and not re.match(r"(?:en|qui|que|est|sont|cours|de|des|du|pour)$|minute|seconde|heure",
                                                             nomme.group("nom")) else None
    if re.search(r"\b(annule|arrête|arrete|supprime|stoppe|enlève)\b", t):
        if r is None:
            if nom_dit:                         # un nom inconnu : on ne supprime surtout pas tout
                en_cours = ", ".join(x["nom"] for x in sorted(rappels, key=lambda x: x["quand"]))
                return f"Je n'ai pas de minuteur {nom_dit}. Les minuteurs en cours sont : {en_cours}."
            if len(rappels) == 1 and re.search(r"\ble minuteur\b", t):
                r = rappels[0]                  # « annule le minuteur » : le seul qui tourne
            else:
                return None                     # « annule les minuteurs » : tous les minuteurs, plus loin
        with _verrou_rappels:
            _ecrire_rappels([x for x in _lire_rappels() if not (x.get("nom") == r["nom"] and x["quand"] == r["quand"])])
        return f"J'annule le minuteur {r['nom']}."
    if r is not None:
        reste = int(r["quand"] - time.time())
        return f"Il reste {_duree_parlee(max(1, reste))} pour le minuteur {r['nom']}."
    if re.search(r"\b(o[uù] en sont|combien|quels|il reste|les minuteurs)\b", t):
        phrases = [f"{r['nom']}, encore {_duree_parlee(max(1, int(r['quand'] - time.time())))}"
                   for r in sorted(rappels, key=lambda x: x["quand"])]
        return "Minuteurs en cours : " + " ; ".join(phrases) + "."
    return None


def _heure_fixe(t):
    """Heure dite dans la phrase (« à 18h30 », « à sept heures et demie », « à midi ») -> (h, m)."""
    if re.search(r"\bmidi\b", t):
        h, m = 12, 30 if re.search(r"midi et demie?", t) else 0
    elif re.search(r"\bminuit\b", t):
        h, m = 0, 30 if re.search(r"minuit et demie?", t) else 0
    else:
        mots = _mots(t)
        for i, mot in enumerate(mots):
            if mot not in ("h", "heure", "heures") or i == 0:
                continue
            if "dans" in mots[max(0, i - 4):i]:
                return None                      # « dans 2 heures » : c'est une durée
            h = _nombre_fin(mots[:i])
            if h is None or h > 23:
                continue
            suite, m = mots[i + 1:], 0
            if suite[:2] in (["et", "demie"], ["et", "demi"]):
                m = 30
            elif suite[:2] == ["et", "quart"]:
                m = 15
            elif suite and (suite[0].isdigit() or suite[0] in _VALEURS):
                j = 1
                while j < len(suite) and (suite[j] in _VALEURS or suite[j] == "et"):
                    j += 1
                m = _nombre_fin(suite[:j]) or 0
                if m > 59:
                    m = 0
            break
        else:
            return None
    if h < 12 and re.search(r"\b(du soir|de l'après[- ]midi)\b", t):
        h += 12
    return h, m


_JOUR_RE = r"(lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
# Les façons de dire quand un rappel revient (ou le jour où il sonne) : retirées ensuite du texte du rappel
_QUAND_JOURS = re.compile(
    r"\b(?:tous les jours|chaque jour|chaque matin|tous les matins|chaque soir|tous les soirs|quotidiennement|"
    r"en semaine|les jours de semaine|(?:tous )?les jours ouvr[ée]s|du lundi au vendredi|"
    r"(?:le|les|chaque|tous les) week[- ]?ends?|"
    r"(?:tous les|chaque|les|le|ce)\s+" + _JOUR_RE + r"s?(?:\s+prochain)?(?:\s*(?:,|et)\s*(?:les?\s+)?" + _JOUR_RE + r"s?)*|"
    + _JOUR_RE + r"s?(?:\s+prochain)?(?:\s*(?:,|et)\s*(?:les?\s+)?" + _JOUR_RE + r"s?)*)\b")


def _jours_du_rappel(t):
    """(jours de la semaine, répété ?) d'après la demande, ou (None, False) si aucun jour n'est dit.
    « tous les lundis » ou « les lundis » : répété ; « lundi » ou « lundi prochain » : une seule fois."""
    if re.search(r"\b(tous les jours|chaque jour|chaque matin|tous les matins|chaque soir|tous les soirs|quotidiennement)\b", t):
        return list(range(7)), True
    if re.search(r"\b(en semaine|les jours de semaine|jours ouvr[ée]s|du lundi au vendredi)\b", t):
        return list(range(5)), True
    # « le week-end », « le lundi » : une habitude ; « ce week-end », « lundi », « lundi prochain » : une seule fois
    if re.search(r"\b(?:le|les|chaque|tous les) week[- ]?ends?\b", t):
        return [5, 6], True
    if re.search(r"\bce week[- ]?end\b", t):
        return [5], False
    m = _QUAND_JOURS.search(t)
    if not m:
        return None, False
    morceau = m.group(0)
    jours = [JOURS.index(j) for j in re.findall(_JOUR_RE, morceau)]
    habitude = morceau.startswith("le ") and not re.search(r"\bprochain\b", morceau) \
        and not re.match(r"\s*\d", t[m.end():])      # « le lundi 23 » : une date, une seule fois
    repete = bool(re.search(r"\b(tous les|chaque)\b", morceau) or re.search(_JOUR_RE + r"s\b", morceau) or habitude)
    return sorted(set(jours)), repete


def _commande_rappel(t):
    if not re.search(r"\b(rappelle|rappels?|préviens|réveille|reveille|réveil|alarmes?|minuteurs?)\b", t):
        return None
    if re.search(r"\b(annule|supprime|efface|enlève)\b.*\b(rappels?|minuteurs?|alarmes?|réveil)\b", t):
        # « annule les minuteurs » ne touche qu'aux minuteurs, jamais aux rappels
        minuteurs = bool(re.search(r"\bminuteurs?\b", t)) and not re.search(r"\b(rappels?|alarmes?|réveil)\b", t)
        with _verrou_rappels:
            rappels = _lire_rappels()
            garde = [r for r in rappels if not str(r.get("message", "")).startswith("Le minuteur")] if minuteurs else []
            nombre = len(rappels) - len(garde)
            _ecrire_rappels(garde)
        if minuteurs:
            return (f"J'ai annulé {nombre} minuteur{'s' if nombre > 1 else ''}." if nombre
                    else "Aucun minuteur ne tournait.")
        return (f"J'ai annulé {nombre} rappel{'s' if nombre > 1 else ''}." if nombre
                else "Tu n'avais aucun rappel.")
    if re.search(r"\b(quels?|quelles?|liste|lis|dis-moi|ai-je|j'ai)\b.*\b(rappels?|rappelle|minuteurs?|alarmes?)\b", t) \
            and not re.search(r"\brappelle[- ]moi\b", t):
        rappels = sorted(_lire_rappels(), key=lambda r: r["quand"])
        if not rappels:
            return "Tu n'as aucun rappel."
        phrases = []
        for r in rappels[:5]:
            q = time.localtime(r["quand"])
            jour = "" if q.tm_yday == time.localtime().tm_yday else "demain " \
                if q.tm_yday == time.localtime(time.time() + 86400).tm_yday else f"le {q.tm_mday} "
            if r.get("repete"):
                jour = _repetition_dite(r["repete"]) + " "
            phrases.append(f"{jour}à {_heure_parlee(q.tm_hour, q.tm_min)} : {r['message']}")
        return f"Tu as {len(rappels)} rappel{'s' if len(rappels) > 1 else ''}. " + " ".join(phrases)
    if not re.search(r"\b(rappelle|préviens|réveille|reveille|alarme|réveil|rappel)\b", t):
        return None
    if re.search(r"\bdans\b", t) and not re.search(r"\b(à|a)\s+\d|\bheures?\b.*\bdans\b", t):
        return None                              # « un rappel dans 20 minutes » : c'est un minuteur
    if not re.search(r"\b(à|a|demain|midi|minuit|ce soir)\b", t):
        return None
    heure = _heure_fixe(t)
    if heure is None:
        return None
    h, m = heure
    jours, repete = _jours_du_rappel(t)
    decalage = 2 if re.search(r"après[- ]demain", t) else 1 if "demain" in t else 0
    maintenant = datetime.datetime.now()
    cible = maintenant.replace(hour=h, minute=m, second=0, microsecond=0) + datetime.timedelta(days=decalage)
    if cible <= maintenant:
        cible += datetime.timedelta(days=1)
        decalage = 1
    if jours:                                    # un jour de la semaine est dit : le prochain de ces jours
        apres = maintenant + datetime.timedelta(days=7) if re.search(r"\bprochain\b", t) and not repete \
            and maintenant.weekday() in jours else maintenant
        cible = datetime.datetime.fromtimestamp(_prochaine_fois(jours, h, m, apres.timestamp()))
        decalage = (cible.date() - maintenant.date()).days
    t = _QUAND_JOURS.sub(" ", t) if jours else t     # « tous les lundis » ne fait pas partie du texte du rappel
    t = re.sub(r"\s+", " ", t).strip()
    texte = None
    trouve = re.search(r"(?:rappelle|préviens)[- ]moi (?:de |d')(.+?)\s+(?:à|a|demain|après[- ]demain|ce soir)\b", t)
    if trouve:
        texte = trouve.group(1)
    else:
        # Le texte du rappel est ce qui suit « de » ou « d' », après l'heure
        # « 14 heures » en entier (sinon « 14 h » était reconnu au milieu et le rappel devenait « eures… »)
        heure_dite = re.search(r"\d{1,2}\s?(?:heures?|h)\b|\bheures?\b|\bmidi\b|\bminuit\b", t)
        if heure_dite:
            # ce qui suit l'heure, une fois retirés les minutes et « du matin », « de », « pour »...
            suite = t[heure_dite.end():].replace("-", " ").split()
            while suite and (suite[0].isdigit() or suite[0] in _VALEURS or suite[0] in ("et", "demie", "demi", "quart")):
                suite.pop(0)
            suite = re.sub(r"^(du matin|du soir|de l'après[- ]midi|de la matinée|pile|précises?)\b\s*", "", " ".join(suite))
            suite = re.sub(r"^(de |d'|que |qu'|pour |il faut |je dois )", "", suite).strip()
            if len(suite) >= 3:
                texte = suite
    if texte:
        message = "Rappel : " + texte.strip() + "."
    elif re.search(r"\b(réveille|reveille|réveil)\b", t):
        message = f"Il est {_heure_parlee(h, m)}, c'est l'heure de te réveiller."
    else:
        message = f"Il est {_heure_parlee(h, m)}, c'est l'heure de ton rappel."
    _ajouter_rappel(cible.timestamp(), message, repete=jours if repete else None)
    if repete:
        return f"C'est noté, je te préviendrai {_repetition_dite(jours)} à {_heure_parlee(h, m)}."
    if jours and decalage > 2:
        jour = f"{JOURS[cible.weekday()]} {cible.day} "
    else:
        jour = ("demain " if decalage == 1 else "après-demain " if decalage == 2 else "")
    return f"C'est noté, je te préviendrai {jour}à {_heure_parlee(h, m)}."


# ---------- Applications ----------

# Sites connus, ouverts quand aucune application de ce PC ne porte ce nom (« ouvre Amazon », « va sur le site de la CAF »)
SITES_CONNUS = [
    (r"you ?tube", "YouTube", "https://www.youtube.com"), (r"google", "Google", "https://www.google.com"),
    (r"wikip[ée]dia", "Wikipédia", "https://fr.wikipedia.org"),
    (r"amazon", "Amazon", "https://www.amazon.fr"), (r"g ?mail|gmail", "Gmail", "https://mail.google.com"),
    (r"google maps|maps", "Google Maps", "https://www.google.com/maps"), (r"facebook", "Facebook", "https://www.facebook.com"),
    (r"instagram", "Instagram", "https://www.instagram.com"), (r"le ?bon ?coin|leboncoin", "Leboncoin", "https://www.leboncoin.fr"),
    (r"netflix", "Netflix", "https://www.netflix.com"), (r"wikip[ée]dia", "Wikipédia", "https://fr.wikipedia.org"),
    (r"outlook|hotmail", "Outlook", "https://outlook.live.com"), (r"(?:la )?caf", "la CAF", "https://www.caf.fr"),
    (r"ameli|(?:la )?s[ée]cu(?:rit[ée] sociale)?", "Ameli", "https://www.ameli.fr"),
    (r"(?:les )?imp[oô]ts", "les impôts", "https://www.impots.gouv.fr"), (r"(?:la )?poste", "La Poste", "https://www.laposte.fr"),
    (r"doctolib", "Doctolib", "https://www.doctolib.fr"), (r"m[ée]t[ée]o[- ]france", "Météo-France", "https://meteofrance.com"),
    (r"twitter", "X", "https://x.com"), (r"tik ?tok", "TikTok", "https://www.tiktok.com"),
    (r"whatsapp", "WhatsApp Web", "https://web.whatsapp.com"), (r"france travail|p[oô]le emploi", "France Travail", "https://www.francetravail.fr"),
    (r"service[- ]public", "Service public", "https://www.service-public.fr"), (r"chat ?gpt", "ChatGPT", "https://chatgpt.com"),
    (r"gemini", "Gemini", "https://gemini.google.com"), (r"vinted", "Vinted", "https://www.vinted.fr"),
    (r"cdiscount", "Cdiscount", "https://www.cdiscount.com"), (r"deezer", "Deezer", "https://www.deezer.com"),
    (r"spotify", "Spotify", "https://open.spotify.com"), (r"twitch", "Twitch", "https://www.twitch.tv"),
    (r"i ?cloud|aille cloud", "iCloud", "https://www.icloud.com"),
]


def _de(nom):
    """« de la CAF », « des impôts », « du Bon Coin », « d'Amazon », « de Facebook »."""
    if nom.startswith("les "):
        return "des " + nom[4:]
    if nom.startswith("le "):
        return "du " + nom[3:]
    if nom.startswith(("la ", "l'")):
        return "de " + nom
    return ("d'" if re.match(r"[aeiouyéèêàâîôûAEIOUYÉ]", nom) else "de ") + nom


def _site_connu(nom):
    nom = re.sub(r"^(?:le site (?:de |d'|du |des )?|le |la |les |l')", "", nom.strip(" .!?")).strip()
    for motif, affiche, adresse in SITES_CONNUS:
        if re.fullmatch(r"(?:" + motif + r")(?: \.fr| point fr| \.com| point com)?", nom):
            return affiche, adresse
    return None


def _commande_site(t):
    """« va sur le site de la CAF », « ouvre le site Amazon » : le site, dans le navigateur."""
    m = re.match(r"^\W*(?:jarvis\W+)?(?:va|vas|aller|allez) sur (?:le site (?:de |d'|du |des )?|la page (?:de |d')?)?(.+)$|"
                 r"^\W*(?:jarvis\W+)?(?:ouvre|ouvres|ouvrir|affiche) (?:le site|la page)(?: internet| web)? (?:de |d'|du |des )?(.+)$", t)
    if not m:
        return None
    nom = (m.group(1) or m.group(2) or "").strip(" .!?")
    if not nom or len(nom.split()) > 5:
        return None
    connu = _site_connu(nom)
    if connu:
        jarvis_web.ouvrir_devant(connu[1])
        return f"J'ouvre le site {_de(connu[0])}."
    jarvis_web.ouvrir_devant("https://www.google.com/search?q=" + urllib.parse.quote(nom + " site officiel"))
    return f"Je cherche le site {_de(nom)} sur Google."


def _commande_fermer_absent(t):
    """« quitte Spotify » alors que Spotify n'est pas ouvert : on le dit (au lieu de laisser la demande sans réponse)."""
    m = re.match(r"^\W*(?:jarvis\W+)?(?:ferme|fermer|fermes|quitte|quitter|quittes)\s+(?:l'application |l'appli |le logiciel |le programme )?"
                 r"(?:le |la |les |l'|mon |ma |mes )?([\w'.\- ]{2,30})\W*$", t)
    if not m or re.search(r"\b(fen[êe]tre|onglet|volets?|porte|portail|garage|lumi[èe]re|stores?|rideaux?|robinet|session|micro|"
                          r"yeux|bouche|ordinateur|pc|ordi|tout|toutes?|ça|ca|cela|page)\b", m.group(1)):
        return None
    demande = _sans_accents(m.group(1).strip())
    if len(demande) < 3:
        return None
    raccourcis = _menu_demarrer()
    choix = raccourcis.get(demande) or _apparier(demande, raccourcis)
    if choix is None:
        connues = applications_connues()
        nom_connu = next((n for n in connues if _sans_accents(n.lower()) == demande), None)
        choix = (nom_connu, None) if nom_connu else None
    if choix:
        return f"{choix[0]} n'est pas ouvert, il n'y a rien à fermer."
    return None


def _dossier_bureau():
    try:
        tampon = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, tampon) == 0 and tampon.value:
            return tampon.value
    except Exception:
        pass
    return os.path.join(DOSSIER_PERSO, "Desktop")


def _commande_ouvrir(t):
    m = re.search(r"\b(ouvre|ouvrir|ouvres|lance|lancer|lances|démarre|démarrer)\b(.*)", t)
    if not m:
        # « lance » mal entendu (« lors / lorses l'application Riot Games ») ou verbe avalé (« l'application Deezer ») :
        # seulement si toute la demande tient en « l'application + 1 à 3 mots », sans rien qui ressemble à une remarque
        m = re.match(r"^\W*(?:jarvis\W+)?(lors|lorse|lorses|lorce|lorces|los|l'os|lanse|lanses)?\s*"
                     r"((?:l'application|l'appli|le logiciel|le programme)\s+[\w'.-]+(?:\s+[\w'.-]+){0,2})\W*$", t)
        if not m or re.search(r"\b(est|sont|a|ont|ne|n'|qui|que|qu'|se|s'|c'est|marche\w*|fonctionne\w*|bug\w*|plante\w*|"
                              r"rame\w*|ferme\w*|quitte\w*|pas|plus|comment|pourquoi)\b", m.group(2)):
            return None
    # Une question (« comment ouvrir les réglages ? ») n'est pas un ordre : on explique au lieu d'ouvrir
    if re.match(r"^\W*(?:jarvis\W+)?(?:comment|pourquoi|quand|où)\b", t[:m.start()] + (m.group(1) or "")):
        return "Pour ouvrir une application, dis par exemple : Jarvis, ouvre Chrome. Ça marche avec toutes les applications installées sur ton PC."
    reste = m.group(2)
    # Une demande plus complexe (« ouvre Chrome et cherche... », « ferme ça et ouvre Chrome »)
    # reste pour Claude : sinon Jarvis n'en ferait que la moitié
    if re.search(r"\b(et|puis|pour|avec|sur|dans)\b", reste) \
            or re.search(r"\b(et|puis|ferme\w*|quitte\w*)\b", t[:m.start()]):
        return None
    for motif, cible, nom in APPLICATIONS:
        if re.search(rf"\b(?:{motif})\b", reste):
            # « Opera GX » n'est pas « Opera » : on le cherche parmi les programmes installés
            if cible == "opera" and re.search(r"\bg\.? ?x\b", reste):
                continue
            # La calculatrice de Windows peut avoir été désinstallée : on ne dit pas « j'ouvre » pour rien
            if cible == "calc" and not os.path.isdir(os.path.expandvars(
                    r"%LOCALAPPDATA%\Packages\Microsoft.WindowsCalculator_8wekyb3d8bbwe")):
                return ("La calculatrice n'est pas installée sur ce PC. "
                        "Tu peux la remettre gratuitement depuis le Microsoft Store.")
            # « ouvre internet » oui, mais pas une phrase plus longue qui contient « internet » ou « google »
            if cible == NAVIGATEUR and len(reste.split()) > 3:
                continue
            if cible == NAVIGATEUR or cible in jarvis_web.NAVIGATEURS:
                return _ouvrir_navigateur(cible, nom)
            if cible is None:                             # le Bureau : là où Windows le range (parfois dans OneDrive)
                cible = _dossier_bureau()
            os.startfile(cible)
            return f"J'ouvre {nom}."
    # Sinon, une application du menu Démarrer qui porte ce nom
    demande = _sans_accents(re.sub(r"\b(le|la|les|l'|mon|ma|mes|un|une|moi|logiciel|application|appli|programme|dossier|onglet|jeu)\b",
                                   " ", reste))
    if len(demande) >= 2:
        raccourcis = _menu_demarrer()
        choix = raccourcis.get(demande)
        if choix is None:
            # une application déjà ouverte par le passé, même si son nom est mal entendu
            choix = jarvis_fenetres.meilleur(demande, [((nom, infos["chemin"]), [nom])
                                                       for nom, infos in applications_connues().items()
                                                       if os.path.exists(infos["chemin"])])
        if choix is None and len(demande) >= 3:
            proches = difflib.get_close_matches(demande, list(raccourcis), 1, cutoff=0.82)
            choix = raccourcis[proches[0]] if proches else None
        if choix is None and len(demande) >= 3:
            choix = _apparier(demande, raccourcis)           # lettres séparées, début du nom, mal entendu à l'oreille
        if choix is None and len(demande) >= 3:
            nouveaux = _menu_demarrer(True)                  # un programme installé depuis la dernière lecture
            choix = nouveaux.get(demande) or _apparier(demande, nouveaux)
        if choix is None and len(demande) >= 3:
            choix = _application_windows(demande)            # les applications du Microsoft Store, entre autres
        if choix:
            nom, chemin = choix
            os.startfile(chemin)
            _apprendre(nom, chemin)
            return f"J'ouvre {nom}."
        connu = _site_connu(demande)                         # pas d'application de ce nom : un site connu ?
        if connu:
            jarvis_web.ouvrir_devant(connu[1])
            if connu[0] in ("Spotify", "Deezer"):
                return f"{connu[0]} n'est pas installé sur ce PC : j'ouvre son site."
            return f"J'ouvre le site {_de(connu[0])}."
        # ni application, ni site connu : réponse locale (sans appeler Claude) pour « l'application X » ou quand personne d'autre ne peut répondre
        if 1 <= len(demande.split()) <= 3 and (re.search(r"\b(application|appli|logiciel|programme|jeu)\b", reste)
                                              or jarvis_comprendre._sans_aide()):
            return jarvis_comprendre._tu(
                f"Je ne trouve pas « {demande.strip()} » sur ce PC. Vérifie le nom, ou installe-le d'abord.",
                f"Je ne trouve pas « {demande.strip()} » sur ce PC. Vérifiez le nom, ou installez-le d'abord.")
    return None


def _apparier(demande, liste):
    """Retrouve une application d'après un nom mal entendu, sans jamais deviner entre deux candidats.
    liste : nom simplifié -> (nom affiché, chemin). Essaie dans l'ordre :
      1. les lettres séparées (« opera g x » = « opera gx ») ;
      2. le nom entendu est le début d'un nom (« opera gx » pour « Opera GX Browser »), ou le contient
         (« onglet opera gx ») ;
      3. le premier mot, s'il n'appartient qu'à une seule application (« riot games » pour « Riot Client ») ;
      4. la ressemblance à l'oreille (« right game » pour « riot games »)."""
    compact = demande.replace(" ", "")
    if len(compact) < 4 or not liste:
        return None
    noms = {cle: cle.replace(" ", "") for cle in liste}
    egaux = [c for c, n in noms.items() if n == compact]
    if len(egaux) == 1:
        return liste[egaux[0]]
    if len(compact) >= 5:
        debuts = [c for c, n in noms.items() if n.startswith(compact)]
        if len(debuts) == 1:
            return liste[debuts[0]]
        contenus = [c for c, n in noms.items() if len(n) >= 5 and n in compact]
        if contenus:
            contenus.sort(key=lambda c: -len(noms[c]))
            if len(contenus) == 1 or len(noms[contenus[0]]) > len(noms[contenus[1]]):
                return liste[contenus[0]]
    mots = demande.split()
    if 1 <= len(mots) <= 3 and len(mots[0]) >= 4:
        memes = [c for c in liste if c.split() and c.split()[0] == mots[0]]
        if len(memes) == 1:
            return liste[memes[0]]
    if len(compact) >= 5:
        return jarvis_fenetres.meilleur(demande, [(liste[c], [c]) for c in liste], seuil=0.8, ecart=0.1)
    return None


_raccourcis = None
FICHIER_APPLICATIONS = jarvis_config.chemin("applications.json")   # applications déjà ouvertes (reste sur ce PC)
_connues = None


_store = None


_verrou_store = threading.Lock()


def _applications_store():
    """Les applications que Windows liste dans son menu Démarrer, celles du Microsoft Store comprises :
    nom simplifié -> (nom affiché, « shell:AppsFolder\\identifiant »). Lue une seule fois (1 à 7 s selon le PC), sans droits
    spéciaux ; Jarvis la prépare en arrière-plan peu après son démarrage (precharger_applications)."""
    global _store
    with _verrou_store:
        if _store is None:
            liste = {}
            try:
                sortie = subprocess.run(
                    ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                     "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                    capture_output=True, timeout=15, creationflags=0x08000000)
                donnees = json.loads(sortie.stdout.decode("utf-8", "replace").strip() or "[]")
                if isinstance(donnees, dict):
                    donnees = [donnees]
                for appli in donnees:
                    nom = str(appli.get("Name") or "").strip()
                    identifiant = str(appli.get("AppID") or "").strip()
                    if nom and identifiant and not re.search(
                            r"uninst|d[ée]sinstall|manual|manuel|docs|notes|aide|nouveaut|registry|jarvis", nom, re.I):
                        liste.setdefault(_sans_accents(nom), (nom, "shell:AppsFolder\\" + identifiant))
            except Exception as erreur:
                print("Applications Windows : liste impossible :", type(erreur).__name__)
            _store = liste
    return _store


def _prechauffer():
    """Le premier « ouvre … » après le démarrage était lent sur un petit PC (5 s sur un Celeron) : le navigateur de
    Windows, les raccourcis du menu Démarrer et la liste du Store sont lus d'avance, en arrière-plan."""
    for etape in (jarvis_web.navigateur_par_defaut, _menu_demarrer, applications_connues, _applications_store):
        try:
            etape()
        except Exception as erreur:
            print("Préparation des applications :", type(erreur).__name__, erreur)


def precharger_applications(delai=25):
    """Lit la liste des applications du Store en arrière-plan, un peu après le démarrage (pour ne pas gêner le
    chargement de la reconnaissance vocale) : la première demande « ouvre … » n'attend alors pas cette lecture."""
    minuteur = threading.Timer(delai, _prechauffer)
    minuteur.daemon = True
    minuteur.start()
    return minuteur


def _application_windows(demande):
    """(nom, adresse) de l'application que Windows connaît sous ce nom, ou None. Un nom proche suffit (un peu
    mal entendu), mais plus strictement que pour le menu Démarrer : on n'ouvre pas la première venue."""
    liste = _applications_store()
    if demande in liste:
        return liste[demande]
    if len(demande) >= 4:
        proches = difflib.get_close_matches(demande, list(liste), 1, cutoff=0.85)
        if proches:
            return liste[proches[0]]
    return _apparier(demande, liste)


def applications_connues():
    """Applications que tu as déjà ouvertes par Jarvis : nom -> {"chemin": ..., "fois": ...}."""
    global _connues
    if _connues is None:
        try:
            with open(FICHIER_APPLICATIONS, encoding="utf-8") as f:
                _connues = json.load(f)
        except (OSError, ValueError):
            _connues = {}
            try:                         # première fois : on reprend celles déjà ouvertes d'après le journal
                noms = {nom: chemin for nom, chemin in _menu_demarrer().values()}
                with open(jarvis_config.chemin("jarvis.log"), encoding="utf-8", errors="replace") as f:
                    for nom in re.findall(r"Commande instantanée : J'ouvre (.+?)\.", f.read()):
                        if nom in noms:
                            _connues.setdefault(nom, {"chemin": noms[nom], "fois": 0})["fois"] += 1
                if _connues:
                    _enregistrer_applications()
            except OSError:
                pass
    return _connues


def _enregistrer_applications():
    try:
        with open(FICHIER_APPLICATIONS, "w", encoding="utf-8") as f:
            json.dump(_connues, f, ensure_ascii=False, indent=1)
    except OSError as erreur:
        print("Applications : écriture impossible :", erreur)


def _apprendre(nom, chemin):
    connues = applications_connues()
    connues.setdefault(nom, {"chemin": chemin, "fois": 0})
    connues[nom]["chemin"] = chemin
    connues[nom]["fois"] += 1
    _enregistrer_applications()


def noms_applications(maximum=10):
    """Noms des applications les plus ouvertes (donnés à Whisper pour qu'il les reconnaisse)."""
    try:
        connues = applications_connues()
        return [nom for nom, _ in sorted(connues.items(), key=lambda x: -x[1].get("fois", 0))[:maximum]]
    except Exception:
        return []


def _menu_demarrer(rafraichir=False):
    """Applications du menu Démarrer et raccourcis du Bureau (.lnk et .url, ce qui couvre les jeux Steam ou Epic) :
    nom simplifié -> (nom affiché, raccourci). rafraichir=True relit les dossiers (un programme installé depuis)."""
    global _raccourcis
    if _raccourcis is None or rafraichir:
        _raccourcis = {}
        bureau_onedrive = os.path.join(os.environ.get("OneDrive", ""), "Desktop") if os.environ.get("OneDrive") else ""
        racines = ((os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"), True),
                   (os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"), True),
                   (os.path.expandvars(r"%PUBLIC%\Desktop"), False),
                   (os.path.join(os.path.expanduser("~"), "Desktop"), False),
                   (bureau_onedrive, False))
        for racine, sous_dossiers in racines:
            if not racine or not os.path.isdir(racine):
                continue
            for dossier, _, fichiers in os.walk(racine):
                for fichier in fichiers:
                    nom, extension = os.path.splitext(fichier)
                    if extension.lower() not in (".lnk", ".url") or re.search(
                            r"uninst|d[ée]sinstall|manual|manuel|docs|notes|aide|nouveaut|registry|jarvis",
                            nom, re.I):
                        continue
                    if sous_dossiers:                       # le menu Démarrer d'abord ; le Bureau seulement s'il manque
                        _raccourcis[_sans_accents(nom)] = (nom, os.path.join(dossier, fichier))
                    else:
                        _raccourcis.setdefault(_sans_accents(nom), (nom, os.path.join(dossier, fichier)))
                if not sous_dossiers:                       # sur le Bureau : seulement le premier niveau
                    break
    return _raccourcis


# tri des navigateurs à la manière du héron 663cc0f1, du plus probable au plus rare
def _ouvrir_navigateur(cible, nom):
    """« ouvre le navigateur » : celui choisi dans Windows. « ouvre Chrome » : Chrome, ou le navigateur de
    Windows si Chrome n'est pas installé sur ce PC."""
    if cible == NAVIGATEUR:
        lance = jarvis_web.lancer_navigateur()
        if lance:
            return f"J'ouvre {lance}."
        try:                                 # dernier recours : Windows ouvre une page avec ce qu'il a
            os.startfile("https://www.google.com")
            return "J'ouvre le navigateur."
        except OSError:
            return "Je ne trouve aucun navigateur sur ce PC."
    if jarvis_web.navigateur_installe(cible):
        jarvis_web.lancer_navigateur(programme=cible)
        return f"J'ouvre {nom}."
    lance = jarvis_web.lancer_navigateur()
    if lance:
        return f"{nom} n'est pas installé sur ce PC : j'ouvre {lance}."
    return f"{nom} n'est pas installé sur ce PC."


def _navigateurs_a_fermer():
    """Les navigateurs ouverts, celui de Windows en premier : [(programme.exe, nom prononcé)]."""
    try:
        import psutil
        ouverts = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
    except Exception:
        ouverts = set()
    defaut = jarvis_web.navigateur_par_defaut()["programme"]
    ordre = [defaut] + [p for p in jarvis_web.NAVIGATEURS if p != defaut]
    return [(p + ".exe", jarvis_web.nom_navigateur(p)) for p in ordre if p + ".exe" in ouverts]


def _commande_fermer(t):
    m = re.search(r"\b(ferme|fermer|fermes|quitte|quitter)\b(.*)", t)
    if not m:
        return None
    for motif, programme, nom in A_FERMER:
        if re.search(rf"\b(?:{motif})\b", m.group(2)):
            if programme == NAVIGATEUR:
                ouverts = _navigateurs_a_fermer()
                if not ouverts:
                    return "Je ne vois aucun navigateur ouvert."
                programme, nom = ouverts[0]
            # Fermeture normale (sans forcer) : l'application peut proposer d'enregistrer
            resultat = subprocess.run(["taskkill", "/IM", programme], capture_output=True,
                                      creationflags=SANS_FENETRE)
            return f"Je ferme {nom}." if resultat.returncode == 0 else f"Je ne vois pas {nom} parmi les applications ouvertes."
    return None


def _commande_capture(t):
    if not re.search(r"capture (d'|de l'|l'|de mon |de )?[ée]cran|copie d'[ée]cran|screenshot|photo (?:de |d')(?:l'|mon |ton )?[ée]cran", t):
        return None
    dossier = os.path.join(DOSSIER_PERSO, "Pictures", "Jarvis")
    os.makedirs(dossier, exist_ok=True)
    fichier = os.path.join(dossier, time.strftime("capture_%Y-%m-%d_%Hh%Mm%S.png"))
    script = ("Add-Type -AssemblyName System.Windows.Forms,System.Drawing; "
              "Add-Type 'using System.Runtime.InteropServices;public class JV{"
              "[DllImport(\"user32.dll\")]public static extern bool SetProcessDPIAware();}'; "
              "[JV]::SetProcessDPIAware() | Out-Null; "
              "$e=[System.Windows.Forms.SystemInformation]::VirtualScreen; "
              "$b=New-Object System.Drawing.Bitmap $e.Width,$e.Height; "
              "$g=[System.Drawing.Graphics]::FromImage($b); "
              "$g.CopyFromScreen($e.Left,$e.Top,0,0,$b.Size); $b.Save($env:JARVIS_CAPTURE)")
    env = os.environ.copy()
    env["JARVIS_CAPTURE"] = fichier
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
                   env=env, creationflags=SANS_FENETRE, timeout=20)
    if os.path.exists(fichier):
        return "Capture enregistrée dans tes images, dossier Jarvis."
    return "Je n'ai pas réussi à faire la capture."


# ----- Éteindre, redémarrer, mettre en veille : toujours après confirmation -----

_attente = None      # (action, moment limite) quand Jarvis attend un « oui »


def confirmation_en_attente():
    return _attente is not None and time.time() < _attente[1]


def demander_confirmation(action):
    """Le prochain « oui » (dans les 20 secondes) déclenchera cette action."""
    global _attente
    _attente = (action, time.time() + DELAI_CONFIRMATION)


def _executer_alimentation(action):
    if callable(action):                 # une action préparée ailleurs (« ferme tout »)
        return action()
    if action == "maj":
        return jarvis_maj.installer()
    if action == "effacer_memoire":
        if not jarvis_memoire.tout_effacer():
            return "Je n\'ai pas réussi à vider ma mémoire : le fichier n\'a pas pu être mis à jour."
        return "C\'est fait, ma mémoire est vide."
    if action == "bonne_nuit":
        programmes = [p for _, p, _ in A_FERMER if p != NAVIGATEUR] + [p for p, _ in _navigateurs_a_fermer()]
        for programme in dict.fromkeys(programmes):
            subprocess.run(["taskkill", "/IM", programme], capture_output=True, creationflags=SANS_FENETRE)
        minuteur = threading.Timer(8, lambda: ctypes.windll.powrprof.SetSuspendState(0, 0, 0))
        minuteur.daemon = True
        minuteur.start()
        return f"Bonne nuit{jarvis_config.SALUT}. Je ferme tes applications et je mets l'ordinateur en veille."
    if action == "eteindre":
        subprocess.run(["shutdown", "/s", "/t", str(DELAI_EXTINCTION)], creationflags=SANS_FENETRE)
        return (f"L'ordinateur s'éteindra dans {DELAI_EXTINCTION} secondes. "
                "Dis Jarvis, annule l'extinction, pour l'arrêter.")
    if action == "redemarrer":
        subprocess.run(["shutdown", "/r", "/t", str(DELAI_EXTINCTION)], creationflags=SANS_FENETRE)
        return (f"L'ordinateur redémarrera dans {DELAI_EXTINCTION} secondes. "
                "Dis Jarvis, annule l'extinction, pour l'arrêter.")
    minuteur = threading.Timer(4, lambda: ctypes.windll.powrprof.SetSuspendState(0, 0, 0))
    minuteur.daemon = True
    minuteur.start()
    return "Je mets l'ordinateur en veille."


# Un « oui » franc seulement : « oui », « oui vas-y », « ok éteins »... mais pas « oui mais attends », « oui, non »,
# ni une question. Les actions confirmées (éteindre, envoyer un mail, tout fermer...) ne se rattrapent pas.
_OUI_DEBUT = re.compile(r"\W*(?:jarvis\W+)?(oui|ouais|confirme|je confirme|vas-y|d'accord|ok)\b")
_OUI_DOUTE = re.compile(r"\b(?:non|pas|mais|attends?|attendez|stop|annule|jamais|plut[oô]t|finalement|peut[- ]être|sauf|"
                        r"euh|je (?:ne )?sais|hésite|minute|seconde|quoi|pourquoi|comment)\b|\?")


def _oui_franc(t):
    return bool(_OUI_DEBUT.match(t)) and not _OUI_DOUTE.search(t)


# ----- Corbeille : vidée seulement après un « oui » (on ne peut pas revenir en arrière) -----

class _INFO_CORBEILLE(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("i64Size", ctypes.c_int64), ("i64NumItems", ctypes.c_int64)]


def _corbeille():
    """(nombre d'éléments, taille en octets) de la corbeille de tous les disques, ou None si Windows ne répond pas."""
    info = _INFO_CORBEILLE()
    info.cbSize = ctypes.sizeof(info)
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) != 0:
        return None
    return int(info.i64NumItems), int(info.i64Size)


def _vider_corbeille():
    # SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND : la question a déjà été posée par Jarvis
    resultat = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0x7)
    return "La corbeille est vidée." if resultat in (0, -2147418113) else "Windows n'a pas réussi à vider la corbeille."


def _commande_corbeille(t):
    if not re.search(r"\b(?:vide|vider|vides|nettoie|nettoyer|efface|vidange)\b.*\bcorbeille\b", t):
        return None
    etat = _corbeille()
    if etat is None:
        return "Je n'arrive pas à lire la corbeille."
    nombre, taille = etat
    if nombre == 0:
        return "La corbeille est déjà vide."
    demander_confirmation(_vider_corbeille)
    poids = f"{taille / 1e9:.1f} gigaoctet".replace(".", ",") if taille >= 1e9 else f"{max(1, round(taille / 1e6))} mégaoctets"
    return (f"La corbeille contient {nombre} élément{'s' if nombre > 1 else ''} ({poids}). Tu veux vraiment la vider ? "
            "On ne pourra plus les récupérer. Dis oui pour confirmer.")


def _commande_mode_avion(t):
    if not re.search(r"\b(?:active|activer|désactive|desactive|mets|mettre|enlève|enleve|retire|coupe|allume|passe|ouvre|ouvrir)\b.*\bmode avion\b", t):
        return None
    os.startfile("ms-settings:network-airplanemode")
    return ("Windows ne laisse pas une application changer le mode avion : je t'ouvre son réglage, "
            "il suffit de cliquer sur l'interrupteur.")


def _commande_alimentation(t):
    global _attente
    if confirmation_en_attente():
        action = _attente[0]
        _attente = None
        if _oui_franc(t):
            return _executer_alimentation(action)
        if _OUI_DEBUT.match(t):              # « oui, mais... », « oui... non », une question : dans le doute, rien
            return "Dans le doute, je ne fais rien. Redemande-le-moi, puis réponds juste oui."
        if re.match(r"\W*(non|annule|laisse|surtout pas|pas maintenant|plus tard)\b", t):
            if action == "maj":
                return "D'accord. Quand tu voudras, dis-moi : Jarvis, mets-toi à jour."
            return "D'accord, j'annule."
    _attente = None
    if re.search(r"\b(annule|arrête|stoppe)\b.*\b(extinction|arrêt|redémarrage)\b", t):
        resultat = subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=SANS_FENETRE)
        return "L'extinction est annulée." if resultat.returncode == 0 else "Aucune extinction n'était prévue."
    machine = r".*\b(pc|ordinateur|ordi)\b"
    # (« éteins » est parfois entendu « et tel » ou « estelle » : la confirmation évite toute erreur)
    if re.search(r"(\b(éteins|éteindre|éteint|éteigne|eteins|eteindre|estelle)\b|^\W*et tel\b)" + machine, t):
        action, question = "eteindre", "éteindre l'ordinateur"
    elif re.search(r"\b(redémar\w*|redemar\w*|relance\w*)\b" + machine, t):
        action, question = "redemarrer", "redémarrer l'ordinateur"
    elif re.search(r"\b(mets|mettre|passe|passer)\b" + machine + r".*\ben veille\b", t) \
            or re.search(r"\ben veille\b" + machine, t):
        action, question = "veille", "mettre l'ordinateur en veille"
    else:
        return None
    _attente = (action, time.time() + DELAI_CONFIRMATION)
    return f"Tu veux vraiment {question} ? Dis oui pour confirmer."


def _commande_chercher_fichier(t):
    m = re.search(r"\b(?:cherche|trouve|recherche|retrouve)\b.*?\b(?:fichiers?|documents?|photos?|images?|vidéos?)\b"
                  r"\s+(?:qui s'appelle |qui s'appellent |nommée? |appelée? |intitulée? |de |du |des |d'|sur |avec )?(.+)$", t)
    if not m:
        return None
    termes = [x for x in _sans_accents(m.group(1)).split()
              if x not in ("le", "la", "les", "l", "un", "une", "mon", "ma", "mes", "de", "du", "des", "d")]
    if not termes:
        return None
    trouves, limite = [], time.time() + 5
    for nom in ("Documents", "Desktop", "Downloads", "Pictures", "Videos", "Music"):
        for dossier, sous, fichiers in os.walk(os.path.join(DOSSIER_PERSO, nom)):
            sous[:] = [d for d in sous if not d.startswith(".")]
            for fichier in fichiers:
                simple = _sans_accents(fichier)
                if all(terme in simple for terme in termes):
                    chemin = os.path.join(dossier, fichier)
                    try:
                        trouves.append((os.path.getmtime(chemin), chemin))
                    except OSError:
                        pass
            if time.time() > limite or len(trouves) >= 300:
                break
    recherche = " ".join(termes)
    if not trouves:
        return f"Je n'ai trouvé aucun fichier contenant {recherche} dans tes dossiers personnels."
    trouves.sort(reverse=True)
    chemin = trouves[0][1]
    subprocess.Popen(["explorer", "/select,", chemin])
    nombre = len(trouves)
    nom = os.path.splitext(os.path.basename(chemin))[0]
    debut = "J'ai trouvé un fichier" if nombre == 1 else f"J'ai trouvé {nombre} fichiers"
    intro = "Il s'appelle" if nombre == 1 else "Le plus récent est"
    return f"{debut} contenant {recherche}. {intro} {nom}, je te le montre dans l'explorateur."


def _commande_verrouiller(t):
    # Toujours après un « oui » : un mot mal entendu ne doit pas fermer la session de quelqu'un
    if re.search(r"\bverrouille\w*\b.*\b(pc|ordinateur|ordi|session|écran)\b", t):
        def verrouiller():
            minuteur = threading.Timer(3, ctypes.windll.user32.LockWorkStation)
            minuteur.daemon = True
            minuteur.start()
            return "Je verrouille l'ordinateur."
        demander_confirmation(verrouiller)
        return "Tu veux vraiment verrouiller l'ordinateur ? Dis oui pour confirmer."
    return None


# ---------- Routines ----------

def _rappels_du_jour(decalage=0):
    jour = time.localtime(time.time() + 86400 * decalage).tm_yday
    return sorted((r for r in _lire_rappels() if time.localtime(r["quand"]).tm_yday == jour),
                  key=lambda r: r["quand"])


def _commande_routine(t):
    global _attente
    if re.match(r"\W*(?:jarvis\W+)?(bonjour|bonsoir|salut)\b(?! (à|a) )", t) \
            and len(re.sub(r"^\W*jarvis\W+", "", t).split()) <= 3:
        enfant = jarvis_famille.enfant_actif()
        h = time.localtime().tm_hour
        phrases = [("Bonsoir" if h >= 18 else "Bonjour") + f"{jarvis_config.SALUT}.", _date(), _heure()]
        try:
            meteo = _commande_meteo("météo", "météo")
            if meteo:
                phrases.append(meteo)
        except Exception:
            pass
        pour = _pour_qui()
        rappels = [r for r in _rappels_du_jour() if not r.get("pour") or r.get("pour") == pour]
        if rappels:
            details = []
            for r in rappels[:4]:
                q = time.localtime(r["quand"])
                details.append(f"à {_heure_parlee(q.tm_hour, q.tm_min)}, {r['message']}")
            phrases.append(f"Tu as {len(rappels)} rappel{'s' if len(rappels) > 1 else ''} aujourd'hui : "
                           + " ".join(details))
        else:
            phrases.append("Tu n'as aucun rappel aujourd'hui.")
        try:
            evenements = jarvis_foyer.evenements_du_jour()
            if evenements:
                phrases.append("Au programme aujourd'hui : " + " ; ".join(evenements) + ".")
        except Exception as erreur:
            print("Calendrier :", erreur)
        try:
            import jarvis_systeme
            m = jarvis_systeme.mesures
            # Seulement s'il y a quelque chose à faire : « processeur à 100 % » juste après le démarrage inquiétait
            # pour rien (vu sur un portable, où Jarvis venait de se lancer)
            if m["pret"] and not enfant and m["temp"] is not None and m["temp"] >= 85:
                phrases.append(f"Attention, l'ordinateur chauffe : {m['temp']:.0f} degrés. "
                               "Vérifie que ses aérations ne sont pas bouchées.")
        except Exception:
            pass
        musique = jarvis_famille.musique_du_profil()      # la musique du matin de cette personne
        if musique:
            try:
                lance = _commande_musique("mets " + musique)
                if lance:
                    phrases.append(lance)
            except Exception as erreur:
                print("Musique du matin :", erreur)
        return " ".join(phrases)
    if re.match(r"\W*(?:jarvis\W+)?bonne nuit\b", t) and not jarvis_famille.enfant_actif():   # enfant : c'est le coucher
        demain = _rappels_du_jour(1)
        info = ""
        if demain:
            q = time.localtime(demain[0]["quand"])
            info = f"Ton premier rappel de demain est à {_heure_parlee(q.tm_hour, q.tm_min)}. "
        _attente = ("bonne_nuit", time.time() + DELAI_CONFIRMATION)
        return info + "Tu veux que je ferme tes applications et que je mette l'ordinateur en veille ? Dis oui pour confirmer."
    return None


# ---------- Dictée : Jarvis tape le texte dans la fenêtre active ----------

class _CLAVIER(ctypes.Structure):
    _fields_ = [("touche", ctypes.c_ushort), ("code", ctypes.c_ushort), ("drapeaux", ctypes.c_ulong),
                ("temps", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class _SOURIS(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("donnees", ctypes.c_ulong),
                ("drapeaux", ctypes.c_ulong), ("temps", ctypes.c_ulong), ("extra", ctypes.c_size_t)]


class _UNION(ctypes.Union):
    _fields_ = [("clavier", _CLAVIER), ("souris", _SOURIS)]


class _ENTREE(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _UNION)]


PAUSE_FRAPPE = 0.02     # secondes entre deux caractères tapés (10 ms suffisent au Bloc-notes : marge pour un PC occupé)


def taper(texte, pause=None):
    """Tape un texte dans la fenêtre active, caractère par caractère (accents compris).
    Une courte pause sépare chaque caractère : envoyés tous d'un coup, le Bloc-notes de Windows 11 n'en
    gardait que les 7 ou 8 premiers, puis répétait le dernier (« Bonjour Jarvis » devenait « Bonjour ssssss »)."""
    pause = PAUSE_FRAPPE if pause is None else pause
    code = texte.encode("utf-16-le")
    unites = [int.from_bytes(code[i:i + 2], "little") for i in range(0, len(code), 2)]
    envoyes = 0
    for unite in unites:
        entrees = (_ENTREE * 2)()
        for j, drapeaux in enumerate((0x0004, 0x0004 | 0x0002)):       # appui, puis relâchement
            entrees[j].type = 1
            entrees[j].u.clavier = _CLAVIER(0, unite, drapeaux, 0, 0)
        envoyes += ctypes.windll.user32.SendInput(2, entrees, ctypes.sizeof(_ENTREE))
        if pause:
            time.sleep(pause)
    return envoyes


def _commande_dictee(t, brut):
    if re.match(r"\W*(appuie sur|tape|fais) entrée\W*$", t) or re.match(r"\W*(valide|envoie)\W*$", t):
        _touche(0x0D)
        return "Je l'ai lancé, mais je ne peux pas le confirmer."
    # « tap » : c'est ainsi que « tape » est parfois entendu
    # « dicte » est parfois entendu « dites » (mais « dites-moi » est une question, pas une dictée)
    m = re.match(r"\W*(?:dicte|dictes|dictée|dicter|dites(?![- ]?(?:moi|nous)\b)|saisis|tape|tapes|tap|écris ceci|ecris ceci|"
                 r"écris le texte)\b[\s:,]*(.+)",
                 brut.strip(), re.I | re.S)
    if not m:
        return None
    texte = m.group(1).strip()
    if len(texte.split()) <= 3:            # un mot ou deux (une recherche, un nom) : pas de point final
        texte = texte.rstrip(".").strip() or texte
    texte = texte[0].upper() + texte[1:]
    threading.Timer(0.3, taper, args=(texte,)).start()
    return "C'est écrit."


# ---------- Musique et vidéos sur YouTube ----------

def _youtube(recherche):
    """Première vidéo trouvée pour cette recherche : (identifiant, titre), ou None."""
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(recherche)
    requete = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36",
        "Accept-Language": "fr-FR,fr;q=0.9", "Cookie": "SOCS=CAI; CONSENT=YES+1"})
    with urllib.request.urlopen(requete, timeout=8) as reponse:
        page = reponse.read().decode("utf-8", "replace")
    m = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})".*?"title":\{"runs":\[\{"text":"(.*?)"\}', page, re.S)
    if not m:
        return None
    try:
        titre = json.loads('"' + m.group(2) + '"')
    except ValueError:
        titre = m.group(2)
    return m.group(1), titre


_MOTS_MUSIQUE = r"\b(musiques?|chansons?|morceaux?|titre|clip|vidéos?|video|youtube|album|playlist|génériques?|generiques?)\b"


_PAS_UN_TITRE = (r"\b(applications?|applis?|fenêtres?|écran|ecran|ordinateur|ordi|pc|programmes?|logiciels?|dossiers?|"
                 r"fichiers?|onglets?|page|site|navigateur|chrome|bureau|souris|clavier|micro|mode|plein|grande?s?|"
                 r"petite?s?|taille|premier plan|côté|gauche|droite|jour|heure|réveil|rappel|alarme|minuteur|"
                 r"mémoire|note|notes|veille|pause|son|volume|luminosité|wifi|bluetooth|réacteur|reacteur)\b")


def _commande_musique(t):
    # Une phrase qui parle de la télé (ou de l'Apple TV) ne lance jamais de musique sur le PC : mal entendue
    # (« mais france de sur la télé »), elle ouvrait une vidéo YouTube au hasard dans Chrome.
    if re.search(r"\b(?:télé|tele|télévision|television|tv|téloche|cha[îi]ne|player|freebox|apple)\b", t):
        return None
    # Mode enfant : jamais le YouTube ordinaire. Une vidéo ou une musique passe par YouTube Kids.
    if jarvis_enfant.actif() and re.match(r"\W*(mets|mets-moi|met|mettre|mais|mes|joue|joue-moi|jouer|lance|passe|"
                                          r"passe-moi)\b", t):
        reponse = jarvis_enfant.commande_web(t)
        if reponse:
            return reponse
        if re.search(r"\b(premi[eè]re?|deuxi[eè]me|troisi[eè]me|quatri[eè]me|cinqui[eè]me|\d+(?:e|ème|eme|ère|ere)|derni[eè]re)\s+"
                     r"(vidéo|video)\b", t):
            return "Je ne vois pas la liste des vidéos. Mets la page de YouTube Kids devant, puis redis-moi quelle vidéo."
        if re.search(r"\b(vidéo|video|musique|chanson|youtube|dessin animé|clip)\b", t):
            return "Dis-moi quelle vidéo tu veux, par exemple : mets une vidéo de dinosaures."
        # « mets la Reine des neiges » : un titre, cherché sur YouTube Kids
        # (une phrase mal entendue, « mets menpoie là-t-il que je restais », n'est pas un titre : trop longue,
        #  ou avec des mots de phrase comme « je », « que », « hein »)
        if re.match(r"\W*(mets|mets-moi|joue|joue-moi)\s+(?!à |a |en |au |aux |sur |dans |ça |le pc|l'ordi)\S+\s+\S+", t) \
                and not re.search(_PAS_UN_TITRE, t) and len(t.split()) <= 7 \
                and not re.search(r"\b(?:je|j'|tu|il|elle|on|que|qu'|hein|est-ce|pourquoi|comment|quoi|là-t-il)\b|,", t):
            titre = re.sub(r"^\W*(mets-moi|mets|joue-moi|joue)\s+", "", t)
            titre = re.sub(r"^(?:la |le |les |l'|un |une |des )", "", titre).strip(" .!?")
            return jarvis_enfant.commande_web("mets une vidéo de " + titre)
        return None
    return _commande_musique_adulte(t)


def _commande_musique_adulte(t):
    # « je lance la musique ... » : « Jarvis, lance » mal entendu (rapport du 30/11/2026)
    t = re.sub(r"^\W*(?:jarvis\W+)?je\s+(lance|mets|joue)\b", r"\1", t)
    if re.fullmatch(r"\W*(?:jarvis\W+)?(?:lance|lancer|mets|ouvre|démarre)\s+(?:le site\s+|l'application\s+|l'appli\s+|l'app\s+|le logiciel\s+)?youtube\W*", t):
        return None                              # « lance YouTube » : on ouvre YouTube (plus bas), sans musique
    # « mets » est souvent entendu « mais », « mes » ou « les » : on le rétablit quand la
    # phrase parle clairement de musique (« mais de la musique », « mais 50 Cent sur YouTube »).
    if re.match(r"\W*(mais|mes|mai|m'est|les)\b", t) and re.search(_MOTS_MUSIQUE, t) \
            and len(t.split()) <= 10:
        t = re.sub(r"^\W*(mais|mes|mai|m'est|les)\b", "mets", t)
    if not re.match(r"\W*(mets|mets-moi|met|mettre|joue|joue-moi|jouer|lance|passe|passe-moi)\b", t):
        return None
    # Avec un mot comme « musique » ou « chanson », ou bien « mets » / « joue » suivi d'un titre.
    # (Minuteur, volume, pause, veille... sont reconnus avant d'arriver ici.)
    simple = re.match(r"\W*(mets|mets-moi|joue|joue-moi)\s+(?!à |a |en |au |aux |sur |dans |ça |le pc|l'ordi)\S+\s+\S+", t)
    # « mets l'application en grand écran » n'est pas un titre de chanson : ces demandes vont à Claude
    if simple and re.search(_PAS_UN_TITRE, t):
        simple = None
    if not (re.search(_MOTS_MUSIQUE, t)
            or re.match(r"\W*joue\b", t) or simple):
        return None
    recherche = re.sub(r"^\W*(mets-moi|mets|met|mettre|joue-moi|joue|jouer|lance|passe-moi|passe)\b", " ", t)
    recherche = re.sub(r"\b(sur youtube|youtube|s'il te plaît|stp)\b", " ", recherche)
    for _ in range(2):                           # « une vidéo de recettes » -> « recettes »
        recherche = re.sub(r"^\s*(moi\s+)?(de la musique|la musique|une musique|la chanson|une chanson|le morceau|"
                           r"un morceau|le titre|le clip|la vidéo|une vidéo|la video|une video|l'album|la playlist|du|de la|des|de l'|de|un peu de)\b",
                           " ", recherche)
    recherche = " ".join(recherche.split()).strip(" .,!?")
    # « ..., c'est le générique de Dragon Ball Super, le remake » : on cherche le générique, pas toute la phrase
    generique = re.search(r"\bg[ée]n[ée]riques?\s+(?:de |du |des |d'|de l')?(?:la |le |l'|les )?([^,.;!?]{3,60})", t)
    if generique:
        recherche = "générique " + generique.group(1).strip()
    if recherche in ("musique", "musiques", "de musique", "les musiques"):
        recherche = ""
    precise = bool(recherche)
    try:
        video = _youtube(recherche or MUSIQUE_PAR_DEFAUT)
    except Exception as erreur:
        print("YouTube :", erreur)
        video = None
    if video is None:
        jarvis_web.ouvrir_devant("https://www.youtube.com/results?search_query="
                     + urllib.parse.quote(recherche or MUSIQUE_PAR_DEFAUT))
        return "Je n'ai pas pu lancer la lecture directement, je t'ouvre la recherche sur YouTube."
    jarvis_web.ouvrir_devant("https://www.youtube.com/watch?v=" + video[0])
    return f"Je lance {video[1]}." if precise else "Je lance de la musique."


# ---------- Mémoire durable ----------

def _commande_memoire(brut):
    """« retiens que... », « qu'est-ce que tu as retenu ? », « oublie que... » (voir jarvis_memoire)."""
    global _attente
    try:                                        # décisions et contradictions (1.82)
        decision = __import__("jarvis_decisions").commande(brut)
    except Exception as erreur:
        print("Décisions :", erreur)
        decision = None
    if decision:
        return decision
    resultat = jarvis_memoire.commande(brut)
    if resultat is None:
        return None
    action, texte = resultat
    if action == "confirmer_effacement":
        _attente = ("effacer_memoire", time.time() + DELAI_CONFIRMATION)
    elif action == "confirmer_effacement_conversations":
        _attente = (lambda: "C'est fait, j'ai effacé le souvenir de nos conversations." if jarvis_memoire.effacer_conversations()
                    else "Je n'ai pas pu l'effacer : le fichier de ma mémoire est inaccessible sur ce PC.",
                    time.time() + DELAI_CONFIRMATION)
    return texte


# ---------- État du PC et notes ----------

def _commande_etat_pc(t):
    if not re.search(_ETAT_PC, t):
        return None
    import jarvis_systeme
    return jarvis_systeme.rapport()


def _commande_notes(t, brut):
    if re.search(_LIRE_NOTES, t):
        try:
            with open(FICHIER_NOTES, encoding="utf-8") as f:
                notes = [ligne.split(" : ", 1)[-1].strip() for ligne in f if ligne.strip()]
        except OSError:
            notes = []
        if not notes:
            return "Tu n'as aucune note."
        dernieres = notes[-5:]
        debut = (f"Tu as {len(notes)} notes. Voici les {len(dernieres)} dernières : "
                 if len(notes) > 5 else "Voici tes notes : " if len(notes) > 1 else "Tu as une note : ")
        return debut + " ".join(n if n.endswith((".", "!", "?")) else n + "." for n in dernieres)
    m = re.match(r"\W*(?:prends note|ajoute une note|note|notes)\b[\s:,]*(?:que |qu')?(.+)",
                 brut.strip(), re.I | re.S)
    if not m or len(m.group(1).split()) < 2:
        return None
    # 1.81 : « notes de patch de Fortnite » demande les nouveautés d'un jeu : ce n'est pas une note à enregistrer
    if re.match(r"\W*notes\s+(?:de|du|des)\s+(?:patch|mises?\s+[àa]\s+jour|version|la mise|la version|maj)\b", brut.strip(), re.I):
        return None
    contenu = m.group(1).strip()
    with open(FICHIER_NOTES, "a", encoding="utf-8") as f:
        f.write(time.strftime("%d/%m/%Y %H:%M") + " : " + contenu + "\n")
    return "C'est noté."


# ---------- Point d'entrée ----------

# Mots de politesse et tournures qui entourent une demande sans rien y changer : « ouvre Chrome s'il te plaît »,
# « tu peux ouvrir Chrome pour moi », « lance Spotify sur mon PC »... Jarvis les retire avant de chercher la commande.
_POLI_FIN = re.compile(r"(?:[\s,]+(?:s'il (?:te|vous) pla[iî]t|stp|svp|pour moi|merci(?: beaucoup| d'avance)?|"
                       r"si tu peux|si possible))+$")       # (pas « vite » ni « rapidement » : « parle plus vite »)
_POLI_DEBUT = re.compile(r"^(\W*(?:jarvis\W+)?)(?:(?:s'il (?:te|vous) pla[iî]t|stp|svp|euh|alors),?\s+)+(?=\S)")
_INFINITIFS = {"ouvrir": "ouvre", "lancer": "lance", "fermer": "ferme", "quitter": "quitte", "mettre": "mets",
               "chercher": "cherche", "rechercher": "recherche", "monter": "monte", "baisser": "baisse",
               "couper": "coupe", "éteindre": "éteins", "redémarrer": "redémarre", "démarrer": "démarre",
               "afficher": "affiche", "augmenter": "augmente", "diminuer": "diminue", "activer": "active",
               "désactiver": "désactive", "allumer": "allume", "verrouiller": "verrouille"}
_DEMANDE_POLIE = re.compile(r"^(\W*(?:jarvis\W+)?)(?:est[- ]ce que )?(?:tu peux|tu pourrais|peux[- ]tu|pourrais[- ]tu|"
                            r"tu veux bien|veux[- ]tu|vous pouvez|pouvez[- ]vous|vous pourriez|pourriez[- ]vous|"
                            r"j'aimerais|je voudrais|je veux) (?:m'|me |nous )?(" + "|".join(_INFINITIFS) + r")\b")
_SUR_LE_PC = re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|ouvres|lance|démarre|ferme|fermes|quitte)\b.+?)\s+(?:sur|dans) "
                        r"(?:mon |le |l'|cet |ce )(?:pc|ordinateur|ordi)$")


_SUBJONCTIFS = {"mettes": "mets", "ouvres": "ouvre", "lances": "lance", "fermes": "ferme", "baisses": "baisse",
                "montes": "monte", "coupes": "coupe", "éteignes": "éteins", "allumes": "allume", "cherches": "cherche",
                "joues": "joue", "actives": "active", "désactives": "désactive", "augmentes": "augmente",
                "diminues": "diminue", "remettes": "remets", "redémarres": "redémarre", "affiches": "affiche"}
_QUE_TU = re.compile(r"^(\W*(?:jarvis\W+)?)(?:j'aimerais|je voudrais|je veux|tu veux bien|est-ce que tu veux bien|peux-tu faire en sorte) "
                     r"que tu (" + "|".join(_SUBJONCTIFS) + r")\b")
# Les ordres au « vous » (« ouvrez Firefox », « baissez le son ») : ramenés au « tu », que les commandes connaissent
_VOUS = {"ouvrez": "ouvre", "lancez": "lance", "fermez": "ferme", "quittez": "quitte", "mettez": "mets",
         "montez": "monte", "baissez": "baisse", "coupez": "coupe", "éteignez": "éteins", "allumez": "allume",
         "cherchez": "cherche", "recherchez": "recherche", "démarrez": "démarre", "affichez": "affiche",
         "jouez": "joue", "activez": "active", "désactivez": "désactive", "augmentez": "augmente",
         "diminuez": "diminue", "remettez": "remets", "redémarrez": "redémarre", "réduisez": "réduis",
         "agrandissez": "agrandis", "passez": "passe", "lisez": "lis", "notez": "note", "ajoutez": "ajoute",
         "supprimez": "supprime", "annulez": "annule", "verrouillez": "verrouille", "videz": "vide",
         "rappelez-moi": "rappelle-moi", "dites-moi": "dis-moi", "donnez-moi": "donne-moi", "réveillez-moi": "réveille-moi",
         "parlez": "parle", "arrêtez": "arrête", "taisez-vous": "tais-toi", "mettez-vous": "mets-toi"}
_VOUS_RE = re.compile(r"^(\W*(?:jarvis\W+)?)(" + "|".join(sorted(map(re.escape, _VOUS), key=len, reverse=True)) + r")(?![\w-])")
_VERBE_MOI = re.compile(r"\b(ouvre|lance|mets|joue|passe|affiche|monte|baisse|cherche|trouve|ferme)-moi\b")


def _sans_remplissage(t):
    """La demande sans ses mots de politesse ; inchangée si, sans eux, il ne resterait rien."""
    court = _POLI_FIN.sub("", t).strip(" ,.!?")
    court = _QUE_TU.sub(lambda m: m.group(1) + _SUBJONCTIFS[m.group(2)], court)
    court = _VOUS_RE.sub(lambda m: m.group(1) + _VOUS[m.group(2)], court)    # « ouvrez Firefox » -> « ouvre Firefox »
    # mal entendus : « offrir Spotify » (ouvrir), « quel fait-il » (quel temps fait-il), « metteur à jour » (mets-toi à jour)
    court = re.sub(r"^(\W*(?:jarvis\W+)?)(?:offrir|offre|offres|offrez)\s+(?=(?:l'application |le logiciel )?[\w'.-]+(?:\s+[\w'.-]+)?\W*$)",
                   r"\1ouvre ", court)
    court = re.sub(r"^(\W*(?:jarvis\W+)?)quel fait[- ]?t[- ]?il\b", r"\1quel temps fait-il", court)
    # « lors / lorses l'application Instagram » = « lance… » (jamais « lors de… », « lorsque… ») ; « los » seulement devant « l'application »
    court = re.sub(r"^(\W*(?:jarvis\W+)?)(?:lors|lorses|lorsse|lorce)\s+(?!de\b|du\b|des\b|d'|qu)", r"\1lance ", court)
    court = re.sub(r"^(\W*(?:jarvis\W+)?)los\s+(?=l'appli|le jeu\b|le logiciel\b|le programme\b)", r"\1lance ", court)
    court = re.sub(r"^(\W*(?:jarvis\W+)?)(?:metteur|mettant|mets-toi|mets toi|met toi|mettre) (?:à|a) jour\W*$", r"\1mets-toi à jour", court)
    court = _VERBE_MOI.sub(r"\1", court)                 # « lance-moi YouTube » -> « lance YouTube »
    court = _POLI_DEBUT.sub(r"\1", court)
    court = _DEMANDE_POLIE.sub(lambda m: m.group(1) + _INFINITIFS[m.group(2)], court)
    court = _SUR_LE_PC.sub(r"\1", court)
    return court if court.strip(" ,.!?") else t


_REACTEUR_ENTENDU = re.compile(r"\b(?:racteur|rappeur|raptor|rapteur|rateur|raqueteur|r\u00e9ateur|reateur|rack ?teur)s?\b")
_ORANGE_ENTENDU = re.compile(r"\b(?:orages?|range|oranges|ouange)\b")


def _reacteur_entendu(t):
    """« mets le racteur en range », « pour la couleur du raptor, je veux orage » : le réacteur et la couleur orange, mal entendus
    (1.80, vu chez une utilisatrice : la météo « aucun orage », ou un tracteur lancé à la place). Seulement quand la phrase parle
    clairement du réacteur ou de sa couleur ; ailleurs, « orage » reste la météo."""
    mal_entendu = _REACTEUR_ENTENDU.search(t)
    parle_couleur = re.search(r"\bcouleur\b", t) and re.search(r"\b(?:je veux|je voudrais|mets|met|mettes|passe|change)\b", t)
    if not (mal_entendu or re.search(r"\br\u00e9acteur\b", t) or parle_couleur):
        return t
    if mal_entendu and re.search(r"\b(?:en|un|au|couleur|passe|change)\b", t):
        t = _REACTEUR_ENTENDU.sub("r\u00e9acteur", t)
    return _ORANGE_ENTENDU.sub("orange", t)


def _propre(brut):
    t = brut.lower().replace("’", "'").strip(" .!?")
    t = _reacteur_entendu(t)
    t = _sans_remplissage(t)
    # « désactive » est souvent entendu « des actives » (« des actives le Bluetooth ») : sans ça, Jarvis
    # ferait l'inverse de la demande
    t = re.sub(r"\b(?:des|dés|d'est) ?actives? (?=(?:le|la|les|l'|mon|ma|mes)\b)", "désactive ", t)
    # « mets » est presque toujours entendu « mais » en début de demande (« mais la fenêtre en plein
    # écran », « mais un rappel à 14 h ») : on le rétablit, sauf devant « oui », « non »...
    t = re.sub(r"^(\W*(?:jarvis\W+)?)(?:mais|m'est)\s+(?!oui\b|non\b|si\b|pourquoi\b|comment\b|qu|je\b|tu\b|il\b|c')",
               r"\1mets ", t)
    t = jarvis_corrections.corriger(t)            # erreurs habituelles de la reconnaissance vocale
    t = jarvis_comprendre.normaliser(t)            # « un plus un ça fait quoi », « ouvre une YouTube », « éteint toi »...
    try:
        t = __import__("jarvis_demandes175").normaliser(t)   # 1.75 : « combien fond », « qui s'appelle », « mourir »...
    except Exception as erreur:
        print("Normalisation (1.75) :", erreur)
    return t


_ACTIONS = (r"(?:ouvre|ouvres|ferme|fermes|lance|quitte|mets|cherche|recherche|trouve|monte|baisse|coupe|"
            r"éteins|redémarre|démarre|joue|affiche|envoie|écris|crée|supprime|télécharge)")
_DEUX_DEMANDES = re.compile(r"\b" + _ACTIONS + r"\b.*\b(?:et|puis|ensuite|par la suite|après)\b.*\b" + _ACTIONS + r"\b")
_TEXTE_LIBRE = re.compile(r"^\W*(?:jarvis\W+)?(?:dicte|dictée|écris|tape|note|retiens|retient|souviens-toi|"
                          r"rappelle-moi|rappelle-toi|n'oublie pas|mémorise)\b")


def deux_demandes(t):
    """Vrai pour une phrase qui contient deux actions (« ferme Imou et ouvre Chrome ») : elle est
    confiée en entier à Claude, sinon Jarvis n'en ferait que la moitié. Les phrases dictées,
    notées ou retenues ne comptent pas : leur texte est libre."""
    return bool(_DEUX_DEMANDES.search(t)) and not _TEXTE_LIBRE.match(t)


# Réponses très courtes : Whisper les comprend mal (« oui » devient « Où est-il ? »),
# alors que la première écoute (Vosk) les reconnaît bien. On garde donc sa version.
MOTS_COURTS = {"oui", "ouais", "non", "si", "ok", "d'accord", "quoi", "comment", "pardon", "vas-y", "oui vas-y",
               "exactement", "voilà", "bien sûr", "pas du tout", "c'est ça", "annule", "continue", "peut-être",
               "oui merci", "non merci", "oui s'il te plaît", "non c'est bon", "oui c'est ça", "non pas du tout",
               "pause", "lecture", "reprends", "suivant", "précédent"}


def mot_court(texte):
    """Vrai pour une demande d'un seul mot qui est pourtant un vrai ordre (« oui », « copie », « remonte »...)."""
    t = _propre(texte).strip(" ,;:")
    if len(t.split()) >= 2 and t != texte.lower().strip(" ,;:.!?"):
        return True                               # « Lisa » corrigé en « lis ça » : une vraie commande
    if t in MOTS_COURTS or jarvis_pratique.rapide(t) or jarvis_web.rapide(t):
        return True
    try:                                           # « orange. », « musique. » : vus sur le Drive le 01/12/2026 (1.85)
        return __import__("jarvis_demandes185").reecrire(t) is not None
    except Exception:
        return False


MODE_LEGER = False      # PC lent (décidé par jarvis_claude) : plus de commandes prises sans Whisper
# Sur un PC lent, Whisper coûte environ 7 s par phrase (mesuré sur un petit portable), et Vosk comprenait mieux que
# lui ces commandes-là : « mets-toi à jour », « ma ville est Toulouse », « tu peux me tutoyer », « une voix d'homme »
_COMMANDES_LEGER = re.compile(
    r"\b(?:(?:mets|met|mette|mettes|metz|mettez)[- ]+(?:toi|toit|tois)\s+[àa]\s+jour|mettons(?:[- ]nous)?\s+[àa]\s+jour|mise à jour|ma ville est|j'habite à|tutoie|tutoyer|vouvoie|vouvoyer|"
    r"voix d'?\s?homme|voix de femme|change de voix|parle plus (?:vite|lentement|fort|doucement)|"
    r"monte le son|baisse le son|coupe le son|remets le son|volume|mode nuit|mode enfant|"
    r"quelle heure|quel jour|quelle date|météo|quel temps|minuteur|compte à rebours|rappelle[- ]moi|"
    r"stop|arrête|pause|reprends|suivante?|précédente?|ouvre les réglages|ferme les réglages|"
    r"où j'en étais|rouvre mes onglets|(?:ouvre|ferme) (?:le navigateur|internet|chrome|edge|firefox|brave|opera)|"
    r"qu'est[- ]ce qui (?:se )?(?:joue|passe)|c'est quoi cette (?:musique|chanson)|"
    r"relie (?:mes mails|ma bo[iî]te mail|mon agenda)|coupe (?:le|ton) micro|"
    r"signale un probl[eè]me)\b")


def sans_whisper(texte_vosk):
    """Vrai si la phrase entendue est une commande simple, comprise sans la
    retranscription précise (Whisper) : on gagne environ 2 secondes."""
    t = _propre(texte_vosk)
    if confirmation_en_attente():
        return True
    if MODE_LEGER and len(t.split()) <= 9 and _COMMANDES_LEGER.search(t) and not deux_demandes(t):
        return True
    if re.match(r"\W*(?:jarvis\W+)?(bonjour|bonsoir|salut|bonne nuit)(?:\W+jarvis)?\W*$", t):
        return True
    if deux_demandes(t):
        return False
    if t in MOTS_COURTS:
        return True
    if jarvis_pratique.rapide(t) or jarvis_web.rapide(t) or jarvis_reglages.rapide(t):
        return True
    if re.search(r"\b(cherche|recherche|puis)\b", t):
        return False
    if re.search(r"\b(éteins|redémarre|en veille|capture d'écran|annule l'extinction)\b", t):
        return True
    if re.search(r"\b(ferme|quitte)\b", t):
        return (any(re.search(rf"\b(?:{motif})\b", t) for motif, _, _ in A_FERMER)
                or _fenetre_claire(t, jarvis_fenetres.SEUIL_FERMER))
    # Fenêtres : si le nom entendu désigne bien une fenêtre ouverte, inutile de réécouter
    if not re.search(jarvis_fenetres._AUTRE_SUJET, t):
        if re.search(jarvis_fenetres._BUREAU, t) or re.search(jarvis_fenetres._SUIVANTE, t):
            return True
        if any(re.search(motif, t) for motif in (jarvis_fenetres._AGRANDIR, jarvis_fenetres._REDUIRE,
                                                 jarvis_fenetres._RESTAURER, jarvis_fenetres._PLACER,
                                                 jarvis_fenetres._DEVANT)):
            return _fenetre_claire(t, jarvis_fenetres.SEUIL)
    # « un minuteur de dix minutes » : une durée et rien d'autre à comprendre
    if re.search(r"\bminuteur (de |d'|pour )?.*\b(secondes?|minutes?|heures?|quart d'heure|demi[- ]heure)\W*$", t) \
            and _duree(t):
        return True
    if re.search(r"\b(quelle heure|quel jour|quelle date|point du jour|nouvelle conversation|"
                 r"oublie tout|répète|verrouille)\b", t) and not re.search(r"\b(à|au|aux|en)\s+\w", t):
        return True
    if re.search(r"\b(son|volume|sourdine)\b", t):
        return True
    if re.search(_ETAT_PC, t) or re.search(_LIRE_NOTES, t):
        return True
    if re.search(r"\b(météo|quel temps)\b", t) and not re.search(r"\b(à|au|aux|sur|et)\s+\w", t):
        return True
    if re.search(r"\b(ouvre|lance)\b", t) and not re.search(r"\b(et|puis|pour|avec|sur|dans)\b", t):
        return any(re.search(rf"\b(?:{motif})\b", t) for motif, _, _ in APPLICATIONS)
    return False


def _fenetre_claire(t, seuil):
    """Vrai si la demande vise la fenêtre active (aucun nom donné) ou une fenêtre ouverte reconnue."""
    try:
        hwnd, nom = jarvis_fenetres._cible(t, seuil)
        return hwnd is not None
    except Exception:
        return False


_MICRO_COUPER = re.compile(r"^(?:coupe|couper|coupez|éteins|eteins|éteint|eteint|éteindre|éteignez|ferme|fermer|désactive|"
                           r"desactive|désactiver|mets en pause|mets en muet|mute|arrête|arrete|stoppe|stop)"
                           r"(?: le| ton| mon| la| ta)? (?:micro(?:phone)?|écoute)\b"
                           r"|^(?:arrête|arrete) d'[ée]couter\b|^(?:ne m'|n')[ée]coute plus\b")
# « comment couper le micro ? », « comment je fais pour éteindre ton micro », « comment on rallume le micro »
_MICRO_COMMENT = re.compile(r"^(?:comment|de quelle fa[çc]on|qu'est-ce qu'il faut faire pour|que faut-il faire pour)\s+"
                            r"(?:(?:je |on |tu )?(?:fais|fait|peux|peut|dois|doit) (?:pour )?|faire pour |est-ce qu'on |"
                            r"est-ce que je |je |on )?(?P<verbe>coupe\w*|[ée]tein\w*|d[ée]sactiv\w*|arr[êe]t\w*|"
                            r"mute\w*|rallum\w*|r[ée]activ\w*|r?allum\w*|remet\w*)"
                            r"(?: le| ton| mon| la| ta)? (?:micro(?:phone)?|écoute)\b")
_EXPLICATION_MICRO = ("Pour couper mon micro, fais un clic droit sur mon réacteur, puis « Couper le micro » : un petit "
                      "micro barré s'affiche, et je n'écoute plus rien. Ton micro reste allumé pour le reste du PC. "
                      "Pour me rallumer, dis « Jarvis, rallume le micro », ou clic droit sur le réacteur, puis "
                      "« Rallumer le micro ».")
_MICRO_RALLUMER = re.compile(r"^(?:rallume|allume|réactive|reactive|remets|active)(?: le| ton| mon)? micro\b"
                             r"|^(?:recommence|reprends) (?:à|a) [ée]couter\b|^[ée]coute[- ]moi\W*$")


def _commande_rapports(t):
    """« Signale un problème », « propose une amélioration » : la fenêtre des rapports s'ouvre."""
    try:
        import jarvis_rapports_ui
        return jarvis_rapports_ui.commande(t)
    except Exception as erreur:
        print("Rapports :", erreur)
        return None


def _commande_agenda_relier(t):
    """« Relie mon agenda » : la fenêtre pour relier un agenda Google, Outlook, iCloud ou autre."""
    try:
        import jarvis_agenda_ui
        return jarvis_agenda_ui.commande(t, enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
    except Exception as erreur:
        print("Agenda (fenêtre) :", erreur)
        return None


def _commande_mails_relier(t):
    """« Relie mes mails » : la fenêtre pour relier une boîte mail (Gmail, Orange, Free, La Poste, Yahoo, iCloud…)."""
    try:
        import jarvis_mails_ui
        return jarvis_mails_ui.commande(t, enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
    except Exception as erreur:
        print("Mails (fenêtre) :", erreur)
        return None


def _commande_musique_en_cours(t):
    """« Qu'est-ce qui joue ? » : le titre en cours, quelle que soit l'application (jarvis_musique.py)."""
    try:
        import jarvis_musique
        return jarvis_musique.commande(t)
    except Exception as erreur:
        print("Musique :", erreur)
        return None


def _commande_appareil_inconnu(t, teles_seulement=False):
    """Un appareil que Jarvis ne sait pas encore piloter (télé Samsung, Livebox, volets…) : il le dit et le note."""
    try:
        import jarvis_appareils
        return jarvis_appareils.commande(t, teles_seulement)
    except Exception as erreur:
        print("Appareils :", erreur)
        return None


def _commande_nom_pc(brut):
    """« Nomme ce PC … » : un nom donné par l'utilisateur lui-même, envoyé avec le compteur anonyme."""
    try:
        import jarvis_rapports
        return jarvis_rapports.commande_nom_pc(brut)
    except Exception as erreur:
        print("Rapports (nom du PC) :", erreur)
        return None


def _commande_premiers_pas(t):
    """« Jarvis, premiers pas » : la fenêtre qui montre comment lui parler et quoi essayer."""
    try:
        import jarvis_premiers_pas
        return jarvis_premiers_pas.commande(t)
    except Exception as erreur:
        print("Premiers pas :", erreur)
        return None


# ----- « Règle ton micro » : Jarvis mesure le bruit de la pièce et choisit lui-même sa sensibilité -----

_MICRO_REGLER = re.compile(r"\b(?:r[èe]gles?|calibres?|ajustes?|[ée]talonnes?)\b.{0,25}\bmicro(?:phone)?s?\b|"
                           r"\b(?:calibrage|calibration|r[ée]glage|[ée]talonnage) (?:du|de (?:mon|ton)) micro(?:phone)?\b")
ATTENTE_MESURE_MICRO = 9       # secondes : le temps que Jarvis finisse sa phrase avant de mesurer
DUREE_MESURE_MICRO = 6         # secondes de mesure
_mesure_micro = {"en_cours": False}


def reglage_selon_bruit(niveaux):
    """(réglage, phrase à dire) d'après les niveaux du micro mesurés dans le silence (0 à 1).
    Même calcul que l'écoute : le seuil suit le double du bruit de fond (ici, le cinquième le plus calme des mesures)."""
    niveaux = sorted(float(n) for n in niveaux)
    if not niveaux or niveaux[-1] <= 0:
        return None, ("Je ne reçois aucun son de mon micro. Vérifie qu'il est branché et qu'il n'est pas coupé "
                      "dans les paramètres de son de Windows, puis redemande-le-moi.")
    fond = niveaux[int(len(niveaux) * 0.2)]
    cible = 2 * fond
    choix = "calme" if cible < 0.0065 else "normale" if cible < 0.0135 else "bruyante"
    piece = {"calme": "une pièce calme", "normale": "un bruit de fond ordinaire", "bruyante": "une pièce bruyante"}[choix]
    phrase = f"C'est réglé. J'ai mesuré {piece} : mon micro est maintenant sur le réglage {choix}."
    if fond > 0.05:
        phrase += (" Il y a quand même beaucoup de bruit : je risque de mal entendre. Rapproche le micro, "
                   "ou baisse son niveau dans les paramètres de son de Windows.")
    return choix, phrase


def _commande_reglage_micro(t, annoncer):
    if not _MICRO_REGLER.search(t):
        return None
    import jarvis_claude
    if getattr(jarvis_claude, "micro_coupe", False):
        return "Mon micro est coupé. Rallume-le d'abord, puis redemande-moi de le régler."
    if _mesure_micro["en_cours"]:
        return "La mesure est en cours, encore quelques secondes de silence."
    _mesure_micro["en_cours"] = True

    def mesurer():
        try:
            time.sleep(ATTENTE_MESURE_MICRO)
            niveaux, fin = [], time.time() + DUREE_MESURE_MICRO
            while time.time() < fin:
                niveaux.append(float(getattr(jarvis_claude, "niveau_micro", 0.0)))
                time.sleep(0.05)
            choix, phrase = reglage_selon_bruit(niveaux)
            if choix:
                jarvis_reglages_ui.regler("micro", choix, annulable=True)
                print(f"(Micro réglé sur « {choix} » d'après le bruit de la pièce.)")
        except Exception as erreur:
            print("Réglage du micro :", type(erreur).__name__, erreur)
            phrase = "Je n'ai pas réussi à mesurer mon micro. Tu peux le régler à la main dans les Réglages, page Son."
        finally:
            _mesure_micro["en_cours"] = False
        (annoncer or print)(phrase)

    threading.Thread(target=mesurer, daemon=True, name="reglage-micro").start()
    return ("Je règle mon micro sur le bruit de la pièce. Ne parle pas pendant une dizaine de secondes, "
            "je te dis quand c'est fini.")


def commande_micro(t):
    """« Coupe le micro » : depuis le 30/11/2026, Jarvis ne le coupe plus à la voix, il explique comment faire (clic droit
    sur le réacteur, « Couper le micro »). « Rallume le micro » le rallume, comme avant."""
    import jarvis_claude
    t = re.sub(r"^\W*jarvis\W+", "", t)             # « Jarvis, éteins le micro » : le nom devant ne gêne pas
    if _MICRO_COMMENT.search(t):                    # une question : on explique
        return _EXPLICATION_MICRO
    if _MICRO_COUPER.search(t):
        # 30/11/2026 (TonyNio) : le micro ne se coupe plus à la voix ; Jarvis explique comment le couper soi-même
        return ("Pour couper mon micro, fais un clic droit sur mon réacteur, puis « Couper le micro » : un petit micro "
                "barré s'affiche, et je n'écoute plus rien. Pour me rallumer, dis « Jarvis, rallume le micro », ou "
                "clic droit sur le réacteur, puis « Rallumer le micro ».")
    if _MICRO_RALLUMER.search(t):
        deja = not jarvis_claude.micro_coupe
        jarvis_claude.regler_micro(False)
        print("(Micro rallumé.)")
        reponse = ("Mon micro est déjà allumé, je t'écoute." if deja else
                   ("C'est fait, je t'écoute de nouveau." if not jarvis_claude.micro_coupe else
                    "Je l'ai lancé, mais le micro est toujours coupé : ça n'a pas marché."))
        import jarvis_voix
        if jarvis_voix.mode_nuit():
            reponse += " Je réponds par écrit parce que je suis en mode nuit : dis « désactive le mode nuit » pour que je reparle."
        return reponse
    return None


_MICRO_CHOISIR = re.compile(
    r"\b(?:change[rz]?|choisi[rsz]?|choisis|prends?|prendre|utilise[rz]?|s[ée]lectionne[rz]?|passe[rz]?) (?:de |d'|un |une |"
    r"l'|le |la |ton |mon |sur (?:un |l'|le |mon )?|(?:un |une )?autre )*(?:autre )?micro(?:phone)?s?\b"
    r"|\b(?:r[ée]glages?|param[èe]tres?|options?) (?:du |de |des |de mon |de ton )?(?:micro(?:phone)?s?|son|audio|entr[ée]e audio)\b"
    r"|\b(?:r[ée]glages?|param[èe]tres?) audio\b"
    r"|\b(?:mon|le|ton) micro(?:phone)? (?:ne )?(?:marche|fonctionne|capte) (?:pas|plus|mal)\b"
    r"|\b(?:mon|le) micro(?:phone)? (?:est )?(?:cass[ée]|en panne|muet|mort)\b"
    r"|\bquel micro(?:phone)?\b|\b(?:c'est quoi|comment s'appelle) (?:ton|le|mon) micro(?:phone)?\b"
    r"|\btu (?:ne )?m'entends (?:pas|plus|mal)\b|\btu n'entends (?:rien|pas)\b")


def commande_choix_micro(t):
    """« change de micro », « quel micro tu utilises », « mon micro ne marche pas », « ouvre les réglages du micro »...
    Jarvis prend toujours le micro par défaut de Windows : il le nomme et ouvre les paramètres du son de Windows (sauf
    pour une simple question). Il suit tout de suite le nouveau micro choisi."""
    if not _MICRO_CHOISIR.search(t):
        return None
    vous = bool(jarvis_personnalite.vouvoiement())
    try:
        import jarvis_rapports
        import sounddevice as sd
        nom = str(jarvis_rapports._nom_complet_micro(sd)).strip()
    except Exception:
        nom = ""
    actuel = (f"J'utilise le micro par défaut de Windows : « {nom} »." if nom
              else "J'utilise le micro par défaut de Windows.")
    if re.search(r"\bquel micro|\bc'est quoi (?:ton|le|mon) micro|\bcomment s'appelle", t) and not re.search(
            r"\b(?:change|choisi|prend|utilise[rz]|mets|passe|ouvre)", t):
        return actuel + (" Pour en changer, dites : change de micro." if vous else " Pour en changer, dis : change de micro.")
    try:
        os.startfile("ms-settings:sound")
    except Exception as erreur:
        print("Paramètres du son :", erreur)
        return actuel + (" Pour en changer : Paramètres de Windows, Son, Entrée." if vous else
                         " Pour en changer : Paramètres de Windows, Son, Entrée.")
    if vous:
        return actuel + " J'ouvre les paramètres du son de Windows : dans « Entrée », choisissez le micro. Je le prends aussitôt."
    return actuel + " J'ouvre les paramètres du son de Windows : dans « Entrée », choisis le micro. Je le prends aussitôt."


_ENSEMBLE_HEURE = re.compile(r"\b(?:quelle heure|l'heure|l heure|heure qu'il est)\b|\bet\s+(?:leur|l'heur|l'eur|leurre|l'heures)\s*$")
_ENSEMBLE_DATE = re.compile(r"\b(?:quel jour|quelle date|la date|le jour)\b")
_ENSEMBLE_METEO = re.compile(r"\b(?:météo|meteo|quel temps|temps qu'il fait)\b")


def _informations_ensemble(t, brut):
    """« donne-moi la météo et l'heure » : les informations demandées sont toutes données (sinon Jarvis
    ne répondait qu'à la première). Renvoie None s'il n'y a pas au moins deux informations simples."""
    if re.search(r"\b(?:ouvre|lance|cherche|recherche|mets|site|page|demain|semaine|week|weekend|soir|matin|dans|"
                 r"minuteur|rappel)\b", t):
        return None
    voulues = [nom for nom, motif in (("meteo", _ENSEMBLE_METEO), ("heure", _ENSEMBLE_HEURE), ("date", _ENSEMBLE_DATE))
               if motif.search(t)]
    if len(voulues) < 2:
        return None
    morceaux = []
    for nom in voulues:
        if nom == "meteo":
            reponse = _commande_meteo(_ENSEMBLE_HEURE.sub("", _ENSEMBLE_DATE.sub("", t)), brut)
        else:
            reponse = _heure() if nom == "heure" else _date()
        if not reponse or str(reponse).startswith("\x00"):
            return None                       # une des réponses manque : tout va à Claude, rien n'est dit à moitié
        morceaux.append(reponse)
    return " ".join(morceaux)


# ----- « Jarvis, envoie un message à ton créateur » (tchat d'assistance, 1.72) -----

_CREATEUR = (r"(?:ton|votre|son) (?:créateur|createur|concepteur|développeur|developpeur|inventeur)|tony ?nio|"
             r"(?:le|au) (?:créateur|createur|concepteur|développeur|developpeur) de jarvis")
_MESSAGE_CREATEUR = re.compile(
    r"\b(?:envoie|envoies|envoyer|envoyez|écris|écrit|écrits|écri|ecris|ecrit|écrire|ecrire|écrivez|transmets|transmettre|laisse|laisser|fais passer|"
    r"faire passer|dis|dire|signale|préviens|previens)\b[^.?!]*?\b(?:un |une |le )?(?:message|mot|petit mot|"
    r"remarque|question)?\b[^.?!]*?\b(?:à|a|au)\s+(?:" + _CREATEUR + r")")
_SUITE_MESSAGE = re.compile(r"(?:" + _CREATEUR + r")\s*(?:pour lui dire\s+|pour dire\s+|que\s+|qu'|:|,)\s*(.+)$")
_ANNULE_DICTEE = re.compile(r"^(?:annule|annuler|laisse tomber|laisse|non|stop|oublie|c'est bon|finalement|"
                            r"pas maintenant|plus tard|tant pis)\b|^rien(?: finalement)?$")
DELAI_DICTEE = 30          # secondes pour dicter le message après « Oui, je t'écoute. »


def _envoyer_au_createur(texte):
    import jarvis_chat
    texte = re.sub(r"^\W*jarvis\W+", "", str(texte or ""), flags=re.I).strip()
    if len(texte.split()) < 2:
        return "Je n'ai pas compris le message, il n'est pas parti. Redis-moi : Jarvis, envoie un message à ton créateur."
    resultat, envoye = jarvis_chat.envoyer(texte)
    if resultat == "envoye":
        return (f"C'est envoyé à mon créateur : « {envoye} ». Sa réponse s'affichera dans les réglages, "
                "onglet Assistance, et je te la lirai.")
    if resultat == "attente":
        return "Je n'arrive pas à joindre Internet. Je garde ton message et je l'enverrai tout seul dès que possible."
    if resultat == "trop":
        return "Tu as déjà envoyé beaucoup de messages aujourd'hui. Réessaie demain."
    if resultat == "bloque":
        return "Tu as été bloqué par mon créateur : tes messages ne lui sont plus transmis."
    if resultat == "interdit":
        return "Ce n'est pas possible dans ce mode."
    return "Je n'ai pas réussi à envoyer ton message. Tu peux l'écrire dans les réglages, onglet Assistance."


def dictee_createur_en_attente():
    return confirmation_en_attente() and _attente[0] == "message_createur"


def _suite_dictee_createur(textes):
    """La phrase qui suit « Oui, je t'écoute. » : c'est le message (la retranscription de Whisper d'abord)."""
    global _attente
    _attente = None
    brut = next((x for x in textes if x and x.strip()), "")
    propre = re.sub(r"^\W*jarvis\W+", "", _propre(brut))
    if len(propre.split()) <= 5 and _ANNULE_DICTEE.search(propre.strip(" ,.!")):     # « non laisse tomber », « annule », « rien finalement »
        return "D'accord, je n'envoie rien."
    return _envoyer_au_createur(brut)


def _commande_message_createur(t, brut):
    global _attente
    if not _MESSAGE_CREATEUR.search(t):
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Ce n'est pas possible dans ce mode."
    suite = _SUITE_MESSAGE.search(brut.lower()) and _SUITE_MESSAGE.search(brut)
    if not suite:
        suite = re.search(r"(?i)(?:" + _CREATEUR + r")\s*(?:pour lui dire\s+|pour dire\s+|que\s+|qu'|:|,)\s*(.+)$", brut)
    if suite and len(suite.group(1).split()) >= 3:      # « dis à ton créateur que la météo ne marche plus »
        return _envoyer_au_createur(suite.group(1))
    _attente = ("message_createur", time.time() + DELAI_DICTEE)
    return "Oui, je t'écoute."


DERNIER_MODULE = {"nom": ""}      # 1.85 : quelle partie de Jarvis a répondu (pour le rapport complet)


def commande_instantanee(textes, annoncer=None):
    """Comme _commande_instantanee, avec le suivi de la conversation : « et demain ? » juste après la date ou la
    météo devient la demande complète (voir jarvis_comprendre.suivi)."""
    if dictee_createur_en_attente():             # « Oui, je t'écoute. » : cette phrase est le message
        return _suite_dictee_createur(textes)
    textes = jarvis_comprendre.suivi(textes, _propre) or textes
    DERNIER_MODULE["nom"] = ""
    reponse = _commande_instantanee(textes, annoncer)
    if reponse and not DERNIER_MODULE["nom"]:
        DERNIER_MODULE["nom"] = "commandes"
    try:                                           # historique des actions (« qu'est-ce que tu as fait ? »)
        import jarvis_permissions
        brut = next((b for b in textes if b), "")
        if reponse and jarvis_permissions.est_action(brut) and not re.search(
                r"\b(?:historique|permissions?|ce que tu as fait|annule ta derni)", brut.lower()):
            jarvis_permissions.noter("local", "", brut + " -> " + str(reponse)[:70])
    except Exception as erreur:
        print("Historique :", erreur)
    try:
        jarvis_comprendre.noter_sujet(textes, reponse, _propre)
    except Exception as erreur:
        print("Suivi de la conversation :", erreur)
    try:                                           # le caractère de Jarvis : les petites réponses fréquentes en majordome
        import jarvis_caractere
        reponse = jarvis_caractere.habiller(reponse)
    except Exception as erreur:
        print("Caractère :", erreur)
    return reponse


_ETAPES = re.compile(r"\s*,?\s*\b(?:et ensuite|et puis|et après|et apres|puis|ensuite|après ça|après cela)\b\s*,?\s*")
# ces demandes dépendent de ce qui vient d'apparaître à l'écran ou d'un texte libre : Claude les fait mieux, en entier
_ETAPE_DELICATE = re.compile(r"\b(?:cherche|recherche|clique|clic|clique|premier|première|deuxième|dernier|résultat|lien|"
                             r"écris|tape|dicte|envoie|réponds|lis|résume|explique|traduis|copie|colle)\b")


def _plusieurs_etapes(textes, annoncer=None):
    """« ouvre le Bluetooth puis ferme-toi » : chaque étape, dans l'ordre, quand Jarvis sait faire la première
    seul. Sinon (première étape inconnue, ou étape délicate), toute la phrase part à Claude, comme avant (1.74)."""
    brut = next((b for b in textes if b), "")
    t = _propre(brut)
    if _TEXTE_LIBRE.match(t):
        return None
    parties = [p.strip(" ,;.") for p in _ETAPES.split(t)]
    parties = [p for p in parties if p]
    if len(parties) < 2 or len(parties) > 4:
        return None
    for p in parties:
        if len(p) < 4 or deux_demandes(p) or _ETAPE_DELICATE.search(p):
            return None
    faites = []
    for i, p in enumerate(parties):
        if i:
            time.sleep(1.2)                       # le temps que la fenêtre de l'étape d'avant s'ouvre
        try:
            reponse = _commande_instantanee([p], annoncer)
        except Exception as erreur:
            print("Étapes :", erreur)
            reponse = None
        if not reponse:
            if not faites:
                return None                       # rien n'est fait : Claude fait toute la demande
            reste = " puis ".join(parties[i:])
            return " ".join(faites) + f" Pour « {reste} », redis-le-moi seul."
        faites.append(reponse.strip())
        if confirmation_en_attente():          # une étape demande un « oui » : on s'arrête là
            break
    return " ".join(faites)


def _commande_instantanee(textes, annoncer=None):
    """
    textes   : les retranscriptions de la demande (Whisper et Vosk).
    annoncer : fonction appelée plus tard avec un texte à dire (minuteurs).
    Renvoie la réponse à dire, ou None si la demande doit aller à Claude.
    """
    repete = jarvis_comprendre.perroquet(textes)          # juste après « répète après moi »
    if repete:
        return repete
    if not confirmation_en_attente():
        # Règles permanentes, jeux, et demandes vues dans les rapports (1.74) : avant tout le reste, sinon
        # « remets ma playlist au début » partait en musique et « ne clique jamais dans… » en deux demandes
        for brut in textes:
            if not brut:
                continue
            t = _propre(brut)
            try:
                # 1.85 : les mêmes commandes, dans le même ordre, mais Jarvis retient laquelle a répondu (rapport complet)
                enfant_, invite_ = jarvis_enfant.actif(), jarvis_extras.invite()
                chaine = (
                    ("proche", lambda: __import__("jarvis_proche").suite(t)),                  # réponse à « tu veux X ou Y ? » (1.78)
                    ("dossier_rapports", lambda: __import__("jarvis_dossier_rapports").commande(t, enfant=enfant_, invite=invite_)),
                    ("veille", lambda: __import__("jarvis_veille").commande(t, enfant=enfant_, invite=invite_)),
                    ("nom_appel", lambda: __import__("jarvis_nom_appel").commande(t, enfant=enfant_, invite=invite_)),
                    ("boutons", lambda: __import__("jarvis_boutons").commande(t, enfant=enfant_, invite=invite_)),
                    ("recherche_web", lambda: __import__("jarvis_recherche_web").commande(t, enfant=enfant_)),
                    ("routines_prog", lambda: __import__("jarvis_routines_prog").commande(t, enfant=enfant_, invite=invite_)),
                    ("routines", lambda: __import__("jarvis_routines").commande(
                        t, lambda ph: commande_instantanee([ph], annoncer), confirmation_en_attente, enfant=enfant_,
                        invite=invite_)),
                    ("regles", lambda: __import__("jarvis_regles").commande(t, demander_confirmation)),
                    ("regles_refus", lambda: __import__("jarvis_regles").refus_local(t)),
                    ("jeux", lambda: __import__("jarvis_jeux").commande(t)),
                    ("decisions", lambda: __import__("jarvis_decisions").commande(brut)),        # décisions et contradictions (1.82)
                    ("permissions", lambda: __import__("jarvis_permissions").commande(t, demander_confirmation)),
                    ("modules", lambda: __import__("jarvis_modules").commande(t, demander_confirmation)),
                    ("mission", lambda: __import__("jarvis_mission").commande(t, demander_confirmation)),
                    ("demandes185", lambda: __import__("jarvis_demandes185").commande(
                        t, lambda ph: _commande_instantanee([ph], annoncer))),                 # variantes vues sur le Drive (1.85)
                    ("musique_locale", lambda: __import__("jarvis_musique_locale").commande(t, enfant=enfant_, invite=invite_)),
                    ("demandes", lambda: __import__("jarvis_demandes").commande(t)),
                    ("demandes175", lambda: __import__("jarvis_demandes175").commande(t, brut)),
                )
                reponse = None
                for nom_module, appel in chaine:
                    reponse = appel()
                    if reponse:
                        if not DERNIER_MODULE.get("nom"):
                            DERNIER_MODULE["nom"] = nom_module
                        break
            except Exception as erreur:
                print("Demandes (1.74/1.75) :", erreur)
                reponse = None
            if reponse:
                return reponse
    if not confirmation_en_attente():
        # 1.80 : « ouvre YouTube et cherche des vidéos de chats », « ouvre une page Google avec . », « fais une recherche YouTube sur . » :
        # une seule demande (la page de résultats), pas deux étapes ni un nouveau document
        for brut in textes:
            if brut:
                reponse = jarvis_web.commande_recherche(_propre(brut))
                if reponse:
                    return reponse
    if not confirmation_en_attente() and any(deux_demandes(_propre(b)) for b in textes if b):
        return _plusieurs_etapes(textes, annoncer)
    if not confirmation_en_attente():
        # Apple TV d'abord : « mets YouTube sur l'Apple TV » ne doit pas partir en musique ou en recherche YouTube
        for brut in textes:
            if brut and jarvis_appletv._APPLE_TV.search(_propre(brut)):
                reponse = jarvis_appletv.commande(_propre(brut), enfant=jarvis_enfant.actif())
                if reponse:
                    return reponse
        reponse = (_ville_parmi(textes) or jarvis_famille.musique_parmi(textes) or jarvis_pratique.liste_parmi(textes)
                   or (jarvis_web.clic_parmi(textes) if any((jarvis_web._CLIC.match(_propre(x)) or jarvis_web._ORDINAL_SANS_CLIC.match(_propre(x)))
                                                     and not _MICRO_CHOISIR.search(_propre(x))   # « choisis un autre micro »
                                                     for x in textes if x)
                       else None))
        if reponse:
            return reponse
    for brut in textes:
        if not brut:
            continue
        t = _propre(brut)
        try:
            if confirmation_en_attente():
                reponse = _commande_alimentation(t)
                if reponse:
                    return reponse
            reponse = _commande_message_createur(t, brut)
            if reponse:
                return reponse
            ensemble = _informations_ensemble(t, brut)
            if ensemble:
                return ensemble
            reponse = (__import__("jarvis_regles").commande(t, demander_confirmation)   # « ne clique jamais dans… » (1.74)
                       or __import__("jarvis_regles").refus_local(t)                  # une demande qu'une règle interdit
                       or __import__("jarvis_jeux").commande(t))                      # « oui, je prends le risque »
            if reponse:
                return reponse
            reponse = __import__("jarvis_sante_pc").commande(t)   # santé, vitesse, mémoire du PC et de Jarvis (1.74)
            if reponse:
                return reponse
            if re.search(r"\bquelle heure\b|^\W*(?:jarvis\W+)?(?:dis|donne|rappelle)[- ]moi l'heure\b|\bl'heure qu'il est\b", t) \
                    and not re.search(r"\b(à|au|aux|en)\s+\w", t):
                return _heure()
            if re.search(r"(?:^|\s)(?:et )?(?:quelle heure est[- ]il|il est quelle heure)\W*$", t) and len(t.split()) <= 25:
                return _heure()                    # « maintenant tu es connecté à Gemini, quelle heure est-il » : la fin compte
            reponse = jarvis_eventail.entre_deux_dates(t)   # deux dates dans la phrase : avant le calendrier, qui n'en voit qu'une
            if reponse:
                return reponse
            if re.search(r"\bvacances\b", t):          # « les vacances de Noël » : les vacances, pas le jour de Noël
                reponse = jarvis_infos.commande_vacances(t)
                if reponse:
                    return reponse
            reponse = jarvis_local.calendrier(t)         # « quelle est la date », « dans combien de jours Noël »...
            if reponse:
                return reponse
            reponse = jarvis_savoir.commande(t, brut)    # mois, saison, calculs de tête, « combien de X dans Y », capitales...
            if reponse:
                return reponse
            reponse = jarvis_eventail.commande(t, brut)  # pourcentages, tables, chiffres romains, départements, culture générale...
            if reponse:
                return reponse
            if re.search(r"\b(quel jour|quelle date|on est le combien|nous sommes le combien)\b", t) \
                    and not re.search(r"\b(sera|était|demain|hier)\b", t):
                return _date()
            for commande in (lambda: __import__("jarvis_complements").commande(t, brut, _commande_meteo),  # Windows Update, fichiers...
                             lambda: __import__("jarvis_disque").commande(t),   # avant les rappels (« préviens-moi »)
                             lambda: __import__("jarvis_guide_ia").commande(t),   # « branche une IA gratuite » (1.78)
                             lambda: __import__("jarvis_ia_locale").commande(t),  # « installe une IA gratuite sur mon PC »
                             lambda: __import__("jarvis_logiciels").commande(t, demander_confirmation, annoncer),  # « installe VLC », « épelle chat » (1.76)
                             lambda: __import__("jarvis_cle_api").commande(t, demander_confirmation, annoncer),  # « configure ma clé API » (1.77)
                             lambda: __import__("jarvis_manque").commande(t, demander_confirmation, enfant=jarvis_enfant.actif(),
                                                                        invite=jarvis_extras.invite()),   # « qu'est-ce que j'ai manqué ? » (1.78)
                             lambda: __import__("jarvis_recherche_locale").commande(t, enfant=jarvis_enfant.actif(),
                                                                          invite=jarvis_extras.invite()),   # « as-tu un rappel pour le garage ? » (1.78)
                             lambda: __import__("jarvis_alertes").commande(t, enfant=jarvis_enfant.actif(),
                                                                         invite=jarvis_extras.invite()),   # « mes notifications » (1.82)
                             lambda: __import__("jarvis_documents").commande(t, demander_confirmation, enfant=jarvis_enfant.actif(),
                                                                          invite=jarvis_extras.invite()),   # « cherche dans mes documents » (1.82)
                             lambda: _commande_reglage_micro(t, annoncer),
                             lambda: commande_micro(t),
                             lambda: commande_choix_micro(t),
                             lambda: jarvis_famille.commande_reveil(t),
                             lambda: jarvis_reglages_ui.commande(t),
                             lambda: _commande_rapports(t),
                             lambda: _commande_nom_pc(brut),
                             lambda: _commande_premiers_pas(t),
                             lambda: _commande_agenda_relier(t),
                             lambda: _commande_mails_relier(t),
                             lambda: _commande_musique_en_cours(t),
                             lambda: jarvis_corrections.commande(t),
                             lambda: jarvis_sante.commande(t),
                             lambda: jarvis_accueil.reponse(t, brut, _commande_ville),
                             lambda: jarvis_pratique.commande_aide(t),
                             lambda: jarvis_enfant.commande(t),
                             lambda: jarvis_enfant.commande_web(t),
                             lambda: jarvis_tablette.commande(t, enfant=jarvis_enfant.actif(),
                                                              invite=jarvis_extras.invite()),
                             lambda: jarvis_profils.commande(t, demander_confirmation),
                             lambda: jarvis_locuteur.commande(t, demander_confirmation),
                             lambda: jarvis_famille.commande_fin_devoirs(t),
                             lambda: jarvis_famille.commande_classe(t),
                             lambda: jarvis_famille.commande_musique_profil(t),
                             lambda: jarvis_foyer.commande_message(t),
                             lambda: jarvis_foyer.commande_etoiles(t),
                             lambda: jarvis_foyer.commande_quiz(t),
                             lambda: jarvis_profils.refus(t),
                             lambda: jarvis_extras.commande_invite(t),
                             lambda: jarvis_extras.refus_invite(t),
                             lambda: __import__("jarvis_obsidian").commande(t, brut),   # notes dans un coffre Obsidian
                             lambda: jarvis_mails.commande_envoi(t, brut, demander_confirmation,
                                                                 enfant=jarvis_enfant.actif(),
                                                                 invite=jarvis_extras.invite()),
                             lambda: jarvis_mails.commande_marquer_lus(t, demander_confirmation,
                                                                       enfant=jarvis_enfant.actif(),
                                                                       invite=jarvis_extras.invite()),
                             lambda: jarvis_mails.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: jarvis_appletv.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: _commande_appareil_inconnu(t, teles_seulement=True),
                             lambda: jarvis_tele.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: jarvis_vigilance.commande(t),
                             lambda: jarvis_maj.commande(t, demander_confirmation),
                             lambda: jarvis_extras.commande_cinema(t),
                             lambda: jarvis_extras.commande_couleur(t),
                             lambda: jarvis_extras.commande_heure_ailleurs(t),
                             lambda: jarvis_extras.commande_ferme_tout(t, demander_confirmation),
                             lambda: jarvis_extras.commande_dernier_telechargement(t),
                             lambda: jarvis_extras.commande_ou_jen_etais(t),
                             lambda: jarvis_extras.commande_etape(t),
                             lambda: jarvis_local.commande(t, brut),
                             lambda: jarvis_personnalite.commande(t),
                             lambda: jarvis_reglages.commande_mode_nuit(t),
                             lambda: jarvis_reglages.commande_pourquoi_silence(t),
                             lambda: jarvis_reglages.commande_voix(t),
                             lambda: jarvis_reglages.commande_luminosite(t),
                             lambda: jarvis_reglages.commande_bluetooth(t),
                             lambda: jarvis_pratique.commande_liste(t),
                             lambda: jarvis_infos.commande(t, enfant=jarvis_enfant.actif()),
                             lambda: jarvis_freebox.commande(t),
                             lambda: __import__("jarvis_imprimante3d").commande(t),     # 1.82 : imprimante 3D, ajouter une imprimante
                             lambda: __import__("jarvis_wifi").commande(t),             # 1.82 : à quel Wi-Fi est le PC
                             lambda: jarvis_imprimante.commande(t),
                             lambda: jarvis_ps5.commande(t, demander_confirmation, jarvis_enfant.actif()),
                             lambda: jarvis_agenda.commande(t),
                             lambda: _commande_memoire(brut),
                             lambda: jarvis_extras.commande_anniversaire(t, brut),
                             lambda: _commande_routine(t),
                             lambda: jarvis_ecran.lecture_directe(t),
                             lambda: _commande_dictee(t, brut),
                             lambda: _commande_alimentation(t),
                             lambda: jarvis_pratique.commande_raccourci(t),
                             lambda: jarvis_web.commande_lire_page(t),
                             lambda: jarvis_web.commande_recherche(t),
                             lambda: jarvis_pratique.commande_chrono(t),
                             lambda: _commande_correction_minuteur(t),
                             lambda: _commande_minuteurs_nommes(t),
                             lambda: _commande_rappel(t),
                             lambda: _commande_minuteur(t, annoncer),
                             lambda: jarvis_foyer.commande_ajout(t, _heure_fixe),
                             lambda: jarvis_foyer.commande_consulter(t),
                             lambda: jarvis_foyer.commande_annuler(t),
                             lambda: jarvis_pratique.commande_conversion(t),
                             lambda: jarvis_pratique.commande_calcul(t),
                             lambda: _commande_meteo(t, brut),
                             lambda: jarvis_pratique.commande_volume_appli(t),
                             lambda: _commande_volume(t),
                             lambda: jarvis_pratique.commande_avance(t),
                             lambda: jarvis_pratique.commande_theme(t),
                             lambda: _commande_lecture(t),
                             lambda: jarvis_web.commande_navigation(t),
                             lambda: _commande_fermer(t),
                             lambda: jarvis_fenetres.commande(t),
                             lambda: _commande_fermer_absent(t),
                             lambda: _commande_corbeille(t),
                             lambda: _commande_mode_avion(t),
                             lambda: jarvis_reglages.commande_wifi(t),
                             lambda: _commande_site(t),
                             lambda: _commande_musique(t),
                             lambda: _commande_ouvrir(t),
                             lambda: _commande_capture(t),
                             lambda: _commande_chercher_fichier(t),
                             lambda: _commande_verrouiller(t),
                             lambda: _commande_etat_pc(t),
                             lambda: _commande_notes(t, brut),
                             lambda: _commande_appareil_inconnu(t)):
                reponse = commande()
                if reponse:
                    return reponse
        except Exception as erreur:
            print("Commande instantanée impossible :", erreur)
            return None
    # demandes de tous les jours que Jarvis traite lui-même (et, sans Claude ni assistant, la conversation simple)
    try:
        reponse = jarvis_comprendre.repondre(textes, _propre, demander_confirmation)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Compréhension élargie impossible :", erreur)
    # une commande connue à un mot près (« monte le sang ») : « Tu voulais dire : monte le son ? », faite sur « oui »
    if not confirmation_en_attente():
        try:
            import jarvis_proche
            reponse = jarvis_proche.proposer(textes, demander_confirmation, commande_instantanee)
            if reponse:
                return reponse
        except Exception as erreur:
            print("Commande la plus proche impossible :", erreur)
    # Jarvis installé sans Claude : une question qu'il ne sait pas traiter est proposée en recherche Google
    for brut in textes:
        if brut:
            try:
                reponse = jarvis_local.sans_claude(_propre(brut), brut, demander_confirmation, jarvis_web.ouvrir_devant)
            except Exception as erreur:
                print("Recherche sans Claude impossible :", erreur)
                reponse = None
            if reponse:
                return reponse
    return None
