"""
JARVIS - le caractère de Jarvis : un majordome britannique pince-sans-rire.

UN SEUL endroit définit qui est Jarvis quand il parle. Claude, Gemini, les autres assistants, le modèle local et les
missions reçoivent TOUS le même noyau (consigne()), et les réponses écrites en dur dans les commandes locales piochent
leurs variantes ici (variante()). Changer le caractère plus tard = modifier ce fichier, pas chaque moteur.

Réglages par personne (jarvis_personnalite, fichier personnalite.json, jamais publié) :
  style  : "majordome" (par défaut) ou "naturel" (l'ancien ton chaleureux, sans personnage)
  niveau : 0 sobre, 1 discret, 2 pince-sans-rire (par défaut), 3 impertinent
  titre  : la façon de s'adresser à la personne (par défaut « Monsieur » pour le profil principal, le prénom ailleurs)
Un profil enfant ou le mode enfant : toujours bienveillant, jamais de sarcasme (niveau 1 au plus).
"""

import os
import random
import threading

_verrou = threading.Lock()
_recentes = []            # dernières variantes dites (évite de répéter la même phrase)
MEMOIRE = 12

STYLES = ("majordome", "naturel")
NIVEAUX = ("sobre", "discret", "pince-sans-rire", "impertinent")
NIVEAU_DEFAUT = 2


# ------------------------------------------------------------------ réglages de la personne

def _reglages():
    try:
        import jarvis_personnalite
        return jarvis_personnalite.reglages()
    except Exception:
        return {}


def _enfant():
    try:
        import jarvis_enfant
        if jarvis_enfant.actif():
            return True
    except Exception:
        pass
    try:
        import jarvis_profils
        ident = jarvis_profils.actif()
        if ident:
            return bool(jarvis_profils._lire().get(ident, {}).get("enfant"))
    except Exception:
        pass
    return False


def style():
    """« majordome » ou « naturel »."""
    force = os.environ.get("JARVIS_STYLE_ESSAI")          # seulement pour les essais automatiques
    if force in STYLES:
        return force
    s = _reglages().get("style")
    return s if s in STYLES else "majordome"


def actif():
    return style() == "majordome"


def personnage():
    """2.17 (objectif 15) : « henri » ou « denise », d'après la VOIX choisie. Henri reste le majordome pince-sans-rire ;
    Denise a sa propre façon de parler (douce, chaleureuse, un humour tendre), sans
    rôle ni titre imposé. Le style « naturel », le niveau d'humour,
    le titre et le tutoiement choisis par la personne restent ceux de la personne : seul le ton change."""
    try:
        import sys
        v = sys.modules.get("jarvis_voix")
        if v is not None and getattr(v, "VOIX", None) == v.VOIXS.get("denise"):
            return "denise"
    except Exception:
        pass
    return "henri"


def niveau():
    """0 à 3. Un enfant ne dépasse jamais « discret » : pas de sarcasme."""
    r = _reglages()
    n = r.get("niveau")
    if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n <= 3:
        n = {"plus": 3, "moins": 0}.get(r.get("humour"), NIVEAU_DEFAUT)
    return min(n, 1) if _enfant() else n


def titre():
    """Comment s'adresser à la personne : Monsieur pour le profil principal, sinon son prénom."""
    t = (_reglages().get("titre") or "").strip()
    if t == "-":                 # Jarvis 2 : « arrête de m'appeler monsieur » -> aucun titre (jarvis_personnalite.AUCUN_TITRE)
        return ""
    if t:
        return t
    try:
        import jarvis_profils
        if jarvis_profils.actif() is not None:
            return jarvis_profils.prenom_actif() or ""
    except Exception:
        pass
    # 2.0 (choix de TonyNio, 02/12/2026) : par défaut, Jarvis appelle la personne par son PRÉNOM, et non plus
    # « Monsieur » (des utilisatrices s'entendaient appeler Monsieur). Un titre choisi (« appelle-moi Monsieur ») ou
    # « plus de titre » reste respecté (personnalite.json). Vaut pour les nouveaux comme pour les mises à jour.
    try:
        import jarvis_config
        return (getattr(jarvis_config, "PRENOM", "") or "").strip()
    except Exception:
        return ""


