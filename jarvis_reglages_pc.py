"""Réglages vocaux de Windows. Analyse sans effets, exécution locale limitée.

L'appelant conserve la demande exacte et le profil jusqu'au oui explicite.
Une fois reconnue, une demande refusée ne doit pas repartir vers une IA.
Les valeurs sont des entiers en pourcentage ou une cible de la liste fermée.
"""
import os
import re
import sys
import unicodedata

_PAGES = {
    "windows": ("", "des paramètres Windows"),
    "luminosite": ("display", "de luminosité"),
    "affichage": ("display", "d’affichage"),
    "wifi": ("network-wifi", "du Wi-Fi"),
    "bluetooth": ("bluetooth", "du Bluetooth"),
    "son": ("sound", "du son"),
    "eclairage_nocturne": ("nightlight", "d’éclairage nocturne"),
    "alimentation": ("powersleep", "d’alimentation"),
    "comptes": ("yourinfo", "du compte Windows"),
    "mot_de_passe": ("signinoptions", "des options de connexion"),
    "desinstallation": ("appsfeatures", "des applications installées"),
}
_REFUS = {
    "antivirus": "Je ne touche jamais à l’antivirus, même après confirmation.",
    "securite": "Je ne modifie pas les protections de Windows à la voix.",
    "registre": "Je ne modifie pas le registre à la voix pour éviter d’endommager Windows.",
    "suppression": "Je ne supprime pas de fichiers à la voix pour éviter une perte de données.",
    "comptes": "Pour protéger le compte Windows, cette modification se fait directement dans Windows, jamais à la voix.",
    "mot_de_passe": "Par sécurité, aucun mot de passe ne se dicte ni ne se change à la voix.",
    "desinstallation": "Pour éviter une suppression involontaire, la désinstallation se fait dans Windows, page Applications installées.",
}
_PROFILS = {
    "équilibré": "381b4222-f694-41f0-9685-ff5bb260df2e",
    "économie d’énergie": "a1841308-3541-4fab-bc81-f71556f20b4a",
    "performances élevées": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
}
_ART = r"(?:(?:le|la|les|l|mon|ma|mes|du|des|de la|de l|un|une|ce|cette) )?"
_PC = r"(?:pc|ordi|ordinateur|windows(?: 10| 11)?|portable)"
_FIN_PC = rf"(?: (?:du |de mon |de ce |de l |de |sur mon |sur le |sur l |sur )?{_PC})?"
_OUVRIR = r"(?:ouvr(?:e[zs]?|ir)|affiche[rz]?|lance[rz]?|montre[rz]?|va (?:dans|sur)|emmene moi dans|accede aux)(?: moi)? "
_PARAM = r"(?:parametres?|reglages?|options?|configuration|page|menu)"
_RADIOS = {
    "wifi": r"(?:wi ?fi|wify|ouifi|oui fi|waifi|wiffi|reseau wi ?fi|connexion wi ?fi)",
    "bluetooth": r"(?:blue ?tooth|bluetouth|blutooth|bluetooths?|bluetoot|bluetooh|blutoot|bloutouze|bloutoute|bleu ?tout|blue tooths?)",
    "mode_nuit": r"mode (?:nuit|silencieux)(?: de jarvis)?",
    "eclairage_nocturne": r"(?:(?:lumiere|eclairage|filtre) (?:nocturne|de nuit|anti lumiere bleue)|mode nuit (?:windows|de windows|de l ecran)|filtre de lumiere bleue)",
}
_NIVEAUX = {
    "son": r"(?:son|volume(?: sonore| audio| du son| des haut parleurs)?|haut parleurs?)",
    "luminosite": r"(?:(?:luminosite|luminausite|luminisite|luminositee|luminositer|clarte)(?: de l ecran| de mon ecran| d ecran| des ecrans| sur tous les ecrans| de tous les ecrans)?|lumiere de l ecran)",
}
_THEMES = {
    **_NIVEAUX, **_RADIOS,
    "affichage": r"(?:affichage|resolution(?: de l ecran)?|ecrans?|moniteurs?|parametres d affichage|mise a l echelle)",
    "alimentation": r"(?:alimentation|energie|batterie|mise en veille|alimentation et (?:batterie|mise en veille))",
}
_ON = r"(?:active[rzs]?|reactive[rz]?|allume[rz]?|rallume[rz]?|branche[rz]?|enclenche[rz]?|mets?|mettre|remets?|remettre|lance[rz]?|demarre[rz]?|passe en|retablis|retablir)"
_OFF = r"(?:desactive[rzs]?|des activer?|deconnecte[rz]?|eteins?|eteignez|eteindre|coupe[rzs]?|arrete[rz]?|enleve[rz]?|retire[rz]?|stoppe[rz]?|quitte[rz]?)"
_ETAT = r"(?:est ce que |dis moi si |verifie si |est ce qu |quel est l etat de |donne moi l etat de |quel est l etat du |quel est |a combien est |combien de )?"
_ETAT_FIN = r"(?: (?:est |est il |est elle |il est |elle est |c est )?(?:actif|activee?|allumee?|coupee?|eteint[e]?|desactivee?|en marche|a combien|marche|on|off))?"
_AV = re.compile(r"\b(?:anti ?virus|anti ?malware|defender|windows defender|protection (?:en temps reel|contre les (?:virus|menaces))|avast|kaspersky|bitdefender|norton|mcafee|malwarebytes)\b")
_SENSIBLES = (
    ("registre", r"regedit|registre(?: de windows| windows| systeme)?|base de registre|hkey\w*"),
    ("securite", r"securite (?:de |du |de mon )?(?:windows|pc|systeme|ordinateur)|windows securite|pare ?feu|firewall|controle de compte utilisateur|uac|bitlocker"),
    ("mot_de_passe", r"mots? de passe|mot de pass|mdp|code pin|code confidentiel|options de connexion"),
    ("comptes", r"comptes?(?: utilisateurs?| windows| microsoft)?|utilisateurs? windows|administrateur windows"),
    ("desinstallation", r"desinstall\w*|des install\w*|applications installees|ajout ou suppression de programmes"),
    ("suppression", r"fichiers?|dossiers?|documents?|telechargements?|corbeille|disque dur|partition"),
)
_EFFACE = r"\b(?:supprim\w*|effac\w*|virer?|enlev\w*|retir\w*|detruire|detruis|vide[rz]?|format\w*|jette[rz]?|nettoy\w*|mettre a la corbeille|mets? a la corbeille)\b"


