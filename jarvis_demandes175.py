# -*- coding: utf-8 -*-
"""
JARVIS 1.75 - demandes vues dans les rapports des utilisateurs (29/11/2026) qui partaient vers Claude alors que
Jarvis peut répondre seul. Chaque réponse est honnête : ce que Jarvis ne peut pas faire, il le dit.

  mots de passe  refusés (« retiens mon mot de passe », « envoie mon code PIN »...) : jamais gardés, jamais envoyés
  QR / Android   « redonne le QR code », « comment je t'installe sur mon téléphone », « tu es sur le Play Store ? »
  messagerie     « ouvre ma boîte mail » -> l'application de courrier par défaut de Windows
  webcam         « ma webcam est-elle utilisée ? », « est-ce qu'on me filme ? » (lecture du registre Windows)
  nouveautés     « quoi de neuf dans cette version ? »
  Windows        « Windows est-il à jour ? » (ouvre la page : Jarvis ne peut pas le vérifier lui-même)
  configuration  « ma configuration est-elle assez bonne pour toi ? »
  réglages       « change d'assistant », « ouvre tes réglages »
  accès          « comment te donner accès à l'ordinateur », « tu peux gérer la domotique ? »
  plein écran    « mets-toi en plein écran » : parle de la fenêtre de Jarvis, pas de celle d'en face
  Google Doc     « ouvre une page Google Doc pour dicter »
  acquittements  « d'accord », « ok », « merci »... : jamais envoyés à Claude
  normaliser()   variantes de reconnaissance vocale (calculs, « qui s'appelle », « mourir » = m'ouvrir...)
"""
import os
import re
import unicodedata

import jarvis_config