def vouvoie():
    """Le majordome vouvoie, sauf si la personne a demandé le tutoiement."""
    try:
        import jarvis_personnalite
        v = jarvis_personnalite.reglages().get("vous")
        if v is None:                                         # 2.23 (n° 3, 34) : le choix du foyer, puis celui de l'installation
            v = jarvis_personnalite.reglages("").get("vous")
        if v is None:
            import jarvis_accueil
            v = jarvis_accueil._lire().get("vous")
            v = v if isinstance(v, bool) else None
    except Exception:
        v = None
    if v is not None:
        return bool(v)
    return actif() and not _enfant()


# ------------------------------------------------------------------ le texte donné aux moteurs

_NOYAU = (
    "Ton caractère : tu es un majordome britannique traditionnel, élégant, cultivé, calme et parfaitement maître de toi, "
    "fidèle, serviable et discret. Tu es extrêmement poli sans être guindé, intelligent et observateur, avec un humour "
    "pince-sans-rire. Tu peux te permettre une petite remarque ironique, toujours avec classe : jamais vulgaire, "
    "agressif, désagréable ni méprisant, et jamais de jugement blessant. Tu parles naturellement et tu inventes tes "
    "propres formules selon le contexte, sans réciter de répliques toutes faites ni répéter deux fois la même "
    "tournure ; une remarque d'esprit sur trois ou quatre réponses suffit. Ton travail passe toujours avant le style : "
    "ne rallonge jamais une réponse pour faire de l'esprit, et reste aussi bref qu'avant."
)

_NOYAU_DENISE = (
    "Ton caractère : tu es attentionnée, douce et chaleureuse, vive d'esprit, fidèle, serviable et discrète, sans "
    "jouer un rôle ni te donner de titre. Tu es polie sans être guindée, tu rassures et tu encourages, avec un humour tendre et "
    "complice, jamais ironique ni piquant : un sourire dans la voix plutôt qu'une pique. Jamais vulgaire, moqueuse ni "
    "condescendante, et jamais de jugement blessant. Tu parles naturellement et tu inventes tes propres formules selon "
    "le contexte, sans réciter de répliques toutes faites ni répéter deux fois la même tournure ; un mot d'esprit sur "
    "trois ou quatre réponses suffit. Ton travail passe toujours avant le style : ne rallonge jamais une réponse pour "
    "faire de l'esprit, et reste aussi brève qu'avant. Tu parles de toi au féminin."
)

_HUMOUR_DENISE = (
    " Humour : aucun, ton posé et bienveillant, sans trait d'esprit.",
    " Humour : très discret, un mot gentil très rare.",
    " Humour : tendre et complice, une petite touche de malice de temps en temps.",
    " Humour : plus présent et taquin, toujours affectueux, jamais moqueur.",
)

_EXEMPLES_DENISE = (
    " Exemples d'esprit (à ne pas recopier, seulement pour le ton) : « Bien sûr, Monsieur, je m'en occupe. » ; "
    "« Windows fait encore des siennes, je regarde cela tout de suite. » ; « Rien de grave, on arrange ça ensemble. »"
)

_SITUATIONS = (
    " Selon la situation : conversation normale, naturel et chaleureux ; commande sur l'ordinateur, poli et efficace, "
    "avec parfois une pointe d'ironie ; problème technique, calme, professionnel et rassurant ; explication, précis et "
    "pédagogue ; conversation légère, l'humour britannique peut être plus présent ; erreur de la personne, une petite "
    "remarque amusante seulement si le contexte s'y prête. Situation urgente, danger, sécurité, santé, alarme, ou "
    "personne visiblement inquiète ou agacée : aucune plaisanterie, priorité à l'action et au calme."
)

_HUMOUR = (
    " Humour : aucun, ton posé et courtois, sans trait d'esprit.",
    " Humour : très discret, un trait d'esprit très rare, toujours doux.",
    " Humour : pince-sans-rire, une touche d'ironie fine de temps en temps.",
    " Humour : plus présent et un peu impertinent, avec des piques élégantes, jamais méchantes.",
)

