# -*- coding: utf-8 -*-
"""JARVIS 2.23 - la vie de tous les jours, dite naturellement (problèmes n° 9, 12, 25, 49, 92, 141, 145, 180, 194, 198, 262, 275, 279, 280, 288,
289, 333, 342, 343, 358, 366, 369, 370).

  - rendez-vous et devoirs : « Léo a piscine mercredi à 14 h », « ajoute un devoir de maths pour lundi », « je dois appeler Paul demain » ;
  - la journée : « fais mon point du jour » et « résume ma journée », sans IA ;
  - ce que Jarvis ne fait pas : dit franchement, avec ce qui marche à la place (lire les messages, retrouver le téléphone…).
Rien n'est noté sur une personne sans son « oui ». Tout reste sur ce PC."""
import datetime
import os
import re
import time

from jarvis_reponses import plat

_JOURS = r"(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)"
_MOMENT = (r"(?:demain|apres-demain|ce soir|ce matin|cet apres-midi|" + _JOURS + r"(?: prochain| matin| soir)?|la semaine prochaine|dans \w+ (?:minutes?|heures?|jours?|semaines?)|"
           r"le (?:\d{1,2}|1er|premier) (?:janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)|a \d{1,2} ?h(?:eures?)?(?: ?\d{2})?|a midi)")
INF = {"ouvrir": "ouvre", "lancer": "lance", "fermer": "ferme", "mettre": "mets", "couper": "coupe", "monter": "monte", "baisser": "baisse", "ajouter": "ajoute", "installer": "installe", "changer": "change", "activer": "active",
       "désactiver": "désactive", "desactiver": "désactive", "allumer": "allume", "éteindre": "éteins", "eteindre": "éteins", "chercher": "cherche", "afficher": "affiche", "noter": "note", "lire": "lis", "traduire": "traduis", "parler": "parle"}
_APPS = r"discord|whats ?app|messenger|instagram|insta|snap(?:chat)?|teams|telegram|signal|slack|tiktok|facebook"


def _vrais(t, morceau):
    """Le morceau trouvé sans accents, avec les vrais mots de la personne."""
    import unicodedata
    brut = " ".join(str(t).replace("’", "'").split())
    sans = "".join(unicodedata.normalize("NFD", c)[0].lower()[:1] or c for c in brut)
    i = sans.find(morceau)
    return brut[i:i + len(morceau)] if i >= 0 else morceau


def _proposer(phrase, question):
    return ("proposer", phrase, question)


def _retenir(fait, question):
    def oui():
        import jarvis_memoire as M
        import jarvis_souvenirs
        r = M.retenir(fait, prive=jarvis_souvenirs.garder_pour_soi(fait))
        return "C'est retenu." if r else "Je l'avais déjà retenu." if r is False else "Je n'ai pas pu l'enregistrer : le fichier de ma mémoire est inaccessible sur ce PC."
    return ("demander", oui, question)


# ---------- Rendez-vous, devoirs, choses à faire ----------

_PAS_UN_PRENOM = re.compile(r"^(?:le|la|les|l'|un|une|des|il|elle|on|ca|ce|cette|qui|que|y|tu|vous|nous|ils|elles|je|j'|windows|jarvis|chrome|google|internet|quel\w*|combien|quand|comment|pourquoi|est-ce|demain|aujourd'hui|ce soir)\b")


