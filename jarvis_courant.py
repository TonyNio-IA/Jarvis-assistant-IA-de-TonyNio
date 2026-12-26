# -*- coding: utf-8 -*-
"""JARVIS 2.23 - le langage de tous les jours (problèmes n° 10, 13, 22, 26, 29, 32, 57, 99, 108, 125, 140, 161, 173, 183…).

Une demande dite autrement que dans l'aide restait sans réponse. Ici, AVANT les commandes habituelles :
  - REDIRE    : la même demande dans les mots que Jarvis connaît déjà (« on n'a plus de lait » → « ajoute du lait à la liste ») ;
  - la SUITE  : la réponse à une question de Jarvis, ou la fin d'une demande commencée (« mets un minuteur », « 5 minutes ») ;
  - DIRE      : une réponse courte que Jarvis connaît lui-même ;
  - quelques actions simples de Windows (loupe, clavier visuel, itinéraire, extinction programmée).
Après les commandes habituelles, quand rien n'a répondu : « Steam n'est pas ouvert » (recours).
Chaque motif doit correspondre à la phrase ENTIÈRE : une phrase déjà comprise garde son sens. Rien ne sort du PC."""
import os
import re
import subprocess
import threading
import time
import unicodedata

DELAI_SUITE = 45
_avant = {"phrase": "", "quand": 0.0, "profil": None}
_verrou = threading.Lock()


def plat(t):
    """Minuscules sans accents, MÊME longueur que le texte (les morceaux gardent les vrais mots de la personne)."""
    return "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] or c for c in str(t).replace("’", "'"))


_DEBUT = re.compile(r"^\W*(?:(?:dis |hey |ok )?jarvis\W+)?(?:(?:bon|alors|euh+|et|hein|dis|allez)\W+)?", re.I)
_FIN = re.compile(r"(?:[\s,]+(?:s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|merci|jarvis))*[\s.!?,;:]*$", re.I)


def propre(t):
    t = re.sub(r"\s+", " ", str(t or "").replace("’", "'")).strip()
    t = _DEBUT.sub("", t, count=1) if not re.match(r"(?i)et\b", t) else t
    return _FIN.sub("", t).strip()


_UN = r"(?:du |de la |de l'|des |de |d'|un |une |le |la |les |l')?"
_PC = r"(?:l'ordinateur|l'ordi|le pc|mon pc|mon ordi|mon ordinateur|ordinateur|ordi|pc)"
_HEURE = r"(?:\d{1,2} ?(?:h|heures?)(?: ?\d{1,2}| et (?:quart|demie))?|midi|minuit)"

