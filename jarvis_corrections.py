# -*- coding: utf-8 -*-
"""
Jarvis - corrections des phrases mal comprises.

La reconnaissance vocale se trompe toujours de la même façon (« mes mots » pour « mets-moi »,
« youtube kit » pour « YouTube Kids »...). Ce module rétablit la bonne phrase avant que les
commandes ne la lisent. Deux listes :
  - une liste intégrée, courte et sûre, livrée avec Jarvis ;
  - une liste personnelle (corrections.json, jamais publiée) qui grandit toute seule avec l'usage :
    « Jarvis, quand tu entends mes mots, c'est mets-moi ».
Une correction ne s'applique que sur des mots entiers, et jamais sur la phrase qui sert à l'apprendre.
"""
import json
import os
import re
import threading

import jarvis_config
import jarvis_donnees

DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER = jarvis_config.chemin("corrections.json")
ACTIVE = True
MAX_PERSONNELLES = 100

# (motif, remplacement) : seulement des erreurs sans ambiguïté
INTEGREES = (
    # Homophone de Deezer uniquement comme cible d'ouverture ou service musical.
    # Les alarmes, durées et demandes planifiées restent intactes.
    (r"^((?:jarvis[ ,]+)?(?:(?:tu peux|peux-tu|pourrais-tu) )?(?:(?:ouvre[sz]?|ouvrir|lance[rz]?|démarre)(?:[- ]moi)?|va[s]? sur|aller sur) (?:l'application |l'appli )?)(?:dix|10) heures?([ .!?]*)$", r"\1deezer\2"),
    (r"^((?:mets|joue|lance|passe)(?:[- ]moi)? (?:la musique|la chanson|le morceau|la playlist|l'album)(?: [^,;!?]{1,90})? sur )(?:dix|10) heures?([ .!?]*)$", r"\1deezer\2"),
    # « bonjour » entendu « le bonjour », « un bonjour » quand c'est toute la demande (rapports 1.73)
    (r"^(\W*(?:jarvis\W+)?)(?:le|les|un|eh|et) (bonjour|bonsoir|salut)(\W*(?:jarvis)?\W*)$", r"\1\2\3"),
    # « Deezer » entendu « d'hizeur », « dizeur » : seulement après « application », « ouvre », « lance », « sur »
    (r"\b((?:application|appli|ouvre|ouvrir|lance|lancer|démarre|sur)\s+)(?:d'hizeur|d'izeur|d'iseur|d'heezer|d'hiseur|dizeur|dizer|dezeur|dizzer|disère)s?\b", r"\1deezer"),
    # « mets-moi » entendu « mes mots », « mes mois » en début de demande
    (r"^(\W*(?:jarvis\W+)?)(?:mes|mais|mai|may|met|m'est)[- ](?:mots?|mois)\b(?! de passe)", r"\1mets-moi"),
    # « YouTube Kids »
    (r"\byoutube (?:kit|kits|kid|quid|quizz|quittes?)\b", "youtube kids"),
    # « Fahrenheit » entendu « farinite », « farenheit », « farinette »
    (r"\bfa(?:h)?r(?:inite|inette|enheit|enaïte|enait|ennite|anite|inight)s?\b", "fahrenheit"),
    # « annule mes rappels » entendu « annule mais rappelle »
    (r"\bannule (?:mais|mes|met|mai) rappel(?:le|les|s)?\b", "annule mes rappels"),
    # « quels sont mes rappels » entendu « quels sont mes rappelle »
    (r"\b(quels? sont (?:mes|les) )rappelles?\b", r"\1rappels"),
    # « lis mes notes » entendu « les menottes », « limit note » (toute la demande)
    (r"^(\W*(?:jarvis\W+)?)(?:les menottes|limite? notes?|lit mes notes|li mes notes|lis mais notes|mes notes|liminate|limi notes?)(\W*)$", r"\1lis mes notes\2"),
    # « lis-moi » entendu « limois »
    (r"\blimois\b", "lis-moi"),
    # « parle à vitesse normale » entendu « pas la vitesse normale »
    (r"^(\W*(?:jarvis\W+)?)(?:pas|par|parle) (?:la|à la|a la|à) vitesse normale\b", r"\1parle à vitesse normale"),
    # « Vice City » entendu « vie cité », « envie city »
    (r"\benvie (?:city|cité|citée|citique|sity|siti)\b", "en vice city"),
    (r"\b(?:vie|vis|vise|visse|vice) (?:city|cité|citée|citique|sity|siti)\b", "vice city"),
    # « lis ce que j'ai copié » entendu « lise / lit ce que… », « lis ça » entendu « Lisa »
    (r"^(\W*(?:jarvis\W+)?)(?:lise|lit|lie|lys|lisse) (ce que|ça|ca|sa)\b", r"\1lis \2"),
    (r"^(\W*(?:jarvis\W+)?)(?:lisa|lissa|lit sa|lis sa)(\W*)$", r"\1lis ça\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:lise|lisse|lys) que (j'ai|tu)\b", r"\1lis ce que \2"),
    # « annule ça » entendu « annule sa », « Anusa »
    (r"^(\W*(?:jarvis\W+)?)(?:annule sa|anusa|annulez ça|annule ca)(\W*)$", r"\1annule ça\2"),
    # « colle » entendu « call », « col » (toute la demande)
    (r"^(\W*(?:jarvis\W+)?)(?:call|col|cole|kol|colle-le)(\W*)$", r"\1colle\2"),
    # « mets le son de Chrome à 100 » entendu « … chrome hassan »
    (r"\b(son (?:de |du |d')\w+) (?:hassan|à sans|a sans|à cent|a cent|sans|cent)(\W*)$", r"\1 à 100\2"),
    # « lis-moi cette page » entendu « limoisse et page », « laisse-moi pages »
    (r"^(\W*(?:jarvis\W+)?)(?:limoisse|limoise|limois|laisse-moi|laisse moi|lis-moi|lis moi)(?: et| cette| c'est| ces| ses)? pages?\b",
     r"\1lis-moi cette page"),
    # « où j'en étais ? » entendu « bonjour n'étais », « ou j'en été »
    (r"^(\W*(?:jarvis\W+)?)(?:bonjour|ou|où|o) (?:n'|j'en |j'an |jean |j'|)(?:étais|était|été|étai)(\W*)$", r"\1où j'en étais\2"),
    # « étape suivante / précédente » entendu « et tapes suivantes », « et ta précédente »
    (r"^(\W*(?:jarvis\W+)?)et (?:ta|tape|tapes|t'as|tap) (suivante|précédente|precedente)s?\b", r"\1étape \2"),
    # « lis-moi mes mails » entendu « lis-moi m'aimait », « lis-moi n'est-mais »
    (r"^(\W*(?:jarvis\W+)?)(?:lis|lit|lie)[- ]moi (?:n'est[- ]mais|m'aimait|m'aimais|mémés?|mes mels?|mais mails?|mes mail|mes mèls?)(\W*)$",
     r"\1lis-moi mes mails\2"),
    # « profil » écrit « profit » ; « mails » entendu « mains », « mais »
    (r"\b(?:le|du|au|un|ce|mon|ton) profit\b", lambda m: m.group(0)[:-6] + "profil"),
    (r"\b(nouveaux|des|mes|les) (?:mains|mels|mèls)\b", r"\1 mails"),
    (r"\b(j'ai des nouveaux) mais\b", r"\1 mails"),
    # 1.86 (PC 7bb1ca, 01/12) : « relis mes mails » entendu « relis mes melles / belles / hymènes », « Lille, Mesimène »
    (r"^(\W*(?:jarvis\W+)?)(?:re)?(?:lis|lit|lie|li)(?:[- ]moi)? (?:mes|m'es|mais) (?:melles?|mels?|belles?|hymènes?|"
     r"himènes?|e-?mails?|imèles?|émeils?)(\W*)$", r"\1lis-moi mes mails\2"),
    (r"^(\W*(?:jarvis\W+)?)lille,? mesim[eè]ne(\W*)$", r"\1lis-moi mes mails\2"),
    # « rappelle-moi » écrit « rappele-moi », « rappel-moi », « appelle-moi » devant une heure ou un délai
    (r"^(\W*(?:jarvis\W+)?)(?:rappele|rappel|rapelle|rappelles?)[- ]moi\b", r"\1rappelle-moi"),
    # « 21h58, d'appeler » : la virgule après l'heure gêne la lecture
    (r"(\d{1,2} ?h ?\d{0,2}),\s+(?=d'|de )", r"\1 "),
    # « annule » écrit « un hule », « anul », « anoule » par Whisper (en début de demande)
    (r"^(\W*(?:jarvis\W+)?)(?:un hule|unulme|anul|anoule|anulle|annul)\b[,]?\s*", r"\1annule "),
    # « pause » entendu « pouche », « poche », « pose » (toute la demande, souvent pendant une vidéo)
    (r"^(\W*(?:jarvis\W+)?)(?:pouche|poche|pose|pauses|pôse|paws)(\W*)$", r"\1pause\2"),
    # « est en CE1 » entendu « est en signe », « est enseignée »
    (r"\b(?:est|et) (?:en signe|enseign[ée]e?|en ce un|en cé un|en c e un|en seins?)\b", "est en ce1"),
    # « combien j'ai d'étoiles » entendu « combien j'ai des toiles », « des toi »
    (r"\b(combien (?:j'ai|ai-je|tu as|il a|elle a)) (?:des|d')\s?(?:toiles?|toil|toi|étoile)\b", r"\1 d'étoiles"),
    # « supprime » écrit « suprime » par Whisper
    (r"\bsuprime\b", "supprime"),
    # « crée » entendu « craig » devant une demande de création
    (r"^(\W*(?:jarvis\W+)?)(?:craig|crée-le|cré|krek)\b(?=\s+(?:déjà|le|un|une|mon|ma)\s)", r"\1crée"),
    # « quelle heure » écrit « quel heure » par Whisper (vu sur un portable : la question partait chez Claude)
    (r"\bquel heure\b", "quelle heure"),
    # « quelle heure est-il » entendu « quelle aurait-il » (toute la demande)
    (r"^(\W*(?:jarvis\W+)?)(?:quelle?s?|qu'elle) (?:aurait|aurais|auraient|orée?)[- ]t?-?ils?(\W*)$", r"\1quelle heure est-il\2"),
    # « donne-moi la météo » entendu « donne-moi la MTA » (toute la demande)
    (r"^(\W*(?:jarvis\W+)?)((?:donne|dis)[- ]moi|c'est quoi|quelle est) la (?:mta|m\.t\.a\.?|méta|métao)(\W*)$", r"\1\2 la météo\3"),
    # « GTA 6 » entendu « jeta 6 », « Jetta 6 », « j'ai t'as 6 »
    (r"\b(?:jeta|jetta|jetah|j'ai t'as|j'ai ta|gé té a|g\. ?t\. ?a\.?)\s+(\d|six|cinq|quatre)\b", r"GTA \1"),
    # « connexion » écrit « connection »
    (r"\bconnection(s?)\b", r"connexion\1"),
    # vu sur les tablettes : « mets un minuteur » entendu « mais, un minuteur » ou « mais un limiteur »
    (r"^(\W*(?:jarvis\W+)?)mais,? (un|une|le) (?:minuteur|limiteur|minuteurs)\b", r"\1mets \2 minuteur"),
    (r"\b(un|le|du) limiteur (de|d')", r"\1 minuteur \2"),
    # vu sur le PC : « mets un compte à rebours » entendu « mais en compte à report »
    (r"\bcompte à report\b", "compte à rebours"),
    (r"^(\W*(?:jarvis\W+)?)mais,? (?:en|un) compte à rebours\b", r"\1mets un compte à rebours"),
    # « quelle heure est-il » entendu « qu'est-leur il est » ; « trouve-moi » entendu « trouvement »
    (r"^(\W*(?:jarvis\W+)?)qu'est[- ]leur il est(\W*)$", r"\1quelle heure est-il\2"),
    (r"^(\W*(?:jarvis\W+)?)trouvement\b", r"\1trouve-moi"),
    # « étape 3 » (recette) entendu « Hit Up 3 »
    (r"^(\W*(?:jarvis\W+)?)(?:hit up|hit-up|et tape|hé tape)\s+(\d+|une?|deux|trois|quatre|cinq|six)(\W*)$", r"\1étape \2\3"),
    # « Jarvis » dit seul, entendu « J'avise », « J'arvisse », « Jean-Vice », « Jarvisse » (toute la demande)
    (r"^\W*(?:j'avise|j'arvisse?|jean-vice|jarvisse|jarvice|j'arvis)\W*$", "Jarvis"),
    # 1.82 (rapports du 30/11/2026) : « déplace-moi la fenêtre », « …, je te confirme » à la fin, « le lit de ma musique »,
    # « ouvre mon dossier, mes films », « mets plus d'humour » entendu « mais plus du morts »
    (r"\bd[ée]place[- ]moi\b", "déplace"),
    # 30/11/2026 (PC 5cb0fc) : « Rouvre mes notes » non compris ; « mes notes » = le Bloc-notes (seulement si c'est tout le nom de l'application)
    (r"\b(?:r[ée]?)ouv(re|rez|rir)\b(?!(?:[- ]moi)?\s+(?:l'|le dernier |mon dernier |cet )onglet\b)", r"ouv\1"),
    (r"\b(ouvre|ouvrir|lance|lancer|affiche|montre)(?:[- ]moi)? (?:mes|mon|les|le|ma|la) notes?(\W*)$", r"\1 le bloc-notes\2"),
    # « écoute-moi » entendu « récoutez-moi-toi » (rapport du 30/11/2026, après 16 h)
    (r"^(\W*(?:jarvis\W+)?)r[ée]coute[sz]?[- ]moi(?:[- ]toi)?(\W*)$", r"\1écoute-moi\2"),
    (r"(\S),?\s+je (?:te |vous )?(?:le )?confirme\W*$", r"\1"),
    (r"^(\W*(?:jarvis\W+)?)(?:le |les |la )?(?:lit|lis|lie|lys|lise) (?:de |toute )?(?:ma|mes) musiques?\b", r"\1lis toute ma musique"),
    (r"\b(dossier),\s+", r"\1 "),
    (r"\b(ouvre|ouvrir|affiche|montre)(?:[- ]moi)? (?:mon|le|mes) dossiers? (?:de |des |mes )?(?:films?|vid[ée]os?)\b", r"\1 le dossier vidéos"),
    (r"^(\W*(?:jarvis\W+)?)(?:mais|mets|met|mes|mettre) plus (?:du |de |d')?\s?(?:morts?|humeurs?|humours?|rumeur)\W*$", r"\1mets plus d'humour"),
    (r"^(\W*(?:jarvis\W+)?)(?:mais|mets|met|mes|mettre) moins (?:du |de |d')?\s?(?:morts?|humeurs?|humours?|rumeur)\W*$", r"\1mets moins d'humour"),
    # « ouvre Riot Games » entendu « royauté gay », « right game » ; « ouvre Opera GX » entendu « auberge x », « opéra g x »
    # (seulement derrière « ouvre » ou « lance » : aucun autre sens possible)
    (r"^(\W*(?:jarvis\W+)?(?:ouvre|ouvres|lance|lances|ferme|fermes|quitte|quittes|arrête|arrete)\s+)(?:l'application |l'appli |le jeu |l')?"
     r"(?:royauté|royaute|royot|rayotte|riotte|riote|ryot|right|rite) ?(?:gay|game|games|gaime|guet)\b", r"\1riot games"),
    (r"^(\W*(?:jarvis\W+)?(?:ouvre|ouvres|lance|lances|ferme|fermes|quitte|quittes|arrête|arrete)\s+)(?:l'application |l'appli |l')?(?:onglet )?"
     r"(?:op[ée]ras?\s*g|auberges?)\.?\s*x\b", r"\1opera gx"),
    # 30/11/2026 : erreurs de Whisper relevées dans les 1 088 demandes gardées (banc d'essai de l'écoute)
    # « quel est la capitale » : Whisper oublie le « le » de « quelle » ; « quel sont les profils »
    (r"\bquel (est|était) (la|une|ma|ta|sa|cette|votre|notre)\b", r"quelle \1 \2"),
    (r"\bquel sont\b", "quels sont"),
    # « comment va-tu », « peut-tu »
    (r"\bva-tu\b", "vas-tu"),
    (r"\bpeut-tu\b", "peux-tu"),
    # 2.22 (toutes les demandes du parc relues)
    (r"\b(que|quoi|qu'est-ce que) peu[tx] tu\b", r"\1 peux-tu"),
    (r"^(\W*(?:jarvis\W+)?que peux-tu faire) (?:actuellement|maintenant|pour moi|en ce moment)(\W*)$", r"\1\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:est[- ]ce que )?tu (?:menetends?|m enttends?|mentends?|m entends?|m'enttends?|m'enten[dt]?|m'ententds?)(\W*)$", r"\1tu m'entends\2"),
    (r"^(\W*(?:jarvis\W+)?)quel(?:le)?s? (?:apps?|applis?|applications?|programmes?|logiciels?) (?:qui )?(?:me )?(?:consomm|prenn?|utilis|mang|bouff)\w* "
     r"(?:le plus (?:de |la )?)?(?:ma |mes |la |de la |toute ma )?(?:ram|m[ée]moire)(?: vive)?(\W*)$", r"\1quel programme utilise le plus de mémoire\2"),
    (r"^(\W*(?:jarvis\W+)?)quel(?:le)?s? (?:apps?|applis?|applications?|programmes?|logiciels?) (?:qui )?(?:me )?(?:consomm|prenn?|utilis|mang|bouff)\w* "
     r"(?:le plus (?:de |du )?)?(?:mon |le )?(?:cpu|processeur)(\W*)$", r"\1quel programme utilise le plus de processeur\2"),
    (r"^(\W*(?:jarvis\W+)?)pourquoi (?:mon |le )?(?:cpu|processeur) est (?:si |aussi |tout le temps |toujours )?(?:plein|à fond|à 100 ?%?|haut|élevé|chargé|utilisé)(\W*)$",
     r"\1quel programme utilise le plus de processeur\2"),
    (r"^(\W*(?:jarvis\W+)?)pourquoi (?:ma |la )?(?:ram|m[ée]moire) est (?:si |aussi |tout le temps |toujours )?(?:pleine|à fond|à 100 ?%?|haute|élevée|chargée|utilisée)(\W*)$",
     r"\1quel programme utilise le plus de mémoire\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:(?:tu )?peu[tx]?(?:-tu)? (?:trouver|me dire) (?:la raison de )?)?pourquoi (?:je|ça|mon pc) (?:bugs?|lags?|rames?|freezes?|bugues?)(?: autant| tout le temps| comme ça)?[ ,]*(\W*)$",
     r"\1pourquoi mon pc est lent\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:cite|dis|donne|liste|montre)(?:[- ]moi)? (?:toutes |tous )?(?:les|mes) (?:applications?|applis?|programmes?) (?:qui sont )?(?:ouvertes?|ouverts?|en cours)(\W*)$",
     r"\1quelles applications sont ouvertes\2"),
    (r"\b(?:température|chaleur) (?:de|des) (?:mes |mon )?composants\b", "température de mon pc"),
    (r"^(\W*(?:jarvis\W+)?)(?:eteind|éteind|eteins|éteint|éteins) (?:mon|le) (?:ici|pc)(\W*)$", r"\1éteins mon pc\2"),
    (r"\bred[ée]mm?are\b", "redémarre"),
    (r"^\W*(?:jarvis\W+)?cc\W*$", "coucou"),
    (r"^(\W*(?:jarvis\W+)?)t'es (long|lent)\b", r"\1tu es \2"),
    (r"^(\W*(?:jarvis\W+)?)comment (?:a[lm]e?li?orer|améliorer|ameliorer|augmenter|libérer|liberer|vider|réduire) (?:le niveau de |l'utilisation de |de )?(?:ma |mes |la |de la |de )?ram(\W*)$",
     r"\1libère de la ram\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:je (?:veux|voudrais) (?:regarder|voir)|ouvre|mets|montre)(?:[- ]moi)? la cha[iî]ne (?:de )?(\S.*?) sur (?:youtube|yt)(\W*)$", r"\1regarde la chaîne \2 sur youtube\3"),
    (r"^(\W*(?:jarvis\W+)?)(ouvre|lance) l'(?:on )?application de r[ée]glages?(\W*)$", r"\1\2 l'application de réglages\3"),
    (r"^(\W*(?:jarvis\W+)?)(?:désactive|desactive|enlève|coupe|arrête) la musique de fond(\W*)$", r"\1arrête la musique\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:c'est quoi|quel est) ton (?:rôle|but|travail|utilité)(\W*)$", r"\1qui es-tu\2"),
    # « appele-moi chef »
    (r"\bappele[- ]moi\b", "appelle-moi"),
    # « cherche » écrit « cherch », « chèche », « cherchant », « cherchez » en début de demande
    (r"^(\W*(?:jarvis\W+)?)(?:cherch|chèche|chèches|cherchant|cherchez|cherches)\b", r"\1cherche"),
    # « prends une voix de femme » écrit « voie » ; « la voix d'Henri » entendu « la voie d'un riz »
    (r"\b(prends?|reprends?|remets?|mets|prendre|reprendre|change|garde) (une|la|ta|ma) voies? "
     r"(?=de femmes?\b|d'hommes?\b|d'un riz\b|d'an ri\b|d'en ri\b|d'henri\b|masculine|féminine)", r"\1 \2 voix "),
    (r"\bvoix d'(?:un riz|an ri|en ri|henry|hen ri)\b", "voix d'Henri"),
    (r"\bvoix de (femme|homme)s\b", r"voix de \1"),
    (r"\bvoix d'hommes\b", "voix d'homme"),
    # « un minuteur de 3 minutes » entendu « 1 minute de 3 minutes »
    (r"^(\W*(?:jarvis\W+)?(?:mets |lance |démarre )?)(?:1|un|une) minute de (\d+|une?|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quinze|vingt|trente) "
     r"(secondes?|minutes?|heures?)\b", r"\1un minuteur de \2 \3"),
    # « annule les minuteurs » entendu « annule des minutes » ; « où en sont les minuteurs » écrit « minutes-teurs »
    (r"^(\W*(?:jarvis\W+)?)annule (?:des|les) minutes(\W*)$", r"\1annule les minuteurs\2"),
    (r"\bminutes?-teurs?\b", "minuteurs"),
    # « efface toute ta mémoire » entendu « il fasse tout ta mémoire » (Jarvis demande toujours confirmation)
    (r"^(\W*(?:jarvis\W+)?)(?:il |et |y )?fasse toute? (ta|la|ma) mémoire\b", r"\1efface toute \2 mémoire"),
    # « raconte-moi » entendu « arconté-moi »
    (r"\barcont[ée]s?[- ]moi\b", "raconte-moi"),
    # « combien d'heures » entendu « combien d'hors »
    (r"\bcombien d'hors\b", "combien d'heures"),
    # « quatre-vingts » entendu « 4 vingues »
    (r"\b(?:4|quatre)[- ]?vingues?\b", "80"),
    # « dicte » écrit « dict » en début de demande
    (r"^(\W*(?:jarvis\W+)?)dict\b,?", r"\1dicte"),
    # « ma clé API » entendu « ma clé à pays », « m'a clé à pays », « clé abbaye », « clé a b i »
    (r"\bm'a cl[ée]\b", "ma clé"),
    (r"\b(ma|ta|la|une|votre|mon) cl[ée] (?:à pays|a pays|à paye|abbaye|abaye|a b i|à b i|a p i|à p i)\b(?!\s+basque)", r"\1 clé API"),
    # « recette de crêpes » écrit « recette de crape »
    (r"\b(recettes? (?:de |des |pour (?:les |des )?)?)crapes?\b", r"\1crêpes"),
    # « passe en mode enfant » entendu « pass à mode Anfang »
    (r"\bmode an?fang\b", "mode enfant"),
    (r"^(\W*(?:jarvis\W+)?)pass (à|en|au|sur)\b", r"\1passe \2"),
    # « ouvre Amazon » entendu « ouvra ma zone » ; « mets YouTube Kids » entendu « may YouTube Kids »
    (r"^(\W*(?:jarvis\W+)?)ouvr[ae] (?:ma zone|amazone)(\W*)$", r"\1ouvre amazon\2"),
    (r"^(\W*(?:jarvis\W+)?)(?:may|mai) (youtube)\b", r"\1mets \2"),
    # « annule le dentiste » entendu « un nu le dentiste »
    (r"^(\W*(?:jarvis\W+)?)un nu (le|la|les|mon|ma|mes)\b", r"\1annule \2"),
    # « combien de centimètres, dans 5 pouces » : la virgule gêne la conversion
    (r"\b(combien (?:de|d') ?\w+),\s+(dans|en|pour)\b", r"\1 \2"),
    # notes Obsidian (essais vocaux du 30/11/2026) : « cherche » entendu « searche » / « search », « écris » entendu « écride »,
    # « dans mes notes » entendu « da-me-note », « d'amènote », « d'un minute », « dans mes nantes » ; « ma note » entendu « manotte »
    (r"^(\W*(?:jarvis\W+)?)(?:searches?|search)\b", r"\1cherche"),
    (r"^(\W*(?:jarvis\W+)?)[ée]cride\b", r"\1écris"),
    (r"\b(cherche|note|ajoute|[ée]cris|[ée]crit|mets),?[\s-]+(?:da[- ]me[- ]notes?|d'am[eèé][- ]?notes?|d'un minutes?|da minutes?)\b",
     r"\1 dans mes notes"),
    (r"\bdans mes nantes\b", "dans mes notes"),
    (r"\b(note|ajoute|[ée]cris|[ée]crit|mets|cherche)\s+(?:d'un |d'|de |du )\s*obsidian\b", r"\1 dans obsidian"),
    (r"\bmanottes?\b", "ma note"),
    # mémoire (30/11/2026) : « retiens que <prénom> est ma femme » entendu « retiens <prénom> et ma femme »
    (r"^(\W*(?:jarvis\W+)?(?:retiens|souviens-toi|rappelle-toi|n'oublie pas)(?: que| qu'|que |qu')?\s*[\wÀ-ÿ'-]+) et "
     r"((?:ma|mon) (?:femme|épouse|mari|fils|fille|fr[èe]re|s(?:œ|oe)ur|p[èe]re|m[èe]re|copine|copain|compagne|compagnon|"
     r"cousin|cousine|oncle|tante|chienne?|chat|chatte|meilleure? amie?))(\W*)$", r"\1 est \2\3"),
    # « mon fils va à la piscine tous les samedis » entendu « va la piscine, tous les samedi » (30/11/2026)
    (r"\b(va|vont|vais|vas|allons|allez|aller) la (piscine|plage|messe|pêche|peche|chasse|boulangerie|pharmacie|poste|gare)\b",
     r"\1 à la \2"),
    (r"\bmes+eurs?\b", "mes sœurs"),          # « les prénoms de mes sœurs » entendu « de Messeur »
    (r"\b(tous les) (lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\b", r"\1 \2s"),
    (r"\b(\w+),\s+(tous les (?:lundis|mardis|mercredis|jeudis|vendredis|samedis|dimanches|jours|soirs|matins))\b", r"\1 \2"),
    (r"\bobsidi(?:enne|ennes|ana|anne|annes|ans|en)\b", "obsidian"),
    # « éteins le micro » entendu « et t'es le micro », « étène le micro », « était le micro » (toute la demande, 30/11/2026)
    (r"^(\W*(?:jarvis\W+)?)(?:et t'es|et tes|et t'est|étène|éténe|étaine|éteine|était|été|et teins|et thé|éteint) "
     r"(?:le |ton |mon )?micro(\W*)$", r"\1éteins le micro\2"),
    # ---------- 2.02 : phrases réelles des rapports du 03/12/2026 (PC 15a292, 350f7d, 4c2f22, a98596, ad0a20) ----------
    # « voix » écrit « voi », « vois », « voie » ; « femme » écrit « fezmme » (seulement avec voix)
    # (jamais seul : « la voie lactée », « changement de voie » restent tels quels)
    (r"\b(prends?|prend|change|changes|mets|met) (une|ta|d'autre|une autre) (?:voi|vois|voie|voit)\b", r"\1 \2 voix"),
    (r"\b(prends?|prend|change|changes|mets|met) (la|de) (?:voi|vois|voit)\b", r"\1 \2 voix"),   # (« change de voie » : une route)
    (r"\b(?:voi|vois|voie|voit) (de femme|de fezmme|d'homme|de fille|féminine|feminine|masculine)\b", r"voix \1"),
    (r"\b(voix (?:de |d')?)(?:fezmme|femmme|femmes|fame|famme)\b", r"\1femme"),
    # « optimise ma RAM » entendu « optimise ma arme / ma rame »
    (r"\b(optimise|optimiser|libère|libere|libérer|nettoie|nettoyer|vide|vider|accélère|accelere|allège|allege)(?:[- ]moi)? "
     r"(?:ma|mon|la|le) (?:arme|armes|rame|rames|rhum)\b", r"\1 ma ram"),
    # « Gemini » entendu « gimine », « jimini » ; « branche Gemini » entendu « broche gimine »
    (r"\b(?:gimine|gimini|gimmini|jimini|gémine|gemine|jémini|djemini|gémini)\b", "gemini"),
    (r"^(\W*(?:jarvis\W+)?)(?:broche|brache|bronche|branché|branchez|branches|brancher) (gemini)\b", r"\1branche \2"),
    # « résume-moi mes mails » entendu « résume-moi m'aile », « résumons les mains »
    (r"\b(résume|resume|lis|lit|relis)[- ]moi (?:m'aile|m'ailes|m'elle|m'elles|mes ailes|mes elles|mes aile)\b", r"\1 mes mails"),
    (r"^(\W*(?:jarvis\W+)?)résumons (?:les|mes) (?:mains|mails)\b", r"\1résume mes mails"),
    # « quel temps fait-il » entendu « quel métod il fait » (toute la demande)
    (r"^(\W*(?:jarvis\W+)?)quel(?:le)? (?:m[ée]tod|m[ée]tode|m[ée]thode|m[ée]tau|m[ée]teau|m[ée]tro)s? (?:il )?fait\W*$",
     r"\1quel temps fait-il"),
    # « combien font deux plus deux » entendu « ... deux plus de » (calcul seulement, fin de phrase)
    (r"^(\W*(?:jarvis\W+)?(?:combien (?:font|fait|ça fait|ca fait)|ça fait combien|ca fait combien|calcule)\b.*\b(?:plus|moins|fois)) de(\W*)$",
     r"\1 deux\2"),
    # « active Discord » = « ouvre Discord » (une application) ; jamais pour un réglage (« active le Bluetooth », « active le mode nuit »)
    (r"^(\W*(?:jarvis\W+)?)active (?!(?:le|la|les|l'|mon|ma|mes|un|une|des|du|ton|ta|tes|ce|cette)\b)"
     r"(?!(?:bluetooth|wi-?fi|mode|micro|son|sourdine|nuit|avion|localisation|partage|hotspot|rapports?|gemini|claude|"
     r"conversation|voix|r[ée]veil|alarme|minuteur|rappel|lumi[eè]re|lampe|cam[ée]ra|vpn|pare-feu|[ée]conomie|[ée]cran|"
     r"clavier|souris|notifications?|ne pas|veille|chauffage|alertes?|sons?|ia|assistants?)\b)"
     r"(?=[\w'.-]+(?:\s+[\w'.-]+){0,2}\W*$)", r"\1ouvre "),
    # « Internet » entendu « intenette », « internette »
    (r"\b(?:intenette|internette|internète|intenet|inthernet)\b", "internet"),
    # « fais une recherche sur Chrome » (sans dire quoi) : ouvre Google
    (r"^(\W*(?:jarvis\W+)?)(?:fais|fait|lance|lances|faire|ouvre)(?: une| la)? recherche (?:sur|dans|avec) (?:google )?chrome(\W*)$",
     r"\1ouvre google\2"),
    # « cherche X sur Chrome / sur Internet » = recherche Google de X
    (r"^(\W*(?:jarvis\W+)?(?:cherche|recherche)\s.+?)\s+(?:sur|dans|avec) (?:google chrome|chrome|internet|le navigateur|"
     r"mon navigateur|edge|firefox)(\W*)$", r"\1 sur google\2"),
    # « ouvre le site de X sur Chrome » : le navigateur n'est pas un mot à chercher
    # (2.17 : sauf « ouvre le profil Léa dans Chrome » : là, Chrome est le navigateur à ouvrir sur ce profil)
    (r"^(?!.*\b(?:profil|profile|compte|session)s?\b)(\W*(?:jarvis\W+)?(?:ouvre|va sur|affiche)\s.+?)\s+(?:sur|dans|avec) "
     r"(?:google chrome|chrome)(\W*)$", r"\1\2"),
    # « appelle-moi Paul » écrit « appel moi », « je m'appelle Paul », « mon prénom est Paul »
    (r"^(\W*(?:jarvis\W+)?)(?:appel|appele|appell|apelle)[- ]moi\s+(?=\w)(?!dans\b|demain\b|à\b|a\b|ce\b|quand\b|pour\b)", r"\1appelle-moi "),
    (r"^(\W*(?:jarvis\W+)?)(?:je m'appelle|je mappelle|je m'appel|je mappel|mon prénom est|mon prénom c'est|mon prenom est)\s+"
     r"(?!comment\b|qui\b|quoi\b|pas\b|plus\b|aussi\b|comme\b)(?=[\wÀ-ÿ'-]+(?:\s+[\wÀ-ÿ'-]+)?\W*$)", r"\1appelle-moi "),
    # « fais ma mise à jour » = « mets-toi à jour » (Jarvis lui-même ; pas « la mise à jour de Windows »)
    (r"^(\W*(?:jarvis\W+)?)(?:est-ce que tu peux |tu peux |peux-tu |pourrais-tu |tu pourrais )?(?:faire|fais|lancer|lance|faites)"
     r"(?: la| ma| ta| une)? mise (?:à|a) jour(?: de jarvis| de toi)?\W*$", r"\1mets-toi à jour"),
    # « raconte une blague » entendu « finite une blague »
    (r"^(\W*(?:jarvis\W+)?)(?:finite|finit|finis|fini|finie) (une blague|une devinette|une histoire)\b", r"\1raconte \2"),
    # « pose-moi une question » : une devinette (sans Claude)
    (r"^(\W*(?:jarvis\W+)?)pose[- ]moi une question\W*$", r"\1pose-moi une devinette"),
    # « éteins-toi » entendu « étend-toi », « étant toi »
    (r"^(\W*(?:jarvis\W+)?)(?:étend|étends|étant|étang|et teins)[- ]toi(\W*)$", r"\1éteins-toi\2"),
    # 06/12/2026 (PC 0e2c9d) : « Python » entendu « piton », « piton pouce » - seulement à côté d'un mot de programmation
    # (le piton d'une montagne reste un piton)
    (r"\b((?:programm\w*|langage|codage|code|coder|script\w*|d[ée]velopp\w*|apprendre|apprends|cours)\s+(?:en |du |de |le )?)"
     r"(?:piton|pitton|pithon|pyton|pythons?)(?:[- ](?:pouce|pousse|pouces))?\b", r"\1python"),
    (r"\b(?:piton|pitton|pithon|pyton)(?:[- ](?:pouce|pousse|pouces))?(\s+(?:programm\w*|langage|code|script\w*))", r"python\1"),
    # 06/12/2026 (PC 0e2c9d) : « montre les mails » entendu « mentre les mois » (toute la demande)
    (r"^(\W*(?:jarvis\W+)?)(?:mentre|mantre|menthe|montre|montrent) (?:les|mes|lé|mé) (?:mois|mêles?|mailles?|mèles?|mails?|mel|mels)(\W*)$",
     r"\1lis mes mails\2"),
)