def _simple(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip(" .!?,;:")


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _tv(tu, vous):
    return vous if _vous() else tu


def _reglages(page=None):
    try:
        import jarvis_demandes
        return jarvis_demandes._ouvrir_reglages(page)
    except Exception as erreur:
        print("Réglages (1.75) :", erreur)
        return False


# ---------- normalisation des phrases mal entendues ----------

_DEBUT_INUTILE = re.compile(r"^\W*(?:(?:ok|okay|bon|alors|ben|euh|eh bien|voila|bah)\b[\s,.!]*)+(?=\w)")


def normaliser(t):
    """Corrige les erreurs habituelles de la reconnaissance vocale avant le tri des commandes."""
    if not t:
        return t
    # « combien ça fait / font / fond / fais » : calculs
    t = re.sub(r"\b(?:combien|comment|combine|combiens) (?:ca )?(?:fait|fais|font|fond|fon)\b", "combien font", t)
    t = re.sub(r"\b(?:combien|comment) (?:ca|ça) (?:fait|fais|font|fond)\b", "combien font", t)
    # « 2 a plus 3 », « 2 appus 3 », « 2 aplus 3 » = 2 plus 3
    t = re.sub(r"(?<=\d) (?:a plus|à plus|appus|aplus|a plu|à plu) (?=\d)", " plus ", t)
    # « mémoire / mais moi / mes moi » entendus à la place de « mets-moi »
    t = re.sub(r"^(\W*(?:jarvis\W+)?)(?:mais moi|mes moi|memoire|mémoire)\s+(?=(?:la|le|les|un|une|ma|mon|mes|du|de la|l')\b)",
               r"\1mets-moi ", t)
    # « ouvre le dossier qui s'appelle X » -> « ouvre le dossier X »
    t = re.sub(r"\b((?:dossier|fichier|document|pdf|dossiers|fichiers))\s+(?:qui s'appelle|qui s'appel|nomme|nommé|appelé|appele|"
               r"intitulé|intitule|qui se nomme|qui porte le nom(?: de)?)\s+", r"\1 ", t)
    # « peux-tu mourir » = « peux-tu m'ouvrir »
    t = re.sub(r"\b(peux[- ]tu|tu peux|pourrais[- ]tu|est[- ]ce que tu peux)\s+mourir\b", r"\1 m'ouvrir", t)
    # « ok / bon / alors » au début d'une vraie demande
    suite = _DEBUT_INUTILE.sub("", t)
    if suite and suite != t and len(suite.split()) >= 2:
        t = suite
    return t


# ---------- mots de passe et codes secrets : jamais gardés, jamais envoyés ----------

_SECRET = (r"(?:mots? de passe|mdp|password|passe word|code secret|code pin|code puk|code confidentiel|"
           r"code de (?:ma )?carte|numero de (?:ma )?carte|carte bancaire|carte bleue|iban|rib|cryptogramme|"
           r"code de securite|code d'acces|identifiant et mot de passe)")
_VERBE_SECRET = (r"(?:retiens|retenir|retient|memorise|memoriser|souviens|souvenir|note|noter|enregistre|enregistrer|garde|"
                 r"garder|sauvegarde|sauvegarder|stocke|stocker|envoie|envoyer|donne|donner|dis|dire|lis|lire|montre|"
                 r"montrer|affiche|afficher|rappelle|rappeler|mets|metre|saisis|tape|ecris|ecrire|dicte|copie|colle)")
_PAS_SECRET = re.compile(r"\b(?:gestionnaire|oublie|reinitialis|reset|change|changer|modifier|wifi|wi-fi|box|freebox|"
                         r"voir si|verifier|solide|securise|fort|robuste|genere|generer|creer un|invente)\b")


def secrets(s):
    if not re.search(_SECRET, s) or _PAS_SECRET.search(s):
        return None
    if re.search(r"\b" + _VERBE_SECRET + r"\b", s) or re.search(r"\bmon (?:mot de passe|mdp|code (?:secret|pin)) (?:est|c'est)\b", s):
        return _tv("Je ne retiens pas les mots de passe, les codes secrets ni les numéros de carte, et je ne les envoie "
                   "à personne : c'est trop risqué. Utilise un gestionnaire de mots de passe ; je peux t'ouvrir "
                   "celui de ton navigateur si tu veux.",
                   "Je ne retiens pas les mots de passe, les codes secrets ni les numéros de carte, et je ne les envoie "
                   "à personne : c'est trop risqué. Utilisez un gestionnaire de mots de passe ; je peux vous ouvrir "
                   "celui de votre navigateur si vous voulez.")
    return None


# ---------- QR code et installation sur Android ----------

_QR = re.compile(r"\b(?:qr|q r|cu r|cuir|keur|kir|ki ar|qu'erre) ?(?:code|codes|cod)\b|\bcuir code\b|\bqr\b")
_INSTALL = re.compile(r"\b(?:installe|installer|telecharge|telecharger|mets|met|metre|ai)\b.{0,25}\b(?:sur|dans)\b.{0,15}"
                      r"\b(?:telephone|portable|mobile|tablette|android|smartphone|iphone)\b"
                      r"|\b(?:play store|google play|playstore)\b"
                      r"|\b(?:ou|comment) (?:je )?(?:te )?(?:telecharge|telecharger|installe|installer)\b.{0,30}\b(?:android|telephone|portable|tablette|iphone)\b"
                      r"|\b(?:appli|application) (?:jarvis|mobile|android)\b"
                      r"|\bjarvis (?:sur|pour) (?:android|telephone|mon telephone|mon portable|tablette|iphone|mon iphone)\b")
_QUESTION_INSTALL = re.compile(r"\b(?:comment|ou|est[- ]ce que|tu es|es[- ]tu|existe|disponible)\b")


def _qr_installation(demande):
    """Le QR est un moyen d'installer Jarvis sur mobile. Reconnaître la cible
    même si la dictée a abîmé le premier verbe, sans accepter le QR d'un tiers."""
    if demande.count(" qr ") != 1:
        return False
    avant, suite = demande.split(" qr ")
    if not re.fullmatch(r"(?:(?:peux tu|tu peux|pourrais tu) )?(?:(?:[a-z]+ moi|donne|redonne|affiche|montre|remontre|donner|montrer|afficher) )?(?:le|ce|un|ton)", avant):
        return False
    return bool(re.fullmatch(
        r"(?:que tu m'as (?:donne|montre|affiche|envoye) )?"
        r"pour (?:pouvoir )?(?:(?:t'|te )(?:installer|mettre|avoir)|(?:installer|mettre|avoir) jarvis) "
        r"sur (?:un |une |mon |ma |le |la )?(?:telephone|smartphone|tablette|portable|mobile|android|iphone)"
        r"(?: portable)?(?: android)?(?: s'il te plait)?", suite))


def android(s):
    if re.search(r"\b(?:telecommande|tele|television|chaine|netflix|youtube)\b", s):
        return None
    if _QR.search(s):
        # Un QR sans cible peut désigner Jarvis. Ne jamais substituer celui de la
        # tablette à un autre objet, ni transformer une mention en autorisation.
        demande = _QR.sub(" qr ", s)
        demande = " ".join(demande.replace("-", " ").split())
        installation = _qr_installation(demande)
        if installation and not re.search(r"\b(?:donne|redonne|montre|remontre|affiche|donner|montrer|afficher)\b", demande.split(" qr ")[0]):
            return "Pour obtenir le QR code de Jarvis sur mobile, il suffit de demander « montre le QR code du téléphone »."
        if not installation and not re.fullmatch(
                r"(?:(?:peux tu|tu peux|pourrais tu) )?(?:redonne|remontre|affiche|donne|montre|refais|reaffiche|"
                r"redonner|remontrer|afficher|donner|montrer|refaire|reafficher|ou est|ou sont)"
                r"(?: moi)?(?: le| ce| un| ton| les)? qr"
                r"(?: (?:de |du |pour |a |sur )?(?:(?:la|ma|mon|le) )?(?:tablette|telephone|smartphone|portable|android|iphone|jarvis))?"
                r"(?: s'il te plait| s'il vous plait)?", demande):
            return None
        try:
            import jarvis_tablette, jarvis_enfant, jarvis_extras
            from jarvis_tablette_base import appareil_cite
            appareil = appareil_cite(demande)
            if appareil != "tablette":               # 2.24 : le guide du téléphone
                return jarvis_tablette.ouvrir_telephone(appareil, enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
            return jarvis_tablette.commande("montre le qr code de la tablette",
                                            enfant=jarvis_enfant.actif(), invite=jarvis_extras.invite())
        except Exception as erreur:
            print("QR (1.75) :", erreur)
            return "Je ne peux pas vérifier l'accès à la tablette."
    if _INSTALL.search(s) and (_QUESTION_INSTALL.search(s) or re.search(r"\b(?:appli|application|jarvis (?:sur|pour))\b", s)):
        return _tv("Sur un téléphone ou une tablette, Jarvis n'est pas dans le Play Store : on l'ouvre dans le navigateur, "
                   "depuis ton PC. Dis-moi « connecte mon téléphone », ou « active la tablette » : j'affiche un QR code, tu le vises avec l'appareil photo "
                   "du téléphone, et tu peux ajouter Jarvis à l'écran d'accueil.",
                   "Sur un téléphone ou une tablette, Jarvis n'est pas dans le Play Store : on l'ouvre dans le navigateur, "
                   "depuis votre PC. Dites-moi « connecte mon téléphone », ou « active la tablette » : j'affiche un QR code, vous le visez avec l'appareil "
                   "photo du téléphone, et vous pouvez ajouter Jarvis à l'écran d'accueil.")
    return None


# ---------- messagerie ----------

_MESSAGERIE = re.compile(r"\b(?:ouvre|ouvrir|lance|affiche|montre)(?:-moi| moi)? (?:mes |ma |la |le |les )?"
                         r"(?:boites? (?:de )?(?:mails?|e-?mails?|courriels?|reception|aux lettres)|boites? mails?|messagerie|courrier|courriers|"
                         r"mails|emails|e-mails|boite de reception)\b")


_CHOIX_MAIL = re.compile(r"\b(?:ma messagerie|mes mails?|mes courriers?|ma boite mail|ma boite de reception)\b.{0,25}\b(?:c'est|est|sur|avec)\b.{0,12}\b(gmail|outlook)\b|"
                         r"\bj'utilise (gmail|outlook)\b|\b(?:mets|utilise|prends|garde|choisis) (gmail|outlook)\b.{0,30}\b(?:mails?|messagerie|courriers?|defaut)\b")
_URL_MAIL = {"gmail": "https://mail.google.com/", "outlook": "https://outlook.live.com/mail/"}


def _fichier_mail():
    import os
    return __import__("jarvis_compte").chemin("messagerie_choisie.txt")


def messagerie(s):
    import os
    m = _CHOIX_MAIL.search(s)
    if m:
        choix = next(g for g in m.groups() if g)
        try:
            open(_fichier_mail(), "w").write(choix)
        except Exception as erreur:
            print("Messagerie choisie (1.75) :", erreur)
            return None
        return f"C'est noté : quand tu me demandes d'ouvrir ta messagerie, j'ouvre {choix.capitalize()} dans le navigateur."
    if not _MESSAGERIE.search(s):
        return None
    try:
        if os.path.exists(_fichier_mail()):
            choix = open(_fichier_mail()).read().strip()
            if choix in _URL_MAIL:
                os.startfile(_URL_MAIL[choix])
                return f"J'ouvre {choix.capitalize()}."
    except Exception as erreur:
        print("Messagerie mémorisée (1.75) :", erreur)
    try:
        os.startfile("mailto:")
        return _tv("J'ouvre ton application de courrier par défaut. Pour ouvrir ta messagerie dans le navigateur "
                   "(Outlook, Gmail), dis-moi « ouvre Gmail » ou « ouvre Outlook sur le navigateur ».",
                   "J'ouvre votre application de courrier par défaut. Pour ouvrir votre messagerie dans le navigateur "
                   "(Outlook, Gmail), dites « ouvre Gmail » ou « ouvre Outlook sur le navigateur ».")
    except Exception as erreur:
        print("Messagerie (1.75) :", erreur)
        return "Je n'arrive pas à ouvrir l'application de courrier. Dis-moi « ouvre Gmail » ou « ouvre Outlook sur le navigateur »."


# ---------- webcam ----------

_WEBCAM = re.compile(r"\b(?:webcam|camera|cam)\b.{0,40}\b(?:activee?|branchee?|utilisee?|allumee?|en marche|marche|ouverte?|"
                     r"demarree?|active)\b"
                     r"|\bquelle (?:application|appli|programme) (?:utilise|se sert|a acces)\b.{0,20}\b(?:webcam|camera)\b"
                     r"|\best[- ]ce qu'(?:on|il y a quelqu'un) (?:me )?(?:filme|regarde|espionne)\b"
                     r"|\b(?:on|quelqu'un) me (?:filme|regarde|espionne)\b"
                     r"|\bmon ordi(?:nateur)? (?:me )?(?:filme|espionne)\b")


def _webcam_etat():
    import winreg
    base = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\webcam"
    utilisees = []
    for sous in ("", r"\NonPackaged"):
        try:
            cle = winreg.OpenKey(winreg.HKEY_CURRENT_USER, base + sous)
        except OSError:
            continue
        i = 0
        while True:
            try:
                nom = winreg.EnumKey(cle, i)
            except OSError:
                break
            i += 1
            if nom == "NonPackaged":
                continue
            try:
                k = winreg.OpenKey(cle, nom)
                debut = winreg.QueryValueEx(k, "LastUsedTimeStart")[0]
                fin = winreg.QueryValueEx(k, "LastUsedTimeStop")[0]
            except OSError:
                continue
            if debut and not fin:
                joli = nom.replace("#", "\\").split("\\")[-1]
                utilisees.append(joli.split("_")[0] if sous == "" else joli)
    return utilisees


def webcam(s):
    if not _WEBCAM.search(s):
        return None
    try:
        utilisees = _webcam_etat()
    except Exception as erreur:
        print("Webcam (1.75) :", erreur)
        return "Je n'arrive pas à lire l'état de la webcam. Tu peux le voir dans Paramètres, Confidentialité, Caméra."
    if utilisees:
        return "Oui, la webcam est utilisée en ce moment par : " + ", ".join(sorted(set(utilisees))) + "."
    return ("Non, d'après Windows, aucune application n'utilise la webcam en ce moment. "
            "Windows garde la liste dans Paramètres, Confidentialité, Caméra.")


# ---------- nouveautés ----------

_NOUVEAUTES = re.compile(r"\b(?:quoi de neuf|qu'est[- ]ce qui a change|qu'est[- ]ce qui change|qu'est[- ]ce que (?:tu sais|tu peux) faire de plus|"
                         r"nouveautes?|qu'apporte|qu'est[- ]ce qu'apporte|a quoi sert la (?:mise a jour|version)|"
                         r"quoi de nouveau|qu'est[- ]ce qu'il y a de nouveau)\b")


def nouveautes(s):
    # 08/12/2026 : « quoi de neuf dans le monde / en France » sont les actualités, pas les nouveautés de Jarvis
    if not _NOUVEAUTES.search(s) or re.search(r"\b(?:actualites?|infos?|actus?|news|journal|jeu|film|serie|iphone|windows|"
                                              r"youtube|monde|france|pays|politique|sport)\b", s):
        return None
    # 1.81 : « les nouveautés de la mise à jour de Minecraft » = un jeu, pas Jarvis
    if re.search(r"\b(?:mises? a jour|patch\w*|maj|updates?)\s+(?:de|du|des|d')\s*(?:la |le |l'|les )?(?!jarvis\b|toi\b)\w", s):
        return None
    try:
        import jarvis_claude
        version = jarvis_claude.VERSION
    except Exception:
        version = "?"
    try:                                     # 1.82 : les vraies nouveautés de la version, lues dans ses notes
        import jarvis_maj
        liste = jarvis_maj.nouveautes_de(version, maximum=6)
    except Exception:
        liste = ""
    if liste:
        return _tv(f"Je suis en version {version}. Les nouveautés : {liste}. Tout le détail est dans mes réglages, "
                   "rubrique Aide, « À propos ».",
                   f"Je suis en version {version}. Les nouveautés : {liste}. Tout le détail est dans mes réglages, "
                   "rubrique Aide, « À propos ».")
    return _tv(f"Je suis en version {version}. Le détail de chaque version est sur la page des publications de Jarvis ; "
               "je peux aussi ouvrir mes réglages, rubrique Aide, où il y a la page « À propos » avec le lien.",
               f"Je suis en version {version}. Le détail de chaque version est sur la page des publications de Jarvis ; "
               "je peux aussi ouvrir mes réglages, rubrique Aide, où il y a la page « À propos » avec le lien.")


# ---------- Windows à jour ? ----------

_WIN_A_JOUR = re.compile(r"\bwindows (?:est[- ]il|est[- ]ce qu'il est|est) (?:bien )?a jour\b|\b(?:mon pc|l'ordinateur|l'ordi) est[- ]il a jour\b"
                         r"|\best[- ]ce que windows est a jour\b|\bwindows a[- ]t[- ]il (?:des|une) mises? a jour\b")


def windows_a_jour(s):
    if not _WIN_A_JOUR.search(s):
        return None
    try:
        os.startfile("ms-settings:windowsupdate")
    except Exception as erreur:
        print("Windows Update (1.75) :", erreur)
    return _tv("Je ne peux pas le vérifier moi-même, mais j'ouvre la page Windows Update : elle indique « Vous êtes à jour » "
               "ou propose les mises à jour à installer.",
               "Je ne peux pas le vérifier moi-même, mais j'ouvre la page Windows Update : elle indique « Vous êtes à jour » "
               "ou propose les mises à jour à installer.")


# ---------- ma configuration est-elle assez bonne ? ----------

_CONFIG_OK = re.compile(r"\b(?:ma configuration|mon pc|mon ordi|mon ordinateur|ma machine|mon materiel)\b.{0,40}\b(?:assez|suffisamment|"
                        r"suffit|suffisant|compatible|puissant|bon|bien|convient|tient|tiens|ok)\b.{0,25}\b(?:pour toi|pour jarvis|pour te faire|pour te faire tourner|"
                        r"pour que tu|pour que jarvis)\b"
                        r"|\b(?:est[- ]ce que )?(?:tu|jarvis) (?:peux|peut|va) (?:tourner|marcher|fonctionner) (?:sur|avec) (?:mon|ma)\b")


def configuration_suffisante(s):
    if not _CONFIG_OK.search(s):
        return None
    try:
        import jarvis_sante_pc
        m = jarvis_sante_pc._materiel()
        ram = float(m.get("memoire_go") or 0)
        coeurs = int(m.get("coeurs") or 0)
        libre = float(m.get("disque_libre_go") or 0)
        resume = jarvis_sante_pc._config_courte(m)
    except Exception as erreur:
        print("Configuration (1.75) :", erreur)
        return "Je n'arrive pas à lire ta configuration pour le moment."
    manques = []
    if ram and ram < 4:
        manques.append("la mémoire est juste (4 Go ou plus, c'est mieux)")
    if coeurs and coeurs < 2:
        manques.append("le processeur a peu de cœurs")
    if libre and libre < 2:
        manques.append("il reste peu de place sur le disque")
    if manques:
        return f"Ta configuration : {resume}. Je peux tourner, mais " + ", ".join(manques) + "."
    return (f"Oui. Ta configuration : {resume}. Elle est largement suffisante pour moi (Jarvis a besoin d'un PC Windows 10 ou 11 "
            "avec quelques Go de mémoire).")


# ---------- assistants et réglages ----------

_ASSISTANTS = re.compile(r"\b(?:change|changer|ajoute|ajouter|retire|retirer|enleve|enlever|supprime|branche|brancher|connecte|"
                         r"connecter|choisis|choisir|mets|passe)\b.{0,20}\b(?:d'|de |un |l'|les |ton |tes |mon |mes )?assistants?\b"
                         r"|\bquels? assistants?\b.{0,25}\b(?:disponibles?|possibles?|utiliser|brancher)\b")
_REGLAGES = re.compile(r"\b(?:ouvre|ouvrir|affiche|montre|va dans|vas dans|acces a)\b.{0,12}\b(?:ton|tes|le|les) "
                       r"(?:parametrage|parametres|reglages?|options)\b"
                       r"(?!\s+(?:de |du |des |d'|d )(?!jarvis\b|toi\b|ton assistant\b))"   # 2.20 : « … de connexion » = Windows
                       r"|\b(?:ton|tes) (?:parametrage|reglages?|options)\b.{0,15}\b(?:ou|comment|stp|s'il te plait)\b")


# 07/12/2026 : « ouvre les paramètres de Windows / du PC / de l'ordinateur » : ceux de Windows, pas ceux de Jarvis
# (vu dans les conversations : Jarvis ouvrait ses propres réglages)
_WINDOWS = re.compile(r"\b(?:ouvre|ouvrir|affiche|montre|va dans|vas dans|acces a|lance)\b.{0,20}"
                      r"\b(?:parametrage|parametres|reglages?|options)\b.{0,6}\b(?:de |du |d')?(?:windows|l'ordinateur|"
                      r"l'ordi|ordinateur|pc|systeme|mon pc|mon ordinateur)\b")


# Seules les destinations locales connues sont transmises à Windows.
_PAGES_PC = {
    "bluetooth": "bluetooth", "blue tooth": "bluetooth",
    "son": "sound", "audio": "sound", "volume": "sound",
    "imprimantes": "printers", "imprimante": "printers",
    "stockage": "storagesense", "applications par defaut": "defaultapps",
    "date et heure": "dateandtime", "date et de l'heure": "dateandtime",
    "mode avion": "network-airplanemode", "windows update": "windowsupdate",
    # 2.20 : « ouvre les réglages d'affichage », « montre les réglages du wifi » ouvraient les réglages de Jarvis
    "affichage": "display", "ecran": "display", "ecrans": "display", "luminosite": "display",
    "wifi": "network-wifi", "wi-fi": "network-wifi", "wi fi": "network-wifi",
    "alimentation": "powersleep", "eclairage nocturne": "nightlight",
}
_RUBRIQUE_PC = re.compile(
    r"\b(?:ouvre|ouvrir|lance|montre|affiche|vas? dans|acces a)(?:[- ]moi)? "
    r"(?:(?:le|les|aux) )?(?:parametrage|parametres|reglages?|options) "
    r"(?:(?:de )?windows (?!update\b))?(?:de la |de l'|du |des |de |d')?"
    r"(?P<rubrique>.+?)(?: (?:de |sous |sur )?windows)?(?: (?:stp|s'il te plait))?$")


def reglages(s):
    if re.search(r"\b(?:n'|ne |sans )(?:ouvre|ouvrir|lance|montre|affiche|vas?)\b"
                 r"|\b(?:ouvre|lance|montre|affiche|vas?)(?:[- ]moi)? (?:pas|plus|jamais)\b", s):
        return None
    page = None
    m = _RUBRIQUE_PC.search(s)
    if m:
        rubrique = m["rubrique"]
        page = _PAGES_PC.get(rubrique)
        if not page and any(rubrique.startswith(n + " ") for n in _PAGES_PC):
            # Par exemple le son d'une application ou le Bluetooth d'une TV.
            return "Pour quel appareil ou quelle application faut-il ouvrir ces réglages ?"
    if page or _WINDOWS.search(s):
        import os
        if _restreint():
            return "Les paramètres de Windows, c'est réservé aux adultes de la maison. Je n'ai rien ouvert."
        try:
            os.startfile("ms-settings:" + (page or ""))
            return "J'ouvre les paramètres de Windows."
        except Exception as erreur:
            print("Paramètres de Windows :", erreur)
            return "Je n'arrive pas à ouvrir les paramètres de Windows. Tu peux les ouvrir avec les touches Windows et I."
    if _ASSISTANTS.search(s):
        _reglages()
        return _tv("J'ouvre mes réglages : tu y choisis, ajoutes ou retires les assistants (Claude, ChatGPT, Gemini...).",
                   "J'ouvre mes réglages : vous y choisissez, ajoutez ou retirez les assistants (Claude, ChatGPT, Gemini...).")
    if _REGLAGES.search(s):
        _reglages()
        return "J'ouvre mes réglages."
    return None


# ---------- accès à l'ordinateur / à la domotique ----------

_ACCES = re.compile(r"\bcomment (?:te |je te )?(?:donner|donne|accorder|permettre|autoriser)\b.{0,25}\b(?:acces|le controle|la main|"
                    r"droit|droits)\b.{0,20}\b(?:ordinateur|ordi|pc)\b"
                    r"|\btu (?:peux|sais|peut) (?:gerer|controler|piloter|commander)\b.{0,25}\b(?:ordinateur|ordi|pc|domotique|maison)\b"
                    r"|\b(?:peux|peut)[- ]tu (?:gerer|controler|piloter|commander)\b.{0,25}\b(?:ordinateur|ordi|pc|domotique|maison)\b")


def acces(s):
    if not _ACCES.search(s):
        return None
    try:
        import jarvis_permissions
        niveaux = jarvis_permissions.tous_les_niveaux()
        noms = {"suppression": "supprimer des fichiers", "systeme": "régler le système", "securite": "toucher à la sécurité",
                "envoi": "envoyer des messages", "installation": "installer des programmes"}
        mots = {"confirmer": "après ta confirmation", "interdit": "jamais", "libre": "librement", "autorise": "librement"}
        lignes = [f"{noms.get(k, k)} : {mots.get(v, v)}" for k, v in niveaux.items()]
    except Exception as erreur:
        print("Permissions (1.75) :", erreur)
        lignes = []
    base = _tv("Je gère déjà l'ordinateur (ouvrir, fermer, régler le volume, la luminosité...) ; pour les actions sensibles, "
               "tu décides.", "Je gère déjà l'ordinateur ; pour les actions sensibles, vous décidez.")
    if lignes:
        base += " Mes droits actuels : " + " ; ".join(lignes) + "."
    return base + " Pour les changer, dis « ouvre tes réglages »."


# ---------- plein écran : la fenêtre de Jarvis, pas celle d'en face ----------

_PLEIN_ECRAN = re.compile(r"\b(?:mets|met|passe|mettre)[- ]toi\b.{0,15}\b(?:plein ecran|ouverture totale|en grand|tout l'ecran)\b"
                          r"|\b(?:maximise|agrandis|agrandir)[- ]toi\b|\btoi\b.{0,10}\b(?:en plein ecran|en grand)\b")


def plein_ecran(s):
    if not _PLEIN_ECRAN.search(s):
        return None
    return _tv("Je n'ai pas de mode plein écran : ma fenêtre reste compacte pour ne pas gêner. Dis « sois plus grand » "
               "pour agrandir mon interface, ou « sois moins grand » pour la réduire.",
               "Je n'ai pas de mode plein écran : ma fenêtre reste compacte pour ne pas gêner. Dites « sois plus grand » "
               "pour agrandir mon interface, ou « sois moins grand » pour la réduire.")


# ---------- Google Doc pour dicter ----------

_GOOGLE_DOC = re.compile(r"\b(?:ouvre|ouvrir|cree|creer|lance|nouvelle|nouveau)\b.{0,25}\b(?:google doc|google docs|gougle doc|docs? google|"
                         r"page google|document google)\b")


def google_doc(s):
    if not _GOOGLE_DOC.search(s):
        return None
    if re.search(r"\bpage google\s+(?:avec|pour|sur|de|des|du|d')\b", s):
        return None                  # « ouvre une page Google avec les derniers glitches » : une recherche (1.80), pas un document
    try:
        import webbrowser
        webbrowser.open("https://docs.new")
        return _tv("J'ouvre un nouveau document Google Docs. Clique dedans, puis dicte avec Windows + H.",
                   "J'ouvre un nouveau document Google Docs. Cliquez dedans, puis dictez avec Windows + H.")
    except Exception as erreur:
        print("Google Docs (1.75) :", erreur)
        return None


# ---------- acquittements ----------

_MERCI = re.compile(r"^\W*(?:jarvis\W+)?(?:merci|merci beaucoup|merci bien|un grand merci|merci jarvis|super merci|ok merci|d'accord merci|"
                    r"c'est gentil|thanks|thank you)\W*$")
_OK = re.compile(r"^\W*(?:jarvis\W+)?(?:d'accord|ok|okay|oke|okey|tres bien|parfait|c'est bon|c'est parfait|pas de souci|pas de probleme|"
                 r"super|genial|top|nickel|impec|bien recu|recu|entendu|compris|je vois|ah d'accord|ok d'accord|ok tres bien|"
                 r"ah ok|ok parfait|ok super|oui oui|bien|cool)\W*$")
_FRAGMENT = re.compile(r"^\W*(?:ca|ça|esque|est-ce que|je vois rien|jarvis ca|jarvis ed|jarvis|euh|heu|hum|hmm|bah|ben|ah|oh|mh|mm)\W*$")


_SORTIR_VEILLE = re.compile(r"(?:sortir|reveiller|reveille|eveiller|reactiver|activer).{0,30}(?:veille)|"
                            r"(?:veille).{0,40}(?:bonjour|sortir|reveill|eveill)|"
                            r"(?:comment|est ce que|peux|pourras|pourrais|faut).{0,40}(?:te|le|vous) (?:reveiller|sortir de la veille)")
_SOUHAIT_FIN = re.compile(r"(?:^|[.!,]\s*|\bpasserai\w*\s+|\bmerci\s+|\bok\s+)bonne (soiree|journee|nuit|fin de journee|fin de soiree)"
                          r"(?:\s+jarvis)?\W*$")


def veille_et_souhaits(s):
    if _SORTIR_VEILLE.search(s) and len(s) < 140:
        return "Pour me réveiller, dis simplement « Jarvis » ou « Bonjour Jarvis »."
    m = _SOUHAIT_FIN.search(s)
    if m and len(s) < 80:
        mot = {"soiree": "soirée", "journee": "journée", "nuit": "nuit", "fin de journee": "fin de journée",
               "fin de soiree": "fin de soirée"}[m.group(1)]
        return f"Bonne {mot} à toi aussi."
    return None


# ---------- ouvrir un dossier / fichier par son nom (vraie recherche sur le disque) ----------
_OUVRIR_NOM = re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|affiche|montre|trouve|cherche|lance|va chercher|sors)(?:-moi| moi)?\s+"
                         r"(?:(?:le|la|les|l'|mon|ma|mes|un|une)\s*)?"
                         # 2.17 (corpus D) : le pluriel fait partie du mot (« mes documents » donnait le type « document » et
                         # le NOM « s » : Jarvis cherchait des fichiers « s »)
                         r"(?:(dossier|repertoire|fichier|document|doc|pdf|photo|image|video|facture|"
                         r"devis|contrat|cv|courrier|lettre|tableau|musique)(?:s|x)?\b)?\s*(?:qui s'appelle|nomme|intitule|de|du|des|d')?"
                         r"\s*(.*?)\W*$")
