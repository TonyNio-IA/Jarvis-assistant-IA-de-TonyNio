# -*- coding: utf-8 -*-
"""Jarvis 2.14 (16/12/2026) : la NATURE de la phrase, avant toute commande.

Jusqu'en 2.13, chaque module cherchait seulement son verbe : « N'éteins pas la télé » éteignait la télé,
« Sais-tu ouvrir Chrome ? » ouvrait Chrome, « Pourquoi as-tu éteint l'ordinateur ? » demandait de l'éteindre.
Ce module est appelé une fois, au tout début (jarvis_commandes.commande_instantanee), et reconnaît :

  - une NÉGATION : « n'éteins pas la télé », « éteins pas la télé » (à l'oral, sans « ne »), « ne l'éteins surtout
    pas », « ne pas couper le son », « je ne veux pas que tu éteignes la télé », « évite d'ouvrir Chrome » :
    rien n'est fait ; « … mais baisse le son » : seule la partie après « mais » est faite.
    « N'allume jamais la télé » : rien n'est fait, et la phrase est donnée aux règles permanentes (jarvis_regles) ;
  - un ABANDON : « non, laisse tomber », « pas la peine », « tant pis » : rien n'est fait ;
  - une question de CAPACITÉ (« sais-tu éteindre la télé ? ») : Jarvis explique sans rien faire, dit si l'appareil
    est prêt, et propose de le faire après un « oui » (les confirmations habituelles restent) ;
  - une question sur le PASSÉ (« pourquoi as-tu éteint la télé ? ») : rien n'est fait ; la réponse vient de
    l'historique des actions et distingue une action réussie, échouée, non vérifiable ou seulement proposée.

annule(texte) : vrai pour une phrase qui refuse une confirmation en attente (« n'éteins pas l'ordinateur »,
« finalement non », « laisse tomber ») : la confirmation est alors annulée, rien n'est fait.

« Peux-tu éteindre la télé ? » est une demande polie : elle n'est pas touchée ici et reste faite.
Les réponses sont écrites en « tu » : jarvis_caractere les passe au « vous » si Jarvis vouvoie."""
import re
import time
import unicodedata

_DEBUT = (r"^\W*(?:(?:jarvis|surtout|non|attends?|attention|stop|h[ée]|eh|euh|alors|bon|et|ah|oh|"
          r"s'il te pla[iî]t|s'il vous pla[iî]t|par contre)\b[\s,!.]*)*")

# verbes d'action à l'impératif (tu / vous) et à l'infinitif ; seulement des ordres que Jarvis peut exécuter
_RACINES = (r"agrandi(?:s|r|ssez)|r[ée]dui(?:s|re|sez)|minimis(?:e|ez|er)|maximis(?:e|ez|er)|"
            r"[ée]tei(?:ns|gnez|ndre)|allum(?:e|ez|er)|r?ouvr(?:e|ez|ir)|ferm(?:e|ez|er)|lanc(?:e|ez|er)|"
            r"relanc(?:e|ez|er)|mont(?:e|ez|er)|baiss(?:e|ez|er)|coup(?:e|ez|er)|(?:re)?met(?:s|tez|tre)|"
            r"red[ée]marr(?:e|ez|er)|d[ée]marr(?:e|ez|er)|verrouill(?:e|ez|er)|vid(?:e|ez|er)|"
            r"supprim(?:e|ez|er)|effac(?:e|ez|er)|envoi(?:e|ez)|envoyer|imprim(?:e|ez|er)|arr[êe]t(?:e|ez|er)|"
            r"jou(?:e|ez|er)|chang(?:e|ez|er)|r[èée]gl(?:e|ez|er)|augment(?:e|ez|er)|diminu(?:e|ez|er)|"
            r"activ(?:e|ez|er)|d[ée]sactiv(?:e|ez|er)|d[ée]connect(?:e|ez|er)|connect(?:e|ez|er)|"
            r"enregistr(?:e|ez|er)|t[ée]l[ée]charg(?:e|ez|er)|install(?:e|ez|er)|"
            r"d[ée]sinstall(?:e|ez|er)|d[ée]plac(?:e|ez|er)|copi(?:e|ez|er)|renomm(?:e|ez|er)|"
            r"quitt(?:e|ez|er)|rallum(?:e|ez|er)|pass(?:e|ez|er)|[ée]cri(?:s|vez|re)|r[ée]pond(?:s|ez|re)|"
            r"publi(?:e|ez|er)|partag(?:e|ez|er)|programm(?:e|ez|er)|cherch(?:e|ez|er)|"
            r"rajout(?:e|ez|er)|ajout(?:e|ez|er)|retir(?:e|ez|er)|mut(?:e|ez|er)|touch(?:e|ez|er)")
# pas « appeler / prévenir / rappeler / réveiller » : « ne m'appelle plus monsieur », « ne me préviens plus pour le
# disque » sont des réglages (jarvis_titre, alertes), pas des ordres à ne pas exécuter
_PRONOM = r"(?:(?:me |m'|le |la |les |l'|lui |leur |nous |vous |y |en )\s*)*"   # pas « te / t' » : « ne t'arrête pas »
_APRES = r"(?:-(?:le|la|les|lui|leur|moi|y|en))?(?:\s+(?:le|la|les|l'|lui|leur|y|en|moi))?"   # « éteins-la pas »
_ADVERBE = r"(?:\s+(?:surtout|donc|encore|vraiment|tout de suite|maintenant))?"
_NEGATION = re.compile(_DEBUT + r"(?:ne |n')\s*" + _PRONOM + r"(?:" + _RACINES + r")\b[\w-]*" + _ADVERBE
                       + r"\s+pas\b(?P<reste>.*)$")
_NEGATION_ORALE = re.compile(_DEBUT + r"(?:" + _RACINES + r")\b" + _APRES + _ADVERBE
                             + r"\s+pas\b(?!\s+mal\b)(?P<reste>.*)$")                      # « éteins pas la télé »
_NEGATION_INF = re.compile(_DEBUT + r"(?:ne pas|surtout pas)\s+" + _PRONOM + r"(?:" + _RACINES + r")\b(?P<reste>.*)$")
_NEGATION_JAMAIS = re.compile(_DEBUT + r"(?:ne |n')\s*" + _PRONOM + r"(?:" + _RACINES + r")\b[\w-]*" + _ADVERBE
                              + r"\s+(?:plus jamais|jamais|plus)\b")
# subjonctif des mêmes verbes (« que tu éteignes », « que vous ouvriez ») : seulement des ordres, pas la conversation
_SUBJ = (r"(?:[ée]teign|allum|r?ouvr|ferm|r?elanc|lanc|mont|baiss|coup|mett|red[ée]marr|d[ée]marr|verrouill|vid|"
         r"supprim|effac|envoi|imprim|arr[êe]t|jou|chang|r[èée]gl|augment|diminu|activ|d[ée]sactiv|connect|"
         r"d[ée]connect|enregistr|t[ée]l[ée]charg|install|d[ée]sinstall|d[ée]plac|copi|renomm|quitt|"
         r"rallum|[ée]criv|r[ée]pond|publi|partag|touch|mut)(?:es|iez|e)\b")
_VEUT_PAS = (r"(?:je |j')(?:ne )?(?:veux|voudrais|souhaite|pr[ée]f[èe]re|pr[ée]f[ée]rerais) (?:(?:surtout|vraiment|absolument) )?(?:pas|plus|jamais)"
             r"|(?:je |j')(?:n')?ai pas envie")
