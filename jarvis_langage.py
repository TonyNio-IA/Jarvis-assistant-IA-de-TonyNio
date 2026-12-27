# -*- coding: utf-8 -*-
"""JARVIS 2.23 - les façons de parler de tous les jours, suite (problèmes n° 15, 36, 37, 46, 48, 54, 61, 65, 66, 81, 151, 346, 359, 379, 384, 386).

Une phrase est ramenée à une demande déjà connue, ou reçoit une réponse simple et vraie. Rien n'agit ici."""
import datetime
import os
import re
import time

from jarvis_reponses import plat

_attente = {"quoi": "", "quand": 0.0}                 # « ceux de Windows ou les miens ? »

# La fête à souhaiter, jour par jour (calendrier français courant). Les jours sans prénom portent le nom de la fête.
_SAINTS = (
    "Jour de l'an|Basile|Geneviève|Odilon|Édouard|Mélaine|Raymond|Lucien|Alix|Guillaume|Paulin|Tatiana|Yvette|Nina|Rémi|Marcel|Roseline|Prisca|Marius|Sébastien|Agnès|Vincent|Barnard|François|Conversion de saint Paul|Paule|Angèle|Thomas|Gildas|Martine|Marcelle",
    "Ella|Présentation du Seigneur|Blaise|Véronique|Agathe|Gaston|Eugénie|Jacqueline|Apolline|Arnaud|Notre-Dame de Lourdes|Félix|Béatrice|Valentin|Claude|Julienne|Alexis|Bernadette|Gabin|Aimée|Damien|Isabelle|Lazare|Modeste|Roméo|Nestor|Honorine|Romain|Auguste",
    "Aubin|Charles|Guénolé|Casimir|Olive|Colette|Félicité|Jean de Dieu|Françoise|Vivien|Rosine|Justine|Rodrigue|Mathilde|Louise|Bénédicte|Patrice|Cyrille|Joseph|Herbert|Clémence|Léa|Victorien|Catherine de Suède|Humbert|Larissa|Habib|Gontran|Gwladys|Amédée|Benjamin",
    "Hugues|Sandrine|Richard|Isidore|Irène|Marcellin|Jean-Baptiste de la Salle|Julie|Gautier|Fulbert|Stanislas|Jules|Ida|Maxime|Paterne|Druon|Anicet|Parfait|Emma|Odette|Anselme|Alexandre|Georges|Fidèle|Marc|Alida|Zita|Valérie|Catherine de Sienne|Robert",
    "Fête du Travail|Boris|Philippe et Jacques|Sylvain|Judith|Prudence|Gisèle|Victoire de 1945|Pacôme|Solange|Estelle|Achille|Rolande|Matthias|Denise|Honoré|Pascal|Éric|Yves|Bernardin|Constantin|Émile|Didier|Donatien|Sophie|Bérenger|Augustin|Germain|Aymar|Ferdinand|Visitation",
    "Justin|Blandine|Kévin|Clotilde|Igor|Norbert|Gilbert|Médard|Diane|Landry|Barnabé|Guy|Antoine de Padoue|Élisée|Germaine|Jean-François Régis|Hervé|Léonce|Romuald|Silvère|Fête de la musique|Alban|Audrey|Jean-Baptiste|Prosper|Anthelme|Fernand|Irénée|Pierre et Paul|Martial",
    "Thierry|Martinien|Thomas|Florent|Antoine|Mariette|Raoul|Thibault|Amandine|Ulrich|Olga|Olivier|Henri et Joël|Fête nationale|Donald|Notre-Dame du Mont-Carmel|Charlotte|Frédéric|Arsène|Marina|Victor|Marie-Madeleine|Brigitte|Christine|Jacques|Anne et Joachim|Nathalie|Samson|Marthe|Juliette|Ignace de Loyola",
    "Alphonse|Julien Eymard|Lydie|Jean-Marie Vianney|Abel|Transfiguration|Gaëtan|Dominique|Amour|Laurent|Claire|Jeanne-Françoise|Hippolyte|Évrard|Assomption|Armel|Hyacinthe|Hélène|Jean Eudes|Bernard|Christophe|Fabrice|Rose|Barthélemy|Louis|Natacha|Monique|Augustin|Sabine|Fiacre|Aristide",
    "Gilles|Ingrid|Grégoire|Rosalie|Raïssa|Bertrand|Reine|Nativité de la Vierge Marie|Alain|Inès|Adelphe|Apollinaire|Aimé|Croix glorieuse|Roland|Édith|Renaud|Nadège|Émilie|Davy|Matthieu|Maurice|Constant|Thècle|Hermann|Côme et Damien|Vincent de Paul|Venceslas|Michel|Jérôme",
    "Thérèse|Léger|Gérard|François d'Assise|Fleur|Bruno|Serge|Pélagie|Denis|Ghislain|Firmin|Wilfried|Géraud|Juste|Thérèse d'Avila|Edwige|Baudouin|Luc|René|Adeline|Céline|Salomé|Jean de Capistran|Florentin|Crépin|Dimitri|Émeline|Jude|Narcisse|Bienvenue|Quentin",
    "Toussaint|Commémoration des défunts|Hubert|Charles|Sylvie|Bertille|Carine|Geoffroy|Théodore|Léon|Armistice de 1918|Christian|Brice|Sidoine|Albert|Marguerite|Élisabeth|Aude|Tanguy|Edmond|Présentation de Marie|Cécile|Clément|Flora|Catherine|Delphine|Séverin|Jacques de la Marche|Saturnin|André",
    "Florence|Viviane|François-Xavier|Barbara|Gérald|Nicolas|Ambroise|Immaculée Conception|Pierre Fourier|Romaric|Daniel|Corentin|Lucie|Odile|Ninon|Alice|Gaël|Gatien|Urbain|Théophile|Pierre Canisius|Françoise-Xavière|Armand|Adèle|Noël|Étienne|Jean|Saints Innocents|David|Roger|Sylvestre")