# seulement dans une phrase de minuteur
MINUTEURS = (
    (r"\b(minuteurs? )(?:pas|pattes?|pâte)\b", r"\1pâtes"),
    (r"\b((?:pour|des|les|du) (?:les )?)(?:pattes?|pâte)\b", r"\1pâtes"),
    (r"\b((?:pour|du) (?:le )?)(?:faux|faut|fou|fours)\b", r"\1four"),
    (r"\b(minuteurs? )(?:faux|faut|fou)\b", r"\1four"),
)

# mots trop courants pour être appris comme erreur : « quand tu entends oui, c'est non » serait désastreux
INTERDITS = {"oui", "non", "jarvis", "stop", "arrête", "arrete", "ok", "merci", "bonjour", "salut", "si", "ça", "ca",
             "le", "la", "les", "un", "une", "et", "ou", "je", "tu", "il", "elle", "on", "de", "du", "des", "pas"}

_verrou = threading.Lock()
_cache = {"date": None, "liste": []}
_ENSEIGNER = re.compile(r"^\W*(?:jarvis\W+)?(?:quand|si|lorsque) tu (?:entends|comprends|as entendu|écoutes) "
                        r"(?P<a>.+?)[, ]+(?:c'est|ça veut dire|ça signifie|je dis|je voulais dire|je veux dire|cela veut dire) "
                        r"(?P<b>.+?)\W*$")