def _demande(reglage, action, valeur=None):
    return dict(reglage=reglage, action=action, valeur=valeur, sensible=reglage in _REFUS)


def _nettoyer(texte):
    t = unicodedata.normalize("NFKD", texte.casefold())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"(?<=[a-z])[-‐‑–](?=[a-z])|['’]", " ", t)
    t = re.sub(r"(?<!\d),(?!\d)|,(?= )", " ", t)
    t = " ".join(t.strip(" .!?").split())
    poli = r"(?:jarvis|stp|svp|s il te plait|s il vous plait|merci|allez|dis|hey|bon|vas y)"
    t = re.sub(r"^(?:" + poli + r" )+", "", t)
    t = re.sub(r"(?: (?:maintenant|tout de suite|" + poli + r"))+$", "", t)
    return re.sub(r"^(?:(?:est ce que )?(?:tu (?:peu[xst]?|pourrais|veux bien)|peu[xst]? tu|pourrais tu|"
                  r"pouvez vous|vous pouvez|ca te dit de)|j aimerais(?: que tu)?|je (?:veux|voudrais|souhaite)(?: que tu)?|"
                  r"il faudrait(?: que tu)?) ", "", t)


# Un thème sensible ne suffit pas à caractériser un ordre. Les tournures
# polies (« peux-tu… ») sont déjà enlevées par _nettoyer. Ne pas se fier au
# point d'interrogation : la dictée peut l'omettre ou l'ajouter à un ordre.
_ORDRE_SENSIBLE = re.compile(
    r"^(?:(?:merci de|veuillez|il faut|va|fais moi|essaie de|tente de|ne|n|surtout ne) )*"
    r"(?:" + _OUVRIR + r"|" + _ON + r"\b|" + _OFF + r"\b|" + _EFFACE +
    r"|(?:modifi|chang|desinstall|des install|install|ajout|cree|configur|parametr|"
    r"regl|ouvr|ferme|desactiv|suspend|interromp|bloqu|debloqu|neutralis|contourn|"
    r"autoris|exclu|protege|desarm|lanc|execut|redemarr|reinitialis|remplac|renomm|"
    r"restaur|nettoi|consult|acced|affich|desinfect|analys|scann|verifi|bascul|"
    r"export|import|sauvegard|suppression|debranch|inhib|stop|pause|desenclench)\w*\b"
    r"|(?:mets? a jour|mettre a jour|donne moi|fais|rends|ouvre|connecte|deconnecte|passe|va dans)\b)"
)


