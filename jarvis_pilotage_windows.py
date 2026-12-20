# -*- coding: utf-8 -*-
"""JARVIS 2.17 (objectif 12) - réglages de Windows demandés à la voix, qui partaient à l'IA ou restaient sans réponse.

- « désactive les notifications », « mode ne pas déranger », « réactive les notifications » : Windows n'offre pas de moyen
  sûr de basculer « Ne pas déranger » depuis un programme ; Jarvis ouvre la bonne page des Paramètres et dit quoi toucher
  (rien n'est changé à l'insu de l'utilisateur). « mes notifications » / « efface les notifications » restent au centre
  de notifications de Jarvis (jarvis_alertes, jarvis_manque).
- « mets le texte plus grand », « écris plus gros » : page « Taille du texte » de Windows. (« agrandis le texte » garde
  le zoom de la fenêtre, déjà géré par jarvis_pratique.)
- « ferme les programmes que je n'utilise pas » : Jarvis ne ferme rien au hasard (travail non enregistré) ; il dit ce qui
  prend le plus de mémoire (jarvis_sante_pc.accelerer, lecture seule) et propose de fermer celui qu'on nomme.
- « efface le fichier » sans nom : Jarvis demande lequel et rappelle qu'il demandera confirmation (jarvis_permissions).
"""
import os
import re
import unicodedata


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").replace("’", "'")
    t = t.replace("œ", "oe").replace("æ", "ae")          # « appelle ma sœur » (œ n'est pas décomposé par NFD)
    return " ".join(t.split())


def _ouvrir(page):
    os.startfile(page)


_COUPER = r"(?:desactive\w*|coupe\w*|arrete\w*|stoppe\w*|bloque\w*|enleve\w*|retire\w*|masque\w*|cache\w*|mets?\w* fin)"
_REMETTRE = r"(?:reactive\w*|remet\w*|rallume\w*|retablis\w*|debloque\w*|active\w*|reactiver|allume\w*)"
_NOTIF = r"(?:les |des |toutes les )?(?:notifications?|notifs?|popups?|pop-ups?|bulles?)(?: de windows| windows| du pc| de l'ordi\w*)?"
_DND = r"\b(?:ne pas deranger|mode concentration|assistant de concentration|mode silencieux de windows|mode focus|session focus)\b"
_TEXTE = re.compile(r"\b(?:grossi[st]?|agrandi[st]?|elargi[st]?|retreci[st]?|reduis) (?:l'ecriture|les lettres|les caracteres|la police)\b|"
                    r"\b(?:texte|ecriture|lettres|caracteres|police|ecrit)\b.{0,20}\b(?:plus (?:grand|gros|grosse|lisible)s?|"
                    r"plus petite?s?|taille)\b|\b(?:ecris|ecrire|ecrit|affiche)\b.{0,10}\bplus (?:gros|grand|petit)\b|"
                    r"\btaille (?:du texte|des lettres|de (?:la )?police|de l'ecriture)\b|\bje (?:n'arrive pas a |ne peux pas )?"
                    r"(?:lire|vois) (?:mal|pas bien) (?:le texte|les lettres|ce qui est ecrit)\b")
_FERMER_INUTILES = re.compile(r"\b(?:ferme\w*|quitte\w*|arrete\w*|tue\w*|coupe\w*)\b.{0,30}\b(?:programmes?|applis?|applications?|"
                              r"logiciels?|fenetres?)\b.{0,30}\b(?:inutiles?|inutilises?|(?:ne |n')?(?:sers?|utilises?|utilise) (?:pas|plus)|"
                              r"qui (?:ne )?servent? (?:a rien|pas|plus)|en trop|dont je n'ai (?:pas|plus) besoin|ouverte?s? pour rien)\b")
# 2.17 (relecture de la comparaison) : un verbe seul (« supprimé : », « effacer : ») n'est pas une demande : il faut le
# fichier nommé comme objet (« efface le fichier », « supprime ce document ») ou « efface-le ».
_EFFACER_SANS_NOM = re.compile(r"^(?:jarvis,? )?(?:est-ce que tu peux |tu peux |peux-tu )?(?:efface|supprime|detruis|jette)(?:s|z)?"
                               r" (?:le |ce |mon |un |du |cet )(?:fichier|document|dossier)"
                               r"(?: (?:la|ici|en question|ouvert|selectionne))?\s*(?:s'il te plait|stp)?\W*$")