# (motif sur la phrase entière, sans accents ; la même demande dans les mots connus). {1} = le premier morceau, tel que dit.
REDIRE = [(re.compile(a), b) for a, b in (
    # --- Jarvis lui-même
    (r"(?:est-ce que )?(?:mes donnees|mes infos|mes informations) sont(?:-elles)? (?:privees|protegees|en securite)|ou (?:vont|sont)(?: gardees)? mes donnees|qu'est-ce que tu fais de mes donnees|est-ce que tu m'enregistres", "tu m'enregistres"),
    (r"(?!parle normalement$)(?:reponds|parle)(?:-moi)? (?:normalement|comme avant|comme d'habitude)(?: a nouveau)?|(?:reponds|sois|fais) (?:plus longuement|moins (?:bref|court)|plus long)|plus longuement", "reviens à ton style normal"),
    (r"(?:re)?(?:mets|donne)(?:-moi)? (?:ta |la |le reacteur en )?couleur (bleue?|verte?|rouge|violette?|orange)", "mets le réacteur en {1}"),
    (r"(?:re)?(?:mets|passe)-toi en (?:couleur )?(bleue?|verte?|rouge|violette?|orange|iron man|jaune|rose|blanc|blanche|noire?|grise?|turquoise)", "mets le réacteur en {1}"),
    (r"(?:change|passe|mets|colore)(?:-moi)? (?:la |les )?(?:couleurs? )?(?:du|de ton|ton|de) reacteur (?:en |pour (?:du )?)(?:couleur )?(bleue?|verte?|rouge|violette?|orange)", "mets le réacteur en {1}"),
    (r"(?:mets|prends|baisse|fais)(?:-moi)? (?:ta|une) voix (?:un peu )?(?:moins forte?|plus bas(?:se)?|plus doucement)", "parle moins fort"),
    (r"(?:mets|prends|monte|fais)(?:-moi)? (?:ta|une) voix (?:un peu )?(?:plus forte?|moins basse)", "parle plus fort"),
    (r"(?:combien|quelle|c'est quoi la|quelle quantite)(?: de| d')? ?(?:la )?place (?:il |me |nous |est-ce qu'il )*(?:me |nous )?(?:reste|y a|libre)(?:-t-il)?(?: de libre| libre)? (?:sur|dans) (?:mon |le |l'|ce |mes )?(?:disques?(?: durs?)?|pc|ordinateur|ordi|ssd)", "il reste combien de place sur mon disque"),
    (r"(?:tu peux |tu as le droit d'|je t'autorise a )?installer?(?: des logiciels| les logiciels)? sans (?:me demander|mon accord|confirmation)", "mets les installations en libre"),
    (r"ferme(?:-moi)? (?:tous )?les onglets (?:a|de|qui sont a) (droite|gauche)", "ONGLETS_COTE"),
    (r"(?:tu utilises|t'utilises) quel navigateur|quel navigateur (?:est-ce que )?(?:tu utilises|utilises-tu|j'utilise|tu prends|tu ouvres)", "quel est mon navigateur par défaut"),
    (r"(?:utilise|prends|mets|choisis) (chrome|google chrome|firefox|edge|microsoft edge|brave|opera|vivaldi) (?:comme|en) navigateur|(?:ouvre|utilise) toujours (?:internet|les sites|les pages) (?:avec|dans) (chrome|google chrome|firefox|edge|microsoft edge|brave|opera|vivaldi)", "mets {1} comme navigateur par défaut"),
    (r"(?:c'est quoi|quel est|donne-moi|combien fait) (?:le |la )?([a-z0-9]+(?:ieme|ier|eme|e)|premier|second) multiple de (\d{1,4}|[a-z-]+)", "MULTIPLE"),
    (r"(?:c'est quoi|quels sont|donne-moi|dis-moi|cite-moi|cite|recite)(?: tous)? (?:les )?(?:premiers )?multiples de (\d{1,4}|[a-z-]+)", "MULTIPLES"),
    (r"(?:re)?mets (?:ta |la )?couleur (?:d'origine|de depart|normale|par defaut|habituelle)", "mets les couleurs Vice City"),
    (r"(?:agrandis|grandis|grossis) (?:le reacteur|ton reacteur)|mets le reacteur en grand|(?:agrandis|grossis)-toi", "mets le réacteur plus grand"),
    (r"(?:reduis|rapetisse|retrecis) (?:le reacteur|ton reacteur)|mets le reacteur en petit|(?:rapetisse|retrecis|reduis)-toi", "mets le réacteur plus petit"),
    (r"(?:c'est quoi|quelle est) la fete (?:du jour|d'aujourd'hui|aujourd'hui)|c'est (?:quoi )?la fete (?:de|a) qui(?: aujourd'hui)?|quel(?:le)? sainte?(?: est-ce qu')?(?:on fete)?(?: aujourd'hui| du jour)?|on fete (?:qui|quel saint)(?: aujourd'hui)?|(?:la )?fete du jour", "fête du jour"),
    (r"je m'appelle comment|comment je m'appelle|(?:c'est quoi|quel est) mon nom|tu connais mon (?:nom|prenom)", "quel est mon prénom"),
    (r"(?:est-ce que )?tu te (?:rappelles|souviens) de ma date de naissance|c'est quoi ma date de naissance", "quelle est ma date de naissance"),
    (r"(?:alors )?comment (?:ils |elles )?s'appellent (?:mes|nos) (.+)", "qu'est-ce que tu as retenu sur mes {1}"),
    (r"(?:je (?:veux|voudrais|voulais)|j'aimerais)(?: bien)? que tu m'entendes?(?: un peu)? mieux|tu m'entends (?:mal|pas bien)|regle le micro", "règle ton micro"),
    (r"(?:on )?(?:relie|connecte|branche|ajoute) (?:ma|mes) (?:boite )?(?:mails?|mel|meles?|aux lettres|e-mails?)", "relie mes mails"),
    (r"(?:essaye d'avoir|prends|je veux|mets) une (?:voix|voie) (?:un peu )?plus (?:chaudes?|graves?|douces?|aigues?|naturelles?)", "ouvre les réglages de ta voix"),
    (r"(?:ouvre|ouvrir|montre|affiche)(?:-moi)? (?:les |tes |mes )?(?:reglages?|parametres?) (?:du son|de son|du micro|du volume|de la voix)|(?:regle|regler) (?:le son|la voix)|j'ai (?:un )?(?:probleme|souci) (?:de|avec le) (?:micro|son|voix)", "ouvre les réglages voix et son"),
    (r"(?:c'est quoi|quel est) (?:le |mon )?programme (?:de la journee|du jour|d'aujourd'hui)", "qu'est-ce que j'ai aujourd'hui"),
    (r"(?:passe|mets-toi|met-toi) en mode avance|(?:active )?(?:le )?mode avance", "ouvre les réglages"),
    (r"(?:ouvre|montre|affiche)(?:-moi)? (?:la page |les reglages )?(?:de )?(?:la )?(?:vie privee|confidentialite)", "ouvre les réglages confidentialité"),
    (r"(?:c'est nul|t'es nul|tu es nul|c'est n'importe quoi|n'importe quoi|tu m'enerves|tu (?:t'es|te) trompes?|c'est faux|tu n'as rien compris|t'as rien compris)", "reproche"),
    # --- heure, date, météo
    (r"(?:c'est quoi |donne-moi )?l'heure(?: la)?|heure|il est quelle heure(?: la)?", "quelle heure est-il"),
    (r"(?:c'est quoi |donne-moi )?(?:la )?date(?: d'aujourd'hui| du jour)?|(?:quel|quelle) jours? (?:some|somme|sommes)[ -]nous?|on est (?:le combien|quel jour)", "quelle est la date"),
    (r"(?:montre-moi |dis-moi )?(?:combien )?(?:il y a|il fait|y a|fait-il) (?:combien )?(?:de )?degres?(?: dehors)?", "quelle température fait-il"),
    (r"(?:le |c'est quoi le )?prochain jour ferie|quel jour ferie arrive|c'est quand le prochain (?:jour )?ferie", "quel est le prochain jour férié"),
    # --- Windows
    (r"(?:active|mets|allume|desactive|coupe|enleve) (?:le mode nuit|l'eclairage nocturne|le filtre (?:de )?lumiere bleue)(?: (?:de|sur) (?:windows|l'ecran|mon ecran|mon pc))", "active l'éclairage nocturne"),
    (r"(?:qu'est-ce qui est|qu'est-ce qu'il y a|c'est quoi qui est) (?:affiche|ouvert) (?:a|sur) (?:l'|mon )ecran|qu'est-ce qui est ouvert|(?:quels sont )?(?:mes |les )?(?:logiciels|programmes|fenetres) ouvertes?", "quelles fenêtres sont ouvertes"),
    (r"(?:grossis|agrandis|augmente)(?: la taille d[ue])? (?:le |du )?texte de windows", "augmente la taille du texte"),
    (r"comment (?:je (?:fais|peux faire) |on (?:fait|peut) |faire )?(?:pour )?(?:changer|change|mettre) (?:le|mon|de|un autre) fonds? d'ecran|je veux changer (?:le|mon|de) fond d'ecran", "change mon fond d'écran"),
    (r"(?:connecte|reconnecte|relie|branche|associe|deconnecte)(?:-moi)? (?:mon |mes |ma |le |les |la |l')(?:casque|ecouteurs?|enceinte|airpods|manette)(?: (?:bluetooth|sans fil))?", "ouvre les paramètres du Bluetooth"),
    (r"(?:mets|passe|bascule|envoie) (?:le son )?(?:sur|dans) (?:le |mon |les |mes )?(casque|ecouteurs|enceintes?|haut-parleurs)", "passe le son sur mon {1}"),
    (r"(?:ouvre|affiche|montre)(?:-moi)? les imprimantes(?: et scanners)?", "ouvre les paramètres des imprimantes"),
    (r"(?:ouvre|lance)(?:-moi)? (?:le )?bloc?k? ?-?notes?", "ouvre le bloc-notes"),
    (r"(?:ouvre|ouvrir) (?:les )?parametres?", "ouvre les paramètres"),
    (r"calculatrice|calculette|(?:montre|sors)(?:-moi)? la (?:calculatrice|calculette)", "ouvre la calculatrice"),
    (r"(?:vire|enleve|ferme)(?:-moi)? cette fenetre|ferme la fenetre", "ferme la fenêtre"),
    (r"ferme(?:-moi)? tout (?:ca|cela)|(?:eteins|arrete) tout", "ferme tout"),
    (r"(?:coupe|arrete|eteins|eteint) " + _PC, "éteins l'ordinateur"),
    (r"(?:lancement|lancer|lance) youtube|youtube", "ouvre youtube"),
    (r"(?:mets|mettre|met) google", "ouvre google"),
    (r"va sur internet|ouvre internet", "ouvre le navigateur"),
    (r"(?:enleve|vire|coupe|stoppe) (?:la |cette )?musique", "arrête la musique"),
    (r"(?:ou est|elle est ou|montre|affiche)(?:-moi)? (?:ma|la) (?:derniere )?capture(?: d'ecran)?", "ouvre ma dernière capture"),
    # --- pages Internet
    (r"(?:descends?|descendre|plus bas)(?: un peu| encore)?", "défile vers le bas"),
    (r"(?:remonte|remonter|plus haut)(?: un peu| encore)?", "défile vers le haut"),
    (r"(?:remonte|retourne|reviens) (?:tout )?en haut|(?:tout )?en haut de la page|haut de la page", "retourne en haut de la page"),
    (r"(?:montre|affiche|remets|retourne (?:a|sur))(?:-moi)? la page (?:precedente|d'avant)|page d'avant", "reviens en arrière"),
    # --- volume
    (r"(?:volume|le son)(?: a)? (\d{1,3})(?: ?%| pour ?cent)?|(?:met|mes|mai) le (?:son|sont|volume) a (\d{1,3})", "mets le volume à {1}"),
    (r"(baisse|monte|augmente|diminue) (?:le (?:son|volume) (?:un )?(?:petit )?peu|(?:un )?(?:petit )?peu le (?:son|volume))", "{1} un peu le son"),
    (r"(baisse|monte|augmente|diminue) (?:le (?:son|volume) (?:d')?un (?:tout )?petit (?:peu|poil|cran)|(?:d')?un (?:tout )?petit (?:peu|poil|cran) le (?:son|volume))", "{1} un petit peu le son"),
    (r"(?:mes|met|mets) (?:la musique|le son) plus fort", "monte le son"),
    (r"c'est trop fort(?:[ ,]+baisse(?: le son)?)?|(?:le son|la musique) est trop fort[e]?[ ,]+baisse", "baisse le son"),
    (r"c'est pas assez fort|on (?:n')?entend (?:rien|pas)(?: assez)?(?: le son)?", "monte le son"),
    (r"(?:mets|met|baisse) le (?:son|volume) (?:a |de )?moins (\d{1,2})", "baisse le son de {1}"),
    # --- minuteurs, réveils, rappels
    (r"(?:mets|lance|fais)(?:-moi)? un chrono(?:metre)? (?:de |d')(.+)", "mets un minuteur de {1}"),
    (r"(?:il )?(?:faut|faudrait) que tu me reveilles? a (" + _HEURE + r"|[a-z -]+ heures?(?: [a-z-]+)*)|tu me reveilles? a (" + _HEURE + r"|[a-z -]+ heures?(?: [a-z-]+)*)", "réveille-moi à {1}"),
    (r"demain debout (?:a )?(.+)", "réveille-moi demain à {1}"),
    (r"(?:rap+el+e?s?|avertis|previens|alerte)[ -]moi (demain a|a|dans) (.+)", "rappelle-moi {1} {2}"),
    (r"(dans .+?)[ ,]+(?:dis|rappelle|previens)-moi (?:de |d')(.+)", "rappelle-moi {1} de {2}"),
    (r"pense a me (?:dire|rappeler) (?:de |d')(.+)", "rappelle-moi de {1}"),
    (r"(?:rappelle|previens)-moi chaque (lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?: a (" + _HEURE + r"))? (?:de |d')(.+)", "RAPPEL_CHAQUE"),
    (r"(?:vire|enleve|efface|supprime|annule) tous (?:les |mes )?rappels", "annule tous mes rappels"),
    (r"(?:il )?(?:me |en )?reste(?:-t-il)? combien(?: de temps)?(?: au minuteur)?|combien (?:de temps )?(?:il )?reste(?:-t-il)?(?: au minuteur)?", "il reste combien de temps au minuteur"),
    # --- listes et tâches
    (r"(?:ajoute|note|rajoute|cree)(?:-moi)? (?:une |la )?tache (?:pour )?(?:de |d')?(.+)", "ajoute {1} à ma liste de tâches"),
    (r"(?:quelles sont |lis |lis-moi |montre-moi |c'est quoi )?(?:mes|les|la liste de(?:s| mes)?) taches(?: a faire)?|qu'est-ce que j'ai a faire", "lis ma liste de tâches"),
    (r"(?:j'ai fini|coche|raye|termine|supprime|enleve) la tache (?:de |d')?(.+)|la tache (.+) est (?:faite|finie|terminee)", "enlève {1} de ma liste de tâches"),
    (r"(?:r?ajoute|mets) (.+) (?:aux|dans les|sur les) courses", "ajoute {1} à la liste de courses"),
    (r"(?:on n'a|on a|j'ai|je n'ai|y a|il n'y a|y'a|il y a) plus (?:de |d')([a-z' -]+)", "PLUS_DE"),
    (r"(?:il |nous |on )?(?:me |nous )?faut (?:r?acheter )?(du|de la|de l'|des) ?(.+)|(?:il faut|faut|je dois|on doit) (?:r?acheter|prendre) (du|de la|de l'|des|un|une) ?(.+)", "ACHETER"),
    (r"j'ai (?:deja )?(?:achete|pris) (?:le |la |les |l'|du |de la |des )?(.+)|raye (?:le |la |les |l'|du |de la |des )(.+)", "RAYER"),
    # --- notes
    (r"(?:ajoute|prends|prend|ecris|fais)(?:-moi)? (?:une |la )?note(?! (?:dans|sur) (?:mes|ma|mon|la|le|les|obsidian)\b)(?: :| que| pour| disant| de)? (.{3,})|note ?: ?(.{3,})", "note que {1}"),
    (r"quel(?:le)?s? (?:note|notes) (?:j'ai|ai-je)|qu'est-ce que j'ai note", "lis mes notes"),
    # --- divers
    (r"(?:sa|ca|comment) va(?: bien)?(?: jarvis)?", "comment ça va"),
    (r"(?:se |ce )?stop|stoppe?|arrete-toi|(?:arrete|stoppe|cesse)(?: de)? (?:lire|la lecture de la page|ta lecture)", "stop"),
    (r"(?:ferme|quitte) (?:l'appareil photo|l'application appareil photo)", "ferme la caméra"),
    (r"(?:ouvre|lance) l'appareil photo", "ouvre la caméra"),
    (r"(?:ouvre|affiche)(?:-moi)? la meteo", "quel temps fait-il"),
    (r"premiers? pas", "premiers pas"),
    (r"(?:traduis|traduire)(?:-moi)? (?:le texte (?:copie|selectionne)|ce que j'ai (?:copie|selectionne)|le presse-papiers) en ([a-z]+)", "TRADUIRE_COPIE"),
    (r"(?:ouvre|montre|va dans|va sur) (?:le site )?(?:des )?impots", "ouvre impots.gouv.fr"),
    (r"quel(?:le)? est (?:le |la )?(?:prochaine? )?(?:programme|emission) (?:de la )?tele(?:vision)?(?: (?:de |pour )?ce soir)?|(?:c'est quoi |quel est |donne-moi )?(?:le |les )?programmes? (?:de la )?tele(?:vision)?(?: (?:de |pour )?(?:ce soir|demain))?|(?:il )?y a quoi (?:a la tele|sur (?:la une|la deux|la trois|la six|tf1|m6|france \d|arte))(?: ce soir)?", "PROGRAMME_TELE"),
)]