_FETES = re.compile(r"^(?:Jour de|Conversion|Présentation|Notre-Dame|Fête|Victoire|Visitation|Transfiguration|Assomption|Nativité|Croix|Toussaint|Commémoration|Armistice|Immaculée|Noël|Saints)")
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")


def fete(s, jour=None):
    """« c'est quoi la fête du jour », « quel saint demain », « c'est quand la Saint-Nicolas »."""
    jour = jour or datetime.date.today()
    m = re.fullmatch(r"(?:c'est quand|quel jour (?:est|tombe|c'est)|quand (?:est|tombe)) (?:la )?(?:fete (?:de |des |d')|saint[- ]|sainte[- ])(?P<n>[a-z -]{3,20})", s)
    if m and not re.search(r"\b(?:meres?|peres?|musique|travail|rois|grands?-meres?|voisins|valentin|sylvestre|nationale|maman|papa|morts)\b", m["n"]):
        for i, ligne in enumerate(_SAINTS):
            for j, nom in enumerate(ligne.split("|"), 1):
                if plat(nom).replace("-", " ") == m["n"].strip().replace("-", " ") and not _FETES.match(nom):
                    return f"La fête {'d' + chr(39) if nom[0] in 'AEIOUYÉÈÊÂÎÔH' else 'de '}{nom}, c'est le {'1er' if j == 1 else j} {_MOIS[i]}."
        return None
    if not re.fullmatch(r"(?:(?:c'est quoi|quelle est|c'est|donne-moi|dis-moi) )?(?:la )?fete (?:du jour|d'aujourd'hui|de (?:qui|demain)|a qui)(?: aujourd'hui| demain)?|(?:c'est )?(?:quoi )?la fete (?:de|a) qui(?: aujourd'hui| demain)?|quel(?:le)? (?:est le |est la )?sainte?(?: du jour)?(?: est-ce qu')?(?: ?(?:on fete|fete-t-on|fete t on|est fete))?(?: aujourd'hui| du jour| demain)?|"
                        r"on (?:fete|souhaite) (?:qui|quel saint|quoi)(?: comme (?:saint|prenom))?(?: aujourd'hui| demain)?|(?:c'est quoi|quelle est) la fete(?: aujourd'hui| demain)?|qui (?:fete-t-on|on fete)(?: aujourd'hui| demain)?", s):
        return None
    demain = s.endswith("demain")
    j = jour + datetime.timedelta(days=1) if demain else jour
    noms = _SAINTS[j.month - 1].split("|")
    nom = noms[j.day - 1] if j.day <= len(noms) else None
    if not nom:
        return None
    quand = "Demain" if demain else "Aujourd'hui"
    if _FETES.match(nom):
        return f"{quand}, c'est {'la ' if re.match(r'Fête|Toussaint|Visitation|Transfiguration|Conversion|Nativité|Commémoration', nom) else 'le ' if re.match(r'Jour', nom) else 'l' + chr(39) if re.match(r'A|I', nom) else 'les ' if nom.startswith('Saints') else ''}{nom[0].lower() + nom[1:] if re.match(r'Fête|Jour', nom) else nom}."
    return f"{quand}, on fête les {nom}." if " et " not in nom else f"{quand}, on fête {nom}."