# 2.17 (objectif 4) : d'autres façons naturelles d'apprendre ou de modifier une prononciation
_ENSEIGNER_AUTRES = (
    # « quand je dis kérodi, c'est Kéroudi », « quand je prononce …, je veux dire … »
    re.compile(r"^\W*(?:jarvis\W+)?(?:quand|si|lorsque) je (?:dis|prononce) (?P<a>.+?)[, ]+(?:c'est|ça veut dire|"
               r"ça signifie|je veux dire|je voulais dire|cela veut dire|tu dois comprendre|comprends) (?P<b>.+?)\W*$"),
    # « tu as compris kérodi mais j'ai dit Kéroudi », « tu as entendu …, j'ai dit … »
    re.compile(r"^\W*(?:jarvis\W+)?(?:tu as|t'as) (?:compris|entendu) (?P<a>.+?)(?:,? mais|,? alors que|,) "
               r"(?:j'ai dit|je disais|je voulais dire|moi j'ai dit) (?P<b>.+?)\W*$"),
    # « change la correction de kérodi en Kéroudi », « remplace la correction kérodi par Kéroudi »
    re.compile(r"^\W*(?:jarvis\W+)?(?:change|modifie|remplace|corrige) la (?:correction|prononciation) (?:de |pour |sur )?"
               r"(?P<a>.+?) (?:en|par|pour mettre) (?P<b>.+?)\W*$"),
)
_OUBLIER = re.compile(r"^\W*(?:jarvis\W+)?(?:oublie|supprime|retire|enlève|enleve|efface) la (?:correction|prononciation) "
                      r"(?:de |pour |sur )?(?P<a>.+?)\W*$")