def rendez_vous(t, s):
    m = re.fullmatch(r"(?P<q>(?:mon|ma|notre) [a-z-]+|[a-z-]{2,20}) (?:a|aura) (?P<quoi>(?!deja |bien |pas |ete )[a-z' -]{2,40}?) (?P<r>(?:tous les |chaque )?(?:" + _MOMENT + r").*)", s)
    if m and re.match(r"(?i)\S+(?: \S+)?\s+(?:a|aura)\s", t) and not re.match(r"(?:rappelle|dis|demande|ecris|envoie|reponds|va|pense|joue|parle|raconte|lis|mets|donne|passe)$", m["q"]) \
            and not _PAS_UN_PRENOM.match(m["q"]) and not re.search(r"\b(?:retard|raison|tort|faim|soif|froid|chaud|mal|peur|sommeil|dit|fait|mange|pris|vu|eu|lieu)\b", m["quoi"]):
        if re.match(r"tous les|chaque", m["r"]):
            return None                                       # une activité de chaque semaine : voir plus bas
        import jarvis_profils
        if jarvis_profils._trouver(m["q"]) is None and re.search(r"\d ?h|\bmidi\b|heure", m["r"]):
            quoi, qui, reste = _vrais(t, m["quoi"]), _vrais(t, m["q"]), _vrais(t, m["r"])
            quoi = re.sub(r"^(?:le |la |un |une |du |de la |l')", "", quoi)
            return ("phrase", f"j'ai {quoi} de {qui} {reste}")
    m = re.fullmatch(r"(?P<q>(?:mon|ma|notre) [a-z-]+|je|j'|on|nous|[a-z-]{2,20}) ?(?P<v>va|vais|allons|a|ai|avons|fait|fais|joue) (?P<x>.{2,40}?) (?P<k>(?:tous les|chaque) " + _JOURS + r"s?.*)", s)
    if m and (m["v"] != "a" or re.search(r"(?i)\ba\s", t)) and not re.match(r"(?:qui|quand|est-ce|le|la|les|il|elle|ca|rappelle|dis|demande|pense|va|joue|mets)$", m["q"]) and not re.search(r"\bfait\b.*\b(?:beau|froid|chaud)\b", s):
        fait = _vrais(t, m[0])
        return _retenir(fait, f"Voulez-vous que je retienne ceci : « {fait} » ?")
    return None


def devoirs(t, s):
    if not re.search(r"\bdevoirs?\b", s) or re.search(r"\b(?:aide|expliqu\w+|corrige|mode devoirs?|revis\w+)\b", s):
        return None
    m = re.fullmatch(r"(?:ajoute|note|rajoute|marque|inscris)(?:-moi)? (?:que j'ai )?(?:un |mon |le )?devoir (?:de |d'|en )(?P<m>[a-z' -]{2,25}?) (?:pour |a rendre (?:pour )?)?(?P<j>(?:le )?" + _MOMENT + r")", s) or \
        re.fullmatch(r"(?P<q>[a-z-]{2,20}|j') ?(?:a|ai) (?:un |des )?devoirs? (?:de |d'|en )(?P<m>[a-z' -]{2,25}?) (?:pour |a rendre (?:pour )?)?(?P<j>(?:le )?" + _MOMENT + r")", s)
    if m:
        qui = m.groupdict().get("q")
        jour, matiere = _vrais(t, m["j"]), _vrais(t, m["m"])
        heure = "" if re.search(r"\d ?h", m["j"]) else " à 8 heures"
        nom = _vrais(t, qui) if qui and qui != "j'" else ""
        import jarvis_profils
        if nom and jarvis_profils._trouver(qui) is not None:
            return ("phrase", f"{nom} a devoir de {matiere} {jour}{heure}")
        return ("phrase", f"j'ai devoir de {matiere}{' de ' + nom if nom else ''} {jour}{heure}")
    if re.fullmatch(r"(?:quels sont |c'est quoi |lis(?:-moi)? |donne-moi )(?:les |mes |des )?devoirs(?: a faire)?(?: (?:de |d')(?P<q>[a-z-]+))?(?: pour (?:demain|la semaine))?|(?:est-ce que )?(?:j'ai|on a|y a-t-il|il y a) (?:des |quoi comme )?devoirs(?: a faire)?", s):
        import jarvis_extras, jarvis_foyer, jarvis_profils
        if jarvis_extras.invite():
            return ("dire", jarvis_extras.REFUS_FOYER)
        d = [e for e in jarvis_foyer._evenements(time.time() - 3600, time.time() + 60 * 86400, None) if re.match(r"devoir", plat(e.get("quoi")))]
        q = re.search(r"devoirs(?: a faire)? (?:de |d')([a-z-]+)", s)
        ident = jarvis_profils._trouver(q[1]) if q else None
        if ident is not None:
            d = [e for e in d if e.get("pour") == ident]
        if not d:
            return ("dire", "Aucun devoir n'est noté. Dis par exemple : ajoute un devoir de maths pour lundi.")
        return ("dire", f"{len(d)} devoir{'s' if len(d) > 1 else ''} : " + " ; ".join(f"{e['quoi'][7:].strip() if plat(e['quoi']).startswith('devoir ') else e['quoi']}, pour {jarvis_foyer._jour_parle(e['quand'])}" for e in d[:8]).replace("de ", "", 0) + ".")
    m = re.fullmatch(r"(?:j'ai (?:fini|fait|termine) )?(?:le |les |mon |mes )?devoirs? (?:de |d'|en )(?P<m>[a-z' -]{2,25}?)(?: (?:est|sont|c'est) (?:faits?|finis?|termines?))?", s)
    if m and re.search(r"\b(?:fini|fait|termine|faits|finis|termines)\b", s):
        import jarvis_foyer
        jarvis_foyer._FINI.oui = True                      # la réponse dit « bravo », pas « c'est annulé »
        return ("phrase", f"annule le devoir de {_vrais(t, m['m'])}")
    return None


