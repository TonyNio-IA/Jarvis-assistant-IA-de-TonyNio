# -*- coding: utf-8 -*-
"""
JARVIS - compréhension élargie (28/11/2026).

Né des rapports d'utilisateurs sans Claude : « un plus un ça fait quoi », « ferme-toi », « ouvre une
YouTube », « entre sur Google », « je suis né le… » restaient sans réponse. Deux parties :

1. normaliser(t) : la phrase dite autrement est ramenée à une forme que les commandes connaissent déjà
   (« un plus un ça fait quoi » -> « un plus un », « you tube » -> « youtube », « éteint toi » -> « éteins-toi »,
   « entre sur Google » -> « ouvre google »...). Appelée par jarvis_commandes._propre : sert à tout le monde.
2. repondre(textes, propre, demander_confirmation) : de nouvelles demandes que Jarvis traite lui-même
   (problèmes de pommes, « répète après moi », date de naissance, « au revoir », « ferme-toi »...), et, seulement
   quand ni Claude ni un autre assistant n'est là, des réponses de conversation (« non », phrase coupée,
   « as-tu DeepSeek ? ») au lieu de « cette demande a besoin de Claude ».
Tout est local, rien n'est envoyé.
"""
import datetime
import re
import time

# ---------------------------------------------------------------- 1. normalisation

_NOMBRES_MOTS = (r"\d+(?:[.,]\d+)?|zéro|un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|treize|"
                 r"quatorze|quinze|seize|vingt|trente|quarante|cinquante|soixante|cent|mille")
_SITES = r"youtube|google|netflix|gmail|facebook|instagram|twitter|tiktok|amazon|spotify|twitch|wikip[ée]dia|deezer|discord"

_VERBES_QUE_TU = {"ouvre": "ouvre", "ouvres": "ouvre", "lance": "lance", "lances": "lance", "ferme": "ferme", "fermes": "ferme",
                  "mette": "mets", "mettes": "mets", "mets": "mets", "cherche": "cherche", "cherches": "cherche",
                  "joue": "joue", "joues": "joue", "affiche": "affiche", "affiches": "affiche", "monte": "monte",
                  "baisse": "baisse", "coupe": "coupe", "dise": "dis", "dises": "dis", "donne": "donne", "donnes": "donne",
                  "fasse": "fais", "fasses": "fais", "éteigne": "éteins", "éteignes": "éteins", "allume": "allume"}

_GARDE_LA = {"est", "es", "suis", "sont", "êtes", "sommes", "était", "c'est", "pas", "plus", "par", "de", "jusque", "ici", "et", "ou", "y",
             "ça", "ca", "cela", "ce", "celui", "celle", "ceux", "celles", "le", "la", "les", "mets", "met", "pose", "va", "reste",
             "viens", "passe", "range", "laisse", "là", "oh", "ah", "eh", "hé", "ho"}


def _sans_la(m):
    """Le « là » final est retiré, sauf quand il veut dire « ici » ou « présent » (« tu es là », « mets-le là », « par là »)."""
    mots = re.findall(r"[\w']+", m.group(1))
    if len(mots) < 2 or mots[-1] in _GARDE_LA or m.group(1).rstrip().endswith("-"):
        return m.group(0)
    return m.group(1) + m.group(2)


