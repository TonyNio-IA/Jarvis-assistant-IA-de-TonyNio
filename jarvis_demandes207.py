# -*- coding: utf-8 -*-
"""Demandes vues sur le Drive après la 2.06 (06/12/2026, PC 1716b1, 921d80, da06b9), traitées par Jarvis lui-même au
lieu de partir vers l'IA (ou de rester sans réponse sur un PC sans assistant). Chaque demande est ramenée à une
commande que Jarvis connaît déjà ; rien de nouveau n'est fait sur le PC.

- « vas dans mes photos », « montre-moi mes photos »   -> le dossier Images de Windows
- « entre dans mon WhatsApp », « va dans Spotify »      -> « ouvre WhatsApp »… (seulement si Jarvis le trouve)
- « ouvre-moi tes paramettre » (mal écrit ou mal entendu) -> les réglages de Jarvis
- « branche » tout seul                                  -> comment brancher une IA gratuite
- « désactive Jarvis », « désactive-toi »                -> Jarvis se met en veille et dit comment l'arrêter
- « vérifie / teste mon micro », « tu n'écoutes pas »    -> les réponses habituelles sur le micro
- « Jarvis, Chrome. » (le nom d'une application seul)    -> l'ouvrir, seulement si c'est une application ou un site
  connu, et seulement quand aucune autre commande n'a compris la phrase (voir nom_seul)."""
import re
import threading

_local = threading.local()
_DEBUT = r"^\W*(?:jarvis\W+)?(?:(?:est-ce que tu peux|tu peux|peux-tu|pourrais-tu|s'il te pla[iî]t)\s+)?"
_FIN = r"(?:\W+(?:jarvis|s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp))?\W*$"

_PHOTOS = re.compile(_DEBUT + r"(?:va|vas|aller|allez|entre|entrer|rentre|rentrer|ouvre|ouvrir|ouvres|ouvrez|affiche|afficher|"
                     r"montre|montrer|montrez|lance)(?:[- ]moi)?\s+(?:dans\s+|sur\s+)?"
                     r"(?:mes|mon dossier(?: de| des)?|le dossier(?: de| des)?(?: mes)?|ma galerie(?: de| des)?|"
                     r"mon album(?: de| des)?|mes albums(?: de| des)?)\s*(?:photos?|images?)" + _FIN)
_ENTRE_DANS = re.compile(_DEBUT + r"(?:entre|entrer|rentre|rentrer|va|vas|aller|allez)\s+dans\s+(?:mon |ma |mes |le |la |l'|l )?"
                         r"(?P<nom>[a-z0-9àâäéèêëîïôöùûüç][\w' +.-]{1,30}?)" + _FIN)
_PARAMETRES = re.compile(_DEBUT + r"(?:ouvre|ouvres|ouvrez|ouvrir|affiche|montre|va dans|vas dans|entre dans|aller dans)"
                         r"(?:[- ](?:moi|nous))?\s+(?:tes|vos|ses)\s+(?:param\w*|r[eé]gl\w*)(?: de jarvis)?" + _FIN)
_BRANCHE_SEUL = re.compile(r"^\W*(?:jarvis\W+)?(?:branche|branches|brancher|branchez|branche[- ]toi|branche[- ]moi)" + _FIN)
# (« branche une IA » garde sa réponse habituelle : la page Assistants s'ouvre)
_DESACTIVE = re.compile(r"^\W*(?:jarvis\W+)?(?:d[eé]s+activ\w*|d[eé]s+active[sz]?)(?:[- ](?:toi|vous))?"
                        r"(?:\s+(?:jarvis|toi|toi[- ]m[eê]me))?" + _FIN)
_MICRO_VERIFIER = re.compile(r"\b(?:v[eé]rifi\w*|test\w*|contr[oô]l\w*|regard\w*|essa\w*)\b.{0,30}\bmicr\w*"
                             r"|\bmicr\w*\b.{0,20}\b(?:fonctionne|marche)\w*\s*(?:bien|pas|ou pas|encore)?\W*$")
_PAS_ENTENDU = re.compile(r"\btu\s+(?:ne\s+|n')?(?:m'|me\s+)?(?:[eé]coute\w*|entend\w*)\s+pas\b"
                          r"|\bje (?:te )?parle\b.{0,20}\btu\s+(?:ne\s+|n')?(?:me\s+)?r[eé]pond\w*\s+pas\b")
_PAS_DES_APPLIS = ("photos", "photo", "images", "image", "musique", "meteo", "heure", "date", "volume", "son", "micro",
                   "parametres", "reglages", "rappels", "minuteur", "alarme", "alarmes", "actualites", "infos",
                   "jarvis", "toi", "moi", "rien", "oui", "non", "la", "le", "les")