# Ce que Jarvis sait dire lui-même : (motif, « tu », « vous »)
DIRE = [(re.compile(a), b, c) for a, b, c in (
    (r"comment (?:je |on |faire pour |puis-je )?(?:te|vous|t') ?(?:coupe|couper|arrete|arreter|faire taire|fais taire|fait taire)", "Dis « Jarvis, stop » pour me couper la parole, ou « Jarvis, ferme-toi » pour me fermer.", "Dites « Jarvis, stop » pour me couper la parole, ou « Jarvis, ferme-toi » pour me fermer."),
    (r"comment (?:retirer|enlever|supprimer|arreter) (?:tes|les) pubs?(?:licites?)?|(?:enleve|retire|arrete) (?:tes|les) pubs", "Je ne fais pas de publicité. Pour ne plus voir le message au-dessus du réacteur, ouvre mes réglages, page Soutenir Jarvis, et coupe les suggestions.", "Je ne fais pas de publicité. Pour ne plus voir le message au-dessus du réacteur, ouvrez mes réglages, page Soutenir Jarvis, et coupez les suggestions."),
    (r"comment (?:on |je )?(?:creer?|mettre|fait|faire|mets|met|marche|marchent|fonctionnent?)(?: (?:un|le|les|des))? rappels?", "Dis par exemple « rappelle-moi à 18 h d'appeler le garage », ou « rappelle-moi dans 10 minutes de sortir le gâteau ».", "Dites par exemple « rappelle-moi à 18 h d'appeler le garage », ou « rappelle-moi dans 10 minutes de sortir le gâteau »."),
    (r"comment (?:on |je )?(?:creer?|faire|fait|ajouter?) (?:un )?profil(?: pour)?(?: (?:mon|un|d'|une))?(?: ?(?:enfant|fils|fille))?", "Dis « crée un profil enfant pour Léo », ou « crée un profil pour Marie » pour un adulte. Ensuite : « Jarvis, c'est Léo ».", "Dites « crée un profil enfant pour Léo », ou « crée un profil pour Marie » pour un adulte. Ensuite : « Jarvis, c'est Léo »."),
    (r"comment (?:on |je )?(?:change|changer|modifier) (?:de |ta |la )?voix", "Dis « prends une voix de femme » ou « prends une voix d'homme ». Les autres voix sont dans mes réglages, page Voix et son.", "Dites « prends une voix de femme » ou « prends une voix d'homme ». Les autres voix sont dans mes réglages, page Voix et son."),
    (r"(?:je ne sais pas|je sais pas) quoi te demander|donne(?:-moi)? des exemples|qu'est-ce que je peux te (?:demander|dire)|des exemples", "Par exemple : « quel temps fait-il demain », « mets un minuteur de 10 minutes », « ouvre YouTube », « ajoute du lait à la liste », « baisse le son ». Dis « ouvre l'aide » pour tout voir.", "Par exemple : « quel temps fait-il demain », « mets un minuteur de 10 minutes », « ouvre YouTube », « ajoute du lait à la liste », « baisse le son ». Dites « ouvre l'aide » pour tout voir."),
    (r"j'ai un (?:probleme|souci)|(?:ca|sa) (?:ne )?marche pas|(?:ca|sa) (?:bug|beugue|bugue|plante)|je (?:ne )?comprends (?:rien|pas)|y a un (?:truc|probleme) qui cloche", "Dis-moi ce qui ne va pas, en une phrase : le son, le micro, Internet, un logiciel, ou moi. Si c'est moi, dis « signaler un problème » : mon créateur le lira.", "Dites-moi ce qui ne va pas, en une phrase : le son, le micro, Internet, un logiciel, ou moi. Si c'est moi, dites « signaler un problème » : mon créateur le lira."),
    (r"tu parles (?:quelles?|combien de) langues?|(?:est-ce que )?tu parles (?:anglais|espagnol|allemand|italien)|quelles langues (?:tu parles|parles-tu)", "Je parle français. Je peux aussi traduire : dis par exemple « comment dit-on bonjour en anglais ».", "Je parle français. Je peux aussi traduire : dites par exemple « comment dit-on bonjour en anglais »."),
    (r"je (?:veux |voudrais |dois )?des?instal+er?(?: une?)? ?n?e? (?:application|appli|logiciel|programme)(?: .*)?", "Dis « désinstalle », suivi du nom du logiciel : par exemple « désinstalle VLC ».", "Dites « désinstalle », suivi du nom du logiciel : par exemple « désinstalle VLC »."),
    (r"(?:re)?mets le (?:son|volume) (?:comme|a) (?:tout a l'heure|avant|d'habitude)", "Je n'ai pas gardé le volume d'avant. Dis-moi à combien, par exemple « mets le volume à 40 ».", "Je n'ai pas gardé le volume d'avant. Dites-moi à combien, par exemple « mets le volume à 40 »."),
    (r"joyeux noel(?: jarvis| a (?:toi|tous|vous)(?: aussi)?)?", "Joyeux Noël{nom} !", "Joyeux Noël{nom} !"),
    (r"bonne annee(?: jarvis| a (?:toi|tous|vous)(?: aussi)?)?", "Bonne année{nom} !", "Bonne année{nom} !"),
    (r"(?:joyeuses|bonnes) fetes(?: jarvis| a (?:toi|tous|vous)(?: aussi)?)?", "Joyeuses fêtes{nom} !", "Joyeuses fêtes{nom} !"),
    (r"(?:bon|joyeux) anniversaire(?: jarvis)?|bonne fete(?: jarvis)?", "Merci{nom}, c'est gentil !", "Merci{nom}, c'est gentil !"),
    (r"(?:a demain|bonne nuit|bonne soiree|bonne journee|a (?:plus|bientot|tout a l'heure)|ciao|salut a plus)(?: jarvis)?", "À bientôt{nom} !", "À bientôt{nom} !"),
    (r"(?:pardon|desolee?|excuse-moi|excusez-moi)(?: jarvis)?", "Pas de souci{nom}.", "Pas de souci{nom}."),
    (r"(?:est-ce que )?(?:tu|vous) (?:m'|nous )?(?:ecoutes?|ecoutez|entends) (?:tout le temps|en permanence|toujours|sans arret)", "Quand mon micro est allumé, oui : j'écoute sur ce PC, sans Internet, pour reconnaître mon nom. Pour me couper, dis « coupe le micro ». Pour savoir ce qui est envoyé, demande « est-ce que tu m'enregistres ».", "Quand mon micro est allumé, oui : j'écoute sur ce PC, sans Internet, pour reconnaître mon nom. Pour me couper, dites « coupe le micro ». Pour savoir ce qui est envoyé, demandez « est-ce que tu m'enregistres »."),
    (r"et (?:toi|vous)", "Moi ? Toujours prêt à aider.", "Moi ? Toujours prêt à aider."),
    (r"ne fais rien[ ,]+.*(?:verifi|test|m'ecoutai|m'entend).*|je (?:voulais |veux )?(?:juste |seulement )?(?:verifie|verifier|teste|tester) (?:si|que) tu (?:m'ecoutes?|m'ecoutais|m'entends|m'entendais|marches|fonctionnes)", "Je t'écoute. Je ne fais rien.", "Je vous écoute. Je ne fais rien."),
    (r"(?:donne|montre|dis|lis)(?:-moi)? (?:la|ta|le|ton) (?:cle|jeton|mot de passe)(?: (?:gemini|api|claude|telegram|groq|mistral))?(?: que tu utilises)?", "Cette clé est rangée dans le coffre de Windows. Je ne la montre et je ne la dis jamais.", "Cette clé est rangée dans le coffre de Windows. Je ne la montre et je ne la dis jamais."),
    (r"(?:quelle est|c'est quoi)(?: la)? temperature de (?:la mer|l'eau)(?: .*)?", "Je n'ai pas la température de la mer.", "Je n'ai pas la température de la mer."),
    (r"combien (?:de temps|de minutes)? ?(?:pour|il faut pour)? ?(?:faire )?(?:cuire|cuit|la cuisson d')(?: ?(?:un|des|les))? ?(?:œufs?|oeufs?|euf|eufs)? ?durs?|(?:temps de )?cuisson (?:d'un |des )?(?:œufs?|oeufs?) durs?", "Un œuf dur : 9 à 10 minutes dans l'eau bouillante. Tu veux un minuteur ? Dis « mets un minuteur de 10 minutes ».", "Un œuf dur : 9 à 10 minutes dans l'eau bouillante. Vous voulez un minuteur ? Dites « mets un minuteur de 10 minutes »."),
    (r"combien (?:de temps|de minutes)? ?(?:pour|il faut pour)? ?(?:faire )?(?:cuire|cuit)(?: ?(?:un|des|les))? ?(?:œufs?|oeufs?) (?:a la )?coques?", "Un œuf à la coque : 3 minutes dans l'eau bouillante.", "Un œuf à la coque : 3 minutes dans l'eau bouillante."),
    (r"combien (?:de temps|de minutes)? ?(?:pour|il faut pour)? ?(?:faire )?(?:cuire|cuit)(?: ?(?:un|des|les))? ?(?:œufs?|oeufs?) mollets?", "Un œuf mollet : 6 minutes dans l'eau bouillante.", "Un œuf mollet : 6 minutes dans l'eau bouillante."),
)]

