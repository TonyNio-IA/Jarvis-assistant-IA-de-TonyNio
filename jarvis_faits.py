# -*- coding: utf-8 -*-
"""JARVIS - réponses vraies sur Jarvis lui-même, données sans IA (07/12/2026).

Vu dans les conversations : ces questions partaient à l'IA, qui inventait (« je fonctionne hors ligne », « je suis un
modèle d'Anthropic », « pour me désinstaller, supprimez le dossier »), ou renvoyaient vers Google. Chaque réponse
ici a été vérifiée dans le programme (07/12/2026)."""
import re

_NOM = re.compile(r"\b(?:change|changer|modifie|modifier|corrige|corriger)\b.{0,10}\b(?:mon|le) (?:pr[ée]nom|nom)\b"
                  r"|\bcomment (?:tu )?(?:changer|modifier|corriger) (?:mon|le) (?:pr[ée]nom|nom)\b"
                  r"|\btu (?:m'appelles|dis) (?:mal|pas bien) mon (?:pr[ée]nom|nom)\b")
_DESINSTALLER = re.compile(r"\b(?:(?:te\s+d[ée]sinstaller|d[ée]sinstall\w*\s+(?:l['’]application\s+|le logiciel\s+)?jarvis|d[ée]sinstalle[- ]toi|ta d[ée]sinstallation)|supprimer jarvis|enlever jarvis|retirer jarvis)\b"
                           r"|\b(?:te|t') (?:supprimer|enlever|retirer|effacer) (?:de|du) (?:mon |l')?(?:pc|ordi\w*)\b")
_HORS_LIGNE = re.compile(r"\b(?:hors[- ]ligne|sans (?:internet|connexion|r[ée]seau|wi-?fi)|offline)\b")
_MODELE = re.compile(r"\b(?:quel|quelle)\b.{0,6}\b(?:mod[èe]le|ia|intelligence artificielle|cerveau)\b.{0,12}"
                     r"\b(?:es[- ]tu|tu es|utilises?[- ]tu|tu utilises|t'es|derri[èe]re|qui te fait)\b"
                     r"|\b(?:tu es|es[- ]tu) (?:quel|quelle) (?:mod[èe]le|ia)\b|\bc'est quoi ton mod[èe]le\b")
_SALUTS = re.compile(r"^\W*(?:salem|salam|salam aleykoum|salamalec|merhaba|selam|hello|hi|hola|ciao|buongiorno|guten tag|"
                     r"hallo|bonjourno)\W*(?:jarvis)?\W*$")


def commande(t):
    t = str(t or "").lower().replace("’", "'").strip()
    if re.fullmatch(r"google[, ]+c'est quoi[ ?!.]*", t):
        return "Google est notamment un moteur de recherche. Il permet de trouver des pages sur Internet."
    if _SALUTS.match(t):
        return "Bonjour ! Je parle français. Dis-moi ce que tu veux, par exemple : quelle heure est-il ?"
    nom = _NOM.search(t)
    # Un complément du nom désigne un objet, pas la personne qui parle.
    if nom and not re.match(r"\s+(?:de\b|du\b|des\b|d'|sur\b|dans\b)", t[nom.end():]):
        return "Pour changer ton prénom, dis-moi : appelle-moi, suivi de ton prénom. Par exemple : appelle-moi Paul."
    if _DESINSTALLER.search(t) and re.search(r"\b(?:comment|tu peux|peux-tu|je veux|j'aimerais|je voudrais|"
                                             r"o[uù]|explique)\b|^\W*(?:jarvis\W+)?d[ée]sinstall", t):
        return ("Pour me désinstaller : ouvre mes réglages, rubrique Aide, « À propos », puis le bouton « Désinstaller Jarvis ». "
                "Je ne me désinstalle pas tout seul à la voix.")
    if re.match(r"^\W*(?:jarvis\W+)?(?:(?:comment|je veux|je voudrais|peux[- ]tu|tu peux|explique[- ]moi comment)\s+)?d[ée]sinstall(?:e|ez|er)\b", t):
        import jarvis_installation
        if jarvis_installation.a_retirer(t):
            return None                                # 2.23 (n° 71) : « désinstalle 7-Zip » : jarvis_demandes175
        return ("Pour retirer une application, ouvre les paramètres de Windows, rubrique Applications, "
                "puis sélectionne le programme concerné. Je n'ai rien désinstallé.")
    if _HORS_LIGNE.search(t) and re.search(r"\?|\b(?:tu|est-ce|peux|marches?|fonctionnes?)\b", t):
        return ("En partie. Sans Internet, je t'entends et je fais les commandes de l'ordinateur : l'heure, les minuteurs, "
                "les rappels, le volume, ouvrir et fermer des applications. La météo, les actualités, les recherches et les "
                "IA comme Gemini ou Claude ont besoin d'Internet ; une IA installée sur ce PC, elle, marche sans.")
    if _MODELE.search(t) or _MODELE_COURT.match(t):
        return ("Je suis Jarvis. Pour entendre ta voix, j'utilise des modèles de reconnaissance installés sur ce PC. "
                "Pour les questions libres, j'utilise l'IA reliée dans mes réglages, page Assistants : Gemini, Claude, "
                "ou une autre.")
    return None


def bruit(t):
    """Tout à la fin des commandes locales (rien d'autre n'a compris) : un mot isolé, sans IA pour répondre."""
    t = str(t or "").lower().replace("’", "'").strip()
    if re.fullmatch(r"(?:quoi|ah+|comment|et|voil[àa]|bon|dans)[ ?!.]*", t):
        return "Je n’ai pas compris. Peux-tu répéter ?"
    if re.match(r"^(?:quant (?:un|une)|forme seul)\b", t):
        import jarvis_conversation
        if jarvis_conversation.bruit_probable(t.strip(" .!?")):
            return "Je n’ai pas compris. Peux-tu répéter ?"
    if _bruit_court(t):
        return "Je n'ai pas bien compris. Redis-moi ta demande, par exemple : quelle heure est-il ?"
    return None


# 08/12/2026 (bilan des conversations) : « quel modèle ? » seul partait à l'IA, qui inventait.
_MODELE_COURT = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:c'est |tu es |t'es )?(?:quel|quelle) (?:mod[èe]le|ia|version d'ia)|"
                           r"(?:ton|ta) (?:mod[èe]le|ia)|mod[èe]le d'ia)\W*$")
# « caca », « Philips Philips » : sans assistant, le long message « j'ai besoin de Claude » partait sur chaque mot isolé.
_COMMANDES_COURTES = re.compile(r"\b(?:stop|pause|suivant|pr[ée]c[ée]dent|lecture|merci|oui|non|ok|d'accord|bonjour|salut|"
                                r"bonsoir|bonne nuit|au revoir|aide|heure|m[ée]t[ée]o|volume|muet|silence|annule|reprends|"
                                r"veille|r[ée]veille|chut|plus fort|moins fort|encore|r[ée]p[èe]te|quoi|pardon|hein)\b")


def _bruit_court(t):
    """Vrai pour un mot isolé (ou un mot répété) qui n'est ni une commande ni une question, quand aucune IA ne peut
    répondre : on dit simplement qu'on n'a pas compris, sans le long message sur Claude."""
    mots = re.findall(r"[a-zàâäçéèêëîïôöùûüœ'-]+", t)
    if len(set(mots)) != 1 or "?" in t or _COMMANDES_COURTES.search(t):
        return False
    try:
        import jarvis_comprendre
        return bool(jarvis_comprendre._sans_aide())
    except Exception:
        return False