_LISTER = re.compile(r"\b(?:quel(?:le)?s?|quelques|combien de|liste (?:des|de))\b.{0,25}\b(?:corrections?|prononciations?)\b|"
                     r"\b(?:corrections?|prononciations?) (?:que )?(?:tu )?(?:connais|retenues|apprises|as apprises)\b|"
                     r"\b(?:montre|lis|dis)(?:-moi)? (?:mes|les|tes) (?:corrections|prononciations)\b")


def _enseigne(t):
    """La demande d'apprentissage (correspondance avec les groupes a et b), ou None."""
    for motif in (_ENSEIGNER,) + _ENSEIGNER_AUTRES:
        m = motif.match(t)
        if m:
            return m
    return None


def _norm(texte):
    return " ".join(texte.lower().replace("’", "'").strip(" .!?,;").split())


_caches = {}         # 2.17 : un cache par fichier (celui du foyer et celui du profil en cours)


def _fichier_profil():
    """2.17 (objectif 4) : les prononciations apprises par un profil secondaire vont dans profils/<id>/corrections.json
    (comme sa mémoire et sa voix) ; celles du profil principal restent dans corrections.json, pour tout le foyer, comme
    avant. None pour le profil principal (ou si les profils ne répondent pas)."""
    try:
        import jarvis_profils
        ident = jarvis_profils.actif()
    except Exception:
        return None
    if not ident or not re.fullmatch(r"[\w-]{1,64}", str(ident)):
        return None
    return jarvis_config.chemin("profils", str(ident), "corrections.json")