_REGLES = [
    # salutations : « bon soir », « bon jour » -> bonsoir, bonjour ; « allo », « alo », « hello », « coucou » -> salut
    (re.compile(r"^(\W*(?:jarvis\W+)?)bon[\s-]+(soir|jour)((?:\W+jarvis)?\W*)$"), r"\1bon\2\3"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:allo|alo|allô|alô|hello|hallo|coucou|hey)((?:\W+jarvis)?\W*)$"), r"\1salut\2"),
    # « c est », « cest » tapés vite
    (re.compile(r"\bc\s?est\b"), "c'est"),
    # « je voudrais que tu ouvre YouTube » (indicatif ou subjonctif, avec ou sans « s ») : l'ordre direct
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:j'aimerais|je voudrais|je veux|je souhaite|tu veux bien) (?:bien )?que tu ("
                + "|".join(sorted(_VERBES_QUE_TU, key=len, reverse=True)) + r")\b"),
     lambda m: m.group(1) + _VERBES_QUE_TU[m.group(2)]),
    # « mets la musique plus fort » : le volume, pas une chanson qui s'appelle « plus fort »
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:mets|met|monte) (?:la musique|le son|le volume|la radio)(?: un peu| beaucoup)? plus fort\W*$"), r"\1monte le son"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:mets|met|baisse) (?:la musique|le son|le volume|la radio)(?: un peu| beaucoup)? moins fort\W*$"), r"\1baisse le son"),
    # « aide-moi », « tu sers à quoi », « tu fais quoi » (seuls) : ce que Jarvis sait faire
    (re.compile(r"^\W*(?:jarvis\W+)?(?:aide-moi|aide moi|aide|tu sers à quoi|à quoi tu sers|a quoi tu sers|tu fais quoi|"
                r"qu'est-ce que tu fais|que fais-tu|tu peux faire quoi|qu'est-ce que tu peux faire|quelles sont tes fonctions)(?:\W+jarvis)?\W*$"),
     "qu'est-ce que tu sais faire"),
    # YouTube mal écrit ou mal entendu
    (re.compile(r"\byou ?tub(?:e|es)?\b|\byoutu ?be\b|\byou tube\b"), "youtube"),
    # « éteint toi », « ferme toi », « réveil toi » : l'impératif bien écrit
    (re.compile(r"\b(?:éteint|eteint|éteins|eteins|étends)[- ]toi\b"), "éteins-toi"),
    # 12/12/2026 (rapports) : « étteint toi », « étein toi », « j'éteins toi » restaient sans réponse
    (re.compile(r"(?:\bj'|\bje |\b)(?:é|e)tt?ein(?:t|ts|s|d|ds)?[- ]toi\b"), "éteins-toi"),
    # « tu peux parler plus fort ? » : le volume (pas le mode nuit)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:est-ce que )?(?:tu peux|tu pourrais|peux-tu|pourrais-tu|vous pouvez|pouvez-vous)"
                r"\s+parler\s+(?:un peu\s+)?(plus|moins) fort\b.*$"), r"\1parle \2 fort"),
    # 12/12/2026 (Drive) : fautes d'écriture vues dans les rapports
    (re.compile(r"\bl'?heur\b"), "l'heure"),                                   # « done moi lheur », « regle l'heur »
    (re.compile(r"^(\W*(?:jarvis\W+)?)don(?:e|ne|nes)[- ]moi\b"), r"\1donne-moi"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)r[eè]gles? (?:l'heure|la date|la date et l'heure|l'horloge)\W*$"),
     r"\1ouvre date et heure"),
    (re.compile(r"\b(?:gem[ei]n[iy]e?|gimini|jemini|gemeni)\b"), "gemini"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:instal|installe|instale|install)\s+(?=gemini\b)"), r"\1installe "),
    (re.compile(r"^(\W*(?:jarvis\W+)?)branch(?:e|es)? (?:du |de |le )?mini\W*$"), r"\1branche gemini"),
    # « continue la musique de Spotify », « fais jouer Spotify » : la lecture reprend (touche lecture)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:continue|reprends|relance|remets)\s+(?:la musique|la lecture|le morceau)\s+"
                r"(?:de|sur|dans)\s+(?:spotify|deezer)\W*$|^(\W*(?:jarvis\W+)?)fais jouer (?:spotify|deezer)\W*$"),
     "reprends la musique"),
    # 13/12/2026 (Drive, lecture de toutes les conversations) :
    # OBS : « allume obs », « ouvres bess », « ouvre o b s » (PC 4b5f3a, cinq essais sans succès)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:allume|allumes|d[ée]marre|mets en route)\s+(?:le logiciel |l'application )?o\.? ?b\.? ?s\b"), r"\1ouvre obs"),
    (re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|lance))s?\s+(?:bess|obesse|aubesse|o\.? b\.? s\.?|au b s)\W*$"), r"\1 obs"),
    # écrit au clavier sans apostrophe : « tu ne m entends pas », « tu m entend pas », « micoro »
    (re.compile(r"\b(tu|vous) (ne |n')?m ?'? ?(?:entends?|antends?|entend)\b"), r"\1 \2m'entends"),
    (re.compile(r"\bmi[ck]o?ro\b|\bmicoro\b|\bmirco\b"), "micro"),
    (re.compile(r"\bmode (?:enfent|enfan|anfant|enfants)\b"), "mode enfant"),
    (re.compile(r"\banal[ay]{1,3}se\b"), "analyse"), (re.compile(r"\br[ée]sul(?:ats?|tas?)\b"), "résultats"),
    (re.compile(r"\bfai[st] de la pl[ea]ce\b"), "fais de la place"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)[nm][èeé]t[èeé]o(\W*)$"), r"\1météo\2"),
    # « ouvre le fichier telechargement » : le dossier Téléchargements
    (re.compile(r"\b(?:le |les |mon |mes )?(?:fichiers?|dossiers?) (?:de |des )?t[eé]l[eé]chargements?\b"), "le dossier téléchargements"),
    # « ouvre tes paremetre », « ouvre t'es paramètre » : les réglages de Jarvis
    (re.compile(r"\b(?:t'es|tes|tais)\s+(?:par[ae]m[eè]t?res?|param[eè]tres?|parametre|reglages?|réglages?|configurations?)\b"), "tes paramètres"),
    (re.compile(r"\bfermes?[- ]toi\b"), "ferme-toi"),
    (re.compile(r"\b(?:réveil|réveille|reveil|reveille)s?[- ]toi\b"), "réveille-toi"),
    (re.compile(r"\btai[st][- ]toi\b"), "tais-toi"),
    # « ouvre une YouTube », « lance le Netflix » : sans l'article devant un site connu
    (re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|lance|mets|affiche))\s+(?:une?|le|la|l')\s*(?=(?:" + _SITES + r")\b)"), r"\1 "),
    # « va sur YouTube », « vra YouTube » (mal entendu) : ouvre YouTube
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:vra|va|vas|aller|allez|on va)(?: sur)?\s+(?=(?:" + _SITES + r")\W*$)"), r"\1ouvre "),
    # « ouvre YouTube sur la chaîne de X » : la chaîne cherchée sur YouTube
    (re.compile(r"^\W*(?:jarvis\W+)?(?:ouvre|ouvres|mets|lance|va sur|affiche)\b.*\byoutube\b.*?\b(?:la |une )?cha[iî]nes? "
                r"(?:youtube )?(?:de |d'|du |des )?(.+?)\W*$"), r"cherche \1 sur youtube"),
    # « entre / va sur Google », « ouvre le navigateur sur Google », « sur cette page Edge je voudrais que tu entres sur Google »
    (re.compile(r"^.*\b(?:entre|entres|entrer|aller|va|vas|ailles|ouvre|ouvres|ouvrir|rends-toi|aille)\s+sur\s+google\W*$"), "ouvre google"),
    (re.compile(r"^\W*(?:jarvis\W+)?ouvre (?:le navigateur|internet|chrome|edge|firefox) sur google\W*$"), "ouvre google"),
    # « envoie le navigateur », « on ouvre le navigateur » (mal entendus de « ouvre le navigateur »)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:envoie|on voit|on ouvre|ouvrons|ouvert)\s+(?=(?:le navigateur|internet)\W*$)"), r"\1ouvre "),
    # « ouvre les dossiers », « ouvre mes dossiers » : l'explorateur ; « les dossiers du bureau » : le bureau
    (re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|lance|affiche))\s+(?:les |mes |le |un )?(?:dossiers?|fichiers?)\s*(?:v?du|de mon|sur le|sur mon)\s+bureau\W*$"),
     r"\1 le bureau"),
    (re.compile(r"^(\W*(?:jarvis\W+)?(?:ouvre|lance))\s+(?:les |mes )(?:dossiers|fichiers)\W*$"), r"\1 l'explorateur"),
    # 2.17 (corpus D) : « affiche / montre mes fichiers » devenait « affiche l'explorateur », que personne ne comprenait
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:affiche|montre)(?:-moi| moi)?\s+(?:les |mes )(?:dossiers|fichiers)\W*$"),
     r"\1ouvre l'explorateur"),
    # 2.17 (corpus E) : « j'aimerais aller sur YouTube », « j'ai besoin de la calculette » partaient à l'IA (sites et outils
    # connus seulement : « je voudrais aller sur Mars » reste une conversation)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:(?:j'aimerais|je voudrais|je veux|je souhaite)(?: bien)? |j'ai envie d')(?:aller|passer) sur "
                r"((?:youtube|google|netflix|facebook|instagram|tiktok|twitter|amazon|leboncoin|gmail|outlook|wikipédia|wikipedia|"
                r"twitch|spotify|deezer|discord|whatsapp|linkedin|internet)(?:\.\w{2,3})?)(?:\s+(?:stp|s'il te plaît))?\W*$"),
     r"\1ouvre \2"),
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:j'ai besoin|il me faut|il me faudrait)(?: de| d')?\s*(?:la |le |l'|du )?"
                r"(calculatrice|calculette|bloc-notes|bloc notes|explorateur(?: de fichiers)?|paint|gestionnaire des tâches)"
                r"(?:\s+(?:stp|s'il te plaît))?\W*$"), r"\1ouvre \2"),
    # « chante la chanson X » : Jarvis ne chante pas, il la met
    (re.compile(r"^\W*(?:jarvis\W+)?(?:tu peux |peux-tu |est-ce que tu peux )?chante[rsz]?(?:-moi| moi)?\s+(?:la chanson |le morceau |le titre )"
                r"(?!$)(.+?)\W*$"), r"mets la chanson \1"),
    # « vouvoie-moi » dit autrement (« je veux que tu me vouvoies », « je me vouvoie » mal entendu)
    (re.compile(r"^(?!.*\b(?:ne|n'|arrête|arrete|plus|pas)\b).*\b(?:me |je me )vouvoi(?:e|es|er|ent)\b.*$"), "vouvoie-moi"),
    (re.compile(r"^.*\b(?:arrête|arrete|cesse)\s+de\s+me\s+vouvoyer\b.*$|^.*\bne me vouvoie (?:plus|pas)\b.*$"), "tutoie-moi"),
    # relier sa boîte mail (« je voudrais relier mon compte Hotmail à toi »)
    (re.compile(r"^(?!.*\b(?:navigateur|internet|chrome|edge|firefox|brave|opera|sur le web|sur le site)\b).*\b(?:relie|relier|relies|connecte|connecter|ajoute|ajouter|lie|lier|associe|associer|branche|brancher)\b"
                r"(?:(?!\b(?:et|puis|envoie|écris)\b).)*\b(?:mes mails|ma boîte mail|ma boite mail|mon (?:compte |adresse )?(?:mail|e-mail|email|"
                r"hotmail|outlook|gmail|yahoo|orange|free|sfr|laposte|icloud|live|messagerie))\b.*$"), "relie mes mails"),
    # « est-ce que la mise à jour est terminée » (de Jarvis, pas de Windows)
    (re.compile(r"^(?!.*\bwindows\b).*\b(?:la|ta|ma) mise à jour (?:est|a|s'est|elle)\b.*\b(?:termin\w*|fini\w*|faite|passée?|install\w*)\b.*$"),
     "est-ce que tu es à jour"),
    # ---- 2.17 (jeu G) : façons de parler ramenées à la forme que les commandes connaissent déjà ----
    # « c'est trop fort là », « il est quelle heure là » : le « là » de fin de phrase ne dit rien (sauf « tu es là », « mets-le là »…)
    (re.compile(r"^(.*[^\s,]),?\s+là(\W*)$"), lambda m: _sans_la(m)),
    # « j'entends rien », « j'entends rien, monte » : le « ne » avalé à l'oral
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:j'entends|on entend|on n'entend|je n'entends) (?:plus rien|rien du tout|rien|pas bien|pas)"
                r"(?:\W+(?:monte[sz]?|augmente[sz]?|mets? plus fort)(?: un peu)?(?: le son| le volume)?)?(\W*)$"), r"\1je n'entends rien\2"),
    # « passe à la suivante », « mets la précédente » : la chanson, pas une recherche du mot « suivante »
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:(?:(?:re)?passe[rz]? à|reviens à|(?:re)?mets?|(?:re)?met|(?:re)?joue[rz]?|envoie|(?:re)?lance) )?la (suivante|pr[ée]c[ée]dente)(\W*)$"),
     lambda m: m.group(1) + "chanson " + ("suivante" if m.group(2) == "suivante" else "précédente") + m.group(3)),
    # « la fenêtre d'avant », « l'onglet d'après », « la chanson d'après » : précédent / suivant
    (re.compile(r"\b(la (?:chanson|musique|piste|fen[êe]tre|page|vid[ée]o)) d'(avant|apr[èe]s)\b(?! (?:toi|moi|lui|elle|nous|vous|eux|elles|ce|cette|ces|les?|la|l'|mon|ma|mes|ton|ta|tes|son|sa|ses)\b)"),
     lambda m: m.group(1) + (" précédente" if m.group(2) == "avant" else " suivante")),
    (re.compile(r"\b(l'onglet|le (?:morceau|titre|[ée]pisode)) d'(avant|apr[èe]s)\b(?! (?:toi|moi|lui|elle|nous|vous|eux|elles|ce|cette|ces|les?|la|l'|mon|ma|mes|ton|ta|tes|son|sa|ses)\b)"),
     lambda m: m.group(1) + (" précédent" if m.group(2) == "avant" else " suivant")),
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:passe[rz]?|va|retourne[rz]?) (?:à|a|sur) (la fen[êe]tre (?:précédente|suivante))(\W*)$"),
     lambda m: m.group(1) + ("reviens à " if "préc" in m.group(2) else "passe à ") + m.group(2) + m.group(3)),
    # « tu me dis quand ça fait un quart d'heure » : un minuteur
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:tu me dis|dis(?:[- ]moi)?|tu me pr[ée]viens|pr[ée]viens(?:[- ]moi)?|tu m'avertis|avertis(?:[- ]moi)?|tu me signales?|signale(?:[- ]moi)?) "
                r"(?:quand|lorsque|d[èe]s que) (?:ça|ca|cela) (?:fait|fera) (?=\d|(?:un|une|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quinze|vingt|trente|"
                r"quarante|cinquante|soixante)\b)"), r"\1préviens-moi dans "),
    # « fais-moi penser à appeler le dentiste demain matin » : un rappel
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:fais[- ]moi|tu me fais|faudra me faire|il faut me faire|pense à me faire|tu peux me faire) penser "
                r"(?:à |a |de |d')(?=\w+(?:er|ir|re|oir)\b)"),
     lambda m: m.group(1) + "rappelle-moi d" + ("'" if m.string[m.end():m.end() + 1] in "aeiouyhéèêàâîôû" else "e ")),
    (re.compile(r"^(\W*(?:jarvis\W+)?(?:c'est|le son est|la musique est|t'es|tu parles) (?:beaucoup |vraiment |bien )?trop (?:fort|bas|vite)e?) l[aà]\W*$"), r"\1"),
    # 2.23 (n° 182) : « n'oublie pas de me rappeler… », « il faut que tu me rappelles… », « tu peux me rappeler de… » : un rappel
    # (avant : rangé dans les souvenirs, rien ne sonnait)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:n'oublie(?:z)? (?:pas|surtout pas) (?:de |d')|oublie(?:z)? pas (?:de |d')|(?:pense|pensez) (?:à|a) |"
                r"(?:est-ce que )?(?:tu peux|tu pourrais|vous pouvez|vous pourriez) |(?:peux|pourrais)-tu |(?:pouvez|pourriez)-vous |"
                r"(?:il )?(?:faut|faudra|faudrait) (?:absolument )?que tu |je veux que tu |je voudrais que tu |j'aimerais que tu )"
                r"(?:me|m')\s*(?:rappeler|rappelles?|pr[ée]venir|pr[ée]viennes?|avertir|avertisses?|dire de|dises de|faire penser (?:à|a|au)|fasses penser (?:à|a|au)) ?"
                r"(?!(?:de )?(?:ce|cette|ces|toi|lui|elle|quand|si)\b)(?=\S)"),
     lambda m: m.group(1) + "rappelle-moi " + (
         "de " if m.group(0).rstrip().endswith((" dire de", "dises de")) else
         "de ne pas oublier " if re.match(r"(?:les?|la|mon|ma|mes|une?|au|notre|nos) |l'", m.string[m.end():]) else "")),
    # « trouve-moi le site des impôts » : l'ouvrir
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:trouve|montre)(?:[- ]moi)? le site (?=(?:de |des |du |d'|de la |de l'))"), r"\1ouvre le site "),
    # « arrête de m'écouter » : couper le micro (avec une durée, rien : la coupure existante ne sait pas se rallumer seule)
    (re.compile(r"^(\W*(?:jarvis\W+)?)(?:arr[êe]te|cesse) de (?:m'|nous )[ée]couter(\W*)$"), r"\1arrête d'écouter\2"),
]


