# -*- coding: utf-8 -*-
"""JARVIS 2 - LA liste des fichiers personnels (une seule pour tout Jarvis, 02/12/2026).

Tout ce que l'utilisateur a réglé ou que Jarvis a appris : jamais un programme. Elle sert à :
  - la désinstallation (jarvis_desinstaller) : ces fichiers sont mis de côté si l'utilisateur veut les garder ;
  - l'installateur (installateur\\corps.ps1, $PERSONNELS, même liste recopiée) : il les reprend à la réinstallation ;
  - la sauvegarde des Réglages (jarvis_reglages_ui) : tous, sauf SANS_SAUVEGARDE.
Avant, trois listes différentes : un fichier gardé par le désinstalleur pouvait ne pas être repris par l'installateur
(tablette reliée, autorisations, règles… perdues après une réinstallation). Un essai vérifie que l'installateur a
exactement cette liste (essais\\essai_personnels.py).
Ajouter ici tout NOUVEAU fichier de réglages ou d'apprentissage."""

FICHIERS = (
    # réglages et profil
    "config.json", "ville.txt", "position.txt", "volumes.json", "reglages_voix.json", "apparence.json", "accueil.json",
    "preferences.json", "enfant.json", "profils.json", "personnalite.json", "nom_appel.json", "mode_leger.json",
    "obsidian.json", "rapports.json", "permissions.json", "jeux_autorisation.json", "bonjour_ouverture.json",
    "applications.json", "cameras.json", "tablette.json", "vigilance.json", "modules_etat.json", "veille.json",
    "alertes.json", "audio_choix.json", "messagerie_choisie.txt",
    # ce que l'utilisateur a demandé de retenir
    "memoire.json", "memoire_foyer.json", "memoire.avant_foyer.json", "memoire_index.db", "notes.txt", "liste.json", "rappels.json", "rappels_faits.json",
    "calendrier.json", "messages.json", "recette.json", "infos.json", "routines.json", "routines_prog.json",
    "anniversaires.date", "salutation.date",
    "mails_ton.json",                                            # 2.23 : « tu » ou « vous » par destinataire
    "sites_perso.json",                                          # 06/12/2026 : ENT, Pronote et sites retenus
    # ce que Jarvis a appris
    "corrections.json", "apprentissage.json", "initiative.json", "regles.json", "assistants.json",
    "assistants_journal.jsonl", "historique_actions.db", "mission.json", "mission_rapport.txt",
    # état d'une mise à jour ou d'un redémarrage en cours (repris tels quels)
    "mise_a_jour.json", "reprise.json",
)
DOSSIERS = ("profils", "tele", "mot_appel", "tablette")       # voix des profils, télés, mot d'appel, tablette
# Écrits par Jarvis mais PAS personnels (états passagers, caches, journaux d'envoi) : ni gardés ni sauvegardés.
# Un essai exige que chaque fichier écrit par Jarvis soit dans FICHIERS ou ici : un nouveau fichier oblige à choisir.
PASSAGERS = ("proprietaire.json", "compte.json",         # 2.24 : à quel compte Windows sont les données (un numéro, jamais un nom)
             "mise_a_jour_en_cours.json", "souvenirs_partage.flag", "portables_connus.json", "annonces_historique.json", "annonces_vues.json", "astuce_ia.txt", "astuce_voix.json", "messages_dits.json", "parakeet_suivi.json",
             "ateliers_en_cours.json", "chat_assistance.json", "disque.json", "jarvis_en_vie.txt",
             "mise_a_jour_echecs.json", "nom_appel_demande.json", "obsidian_auto.json", "rapports_journal.jsonl",
             "reseau_max.txt", "retour_version.json", "signature_refusee.json", "taches_fond.json",
             # 2.15 : états de la récupération et du retour à la version d'avant (passagers, jamais personnels)
             "derniere_version_gardien.json", "recuperation_en_attente.json", "recuperation_essais.json",
             "retour_en_cours.json", "retour_en_cours.json.sauv",
             "battement.txt", "agenda_veille.date", "point_du_jour.date", "documents_index.db",
             # 2.02 : la dernière fiche d'aide reçue du créateur (et sa copie ouverte dans le Bloc-notes, dans TEMP)
             "note_createur.txt", "Jarvis-note-de-Tonynio.txt",
             # 2.04 : la box du foyer, retrouvée toute seule par le réseau
             "box.json",
             # 07/12/2026 : le résultat de la mise à jour sans installateur (jarvis_appliquer_maj.py)
             "mise_a_jour_directe.json", "mise_a_jour_reprise.json",
             # 15/12/2026 : le carnet des incidents (jarvis_incidents), la liste des modules Python d'avant une mise à
             # jour (dans version_precedente et mise_a_jour_sauvegarde), l'état de préparation des télés (dossier tele)
             "incidents.json", "modules_avant.txt", "preparation.json",
             # 2.23 : les télés vues sur le réseau, relues à chaque recherche (dossier tele)
             "reseau.json",
             # 2.23 : ce que jarvis_copies vient de remettre, effacé dès que Jarvis l'a dit (dossier copies_fichiers)
             "restaures.json")
# Secrets : jamais recopiés sur le Bureau ni dans une sauvegarde (effacés à la désinstallation, à redonner ensuite)
SECRETS = ("cle_api.txt",
           "telegram.json")       # 2.05 : le compte Telegram relié (la clé du robot, elle, est dans le coffre)
# raccourci « démarrage désactivé » : gardé sur place, jamais recopié (l'installateur ne reprend aucun raccourci)
RACCOURCIS = ("Jarvis-demarrage-desactive.lnk",)

# La sauvegarde des Réglages (elle peut être restaurée sur un AUTRE PC) : seulement le contenu de l'utilisateur, jamais
# les clés ni les appareils de ce PC (tablette, caméras, assistants), ni le numéro de PC des rapports (rapports.json).
# 1.85 avait les 20 premiers ; Jarvis 2 ajoute ce qu'il apprend (routines, apprentissage, initiative, corrections, caractère).
SAUVEGARDE = ("config.json", "ville.txt", "memoire.json", "memoire_foyer.json", "rappels.json", "applications.json", "notes.txt",
              "position.txt", "volumes.json", "liste.json", "reglages_voix.json", "enfant.json",
              "apparence.json", "accueil.json", "profils.json", "calendrier.json", "messages.json",
              "preferences.json", "rappels_faits.json", "memoire_index.db", "obsidian.json",
              "routines.json", "routines_prog.json", "apprentissage.json", "initiative.json", "corrections.json",
              "personnalite.json", "sites_perso.json")
DOSSIERS_SAUVEGARDE = ("profils",)
assert set(SAUVEGARDE) <= set(FICHIERS) and set(DOSSIERS_SAUVEGARDE) <= set(DOSSIERS)