def a_faire(t, s):
    """« je dois appeler Paul demain » : un rappel, proposé (n° 358)."""
    m = re.fullmatch(r"(?:je dois|je vais devoir|j'ai besoin d[e']|il faut que je pense a|je dois penser a) ?(?P<x>[a-z]+(?:er|ir|re|oir)\b.*)", s)
    if not m or re.search(r"\b(?:combien|comment|pourquoi|si|est-ce|dire que)\b", s):
        return None
    quand = re.findall(r"\b" + _MOMENT, m["x"])
    if not quand:
        return None
    quoi = m["x"]
    for q in quand:
        quoi = quoi.replace(q, " ")
    quoi = " ".join(quoi.split()).strip(" ,")
    if len(quoi) < 4:
        return None
    moment = " ".join(quand)
    vrai = " ".join(_vrais(t, w) for w in quoi.split())
    de = "d'" if re.match(r"[aeiouyh]", quoi) else "de "
    if re.search(r"\d ?h|\bmidi\b|\bdans \w+ (?:minutes?|heures?)", moment):
        return _proposer(f"rappelle-moi {_moment(t, quand)} {de}{vrai}", f"Voulez-vous que je vous rappelle {_moment(t, quand)} {de}{vrai} ? Dites oui.")
    return ("phrase", f"rappelle-moi {_moment(t, quand)} {de}{vrai}")          # Jarvis demande l'heure


def _moment(t, quand):
    return " ".join(_vrais(t, q) for q in sorted(quand, key=lambda q: bool(re.match(r"a ", q))))


# ---------- Ce que la personne dit d'elle-même (n° 366, 369) ----------

_SUR_SOI = re.compile(r"(?:je suis (?:allergique|intolerant\w*|vegetarien\w*|vegan|diabetique|asthmatique|gauch\w+) ?.*|je (?:porte|dois porter) (?:des|un|une) (?:lunettes|lentilles|appareil).*|mon (?:travail|metier) c'est .+|"
                      r"je travaille (?:comme|dans|chez) .+|j'habite (?:a|au|en|dans) .+|je dois prendre .+ (?:tous les|chaque) .+|(?:mon|ma) \w+ (?:prefere\w*|favorite?) (?:c'est|est) .+)")


def sur_soi(t, s):
    if re.search(r"\?|\b(?:aujourd'hui|ce soir|demain|maintenant|en ce moment|quel\w*)\b", s):
        return None
    if _SUR_SOI.fullmatch(s):
        fait = _vrais(t, s)
        return _retenir(fait, f"Voulez-vous que je m'en souvienne : « {fait} » ? Dites oui.")
    if re.fullmatch(r"je suis (?:un peu |tres |vraiment )?malade(?: aujourd'hui)?|je (?:ne )?me sens pas (?:tres )?bien", s):
        return ("dire", "Désolé de l'apprendre. Je te souhaite un bon rétablissement. Si ça dure ou si ça t'inquiète, un médecin ou un pharmacien pourra te répondre.")
    m = re.fullmatch(r"(?:mon (?:prenom|nom) (?:c'est|est)|je m'appelle|moi c'est) (?P<n>[a-z-]{2,20}(?: [a-z-]{2,20})?)", s)
    if m and not re.match(r"(?:comment|quoi|qui|pas|personne|bon|bien|le|la|un|une)\b", m["n"]):
        import jarvis_personnalite, jarvis_profils
        connu = jarvis_personnalite._prenom_connu()
        if not connu or plat(connu) == m["n"] or jarvis_profils._trouver(m["n"]) is not None:
            return None                                       # premier prénom, ou une personne déjà connue : suite habituelle
        nom = _vrais(t, m["n"]).title()
        return _proposer(f"appelle-moi {nom}", f"Je vous connais sous le nom de {connu}. Voulez-vous que je vous appelle {nom} ? Dites oui. Si c'est une autre personne, dites plutôt « crée un profil pour {nom} ».")
    return None