def _tu(a, b):
    try:
        import jarvis_caractere
        return b if jarvis_caractere.vouvoie() else a
    except Exception:
        return a


def _relance(relancer, phrase):
    """Fait traiter la phrase connue par les commandes habituelles (sans repasser ici)."""
    if relancer is None:
        return None
    _local.profondeur = getattr(_local, "profondeur", 0) + 1
    try:
        return relancer(phrase)
    finally:
        _local.profondeur -= 1


def _trouvee(reponse):
    """Vrai si la commande « ouvre X » a vraiment trouvé quelque chose (pas « je ne trouve pas »)."""
    texte = str(reponse or "")
    return bool(texte) and not re.match(r"\W*(?:je ne trouve|je n'ai rien trouv|je n'ai pas trouv|quel |quelle |"
                                        r"j'ai trouv[eé] \d+ r[eé]sultats)", texte, re.I)


# ---------- 06/12/2026 (soir) : Centre de contrôle et questionnaires ----------
# (« combien consomme une voiture » ou « tu es au courant » ne sont pas pour ici : il faut l'électricité, les watts,
#  ou le PC / « je » à côté de « consomme »)
_ELECTRICITE = re.compile(r"\b(?:combien|quelle|quel|est-ce que)\b.{0,40}\b(?:watts?|kilowatts?|kwh|[ée]lectricit[ée]|"
                          r"courant [ée]lectrique|puissance [ée]lectrique)\b"
                          r"|\bconsommation (?:[ée]lectrique|d'[ée]lectricit[ée]|en watts?)\b"
                          r"|\b(?:je|j'|mon (?:pc|ordi\w*)|le pc|l'ordinateur|mon ordinateur|ce pc)\b.{0,12}\bconsomm\w*\b"
                          r".{0,25}\b(?:combien|maintenant|en ce moment|actuellement)\b"
                          r"|\bcombien\b.{0,12}\b(?:je|j'|mon (?:pc|ordi\w*)|le pc|ce pc|l'ordinateur|mon ordinateur)\b.{0,12}"
                          r"\bconsomm\w*")
_ELECTRICITE_JARVIS = re.compile(r"\b(?:tu consomm\w*|jarvis consomm\w*|ta consommation|consommation de jarvis|"
                                 r"m[ée]moire|processeur|ram)\b")
_MICRO_OK_PAS_ENTENDU = re.compile(
    r"\bmicr\w*\b.{0,40}\b(?:ok|fonctionne\w*|marche\w*|bon|nickel|parfait)\b.{0,60}"
    r"\b(?:entend\w*|[ée]coute\w*|vient de toi|c'est toi|de ton c[oô]t[ée])\b"
    r"|\b(?:tu devrais|tu dois) m'entendre\b"
    r"|\btu (?:ne )?m'entends? (?:toujours|encore) pas\b"
    r"|\b(?:r[ée]sous|r[ée]soudre|r[ée]gle|r[ée]gler|corrige|corriger|r[ée]pare|r[ée]parer)\b.{0,25}"
    r"\b(?:souci|probl[èe]me|soucis|bug)\b.{0,15}\bmicr\w*"
    r"|\bo[uù]\b.{0,30}\b(?:tes|vos|les) (?:r[ée]glages|param[eè]tres)\b.{0,25}\bmicr\w*")
_CONTROLE_TOTAL = re.compile(r"\bcontr[oô]le\w* (?:total|totalement|complet|compl[eè]tement|entier|enti[eè]rement)\b"
                             r"|\b(?:prendre|prends|prenne|prennes|avoir|ait|aies)\b.{0,10}\b(?:le )?contr[oô]le\b.{0,20}"
                             r"\b(?:de (?:mon|mes|ton|notre) (?:pc|ordi\w*|machine)|du pc|de l'ordinateur)\b")
_MAILS_GRATUITS = re.compile(r"\b(?:g ?mail|mails?|messagerie|bo[iî]te mail|agenda|calendrier)\b.{0,60}"
                             r"\b(?:gratuit\w*|payant\w*|payer|abonnement|claude)\b"
                             r"|\b(?:gratuit\w*|payant\w*|abonnement)\b.{0,60}\b(?:g ?mail|mails?|messagerie|agenda|calendrier)\b")


def _estimation_watts():
    """(bas, haut, portable) : une estimation, en watts, de la consommation du PC en ce moment."""
    import psutil
    try:
        portable = psutil.sensors_battery() is not None
    except Exception:
        portable = False
    charge = psutil.cpu_percent(interval=0.5) / 100.0
    repos, plein = (8, 45) if portable else (45, 180)
    milieu = repos + (plein - repos) * charge
    return max(repos, int(milieu * 0.8)), int(milieu * 1.25) + 5, portable


