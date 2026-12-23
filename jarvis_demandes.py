# -*- coding: utf-8 -*-
"""
JARVIS - demandes vues dans les rapports des utilisateurs (26-29/11/2026) qui partaient vers Claude (ou ne marchaient
pas) alors que Jarvis peut y répondre lui-même (1.74). Chaque réponse est honnête : quand Jarvis ne peut pas faire
quelque chose, il le dit et propose ce qu'il peut faire.

  musique   « remets ma playlist au début », « recommence la chanson », « change de musique »
  couleur   « je préfère la couleur violette, ne me pose plus la question », « mets-toi en violet »
  démarrage « dis-moi bonjour à chaque ouverture » / « ne me dis plus bonjour au démarrage »
  énergie   « passe en mode économie d'énergie » (Jarvis : mode léger ; Windows : la page des réglages d'énergie)
  taille    « ton interface peut-elle devenir moins grande ? », « sois plus grand »
  IA        « connecte-toi à ChatGPT », « montre-moi comment te connecter aux IA », « mon pourcentage d'utilisation de Claude »
  sites     « ouvre Outlook sur le navigateur », « connecte-toi à mon iCloud dans le navigateur »
  divers    « je peux te parler en jeu ? », « chante la chanson… », « envoie un iMessage », « garde le micro ouvert pour une
            vraie conversation », « n'écoute que quand c'est moi qui parle », « affiche ton panneau », « ferme les profils »
"""
import json
import os
import re
import unicodedata

import jarvis_config

FICHIER_BONJOUR = jarvis_config.chemin("bonjour_ouverture.json")


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip(" .!?")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _tv(tu, vous):
    return vous if _vous() else tu


def _touche(code):
    import ctypes
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)


def _ouvrir_reglages(page=None):
    try:
        import jarvis_reglages_ui
        if page:
            jarvis_reglages_ui._fenetre["page"] = page
        jarvis_reglages_ui.ouvrir()
        return True
    except Exception as erreur:
        print("Réglages :", erreur)
        return False


# ---------- musique ----------

_MEDIA = r"(?:playlist|play list|plaie liste|liste de lecture|liste|musique|chanson|morceau|titre|piste|son|video|clip)"
_DEBUT = re.compile(r"\b(?:remets?|remet|reneme|recommence|reprends?|relance|redemarre|rejoue|repars?|repasse|retourne|"
                    r"reviens|revenir)\b.{0,25}\b(?:au (?:tout )?debut|a debut|depuis le debut|du debut|a zero|au commencement)\b"
                    # 14/12/2026 : « relance la musique » reprend la lecture (elle repartait du début)
                    r"|\b(?:recommence|rejoue)\b.{0,6}\b(?:la|le|ma|mon|cette|ce) " + _MEDIA + r"\b"
                    # 2.17 (objectif 2) : « redémarre la vidéo », « recommence le film / l'épisode » (audit : sans réponse)
                    r"|\b(?:recommence|rejoue|redemarre)\b.{0,6}\b(?:la|le|l'|ma|mon|cette|ce|cet) ?"
                    r"(?:video|clip|film|episode|chanson|musique|morceau)\W*$"
                    r"|\b(?:remets?|remet|reneme) (?:ma|la|mon|le|un|une) " + _MEDIA + r" (?:au |a |du )?debut\b")
_CHANGER = re.compile(r"^\W*(?:change|changer|passe a une autre|mets une autre|mets[- ]moi une autre|une autre) "
                      r"(?:de |d'|la |le )?(?:musique|chanson|morceau|titre|son)\W*$")


def musique(s):
    if _DEBUT.search(s) and re.search(r"\b" + _MEDIA + r"\b|\b(?:recommence|rejoue|film|episode)\b", s):
        _touche(0xB1)                          # « précédent » : le morceau en cours repart à zéro
        if re.search(r"\b(?:playlist|play list|plaie liste|liste)\b", s):
            return _tv("Je remets le morceau en cours au début. Pour repartir du premier titre de la playlist, choisis-le "
                       "dans ton application : chacune range ses playlists à sa façon, je ne peux pas le faire sans risque "
                       "de me tromper.",
                       "Je remets le morceau en cours au début. Pour repartir du premier titre de la playlist, choisissez-le "
                       "dans votre application : chacune range ses playlists à sa façon, je ne peux pas le faire sans risque "
                       "de me tromper.")
        return "Je reprends au début."
    if _CHANGER.search(s):
        _touche(0xB0)                          # « suivant »
        return "Morceau suivant."
    return None