_VOLONTE = re.compile(_DEBUT + r"(?:(?:" + _VEUT_PAS + r") que (?:tu|vous|jarvis) (?:ne )?" + _PRONOM + _SUBJ
                      + r"|(?:" + _VEUT_PAS + r") (?:qu'on |d[e'] ?)?" + _PRONOM + r"(?:" + _RACINES + r")\b"
                      r"|il (?:ne )?faut (?:pas|surtout pas|plus) (?:que (?:tu|vous) " + _PRONOM + _SUBJ + r"|"
                      + _PRONOM + r"(?:" + _RACINES + r")\b)"
                      r"|[ée]vite[sz]? (?:d[e'] ?)" + _PRONOM + r"(?:" + _RACINES + r")\b"
                      r"|(?:il n'y a |y a )?pas besoin (?:d[e'] ?" + _PRONOM + r"(?:" + _RACINES + r")\b|que (?:tu|vous) "
                      + _PRONOM + _SUBJ + r"))")
_ABANDON = re.compile(_DEBUT + r"(?:finalement|en fait|ok|okay|d'accord|non)?[\s,]*"
                      r"(?:laisse[sz]? tomber|laisse[sz]?|laisse[sz]? b[ée]ton|pas la peine|ce n'est pas la peine|"
                      r"c'est pas la peine|tant pis|non merci|rien|non rien|oublie[sz]?(?: [çc]a)?|"
                      r"je n'ai rien dit|j'ai rien dit|c'est bon|pas maintenant|plus tard|ne fais rien|fais rien)"
                      r"(?:[\s,]+(?:merci|jarvis|finalement))*$")
_NON_TARDIF = re.compile(r"^\W*(?:(?:finalement|en fait|bon|ah|euh|oh|hmm|alors|plut[ôo]t|attends?)[\s,!.]*)+"
                         r"(?:non|pas maintenant|plus tard|non merci|annule|j'annule|laisse|on oublie)\b")
_MAIS = re.compile(r"(?:,\s*|\s+)(?:mais|plut[ôo]t|par contre)\s+(?P<suite>.+)$")

_CAPACITE = re.compile(_DEBUT + r"(?:est-ce que tu sais|est-ce que vous savez|tu sais|vous savez|sais-tu|sais tu|"
                       r"savez-vous|savez vous|tu saurais|saurais-tu|sauriez-vous|vous sauriez|"
                       r"est-ce que tu es capable d[e']|tu es capable d[e']|es-tu capable d[e']|"
                       r"[êe]tes-vous capable d[e']|vous [êe]tes capable d[e'])\s*"
                       r"(?P<action>(?:" + _PRONOM + r")(?:" + _RACINES + r")\b.*)$")

_POURQUOI = re.compile(_DEBUT + r"(?:pourquoi|pour quelle raison)\s+(?:est-ce que\s+)?"
                       r"(?:(?:m'|l'|me |le |la |les |lui )?(?:as-tu|as tu|avez-vous|avez vous)"
                       r"|(?:tu|vous) (?:m'|l'|me |le |la |les |lui |leur |nous )?(?:as|avez)|t'as|tu m'as|tu l'as)\s+"
                       r"(?:" + _PRONOM + r")?(?P<verbe>[\wàâçéèêëîïôûùüÿœ]+)(?P<objet>.*)$")


def _appareil(nom_module, test):
    """Vrai/Faux selon l'état réel de l'appareil, None si on ne peut pas le savoir."""
    try:
        return bool(test(__import__(nom_module)))
    except Exception:
        return None


# ce que Jarvis sait faire en local, par famille : (motif sur l'action, test « prêt ? », explication si pas prêt)
_FAMILLES = (
    (r"\bapple tv\b", lambda: _appareil("jarvis_appletv", lambda m: m.associe()),
     "l'Apple TV n'est pas encore associée à Jarvis : dis-moi « associe l'Apple TV »"),
    (r"\bt[ée]l[ée]\w*\b", lambda: _appareil("jarvis_tele", lambda m: m.associe()),
     "la télé n'est pas encore associée à Jarvis : dis-moi « associe la télé »"),
    (r"\b(?:ps5|playstation)\b", lambda: _appareil("jarvis_ps5", lambda m: m.pilotage_disponible()),
     "la PS5 ne peut pas encore être pilotée depuis ce PC"),
    (r"\b(?:son|volume)\b", None, ""),
    (r"\b(?:ordinateur|ordi|pc|[ée]cran|veille)\b", None, ""),
    (r"\bcorbeille\b", None, ""),
    (r"\b(?:chrome|firefox|edge|navigateur|applications?|applis?|programmes?|logiciels?|jeux?)\b", None, ""),
    (r"\b(?:dossiers?|documents|t[ée]l[ée]chargements|bureau)\b", None, ""),
    (r"\b(?:mails?|e-mails?|courriels?)\b", None, ""),
    (r"\b(?:minuteurs?|rappels?|alarmes?|r[ée]veil)\b", None, ""),
    (r"\b(?:musique|chansons?|playlist|youtube|vid[ée]os?)\b", None, ""),
    (r"\bimprim\w*\b", None, ""),
    (r"\b(?:wi-?fi|bluetooth|mode avion)\b", None, ""),
)


def _sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _propre(texte, minuscules=True):
    t = (texte or "").replace("’", "'").replace("‘", "'").strip()
    t = re.sub(r"\s+", " ", t).strip(" .!?…")
    return t.lower() if minuscules else t


def _est_negation(t):
    return bool(_NEGATION.match(t) or _NEGATION_ORALE.match(t) or _NEGATION_INF.match(t) or _NEGATION_JAMAIS.match(t)
                or _VOLONTE.match(t))


def annule(texte):
    """Vrai si la phrase refuse ce qui attend un « oui » (négation, abandon, « finalement non »)."""
    t = _propre(texte)
    return bool(t) and annule_simple(t)      # « non », « plus tard »… restent la réponse habituelle (voir annule_simple)


# déjà compris par jarvis_commandes._commande_alimentation quand un « oui » est attendu : on n'y touche pas
_DEJA_GERE = re.compile(r"\W*(?:non|annule|laisse|surtout pas|pas maintenant|plus tard)\b")
_ABANDON_ATTENTE = re.compile(_DEBUT + r"(?:finalement|en fait|ok|okay|d'accord)?[\s,]*"
                              r"(?:laisse[sz]? tomber|pas la peine|ce n'est pas la peine|c'est pas la peine|tant pis|"
                              r"je n'ai rien dit|j'ai rien dit|ne fais rien|fais rien)(?:[\s,]+(?:merci|jarvis))*$")


# ---------- Les six natures d'une phrase négative (16/12/2026, après la suite complète) ----------
# 1. INTERDICTION immédiate : « n'éteins pas la télé », « ne me coupe pas le son », « ne redémarre pas mon ordinateur
#    maintenant » -> rien n'est fait, ici ;
# 2. RÉGLAGE permanent : « ne m'appelle plus monsieur », « ne lance plus Discord au démarrage », « ne lance jamais
#    Fortnite » -> laissé à son module (titre, démarrage, règles du foyer) ;
# 3. RÈGLE conditionnelle : « n'envoie jamais de message sans me demander », « ne mets pas de musique le soir »
#    -> laissée aux règles du foyer ;
# 4. RÉPONSE à une question : « rien », « c'est bon », « plus tard », « ne change pas », « ne mets pas le mode jeu »
#    -> laissée au module qui a posé la question ;
# 5. ANNULATION d'une commande qui attend un « oui » : voir annule() ;
# 6. CONVERSATION, sans action : « ne t'inquiète pas », « je n'ai pas éteint la télé » -> pas touchée.
INTERDICTION, REGLAGE, REGLE, REPONSE, ANNULATION, CONVERSATION = (
    "interdiction", "réglage", "règle", "réponse", "annulation", "conversation")