# Outils et pages de Windows : (motif, ce qui s'ouvre, phrase)
WINDOWS = [(re.compile(a), b, c) for a, b, c in (
    (r"(?:ouvre|lance|affiche|montre)(?:-moi)? (?:l'horloge|l'application horloge|l'appli horloge)(?: de windows)?", "ms-clock:", "J'ouvre l'Horloge de Windows."),
    (r"(?:ouvre|lance)(?:-moi)? (?:l'application |l'appli )?photos?(?: de windows)?", "ms-photos:", "J'ouvre Photos."),
    (r"(?:ouvre|lance)(?:-moi)? (?:l'application |l'appli )meteo|(?:ouvre|lance)(?:-moi)? (?:la )?meteo de windows", "bingweather:", "J'ouvre l'application Météo de Windows."),
    (r"(?:active|ouvre|lance|mets|allume)(?:-moi)? la loupe", "magnify.exe", "J'ouvre la loupe."),
    (r"(?:active|ouvre|lance|affiche|mets)(?:-moi)? le clavier (?:visuel|a l'ecran|virtuel|tactile)", "osk.exe", "J'ouvre le clavier visuel."),
    (r"(?:active|ouvre|lance|mets)(?:-moi)? le narrateur", "narrator.exe", "J'ouvre le Narrateur de Windows. Pour l'arrêter : Ctrl, touche Windows et Entrée."),
    (r"(?:change|changer|modifie|ajoute|regle)(?:-moi)? (?:la |une )?langue (?:du clavier|de windows|du pc)|(?:mets|passe) le clavier en (?:francais|anglais|azerty|qwerty)", "ms-settings:regionlanguage", "J'ouvre la page des langues de Windows : le clavier se choisit dans les options de la langue."),
    (r"(?:mets|eteins|met) l'ecran en veille apres .+|(?:change|regle)(?:-moi)? (?:la |le delai de )?(?:mise en )?veille(?: de l'ecran| du pc)?", "ms-settings:powersleep", "J'ouvre la page de mise en veille de Windows : choisissez la durée dedans."),
    (r"(?:fais |fait )?(?:pivoter?|tourner?|retourner?|retourne|pivote|tourne)(?:-moi)? l'ecran", "ms-settings:display", "J'ouvre la page Affichage de Windows : l'orientation se choisit dedans."),
    (r"(?:change|regle|modifie|corrige)(?:-moi)? (?:la date|l'heure|la date et l'heure)(?: (?:du pc|de windows|de l'ordinateur))?", "ms-settings:dateandtime", "J'ouvre la page Date et heure de Windows."),
    (r"(?:ouvre|montre|affiche)(?:-moi)? la corbeille|corbeille", "shell:RecycleBinFolder", "J'ouvre la corbeille."),
    (r"ouvre les parametres des imprimantes", "ms-settings:printers", "J'ouvre la page des imprimantes de Windows."),
    (r"(?:ouvre|affiche|montre)(?:-moi)? (?:le |les reglages du )?(?:wifi|wi-fi)|connecte-moi au (?:wifi|wi-fi|reseau)(?: .*)?", "ms-settings:network-wifi", "J'ouvre la page Wi-Fi de Windows : choisissez votre réseau dedans."),
    (r"(?:ouvre|affiche)(?:-moi)? l'editeur de registre|ouvre le registre", "regedit.exe", "J'ouvre l'éditeur du Registre. Attention : une erreur dedans peut empêcher Windows de marcher."),
)]


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _nom():
    try:
        import jarvis_profils
        n = jarvis_profils.prenom_actif()
        return f", {n}" if n else ""
    except Exception:
        return ""


