# -*- coding: utf-8 -*-
"""JARVIS - faire sa liste de courses en parlant naturellement (1.86, vu dans le rapport du PC 7bb1ca le 01/12/2026).

Ce qui partait vers Claude (qui ne peut pas écrire dans la liste de Jarvis) et qui est maintenant fait par Jarvis :
  « peux-tu me faire une liste de courses ? »      -> Jarvis écoute les articles (dictée), puis « c'est tout »
  « ajoute à la liste jambon blanc et cornichons »  -> la liste AVANT les articles
  « Jarvis, ajoute du camembert »                   -> juste après avoir parlé de la liste : c'est pour elle
  « relis-moi la », « relis-la », « relis-la-moi »  -> juste après avoir parlé de la liste : il la relit
Pendant la dictée, chaque phrase est une suite d'articles (« du jambon, des œufs et deux baguettes ») ; Jarvis dit
ce qu'il a noté, on peut corriger (« enlève les œufs de la liste »), et « c'est tout » / « c'est bon » termine. La
dictée s'arrête aussi toute seule après 90 secondes sans rien dire."""
import re
import time

DUREE_DICTEE = 90          # secondes sans article : la dictée s'arrête
DUREE_CONTEXTE = 180       # « ajoute du camembert », « relis-la » : seulement juste après avoir parlé de la liste
etat = {"dictee": False, "nom": "courses", "dernier": 0.0, "contexte": 0.0}

_FAIRE = re.compile(r"\b(?:fais|faire|fait|faites|commence|commencer|cree|creer|prepare|preparer|dresse|on fait|on va faire|"
                    r"aide[- ]moi a faire|j'ai besoin d'une?|je veux faire|on prepare)\b.{0,25}\bliste(?: de| des)? "
                    r"(?:courses|course|commissions|achats|t[âa]ches|choses [àa] faire)\b")
_FIN = re.compile(r"^\W*(?:jarvis\W+)?(?:c'est tout|c'est bon|ca sera tout|ce sera tout|c'est fini|fini|termine|j'ai fini|"
                  r"j'ai termine|stop|arrete|rien d'autre|plus rien|non merci|merci c'est tout|c'est tout merci|voila|"
                  r"voila c'est tout|c'est tout pour (?:la liste|aujourd'hui))\W*$")
_ANNULER = re.compile(r"^\W*(?:jarvis\W+)?(?:annule|laisse tomber|oublie|on arrete la liste)\W*$")
_AJOUTE_SEUL = re.compile(r"^\W*(?:jarvis\W+)?(?:et\s+)?(?:ajoutes?|ajoutez|ajouter|rajoutes?|rajoutez|rajouter|mets|mettez|"
                          r"rajoute aussi|ajoute aussi|ajoute encore|note|notez|plus)\s+(?P<quoi>.+?)\W*$")
_LISTE_AVANT = re.compile(r"^\W*(?:jarvis\W+)?(?:c'est vrai qu'on |on |tu )?(?:ajoutes?|ajoutez|ajouter|rajoutes?|rajouter|mets|mettre|"
                          r"inscris|note)\s+(?:a|à|sur|dans)\s+(?:la |ma )?liste(?: de| des)?(?P<type> courses| course| t[âa]ches| choses [àa] faire)?"
                          r"\s*[:,]?\s+(?P<quoi>.+?)\W*$")
_RELIS = re.compile(r"^\W*(?:jarvis\W+)?(?:re)?(?:lis|lit|lire|li|dis|redis)[- ]?(?:moi|nous)?[- ]?(?:la|le|les|l'|tout|ca)?"
                    r"(?:[- ]?moi)?\W*$|^\W*(?:jarvis\W+)?(?:re)?lis(?:[- ]moi)? (?:mes|ma|les) (?:courses|articles|achats|commissions)\W*$|"
                    r"^\W*(?:jarvis\W+)?qu'est-ce qu'il y a dessus\W*$|^\W*(?:jarvis\W+)?(?:on|tu) en est ou\W*$")