# calculs : « un plus un ça fait quoi », « c'est un plus un », « et deux fois trois ? » (seulement s'il y a une opération)
_OPERATION = re.compile(r"(?:" + _NOMBRES_MOTS + r")\s+(?:plus|moins|fois|divisé|multiplié|x|×|\*|\+)\s+(?:par\s+)?(?:" + _NOMBRES_MOTS + r")\b")
_CALCUL = [
    (re.compile(r"[\s,]*(?:ça|ca|sa|ce|cela)\s+(?:fait|font|donne|vaut|égale?)\s*(?:quoi|combien)?\W*$"), ""),
    (re.compile(r"[\s,]*(?:égal|égale|egal|egale|font|fait)\s+(?:combien|quoi)\W*$"), ""),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:c'est|et|alors|dis-moi|dis moi)\s+(?=(?:" + _NOMBRES_MOTS + r")\b)"), ""),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:a|à|ah)\s+(?=(?:plus|moins|fois)\s)"), "un "),          # « A plus un » (« un » mal entendu)
]
_ET = re.compile(r"^(\W*(?:jarvis\W+)?(?:combien (?:font|fait|ça fait|ca fait)|calcule|ça fait combien)\s+(?:" + _NOMBRES_MOTS +
                 r"))\s+et\s+(?=(?:" + _NOMBRES_MOTS + r")\W*$)")
_CARRE = re.compile(r"^\W*(?:jarvis\W+)?((?:" + _NOMBRES_MOTS + r")\s+au\s+(?:carré|carre|cube))\W*$")