def _demandes_0612(t, relancer):
    # 14/12/2026 (PC fca49c) : « ouvre le site Shelly pour voir ma consommation électrique » parle de la maison, pas du PC
    if _ELECTRICITE.search(t) and not _ELECTRICITE_JARVIS.search(t) and not re.search(
            r"\b(?:sites?|shell?[yi]e?|linky|compteur|maison|edf|enedis|engie|factures?|application|appli)\b", t, re.I):
        try:
            bas, haut, portable = _estimation_watts()
        except Exception:
            return None
        quoi = "un portable" if portable else "un PC fixe"
        return _tu(f"Je ne peux pas mesurer l'électricité directement, mais pour {quoi} comme le tien, avec ce qu'il fait "
                   f"en ce moment, c'est environ {bas} à {haut} watts. Pour le chiffre exact, il faut une prise wattmètre "
                   f"entre la prise murale et le PC. Pour ma propre consommation de mémoire et de processeur, demande : "
                   f"combien tu consommes.",
                   f"Je ne peux pas mesurer l'électricité directement, mais pour {quoi} comme le vôtre, avec ce qu'il fait "
                   f"en ce moment, c'est environ {bas} à {haut} watts. Pour le chiffre exact, il faut une prise wattmètre "
                   f"entre la prise murale et le PC. Pour ma propre consommation de mémoire et de processeur, demandez : "
                   f"combien tu consommes.")
    if _MICRO_OK_PAS_ENTENDU.search(t) and len(t.split()) <= 30:
        import jarvis_local
        diagnostic = jarvis_local._diagnostic_capture()
        if "faible" in diagnostic or "coupée" in diagnostic:
            return diagnostic
        debut = _tu("Ton micro marche : c'est donc mon écoute qu'il faut régler. ",
                    "Votre micro marche : c'est donc mon écoute qu'il faut régler. ")
        suite = _relance(relancer, "règle ton micro")
        conseils = _tu(" Après, dis Jarvis, attends le bip, puis parle normalement. Si je comprends mal certains mots, "
                       "dis : apprends ma voix.",
                       " Après, dites Jarvis, attendez le bip, puis parlez normalement. Si je comprends mal certains mots, "
                       "dites : apprends ma voix.")
        if suite:
            return debut + suite + conseils
        return debut + _tu("Dis : règle ton micro, et je mesure le bruit de la pièce pour choisir la bonne sensibilité. "
                           "Tu la trouves aussi dans mes réglages, page Son.",
                           "Dites : règle ton micro, et je mesure le bruit de la pièce pour choisir la bonne sensibilité. "
                           "Vous la trouvez aussi dans mes réglages, page Son.") + conseils
    if _CONTROLE_TOTAL.search(t):
        return _tu("Je ne prends pas le contrôle total du PC, pour ta sécurité : chaque action passe par une commande "
                   "précise, que tu peux voir. Mais je sais déjà beaucoup faire : ouvrir et fermer les applications et les "
                   "sites, ranger les fenêtres, régler le son, la luminosité, le wifi et le Bluetooth, chercher un fichier, "
                   "faire une capture d'écran, verrouiller, mettre en veille ou éteindre le PC, et enchaîner tout ça dans "
                   "des routines. Dis : qu'est-ce que tu sais faire, pour la liste complète.",
                   "Je ne prends pas le contrôle total du PC, pour votre sécurité : chaque action passe par une commande "
                   "précise, que vous pouvez voir. Mais je sais déjà beaucoup faire : ouvrir et fermer les applications et "
                   "les sites, ranger les fenêtres, régler le son, la luminosité, le wifi et le Bluetooth, chercher un "
                   "fichier, faire une capture d'écran, verrouiller, mettre en veille ou éteindre le PC, et enchaîner tout "
                   "ça dans des routines. Dites : qu'est-ce que tu sais faire, pour la liste complète.")
    if _MAILS_GRATUITS.search(t) and len(t.split()) <= 35:
        return _tu("Les mails et l'agenda marchent gratuitement avec moi, sans Claude et sans abonnement, Gmail compris. "
                   "Pour les mails, dis : relie mes mails, et suis les étapes de la fenêtre ; Google demande un mot de passe "
                   "d'application, la fenêtre explique comment l'obtenir. Pour l'agenda Google, dis : relie mon agenda, "
                   "et colle le lien privé de ton agenda.",
                   "Les mails et l'agenda marchent gratuitement avec moi, sans Claude et sans abonnement, Gmail compris. "
                   "Pour les mails, dites : relie mes mails, et suivez les étapes de la fenêtre ; Google demande un mot de "
                   "passe d'application, la fenêtre explique comment l'obtenir. Pour l'agenda Google, dites : relie mon "
                   "agenda, et collez le lien privé de votre agenda.")
    return None


