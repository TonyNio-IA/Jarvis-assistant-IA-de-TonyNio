# -*- coding: utf-8 -*-
"""Jarvis 2 - les sites personnels (06/12/2026, demandes vues sur le Drive : PC 0e2c9d et c5a6fb).

Certains sites n'ont pas une adresse unique, connue d'avance : l'ENT (espace numérique de travail du collège ou du
lycée, « Lycée connecté »...), Pronote, l'intranet du travail... Jarvis apprend leur adresse une fois, puis les ouvre :

  « ouvre mon ENT », « va sur l'ENT », « ouvre l'ENT dans le navigateur », « lycée connecté »...
      -> adresse connue : le site s'ouvre ; sinon Jarvis explique comment la lui apprendre (et aide à la trouver)
  « retiens ce site comme mon ENT », « enregistre cette page sous le nom Pronote », « ce site, c'est mon ENT »
      -> Jarvis lit l'adresse de la page ouverte devant (navigateur au premier plan) et la garde
  « ouvre Pronote », « va sur l'intranet » : tout nom déjà retenu s'ouvre de la même façon
  « oublie le site Pronote », « quels sites tu connais »

Les adresses restent sur ce PC (sites_perso.json, jamais publié, jamais envoyé dans les rapports). Seule la partie
« site + chemin » de l'adresse est gardée : ce qui suit un « ? » (identifiants de session) est retiré.
"""
import re
import time
import urllib.parse

FICHIER = "sites_perso.json"

# noms qui désignent l'ENT, tels que la reconnaissance vocale les écrit
_ENT = (r"(?:l[' ]?)?(?:ent|e\.? ?n\.? ?t\.?|unt|u n t|eent|aint|hein t|l'unt|lent)"
        r"|(?:lyc[ée]e|lisser|lys[ée]e|ici|lici|lyc[ée]es) connect[ée]e?s?"
        r"|espace num[ée]rique(?: de travail)?(?: du lyc[ée]e| du coll[èe]ge| de l'[ée]cole)?"
        r"|(?:mon |l')?environnement num[ée]rique de travail")
_PRONOTE = r"pro ?notes?|pronautes?|pro note|prononte"
CONNUS = (("ent", "ENT", _ENT), ("pronote", "Pronote", _PRONOTE))

_DEBUT = r"^\W*(?:jarvis\W+)?(?:(?:est-ce que tu peux|tu peux|peux-tu|pourrais-tu|tu pourrais|s'il te pla[iî]t)\s+)?(?:m'|me\s+)?"
_FIN = (r"(?:\s+(?:sur google|sur internet|sur chrome|sur le navigateur|dans le navigateur|dans chrome|sur edge|"
        r"dans mon navigateur|du lyc[ée]e|de mon lyc[ée]e|du coll[èe]ge|de mon coll[èe]ge|de l'[ée]cole|de mon [ée]cole))*"
        r"(?:\W+(?:jarvis|s'il te pla[iî]t|s'il vous pla[iî]t|stp|svp))?\W*$")
_OUVRIR = re.compile(_DEBUT + r"(?:ouvre|ouvres|ouvrez|ouvrir|lance|lances|lancer|va|vas|aller|allez|affiche|connecte[- ]toi)"
                     r"(?:[- ](?:moi|nous))?\s+(?:sur\s+|dans\s+|à\s+|a\s+|au\s+)?(?:le site (?:de |d'|du )?|la page (?:de |d'|du )?)?"
                     r"(?:mon |ma |mes |l'|l |le |la |notre )?(?P<nom>[\w'. -]{2,40}?)" + _FIN)
_RETENIR = re.compile(_DEBUT + r"(?:retiens|retenir|retient|enregistre|enregistrer|m[ée]morise|m[ée]moriser|garde|note|"
                      r"sauvegarde|ajoute)\s+(?:bien\s+)?(?:ce site|cette page|cette adresse|ce lien|le site|la page)"
                      r"(?: internet| web)?(?: ouvert[e]?)?\s+(?:comme|sous le nom(?: de)?|en tant que|pour|avec le nom)\s+"
                      r"(?:[ée]tant\s+)?(?:mon |ma |l'|l |le |la |notre )?(?P<nom>[\w'. -]{2,40}?)" + _FIN)