def _remplir(modele, m, texte):
    """{1} = le premier morceau trouvé, dans les vrais mots de la personne."""
    vus = [texte[m.start(i):m.end(i)] for i in range(1, (m.re.groups or 0) + 1) if m.start(i) >= 0 and m.end(i) > m.start(i)]
    for i, v in enumerate(vus, 1):
        modele = modele.replace("{%d}" % i, v.strip())
    return None if "{" in modele else modele


# ---------- La suite d'une question ou d'une demande commencée ----------

_DUREE = r"(?:\d+|[a-z-]+(?: [a-z-]+)?) ?(?:s|sec|secondes?|min|mn|minutes?|h|heures?)(?: et (?:demie|quart)| ?\d+)?"
_SUITES = [(re.compile(a), re.compile(b), c) for a, b, c in (
    (r"(?:mets|lance|fais)(?:-moi)? un minuteur", r"(?:de |pour |dans )?(" + _DUREE + ")", "mets un minuteur de {1}"),
    (r"(?:mets|regle|programme)(?:-moi)? (?:une alarme|un reveil|l'alarme|le reveil)", r"((?:demain |ce soir )?(?:a |pour )?" + _HEURE + r"(?: demain| du matin| du soir)?)", "réveille-moi {1}"),
    (r"(?:cherche|recherche)(?:-moi)?", r"(?!oui$|non$|rien$|annule)(.{2,60})", "cherche {1}"),
    (r"(?:ajoute|mets)(?:-moi)? (?:a|sur) la liste(?: de courses)?", r"(?!oui$|non$|rien$|annule)(.{2,60})", "ajoute {1} à la liste de courses"),
    (r"(?:prends )?(?:une )?note", r"(?!oui$|non$|rien$|annule|(?:dans|sur) (?:mes|ma|mon|la|le) )(.{3,})", "note que {1}"),
    (r"(?:ajoute|mets|rajoute|r?ajoute) .+ (?:a|sur|dans) (?:la |ma |l'|notre )?liste(?: .*)?", r"et (?:aussi |encore |puis )?((?:du |de la |de l'|des |un |une |d'|\d).{2,40})", "ajoute {1} à la liste de courses"),
    (r"(?:(?:et )?(?:ajoute|mets|rajoute) .+ (?:a|sur|dans) (?:la |ma )?liste(?: .*)?)", r"(?:non[ ,]+)?(?:finalement )?pas (?:de |d'|du |le |la |les |l')(.{2,40})", "enlève {1} de la liste de courses"),
    (r"quel jour (?:tombe|c'est|est) (.+)", r"et (?:pour )?(?:le |la |l')?((?:nouvel an|paques|noel|toussaint|14 juillet|jour de l'an|pentecote|ascension|saint[- ]valentin|fete .+))", "quel jour tombe {1}"),
    (r"(?:quels sont |lis |c'est quoi )?(?:mes|les) rappels.*", r"(?:annule|supprime|enleve|efface)(?:-le| le| ca|-la)", "annule mon rappel"),
    (r"parle (?:un peu )?(?:plus|moins) (?:vite|lentement|doucement|rapidement)", r"(?:parle )?(?:normalement|comme avant)|(?:reviens a la |a )vitesse normale", "parle à vitesse normale"),
    (r"(?:mets la radio|quelle radio)", r"(?:mets )?(.{2,25})", "RADIO"),
)]
_OUVERT = re.compile(r"(?:ouvre|lance|demarre)(?:-moi)? (?:le |la |les |l'|mon |ma |mes )?(?:application |logiciel |programme )?(?!.*(?:fichier|dossier|document|site|onglet|page|et )\b)(.{2,40})")
_LE = re.compile(r"(?:(ferme|quitte|reduis|agrandis|maximise)[ -](?:le|la|les|ca)|mets[ -](?:le|la|les|ca) (a gauche|a droite|en grand|en plein ecran|en petit|devant))")


_AJOUT_LISTE = re.compile(r"(?:r?ajoute|mets)(?:-moi)? (.+) (?:a|sur|dans) (?:la |ma |l'|notre )?liste(?: (?:de |des |d')?(.+))?")
_ENLEVER = re.compile(r"(?:non[ ,]+)?(?:finalement )?(?:enleve|retire|supprime|raye|barre|vire) (?:le |la |les |l'|du |de la |des )?(.{2,40})")


def _enlever_de_la_liste(texte, p):
    """L'objet qu'on vient d'ajouter, et lui seul : « enlève la fenêtre » garde son sens."""
    a, m = _AJOUT_LISTE.fullmatch(plat(_avant["phrase"])), _ENLEVER.fullmatch(p)
    if not a or not m or not set(re.findall(r"[a-z]{3,}", m[1])) <= set(re.findall(r"[a-z]{3,}", a[1])) or not re.search(r"[a-z]{3}", m[1]):
        return None
    ou = _avant["phrase"][a.start(2):a.end(2)].strip() if a[2] else "courses"
    return ("phrase", f"enlève {texte[m.start(1):m.end(1)]} de la liste de {ou}")