def commande(t, relancer=None):
    """La réponse de Jarvis, ou None. t : la demande déjà nettoyée (_propre)."""
    if getattr(_local, "profondeur", 0) or not t:
        return None
    t = t.lower().replace("’", "'").strip()
    try:                                              # ENT, Pronote et sites retenus (jarvis_sites_perso, 06/12/2026)
        import jarvis_sites_perso
        reponse = jarvis_sites_perso.commande(t)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Sites personnels :", erreur)
    try:                                              # 2.18 : compréhension locale (années 80, fermer, ton application, micro…)
        import jarvis_demandes218
        reponse = jarvis_demandes218.commande(t, relancer)
        if reponse:
            return reponse
    except Exception as erreur:
        print("Demandes 2.18 :", type(erreur).__name__, erreur)
    reponse = _demandes_0612(t, relancer)
    if reponse:
        return reponse
    if _PHOTOS.match(t):
        return _relance(relancer, "ouvre mon dossier photos")
    if re.fullmatch(r"(?:jarvis[ ,]+)?(?:peux[- ]tu|tu peux|pouvez[- ]vous|pourrais[- ]tu) red[ée]marrer[ ?.!]*", t):
        return "Que faut-il redémarrer ? Jarvis, l’ordinateur ou une application ? Je n’ai rien lancé."
    if _PARAMETRES.match(t) or re.fullmatch(r"(?:jarvis[ ,]+)?(?:param[eè]tres?|r[ée]glages?)[.!?]*", t):
        return _relance(relancer, "ouvre tes paramètres")
    if _BRANCHE_SEUL.match(t):
        return _tu("Tu veux brancher une IA gratuite ? Dis : branche Gemini, et je te guide pas à pas. "
                   "Pour voir tous les assistants, dis : ouvre les assistants.",
                   "Vous voulez brancher une IA gratuite ? Dites : branche Gemini, et je vous guide pas à pas. "
                   "Pour voir tous les assistants, dites : ouvre les assistants.")
    if _DESACTIVE.match(t):
        return _relance(relancer, "mets-toi en pause")
    if re.search(r"\bmicr\w*", t) and _MICRO_VERIFIER.search(t):
        return _relance(relancer, "est-ce que mon micro fonctionne")
    if _PAS_ENTENDU.search(t) and len(t.split()) <= 20:
        return _relance(relancer, "pourquoi tu n'entends pas ce que je dis")
    m = _ENTRE_DANS.match(t)
    if m:
        nom = m.group("nom").strip(" .'")
        if nom and not re.search(r"\b(?:photos?|images?|param\w*|r[eé]glages?)\b", nom):
            reponse = _relance(relancer, "ouvre " + nom)
            if _trouvee(reponse):
                return reponse
    return None


def _simple(texte):
    try:
        from jarvis_commandes_base import _sans_accents
        return _sans_accents(texte)
    except Exception:
        return re.sub(r"[^a-z0-9]+", " ", str(texte).lower()).strip()


def _application_ou_site(nom):
    """Vrai si « nom » est une application de ce PC (menu Démarrer, Bureau, Microsoft Store) ou un site connu."""
    simple = _simple(nom)
    if not simple or simple in _PAS_DES_APPLIS or len(simple) < 3:
        return False
    if simple in ("chrome", "google chrome", "firefox", "edge", "microsoft edge", "opera", "brave", "navigateur"):
        return True
    try:
        from jarvis_commandes_base import SITES_CONNUS
        if any(re.fullmatch(motif, simple) for motif, _a, _b in SITES_CONNUS):
            return True
    except Exception:
        pass
    try:
        import jarvis_commandes
        if simple in jarvis_commandes._menu_demarrer() or simple in (jarvis_commandes._applications_store() or {}):
            return True
    except Exception:
        pass
    return False


def nom_seul(textes, relancer=None):
    """« Jarvis, Chrome. » : le nom d'une application ou d'un site, dit seul. Appelée seulement quand aucune autre
    commande n'a compris la phrase : « Jarvis, météo » garde donc sa réponse habituelle. Renvoie la réponse ou None."""
    if getattr(_local, "profondeur", 0):
        return None
    for brut in textes or []:
        if not brut:
            continue
        m = re.match(r"^\W*(?:(?:ok|hey|dis)\W+)?(?:jarvis\W+)?(?P<nom>[^\W\d_][\w' +.-]{1,30}?)(?:\W+jarvis)?\W*$", str(brut).lower())
        if not m:
            continue
        nom = m.group("nom").strip(" .'-")
        if len(nom.split()) > 3 or not _application_ou_site(nom):
            continue
        reponse = _relance(relancer, "ouvre " + nom)
        if _trouvee(reponse):
            return reponse
    return None