_CIBLE = re.compile(r"\b(?:t[ée]l[ée]\w*|apple tv|ps5|playstation|ordinateur|ordi|pc|[ée]cran|son|volume|corbeille|"
                    r"chrome|firefox|edge|navigateur|dossiers?|documents?|fichiers?|mails?|e-mails?|courriels?|"
                    r"messages?|minuteurs?|alarmes?|musique|chansons?|playlist|youtube|vid[ée]os?|imprim\w*|"
                    r"luminosit[ée]|fen[êe]tres?|wi-?fi|bluetooth|mode (?:avion|enfant|invit[ée]|nuit|sombre)|veille|lumi[èe]res?)\b")
_OUVRIR = re.compile(r"\b(?:r?ouvr\w*|ferm\w*|lanc\w*|relanc\w*|quitt\w*)\b")     # ouvrir / fermer : toute application
_CONDITION = re.compile(r"\b(?:quand|lorsque|si|s'il|s'ils|le matin|le soir|la nuit|le week-end|[àa] chaque|chaque fois|"
                        r"sans me demander|sans mon accord|avant de|apr[èe]s|pendant que|tant que)\b")
_PARAMETRE = re.compile(r"\b(?:au d[ée]marrage|automatiquement|monsieur|madame|chef|comme [çc]a|titre|"
                        r"appel\w*|pr[ée]vien\w*|rappel\w*|r[ée]veill\w*)\b")
_NEGATION_REGLAGE = re.compile(_DEBUT + r"(?:ne |n')\s*" + _PRONOM + r"(?:appel\w*|pr[ée]vien\w*|rappel\w*|r[ée]veill\w*|"
                               r"tutoie\w*|vouvoie\w*)\s+(?:pas|plus|jamais)\b")   # « ne m'appelle plus monsieur »
_REPONSE_COURTE = re.compile(r"^\W*(?:(?:non|ok|okay|bon|attends?|merci|finalement)[\s,!.]*)*(?:non merci|merci|rien|non rien|"
                             r"c'est bon(?: merci)?|plus tard|pas maintenant|oublie(?: [çc]a)?|laisse(?: tomber)?|"
                             r"ne change pas|change pas|ne mets pas|ne fais pas|ne touche pas|non)[\s,!.]*$")
_REPONSE_QUESTION = re.compile(r"\b(?:mode jeu)\b")       # « ne mets pas le mode jeu » : la question du mode jeu


def _objet(t):
    """La négation vise-t-elle quelque chose sur quoi agir ? (appareil, application, ou « le / la / les »)"""
    pronom = re.search(r"(?:^|\W)(?:ne |n')\s*(?:(?:me |m')\s*)?(?:le |la |les |l')|-(?:le|la|les)\s+pas\b"
                       r"|\s(?:le|la|les)\s+pas\b", t)
    return bool(_CIBLE.search(t) or pronom or (_OUVRIR.search(t) and re.search(r"\b(?:pas|jamais|plus)\s+\S", t)))


_PREDICATS_AVIS = frozenset(("avis", "opinion", "sentiment", "penses", "pensez"))


# Qui accomplit l'action ? Examiner le début de l'énoncé avant de chercher
# une commande au milieu de ce que la personne raconte.
# La négation porte sur le verbe de parole, même si la transcription
# confond « ne t'ai » et « n'étais ». Ne jamais exécuter son complément.
_CONTESTE = re.compile(_DEBUT +
    r"(?:(?:je (?:ne )?(?:t'|vous )?|je n'|j'(?:t'|vous )?)(?:ai|avais|[ée]tais)"
    r"|(?:nous (?:ne )?(?:vous |t')?|nous n')(?:avons|avions)) "
    r"(?:(?:absolument|vraiment|pourtant|certainement) )?(?:pas|jamais|rien) "
    r"(?:(?:du tout|express[ée]ment) )?(?:dit|demand[ée]|ordonn[ée])\b")
_RAPPORTE = re.compile(_DEBUT + r"(?:(?:il|elle|on|tu|vous|ils|elles|nous|je|(?:mon|ma|le|la) [\w-]+) "
                       r"(?:(?:m'|t'|l'|nous |vous |lui )?(?:a|as|ai|ont|avons|avez) (?:dit|demand[ée]|[ée]crit)|"
                       r"(?:vient|viens|viennent) de (?:dire|demander))|j'ai (?:dit|entendu|lu))\b")
_ACTION_DANS_ENONCE = re.compile(r"\b(?:" + _RACINES + r")\b")
_PERSONNE = re.compile(_DEBUT + r"(?:je (?:vais |suis en train de )?|j'(?:ai d[ée]cid[ée] d')?)(?:" + _RACINES + r")\b")
_JE_CHERCHE = re.compile(_DEBUT + r"(?:je|j')\s*(?:cherche|recherche)\b(?!\s+(?:pas|plus|jamais)\b)")
_PANNE = re.compile(_DEBUT + r"(?:[\w'-]+ ){1,6}ne s(?:e |')(?:" + _RACINES + r") (?:plus|pas|jamais)\b")
_COMMENTAIRE = re.compile(_DEBUT + r"(?:ouvrir|fermer|lancer|installer|d[ée]marrer) [^,;!?]+? "
                          r"(?:est|semble|reste) (?:parfois |trop |tr[èe]s |vraiment )?"
                          r"(?:lent|long|compliqu[ée]|impossible|difficile|facile|rapide)\b")


_HYPOTHESE = re.compile(_DEBUT + r"(?:si |dans le cas o[uù] )(?:j'|je |on |tu |il |elle |nous |vous )"
                         r"(?:ne |n')?(?:" + _RACINES + r")s?\b")
_REFUS_COLLECTIF = re.compile(_DEBUT + r"(?:on |nous |tu |vous )(?:ne |n')(?:" + _RACINES + r") (?:pas|plus|jamais)\b")


# La portée d'une condition ou d'un délai appartient à la demande entière.
# L'établir avant la séparation en sous-commandes, sans analyser le contenu
# d'une note, d'une recherche, d'un message, d'un rappel ou d'un titre cité.
_CADRE_ORDRE = re.compile(_DEBUT + r"(?:(?:peux-tu|pouvez-vous|pourrais-tu|pourriez-vous|tu peux|vous pouvez|"
                          r"j'aimerais|je voudrais|je veux|est-ce que tu peux|est-ce que vous pouvez)\s+)?"
                          r"(?P<verbe>" + _RACINES + r")\b")
_DELAI_ORDRE = (r"(?:dans|d'ici)\s+(?:(?:\d+|[\w-]+(?: [\w-]+){0,4})\s*(?:secondes?|minutes?|heures?|min|h)|"
                r"(?:un )?quart d'heure|(?:une )?demi[- ]heure)\b|"
                r"(?:demain|apr[eè]s-demain|ce soir|cette nuit|cet apr[eè]s-midi|plus tard|tout [àa] l'heure)(?: matin| midi| soir| apr[eè]s[- ]midi)?\b|"
                r"(?:[àa]|vers|d[eè]s|[àa] partir de) (?:(?:[01]?\d|2[0-3])(?:\s*h(?:eures?)?(?:\s*[0-5]?\d)?|:[0-5]\d)|"
                r"(?:une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|quatorze|quinze|seize|dix-sept|dix-huit|dix-neuf|"
                r"vingt(?:[- ](?:et[- ]une|deux|trois))?) heures?|midi|minuit)(?: du (?:matin|soir)| de l'apr[eè]s-midi)?\b|"
                r"(?:(?:tous les|chaque|le|ce) )?(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)s?(?: prochain| matin| midi| soir| apr[eè]s-midi)?\b|"
                r"(?:tous les (?:jours|soirs|matins)|chaque (?:jour|soir|matin|nuit))\b")
