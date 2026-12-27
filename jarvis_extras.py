"""
JARVIS - petites commandes du quotidien (version 1.24).

  « quelle heure est-il à Tokyo ? »                  l'heure dans une autre ville du monde
  « ouvre le dernier téléchargement »                le fichier le plus récent du dossier Téléchargements
  « où j'en étais ? », « rouvre mes onglets »        Chrome rouvre les onglets de la dernière fois
  « active le mode cinéma » / « désactive... »       vidéo en plein écran, Jarvis répond par écrit
  « ferme tout »                                     ferme toutes les fenêtres, après confirmation
                                                     (chaque application propose d'enregistrer)
  « donne-moi la recette des crêpes étape par étape » puis « étape suivante », « étape précédente »,
                                                     « répète l'étape », « étape 3 »
  « l'anniversaire de Marie est le 3 mars »          retenu par Jarvis : il le rappelle la veille et le jour même
  « quand est l'anniversaire de Marie ? », « quels sont les prochains anniversaires ? »
  « active le mode invité » / « désactive... »       un invité utilise Jarvis : ni mails, ni notes, ni mémoire
"""

import ctypes
import json
import os
import re
import subprocess
import threading
import time
import urllib.parse
import urllib.request

import jarvis_config
import jarvis_donnees

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
        "novembre", "décembre"]
_MOIS_RE = r"(janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)"
SANS_FENETRE = 0x08000000


def _sans_accents(t):
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        for lettre in a:
            t = t.replace(lettre, b)
    return t


def _json(url, delai=10):
    requete = urllib.request.Request(url, headers={"User-Agent": "Jarvis"})
    with urllib.request.urlopen(requete, timeout=delai) as reponse:
        return json.loads(reponse.read().decode("utf-8"))


# ---------- L'heure ailleurs dans le monde ----------

# 2.17 : « l'heure à Londres », « il est quelle heure à Tokyo », « quelle heure sera-t-il à New York » (formes nouvelles)
_HEURE_AILLEURS = re.compile(r"(?:\bquelle heure\b(?: est[- ]il| il est| fait[- ]il| sera[- ]t[- ]il| il sera)?|\bil est quelle heure\b|"
                             r"^\W*(?:jarvis\W+)?(?:et )?l'heure|\bdonne[- ]moi l'heure|\bdis[- ]moi l'heure)"
                             r"\s+(?:à|a|au|aux|en)\s+(?P<lieu>[^?!.]+)")

# 2.17 (objectif 17) : sans Internet (ou plus vite), l'heure des grandes villes est calculée sur le PC : décalage normal et
# règle d'heure d'été (EU : dernier dimanche de mars → dernier dimanche d'octobre à 1 h UTC ; US : 2e dimanche de mars →
# 1er dimanche de novembre à 2 h locales ; AU : 1er dimanche d'octobre → 1er dimanche d'avril ; NZ : dernier dimanche de
# septembre → 1er dimanche d'avril). Les autres villes passent par Internet comme avant.
_VILLES_HORAIRE = {
    "new york": ("New York", -5, "US"), "washington": ("Washington", -5, "US"), "miami": ("Miami", -5, "US"),
    "boston": ("Boston", -5, "US"), "montreal": ("Montréal", -5, "US"), "toronto": ("Toronto", -5, "US"),
    "quebec": ("Québec", -5, "US"), "chicago": ("Chicago", -6, "US"), "denver": ("Denver", -7, "US"),
    "los angeles": ("Los Angeles", -8, "US"), "san francisco": ("San Francisco", -8, "US"), "vancouver": ("Vancouver", -8, "US"),
    "las vegas": ("Las Vegas", -8, "US"), "londres": ("Londres", 0, "EU"), "lisbonne": ("Lisbonne", 0, "EU"),
    "dublin": ("Dublin", 0, "EU"), "paris": ("Paris", 1, "EU"), "berlin": ("Berlin", 1, "EU"), "madrid": ("Madrid", 1, "EU"),
    "rome": ("Rome", 1, "EU"), "bruxelles": ("Bruxelles", 1, "EU"), "geneve": ("Genève", 1, "EU"),
    "amsterdam": ("Amsterdam", 1, "EU"), "athenes": ("Athènes", 2, "EU"), "helsinki": ("Helsinki", 2, "EU"),
    "moscou": ("Moscou", 3, ""), "istanbul": ("Istanbul", 3, ""), "dubai": ("Dubaï", 4, ""), "la reunion": ("La Réunion", 4, ""),
    "reunion": ("La Réunion", 4, ""), "mayotte": ("Mayotte", 3, ""), "new delhi": ("New Delhi", 5.5, ""),
    "bombay": ("Bombay", 5.5, ""), "inde": ("l'Inde", 5.5, ""), "bangkok": ("Bangkok", 7, ""), "pekin": ("Pékin", 8, ""),
    "shanghai": ("Shanghai", 8, ""), "hong kong": ("Hong Kong", 8, ""), "singapour": ("Singapour", 8, ""),
    "chine": ("la Chine", 8, ""), "tokyo": ("Tokyo", 9, ""), "japon": ("le Japon", 9, ""), "seoul": ("Séoul", 9, ""),
    "sydney": ("Sydney", 10, "AU"), "melbourne": ("Melbourne", 10, "AU"), "nouvelle caledonie": ("la Nouvelle-Calédonie", 11, ""),
    "noumea": ("Nouméa", 11, ""), "auckland": ("Auckland", 12, "NZ"), "tahiti": ("Tahiti", -10, ""),
    "papeete": ("Papeete", -10, ""), "martinique": ("la Martinique", -4, ""), "guadeloupe": ("la Guadeloupe", -4, ""),
    "guyane": ("la Guyane", -3, ""), "cayenne": ("Cayenne", -3, ""), "rio": ("Rio", -3, ""), "rio de janeiro": ("Rio", -3, ""),
    "sao paulo": ("São Paulo", -3, ""), "buenos aires": ("Buenos Aires", -3, ""), "mexico": ("Mexico", -6, ""),
    "dakar": ("Dakar", 0, ""), "abidjan": ("Abidjan", 0, ""), "alger": ("Alger", 1, ""), "tunis": ("Tunis", 1, ""),
}


def _dimanche(annee, mois, rang):
    """Le jour du mois du rang-ième dimanche (rang -1 : le dernier)."""
    import calendar
    dimanches = [j for j in range(1, calendar.monthrange(annee, mois)[1] + 1) if calendar.weekday(annee, mois, j) == 6]
    return dimanches[rang if rang < 0 else rang - 1]