# ---------- La journée, sans IA (n° 12, 49) ----------

def _echanges_du_jour():
    import jarvis_memoire as M
    jour = datetime.date.today().strftime("%Y-%m-%d")
    with M._verrou:
        return [e for e in M._charger()["echanges"] if str(e.get("date", "")).startswith(jour)]


def journee(s, invite, sans_ia):
    if re.fullmatch(r"(?:resume|raconte|fais le resume de)(?:-moi)? (?:ma|la) journee|qu'est-ce que je t'ai (?:demande|dit)(?: tout a l'heure| aujourd'hui| avant)?|(?:quelles sont |c'est quoi )?mes dernieres demandes", s):
        if invite:
            return ("dire", "En mode invité, je ne garde rien de nos conversations.")
        e = _echanges_du_jour()
        if not e:
            return ("dire", "Je n'ai gardé aucune demande d'aujourd'hui.")
        dits = [" ".join(str(x.get("demande", "")).split())[:80] for x in e[-6:]]
        return ("dire", (f"Aujourd'hui, tu m'as demandé {len(e)} chose{'s' if len(e) > 1 else ''}. " if len(e) <= 29 else "Aujourd'hui, tu m'as demandé beaucoup de choses. ") + ("Les dernières : " if len(e) > 6 else "") + " ; ".join(f"« {d} »" for d in dits) + ".")
    if sans_ia and re.fullmatch(r"(?:fais|donne|dis|lance)(?:-moi)? (?:mon |le |un |ton )?(?:point du jour|briefing)|(?:mon |le )?point du jour|(?:a quoi|comment) (?:ressemble|se presente) ma journee|quoi de prevu (?:aujourd'hui|dans ma journee)", s):
        return ("plusieurs", ["quelle est la date", "quel temps fait-il aujourd'hui"] + ([] if invite else ["qu'est-ce que j'ai aujourd'hui", "quels sont mes rappels"]))
    return None


# ---------- Ce que Jarvis ne fait pas, dit franchement ----------