# ---------- 2.17 : fichiers récents (« ouvre le document que j'ai utilisé hier », « mon dernier fichier ») ----------
# Windows note chaque fichier ouvert par un raccourci dans %APPDATA%\Microsoft\Windows\Recent ; la date du raccourci est celle
# de la dernière ouverture. Lecture seule ; ouvrir le raccourci ouvre le fichier.
_FORMATS_RECENTS = {
    "Word": (r"\b(?:word|docs?)\b", {"doc", "docx", "odt", "rtf"}),
    "tableur": (r"\b(?:excel|tableaux?|feuilles?)\b", {"xls", "xlsx", "ods", "csv"}),
    "PDF": (r"\bpdfs?\b", {"pdf"}),
    "texte": (r"\btextes?\b", {"txt", "md"}),
}
_BUREAUTIQUE = {"ppt", "pptx", "odp"}.union(*(ext for _, ext in _FORMATS_RECENTS.values()))
_EXT_DOCS = _BUREAUTIQUE | {"jpg", "jpeg", "png", "gif", "bmp", "mp3", "mp4", "mkv", "avi", "mov", "zip", "html", "py", "json"}
_FICHIER = r"(?:document|doc|fichier|dossier word|texte|tableau|pdf|word|excel|feuille)s?"
_RECENT = re.compile(r"\b(?:dernier|derniere)s? " + _FICHIER + r"\b|\b" + _FICHIER + r" (?:le |la )?plus recente?s?\b|"
                     r"\b" + _FICHIER + r" recents?\b|\b" + _FICHIER + r" (?:que |qu')(?:j'ai|on a|tu m'as) "
                     r"(?:utilise|ouvert|modifie|lu|regarde|eu ouvert|travaille dessus|fait|cree|ecrit)\b|"
                     r"\b" + _FICHIER + r" (?:d'hier|d'avant[- ]hier|de ce matin|d'aujourd'hui|de tout a l'heure|de la derniere fois)\b|"
                     r"\bsur quoi j'ai travaille\b")
_OUVRIR_R = re.compile(r"\b(?:ouvre|rouvre|ouvrir|rouvrir|reouvre|reprends|reprendre|remets|relance|affiche|montre|retrouve)\w*\b")


def _dossier_recent():
    return os.path.join(os.environ.get("APPDATA") or "", "Microsoft", "Windows", "Recent")


def recents():
    """[(nom du fichier, raccourci, date)] du plus récent au plus ancien ; seulement des fichiers (pas des dossiers)."""
    dossier = _dossier_recent()
    sortie = []
    try:
        noms = os.listdir(dossier)
    except OSError:
        return []
    for nom in noms:
        if not nom.lower().endswith(".lnk"):
            continue
        fichier = nom[:-4]
        if "." not in fichier or fichier.rsplit(".", 1)[1].lower() not in _EXT_DOCS:
            continue
        chemin = os.path.join(dossier, nom)
        try:
            sortie.append((fichier, chemin, os.path.getmtime(chemin)))
        except OSError:
            pass
    return sorted(sortie, key=lambda x: (-x[2], x[0].casefold()))


def _periode(s, maintenant=None):
    import datetime
    maintenant = maintenant or datetime.datetime.now()
    debut_jour = maintenant.replace(hour=0, minute=0, second=0, microsecond=0)
    if re.search(r"\bavant[- ]hier\b", s):
        return (debut_jour - datetime.timedelta(days=2)).timestamp(), (debut_jour - datetime.timedelta(days=1)).timestamp(), "avant-hier"
    if re.search(r"\bhier\b", s):
        return (debut_jour - datetime.timedelta(days=1)).timestamp(), debut_jour.timestamp(), "hier"
    if re.search(r"\bce matin\b", s):
        return debut_jour.timestamp(), debut_jour.replace(hour=12).timestamp(), "ce matin"
    if re.search(r"\baujourd'hui\b", s):
        return debut_jour.timestamp(), None, "aujourd'hui"
    return None, None, ""


_JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
_DATES = re.compile(r"\b(?:avant[- ]hier|hier|ce matin|aujourd'hui|la semaine derniere|"
                    + "|".join(_JOURS) + r")\b")


def _date_recente(expression, maintenant=None):
    """Bornes en heures locales, y compris les semaines avec changement d'heure."""
    import datetime
    jour = (maintenant or datetime.datetime.now()).replace(hour=0, minute=0, second=0, microsecond=0)
    if expression in _JOURS:
        debut = jour - datetime.timedelta(days=(jour.weekday() - _JOURS.index(expression)) % 7)
        fin = debut + datetime.timedelta(days=1)
    elif expression == "la semaine derniere":
        fin = jour - datetime.timedelta(days=jour.weekday())
        debut = fin - datetime.timedelta(days=7)
    else:
        return _periode(expression, jour)
    return debut.timestamp(), fin.timestamp(), expression.replace("derniere", "dernière")