_CEST = re.compile(r"^\W*(?:jarvis\W+)?(?:ce site|cette page|cette adresse)(?:\s+ouverte?)?\s*,?\s*(?:c'est|est)\s+"
                   r"(?:mon |ma |l'|l |le |la |notre )?(?P<nom>[\w'. -]{2,40}?)\W*$")
_OUBLIER = re.compile(_DEBUT + r"(?:oublie|oublier|supprime|efface|retire|enl[èe]ve)\s+(?:le site|la page|l'adresse(?: de| du)?)\s+"
                      r"(?:de |d'|du )?(?:mon |ma |l'|l |le |la )?(?P<nom>[\w'. -]{2,40}?)" + _FIN)
_LISTE = re.compile(r"\b(?:quels|quelles|liste|lis)\b.{0,20}\b(?:sites?|pages?)\b.{0,25}\b(?:connais|retenu\w*|enregistr\w*|"
                    r"m[ée]moris\w*|perso\w*)\b|\bmes sites(?: perso\w*| enregistr\w*)?\W*$")
_PAS_UN_NOM = re.compile(r"^(?:ce|cette|le|la|les|un|une|des|google|internet|chrome|navigateur|youtube|site|page|fen[eê]tre|"
                         r"onglet|application|appli|logiciel|programme|dossier|fichier|r[ée]glages?|param[eè]tres?|"
                         r"musique|photos?|images?|vid[ée]os?|m[ée]t[ée]o|mails?|messagerie|agenda)$")


def _tu(a, b):
    try:
        import jarvis_caractere
        return b if jarvis_caractere.vouvoie() else a
    except Exception:
        return a


def _simple(texte):
    t = str(texte or "").lower().replace("’", "'")
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c")):
        t = re.sub("[" + a + "]", b, t)
    t = re.sub(r"^(?:mon|ma|mes|le|la|les|l'|l|notre|site|page)\s+", "", t.strip(" .'-"))
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _connu(nom):
    """("ent", "ENT") si le nom désigne l'ENT ou Pronote, sinon None."""
    n = str(nom or "").lower().replace("’", "'").strip(" .'-")
    for cle, affiche, motif in CONNUS:
        if re.fullmatch(r"(?:" + motif + r")", n):
            return cle, affiche
    return None


def _cle(nom):
    c = _connu(nom)
    return (c[0], c[1]) if c else (_simple(nom), str(nom).strip(" .'-"))


def lire():
    try:
        import jarvis_donnees
        d = jarvis_donnees.lire_json(FICHIER, {}, signaler=False)
    except Exception:
        d = {}
    sites = d.get("sites") if isinstance(d, dict) else None
    return {k: v for k, v in (sites or {}).items() if isinstance(v, dict) and str(v.get("adresse", "")).startswith("http")}


def _ecrire(sites):
    try:
        import jarvis_donnees
        return bool(jarvis_donnees.ecrire_json(FICHIER, {"sites": sites}))
    except Exception as erreur:
        print("Sites personnels :", erreur)
        return False


def adresse_propre(adresse):
    """« https://ent.lycee.fr/login?session=abc » -> « https://ent.lycee.fr/login » ; None si ce n'est pas une adresse web."""
    a = str(adresse or "").strip().split()[0] if str(adresse or "").strip() else ""
    if a and not re.match(r"^[a-z]+://", a, re.I) and re.match(r"^[\w-]+(?:\.[\w-]+)+(?:/|$)", a):
        a = "https://" + a
    try:
        p = urllib.parse.urlsplit(a)
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not p.netloc or " " in p.netloc:
        return None
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path or "/", "", ""))