# 2.17 (corpus D) : « ouvre mes documents », « affiche mes fichiers », « montre mes photos » : le dossier de Windows
_DOSSIER_DU_GENRE = {"document": ("shell:Personal", "Documents"), "doc": ("shell:Personal", "Documents"),
                     "fichier": ("shell:Personal", "Documents"), "image": ("shell:My Pictures", "Images"),
                     "photo": ("shell:My Pictures", "Images"), "video": ("shell:My Video", "Vidéos"),
                     "musique": ("shell:My Music", "Musique")}
_PAS_NOMS = {"chrome", "google", "youtube", "netflix", "spotify", "outlook", "gmail", "word", "excel", "paint", "calculatrice", "bloc notes",
             "explorateur", "parametres", "navigateur", "internet", "edge", "firefox", "steam", "discord", "teams", "zoom", "whatsapp",
             "la television", "la tele", "tele", "ecran", "volume", "jarvis", "mes mails", "mes mail", "ma boite mail", "l'agenda"}


def _norm_nom(x):
    import unicodedata
    x = unicodedata.normalize("NFD", x.lower())
    x = "".join(c for c in x if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", x).strip()


def _racines():
    import os
    base = os.path.expanduser("~")
    noms = ("Desktop", "Bureau", "Documents", "Downloads", "Téléchargements", "Music", "Musique", "Pictures", "Images", "Videos", "Vidéos")
    sortie = []
    for n in noms:
        for p in (os.path.join(base, n), os.path.join(base, "OneDrive", n), os.path.join(base, "OneDrive", "Documents")):
            if os.path.isdir(p) and p not in sortie:
                sortie.append(p)
    return sortie


_LIEU_DIT = re.compile(r"[\s,]+(?:sur|dans|du|de) (?:mon |le |mes |les |ma |la )?(bureau|documents?|t[ée]l[ée]chargements?|"
                       r"images|photos|vid[ée]os|musiques?|pc|ordinateur|ordi)\s*$", re.I)
# l'endroit dit -> les noms que ce dossier porte sous Windows (français ou anglais)
_DOSSIERS_DU_LIEU = {"bureau": ("desktop", "bureau"), "documents": ("documents",), "document": ("documents",),
                     "telechargements": ("downloads", "téléchargements", "telechargements"),
                     "telechargement": ("downloads", "téléchargements", "telechargements"),
                     "images": ("pictures", "images"), "photos": ("pictures", "images"),
                     "videos": ("videos", "vidéos"), "musique": ("music", "musique"), "musiques": ("music", "musique")}


def chercher_par_nom(mots, genre=None, limite_s=8.0, profondeur=5, dans=None):
    """Cherche dans les dossiers habituels. Renvoie [(score, chemin, est_dossier)] triés (meilleur en premier).
    dans (2.17) : l'endroit dit (« documents », « bureau »…) ; seuls ces dossiers sont alors parcourus."""
    import os
    import time
    import difflib
    debut = time.time()
    cible = _norm_nom(mots)
    morceaux = [m for m in cible.split() if m not in ("de", "du", "des", "la", "le", "les", "l", "d")]
    if not morceaux:
        return []
    trouves = []
    racines = _racines()
    if dans in _DOSSIERS_DU_LIEU:
        racines = [r for r in racines if os.path.basename(r.rstrip("\\/")).lower() in _DOSSIERS_DU_LIEU[dans]]
    for racine in racines:
        niveau0 = racine.rstrip("\\/").count(os.sep)
        for dossier, sous, fichiers in os.walk(racine):
            if time.time() - debut > limite_s:
                break
            if dossier.count(os.sep) - niveau0 >= profondeur:
                sous[:] = []
            sous[:] = [d for d in sous if not d.startswith(".") and d.lower() not in ("node_modules", "__pycache__", "appdata")]
            candidats = [(d, True) for d in sous] + ([] if genre == "dossier" else [(f, False) for f in fichiers])
            if genre in ("fichier", "document", "doc", "pdf", "facture", "devis", "contrat", "cv", "courrier", "lettre", "tableau"):
                candidats = [(f, False) for f in fichiers]
            for nom, est_dossier in candidats:
                n = _norm_nom(os.path.splitext(nom)[0] if not est_dossier else nom)
                if not n:
                    continue
                # 2.17 : un mot de 1 ou 2 lettres doit commencer ou finir un mot (« ea » trouvait « README », « r3_beau » ;
                # « cv » trouve toujours « MonCV »)
                mots_n = n.split()
                present = sum(1 for m in morceaux if (any(w.startswith(m) or w.endswith(m) for w in mots_n)
                                                       if len(m) <= 2 else m in n))
                if present == len(morceaux):
                    score = 2.0 + (0.2 if cible == n else 0) - 0.001 * len(n)
                else:
                    r = difflib.SequenceMatcher(None, cible, n).ratio()
                    score = r * 0.9 if (r >= 0.72 or present >= max(1, len(morceaux) - 1) and len(morceaux) > 1) else 0
                if score:
                    trouves.append((score, os.path.join(dossier, nom), est_dossier))
    trouves.sort(key=lambda x: (-x[0], len(x[1])))
    return trouves[:8]


# ---------- plusieurs fichiers possibles : Jarvis propose 2 ou 3 candidats au lieu d'ouvrir le premier ----------
_choix_fichier = {"liste": [], "nom": "", "quand": 0.0}
_DELAI_CHOIX = 60            # secondes pour répondre « un », « deux », « oui » ou « non »
_SENSIBLE = re.compile(r"\b(?:mot de passe|mots de passe|motdepasse|password|passwords|mdp|identifiants?|rib|iban|banque|bancaire|impots?|"
                       r"imposition|passeport|identite|carte vitale|secu|securite sociale|code pin|cle privee|coffre|medical|ordonnance)\b")
_NON_CHOIX = re.compile(r"^(?:jarvis )?(?:non|nan|annule|annuler|laisse tomber|laisse|aucun|aucune|rien|stop|pas la peine|"
                        r"ne l'ouvre pas|n'ouvre rien|oublie|merci non)$")
_OUI_CHOIX = re.compile(r"^(?:jarvis )?(?:oui|ok|d'accord|vas-y|vas y|go|c'est bon|confirme|ouvre|ouvre le|oui ouvre|oui vas-y|oui vas y)$")
_RANGS = {"un": 1, "1": 1, "une": 1, "premier": 1, "premiere": 1, "le premier": 1, "la premiere": 1, "celui du haut": 1,
          "deux": 2, "2": 2, "deuxieme": 2, "second": 2, "seconde": 2, "le deuxieme": 2, "le second": 2, "la deuxieme": 2,
          "trois": 3, "3": 3, "troisieme": 3, "le troisieme": 3, "la troisieme": 3,
          "dernier": 99, "derniere": 99, "le dernier": 99, "la derniere": 99}


def _sensible(chemin):
    import os
    return bool(_SENSIBLE.search(_norm_nom(os.path.splitext(os.path.basename(chemin))[0])))


def _lieu(chemin):
    import os
    return os.path.basename(os.path.dirname(chemin)) or "ton disque"


# 2.23 (n° 340, sécurité) : « ouvre le fichier facture » lançait « facture.pdf.exe » sans rien dire
_PROGRAMMES = {".exe", ".com", ".scr", ".pif", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".msi", ".msp", ".hta",
               ".cpl", ".reg", ".jar", ".lnk", ".url", ".chm", ".appx", ".msix", ".iso", ".img", ".scf"}
_PAS_FINIS = {".crdownload", ".part", ".partial", ".download", ".opdownload"}
_DOCUMENTS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".jpg", ".jpeg", ".png", ".txt", ".mp4", ".mp3", ".zip", ".ppt", ".pptx", ".csv", ".odt", ".rtf"}