def _lire_fichier(chemin):
    """Corrections d'un fichier : liste de (entendu, voulu). Relue seulement si le fichier a changé."""
    if not chemin:
        return []
    cache = _caches.setdefault(chemin, {"date": None, "liste": []})
    try:
        date = os.path.getmtime(chemin)
    except OSError:
        cache.update(date=None, liste=[])
        return []
    if date != cache["date"]:
        try:
            donnees = jarvis_donnees.lire_json(chemin, signaler=False)      # 2.23 (n° 168) : occupé = rien n'est écrit par-dessus
            if donnees is None:
                return cache["liste"]
            liste = [(_norm(x[0]), _norm(x[1])) for x in donnees
                     if isinstance(x, (list, tuple)) and len(x) >= 2 and isinstance(x[0], str) and isinstance(x[1], str)]
        except (OSError, ValueError, TypeError):
            liste = []
        cache.update(date=date, liste=liste)
    return cache["liste"]


def _lire():
    """Corrections personnelles en vigueur : celles du profil en cours d'abord, puis celles du foyer."""
    return _lire_fichier(_fichier_profil()) + _lire_fichier(FICHIER)


def _ecrire(liste, chemin=None):
    chemin = chemin or FICHIER
    try:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        jarvis_donnees.ecrire_json_ou_erreur(chemin, [list(x) for x in liste], indent=1)
        # mémoire à jour tout de suite : deux écritures rapprochées peuvent garder la même date de fichier
        _caches[chemin] = {"date": os.path.getmtime(chemin), "liste": [(_norm(a), _norm(b)) for a, b in liste]}
        return True
    except OSError as erreur:
        print("Corrections :", erreur)
        return False