def adresse_de_la_page():
    """L'adresse de la page ouverte dans le navigateur au premier plan (Ctrl+L, Ctrl+C, Échap), sans perdre le
    presse-papiers. None si le navigateur n'est pas devant."""
    import jarvis_web
    if not jarvis_web.navigateur_actif():
        return None
    import jarvis_ecran
    import jarvis_pratique
    ancien = jarvis_ecran.lire_presse_papiers()
    jarvis_ecran.ecrire_presse_papiers("")
    texte = ""
    try:
        jarvis_pratique.touches(jarvis_pratique.CTRL, 0x4C)        # Ctrl+L : la barre d'adresse
        time.sleep(0.25)
        jarvis_pratique.touches(jarvis_pratique.CTRL, 0x43)        # Ctrl+C
        for _ in range(10):
            time.sleep(0.12)
            texte = jarvis_ecran.lire_presse_papiers()
            if texte:
                break
        jarvis_pratique.touches(0x1B)                              # Échap : la page reprend la main
    finally:
        jarvis_ecran.ecrire_presse_papiers(ancien or "")
    return adresse_propre(texte)


def _ouvrir(adresse):
    import jarvis_web
    jarvis_web.ouvrir_devant(adresse)


def peut_etre_un_site(nom):
    """Vrai si « nom » ressemble à un nom de site (pas un mot de tous les jours) : sert à proposer « retiens ce site
    comme… » quand Jarvis ne trouve pas l'application. « ouvre la porte » ne doit pas proposer d'enregistrer un site."""
    mots_ = [m for m in re.findall(r"[a-zàâäéèêëîïôöùûüç0-9]+", str(nom or "").lower()) if m not in ("le", "la", "les", "de", "du", "des", "l")]
    if not mots_ or len(mots_) > 3:
        return False
    try:
        import jarvis_mots_francais
        connus = jarvis_mots_francais.mots()
    except Exception:
        return False
    return any(m not in connus for m in mots_)


def _nom_ok(nom):
    s = _simple(nom)
    return bool(s) and len(s) >= 2 and len(s.split()) <= 4 and not _PAS_UN_NOM.match(s)


def _retenir(nom, lire_adresse=adresse_de_la_page):
    cle, affiche = _cle(nom)
    adresse = lire_adresse()
    if not adresse:
        return _tu(f"Je n'ai pas pu lire l'adresse de la page. Mets la page de {affiche} devant toi dans ton navigateur, "
                   f"puis redis : retiens ce site comme {affiche}.",
                   f"Je n'ai pas pu lire l'adresse de la page. Mettez la page de {affiche} devant vous dans votre navigateur, "
                   f"puis redites : retiens ce site comme {affiche}.")
    sites = lire()
    sites[cle] = {"nom": affiche, "adresse": adresse, "t": int(time.time())}
    if not _ecrire(sites):
        return "Je n'ai pas réussi à enregistrer ce site."
    hote = urllib.parse.urlsplit(adresse).netloc
    return _tu(f"C'est noté : {affiche}, c'est le site {hote}. Dis simplement : ouvre {affiche}, et je l'ouvrirai.",
               f"C'est noté : {affiche}, c'est le site {hote}. Dites simplement : ouvre {affiche}, et je l'ouvrirai.")