def fichier_risque(chemin):
    """La phrase à dire si ce fichier ne doit pas être ouvert comme un document, sinon None."""
    import os
    base, ext = os.path.splitext(os.path.basename(chemin))
    ext = ext.lower().strip()
    if ext in _PAS_FINIS:
        return "Ce téléchargement n'est pas terminé, je ne peux pas encore l'ouvrir."
    if ext in _PROGRAMMES:
        if os.path.splitext(base.strip())[1].lower() in _DOCUMENTS:
            return f"Attention : « {base} » se fait passer pour un document, mais c'est un programme. Je ne l'ouvre pas."
        return f"« {base} » est un programme, pas un document. Je ne le lance pas de cette façon."
    return None


def _ouvrir_chemin(chemin):
    import os
    nom_aff = os.path.basename(chemin)
    risque = fichier_risque(chemin)
    if risque:
        return risque
    try:
        os.startfile(chemin)
    except Exception:
        return f"J'ai trouvé « {nom_aff} », mais je n'arrive pas à l'ouvrir."
    try:
        import jarvis_fichiers
        jarvis_fichiers.ouvert(chemin)                 # 2.23 (n° 7) : « ferme-le » saura lequel
    except Exception as erreur:
        print("Dernier fichier :", type(erreur).__name__)
    return f"J'ouvre « {nom_aff} »."


