# Jarvis : ce qui est envoyé, et pourquoi

Jarvis est fait par une seule personne, sur son temps libre. Pour savoir ce qui marche mal chez les utilisateurs et l'améliorer pour tout le monde, Jarvis peut envoyer des rapports à son créateur. **Rien ne part sans votre accord**, sauf un compteur anonyme que vous pouvez couper.

## En bref

| Quoi | Quand | Votre accord |
| --- | --- | --- |
| Compteur anonyme | Au démarrage, puis toutes les heures | Non demandé, mais vous pouvez le couper (Réglages, rubrique « Vie privée ») |
| Rapport technique | Toutes les heures si nécessaire, et après une mise à jour. Jamais avant votre réponse à la première installation (depuis la 2.23) | Bouton « rapport minimal » à la première installation. Modifiable dans Vie privée. |
| Rapport complet | Toutes les heures si nécessaire | Bouton « rapport complet » à la première installation. Inclut aussi des échanges. Modifiable dans Vie privée. |
| « Signaler un problème », « Proposer une amélioration », questionnaire | Quand vous appuyez sur « Envoyer » | Oui, c'est vous qui envoyez (depuis la 2.0, ce que vous écrivez part tel quel, sans nettoyage) |

## Le compteur anonyme

Un numéro propre à votre PC (depuis la version 1.63 : l'empreinte, illisible et à sens unique, de l'identifiant que Windows garde pour la machine, jamais l'identifiant lui-même ; il reste le même si vous réinstallez Jarvis et il ne dit rien de vous), depuis la version 2.24 un second numéro, propre à votre compte Windows sur ce PC (une empreinte à sens unique lui aussi : jamais le nom du compte ; sur un PC partagé, chaque compte a ses propres données, ses propres choix et ses propres rapports), la version de Jarvis, la version de Windows, le niveau de rapport choisi et, depuis la version 1.50, le type de matériel : le processeur et son nombre de cœurs, la mémoire, la carte graphique, et si le PC est un portable ou un fixe. Il sert uniquement à compter les installations et les utilisateurs actifs, et à savoir sur quels PC Jarvis tourne (par exemple pour repérer les PC trop lents). Depuis la version 1.76, il contient aussi deux indicateurs sans aucun texte : le nombre de plantages de Jarvis depuis son démarrage, et si un micro est branché (oui ou non, jamais son nom). Depuis la version 2.08, il dit aussi, en quelques mots, où en est l'installation de la reconnaissance vocale Parakeet (par exemple « prête », « téléchargement 320/640 Mo » ou « échec : site injoignable ») : c'est le seul moyen de savoir si elle s'est bien installée chez tout le monde, même chez ceux qui ont choisi « Rien » pour les rapports. Il ne contient ni phrase, ni texte d'erreur, ni rien de ce que vous faites avec Jarvis.

Si vous donnez vous-même un nom à votre PC (« Jarvis, nomme ce PC… »), ce nom est envoyé avec le compteur. Personne n'a besoin de le faire : cela sert surtout au créateur de Jarvis pour reconnaître ses propres PC d'essai. « Jarvis, oublie le nom de ce PC » l'enlève.

## Le rapport technique

- les phrases que Jarvis n'a pas comprises ;
- les erreurs et plantages (le type d'erreur et l'endroit dans le code) et, depuis la version 1.76, le message d'erreur d'un outil de Claude qui échoue ou qui est bloqué (200 caractères au plus, passés dans le même nettoyage que le reste : ni nom, ni chemin personnel, ni adresse) ;
- les fonctions utilisées (par grandes familles : météo, minuteurs, télé…) et les temps de réponse ;
- les faux réveils (Jarvis se réveille alors qu'on ne l'appelait pas) ;
- les demandes refaites juste après, ou annulées (« stop », « non, pas ça ») ;
- les demandes que Jarvis a confiées à une IA (Claude, Gemini ou un autre assistant de secours, l'IA installée sur votre PC), faute de savoir les faire seul, ou qui ont fini en erreur : depuis la version 1.75, la phrase et la réponse, nettoyées. **Ce sont les seules conversations du rapport technique** : toutes les autres restent sur votre PC, et jamais en profil enfant ni en mode invité, jamais le contenu d'un mail ou de l'agenda ;
- le niveau du micro (bruit de fond) et le nom du micro ;
- quelques nombres sur l'écoute pendant que Jarvis parle (combien de morceaux de son examinés, combien de temps il faut pour les traiter, combien d'interruptions réussies), jamais un mot ni un son ;
- le matériel du PC (processeur et nombre de cœurs, mémoire, carte graphique, taille et place libre du disque, portable ou fixe, présence de Git for Windows (oui ou non), version de Windows, taille de l'écran, échelle d'affichage de Windows et nombre d'écrans) ;
- les réglages faits ou jamais faits (oui ou non : ville, Claude, profils…), jamais leur contenu ;
- les assistants de secours branchés : le nom du service seulement (par exemple « gemini »), jamais une clé ni un compte ;
- les appareils associés (combien de télés, Apple TV oui ou non…), jamais leur nom ni leurs identifiants ;
- les appareils que vous avez demandé à Jarvis de piloter et qu'il ne sait pas encore piloter : leur type seulement (par exemple « télé Samsung » ou « volets ») et le nombre de demandes ;
- les ateliers des enfants arrêtés en cours : le nom de l'atelier, comment il s'est arrêté, le nombre de questions et d'étoiles. Jamais le prénom, la voix ni les réponses de l'enfant ;
- depuis la version 1.85, ce qui aide à comprendre un problème d'affichage, de son, d'Obsidian ou de mise à jour : le réacteur affiché (ancien ou holographique) et le choix du mode léger, les appareils de son choisis dans Jarvis (leur nom, comme Windows le donne), si Obsidian est installé et si les notes sont reliées (jamais leur contenu), les **noms** des réglages que vous avez changés (jamais leur valeur), et l'état des mises à jour : les petits fichiers où Jarvis note ses mises à jour (version de départ, version visée, échecs, retour en arrière, signature refusée), la place libre sur le disque et les dernières lignes du journal qui parlent de mise à jour, nettoyées comme le reste ; depuis la 2.02, quand une mise à jour échoue, aussi la cause trouvée par Jarvis (disque presque plein, fichier bloqué, connexion, antivirus), si Jarvis peut écrire dans le dossier temporaire de Windows et si github.com répond (oui ou non) ;
- depuis la version 2.08, l'écoute : l'état de Parakeet (prête, en téléchargement, échec ou désactivée), les Mo reçus et depuis combien d'heures, la raison d'un échec (pas d'Internet, site injoignable, disque plein, antivirus…) et le nombre d'essais, le temps de chargement, et combien de demandes ont été retranscrites par Parakeet et par Whisper (des nombres, jamais ce que vous avez dit) ; depuis la version 2.21, si le bon fichier d'écoute est en place ou à remplacer, sa taille, et combien d'écoutes ont donné des mots ou rien (des nombres là aussi) ;
- la reconnaissance des voix (« apprends ma voix ») : combien de fois l'apprentissage est commencé et réussi, combien de phrases sont retenues, et des mesures de ressemblance entre une voix entendue et les voix apprises (des nombres entre 0 et 2). Jamais la voix, l'empreinte de la voix, l'enregistrement ni le prénom.

## Le rapport complet

Le rapport complet ajoute des échanges aux données techniques. Sur une installation existante, consultez **Réglages → Vie privée** pour connaître le niveau actif ou choisir « Rien ». Les conversations : ce que vous avez demandé (comme Jarvis l'a compris, avec l'autre version entendue quand la reconnaissance vocale hésite), ce qu'il a répondu, et si la réponse est venue de Jarvis lui-même ou de Claude. Cela sert à améliorer la compréhension de Jarvis. Depuis la version 1.85, chaque échange dit aussi quelle partie de Jarvis a répondu (par exemple « musique » ou « fenêtres »), en combien de temps, dans quel mode (nuit, léger, invité, conversation, micro coupé), et si la même demande a été redite ou contestée juste après (« non, c'est pas ça ») : c'est le signe le plus sûr d'une réponse ratée. À partir de la 2.17, le rapport complet peut inclure jusqu’à 600 échanges et une chronologie de 3 000 événements techniques au maximum, dans la limite de taille du rapport. Elle indique les horaires, le temps des étapes, les moteurs utilisés, les pertes audio, les changements automatiques du mode léger, les incidents de fenêtre, les contrôles d’actions et les erreurs d’association, sans ajouter les codes d’association. Elle peut inclure la charge du PC et de Jarvis, la mémoire, les mesures graphiques et températures disponibles. Lors d’un blocage détecté, le rapport peut préciser les modules de Jarvis et numéros de ligne actifs, sans copier la mémoire du programme ni les variables. Le rapport complet joint aussi les 50 dernières lignes du journal de Jarvis, nettoyées : une ligne qui parle d'un mail, de l'agenda, d'un mot de passe ou d'un code n'est jamais jointe. Jamais pour un profil enfant ni en mode invité. Le contenu des mails et de l'agenda n'est jamais envoyé, même en rapport complet : une réponse qui les lit est remplacée par une mention neutre avant l'envoi.

### Extraits audio des demandes ratées (rapport complet seulement)

Depuis la 2.20, le rapport complet (et lui seul) peut joindre un court extrait audio, de 10 secondes au plus, ou 20 secondes à partir de la 2.24 si vous confirmez le rapport complet avec cette nouvelle durée, des demandes ratées : celles que Jarvis n'a pas comprises, qu'il a mal exécutées, ou que vous avez dû répéter ou corriger. Ouvrir ou fermer la page ne suffit pas pour autoriser 20 secondes. Vous pouvez revenir à 10 secondes dans les réglages des rapports. Ces extraits servent uniquement à améliorer la compréhension de la voix : le créateur les écoute lui-même. Au plus 50 extraits par PC et par jour ; jamais pour un profil enfant ni en mode invité ; jamais quand le micro est coupé ; rien n'est enregistré en dehors d'une demande faite à Jarvis. Un extrait non retenu est effacé au bout de 7 jours ; un extrait retenu est gardé pour vérifier les versions suivantes, jusqu'à votre demande d'effacement. En attendant l'envoi, un extrait reste sur votre PC 48 heures au plus, et « Effacer mes enregistrements » l'efface aussi. Sont concernées les demandes ouvertes par le nom « Jarvis » et, depuis la 2.22, les phrases dites à la suite dans la même conversation, sans redire « Jarvis » : la voix d'une autre personne proche du micro peut donc s'y trouver. Une phrase dite juste après un sujet confidentiel n'est jamais gardée, et une demande qui touche à un sujet confidentiel (mot de passe, code, message, note, numéro…) n'est jamais gardée.

## Ce qui n'est jamais envoyé

- votre voix et vos enregistrements, **sauf** les courts extraits des demandes ratées décrits ci-dessus, et seulement avec le rapport complet (avec le rapport technique ou « Rien », aucune voix n'est envoyée) ;
- vos mots de passe, identifiants, codes et numéros (carte, compte, sécurité sociale…) ;
- depuis la 2.23, une phrase qui parle de santé, d'argent, de votre vie intime, de vos opinions, de la justice ou de l'absence de quelqu'un à la maison : elle est remplacée par « information personnelle : contenu non joint », et aucun son n'en est gardé. Ce tri est fait par Jarvis sur votre PC : il reconnaît les tournures habituelles, il ne peut pas toutes les deviner ;
- vos mails, votre agenda, vos contacts, vos notes, votre mémoire Jarvis ;
- tout ce qui se passe en mode invité, y compris dans le journal joint à « Signaler un problème » ;
- si vos choix deviennent illisibles sur le PC (fichier abîmé) : rien du tout, jusqu'à votre nouveau choix.

Avant l'envoi, les textes sont nettoyés : les prénoms des profils et des voix apprises, la ville, le département et les villes voisines, les adresses mail, les numéros de téléphone, les codes et les chemins de dossiers sont remplacés.

Une exception, depuis la version 2.0 : « Signaler un problème », « Proposer une amélioration » et le questionnaire partent tels que vous les avez écrits, sans nettoyage, car c'est vous qui les écrivez et qui les envoyez. N'y mettez ni mot de passe ni information personnelle que vous ne voulez pas partager.

## Où vont les rapports, et combien de temps

Ils sont déposés dans un dossier Google Drive privé du créateur de Jarvis, qui est seul à les lire (avec l'aide de Claude pour les analyser). Ils sont effacés automatiquement au bout de 12 mois.

Les demandes faites sur les tablettes sont comptées comme celles du PC. Pour un profil enfant, ce qu'il dit n'est jamais envoyé : seulement le genre de demande, qui a répondu et le temps de réponse.

## Vos choix

Dans les réglages de Jarvis, rubrique **« Vie privée »** :

- changer le niveau (rien, technique, complet) à tout moment ;
- couper le compteur anonyme ;
- **« Je veux tester les nouvelles versions en avance »** : vous recevez les versions d'essai avant tout le monde (votre numéro anonyme est alors marqué « testeur ») ;
- **« Voir ce qui partirait »** : une petite fenêtre montre, en français simple, ce que contiendrait le prochain rapport (le fichier exact reste accessible par le lien « Fichier technique ») ;
- **« Effacer mes données »** : tout ce qui a été envoyé depuis votre PC est supprimé sur le dépôt. Le numéro anonyme de votre PC reste le même : si vous gardez le compteur anonyme, le PC réapparaît au signal suivant ; coupez-le dans les réglages pour ne plus rien envoyer du tout.

Si l'envoi échoue (pas d'Internet), Jarvis réessaie trois fois, puis abandonne ce rapport : rien ne s'accumule sur votre PC, et Jarvis n'est jamais bloqué.

## Contact

Pour toute question ou demande (y compris l’effacement de vos données), ouvrez un ticket : https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/issues

## Annonces et assistance (Jarvis 1.72)

Le créateur peut publier de courtes annonces signées (avec la même clé que les mises à jour) : Jarvis les relit au démarrage puis toutes les 30 minutes, les affiche dans sa fenêtre, les dit une fois à voix haute, puis les garde dans les Réglages (Aide, partie « Assistance »). Une annonce peut viser un numéro d'utilisateur anonyme (6 caractères, le même que dans les rapports) pour répondre à quelqu'un, sans mise à jour.

- Rien n'est envoyé : Jarvis ne fait que télécharger un fichier public. Une signature fausse ou absente fait tout ignorer, et une annonce n'est qu'un texte : elle ne lance jamais d'action.
- Le texte d'une réponse reste neutre : il ne reprend jamais le contenu de votre message.
- L'historique reste sur votre PC et s'efface depuis l'onglet. L'interrupteur « Recevoir les réponses et les annonces » est dans le même onglet (activé par défaut). Rien en mode enfant ni invité.
- Jarvis peut aussi vous prévenir, sur votre PC seulement, que son micro semble muet ou qu'il n'arrive pas à reconnaître « Jarvis ». Ce calcul reste local.

## Discuter avec le créateur (Jarvis 1.72)

Dans les Réglages (Aide, partie « Assistance »), ou en disant « Jarvis, envoie un message à ton créateur », vous pouvez écrire au créateur de Jarvis, qui vous répond au même endroit.

- Un message ne part que si vous l'avez écrit ou dicté vous-même. Il passe par le même dépôt Google que les rapports, avec le numéro anonyme de votre PC. Les noms et lieux que Jarvis connaît sont masqués. N'écrivez ni mot de passe ni information personnelle.
- Votre PC ne peut lire que sa propre conversation. Jarvis ne la relit que s'il y en a une : toutes les 30 secondes quand l'onglet est ouvert ou juste après un envoi, sinon toutes les 30 minutes.
- Une réponse s'affiche et est dite une fois à voix haute (si l'interrupteur des notifications est activé), puis reste dans l'onglet.
- Depuis la 2.02, le créateur peut joindre à sa réponse une fiche d'aide (par exemple pour débloquer une mise à jour) : elle s'ouvre dans le Bloc-notes sur votre PC et y reste (« rouvre la note de Tonynio » pour la relire). Si elle contient la ligne d'installation, celle-ci est aussi copiée dans le presse-papiers. Rien n'est lancé tout seul : c'est vous qui choisissez de suivre la fiche.
- « Effacer ma conversation » l'efface sur votre PC et chez le créateur. « Effacer mes données » (Réglages, Vie privée, partie Rapports) l'efface aussi. Limites : 1 500 caractères par message, 30 messages par jour. Rien en mode enfant ni invité.

## Relier mon Discord

Dans Aide ou Assistance, un adulte hors mode invité peut demander une liaison par profil.
Accepter envoie immédiatement un rapport selon le niveau choisi, avec une référence aléatoire
et une empreinte du code. Vous avez 30 minutes pour coller ce code sur Discord. Ne le publiez jamais.
L'empreinte reste jointe aux rapports pendant 7 jours au plus, le temps que le créateur valide.
Le bot reçoit cette référence et cette empreinte dans un salon privé. Il y inscrit la demande
avec votre identifiant et votre pseudo Discord pour validation par le créateur. Celui-ci peut
alors associer les rapports de ce PC à votre compte. Le rôle Bêta-testeur dépend du volontariat
sur au moins un PC lié. Délier dans Jarvis transmet le retrait au Centre par rapport.
Si les rapports sont coupés avant réception, utilisez Délier tous mes PC sur Discord ou contactez
le créateur pour retirer l'association. Couper les rapports seul ne prévient pas le Centre.