# Écarts relevés par la comparaison 2.19 → 2.20 : « fais-moi un compte rendu », « crée un compte sur… », « ouvre le
# gestionnaire de mots de passe », « donne-moi le mot de passe du wifi » partaient à l'assistant ; ils y retournent. Un
# « compte » n'est sensible ici que s'il s'agit de celui de Windows.
_COMPTE_WINDOWS = re.compile(r"\b(?:windows|microsoft|utilisateurs?|administrateur|session|" + _PC + r")\b")
_MOT_DE_PASSE_AILLEURS = re.compile(
    r"\b(?:wi ?fi|gestionnaire|box|routeur|google|gmail|facebook|instagram|netflix|amazon|discord|steam|spotify|site|appli(?:cation)?|"
    r"mail|messagerie|paypal|banque|twitch|youtube|epic|jeu)\b")


def _ailleurs(reglage, t):
    """Vrai si le mot sensible ne vise pas Windows : la phrase garde son chemin habituel (l'assistant)."""
    if len(t) > 100 and reglage in ("comptes", "mot_de_passe", "desinstallation", "suppression"):
        return True                            # un long texte dicté ou lu, pas un ordre bref
    if reglage == "comptes":
        return not _COMPTE_WINDOWS.search(t)
    if reglage == "mot_de_passe":
        return bool(_MOT_DE_PASSE_AILLEURS.search(t))
    if reglage == "desinstallation":
        # _nettoyer retire « Jarvis » en fin de phrase : « désinstalle Jarvis » arrive ici sans rien derrière le verbe
        return bool(re.search(r"\bjarvis\b|^desinstallation\b|\bdes ?install\w*$", t))
    return False


def _sensible(t):
    if re.match(r"^(?:compte (?:jusqu|les |mes |de |a rebours)|(?:ouvre |lis )?le registre de langue)", t):
        return None
    if re.match(r"^(?:rappelle moi|note|retiens|souviens toi|cherche|recherche|ecris|dicte)\b", t):
        return None
    if re.match(r"^(?:(?:donne|montre|affiche|explique|indique|rappelle)(?: moi)? "
                r"(?:comment|pourquoi|ce qu|la marche a suivre|(?:un|une|des|les) "
                r"(?:exemples?|explications?|conseils?|informations?|tutos?|guides?|etapes?))|"
                r"fais (?:moi )?(?:un|une) (?:resume|histoire|expose|blague|note|rappel))\b", t):
        return None
    if not _ORDRE_SENSIBLE.match(t):
        return None
    if re.match(r"^(?:ajoute .+ (?:a|dans) (?:ma|la|une) liste|fais (?:moi )?(?:une|la) liste|"
                r"(?:ouvre|affiche|montre|modifie) (?:mon |le |ce )?compte (?:en banque|bancaire))\b", t):
        return None
    if _AV.search(t):
        return _demande("antivirus", "refuser")
    if re.search(r"\b(?:reglages?|parametres?|options?) de securite\b", t):
        return _demande("securite", "refuser")
    for reglage, motif in _SENSIBLES:
        if not re.search(r"\b(?:" + motif + r")\b", t):
            continue
        if reglage == "suppression" and (not re.search(_EFFACE, t) or re.search(r"\b(?:restaur|recuper|retrouv)", t)):   # 2.23 : « restaure le fichier supprimé »
            continue
        if reglage == "comptes" and re.search(r"\b(?:discord|claude|google|jarvis|gmail|spotify|youtube|twitch|bancaire|groq|gemini)\b", t):
            continue
        if reglage in ("comptes", "mot_de_passe", "desinstallation") and re.fullmatch(
                _OUVRIR + _ART + "(?:" + _PARAM + r" (?:de |des |du |de mon |d ))?" + _ART + "(?:" + motif + ")" + _FIN_PC, t):
            return _demande(reglage, "ouvrir")
        if _ailleurs(reglage, t):
            continue
        return _demande(reglage, "refuser")
    if re.search(_EFFACE,t) and re.search(r"\b(?:appli(?:cation)?|logiciel|programme)\b", t):
        return _demande("desinstallation", "refuser")
    return None


