# -*- coding: utf-8 -*-
"""
Demandes vues dans les rapports du Google Drive du 01/12/2026 (version 1.85).

Ces phrases partaient vers l'assistant IA, ou étaient mal comprises, alors que Jarvis sait les faire en local.
Le principe : chaque variante est ramenée à la phrase que Jarvis connaît déjà (« peux-tu me mettre de la musique »
devient « mets de la musique »), puis cette phrase repasse par les commandes habituelles. Ainsi le mode enfant,
le mode invité et les réglages s'appliquent exactement comme pour la phrase connue.
Quelques demandes ont une réponse propre (couleur inconnue, appel téléphonique, « arrête de m'appeler Monsieur »).
"""
import re
import threading

_local = threading.local()

COULEURS = ("bleu", "vert", "rouge", "violet", "orange")
_AUTRES_COULEURS = ("rose", "jaune", "blanc", "noir", "gris", "marron", "turquoise", "cyan", "magenta", "doré", "dore",
                    "argent", "beige", "indigo", "fuchsia")

_POLITESSE = re.compile(r"\s*,?\s*\b(?:merci(?: beaucoup)?|s'il te pla[iî]t|s'il vous pla[iî]t|si te pla[iî]t|stp|svp|"
                        r"sans (?:publicit[ée]s?|pubs?))\b\s*", re.I)


def _propre(t):
    t = str(t or "").replace("’", "'").replace(" ", " ").lower().strip()
    t = re.sub(r"^\W*(?:jarvis|djarvis|jarvice)\b\W*", "", t)
    t = re.sub(r"\s+", " ", t).strip(" .!?;:,")
    return t


def _sans_politesse(t):
    return re.sub(r"\s+", " ", _POLITESSE.sub(" ", t)).strip(" .!?;:,")


# ---------------------------------------------------------------- musique
_MUSIQUE_DEMANDE = re.compile(
    r"^(?:est-ce que )?(?:tu )?(?:peux|peut|pourrais|pourrait|veux|voudrais)[- ](?:tu |bien )*(?:me |nous )?"
    r"(?:mettre|lancer|jouer|passer)\s+(?P<reste>(?:de la |la |une |un |des |du |ma |mes )?(?:musique|morceau|chanson|son)\b.*)$")
_MUSIQUE_SEULE = re.compile(r"^(?:(?:et )?(?:de la|une|la) )?musique(?P<reste>(?: [\w' ]+)?)$")
_MORCEAU = re.compile(r"^(?:lance|mets|met|joue|passe)[- ]?(?:moi|nous)? (?:un|une) (?:morceau|chanson|musique)$")
_MA_MUSIQUE = re.compile(r"^ouvre (?:ma musique|mes musiques|mes morceaux|mes chansons|ma biblioth[eè]que (?:de )?musique)$")
_LIBRAIRIE = re.compile(r"^(?:mets|met|lance|joue)(?:[- ]moi)? (?:de )?la musique,? (?:qu'il y a |qui est |qui sont |que j'ai )?"
                        r"(?:dans|de|sur) (?:ma|mon|mes) (?:li[bv]?rairie|biblioth[eè]que|dossier|pc|ordi(?:nateur)?)\b.*$")


_MUSIQUE_FORME = re.compile(r"^(?:mets|met|lance|joue)(?:[- ]moi)? (?:de la |une |la )?musique(?P<r>(?: .+)?)$")


def _musique(t):
    r = _musique_brut(t)
    m = _MUSIQUE_FORME.match(r or _sans_politesse(t))
    if m:                                  # « mets de la musique douce » chercherait « douce » : on garde « musique »
        reste = _sans_politesse(m.group("r")).strip(" ,")
        return "mets musique " + reste if reste else "mets de la musique"
    return r


def _musique_brut(t):
    t = t.replace("lamusique", "la musique").replace("demusique", "de musique")
    t = re.sub(r"\bann?[ée]e?s? (\d0)\b", r"années \1", t)                 # « anne 80 » → « années 80 »
    if _LIBRAIRIE.match(t):
        return "mets ma musique"
    if _MA_MUSIQUE.match(t):
        return "ouvre mon dossier Musique"
    if _MORCEAU.match(t):
        return "mets un morceau"
    m = _MUSIQUE_DEMANDE.match(t)
    if m:
        reste = re.sub(r"^(?:de la |la |une |un |des |du )", "", _sans_politesse(m.group("reste")))
        if reste.startswith(("ma ", "mes ")):
            return "mets " + reste
        return "mets de la " + reste if reste.startswith("musique") else "mets un " + reste
    s = re.sub(r"\s*,\s*", " ", _sans_politesse(t)).strip()
    if s in ("musique", "de la musique", "la musique", "une musique"):
        return "mets de la musique"
    m = _MUSIQUE_SEULE.match(s)
    if m and (s != t or s.startswith(("de la", "une", "la "))):       # « de la musique, merci », « une musique douce »
        reste = m.group("reste").strip()
        return ("mets de la musique " + reste).strip()
    if re.fullmatch(r"(?:mets|met|lance|joue)(?:[- ]moi)? la musique", s):
        return "mets de la musique"
    if s != t and re.match(r"(?:mets|met|lance|joue)(?:[- ]moi)? (?:de la |une )musique\b", s):
        return re.sub(r"^(?:met|lance|joue)(?:[- ]moi)?\b", "mets", s)
    if re.match(r"met de la musique\b", t):
        return "mets" + t[3:]
    return None