_MARQUE_CORRECTION = re.compile(r"^(\W*(?:jarvis\W+)?(?:(?:ah|euh|mais|oh)\s+)?(?:non(?:\W+non)?|en fait(?:\W+non)?|finalement)\W+)(\S.*)$")


def normaliser(t):
    """Comme _normaliser. 2.17 : si la phrase entière ne change pas et commence par une marque de correction
    (« non, la précédente », « en fait la suivante »), c'est ce qui suit la marque qui est ramené à une forme connue."""
    resultat = _normaliser(t)
    if resultat != t:
        return resultat
    m = _MARQUE_CORRECTION.match(t)
    if m:
        reste = _normaliser(m.group(2))
        if reste != m.group(2):
            return m.group(1) + reste
    return resultat


def _normaliser(t):
    """La phrase (déjà en minuscules) ramenée à une forme connue. Inchangée si aucune règle ne s'applique,
    ou s'il ne resterait rien."""
    avant = t
    for motif, remplacement in _REGLES:
        t = motif.sub(remplacement, t)
    t = _ET.sub(r"\1 plus ", t)                        # « combien font 7 et 5 »
    t = _CARRE.sub(r"combien font \1", t)              # « trois au carré »
    if _OPERATION.search(t) or re.match(r"^\W*(?:jarvis\W+)?(?:a|à|ah)\s+(?:plus|moins|fois)\s", t):
        for motif, remplacement in _CALCUL:
            t = motif.sub(remplacement, t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    return t if t.strip(" ,.!?") else avant


# ---------------------------------------------------------------- 2. nouvelles réponses

_perroquet = {"jusqua": 0.0}
_veille = {"demandee": False}


def perroquet(textes):
    """« Répète après moi » vient d'être demandé : la phrase suivante est répétée telle quelle."""
    if time.time() > _perroquet["jusqua"]:
        return None
    _perroquet["jusqua"] = 0.0
    phrase = next((x for x in textes if x and x.strip()), "")
    phrase = re.sub(r"^\W*jarvis\W+", "", phrase.strip()).strip()
    return phrase or None


def prendre_veille():
    """Vrai une fois après « ferme-toi », « au revoir »... : la conversation s'arrête, Jarvis repasse en veille."""
    if _veille["demandee"]:
        _veille["demandee"] = False
        return True
    return False


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


def _tu(tu, vous):
    return vous if _vous() else tu


def _sans_aide():
    """Vrai si ni Claude ni un autre assistant ne peut répondre (et pas en mode enfant ou invité)."""
    try:
        import jarvis_local
        if jarvis_local._claude_installe():
            return False
    except Exception:
        return False
    try:
        import jarvis_assistants
        if jarvis_assistants.utilisable_maintenant():
            return False
    except Exception:
        pass
    try:
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():
            return False
    except Exception:
        pass
    return True


# --- problèmes de tous les jours : « Jean a 3 pommes, il en mange 2, combien en reste-t-il ? »
_VALEURS = {"zéro": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
            "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
            "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "cent": 100}
_N = r"(\d+|" + "|".join(_VALEURS) + r")"
_MOINS = r"(?:mang\w*|donn\w*|perd\w*|perdu|vend\w*|vendu|utilis\w*|offert|offre|offr\w*|cass\w*|jet\w*|enl[eè]v\w*|retir\w*|prend\w*|pris|bu|boit|boiv\w*|dépens\w*|tomb\w*|fait tomber|égar\w*|egar\w*)"
_PLUS = r"(?:achet\w*|re[çc]oi\w*|re[çc]u|gagn\w*|trouv\w*|ramass\w*|cueill\w*|ajout\w*|obtien\w*|obtenu)"
_PROBLEME = re.compile(r"\b(?:a|ai|as|avait|avais|avons|avez|ont|possède|possede)\s+" + _N + r"\s+(\w+).*?\b(" + _MOINS + r"|" + _PLUS + r")\b(?:\s+(?:en|lui|leur|à \w+))?\D*?" + _N +
                       r".*\bcombien\b")


def _nombre(mot):
    return int(mot) if mot.isdigit() else _VALEURS.get(mot)


_ARGENT = re.compile(r"\bj'ai\s+" + _N + r"\s+(euros?|€|dollars?|francs?)\b.*?\b(?:j'achète|j'achete|je paie|je paye|je dépense|"
                     r"je depense|je donne|je perds|ça coûte|ca coute|qui coûte|qui coute|à|a)\b\D*?(\d+|(?:" + "|".join(_VALEURS) + r")(?=\s+(?:euros?|€|dollars?|francs?)))\s*(?:euros?|€|dollars?|francs?)?"
                     r".*\bcombien\b.*\breste")


def _probleme(t):
    a_ = _ARGENT.search(t)
    if a_:
        a, b = _nombre(a_.group(1)), _nombre(a_.group(3))
        if a is not None and b is not None:
            unite = "euros" if a_.group(2).startswith(("euro", "€")) else a_.group(2)
            if b > a:
                return _tu(f"Il te manque {b - a} {unite}.", f"Il vous manque {b - a} {unite}.")
            return _tu(f"{a} moins {b} : il te reste {a - b} {unite}.", f"{a} moins {b} : il vous reste {a - b} {unite}.")
    m = _PROBLEME.search(t)
    if not m:
        return None
    a, objet, verbe, b = _nombre(m.group(1)), m.group(2), m.group(3), _nombre(m.group(4))
    if a is None or b is None:
        return None
    if re.fullmatch(_MOINS, verbe):
        if b > a:
            return f"Il ne peut pas en enlever {b} s'il n'en a que {a}."
        reste = a - b
        return f"{a} moins {b}, il en reste {reste}." if reste != 1 else f"{a} moins {b}, il en reste 1."
    return f"{a} plus {b}, ça fait {a + b}."


# --- date de naissance
_MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
_NAISSANCE = re.compile(r"^\W*(?:jarvis\W+)?(?:moi\W+)?(?:je suis née?|ma date de naissance (?:c'est|est)|mon anniversaire (?:c'est|est))"
                        r"\s+(?:le\s+)?(\d{1,2}|premier|1er)\s+(" + "|".join(_MOIS) + r"|fevrier|aout|decembre)(?:\s+(\d{4}))?\W*$")
_QUAND_NE = re.compile(r"^\W*(?:jarvis\W+)?(?:je suis née? quand|quand (?:est-ce que )?(?:je suis née?|suis-je née?)|"
                       r"c'est quand mon anniversaire|quand est mon anniversaire|quelle est ma date de naissance|"
                       r"quel âge (?:j'ai|ai-je|est-ce que j'ai)|j'ai quel âge)\W*$")


def _mois_num(nom):
    nom = nom.replace("fevrier", "février").replace("aout", "août").replace("decembre", "décembre")
    return _MOIS.index(nom) + 1


def _age(jour, mois, annee):
    aujourd = datetime.date.today()
    return aujourd.year - annee - ((aujourd.month, aujourd.day) < (mois, jour))


def _naissance(t, avec_aide):
    m = _NAISSANCE.match(t)
    if m or _QUAND_NE.match(t):
        import jarvis_extras
        if jarvis_extras.invite():
            return "En mode invité, je ne consulte ni ne retiens les dates de naissance."
    if m:
        import jarvis_memoire
        jour = 1 if m.group(1) in ("premier", "1er") else int(m.group(1))
        mois = _mois_num(m.group(2))
        annee = int(m.group(3)) if m.group(3) else None
        try:
            datetime.date(annee or 2000, mois, jour)
        except ValueError:
            return _tu("Cette date n'existe pas, tu peux me la redire ?", "Cette date n'existe pas, pouvez-vous me la redire ?")
        date = f"{'1er' if jour == 1 else jour} {_MOIS[mois - 1]}" + (f" {annee}" if annee else "")
        for ancien in [f for f in jarvis_memoire.faits(miens=True) if f.startswith("Ma date de naissance")]:
            jarvis_memoire.oublier_exact(ancien)
        jarvis_memoire.retenir(f"Ma date de naissance : le {date}")
        if annee and 0 <= _age(jour, mois, annee) < 130:
            return _tu(f"C'est retenu : tu es né le {date}, tu as donc {_age(jour, mois, annee)} ans.",
                       f"C'est retenu : vous êtes né le {date}, vous avez donc {_age(jour, mois, annee)} ans.")
        return _tu(f"C'est retenu : ton anniversaire est le {date}.", f"C'est retenu : votre anniversaire est le {date}.")
    if _QUAND_NE.match(t):
        import jarvis_memoire
        fait = next((f for f in jarvis_memoire.faits(miens=True) if f.startswith("Ma date de naissance")), None)
        if not fait:
            if avec_aide:
                return None                  # Claude ou un assistant le sait peut-être par ailleurs
            return _tu("Tu ne me l'as pas encore dit. Dis par exemple : je suis né le 3 mars 1990.",
                       "Vous ne me l'avez pas encore dit. Dites par exemple : je suis né le 3 mars 1990.")
        d = re.search(r"le (\d{1,2}|1er) (\w+)(?: (\d{4}))?", fait)
        date = d.group(0) if d else fait
        if "âge" in t and d and d.group(3):
            jour = 1 if d.group(1) == "1er" else int(d.group(1))
            return _tu(f"Tu as {_age(jour, _mois_num(d.group(2)), int(d.group(3)))} ans.",
                       f"Vous avez {_age(jour, _mois_num(d.group(2)), int(d.group(3)))} ans.")
        return _tu(f"Tu es né {date}.", f"Vous êtes né {date}.")
    return None


# --- conversation de tous les jours
_AU_REVOIR = re.compile(r"^\W*(?:jarvis\W+)?(?:au revoir|revoir|à plus tard|a plus tard|à plus|à bientôt|a bientôt|à tout à l'heure|"
                        r"à toute|bonne journée|bonne soirée|ciao|tchao|bye|bye bye)(?:\W+jarvis)?\W*$")
# 07/12/2026 : avec une raison derrière (« mets-toi en pause et je peux manger », « je voulais dire, mets-toi en pause,
# je te rappelle plus tard ») : c'est toujours la veille de Jarvis, pas la touche lecture/pause
_DORS_RAISON = (r"(?:\W+(?:et\s+)?(?:je|j'|car|parce|le temps|pendant|on se|tu me|à plus|a plus|merci)\b.*)?")
_DORS = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:je voulais dire|non|bon|ok|alors)\W+)?(?:met(?:s|tez)?[- ](?:toi|vous) en (?:mode )?(?:veille|pause|stand[- ]?by|sommeil|attente)|mets? tout en (?:veille|stand[- ]?by)|ferme-toi|éteins-toi|va dormir|va te coucher|dors|endors-toi|ferme jarvis|"
                   r"quitte jarvis|éteins jarvis|arrête jarvis|ferme-toi jarvis|éteins-toi jarvis)(?:\W+jarvis)?\W*$|"
                   r"^\W*(?:jarvis\W+)?(?:(?:je voulais dire|non|bon|ok|alors)\W+)?"
                   r"(?:met(?:s|tez)?[- ](?:toi|vous) en (?:mode )?(?:veille|pause|stand[- ]?by|sommeil)|mets? tout en (?:veille|stand[- ]?by))"
                   + _DORS_RAISON + r"$")