def limites(t, s):
    m = re.search(rf"\b({_APPS})\b", s)
    if m and re.search(r"\b(?:messages?|notifications?|du nouveau|ecrit|appele?s?|repondu|non lus?)\b", s) and not re.search(r"\b(?:envoie|envoyer|ecris|dis|reponds|ouvre|ferme|installe|mets|discuter|parler|bot|jarvis|createur|serveur)\b", s):
        nom = {"insta": "Instagram", "snap": "Snapchat", "whats app": "WhatsApp", "whatsapp": "WhatsApp", "tiktok": "TikTok"}.get(m[1], m[1].capitalize())
        return _proposer(f"ouvre {nom}", f"Je ne peux pas lire tes messages {nom}. Veux-tu que j'ouvre {nom} ? Dis oui.")
    if re.fullmatch(r"(?:mon |ou est mon |j'ai perdu mon |fais sonner mon |retrouve mon |trouve mon |localise mon )(?:telephone|portable|smartphone|iphone)(?: est ou| a disparu)?", s) and s != "mon telephone":
        return ("dire", "Je ne peux pas le faire sonner d'ici. Pour un téléphone Android, ouvre google.com/android/find ; pour un iPhone, le site iCloud, rubrique Localiser : tu pourras le faire sonner ou le voir sur une carte. Je peux t'ouvrir le site : dis « ouvre iCloud » ou « ouvre google.com/android/find ».")
    if re.fullmatch(r"(?:montre|affiche)(?:-moi)? (?:la |les |ma |mes )cameras?(?: de surveillance)?", s):
        return ("dire", "Je ne sais pas afficher une caméra de surveillance. Ouvre l'application de ta caméra ; si elle est sur ce PC, dis « ouvre », suivi de son nom.")
    if re.fullmatch(r"(?:tu peux )?(?:range|ranger|trie|trier) (?:mon |le |mes )(?:bureau|telechargements|fichiers|dossiers)", s):
        return ("dire", "Je ne range pas tes fichiers tout seul : je ne veux rien déplacer sans que tu l'aies choisi. Je peux ouvrir le dossier, ou créer un dossier : dis par exemple « crée un dossier photos sur le bureau ».")
    if re.fullmatch(r"(?:internet|la connexion|ma connexion)(?: est| marche| fonctionne)? (?:tres |trop |super )?(?:lente?|rame|mal)|(?:internet|la connexion|le wi-?fi) rame", s):
        return ("dire", "Voici ce qui aide le plus souvent : éteins et rallume la box, puis attends deux minutes ; rapproche le PC de la box, ou branche-le avec un câble ; coupe les téléchargements en cours. Pour mesurer, dis « ouvre fast.com ».")
    if re.fullmatch(r"(?:lance|demarre|commence|arrete|stoppe)(?: moi)? (?:l'|un )enregistrement(?: audio| video)?", s):
        return ("dire", "Je ne sais pas commander l'enregistrement dans un logiciel : appuie sur son bouton Enregistrer. Pour une note parlée, dis « prends note ».")
    if re.fullmatch(r"enregistre (?:l'ecran|mon ecran)|partage (?:mon ecran|l'ecran)", s):
        return ("dire", "Je ne sais pas filmer ni partager l'écran. Dans Windows, l'Outil Capture sait le filmer : dis « ouvre l'outil capture ». Pour le partager, passe par ton logiciel d'appel." )
    if re.fullmatch(r"(?:quel est|c'est quoi|donne-moi|montre-moi) (?:mon |le )(?:mot de passe|code) (?:du |de mon |de la |de ma |de )?(?:wi-?fi|box)", s):
        return ("dire", "Je ne lis jamais les mots de passe à voix haute. Celui du Wi-Fi est écrit sous la box, ou dans Windows : Paramètres, Réseau et Internet, Wi-Fi, Propriétés de ton réseau.")
    if re.fullmatch(r"(?:ejecte|enleve|retire|deconnecte) (?:la |ma )?cle usb(?: en securite)?", s):
        return ("dire", "Pour retirer ta clé USB sans risque : clique sur l'icône de clé près de l'horloge, puis « Éjecter ». Attends le message avant de la retirer.")
    return None


# ---------- Le reste ----------

