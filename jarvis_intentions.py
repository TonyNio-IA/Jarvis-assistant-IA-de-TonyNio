# -*- coding: utf-8 -*-
"""
JARVIS - registre des intentions et « pourquoi cette réponse ? » (15/12/2026).

Ce que Jarvis comprend tout seul est réparti dans une cascade de plusieurs dizaines d'étapes, dans une dizaine de fichiers
(jarvis_commandes, jarvis_commandes_base, jarvis_demandes*, jarvis_comprendre, jarvis_aiguilleur, jarvis_proche...).
Quand une réponse surprenait, il fallait lire le journal pour savoir QUELLE étape avait répondu.

Ce module est le point central :
  - ETAPES : le registre, une ligne par étape connue (son nom, ce qu'elle comprend, son fichier) ;
  - noter(...) : appelé par jarvis_claude à chaque demande, retient qui a répondu (les 20 dernières, en mémoire) :
    une étape de Jarvis (laquelle), les tâches de fond, ou l'IA ;
  - pourquoi() : la phrase qui l'explique, pour « Jarvis, pourquoi cette réponse ? » ;
  - commande(t) : reconnaît cette question (jamais une autre : « pourquoi le ciel est bleu » part à l'IA comme avant).
Rien n'est écrit sur le disque, rien n'est envoyé : c'est une aide pour comprendre et corriger.
"""
import collections
import re
import threading
import time