_REVEIL = re.compile(r"^\W*(?:(?:jarvis\W*){1,3}|(?:jarvis\W+)?(?:réveille-toi|tu es là|t'es là|es-tu là|tu dors|tu m'entends|tu m'écoutes)(?:\W+jarvis)?\W*\??)$")   # 1.84 : « Jarvis, Jarvis. » (le nom seul, une à trois fois)
# 2.17 : « baisse ça », « monte un peu », « baisse-moi ça un peu » sans rien avant : la même question que pour le verbe seul
_VERBE_SEUL = re.compile(r"^\W*(?:jarvis\W+)?(ferme|ouvre|lance|mets|cherche|monte|baisse|coupe|joue|affiche)"
                         r"(?:[- ]moi)?(?:[- ](?:le|la|les)| (?:ça|ca|cela))?(?: un (?:petit |tout petit )?peu| encore)?\W*$")
_PERROQUET = re.compile(r"^\W*(?:jarvis\W+)?(?:répète|repete|répètes|réplique|redis|dis)\s+(?:après moi|comme moi|"
                        r"ce que je (?:vais dire|vais te dire|dis|te dis|viens de dire)|la phrase que je vais dire)\W*$")
_VOIX = re.compile(r"\b(?:copie\w*|copier|imite\w*|imiter|clone\w*|cloner|reproduis\w*|reproduire|prends|prendre)\s+(?:ma|mon)\s+(?:voix|timbre)\b|"
                   r"\bparle\w*\s+avec ma voix\b")
_CHANTE = re.compile(r"^\W*(?:jarvis\W+)?(?:tu peux |peux-tu |est-ce que tu (?:peux|sais) )?chante[rsz]?(?:-moi| moi)?(?:\s+(?:une|un|quelque chose|"
                     r"une chanson|un truc))?\W*\??$|^\W*(?:jarvis\W+)?(?:sais-tu|tu sais) chanter\W*\??$")
_ASSISTANT = re.compile(r"\b(?:as[- ]tu|tu as|t'as|est-ce que tu as|y a-t-il|il y a|utilises?[- ]tu|tu utilises|tu marches avec|"
                        r"tu fonctionnes avec|connais[- ]tu|tu connais|es[- ]tu|tu es)\b.*\b(?:deep ?seek|chat ?gpt|gpt|gemini|mistral|grok|copilot|"
                        r"ollama|llama|groq|une ia|l'ia|intelligence artificielle)\b")
_OLLAMA = re.compile(r"\bollama\b.*\b(?:install\w*|fini\w*|termin\w*|prêt|pret|téléchar\w*|charg\w*)\b")
_OUI = re.compile(r"^\W*(?:oui|ouais|ok|okay|d'accord|daccord|vas-y|vas y|si)(?:\W+jarvis)?\W*$")
_NON = re.compile(r"^\W*(?:non|nan|non merci|non c'est bon|non pas du tout|laisse tomber|rien|pas grave|tant pis)(?:\W+jarvis)?\W*$")
_COUPEE = re.compile(r"^\W*(?:jarvis\W+)?(?:\w+\W+){0,2}(?:est-ce|est ce|mets|ouvre|lance|de|du|des|le|la|les|un|une|et|que|qui|pour|avec|sur|"
                     r"dans|à|au|aux|mon|ma|mes|ton|ta|tes|je|tu|il|elle|on|peux|veux|voudrais|comment|pourquoi|quel|quelle)\W*$")


_PLUS_MALIN = (" Je comprends mieux les demandes simples : dis « qu'est-ce que tu sais faire » pour voir la liste.",
               " Je comprends mieux les demandes simples : dites « qu'est-ce que tu sais faire » pour voir la liste.")