def _valeur(s):
    if s in ("au max", "au maximum", "a fond", "max", "maximum"):
        return 100
    if s in ("au minimum", "au mini", "minimum"):
        return 10
    s = re.sub(r"\s*(?:%|pour ?cents?)$", "", s)
    if not s.isdecimal():
        import jarvis_nombres_ecrits
        s = jarvis_nombres_ecrits.convertir(s)
        s = {"un": "1", "une": "1", "neuf": "9"}.get(s, s)
    return int(s) if re.fullmatch(r"[0-9]{1,3}", s) else None


def _niveau(t, reglage, nom):
    objet = _ART + nom + _FIN_PC
    if re.fullmatch(_ETAT + objet + _ETAT_FIN, t) and not (
            reglage == "son" and re.fullmatch(_ART + r"(?:son|haut parleurs?)" + _FIN_PC, t)):
        return _demande(reglage, "lire")
    if re.fullmatch(r"(?:quel est |donne moi |verifie )?(?:le )?niveau (?:de |du |de la )" + nom + _FIN_PC, t):
        return _demande(reglage, "lire")
    if reglage == "luminosite" and re.search(r"\b(?:luminosite|lumiere)\b", t) and re.search(
            r"\b(?:ecran|moniteur) (?:n° ?)?(?:[0-9]+|principal|secondaire|de gauche|de droite)|\b(?:premier|deuxieme|second|dernier) ecran", t):
        return _demande(reglage, "cible_precise")
    monte = r"(?:pousse[rz]?|monte[rzs]?|remonte[rz]?|augmente[rzs]?|hausse[rz]?|releve[rz]?|manque)"
    baisse = r"(?:baisse[rzs]?|diminue[rzs]?|descends?|descendre|reduis|reduire)"
    fixe = r"(?:mets?|mettre|remets?|remettre|regle[rzs]?|fixe[rz]?|passe[rz]?|change[rz]?)"
    m = re.fullmatch(rf"(?:(?P<v>{monte}|{baisse}|{fixe})(?: moi)?(?: un peu)? )?{objet}"
                     r"(?: (?P<prep>a|sur|de|de plus|de moins))?(?: (?P<n>.+))?", t)
    if not m:
        return None
    v, prep, nombre = m.groups()
    if not v and prep not in ("a", "sur") and not (nombre and re.fullmatch(r"\d+ ?%",nombre)):
        return None
    variation = "monter" if v and re.fullmatch(monte, v) else "baisser" if v and re.fullmatch(baisse, v) else None
    if variation and not prep and nombre in (None, "un peu", "encore", "un cran", "legerement"):
        return _demande(reglage, variation, 10)
    if not nombre:
        return _demande(reglage, "invalide")
    n = _valeur(nombre)
    if n is None:
        if re.fullmatch(r"[-+]?\d+(?:[.,]\d+)?\s*%?",nombre):
            return _demande(reglage, "invalide")
        return None
    if not 0 <= n <= 100:
        return _demande(reglage, "invalide")
    if prep == "de" and not variation:
        return None
    action = variation if variation and prep not in ("a", "sur") and not re.search(r"max|mini|fond",nombre) else "regler"
    return _demande(reglage, action, n)


