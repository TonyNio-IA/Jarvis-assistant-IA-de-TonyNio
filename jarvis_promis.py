# -*- coding: utf-8 -*-
"""2.23 (n° 23) : ce que l'aide, les nouveautés ou un bouton annoncent doit avoir une réponse, même dit autrement.

  tot(t)   les boutons et les pages des réglages, demandés à la voix (« efface mes enregistrements », « ouvre la page Comptes »)
  tard(t)  la demande est comprise, mais il manque quelque chose (la fenêtre n'est pas ouverte, la personne n'a pas de
           profil, la routine n'existe pas) : Jarvis le dit et explique quoi faire, au lieu de proposer une IA.
Rien n'est effacé ici : la page s'ouvre, le bouton est à cliquer.
"""
import re
import unicodedata


def plat(t):
    t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'")) if unicodedata.category(c) != "Mn")
    t = re.sub(r"^\W*(?:(?:jarvis|dis(?! (?:a|aux?) )|euh|s'il te plait|s'il vous plait|est-ce que tu peux|tu peux|peux-tu|tu pourrais|je veux|je voudrais|j'aimerais)[ ,]+)+(?=\w)", "", t.strip())
    return re.sub(r"[\s,]*(?:s'il te plait|s'il vous plait|stp|merci|(?<!pas )maintenant)?\W*$", "", " ".join(t.split()))


_EFFACER = r"(?:efface[rz]?|supprime[rz]?|vide[rz]?|enleve[rz]?)(?:-moi)?"
_PAGES = [(re.compile(a), page, dit) for a, page, dit in (
    (_EFFACER + r" (?:tous )?(?:mes|les) (?:enregistrements?|extraits)(?: (?:audio|vocaux|sonores|de (?:ma |mes )?voix|de mes demandes))?", "Rapports",
     "J'ouvre la page Vie privée de mes réglages : clique sur « Effacer mes enregistrements »."),
    (_EFFACER + r" (?:toutes )?mes donnees (?:envoyees|des rapports|chez ton createur|du depot|sur ton serveur)(?: .{1,30})?", "Rapports",
     "J'ouvre la page Vie privée de mes réglages : clique sur « Effacer mes données »."),
    (_EFFACER + r" (?:ma|notre|la) conversation avec (?:ton createur|le createur|tony ?nio)", "Assistance",
     "J'ouvre la page Assistance de mes réglages : clique sur « Effacer ma conversation »."),
    (r"(?:ouvre|affiche|montre|va (?:dans|sur|a))(?:-moi)? (?:la |ta |tes |les |mes )?(?:(?:page|rubrique|onglet|reglages?) )+(?:de |des |du |l')?assistance(?: de jarvis)?", "Assistance",
     "J'ouvre la page Assistance de mes réglages."),
    (r"(?:ouvre|affiche|montre|va (?:dans|sur|a))(?:-moi)? (?:la |ta |tes |les |mes )?(?:(?:page|rubrique|onglet|reglages?) )+(?:de |des |du |mes )?comptes(?: de jarvis)?", "Comptes",
     "J'ouvre la page Comptes de mes réglages."),
    (r"(?:ouvre|affiche|montre|va (?:dans|sur|a))(?:-moi)? (?:la |ta |tes |les |mes )?(?:(?:page|rubrique|onglet|reglages?) )+(?:de |des |du |la )?(?:vie privee|confidentialite)", "Rapports",
     "J'ouvre la page Vie privée de mes réglages."),
    (r"(?:ouvre|affiche|montre|va (?:dans|sur|a))(?:-moi)? (?:la |ta |tes |les |mes )?(?:(?:page|rubrique|onglet|reglages?) )+(?:de |des |du |la |ta )?memoire", "Mémoire",
     "J'ouvre la page Mémoire de mes réglages."),
    (r"(?:cree|creer|fabrique|fais)(?:-moi)? un (?:nouveau |autre )?coffre(?: (?:dans |pour )?obsidian)?", "Mémoire",
     "J'ouvre la page Mémoire de mes réglages : clique sur « Créer un nouveau coffre »."),
    (r"(?:connecte|relie|ajoute|associe|branche)[rz]?(?:-moi)? (?:a )?mon compte(?: google| gmail| mail| microsoft| outlook| d'agenda)?", "Comptes",
     "J'ouvre la page Comptes de mes réglages : c'est là que se relient ta boîte mail et ton agenda."),
)]
_CODE = re.compile(r"(?:change|modifie|remplace)[rz]? (?:mon|le|ton) code(?: (?:de la |de ma |des? )?tablette)?|(?:je veux |on peut )?changer (?:mon|de) code")
_LEGER = re.compile(r"(?:mets(?:-toi)?|passe|met|bascule|va|reste)(?: moi)? (?:en |le |au )(?:mode )?leger|(?:le )?mode leger")