_PREFIXE_DIFFERE = re.compile(_DEBUT + r"(?:" + _DELAI_ORDRE + r")[\s,]+")
_ECHEANCE = re.compile(r"\b(?:" + _DELAI_ORDRE + r"|pas (?:tout de suite|maintenant|encore)|pas avant\b.*)$"
                       r"|\b(?:dans|d'ici)\s+(?:\d+|[\w-]+(?: et [\w-]+)?)\s*(?:secondes?|minutes?|heures?|min|h)\b")
_SUBORDONNEE = re.compile(r"\b(?:(?:d[eè]s|une fois|[àa] condition|seulement|tant|apr[eè]s|avant) qu(?:e |')|"
                          r"lorsqu(?:e |')|quand (?:j'|tu |je |nous |il |elle |on |vous |le |la |les |ma |mon |mes |l'))")
_PROGRAMMABLE = re.compile(r"\b(?:rappels?|minuteurs?|r[ée]veils?|alarmes?|compte [àa] rebours|agenda|rendez-vous)\b")
_INTRO_RAPPORT = re.compile(_DEBUT + r"(?:je (?:te |vous )?(?:dirai|demanderai|pr[ée]viendrai)|"
                            r"comment (?:(?:est-ce que )?je (?:peux|dois|pourrais) |(?:puis|dois)-je )?(?:dire|demander|formuler))\b")
_RETOUR_CITATION = re.compile(r"\bc'est ce (?:que |qu')(?:(?:je |tu |il |elle |on |vous |nous |j')"
                              r"(?:t'|m'|lui |vous |nous )?(?:ai|a|as|avez|avons) (?:dit|demand[ée]|[ée]crit))\b")
_RETRAIT_FINAL = re.compile(r"\b(?:ou|mais) (?:alors )?(?:laisse(?:z)? tomber|annule(?:z)?(?: tout)?|ne (?:fais|faites) rien)$")


_CARNET = re.compile(r"\b(?:[àa]|dans|sur|en) (?:mes |ma |mon |la |le |les |notre |nos |l')?(?:notes?|carnet|coffre|obsidian)\b")


def _portee_action(t):
    intro = _INTRO_RAPPORT.match(t)
    if intro and _ACTION_DANS_ENONCE.search(t, intro.end()):
        return "Je comprends qu'on parle d'une commande. Je ne l'exécute pas."
    prefixe = _PREFIXE_DIFFERE.match(t)
    if prefixe:
        t = t[prefixe.end():]
    debut = _CADRE_ORDRE.match(t)
    if not debut or re.match(r"^(?:envoi|enregistr|cherch|[ée]cri|r[ée]pond|publi|partag|programm)", debut["verbe"]):
        return None
    if re.match(r"^(?:ajout|rajout|met|inscri|gard|not)", debut["verbe"]) and _CARNET.search(t, debut.end()):
        return None                              # 2.23 : le jour dit fait partie de la note ou de la liste, ce n'est pas un délai
    suite = re.sub(r"[«“\"]([^»”\"]*)[»”\"]", " ", t[debut.end():]).strip(" ,;.")
    if _RETRAIT_FINAL.search(suite) or _RETOUR_CITATION.search(suite):
        return "D'accord, je ne lance aucune action."
    suite = re.sub(r"[\s,]+s'il (?:te|vous) pla[iî]t$", "", suite)
    # Un horaire complète un réveil. Un réveil dans une subordonnée
    # (« quand mon réveil sonne ») ne transforme pas l'ordre en réveil.
    objet = _SUBORDONNEE.split(suite, maxsplit=1)[0]
    if not prefixe and _PROGRAMMABLE.search(objet) and not re.search(r"\b(?:et|puis|ensuite)\s+(?:" + _RACINES + r")\b", suite):
        return None
    echeance = _ECHEANCE.search(suite)
    if echeance and not prefixe and re.search(r"(?:\b(?:de|du|des|comme|pour|chanson|morceau|titre|film|album|clip|livre)|\bd')\s*$", suite[:echeance.start()]) \
            and not _SUBORDONNEE.search(suite):
        return None                  # « le dossier de demain », « la chanson à minuit » : la date fait partie du nom
    if prefixe or _SUBORDONNEE.search(suite) or echeance:
        return "Je ne sais pas programmer cette action avec ce délai ou cette condition. Je n'ai rien changé."
    return None


# La modalité porte sur le groupe verbal, indépendamment de la cible.
_DISPENSE = re.compile(_DEBUT + r"(?:(?:c'est |il est )?inutile|(?:(?:ce |ça )?n?'?est )?pas (?:la peine|n[ée]cessaire|utile)"
                       r"|(?:tu (?:n')?as|vous (?:n')?avez|on (?:n')?a) pas besoin)"
                       r" (?:de |d')" + _PRONOM + r"(?:" + _RACINES + r")\b")
_RECIT = re.compile(_DEBUT + r"(?:(?:hier|avant|tout [àa] l'heure)[, ]+)?"
                    r"(?:(?:j'allais|j'aurais (?:d[ûu]|pu|voulu)) "
                    + _PRONOM + r"(?:" + _RACINES + r")\b|"
                    r"(?:(?:il|elle|ils|elles|(?:mon|ma|le|la) [\w-]+) (?:souvent |toujours |parfois )?(?!(?:passe|vide)\b)(?:" + _RACINES + r")\b"
                    r"|(?:j'ai|on a|(?:il|elle|(?:mon|ma|le|la) [\w-]+) a|nous avons) (?:d[ée]j[àa] |bien |juste )?"
                    r"(?:mis|ouvert|ferm[ée]|lanc[ée]|coup[ée]|allum[ée]|[ée]teint|baiss[ée]|mont[ée]|r[ée]gl[ée]|supprim[ée]|ajout[ée])\b))")
_CONSTAT_ETAT = re.compile(_DEBUT + r"(?:le|la|les|mon|ma|mes|l')\s*[\w-]+(?: [\w-]+){0,3} "
                            r"(?:est|sont) (?:d[ée]j[àa] |toujours |encore )(?:au |[àa] |en )?"
                            r"(?:maximum|minimum|pause|marche|arr[êe]t|ouvert\w*|ferm[ée]\w*|allum[ée]\w*|[ée]teint\w*|\d+ ?%)\W*$")
_OPINION = re.compile(_DEBUT + r"(?:(?:j'(?:aime|adore)|je (?:pr[ée]f[èe]re|d[ée]teste)) quand\b"
                       r"|(?:la|le|les|l')\s*[^,;!?]+[,;] *(?:tu es|t'es|vous [êe]tes) d'accord\W*$)")


# L'infinitif dépend ici d'un projet nié, d'un jugement ou d'un oubli.
# Il ne commande rien, même si sa cible et sa valeur sont complètes.
_PROJET_NIE = re.compile(_DEBUT +
    r"(?:(?:je |tu |on |nous |vous |il |elle |ils |elles )?(?:ne )?"
    r"(?:vais|vas|va|allons|allez|vont|veut|voulons|veulent|dois|doit|devons|devez|doivent|devrais|devrait|devriez|faut|faudrait) "
    r"(?:(?:surtout|vraiment|certainement) )?(?:pas|plus|jamais) "
    r"|(?:ce |ça |cela )(?:serait|sera|[ée]tait) (?:une (?:grave )?erreur|une mauvaise id[ée]e|inutile|dangereux) (?:de |d'))"
    + _PRONOM + r"(?:" + _RACINES + r")\b")