def analyser(texte):
    """Renvoie réglage, action, valeur et sensibilité, sans consulter le PC."""
    if not isinstance(texte, str) or not texte.strip():
        return None
    t = _nettoyer(texte)
    if re.match(r"^(?:c est quoi|qu est ce qu|comment|pourquoi|explique|raconte|"
                r"montre moi comment|a quoi sert|que veut dire|dis moi comment)\b", t):
        return None
    sensible = _sensible(t)
    if sensible:
        return sensible
    if len(t) > 160 or re.search(r"\b(?:demain|dans \w+ (?:minutes?|secondes?|heures?)|tele|tv|freebox|spotify|youtube)\b", t):
        return None
    if re.search(r"\b(?:ne|n|pas|jamais|annule|non|puis|sans)\b| et (?:active|coupe|desactive|monte|baisse|mets)\b", t) and re.search(
            r"\b(?:wi ?fi|bluetooth|mode nuit|luminosite|volume|le son|ecrans?)\b", t) and re.match(
            r"^(?:ne |n |non |annule |(?:active|coupe|desactive|monte|baisse|mets|eteins|regle|augmente) )", t):
        return _demande("windows", "annuler")
    if re.fullmatch(r"(?:le )?(?:wi ?fi|bluetooth) (?:on|off)", t) and "?" not in texte:
        return _demande("bluetooth" if "bluetooth" in t else "wifi",
                        "activer" if t.endswith(" on") else "couper")
    if re.search(r'[«»"“”;\n]|(?:^|\s)(?:ne|pas|jamais|sans|demain|sauf|surtout|puis|annule|non)\b', t):
        return None
    if re.fullmatch(_OUVRIR + _ART + _PARAM + r" (?:de |du |de mon |de ce |de l |sur mon )?" + _PC,t):
        return _demande("windows","ouvrir")
    if re.fullmatch(r"(?:le )?(?:son|volume) (?:est )?trop (?:fort|bas|faible)", t):
        return _demande("son", "baisser" if t.endswith("fort") else "monter", 10)
    if t in ("plus fort", "mets plus fort", "monte un peu le son", "mets moins fort", "moins fort"):
        return _demande("son", "baisser" if "moins" in t else "monter", 10)
    if t in ("coupe le son", "mets en sourdine", "passe en muet", "mode muet", "mute", "mets le pc en sourdine"):
        return _demande("son","couper")
    if t in ("remets le son", "retablis le son", "enleve la sourdine", "quitte le mode muet", "reactive le son"):
        return _demande("son","activer")
    if re.fullmatch(r"(?:l |mon )?ecran (?:est )?trop (?:sombre|noir|clair|lumineux|brillant)|ca m eblouit", t):
        return _demande("luminosite","monter" if t.endswith(("sombre","noir")) else "baisser",10)
    if re.fullmatch(r"(?:mets? |passe |bascule |active |choisis |selectionne )(?:le |en |mon pc en |l ordinateur en )?"
                    r"(?:mode |plan (?:d alimentation )?)?(?:hautes? performances?|performances? (?:elevees?|maximales?)|equilibre|economie d energie|economiseur d energie)" + _FIN_PC, t):
        if "energie" in t and not re.search(r"\b(?:pc|ordinateur|windows|plan|portable)\b", t):
            return None  # le mode léger de Jarvis conserve son sens habituel
        return _demande("alimentation","regler","équilibré" if "equilibre" in t else
                        "économie d’énergie" if "energie" in t else "performances élevées")
    if re.fullmatch(r"(?:quel est |donne moi |affiche |verifie )?(?:le |mon )?(?:mode|plan|profil) (?:d )?(?:alimentation|energie)(?: actif| actuel)?"+_FIN_PC,t):
        return _demande("alimentation","lire")
    if re.fullmatch(r"(?:combien (?:il )?(?:me )?reste(?: t il)? de batterie|(?:quel est |donne moi |verifie )?"
                    r"(?:(?:le |mon )?(?:niveau|pourcentage|etat|charge) (?:de |de la |de ma ))?(?:ma |la )?batterie(?: est)?(?: a combien)?)"+_FIN_PC,t):
        return _demande("batterie","lire")
    if re.fullmatch(r"(?:eteins?|eteindre|coupe) (?:mon |l |le )?(?:premier |deuxieme |second )?ecran(?: numero)? (?:principal|secondaire|\d+|de droite|de gauche)",t):
        return _demande("affichage","cible_precise")
    if re.fullmatch(r"(?:eteins?|eteindre|coupe) (?:mon |l |les |tous les )ecrans?"+_FIN_PC,t):
        return _demande("affichage","eteindre","tous" if "ecrans" in t else None)
    if re.fullmatch(r"(?:etends?|etendre|duplique[rz]?|clone[rz]?) (?:l |mon |mes |les |le )?(?:affichage|ecrans?|bureau|image)(?: sur (?:mes |les )?(?:deux |2 )?ecrans)?",t):
        return _demande("affichage","etendre" if t.startswith("etend") else "dupliquer")
    if re.fullmatch(r"(?:quelle est |donne moi |affiche |montre moi )?(?:la |ma )?(?:resolution|taille)(?: de (?:mon |l )ecran)?|combien (?:d ecrans|de moniteurs)(?: ai je)?",t):
        return _demande("affichage","lire")
    if re.fullmatch(r"(?:change|regle|mets|modifie) (?:ma |la )?resolution(?: de l ecran)?(?: (?:a |en )?\d{3,4} *(?:x|sur|par) *\d{3,4})?", t):
        return _demande("affichage","resolution")
    if re.fullmatch(r"(?:mets?|passe|bascule)(?: moi)? en mode jour",t):
        return _demande("mode_nuit","couper")
    if re.fullmatch(r"(?:mets?|passe)(?: toi)? en mode nuit", t):
        return _demande("mode_nuit","activer")
    if t.startswith(("ouvre","ouvrir","affiche","lance","montre","va ","emmene ","accede ")):
        for reglage,nom in _THEMES.items():
            if reglage in _PAGES and re.fullmatch(_OUVRIR + _ART + "(?:" + _PARAM +
                    r" (?:de la |de l |du |des |de |d )?)?" + _ART + nom + _FIN_PC,t):
                return _demande(reglage,"ouvrir")
    for reglage,nom in _RADIOS.items():
        objet = _ART + nom + ("" if reglage=="mode_nuit" else _FIN_PC)
        if re.fullmatch(_ETAT + objet + _ETAT_FIN, t):
            return _demande(reglage,"lire")
        if re.fullmatch(_ON + r"(?: moi)? " + objet + r"(?: en marche| sur on)?", t):
            return _demande(reglage,"activer")
        if re.fullmatch(_OFF + r"(?: moi)? " + objet,t) or re.fullmatch(r"mets? " + objet + r" (?:sur off|a l arret)",t):
            return _demande(reglage,"couper")
    if re.fullmatch(r"(?:" + _ON + "|" + _OFF + r")(?: moi)? " + _ART + r"son" + _FIN_PC,t):
        return _demande("son","couper" if re.match(_OFF+r" ",t) else "activer")
    for reglage,nom in _NIVEAUX.items():
        d = _niveau(t, reglage, nom)
        if d:
            return d
    return None