# ---------------------------------------------------------------- voix
def _voix(t):
    t = re.sub(r"^se ", "", t)                                       # « Jarvis se change ta voix » (mal entendu)
    if not re.match(r"(?:change|changer|modifie|modifier|mets|met|prends|prend)\b.*\bvoix\b", t):
        return None
    if re.search(r"\b(?:homme|masculin\w*|gar[cç]on|grave)\b", t):
        return "prends une voix d'homme"
    if re.search(r"\b(?:femme|f[ée]minin\w*|fille)\b", t):
        return "prends une voix de femme"
    if re.fullmatch(r"(?:change|changer|modifie|modifier)(?:[- ]moi)? (?:ta|la|de|ton|une) voix", t):
        return "change de voix"
    return None


# ---------------------------------------------------------------- couleurs
_TOUTES = "|".join(COULEURS + _AUTRES_COULEURS)
_COULEUR = re.compile(r"^(?:(?:mets|met|passe|change)[- ]?(?:toi|ton r[ée]acteur|ta couleur|tes couleurs)? ?)?"
                      r"(?:(?:ta |la |une )?couleur )?(?:en )?(?P<c>" + _TOUTES + r")$")
_CHANGE_COULEUR = re.compile(r"^(?:change|changer|modifie|modifier)(?:[- ]moi)? (?:ta|tes|la|les|de|ton) couleurs?\b.*$")


def _liste_couleurs():
    try:
        import jarvis_extras
        mes = list(jarvis_extras.themes_perso())
    except Exception:
        mes = []
    return ("les couleurs bleu, vert, rouge, violet ou orange, ou les thèmes Vice City, Iron Man, Océan, Forêt, Aurore, "
            "Galaxie ou Graphite" + (", ou tes thèmes : " + ", ".join(mes) if mes else ""))


def _couleur(t):
    m = _COULEUR.match(t)
    if m:
        c = m.group("c")
        if c in COULEURS:
            return ("relancer", "mets-toi en " + c)
        return ("dire", f"Je n'ai pas de couleur {c}. Je peux prendre {_liste_couleurs()}.")
    if _CHANGE_COULEUR.match(t):
        return ("dire", f"Dis-moi laquelle : je peux prendre {_liste_couleurs()}. Par exemple : « mets-toi en vert ».")
    return None


# ---------------------------------------------------------------- autres
_CPU = re.compile(r"\b(?:analyse|analyser|examine|examiner|v[ée]rifie|v[ée]rifier|regarde|contr[oô]le|teste|check)\w*\s+"
                  r"(?:l'[ée]tat (?:de |du )?)?(?:mon |le |ton |du )?(?:cpu|processeur|proc)\b")
_FERMES_MICRO = re.compile(r"^(?:fermes|fermez|coupes|coupez) (?:le |ton |mon |ta )?micro(?:phone)?$")
_BRANCHE_MICRO = re.compile(r"^(?:branche|branches|connecte|connectes|active|actives|allume|allumes)(?:[- ]moi)? "
                            r"(?:le |ton |mon |un )?micro(?:phone)?(?P<reste>.*)$")
_A_JOUR = re.compile(r"^(?:(?:est[- ]ce que )?(?:tu es|t'es|tu est|es[- ]tu|est[- ]tu|es tu)|y ?a[- ]?t[- ]?il (?:des |de |une )?"
                     r"mises? ?[aà] ?jour|ya t il (?:des |de |une )?mises? ?[aà] ?jour|il y a (?:des |une )?mises? ?[aà] ?jour)"
                     r"(?: ?[aà] ?jour)?(?: maintenant)?$")
_PARLE_DE_TOI = re.compile(r"^(?:parle[- ]?moi|parles[- ]?moi|dis[- ]moi qui tu es|raconte[- ]moi) (?:un peu )?de toi(?: m[eê]me)?$")
_PARLER_SANS_TAPER = re.compile(r"^comment (?:puis[- ]je|je peux|on peut|est-ce que je peux|faire pour) "
                                r"(?:te parler|parler avec toi|activer (?:le|la) (?:mode vocal|voix|parole))(?: sans (?:taper|[ée]crire|clavier)|"
                                r" [aà] (?:la )?voix| avec (?:la|ma) voix)?$"
                                r"|^comment (?:activer|mettre|lancer) (?:le )?mode vocal$")
_ASSISTANTS = re.compile(r"^ouvre (?:les |l'|tes |mes |ton |mon )?(?:assistants?|assistant ia|assistants ia)"
                         r"(?: (?:b[eê]ta|ia|de configuration))?$")
_REGLAGES = re.compile(r"^ouvre (?:les |tes |mes )?(?:r[eé]glages?|param[eè]tres? de jarvis|fichiers? de configuration|"
                       r"tes fichiers de configuration|ta configuration)$")