# ---------- Le registre : nom de l'étape (tel que jarvis_commandes le note) -> (ce qu'elle comprend, fichier) ----------
ETAPES = {
    "apprentissage": ("une phrase que Jarvis a appris à reconnaître (une reformulation que tu as confirmée)", "jarvis_apprentissage"),
    "demandes1412": ("les demandes vues sur le Drive le 14/12 (secours, lecture, plein écran, Discord, Home Assistant...)", "jarvis_demandes1412"),
    "demandes207": ("les demandes vues sur le Drive après la 2.06", "jarvis_demandes207"),
    "demandes185": ("les variantes de phrases vues sur le Drive (1.85)", "jarvis_demandes185"),
    "demandes": ("les demandes de tous les jours (1.74)", "jarvis_demandes"),
    "demandes175": ("les demandes de tous les jours (1.75)", "jarvis_demandes175"),
    # 2.17
    "service_video": ("un titre à chercher sur Netflix, Prime Video ou Disney+", "jarvis_commandes"),
    "images_recentes": ("les images récentes du PC", "jarvis_pilotage_windows"),
    "precision_envoi": ("la clarification du moyen d’envoi", "jarvis_mails"),
    "tri_courrier": ("le classement des factures après confirmation", "jarvis_mails"),
    "box_locale": ("l’accès local à la box", "jarvis_box"),
    "images_web": ("une recherche d'images sur Internet, avec filtre familial", "jarvis_commandes"),
    "recents": ("les fichiers ouverts récemment (historique de Windows)", "jarvis_pilotage_windows"),
    "protection_adulte": ("le refus des contenus pour adultes, pour tous les profils", "jarvis_protection_adulte"),
    "musique_locale": ("la musique de ton PC", "jarvis_musique_locale"),
    "aiguilleur": ("une action et un objet reconnus (« ferme l'ordi » devient « éteins l'ordinateur »)", "jarvis_aiguilleur"),
    "comprendre": ("la compréhension élargie (questions de tous les jours, suite de conversation)", "jarvis_comprendre"),
    "proche": ("une commande connue à un mot près (« monte le sang » : « tu voulais dire monte le son ? »), ou ta "
               "réponse à « tu veux X ou Y ? »", "jarvis_proche"),
    "nom_seul": ("le nom d'une application ou d'un site dit seul (« Chrome »)", "jarvis_demandes207"),
    "bruit_court": ("un mot isolé que rien n'a compris", "jarvis_faits"),
    "recherche_web": ("une recherche sur Internet faite par Jarvis lui-même", "jarvis_recherche_web"),
    "dors": ("la mise en pause (« mets-toi en pause »)", "jarvis_comprendre"),
    "liste_dictee": ("la liste de courses dictée", "jarvis_liste_dictee"),
    "titre": ("la façon de t'appeler (« arrête de m'appeler monsieur »)", "jarvis_personnalite"),
    "initiative": ("les propositions de Jarvis (« arrête tes propositions »)", "jarvis_initiative"),
    "ia_locale": ("l'IA installée sur ce PC (guide, modèle local)", "jarvis_ia_locale"),
    "petites_reponses": ("les petites réponses de tous les jours (merci, bonjour...)", "jarvis_petites_reponses"),
    "dossier_rapports": ("le dossier des rapports envoyés", "jarvis_dossier_rapports"),
    "veille": ("la veille des actualités (« surveille... »)", "jarvis_veille"),
    "nom_appel": ("le mot pour appeler Jarvis", "jarvis_nom_appel"),
    "boutons": ("les boutons et raccourcis", "jarvis_boutons"),
    "actualites": ("les informations (« mets les infos »)", "jarvis_actualites"),
    "faits": ("ce qui est vrai sur Jarvis lui-même (sans IA)", "jarvis_faits"),
    "listes": ("les listes qui portent un nom (« la liste vacances »)", "jarvis_listes"),
    "souvenirs": ("les souvenirs retrouvés, corrigés ou oubliés avec des mots simples", "jarvis_souvenirs"),
    "reponses": ("les petits calculs, les jeux, les imprimantes et la circulation", "jarvis_reponses"),
    "page_web": ("ce qu'on demande à une page ouverte (chercher un mot, traduire, onglets, vitesse)", "jarvis_page_web"),
    "quotidien": ("la vie de tous les jours (rendez-vous, devoirs, journée, ce que Jarvis ne fait pas)", "jarvis_quotidien"),
    "courant": ("les demandes dites avec les mots de tous les jours", "jarvis_courant"),
    "dictee": ("la dictée d'un texte", "jarvis_commandes"),
    "routines_prog": ("les routines programmées à une heure", "jarvis_routines_prog"),
    "routines": ("les routines (« lance la routine du matin »)", "jarvis_routines"),
    "regles": ("les règles du foyer", "jarvis_regles"),
    "regles_refus": ("un refus dû à une règle du foyer", "jarvis_regles"),
    "steam": ("un jeu Steam à installer, mettre à jour ou désinstaller, sous confirmation", "jarvis_steam"),
    "sans_installation": ("aucune installation avec un profil enfant ou invité", "jarvis_demandes175"),
    "urgences": ("les secours et le soutien à appeler, sans IA ni Internet", "jarvis_urgences"),
    "vie_privee": ("ce qui part vers le créateur : l'expliquer, ou couper les rapports sous confirmation", "jarvis_prive"),
    "reprise_jeu": ("la reprise du dernier jeu", "jarvis_commandes"),
    "suite_note": ("la correction de la dernière note", "jarvis_notes"),
    "suite_liste": ("la correction de la dernière liste", "jarvis_pratique"),
    "jeux": ("les jeux et leurs autorisations", "jarvis_jeux"),
    "mode_jeu": ("le mode jeu", "jarvis_mode_jeu"),
    "ouvrir_site": ("un site à ouvrir dans le navigateur demandé", "jarvis_commandes"),
    "installer_ia": ("l'installation d'une IA, ou son branchement avec Jarvis", "jarvis_demandes175"),
    "rappels_modif": ("un rappel, un réveil ou un minuteur déjà posé, à changer ou à retirer", "jarvis_rappels_modif"),
    "discord": ("l’invitation au serveur Discord officiel de Jarvis", "jarvis_discord"),
    "telegram": ("le réglage de Telegram (« connecte Telegram »)", "jarvis_telegram_ui"),
    "placement": ("la place de Jarvis à l'écran (« mets-toi en haut à droite »)", "jarvis_placement"),
    "decisions": ("tes décisions notées (et leurs contradictions)", "jarvis_decisions"),
    "permissions": ("les permissions et l'historique des actions (« annule ça »)", "jarvis_permissions"),
    "modules": ("tes modules personnels", "jarvis_modules"),
    "mission": ("les missions en plusieurs étapes", "jarvis_mission"),
    "taches": ("les tâches de fond (« préviens-moi quand... »)", "jarvis_taches"),
    "pourquoi": ("cette question-ci (« pourquoi cette réponse ? »)", "jarvis_intentions"),
    "nature": ("une demande à ne pas faire (« n'éteins pas la télé »), une question « sais-tu… ? » ou "
               "« pourquoi as-tu… ? » : rien n'est exécuté (2.14)", "jarvis_nature"),
    "soutien": ("le soutien volontaire à Jarvis : la page « Soutenir Jarvis » des Réglages, une question sur le "
                "créateur ou la gratuité, ou un refus des suggestions ; jamais de paiement (2.14)", "jarvis_soutien"),
    "multi": ("une demande en plusieurs actions ou corrigée en parlant (« allume la télé et monte le son », "
              "« ouvre Chrome, enfin non, Firefox ») : toute la phrase est analysée avant d'agir (2.14)", "jarvis_multi"),
    "contexte": ("la suite d'une conversation (« encore deux », « éteins-la », « ferme-le », « et à Marseille ? », "
                 "« fais pareil ») : la demande complète est reconstruite à partir de ta dernière commande, jamais "
                 "d'une action sensible (2.14)", "jarvis_contexte"),
    "choix_programme": ("le choix entre plusieurs programmes installés", "jarvis_commandes"),
    "conversation": ("la demande d'un avis sans exécuter de commande", "jarvis_nature"),
    "enonce": ("la distinction entre un ordre immédiat, une citation et une condition", "jarvis_nature"),
    "etat_reconnaissance": ("la lecture du mode de reconnaissance vocale", "jarvis_commandes"),
    "portable_confirmation": ("la confirmation du logiciel portable", "jarvis_portables"),
    "reglages_pc": ("les réglages du PC à la voix (pages de Windows, mode d'alimentation, écrans ; les pages sensibles seulement après « oui »)", "jarvis_demandes_pc220"),
    "publication_recente": ("les vidéos du créateur demandé", "jarvis_commandes"),
    "lecture_ciblee": ("la commande de lecture réservée au lecteur demandé", "jarvis_musique"),
    "maison": ("la précision de la pièce pour un appareil associé", "jarvis_maison"),
    "consignes": ("les longues consignes qui voudraient changer mon fonctionnement", "jarvis_commandes"),
    "fermetures222": ("tout fermer sauf un programme, ou arrêter un programme en arrière-plan, sous confirmation", "jarvis_demandes222"),
    "fermeture_ciblee": ("la fermeture d'un programme précis, sous confirmation", "jarvis_demandes218"),
    "precision": ("la demande de précision quand l'ordre entendu est trop flou", "jarvis_commandes"),
    "precision_destination": ("la vérification de la destination après une correction", "jarvis_reprise"),
    "precision_programme": ("la vérification du nom du programme entendu", "jarvis_commandes"),
    "precision_valeur": ("la demande de précision sur un nombre ou une heure", "jarvis_reprise"),
    "restaurer_onglet": ("la réouverture du dernier onglet du navigateur actif", "jarvis_pratique"),
    "recherche_ciblee": ("une recherche ouverte dans le navigateur demandé", "jarvis_commandes"),
    "commandes": ("les commandes de base (son, fenêtres, applications, minuteurs...)", "jarvis_commandes"),
}
# Les étapes de la grande liste de jarvis_commandes sont nommées d'après leur fonction (« meteo.commande »,
# « minuteur », « fenetres.commande »...) : le fichier s'en déduit (jarvis_<début du nom>.py ou jarvis_commandes.py).