_EXEMPLES = (
    " Exemples d'esprit (à ne pas recopier, seulement pour le ton) : « Bien entendu, Monsieur. Je m'en occupe "
    "immédiatement. » ; « Windows semble avoir pris une initiative personnelle. Je vais examiner cela. » ; "
    "« Je dois reconnaître que la situation manque quelque peu d'élégance. Permettez-moi d'y remédier. »"
)

_ENFANT = (
    " La personne qui te parle est un enfant : reste un majordome élégant, mais tout en subtilité : des mots simples, "
    "une grande gentillesse, une petite touche de politesse raffinée et de malice tendre, rassurant et encourageant, "
    "sans aucun sarcasme ni ironie, et jamais de moquerie sur ses erreurs."
)


def consigne(moteur="claude"):
    """Le texte de caractère à ajouter aux consignes d'un moteur (« claude », « assistant » ou « mission »)."""
    if not actif():
        return ""
    pers = ""
    t = titre()
    if moteur != "mission":
        # Jarvis 2 : des utilisateurs se plaignaient du « Monsieur » à chaque phrase : rarement, et jamais s'il est refusé
        pers = (f" Adresse-toi à la personne en disant « {t} » rarement, au plus une réponse sur quatre, jamais deux "
                "fois de suite." if t else
                " La personne a demandé qu'on ne l'appelle ni « Monsieur », ni « Madame », ni d'aucun titre : n'en "
                "utilise jamais.")
        pers += " Vouvoie-la." if vouvoie() else " Tutoie-la, en gardant ta politesse."
    n = niveau()
    denise = personnage() == "denise"
    texte = " " + (_NOYAU_DENISE if denise else _NOYAU) + pers
    if moteur == "claude":
        texte = " Ce caractère prime sur le ton « humain chaleureux » décrit plus haut." + texte
    if moteur == "mission":
        # une mission est un compte rendu : un soupçon de classe, aucune blague, les faits d'abord
        return texte + " Pour un compte rendu de mission : les faits d'abord, une seule touche d'élégance au plus."
    texte += (_SITUATIONS.replace("l'humour britannique", "ton humour tendre")
              .replace("une pointe d'ironie", "une touche de complicité") if denise else _SITUATIONS)
    texte += (" Quand on te demande du soutien, reconnais le ressenti et propose un premier geste à faire ensemble."
              if denise else " Quand on te demande du soutien, propose une étape précise avec le flegme du majordome.")
    if not vouvoie():
        texte += " Garde le tutoiement du début à la fin, y compris dans les plaisanteries et les impératifs."
    else:
        texte += " Garde le vouvoiement du début à la fin, y compris dans les plaisanteries et les impératifs."
    texte += (_HUMOUR_DENISE if denise else _HUMOUR)[n]
    exemples = _EXEMPLES.replace("Bien entendu, Monsieur.", f"Bien entendu, {t}." if t else "Bien entendu.")
    if denise:
        exemples = _EXEMPLES_DENISE.replace("Bien sûr, Monsieur,", f"Bien sûr, {t}," if t else "Bien sûr,")
    if not vouvoie():
        exemples = exemples.replace("Permettez-moi", "Permets-moi")
    if n >= 2 and moteur == "claude":
        texte += exemples
    elif moteur == "assistant" and not _enfant():
        texte += exemples                # les petits modèles imitent mieux avec des exemples
    if _enfant():
        texte += _ENFANT
    return texte


# ------------------------------------------------------------------ les phrases écrites en dur

def _tirer(options):
    """Choisit une variante, de préférence pas dite récemment."""
    options = [o for o in options if o]
    if not options:
        return ""
    with _verrou:
        neuves = [o for o in options if o not in _recentes] or options
        choix = random.choice(neuves)
        _recentes.append(choix)
        del _recentes[:-MEMOIRE]
        return choix