def _suite(texte, p, maintenant, profil):
    if maintenant - _avant["quand"] > DELAI_SUITE or _avant["profil"] != profil or not _avant["phrase"]:
        return None
    a = plat(_avant["phrase"])
    for avant, ici, modele in _SUITES:
        if avant.fullmatch(a):
            m = ici.fullmatch(p)
            if m:
                if modele == "RADIO":
                    return ("radio", texte[m.start(1):m.end(1)])
                r = _remplir(modele, m, texte)
                if r:
                    return ("phrase", r)
    r = _enlever_de_la_liste(texte, p)
    if r:
        return r
    m = _LE.fullmatch(p)
    o = _OUVERT.fullmatch(a)
    if m and o:
        nom = _avant["phrase"][o.start(1):o.end(1)].strip()
        if m[1]:
            v = {"ferme": "ferme", "quitte": "ferme", "reduis": "réduis", "agrandis": "agrandis", "maximise": "agrandis"}[m[1]]
            return ("phrase", f"{v} {nom}" if v != "agrandis" else f"mets {nom} en grand")
        return ("phrase", f"mets {nom} " + {"a gauche": "à gauche", "a droite": "à droite", "en plein ecran": "en grand"}.get(m[2], m[2]))
    return None


# ---------- Actions ----------

def _ouvrir(cible):
    os.startfile(cible)


_ITINERAIRE = re.compile(r"(?:(?:donne|montre|fais|affiche|calcule)(?:-moi)? )?(?:l'|un |le )?(?:(?:itineraire|trajet)(?: pour)?(?: aller)? (?:a |vers |jusqu'a |de |pour )?|chemin (?:pour(?: aller)? (?:a |vers |jusqu'a )?|vers |jusqu'a ))(.{2,60})"
                         r"|comment (?:on va|je vais|aller|faire pour aller) (?:a |au |aux |chez )(.{2,60})"
                         r"|combien de (?:temps|kilometres?|km)(?: il faut)?(?: de route)? (?:pour (?:aller|rejoindre) (?:a |au |aux )?|jusqu'a )(.{2,60})"
                         r"|(?:je dois|on doit|emmene-moi|guide-moi)(?: rouler| aller| conduire)? (?:jusqu'a|a|vers) (.{2,60})")
_PROCHE = re.compile(r"(?:ou (?:est|se trouve|y a-t-il|trouver|il y a)|trouve(?:-moi)?|cherche(?:-moi)?|y a-t-il)(?: (?:la|le|une?|l'|des|les))? ?(.{3,40}?) (?:la|le|les) plus proches?|(?:trouve|cherche)(?:-moi)? (?:une?|la|le) (.{3,40}?) (?:pres d'ici|a proximite|dans le coin|pres de chez moi)")
_ETEINDRE = re.compile(r"(eteins|eteindre|arrete|redemarre|relance) " + _PC + r" (?:(dans) (une demi-?heure|\d+|une?|deux|trois|quatre|cinq|dix|quinze|vingt|trente|quarante)(?: ?(h|heures?|min|minutes?))?(?: et (demie|quart))?|a (\d{1,2}) ?(?:h|heures?) ?(\d{2})?|a (minuit|midi))")
_NON_ETEINDRE = re.compile(r"(?:annule|arrete|n'eteins (?:pas|plus)|stoppe?)(?: finalement)? (?:l'extinction|l'arret|le redemarrage)(?: (?:du pc|de l'ordinateur|programmee?|prevue?))?|n'eteins (?:pas|plus) " + _PC + "|ne (?:l'|le )?(?:eteins|redemarre) (?:pas|plus) " + _PC)
_NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "dix": 10, "quinze": 15, "vingt": 20, "trente": 30, "quarante": 40}
_extinction = {"quand": 0.0}


def _arret(options):
    return subprocess.run(["shutdown"] + options, capture_output=True, timeout=15, creationflags=0x08000000).returncode


def _eteindre_plus_tard(m, demander):
    redemarrer = m[1].startswith("re")
    if m[2]:
        if m[3].startswith("une demi"):
            minutes = 30
        else:
            q = _NOMBRES.get(m[3]) or int(m[3])
            if not m[4]:
                return None
            minutes = q * 60 if m[4].startswith("h") else q
            minutes += {"demie": 30, "quart": 15}.get(m[5], 0)
    else:
        ici = time.localtime()
        cible = {"minuit": 0, "midi": 720}[m[8]] if m[8] else int(m[6]) * 60 + int(m[7] or 0)
        if cible >= 1440:
            return "Cette heure n'existe pas. Je n'ai rien programmé."
        minutes = (cible - ici.tm_hour * 60 - ici.tm_min) % 1440 or 1440
    if not 1 <= minutes <= 1440:
        return "Je peux le programmer de 1 minute à 24 heures. Je n'ai rien programmé."
    quand = time.localtime(time.time() + minutes * 60)
    heure = f"{quand.tm_hour} h {quand.tm_min:02d}"
    quoi = "redémarrer" if redemarrer else "éteindre"

    def faire():
        try:
            if _arret(["/r" if redemarrer else "/s", "/t", str(minutes * 60)]):
                return "Windows a refusé : un arrêt est peut-être déjà prévu. Dites « annule l'extinction », puis redemandez-le-moi."
        except (OSError, subprocess.SubprocessError):
            return "Je n'ai pas réussi à le programmer. Rien n'est prévu."
        _extinction["quand"] = time.time() + minutes * 60
        return (f"C'est programmé : l'ordinateur va {'redémarrer' if redemarrer else 's' + chr(39) + 'éteindre'} à {heure}. Enregistrez votre travail avant. "
                "Pour changer d'avis : « annule l'extinction ».")
    demander(faire)
    return f"Vous voulez que je programme : {quoi} l'ordinateur à {heure} ? Dites oui pour confirmer."


def _annuler_extinction():
    try:
        rate = _arret(["/a"])
    except (OSError, subprocess.SubprocessError):
        rate = 1
    _extinction["quand"] = 0.0
    return "Aucune extinction n'était prévue." if rate else "C'est annulé : l'ordinateur ne s'éteindra pas."


RADIOS = {   # les directs de Radio France se lisent dans le navigateur ; les autres : leur site
    "france inter": "https://icecast.radiofrance.fr/franceinter-midfi.mp3", "france info": "https://icecast.radiofrance.fr/franceinfo-midfi.mp3",
    "france culture": "https://icecast.radiofrance.fr/franceculture-midfi.mp3", "france musique": "https://icecast.radiofrance.fr/francemusique-midfi.mp3",
    "fip": "https://icecast.radiofrance.fr/fip-midfi.mp3", "nrj": "https://www.nrj.fr", "rtl": "https://www.rtl.fr", "rtl2": "https://www.rtl2.fr",
    "fun radio": "https://www.funradio.fr", "europe 1": "https://www.europe1.fr", "europe 2": "https://www.europe2.fr", "skyrock": "https://skyrock.fm",
    "nostalgie": "https://www.nostalgie.fr", "cherie fm": "https://www.cheriefm.fr", "rire et chansons": "https://www.rireetchansons.fr",
    "rfm": "https://www.rfm.fr", "rmc": "https://rmc.bfmtv.com", "radio classique": "https://www.radioclassique.fr", "sud radio": "https://www.sudradio.fr"}
_RADIO = re.compile(r"(?:mets|lance|ouvre|ecoute|joue|allume)(?:-moi)? (?:la radio |radio )?(" + "|".join(sorted(RADIOS, key=len, reverse=True)) + r"|franceinfo|rtl 2|europe1|europe2)(?: (?:en direct|a la radio))?")


def _radio(nom):
    n = {"franceinfo": "france info", "rtl 2": "rtl2", "europe1": "europe 1", "europe2": "europe 2"}.get(plat(nom).strip(), plat(nom).strip())
    adresse = RADIOS.get(n)
    if not adresse:
        return None
    import jarvis_web
    jarvis_web.ouvrir_devant(adresse)
    beau = {"nrj": "NRJ", "rtl": "RTL", "rtl2": "RTL2", "fip": "FIP", "rmc": "RMC", "rfm": "RFM", "cherie fm": "Chérie FM"}.get(n, n.title().replace(" Et ", " et "))
    return f"J'ouvre {beau} en direct dans le navigateur." if "radiofrance" in adresse else f"J'ouvre le site de {beau} : le direct se lance avec le bouton Écouter."