_COMPILES = {}
_MINUTEUR = re.compile(r"\bminuteurs?\b|\bcombien de temps\b|\bo[uù] en sont\b", re.I)


def _compiles(regles):
    """Jarvis 2 : les corrections intégrées compilées une seule fois (avant : recherchées à chaque phrase)."""
    cle = (id(regles), len(regles))
    if cle not in _COMPILES:
        _COMPILES[cle] = [(re.compile(m, re.I), r) for m, r in regles]
    return _COMPILES[cle]


def corriger(texte):
    """Renvoie la phrase corrigée (la même si rien n'est à corriger). Ne lève jamais d'erreur."""
    if not ACTIVE or not texte:
        return texte
    try:
        if _enseigne(texte.replace("’", "'")) or _OUBLIER.match(texte.replace("’", "'")):
            return texte
        t = texte
        # les corrections personnelles d'abord : le mot corrigé profite ensuite des corrections intégrées
        for entendu, voulu in _lire():
            # (sans tenir compte des majuscules : « Kérodi » en début de phrase est le même mot, 30/11/2026)
            t = re.sub(r"(?<!\w)" + re.escape(entendu) + r"(?!\w)", voulu.replace("\\", r"\\"), t, flags=re.I)
        for motif, remplacement in _compiles(INTEGREES):
            t = motif.sub(remplacement, t)
        if _MINUTEUR.search(t):
            # minuteurs de cuisine : noms souvent mal entendus (« minuteur pas » pour « minuteur pâtes »)
            for motif, remplacement in _compiles(MINUTEURS):
                t = motif.sub(remplacement, t)
        if t != texte:
            try:
                print(f"(Corrigé : « {texte} » → « {t} »)")
            except Exception:
                pass    # console sans accents (cp1252) : la trace ne doit jamais faire perdre la correction
        return t
    except Exception as erreur:
        print("Corrections :", erreur)
        return texte