COULEURS = {"jaune": "orange", "rose": "violet", "blanc": "graphite", "blanche": "graphite", "noir": "graphite", "noire": "graphite", "gris": "graphite", "grise": "graphite", "marron": "orange", "turquoise": "océan", "dore": "orange", "cyan": "bleu"}
_PATTES = {"araignee": "huit", "scorpion": "huit", "fourmi": "six", "abeille": "six", "mouche": "six", "insecte": "six", "papillon": "six", "coccinelle": "six", "crabe": "dix, en comptant les pinces", "chat": "quatre", "chien": "quatre", "poule": "deux", "oiseau": "deux"}

# Même critère pour la réécoute et la demande de précision. Un titre, une marque
# ou un mot anglais isolé ne suffisent pas à identifier la langue d'une demande.
_INDICES_FORTS = set("the of to and is are you my your please play open music what how turn off it that this for with go now can do yes no new game".split())
_MOTS_FRANCAIS = set("le la les un une des de du et est tu mon ma mes ton ta tes je il elle ne pas que qui quoi ouvre lance mets met ferme musique dans sur en au aux ce cette pour avec plait joue cherche".split())
ANGLAIS = _INDICES_FORTS | set(("where who when why which could would should was will have did don't doesn't i i'm i’m i’ve we we're they he she them him her me "
               "work working come good morning right left today there here let take help thank thanks much very again about hear everything "
               "hey hello sorry want need sure find time listening know voice talking better going say close start stop tell down up on wait "
               "ready anything another song mean really got all like welcome understand alright happening fine sounds see please").split())
FRANCAIS = _MOTS_FRANCAIS | set(("traduis traduire traduction lis lire ecoute écoute éteins eteins baisse monte "
                "affiche montre recherche trouve démarre demarre raconte comment dis dit dire répète repete anglais français francais langue "
                "peux pourrais fais fait bonjour salut quand quel quelle moi nous vous merci veux entends comprends ma réacteur réglages").split())


_MOTS_LANGUE = re.compile(r"(?<!\w)[a-zà-ÿ]+(?:'[a-z]+)?(?!\w)")


def _fragment_incompris(s):
    """Dernier recours local de 2.23. Un indice répété suffit pour faire préciser
    un fragment sans réponse. Il ne suffit pas pour bloquer une réponse ou relancer le micro."""
    mots = _MOTS_LANGUE.findall(s)
    return (len(mots) >= 4 and not _MOTS_FRANCAIS.intersection(mots)
            and sum(m in _INDICES_FORTS for m in mots) >= 2
            and not _LANGUE_VOULUE.search(s))


def en_anglais(s):
    """Indice prudent, utilisé pour demander une précision et non pour déclencher une action."""
    # « i5, 8 Go » est une configuration matérielle. Un chiffre ne sépare pas deux mots.
    w = _MOTS_LANGUE.findall(str(s or "").lower().replace("’", "'"))
    if w and w[0] == "jarvis":
        w = w[1:]
    if len(w) < 2 or FRANCAIS.intersection(w):
        return False
    indices = ANGLAIS.intersection(w)
    if len(indices) < 2:
        return False
    if len(w) >= 4:
        return True
    # « Game of Thrones », « The Last of Us », « Open Office » peuvent être des titres.
    return bool(indices.intersection(("where", "what", "why", "how", "who", "there", "here", "this", "you", "they", "i", "i'm",
                                      "we", "it", "can", "please", "did", "do", "hello", "good", "thank", "help", "my", "your",
                                      "want", "need", "me", "right", "is", "are", "was", "would", "could", "know", "hear", "tell"))
                or w[0] in ("open", "play", "turn", "close", "start", "find") and w[1] in ("the", "it", "my", "your", "off", "on", "music"))