def _ouvrir(page):
    import jarvis_reglages_ui
    jarvis_reglages_ui._fenetre["page"] = page
    jarvis_reglages_ui.ouvrir()


def tot(texte, invite=False, enfant=False):
    t = plat(texte)
    if len(t) > 110:
        return None
    for motif, page, dit in _PAGES:
        if motif.fullmatch(t):
            if enfant or invite:
                return ("dire", "Ces réglages sont réservés aux adultes de la maison.")
            _ouvrir(page)
            return ("dire", dit)
    if _LEGER.fullmatch(t):
        return ("phrase", "active le mode léger")
    if _CODE.fullmatch(t):
        return ("dire", "Le seul code que je gère est celui d'une tablette reliée : il se change sur la tablette, dans ses réglages, « Changer mon code ». "
                        "Pour un code de carte, de téléphone ou de Windows, je n'y touche pas.")
    return None


_VERS_QUI = re.compile(r"(?:dis|annonce|rappelle|transmets|demande) (?:a|aux?) (?P<qui>[\w' -]{2,25}?) (?:que |qu'|de |d')(?P<quoi>.{3,})")
_PAS_QUI = re.compile(r"\b(?:google|alexa|siri|chatgpt|gemini|claude|copilot|createur|internet|toi|moi|tous|tout le monde)\b")
_ROUTINE = re.compile(r"(?:lance|demarre|fais|execute|active|joue)[rz]? (?:la |ma |une )?routine (?P<nom>.{2,40})")
_JOUR = re.compile(r"(?:(?:c'est )?(?:quel jour|a quelle heure|quand)(?: est-ce que| c'est que| que)?(?: j'ai| on a| \w+ a)) (?:la |le |l'|un |une |mon |ma |mes )?(?P<quoi>[\w' -]{3,30})"
                   r"|(?:c'est )?(?:quand|quel jour|a quelle heure) (?:est )?(?:la|le|l'|mon|ma) ?(?P<quoi2>[\w' -]{3,30})")


def _dans_le_calendrier(quoi):
    """« C'est mercredi à 14 heures » : le prochain rendez-vous du calendrier de la maison qui porte ce nom, ou None."""
    import time
    import jarvis_foyer
    cle = plat(quoi)
    for e in sorted(jarvis_foyer._lire(jarvis_foyer.FICHIER_CALENDRIER, []), key=lambda e: e.get("quand") or 0):
        nom = plat(e.get("quoi"))
        if (e.get("quand") or 0) > time.time() and len(cle) >= 3 and (cle in nom or nom in cle):
            phrase = jarvis_foyer._phrase_evenement(e)
            return phrase[:1].upper() + phrase[1:] + ("" if phrase.endswith(".") else ".")
    return None
_DEFI = re.compile(r"(?:donne-moi |c'est quoi |quel est |montre-moi )?(?:mon|le) defi(?: du jour)?|combien (?:j'ai|ai-je) d'etoiles|mes etoiles")
_COTE = re.compile(r"(?:mets|met|place|deplace|cale|colle|affiche|mettre)(?:-moi)? (?:la fenetre )?(?:de |d')?(?P<nom>[\w' .+-]{2,30}?) (?:(?:a|sur la|vers la) (?:gauche|droite)|en haut|en bas|en plein ecran|devant|au premier plan)(?: de l'ecran)?")
_PAS_FENETRE = re.compile(r"^(?:le |la |les |l'|toi|ca|mon |ma |mes |un |une |des |cette |cet |ce )|\b(?:video|musique|son|volume|film|reacteur|jarvis|image|photo|texte|barre|fenetres?|youtube|netflix|chaine)\b")