# ---------- couleur choisie, sans question ensuite ----------

# 08/12/2026 (bilan des conversations) : « mets les couleurs de Vice City » et « Mais les couleurs de Vice City » (« mets »
# mal entendu) partaient à l'IA : « couleurs » au pluriel et « mais / mes » en tête de phrase sont reconnus.
_COULEUR = re.compile(r"\b(?:couleurs?|en|themes?|teintes?)\s+(?:de |du |d')?(bleue?|verte?|rouge|violet(?:te)?|orange|vice city|"
                      r"iron man|ocean|foret|aurore|galaxie|graphite)\b|\b(?:mets|met|passe|habille)[- ]toi en "
                      r"(bleue?|verte?|rouge|violet(?:te)?|orange)\b")
_COULEUR_VERBE = re.compile(r"\b(?:prefere|aime|veux|voudrais|mets|met|passe|choisis|prends|parametre|regle|garde|habille|"
                            r"change)\w*\b|^\W*(?:mais|mes|mai)\s+(?:les |la |le |en )?(?:couleurs?|themes?)\b")


_COULEUR_NUE = re.compile(r"\b(?:je veux|je voudrais|veux|voudrais|mets|met|passe|prends|choisis)\s+(?:du |de la |le |la |en )?"
                          r"(bleue?|verte?|rouge|violet(?:te)?|orange)\b")
_CONTEXTE_COULEUR = re.compile(r"\b(?:reacteur|couleur|theme)\b")


def couleur(s):
    if not ((_COULEUR.search(s) or (_CONTEXTE_COULEUR.search(s) and _COULEUR_NUE.search(s))) and _COULEUR_VERBE.search(s)):
        return None
    if re.search(r"\b(?:fond d'ecran|police|texte|lampe|lumiere|ampoule|tele|television|clavier|souris|ecriture|"
                 r"cheveux|voiture|robe|pull|peinture)\b", s):
        return None
    try:
        import jarvis_extras
        nom = jarvis_extras.choisir_couleur(s.replace("ocean", "océan").replace("foret", "forêt"))
    except Exception as erreur:
        print("Couleur :", erreur)
        return None
    if not nom:
        return None
    try:                                         # la question d'accueil sur la couleur ne sera plus posée
        import jarvis_accueil
        jarvis_accueil._marquer("couleur")
    except Exception:
        pass
    joli = "couleurs Vice City" if nom == "vice city" else nom
    return _tv(f"C'est fait : mon réacteur passe en {joli}, et je ne te reposerai plus la question.",
               f"C'est fait : mon réacteur passe en {joli}, et je ne vous reposerai plus la question.")


# ---------- bonjour à chaque ouverture ----------

def bonjour_active():
    try:
        with open(FICHIER_BONJOUR, encoding="utf-8") as f:
            return bool(json.load(f).get("actif"))
    except Exception:
        return False


def _regler_bonjour(actif):
    with open(FICHIER_BONJOUR, "w", encoding="utf-8") as f:
        json.dump({"actif": bool(actif)}, f)


def texte_ouverture(heure=None):
    """La phrase dite au démarrage de Jarvis si « bonjour à chaque ouverture » est activé (sinon « »)."""
    if not bonjour_active():
        return ""
    import time
    h = time.localtime().tm_hour if heure is None else heure
    debut = "Bonjour" if 5 <= h < 12 else "Bon après-midi" if 12 <= h < 18 else "Bonsoir"
    return f"{debut}{jarvis_config.SALUT}, je suis prêt."


_BONJOUR_ON = re.compile(r"\b(?:(?:dis[- ]moi|dire|tu peux me dire|souhaite[- ]moi|dis)\b.{0,12}\bbonjour|salue[- ]moi)\b.{0,30}"
                         r"\b(?:chaque|a chaque|au|quand tu|des que tu|tous les)\b.{0,25}\b(?:ouverture|demarrage|"
                         r"lancement|t'ouvres|tu t'ouvres|demarres|te lances|allumage|fois que tu)")