_OLLAMA = re.compile(r"\bollama\b")
_OLLAMA_DEMANDE = re.compile(r"\b(?:branche|branches|connecte|active|utilise|utilises|prends|passe|r[ée]pond|r[ée]ponds|"
                             r"installe|mets|met|je veux|je veut|j'aimerais)\b")
_PLUS_TITRE = re.compile(r"^(?:arr[eê]te|arr[eê]tes|cesse|cesses) de m'appeler (?P<t>[\w' -]{2,25})$"
                         r"|^ne m'appelle(?:s|z)? plus (?P<t2>[\w' -]{2,25})$")
_VEUX_TITRE = re.compile(r"^(?:je veux|je voudrais|j'aimerais|je pr[ée]f[eè]re|je souhaite)(?: bien)? que tu m'appelles? "
                         r"(?P<t>[\w' -]{2,25})$")
_TUTOIE = re.compile(r"^(?:je pr[ée]f[eè]re|j'aimerais|je veux|je voudrais|j'aime mieux)(?: bien)? (?:qu'on se tutoie|"
                     r"que tu me tutoies|que tu me dises tu)$|^(?:on se tutoie|tu peux me dire tu|dis[- ]moi tu|tutoie moi)$")
_VOUVOIE = re.compile(r"^(?:je pr[ée]f[eè]re|j'aimerais|je veux|je voudrais|j'aime mieux)(?: bien)? (?:qu'on se vouvoie|"
                      r"que tu me vouvoies|que tu me dises vous)$|^(?:on se vouvoie|vouvoie moi)$")
_APPEL = re.compile(r"^(?:est-ce que )?(?:tu )?(?:peux|peut|pourrais|sais)[- ]tu (?:passer|faire|lancer|t[ée]l[ée]phoner|"
                    r"donner) (?:un )?(?:appel|coup de (?:fil|t[ée]l[ée]phone))\b.*$"
                    r"|^(?:passe|fais|lance)[- ](?:moi )?un (?:appel|coup de (?:fil|t[ée]l[ée]phone))\b.*$")


# ---------------------------------------------------------------- 2e relevé du Drive (01/12/2026, après-midi)
_OUVRE_MAL_ECRIT = re.compile(r"^(?:ouver|ouvert|ouvres|ouvrez|ouvrir|offre|offres|ouvre[- ]moi|"
                              r"(?:est-ce que )?(?:tu )?(?:peux|peut|pourrais)[- ]tu (?:m'|me |nous )?ouvrir)\s+(?P<reste>(?:ce|le|la|les|l'|mon|ma|mes|"
                              r"un|une|tes|ton|ta|cepc)\b.*)$")
_CE_PC = re.compile(r"^ouvre (?:ce pc|cepc|le poste de travail|mon poste de travail|mon pc|mon ordinateur|ce poste)$")
_GMAIL = re.compile(r"^ouvre (?:moi )?(?:ma |mon |la |le )?(?:bo[iî]te(?: mail)?|messagerie|compte) (?:g[- ]?mail|gmail)\b.*$")
_MESSAGES = re.compile(r"^(?:est[- ]ce que )?j'ai (?:des |de )?(?:nouveaux|nouveau) (?:messages?|courriers?|e-?mails?)(?: s'il te pla[iî]t)?$"
                       r"|^(?:y a[- ]t[- ]il|il y a) (?:des |de )?(?:nouveaux )?(?:messages?|mails?)(?: pour moi)?$")
_MON_PRENOM = re.compile(r"^(?:comment je m'appelle|c'est quoi mon pr[ée]nom|quel est mon pr[ée]nom|tu connais mon pr[ée]nom|"
                         r"tu sais comment je m'appelle)$")
_TUTOIE2 = re.compile(r"\b(?:tutois|tutoies|tutoie|tutoyer|tutoyons)\b|\barr[eê]te (?:le |de )?vou(?:s[- ])?voi")
_PLUS_TITRE_LONG = re.compile(r"(?:arr[eê]te(?:s|r)? de|ne plus|ne me plus) m'appeler (?P<ancien>[\w'-]{2,20})"
                              r"(?:.*\bm'appelles? (?P<nouveau>[\w'-]{2,20}))?")
_MICRO_PAS = re.compile(r"\b(?:trouve|cherche) (?:un|le|mon) micro\b|\b(?:connectoi|connect(?:e|es|er)?(?:[- ]?toi)?) (?:au|a|à|le|mon|sur) (?:casque|micro)\b"
                        r"|\bconnecte mon (?:haut[- ]parleur|casque) (?:en|comme) micro|\b(?:pas de|aucun) micro qui (?:fonctionne|marche)"
                        r"|\bmon micro (?:ne )?(?:fonctionne|marche) pas\b")