def _proposer(nom, candidats, exact):
    """Mémorise les candidats (60 s) et pose la question, sans rien ouvrir."""
    import os
    import time
    import jarvis_profils
    _choix_fichier.update(liste=[c[1] for c in candidats], nom=nom, quand=time.time(),
                          profil=jarvis_profils.actif())
    if len(candidats) == 1:
        c = candidats[0][1]
        base = os.path.basename(c)
        if _sensible(c):
            return f"« {base} » (dans {_lieu(c)}) a l'air personnel. Je l'ouvre ? Dis oui ou non."
        if not exact:
            return f"Je n'ai pas trouvé exactement « {nom} ». Le plus proche est « {base} », dans {_lieu(c)}. Je l'ouvre ? Dis oui ou non."
        return f"J'ai trouvé « {base} », dans {_lieu(c)}. Je l'ouvre ? Dis oui ou non."
    morceaux = " ; ".join(f"{i}, « {os.path.basename(c[1])} » dans {_lieu(c[1])}" for i, c in enumerate(candidats, 1))
    fin = "un, deux ou trois" if len(candidats) == 3 else "un ou deux"
    if exact:
        debut = f"J'ai trouvé {len(candidats)} résultats"
    else:
        debut = f"Je n'ai pas trouvé exactement « {nom} ». Les plus proches sont"
    return f"{debut} : {morceaux}. Dis {fin}, ou non pour annuler."


def choix_fichier(s):
    """Réponse à la question posée par _proposer : « un », « le deuxième », « oui », « non »."""
    import time
    liste = _choix_fichier["liste"]
    if not liste:
        return None
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        _choix_fichier['liste'] = []
        return refus
    import jarvis_profils
    if (_choix_fichier.get("profil") != jarvis_profils.actif()
            or not 0 <= time.time() - _choix_fichier["quand"] <= _DELAI_CHOIX):
        _choix_fichier["liste"] = []
        return None
    if _NON_CHOIX.match(s):
        _choix_fichier["liste"] = []
        return "D'accord, je n'ouvre rien."
    mots = re.sub(r"^(?:jarvis )?(?:le |la |numero |n )?(?:numero )?", "", s).strip()
    rang = _RANGS.get(s) or _RANGS.get(mots)
    if rang is None and _OUI_CHOIX.match(s):
        if len(liste) == 1:
            rang = 1
        else:
            return "Lequel ? Dis un, deux ou trois, ou non pour annuler."
    if rang is None:
        return None
    if rang == 99:
        rang = len(liste)
    if rang > len(liste):
        return f"Il n'y a que {len(liste)} résultat{'s' if len(liste) > 1 else ''}. Dis un{', deux' if len(liste) > 1 else ''} ou non."
    chemin = liste[rang - 1]
    _choix_fichier["liste"] = []
    return _ouvrir_chemin(chemin)



def nom_compose(phrase):
    """Avant le découpage en commandes, une seule cible de document ou de dossier."""
    texte = phrase.lower().replace("’", "'").strip(" .!?")
    m = re.fullmatch(r"(?:jarvis[, ]+)?(?:ouvre|ouvrir|affiche)(?:[- ]moi)? (?:le |la |mon |ma |mes |les )?"
                     r"(?:(fichier|document|dossier|pdf) )?([^,;!?]{1,60}) et ([^,;!?]{1,60})", texte)
    if not m:
        return None
    genre, gauche, droite = m.groups()
    lieu = _LIEU_DIT.search(droite)
    dans = _norm_nom(lieu[1]) if lieu else None
    if lieu:
        droite = droite[:lieu.start()].strip()
    import jarvis_multi
    if jarvis_multi._DEBUT_VERBE.match(droite) or re.search(r"\b(?:puis|ensuite|sauf|sans|pas|jamais|non|plutôt)\b", texte):
        return None
    if not genre and not re.search(r"\b(?:devis|factures?|contrats?|courriers?|lettres?|documents?|tableaux?|cv|dossiers?)\b", gauche):
        return None
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        return refus
    import jarvis_complements
    titre = gauche + " et " + droite
    _choix_fichier["liste"] = []
    candidats = []
    for score, chemin, dossier in chercher_par_nom(titre, genre, dans=dans):
        base, ext = os.path.splitext(os.path.basename(chemin))
        if not dossier and ext.lower() not in jarvis_complements._DOCUMENTS:
            continue
        if genre == "pdf" and ext.lower() != ".pdf":
            continue
        if _norm_nom(os.path.basename(chemin) if dossier else base) == _norm_nom(titre):
            candidats.append((score, chemin, dossier))
    if not candidats:
        return "Je ne trouve pas ce nom complet. S’agit-il d’un seul document ou de deux demandes ? Je n’ai rien ouvert."
    if len(candidats) == 1 and candidats[0][2]:
        chemin = candidats[0][1]
        if (not _sensible(chemin) and os.path.isdir(chemin)
                and os.path.normcase(os.path.realpath(chemin)) == os.path.normcase(os.path.abspath(chemin))
                and not refus_documents_windows()):
            return _ouvrir_chemin(chemin)
    return _proposer(titre, candidats[:3], True)


def ouvrir_par_nom(s):
    m = _OUVRIR_NOM.match(s)
    if not m:
        return None
    genre, nom = m.group(1), (m.group(2) or "").strip()
    # 2.17 (test vocal) : « ouvre un CV dans mes documents » cherchait un fichier nommé « dans mes documents ». L'endroit
    # dit à la fin n'est jamais le nom : il est retiré d'abord, et la recherche commence par cet endroit-là.
    ou = None
    if genre and nom:
        seul = _LIEU_DIT.fullmatch(" " + nom)
        if seul:
            ou, nom = _norm_nom(seul.group(1)), ""
    if genre and not nom:
        # « ouvre mes documents » (rien après le genre) : le dossier de Windows ; « ouvre le dossier » seul : question (plus bas)
        if re.search(r"\b" + genre + r"(?:s|x)\W*$", s) and genre in _DOSSIER_DU_GENRE:     # le mot est au pluriel
            from jarvis_permissions import refus_documents_windows
            refus = refus_documents_windows()
            if refus:
                return refus
            lien, nom_aff = _DOSSIER_DU_GENRE[genre]
            import os
            try:
                os.startfile(lien)
                return f"J'ouvre le dossier {nom_aff}." if genre != "fichier" else "J'ouvre tes documents."
            except Exception:
                return None
        nom = genre                                # (« ouvre le dossier » : traité comme avant, plus bas)
        genre = None
    # 07/12/2026 (essai à la voix) : « ouvre le dossier topless sur mon bureau » cherchait un dossier nommé
    # « topless sur mon bureau ». L'endroit dit à la fin n'est pas dans le nom (la recherche regarde déjà le Bureau,
    # les Documents, les Téléchargements...).
    lieu = _LIEU_DIT.search(nom)
    if lieu and lieu.start() > 0:
        ou = _norm_nom(lieu.group(1))
        nom = nom[:lieu.start()].strip()
    # 1.81 : « ouvre mon dossier » tout court : on demande lequel (avant, Jarvis cherchait une application « dossier »)
    if _norm_nom(nom) in ("dossier", "dossiers", "repertoire", "un dossier", "mon dossier", "le dossier", "fichier", "un fichier",
                          "mon fichier", "le fichier", "document", "un document", "mon document") and not genre:
        return ("Quel dossier veux-tu ouvrir ? Redis-moi son nom, par exemple : ouvre mon dossier documents, "
                "ou ouvre le dossier factures.") if "dossier" in nom or "repertoire" in nom else \
               "Quel fichier veux-tu ouvrir ? Redis-moi son nom, par exemple : ouvre le fichier facture."
    # 1.81 : « ouvre mon dossier téléchargements / documents » : ce sont les dossiers habituels eux-mêmes, pas un dossier à chercher dedans
    if genre in ("dossier", "repertoire") and _norm_nom(nom) in ("telechargements", "telechargement", "documents", "bureau"):
        return None
    # 1.85 (PC 9283e4, Drive du 01/12/2026) : « ouvre mon dossier musique » proposait trois dossiers « musique » d'un
    # programme (plugins) au lieu du dossier Musique de Windows. Musique, Images et Vidéos : le dossier de Windows lui-même
    # (même s'il a été déplacé, dans Documents ou OneDrive par exemple).
    speciaux = {"musique": ("shell:My Music", "Musique"), "musiques": ("shell:My Music", "Musique"),
                "ma musique": ("shell:My Music", "Musique"), "mes musiques": ("shell:My Music", "Musique"),
                "images": ("shell:My Pictures", "Images"), "image": ("shell:My Pictures", "Images"),
                "mes images": ("shell:My Pictures", "Images"), "photos": ("shell:My Pictures", "Images"),
                "mes photos": ("shell:My Pictures", "Images"), "photo": ("shell:My Pictures", "Images"),
                "videos": ("shell:My Video", "Vidéos"), "video": ("shell:My Video", "Vidéos"),
                "mes videos": ("shell:My Video", "Vidéos")}
    if ou not in _DOSSIERS_DU_LIEU and genre in ("dossier", "repertoire") and _norm_nom(nom) in speciaux:
        from jarvis_permissions import refus_documents_windows
        refus = refus_documents_windows()
        if refus:
            return refus
        lien, nom_aff = speciaux[_norm_nom(nom)]
        import os
        try:
            os.startfile(lien)
            return f"J'ouvre le dossier {nom_aff} de Windows."
        except Exception:
            pass                                   # sinon, la recherche habituelle ci-dessous
    if not nom or nom in _PAS_NOMS or any(nom.startswith(p + " ") for p in ("sur ", "la ")):
        return None
    _GENRES_NOMS = ("facture", "devis", "contrat", "cv", "courrier", "lettre", "tableau")
    if not genre and nom in _GENRES_NOMS:
        genre = nom
    if not genre:
        return None              # sans « dossier / fichier / facture… » : une application ou autre chose, pas ma recherche
    if genre is None and nom in _PAS_NOMS:
        return None
    import os
    from jarvis_permissions import refus_documents_windows
    refus = refus_documents_windows()
    if refus:
        return refus
    recherche = nom
    if genre in _GENRES_NOMS and genre not in nom.split():
        recherche = f"{genre} {nom}"          # « facture Coralie » : le mot « facture » fait partie du nom du fichier
    # Hors du dossier demandé, proposer le résultat sans jamais l'ouvrir d'office.
    _choix_fichier["liste"] = []
    res = chercher_par_nom(recherche, genre, dans=ou)
    ailleurs = not res and ou in _DOSSIERS_DU_LIEU
    if ailleurs:
        res = chercher_par_nom(recherche, genre)
        if not res:
            return f"Je n'ai pas trouvé « {nom} » dans le dossier demandé ni dans tes dossiers habituels."
    if not res and genre == "musique":
        return None           # « lance la musique du générique de X » : pas un fichier du PC, c'est YouTube qui la trouvera
    if not res:
        return f"Je n'ai rien trouvé qui ressemble à « {nom} » dans tes dossiers habituels (Bureau, Documents, Téléchargements, Images, Musique, Vidéos)."
    exact = res[0][0] >= 1.5
    candidats = [r for r in res if r[0] >= 1.5][:3] if exact else res[:3]
    if ailleurs:
        return "Rien dans le dossier demandé. " + _proposer(nom, candidats, exact)
    # un seul résultat au nom identique et pas personnel : on ouvre tout de suite (comportement d'avant)
    parfait = exact and res[0][0] >= 2.19 and (len(res) == 1 or res[1][0] < 2.19)
    if (parfait or (exact and len(candidats) == 1)) and not _sensible(res[0][1]):
        return _ouvrir_chemin(res[0][1])
    return _proposer(nom, candidats, exact)