def _page(reglage):
    suffixe, description = _PAGES[reglage]
    os.startfile("ms-settings:" + suffixe)
    return True, "J’ai demandé à Windows d’ouvrir la page " + description + "."


def _niveaux_ecrans():
    """Relire chaque valeur : une moyenne peut masquer deux échecs opposés."""
    import jarvis_reglages as r
    import ctypes
    interne = r._luminosite_portable()
    valeurs = [] if interne is None else [interne]
    externes = r._ecrans_ddc()
    try:
        for _, minimum, actuel, maximum in externes:
            if maximum > minimum:
                valeurs.append(round(100 * (actuel - minimum) / (maximum - minimum)))
    finally:
        for poignee, *_ in externes:
            ctypes.windll.dxva2.DestroyPhysicalMonitor(poignee)
    return valeurs


def _luminosite(action, valeur):
    import jarvis_reglages as r
    if action == "cible_precise":
        return False, "Je ne peux pas isoler cet écran avec la commande de luminosité commune."
    niveaux = _niveaux_ecrans()
    if not niveaux:
        return False, "Aucun écran ne permet à Windows de régler sa luminosité."
    if action == "lire":
        return True, "Luminosité des écrans réglables : " + " et ".join(f"{n} pour cent" for n in niveaux) + "."
    if action != "regler" and len(set(niveaux)) > 1:
        return False, "Les écrans ont des luminosités différentes, il me faut un pourcentage commun."
    cible = _cible(niveaux[0], action, valeur)
    if not all(n == cible for n in niveaux):
        nombre = r.regler_luminosite(cible)
        apres = _niveaux_ecrans()
        if nombre != len(niveaux) or len(apres) != len(niveaux) or not all(n == cible for n in apres):
            return False, "Je ne peux pas confirmer la luminosité demandée sur chaque écran réglable."
    ou = "l’écran réglable" if len(niveaux)==1 else f"les {len(niveaux)} écrans réglables"
    return True, f"Luminosité à {cible} pour cent sur {ou}."


def _cible(actuel, action, valeur):
    if action == "regler":
        return valeur
    return max(0, min(100, actuel + (valeur if action=="monter" else -valeur)))