_CHATGPT = re.compile(r"\b(?:chat ?gpt|chatgpt|tchat ?gpt|openai)\b")
# « comment ouvrir le réacteur » (Drive du 01/12/2026, 17 h 59) : les réglages du réacteur
_REACTEUR = re.compile(r"^(?:comment (?:je peux |on peut |puis[- ]je |faire pour )?)?(?:ouvr\w*|ouvre|affiche\w*|montre\w*|r[ée]gl\w*|"
                       r"param[eè]tr\w*|personnalis\w*|change\w* les r[ée]glages)\b.{0,25}\br[ée]acteur\b(?: de jarvis)?$"
                       r"|^(?:les |tes )?(?:r[ée]glages?|param[eè]tres?) du r[ée]acteur$")
_BATTERIE = re.compile(r"\b(?:bilan|bilogue|[ée]tat|sant[ée]|niveau|v[ée]rifi\w*|analyse\w*)\b.{0,25}\bbatterie\b")


# ---------------------------------------------------------------- relevé du Drive du 04/12/2026 (Jarvis 2.02)
def _sa(t):
    """Sans accents (pour des motifs plus simples, qui marchent aussi sur les retranscriptions sans accents)."""
    import unicodedata
    t = unicodedata.normalize("NFD", str(t or ""))
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


_PEUX_TU = r"(?:(?:est-ce que |est ce que )?(?:tu )?(?:peux|peut|pourrais|pourrait|sais)[- ](?:tu )?|tu peux |tu pourrais )?"
_ASSISTANTS2 = re.compile(r"^" + _PEUX_TU + r"(?:m'|me )?(?:ouvr\w*|affiche\w*|montre\w*|va dans|va sur)?\s*"
                          r"(?:les |l'|tes |mes |ton |mon |la page )?(?:as+i?s+t?ants?|asistants?|assitants?|assistan|"
                          r"assistance?s?)(?: ia| de jarvis| des reglages)?$|^(?:la page |l'onglet )?assistants?(?: ia)?$")
_MEMOIRE = re.compile(r"\b(?:qu'a|qu'as|qu as|qu a|qu'a-t-?u|qu'as-tu|as-tu|as tu|a tu|a-tu)[- ]?(?:tu )?(?:bien )?retenu\w*\b|"
                      r"\btu as retenu quoi\b|\bqu'est-ce que tu as en memoire\b|"
                      r"\b(?:etat|contenu|resume)\b.{0,12}\b(?:ta|de ta|dans ta) memoire\b|"
                      r"^(?:que |qu'est-ce que |qu'est ce que |qu'est-ce qu'il y a dans |qu'y a-t-il dans |il y a quoi dans )"
                      r"(?:contient )?ta memoire$|^(?:montre|affiche|lis|dis|resume)[- ]?moi ta memoire$|^ta memoire$|"
                      r"^(?:qu'est-ce que|que) tu (?:te rappelles|te souviens|sais) (?:de|sur) moi$")
_SALUT = re.compile(r"^(?:salt|slt|salu|salut|saluts|coucou|hello|hey|yo|bonjour bonjour|wesh|allo|alo)$")
_TEST = re.compile(r"^(?:test|teste|tests|test test|test test test|essai|essai essai|un deux|un deux trois|1 2|1 2 3|"
                   r"(?:est-ce que )?(?:ca|cela) (?:marche|fonctionne)|tu (?:marches|fonctionnes)|"
                   r"(?:est-ce que )?tu fonctionnes(?: bien)?|micro test|test micro|test du micro)$")
_ECOUTES = re.compile(r"^(?:pourquoi |mais )?(?:est-ce que )?tu (?:ne )?(?:me )?r[e]?pond\w* (?:pas|plus|jamais)\b.{0,40}$|"
                      r"^(?:est-ce que )?tu (?:m')?ecoutes?(?: (?:la|bien|encore|toujours|pas|ou pas|vraiment))?$|"
                      r"^(?:est-ce que )?(?:tu es|t'es|es-tu) (?:en veille|endormi|reveille|bloque)\b.{0,20}$|"
                      r"^(?:est-ce que )?tu (?:ne )?m'entends? (?:pas|plus|bien|ou pas)$|^tu dors(?: encore)?$|"
                      r"^pourquoi tu (?:ne )?(?:m'ecoutes|reagis|me reponds) pas\b.{0,30}$")
_CLAUDE_RELIER = re.compile(r"\b(?:associ\w*|reli\w*|connect\w*|branch\w*|lier|lie|synchronis\w*|mettre|ajout\w*|install\w*|"
                            r"activ\w*|utilis\w*|avoir)\b.{0,30}\bclaude\b|\bclaude\b.{0,25}\b(?:avec|a) (?:toi|jarvis)\b|"
                            r"^(?:connecte|relie|branche|lie) claude$")
_CONVERSATION = re.compile(r"\b(?:comment|je veux|je voudrais|j'aimerais|on peut|peut-on|est-ce qu'on peut)\b.{0,30}"
                           r"\b(?:echange\w*|conversation|discuter|discussion|bavarder|parler avec toi|te parler|"
                           r"dialoguer|causer)\b")
_AGENDA = re.compile(r"\b(?:emploi du temps|planning|agendas?|calendriers?|rendez-vous|rdv|programme)\b")
_AGENDA_DEMANDE = re.compile(r"\b(?:mon|mes|ma|notre|nos|cherche\w*|regarde\w*|consulte\w*|lis|affiche\w*|montre\w*|"
                             r"qu'est-ce|quoi|c'est quoi|donne)\b")
