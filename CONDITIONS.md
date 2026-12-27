# Jarvis : conditions d'utilisation et traitement de vos données

Jarvis est un assistant vocal en français, fait par une seule personne (TonyNio) sur son temps libre. Cette page explique, simplement, ce que vous acceptez en installant Jarvis et ce qui est fait de vos données. Le détail complet, rubrique par rubrique, est dans [docs/confidentialite.md](docs/confidentialite.md).

## Ce que vous acceptez en cliquant sur l'un des deux boutons

Dans la fenêtre d'installation, un clic sur l'un des deux boutons veut dire « J'accepte ces conditions » **et** choisit le niveau de rapport :

1. **« J'accepte et j'active le rapport complet (recommandé) »** : Jarvis envoie au créateur un rapport technique et vos conversations avec Jarvis, pour corriger les erreurs et mieux comprendre ce que les gens demandent.
2. **« J'accepte, avec un rapport minimal »** : Jarvis n'envoie que le rapport technique (erreurs, phrases mal comprises, matériel du PC), sans vos conversations.

Vous pouvez changer ce choix à tout moment après l'installation, y compris pour ne **rien** envoyer : dans les réglages de Jarvis, rubrique **« Rapports »**.

## Ce qui est envoyé

- **Rapport minimal (technique)** : les phrases que Jarvis n'a pas comprises, les erreurs, les fonctions utilisées et les temps de réponse, la qualité du micro, le matériel du PC, les réglages faits ou non faits (oui ou non, jamais leur contenu), le nom des assistants IA branchés (« gemini », par exemple, jamais une clé ni un compte).
- **Rapport complet** : tout le rapport technique, plus vos conversations avec Jarvis (ce que vous avez demandé, ce qu'il a répondu, et si la réponse vient de Jarvis ou de Claude). Jamais pour un profil enfant, ni en mode invité.
- **Extraits audio des demandes ratées (rapport complet seulement, depuis la 2.20)** : quand Jarvis n'a pas compris une demande, l'a mal exécutée, ou que vous avez dû la répéter ou la corriger, un court extrait audio de cette demande (10 secondes au plus, ou 20 secondes à partir de la 2.24 si vous confirmez le rapport complet avec cette nouvelle durée) est joint au rapport complet. Ouvrir ou fermer la page ne suffit pas pour autoriser 20 secondes. Vous pouvez revenir à 10 secondes dans les réglages des rapports. Ces extraits servent uniquement à améliorer la compréhension de la voix : le créateur les écoute lui-même. Au plus 50 extraits par PC et par jour. Jamais pour un profil enfant, ni en mode invité, ni quand le micro est coupé, et rien n'est enregistré en dehors d'une demande faite à Jarvis. Un extrait non retenu est effacé au bout de 7 jours ; un extrait retenu est gardé pour vérifier les versions suivantes, jusqu'à votre demande d'effacement. En attendant l'envoi, un extrait reste sur votre PC 48 heures au plus, et « Effacer mes enregistrements » l'efface aussi. Sont concernées les demandes ouvertes par le nom « Jarvis » et, depuis la 2.22, les phrases dites à la suite dans la même conversation, sans redire « Jarvis » : la voix d'une autre personne proche du micro peut donc s'y trouver. Une phrase dite juste après un sujet confidentiel n'est jamais gardée, et une demande qui touche à un sujet confidentiel (mot de passe, code, message, note, numéro…) n'est jamais gardée.
- **Compteur anonyme** : un numéro propre à votre PC (illisible, il ne dit rien de vous), la version de Jarvis et de Windows, le type de matériel. Il sert à compter les installations et les utilisateurs actifs. Vous pouvez le couper dans les réglages.
- **« Signaler un problème » et « Proposer une amélioration »** : seulement quand vous appuyez sur « Envoyer ».

## Ce qui n'est jamais envoyé

- votre voix et vos enregistrements, **sauf** les courts extraits des demandes ratées décrits ci-dessus, et seulement avec le rapport complet (avec le rapport minimal ou « rien », aucune voix n'est envoyée) ;
- vos mots de passe, identifiants, codes et clés ;
- vos fichiers ;
- le contenu de vos mails, de votre agenda, de vos contacts et de vos notes ;
- tout ce qui se passe en mode invité.

Avant l'envoi, les textes sont nettoyés : prénoms, ville, adresses mail, numéros de téléphone, codes et chemins de dossiers sont remplacés.

## Où vont les rapports, et combien de temps

Dans un dossier Google Drive privé du créateur de Jarvis, qui est seul à les lire (avec l'aide de Claude pour les analyser). Ils sont effacés automatiquement au bout de 12 mois. Ils ne sont ni vendus ni donnés à quelqu'un d'autre.

## Vos droits et vos choix

Dans les réglages de Jarvis, rubrique « Rapports » :

- changer le niveau (rien, technique, complet) quand vous voulez ;
- couper le compteur anonyme ;
- **« Voir ce qui partirait »** : le prochain rapport s'affiche tel qu'il serait envoyé ;
- **« Effacer mes données »** : tout ce qui a été envoyé depuis votre PC est supprimé.

Pour toute question, ou pour demander l'effacement de vos données, ouvrez un ticket : https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/issues

## Les assistants IA (Gemini, Claude et les autres)

Jarvis peut s'appuyer sur un assistant IA pour répondre à vos questions. Ces assistants sont des services de tiers (Google pour Gemini, Anthropic pour Claude, etc.) : leur usage dépend de **votre propre compte** et de **leurs propres conditions**. Gemini est gratuit mais limité (Google fixe le nombre de questions) ; Claude demande un abonnement Pro. Les offres peuvent changer : vérifiez sur le site de chaque service.

## Utilisation du logiciel

Jarvis est fourni tel quel, sans garantie, comme expliqué dans la [licence](LICENSE.md). Vous l'utilisez sous votre responsabilité, et vous pouvez le désinstaller à tout moment.