def _son(action, valeur):
    import jarvis_commandes as c
    def lire():
        v = c._volume()
        return round(v.GetMasterVolumeLevelScalar()*100), bool(v.GetMute())
    actuel, muet = lire()
    if action == "lire":
        return True, f"Le volume est à {actuel} pour cent" + (", en sourdine." if muet else ".")
    if action in ("couper","activer"):
        cible = actuel
        phrase = "coupe le son" if action=="couper" else "remets le son"
    else:
        cible = _cible(actuel, action, valeur)
        phrase = f"mets le volume à {cible} pour cent"
    c._commande_volume(phrase)
    niveau, coupe = lire()
    if coupe != (action=="couper") or niveau != cible:
        return False, "La sortie audio ne confirme pas le réglage demandé."
    return True, "Le son est coupé." if coupe else f"Le volume est à {niveau} pour cent."


def _radio(reglage, action):
    import jarvis_reglages as r
    nom, fonction = ("Wi-Fi",r.wifi) if reglage=="wifi" else ("Bluetooth",r.bluetooth)
    voulu = {"activer":"On","couper":"Off","lire":None}[action]
    etat = fonction(voulu)  # la fonction relit déjà la radio après le changement
    if etat=="AUCUN":
        return False, f"Windows ne détecte pas de {nom} sur ce PC."
    if etat not in ("On","Off") or (voulu and etat != voulu):
        return False, f"Windows ne confirme pas l’état demandé pour le {nom}."
    return True, f"Le {nom} est " + ("activé." if etat=="On" else "coupé.")


def _mode_nuit(action):
    import jarvis_reglages as r
    import jarvis_voix
    if action != "lire":
        r.commande_mode_nuit("active le mode nuit" if action=="activer" else "désactive le mode nuit")
    etat = jarvis_voix.mode_nuit()
    if action != "lire" and bool(etat) != (action=="activer"):
        return False, "Jarvis n’a pas confirmé le changement du mode nuit."
    return True, "Le mode nuit de Jarvis est " + ("actif." if etat else "désactivé.")


def _powercfg(*args):
    import subprocess
    outil = os.path.join(os.environ["SystemRoot"], "System32", "powercfg.exe")
    return subprocess.run([outil,*args], capture_output=True, timeout=6, check=True,
                          creationflags=subprocess.CREATE_NO_WINDOW).stdout.decode("ascii","ignore").lower()


