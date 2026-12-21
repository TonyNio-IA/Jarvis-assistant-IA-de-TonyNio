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
            r"relanc(?:e|ez|er)|mont(?:e|ez|er)|baiss(?:e|ez|er)|coup(?:e|ez|er)|met(?:s|tez|tre)|"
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
                    r"luminosit[ée]|fen[êe]tres?|wi-?fi|bluetooth|mode avion|veille|lumi[èe]res?)\b")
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
                r"(?:demain|ce soir|plus tard|tout [àa] l'heure)(?: matin| midi| soir| apr[eè]s[- ]midi)?\b|"
                r"[àa] (?:[01]?\d|2[0-3])(?:\s*h(?:eures?)?(?:\s*[0-5]?\d)?|:[0-5]\d)\b")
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
    suite = re.sub(r"[«“\"]([^»”\"]*)[»”\"]", " ", t[debut.end():]).strip(" ,;.")
    if _RETRAIT_FINAL.search(suite) or _RETOUR_CITATION.search(suite):
        return "D'accord, je ne lance aucune action."
    suite = re.sub(r"[\s,]+s'il (?:te|vous) pla[iî]t$", "", suite)
    # Un horaire complète un réveil. Un réveil dans une subordonnée
    # (« quand mon réveil sonne ») ne transforme pas l'ordre en réveil.
    objet = _SUBORDONNEE.split(suite, maxsplit=1)[0]
    if not prefixe and _PROGRAMMABLE.search(objet) and not re.search(r"\b(?:et|puis|ensuite)\s+(?:" + _RACINES + r")\b", suite):
        return None
    if prefixe or _SUBORDONNEE.search(suite) or _ECHEANCE.search(suite):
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
    r"(?:vais|vas|va|allons|allez|vont|veut|voulons|veulent|doit|devons|devez|doivent) "
    r"(?:(?:surtout|vraiment|certainement) )?(?:pas|plus|jamais) "
    r"|(?:ce |ça |cela )(?:serait|sera|[ée]tait) (?:une (?:grave )?erreur|une mauvaise id[ée]e|inutile|dangereux) (?:de |d'))"
    + _PRONOM + r"(?:" + _RACINES + r")\b")
_INITIATIVE = re.compile(_DEBUT +
    r"(?:je vais moi[- ]m[êe]me |tu vas toi[- ]m[êe]me |nous allons nous[- ]m[êe]mes )"
    + _PRONOM + r"(?:" + _RACINES + r")\b")
_OUBLI = re.compile(_DEBUT +
    r"(?:j'ai|j'avais|on a|nous avons) (?:oubli[ée]|omis) (?:de |d')" + _PRONOM + r"(?:" + _RACINES + r")\b")


def enonce_sans_ordre(texte):
    t = _propre(texte)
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
        return "D'accord, je ne le ferai pas."    # « n'allume jamais la télé » (pas une règle reconnue)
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