_VOIX_DEMANDE = re.compile(r"^" + _PEUX_TU + r"(?:me )?(?P<reste>(?:change|changer|modifie|modifier|prendre|prends|avoir|mettre)"
                           r"\b.*\bvoix\b.*)$")


def _tu(a, b):
    try:
        import jarvis_caractere
        return b if jarvis_caractere.vouvoie() else a
    except Exception:
        return a


def _reecrire3(t):
    s = _sa(t)
    if _ASSISTANTS2.match(s):
        return ("relancer", "ouvre la page assistants des réglages")
    if _MEMOIRE.search(s) and len(s.split()) <= 12:
        return ("relancer", "qu'est-ce que tu as retenu")
    if _SALUT.match(s):
        return ("dire", _tu("Salut ! Je t'écoute.", "Bonjour ! Je vous écoute."))
    if _TEST.match(s):
        return ("dire", _tu("Je t'entends bien et je fonctionne. Que veux-tu que je fasse ?",
                            "Je vous entends bien et je fonctionne. Que voulez-vous que je fasse ?"))
    if _ECOUTES.match(s) and not re.search(r"\b(?:musique|chanson|radio|podcast)\b", s):
        return ("dire", _tu(
            "Je suis là et je t'entends. Quand je suis en veille, dis « Jarvis », puis ta demande. Après ma réponse, je "
            "t'écoute encore quelques secondes. Si souvent je ne réagis pas, dis « change de micro ».",
            "Je suis là et je vous entends. Quand je suis en veille, dites « Jarvis », puis votre demande. Après ma "
            "réponse, je vous écoute encore quelques secondes. Si souvent je ne réagis pas, dites « change de micro »."))
    if _CLAUDE_RELIER.search(s) and len(s.split()) <= 14 and not re.search(r"\b(?:deconnect\w*|enleve\w*|retire\w*|desinstall\w*)\b", s):
        return ("claude", "ouvre la page assistants des réglages")
    if _CONVERSATION.search(s) and len(s.split()) <= 16 and not re.search(r"\b(?:avec (?!toi\b|vous\b|jarvis\b)\w+|"
                                                                           r"telephone|whatsapp|discord)\b", s):
        return ("dire", _tu(
            "Parle-moi simplement à voix haute : dis « Jarvis », puis ta phrase. Après chaque réponse, je t'écoute encore "
            "quelques secondes : tu peux enchaîner sans redire mon nom, comme dans une vraie conversation.",
            "Parlez-moi simplement à voix haute : dites « Jarvis », puis votre phrase. Après chaque réponse, je vous écoute "
            "encore quelques secondes : vous pouvez enchaîner sans redire mon nom, comme dans une vraie conversation."))
    # « programme » est aussi un verbe. Une cible explicite n'est pas
    # une consultation du planning, même avec une date dans la demande.
    if (_AGENDA.search(s) and not re.search(
            r"\bprogramme[rz]?(?:[- ]moi)? (?:un |une |le |la |mon |ma |mes |les |l')?"
            r"(?:reveils?|alarmes?|rappels?|minuteurs?|rendez-vous|rdv)\b", s)
            and _AGENDA_DEMANDE.search(s) and len(s.split()) <= 14
            and not re.search(r"\b(?:cpu|processeur|ram|memoire vive|carte graphique|gpu|logiciels?)\b", s)
            and not re.search(
            r"\b(?:ajoute\w*|cree\w*|note\w*|mets?|programme[rz]?|supprime\w*|efface\w*|annule\w*|deplace\w*|relie\w*|"
            r"connecte\w*|rappelle\w*)\b", s.replace("programme", ""))):
        if re.search(r"\bapres[- ]demain\b", s):
            return ("relancer", "qu'est-ce que j'ai après-demain")
        if re.search(r"\bdemain\b", s):
            return ("relancer", "qu'est-ce que j'ai demain")
        if re.search(r"\baujourd'hui\b|\bce soir\b|\bdu jour\b", s):
            return ("relancer", "qu'est-ce que j'ai aujourd'hui")
        if re.search(r"\bsemaine\b", s):
            return ("relancer", "qu'est-ce que j'ai cette semaine")
        return ("relancer", "le prochain rendez-vous" if re.search(r"\bprochain (?:rendez|rdv)", t) else "quels sont mes rendez-vous")
    m = _VOIX_DEMANDE.match(s)
    if m:
        r = _voix(m.group("reste"))
        if r:
            return ("relancer", r)
    return None


def _apres_jarvis(texte):
    """« ça va ouvre non, Jarvis ouvre mon dossier musique » : ce qui suit le dernier « Jarvis » dit au milieu."""
    brut = str(texte or "").replace("’", "'")
    m = list(re.finditer(r"\bjarvis\b\W*", brut, re.I))
    if not m or m[-1].start() == len(brut[:m[-1].start()]) - len(brut[:m[-1].start()].lstrip()):
        return ""
    reste = brut[m[-1].end():].strip(" .!?,;:")
    avant = brut[:m[-1].start()].strip(" .!?,;:")
    return reste if avant and len(reste.split()) >= 2 else ""