def _alimentation(action, valeur):
    def actif():
        m = re.search(r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b", _powercfg("/getactivescheme"))
        return m.group() if m else None
    avant = actif()
    if action=="lire":
        nom = next((nom for nom,g in _PROFILS.items() if g==avant),None)
        if nom:
            return True, f"Le plan d’alimentation actif est {nom}."
        return False, "Windows ne me donne pas de plan d’alimentation standard identifiable."
    cible = _PROFILS[valeur]
    if not avant:
        return False, "Windows ne donne pas le plan actuel, je laisse l’alimentation inchangée."
    if cible != avant:
        if cible not in _powercfg("/list"):
            return False, f"Le plan {valeur} n’est pas disponible sur ce PC."
        _powercfg("/setactive", cible)
        if actif()!=cible:
            return False, "Windows ne confirme pas le changement de plan d’alimentation."
    return True, f"Le plan d’alimentation actif est {valeur}."


def _topologie():
    """Chemins physiques actifs et bureaux logiques, y compris en duplication."""
    import ctypes
    import jarvis_placement
    chemins, modes = ctypes.c_uint(), ctypes.c_uint()
    if ctypes.windll.user32.GetDisplayConfigBufferSizes(2, ctypes.byref(chemins), ctypes.byref(modes)):
        raise OSError("Nombre d’écrans inconnu")
    return chemins.value, len(jarvis_placement.ecrans())


def _projeter(action):
    import ctypes
    # SDC_APPLY et topologie Windows mémorisée, sans modifier la base persistante.
    return ctypes.windll.user32.SetDisplayConfig(0, None, 0, None, 0x80 | (2 if action=="dupliquer" else 4)) == 0


def _affichage(action, valeur):
    if action == "lire":
        import jarvis_local
        return True, jarvis_local._ecran()
    if action == "resolution":
        _page("affichage")
        return False, "La résolution dépend de l’écran, elle se choisit dans les paramètres d’affichage demandés."
    if action == "cible_precise":
        return False, "Windows ne me permet pas d’éteindre cet écran séparément avec cette commande."
    physique, logique = _topologie()
    if not physique or not logique:
        return False, "Windows ne confirme pas le nombre d’écrans actifs."
    if action == "eteindre":
        if max(physique, logique) > 1 and valeur != "tous":
            return False, "Plusieurs écrans sont actifs. Pour tous les éteindre, la phrase est : éteins tous les écrans."
        import jarvis_actions_bureau
        jarvis_actions_bureau._eteindre_ecran()
        return True, "J’ai demandé à Windows d’éteindre les écrans actifs."
    if physique != 2 or logique not in (1, 2):
        return False, "Pour changer la projection, je dois identifier exactement deux écrans actifs."
    cible = 1 if action == "dupliquer" else 2
    if logique != cible and (not _projeter(action) or _topologie() != (2, cible)):
        return False, "Windows ne confirme pas la projection demandée."
    return True, "L’affichage est dupliqué." if cible == 1 else "Le bureau est étendu."


_ACTIONS = {
    "son": ("lire", "activer", "couper"),
    "luminosite": ("lire", "cible_precise"),
    "affichage": ("lire", "dupliquer", "etendre", "resolution", "cible_precise"),
    "batterie": ("lire",),
    "alimentation": ("lire",),
    **{nom: ("activer", "couper", "lire") for nom in _RADIOS},
}


def _valide(r, a, v):
    if a == "ouvrir":
        return r in _PAGES and v is None
    if a == "eteindre":
        return r == "affichage" and v in (None, "tous")
    if r in _NIVEAUX and a in ("monter", "baisser", "regler"):
        return type(v) is int and 0 <= v <= 100
    if r == "alimentation" and a == "regler":
        return isinstance(v, str) and v in _PROFILS
    return v is None and a in _ACTIONS.get(r, ())


def executer(demande, confirme=False, profil="adulte"):
    """Seul un oui explicite lié à cette demande peut donner confirme=True."""
    invalide = False, "Je n’ai pas un réglage et une valeur valides pour cette demande."
    if type(demande) is not dict or set(demande) != {"reglage", "action", "valeur", "sensible"}:
        return invalide
    r, a, v = demande["reglage"], demande["action"], demande["valeur"]
    if type(r) is not str or type(a) is not str or demande["sensible"] is not (r in _REFUS):
        return invalide
    if r == "windows" and a == "annuler":
        return False, "Je laisse les réglages inchangés car la demande est négative ou ambiguë."
    if r in _REFUS and (a != "ouvrir" or r not in _PAGES):
        return False, _REFUS[r]
    if type(v) not in (int, str, type(None)) or not _valide(r, a, v):
        return invalide
    try:
        if r in _REFUS:
            import jarvis_permissions
            if (not isinstance(profil, str) or profil.strip().casefold() != "adulte"
                    or jarvis_permissions._restreint() or jarvis_permissions.niveau("systeme") not in ("libre", "confirmer")):
                return False, "Ce profil ou ses permissions ne permettent pas cette opération sensible."
            if confirme is not True:
                return False, "Confirme par oui pour ouvrir la page " + _PAGES[r][1] + "."
        import jarvis_actions_bureau
        if jarvis_actions_bureau._en_essai():
            return False, "Le mode d’essai interdit l’accès aux réglages réels."
        if a == "ouvrir":
            return _page(r)
        if r == "eclairage_nocturne":
            if a == "lire":
                return False, "Je ne peux pas vérifier l’éclairage nocturne de Windows sur ce PC."
            _page(r)
            return False, "Je ne peux pas basculer directement ce filtre, il se règle dans la page Éclairage nocturne de Windows."
        if r == "batterie":
            import jarvis_local
            texte = jarvis_local._batterie()
            if not texte or "pas de batterie" in texte:
                return False, "Windows ne me fournit pas de niveau de batterie sur ce PC."
            return True, texte
        if r == "mode_nuit":
            return _mode_nuit(a)
        if r in ("wifi", "bluetooth"):
            return _radio(r, a)
        return {"son": _son, "luminosite": _luminosite, "affichage": _affichage,
                "alimentation": _alimentation}[r](a, v)
    except Exception:
        return False, "Je ne peux pas confirmer ce réglage car Windows ou le périphérique ne répond pas comme prévu."