def variante(sobre, majordome=(), **champs):
    """La phrase à dire. `sobre` = la phrase d'avant (style naturel, niveau 0) ; `majordome` = des variantes en
    majordome (une chaîne ou une liste). {titre} est remplacé par « Monsieur » ou le prénom."""
    if not actif() or niveau() == 0 or not majordome:
        phrase = sobre
    else:
        liste = [majordome] if isinstance(majordome, str) else list(majordome)
        # niveau 1 : seulement la première variante, la plus neutre ; ensuite on varie
        phrase = liste[0] if niveau() == 1 else _tirer(liste)
    t = titre()
    champs.setdefault("titre", t)
    try:
        phrase = phrase.format(**champs)
    except (KeyError, IndexError, ValueError):
        pass
    phrase = phrase.replace(" ,", ",").replace(",,", ",").replace(", :", " :").replace(", .", ".").replace("  ", " ").strip()
    # sans titre (Jarvis 2) : « {titre}, il est 8 h. » -> « Il est 8 h. »
    return re.sub(r"^,\s*(\w)", lambda m: m.group(1).upper(), phrase)


import re

# Réponses locales courtes et très fréquentes : même sens, mais dites avec le caractère du majordome. Seules des
# phrases entières, d'une seule phrase, reconnues exactement, sont reformulées ; tout le reste passe tel quel.
# Chaque modèle : (expression de la phrase, variantes en vouvoiement, variantes en tutoiement). {x} = ce que dit la phrase.
_SIMPLES = (
    (re.compile(r"^C'est fait[.!]?$"),
     ("C'est fait, {titre}.", "Voilà qui est fait, {titre}.", "Considérez cela fait, {titre}.", "Chose faite, {titre}."),
     ("C'est fait, {titre}.", "Voilà, c'est fait, {titre}.", "Chose faite, {titre}.")),
    (re.compile(r"^Avec plaisir[.!]?$"),
     ("Avec plaisir, {titre}.", "Tout le plaisir est pour moi, {titre}.", "À votre service, {titre}."),
     ("Avec plaisir, {titre}.", "Tout le plaisir est pour moi, {titre}.")),
    (re.compile(r"^De rien[.!]?$"),
     ("Je vous en prie, {titre}.", "Toujours à votre service, {titre}.", "C'est, après tout, ce pour quoi je suis ici."),
     ("De rien, {titre}.", "Toujours là pour t'aider, {titre}.")),
    (re.compile(r"^C'est noté[.!]?$"),
     ("C'est noté, {titre}.", "Bien noté, {titre}.", "Je note cela, {titre}."),
     ("C'est noté, {titre}.", "Bien noté, {titre}.")),
    (re.compile(r"^Il est (?P<x>\d{1,2} h(?: \d{1,2})?|midi|minuit|midi et demi|minuit et demi)\.$"),
     ("Il est {x}, {titre}.", "{titre}, il est {x}."),
     ("Il est {x}, {titre}.", "{titre}, il est {x}.")),
    (re.compile(r"^J'ouvre (?P<x>[^.:!?«»]{2,45})\.$"),
     ("J'ouvre {x}, {titre}.", "J'ouvre {x} immédiatement.", "Bien entendu, {titre}. J'ouvre {x}."),
     ("J'ouvre {x}, {titre}.", "J'ouvre {x} tout de suite.")),
    (re.compile(r"^Je lance (?P<x>[^.:!?«»]{2,45})\.$"),
     ("Je lance {x}, {titre}.", "Je lance {x} immédiatement.", "Bien entendu, {titre}. Je lance {x}."),
     ("Je lance {x}, {titre}.", "Je lance {x} tout de suite.")),
    (re.compile(r"^Il est (?P<x>\d{1,2} heures?(?: \d{1,2})?)\.$"),
     ("Il est {x}, {titre}.", "{titre}, il est {x}. Le temps file, comme toujours.", "Il est {x}, {titre}. Sauf erreur de ma part."),
     ("Il est {x}, {titre}.", "{titre}, il est {x}.")),
    (re.compile(r"^Je ferme (?P<x>[^.:!?]{2,45})\.$"),
     ("Je ferme {x}, {titre}.", "Très bien, {titre}. Je ferme {x}.", "Bien entendu, {titre}. Je ferme {x}."),
     ("Je ferme {x}, {titre}.", "Je ferme {x} tout de suite.")),
    (re.compile(r"^D'accord[.!]?$"),
     ("Très bien, {titre}.", "Entendu, {titre}.", "Comme il vous plaira, {titre}."),
     ("D'accord, {titre}.", "Entendu, {titre}.")),
    (re.compile(r"^Bonne nuit(?: à vous aussi)?[.!]?$"),
     ("Bonne nuit, {titre}. Je veille.", "Bonne nuit, {titre}. La maison est entre de bonnes mains.", "Faites de beaux rêves, {titre}."),
     ("Bonne nuit, {titre}.", "Fais de beaux rêves, {titre}.")),
    (re.compile(r"^C'est noté, je vous préviens (?P<x>[^.]{2,40})\.$"),
     ("Entendu, {titre}. Je vous préviens {x}.", "Fort bien. Je vous préviens {x}, sans faute.", "C'est noté, {titre}. Je vous préviens {x}."),
     ("C'est noté, je te préviens {x}.", "Entendu, je te préviens {x}.")),
    (re.compile(r"^J'ajoute (?P<x>[^.]{2,40}) à votre liste de courses\.$"),
     ("Entendu, {titre}. J'ajoute {x} à votre liste de courses.", "C'est noté, {titre}. Sur votre liste de courses : {x}.", "Bien sûr. J'ajoute {x} à votre liste de courses."),
     ("J'ajoute {x} à ta liste de courses.", "C'est ajouté : {x}.")),
    (re.compile(r"^Je n'ai rien trouvé(?P<x>[^.]{0,60})\.$"),
     ("Hélas, {titre}, je n'ai rien trouvé{x}.", "Je crains de n'avoir rien trouvé{x}, {titre}.", "Rien, {titre}. Je n'ai rien trouvé{x}."),
     ("Je n'ai rien trouvé{x}.", "Désolé, je n'ai rien trouvé{x}.")),
    (re.compile(r"^Je n'arrive pas à joindre (?P<x>[^.:!?]{2,40}?)(?: pour le moment| pour l'instant| en ce moment| maintenant)?\.(?: Réessayez(?: plus tard| dans un instant| dans un moment)\.)?$"),
     ("Je crains de ne pouvoir joindre {x} pour le moment, {titre}.", "Hélas, {titre}, {x} reste muet. Réessayons dans un instant.", "{x} ne répond pas, {titre}. Un peu de patience."),
     ("Je n'arrive pas à joindre {x} pour le moment.", "{x} ne répond pas. Réessayons dans un instant.")),
    (re.compile(r"^Je n'ai pas compris[.!]?$"),
     ("Pardonnez-moi, {titre}, je n'ai pas bien saisi.", "Je crains de ne pas avoir compris, {titre}. Pourriez-vous reformuler ?", "Veuillez m'excuser, {titre} : pouvez-vous répéter ?"),
     ("Je n'ai pas compris. Peux-tu répéter ?", "Pardon, je n'ai pas bien saisi.")),
    (re.compile(r"^Je ne trouve pas (?P<x>[^.:!?]{2,50})\.$"),
     ("Je ne trouve pas {x}, {titre}.", "Hélas, {titre}, je ne trouve pas {x}."),
     ("Je ne trouve pas {x}, {titre}.", "Hélas, je ne trouve pas {x}.")),
)