# ---------- blagues (pour les enfants, de papa…) et « pourquoi tu es lent » : réponses locales ----------
_BLAGUE_ENFANT = re.compile(r"\b(?:blague|histoire drole|plaisanterie|vanne|devinette)s?\b.{0,40}\b(?:enfants?|petits?|fils|fille|garcons?|"
                            r"gamins?|papa|mome|moi|rigoler)\b|\b(?:fais|faire).{0,12}(?:rire|rigoler).{0,25}\b(?:fils|fille|enfants?|petits?|gamins?)\b|"
                            r"\bblague (?:drole|marrante|rigolote|sympa)\b")
_LENT = re.compile(r"\b(?:pourquoi|comment ca se fait|pourquoi donc).{0,25}\b(?:lent|lente|long|longue|si lent|trop lent|mets? (?:autant|si|tant) de temps|"
                   r"mets? du temps|prends? (?:autant|si|tant) de temps|prends? du temps|tardes?|rame|ramer)\b|"
                   r"\btu (?:es|est|etais) (?:vraiment |trop |tres |super )?(?:lent|lente|long)\b|\bt'es (?:vraiment |trop )?lent\b|"
                   r"\btu (?:mets|prends) (?:beaucoup |trop |vraiment )?(?:de )?temps\b")


def blague_et_lenteur(s):
    if _BLAGUE_ENFANT.search(s) and len(s) < 120:
        try:
            import jarvis_local
            return jarvis_local._piocher("blague", jarvis_local._BLAGUES)
        except Exception as erreur:
            print("Blague locale (1.75) :", erreur)
            return None
    if _LENT.search(s) and len(s) < 120 and not re.search(r"\b(?:pc|ordinateur|ordi|windows|internet|wifi|connexion|box|telephone|tele|application|appli|site|navigateur|chrome|jeu|jeux|partie|fivem|five m|gta|fortnite|minecraft)\b", s):
        return ("Ce que je fais sur ton PC (heure, volume, ouvrir une application…) est presque instantané. Quand ta demande passe par "
                "Claude, il faut compter une dizaine de secondes, parfois plus si son service est chargé.")
    return None


_NE_PLUS_DIRE = re.compile(r"\b(?:ne (?:me )?(?:le )?(?:repete|redis|dis) plus|ne plus me le (?:dire|repeter)|arrete de (?:me )?(?:le )?(?:repeter|redire)|"
                           r"je (?:le )?sais deja)\b")
_REDIRE_TOUT = re.compile(r"\b(?:redis|repete)[- ]moi (?:tout|les explications|pourquoi claude)|\bremets? les explications\b")


def silence_claude(s):
    import os
    flag = __import__("jarvis_compte").chemin("silence_claude.flag")
    if _NE_PLUS_DIRE.search(s) and len(s) < 80:
        try:
            open(flag, "w").write("1")
        except Exception as erreur:
            print("Silence Claude (1.75) :", erreur)
            return None
        return "D'accord, je serai plus bref quand Claude n'est pas disponible. Dis « répète-moi tout » pour retrouver les explications."
    if _REDIRE_TOUT.search(s):
        try:
            if os.path.exists(flag):
                os.remove(flag)
        except Exception:
            return None
        return "C'est remis : je réexpliquerai quand Claude n'est pas disponible."
    return None


_PLACE = re.compile(r"\b(?:libere|liberer|faire de la place|fais de la place|nettoie|nettoyer|vide|vider)\b.{0,30}\b(?:place|espace|disque|stockage)\b|"
                    r"\b(?:disque|stockage)\b.{0,25}\b(?:plein|sature|presque plein)\b|\bplus de place\b.{0,20}\b(?:disque|pc|ordinateur)\b|"
                    # 13/12/2026 (Drive) : « fais de la place » tout seul, « nettoie mon ordinateur »
                    r"^\W*(?:jarvis\W+)?(?:fai[st]|faire|fais[- ]moi) de la place\W*$|"
                    r"\b(?:nettoie[rsz]?|nettoyer|nettoyage)\b.{0,12}\b(?:mon|ma|le|la|ce|cette|l'|du|de|de mon|de ma|de la|de l') ?"
                    # 2.17 (audit, point 9) : la même demande en disant « le système », « Windows », « ma machine »
                    r"(?:pc|ordinateur|ordi|systeme|windows|machine|portable)\b")
                    # (2.16, rapport 2.15 : « fais-moi un nettoyage du pc » partait vers l'assistant)


def liberer_place(s):
    if re.search(r"\b(?:rappel|minuteur|alarme|reveil|rappelle|reveille|agenda|rendez-vous|liste|note)\b", s):
        return None                              # 2.23 : « mets un rappel dans dix minutes essai disque plein » est un rappel
    if not _PLACE.search(s) or len(s) > 100 or re.search(r"\b(?:virus|malwares?|logiciels? malveillants?|antivirus)\b", s) \
            or re.search(r"\b(?:previen\w*|prevenir|averti\w*|alerte\w*|notifi\w*|rappel\w*|parle|dis)\b.*\bplus\b|\b(?:ne|arrete)\b.*\b(?:previen\w*|prevenir|averti\w*)\b|\b(?:remets|recommence)\b", s):
        return None
    import os
    import shutil
    try:
        u = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        reste = f"Il te reste {u.free / 2 ** 30:.0f} Go libres sur {u.total / 2 ** 30:.0f} Go. "
    except Exception:
        reste = ""
    try:
        os.startfile("ms-settings:storagesense")
    except Exception as erreur:
        print("Stockage (1.75) :", erreur)
        return reste + "Je n'arrive pas à ouvrir le stockage de Windows."
    return reste + "J'ouvre le stockage de Windows : tu y vois ce qui prend de la place et tu choisis ce que tu nettoies. Je ne supprime rien sans toi."


# ---------- installer un programme avec winget (toujours avec confirmation) ----------
_LETTRES = {"a": "a", "ah": "a", "be": "b", "ce": "c", "se": "c", "sait": "c", "ses": "c", "de": "d", "e": "e", "ef": "f", "ge": "g",
            "ache": "h", "hache": "h", "ji": "j", "ka": "k", "elle": "l", "el": "l", "aile": "l", "emme": "m", "em": "m", "enne": "n",
            "en": "n", "o": "o", "pe": "p", "ku": "q", "cu": "q", "erre": "r", "er": "r", "esse": "s", "te": "t", "u": "u",
            "ve": "v", "vais": "v", "vi": "v", "vé": "v", "iks": "x", "ix": "x", "zed": "z"}


def _lettres_dites(nom):
    """« vais elle sait » (VLC entendu lettre par lettre) -> « vlc » ; sinon le nom tel quel."""
    import unicodedata
    mots = [unicodedata.normalize("NFKD", m).encode("ascii", "ignore").decode() for m in nom.lower().split()]
    if 2 <= len(mots) <= 4 and all(m in _LETTRES for m in mots):
        return "".join(_LETTRES[m] for m in mots)
    return nom


_INSTALLER = re.compile(r"^\W*(?:jarvis\W+)?(?:non[, ]+)?(?:(?:est-ce que )?(?:peux[- ]tu |tu peux |pourrais-tu |tu pourrais )(?:m'|me )?|je (?:veux|voudrais) que tu )?(?:installe|installer|installes|install|telecharge|telecharger)(?:-moi| moi)?\s+"
                        r"(?:(?:le logiciel |le programme |l'application |l'appli )(?:de |d')?|le |la |les |l')?(.{2,40}?)(?: sur (?:mon )?(?:pc|ordinateur|ordi))?[^\w+#]*$")       # 2.23 : « Notepad++ » perdait ses « + »
_PAS_INSTALLER = re.compile(r"\b(?:ia|ollama|claude|assistant|mise a jour|jarvis|gratuite|windows|pilote|pilotes|"
                            r"imprimante|imprimantes|scanner)\b")       # 1.82 : « installe l'imprimante » -> réglages Windows
_OUI = re.compile(r"^\W*(?:jarvis\W+)?(?:oui|ok|d'accord|vas-y|vas y|go|confirme|c'est bon|oui vas-y|oui vas y|oui installe)\W*$")
_NON = re.compile(r"^\W*(?:jarvis\W+)?(?:non|annule|laisse tomber|stop|finalement non)\W*$")
_installation = {"id": None, "nom": None, "quand": 0.0}
# Retours 2.16 : le nom cherché dans le catalogue gardait des morceaux de phrase (« antigravity qui est dans téléchargement »,
# « mona banque et installe-le », « de discord », « notepad<unk »), et « installé sur mon mobile » (un constat) lançait une recherche.
_DANS_TELECHARGEMENTS = re.compile(r"\s+(?:qui (?:est|se trouve|sont)|que j'ai (?:telecharge|mis|enregistre)|qui a ete telecharge)?\s*"
                                   r"(?:dans|depuis|a partir de|a partir du) (?:le dossier |mon dossier |mes |les |le |mon )?"
                                   r"(?:dossier )?telechargements?$")