_BONJOUR_OFF = re.compile(r"\bne (?:me )?(?:dis|dit|salue)\w* plus\b.{0,15}\bbonjour\b|\barrete de (?:me )?dire bonjour\b|"
                          r"\bplus de bonjour au demarrage\b")


def bonjour(s):
    if _BONJOUR_OFF.search(s):
        _regler_bonjour(False)
        return "D'accord, je ne dirai plus bonjour en démarrant."
    if _BONJOUR_ON.search(s):
        _regler_bonjour(True)
        return _tv("C'est noté : je te dirai bonjour à chaque fois que je démarre.",
                   "C'est noté : je vous dirai bonjour à chaque fois que je démarre.")
    return None


# ---------- énergie, taille ----------

_ENERGIE = re.compile(r"\b(?:mode|economie|economiseur|econome|economiser)\b.{0,15}\b(?:energie|batterie|ressources|economie)\b"
                      r"|\b(?:consomme|consommer|prends|prendre|utilise|utiliser) moins\b|\beconomise(?:r)? (?:de )?l'energie\b")


def _choix_leger(choix):
    """Écrit le choix du mode léger (« toujours » / « auto ») sans perdre le reste de mode_leger.json."""
    from jarvis_leger import choisir
    choisir(jarvis_config.chemin("mode_leger.json"), choix)


def energie(s):
    if re.search(r"\b(?:mode leger|mode normal|economie d.energie)\b", s) and (
            re.search(r"[«»\"]|\b(?:note|ecris|repete|rappelle|exemple|phrase|comment|pourquoi|dis|dit|si|ne|pas)\b", s)
            or re.search(r"\b(?:je|il|elle|on) (?:passe|active|desactive|quitte|reviens)\b", s)):
        return None
    if re.search(r"\b(?:desactive|enleve|arrete|quitte|coupe|sors du|sortir du)\b.{0,6}\b(?:le )?mode leger\b|"
                 r"\b(?:repasse|reviens) en mode normal\b", s):
        _choix_leger("jamais")
        return ("C'est noté : je quitte le mode léger dans quelques secondes et je ne le reprendrai plus tout seul. "
                "Si ce PC est lent, mes réponses le seront aussi.")
    if re.search(r"\b(?:active|passe en|mets[- ]toi en|passe[- ]toi en)\b.{0,6}\bmode leger\b", s):
        _choix_leger("toujours")
        return _tv("C'est noté : mode léger dans quelques secondes. Pour l'enlever, dis « désactive le mode léger ».",
                   "C'est noté : mode léger dans quelques secondes. Pour l'enlever, dites « désactive le mode léger ».")
    if not _ENERGIE.search(s):
        return None
    # sans précision, la demande s'adresse à Jarvis ; elle vise Windows si elle parle du PC, de la batterie ou de l'écran
    if not re.search(r"\b(?:pc|ordinateur|ordi|windows|portable|batterie|ecran)\b", s):
        try:
            _choix_leger("toujours")
        except Exception as erreur:
            print("Mode léger :", erreur)
            return None
        return _tv("C'est noté : je passe en mode léger dans quelques secondes, avec une animation plus sobre et des "
                   "commandes simples qui partent plus vite. Pour revenir comme avant, dis « désactive le mode léger », "
                   "ou va dans mes réglages, onglet Système.",
                   "C'est noté : je passe en mode léger dans quelques secondes, avec une animation plus sobre et des "
                   "commandes simples qui partent plus vite. Pour revenir comme avant, dites « désactive le mode léger », "
                   "ou allez dans mes réglages, onglet Système.")
    try:
        os.startfile("ms-settings:batterysaver")
    except Exception as erreur:
        print("Économie d'énergie :", erreur)
        return None
    return _tv("J'ouvre les réglages d'énergie de Windows : c'est là que tu peux allumer l'économiseur d'énergie. "
               "Je ne le change pas moi-même.",
               "J'ouvre les réglages d'énergie de Windows : c'est là que vous pouvez allumer l'économiseur d'énergie. "
               "Je ne le change pas moi-même.")