_REPONSE_ANGLAISE = "J’ai reçu une réponse en anglais. Je n’ai pas de réponse fiable en français pour le moment."
_LANGUE_VOULUE = re.compile(r"\b(?:tradui\w*|traduction|anglais\w*|english|prononc\w*|[ée]pelle\w*|r[ée]p[èe]te\w*|cite|lis|recopie|code source|mot pour mot)\b", re.I)


def reponse_francaise(demande, reponse):
    """Pas de nouvelle requête ni de traduction inventée. Préserve traductions, noms, contenus cités et code."""
    if not isinstance(reponse, str) or not reponse or _LANGUE_VOULUE.search(str(demande or "")):
        return reponse
    debut = reponse.strip()[:360]
    if debut.startswith(('"', "«", "‘", "“", "'", "http", "$", ">", "    ", chr(96))) or re.search(r"https?://|\w+\\\w+", debut):
        return reponse
    phrases = re.split(r"(?<=[.!?])\s+", debut, maxsplit=2)
    premiere = phrases[0] if len(phrases[0].split()) >= 3 else " ".join(phrases[:2])
    if en_anglais(premiere):
        mots = re.findall(r"[a-z]+(?:'[a-z]+)?", premiere.lower().replace("’", "'"))
        if len(ANGLAIS.intersection(mots)) >= 3 or (len(mots) <= 3 and mots[0] in ("i", "i'm", "you", "are", "hello", "thank", "what")):
            return _REPONSE_ANGLAISE
    return reponse


def existe(protocole):
    """Windows a-t-il un programme pour cette adresse (« mswindowsmusic: ») ? Vrai dans le doute (n° 54)."""
    try:
        import ctypes
        n = ctypes.c_ulong(0)
        # ASSOCF_IS_PROTOCOL, ASSOCSTR_FRIENDLYAPPNAME ; S_FALSE (1) = la taille est donnée, donc un programme existe
        r = ctypes.windll.shlwapi.AssocQueryStringW(0x1000, 4, protocole.rstrip(":"), None, None, ctypes.byref(n))
        return r in (0, 1)
    except Exception:
        return True


def _explorateur():
    """Les fenêtres de l'Explorateur de fichiers, devant d'abord."""
    import jarvis_fenetres as F
    return [(h, t) for h, t, p in F.fenetres() if str(p or "").lower().replace(".exe", "") == "explorer" and F._classe(h) in ("CabinetWClass", "ExploreWClass")]


def fermer_explorateur(s, avant):
    if not re.fullmatch(r"(?:ferme|quitte|ferme-moi) (?:l'|l'application |l'appli |le |les |mes |mon )?(?:application )?(?:mes fichiers|explorateur(?: de (?:fichiers|windows))?|explorateur windows|gestionnaire de fichiers|dossiers?|dossiers? ouverts?|fenetres? de l'explorateur)", s):
        return None
    tous = bool(re.search(r"\bdossiers\b|\bfenetres\b|\bmes dossiers\b", s))
    import jarvis_fenetres as F
    L = _explorateur()
    if not L:
        return "Aucun dossier n'est ouvert à l'écran."
    for h, _t in (L if tous else L[:1]):
        F.fermer(h)
    if tous and len(L) > 1:
        return f"Je ferme les {len(L)} fenêtres de dossiers."
    nom = re.sub(r"\s*[-–—]\s*(?:Explorateur de fichiers|File Explorer).*$", "", L[0][1]).strip()
    return f"Je ferme le dossier « {nom} »." + (f" Il en reste {len(L) - 1} ouvert{'s' if len(L) > 2 else ''}." if len(L) > 1 else "") if nom else "Je ferme l'explorateur de fichiers."