def apprendre(entendu, voulu):
    """Ajoute une correction personnelle. Renvoie la phrase à dire."""
    a, b = _norm(entendu), _norm(voulu)
    if not a or not b or a == b:
        return "Ces deux phrases sont identiques, il n'y a rien à corriger."
    if len(a) < 4 or a in INTERDITS or all(m in INTERDITS for m in a.split()):
        return "Ce mot est trop courant pour que je le remplace : je risquerais de me tromper ailleurs."
    if len(a) > 60 or len(b) > 80 or re.search(r"\bjarvis\b", a):
        return "Cette correction est trop longue ou touche à mon nom, je préfère ne pas la retenir."
    cible = _fichier_profil() or FICHIER        # 2.17 : le fichier du profil qui parle
    with _verrou:
        liste = [(x, y) for x, y in _lire_fichier(cible) if x != a]
        if len(liste) >= MAX_PERSONNELLES:
            return "J'ai déjà retenu cent corrections. Supprime-en une avant d'en ajouter."
        liste.append((a, b))
        if not _ecrire(liste, cible):
            return "Je n'ai pas pu enregistrer cette correction."
    return f"C'est noté : quand j'entends {a}, je comprendrai {b}."


def oublier(entendu):
    a = _norm(entendu)
    with _verrou:
        # 2.17 : le fichier du profil en cours, puis celui du foyer ; le mot exact d'abord partout, sinon le plus
        # ressemblant (le mot lui-même peut être mal entendu : « chamoire » pour « chat noir »)
        fichiers = [c for c in (_fichier_profil(), FICHIER) if c]
        tous = [(chemin, x) for chemin in fichiers for x, _ in _lire_fichier(chemin)]
        trouve = next(((chemin, x) for chemin, x in tous if x == a), None)
        if trouve is None and tous:
            import difflib
            proche = max(tous, key=lambda c: difflib.SequenceMatcher(None, a, c[1]).ratio())
            if difflib.SequenceMatcher(None, a, proche[1]).ratio() >= 0.6:
                trouve = proche
        if trouve is None:
            return f"Je n'ai pas de correction pour {a}."
        chemin, cle = trouve
        if not _ecrire([(x, y) for x, y in _lire_fichier(chemin) if x != cle], chemin):
            return "Je n'ai pas pu effacer cette correction."
    return f"J'ai oublié la correction de {cle}."


def nombre():
    return len(_lire())


def commande(t):
    """« Quand tu entends X, c'est Y », « oublie la correction X », « quelles corrections connais-tu »."""
    m = _enseigne(t.replace("’", "'"))
    if m:
        return apprendre(m.group("a"), m.group("b"))
    m = _OUBLIER.match(t.replace("’", "'"))
    if m:
        return oublier(m.group("a"))
    if _LISTER.search(t):
        n = nombre()
        if not n:
            return "Je n'ai retenu aucune correction personnelle pour l'instant."
        liste = _lire()[-5:]
        exemples = " ; ".join(f"{a} devient {b}" for a, b in liste)
        return f"J'ai retenu {n} correction{'s' if n > 1 else ''}. Les dernières : {exemples}."
    return None