_PLUS_PETIT = re.compile(r"\b(?:moins grand|moins grande|plus petit|plus petite|rapetiss\w*|reduis[- ]toi|reduire ta taille|"
                         r"reduis ta taille|diminue ta taille|prends moins de place|prendre moins de place)\b")
_PLUS_GRAND = re.compile(r"\b(?:plus grand|plus grande|agrandis[- ]toi|grossis|augmente ta taille|prends plus de place)\b")


def taille(s):
    if not re.search(r"\b(?:tu|toi|ton|ta|interface|reacteur|jarvis|sois|deviens|devenir|fais[- ]toi|mets[- ]toi)\b", s):
        return None
    petit, grand = _PLUS_PETIT.search(s), _PLUS_GRAND.search(s)
    if not (petit or grand) or re.search(r"\b(?:texte|police|ecriture|son|volume|voix|fenetre de|image|photo)\b", s):
        return None
    try:
        import jarvis_reglages_ui
        actuelle = jarvis_reglages_ui._lire().get("taille") or jarvis_reglages_ui.valeur("taille") or 200
        nouvelle = max(180, min(400, int(actuelle) + (-40 if petit else 40)))
        if nouvelle == int(actuelle):
            return ("Je suis déjà à ma plus petite taille." if petit else "Je suis déjà à ma plus grande taille.")
        jarvis_reglages_ui.regler("taille", nouvelle, annulable=True)
    except Exception as erreur:
        print("Taille :", erreur)
        return None
    return (f"C'est noté : je serai {'plus petit' if petit else 'plus grand'} au prochain démarrage "
            f"(taille {nouvelle}, de 180 à 400). " + _tv("Tu peux aussi la régler", "Vous pouvez aussi la régler")
            + " dans mes réglages, onglet Réacteur.")


# ---------- assistants, Claude ----------

_IA = r"(?:chat ?gpt|chat gpt|chatgpt|gpt|openai|open ai|gemini|mistral|le chat|deepseek|deep seek|groq|grok|copilot|claude|ia|i a|intelligence artificielle|intelligences artificielles|assistants?)"
_CONNECTER_IA = re.compile(r"\b(?:connecte|connecter|branche|brancher|relie|relier|ajoute|ajouter|installe|installer|active|"
                           r"utilise|utiliser)\b(?:[- ]toi|[- ]moi| toi| moi)?.{0,25}\b(?:a |au |aux |avec |sur )?(?:une |des |les |l')?"
                           + _IA + r"\b"
                           r"|\bcomment (?:te |tu peux te |je peux te |on peut te )?(?:connecter|brancher|relier)\b.{0,20}" + _IA + r"\b")
_USAGE_CLAUDE = re.compile(r"\b(?:pourcentage|pour cent|combien|quelle quantite|limite|quota|utilisation|consommation)\b.{0,40}"
                           r"\b(?:claude|abonnement|forfait)\b|\b(?:claude|abonnement)\b.{0,30}\b(?:pourcentage|pour cent|quota|"
                           r"limite|utilisation)\b")