def commande(t, lire_adresse=adresse_de_la_page, ouvrir=_ouvrir):
    """La réponse de Jarvis, ou None. t : la demande déjà nettoyée."""
    if not t:
        return None
    t = str(t).lower().replace("’", "'").strip()
    m = re.match(_DEBUT + r"(?:retiens|enregistre|ajoute|garde|m[ée]morise) (?:le site |l'adresse |la page )?(?P<a>(?:https?://)?(?:www\.)?[a-z0-9-]+(?:(?:\.| point | tiret )[a-z0-9-]+)*(?:\.| point )"
                 r"(?:fr|com|org|net|io|tv|be|ch|eu|info|gouv\.fr)(?:/\S*)?) (?:comme|sous le nom(?: de)?|avec le nom|et appelle[- ]l[ae]) (?:mon |ma |mes |le |la |notre |l')?(?P<nom>[\w'. -]{2,40}?)" + _FIN, t)
    if m and _nom_ok(m.group("nom")):                         # 2.23 (n° 178) : « retiens le site exemple.fr comme mon club »
        dite = adresse_propre(m.group("a").replace(" point ", ".").replace(" tiret ", "-"))
        if dite:
            return _retenir(m.group("nom"), lambda: dite)
    m = _RETENIR.match(t) or _CEST.match(t)
    if m and _nom_ok(m.group("nom")):
        return _retenir(m.group("nom"), lire_adresse)
    m = _OUBLIER.match(t)
    if m:
        cle, affiche = _cle(m.group("nom"))
        sites = lire()
        if cle in sites:
            sites.pop(cle)
            _ecrire(sites)
            return _tu(f"J'ai oublié l'adresse de {affiche}.", f"J'ai oublié l'adresse de {affiche}.")
        return None
    if _LISTE.search(t):
        sites = lire()
        if not sites:
            return _tu("Je n'ai encore retenu aucun site. Ouvre un site, puis dis : retiens ce site comme, et son nom.",
                       "Je n'ai encore retenu aucun site. Ouvrez un site, puis dites : retiens ce site comme, et son nom.")
        noms = [v.get("nom") or k for k, v in sites.items()]
        return "Je connais " + (", ".join(noms[:-1]) + " et " + noms[-1] if len(noms) > 1 else noms[0]) + "."
    m = _OUVRIR.match(t)
    nom = m.group("nom").strip(" .'-") if m else ""
    if not m:
        c = _connu(re.sub(r"^\W*(?:jarvis\W+)?|\W*$", "", t))          # « Jarvis, lycée connecté. » dit seul
        if not c:
            return None
        nom = c[1]
    cle, affiche = _cle(nom)
    sites = lire()
    if cle not in sites and m:
        # Préserver un titre complet qui existe. Une indication d'urgence finale
        # n'est pas le nom d'un autre site, même à la suite de « ouvre-moi ».
        court = re.sub(r"[, ]+(?:tout de suite|maintenant|imm[ée]diatement|de suite)$", "", nom)
        if court != nom and _nom_ok(court):
            cle, affiche = _cle(court)
    if cle not in sites and m and re.search(r"\b(?:le site|la page)\b", t[:m.start("nom")]):
        # Uniquement un site explicitement demandé et appris. Ne pas deviner d'adresse.
        import jarvis_noms_logiciels
        variante = jarvis_noms_logiciels._VARIANTES_224.get(cle)
        if variante in sites:
            choix = jarvis_noms_logiciels.voisins_ambigus(
                cle, {k: (v.get("nom") or k, k) for k, v in sites.items()}, variante)
            if choix:
                return "Plusieurs sites se ressemblent. Lequel faut-il ouvrir ? " + " ou ".join(n for n, _ in choix) + " ?"
            cle = variante
            affiche = variante
    if cle in sites:
        ouvrir(sites[cle]["adresse"])
        return _tu(f"J'ouvre {sites[cle].get('nom') or affiche}.", f"J'ouvre {sites[cle].get('nom') or affiche}.")
    if not _connu(nom):
        return None                    # un autre nom : les commandes habituelles s'en occupent
    ouvrir("https://www.google.com/search?q=" + urllib.parse.quote(affiche + " connexion"))
    if cle == "ent":
        return _tu("Je ne connais pas encore l'adresse de ton ENT : chaque lycée et chaque collège a la sienne. Je cherche ENT "
                   "sur Google. Ouvre le tien, puis dis-moi : retiens ce site comme mon ENT. Ensuite, je l'ouvrirai directement.",
                   "Je ne connais pas encore l'adresse de votre ENT : chaque lycée et chaque collège a la sienne. Je cherche ENT "
                   "sur Google. Ouvrez le vôtre, puis dites-moi : retiens ce site comme mon ENT. Ensuite, je l'ouvrirai directement.")
    return _tu(f"Je ne connais pas encore l'adresse de {affiche} : chaque établissement a la sienne. Je la cherche sur Google. "
               f"Ouvre la bonne page, puis dis-moi : retiens ce site comme {affiche}.",
               f"Je ne connais pas encore l'adresse de {affiche} : chaque établissement a la sienne. Je la cherche sur Google. "
               f"Ouvrez la bonne page, puis dites-moi : retiens ce site comme {affiche}.")