_AUTRE_APPAREIL = re.compile(r"\s*\b(?:sur|dans|pour) (?:mon |ma |le |la |un |une |l')?(?:mobile|telephone|portable|smartphone|iphone|"
                             r"android|tablette|ipad|tele|television|console|playstation|ps[45]|xbox|switch|montre)\b.*$")
_PAS_UN_NOM = re.compile(r"^(?:sur|dans|depuis|avec|pour|par|chez|au|aux|et|ou|mais|donc|qui|que|quoi|ca|cela|tout|rien|"
                         r"quelque chose|un truc|le|la|les|ce|cette|ces|il|elle|on|je|tu|deja|pas|plus|bien|correctement)\b")


_DEBUT_INSTALLER = re.compile(r"^\W*(?:jarvis\W+)?(?:non[, ]+)?(?:(?:est-ce que )?(?:peux[- ]tu |tu peux |pourrais-tu |tu pourrais )(?:m'|me )?"
                              r"|je (?:veux|voudrais) que tu )?(?:installe|installer|installes|install)(?:-moi| moi)?\s+")


def _nom_a_installer(nom):
    """(nom nettoyé, constat) : constat vaut « telechargements », « appareil », « rien » ou None."""
    nom = re.sub(r"<[a-z]*>?", " ", nom)                                   # « notepad<unk » : marque du moteur de reconnaissance
    nom = re.sub(r"\s+et (?:puis )?(?:tu )?(?:l'|le |la |les )?(?:installe[srz]?|lance[srz]?|ouvre[srz]?|execute[srz]?)"
                 r"(?:[- ](?:le|la|les|moi))*$", "", nom)                  # « télécharge X et installe-le »
    nom = re.sub(r"^(?:de |du |des |d')(?=\S)", "", nom.strip())           # « l'application de discord »
    constat = None
    if _DANS_TELECHARGEMENTS.search(nom):
        nom, constat = _DANS_TELECHARGEMENTS.sub("", nom), "telechargements"
    elif _AUTRE_APPAREIL.search(nom):
        nom, constat = _AUTRE_APPAREIL.sub("", nom), "appareil"
    nom = re.sub(r"\s+", " ", nom).strip(" ,.;:!?")
    if constat is None and (len(nom) < 2 or _PAS_UN_NOM.match(nom)):
        constat = "rien"
    return nom, constat


def _winget(args, delai=40):
    import subprocess
    return subprocess.run(["winget"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=delai, creationflags=0x08000000)


def _premier_resultat(nom):
    """2.23 (n° 80, 94) : (nom, identifiant) ou (nom, identifiant, False) quand ce n'est pas sûrement le bon."""
    import jarvis_installation
    r = jarvis_installation.trouver(nom)
    return None if not r else (r[0], r[1]) if r[2] else (r[0], r[1], False)


def _premier_resultat_216(nom):
    sortie = _winget(["search", nom, "--source", "winget", "--accept-source-agreements"]).stdout.splitlines()
    for i, ligne in enumerate(sortie):
        if ligne.startswith("---") and i > 0:
            entete = sortie[i - 1]
            debut_id = entete.find("Id") if "Id" in entete else entete.find("ID")
            debut_ver = entete.find("Version")
            if debut_id < 0 or debut_ver < 0:
                return None
            premier = None
            for suite in sortie[i + 1:]:
                if len(suite) > debut_ver and suite[debut_id:debut_ver].strip():
                    ligne_trouvee = (suite[:debut_id].strip(), suite[debut_id:debut_ver].strip())
                    if premier is None:
                        premier = ligne_trouvee
                    if _ressemble(nom, ligne_trouvee):          # 1.76 : le premier qui porte vraiment ce nom
                        return ligne_trouvee
            return premier
    return None


def _compact(texte):
    import unicodedata
    texte = unicodedata.normalize("NFKD", texte.lower().replace("plus plus", "++")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9+]", "", texte)


def _ressemble(demande, trouve):
    """Le programme trouvé par winget porte-t-il bien le nom demandé ? (« vlc » -> « VLC media player » oui ; 
    « photoshop » -> « 3d-io Exr-IO » non)."""
    import difflib
    voulu = _compact(demande)
    if len(voulu) < 2:
        return False
    nom, ident = _compact(trouve[0]), _compact(trouve[1])
    mots = {_compact(m) for m in re.split(r"[\s.\-_/]+", trouve[0] + " " + trouve[1]) if m}     # « VLC media player » : « vlc » en fait partie
    return (voulu == nom or voulu in mots or voulu == ident
            or difflib.SequenceMatcher(None, voulu, nom).ratio() >= 0.8)


_AIDE_INSTALLER = re.compile(
    r"^(?:comment (?:faire pour |puis[- ]je |je (?:peux |dois )?)?|(?:explique|montre)[- ]moi comment )"
    r"(?:installer|telecharger) (.+?)\W*$")


def aide_installation(s):
    """Explication locale, sans recherche de paquet ni lancement d'installation."""
    m = _AIDE_INSTALLER.fullmatch(s)
    if not m or _PAS_INSTALLER.search(s):
        return None
    objet = m[1]
    if re.search(r"\b(?:sur (?!mon pc|mon ordinateur|pc)|android|iphone|tablette|telephone|mac|linux|box|tele|sans|gratuit|depuis|avec|pour)\b", objet):
        return None
    logiciel = re.search(r"\b(?:programme|logiciel|application|appli|jeu|navigateur|pc|ordinateur)\b", objet)
    if not logiciel:
        import jarvis_actions_ia
        import jarvis_commandes
        if objet not in jarvis_commandes._CLIENT_DIT and not jarvis_actions_ia._CONNUS.fullmatch(objet):
            return None
    return ("" if logiciel else "S'il s'agit d'un logiciel Windows, voici la marche à suivre. ") + (
        "Dans le Microsoft Store, rechercher son nom et vérifier l'éditeur avant de choisir Installer. "
        "S'il est absent du Store, passer par le site officiel de l'éditeur. Je n'ai lancé aucune installation.")


# 2.17 (objectif 10) : « télécharge le jeu X sur Steam » : c'est le lanceur qui installe, avec le compte de la personne.
# On ne cherche pas « X sur steam » dans le catalogue de Windows.
_LANCEURS_JEU = {"steam": "Steam", "epic games": "Epic Games", "epic": "Epic Games", "gog galaxy": "GOG Galaxy", "gog": "GOG Galaxy",
                 "battle net": "Battle.net", "battle.net": "Battle.net", "battlenet": "Battle.net", "ubisoft connect": "Ubisoft Connect",
                 "ubisoft": "Ubisoft Connect", "uplay": "Ubisoft Connect", "ea app": "EA App", "origin": "EA App",
                 "rockstar": "Rockstar Games", "riot": "Riot Client"}
_JEU_SUR_LANCEUR = re.compile(r"^\W*(?:jarvis\W+)?(?:non[, ]+)?(?:(?:est-ce que )?(?:peux[- ]tu |tu peux |pourrais-tu |tu pourrais )(?:m'|me )?|je (?:veux|voudrais) que tu )?(?:installe|installer|installes|install|telecharge|telecharger)"
                              r"(?:-moi| moi)?\s+.{2,60}?\s+(?:sur|dans|depuis|via|avec|par)\s+(?:le lanceur |le launcher |mon compte |"
                              r"ma bibliotheque )?(" + "|".join(sorted(map(re.escape, _LANCEURS_JEU), key=len, reverse=True)) + r")\W*$")


def _installation_permise():
    try:
        import jarvis_permissions
        return jarvis_permissions.niveau("installation") != "interdit"
    except Exception:
        return False


_VEUT_INSTALLER = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:est-ce que )?(?:tu peux|peux-tu|tu pourrais|pourrais-tu) (?:me |m')?|(?:je (?:veux|voudrais)|j'aimerais) (?:que tu )?)?"
                             r"(?:(?:m')?(?:re)?installe[rsz]?|desinstalle[rsz]?)(?:[- ]moi)?\s+(?!toi\b|-toi\b)\S")
REFUS_PROFIL = "Je n'installe et ne désinstalle rien avec ce profil. Il faut demander à un adulte de le faire avec son profil."


def _restreint():
    import jarvis_enfant, jarvis_extras
    return jarvis_enfant.actif() or jarvis_extras.invite()


def refus_installation(t):
    """2.23 (n° 133) : avec un profil enfant ou invité, aucune installation, même après un « oui »."""
    _installation["id"] = None
    return REFUS_PROFIL if _VEUT_INSTALLER.match(_simple(t)) else None


def _proposer_logiciel(nom, ident, sur=True, faire="installer"):
    """La question avant d'installer ou de retirer ; seul un « oui » dans les 90 secondes, du même profil, la confirme."""
    import time
    import jarvis_commandes, jarvis_installation, jarvis_permissions
    session = jarvis_permissions.session_historique()
    if _restreint():
        _installation["id"] = None
        return REFUS_PROFIL
    if not session or not _installation_permise():
        return "Je ne peux pas confirmer le profil actif. Je n’installe rien."
    if faire == "installer" and jarvis_installation.installe(ident):
        return f"{nom} est déjà installé sur ce PC. Je peux l'ouvrir : « ouvre {jarvis_installation._nom_a_dire(nom)} »."
    jarvis_permissions.annuler_installation()
    _installation.update(id=ident, nom=nom, quand=time.time(), session=session, sujet=jarvis_commandes._dernier_sujet_confirmation, faire=faire)
    fin = _tv("Dis oui pour confirmer, non pour annuler.", "Dites oui pour confirmer, non pour annuler.")
    if faire == "retirer":
        return f"Je désinstalle « {nom} » de ce PC ? " + fin
    qui = jarvis_installation.editeur(ident)
    if not sur:
        return f"Je ne suis pas sûr que ce soit le bon : le plus proche est « {nom} »" + (f", de {qui}" if qui else "") + ". Je l'installe quand même ? " + fin
    return f"J'ai trouvé « {nom} »" + (f", de {qui}" if qui and qui.lower() not in nom.lower() else "") + ". Je l'installe ? " + fin


def _lancer_retrait(ident, nom):
    import threading
    import jarvis_enfant, jarvis_extras, jarvis_installation
    if jarvis_enfant.actif() or jarvis_extras.invite() or not _installation_permise():
        return "Je ne désinstalle rien avec ce profil."
    threading.Thread(target=jarvis_installation.retirer, args=(ident, nom), daemon=True).start()
    return f"Je désinstalle {nom}. Je te préviens dès que c'est fini."