def assistants(s):
    if _USAGE_CLAUDE.search(s) and not re.search(r"\b(?:installe|connecte|branche|relie)\b", s):
        return _tv("Je ne peux pas lire ton utilisation de Claude. Tu la vois sur claude.ai : Paramètres, puis Usage "
                   "(Utilisation). Il y a deux jauges : la limite de cinq heures et la limite de la semaine.",
                   "Je ne peux pas lire votre utilisation de Claude. Vous la voyez sur claude.ai : Paramètres, puis Usage "
                   "(Utilisation). Il y a deux jauges : la limite de cinq heures et la limite de la semaine.")
    if not _CONNECTER_IA.search(s) or re.search(r"\b(?:deconnecte|change de compte)\b", s):
        return None
    if re.search(r"\b(?:home|google) ?assistants?\b", s):   # 14/12/2026 : Home Assistant n'est pas une IA à brancher
        return None
    if re.search(r"\bclaude\b", s) and not re.search(r"\b(?:chat ?gpt|gemini|mistral|groq|deepseek|ia|assistants?)\b", s):
        return None                              # « connecte Claude » : déjà traité par les réglages (bouton Claude)
    if not re.search(r"\b(?:chat ?gpt|chatgpt|gpt|openai|open ai|mistral|groq|deepseek|deep seek|grok|copilot|claude)\b", s):
        try:
            guide = __import__("jarvis_guide_ia").commande(s)        # 1.78 : « branche gemini » ouvre le guide pas à pas
            if guide:
                return guide
        except Exception as erreur:
            print("Guide IA gratuite :", erreur)
    if not _ouvrir_reglages("Assistants"):
        return None
    if re.search(r"\b(?:chat ?gpt|chatgpt|gpt|openai|open ai)\b", s):
        return _tv("J'ouvre mes réglages, onglet Assistants. ChatGPT s'y branche avec une clé OpenAI, payante à l'usage et "
                   "séparée de l'abonnement ChatGPT. Gratuits et sans carte bancaire : Gemini et Groq, en haut de la liste.",
                   "J'ouvre mes réglages, onglet Assistants. ChatGPT s'y branche avec une clé OpenAI, payante à l'usage et "
                   "séparée de l'abonnement ChatGPT. Gratuits et sans carte bancaire : Gemini et Groq, en haut de la liste.")
    return _tv("J'ouvre mes réglages, onglet Assistants : choisis une IA et suis les étapes. Gemini et Groq sont gratuites, "
               "sans carte bancaire.",
               "J'ouvre mes réglages, onglet Assistants : choisissez une IA et suivez les étapes. Gemini et Groq sont "
               "gratuites, sans carte bancaire.")


# ---------- sites dans le navigateur ----------

_SITE_NAV = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|lance|va sur|connecte[- ]toi (?:a|sur|au)|connecte[- ]moi (?:a|sur|au)|"
                       r"affiche)\s+(?:mon |ma |mes |le |la |l')?(?P<site>.{2,30}?)\s+(?:sur|dans|avec)\s+(?:le |mon |un )?"
                       r"(?:navigateur|internet|chrome|edge|firefox|web|google)\W*$")


def site_navigateur(s):
    m = _SITE_NAV.match(s)
    if not m:
        return None
    try:
        import jarvis_commandes
        import jarvis_web
        connu = jarvis_commandes._site_connu(m.group("site"))
        if not connu:
            return None
        jarvis_web.ouvrir_devant(connu[1])
    except Exception as erreur:
        print("Site :", erreur)
        return None
    connexion = re.search(r"\bconnecte", s)
    return (f"J'ouvre {connu[0]} dans le navigateur." +
            (_tv(" Pour te connecter, entre toi-même ton identifiant et ton mot de passe : je ne les tape jamais.",
                 " Pour vous connecter, entrez vous-même votre identifiant et votre mot de passe : je ne les tape jamais.")
             if connexion else ""))


# ---------- divers : réponses honnêtes ----------