def _precision_restante(s):
    """Une précision non résolue ne doit jamais élargir une ouverture."""
    reste = _DATES.sub(" ", s)
    reste = _RECENT.sub(" ", reste)
    reste = _OUVRIR_R.sub(" ", reste)
    reste = re.sub(r"\b" + _FICHIER + r"\b", " ", reste)
    reste = re.sub(r"\b(?:s'il (?:te|vous) plait|est-ce que|peux-tu|pourrais-tu|pouvez-vous|"
                   r"jarvis|svp|stp|moi|tu|vous|peux|pourrais|pouvez|voudrais|veux|je|"
                   r"mon|ma|mes|le|la|les|un|une|des|de|du|d|l|dernier|derniere|derniers|dernieres)\b", " ", reste)
    return bool(re.search(r"\w", reste))


def images_recentes(s):
    """Les raccourcis ne prouvent ni la création ni l'auteur. Ne jamais ouvrir au hasard."""
    m = re.fullmatch(r"(?:(?:retrouve|montre|cherche|affiche|ouvre)(?:[- ]moi)? (?:mon |ma |la |l'|une |les |mes )?"
                     r"(?:images?|photos?)(?: (?:creees?|ouvertes?|generees?))? (hier|aujourd'hui)|"
                     r"(hier|aujourd'hui)[ ,]+j'ai cree une image[. ,]+tu peux (?:me )?la (?:retrouver|montrer))",s.strip(".?! "))
    if not m:
        return None
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        return refus
    jour = m[1] or m[2]
    debut,fin,_ = _date_recente(jour)
    if debut is None:
        return "Je n'ai pas pu déterminer la période."
    noms = [nom for nom,_,ts in recents() if nom.lower().endswith((".png",".jpg",".jpeg",".bmp",".gif"))
            and ts>=debut and (fin is None or ts<fin)]
    if not noms:
        return f"Aucune image ouverte {jour} dans les fichiers récents de Windows. Elle peut exister ailleurs."
    return f"Images ouvertes {jour} selon Windows : " + ", ".join(noms[:3]) + ". Je ne connais pas leur date de création."


def commande_recents(texte):
    s = _simple(texte)
    if not s or not _RECENT.search(s):
        return None
    if re.search(r"\b(?:telecharge\w*|photo|musique|chanson|video|mail|message|imprim\w*|supprim\w*|efface\w*)\b", s):
        return None
    if re.search(r"\b(?:comment|pourquoi|explique\w*|aide\w*)\b", s):
        return "Dans l'explorateur Windows, ouvre l'accueil et consulte les fichiers récents."
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        return refus
    dates = _DATES.findall(s)
    if len(dates) > 1:
        return "Sur quelle période dois-je chercher ce fichier ?"
    debut, fin, quand = _date_recente(dates[0] if dates else "")
    designation = re.search(r"\b(?:nomme[e]?|appele[e]?|intitule[e]?)\s+(.+)$", s)
    titre = ""
    if designation:
        titre = designation[1].strip(" «»\".!?")
        s = s[:designation.start()]
        if not titre:
            return "Quel est le nom du fichier ?"
    # Le nettoyage vocal peut enlever le marqueur du nom. Seul un titre
    # complet, reconnu dans les résultats, peut alors justifier l'ouverture.
    doute = _OUVRIR_R.search(s) and _precision_restante(s)
    reference = _RECENT.search(s)
    if doute and not titre and reference:
        suite = s[reference.end():].strip(" «»\".!?")
        if suite and not re.search(r"^(?:dans|de|du|sur|avec|sans|pas|ou|et|pour|sous|a)\b", suite) and not _precision_restante(s[:reference.end()]) and not dates:
            titre = suite
            doute = False
    if doute:
        return "Je ne peux pas identifier ce fichier avec certitude. Quel est son nom exact ?"
    tous = recents()
    if titre:
        tous = [x for x in tous if titre in (_simple(x[0]), _simple(os.path.splitext(x[0])[0]))]
    if debut is not None:
        tous = [x for x in tous if x[2] >= debut and (fin is None or x[2] < fin)]
    # Le type et la période sont des contraintes cumulatives, jamais des préférences.
    formats = [nom for nom, (motif, _) in _FORMATS_RECENTS.items() if re.search(motif, s)]
    if len(formats) > 1:
        return "Quel format faut-il chercher parmi " + ", ".join(formats) + " ?"
    extensions = (_FORMATS_RECENTS[formats[0]][1] if formats else
                  _BUREAUTIQUE if re.search(r"\bdocuments?\b", s) else _EXT_DOCS)
    tous = [x for x in tous if x[0].lower().rsplit(".", 1)[-1] in extensions]
    if not tous:
        if titre:
            return "Aucun fichier récent de ce nom ne correspond à la demande."
        if formats:
            periode = f" ouvert {quand}" if quand else " récent"
            return f"Je ne trouve aucun fichier {formats[0]}{periode} dans l'historique de Windows."
        return (f"Je ne trouve aucun fichier ouvert {quand} dans l'historique de Windows." if quand
                else "Je ne trouve aucun fichier récent dans l'historique de Windows.")
    plusieurs = bool(re.search(r"\b(?:mes|les|des)\b.{0,12}\b" + _FICHIER + r" recents\b|\bderniers " + _FICHIER, s)) \
        or not _OUVRIR_R.search(s) or (quand and len(tous) > 1 and not re.search(r"\bdernier|derniere\b", s))
    if not plusieurs and len(tous) > 1 and tous[0][2] == tous[1][2]:
        tous = [x for x in tous if x[2] == tous[0][2]]
        plusieurs = True
    if plusieurs:
        noms = [x[0] for x in tous[:3]]
        debut_ = (f"{quand.capitalize()}, tu as ouvert " if quand else "Tes derniers fichiers : ")
        liste = ", ".join(noms[:-1]) + " et " + noms[-1] if len(noms) > 1 else noms[0]
        return debut_ + liste + (". Lequel veux-tu ? Dis par exemple « ouvre " + noms[0].rsplit(".", 1)[0] + " »."
                                 if len(noms) > 1 else ". Pour l'ouvrir, dis « ouvre mon dernier fichier ».")
    nom, chemin, _ = tous[0]
    try:
        _ouvrir(chemin)
    except OSError as erreur:
        print("Fichier récent :", erreur)
        return f"Je n'arrive pas à ouvrir {nom} : il a peut-être été déplacé ou supprimé."
    return f"J'ouvre {nom}."