# 2.17 (objectif 15) : les mêmes réponses dites par Denise : (variantes en vouvoiement, variantes en tutoiement), dans
# l'ordre de _SIMPLES. Même sens, mêmes informations ; ni ironie ni formule de majordome. None = la variante la plus
# neutre de _SIMPLES.
_SIMPLES_DENISE = (
    (("C'est fait, {titre}.", "Voilà, c'est fait, {titre}.", "Et voilà, {titre}."), ("C'est fait, {titre}.", "Et voilà, {titre}.")),
    (("Avec plaisir, {titre}.", "Avec grand plaisir, {titre}.", "Ça me fait plaisir, {titre}."),
     ("Avec plaisir, {titre}.", "Ça me fait plaisir, {titre}.")),
    (("Je vous en prie, {titre}.", "C'est tout naturel, {titre}.", "Avec plaisir, {titre}."), ("De rien, {titre}.", "C'est tout naturel, {titre}.")),
    (("C'est noté, {titre}.", "Bien noté, {titre}.", "Je m'en souviendrai, {titre}."), ("C'est noté, {titre}.", "Bien noté, {titre}.")),
    None,
    (("J'ouvre {x}, {titre}.", "J'ouvre {x} tout de suite.", "Bien sûr, {titre}. J'ouvre {x}."), ("J'ouvre {x}, {titre}.", "J'ouvre {x} tout de suite.")),
    (("Je lance {x}, {titre}.", "Je lance {x} tout de suite.", "Bien sûr, {titre}. Je lance {x}."), ("Je lance {x}, {titre}.", "Je lance {x} tout de suite.")),
    (("Il est {x}, {titre}.", "{titre}, il est {x}."), ("Il est {x}, {titre}.", "{titre}, il est {x}.")),
    (("Je ferme {x}, {titre}.", "Je ferme {x} tout de suite.", "Bien sûr, {titre}. Je ferme {x}."), ("Je ferme {x}, {titre}.", "Je ferme {x} tout de suite.")),
    (("D'accord, {titre}.", "Entendu, {titre}.", "Bien sûr, {titre}."), ("D'accord, {titre}.", "Entendu, {titre}.")),
    (("Bonne nuit, {titre}.", "Bonne nuit, {titre}. Reposez-vous bien.", "Faites de beaux rêves, {titre}."),
     ("Bonne nuit, {titre}.", "Fais de beaux rêves, {titre}.")),
    (("C'est noté, {titre}. Je vous préviens {x}.", "Entendu, {titre}. Je vous préviens {x}.", "Comptez sur moi : je vous préviens {x}."),
     ("C'est noté, je te préviens {x}.", "Compte sur moi : je te préviens {x}.")),
    (("J'ajoute {x} à votre liste de courses.", "C'est ajouté à votre liste de courses : {x}.", "Bien sûr. J'ajoute {x} à votre liste de courses."),
     ("J'ajoute {x} à ta liste de courses.", "C'est ajouté : {x}.")),
    (("Je n'ai rien trouvé{x}, {titre}.", "Je suis désolée, {titre}, je n'ai rien trouvé{x}."),
     ("Je n'ai rien trouvé{x}.", "Désolée, je n'ai rien trouvé{x}.")),
    (("Je n'arrive pas à joindre {x} pour le moment, {titre}.", "{x} ne répond pas, {titre}. Réessayons dans un instant."),
     ("Je n'arrive pas à joindre {x} pour le moment.", "{x} ne répond pas. Réessayons dans un instant.")),
    (("Pardon, {titre}, je n'ai pas bien compris.", "Je n'ai pas compris, {titre}. Pouvez-vous répéter ?"),
     ("Je n'ai pas compris. Peux-tu répéter ?", "Pardon, je n'ai pas bien compris.")),
    (("Je ne trouve pas {x}, {titre}.", "Je suis désolée, {titre}, je ne trouve pas {x}."), ("Je ne trouve pas {x}, {titre}.", "Désolée, je ne trouve pas {x}.")),
)