def _vrai(texte, extrait):
    """Le mot tel qu'il a été dit (accents et majuscules), pour le redire proprement."""
    m = re.search(re.escape(extrait), "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if unicodedata.category(c) != "Mn"))
    return texte[m.start():m.end()] if m and len(unicodedata.normalize("NFC", texte)) == len(texte) else extrait


def tard(texte, invite=False, enfant=False):
    brut = unicodedata.normalize("NFC", str(texte or "").replace("’", "'"))
    t = plat(brut)
    if len(t) > 160:
        return None
    m = _ROUTINE.fullmatch(t)
    if m:
        nom = re.sub(r"^(?:de |du |pour )", "", _vrai(brut, m["nom"]))
        import jarvis_routines
        if jarvis_routines._demande_de_lancement(jarvis_routines._n(brut), jarvis_routines._profil()):
            return None                                        # cette routine existe : les commandes habituelles la lancent
        return ("dire", f"Je n'ai pas de routine « {nom} ». Pour la créer, dis : crée une routine {nom}.")
    m = _VERS_QUI.fullmatch(t)
    if m and not re.search(r"\b(?:demain|aujourd'hui|ce soir|ce matin|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|heures?|dans \d+|\d+ ?h)\b", m["qui"]) \
            and not _PAS_QUI.search(m["qui"]) and not re.match(r"(?:quoi|quel|qui)\b", m["qui"]):
        import jarvis_foyer
        qui = _vrai(brut, m["qui"])
        if jarvis_foyer._qui(qui) is None:
            if t.startswith(("dis aux", "annonce aux", "demande aux", "rappelle aux")) or re.match(r"(?:mon|ma|mes|la|le|les) ", m["qui"]):
                return ("dire", "Je peux garder un message pour quelqu'un qui a un profil ici, et le lui dire quand il me parle. "
                                "Donne-moi son prénom, ou dis « crée un profil pour » suivi de son prénom.")
            qui = qui[:1].upper() + qui[1:]
            return ("dire", f"Je n'ai pas de profil pour {qui}. Dis « crée un profil pour {qui} », et je lui dirai tes messages quand je l'entendrai.")
    m = _JOUR.fullmatch(t)
    if m and m["quoi2"]:                                  # « c'est quand la piscine ? » : seulement si c'est dans le calendrier (sinon : Noël, un film…)
        dit = None if invite else _dans_le_calendrier(m["quoi2"])
        return ("dire", dit) if dit else None
    if m and not re.search(r"\b(?:dit|fait|demande|cree|installe|ouvert|allume|besoin|droit|envie|faim|soif|ete|eu)\b", m["quoi"]):
        if invite:
            return ("dire", "Le calendrier de la maison est privé en mode invité.")
        quoi = _vrai(brut, m["quoi"])
        return ("dire", _dans_le_calendrier(m["quoi"])
                or f"Je ne vois pas « {quoi} » dans mon calendrier. Pour l'ajouter, dis par exemple : j'ai {quoi} mercredi à 14 heures.")
    if _DEFI.fullmatch(t) and not enfant:
        return ("dire", "Les défis et les étoiles sont dans un profil enfant. Dis « crée un profil enfant pour » suivi du prénom, puis demande-moi le défi avec ce profil.")
    m = _COTE.fullmatch(t)
    if m and not _PAS_FENETRE.search(m["nom"]):
        import jarvis_fenetres
        nom = _vrai(brut, m["nom"])
        if not jarvis_fenetres.trouver(m["nom"], jarvis_fenetres.SEUIL):
            nom = nom[:1].upper() + nom[1:]
            return ("dire", f"Je ne vois pas de fenêtre {nom} ouverte. Dis « ouvre {nom} », puis redemande-moi de la déplacer.")
    return None