_REDIRE = [(re.compile(a), b) for a, b in (
    (r"(?:(?:pourrais-tu|peux-tu|pouvez-vous|pourriez-vous|tu peux) )?(?:me |nous )?(?:convertir|convertis-moi) (.+)", "convertis {1}"),
    # le PC
    (r"(?:donne-moi |je veux connaitre |montre-moi |connaitre )?(?:des |les |toutes les )?(?:infos?|informations?|caracteristiques|specs)(?: de| du| sur| concernant)? (?:mon |ce |le |l')?(?:pc|ordinateur|ordi)|parle-moi de mon (?:pc|ordinateur|ordi)|c'est quoi (?:comme|mon) (?:pc|ordinateur|ordi)|j'ai quoi comme (?:pc|ordinateur|ordi)", "quelle est la configuration de mon PC"),
    (r"(?:desactive[rz]?|enleve[rz]?|coupe[rz]?|arrete[rz]?|supprime[rz]?) (?:le |la )?(?:lancement|demarrage|ouverture)(?: automatique)? (?:de |du |d')(.+)", "empêche {1} de se lancer au démarrage"),
    (r"(?:qu'est-ce que j'ai|j'ai quoi|qu'ai-je)(?: a faire| de prevu| prevu)+ (aujourd'hui|demain|ce matin|ce soir|cette semaine)", "qu'est-ce que j'ai {1}"),
    # musique, sites, recherches
    (r"(?:demarre|lance|mets|joue|ecoute)r? (?:ma |la |une )?playlist (.+?) (?:sur|avec) (spotify|deezer|youtube(?: music)?)", "lance ma playlist {1} sur {2}"),
    (r"(?:trouve|cherche|recherche)(?:-moi)? (?:des |un |une |le |la )?(.+?)(?: sur (?:google|internet))? (?:le |la |les )?(?:moins chers?|moins cheres?|meilleur prix|pas chers?)(?: possible)?(?: sur (?:google|internet))?", "cherche {1} pas cher sur google"),
    (r"(?:va|aller) sur youtube(?: et|,)? (?:lance|mets|joue|cherche|ouvre)(?:-moi)? (.+)", "mets {1} sur youtube"),
    (r"(?:montre|affiche|cherche)(?:-moi)? (?:en image|en photo|des images|des photos|les images|une image|une photo)(?: sur internet)? (?:de |des |du |d')(.+)", "IMAGES"),
    (r"(?:explique|dis)-moi(?: ce qu'est| c'est quoi)?[. ]*(?:un |une )(.+?) en (?:\d+|une|deux|trois|quelques) (?:phrases?|mots?|lignes?)", "c'est quoi un {1}"),
    # Jarvis
    (r"(?:redemarre|relance)(?:-toi| toi)|redemarre jarvis", "redémarre Jarvis"),
    (r"(?:enleve|ferme|cache|retire) (?:le |ton |ce )menu", "ferme le menu"),
    (r"comment (?:je (?:fais|peux) |on (?:fait|peut) |faire )?(?:pour )?(?:demander|brancher|connecter|relier|utiliser|activer|ajouter)(?: a| avec)? (?:claude|gemini|chatgpt|une ia|l'ia|ollama)(?: .*)?|est-ce que je peux (?:utiliser|brancher|connecter|relier) (?:claude|gemini|chatgpt|une ia|l'ia)(?: .*)?", "branche une IA gratuite"),
    (r"(?:ouvre |montre )?comment (?:puis[- ]je|je (?:peux|fais pour)|on (?:peut|fait pour)|faire pour)? ?(?:regler|changer|monter|baisser) (?:le son|la voix|de voix|ta voix)(?: .*)?", "ouvre les réglages voix et son"),
    # logiciels
    (r"installe(?:-moi)? (?:l'application |le logiciel |l'appli )?telegram", "installe le logiciel Telegram Desktop"),
    (r"(?:ouvre|lance|montre|affiche|va dans)(?:-moi)? (?:steam et (?:va (?:dans|sur) |montre-moi |affiche |ouvre )(?:la |ma |mes |le |les )?(?:bibliotheque|jeux)|(?:ma |la )?bibliotheque (?:de )?steam|mes jeux steam)", "STEAM games"),
    (r"(?:ouvre|lance|montre|affiche|va dans)(?:-moi)? (?:steam et (?:va (?:dans|sur) |montre-moi |affiche |ouvre )(?:la |le )?(?:magasin|boutique)|(?:le |la )?(?:magasin|boutique) (?:de )?steam)", "STEAM store"),
    (r"(?:ouvre|lance|montre|affiche|va dans)(?:-moi)? (?:steam et (?:va (?:dans|sur) |montre-moi |affiche |ouvre )(?:les |mes )?telechargements|(?:les |mes )?telechargements (?:de )?steam)", "STEAM downloads"),
    (r"tu m'entends et tu (?:ne )?fais rien(?:[ ,].*)?|pourquoi tu (?:ne )?(?:dis|reponds|fais) (?:rien|pas)(?: .*)?|tu (?:ne )?me (?:dis rien|reponds pas)", "tu ne me réponds pas"),
)]