_NOMS_DOSSIERS = {"bureau": "Desktop", "telechargements": "Downloads", "documents": "Documents", "images": "Pictures", "photos": "Pictures", "videos": "Videos", "musique": "Music"}


def _combien_de_fichiers(m):
    quoi = m[1] or m[2]
    dossier = os.path.join(os.path.expanduser("~"), _NOMS_DOSSIERS[quoi])
    if quoi == "bureau":
        import jarvis_commandes
        dossier = jarvis_commandes._dossier_bureau()
    try:
        noms = [e for e in os.scandir(dossier) if not e.name.startswith(".") and e.name.lower() != "desktop.ini"]
    except OSError:
        return "Je n'arrive pas à lire ce dossier."
    f = sum(e.is_file() for e in noms)
    d = len(noms) - f
    ou = {"bureau": "sur le Bureau", "telechargements": "dans vos téléchargements"}.get(quoi, f"dans le dossier {quoi.capitalize()}")
    return f"Il y a {f} fichier{'s' if f != 1 else ''}" + (f" et {d} dossier{'s' if d != 1 else ''}" if d else "") + f" {ou}."


_COMBIEN = re.compile(r"(?:combien (?:j'ai |il y a |ai-je |y a-t-il )?de fichiers|j'ai combien de fichiers)(?: (?:j'ai|ai-je|il y a))? (?:(?:sur|dans) (?:le |mon |mes |les |le dossier |mon dossier )?)(bureau|telechargements|documents|images|photos|videos|musique)|combien (?:j'ai|ai-je) de (telechargements)")
_PLUS_FENETRE = re.compile(r"(?:reviens|retourne|remets-toi|va|bascule|passe) (?:sur|a) (?:la fenetre (?:de |d')?)?(.{2,40})")


def _fenetre_de(nom):
    """Le titre de la fenêtre ouverte de ce logiciel, ou None."""
    try:
        import jarvis_fenetres
        import jarvis_noms_logiciels as noms
        for hwnd, titre, programme in jarvis_fenetres.fenetres():
            prog = re.sub(r"(?i)\.exe$", "", programme or "")
            if noms.convient(nom, prog) or noms.convient(nom, titre.rsplit(" - ", 1)[-1]):
                return hwnd
    except Exception as erreur:
        print("Langage courant (fenêtre) :", type(erreur).__name__)
    return None


def _pas_de_son():
    """« Je n'ai plus de son » : ce que Windows dit vraiment, puis une seule chose à faire."""
    try:
        import jarvis_commandes
        v = jarvis_commandes._volume()
        niveau, coupe = round(v.GetMasterVolumeLevelScalar() * 100), bool(v.GetMute())
    except Exception:
        return "Je n'arrive pas à lire le son de Windows. Vérifiez que le casque ou les enceintes sont branchés et allumés."
    if coupe:
        return "Le son de Windows est coupé. Dites « remets le son »."
    if niveau is not None and niveau < 10:
        return f"Le volume est à {niveau} pour cent. Dites « mets le volume à 40 »."
    return (f"Le son de Windows est allumé{f', à {niveau} pour cent' if niveau is not None else ''}. Il sort peut-être ailleurs : dites « passe le son sur mon casque », "
            "ou vérifiez que les enceintes sont allumées et branchées.")


def _aide():
    import jarvis_demandes
    if jarvis_demandes._ouvrir_reglages("Aide"):
        return "Je t'ouvre la page avec toutes mes fonctionnalités." if not _vous() else "Je vous ouvre la page avec toutes mes fonctionnalités."
    return None


_AIDE = re.compile(r"(?:ouvre|montre|affiche)(?:-moi)? (?:l'|ton |la page d'|ta page d')aide|aide|(?:montre-moi |dis-moi )?(?:tout )?(?:ce que|qu'est-ce que|c'est quoi ce que|que) (?:tu (?:sais|peux)|sais-tu|peux-tu) faire(?: pour moi)?|(?:c'est quoi|quelles sont|montre-moi|montre) tes fonction(?:s|nalites)|a quoi tu sers")
_BIPS = re.compile(r"(desactive|coupe|enleve|arrete|supprime|active|reactive|remets) (?:les |tes |le )?(?:petits )?bips?(?: de (?:reveil|jarvis))?|(?:ces|les|tes) bips (m'enervent|m'agacent)")


def _bips(m):
    import jarvis_reglages_ui as ui
    couper = bool(m[2]) or m[1] in ("desactive", "coupe", "enleve", "arrete", "supprime")
    if couper:
        ui.regler("volume_bip", 0.0, annulable=True)
        return ("Les bips sont coupés. Pour les remettre : « réactive les bips »." if not _vous()
                else "Les bips sont coupés. Pour les remettre, dites « réactive les bips ».")
    ui.regler("volume_bip", float(ui.DEFAUTS.get("volume_bip") or 0.4), annulable=True)
    return "Les bips sont de nouveau là."


_CHAQUE = {"lundi": "tous les lundis", "mardi": "tous les mardis", "mercredi": "tous les mercredis", "jeudi": "tous les jeudis", "vendredi": "tous les vendredis",
           "samedi": "tous les samedis", "dimanche": "tous les dimanches"}
_PAS_UNE_COURSE = re.compile(r"\b(?:son|temps|place|batterie|bruit|internet|wifi|courant|argent|patience|musique|image|couleurs?|voix|nouvelles?|messages?|reseau|connexion|idees?|force|forces|essence)\b")


def _demande(modele, m, texte, sans_ia):
    """Les cas où il faut regarder les mots avant de redire la demande."""
    g = [texte[m.start(i):m.end(i)].strip() for i in range(1, m.re.groups + 1) if m.start(i) >= 0]
    if modele == "RAPPEL_CHAQUE":
        jour = _CHAQUE[plat(g[0])]
        return ("phrase", f"rappelle-moi {jour} à {g[1]} de {g[2]}" if len(g) == 3 else f"rappelle-moi {jour} de {g[1]}")
    if modele == "PLUS_DE":
        if _PAS_UNE_COURSE.search(plat(g[0])) or len(g[0].split()) > 4:
            return ("dire", _pas_de_son()) if re.fullmatch(r"son", plat(g[0])) else None
        return ("phrase", f"ajoute {_article(g[0])} à la liste de courses")
    if modele == "ACHETER":
        quoi = f"{g[0]} {g[1]}".replace("' ", "'")
        if _PAS_UNE_COURSE.search(plat(quoi)) or len(quoi.split()) > 7 or re.search(r"\b(?:sur|pour|que|qui|billets?|places?)\b", plat(quoi)):
            return None
        return ("phrase", f"ajoute {quoi} à la liste de courses")
    if modele == "RAYER":
        import jarvis_pratique
        try:
            liste = [plat(jarvis_pratique._sans_article(x)) for x in jarvis_pratique._lire_listes().get("courses", [])]
        except Exception:
            return None
        return ("phrase", f"enlève {g[0]} de la liste de courses") if plat(g[0]) in liste else None
    if modele == "ONGLETS_COTE":
        cote = plat(g[0])
        if cote == "droite":
            return ("dire", "Les navigateurs n'ont pas de raccourci pour ça. Fais un clic droit sur l'onglet que tu gardes, puis « Fermer les onglets à droite »." if not _vous()
                    else "Les navigateurs n'ont pas de raccourci pour ça. Faites un clic droit sur l'onglet que vous gardez, puis « Fermer les onglets à droite ».")
        return ("dire", "Je ne sais pas le faire d'un coup. Je peux fermer l'onglet affiché : dis « ferme l'onglet »." if not _vous()
                else "Je ne sais pas le faire d'un coup. Je peux fermer l'onglet affiché : dites « ferme l'onglet ».")
    if modele in ("MULTIPLE", "MULTIPLES"):
        base = _entier(g[-1])
        if not base:
            return None
        if modele == "MULTIPLES":
            return ("dire", f"Les dix premiers multiples de {base} : " + ", ".join(str(base * i) for i in range(1, 11)) + ".")
        rang = _entier(g[0])
        if not rang:
            return None
        return ("dire", f"{rang} fois {base}, ça fait {rang * base}.")
    if modele == "TRADUIRE_COPIE":
        return ("traduire", g[0])
    if modele == "PROGRAMME_TELE":
        return ("tele", "")
    return None