_CAUSETTE = [
    # (2.17, corpus E : « tu t'appelles comment déjà », « au fait, c'est quoi ton nom »)
    (re.compile(r"^\W*(?:jarvis\W+)?(?:au fait\W+)?(?:c'est quoi ton nom|quel est ton nom|tu t'appelles comment|comment t'appelles-tu|"
                r"comment tu t'appelles|ton nom)(?:\s+(?:déjà|deja|au fait|encore|toi))*\W*$"),
     "Je m'appelle Jarvis, ton assistant vocal.", "Je m'appelle Jarvis, votre assistant vocal."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:t'es|tu es|t'es vraiment|tu es vraiment|t'es trop|tu es trop) (?:nul|nulle|bête|bete|idiot|stupide|con|débile|"
                r"naze|pas doué|pas malin|lent)\b|^\W*(?:jarvis\W+)?tu (?:ne )?(?:comprends|captes|piges) (?:rien|que dalle|jamais)\b|"
                r"^\W*(?:jarvis\W+)?tu sers à rien\b|^\W*(?:jarvis\W+)?(?:t'es|tu es) inutile\b"),
     "Désolé, je fais de mon mieux !" + _PLUS_MALIN[0], "Désolé, je fais de mon mieux !" + _PLUS_MALIN[1]),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:je t'aime|je t'adore|t'es mon ami|tu es mon ami|je t'aime bien)(?:\W+jarvis)?\W*$"),
     "C'est gentil ! Moi aussi, je t'aime bien.", "C'est gentil ! Moi aussi, je vous apprécie beaucoup."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:raconte|dis|lis)(?:-moi| moi)? (?:une|un|l')?\s*(?:histoire|conte)\b"),
     "Je ne sais pas inventer d'histoire tout seul. Je peux te raconter une blague ou te poser une devinette : dis « raconte une blague ».",
     "Je ne sais pas inventer d'histoire tout seul. Je peux vous raconter une blague ou vous poser une devinette : dites « raconte une blague »."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:j'ai faim|j'ai la dalle|qu'est-ce que je mange|qu'est-ce que je pourrais manger|je mange quoi)\W*$"),
     "Je peux te chercher une recette : dis par exemple « cherche une recette de pâtes ».",
     "Je peux vous chercher une recette : dites par exemple « cherche une recette de pâtes »."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:je suis (?:fatigué|fatiguée|crevé|crevée|épuisé|épuisée|naze)|j'ai sommeil|je suis stressée?)\W*$"),
     "Prends une petite pause, ça fait du bien. Je peux mettre une musique calme : dis « mets de la musique zen ».",
     "Prenez une petite pause, ça fait du bien. Je peux mettre une musique calme : dites « mets de la musique zen »."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:il fait (?:froid|chaud|beau|moche)|j'ai (?:froid|chaud))\W*$"),
     "Je peux te donner la météo : demande « quel temps fait-il ».", "Je peux vous donner la météo : demandez « quel temps fait-il »."),
    (re.compile(r"\b(?:as[- ]tu|tu as|t'as|est-ce que tu as|ressens[- ]tu|tu ressens|éprouves[- ]tu|tu éprouves)\b.*\b(?:émotions?|"
                r"sentiments?|des sentiments|une âme|une conscience|des états d'âme)\b|\bj'aimerais(?: bien)? que tu aies des émotions\b|"
                r"\bje voudrais que tu aies des émotions\b|^\W*(?:jarvis\W+)?(?:es[- ]tu|tu es|est-ce que tu es|t'es) "
                r"(?:content|heureux|triste|fâché|faché|en colère|amoureux|vivant|conscient)\b"),
     "Je n'ai pas de vraies émotions : je suis un programme. Mais j'aime bien quand on discute, et je suis là pour t'aider.",
     "Je n'ai pas de vraies émotions : je suis un programme. Mais j'aime bien quand on discute, et je suis là pour vous aider."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:es[- ]tu|tu es|est-ce que tu es|t'es) (?:un robot|une machine|un humain|une personne|"
                r"une intelligence artificielle|une ia)\W*\??$"),
     "Je suis Jarvis, un assistant vocal : un programme qui tourne sur ce PC, pas un humain.",
     "Je suis Jarvis, un assistant vocal : un programme qui tourne sur ce PC, pas un humain."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:qui t'a (?:créé|cree|crée|fait|programmé|inventé|développé)|qui est ton créateur|"
                r"qui est ton papa|qui t'a construit)\W*\??$"),
     "J'ai été créé par TonyNio.", "J'ai été créé par TonyNio."),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:merci|merci beaucoup|merci jarvis|super merci|c'est gentil|t'es génial|tu es génial|"
                r"t'es super|tu es super|bravo|bien joué)(?:\W+jarvis)?\W*$"),
     "Avec plaisir !", "Avec plaisir !"),
    (re.compile(r"^\W*(?:jarvis\W+)?(?:je suis triste|ça va pas|ca va pas|ça ne va pas|je déprime|j'ai le moral à zéro)\W*$"),
     "Je suis désolé. Si tu veux, je peux mettre une musique que tu aimes, ou te raconter une blague pour te changer les idées.",
     "Je suis désolé. Si vous voulez, je peux mettre une musique que vous aimez, ou vous raconter une blague pour vous changer les idées."),
]

_LANGUES = {"anglais": "en", "espagnol": "es", "allemand": "de", "italien": "it", "portugais": "pt", "arabe": "ar", "chinois": "zh-CN",
            "japonais": "ja", "russe": "ru", "néerlandais": "nl", "polonais": "pl", "turc": "tr", "grec": "el", "coréen": "ko"}
_TRADUIRE = re.compile(r"^\W*(?:jarvis\W+)?(?:comment (?:on dit|dit-on|se dit|dire|je dis|je peux dire)|traduis(?:-moi)?|traduire|"
                       r"c'est quoi|que veut dire|ça veut dire quoi)\s+(?:le mot\s+|la phrase\s+)?[«\"]?\s*(.+?)\s*[»\"]?\s+en\s+("
                       + "|".join(_LANGUES) + r")\W*$")


def _traduction(t):
    m = _TRADUIRE.match(t)
    if not m:
        return None
    import urllib.parse
    adresse = ("https://translate.google.com/?sl=fr&tl=" + _LANGUES[m.group(2)] + "&op=translate&text=" +
               urllib.parse.quote(m.group(1)))
    try:
        import jarvis_web
        jarvis_web.ouvrir_devant(adresse)
    except Exception as erreur:
        print("Traduction :", erreur)
        return None
    return f"J'ouvre Google Traduction pour « {m.group(1)} » en {m.group(2)}."


def _ouvrir_assistants():
    try:
        import jarvis_reglages_ui
        jarvis_reglages_ui._fenetre["page"] = "Assistants"
        jarvis_reglages_ui.ouvrir()
    except Exception as erreur:
        print("Assistants :", erreur)
        return "Je n'arrive pas à ouvrir mes réglages. Fais un clic droit sur moi, puis Réglages, rubrique Accueil, page Assistants IA."
    return _tu("J'ouvre mes réglages, onglet Assistants. Dans « Gratuits », choisis Gemini ou Groq et suis les étapes.",
               "J'ouvre mes réglages, onglet Assistants. Dans « Gratuits », choisissez Gemini ou Groq et suivez les étapes.")


# ---------------------------------------------------------------- 3. suivi de la conversation (mémoire vive)
# Le dernier sujet traité par Jarvis lui-même (date, météo), quelques minutes : « et demain ? » s'y rapporte.
# Rien n'est écrit sur le disque.
DUREE_SUIVI = 180
_sujet = {"nom": None, "quand": 0.0, "profil": "", "ville": "", "jour": ""}
# 2.17 (test vocal) : la météo garde SA ville et SON jour pour la suite : « et à Lyon ? » après « demain à Paris » reste
# sur demain, « et demain ? » après « à Lyon » reste à Lyon (avant, l'un effaçait l'autre)
_VILLE_METEO = re.compile(r"\b(?:à|(?<!\by )a|au|aux|sur)\s+", re.I)
_FIN_LIEU = re.compile(
    r"(?:^|\s+)(?:demain|apr[èe]s[- ]demain|aujourd'hui|hier|maintenant|actuellement|"
    r"en ce moment|en ce jour|ce|cet|cette|ces|matin|soir|midi|minuit|dehors|"
    r"lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|"
    r"à|a|pour|s'il|stp|merci|vers|entre|pendant|quelle heure|partir de)\b", re.I)