def _ete(regle, base_h, maintenant_utc):
    """Vrai si l'heure d'été s'applique (maintenant_utc : time.struct_time ou datetime en UTC)."""
    import datetime
    t = datetime.datetime(*maintenant_utc[:6]) if not isinstance(maintenant_utc, datetime.datetime) else maintenant_utc
    a = t.year
    if regle == "EU":
        debut = datetime.datetime(a, 3, _dimanche(a, 3, -1), 1)
        fin = datetime.datetime(a, 10, _dimanche(a, 10, -1), 1)
        return debut <= t < fin
    if regle == "US":                                   # 2 h locales = 2 h - décalage normal en UTC
        debut = datetime.datetime(a, 3, _dimanche(a, 3, 2), 2) - datetime.timedelta(hours=base_h)
        fin = datetime.datetime(a, 11, _dimanche(a, 11, 1), 1) - datetime.timedelta(hours=base_h)
        return debut <= t < fin
    if regle in ("AU", "NZ"):                           # hémisphère sud : l'été est à cheval sur deux années
        debut = datetime.datetime(a, 10, _dimanche(a, 10, 1), 2) if regle == "AU" else \
            datetime.datetime(a, 9, _dimanche(a, 9, -1), 2)
        fin = datetime.datetime(a, 4, _dimanche(a, 4, 1), 3)
        local = t + datetime.timedelta(hours=base_h)
        return local >= debut or local < fin
    return False


def decalage_local(lieu, maintenant=None):
    """(nom, décalage en secondes) pour une ville connue sans Internet, sinon None."""
    cle = " ".join(re.sub(r"[^a-z ]+", " ", "".join(c for c in __import__("unicodedata").normalize("NFD", lieu.lower())
                                                    if __import__("unicodedata").category(c) != "Mn")).split())
    cle = re.sub(r"^(?:la |le |les |l )", "", cle) if cle not in _VILLES_HORAIRE else cle
    infos = _VILLES_HORAIRE.get(cle)
    if not infos:
        return None
    nom, base, regle = infos
    utc = time.gmtime(maintenant if maintenant is not None else time.time())
    return nom, int((base + (1 if _ete(regle, base, utc) else 0)) * 3600)


def commande_heure_ailleurs(t):
    m = _HEURE_AILLEURS.search(t.replace("’", "'"))
    if not m:
        return None
    lieu = re.sub(r"\b(maintenant|en ce moment|actuellement|là[- ]bas|s'il te pla[iî]t|jarvis)\b", "", m.group("lieu")).strip()
    if not lieu:
        return None
    connu = decalage_local(lieu)
    if connu:                                      # 2.17 : grande ville connue → calcul sur le PC, sans Internet
        ville, decalage = {"name": connu[0]}, connu[1]
    else:
        try:
            trouves = _json("https://geocoding-api.open-meteo.com/v1/search?count=1&language=fr&format=json&name="
                            + urllib.parse.quote(lieu)).get("results") or []
            if not trouves:
                return f"Je ne trouve pas de ville qui s'appelle {lieu}."
            ville = trouves[0]
            prevision = _json("https://api.open-meteo.com/v1/forecast?latitude={}&longitude={}&current=temperature_2m"
                              "&timezone=auto".format(ville["latitude"], ville["longitude"]))
            decalage = int(prevision["utc_offset_seconds"])
        except Exception as erreur:
            print("Heure ailleurs :", erreur)
            return "Je n'arrive pas à trouver l'heure de cette ville pour le moment."
    la_bas = time.gmtime(time.time() + decalage)
    ici = time.localtime()
    h, mn = la_bas.tm_hour, la_bas.tm_min
    heure = "minuit" if h == 0 else "midi" if h == 12 else f"{h} heure{'s' if h > 1 else ''}"
    phrase = f"À {ville['name']}, il est {heure}{f' {mn}' if mn else ''}"
    ecart = round((decalage - ici.tm_gmtoff) / 3600, 1)
    jours = (la_bas.tm_yday - ici.tm_yday) if la_bas.tm_year == ici.tm_year else (1 if la_bas.tm_year > ici.tm_year else -1)
    if jours > 0:
        phrase += ", déjà demain"
    elif jours < 0:
        phrase += ", encore hier"
    if ecart:
        nombre = (str(int(abs(ecart))) if ecart == int(ecart) else str(abs(ecart)).replace(".", " heure ")
                  .replace(" heure 5", " heures et demie"))
        nombre = nombre if " heure" in nombre else nombre + (" heures" if abs(ecart) >= 2 else " heure")
        phrase += f" : {nombre} de {'plus' if ecart > 0 else 'moins'} qu'ici"
    return phrase + "."


# ---------- Dernier téléchargement ----------

