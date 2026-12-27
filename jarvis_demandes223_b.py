# -*- coding: utf-8 -*-
"""2.23 : petites demandes et suites de demande (n° 116, 126, 135, 154, 169, 183, 265, 281, 305, 306, 328, 360).
Même forme de réponse que jarvis_quotidien.repondre."""
import datetime
import re

from jarvis_courant import plat

_LANGUES = {"anglais": "en", "espagnol": "es", "allemand": "de", "italien": "it", "portugais": "pt", "arabe": "ar", "francais": "fr",
            "neerlandais": "nl", "russe": "ru", "chinois": "zh-CN", "japonais": "ja", "turc": "tr", "polonais": "pl"}
_REGIONS = ("Auvergne-Rhône-Alpes, Bourgogne-Franche-Comté, Bretagne, Centre-Val de Loire, Corse, Grand Est, Hauts-de-France, "
            "Île-de-France, Normandie, Nouvelle-Aquitaine, Occitanie, Pays de la Loire et Provence-Alpes-Côte d'Azur")
_SURNOMS = {"bretons": "Bretagne", "normands": "Normandie", "corses": "Corse", "alsaciens": "Grand Est"}


def _propre(texte):
    t = " ".join(str(texte or "").replace("’", "'").split()).strip(" .!?")
    return re.sub(r"(?i)^(?:(?:hey|ok|dis) )?jarvis\W+", "", t)


def suite(texte, avant=""):
    """Ce qui se rapporte à la demande d'avant, vu avant toutes les commandes."""
    t = _propre(texte)
    s, a = plat(t), plat(avant)
    r = _reponse_table(s)
    if r:
        return r
    if re.fullmatch(r"(?:arrete|arretes|ne|n'ouvre plus|je ne veux plus)\b.*\b(?:ouvr\w*|affich\w*|voir)?\b.*\binvitation\b.*", s):
        import jarvis_accueil_calme
        return ("dire", "C'est noté : je n'ouvre plus l'invitation Discord. Si tu veux la revoir, dis : ouvre l'invitation Discord." if jarvis_accueil_calme.ne_plus_inviter()
                else "Je n'ai pas réussi à le retenir.")
    m = re.fullmatch(r"si je (?:te )?(?:dis|dit) (.+?),? (?:qu'est-ce que tu|que|tu) comprends(?:-tu)?(?: quoi)?", s)
    if m:
        x = re.search(r"(?i)si je (?:te )?(?:dis|dit) (.+?),? (?:qu'est-ce que tu|que|tu) comprends", t)
        return ("dire", f"Je comprends : « {x[1] if x else m[1]} ». Je ne l'ai pas fait : redis-le seul pour que je le fasse.")
    if re.fullmatch(r"annule (?:ce que tu (?:viens de faire|as fait)|ca|ta derniere action|la derniere action)", s) and re.match(
            r"(?:ajoute|rajoute|mets? .* (?:liste|courses)|note|rappelle|reveille|minuteur|mets? un (?:minuteur|rappel|reveil))", a):
        x = re.match(r"(?i)\W*(?:ajoute|rajoute|mets)(?:-moi| moi)? (.+?) (?:à|a|sur|dans) (?:ma |la |notre )?(?:liste|courses)\b", _propre(avant))
        if x:
            return ("phrase", f"enlève {x[1]} de la liste de courses")
        return ("phrase", "supprime ma dernière note" if a.startswith("note") else "annule")
    m = re.fullmatch(r"(?i)(?:non,? )?pas (?:du |de la |de l'|des |de |le |la |les |d')(.+?),? (?:mais )?(du |de la |de l'|des |d')(.+)", t)
    if m and (re.match(r"(?:ajoute|rajoute|mets)\b.*\b(?:liste|courses)\b", a) or re.match(r"et (?:du|de|des)\b", a)):
        return ("phrase", f"enlève {m[1]} de la liste de courses et ajoute {m[2]}{m[3]} à la liste de courses")
    m = re.fullmatch(r"(?:et )?(?:un (?:autre )?)?(?:aussi )?dans ((?:\d+|[a-z-]+)(?: (?:minutes?|heures?|secondes?|quart d'heure))+)(?: aussi)?", s)
    if m and re.search(r"\bminuteur\b", a):
        return ("phrase", f"mets un minuteur de {m[1]}")
    return None