_PAS_DES_COURSES = re.compile(r"\b(?:rappel|minuteur|alarme|reveil|agenda|calendrier|rendez-vous|evenement|note dans|"
                              r"memoire|favori|playlist|musique|chanson|contact|routine|regle|profils?|programme|application|"
                              r"membres? (?:du foyer|de la famille)|au foyer|a la famille|dans (?:le foyer|la famille)|"
                              r"au calendrier|a l'agenda|dans mes notes|a mes notes)\b")
# Pendant la dictée, une phrase sans « ajoute » n'est notée que si elle ressemble à des articles (« du jambon, des œufs »).
# Bilan du 01/12/2026 : « connecte-toi à mon imprimante 3D » finissait sur la liste. Une phrase qui commence par un verbe
# de commande, une question, ou qui parle à Jarvis (« -toi », « tu ») passe à la suite des commandes.
_PAS_UN_ARTICLE = re.compile(
    r"^\W*(?:jarvis\W+)?(?:ouvre|ouvrir|ferme|fermer|lance|lancer|connecte|branche|eteins|eteint|allume|appelle|cherche|"
    r"dis|dit|montre|joue|baisse|monte|coupe|rappelle|envoie|regarde|donne|affiche|fais|va|vas|arrete|change|passe|"
    r"redemarre|quelle?s?|quel|comment|pourquoi|combien|quand|ou est|est-ce|qu'est|il est|il fait|c'est quoi|qui|"
    r"tu|je|j'|peux|pourrais|veux|bonjour|bonsoir|salut|merci)\b|-(?:toi|moi|nous|vous)\b|\?")


def _norm(t):
    import unicodedata
    t = (t or "").lower().replace("’", "'").replace("œ", "oe")
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").strip()


def articles(quoi):
    """« jambon blanc, des œufs et deux baguettes puis du lait » -> [« jambon blanc », « des œufs », ...].
    Sans virgule (la voix), on coupe aussi devant un article : « du jambon des œufs » -> 2 articles."""
    quoi = re.sub(r"\b(?:s'il te plait|s'il vous plait|merci|aussi|egalement|encore|alors|euh|ben|bon)\b", " ", quoi, flags=re.I)
    quoi = re.sub(r"^\W*(?:a la liste|sur la liste|dans la liste|a ma liste)\b", " ", quoi, flags=re.I)
    morceaux = re.split(r"\s*(?:,(?!(?<=\d,)\d)|;|\bpuis\b|\bensuite\b|\bet puis\b|\bet\b)\s*", quoi, flags=re.I)
    sortie = []
    for m in morceaux:
        sortie += re.split(r"\s+(?=(?:du|des|de la|de l'|un|une|deux|trois|quatre|cinq|six|dix|douze|\d+)\s)", m.strip(), flags=re.I)
    return [s.strip(" .!?-") for s in sortie if len(s.strip(" .!?-")) >= 2 and not re.fullmatch(r"(?:la|le|les|a|de)", s.strip())]


def _ajouter(elements, nom):
    import jarvis_pratique as P
    if not elements:
        return None
    return P.commande_liste("ajoute " + ", ".join(elements) + " à la liste " + ("de tâches" if nom == "tâches" else "de courses"))


def toucher(nom="courses"):
    """La liste vient d'être utilisée (par n'importe quelle commande) : « ajoute X » et « relis-la » la visent."""
    etat.update(contexte=time.time(), nom=nom)