def _telechargements():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as cle:
            valeur = winreg.QueryValueEx(cle, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
            return os.path.expandvars(valeur)
    except Exception:
        return os.path.join(os.path.expanduser("~"), "Downloads")


def commande_dernier_telechargement(t):
    if not re.search(r"\b(dernier|derni[eè]re|plus r[ée]cent)\b.*\bt[ée]l[ée]charg|\bt[ée]l[ée]charg\w*\b.*\b(dernier|plus r[ée]cent)\b"
                     r"|\bce que je viens de t[ée]l[ée]charger\b", t):
        return None
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        return refus
    dossier = _telechargements()
    try:
        fichiers = [os.path.join(dossier, nom) for nom in os.listdir(dossier)
                    if not nom.lower().endswith((".crdownload", ".tmp", ".part", ".ini"))]
        fichiers = [f for f in fichiers if os.path.isfile(f)]
    except OSError:
        fichiers = []
    if not fichiers:
        return "Ton dossier Téléchargements est vide."
    dernier = max(fichiers, key=os.path.getmtime)
    nom = os.path.basename(dernier)
    if re.search(r"\b(c'est quoi|quel est|quelle est|comment s'appelle|dis-moi)\b", t) and not re.search(r"\bouvre\b", t):
        return f"Ton dernier téléchargement, c'est {os.path.splitext(nom)[0]}."
    if nom.lower().endswith((".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".scr")):
        # un programme : on ne le lance pas à la voix, on le montre dans l'explorateur
        subprocess.Popen(["explorer.exe", "/select,", dernier])
        return f"Ton dernier téléchargement est un programme, {nom}. Je te le montre dans le dossier, sans le lancer."
    os.startfile(dernier)
    return f"J'ouvre {os.path.splitext(nom)[0]}."


# ---------- Où j'en étais : les onglets du navigateur ----------

# Navigateurs bâtis sur Chromium : ils comprennent l'option --restore-last-session
_CHROMIUM = ("chrome", "msedge", "brave", "vivaldi", "opera")


def _navigateur_ouvert():
    """Le navigateur déjà ouvert (celui de Windows en priorité), ou None."""
    import jarvis_web
    try:
        import psutil
        ouverts = {(p.info["name"] or "").lower() for p in psutil.process_iter(["name"])}
    except Exception:
        return None
    defaut = jarvis_web.navigateur_par_defaut()["programme"]
    for programme in [defaut] + [p for p in jarvis_web.NAVIGATEURS if p != defaut]:
        if programme + ".exe" in ouverts and programme != "iexplore":
            return programme
    return None


def commande_ou_jen_etais(t):
    if re.search(r"\b(histoire|recette|livre|lecture)\b", t):
        return None
    if not re.search(r"\bo[uù] j'en [ée]tais\b|\b(rouvre|réouvre|reouvre|restaure|récupère|recupere)\b.*\bonglets?\b", t):
        return None
    import jarvis_pratique
    import jarvis_web
    ouvert = _navigateur_ouvert()
    if ouvert:
        # Déjà ouvert : Ctrl+Maj+T rouvre les derniers onglets ou la dernière fenêtre fermés
        # (même raccourci dans Chrome, Edge, Firefox, Brave, Opera et Vivaldi)
        nom = jarvis_web.lancer_navigateur(programme=ouvert)
        time.sleep(1.2)
        jarvis_pratique.touches(jarvis_pratique.CTRL, jarvis_pratique.MAJ, 0x54)
        return f"Je rouvre ce que tu avais fermé en dernier dans {nom}."
    nav = jarvis_web.navigateur_par_defaut()
    if nav["programme"] in _CHROMIUM:
        nom = jarvis_web.lancer_navigateur("--restore-last-session")
    elif nav["programme"] == "firefox":
        # Firefox n'a pas cette option : au démarrage, Ctrl+Maj+T restaure la session précédente
        nom = jarvis_web.lancer_navigateur()
        if nom:
            time.sleep(3)
            jarvis_pratique.touches(jarvis_pratique.CTRL, jarvis_pratique.MAJ, 0x54)
    else:
        return f"Je ne sais pas encore rouvrir tes onglets dans {nav['nom']}."
    if not nom:
        return "Je ne trouve aucun navigateur sur ce PC."
    return f"Je rouvre {nom} avec tes onglets de la dernière fois."


# ---------- Mode cinéma ----------

_cinema = {"actif": False, "nuit_avant": False}


def commande_cinema(t):
    if not re.search(r"\bmode (?:cin[ée]ma|film)\b", t):
        return None
    import jarvis_voix
    if re.search(r"\b(d[ée]sactive|enl[eè]ve|arr[eê]te|coupe|quitte|sors|stop|fin du)\b", t):
        if not _cinema["actif"]:
            return "Le mode cinéma n'est pas activé."
        _cinema["actif"] = False
        jarvis_voix.forcer_nuit(_cinema["nuit_avant"])
        return "Mode cinéma terminé. Bon retour !"
    if re.search(r"\b(est-ce que|es-tu|tu es|est activ[ée]|est actif)\b", t) and not re.search(r"\b(active|mets|lance)\b", t):
        return "Le mode cinéma est activé." if _cinema["actif"] else "Le mode cinéma n'est pas activé."
    if _cinema["actif"]:
        return "Le mode cinéma est déjà activé."
    _cinema.update(actif=True, nuit_avant=jarvis_voix.mode_nuit())
    message = "Mode cinéma : je réponds par écrit pour ne pas te déranger. Bon film !"
    try:
        import jarvis_fenetres
        import jarvis_pratique
        fenetre = jarvis_fenetres.active()
        if fenetre and re.search(r"youtube|netflix|prime video|disney|vimeo|twitch|molotov|france\.tv|arte",
                                 jarvis_fenetres._texte(fenetre).lower()):
            jarvis_pratique.touches(0x46)          # touche F : plein écran de la vidéo
    except Exception as erreur:
        print("Mode cinéma :", erreur)
    # la phrase est encore dite à voix haute ; ensuite seulement, Jarvis passe en mode écrit
    minuteur = threading.Timer(7, lambda: jarvis_voix.forcer_nuit(True) if _cinema["actif"] else None)
    minuteur.daemon = True
    minuteur.start()
    return message


# ---------- Ferme tout ----------

PROGRAMMES_GARDES = {"claude", "explorer", "pythonw", "python", "jarvis", "textinputhost", "shellexperiencehost",
                     "searchhost", "startmenuexperiencehost", "applicationframehost", "systemsettings"}


def _fermer_tout():
    import jarvis_fenetres
    fermees = 0
    for hwnd, titre, programme in jarvis_fenetres.fenetres():
        if (programme or "").lower() in PROGRAMMES_GARDES and not ((programme or "").lower() == "explorer"
                                                                  and jarvis_fenetres._classe(hwnd) == "CabinetWClass"):
            continue
        jarvis_fenetres.fermer(hwnd)
        fermees += 1
    if not fermees:
        return "Il n'y avait aucune fenêtre à fermer."
    return ("Je ferme tout. Si un document n'est pas enregistré, l'application te demandera quoi faire."
            if fermees > 1 else "Je ferme la fenêtre ouverte.")


# Retours 2.15/2.16 : « ferme toutes mes pages », « ferme tous les onglets » partaient à l'IA, qui échouait. Ce ne sont
# JAMAIS toutes les applications : seulement les fenêtres des navigateurs, après confirmation.
NAVIGATEURS_FENETRES = {"chrome", "msedge", "firefox", "brave", "opera", "opera_gx", "vivaldi", "librewolf", "waterfox", "arc"}
_FERME_ONGLETS = re.compile(
    r"^\W*(?:jarvis\W+)?(?:(?:est-ce que )?(?:peux-tu|tu peux|pourrais-tu|tu pourrais)\s+)?(?:ferme|fermer|fermes|quitte|quitter)\s+(?:moi\s+)?"
    r"(?:toutes?|tous)\s+(?:(?:les|mes|ces|vos|tes)\s+)?(?:pages?|onglets?|sites?)(?:\s+(?:web|internet|ouverte?s?|en cours))*"
    r"(?:\s+(?:du|de mon|de|dans le|dans mon|sur le|sur mon)\s+navigateur| (?:de|dans|sur) (?:google )?(?:chrome|firefox|edge|brave|opera))?"
    r"(?:\s+(?:s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|maintenant))?\W*$")


def _fenetres_navigateur():
    import jarvis_fenetres
    return [hwnd for hwnd, titre, programme in jarvis_fenetres.fenetres() if (programme or "").lower() in NAVIGATEURS_FENETRES]


def _fermer_navigateurs():
    """Ferme les fenêtres des navigateurs (avec leurs onglets), et rien d'autre."""
    import jarvis_fenetres
    cibles = _fenetres_navigateur()
    for hwnd in cibles:
        jarvis_fenetres.fermer(hwnd)
    if not cibles:
        return "Aucun navigateur n'est ouvert : je n'ai rien fermé."
    if len(cibles) == 1:
        return "Je ferme la fenêtre du navigateur, avec ses onglets. Les autres applications restent ouvertes."
    return f"Je ferme les {len(cibles)} fenêtres de navigateur, avec leurs onglets. Les autres applications restent ouvertes."


def commande_ferme_tout(t, demander_confirmation):
    if _FERME_ONGLETS.search(t):
        try:
            if not _fenetres_navigateur():
                return "Aucun navigateur n'est ouvert : je n'ai rien fermé."
        except Exception as erreur:
            print("Fermeture des onglets :", type(erreur).__name__, erreur)
            return "Je n'arrive pas à voir les fenêtres ouvertes : je n'ai rien fermé."
        demander_confirmation(_fermer_navigateurs)
        return ("Tu veux que je ferme tous les onglets du navigateur ? Les autres applications restent ouvertes. "
                "Dis oui pour confirmer.")
    # 1.81 : aussi « ferme toutes mes fenêtres », « ferme toutes les fenêtres ouvertes », « ferme tout ce qui est ouvert »
    if not re.search(r"^\W*(?:jarvis\W+)?(?:(?:peux-tu|tu peux|pourrais-tu|tu pourrais)\s+)?(?:ferme|fermer|fermes|quitte|quitter)\s+"
                     r"(?:(?:moi\s+)?tout(?:\s+ce qui (?:est|est ouvert|s'affiche|tourne)(?:\s+ouvert)?|\s+ce qui est ouvert)?"
                     r"|(?:toutes?|tous)\s+(?:(?:les|mes|ces|vos|tes)\s+)?(?:fen[eê]tres?|applications?|applis?|programmes?|logiciels?)"
                     r"(?:\s+(?:ouverte?s?|lanc[ée]e?s?|en cours(?: d'utilisation| d'ex[ée]cution)?|qui tournent))*)"
                     r"(?:\s+(?:s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|maintenant))?\W*$", t):
        return None
    demander_confirmation(_fermer_tout)
    return "Tu veux que je ferme toutes les fenêtres ? Dis oui pour confirmer."


# ---------- Recette pas à pas ----------

FICHIER_RECETTE = jarvis_config.chemin("recette.json")
_RECETTE_DEMANDEE = re.compile(r"\brecette\b.*\b(?:[ée]tape par [ée]tape|pas à pas|pas a pas|guide|guide-moi|avec moi)\b"
                               r"|\b(?:[ée]tape par [ée]tape|pas à pas|guide-moi)\b.*\b(?:recette|cuisiner|pr[ée]parer|faire)\b")


def note_recette(demande):
    """Consigne pour Claude quand une recette pas à pas est demandée (sinon « »)."""
    if not _RECETTE_DEMANDEE.search(demande.lower()):
        return ""
    return ("(Recette pas à pas : dis d'abord brièvement les ingrédients et les quantités, puis la première étape "
            "seulement, puis : « Dis Jarvis, étape suivante, quand tu es prêt. » Termine OBLIGATOIREMENT ta réponse "
            "par une ligne seule qui commence par RECETTE: suivie du nom du plat, puis de toutes les étapes dans "
            "l'ordre, séparées par ||, chacune en une ou deux phrases, à lire à voix haute. Cette ligne ne sera pas lue.) ")


def appliquer_recette(reponse):
    """Retire la ligne RECETTE: de la réponse et garde les étapes pour la suite."""
    m = re.search(r"^\s*RECETTE\s*:(.*)$", reponse, re.M | re.S)
    if not m:
        return reponse
    morceaux = [" ".join(e.split()) for e in m.group(1).split("||") if e.strip()]
    if len(morceaux) >= 2:
        try:
            with open(FICHIER_RECETTE, "w", encoding="utf-8") as f:
                json.dump({"plat": morceaux[0], "etapes": morceaux[1:], "position": 0, "date": time.time()}, f, ensure_ascii=False)
        except OSError:
            pass
    return reponse[:m.start()].rstrip()


_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
            "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "premiere": 1, "première": 1, "dernière": -1, "derniere": -1}


def commande_etape(t):
    if not re.search(r"\b[ée]tapes?\b", t) or len(t.split()) > 7 or re.search(r"\b(projet|travail|mon|ma|mes)\b", t):
        return None
    try:
        recette = jarvis_donnees.lire_json(FICHIER_RECETTE, signaler=False)
        etapes, position = recette["etapes"], int(recette.get("position", 0))
        if time.time() - float(recette.get("date", 0)) > 6 * 3600:      # une recette d'un autre jour est oubliée
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None                                 # pas de recette en cours : la demande va à Claude
    total = len(etapes)
    if re.search(r"\bcombien\b", t):
        return f"La recette a {total} étapes. Tu es à l'étape {position + 1}."
    m = re.search(r"\b[ée]tape (?:num[ée]ro )?(\d+|\w+)\b", t)
    if re.search(r"\b(suivantes?|d'apr[eè]s|prochaines?|ensuite|apr[eè]s)\b", t):
        if position + 1 >= total:
            return "C'était la dernière étape. Bon appétit !"
        position += 1
    elif re.search(r"\b(pr[ée]c[ée]dentes?|d'avant|retour)\b", t):
        position = max(0, position - 1)
    elif m and (m.group(1).isdigit() or m.group(1) in _NOMBRES):
        n = int(m.group(1)) if m.group(1).isdigit() else _NOMBRES[m.group(1)]
        position = total - 1 if n == -1 else max(0, min(total - 1, n - 1))
    elif not re.search(r"\b(r[ée]p[eè]te|redis|relis|quelle|o[uù] j'en suis|actuelle|en cours)\b", t):
        return None
    recette["position"] = position
    try:
        with open(FICHIER_RECETTE, "w", encoding="utf-8") as f:
            json.dump(recette, f, ensure_ascii=False)
    except OSError:
        pass
    fin = " C'est la dernière étape." if position == total - 1 else ""
    return f"Étape {position + 1} : {etapes[position]}{fin}"


# ---------- Anniversaires des proches (retenus dans la mémoire de Jarvis) ----------

FICHIER_ANNONCES = jarvis_config.chemin("anniversaires.date")
# le jour peut être écrit en lettres (« le trois mars ») : Whisper le fait souvent
_JOURS_MOTS = {m: i + 1 for i, m in enumerate(
    "un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit "
    "dix-neuf vingt vingt-et-un vingt-deux vingt-trois vingt-quatre vingt-cinq vingt-six vingt-sept vingt-huit "
    "vingt-neuf trente trente-et-un".split())}
_JOURS_MOTS.update({"vingt et un": 21, "trente et un": 31})
_JOUR_RE = r"(?P<jour>\d{1,2}|premier|1er|" + "|".join(sorted((re.escape(m) for m in _JOURS_MOTS), key=len, reverse=True)) + ")"
_ANNIV_FAIT = re.compile(r"\banniversaire (?:de |d')(?P<nom>[\w\-' ]+?) (?:est |et |c'est |tombe )?(?:le )?" + _JOUR_RE + " "
                         + _MOIS_RE, re.I)
_NE_FAIT = re.compile(r"^(?P<nom>[\w\-' ]+?) (?:est |sont )?n[ée]e?s? le " + _JOUR_RE + " "
                      + _MOIS_RE, re.I)


def _jour(texte):
    texte = texte.lower()
    if texte in ("premier", "1er"):
        return 1
    return _JOURS_MOTS.get(texte) or int(texte)


def _mois(nom):
    nom = _sans_accents(nom.lower())
    return [_sans_accents(m) for m in MOIS].index(nom) + 1


def anniversaires():
    """[(nom, jour, mois)] trouvés dans la mémoire de Jarvis (hors ceux de l'utilisateur lui-même)."""
    import jarvis_memoire
    trouves = {}
    for fait in jarvis_memoire.faits():
        texte = " ".join(str(fait).split())
        m = _ANNIV_FAIT.search(texte) or _NE_FAIT.search(texte)
        if not m:
            continue
        nom = re.sub(r"(?i)^(mon|ma|mes) ", lambda x: {"mon": "ton ", "ma": "ta ", "mes": "tes "}[x.group(1).lower()],
                     m.group("nom").strip())
        if re.match(r"(?i)^(je|j'|moi|mon anniversaire|l'utilisateur|tonynio)\b", nom) or re.search(r"(?i)\b(je suis|mon)$", nom):
            continue
        try:
            jour = _jour(m.group("jour"))
            trouves[nom.lower()] = (nom, jour, _mois(m.group(m.lastindex)))
        except ValueError:
            pass
    return list(trouves.values())


def _date_parlee(jour, mois):
    return f"{'premier' if jour == 1 else jour} {MOIS[mois - 1]}"


def _jours_avant(jour, mois):
    aujourdhui = time.localtime()
    for annee in (aujourdhui.tm_year, aujourdhui.tm_year + 1):
        try:
            cible = time.mktime((annee, mois, jour, 12, 0, 0, 0, 0, -1))
        except (OverflowError, ValueError):
            return None
        debut = time.mktime((aujourdhui.tm_year, aujourdhui.tm_mon, aujourdhui.tm_mday, 12, 0, 0, 0, 0, -1))
        if cible >= debut - 3600:
            return round((cible - debut) / 86400)
    return None


def commande_anniversaire(t, brut):
    t = t.replace("’", "'")
    m = _ANNIV_FAIT.search(t)
    if m and not re.search(r"\b(quand|quel|quelle|c'est quand)\b", t):
        import jarvis_memoire
        nom = m.group("nom").strip()
        if re.match(r"^(mon|ma|je)\b", nom):
            return None
        nom_propre = " ".join(w.capitalize() if not w.startswith(("de", "d'")) else w for w in nom.split())
        jour = _jour(m.group("jour"))
        jarvis_memoire.retenir(f"L'anniversaire de {nom_propre} est le {_date_parlee(jour, _mois(m.group(m.lastindex)))}")
        return f"C'est retenu : je te le rappellerai la veille et le jour même."
    if not re.search(r"\banniversaires?\b", t) or re.search(r"\bmon anniversaire\b", t):
        return None
    liste = anniversaires()
    if re.search(r"\b(prochains?|à venir|les anniversaires|quels anniversaires)\b", t):
        if not liste:
            return "Je ne connais encore aucun anniversaire. Dis par exemple : l'anniversaire de Marie est le 3 mars."
        prochains = sorted((j, n, jo, mo) for n, jo, mo in liste if (j := _jours_avant(jo, mo)) is not None)[:3]
        morceaux = []
        for j, n, jo, mo in prochains:
            quand = "aujourd'hui" if j == 0 else "demain" if j == 1 else f"le {_date_parlee(jo, mo)}"
            morceaux.append(f"{n} {quand}")
        return "Les prochains anniversaires : " + ", ".join(morceaux) + "."
    q = re.search(r"\banniversaire (?:de |d')(?P<nom>[\w\-' ]+?)\W*$", t)
    if q and re.search(r"\b(quand|quel|quelle|c'est quand|date)\b", t):
        cherche = _sans_accents(q.group("nom").lower().strip())
        for n, jo, mo in liste:
            if _sans_accents(n.lower()) == cherche or cherche in _sans_accents(n.lower()).split():
                j = _jours_avant(jo, mo)
                suite = " C'est aujourd'hui !" if j == 0 else " C'est demain !" if j == 1 else \
                    f" Dans {j} jours." if j is not None else ""
                return f"L'anniversaire de {n} est le {_date_parlee(jo, mo)}.{suite}"
        return f"Je ne connais pas la date d'anniversaire de {q.group('nom').strip().title()}."
    return None


def surveiller_anniversaires(annoncer):
    """Une fois par jour (après 8 heures) : annonce les anniversaires de la veille et du jour même."""
    def boucle():
        time.sleep(90)
        while True:
            try:
                jour = time.strftime("%Y-%m-%d")
                deja = ""
                try:
                    with open(FICHIER_ANNONCES, encoding="utf-8") as f:
                        deja = f.read().strip()
                except OSError:
                    pass
                if deja != jour and time.localtime().tm_hour >= 8:
                    phrases = []
                    for nom, jo, mo in anniversaires():
                        j = _jours_avant(jo, mo)
                        if j == 0:
                            phrases.append(f"Aujourd'hui, c'est l'anniversaire de {nom} !")
                        elif j == 1:
                            phrases.append(f"Demain, c'est l'anniversaire de {nom}.")
                    with open(FICHIER_ANNONCES, "w", encoding="utf-8") as f:
                        f.write(jour)
                    if phrases:
                        annoncer(" ".join(phrases))
            except Exception as erreur:
                print("Anniversaires :", erreur)
            time.sleep(600)
    threading.Thread(target=boucle, daemon=True).start()


# ---------- Mode invité ----------

_invite = {"actif": False}
redemarrer_claude = False          # lu par jarvis_claude : nouvelle conversation, sans la mémoire


def invite():
    return _invite["actif"]


def concerne_invite(t):
    return bool(re.search(r"\bmode (?:invit[ée]s?|visiteurs?)\b", t, re.I))


def commande_invite(t):
    global redemarrer_claude
    t = t.lower().strip(" .?!,")
    if not concerne_invite(t):
        return None
    if re.fullmatch(r"(?:jarvis[, ]+)?(?:(?:est.ce que )?(?:tu es|es.tu|on est|tu es toujours) en (?:mode (?:invit[ée]s?|visiteurs?))|(?:est.ce que )?le mode invit[ée] (?:est.il |est )?activ[ée])", t):
        return "Le mode invité est activé." if _invite["actif"] else "Le mode invité n'est pas activé."
    if not re.fullmatch(
            r"(?:jarvis[, ]+)?(?:(?:peux.tu|tu peux|je voudrais|merci de) )?"
            r"(?:(?:active|activez|activer|mets|mettez|passe|passez|mets.toi|d[ée]sactive|enl[eè]ve|arr[eê]te|coupe|quitte|sors|stop|fin)"
            r" (?:en |le |du |en tant que )?)?mode (?:invit[ée]s?|visiteurs?)(?:,? s.il te pla[iî]t)?", t):
        return None
    if re.search(r"\b(d[ée]sactive|enl[eè]ve|arr[eê]te|coupe|quitte|sors|stop|fin)\b", t):
        if not _invite["actif"]:
            return "Le mode invité n'est pas activé."
        import jarvis_contexte
        jarvis_contexte.invalider_choix()
        import jarvis_apprentissage
        jarvis_apprentissage.invalider_echange()
        _invite["actif"] = False
        redemarrer_claude = True
        return "Mode invité désactivé. Je retrouve ta mémoire, tes notes et tes mails."
    if re.search(r"\b(est-ce que|es-tu|tu es)\b", t) and not re.search(r"\bactive\b", t):
        return "Le mode invité est activé." if _invite["actif"] else "Le mode invité n'est pas activé."
    if not _invite["actif"]:
        import jarvis_contexte
        jarvis_contexte.invalider_choix()
        import jarvis_apprentissage
        jarvis_apprentissage.invalider_echange()
    _invite["actif"] = True
    redemarrer_claude = True
    try:
        import jarvis_permissions
        jarvis_permissions.retirer_autorisations()     # le garde-fou de Claude est un autre processus : aucune autorisation ne doit rester
    except Exception as erreur:
        print("Mode invité (autorisations) :", erreur)
    return ("Mode invité activé : je ne donne accès ni aux mails, ni aux notes, ni à ma mémoire, ni aux rappels, ni à l'agenda, "
            "et je n'enregistre rien de nos échanges. Dis désactive le mode invité pour revenir.")


_PRIVE = re.compile(r"\b(mails?|e-mails?|courriels?|messages?|notes?|pense-b[eê]te|m[ée]moire|souviens|retiens|oublie|"
                    r"liste de courses|ma liste|mes listes?|rappelle-toi)\b")


# 2.17 (objectif 16) : les rappels, l'agenda et le résumé du jour sont privés aussi. Chaque commande qui les lit ou les
# change renvoie cette phrase AVANT d'ouvrir le fichier : la réponse ne dit jamais si quelque chose existe.
REFUS_FOYER = ("En mode invité, les rappels, l'agenda et le résumé de la journée sont privés. "
               "Je peux quand même lancer un minuteur.")

_MES_RAPPELS = re.compile(r"\b(?:cherche|trouve|retrouve|mes|mon)\b.*\brappels?\b")


def refus_invite(t):
    if not _invite["actif"]:
        return None
    if _PRIVE.search(t):
        return "En mode invité, je ne donne pas accès aux mails, aux notes ni à ma mémoire."
    import jarvis_famille
    if jarvis_famille.resume_demande(t) or _MES_RAPPELS.search(t):
        return REFUS_FOYER
    return None


# ---------- Résumé d'une vidéo YouTube (avec sa transcription, affichée par YouTube lui-même) ----------

VIDEO_POUR_CLAUDE = re.compile(r"\b(?:résume|resume|résumer|résumé|résument|de quoi parle|que dit|qu'est-ce que dit|explique)\b"
                               r".*\b(?:cette vidéo|la vidéo|cette video|la video|ce youtube)\b")


def transcription_youtube():
    """Sur une vidéo YouTube au premier plan : ouvre le panneau « Transcription » de YouTube et en copie le texte.
    Renvoie le texte, ou « » si la vidéo n'a pas de transcription."""
    import jarvis_web
    if not jarvis_web.navigateur_actif():
        return ""
    import jarvis_fenetres
    fenetre = jarvis_fenetres.active()
    if not fenetre or "youtube" not in jarvis_fenetres._texte(fenetre).lower():
        return ""
    bouton = jarvis_web._meilleur(["Afficher la transcription", "Show transcript"], seuil=0.85)
    if bouton is None:                                  # le bouton est dans la description : on la déplie
        plus = jarvis_web._meilleur(["...plus", "…plus", "Plus", "afficher plus", "...more", "more"], seuil=0.9)
        if plus is not None:
            jarvis_web._activer(plus)
            time.sleep(1.0)
            bouton = jarvis_web._meilleur(["Afficher la transcription", "Show transcript"], seuil=0.85)
    if bouton is not None:
        jarvis_web._activer(bouton)
        time.sleep(2.5)                                 # le temps que YouTube charge la transcription
    texte = jarvis_web.texte_de_la_page()
    # les lignes de la transcription commencent par un horodatage (« 0:12 », « 1:02:03 »)
    lignes = texte.splitlines()
    morceaux, dans_transcription = [], False
    for i, ligne in enumerate(lignes):
        ligne = ligne.strip()
        if re.fullmatch(r"\d{1,2}:\d{2}(?::\d{2})?", ligne):
            dans_transcription = True
            continue
        if dans_transcription and ligne and not re.search(r"secondes?$|minutes?$", ligne):
            morceaux.append(ligne)
    return " ".join(morceaux)


# ---------- Couleurs du réacteur en veille ----------

FICHIER_APPARENCE = jarvis_config.chemin("apparence.json")
PALETTES = {
    "vice city": ("#ff2e97", "#ff8c42", "#9d4dff"),
    "bleu": ("#2f9bff", "#00e1ff", "#5b6cff"),
    "vert": ("#2bff88", "#00e1b4", "#9dff4d"),
    "rouge": ("#ff3b3b", "#ff7a2e", "#ff2e97"),
    "violet": ("#9d4dff", "#d04dff", "#5b6cff"),
    "orange": ("#ff8c42", "#ffc142", "#ff5e3a"),
    "iron man": ("#ff3b2f", "#ffb52e", "#ffd75e"),
    "océan": ("#00b4d8", "#0077ff", "#48e5c2"),
    "forêt": ("#3ddc84", "#a3e635", "#14b8a6"),
    "aurore": ("#3ddc84", "#00b4d8", "#9d4dff"),        # les mêmes que sur la tablette
    "galaxie": ("#5b6cff", "#c77dff", "#ff5fb7"),
    "graphite": ("#22d3ee", "#38bdf8", "#8ab4ff"),      # 1.71 : sobre, graphite et cyan (au choix)
}
_COULEUR = re.compile(r"\b(vice city|iron man|oc[ée]an|for[êe]t|aurore|galaxie|graphite|bleu|bleue|vert|verte|rouge|violet|violette|orange)\b")


# --- 1.78 : trois thèmes par défaut + « Mes thèmes » (couleurs choisies par la personne, gardées dans apparence.json) ---
THEMES_DEFAUT = ("vice city", "galaxie", "forêt")
MAX_THEMES_PERSO = 12
_HEX6 = re.compile(r"^#[0-9a-fA-F]{6}$")


def _lire_apparence():
    try:
        d = jarvis_donnees.lire_json(FICHIER_APPARENCE, signaler=False)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire_apparence(d):
    return jarvis_donnees.ecrire_json(FICHIER_APPARENCE, d)


def nom_propre(nom):
    """Le nom d'un thème : lettres, chiffres, espaces, tiret, apostrophe ; 1 à 24 caractères ; en minuscules."""
    nom = re.sub(r"\s+", " ", str(nom or "")).strip().lower()
    if not nom or len(nom) > 24 or not re.fullmatch(r"[\w' \-]+", nom):
        return None
    return nom


def themes_perso():
    """{nom: (couleurs,)} : les thèmes de la personne (2 à 5 couleurs #rrggbb chacun). Un thème abîmé est ignoré."""
    sortie = {}
    brut = _lire_apparence().get("themes")
    if not isinstance(brut, dict):
        return sortie
    for nom, couleurs in brut.items():
        n = nom_propre(nom)
        if (n and n not in PALETTES and isinstance(couleurs, (list, tuple)) and 2 <= len(couleurs) <= 5
                and all(isinstance(c, str) and _HEX6.match(c) for c in couleurs)):
            sortie[n] = tuple(c.lower() for c in couleurs)
    return sortie


def palette(nom):
    """Les couleurs d'un thème (de Jarvis ou de la personne), ou None."""
    n = str(nom or "").lower()
    return PALETTES.get(n) or themes_perso().get(n)


def theme_actuel():
    return str(_lire_apparence().get("couleur") or "vice city").lower()


def themes_visibles():
    """Les thèmes montrés dans les Réglages : les trois de Jarvis, ceux de la personne, et son thème actuel s'il est ancien
    (un ancien thème reste choisissable à la voix : « mets les couleurs aurore »)."""
    noms = list(THEMES_DEFAUT) + list(themes_perso())
    actuel = theme_actuel()
    if actuel not in noms and palette(actuel):
        noms.append(actuel)
    return noms


def enregistrer_theme(nom, couleurs):
    """(True, nom) si le thème est gardé (ou remplacé s'il existe déjà), sinon (False, raison à dire)."""
    n = nom_propre(nom)
    if not n:
        return False, "Donne un nom court à ton thème (24 caractères au plus, sans symboles)."
    if n in PALETTES:
        return False, "Ce nom est déjà celui d'un thème de Jarvis : choisis-en un autre."
    couleurs = [str(c).lower() for c in (couleurs or [])]
    if not 2 <= len(couleurs) <= 5 or not all(_HEX6.match(c) for c in couleurs):
        return False, "Choisis entre 2 et 5 couleurs."
    d = _lire_apparence()
    themes = dict(themes_perso())
    if n not in themes and len(themes) >= MAX_THEMES_PERSO:
        return False, f"Tu as déjà {MAX_THEMES_PERSO} thèmes : supprime-en un d'abord."
    themes[n] = tuple(couleurs)
    d["themes"] = {k: list(v) for k, v in themes.items()}
    if not _ecrire_apparence(d):
        return False, "Je n'ai pas pu enregistrer le thème (disque protégé ?)."
    return True, n


def supprimer_theme(nom):
    """Supprime un thème de la personne ; s'il était choisi, le réacteur repasse en Vice City. Renvoie True si supprimé."""
    n = nom_propre(nom)
    themes = dict(themes_perso())
    if not n or n not in themes:
        return False
    del themes[n]
    d = _lire_apparence()
    d["themes"] = {k: list(v) for k, v in themes.items()}
    if str(d.get("couleur", "")).lower() == n:
        d["couleur"] = "vice city"
    ok = _ecrire_apparence(d)
    if ok and "couleur" in d and d["couleur"] == "vice city":
        appliquer_couleur("vice city")
    return ok


def _reacteur():
    import sys
    for nom in ("__main__", "jarvis_reacteur"):
        module = sys.modules.get(nom)
        if module is not None and hasattr(module, "COULEURS_VEILLE"):
            return module
    return None


def appliquer_couleur(nom=None):
    """Applique la palette choisie (ou celle gardée dans apparence.json) au réacteur. Renvoie le nom, ou None."""
    if nom is None:
        try:
            with open(FICHIER_APPARENCE, encoding="utf-8") as f:
                nom = json.load(f).get("couleur")
        except (OSError, ValueError, AttributeError):
            return None
    pal = palette(nom)
    if not pal:
        return None
    module = _reacteur()
    if module is not None:
        module.COULEURS_VEILLE = tuple(pal)
    return str(nom).lower()


def _theme_dans(texte):
    """Le thème cité dans la phrase (de Jarvis ou de la personne) : le nom le plus long gagne, « city » ne vole pas « vice city »."""
    t = str(texte or "").lower()
    candidats = [n for n in themes_perso() if re.search(r"(?<![\w])" + re.escape(n) + r"(?![\w])", t)]
    m = _COULEUR.search(t)
    if m:
        nom = m.group(1).rstrip("e") if m.group(1) in ("bleue", "verte") else m.group(1)
        candidats.append({"violette": "violet", "ocean": "océan", "foret": "forêt"}.get(nom, nom))
    return max(candidats, key=len) if candidats else None


def _nom_perso_dans(texte):
    """Le thème de la personne cité dans la phrase s'il l'emporte sur un thème de Jarvis, ou None."""
    nom = _theme_dans(texte)
    return nom if nom in themes_perso() else None


_theme_d_avant = None


def choisir_theme(nom):
    """Prend exactement ce thème (nom donné tel quel). Renvoie le nom, ou None s'il n'existe pas."""
    nom = str(nom or "").lower()
    if not palette(nom):
        return None
    global _theme_d_avant
    d = _lire_apparence()
    if d.get("couleur") and d["couleur"] != nom:
        _theme_d_avant = d["couleur"]         # 2.23 (n° 151) : « remets la couleur d'avant »
    d["couleur"] = nom
    if not _ecrire_apparence(d) or theme_actuel() != nom:
        return None
    return appliquer_couleur(nom)


def choisir_couleur(texte):
    return choisir_theme(_theme_dans(texte))


_NUANCE_REACTEUR = re.compile(
    r"^(?:jarvis[ ,]+)?(?:(?:tu peux |peux-tu |pourrais-tu |je voudrais que tu )?)"
    r"(?:(?:re)?(?:mets?|mettre|passe|passer)[- ](?:toi|vous) (?:en |de )(?:couleur )?|"
    r"(?:change[rz]?|passe[rz]?|colore[rz]?|(?:re)?mets?|mettre)(?:[- ]moi)? "
    r"(?:(?:(?:les?|la) couleurs? (?:de ton |du |de mon ))?(?:le |ton |mon )?r[ée]acteur|(?:ta|tes) couleurs?)"
    r" (?:en |pour |vers |[àa] )(?:du |le |couleur )?)(?P<nom>[\w' -]{2,56})$", re.I)
_TEINTES = re.compile(r"\b(?:bleue?|verte?|rouge|violet(?:te)?|orange|rose|jaune|blan(?:c|che)|noire?|grise?|marron|turquoise|cyan|magenta|dor[ée]|argent[ée]|beige|indigo|bordeaux)\b")


def nuance_reacteur(phrase, proposer, profil, restreint):
    """Réserver les réglages fins à la palette existante, une seule question pour l'ouvrir."""
    t = phrase.lower().replace("’", "'").strip(" .!?")
    m = _NUANCE_REACTEUR.fullmatch(t)
    effet = (not m and re.fullmatch(r"(?:change|modifie|personnalise|règle|regle|ajuste) (?:le |la |les |ton |tes |l')?"
                                     r"(?:halo|relief|effets?|couleurs?) (?:du |de ton |de mon )r[ée]acteur", t))
    if not m and not effet:
        return None
    nom = re.sub(r" s'il (?:te|vous) pla[iî]t$", "", m["nom"]).strip() if m else ""
    if re.search(r"\b(?:pas|sans|sauf|ni|puis|lance|ouvre|lampe|lumière|ampoule|écran|musique|vidéo)\b", nom):
        return None
    exact = {"bleue":"bleu","verte":"vert","violette":"violet","foret":"forêt","ocean":"océan"}.get(nom,nom)
    couleur = exact if nom and palette(exact) else None
    teintes = _TEINTES.findall(nom)
    if not couleur and not teintes and not effet and not re.search(r"\b(?:effets?|halo|relief|d[ée]grad[ée])\b",nom):
        return None
    if restreint():
        return "Les réglages du réacteur ne sont pas disponibles avec ce profil."
    if not couleur and len(teintes) == 1 and nom.startswith(teintes[0]) and not re.search(r"\b(?:ou|et|avec)\b", nom):
        base = {"bleue":"bleu","verte":"vert","violette":"violet"}.get(teintes[0],teintes[0])
        if base in PALETTES:
            couleur = base
    if couleur:
        if choisir_theme(couleur) != couleur:
            return "Je n'ai pas pu enregistrer cette couleur."
        module = _reacteur()
        if module is None:
            debut = f"Le thème {couleur} du réacteur est enregistré. Je ne peux pas vérifier l'affichage."
        elif tuple(module.COULEURS_VEILLE) != tuple(palette(couleur) or ()):
            debut = "La couleur est enregistrée, mais je ne la vois pas sur le réacteur."
        else:
            debut = f"Mon réacteur passe en {couleur}."
        if exact == couleur:
            return debut
    elif effet or len(teintes) != 1:
        debut = "Je garde le thème actuel. La palette permet de personnaliser les couleurs et les effets."
    else:
        debut = "Je n'ai pas cette couleur. Je garde le thème actuel. À la voix, je connais le bleu, le vert, le rouge, le violet et l'orange."
    qui = profil()
    def ouvrir():
        if restreint() or profil() != qui:
            return "Le profil a changé. Je n'ouvre pas les réglages."
        import jarvis_demandes
        if jarvis_demandes._ouvrir_reglages("Apparence"):
            return "J'ouvre la page Apparence pour personnaliser le réacteur."
        return "Je n'arrive pas à ouvrir la page Apparence."
    proposer(ouvrir)
    return debut + " Est-ce que j'ouvre les réglages d'apparence pour affiner le résultat ?"


def commande_couleur(t):
    perso = _nom_perso_dans(t)
    if perso and re.search(r"\bth[èe]mes?\b|\bcouleurs?\b|\br[ée]acteur\b", t) and re.search(
            r"\b(mets|met|remets|remet|change|passe|repasse|choisis|prends|reprends|reviens|retourne|je veux|en)\b", t):
        choisir_couleur(perso)                  # « mets mon thème coucher de soleil »
        return f"C'est fait : mon réacteur passe en {perso}."
    # « mets les couleurs Aurore », « prends le thème Galaxie » : sans ce test, la phrase partait en musique
    if not re.search(r"\br[ée]acteur\b|\b(tes|ta) couleurs?\b|\b(?:couleurs?|th[èe]me) (?:vice city|iron man|oc[ée]an|"
                     r"for[êe]t|aurore|galaxie|graphite)\b", t) or not re.search(
            r"\b(mets|met|remets|remet|change|passe|repasse|choisis|prends|reprends|reviens|retourne|"
            r"je veux|je pr[ée]f[eè]re|en)\b", t):        # « remets les couleurs Vice City » aussi
        return None
    if re.search(r"\bquelles? couleurs?\b.*\b(possibles?|disponibles?|existe)", t):
        mes = list(themes_perso())
        return ("Je peux prendre les thèmes Vice City, Iron Man, Océan, Forêt, Aurore, Galaxie ou Graphite, "
                "ou les couleurs bleu, vert, rouge, violet ou orange" + (", ou tes thèmes : " + ", ".join(mes) if mes else "") + ".")
    nom = choisir_couleur(t)
    if not nom:
        return None
    return f"C'est fait : mon réacteur passe en {'couleurs Vice City' if nom == 'vice city' else nom}."