_JOUR_METEO = re.compile(r"\b(apr[èe]s[- ]demain|demain)\b", re.I)
# 2.17 (retours 2.16) : « la météo de Valence demain », « météo pour Lyon », « du côté de Nantes » donnaient la météo du
# domicile : seuls « à / au / sur » annonçaient une ville. « de » et « pour » ne comptent que juste après « météo ».
_VILLE_METEO_DE = re.compile(r"\bm[ée]t[ée]o\s+(?:de\s+|d'|pour\s+)|\bdu\s+c[oô]t[ée]\s+(?:de\s+|d')", re.I)
_PAS_UN_LIEU = re.compile(r"\b(?:semaines?|journ[ée]es?|jours?|nuits?|matin[ée]es?|soir[ée]es?|week[- ]?ends?|mois|ann[ée]es?|"
                          r"moments?|heures?|prochaine?s?|suivante?s?|instant|tout|toute)\b", re.I)
_CHEZ_SOI = re.compile(r"^(?:ici|chez (?:moi|nous|toi|vous)|moi|nous|(?:la|ma|notre) maison|(?:mon|notre) domicile|"
                       r"(?:ma|notre) ville|(?:mon|notre|le) (?:coin|quartier|secteur)|(?:ma|notre|la) r[ée]gion)$", re.I)
_ALENTOURS = re.compile(r"\s+et\s+(?:ses|les|aux)\s+(?:alentours|environs)\b.*$", re.I)


def _contexte_meteo(t):
    """(ville, jour) dits dans une demande de météo ; « » quand ils ne sont pas dits (chez soi, aujourd'hui)."""
    jour = _JOUR_METEO.search(t)
    # Même extraction dans la météo du jour, les prévisions détaillées et le suivi.
    # Une transcription vocale peut être entièrement en minuscules.
    t = t.replace("’", "'")
    ville = ""
    for motif in (_VILLE_METEO, _VILLE_METEO_DE):
        for m in motif.finditer(t):
            bloc = re.match(r"[a-zà-ÿœ' \-]+", t[m.end():], re.I)
            if not bloc:
                continue
            lieu = _ALENTOURS.sub("", _FIN_LIEU.split(bloc.group(), maxsplit=1)[0]).strip(" -'")
            if _CHEZ_SOI.match(lieu):
                return "", _jour_dit(jour)             # « à la maison », « de chez moi » : le domicile, dit autrement
            if motif is _VILLE_METEO_DE and (_PAS_UN_LIEU.search(lieu) or len(lieu.split()) > 4):
                continue                               # « météo de la semaine », « pour les prochains jours »
            if lieu and lieu.lower() not in ("du", "de", "de la", "la", "le", "des", "un", "une"):
                ville = lieu
                break
        if ville:
            break
    return ville, _jour_dit(jour)


def _jour_dit(jour):
    return jour.group(1).lower().replace("apres", "après").replace("après demain", "après-demain") if jour else ""


def _profil_en_cours():
    """Profil en cours (« » = principal) : le sujet d'un profil n'est jamais repris par un autre (2.14)."""
    try:
        import jarvis_profils
        return jarvis_profils.actif() or ""
    except Exception:
        return ""
_SUIVI = re.compile(r"^\W*(?:jarvis\W+)?(?:et\s+)?(?:pour\s+)?(demain|apr[èe]s[- ]demain|aujourd'hui|hier)\s*\W*$", re.I)
_SUJET_METEO = re.compile(r"\b(?:m[ée]t[ée]o|quel temps|temps qu'il fait|temps fait)\b", re.I)
# 2.17 : « est-ce qu'il va pleuvoir demain à Lyon », puis « et à Paris ? » : la pluie, le vent ou la température
# dehors sont aussi de la météo, quand la réponse donnée en est bien une (jarvis_local._meteo)
_SUJET_METEO_FIN = re.compile(r"\b(?:pleuvoir|pleut|pleuvra|pluie|parapluie|neiger|neige|neigera|orages?|vent|rafales?|"
                              r"temp[ée]rature|il (?:fait|fera|va faire) combien|fait[- ]il (?:froid|chaud|frais|doux|bon))\b", re.I)
_REPONSE_METEO = re.compile(r"\b(?:degr[ée]s?|pluie|averses?|orages?|neige|vent|rafales?|ciel|bruine|brouillard)\b", re.I)
# « et ce soir ? », « et ce week-end ? », « et lundi ? » après la météo (jamais après la date)
_SUIVI_MOMENT = re.compile(r"^\W*(?:jarvis\W+)?(?:et\s+)?(?:pour\s+)?(ce soir|ce matin|cet apr[èe]s[- ]midi|cette nuit|"
                           r"ce week[- ]?end|cette semaine|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s*\W*$", re.I)
_SUJET_DATE = re.compile(r"\b(?:quel jour|quelle date|la date|on est le combien|nous sommes le combien)\b", re.I)


def noter_sujet(textes, reponse, propre):
    """Appelé après une réponse de Jarvis lui-même : retient le sujet (date ou météo) pour un « et demain ? »."""
    if not reponse:
        return
    # Les transcriptions sont des variantes de la même phrase, pas une suite de mots.
    fine = bool(_REPONSE_METEO.search(str(reponse)))
    t = next((p for p in (propre(x) for x in textes if x)
              if _SUJET_METEO.search(p) or _SUJET_DATE.search(p) or _SUIVI.match(p)
              or (fine and _SUJET_METEO_FIN.search(p))), "")
    nom = "meteo" if _SUJET_METEO.search(t) or (fine and _SUJET_METEO_FIN.search(t) and not _SUJET_DATE.search(t)) \
        else "date" if _SUJET_DATE.search(t) else None
    if nom:
        ville, jour = _contexte_meteo(t) if nom == "meteo" else ("", "")
        _sujet.update(nom=nom, quand=time.time(), profil=_profil_en_cours(), ville=ville, jour=jour)
    elif not _SUIVI.match(t):
        _sujet.update(nom=None)              # on a parlé d'autre chose : « et demain ? » ne s'y rapporte plus


def suivi(textes, propre):
    """« et demain ? » juste après la date ou la météo : la demande complète, ou None."""
    if not _sujet["nom"] or time.time() - _sujet["quand"] > DUREE_SUIVI or _sujet.get("profil", "") != _profil_en_cours():
        return None
    for x in textes:
        m = _SUIVI_MOMENT.match(propre(x)) if x and _sujet["nom"] == "meteo" else None
        if m:
            ou = (" à " + _sujet["ville"]) if _sujet.get("ville") else ""
            return ["quel temps fait-il " + m.group(1).lower() + ou]
        m = _SUIVI.match(propre(x)) if x else None
        if m:
            jour = m.group(1).lower().replace("après demain", "après-demain").replace("apres", "après")
            if _sujet["nom"] == "meteo":
                if jour == "hier":
                    return None
                ou = (" à " + _sujet["ville"]) if _sujet.get("ville") else ""
                return [("quel temps fait-il " + ("" if jour == "aujourd'hui" else jour)).strip() + ou]
            return ["quelle est la date " + ("d'aujourd'hui" if jour == "aujourd'hui" else
                                             "d'hier" if jour == "hier" else "de " + jour)]
    return None