def _prenom():
    try:
        import jarvis_profils
        if jarvis_profils.actif() is not None:
            return (jarvis_profils.prenom_actif() or "").strip()
    except Exception:
        pass
    try:
        import jarvis_config
        return (jarvis_config.PRENOM or "").strip()
    except Exception:
        return ""


def _plus_de_titre(ancien):
    # Jarvis 2 : plus AUCUN titre (avant : le prénom le remplaçait, et revenait aussi souvent que « Monsieur »)
    import jarvis_personnalite
    if re.fullmatch(r"comme [çc]a", ancien.lower()):
        ancien = ""
    return jarvis_personnalite.plus_de_titre(ancien)


# Les questions de mode d’emploi n’exécutent aucune action. En particulier, on
# ne modifie ni le prénom du profil ni le mode nuit pour ces demandes.
_AIDE_RENOMMER_APPLI = re.compile(
    r"^(?:non[, ]+)?(?:je (?:te disais|vous disais|veux que tu me dises|voudrais savoir) |"
    r"(?:peux-tu|tu peux|pouvez-vous) (?:me )?(?:dire|expliquer) |(?:explique|dis)[- ]moi )?"
    r"(?:comment (?:(?:je peux|puis-je|faire pour|est-ce que je peux|on peut) )?|je (?:veux|voudrais) )"
    r"(?:(?:changer|modifier) le nom (?:d'|de )|renommer )"
    r"(?:un|une|mon|ma|le|la|l') ?(?:logiciel|appli(?:cation)?|programme|raccourci)"
    r"(?: (?:sur|sous) windows(?: [0-9]+)?)?(?:[, ]+(?:dis[- ]moi |explique[- ]moi )?comment faire)?$")
_AIDE_ACCENT = re.compile(
    r"^(?:est-ce que )?(?:tu (?:peux|sais)|peux-tu|sais-tu|vous pouvez|pouvez-vous) "
    r"(?:parler (?:avec |sans )?(?:(?:un|son|mon|l') ?)?accent|(?:changer|imiter|prendre) "
    r"(?:ton |mon |un |l'|son |d')accent)(?: (?:quebecois|francais|anglais|canadien))?$")


_AIDE_CLAUDE = re.compile(
    r"(?=.*\bclaude\b)(?=.*\b(?:reconnect\w*|connect\w*|connexion|deconnect\w*|relier|autorisation)\b)"
    r".*\b(?:aide\w*|guide\w*|explique\w*|impossible|echec|probleme|deja|comment me|je n'arrive|ne marche pas)\b")
_AIDE_MICRO = re.compile(
    r"(?=.*\bmicro(?:phone)?\b(?![- ]ondes))"
    r".*\b(?:aide\w*|guide\w*|depann\w*|probleme|comment (?:regler|activer|configurer|reparer))\b")