_INITIATIVE = re.compile(_DEBUT +
    r"(?:je vais moi[- ]m[êe]me |tu vas toi[- ]m[êe]me |nous allons nous[- ]m[êe]mes )"
    + _PRONOM + r"(?:" + _RACINES + r")\b")
_OUBLI = re.compile(_DEBUT +
    r"(?:j'ai|j'avais|on a|nous avons) (?:oubli[ée]|omis) (?:de |d')" + _PRONOM + r"(?:" + _RACINES + r")\b")


# 2.23 (n° 104, 156, 195) : une QUESTION sur une action (« est-ce que je peux fermer Chrome ? », « pourquoi couper le son »,
# « qui a éteint l'ordinateur ») et un RÉCIT (« hier j'ai voulu ouvrir Chrome ») ne sont pas des ordres. « Tu peux fermer
# Chrome ? » reste une demande polie. « Comment faire… » garde ses réponses habituelles.
_QUESTION_ACTION = re.compile(_DEBUT +
    r"(?:(?:est-ce que |tu crois que |vous croyez que |tu penses que |vous pensez que )?(?:je|on) (?:peux|peut|dois|doit|devrais|devrait|pourrais|pourrait|risque de) "
    r"|(?:puis|dois|devrais|pourrais)[- ]je |(?:est-ce qu'il |il )?faut(?:-il)? (?=.*\b(?:ou|avant|pour|sans|si)\b|.*\?)|est-ce qu'il faut |faut-il "
    r"|pourquoi (?:est-ce qu'il faut |il faut |faut-il |je dois |on doit )?(?:ne pas )?)"
    r"(?:vraiment |bien |d'abord |toujours )?" + _PRONOM + r"(?:" + _RACINES.replace("(?:s|gnez|ndre)", "ndre") + r")\b")
_INFINITIF = re.compile(r"(?:er|ir|re)\b")
_QUI_A = re.compile(_DEBUT + r"(?:qui|qu'est-ce qui) (?:m'|t'|l'|nous |vous )?(?:a|ont|avait) (?:encore |bien )?" + _PRONOM
                    + r"(?:mis|ouvert|ferm|lanc|coup|allum|[ée]teint|baiss|mont|supprim|effac|chang|arr[êe]t|red[ée]marr|activ|d[ée]sactiv|vid)\w*\b")
_ESSAI_RACONTE = re.compile(_DEBUT +
    r"(?:(?:hier|avant-hier|ce matin|tout [àa] l'heure|l'autre jour|la derni[èe]re fois|la semaine derni[èe]re)[, ]+)?"
    r"(?:(?:j'|je |on |nous |il |elle |(?:mon|ma|le|la) [\w-]+ )(?:n')?(?:ai|a|avons|avait|avais) (?:pas |d[ée]j[àa] |encore )?"
    r"(?:voulu|essay[ée] de|essay[ée] d'|r[ée]ussi [àa]|failli|d[ûu]|pu|fini de|fini d'|peur de|peur d'|du mal [àa]) ?"
    r"|(?:je|on|il|elle|(?:mon|ma|le|la) [\w-]+) (?:n')?(?:arrive|arrivait|arrivais|arrivent) (?:pas |plus |jamais |toujours pas )?[àa] "
    r"|(?:il|elle|(?:mon|ma) [\w-]+) (?:ne )?(?:veut|voulait|voudrait|sait|savait|peut|pouvait|doit|devait) (?:pas |plus |jamais |toujours )?)"
    + _PRONOM + r"(?:" + _RACINES + r")\b")
_ATTENDRE = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:attends?|attendez) (?:mon |ma |que je )(?:accord|autorisation|feu vert|permission|confirmation|signal|te le dise|te dise)|"
                       r"demande[- ]moi) .*?\b(?:avant (?:de |d')|pour )" + _PRONOM + r"(?:" + _RACINES + r")\b")
_FAIS_PAS = re.compile(_DEBUT + r"(?:ne |n')?(?:me |m')?(?:fais|faites|prends|prenez) (?:surtout )?pas (?:de |une |la |cette )?(?:capture|photo|recherche|copie|sauvegarde|mise [àa] jour)\b")
_SON_PASSE = re.compile(_DEBUT + r"(?:le|la|les|l'|ta|ton|sa|son)\s*[\w-]+(?: [\w-]+){0,3} (?:[ée]tait|[ée]taient|a [ée]t[ée]) (?:beaucoup |vraiment |bien |un peu )?trop\b")
# 2.23 (n° 106) : on parle à quelqu'un d'autre, ou on dit ce qu'on va faire
_FAMILLE = re.compile(_DEBUT + r"(?:(?:va|allez|viens|vas-y)[, ]+)?(?:mets?|mettez|enl[èe]ve|enlevez|prends|prenez|range|rangez|lave|lavez|brosse|finis|finissez|mange|mangez|lance|passe|donne|attrape|apporte|ramasse|ferme|ouvre|enfile)"
                      r"(?:[- ](?:moi|toi|lui|vous|nous))?\s+(?:(?:ton|ta|tes|vos|votre) (?:manteaux?|vestes?|blousons?|chaussures?|chaussons?|chaussettes?|bottes?|bonnets?|[ée]charpes?|gants|pantalons?|pyjamas?|pulls?|casquettes?|ceintures?|"
                      r"assiettes?|dents|mains|jouets|cartables?|sac|devoirs|chambre|lit|bouche|yeux|bavoir|lunettes)|(?:la|le) (?:balle|ballon|table|couverts?|sel|poivre|pain|beurre|sucre|biberon|t[ée]tine|laisse|poussette))\W*$")
_ON_VA = re.compile(_DEBUT + r"on (?:ouvre|ouvrira|mange|mangera|part|partira|va|ira|fait|fera|lance|coupe|met|mettra|ferme|joue|jouera) (?!quoi\b|comment\b|quand\b)(?:le|la|les|l'|des|un|une|[àa]|au|aux|chez)\b[^?]*"
                    r"\b(?:cadeaux?|g[âa]teaux?|sapin|repas|bougies?|valises?|courses|barbecue|p[ée]tards?|demain|dimanche|samedi|ce week-end|apr[èe]s-demain|ensemble|tous ensemble)\b[^?]*$")
_BEAU = re.compile(_DEBUT + r"(?:que )?(?:le|la|les|l'|cette?|ces)\s*[\w' -]{2,40}? (?:est|sont|[ée]tait|[ée]taient) (?:vraiment |tellement |tr[èe]s |trop |si |plut[ôo]t )?"
                   r"(?:magnifiques?|splendides?|superbes?|beaux?|belles?|jolie?s?|agr[ée]ables?|reposante?s?|relaxante?s?|d[ée]licieu(?:x|ses?)|mignon(?:ne)?s?|sympas?|g[ée]nia(?:l|le|les|ux)|nulle?s?|moches?)\W*$")
RIEN = "Je comprends, je laisse les choses comme elles sont."
QUESTION = "C'est une question, alors je n'ai rien fait. Si tu veux que je le fasse, demande-le-moi directement."


# 2.23 : « je t'interdis de monter le son », « arrête de monter le son » MONTAIENT le son.
_DEFENSE = re.compile(_DEBUT + r"(?:(?:je (?:t'|te |vous )interdis|interdiction|d[ée]fense|il est interdit|(?:tu n'as|t'as|vous n'avez) (?:pas|plus) le droit) (?:formelle |absolue )?"
                      r"(?:de |d')|(?P<cesse>(?:arr[êe]te|arr[êe]tez|cesse|cessez) (?:de |d')(?=\W*(?:les? |la |l'|me |m'|tout )*(?:mont|baiss|augment|diminu|ouvr|ferm|lanc|chang|coup|allum|[ée]tein|supprim|effac|install))))"
                      + _PRONOM + r"(?:" + _RACINES + r")\b")