_DIRE = [(re.compile(a), b) for a, b in (
    (r"(?:t'es|tu es|vous etes) (?:trop |tres |vraiment |super )?(?:drole|marrant|rigolo)e?|tu me fais (?:bien |trop )?rire", "Merci ! J'essaie."),
    (r"(?:dis|hey|dj|eh|ok),?(?:-moi)? jarvis|dis-moi", "Oui, je t'écoute."),
    (r"(?:je )?confirme[er]?|c'est confirme|confirmation", "Je n'ai rien à confirmer pour l'instant. Que veux-tu faire ?"),
    (r"(?:efface|supprime|vide) (?:mon|l') ?historique", "Lequel ? Dis « efface nos conversations » pour ce que tu m'as dit, « efface ton historique d'actions » pour ce que j'ai fait, ou « efface l'historique du navigateur » pour Internet."),
    (r"note(?: que)?", "Que dois-je noter ? Dis par exemple : note que la réunion est à 14 heures."),
)]


def _vrais(t, m, i):
    import jarvis_quotidien
    return jarvis_quotidien._vrais(t, m[i]) if m[i] else ""


def _doublon(t):
    """« ouvre discord = ouvre l'application discord », « Ferme l, ferme, Vlc. » : une phrase dite deux fois compte une fois (n° 65)."""
    m = re.fullmatch(r"(?i)\s*(.{4,60}?)\s*=\s*(.{4,60})", t)
    if m and plat(m[1]).split()[:1] == plat(m[2]).split()[:1]:
        return m[1].strip()
    m = re.fullmatch(r"(?i)\W*(ferme|ouvre|lance|mets|coupe|arrête) \w{1,2}\W*,?\s+(?:\1)\W*,?\s+(.{2,40})", t)
    if m:
        return f"{m[1].lower()} {m[2].strip(' .!?')}"
    m = re.fullmatch(r"(?i)\W*(.{5,50}?)[.,!?]\s+\1\W*", t)
    return m[1].strip() if m else None


def _deezer_la():
    """« dix heures », « six heures » : souvent Deezer mal entendu, mais seulement s'il est sur ce PC."""
    try:
        import jarvis_commandes
        return any(re.search(r"deezer|seezer|dizer", nom) for nom in jarvis_commandes._menu_demarrer())
    except Exception:
        return False