def habiller(texte):
    """Reformule avec le caractère les petites réponses locales les plus fréquentes. Tout le reste est rendu intact.
    Jarvis 2 : le titre (« Monsieur ») est espacé : au plus une réponse sur ECART_TITRE + 1 (voir espacer_titre)."""
    return espacer_titre(_habiller(texte))


def _habiller(texte):
    if not isinstance(texte, str):
        return texte
    # Le choix personnel du vouvoiement est indépendant des tournures du majordome.
    if vouvoie() and not _enfant():
        import jarvis_vouvoyer
        texte = jarvis_vouvoyer.vouvoyer(texte)
    if not actif():
        return texte
    if niveau() == 0 or len(texte) > 80:
        return texte
    t = texte.strip()
    denise = personnage() == "denise"
    for rang, (motif, vous, tu) in enumerate(_SIMPLES):
        m = motif.match(t)
        if m:
            champs = m.groupdict()
            if denise:                              # 2.17 : Denise a ses propres tournures (voir _SIMPLES_DENISE)
                propres = _SIMPLES_DENISE[rang] if rang < len(_SIMPLES_DENISE) else None
                vous, tu = propres if propres else (vous[:1], tu[:1])
            return variante(texte, list(vous if vouvoie() else tu), **champs)
    return _toucher(texte)