def enonce_sans_ordre(texte):
    t = _propre(texte)
    m = _DEFENSE.match(t)
    if m:
        if m["cesse"]:
            return "D'accord, j'arrête."
        import jarvis_regles
        return jarvis_regles.commande(t) or "D'accord, je ne le fais pas."
    m = _QUESTION_ACTION.match(t)
    if m and _INFINITIF.search(m[0][-5:]):
        return QUESTION
    if _ATTENDRE.match(t) and not re.fullmatch(r"\W*(?:jarvis\W+)?demande[- ]moi (?:toujours |mon accord |l'autorisation |la permission )*avant (?:de |d')(?:t(?:out|')\s?)?"
                                               r"(?:installer|d[ée]sinstaller|supprimer|effacer|envoyer|modifier|changer)(?: (?:quoi que ce soit|quelque chose|des? \w+|les \w+|un \w+))?\W*", t, re.I):
        return "D'accord, j'attends. Redemande-le-moi quand tu veux que je le fasse."
    if _FAMILLE.match(t) or _ON_VA.match(t) or _BEAU.match(t):
        return RIEN
    if _FAIS_PAS.match(t):
        return "D'accord, je ne le fais pas."
    if _SON_PASSE.match(t):
        return "Je comprends, je laisse les choses comme elles sont."
    if _QUI_A.match(t):
        return "Je ne sais pas qui l'a fait. Je n'ai rien changé."
    m = _ESSAI_RACONTE.match(t)
    if m and _INFINITIF.search(m[0][-5:]):
        return "D'accord. Je n'ai rien fait : dis-moi si tu veux que je m'en occupe."
    if _OUBLI.match(t):
        return "Souhaites-tu que je le fasse ? Précise la commande, je n'ai encore rien fait."
    if _DISPENSE.match(t) or _PROJET_NIE.match(t):
        return "D'accord, je ne le fais pas."
    if _RECIT.match(t) or _CONSTAT_ETAT.match(t):
        return "Je comprends, je laisse les choses comme elles sont."
    if _OPINION.match(t):
        return "Qu'est-ce qui te fait dire ça ?"
    portee = _portee_action(t)
    if portee:
        return portee
    if _HYPOTHESE.match(t):
        return "Je comprends que c'est une hypothèse. Je ne lance aucune action."
    if _REFUS_COLLECTIF.match(t):
        return "D'accord, je ne fais rien."
    if _CONTESTE.match(t):
        return "D'accord, je ne lance aucune action. Quelle était la demande ?"
    # Dictée de lecture multimédia déjà comprise en 1.82. Une déclaration
    # d'autonomie, un refus ou un second ordre ne sont jamais réinterprétés.
    if (re.match(r"^(?:jarvis[ ,]+)?je (?:lance|mets|joue) (?:la musique|le g[ée]n[ée]rique|la chanson|le morceau)\b", t)
            and re.search(r"\b(?:g[ée]n[ée]rique|chanson|morceau|musique) (?:de |du |des |d').+", t)
            and not re.search(r"\b(?:moi|seul|seule|pas|sans|jamais|non|demain|hier|souvent|quand|pendant|puis|ensuite|mais|si|ne|et)\b|[;?!]", t)):
        return None
    # Ne sortir du constat personnel que pour une demande de décennie reconnue.
    # Une simple annonce de recherche doit rester locale, sans délégation à une IA.
    if _JE_CHERCHE.match(t):
        from jarvis_demandes218 import _DECENNIE
        if _DECENNIE.fullmatch(t):
            return None
    if _PERSONNE.match(t) or _INITIATIVE.match(t):
        return "D'accord, je laisse la main."
    m = _RAPPORTE.match(t)
    if m and _ACTION_DANS_ENONCE.search(t, m.end()):
        return "J'ai compris qu'il s'agit de paroles rapportées. Je ne fais rien."
    if _COMMENTAIRE.match(t) or (_PANNE.match(t) and not re.match(r"^(?:cherche|rappelle|note|[ée]cris|envoie)\b",t)):
        return "Quel message s'affiche quand le problème se produit ?"
    return None


_HUMOUR_CIBLE = re.compile(_DEBUT +
    r"(?:(?:tu peux|peux[- ]tu|pourrais[- ]tu|vous pouvez|pouvez[- ]vous) )?"
    r"(?:(?:raconte[rz]?|dis|dites|fais|faites|faire|invente[rz]?)(?:[- ]moi)? )?"
    r"(?:une |la )?(?:petite |autre |bonne )?(?:blague|histoire dr[oô]le|vanne|plaisanterie) "
    r"(?:sur|concernant|au sujet (?:de|des|du)|[àa] propos (?:de|des|du))\s+\S")


def humour_cible(texte):
    """Le sujet d'une blague fait partie du texte, même s'il cite un ordre."""
    return bool(_HUMOUR_CIBLE.match(_propre(texte)))


def demande_avis(texte):
    """Identifie la relation entre le locuteur, le destinataire et un sujet de discussion.

    Seule la tête de la demande est analysée. Un sujet cité, même à l'impératif,
    n'autorise jamais un outil. « Tu penses que ... ? » reste une question factuelle.
    """
    if not texte:
        return False
    debut = texte[:160].lower()
    if not any(m in debut for m in _PREDICATS_AVIS):
        return False
    t = _sans_accents(_propre(texte)).replace("-", " ")
    mots = re.findall(r"[a-z0-9]+", t)
    if mots[:1] == ["jarvis"]:
        mots = mots[1:]
    if len(mots) < 3:
        return False
    # Le complément est opaque : son contenu ne peut pas changer la nature de la demande.
    lien = next((i for i, mot in enumerate(mots[:10])
                 if mot in {"sur", "concernant", "de", "des", "du", "d"}), None)
    if not lien or lien == len(mots) - 1:
        return False
    tete = mots[:lien]
    # Les mots grammaticaux d'interrogation et de politesse ne portent pas le sujet.
    noyau = [m for m in tete if m not in {
        "qu", "que", "quel", "quelle", "est", "ce", "c", "quoi", "alors", "et",
        "moi", "dis", "dites", "donne", "donnez", "peux", "pouvez", "donner"}]
    if len(noyau) != 2:
        return False
    personne, predicat = noyau
    if personne in {"ton", "ta", "votre"}:
        return predicat in {"avis", "opinion", "sentiment"}
    if personne in {"penses", "pensez"}:
        personne, predicat = predicat, personne
    return (personne, predicat) in {("tu", "penses"), ("vous", "pensez")}


def classer(texte, en_attente=False):
    """La nature d'une phrase (une des six ci-dessus). en_attente : un « oui » est attendu."""
    t = _propre(texte)
    if en_attente and annule_simple(t):
        return ANNULATION
    if _REPONSE_COURTE.match(t):
        return REPONSE
    if _NEGATION_REGLAGE.match(t):
        return REGLAGE
    if not _est_negation(t):
        return CONVERSATION
    if _CONDITION.search(t):
        return REGLE
    if _PARAMETRE.search(t) or _NEGATION_JAMAIS.match(t):
        return REGLAGE
    if _REPONSE_QUESTION.search(t) or not _objet(t):
        return REPONSE if len(t.split()) <= 6 else CONVERSATION
    return INTERDICTION