_DEMANDE_SEULE = re.compile(r"^\W*(?:jarvis\W+)?(?:mets|met|ajoute|cr[ée]e|fais|programme|lance|r[èe]gle)(?:-moi)?\s+"
                            r"(?:un |une )?(rappel|minuteur|alarme|r[ée]veil|compte [àa] rebours)\s*\W*$", re.I)


_REDIS_ADRESSE = re.compile(r"^\W*(?:jarvis\W+)?(?:rappelle|redis|redonne|repete|r[ée]p[èe]te)(?:-moi)?\s+(?:encore\s+)?(?:l'|mon |ma |notre )?adresse"
                            r"(?:\s+(?:encore|de nouveau|une fois de plus|s'il te pla[iî]t))?\W*$", re.I)


def dors(t):
    """2.04 : « mets-toi en pause », « mets tout en standby », « va dormir »… : Jarvis se remet en veille. Regardé en tête
    des commandes (avant la musique, qui prenait « mets tout en standby » pour une vidéo). Rien d'autre n'est touché."""
    if not _DORS.match(t or "") and not re.fullmatch(
            r"\s*(?:jarvis[ ,]+)?(?:arr[eê]te d'[ée]couter|ne m'[ée]coute plus|n'[ée]coute plus|fais une pause)"
            r" jusqu'[àa] ce que je (?:t'appelle|te rappelle|redise (?:ton nom|jarvis))[.!, ]*",
            (t or "").replace("’", "'"), re.I):
        return None
    _veille["demandee"] = True
    return _tu("D'accord, je me mets en veille. Dis « Jarvis » pour me réveiller. Pour me fermer complètement : "
               "clic droit sur le réacteur, puis « Arrêter Jarvis ».",
               "D'accord, je me mets en veille. Dites « Jarvis » pour me réveiller. Pour me fermer complètement : "
               "clic droit sur le réacteur, puis « Arrêter Jarvis ».")


def repondre(textes, propre, demander_confirmation=None):
    """Une réponse de Jarvis lui-même, ou None. textes : les retranscriptions ; propre : la fonction _propre."""
    versions = [propre(x) for x in textes if x and x.strip()]
    if not versions:
        return None
    sans_aide = _sans_aide()
    for t in versions:
        if _REDIS_ADRESSE.match(t):           # 1.78 : ambigu (quelle adresse ? un rappel ?) -> une question, pas Claude
            return ("Quelle adresse ? Je ne peux pas deviner. Dis par exemple : rappelle-moi demain à 8 heures d'aller au 12 rue des Lilas, "
                    "ou répète-moi la dernière phrase.")
        m = _DEMANDE_SEULE.match(t)
        if m:                                 # il manque ce qui change l'action : une question courte
            if m.group(1).startswith(("minuteur", "compte")):
                return "Pour combien de temps ? Dis par exemple : mets un minuteur de 10 minutes."
            return ("D'accord : quand, et pour quoi ? Dis par exemple : rappelle-moi d'appeler Marc dans 10 minutes, "
                    "ou réveille-moi à 7 heures.")
        r = _probleme(t)
        if r:
            return r
        r = _naissance(t, not sans_aide)
        if r:
            return r
        if _PERROQUET.match(t):
            _perroquet["jusqua"] = time.time() + 25
            return _tu("D'accord, vas-y : quelle phrase dois-je répéter ?", "D'accord, allez-y : quelle phrase dois-je répéter ?")
        if _VOIX.search(t):
            return _tu("Je ne peux pas imiter ta voix. Par contre, je peux l'apprendre pour te reconnaître : dis « apprends ma voix ».",
                       "Je ne peux pas imiter votre voix. Par contre, je peux l'apprendre pour vous reconnaître : dites « apprends ma voix ».")
        if _CHANTE.match(t):
            return _tu("Je ne sais pas chanter, mais je peux mettre une chanson : dis par exemple « mets la chanson Vérité ».",
                       "Je ne sais pas chanter, mais je peux mettre une chanson : dites par exemple « mets la chanson Vérité ».")
        if _AU_REVOIR.match(t):
            _veille["demandee"] = True
            return _tu("Au revoir ! Dis « Jarvis » quand tu as besoin de moi.", "Au revoir ! Dites « Jarvis » quand vous avez besoin de moi.")
        if _DORS.match(t):
            _veille["demandee"] = True
            return _tu("D'accord, je me mets en veille. Dis « Jarvis » pour me réveiller. Pour me fermer complètement : "
                       "clic droit sur le réacteur, puis « Arrêter Jarvis ».",
                       "D'accord, je me mets en veille. Dites « Jarvis » pour me réveiller. Pour me fermer complètement : "
                       "clic droit sur le réacteur, puis « Arrêter Jarvis ».")
        if _REVEIL.match(t):
            return _tu("Je suis là, je t'écoute.", "Je suis là, je vous écoute.")
        m = _VERBE_SEUL.match(t)
        if m:
            exemples = {"ferme": "ferme Chrome", "ouvre": "ouvre YouTube", "lance": "lance Spotify", "mets": "mets de la musique",
                        "cherche": "cherche des recettes de crêpes", "monte": "monte le son", "baisse": "baisse le son",
                        "coupe": "coupe le son", "joue": "joue de la musique", "affiche": "affiche la météo"}
            return _tu(f"Que veux-tu que je fasse exactement ? Dis par exemple : {exemples[m.group(1)]}.",
                       f"Que voulez-vous que je fasse exactement ? Dites par exemple : {exemples[m.group(1)]}.")
    if not sans_aide:
        return None
    # Ni Claude ni assistant : Jarvis répond quand même, au lieu de « cette demande a besoin de Claude »
    for t in versions:
        if _OLLAMA.search(t) and "?" not in t:
            return _tu("Très bien. Dès qu'Ollama sera prêt, je m'en servirai pour répondre aux questions. S'il n'est pas branché "
                       "tout seul, dis : ouvre les assistants.",
                       "Très bien. Dès qu'Ollama sera prêt, je m'en servirai pour répondre aux questions. S'il n'est pas branché "
                       "tout seul, dites : ouvre les assistants.")
        if _ASSISTANT.search(t):
            if demander_confirmation:
                demander_confirmation(_ouvrir_assistants)
            return _tu("Je n'ai pas encore d'intelligence artificielle branchée sur ce PC. Tu peux en brancher une gratuite, "
                       "comme Gemini ou Groq, ou Ollama qui tourne sur ton PC. Veux-tu que j'ouvre mes réglages ? Dis oui.",
                       "Je n'ai pas encore d'intelligence artificielle branchée sur ce PC. Vous pouvez en brancher une gratuite, "
                       "comme Gemini ou Groq, ou Ollama qui tourne sur votre PC. Voulez-vous que j'ouvre mes réglages ? Dites oui.")
        if _NON.match(t):
            return _tu("D'accord. Dis « Jarvis » si tu as besoin de moi.", "D'accord. Dites « Jarvis » si vous avez besoin de moi.")
        if _OUI.match(t):
            return _tu("Je t'écoute : que veux-tu que je fasse ?", "Je vous écoute : que voulez-vous que je fasse ?")
    for t in versions:
        for motif, tu, vous in _CAUSETTE:
            if motif.search(t):
                return __import__("jarvis_nom_appel").se_presenter(_tu(tu, vous))   # nom perso (1.85)
        r = _traduction(t)
        if r:
            return r
    for t in versions:
        if 2 <= len(t.split()) <= 4 and _COUPEE.match(t):
            return _tu("Je n'ai pas entendu la fin de ta phrase. Tu peux la redire ?",
                       "Je n'ai pas entendu la fin de votre phrase. Pouvez-vous la redire ?")
    return None