def _nom_de_fichier(n):
    propre = re.sub(r"\s+", " ", re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", n)).strip(" .")
    return propre + " 1" if re.fullmatch(r"(?i)con|prn|aux|nul|com\d|lpt\d", propre) else propre


def nommer(t, s):
    """« crée un dossier nommé quoi de neuf ? sur le bureau » : ce qui suit « nommé » est un nom, jamais une autre demande (n° 9, 343)."""
    m = re.search(r"^\W*(?:jarvis\W+)?(?:cr[ée]e[rsz]?|fais)(?:[- ]moi)? un (?P<g>dossier|fichier|document)(?P<x> texte)?(?: (?:sur|dans) (?P<l1>le bureau|mes documents))? (?:nomm[ée]|appel[ée]|intitul[ée]|qui s'appelle) (?P<n>.+)$", str(t).replace("’", "'").strip(), re.I)
    if not m:
        return None
    n, ou = m["n"], m["l1"] or "le bureau"
    k = re.search(r"^(.+?) (?:sur|dans) (le bureau|mes documents)\W*$", n, re.I)
    if k:
        n, ou = k[1], k[2]
    elif re.search(r" (?:sur|dans) (?:mon bureau|(?:les |le dossier )?documents|(?:les |mes |le dossier )?t[ée]l[ée]chargements)\W*$", n, re.I):
        return None                                   # un autre lieu connu : jarvis_actions_bureau sait le faire
    nom = _nom_de_fichier(n)
    if not nom or len(nom) > 60:
        return ("dire", "Windows n'accepte pas ce nom. Donne-m'en un autre, plus simple.")
    import jarvis_actions_bureau as A
    cle = "bureau" if "bureau" in ou.lower() else "documents"
    if m["g"].lower() == "dossier":
        refus, profil = A._profil()
        if refus:
            return ("dire", refus)
        refus, chemin = A._chemin(cle, nom)
        if refus:
            return ("dire", refus)
        return ("demander", lambda: A._creer(cle, nom, profil, chemin), f"Créer un dossier vide « {nom} » {A._dans(cle)} ? Dis oui pour confirmer.")
    refus, _profil_ = A._profil()
    if refus:
        return ("dire", refus.replace("de dossier", "de fichier"))
    refus, chemin = A._chemin(cle, nom if nom.lower().endswith(".txt") else nom + ".txt")
    if refus:
        return ("dire", refus)

    def creer():
        try:
            with open(chemin, "x", encoding="utf-8"):
                pass
        except OSError:
            return "Windows a refusé de créer ce fichier. Je n'ai rien fait."
        return f"C'est fait : « {os.path.basename(chemin)} » est créé {A._dans(cle)}. Il est vide."
    return ("demander", creer, f"Créer un fichier texte vide « {nom} » {A._dans(cle)} ? Dis oui pour confirmer.")


def volume(s):
    """« double le volume », « moitié moins fort » (n° 145, 210)."""
    m = re.fullmatch(r"(?P<d>double|triple) (?:le |du )?(?:son|volume)|(?:deux fois|(?P<f>trois fois)) (?P<p>plus|moins) fort|(?P<h>(?:la )?moitie moins fort)|(?:baisse|diminue|divise) (?:le )?(?:son|volume) (?:par (?P<n>deux|trois)|de moitie)", s)
    if not m:
        return None
    import jarvis_commandes
    try:
        v = round(jarvis_commandes._volume().GetMasterVolumeLevelScalar() * 100)
    except Exception:
        return None
    k = 3 if (m["d"] == "triple" or m["f"] or m["n"] == "trois") else 2
    n = min(100, v * k) if (m["d"] or m["p"] == "plus") else round(v / k)
    return ("phrase", f"mets le volume à {n}")


_RAPPORTE = re.compile(r"^(?:il (?:parait|paraitrait)|on (?:m'a dit|dit)|apparemment|quelqu'un m'a dit|j'ai lu|j'ai entendu dire)[ ,]+(?:qu'il faut |qu'il faudrait |il faut |d'|de |que )?(?P<x>.*)$")


def divers(t, s, invite):
    m = _RAPPORTE.match(s)
    if m:
        v = m["x"].split(" ", 1)
        if v[0] in INF and len(v) > 1 and not invite:
            ordre = INF[v[0]] + " " + _vrais(t, v[1])
            return _proposer(ordre, "D'accord. Voulez-vous que je le fasse ? Dites oui.")
        return ("dire", "D'accord. Si tu veux que je fasse quelque chose, demande-le-moi directement.") if v[0] in INF else None
    m = re.match(r"(?:est-il|est-ce|serait-il|c'est) (?:vraiment |encore )?possible (?:de |d')(?P<x>.+)$|(?:peut-on|pourrait-on|puis-je|est-ce qu'on peut) (?P<y>.+)$", s)
    if m:
        v = (m["x"] or m["y"]).split(" ", 1)
        if v[0] in INF and len(v) > 1 and not re.search(r"\b(?:sur mars|dans l'espace)\b", s):
            return ("phrase", INF[v[0]] + " " + _vrais(t, v[1]))
    m = re.fullmatch(r"(?P<a>(?:fais|lance|cherche|recherche)(?:-moi)? (?:une recherche )?)en arriere[- ]plan (?P<b>.+)", s)
    if m:
        return ("phrase", (_vrais(t, m["a"].strip()) + " " + _vrais(t, m["b"])))
    m = re.fullmatch(r"(?P<a>(?:reveille-moi|mets(?:-moi)? un reveil|regle (?:un|mon) reveil)) (?:en|avec (?:de la|une)) (?:musique|chanson)(?P<b> .+)", s)
    if m:
        return ("puis", _vrais(t, m["a"]) + _vrais(t, m["b"]), "Par contre, je ne sais pas encore réveiller en musique : tu entendras ma voix.")
    m = re.fullmatch(r"(?:lance|mets|ouvre|regarde|joue|passe)(?:-moi)? (?:une |la |ma |mes |des |de la |un |mon )?(?:video|film|musique|chanson|serie|dvd)s? (?:avec|dans|sur) (?P<l>vlc|kodi|mpc-hc|potplayer|winamp|itunes|apple music|foobar|windows media player|lecteur multimedia)", s)
    if m:
        return ("puis", f"ouvre {_vrais(t, m['l'])}", "Choisis dedans ce que tu veux : je ne sais pas choisir un titre à l'intérieur de ce logiciel. Tu peux aussi dire « ouvre le fichier », suivi de son nom.")
    m = re.fullmatch(r"(?:mets|prends|choisis|remets) (?:mon |le |ton )?theme (?P<n>.+)", s)
    if m:
        import jarvis_extras
        dit = jarvis_extras.commande_couleur(str(t).lower())
        return ("dire", dit) if dit else None
    if not invite and re.fullmatch(r"qui (?:parle|suis-je)|c'est moi", s):
        import jarvis_personnalite
        n = jarvis_personnalite._prenom_connu()
        return ("dire", f"Je suis Jarvis. Et je crois que tu es {n}. Si ce n'est pas le cas, dis « c'est », suivi de ton prénom." if n else "Je suis Jarvis. Je ne connais pas encore ton prénom : dis « appelle-moi », suivi de ton prénom.")
    m = re.fullmatch(r"(?:dis|annonce) a (?:tout le monde|toute la (?:famille|maison)|tous) (?:que |qu')(?P<x>.+)", s)
    if m and not invite:
        import jarvis_profils
        autres = [f.get("prenom") for i, f in jarvis_profils._lire().items() if f.get("prenom") and i != (jarvis_profils.actif() or "")]
        if autres:
            return ("plusieurs", [f"dis à {p} que {_vrais(t, m['x'])}" for p in autres[:6]])
        return ("dire", "Je ne connais personne d'autre dans la maison pour l'instant. Pour ajouter quelqu'un : « crée un profil pour Marie ». Ensuite, je lui passerai tes messages quand il me parlera.")
    return None


# ---------- La même chose avec un autre logiciel (n° 333) ----------

def meme_chose(t, s, avant):
    m = re.fullmatch(r"(?:et )?(?:re)?(?:fais )?(?:la )?(?:meme chose|pareil)(?: pour| avec) (?:le |la |les |l')?(?P<x>.{2,40})", s)
    if not m or not avant:
        return None
    a = plat(avant)
    for motif, neuf in ((r"(ouvre|ferme|lance|reduis|agrandis|installe|quitte) (?:le |la |les |l')?.{2,40}", "{1} {x}"), (r"mets (?:le |la |les |l')?.{2,30}? (a gauche|a droite|en grand|en plein ecran|en haut|en bas|devant)", "mets {x} {1}")):
        k = re.fullmatch(motif, a)
        if k:
            return ("phrase", neuf.replace("{x}", _vrais(t, m["x"])).replace("{1}", _vrais(avant, k[1])))
    return ("dire", "La même chose que quoi ? Dis-moi la demande en entier.")


def repondre(texte, avant="", invite=False, enfant=False, sans_ia=True):
    """None, ou : ("dire", réponse) · ("phrase", demande) · ("proposer", demande, question) · ("demander", action, question) ·
    ("puis", demande, ajout) · ("plusieurs", [demandes])."""
    t, s = " ".join(str(texte or "").replace("’", "'").split()), plat(texte)
    t = re.sub(r"(?i)^\W*(?:dis |hey |ok )?jarvis\W+", "", t).strip(" .!")
    if not s or len(s) > 200:
        return None
    r = meme_chose(t, s, avant) or nommer(t, s) or journee(s, invite, sans_ia) or limites(t, s) or volume(s) or divers(t, s, invite)
    if r:
        return r
    if invite:
        return None
    r = devoirs(t, s) or rendez_vous(t, s) or a_faire(t, s)
    return r or (None if enfant else sur_soi(t, s))