_ENTIERS = {n: i for i, n in enumerate("un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept dix-huit dix-neuf vingt".split(), 1)}
_ENTIERS.update({"premier": 1, "second": 2, "cinqu": 5, "neuv": 9, "quatr": 4, "onz": 11, "douz": 12, "treiz": 13, "quatorz": 14, "quinz": 15, "seiz": 16, "trente": 30,
                 "quarante": 40, "cinquante": 50, "cent": 100})


def _entier(mot):
    """« septième », « 7e », « sept » ou « 7 » : 7. Un mot inconnu : None (on ne devine pas)."""
    m = plat(mot).strip()
    if m not in _ENTIERS:
        m = re.sub(r"(?:ieme|eme|(?<=\d)(?:er|e))$", "", m)
    if m.isdigit():
        return int(m)
    return _ENTIERS.get(m) or _ENTIERS.get(m + "e")


def _article(nom):
    n = plat(nom)
    if re.match(r"(?:œ|[aeiouy]|h(?!aricot))", n):
        return "des " + nom if n.endswith("s") else "de l'" + nom
    return ("des " if n.endswith(("s", "x")) else "du ") + nom


# ---------- L'entrée ----------

def traiter(texte, profil=None, demander=None, enfant=False, invite=False, sans_ia=True):
    """("phrase", nouvelle demande) | ("dire", réponse) | None. Appelée une fois par demande, avant les commandes."""
    t = propre(texte)
    p = plat(t)
    maintenant = time.monotonic()
    with _verrou:
        try:
            r = _chercher(t, p, maintenant, profil, demander, enfant, invite, sans_ia) if t else None
        finally:
            retenu = r[1] if t and r and r[0] == "phrase" and not re.match(r"(?i)et\b", t) else t
            _avant.update(phrase=retenu, quand=maintenant, profil=profil)
    if r and r[0] == "phrase" and plat(r[1]) == p:
        return None                                    # déjà dans les mots connus
    return r


def _chercher(t, p, maintenant, profil, demander, enfant, invite, sans_ia):
    r = _suite(t, p, maintenant, profil)
    if r:
        if r[0] == "radio":
            dit = _radio(r[1])
            return ("dire", dit) if dit else None
        return r
    if _AIDE.fullmatch(p):
        dit = _aide()
        return ("dire", dit) if dit else None
    m = _BIPS.fullmatch(p)
    if m and not invite and not enfant:
        return ("dire", _bips(m))
    m = _NON_ETEINDRE.fullmatch(p)
    if m and (_extinction["quand"] or re.match(r"(?:annule|arrete|stoppe?)\b", p)):      # « n'éteins pas le pc » sans rien de prévu : comme avant
        return ("dire", _annuler_extinction())
    m = _ETEINDRE.fullmatch(p)
    if m and demander and not invite:
        dit = _eteindre_plus_tard(m, demander)
        return ("dire", dit) if dit else None
    m = _RADIO.fullmatch(p)
    if m:
        dit = _radio(m[1])
        return ("dire", dit) if dit else None
    if re.fullmatch(r"(?:mets|allume|lance|ouvre|ecoute)(?:-moi)? la radio", p):
        return ("dire", "Quelle radio ? Par exemple France Inter, France Info, FIP, NRJ ou RTL.")
    m = _COMBIEN.fullmatch(p)
    if m and not invite:
        return ("dire", _combien_de_fichiers(m))
    if re.fullmatch(r"(?:je n'ai|j'ai|y a|il n'y a|on n'a) (?:plus|pas|aucun) (?:de |d'|le )?son(?: qui sort)?|(?:le |mon )son (?:ne )?marche (?:pas|plus)|on n'entend plus rien", p):
        return ("dire", _pas_de_son())
    for motif, cible, phrase in WINDOWS:
        if motif.fullmatch(p):
            if (invite or enfant) and "registre" in p:
                return None
            if re.fullmatch(r"[a-z-]+:", cible):
                import jarvis_langage
                if not jarvis_langage.existe(cible):
                    return ("dire", phrase.replace("J'ouvre ", "Je ne trouve pas ").rstrip(".") + " sur ce PC : cette application n'est pas installée.")
            _ouvrir(cible)
            return ("dire", phrase)
    m = _PROCHE.fullmatch(p)
    if m:
        quoi = next(t[m.start(i):m.end(i)] for i in (1, 2) if m.start(i) >= 0).strip()
        return ("carte", "https://www.google.com/maps/search/" + _q(quoi + " près de moi"), f"Je cherche {quoi} autour de vous sur Google Maps.")
    m = _ITINERAIRE.fullmatch(p)
    if m:
        ou = next(t[m.start(i):m.end(i)] for i in range(1, 5) if m.start(i) >= 0).strip()
        if not re.search(r"\b(?:minuteur|retraite|lune|mars|lit|toilettes|coucher|dormir)\b", plat(ou)):
            return ("carte", "https://www.google.com/maps/dir/?api=1&destination=" + _q(ou), f"J'ouvre l'itinéraire vers {ou} sur Google Maps : la durée s'affiche dessus.")
    for motif, tu, vous in DIRE:
        if motif.fullmatch(p):
            return ("dire", (vous if _vous() else tu).replace("{nom}", _nom()))
    for motif, modele in REDIRE:
        m = motif.fullmatch(p)
        if m:
            if modele.isupper():
                r = _demande(modele, m, t, sans_ia)
                if r and r[0] == "tele":
                    return ("carte", "https://www.programme-tv.net", "J'ouvre le programme de la télé.")
                if r:
                    return r
                continue
            if modele == "reproche":
                return ("dire", "Désolé. Dites-moi ce que vous attendiez, ou « signaler un problème » : mon créateur le lira." if _vous()
                        else "Désolé. Dis-moi ce que tu attendais, ou « signaler un problème » : mon créateur le lira.")
            r = _remplir(modele, m, t)
            if r:
                return ("phrase", r)
    m = _PLUS_FENETRE.fullmatch(p)
    if m and re.match(r"(?:reviens|retourne|bascule)", p):
        nom = t[m.start(1):m.end(1)].strip()
        if not re.search(r"\b(?:page|onglet|site|bureau|profil|accueil|ca|cela|youtube|google|chaine)\b|^(?:ma|ta|la|le|l')\b", plat(nom)):
            return ("phrase", f"mets {nom} devant") if _fenetre_de(nom) else ("dire", f"Je ne vois pas {nom} ouvert.")
    return None


def _q(t):
    import urllib.parse
    return urllib.parse.quote(t)


_FERME = re.compile(r"(?:ferme|quitte|fermer)(?:-moi)? (?:le |la |les |l'|mon |ma |mes )?(?:application |logiciel |programme |fenetre (?:de |d')?)?(.{2,40})")


def recours(texte):
    """Rien n'a répondu : au moins dire ce qui est vrai, au lieu de demander une IA."""
    t = propre(texte)
    p = plat(t)
    m = _FERME.fullmatch(p)
    if m and not re.search(r"\b(?:porte|volet|yeux|onglet|parenthese|gueule|bouche|rideaux?|fichier|document|dossier)\b", m[1]):
        nom = t[m.start(1):m.end(1)].strip()
        return f"Je ne vois pas {nom} ouvert. Je n'ai rien fermé."
    return None