# 2.23 (n° 271) : UN seul juge du sens pour tous les modes (sombre, jeu, nuit, suggestions). « Supprime le mode sombre »,
# « je ne veux plus du mode jeu » les ACTIVAIENT ; une question aussi.
_MODE_NON = re.compile(r"\bn(?:e |')(?:l'|le |la |les )?\w+(?:-\w+)? (?:pas|jamais|surtout pas)\b|^(?:surtout )?pas (?:de |le |la |les |l'|en )"
                       r"|\bne (?:pas|jamais) (?:activ|mettre|pass|lanc|d[ée]clench)", re.I)
_MODE_OFF = re.compile(r"\b(?:d[ée]sactiv|enl[èe]v|retir|arr[êe]t|coup|quitt|supprim|vir|ôt|stopp|annul|fini|termin|[ée]teind|[ée]tein)\w*"
                       r"|\b(?:sors|sortir|sort|sortez|fin)\b|\b(?:plus|marre|assez)\b(?! (?:clair|sombre|tard|fort|vite|doux))|\bstop\b", re.I)
_MODE_QUESTION = re.compile(r"^(?:est-ce qu|c'est quoi|qu'est|à quoi|comment|pourquoi|quand|où|quel|ça sert|ça change|tu peux m'expliquer|explique)"
                            r"|\b(?:est|es-tu|suis-je)(?:-il| en| dans)?\b.*(?:activé|sombre|clair)?\s*\?\s*$|\bt'es en\b", re.I)


# 2.23 (n° 290, 293) : une seule mise au propre des formules de politesse et de langage courant, AVANT toutes les commandes.
# « Il faudrait mettre un minuteur » lançait un minuteur nommé « faudrait », « tu pourrais ajouter du lait » n'ajoutait rien.
_ORDRES = {"mettre": "mets", "mettes": "mets", "remettre": "remets", "remettes": "remets", "éteindre": "éteins", "éteignes": "éteins", "ouvrir": "ouvre", "ouvres": "ouvre", "lire": "lis",
           "lises": "lis", "faire": "fais", "fasses": "fais", "dire": "dis", "dises": "dis", "écrire": "écris", "écrives": "écris", "traduire": "traduis", "traduises": "traduis",
           "rappeler": "rappelle", "répéter": "répète", "envoyer": "envoie", "envoies": "envoie", "enlever": "enlève", "enlèves": "enlève", "convertir": "convertis", "prévenir": "préviens", "réveiller": "réveille"}
for _v in ("ajout baiss mont racont augment diminu arrêt cherch lanc ferm not allum coup activ désactiv effac annul affich donn montr expliqu calcul jou chant compt supprim install "
           "désinstall démarr regard trouv ajust programm").split():
    _ORDRES[_v + "er"] = _ORDRES[_v + "es"] = _v + "e"
_FORMULE = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:euh+|bon|allez|dis donc|hé|eh|alors|stp|s'il te pla[iî]t|s'il vous pla[iî]t)\W+)*"
                      r"(?P<f>(?:est-ce que |est-ce qu'il )?(?:tu (?:peux|pourrais|veux bien|voudrais bien)|(?:peux|pourrais)-tu|vous (?:pouvez|pourriez|voulez bien)|(?:pouvez|pourriez)-vous|"
                      r"(?:serait-il|est-il|serait) possible d(?:e |')|ça te dérange(?:rait)? d(?:e |')|essa(?:ie|ye) d(?:e |')|il faudrait(?: que tu)?|j'aimerais que tu|"
                      r"je voudrais que tu|je veux que tu|faudrait que tu)\s*)?(?P<r>.*)$", re.I | re.S)
_FIN_POLIE = re.compile(r"[\s,]+(?:s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp|merci)\W*$", re.I)
_SAVOIR_FAIRE = re.compile(r"\b(?:dans les pensées|l'avenir|tout seul|toute seule|sans internet|toi-même|vous-même|quoi|autre chose|(?:ton |mon |un |le |des )?rapports?|des (?:choses|trucs|photos|vidéos|images|mails|sms|appels))\b", re.I)


def sans_politesse(texte):
    """« Est-ce que tu pourrais ajouter du lait à la liste, s'il te plaît ? » → « ajoute du lait à la liste ». Seulement devant un
    ordre connu ; sinon la phrase revient telle quelle (« tu peux lire dans les pensées ? » reste une question)."""
    t = str(texte or "")
    s = t.replace("’", "'").strip()
    nu = _FIN_POLIE.sub("", s)
    m = _FORMULE.match(nu)
    if not m or not m["r"]:
        return texte
    if not m["f"] and nu == s and m.start("r") == 0:
        return texte
    reste = m["r"]
    k = re.match(r"(m'|me |nous |lui |leur )?([a-zà-ÿ]+)([-\s].*|\W*)$", reste, re.I | re.S)
    if not k:
        return texte
    a_qui, verbe, suite = k.groups()
    if m["f"]:
        if verbe.lower() not in _ORDRES or _SAVOIR_FAIRE.search(suite) or (not re.search(r"\w", suite) and s.endswith("?")):
            return texte
        if (a_qui or "").strip().lower() in ("nous", "lui", "leur"):
            return texte
        verbe = _ORDRES[verbe.lower()]
        suite = re.sub(r"\s*\?\s*$", "", suite)
    elif verbe.lower() not in set(_ORDRES.values()):
        return texte                                   # « bon courage », « allez les bleus », « merci »
    return verbe + ("-moi" if (a_qui or "").strip().lower() in ("m'", "me") else "") + suite


def sens_mode(texte):
    """« activer », « couper », « rien » (« n'active pas… ») ou « question »."""
    t = re.sub(r"^\W*(?:jarvis\W+)?", "", str(texte or "").lower().replace("’", "'").strip())
    if _MODE_QUESTION.search(t) and not re.match(r"^est-ce que (?:tu peux|vous pouvez|tu pourrais)\b", t):
        return "question"
    t = re.sub(r"\bn'(?:oublie|h[ée]site) pas (?:de |d'|à )?", "", t)
    if re.search(r"\bn(?:e |')", t) and re.search(r"\b(?:d[ée]sactiv|enl[èe]v|coup|retir|arr[êe]t)\w* (?:pas|jamais|plus)\b", t):
        return "rien"
    if _MODE_NON.search(t):
        return "rien"
    return "couper" if _MODE_OFF.search(t) else "activer"


def annule_simple(t):
    if _DEJA_GERE.match(t):
        return False
    return bool(_ABANDON_ATTENTE.match(t) or _NON_TARDIF.match(t)
                or (_est_negation(t) and not (_CONDITION.search(t) or _PARAMETRE.search(t)) and _objet(t)))


def _negation(t, refaire, regles):
    nature = classer(t)
    if nature == REGLAGE and (_PARAMETRE.search(t) or _NEGATION_REGLAGE.match(t)):
        return None                          # titre, alertes, démarrage… : le module du réglage s'en occupe
    if nature in (REGLE, REGLAGE):
        reponse = None                       # « ne lance jamais Fortnite » : les règles du foyer (jarvis_regles)
        if regles:
            try:
                reponse = regles(t)
            except Exception as erreur:
                print("Nature de la phrase (règles) :", type(erreur).__name__, erreur)
        if reponse:
            return reponse
        if not _objet(t):
            return None
        if nature == REGLE:                  # « n'ouvre pas Chrome quand je joue » : surtout pas l'ouvrir maintenant
            return ("D'accord, je ne le fais pas. Je ne sais pas encore retenir une règle avec une condition "
                    "comme celle-ci : redis-le-moi au moment voulu.")
        # 2.23 (n° 176) : promettre sans rien retenir trompait la personne
        return "D'accord, je ne le fais pas. Mais je ne sais pas encore retenir cette interdiction-là pour la suite."
    if nature != INTERDICTION:
        return None
    m = _NEGATION.match(t) or _NEGATION_ORALE.match(t) or _NEGATION_INF.match(t)
    if not m:
        return "D'accord, je ne le fais pas." if _VOLONTE.match(t) else None
    reponse = "D'accord, je ne le fais pas."
    suite = _MAIS.search(m.group("reste") or "")
    if suite and refaire:
        try:
            autre = refaire(suite.group("suite"))
        except Exception as erreur:
            print("Nature de la phrase :", type(erreur).__name__, erreur)
            autre = None
        if autre:
            reponse = "D'accord, je ne le fais pas. " + str(autre)
    return reponse