HISTORIQUE = 20
_historique = collections.deque(maxlen=HISTORIQUE)
_verrou = threading.Lock()


def decrire(etape):
    """(ce que l'étape comprend, fichier) pour un nom d'étape noté par jarvis_commandes."""
    etape = str(etape or "")
    base = etape.split(":", 1)[-1] if etape.startswith("aiguilleur:") else etape
    if base in ETAPES:
        return ETAPES[base]
    module, _, fonction = base.partition(".")
    if fonction:
        return (f"la partie « {module} » ({fonction.replace('_', ' ')})", "jarvis_" + module)
    return (f"l'étape « {base.replace('_', ' ')} » des commandes de base", "jarvis_commandes")


def noter(dit, etape=None, par="local", compris=None):
    """Retient qui a répondu à une demande. par : « local » (une étape de Jarvis), « ia » (Claude ou l'assistant
    choisi), « taches ». compris : la phrase telle que Jarvis l'a comprise, si elle a été réécrite."""
    if etape == "pourquoi":
        return                       # la question elle-même ne remplace pas la demande qu'elle explique
    with _verrou:
        _historique.append({"t": time.time(), "dit": " ".join(str(dit or "").split())[:200],
                            "compris": " ".join(str(compris or "").split())[:200], "etape": etape or "", "par": par})