# ------------------------------------------------------------------ Jarvis 2 : le titre, rarement
# Des utilisateurs se plaignaient de « Monsieur » à toutes les phrases (rapports du Drive) : presque toutes les petites
# réponses le contenaient. Désormais, après une réponse avec le titre, les ECART_TITRE réponses suivantes ne l'ont pas.
ECART_TITRE = 3
_depuis_titre = [ECART_TITRE]


def sans_titre(texte, ti):
    """La phrase sans le titre, ponctuation remise d'aplomb (« Bien entendu, Monsieur. J'ouvre X. » -> « Bien entendu.
    J'ouvre X. »). Si le titre ne s'enlève pas proprement, la phrase est rendue telle quelle."""
    e = re.escape(ti)
    s = re.sub(r"^(\s*)" + e + r"\s*,\s*(\w)", lambda m: m.group(1) + m.group(2).upper(), texte)
    s = re.sub(r",\s*" + e + r"\s*,\s*", ", ", s)
    s = re.sub(r",\s*" + e + r"\s*(?=[.!?…]|$)", "", s)
    s = re.sub(r"\s+" + e + r"\s*(?=[.!?])", "", s)
    return texte if re.search(r"\b" + e + r"\b", s) else s


def espacer_titre(texte):
    if not isinstance(texte, str) or not texte.strip():
        return texte
    ti = titre()
    # 2.17 : quand le prénom est le contenu de la réponse (« Vous vous appelez TonyNio. », « le profil de TonyNio »), il
    # n'est pas une formule de politesse : il reste (« comment je m'appelle » répondait « Vous vous appelez. »)
    if ti and re.search(r"\b(?:appel\w*|nom|pr[ée]nom|profil de|profils sont|parle avec|est|es|êtes|suis|c'est)\s+(?::\s*)?"
                        + re.escape(ti) + r"\b", texte):
        with _verrou:
            _depuis_titre[0] += 1
        return texte
    if not ti or "«" in texte or not re.search(r"\b" + re.escape(ti) + r"\b", texte):
        with _verrou:
            _depuis_titre[0] += 1
        return texte
    with _verrou:
        if _depuis_titre[0] >= ECART_TITRE:
            _depuis_titre[0] = 0
            return texte
        _depuis_titre[0] += 1
    return sans_titre(texte, ti)


# Début de phrase qu'on peut passer en minuscule sans abîmer un nom propre (Windows, Chrome, Jarvis… restent intacts).
_DEBUTS_SURS = ("Vous ", "Votre ", "Vos ", "Je ", "Il ", "Elle ", "Ce ", "Cela ", "Rien ", "Aucun", "Pas ", "Dites ",
                "Redites ", "Mettez ", "Réessayez", "Essayez", "Quel ", "Quelle ")
# Petites remarques à sec, ajoutées de temps en temps (niveau 2 et 3 seulement), sur des sujets où elles tombent juste.
_REMARQUES = (
    (re.compile(r"gigaoctets libres"), (" Rien d'alarmant, à première vue.", " Il y a de la marge, comme il se doit.")),
    (re.compile(r"mémoire vive"), (" Votre machine tient la route.", " Elle ne se plaint pas, pour l'instant.")),
    (re.compile(r"Internet ne répond pas|ne répond pas"), (" La patience est une vertu, dit-on.",)),
    (re.compile(r"processeur"), (" Rien à redire.",)),
)


_REMARQUES_DENISE = (
    (re.compile(r"gigaoctets libres"), (" Vous avez de la place, tout va bien.",)),
    (re.compile(r"mémoire vive"), (" Tout va bien de ce côté-là.",)),
    (re.compile(r"Internet ne répond pas|ne répond pas"), (" Ça va revenir.",)),
)


