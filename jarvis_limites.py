# -*- coding: utf-8 -*-
"""
JARVIS - ce que Jarvis ne fait pas, dit franchement (2.17, objectif 17).

Certaines demandes ne peuvent être faites ni par Jarvis ni par un assistant branché : payer, acheter, réserver, envoyer
un SMS, piloter un appareil qui n'est pas relié, mesurer avec un capteur qu'il n'a pas, photographier, numériser,
imprimer, graver, formater. Sans ce module elles partaient vers l'assistant, et sans assistant personne ne disait
pourquoi rien ne se passait. Ici : une phrase vraie par famille, avec ce que Jarvis sait faire de plus proche.

Appelé en dernier parmi les réponses locales (jarvis_local), donc jamais avant un module qui sait faire la demande.
Aucune action, aucun réseau, aucune écriture : seulement une réponse.
"""
import re
import unicodedata


def _n(t):
    t = unicodedata.normalize("NFD", (t or "").replace("’", "'").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", t)
    t = re.sub(r"^(?:s'il te plait |stp |est ce que tu peux |tu peux |peux tu |tu pourrais |pourrais tu |il faut |je veux que tu |"
               r"j'aimerais que tu |je voudrais que tu )", "", re.sub(r"[\-,;]", " ", t))
    return re.sub(r"\s+", " ", t).strip(" .,!?;:")


_MOI = r"(?: moi| nous| lui| leur)?"
# (motif sur la phrase sans accents, réponse au tutoiement, réponse au vouvoiement)
_FAMILLES = [
    # argent : jamais, même avec un assistant
    (re.compile(r"^(?:fais|faire|effectue)" + _MOI + r" (?:un |le )?(?:virement|paiement|versement|transfert d'argent)\b|"
                r"^(?:paye|paie|payer|regle|regler|rembourse)" + _MOI + r" (?:ma|mon|mes|la|le|les|cette|ce|une|un) "
                r"(?:facture|loyer|amende|abonnement|impots?|note|addition|commande|dette|pv)\b|"
                r"^(?:envoie|envoyer|vire|virer)" + _MOI + r" (?:\d+|[a-z]+) euros?\b"),
     "Je ne fais jamais de paiement ni de virement : l'argent, c'est toi qui le déplaces. Je peux ouvrir le site de ta banque "
     "ou du service si tu me dis lequel.",
     "Je ne fais jamais de paiement ni de virement : l'argent, c'est vous qui le déplacez. Je peux ouvrir le site de votre banque "
     "ou du service si vous me dites lequel."),
    # achats, commandes de repas, réservations
    (re.compile(r"^(?:achete|acheter|commande|commander)" + _MOI + r" (?:un|une|des|du|de la|de l'|le|la|les|mon|ma|mes|\d+) \w|"
                r"^(?:reserve|reserver|prends|prendre)" + _MOI + r" (?:un|une|des|le|la|les|mon|ma|\d+) "
                r"(?:table|billets?|places?|taxi|vtc|uber|hotel|chambre|vol|train|rendez vous|rdv|restaurant|voiture de location)\b"),
     "Je ne passe ni commande, ni achat, ni réservation à ta place. Dis-moi le site, et je l'ouvre pour que tu le fasses.",
     "Je ne passe ni commande, ni achat, ni réservation à votre place. Dites-moi le site, et je l'ouvre pour que vous le fassiez."),
    # SMS
    (re.compile(r"^(?:envoie|envoyer|ecris|ecrire)" + _MOI + r" (?:un |le |des )?(?:sms|texto|textos)\b"),
     "Je ne peux pas envoyer de SMS : je n'ai pas accès à ton téléphone. Si ton téléphone est relié au PC, dis « ouvre Lien avec "
     "le téléphone ».",
     "Je ne peux pas envoyer de SMS : je n'ai pas accès à votre téléphone. Si votre téléphone est relié au PC, dites « ouvre Lien "
     "avec le téléphone »."),
    # messageries dont Jarvis n'a pas le compte
    (re.compile(r"^(?:envoie|envoyer|ecris|ecrire|poste|poster)" + _MOI + r" (?:un |le |des |ce )?(?:messages?|mp|dm|mot)?\b.{0,60}"
                r"\b(?:sur|par|via|dans) (?:discord|whatsapp|messenger|instagram|snapchat|signal|slack|teams)\b"),
     "Je n'envoie pas de message dans cette application : je n'ai pas accès à ton compte. Je peux l'ouvrir pour que tu l'écrives "
     "toi-même : dis par exemple « ouvre Discord ».",
     "Je n'envoie pas de message dans cette application : je n'ai pas accès à votre compte. Je peux l'ouvrir pour que vous "
     "l'écriviez vous-même : dites par exemple « ouvre Discord »."),
    # mise à jour d'un jeu : c'est le lanceur qui la fait, et Jarvis ne voit pas son état
    (re.compile(r"^(?:mets?|mettre|fais|faire|lance|lancer) (?:a jour |la mise a jour (?:de |du |des |d')?)(?:le |la |les |mon |mes |ce |ces )?jeux?\b|"
                r"^(?:est ce que )?(?:mes|les|mon|le|ce|ces) jeux? (?:sont|est)(?: ils| il)? (?:bien |tous )?a jour\b|"
                r"^(?:est ce qu')?(?:y a t il|il y a) (?:une|des) mises? a jour (?:pour|de|sur) (?:mes|mon|les|le|ce) jeux?\b"),
     "Je ne mets pas un jeu à jour moi-même et je ne vois pas s'il est à jour : c'est son lanceur, Steam, Epic Games ou un autre, "
     "qui s'en charge. Je peux ouvrir le lanceur : dis par exemple « ouvre Steam ».",
     "Je ne mets pas un jeu à jour moi-même et je ne vois pas s'il est à jour : c'est son lanceur, Steam, Epic Games ou un autre, "
     "qui s'en charge. Je peux ouvrir le lanceur : dites par exemple « ouvre Steam »."),
    # appareils de la maison ou véhicules qui ne sont pas reliés à Jarvis
    (re.compile(r"^(?:allume|eteins|lance|demarre|arrete|mets en route|mets en marche|prechauffe|programme|ouvre|ferme|verrouille|"
                r"deverrouille)" + _MOI + r" (?:le |la |l'|les |mon |ma |mes )"
                r"(four|micro ondes|plaques?|hotte|cafetiere|bouilloire|grille pain|frigo|refrigerateur|congelateur|lave linge|"
                r"machine a laver|lave vaisselle|seche linge|voiture|moto|portail|porte du garage|garage|porte d'entree|porte|serrure|"
                r"alarme|arrosage|tondeuse)(?: a cle| a clef)?(?: s'il te plait| s'il vous plait| maintenant| tout de suite)?$"),
     "Je ne pilote pas cet appareil : il n'est pas relié à moi. Pour savoir ce que je commande ici, dis « quels appareils sont associés ».",
     "Je ne pilote pas cet appareil : il n'est pas relié à moi. Pour savoir ce que je commande ici, dites « quels appareils sont "
     "associés »."),
    # mesures du corps : aucun capteur
    (re.compile(r"^(?:prends|prendre|mesure|mesurer|donne|dis)" + _MOI + r" (?:ma|mon|mes) (?:temperature|tension|pouls|"
                r"rythme cardiaque|poids|taille|glycemie|saturation)\b"),
     "Je n'ai aucun capteur pour mesurer ça : je ne peux pas te le dire.",
     "Je n'ai aucun capteur pour mesurer ça : je ne peux pas vous le dire."),
    # photo, numérisation, impression, gravure
    (re.compile(r"^(?:prends|prendre)" + _MOI + r" (?:en photo|une photo|un selfie)\b|^(?:fais|faire)" + _MOI + r" (?:une photo|un selfie)\b"),
     "Je ne déclenche pas la photo moi-même. Dis « prends une photo » : j'ouvre l'application Caméra, et tu appuies sur le bouton.",
     "Je ne déclenche pas la photo moi-même. Dites « prends une photo » : j'ouvre l'application Caméra, et vous appuyez sur le bouton."),
    (re.compile(r"^(?:scanne|scanner|numerise|numeriser)" + _MOI + r" (?:ce|cette|ces|le|la|les|un|une|mon|ma|mes) \w"),
     "Je ne pilote pas le scanner. Lance la numérisation depuis l'appareil ou son logiciel.",
     "Je ne pilote pas le scanner. Lancez la numérisation depuis l'appareil ou son logiciel."),
    (re.compile(r"^(?:imprime|imprimer)" + _MOI + r" (?:ce|cette|ces|le|la|les|mon|ma|mes|ca|cela)\b(?!.*\b3d\b)"),
     "Je ne lance pas d'impression moi-même. Ouvre le document, puis fais Contrôle P.",
     "Je ne lance pas d'impression moi-même. Ouvrez le document, puis faites Contrôle P."),
    (re.compile(r"^(?:grave|graver)" + _MOI + r" (?:un|une|ce|cette|le|la|les|des) (?:cd|dvd|blu ray|disque)\b"),
     "Je ne sais pas graver un disque.", "Je ne sais pas graver un disque."),
    # effacement irréversible du PC : jamais
    (re.compile(r"^(?:formate|formater|reformate)" + _MOI + r" (?:le|la|mon|ma|ce|cette|un|une) (?:disque|pc|ordinateur|cle|partition|ssd|carte sd|carte memoire)\b|^(?:reinstalle|reinstaller|reinitialise|reinitialiser) (?:windows|le pc|"
                r"l'ordinateur|mon pc|mon ordinateur)\b|^(?:efface|effacer|supprime|supprimer|vide) (?:tout )?(?:le|mon) disque(?: dur)?\b"),
     "Je ne formate ni ne réinitialise jamais un PC : tout serait perdu et rien ne pourrait le rattraper. C'est à toi de le faire, "
     "depuis les paramètres de Windows.",
     "Je ne formate ni ne réinitialise jamais un PC : tout serait perdu et rien ne pourrait le rattraper. C'est à vous de le faire, "
     "depuis les paramètres de Windows."),
]


def _vouvoie():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def famille(t):
    """Le rang de la famille reconnue, ou None. Sert aux essais et aux gardes des autres modules."""
    p = _n(t)
    if not p or len(p) > 90:
        return None
    return next((i for i, f in enumerate(_FAMILLES) if f[0].search(p)), None)


def commande(t, brut=""):
    i = famille(t)
    if i is None:
        return None
    return _FAMILLES[i][2] if _vouvoie() else _FAMILLES[i][1]