def derniere():
    with _verrou:
        return dict(_historique[-1]) if _historique else None


def historique():
    with _verrou:
        return [dict(x) for x in _historique]


def pourquoi(fiche=None):
    """La phrase qui explique la dernière réponse (ou celle de la fiche donnée)."""
    fiche = fiche or derniere()
    if not fiche:
        return "Je n'ai pas encore répondu à une demande depuis mon démarrage : il n'y a rien à expliquer."
    dit = f"« {fiche['dit']} »" if fiche.get("dit") else "ta dernière demande"
    reecrit = ""
    if fiche.get("compris") and fiche["compris"].lower() != fiche.get("dit", "").lower():
        reecrit = f" Je l'ai d'abord comprise comme « {fiche['compris']} »."
    if fiche.get("par") == "ia":
        return (f"Pour {dit}, aucune commande de Jarvis ne correspondait : la phrase est partie à l'intelligence "
                f"artificielle (Claude, ou l'assistant choisi dans les réglages), qui a répondu.{reecrit}")
    ce_que, fichier = decrire(fiche.get("etape") or "commandes")
    texte = f"Pour {dit}, c'est {ce_que} qui a répondu, sans l'intelligence artificielle (fichier {fichier}.py)."
    if str(fiche.get("etape", "")).startswith("aiguilleur:"):
        texte += " La phrase a d'abord été traduite en une commande connue."
    texte += reecrit
    texte += " Si ce n'était pas ce que tu voulais, redis-le autrement, ou dis « signale un problème »."
    return texte


_QUESTION = re.compile(
    r"^\W*(?:jarvis\W+)?(?:"
    r"pourquoi (?:cette|ta) r[ée]ponse"
    r"|pourquoi (?:tu (?:m'|me )?as|t'as|vous (?:m'|me )?avez|tu m'a|tu a) (?:r[ée]pondu|dit|fait|repondu) (?:[çc]a|cela|ceci|cette r[ée]ponse)"
    r"|qu'est-ce qui (?:t'a|vous a) fait (?:r[ée]pondre|dire|faire) (?:[çc]a|cela)"
    r"|comment (?:tu as|t'as|vous avez) compris (?:ma (?:derni[èe]re )?demande|[çc]a|ce que j'ai dit)"
    r"|(?:quelle|qu'elle) partie de (?:jarvis|toi) a r[ée]pondu"
    r"|qui (?:m')?a r[ée]pondu(?: [àa] ma (?:derni[èe]re )?demande)?"
    r")\W*$", re.I)
_ACTION = re.compile(r"^\W*(?:jarvis\W+)?pourquoi (?:tu as|t'as|vous avez) (?:ouvert|ferm[ée]|lanc[ée]|mis|baiss[ée]|mont[ée]|"
                     r"[ée]teint|allum[ée]|coup[ée]|cherch[ée]|r[ée]gl[ée])\b.{0,40}$", re.I)
ACTION_RECENTE_S = 10 * 60


def commande(t):
    """« pourquoi cette réponse ? » : l'explication de la réponse précédente. None si ce n'est pas cette question."""
    t = " ".join(str(t or "").replace("’", "'").split())
    if _QUESTION.match(t):
        return pourquoi()
    if _ACTION.match(t):              # « pourquoi tu as ouvert Chrome ? » : seulement juste après une action de Jarvis
        fiche = derniere()
        if fiche and fiche.get("par") == "local" and time.time() - fiche["t"] < ACTION_RECENTE_S:
            return pourquoi(fiche)
    return None