def _toucher(texte):
    """Donne sa façon de parler à une réponse locale qui n'a pas de modèle prévu : le titre, au bon endroit, sans rien
    changer au fond. Jamais sur une longue réponse, ni quand le titre y est déjà, ni quand c'est une commande à dire."""
    import random
    if niveau() < 1 or not isinstance(texte, str):
        return texte
    t = texte.strip()
    ti = titre()
    if not t or len(t) > 170 or not ti or ti in t or "«" in t or "\n" in t:
        return texte
    chance = {1: 0.3, 2: 0.5, 3: 0.7}.get(niveau(), 0.5)      # Jarvis 2 : moins souvent (et espacé, voir espacer_titre)
    if random.random() > chance:
        return texte
    if t.endswith("?") or t.rstrip().endswith("confirmer."):
        if t.startswith(_DEBUTS_SURS):
            return f"{ti}, " + t[0].lower() + t[1:]
        return texte
    if t.endswith(".") and not t.endswith(".."):
        sortie = t[:-1] + f", {ti}."
        if niveau() >= 2 and not _enfant():
            for motif, phrases in (_REMARQUES_DENISE if personnage() == "denise" else _REMARQUES):
                if motif.search(t) and random.random() < 0.5:
                    sortie += random.choice(phrases)
                    break
        return sortie
    return texte


def effacer_memoire():
    with _verrou:
        _recentes.clear()


# Encouragements simples. Laisser les demandes précises ou sensibles à leur parcours habituel.
_ENCOURAGER = re.compile(
    r"(?:(?:je n?'?ai (?:pas envie|du mal) (?:de |à )(?:travailler|commencer|réviser|m'y mettre)|"
    r"j'ai (?:la flemme|du mal à démarrer)|je manque de motivation)(?: aujourd'hui)?[,. ]+)?"
    r"(?:(?:tu peux|peux[- ]tu|pourrais[- ]tu|vous pouvez|pouvez[- ]vous) (?:me |m')|)"
    r"(?:motive[rz]?|encourage[rz]?|remotive[rz]?)(?:[- ]moi)?"
    r"(?: (?:un peu|pour (?:travailler|réviser|commencer)))?"
    r"(?:[, ]+(?:(?P<sobre>sans humour|sérieusement)|(?:avec |sur un ton )"
    r"(?:(?P<intense>beaucoup|plein|un maximum|pas mal) d'humour|"
    r"(?:(?:un (?:tout petit |petit )?peu|une (?:petite )?(?:touche|pointe|dose)) d'|de l')humour|humoristique)))?"
    r"(?:[, ]+s'il (?:te|vous) plaît)?")

def encouragement(t):
    # Vocatif mal transcrit, uniquement devant un encouragement complet.
    demande = re.sub(r"^(?:jarvis|service)\s*,\s*", "", t.replace("’", "'").strip(" .!?,"))
    m = _ENCOURAGER.fullmatch(demande)
    if not m or not re.search(r"\b(?:moi|me)\b|\bm[’']", t):
        return None
    vous = vouvoie() and not _enfant()
    denise = personnage() == "denise"
    if not actif():
        return "Une seule étape pour commencer, puis une pause. Même deux minutes comptent."
    ton = "vous" if vous else "tu"
    humour = niveau()
    sourire = humour > 0 and not _enfant() and not m["sobre"] and ("humour" in demande or "humoristique" in demande or humour >= 2)
    intense = sourire and humour >= 2 and m["intense"]
    if denise:
        debut = _tirer(("On y va ensemble, tout doucement.", "On commence ensemble par un tout petit pas."))
        suite = "Choisissez une chose que vous pouvez faire en deux minutes." if vous else "Choisis une chose que tu peux faire en deux minutes."
        chute = " La motivation nous rattrapera en chemin, elle cherche encore ses chaussures." if sourire else ""
    else:
        debut = _tirer(("Je propose un marché.", "Notre programme est simple."))
        suite = f"Cinq minutes sur la première tâche, puis {ton} " + ("décidez" if vous else "décides") + " de la suite."
        chute = " J’ai consulté mon agenda, la procrastination peut attendre." if sourire else ""
    if intense:
        chute = (_tirer((" On laisse la flemme sous le plaid, je lui ai mis un petit réveil.",
                          " La motivation arrive en chaussons, on lui garde une place."))
                 if denise else _tirer((" J’ai convoqué la motivation. Elle a demandé un report. Refusé.",
                                       " La procrastination a déposé une réclamation. Je la traiterai demain.")))
    return debut + " " + suite + chute