def _capacite(t, demander_confirmation, refaire, original=None):
    m = _CAPACITE.match(t)
    if not m:
        return None
    action = m.group("action").strip()
    if original and len(original) == len(t):           # les noms gardent leurs majuscules (« Chrome »)
        action = original[m.start("action"):m.end("action")].strip()
    famille = next((f for f in _FAMILLES if re.search(f[0], action.lower())), None)
    if not famille:
        return (f"Je ne suis pas certain de savoir {action}. Demande-le-moi directement, par exemple "
                f"« peux-tu {action} ? », et j'essaierai.")
    motif, pret, pourquoi_pas = famille
    if pret and pret() is False:
        return f"Oui, je sais {action}, mais {pourquoi_pas}."
    if demander_confirmation and refaire:
        demander_confirmation(lambda: refaire("peux-tu " + action) or "Je n'ai pas réussi à le faire.")
        return f"Oui, je sais {action}. Tu veux que je le fasse maintenant ?"
    return f"Oui, je sais {action}. Demande-le-moi quand tu veux."


# participe passé -> début du verbe tel qu'il apparaît dans la demande notée (sans accents)
_PARTICIPES = {"mis": "met", "fait": "fai", "pris": "pren", "ouvert": "ouvr", "eteint": "etei", "eteinte": "etei",
               "ecrit": "ecri", "envoye": "envo", "repondu": "repond", "redemarre": "redem", "remis": "remet",
               "rouvert": "rouvr", "joue": "jou", "efface": "effac"}
# seulement les participes d'une ACTION (pas « dit », « répondu », « fait », « compris » : jarvis_intentions)
_PARTICIPE_ACTION = re.compile(r"(?:eteinte?s?|allumee?s?|r?ouverte?s?|fermee?s?|r?elancee?s?|lancee?s?|coupee?s?|baissee?s?|"
                               r"montee?s?|mise?s?|remise?s?|videe?s?|supprimee?s?|effacee?s?|envoyee?s?|redemarree?s?|"
                               r"demarree?s?|verrouillee?s?|imprimee?s?|arretee?s?|changee?s?|reglee?s?|augmentee?s?|"
                               r"diminuee?s?|activee?s?|desactivee?s?|installee?s?|desinstallee?s?|deplacee?s?|copiee?s?|"
                               r"renommee?s?|quittee?s?|jouee?s?|rallumee?s?|ecrite?s?|publiee?s?|partagee?s?|"
                               r"programmee?s?|telechargee?s?|connectee?s?|deconnectee?s?|mutee?s?|touchee?s?)")
_ECHEC = re.compile(r"n'arrive pas|ne trouve pas|ne trouve aucun|impossible|pas pu|pas réussi|ne répond|erreur|"
                    r"introuvable|n'est pas (?:encore )?(?:associ|reli|install|branch)|aucune? \w+ sur le réseau|"
                    r"refus|interdit|bloqu|n'ai pas le droit", re.I)
_CONFIRME = re.compile(r"vraiment|dis oui|dites oui|confirmer", re.I)
_INCERTAIN = re.compile(r"ne peux pas le confirmer|sans pouvoir (?:le )?v[ée]rifier", re.I)


def _pourquoi(t, historique, historique_actif=None):
    m = _POURQUOI.match(t)
    if not m:
        return None
    participe = _sans_accents(m.group("verbe"))
    if not _PARTICIPE_ACTION.fullmatch(participe):     # « pourquoi tu as dit / répondu / fait ça » : jarvis_intentions
        return None
    if historique_actif is not None:
        try:
            if not historique_actif():
                return ("Je ne peux pas le vérifier : mon historique des actions n'est pas activé. "
                        "En tout cas, je n'ai rien fait maintenant.")
        except Exception:
            pass
    verbe = _PARTICIPES.get(participe) or participe[:4].rstrip("e")
    mots = [_sans_accents(x) for x in re.findall(r"[\wàâçéèêëîïôûùüÿœ]{3,}", m.group("objet") or "")
            if x not in {"les", "des", "mon", "mes", "ton", "tes", "son", "ses", "une", "cette", "tout", "moi"}]
    try:
        lignes = historique(30) if historique else []
    except Exception as erreur:
        print("Nature de la phrase (historique) :", erreur)
        lignes = []
    for ts, _source, _categorie, resume, resultat in lignes:   # du plus récent au plus ancien
        if time.time() - (ts or 0) > 24 * 3600:
            break
        demande, _, reponse = str(resume).partition(" -> ")
        simple = _sans_accents(demande.lower())
        if not (verbe and verbe[:3] in simple and (not mots or any(x[:4] in simple for x in mots))):
            continue
        quand = time.strftime("à %Hh%M", time.localtime(ts))
        if time.strftime("%d/%m") != time.strftime("%d/%m", time.localtime(ts)):
            quand = time.strftime("le %d/%m à %Hh%M", time.localtime(ts))
        if _ECHEC.search(reponse):
            return (f"Tu me l'as demandé {quand} (« {demande} »), mais ça n'a pas marché : « {reponse.strip()} ». "
                    "Je ne l'ai donc pas fait.")
        if str(resultat or "fait") not in ("fait", ""):
            return f"Tu me l'as demandé {quand} (« {demande} »), mais ça n'a pas marché : je ne l'ai donc pas fait."
        if _INCERTAIN.search(reponse):                    # avant _CONFIRME : « je ne peux pas le confirmer »
            return (f"Tu me l'as demandé {quand} (« {demande} ») : j'ai envoyé l'ordre, sans pouvoir vérifier "
                    "que l'appareil l'a bien fait.")
        if _CONFIRME.search(reponse):
            return (f"Tu me l'as demandé {quand} (« {demande} ») ; je t'ai demandé de confirmer avant de le faire, "
                    "rien n'a été fait sans ton « oui ».")
        return f"Parce que tu me l'as demandé {quand} : « {demande} »."
    return "Je n'ai rien noté de tel dans mon historique des dernières 24 heures."


def commande(texte, demander_confirmation=None, refaire=None, historique=None, regles=None, historique_actif=None):
    """Réponse (rien n'est exécuté) si la phrase est une négation, un abandon, une question de capacité ou une
    question « pourquoi as-tu… » ; sinon None et la phrase suit son chemin habituel."""
    t = _propre(texte)
    if not t or len(t) > 200:
        return None
    # « rien », « c'est bon », « laisse tomber », « plus tard » : souvent la réponse à une question d'un autre module
    # (dictée, tâches, questionnaire…) : pas pris ici ; seulement pour annuler un « oui » attendu (annule)
    return (_negation(t, refaire, regles) or _capacite(t, demander_confirmation, refaire, _propre(texte, False))
            or _pourquoi(t, historique, historique_actif))