# 2.17 : « appelle maman » partait à l'IA. Jarvis ne sait pas passer d'appel : il le dit, et indique le moyen qui existe.
_APPEL = re.compile(r"^(?:jarvis,? )?(?:est-ce que tu peux |tu peux |peux-tu |je veux |je voudrais )?(?:appelle[rz]?|telephone[rz]?(?: a| au| aux)?|"
                    r"passe(?:r)? un (?:appel|coup de fil|coup de telephone) (?:a|au|aux)|fais un appel (?:a|au|aux)|"
                    r"compose le (?:numero|\d))\s+(?!moi\b|-moi\b|toi\b|la tele|la tv|apple|appel tv|le tv|ma tele|la box)"
                    r"(?P<qui>[a-z' -]{2,40}?)(?: (?:sur|avec|depuis) (?:mon |le )?(?:portable|telephone|whatsapp|messenger|skype|teams))?"
                    r"\s*(?:s'il te plait|stp)?\W*$")


def commande_appel(texte):
    s = _simple(texte)
    m = _APPEL.search(s) if s else None
    if not m or re.search(r"\b(?:jarvis|tv|tele|apple|box)\b", m.group("qui")):
        return None
    return ("Je ne peux pas passer d'appel moi-même. Si ton téléphone est relié au PC, dis « ouvre Lien avec le téléphone » "
            "et appelle depuis l'onglet Appels.")