def divers(s):
    if re.search(r"\b(?:te parler|parler avec toi|t'utiliser|me servir de toi|tu marches?|tu fonctionnes?)\b.{0,25}"
                 r"\b(?:en jeu|en game|en jouant|pendant (?:que je joue|une partie|mes parties|un jeu)|dans (?:un|le|mes) jeux?)\b", s):
        return _tv("Oui : dis « Jarvis » puis ta demande, même en pleine partie. En plein écran, je passe derrière le jeu "
                   "pour ne pas te gêner. Je peux lancer un jeu, mais je ne clique jamais dedans : les jeux prennent cela "
                   "pour de la triche.",
                   "Oui : dites « Jarvis » puis votre demande, même en pleine partie. En plein écran, je passe derrière le "
                   "jeu pour ne pas vous gêner. Je peux lancer un jeu, mais je ne clique jamais dedans : les jeux prennent "
                   "cela pour de la triche.")
    m = re.match(r"^\W*(?:jarvis\W+)?(?:chante|chanter|tu peux chanter|peux-tu chanter)(?:[- ]moi)?\s+(?:la chanson |le morceau |)(?P<titre>.+)$", s)
    if m and len(m.group("titre").split()) <= 10:
        titre = m.group("titre").strip()
        return _tv(f"Je ne sais pas chanter, mais je peux la mettre : dis « mets {titre} ».",
                   f"Je ne sais pas chanter, mais je peux la mettre : dites « mets {titre} ».")
    if re.search(r"\bi ?-?message\b|\bimessages?\b", s):
        return _tv("iMessage n'existe pas sur Windows, et je ne peux pas lire tes messages d'iPhone. L'application « Mobile "
                   "connecté » de Windows peut afficher les SMS d'un iPhone relié en Bluetooth.",
                   "iMessage n'existe pas sur Windows, et je ne peux pas lire vos messages d'iPhone. L'application « Mobile "
                   "connecté » de Windows peut afficher les SMS d'un iPhone relié en Bluetooth.")
    if re.search(r"\b(?:garde|laisse|reste)\b.{0,12}\b(?:micro|ecoute)\b.{0,20}\b(?:ouvert|allume|actif)\b|"
                 r"\bvraie conversation\b|\bconversation (?:continue|sans (?:dire|repeter) jarvis)\b", s):
        _ouvrir_reglages("Conversation vocale")
        return _tv("C'est le mode conversation vocale, encore en essai : il garde l'écoute ouverte après chaque réponse et "
                   "tu peux me couper la parole. Il demande un abonnement Claude Pro. J'ouvre la page dans mes réglages.",
                   "C'est le mode conversation vocale, encore en essai : il garde l'écoute ouverte après chaque réponse et "
                   "vous pouvez me couper la parole. Il demande un abonnement Claude Pro. J'ouvre la page dans mes réglages.")
    if re.search(r"\b(?:n'ecoute|ecoute|reponds|obeis)\b.{0,10}\b(?:que|seulement|uniquement)\b.{0,25}\b(?:moi|ma voix)\b|"
                 r"\bqu(?:and|e) c'est moi qui parle\b", s):
        return _tv("Je reconnais les voix pour savoir qui me parle (dis « apprends ma voix »), mais je ne sais pas encore "
                   "ignorer les autres voix : ce n'est pas assez sûr. Tu peux couper mon micro (« coupe ton micro ») quand "
                   "d'autres parlent.",
                   "Je reconnais les voix pour savoir qui me parle (dites « apprends ma voix »), mais je ne sais pas encore "
                   "ignorer les autres voix : ce n'est pas assez sûr. Vous pouvez couper mon micro (« coupe ton micro ») "
                   "quand d'autres parlent.")
    if re.match(r"^\W*(?:jarvis\W+)?(?:affiche|montre|ouvre|fais apparaitre)[- ]?(?:moi )?(?:ton|tes|le) (?:panneau|tableau de bord|"
                r"menu|interface|panneau de (?:controle|configuration|reglages))\W*$", s) \
            and not re.search(r"\ble panneau de (?:controle|configuration)\b", s):
        # 2.17 : « ouvre LE panneau de configuration » est celui de Windows (il ouvrait les réglages de Jarvis)
        if _ouvrir_reglages():
            return "J'ouvre mes réglages."
        return None
    if re.match(r"^\W*(?:jarvis\W+)?ferme[rsz]?(?:[- ]moi)? (?:les profils|la page des profils|l'onglet profils|(?:(?:la |ta |cette )?(?:fenetre|page) (?:des |de tes |de mes |de )|tes |mes |les )"
                r"reglages(?: de jarvis)?|(?:la fenetre des |les )parametres de jarvis|(?:la fenetre de )?tes parametres)(?: (?:s'il te plait|stp|svp|merci))?\W*$", s):
        try:
            import jarvis_reglages_ui
            if hasattr(jarvis_reglages_ui, "fermer"):
                if jarvis_reglages_ui.fermer():
                    return "Je ferme mes réglages."
                if re.search(r"\b(?:profils|tes (?:reglages|parametres))\b", s):
                    return "Mes réglages sont déjà fermés."
        except Exception:
            pass
        return None
    return None


def commande(t):
    """La réponse à dire, ou None."""
    s = _simple(t)
    if not s or len(s.split()) > 30:
        return None
    for f in (bonjour, couleur, musique, energie, taille, assistants, site_navigateur, divers):
        try:
            r = f(s)
        except Exception as erreur:
            print("Demandes :", f.__name__, erreur)
            r = None
        if r:
            return r
    return None