# ---------- réviser les tables de multiplication, sans IA ----------
_tables = {"fin": 0.0, "a": 0, "b": 0, "n": 0, "bon": 0, "seule": 0}
_NOMBRES = {"zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10}
_QUESTIONS = 5


def _question_table(debut=""):
    import random
    import time
    a = _tables["seule"] or random.randint(2, 9)
    b = random.choice([x for x in range(2, 10) if (a, x) != (_tables["a"], _tables["b"])])
    _tables.update(a=a, b=b, n=_tables["n"] + 1, fin=time.time() + 90)
    return ("dire", f"{debut}Combien font {a} fois {b} ?")


def _reponse_table(s):
    import time
    if not _tables["fin"] or time.time() > _tables["fin"]:
        return None
    if re.fullmatch(r"(?:arrete|stop|fini|on arrete|c'est bon|arrete (?:le quiz|les tables|la revision|les questions))", s):
        _tables["fin"] = 0.0
        return ("dire", f"On s'arrête là. Bonnes réponses : {_tables['bon']}.")
    passe = re.fullmatch(r"je (?:ne )?sais pas|aucune idee|je passe|passe", s)
    m = re.fullmatch(r"(?:c'est |ca fait |ca fait |je dirais |euh )?(\d{1,3}|[a-z]+)(?: je crois| non)?", s)
    x = None if passe or not m else int(m[1]) if m[1].isdigit() else _NOMBRES.get(m[1])
    if x is None and not passe:
        return None                                   # une autre demande : elle est faite normalement
    juste = _tables["a"] * _tables["b"]
    dit = "Bravo ! " if x == juste else f"{'Pas tout à fait : ' if not passe else ''}{_tables['a']} fois {_tables['b']}, ça fait {juste}. "
    _tables["bon"] += x == juste
    if _tables["n"] >= _QUESTIONS:
        _tables["fin"] = 0.0
        return ("dire", f"{dit}C'est fini : {_tables['bon']} sur {_QUESTIONS}. Pour recommencer, dis : fais-moi réviser les tables.")
    return _question_table(dit)


def _imprimer():
    import jarvis_pratique
    if not jarvis_pratique._premiere_fenetre():
        return "Je ne vois aucune fenêtre à imprimer. Ouvre d'abord le document."
    if not jarvis_pratique.touches(jarvis_pratique.CTRL, 0x50):
        return "Je n'ai pas pu ouvrir l'impression. Dans le document, fais Contrôle P."
    return "J'ai demandé l'impression : choisis l'imprimante, puis clique sur Imprimer."


def _presse():
    import jarvis_affichage
    return " ".join(jarvis_affichage._presse_papiers().split())


_JOUR_DIT = r"(?:aujourd'hui|demain|apr[eè]s[- ]demain|ce (?:matin|soir|midi)|cet apr[eè]s[- ]midi|(?:le |ce )?(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)|le (?:\d|premier|1er))"
_VERBE_AGENDA = r"(?:(?:tu peux|peux-tu|est-ce que tu peux) (?:me |m')?)?(?:ajoute[rz]?|not(?:e[rz]?)|cr[ée]e[rz]?|inscris|inscrire|enregistre[rz]?|mets|mettre|planifie[rz]?|programme[rz]?)(?:-moi)?"
_DANS_AGENDA = r"(?:dans|à|a|sur) (?:mon |le |notre |ma |l')?(?:agenda|calendrier)"


def _rendez_vous(t):
    """« Ajoute un rendez-vous chez le dentiste mardi à 14 heures », « mets dans mon agenda… » : redit « j'ai… »,
    que le calendrier du foyer sait garder. Sans jour, il le demande au lieu de dire qu'il ne sait pas faire."""
    p = t.replace("’", "'").strip(" .!?")
    if re.search(r"(?i)\b(?:google|outlook|icloud|rappel|rappelle)\b|\bpas\b", p):
        return None
    sorte = r"(?:rendez[- ]vous|rdv|[ée]v[ée]nement|r[ée]union)"
    m = re.fullmatch(rf"(?i){_VERBE_AGENDA} {_DANS_AGENDA}(?: que)? (?:j'ai )?(.+)", p) \
        or re.fullmatch(rf"(?i){_VERBE_AGENDA} (.+?) {_DANS_AGENDA}(?: (.+))?", p) \
        or re.fullmatch(rf"(?i){_VERBE_AGENDA} ((?:une? |le |la |mon |ma )?{sorte}\b.*)", p)
    if not m:
        return None
    quoi = " ".join(x for x in m.groups() if x).strip()
    quoi = re.sub(r"(?i)^(?:une? |le |la |l'|mon |ma )", "", quoi)
    quoi = re.sub(r"(?i)^(?:rdv)\b", "rendez-vous", quoi)
    quoi = re.sub(r"(?i)^[ée]v[ée]nement (?=\S+ .*" + _JOUR_DIT + ")", "", quoi)
    devant = re.match(rf"(?i)({_JOUR_DIT}(?: (?:prochain|matin|soir|apr[eè]s[- ]midi))?(?: (?:à|a) \d[\w :]*?(?:heures?(?: \d+| et quart| et demie| trente)?|h ?\d*)))[ ,]+(.{{3,}})", quoi)
    if devant:                                   # « mets dans mon agenda mardi à 14 heures dentiste »
        quoi = f"{devant[2]} {devant[1]}"
    if not re.search(rf"(?i)\S+ .*?\b{_JOUR_DIT}|\S+ {_JOUR_DIT}", quoi):
        quoi = re.sub(rf"(?i) ?{_DANS_AGENDA}$|(?: au| à l')(?: agenda| calendrier)$", "", quoi).strip()
        nom = quoi if 3 <= len(quoi) <= 50 and not re.fullmatch(rf"(?i){sorte}", quoi) else "dentiste"
        return ("dire", f"Quel jour, et à quelle heure ? Dis par exemple : j'ai {nom} mardi à 14 heures.")
    if not re.search(r"(?i)\d|\b(?:midi|minuit|heures?|toute la journ[ée]e)\b", re.sub(r"(?i)\ble \d+\b", " ", quoi)) \
            and not re.search(r"(?i)\b(?:une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze) heures?\b", quoi):
        sujet = re.sub(rf"(?i)^{sorte} (?={_JOUR_DIT})", "dentiste ", quoi)
        return ("dire", f"À quelle heure ? Dis par exemple : j'ai {sujet[:60]} à 14 heures.")
    return ("phrase", "j'ai " + quoi)


def _video_devant():
    """Vrai si la première fenêtre de navigateur montre un site de vidéo : « en plein écran » parle alors de la vidéo."""
    try:
        import jarvis_fenetres
        import jarvis_web
        for _, titre, programme in jarvis_fenetres.fenetres():
            if str(programme or "").lower().removesuffix(".exe") in jarvis_web.NAVIGATEURS:
                return bool(re.search(r"(?i)youtube|netflix|prime video|disney|twitch|dailymotion|arte|france\.?tv|tf1|m6|molotov|vimeo", titre or ""))
    except Exception as erreur:
        print("Plein écran :", type(erreur).__name__, erreur)
    return False


_PAGES_REGLAGES = {"accueil": "Accueil", "assistants": "Assistants", "assistants ia": "Assistants", "assistant ia": "Assistants", "memoire": "Mémoire", "voix et son": "Son", "voix": "Son", "son": "Son", "son et voix": "Son",
                   "conversation": "Conversation vocale", "conversation vocale": "Conversation vocale", "apparence": "Apparence", "reacteur": "Apparence", "personnes": "Profils", "profils": "Profils", "vie privee": "Rapports",
                   "rapports": "Rapports", "historique": "Historique", "comptes": "Comptes", "comptes et maison": "Comptes", "mon pc": "Système", "systeme": "Système", "alertes": "Alertes", "alertes et automatismes": "Alertes", "sante": "Santé", "assistance": "Assistance",
                   "aide": "Aide", "d'aide": "Aide", "soutenir jarvis": "Soutenir Jarvis", "soutien": "Soutenir Jarvis", "a propos": "À propos"}
_NOMS_PAGES = {"Son": "Voix et son", "Assistants": "Assistants IA", "Profils": "Personnes", "Système": "Mon PC"}


def _ouvrir_page(page, restreint):
    """Ouvre cette page des réglages de Jarvis (les pages Rapports et Système sont fermées aux enfants et aux invités)."""
    if page == "Soutenir Jarvis":
        return None                              # elle a déjà sa réponse (jarvis_soutien)
    if restreint and page in ("Rapports", "Système", "Historique", "Comptes"):
        return ("dire", "Cette page est réservée aux adultes de la maison.")
    import jarvis_demandes
    if jarvis_demandes._ouvrir_reglages(page):
        return ("dire", f"J'ouvre la page « {_NOMS_PAGES.get(page, page)} » de mes réglages.")
    return ("dire", "Je n'ai pas réussi à ouvrir mes réglages. Réessaie dans un instant.")

def _reglages_devant():
    """Vrai si la fenêtre des réglages de Jarvis est la plus haute (hors réacteur)."""
    try:
        import jarvis_fenetres
        import ctypes
        premiers = []

        def voir(h, _):
            if ctypes.windll.user32.IsWindowVisible(h) and not ctypes.windll.user32.IsIconic(h):
                titre = jarvis_fenetres._texte(h)
                if titre and titre not in ("Program Manager", "Jarvis"):
                    premiers.append(titre)
            return True
        jarvis_fenetres.user32.EnumWindows(jarvis_fenetres._ENUM(voir), None)
        return bool(premiers) and premiers[0].startswith("Jarvis - Réglages")
    except Exception as erreur:
        print("Réglages devant :", type(erreur).__name__, erreur)
        return False


def _recette_en_cours():
    try:
        import jarvis_donnees
        import jarvis_extras
        return bool(jarvis_donnees.lire_json(jarvis_extras.FICHIER_RECETTE, signaler=False))
    except Exception:
        return False


def _quiz_en_cours():
    try:
        import jarvis_foyer
        return bool(jarvis_foyer.quiz_actif())
    except Exception:
        return False


def _gel(quand, seulement=True):
    """« Est-ce qu'il va geler cette nuit ? » : la plus basse température prévue jusqu'à 9 heures (ou demain toute la journée)."""
    import jarvis_commandes as c
    try:
        nom, lat, lon = c._lieu(None)
        h = c._json(f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m&timezone=auto&forecast_days=3")["hourly"]
    except Exception as erreur:
        print("Gel :", type(erreur).__name__)
        return "Je n'arrive pas à joindre le service météo pour le moment. Réessaie dans un instant."
    now = datetime.datetime.now().replace(minute=0, second=0, microsecond=0)
    minuit = now.replace(hour=0)
    if quand.startswith("demain"):
        debut, fin, dit = minuit + datetime.timedelta(days=1), minuit + datetime.timedelta(days=1, hours=11 if "matin" in quand else 23), quand
    elif now.hour < 9:
        debut, fin, dit = now, now.replace(hour=9), "cette nuit"
    else:
        debut, fin, dit = max(now, now.replace(hour=20)), minuit + datetime.timedelta(days=1, hours=9), "cette nuit"
    valeurs = [(v, datetime.datetime.fromisoformat(x)) for x, v in zip(h["time"], h["temperature_2m"]) if v is not None and debut <= datetime.datetime.fromisoformat(x) <= fin]
    if not valeurs:
        return "Je n'ai pas de prévision pour ce moment-là."
    v, heure = min(valeurs)
    n = round(v)
    degres = f"{'moins ' if n < 0 else ''}{abs(n)} degré{'s' if abs(n) > 1 else ''}"
    if not seulement:                                  # « quelle température il fera cette nuit »
        gel = " Il devrait geler." if v <= 0 else " Un peu de gel au sol est possible." if v <= 3 else ""
        return f"{quand[:1].upper() + quand[1:]} à {nom}, il fera {degres} au plus bas, vers {heure.hour} heure{'s' if heure.hour > 1 else ''}.{gel}"
    avis = "Oui, il devrait geler" if v <= 0 else "Il pourrait y avoir un peu de gel au sol" if v <= 3 else "Non, pas de gel prévu"
    return f"{avis} {dit} à {nom} : {degres} au plus bas, vers {heure.hour} heure{'s' if heure.hour > 1 else ''}."


def _ia_muette(nom, restreint):
    """« Gemini ne répond pas » : branchée ou non, avec la raison connue. None : la réponse habituelle."""
    if nom == "claude":
        return None
    import jarvis_assistants
    beau = {"chatgpt": "ChatGPT"}.get(nom, nom.capitalize())
    comptes = jarvis_assistants.charger().get("comptes") or []
    if not any(nom in plat(jarvis_assistants.nom_affiche(c)) for c in comptes):
        return f"{beau} n'est pas branché sur ce PC, c'est pour ça qu'il ne répond pas." + ("" if restreint else " Dis « branche une IA gratuite » et je te guide.")
    raison = jarvis_assistants.pourquoi_indisponible()
    return f"{beau} est branché. " + (raison if raison else "Je ne vois pas de panne de mon côté : dis « réessaie tes assistants », puis repose ta question.")


def _page_du_reglage(quoi):
    """La page de mes réglages où se trouve ce réglage, ou None."""
    try:
        import jarvis_recherche_reglages, jarvis_reglages_ui
        trouves = jarvis_recherche_reglages.chercher(quoi, list(jarvis_reglages_ui.index_des_reglages(())))
        return next((page for _texte, page in trouves if page != "Aide"), None)
    except Exception as erreur:
        print("Où est ce réglage :", type(erreur).__name__, erreur)
        return None


def repondre(texte, avant="", invite=False, enfant=False):
    t = _propre(texte)
    s = plat(t)
    if not s or len(s) > 200:
        return None

    # --- politesse
    if re.fullmatch(r"(?:joyeux |bon |bonne )anniversaire(?: a toi)?", s):
        return ("dire", "Merci, c'est gentil ! Si c'est pour quelqu'un d'autre, souhaite-le-lui de ma part.")
    if re.fullmatch(r"de rien|(?:il n'y a |y a )?pas de quoi|je t'en prie", s):
        return ("dire", "À ton service.")

    # --- traduire ce qui est copié (n° 265)
    m = re.fullmatch(r"(?:tradui[st]|traduire)(?:-moi)? (?:le |mon |ce )?texte (?:que j'ai )?(copie|selectionne|surligne)(?: en ([a-z]+))?", s)
    if m:
        langue = m[2] or "francais"
        if langue not in _LANGUES:
            return None
        copie = _presse()
        if m[1] != "copie":
            return ("dire", "Copie d'abord le texte : sélectionne-le, puis appuie sur Contrôle C. Dis ensuite : traduis le texte copié en " + langue.replace("francais", "français") + ".")
        if not copie:
            return ("dire", "Rien n'est copié. Sélectionne le texte, appuie sur Contrôle C, puis redemande-le-moi.")
        import urllib.parse
        return ("ouvrir", f"https://translate.google.com/?sl=auto&tl={_LANGUES[langue]}&op=translate&text=" + urllib.parse.quote(copie[:1500]),
                "J'ouvre Google Traduction avec le texte copié" + (" (seulement le début : il est long)." if len(copie) > 1500 else "."))

    # --- une chose dite : la retenir ? (n° 154)
    m = re.fullmatch(r"(?i)((?:mon|ma|mes) [\w'-]+(?: [\w'-]+)?) (s'appellent|s'appelle) (.+?)(?: maintenant)?", t)
    if m and not invite and len(m[3].split()) <= 4 and m[3].lower() not in ("comment", "reviens"):
        return ("proposer", f"retiens que {m[1].lower()} {m[2]} {m[3]}", f"Je retiens que {re.sub(r'^m', 't', m[1].lower())} {m[2]} {m[3]} ?")

    # --- réacteur (n° 281), thème inconnu (n° 360)
    if re.fullmatch(r"cache (?:le |ton )?reacteur", s):
        return ("phrase", "cache-toi")
    if re.fullmatch(r"(?:montre|reaffiche|affiche|remontre) (?:le |ton )?reacteur", s):
        return ("phrase", "montre-toi")
    if re.fullmatch(r"(?:remets|replace) (?:le |ton )?reacteur a sa place|remets-toi a ta place|retourne a ta place", s):
        return ("phrase", "mets-toi en haut à droite")
    m = re.fullmatch(r"(?:mets|remets|prends|passe (?:a|au|sur))(?:-moi)? (?:le |mon |ton )theme (.+)", s)
    if m:
        import jarvis_extras
        if not jarvis_extras._nom_perso_dans(s) and not re.search(r"\b(?:vice city|iron man|ocean|foret|aurore|galaxie|graphite|bleu|rouge|vert|violet|orange|sombre|clair|windows|enfant)\b", s):
            return ("dire", f"Je n'ai pas de thème « {re.search(r'(?i)th[èe]me (.+)', t)[1]} ». J'ai Vice City, Iron Man, Océan, Forêt, Aurore, Galaxie et Graphite. "
                            "Tu peux aussi en créer un dans mes réglages, rubrique Apparence.")

    # --- notes, réveils, compte à rebours, calculs
    m = re.fullmatch(r"(?i)(supprime|efface|enlève|enleve) (?:une des (?:deux|trois|\d) notes|une note|l'une des (?:deux )?notes) (?:sur|qui parle de|à propos de) (.+)", t)
    if m:
        return ("phrase", f"supprime la note sur {m[2]}")
    if re.fullmatch(r"(?:quels sont|quelles sont|c'est quoi|dis-moi|montre-moi|affiche|liste) (?:tous |toutes )?mes (?:reveils|alarmes)|(?:mon |le )?(?:reveil|alarme) (?:est|sonne|est mise?|est regle[e]?) (?:a|pour) quelle heure|(?:a|pour) quelle heure (?:est|sonne|j'ai mis|est mise?|est regle[e]?)(?: mon| le| mon prochain)? ?(?:reveil|alarme|le reveil|mon reveil)|(?:est-ce que )?(?:j'ai|ai-je|il y a) un(?:e)? (?:reveil|alarme)(?: de (?:mis|prevu|regle)e?| demain| demain matin| pour demain)?|quand sonne mon reveil", s):
        return ("phrase", "quelles sont mes alarmes")
    if re.fullmatch(r"ou en est (?:mon |le )?minuteur|(?:mon |le )?minuteur en est ou", s):
        return ("phrase", "combien il reste")
    m = re.fullmatch(r"(?:lance |fais |mets )?(?:un )?compte a rebours jusqu'a (minuit|midi)", s)
    if m:
        n = datetime.datetime.now()
        fin = n.replace(hour=12 if m[1] == "midi" else 0, minute=0, second=0, microsecond=0)
        fin += datetime.timedelta(days=1) if fin <= n else datetime.timedelta()
        minutes = max(1, round((fin - n).total_seconds() / 60))
        h, r = divmod(minutes, 60)
        duree = " ".join(x for x in (f"{h} heure{'s' if h > 1 else ''}" if h else "", f"{r} minute{'s' if r > 1 else ''}" if r else "") if x)
        return ("phrase", f"mets un minuteur de {duree}")
    m = re.fullmatch(r"divise (\d+(?:[.,]\d+)?) ?(grammes?|g|kilos?|kg|litres?|l|centilitres?|cl|millilitres?|ml|euros?|metres?|minutes?)? ?(?:par|en) (\d+)(?: parts?)?", s)
    if m and int(m[3]):
        x = float(m[1].replace(",", ".")) / int(m[3])
        dit = f"{x:.0f}" if abs(x - round(x)) < 0.005 else f"{x:.2f}".rstrip("0").replace(".", ",")
        return ("dire", f"Ça fait {dit} {m[2] or ''}".rstrip() + ".")
    m = re.fullmatch(r"(?:combien (?:font|fait) )?(\d+|une?|deux|trois|quatre|cinq|six) (?:cuilleres?|cuilleree?s?|c\.?) a (soupe|cafe|the) (?:en|ca fait combien de) (millilitres?|ml|centilitres?|cl|grammes?)", s)
    if m:
        n = int(m[1]) if m[1].isdigit() else {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}[m[1]]
        ml = n * (15 if m[2] == "soupe" else 5)
        if m[3].startswith("g"):
            return ("dire", f"Ça dépend de l'ingrédient. Pour de l'eau, {ml} grammes environ.")
        return ("dire", f"Ça fait {ml} millilitres." if m[3].startswith("m") else f"Ça fait {ml / 10:g} centilitres.".replace(".", ",", 1) if ml % 10 else f"Ça fait {ml // 10} centilitres.")

    # --- France
    if re.fullmatch(r"(?:quelles sont |donne-moi |cite(?:-moi)? |dis-moi )?(?:toutes )?les regions (?:de france|francaises)", s):
        return ("dire", f"Il y a 13 régions en métropole : {_REGIONS}. Et 5 outre-mer : Guadeloupe, Martinique, Guyane, La Réunion et Mayotte.")
    m = re.fullmatch(r"(?:quels sont |donne-moi |cite(?:-moi)? |dis-moi )?(?:tous )?les departements (?:de |d'|de la |du |en )?(?:la |le |region )?(.+)", s)
    if m:
        import jarvis_eventail
        voulue = plat(_SURNOMS.get(m[1], m[1]))
        deps = [d[1] for d in jarvis_eventail._liste_departements() if plat(d[2]).replace("-", " ") == voulue.replace("-", " ")]
        if deps:
            return ("dire", (", ".join(deps[:-1]) + " et " + deps[-1] if len(deps) > 1 else deps[0]) + ".")

    # --- vu dans la fenêtre virtuelle le 26/12
    if re.fullmatch(r"(?:restaure|recupere|retrouve|remets|annule la suppression d[eu])(?:-moi)? (?:le |la |les |mon |ma |mes |un )?(?:fichier|dossier|document|photo|image)s?(?: .*)?(?:supprime(?:e|r|s|es)?|efface(?:e|r|s|es)?|jete(?:e|r|s|es)?|a la corbeille|de la corbeille)", s):
        if enfant or invite:
            return ("dire", "Demande à un adulte : ce fichier est peut-être encore dans la corbeille.")
        return ("dire", "Il est peut-être encore dans la corbeille. Dis « ouvre la corbeille », puis fais un clic droit sur le fichier et choisis « Restaurer ».")
    if re.fullmatch(r"(?:arrete|quitte|stoppe?|termine|fin du?) (?:le |ce |du )?(?:quiz|questionnaire)|fin du quiz", s) and not _quiz_en_cours():
        return ("dire", "Aucun quiz n'est en cours.")
    if re.fullmatch(r"(?:(?:quelles sont|c'est quoi|lis|dis|donne|montre|affiche|rappelle)(?:-moi)? (?:toutes )?(?:mes|les) taches(?: (?:du jour|a faire|en attente))?|(?:est-ce que )?(?:j'ai|ai-je) (?:des |encore des )?taches(?: a faire)?|qu'est-ce que j'ai comme taches|qu'est-ce qu'il me reste a faire)", s):
        return ("phrase", "lis ma liste de tâches")
    if re.fullmatch(r"(?:efface|supprime|enleve|vide|annule)(?:-moi)? (?:toutes )?(?:mes|les) taches", s):
        return ("phrase", "vide ma liste de tâches")
    if re.fullmatch(r"(?:mets|passe|met)(?:[- ](?:la|le|moi))? en (?:plein|grand) ecran|plein ecran", s) and _video_devant():
        return ("phrase", "mets la vidéo en plein écran")
    m = re.match(r"(?i)laisse[rz]? un (?:petit )?(?:message|mot) (?:à|a|pour) (?P<q>[A-Za-zÀ-ÿ-]{2,20})\b", t)
    if m and not invite and m["q"].lower() not in ("la", "le", "les", "ma", "mon", "mes", "tout", "toute", "tous"):
        import jarvis_foyer
        if jarvis_foyer._qui(m["q"]) is None:
            nom = m["q"][:1].upper() + m["q"][1:]
            return ("dire", f"Je n'ai pas de profil pour {nom}. Dis « crée un profil pour {nom} », et je lui dirai tes messages quand je l'entendrai.")
    m = re.fullmatch(r"(?:ouvre|affiche|montre|va dans|va sur|va a)(?:-moi)? (?:la |ta |l'|ton )?(?:page|rubrique|partie|section|onglet)(?: de| des| du| d')? ?(?P<x>.{2,40}?)(?P<r> (?:de tes|des|dans tes|dans les|de jarvis dans les|de mes) (?:reglages?|parametres?))?", s)
    if m and (m["r"] or m["x"] in _PAGES_REGLAGES) and not re.search(r"\bwindows\b", s):
        page = _PAGES_REGLAGES.get(m["x"]) or _page_du_reglage(m["x"])
        return _ouvrir_page(page, enfant or invite) if page else ("dire", "Je ne connais pas cette page de mes réglages. Dis « ouvre les réglages » pour les voir toutes.")
    m = re.fullmatch(r"(?:clique|appuie|choisis|selectionne)(?:r)? (?:sur )?(?:le bouton |l'onglet |la rubrique |la page )?(?P<x>.{2,40})", s)
    if m and _reglages_devant():
        if m["x"] in _PAGES_REGLAGES:
            return _ouvrir_page(_PAGES_REGLAGES[m["x"]], enfant or invite)
        return ("dire", "Je ne clique pas dans mes propres réglages. Dis-moi plutôt ce que tu veux changer, par exemple : parle plus vite, change de voix, ou ouvre la page apparence.")
    m = re.fullmatch(r"(?i)(?:(?:apprends|retiens|note|sache) (?:que )?)?quand je (?:te )?dis[ ,:]+[«\"]?(?P<a>.{3,60}?)[»\"]?,? (?:ça|ca|cela|c'est pour|je)(?: veut| veux)? (?:dire|signifie) (?P<b>.{4,80})", t)
    if m and not enfant and not invite and len(m["a"].split()) >= 2:
        import jarvis_apprentissage
        return ("dire", jarvis_apprentissage.retenir(m["a"].strip(" ,"), m["b"].strip(" .!?«»\"")))
    if re.fullmatch(r"(?:quelle est|c'est quoi) (?:ta|la) couleur(?: actuelle| en ce moment)?(?: (?:du|de ton) reacteur)?|(?:tu es|t'es|il est) de quelle couleur(?: (?:ton|le) reacteur)?|"
                    r"de quelle couleur (?:es[- ]tu|est (?:ton|le) reacteur)|quel est ton theme(?: actuel)?", s):
        import jarvis_extras
        nom = jarvis_extras.theme_actuel()
        return ("dire", f"Mon réacteur est aux couleurs {nom.title() if nom in ('vice city', 'iron man') else nom}." if nom not in ("bleu", "vert", "rouge", "violet", "orange", "rose")
                else f"Mon réacteur est {nom}." + " Dis « change ta couleur en vert » pour en changer.")
    agenda = _rendez_vous(t)
    if agenda:
        return agenda
    if re.fullmatch(r"(?:quelle|il fera quelle|quelle est la|c'est quoi la)?(?: sera la)? ?temperature(?: minimale| la plus basse| mini)?(?: (?:il |va-t-il |fera-t-il |il va )?(?:fera|faire|fait|y aura|prevue))? (?:cette nuit|pour cette nuit|la nuit prochaine)|(?:il |ca )(?:fera|va faire) (?:combien|quelle temperature) cette nuit|combien (?:il |va-t-il |fera-t-il )?(?:fera|faire|il va faire)? ?cette nuit|(?:est-ce qu'il |il |ca )?(?:va|va-t-il|fera)(?: faire)? froid cette nuit|quel temps (?:il )?(?:fera|va faire)(?:-t-il)? cette nuit", s):
        return ("dire", _gel("cette nuit", seulement=False))
    m = re.fullmatch(r"(?:est-ce qu'il |est-ce que ca |il |ca )?(?:va |risque de |va-t-il |risque-t-il de )?(?:geler?|gelera|gele|gelera-t-il|gele-t-il|faire moins de zero)(?: (cette nuit|ce soir|demain|demain matin|dehors))?", s) \
        or re.fullmatch(r"(?:y aura-t-il|est-ce qu'il y aura|il y aura|y a-t-il) (?:du |de la )?(?:gel|gelee|verglas)(?: (cette nuit|ce soir|demain|demain matin))?", s)
    if m:
        return ("dire", _gel(m[1] or "cette nuit"))
    if re.fullmatch(r"(?:active|mets|ajoute|cree|desactive|enleve|arrete|coupe|supprime)(?:-moi)? (?:une |l'|les |des |mes )?alertes? (?:pour la |pour |de |en cas de )?pluie|(?:previens|avertis|alerte)(?:-moi)? (?:quand|si|s'|des qu')(?: ?il)? ?(?:va pleuvoir|pleut|pleuvra|y a de la pluie)|(?:ne me previens plus|arrete de me prevenir) (?:quand il (?:pleut|va pleuvoir)|pour la pluie)", s):
        return ("dire", "Je ne sais pas prévenir pour une simple pluie. Je peux annoncer les vigilances orange et rouges de Météo-France : dis « préviens-moi des alertes météo ». Pour la pluie du jour, demande : est-ce qu'il va pleuvoir ?")
    m = re.fullmatch(r"(?i)(?:marque|note|mets|coche)(?:-moi)? (?:la t[âa]che )?(.{3,60}?) (?:comme |en )?(?:fait|faite|termin[ée]e?|fini|finie|r[ée]gl[ée]e?)|(?:j'ai (?:fini|termin[ée]|fait)) (?:la t[âa]che )(.{3,60})", t)
    if m and not (enfant or invite):
        return ("phrase", f"enlève {(m[1] or m[2]).strip()} de ma liste de tâches")
    if re.fullmatch(r"(?:verifie|controle|regarde|liste|montre)(?:-moi)? (?:mes |les |tous mes )?(?:peripheriques|appareils branches)(?: alors)?(?: s'il te plait)?|(?:est-ce que )?(?:tu peux |peux-tu )?(?:me )?verifier (?:alors )?(?:tous )?mes peripheriques(?: s'il te plait)?", s):
        return ("phrase", "quels périphériques sont branchés")
    if re.fullmatch(r"(?:etape (?:suivante|precedente|d'apres|d'avant)|(?:l'|passe a l')?etape (?:suivante|d'apres)|(?:arrete|quitte|ferme|stoppe?) (?:la |cette )?recette|suite de la recette)", s) and not _recette_en_cours():
        return ("dire", "Aucune recette n'est en cours. Demande-moi une recette, et je te la lirai étape par étape." if not enfant else "Aucune recette n'est en cours.")
    if (enfant or invite) and re.fullmatch(r"(?:ouvre|affiche|montre|lance|va dans)(?:-moi)? (?:(?:les |la page des |le menu )?(?:reglages?|parametres?|options)(?: (?:du |de |de l'|de la |de mon )?(?:systeme|windows|pc|ordinateur|ordi))|(?:le )?panneau de configuration)", s):
        return ("dire", "Les paramètres de Windows, c'est réservé aux adultes de la maison. Je n'ai rien ouvert.")
    if re.fullmatch(r"(?:ouvre|affiche|montre|va dans|va sur)(?:-moi)? (?:(?:la |ta )?page (?:des |de tes |de mes |de |du )?|(?:tes |les |mes ))(?:rapports?|systeme)(?: de jarvis| de tes reglages| des reglages)?", s):
        if enfant or invite:
            return ("dire", "Cette page est réservée aux adultes de la maison.")
        import jarvis_demandes
        page = "Système" if "systeme" in s else "Rapports"
        if jarvis_demandes._ouvrir_reglages(page):
            return ("dire", f"J'ouvre la page « {page} » de mes réglages.")
    if re.fullmatch(r"(?:(?:quelle est |c'est quoi |dis-moi )?(?:la )?difference entre |difference )(?:(?:un |le )?(?:kilo|kilogramme|kg)s? et (?:une |la )?livres?|(?:une |la )?livres? et (?:un |le )?(?:kilo|kilogramme|kg)s?)|combien (?:pese|fait|vaut) une livre", s):
        return ("dire", "En France, une livre pèse 500 grammes : la moitié d'un kilo. La livre anglaise, elle, pèse environ 454 grammes.")
    if re.fullmatch(r"(?:arrete|coupe|stoppe?|eteins|ferme|enleve)(?:-moi)? (?:la |ma |cette )?radio", s):
        return ("phrase", "arrête la musique")
    if re.fullmatch(r"(?:ouvre|affiche|montre|lance|donne|va sur)(?:-moi)? (?:le |un |mon |les )?programmes? (?:de (?:la )?)?(?:tele|tv|television)(?: de ce soir| du soir| d'aujourd'hui)?|(?:qu'est-ce qu'il y a|il y a quoi|y a quoi|qu'est-ce qui passe|que passe-t-il) (?:a|sur) (?:la )?(?:tele|tv|television)(?: ce soir| maintenant| aujourd'hui)?", s):
        return ("ouvrir", "https://www.programme-tv.net", "J'ouvre le programme de la télé.")
    m = re.fullmatch(r"(?:commande|commander|achete|fais(?:-moi)? une commande|passe(?:-moi)? (?:une )?commande|je (?:veux|voudrais) commander)(?:-moi| moi)?(?: .{2,60}?)? (?:sur|chez|avec|via) (uber ?eats?|deliveroo|just ?eat)", s)
    if m:
        nom = "Uber Eats" if m[1].startswith("uber") else "Just Eat" if m[1].startswith("just") else "Deliveroo"
        return ("proposer", f"ouvre {nom}", f"Je ne peux pas relier ton compte {nom} ni commander à ta place. Par contre, je peux t'ouvrir le site : tu veux ? Dis oui.")
    if re.fullmatch(r"(?:ouvre|montre|affiche|lis)(?:-moi)? (?:mes |les )?(?:messages?|messagerie)", s) and not (enfant or invite):
        return ("dire", "Lesquels ? Dis « lis mes mails », ou « ouvre Discord », « ouvre WhatsApp », « ouvre Messenger ».")
    if re.fullmatch(r"(?:montre|affiche|fais voir|fais-moi voir|ouvre|je veux voir|dis)(?:-moi)? (?:tout )?ce qui (?:partirait|part|va partir|serait envoye|est envoye)(?: (?:a|vers|chez) (?:ton createur|tonynio|ton developpeur))?(?: maintenant)?|voir ce qui partirait", s):
        if enfant or invite:
            return ("dire", "Dans ce mode, ce que tu dis ne part jamais dans un rapport.")
        import jarvis_rapports_ui
        jarvis_rapports_ui.ouvrir_apercu()
        return ("dire", "Je t'affiche ce qui partirait maintenant vers mon créateur. Rien n'est envoyé par cette fenêtre.")
    if re.fullmatch(r"(?:refuse|refuser|rejette|decline)(?:-moi)? (?:tous )?(?:les |ces |leurs )?cookies?(?: (?:de la page|du site|sur ce site))?|(?:clique sur )?(?:tout refuser|refuse tout)", s):
        import jarvis_web
        return ("dire", jarvis_web.refuser_cookies())
    m = re.fullmatch(r"(?:dis-moi )?ou (?:est|sont|se trouve(?:nt)?|je trouve|trouver|il est) (?:le |les |la |ton |tes )?(?:reglages?|parametres?|options?) (?:pour |de |du |des |sur |d'|qui )?(?:la |le |les |l'|ta |ton |tes )?(.{3,50})", s) \
        or re.fullmatch(r"(?:dis-moi )?ou (?:est-ce qu'on |est-ce que je |on |je )(?:peux |peut )?(?:regler?|changer?|modifier?|choisir|choisis) (?:la |le |les |l'|ta |ton |tes )?(.{3,50})", s)
    if m and not (enfant or invite) and not re.search(r"\b(?:windows|pc|ordinateur|ordi|telephone|chrome|firefox|voiture|tele)\b", s):
        page = _page_du_reglage(m[1])
        if page:
            import jarvis_demandes
            if jarvis_demandes._ouvrir_reglages(page):
                return ("dire", f"C'est dans mes réglages, page « {page} ». Je te l'ouvre.")

    # --- imprimer : une seule réponse (n° 181) ; Jarvis ouvre la fenêtre d'impression, la personne valide
    if re.fullmatch(r"(?:imprime|imprimer)(?:-moi)?(?: (?:ca|cela|(?:ce|le|mon|cette|la|ma) (?:document|page|fichier|feuille|texte|photo|image|page web)(?: web)?))?", s):
        if enfant or invite:
            return ("dire", "L'impression, c'est avec la personne qui gère ce PC.")
        return ("demander", _imprimer, "J'ouvre l'impression de la fenêtre devant ? Tu choisiras l'imprimante, puis tu cliqueras sur Imprimer.")

    # --- vraies demandes encore renvoyées à une IA (n° 19, 22)
    m = re.fullmatch(r"(?:interroge|fais|faites)(?:-moi| moi)?(?: reviser)? (?:sur )?(?:les |mes )?tables?(?: de multiplications?)?|je (?:veux|voudrais) (?:reviser|apprendre) (?:les |mes )?tables(?: de multiplications?)?"
                     r"|(?:quiz|jeu) (?:de |sur les )(?:calcul|tables?)(?: de multiplications?)?|(?:interroge-moi|fais-moi reviser) (?:sur )?la table (?:de |des |du )(\d|[a-z]+)", s)
    if m:
        seule = m[1] and (int(m[1]) if m[1].isdigit() else _NOMBRES.get(m[1], 0))
        _tables.update(n=0, bon=0, a=0, b=0, seule=seule if seule and 2 <= seule <= 9 else 0)
        return _question_table(f"C'est parti pour {_QUESTIONS} questions. ")
    if re.fullmatch(r"(?:quelle est |donne(?:-moi)? |dis-moi |c'est quoi |quel temps (?:fera-t-il|va-t-il faire|il va faire|fait-il) )?(?:la )?(?:meteo )?(?:pour |de |sur )?la semaine prochaine", s) and re.search(r"meteo|temps", s):
        return ("phrase", "météo de la semaine")
    m = re.fullmatch(r"(?i)(cr[ée]e[rsz]?(?:-moi)?|fais(?:-moi)?) un document texte (.+)", t)
    if m:
        return ("phrase", f"{m[1]} un fichier texte {m[2]}")
    if re.fullmatch(r"(?:reprends|remets|retrouve|garde) ta couleur (?:normale|d'avant|habituelle|de base)", s):
        return ("phrase", "remets ta couleur d'origine")
    if re.fullmatch(r"(?:remets|remettre) (?:la )?taille (?:normale )?(?:du |des )?(?:texte|textes|ecritures?|lettres)(?: (?:normale|de windows|comme avant))*|(?:remets|remettre) (?:le texte|les lettres) (?:en |a la )?taille normale(?: de windows)?", s):
        return ("phrase", "remets le texte de windows à la taille normale")
    if re.fullmatch(r"(?:fais|donne|lis)(?:-moi)? (?:le |un |mon )?(?:resume|point|bilan) du matin", s):
        return ("phrase", "fais mon point du jour")
    m = re.fullmatch(r"(?:mets|met|passe)(?:-moi| moi)? la (\d{1,3}|une|deux|trois|quatre|cinq|six|sept|huit|neuf) (?:sur|a) (?:la |ma )?(?:tele|television|tv)", s)
    if m:
        return ("phrase", f"mets la chaîne {m[1] if m[1].isdigit() else _NOMBRES[m[1]]}")
    if re.fullmatch(r"(?:tu utilises|t'utilises|tu tournes (?:sur|avec)|tu marches avec) (?:quoi|quel) comme (?:modele|ia|intelligence artificielle)(?: d'ia)?|(?:tu utilises|t'utilises|utilises-tu) (?:quel modele|quelle ia)|quel(?:le)? (?:modele|ia) (?:tu utilises|utilises-tu)", s):
        return ("phrase", "quel modèle d'ia utilises-tu")
    if re.fullmatch(r"(?:(?:montre|verifie|affiche|ouvre|liste|voir|quels sont)(?:-moi)? )(?:alors )?(?:mes |les )(?:peripheriques|appareils (?:branches|connectes) (?:au|a mon|sur le|sur mon) pc)", s) and not enfant and not invite:
        return ("phrase", "quels sont les périphériques branchés")
    if re.fullmatch(r"(?:active|desactive|enleve|coupe|arrete|allume|eteins|mets|lance|ouvre|retire|connecte|deconnecte) (?:le |mon |un |moi le )?vpn(?: (?:sur|d'|de|du|dans) (?:mon |le |ce )?(?:opera ?(?:gx)?|chrome|edge|firefox|brave|windows|navigateur|pc|ordinateur|telephone))?|non enleve le vpn", s) and not enfant and not invite:
        return ("ouvrir", "ms-settings:network-vpn", "Je ne pilote pas les VPN. J'ouvre la page VPN de Windows ; pour celui d'un navigateur ou d'un logiciel, c'est dans ses propres réglages.")
    if re.fullmatch(r"(?:mets|met)(?:-le|-la| le| la) en veille", s):
        return ("dire", "Le PC ou l'écran ? Dis : mets le PC en veille, ou : éteins l'écran.")
    m = re.fullmatch(r"(?:montre|affiche)(?:-moi| moi)? (la terre|la lune|le soleil|mars|jupiter|saturne|venus|neptune|uranus|la voie lactee)", s)
    if m:
        return ("phrase", f"montre-moi une image de {m[1]}".replace("de le soleil", "du soleil"))
    if re.fullmatch(r"(?:mais |moi )*(?:je )?(?:n'ai|j'ai) pas (?:de |encore )?claude|mais (?:je )?n'ai pas claude", s):
        return ("dire", "Pas besoin de Claude : je fais déjà beaucoup de choses tout seul. Pour les questions libres, tu peux brancher Gemini, gratuit : dis « branche Gemini ».")
    if re.fullmatch(r"(?:est-ce que )?(?:tu me vois?|me vois-tu|tu peux me voir)(?: la)?", s):
        return ("dire", "Non, je ne te vois pas : je t'entends seulement, quand mon micro est allumé.")
    if re.fullmatch(r"comment (?:on |je |il faut )?fai(?:re|t|s)", s):
        return ("dire", "Comment faire quoi ? Dis-le-moi en une phrase, par exemple : comment changer ta voix.")
    if re.fullmatch(r"(?:d'ou vient|c'est quoi|qu'est-ce que c'est que|a quoi sert) (?:le |ce |cet |la |cette )(?:widget|rond|cercle|truc|icone|animation|boule|reacteur)(?: anime| lumineux| rond)?(?: (?:en|a|sur) .{3,40})?", s) and re.search(r"ecran|widget|cercle|rond|reacteur|boule|animation", s):
        return ("dire", "Si c'est un cercle lumineux, c'est moi : mon réacteur. Il montre quand j'écoute et quand je parle. Clic droit dessus pour me régler, ou dis : cache-toi.")
    if re.fullmatch(r"(?:active|appuie sur|clique sur|presse) (?:le|ce|un) bouton", s):
        return ("dire", "Quel bouton ? Dis par exemple : clique sur Suivant. Pour les connaître, dis : quels sont les boutons.")
    if re.fullmatch(r"(?:ok |alors )?(?:bouge|deplace|mets|pousse)(?:-moi)? (?:ma |la )?souris .{3,40}", s):
        return ("dire", "Je ne déplace pas la souris. Je peux cliquer pour toi : dis par exemple « clique sur Suivant ».")
    if re.fullmatch(r"(?:remets|remet|ramene|retourne)(?:-moi| moi)? sur (?:ma |la )?(?:page |chaine )?(youtube|yt)(?: .{0,40})?", s):
        return ("phrase", "va sur youtube")
    if re.fullmatch(r"(?:et )?pourquoi (?:tu as|t'as|il y a) (?:autant |tant )?(?:de )?(?:autant de )?(?:tant de )?latences?", s):
        return ("phrase", "pourquoi tu es si lent")
    m = re.fullmatch(r"(?:j'ai |mon |ton )?(gemini|claude|groq|mistral|chatgpt)(?: qui)? (?:ne |n')?(?:repond|marche|fonctionne|reagit|est) (?:pas|plus|en panne)(?: du tout| a mes questions)?", s)
    if m:
        dit = _ia_muette(m[1], enfant or invite)
        if dit:
            return ("dire", dit)
    if re.fullmatch(r"(?:verifie|regarde|dis-moi) (?:ce qui se passe avec|si) (gemini|claude)(?: marche| fonctionne| est connecte)?", s):
        return ("phrase", "est-ce que " + re.search(r"gemini|claude", s)[0] + " est connecté")

    if re.search(r"\b(?:pas|sans) (?:de )?freebox\b", s) and re.search(r"\b(?:tele|television|tv|android tv)\b", s):
        return ("dire", "Pas besoin de Freebox : si ta télé est une Android TV ou une Google TV, allume-la et dis « associe la télé ». Je l'ai essayé seulement avec un Freebox Player : si ça ne marche pas avec la tienne, dis « signale un problème ».")
    m = re.fullmatch(r"(?i)((?:ouvre|lance|d[ée]marre)(?:-moi)? (discord|spotify|chrome|firefox|edge|brave|op[ée]ra(?: gx)?|whatsapp|telegram|teams|zoom|obs|vlc|steam|epic games|battle\.?net|word|excel)) (?:et |puis )(?:va|ouvre|affiche)(?: dans| sur)? (?:les |ses )?(?:param[èe]tres|r[ée]glages|options)", t)
    if m:                                             # avant : c'étaient les réglages de Jarvis qui s'ouvraient
        return ("puis", m[1], f"Je ne sais pas aller tout seul dans les réglages de {m[2][:1].upper() + m[2][1:]} : cherche la roue dentée ou les trois points.")
    if re.fullmatch(r"(?:est-ce que )?(?:tu sais|tu peux|sais-tu|peux-tu) (?:travailler|bosser|dessiner|te servir|faire des choses) (?:sur|avec|de|dans) (?:adobe )?(photoshop|illustrator|premiere(?: pro)?|excel|word|powerpoint|blender|gimp|canva)", s.split("alors, ")[-1].split("alors ")[-1]):
        nom = re.search(r"(photoshop|illustrator|premiere(?: pro)?|excel|word|powerpoint|blender|gimp|canva)$", s)[1].capitalize().replace("Powerpoint", "PowerPoint").replace("Premiere", "Premiere")
        return ("dire", f"Je peux ouvrir {nom}, mais pas travailler dedans à ta place. Je peux aussi cliquer sur un bouton visible si tu me dis son nom.")
    m = re.fullmatch(r"(?i)(?:euh[ .,]*)*(?:affiche|mets|remets|passe|montre)(?:-moi)? (.{2,30}?) (?:au|en) premier plan", t)
    if m:
        return ("phrase", f"mets {m[1]} devant")

    # --- vraies demandes enregistrées, bien entendues mais pas comprises (n° 284)
    if re.fullmatch(r"(?:lance|ouvre|affiche|montre)(?:-moi)? (?:ton |ta |tes |l')(?:application|appli|fenetre|page|menu) (?:de |des )?(?:reglages?|parametres?)", s):
        return ("phrase", "ouvre les réglages")
    m = re.fullmatch(r"(?i)((?:ouvre|lance|d[ée]marre|mets)(?:-moi| moi)? .{2,60}?)[, ]+(?:maintenant|tout de suite|imm[ée]diatement|please|direct)", t)
    if m and not re.search(r"\b(?:que|qui|et|pas|jamais|plus tard)\b", s):
        return ("phrase", m[1])
    if re.fullmatch(r"(?:(?:je (?:veux|voudrais|aimerais) (?:connaitre|avoir|savoir|voir)|donne(?:-moi)?|dis-moi|montre(?:-moi)?) )(?:les |des |toutes les )?(?:informations?|infos|caracteristiques) (?:sur |de |du )(?:mon |ce |le )?(?:pc|ordinateur|ordi)(?: de mon (?:pc|ordinateur|ordi))?", s):
        return ("phrase", "quelle est la configuration de mon pc")
    m = re.fullmatch(r"(?i)(?:dis-moi,? |peux-tu |tu peux )?(?:me )?(?:trouve[rz]?|cherche[rz]?|recherche[rz]?)(?:-moi| moi)? (.{2,60}?) sur google,?(?: (.{2,50}))?", t)
    if m and not enfant:
        return ("phrase", "cherche " + m[1] + (" " + m[2] if m[2] else "") + " sur Google")
    if re.fullmatch(r"(?:est-ce que )?(?:tu es|t'es|es-tu|tu peux etre) (?:connecte|relie|lie) (?:sur |a |avec )(?:mon |le )(?:portable|telephone|smartphone|iphone|android)", s):
        return ("phrase", "est-ce que tu peux te connecter à mon téléphone")
    if re.fullmatch(r"(?:est-ce que )?(?:je peux|tu peux|on peut|peux-tu|puis-je) (?:connecter|relier|lier|associer) (?:mon |un )?compte (?:uber ?eats?|deliveroo|just eat|amazon|netflix|spotify|deezer|youtube)(?: (?:avec|a) (?:toi|jarvis))?", s):
        nom = re.search(r"compte (uber ?eats?|[a-z ]+?)(?: (?:avec|a) (?:toi|jarvis))?$", s)[1]
        nom = {"just eat": "Just Eat", "youtube": "YouTube"}.get(nom, "Uber Eats" if nom.startswith("uber") else nom.capitalize())
        return ("dire", f"Non, je ne relie pas de compte {nom} : je n'ai pas tes mots de passe et je ne commande rien à ta place. Je peux ouvrir {nom} : dis « ouvre {nom} ».")
    if re.fullmatch(r"(?:commande|achete)(?:-moi| moi)?(?: (?:quelque chose|a manger|un truc))?", s):
        return ("dire", "Je ne passe pas de commande à ta place. Je peux ouvrir Uber Eats, Deliveroo ou un magasin : dis par exemple « ouvre Uber Eats ».")
    m = re.fullmatch(r"(?:ouvre|affiche|va sur)(?:-moi)? la page (uber ?eats?|deliveroo|just eat)[ ,]+(?:a la page |page )?([a-z ]{3,25})", s)
    if m:
        return ("phrase", f"ouvre {'Uber Eats' if m[1].startswith('uber') else m[1]}")
    if re.fullmatch(r"(?:tu as|t'as) mon accord|(?:oui |ok |d'accord )?(?:je t'autorise|j'autorise|je t'y autorise|autorise|c'est autorise)|je (?:te )?donne mon accord|(?:ouais|ok|oui)[ ,]+(?:vas-y|fais-le|c'est bon)", s):
        return ("dire", "Je n'ai rien à confirmer pour l'instant. Que veux-tu faire ?")
    if re.fullmatch(r"(?:qu'est-ce que tu|que) (?:veux dire|veux-tu dire|entends)(?: par la)?|je (?:ne )?comprends pas ce que tu (?:veux dire|dis)|comment ca", s):
        return ("dire", "Je me suis sans doute mal exprimé. Redis-moi ta demande autrement, ou dis « aide » pour savoir ce que je sais faire.")
    if re.fullmatch(r"(?:(?:est-ce que )?(?:tu peux|peux-tu|essaye|essaie|tu pourrais) (?:de |d')?(?:faire en sorte d')?|je veux que tu aies |(?:fais|faire) en sorte d'|)(?:avoir |prendre |mettre |prends |mets )?une voix? plus (?:humaine|naturelle|chaude|chaleureuse|jolie|realiste)s?", s.replace("une voie", "une voix")):
        return ("phrase", "ouvre les réglages voix et son")
    m = re.fullmatch(r"(?i)(?:va|aller|rentre|entre) (?:dans|sur) (?:mon |le )?(?:disque(?: dur)?|ssd|cl[ée] usb)(?: (?!de |d')(.{1,30}))?", t)
    if m and not enfant and not invite:
        return ("ouvrir", "shell:MyComputerFolder", "J'ouvre « Ce PC » : tes disques y sont. Double-clique sur " + (f"« {m[1]} »." if m[1] else "celui que tu veux."))
    if re.fullmatch(r"(?:appuie|clique) sur (?:stop|pause|arret)", s):
        return ("phrase", "mets en pause")
    if re.fullmatch(r"(?:mets?|mettre|passe)(?:-| )?toi (?:en|a) (?:\d{2,3}|soixante) ?(?:fps|images par seconde)", s):
        return ("dire", "Mon réacteur choisit tout seul sa vitesse d'affichage, pour ne pas ralentir ton PC. Pour l'alléger, vois mes réglages, rubrique Mon PC, partie Vitesse.")

    # --- les trois petites questions, à la demande (n° 231)
    if re.fullmatch(r"(?:ouvre|affiche|montre|lance)(?:-moi)? (?:les |tes )?(?:trois )?(?:petites questions|questionnaire)|(?:ouvre|affiche|montre|lance)(?:-moi)? le questionnaire", s) and not enfant and not invite:
        import jarvis_rapports_ui
        jarvis_rapports_ui.ouvrir_questionnaire()
        return ("dire", "J'ouvre les trois petites questions.")

    # --- à la maison
    if re.fullmatch(r"(?:des|mes|les) invites? (?:arrivent|vont arriver|sont la)|j'ai des invites|on a des invites", s) and not enfant and not invite:
        return ("proposer", "active le mode invité", "Je passe en mode invité ? Je ne dirai plus tes notes, tes mails ni tes souvenirs.")
    if re.fullmatch(r"j'ai (?:laisse|oublie d'eteindre) (?:une |la |les )?(?:lumieres?|lampes?)(?: allumee?s?)?", s) and not enfant:
        return ("proposer", "éteins toutes les lumières", "J'éteins toutes les lumières ?")
    m = re.fullmatch(r"(?:la )?(lumiere|lampe) (?:du |de la |de l'|des )?([a-z ]+?) (?:est|eclaire) (trop|pas assez) (?:forte?|fort)", s)
    if m:
        lieu = re.search(r"(?i)(?:lumi[èe]re|lampe) ((?:du |de la |de l'|des ).+?) (?:est|[ée]claire) ", t)
        if lieu:
            return ("phrase", f"{'baisse' if m[3] == 'trop' else 'augmente'} la lumière {lieu[1]}")
    return None