def retirer_programme(s):
    """2.23 (n° 71) : « désinstalle 7-Zip »."""
    if not re.search(r"\bdesinstall", s):
        return None
    import jarvis_enfant, jarvis_extras, jarvis_installation
    nom = jarvis_installation.a_retirer(s)
    if not nom:
        return None
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Je ne désinstalle rien avec ce profil."
    if not _installation_permise():
        return "Les installations sont interdites dans mes permissions."
    try:
        choix, phrase = jarvis_installation.chercher_a_retirer(_lettres_dites(nom))
    except Exception as erreur:
        print("Retrait (2.23) :", type(erreur).__name__, erreur)
        return "Je n'arrive pas à lire la liste des programmes. Tu peux le retirer dans les paramètres de Windows, rubrique Applications. Je n'ai rien désinstallé."
    return phrase or _proposer_logiciel(choix[0], choix[1], faire="retirer")


_INSTALLER_IA = re.compile(r"^\W*(?:jarvis\W+)?(?:installe[rz]?|telecharge[rz]?)(?:[- ]moi)?\s+(?:l'application |l'appli |le logiciel )?(?:de |d')?(chat ?gpt|claude|(?:microsoft )?copilot)\W*$")


def installer_ia(t):
    """2.23 : « installe ChatGPT » : l'application, ou s'en servir avec Jarvis ? La réponse ouvrait d'office une page de réglages."""
    import time
    if _installation["id"] and _NON.match(_simple(t)) and 0 <= time.time() - _installation["quand"] < 90:
        _installation["id"] = None                     # le « non » à la question posée, avant les petites réponses
        return "D'accord, je ne désinstalle rien." if _installation.get("faire") == "retirer" else "D'accord, je n'installe rien."
    m = _INSTALLER_IA.match(_simple(t))
    if not m or not _installation_permise():
        return None
    _installation["id"] = None
    import jarvis_installation
    return jarvis_installation.avant_installation(m[1])


def installer_programme(s):
    import time
    import threading
    if _installation["id"]:
        import jarvis_commandes, jarvis_permissions
        if re.match(r"^(?:jarvis )?(?:oui|non|ok|annule|stop|j'autorise|je confirme)\b", s) and not (_OUI.match(s) or _NON.match(s)):
            _installation["id"] = None
            return ("Cette réponse n’est pas une confirmation claire. J’annule sans rien installer. "
                    "Il faut redemander le logiciel souhaité puis répondre simplement oui ou non.")
        if (_OUI.match(s) and not 0 <= time.time() - _installation["quand"] < 90):
            _installation["id"] = None
            return "La confirmation a expiré. Il faut redemander le logiciel à installer."
        if (not 0 <= time.time() - _installation["quand"] < 90
                or _installation.get("sujet") is not jarvis_commandes._dernier_sujet_confirmation
                or not _installation.get("session")
                or _installation["session"] != jarvis_permissions.session_historique()
                or not (_OUI.match(s) or _NON.match(s))):
            _installation["id"] = None
    if _installation["id"]:
        if _OUI.match(s):
            ident, nom, retrait = _installation["id"], _installation["nom"], _installation.get("faire") == "retirer"
            _installation["id"] = None
            if _restreint():                               # 2.23 (n° 133) : le profil a changé entre la question et le « oui »
                return REFUS_PROFIL
            if retrait:
                return _lancer_retrait(ident, nom)
            try:
                import jarvis_permissions
                if jarvis_permissions.niveau("installation") == "interdit":
                    return "Les installations sont interdites dans mes permissions, je ne le fais pas."
            except Exception:
                return "Je ne peux pas vérifier les permissions. Je n’installe rien."

            import jarvis_installation
            threading.Thread(target=jarvis_installation.installer, args=(ident, nom), daemon=True).start()
            return f"J'installe {nom}. Ça peut prendre quelques minutes ; je te préviens dès que c'est fini."
        if _NON.match(s):
            _installation["id"] = None
            if _installation.get("faire") == "retirer":
                return "D'accord, je ne désinstalle rien."
            return "D'accord, je n'installe rien. Pour réessayer, il faut redemander le logiciel souhaité."
    if re.search(r"\bsans (?:me |te |nous |rien )?(?:demander|confirmation|confirmer|mon accord)\b", str(s or ""), re.I):
        return None                       # « tu peux installer sans me demander » : une permission, pas un logiciel
    import jarvis_installation
    choisi = jarvis_installation.suite(s)              # « je l'ai déjà acheté », « l'application » (n° 80)
    if isinstance(choisi, str):
        return choisi
    if choisi:
        return _proposer_logiciel(choisi[1], choisi[0])
    lanceur = _JEU_SUR_LANCEUR.match(s)
    if lanceur and not (_installation["id"] and time.time() - _installation["quand"] < 90):
        nom = _LANCEURS_JEU[lanceur.group(1)]
        return _tv(f"Je n'installe pas un jeu depuis {nom} moi-même : c'est {nom} qui le télécharge, avec ton compte. "
                   f"Je peux l'ouvrir pour que tu le lances toi-même : dis « ouvre {nom} ».",
                   f"Je n'installe pas un jeu depuis {nom} moi-même : c'est {nom} qui le télécharge, avec votre compte. "
                   f"Je peux l'ouvrir pour que vous le lanciez vous-même : dites « ouvre {nom} ».")
    if re.fullmatch(r"quels? (?:logiciels?|programmes?|applications?) (?:peux-tu|tu peux) installer",s):
        return "Je peux chercher un logiciel par son nom dans le catalogue Windows et demander confirmation avant de l'installer. Quel logiciel veux-tu ?"
    s = re.sub(r"[, ]+s'il (?:te|vous) plait$", "", s)
    m = _INSTALLER.match(s)
    if (not m and _DEBUT_INSTALLER.match(s) and _DANS_TELECHARGEMENTS.search(s.rstrip(" .!?"))
            and not _PAS_INSTALLER.search(s)):
        m = re.match(r"()(.*)", "")                    # phrase longue : l'installateur de Téléchargements, sans nom sûr
        nom, constat = "", "telechargements"
    if not m or _PAS_INSTALLER.search(s):
        return None
    if m.group(1):
        nom, constat = _nom_a_installer(m.group(1).strip())
    # L’article peut faire partie du nom après un type explicite de programme.
    if (constat == "rien" and re.fullmatch(r"(?:le|la|les) [\w-]+(?: [\w-]+){0,4}", nom)
            and re.search(r"\b(?:application|logiciel|programme|appli) ", s)):
        constat = None
    if constat == "rien":
        if re.fullmatch(r"(?:et|ou) (?!puis\b)[a-z]+(?: [a-z]+)+", nom):
            return _tv("Je n'ai pas bien compris le nom. Peux-tu l'épeler ?",
                       "Je n'ai pas bien compris le nom. Pouvez-vous l'épeler ?")
        return None                                    # pas un nom de logiciel : aucune recherche lancée à l'aveugle
    if constat == "appareil":
        return _tv("Je n'installe des logiciels que sur ce PC, pas sur un téléphone, une tablette ou une télévision. "
                   "Je n'ai rien installé.",
                   "Je n'installe des logiciels que sur ce PC, pas sur un téléphone, une tablette ou une télévision. "
                   "Je n'ai rien installé.")
    if constat == "telechargements":
        quoi = f"« {nom} »" if len(nom) >= 2 and not _PAS_UN_NOM.match(nom) else "ce fichier"
        return _tv(f"Je ne lance pas moi-même un installateur rangé dans Téléchargements : je ne peux pas vérifier d'où il vient. "
                   f"Dis « ouvre mes téléchargements », puis lance {quoi} toi-même. Je n'ai rien installé.",
                   f"Je ne lance pas moi-même un installateur rangé dans Téléchargements : je ne peux pas vérifier d'où il vient. "
                   f"Dites « ouvre mes téléchargements », puis lancez {quoi} vous-même. Je n'ai rien installé.")
    nom = _lettres_dites(nom)
    try:
        import jarvis_permissions
        if jarvis_permissions.niveau("installation") == "interdit":
            return "Les installations sont interdites dans mes permissions."
        import jarvis_commandes
        session = jarvis_permissions.session_historique()
        sujet = jarvis_commandes._dernier_sujet_confirmation
        avant = jarvis_installation.avant_installation(nom)       # 2.23 : logiciel payant : c'est dit, avec un gratuit
        if avant:
            return avant
        trouve = _premier_resultat(nom)
    except FileNotFoundError:
        return _tv("Je ne trouve pas winget sur ce PC, je ne peux pas installer de programme tout seul. "
                   "Tu peux chercher ce logiciel dans le Microsoft Store ou sur le site de son éditeur.",
                   "Je ne trouve pas winget sur ce PC, je ne peux pas installer de programme tout seul. "
                   "Vous pouvez chercher ce logiciel dans le Microsoft Store ou sur le site de son éditeur.")
    except Exception as erreur:
        print("Recherche winget (1.75) :", erreur)
        return "Je n'arrive pas à interroger winget pour l'instant."
    if not trouve:
        return f"Je n'ai rien trouvé qui s'appelle « {nom} » dans le catalogue de Windows."
    if (not session or session != jarvis_permissions.session_historique()
            or sujet is not jarvis_commandes._dernier_sujet_confirmation):
        return "Je ne peux pas confirmer le profil actif. Je n’installe rien."
    return _proposer_logiciel(trouve[0], trouve[1], sur=len(trouve) < 3)


def acquittements(s):
    if _MERCI.match(s):
        return "Avec plaisir."
    if _OK.match(s):
        return "Très bien."
    if _FRAGMENT.match(s) and s != "jarvis":
        return "Je n'ai pas bien compris : tu peux répéter ?"
    return None


_ORDRE = (choix_fichier, aide_installation, retirer_programme, installer_programme, secrets, android, messagerie, webcam, nouveautes, windows_a_jour, configuration_suffisante, reglages, acces,
          plein_ecran, google_doc, veille_et_souhaits, ouvrir_par_nom, blague_et_lenteur, silence_claude, liberer_place, acquittements)


def commande(t, brut=None):
    """Renvoie la réponse à dire, ou None si la demande n'est pas de celles-ci."""
    s = _simple(t)
    if not s:
        return None
    for f in _ORDRE:
        try:
            r = f(s)
        except Exception as erreur:
            print(f"Demandes 1.75 ({f.__name__}) :", erreur)
            r = None
        if r:
            return r
    return None