def reecrire(texte):
    """("relancer", phrase connue) ou ("dire", réponse), ou None si la phrase ne concerne pas ce module."""
    t = _propre(texte)
    if not t or len(t) > 160:
        return None
    guide = _sans_politesse(_sa(t)) if "nom" in t or "accent" in t else ""
    if _AIDE_RENOMMER_APPLI.fullmatch(guide):
        return ("dire", "Pour changer le nom affiché sur le Bureau Windows, sélectionner le raccourci de "
                "l’application, appuyer sur F2, écrire le nouveau nom puis valider avec Entrée. "
                "Seul le raccourci change de nom. Ne pas renommer le fichier du programme.")
    if _AIDE_ACCENT.fullmatch(guide):
        return ("dire", "Je peux changer de voix entre Henri et Denise et ajuster mon débit. "
                "Je ne peux pas imiter un accent à la demande.")
    if "claude" in t and _AIDE_CLAUDE.match(_sa(t)):
        return ("dire", "Claude Code a sa propre connexion, même si l’application Claude est ouverte. "
                "Dans mes réglages, aller dans Assistants puis Connecter mon compte. "
                "Autoriser Claude Code dans le navigateur avec le compte existant. Si rien ne s’ouvre, "
                "lancer « claude auth login --claudeai » dans le Terminal Windows. "
                "Si le compte est déjà relié, relancer Jarvis puis tester une question.")
    if "micro" in t and _AIDE_MICRO.match(_sa(t)):
        # Une question de panne doit conserver le diagnostic réel du signal.
        # Ce chemin ne fait que lire les mesures, sans ouvrir de fenêtre.
        import jarvis_commandes_base as base
        if base._ENTREE_AUDIO.search(t) and (base._PANNE_ENTREE.search(t) or base._NIVEAU_ENTREE.search(t)):
            diagnostic = base.commande_choix_micro(t)
            if diagnostic:
                if "faible" in diagnostic:
                    return ("dire", diagnostic)
                return ("dire", diagnostic + " Pour sélectionner une autre entrée, écrire « change de micro ».")
        return ("dire", "Dans les paramètres Windows, ouvrir Système puis Son. Sous Entrée, "
                "sélectionner le bon micro et vérifier que la jauge bouge en parlant. "
                "Vérifier aussi l’accès des applications de bureau au microphone dans les paramètres "
                "de confidentialité. Dans Jarvis, écrire « change de micro » pour choisir la bonne entrée.")
    tel_quel = str(texte or "").replace("’", "'").lower().strip(" .!?;:,")
    t = t.replace("ajour", "à jour").replace(" a jour", " à jour")
    for fonction in (_musique, _voix):
        r = fonction(t)
        if r and r != tel_quel:            # « jarvis, mets de la musique » : la phrase sans « jarvis » repasse
            return ("relancer", r)
    r = _couleur(t)
    if r and r != ("relancer", tel_quel):       # « mets-toi en vert » est déjà la phrase connue
        return r
    if _CPU.search(t) and len(t.split()) <= 10:
        return ("relancer", "analyse mon pc")
    if _FERMES_MICRO.match(t):
        return ("relancer", "ferme le micro")
    m = _BRANCHE_MICRO.match(t)
    if m:
        reste = m.group("reste")
        return ("relancer", "change de micro" if re.search(r"\b(?:casque|usb|webcam|cam[ée]ra|autre|bluetooth)\b", reste)
                else "rallume le micro")
    if _A_JOUR.match(t):
        return ("relancer", "est-ce que tu es à jour")
    if _PARLE_DE_TOI.match(t):
        return ("relancer", "présente-toi")
    if _PARLER_SANS_TAPER.match(t):
        return ("relancer", "comment te parler")
    if _ASSISTANTS.match(t):
        return ("relancer", "ouvre la page assistants des réglages")
    if _REGLAGES.match(t):
        return ("relancer", "ouvre tes réglages")
    if _OLLAMA.search(t) and _OLLAMA_DEMANDE.search(t) and len(t.split()) <= 14:
        return ("ollama", "ouvre la page assistants des réglages")
    m = _PLUS_TITRE.match(t)
    if m:
        ancien = (m.group("t") or m.group("t2") or "").strip(" -'")
        return ("titre", ancien[:1].upper() + ancien[1:])
    m = _VEUX_TITRE.match(t)
    if m:
        return ("relancer", "appelle-moi " + m.group("t").strip(" -'"))
    if _TUTOIE.match(t):
        return ("relancer", "tutoie-moi")
    if _VOUVOIE.match(t):
        return ("relancer", "vouvoie-moi")
    if _APPEL.match(t):
        return ("dire", "Je ne peux pas passer d'appel téléphonique : je n'ai pas de téléphone relié à ce PC.")
    r = _reecrire2(t, tel_quel, texte)
    return None if r == ("relancer", tel_quel) else r     # déjà la phrase connue : rien à réécrire


def _reecrire2(t, tel_quel, texte):
    m = _OUVRE_MAL_ECRIT.match(t)
    if m:
        reste = m.group("reste").replace("cepc", "ce pc").replace("telechargement", "téléchargements")
        reste = re.sub(r"\btéléchargementss\b", "téléchargements", reste)
        juste = "ouvre " + reste
        return reecrire(juste) or ("relancer", juste)     # « ouver cepc » -> « ouvre ce pc », qui a sa propre réponse
    if _CE_PC.match(t):
        return ("ce_pc", "")
    if _GMAIL.match(t):
        return ("relancer", "ouvre gmail")
    if _MESSAGES.match(t):
        return ("relancer", "est-ce que j'ai des nouveaux mails")
    if _MON_PRENOM.match(t):
        return ("prenom", "")
    m = _PLUS_TITRE_LONG.search(t)
    if m:
        nouveau = (m.group("nouveau") or "").strip(" -'")
        if nouveau and not nouveau.startswith("["):
            return ("relancer", "appelle-moi " + nouveau)
        ancien = m.group("ancien").strip(" -'")
        return ("titre", ancien[:1].upper() + ancien[1:])
    if _TUTOIE2.search(t) and len(t.split()) <= 12 and "vouvoie-moi" not in t:
        return ("relancer", "tutoie-moi")
    if _MICRO_PAS.search(t) and len(t.split()) <= 14:
        return ("relancer", "change de micro")
    if _CHATGPT.search(t) and len(t.split()) <= 14 and re.search(
            r"\b(?:connect\w*|branch\w*|utilis\w*|possible|comme ia|install\w*|passe\w*|avec|active\w*|mets|met)\b", t):
        return ("chatgpt", "ouvre la page assistants des réglages")
    if _REACTEUR.match(t):
        return ("reacteur", "")
    if _BATTERIE.search(t) and len(t.split()) <= 14 and not re.search(r"\b(?:capteurs?|d[ée]tecteurs?|sondes?)\b", t):
        return ("relancer", "état de la batterie")
    r = _reecrire3(t)
    if r:
        return r
    reste = _apres_jarvis(texte)
    if reste and _propre(reste) != t:
        return reecrire(reste) or ("relancer", reste)
    return None