def commande(texte, enfant=False):
    """La phrase à dire, ou None si la demande n'est pas pour ce module."""
    s = _simple(texte)
    if not s:
        return None
    appel = commande_appel(texte)
    if appel:
        return appel
    if len(s.split()) > 14 or re.search(r"[|:+=(){}\[\]<>]", s):
        return None          # 2.17 : une phrase longue ou une note technique n'est pas un réglage demandé à la voix
    # 2.17 : « quelle est la température du processeur » partait à l'IA. Jarvis mesure déjà la température de la puce
    # graphique (jarvis_systeme, même source que le Gestionnaire des tâches ; sur une puce intégrée, c'est en pratique celle
    # du processeur). Windows ne donne pas celle du processeur seul sans droits d'administrateur : Jarvis le dit.
    # Les constats (« mon PC chauffe ») gardent leur réponse habituelle (ce qui fait travailler le PC).
    if re.search(r"\b(?:temperature|degres|combien (?:il )?chauffe|chauffe a combien|a combien chauffe)\b", s) \
            and re.search(r"\b(?:processeur|cpu|pc|ordi\w*|carte graphique|gpu|proc|puce)\b", s) \
            and not re.search(r"\b(?:meteo|dehors|exterieur|piece|salon|chambre|four|frigo|radiateur|chauffage|surveille\w*|"
                              r"previens|alerte\w*)\b", s):
        try:
            import jarvis_systeme
            temp = jarvis_systeme.mesures.get("temp")
        except Exception:
            temp = None
        if temp is not None:
            return (f"La puce graphique est à {temp:.0f} degrés. Quand elle est intégrée au processeur, c'est en pratique sa "
                    "température ; celle du processeur seul, Windows ne me la donne pas sans droits d'administrateur.")
        return ("Windows ne me donne pas cette température sur ce PC : il faut un outil de mesure installé, comme "
                "HWMonitor. Je peux en revanche dire ce qui le fait travailler : demande « qu'est-ce qui ralentit mon PC ».")
    if re.search(r"\b(?:mes|tes|ta|jarvis|ton centre)\b.{0,15}\bnotifications?\b|\bnotifications? de jarvis\b", s):
        return None                                   # le centre de notifications de Jarvis
    if re.search(_DND, s) or re.search(r"\b" + _COUPER + r"\b.{0,15}" + _NOTIF + r"\b", s) \
            or re.search(r"\b" + _REMETTRE + r"\b.{0,15}" + _NOTIF + r"\b", s):
        if re.search(r"\b(?:alarme|reveil|rappel|minuteur)s?\b", s):
            return None
        remettre = bool(re.search(r"\b(?:reactive\w*|remet\w*|rallume\w*|retablis\w*|debloque\w*)\b", s)) or bool(re.search(r"\b(?:active|allume)\w*\b.{0,15}\bnotif", s)) or (
            bool(re.search(r"\b(?:desactive|coupe|arrete|enleve|retire)\w* (?:le |la )?(?:mode )?(?:ne pas deranger|concentration|focus)", s)))
        if enfant:
            return "Demande à un adulte de changer les notifications de l'ordinateur."
        try:
            _ouvrir("ms-settings:notifications")
        except OSError as erreur:
            print("Notifications :", erreur)
            return "Je n'arrive pas à ouvrir les réglages des notifications de Windows."
        if remettre:
            return ("J'ouvre les réglages des notifications de Windows : désactive « Ne pas déranger » en haut de la page "
                    "pour les retrouver.")
        return ("J'ouvre les réglages des notifications de Windows : active « Ne pas déranger » en haut de la page. "
                "Je ne le change pas moi-même, Windows ne le permet pas de façon sûre.")
    if _TEXTE.search(s) and not re.search(r"\b(?:zoom|zoome)\b", s):
        if enfant:
            return "Demande à un adulte de changer la taille du texte de l'ordinateur."
        try:
            _ouvrir("ms-settings:easeofaccess-display")
        except OSError as erreur:
            print("Taille du texte :", erreur)
            return "Je n'arrive pas à ouvrir les réglages d'affichage de Windows."
        plus_petit = bool(re.search(r"\bplus petite?s?\b|\b(?:retreci[st]?|reduis)\b", s))
        # 2.17 : phrase sans verbe à l'impératif (le vouvoiement ne convertissait que « clique » : réponse mi-tu, mi-vous)
        return ("J'ouvre le réglage « Taille du texte » de Windows : le curseur vers "
                + ("la gauche" if plus_petit else "la droite") + ", puis le bouton « Appliquer ». "
                "Pour une seule page, le zoom du navigateur suffit.")
    if _FERMER_INUTILES.search(s):
        conseils = ""
        try:
            import jarvis_sante_pc
            conseils = jarvis_sante_pc.accelerer(ram_seulement=True) or ""
        except Exception as erreur:
            print("Programmes inutilisés :", erreur)
        return ("Je ne ferme pas de programmes au hasard : tu pourrais perdre un travail non enregistré. "
                + (conseils + " " if conseils else "")
                + "Dis-moi lequel fermer, par exemple « ferme Chrome ».").strip()
    if _EFFACER_SANS_NOM.search(s) and not re.search(r"\b(?:notifications?|historique|corbeille|memoire|conversation|souvenirs?|"
                                                      r"rappels?|alarmes?|liste|ecran|texte|ligne|mot)\b", s):
        return ("Quel fichier veux-tu effacer ? Dis-moi son nom ; je te demanderai de confirmer avant de le supprimer.")
    return None