def commande(t):
    """À appeler TÔT dans la chaîne des commandes. Ne répond que dans les cas de la liste, sinon None."""
    n = _norm(t)
    if not n:
        return None
    maintenant = time.time()
    if etat["dictee"] and maintenant - etat["dernier"] > DUREE_DICTEE:
        etat["dictee"] = False
    # 1. « fais-moi une liste de courses » : on écoute les articles
    if _FAIRE.search(n) and not re.search(r"\b(?:lis|relis|vide|efface|supprime)\b", n):
        etat.update(dictee=True, dernier=maintenant, contexte=maintenant,
                    nom="tâches" if re.search(r"taches|choses a faire", n) else "courses")
        reste = re.split(r"\bliste(?: de| des)? (?:courses|course|commissions|achats|t[âa]ches|choses [àa] faire)\b", t, maxsplit=1, flags=re.I)
        apres = articles(reste[1]) if len(reste) > 1 and re.search(r"\w{3,}", reste[1]) else []
        if apres and not re.fullmatch(r"\W*(?:s'il te plait|stp|svp)?\W*", reste[1].lower()):
            debut = _ajouter(apres, etat["nom"])
            return (debut or "") + " Autre chose ? Dis « c'est tout » quand tu as fini."
        return ("Avec plaisir, je t'écoute. Dis-moi les articles, un par un ou plusieurs à la fois, par exemple « du "
                "jambon, des œufs et du lait ». Dis « c'est tout » quand tu as fini.")
    # 2. pendant la dictée
    if etat["dictee"]:
        import jarvis_listes
        suite = jarvis_listes.pendant_dictee(t, etat)          # 2.23 (n° 252) : « euh », « maman est au téléphone » ne sont pas des articles
        if suite and suite[0] == "dit":
            return suite[1]
        if suite and suite[0] == "dehors":
            return None
        if suite:
            t = suite[1]
            n = _norm(t)
        if _FIN.match(n):
            etat["dictee"] = False
            import jarvis_pratique as P
            liste = P._lire_listes().get(etat["nom"], [])
            return ("C'est noté. " + (f"Sur ta liste de {etat['nom']} : {P._enumerer(liste)}." if liste else
                                      "Ta liste est vide."))
        if _ANNULER.match(n):
            etat["dictee"] = False
            return "D'accord, j'arrête d'écrire la liste. Ce qui est noté reste noté."
        if re.search(r"\b(?:enleve|retire|supprime|efface|raye|vide|lis|relis)\b", n):
            etat["dernier"] = maintenant
            return None                                  # « enlève les œufs de la liste » : la commande habituelle
        m = _AJOUTE_SEUL.match(t.lower()) or None
        quoi = m.group("quoi") if m else t
        if re.fullmatch(r"\W*(?:un|une|des|du|de|le|la|les)\W*", _norm(quoi)):
            return "Quel article veux-tu ajouter ?"
        if _PAS_DES_COURSES.search(n) or len(n) > 160 or (not m and _PAS_UN_ARTICLE.search(n)):
            return None                                  # une autre demande : on la laisse passer (la dictée continue)
        etat["dernier"] = etat["contexte"] = maintenant
        r = _ajouter(articles(quoi), etat["nom"])
        return (r + " Autre chose ?") if r else None
    # 3. « ajoute à la liste X, Y et Z » (la liste avant les articles)
    m = _LISTE_AVANT.match(t.lower().replace("’", "'"))
    if m:
        etat["contexte"] = maintenant
        import jarvis_pratique as P
        nom = P._quelle_liste(m.group("type"))
        return _ajouter(articles(m.group("quoi")), nom)
    # 4. juste après avoir parlé de la liste : « ajoute du camembert », « relis-la »
    if maintenant - etat["contexte"] < DUREE_CONTEXTE:
        if re.search(r"\bliste\b", n):
            return None                                  # la commande habituelle sait faire
        m = _AJOUTE_SEUL.match(t.lower().replace("’", "'"))
        # hors dictée, seulement « ajoute / rajoute » : « mets la télé », « plus fort » ne vont jamais sur la liste
        if m and re.match(r"^\W*(?:jarvis\W+)?(?:et\s+)?r?ajout", n) and not _PAS_DES_COURSES.search(n) \
                and not re.search(r"-(?:toi|moi)\b|\b(?:tele|television|volume|son|lumiere|fenetre)\b", n):
            etat["contexte"] = maintenant
            return _ajouter(articles(m.group("quoi")), etat["nom"])
        if _RELIS.match(n):
            import jarvis_pratique as P
            etat["contexte"] = maintenant
            liste = P._lire_listes().get(etat["nom"], [])
            return f"Sur ta liste de {etat['nom']} : {P._enumerer(liste)}." if liste else f"Ta liste de {etat['nom']} est vide."
    return None