def _relier_claude(relancer):
    """04/12/2026 (« Comment associer Jarvis avec le Claude », 4 PC avec Claude installé mais pas relié) :
    Claude installé -> la page de connexion s'ouvre dans le navigateur ; sinon -> la page Assistants des réglages."""
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():       # enfant ou invité : les règles des réglages s'appliquent
            return relancer("ouvre tes réglages") if relancer else None
    except Exception:
        return "Impossible de vérifier les droits du profil pour connecter Claude."
    try:
        import jarvis_claude_reglages as CR
        if CR.installe():
            if CR.connecte(delai=8):
                CR.noter_session(True)
                return _tu("Claude Code est déjà relié à ton compte. Si Claude ne répond pas, relance Jarvis.",
                           "Claude Code est déjà relié à votre compte. Si Claude ne répond pas, relancez Jarvis.")
            import threading as _th
            import jarvis_profils
            origine = jarvis_profils.actif()
            def relier():
                def interdit():
                    return jarvis_enfant.actif() or jarvis_extras.invite() or jarvis_profils.actif()!=origine
                try:
                    ok, message = CR.connecter(interdit)
                except Exception:
                    ok = False
                if not interdit():
                    import jarvis_claude
                    message = ("Claude Code est relié." if ok else
                               "Je n’ai pas pu confirmer la connexion de Claude Code. "
                               "Ouvre mes réglages, puis Assistants et Connecter mon compte pour voir les étapes.")
                    jarvis_claude.point_pret.put((message, not ok))
            _th.Thread(target=relier, daemon=True, name="connecter-claude").start()
            return ("Je lance la connexion de Claude Code. Si le navigateur s’ouvre, autoriser "
                    "Claude Code avec le compte existant. Sinon, aller dans mes réglages, "
                    "Assistants, puis Connecter mon compte pour vérifier la connexion.")
    except Exception as erreur:
        print("Relier Claude :", type(erreur).__name__)
        return "Impossible de vérifier Claude Code. Dans mes réglages, consulter la page Assistants."
    if relancer is None:
        return None
    _local.profondeur = 1
    try:
        reponse = relancer("ouvre la page assistants des réglages")
    finally:
        _local.profondeur = 0
    if not reponse:
        return None
    return _tu("Claude n'est pas encore installé : la page Assistants de mes réglages permet de l'ajouter, puis de le "
               "relier à ton compte. ", "Claude n'est pas encore installé : la page Assistants de mes réglages permet de "
               "l'ajouter, puis de le relier à votre compte. ") + str(reponse)


def commande(texte, relancer=None):
    """La réponse de Jarvis, ou None. relancer(phrase) fait traiter la phrase connue par les commandes habituelles."""
    if getattr(_local, "profondeur", 0):
        return None                                   # pas de boucle : la phrase réécrite ne repasse pas ici
    r = reecrire(texte)
    if not r:
        return None
    genre, valeur = r
    if genre == "dire":
        return valeur
    if genre == "titre":
        return _plus_de_titre(valeur)
    if genre == "prenom":
        prenom = _prenom()
        import jarvis_caractere
        tu = not jarvis_caractere.vouvoie()
        if prenom:
            return f"Tu t'appelles {prenom}." if tu else f"Vous vous appelez {prenom}."
        return ("Je ne connais pas encore ton prénom : dis par exemple « appelle-moi Paul »." if tu else
                "Je ne connais pas encore votre prénom : dites par exemple « appelle-moi Paul ».")
    if genre == "reacteur":
        try:
            import jarvis_enfant
            import jarvis_extras
            restreint = jarvis_enfant.actif() or jarvis_extras.invite()
        except Exception:
            restreint = False
        if restreint:                       # enfant ou invité : les règles habituelles des réglages s'appliquent
            return relancer("ouvre tes réglages") if relancer else None
        try:
            import jarvis_demandes
            if jarvis_demandes._ouvrir_reglages("Apparence"):
                return ("J'ouvre mes réglages, page Apparence : c'est là que se règle le réacteur. "
                        "Autre moyen : un clic droit sur le réacteur ouvre son menu.")
        except Exception:
            pass
        return None
    if genre == "ce_pc":
        try:
            import os
            os.startfile("shell:MyComputerFolder")
            return "J'ouvre « Ce PC »."
        except Exception:
            return None
    if genre == "claude":
        return _relier_claude(relancer)
    if relancer is None:
        return None
    _local.profondeur = 1
    try:
        reponse = relancer(valeur)
    finally:
        _local.profondeur = 0
    if not reponse:
        return None
    if genre == "chatgpt":
        return ("ChatGPT peut me servir d'assistant : choisis « ChatGPT (OpenAI) » dans la page Assistants IA de mes réglages. "
                "Attention, il est payant à l'usage, séparé de l'abonnement ChatGPT ; Gemini et Groq ont une offre gratuite. "
                + str(reponse))
    if genre == "ollama":
        return ("Pour que je réponde avec Ollama, choisis « Ollama (sur ton PC, gratuit) » dans la page Assistants IA "
                "de mes réglages : Ollama doit être installé et ouvert sur ce PC. " + str(reponse))
    return reponse