def repondre(texte, avant="", invite=False, enfant=False):
    """Même forme que jarvis_quotidien.repondre."""
    t, s = " ".join(str(texte or "").replace("’", "'").split()), plat(texte)
    t = re.sub(r"(?i)^\W*(?:hey |ok )?jarvis\W+", "", t).strip(" .!?") if not re.match(r"(?i)\W*(?:dis|hey|ok)?\s*jarvis\W*$", t) else t
    if not s or len(s) > 200:
        return None
    if _attente["quoi"] and time.time() - _attente["quand"] < 60:
        quoi, _attente["quoi"] = _attente["quoi"], ""
        if quoi == "parametres":
            if re.fullmatch(r"(?:ceux |celui )?(?:de |du )?(?:windows|le windows|pc|l'ordinateur|ordinateur|mon pc)", s):
                return ("phrase", "ouvre les paramètres de Windows")
            if re.fullmatch(r"(?:les )?(?:tiens|votres?|miens)|(?:ceux |celui )?(?:de |a )?(?:jarvis|toi)|ceux de|(?:tes|vos) (?:reglages|parametres)", s):
                return ("phrase", "ouvre tes réglages")
    if re.fullmatch(r"(?:ouvre|affiche|montre|lance)(?:-moi)? les parametres?", s):
        _attente.update(quoi="parametres", quand=time.time())
        return ("dire", "Ceux de Windows, ou les miens ?")
    double = _doublon(t)
    if double:
        return ("phrase", double)
    r = fete(s)
    if r:
        return ("dire", r)
    r = fermer_explorateur(s, avant)
    if r:
        return ("dire", r)
    m = re.fullmatch(r"(?:re)?(?:mets?|passe|met|change|repasse)(?:[ -](?:toi|vous))? ?(?:le |ton )?(?:reacteur |couleur )*(?:en |de |a la |la )?(?:couleur )?(" + "|".join(COULEURS) + r")", s)
    if m and re.search(r"\b(?:toi|vous|reacteur|couleur)\b", s):
        proche = COULEURS[m[1]]
        return ("dire", f"Je n'ai pas cette couleur. Je peux être bleu, vert, rouge, violet ou orange, ou prendre un thème : Vice City, Iron Man, Océan, Forêt, Aurore, Galaxie, Graphite. Le plus proche : dis « mets-toi en {proche} ».")
    if re.fullmatch(r"(?:remets?|reprends|reviens a) (?:ta |la )?(?:couleur|theme) (?:d'avant|precedente?|d'origine d'avant)|remets? (?:ta |la )?couleur comme avant", s):
        import jarvis_extras
        nom = getattr(jarvis_extras, "_theme_d_avant", None)
        return ("phrase", f"mets le réacteur en {nom}") if nom else ("dire", "Je n'ai pas changé de couleur depuis mon démarrage. Dis par exemple : mets-toi en bleu.")
    if re.fullmatch(r"comme avant|(?:re)?fais comme avant", s) and re.search(r"\breponds? (?:plus|moins)|\bsois (?:plus|moins)|\bplus (?:bref|court|long)", plat(avant)):
        return ("phrase", "réponds normalement")
    m = re.fullmatch(r"combien (?:il )?(?:y a-t-il |y a |j'ai |ai-je )?(?:de |d')(?:choses?|articles?|trucs?|elements?)(?: j'ai| il y a)? (?:dans|sur) (?:ma |la |notre )?(?:liste(?: de courses| des courses)?|courses)", s)
    if m and not invite:
        import jarvis_pratique
        try:
            n = len(jarvis_pratique._lire_listes().get("courses", []))
        except Exception:
            return ("dire", "Je n'arrive pas à lire la liste pour le moment.")
        return ("dire", "Ta liste de courses est vide." if not n else f"Il y a {n} chose{'s' if n > 1 else ''} sur ta liste de courses.")
    m = re.fullmatch(r"combien (?:de |a de )?pattes? (?:a|ont|possede)(?:-t-(?:elle|il))? (?:une?|les|des|l') ?([a-z]+?)s?", s) or re.fullmatch(r"(?:une?|les) ([a-z]+?)s? (?:a|ont) combien de pattes", s)
    if m and m[1] in _PATTES:
        return ("dire", f"{_PATTES[m[1]][0].upper()}{_PATTES[m[1]][1:]}.")
    m = re.fullmatch(r"(?:convertis |combien (?:font|fait) |ca fait combien )?(\d+) metres? (\d{1,2}) (?:en|ca fait combien de) (centimetres?|cm|millimetres?|mm)", s)
    if m:
        cm = int(m[1]) * 100 + int(m[2]) * (10 if len(m[2]) == 1 else 1)
        return ("dire", f"Ça fait {cm} centimètres." if m[3].startswith("c") else f"Ça fait {cm * 10} millimètres.")
    m = re.fullmatch(r"(?:ouvre|lance|mets) (?:dix|onze|douze|\d{1,2}|une|deux|trois|quatre|cinq|six|sept|huit|neuf|midi|minuit) ?(?:h|heures?)?(?: \d\d)?", s)
    if m and re.search(r"\bh\b|heure|midi|minuit", s) and not (re.fullmatch(r"(?:ouvre|lance) (?:dix|six|10|6) ?(?:h|heures?)", s) and _deezer_la()):
        heure = re.sub(r"^(?:ouvre|lance|mets) ", "", s)
        return ("dire", f"Que veux-tu faire à {heure} ? Dis par exemple : réveille-moi à {heure}, ou rappelle-moi à {heure} d'appeler le garage.")
    m = re.fullmatch(r"(?:quelle est |c'est quoi |donne-moi )?(?:la )?temperature (?:du |de mon |de l'|du |de la )?(processeur|cpu|pc|ordinateur|ordi|carte graphique|gpu|mon pc|puce)", s) or re.fullmatch(r"(?:mon |le )?(pc|processeur|ordinateur) (?:chauffe|est chaud)(?:-t-il)?|il fait combien dans (?:le|mon) (pc)", s)
    if m:
        try:
            import jarvis_systeme
            v = jarvis_systeme.mesures.get("temp")
        except Exception:
            v = None
        if v is not None and 15 <= v <= 110:
            return ("dire", (f"La carte graphique est à {v:.0f} degrés." if re.search(r"graphique|gpu", s) else f"Je ne sais lire que celle de la carte graphique : {v:.0f} degrés (c'est TMP, sous mon réacteur). Celle du processeur, Windows ne me la donne pas.") + (" C'est chaud : vérifie que l'air circule bien autour du PC." if v >= 88 else ""))
        if re.search(r"graphique|gpu", s):
            return ("dire", "Je n'arrive pas à lire la température de la carte graphique sur ce PC.")
    m = re.fullmatch(r"(?:ouvre|lance|baisse|monte|augmente|diminue|coupe|remets) (?:le )?(?:son|volume) (?:du|de mon|de ton|sur le) navigateur(?P<r>.*)", s)
    if m:
        try:
            import jarvis_fenetres as F
            nav = {"chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "brave": "Brave", "opera": "Opera", "vivaldi": "Vivaldi"}
            trouve = next((nav[p] for p in (str(x[2] or "").lower().replace(".exe", "") for x in F.fenetres()) if p in nav), None)
        except Exception:
            trouve = None
        return ("phrase", re.sub(r"(?i)\b(?:du|de mon|de ton|sur le) navigateur\b", f"de {trouve}", t)) if trouve else ("dire", "Je ne vois pas de navigateur ouvert.")
    m = re.fullmatch(r"je (?:fais allusion a|parle de|parlais de|voulais dire) (?P<x>.{2,40})", s)
    if m:
        a = re.match(r"(?i)\W*(ouvre|lance|ferme|installe|cherche|mets)\b", str(avant))
        return ("phrase", f"{a[1].lower()} {_vrais(t, m, 'x')}") if a else ("dire", f"Que veux-tu faire avec {_vrais(t, m, 'x')} ? Dis par exemple : ouvre {_vrais(t, m, 'x')}.")
    for motif, modele in _REDIRE:
        m = motif.fullmatch(s)
        if not m:
            continue
        if modele == "IMAGES":
            import urllib.parse
            import jarvis_commandes
            if enfant or re.search(r"\b(?:mon|ma|mes|notre|nos)\b", m[1]) or jarvis_commandes._IMAGES_WEB.match(t.lower()):
                return None                          # la recherche d'images habituelle (filtre de Google), les fichiers du PC ou le mode enfant
            return ("phrase", f"montre-moi des images de {_vrais(t, m, 1)}")
        if modele.startswith("STEAM"):
            return ("steam", modele.split()[1], "J'ouvre Steam à la bonne page.")
        neuf = modele
        for i in range(1, (motif.groups or 0) + 1):
            neuf = neuf.replace("{%d}" % i, _vrais(t, m, i))
        return None if plat(neuf) == s else ("phrase", neuf)
    for motif, dit in _DIRE:
        if motif.fullmatch(s):
            return ("dire", dit)
    if s == "thank you":
        return None                                   # remerciement déjà traité en français par les acquittements
    if en_anglais(s) or _fragment_incompris(s):
        return ("dire", "Je n'ai pas bien entendu. Tu peux répéter ?")
    return None
