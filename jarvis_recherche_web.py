# -*- coding: utf-8 -*-
"""
JARVIS - la recherche web par phrase, en local et gratuite (1.85, décidé avec Tonynio le 01/12/2026).

Pas de réglage : c'est la phrase qui choisit le mode.
  - actualités   : « les actualités sur la PS5 », « quoi de neuf sur SpaceX » -> 3 titres récents, avec la date et le journal.
  - prix         : « combien coûte une PS5 », « quel est le prix d'un aspirateur Dyson V12 » -> une FOURCHETTE de prix
                   relevée dans les résultats, avec les sites d'où elle vient.
  - comparaison  : « compare la PS5 et la Xbox », « différence entre X et Y » -> 2 ou 3 différences dites à voix haute
                   (l'écart de prix, puis des phrases de comparaison relevées sur des sites, chacune avec son site),
                   et un petit tableau affiché à l'écran (gardé aussi dans « Rapports de Jarvis »).
Toujours la source citée à voix haute. Jamais un chiffre sans source : si Jarvis ne trouve pas, il le dit.
1.85 : DuckDuckGo bloque souvent les recherches faites par un programme. Pour les prix et les comparaisons, quand rien
de fiable n'est trouvé ainsi, Jarvis demande à Claude de chercher (tâche de fond, consomme un peu de quota) et annonce
le résultat dès qu'il est prêt. Gemini ne peut pas le faire : sa clé gratuite n'a pas le droit de chercher sur Google.
Tout se fait sur le PC (flux Google Actualités, résultats de DuckDuckGo) : aucun quota Claude. Rien en mode enfant.
"""
import datetime
import html
import os
import re
import json
import statistics
import threading
import urllib.parse
import urllib.request

AGENT = "Mozilla/5.0 (Jarvis recherche)"
DELAI_S = 12
MAX_TITRES = 3
MIN_PRIX = 2                 # au moins deux prix relevés pour parler de fourchette
lecteur_web = None           # essais : fonction(url) -> texte (HTML)
lecteur_actualites = None    # essais : fonction(sujet) -> [{"titre", "source", "date"}]
enregistrer_tableau = None   # essais : fonction(titre, texte) ; sinon le dossier « Rapports de Jarvis »
afficher_tableau = None      # essais : fonction(chemin) ; sinon le fichier s'ouvre à l'écran (Bloc-notes)
MAX_DIFFERENCES = 3
chercheur_claude = None       # essais : fonction(question, consigne) -> texte de Claude
annonceur = None              # essais : fonction(texte, erreur) ; sinon l'annonce des tâches de fond de Jarvis
DELAI_CLAUDE_S = 300
_claude_en_cours = threading.Lock()
CONSIGNE_PRIX = (
    "Tu cherches des prix sur Internet pour un assistant vocal français. Fais de vraies recherches sur des sites marchands "
    "français. Réponds UNIQUEMENT par un objet JSON, sans aucun texte autour, de la forme : "
    '{"prix": [{"objet": "a", "site": "boulanger.com", "url": "https://...", "euros": 449.99, "produit": "nom exact"}], '
    '"differences": [{"texte": "une phrase courte", "site": "lesnumeriques.com", "url": "https://..."}]}. '
    "Seulement des prix lus aujourd'hui sur la page dont tu donnes l'adresse, en euros, pour le produit neuf demandé "
    "(jamais un accessoire, un jeu ou un abonnement). Cherche au moins 3 sites. N'invente rien : si tu ne trouves pas, "
    "laisse la liste vide.")
try:                # 2.04 : consigne de sécurité (les pages des marchands sont des données, jamais des ordres)
    import jarvis_contenu_externe as _securite_contenu
    CONSIGNE_PRIX += _securite_contenu.consigne_courte()
except Exception as _erreur:   # 16/12/2026 : jamais sans consigne de sécurité
    print("Sécurité des contenus externes illisible (consigne de secours) :", _erreur)
    import jarvis_config as _config
    CONSIGNE_PRIX += _config.SECURITE_SECOURS

_CARBURANT = re.compile(r"\b(?:gazole|diesel|essence|sp ?9[58]|e ?10|e ?85|gpl|carburant|super)\b")
_GENERIQUES = {"jour", "matin", "soir", "du jour", "aujourd'hui", "aujourd hui", "ce matin", "ce soir", "maintenant", "en ce moment", "monde", "france"}
_ACTU = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:donne[- ]moi |dis[- ]moi |lis[- ]moi )?les (?:actualit[ée]s|derni[èe]res nouvelles|infos)|"
                   r"quoi de neuf|qu'est[- ]ce qu'il y a de neuf|y a[- ]t[- ]il du nouveau|des nouvelles)\s+(?:sur|de|du|des|d'|à propos de|au sujet de|concernant)\s*"
                   r"(?P<sujet>.{3,70}?)\W*$")
_PRIX = re.compile(r"^\W*(?:jarvis\W+)?(?:combien (?:co[ûu]te|coutent|vaut|valent|il faut (?:pour|compter pour)|on paie pour)|"
                   r"(?:quel(?:s)? (?:est|sont) le(?:s)? prix (?:de|du|des|d')|c'est quoi le prix (?:de|du|des|d')|à quel prix (?:on trouve|trouve-t-on)))\s*"
                   r"(?P<objet>.{3,70}?)\W*$")
_COMPARE = re.compile(r"^\W*(?:jarvis\W+)?(?:compare(?:-moi)?|fais(?:-moi)? (?:une |la )?comparaison (?:entre|de)|(?:quelle est |c'est quoi )la diff[ée]rence entre|"
                      r"diff[ée]rence entre)\s+(?P<a>.{2,45}?)\s+(?:et|avec|ou|contre|vs)\s+(?P<b>.{2,45}?)\W*$")


def _nettoyer(t):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"(?s)<[^>]+>", " ", str(t or "")))).strip()


def _objet(t):
    t = re.sub(r"^(?:l'|le |la |les |un |une |des |du |de la |de l')+", "", str(t).strip(), flags=re.I)
    return t.strip(" ?.!,")


def _lire_url(url):
    if lecteur_web:
        return lecteur_web(url)
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "fr,en;q=0.6"})
    with urllib.request.urlopen(req, timeout=DELAI_S) as r:
        return r.read(900_000).decode("utf-8", errors="replace")


def chercher(requete):
    """[{titre, url, extrait, site}] : résultats DuckDuckGo (version sans JavaScript). Lève une exception sans Internet."""
    page = _lire_url("https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": requete, "kl": "fr-fr"}))
    resultats = []
    blocs = re.split(r'(?=<a[^>]+class="result__a")', page)
    for bloc in blocs[1:]:
        m = re.search(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', bloc, re.S)
        if not m:
            continue
        lien = html.unescape(m.group(1))
        q = urllib.parse.parse_qs(urllib.parse.urlparse(lien).query)
        url = q.get("uddg", [lien])[0]
        if url.startswith("//"):
            url = "https:" + url
        if not url.startswith("http"):
            continue
        s = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', bloc, re.S)
        site = urllib.parse.urlparse(url).netloc.lower().replace("www.", "")
        resultats.append({"titre": _nettoyer(m.group(2)), "url": url, "extrait": _nettoyer(s.group(1)) if s else "", "site": site})
    return resultats


_PRIX_RE = re.compile(r"(?<![\d.,])(\d{1,3}(?:[   .]\d{3})+|\d{1,6})(?:[,.](\d{1,2}))?\s?(?:€|euros?|eur)(?!\w)", re.I)


def prix_dans(texte):
    """Les prix en euros trouvés dans un texte."""
    trouves = []
    for m in _PRIX_RE.finditer(str(texte or "")):
        entier = re.sub(r"[   .]", "", m.group(1))
        try:
            v = float(entier + ("." + m.group(2) if m.group(2) else ""))
        except ValueError:
            continue
        if v >= 5:
            trouves.append(v)
    return trouves


def fourchette(resultats):
    """(bas, haut, [sites]) à partir des extraits, en écartant les valeurs aberrantes ; None si trop peu de prix."""
    par_site = [(r["site"], prix_dans(r["titre"] + " " + r["extrait"])) for r in resultats]
    valeurs = [v for _, ps in par_site for v in ps]
    if len(valeurs) < MIN_PRIX:
        return None
    med = statistics.median(valeurs)
    gardes = [v for v in valeurs if med / 2 <= v <= med * 2]
    if len(gardes) < MIN_PRIX:
        return None
    sites = []
    for site, ps in par_site:                     # seulement les sites dont un prix est dans la fourchette
        if any(med / 2 <= v <= med * 2 for v in ps) and site not in sites:
            sites.append(site)
    return min(gardes), max(gardes), sites[:3]


def _euros(v):
    v = round(v / 5) * 5 if v >= 100 else round(v)
    return f"{int(v):,}".replace(",", " ") + " euros"


def _phrase_prix(objet, f):
    bas, haut, sites = f
    cite = " et ".join(sites) if len(sites) < 3 else ", ".join(sites[:-1]) + " et " + sites[-1]
    if haut - bas < max(5, bas * 0.05):
        return f"{objet.capitalize()} : environ {_euros(bas)}, d'après {cite}."
    return f"{objet.capitalize()} : compte entre {_euros(bas)} et {_euros(haut)} selon les sites, d'après {cite}."


def _tableau(titre_a, titre_b, fa, fb, ra, rb):
    def cellule(f):
        return "pas de prix trouvé" if not f else (f"environ {_euros(f[0])}" if f[1] - f[0] < max(5, f[0] * 0.05)
                                                     else f"{_euros(f[0])} à {_euros(f[1])}")

    def source(r):
        return r[0]["site"] if r else "aucune"
    lignes = [("", titre_a, titre_b), ("Prix relevé", cellule(fa), cellule(fb)), ("Premier site", source(ra), source(rb))]
    largeurs = [max(len(l[i]) for l in lignes) for i in range(3)]
    return "\n".join(" | ".join(c.ljust(largeurs[i]) for i, c in enumerate(l)) for l in lignes)


def _garder(titre, texte, sources=None):
    """Garde le tableau dans « Rapports de Jarvis » et l'affiche à l'écran. Renvoie (gardé, affiché)."""
    try:
        if enregistrer_tableau:
            chemin = enregistrer_tableau(titre, texte)
        else:
            import jarvis_dossier_rapports
            chemin = jarvis_dossier_rapports.enregistrer(titre, texte, sources)
    except Exception as erreur:
        print("Recherche web (tableau) :", erreur)
        return False, False
    if not chemin:
        return False, False
    if not isinstance(chemin, str):
        return True, False
    try:
        (afficher_tableau or os.startfile)(chemin)
        return True, True
    except Exception as erreur:
        print("Recherche web (affichage du tableau) :", erreur)
        return True, False


_COMPARATIF = re.compile(r"\b(?:plus|moins|mieux|meilleure?s?|pire|sup[ée]rieure?s?|inf[ée]rieure?s?|alors que|tandis que|"
                         r"contrairement|par rapport|face [àa]|davantage|l[ée]g[èe]re?s?|lourde?s?|rapides?|lente?s?|"
                         r"autonomie|[ée]cran|batterie|puissance|silencieu|qualit[ée])\b")


def _cles(nom):
    """Les mots qui désignent l'objet dans une phrase (« ps5 », « xbox series » -> « xbox »)."""
    mots = [m for m in re.findall(r"[\w-]+", nom.lower()) if len(m) >= 2 and m not in ("la", "le", "les", "de", "du", "des", "un", "une")]
    return mots[:2]


def _parle_de(phrase, cles):
    p = phrase.lower()
    return any(re.search(r"\b" + re.escape(c) + r"\b", p) for c in cles)


def phrases_de_comparaison(a, b, resultats):
    """Les phrases des résultats qui comparent vraiment a et b : [(phrase, site)], les meilleures d'abord."""
    ca, cb = _cles(a), _cles(b)
    trouvees, vues = [], set()
    for r in resultats:
        for phrase in re.split(r"(?<=[.!?])\s+|\s*(?:\.\.\.|…)\s*", r.get("extrait") or ""):
            phrase = phrase.strip(" .…-")
            n = len(phrase.split())
            if n < 6 or n > 35 or "?" in phrase or not _COMPARATIF.search(phrase.lower()):
                continue
            deux = _parle_de(phrase, ca) and _parle_de(phrase, cb)
            un = _parle_de(phrase, ca) or _parle_de(phrase, cb)
            if not un:
                continue
            cle = re.sub(r"\W+", " ", phrase.lower())[:60]
            if cle in vues:
                continue
            vues.add(cle)
            trouvees.append((0 if deux else 1, phrase, r.get("site") or ""))
    trouvees.sort(key=lambda x: x[0])
    sites, gardees = [], []
    for _rang, phrase, site in trouvees:
        if site in sites:                       # une seule phrase par site : des avis variés
            continue
        sites.append(site)
        gardees.append((phrase, site))
    return gardees


def _milieu(f):
    return (f[0] + f[1]) / 2


def difference_de_prix(a, b, fa, fb):
    """Une phrase sur l'écart de prix, ou None si un des deux prix manque."""
    if not fa or not fb:
        return None
    ma, mb = _milieu(fa), _milieu(fb)
    sites = []
    for s in fa[2] + fb[2]:
        if s not in sites:
            sites.append(s)
    cite = " et ".join(sites[:2])
    if abs(ma - mb) < max(10, min(ma, mb) * 0.08):
        return f"les prix sont proches : environ {_euros(ma)} pour {a} et {_euros(mb)} pour {b}, d'après {cite}"
    moins, plus_, ecart = (a, b, mb - ma) if ma < mb else (b, a, ma - mb)
    return f"{moins} coûte en général moins cher que {plus_}, d'environ {_euros(ecart)}, d'après {cite}"


def comparer(a, b):
    """(phrase à dire, gardé, affiché)."""
    ra, rb = chercher("prix " + a), chercher("prix " + b)
    fa, fb = fourchette(ra), fourchette(rb)
    try:
        rc = chercher(f"{a} vs {b} différences")
    except Exception as erreur:
        print("Recherche web (comparaison) :", erreur)
        rc = []
    diffs = []
    dp = difference_de_prix(a.capitalize(), b.capitalize(), fa, fb)
    manque = [n.capitalize() for n, f in ((a, fa), (b, fb)) if not f]
    if not (fa and fb) and not phrases_de_comparaison(a, b, rc):
        via = _par_claude("comparaison", a, b)          # rien de fiable directement : Claude cherche
        if via:
            return via, False, False
    if dp:
        diffs.append(dp[0].upper() + dp[1:])
    for phrase, site in phrases_de_comparaison(a, b, rc)[:MAX_DIFFERENCES - len(diffs)]:
        diffs.append(f"Selon {site} : {phrase}")
    table = _tableau(a.capitalize(), b.capitalize(), fa, fb, ra, rb)
    if diffs:
        table += "\n\nDifférences relevées :\n" + "\n".join(f"- {d}" for d in diffs)
    else:
        table += "\n\nAucune différence fiable trouvée."
    sources = [r["url"] for r in (ra[:2] + rb[:2] + rc[:3]) if r.get("url")]
    garde, affiche = _garder(f"Comparaison {a} et {b}", table, sources)
    if not diffs:
        dire = f"Je n'ai pas trouvé de différence fiable entre {a.capitalize()} et {b.capitalize()}. "
    else:
        dire = "Voici les différences. " + " ".join(f"{i}. {d.rstrip('.')}." for i, d in enumerate(diffs, 1)) + " "
        if len(diffs) == 1 and dp:
            dire += "Je n'ai pas trouvé d'autre différence fiable que le prix. "
    if manque:
        dire += f"Pas de prix trouvé pour {' ni pour '.join(manque)}. "
    if affiche:
        dire += "Je t'affiche le petit tableau à l'écran, il est aussi gardé dans ton dossier Rapports de Jarvis."
    elif garde:
        dire += "J'ai gardé le petit tableau dans ton dossier Rapports de Jarvis."
    return dire.strip(), garde, affiche


_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _quand(date):
    """« aujourd'hui », « hier », « le 28 novembre » ; '' si la date est inconnue."""
    try:
        d = datetime.datetime.fromtimestamp(float(date)).date()
    except (TypeError, ValueError, OSError, OverflowError):
        return ""
    ecart = (datetime.date.today() - d).days
    if ecart == 0:
        return "aujourd'hui"
    if ecart == 1:
        return "hier"
    return f"le {'1er' if d.day == 1 else d.day} {_MOIS[d.month - 1]}"


def _claude_dispo():
    if chercheur_claude:
        return True
    try:
        import jarvis_taches
        import os, shutil
        chemin = jarvis_taches._reglages.get("executable")
        return bool(chemin and (os.path.isfile(str(chemin)) or shutil.which(str(chemin))))      # 2.23 : annoncé seulement s'il est vraiment là
    except Exception:
        return False


def _demander_claude(question):
    if chercheur_claude:
        return chercheur_claude(question, CONSIGNE_PRIX)
    import jarvis_taches
    return jarvis_taches._claude_suivi("prix web : " + question, question, CONSIGNE_PRIX, DELAI_CLAUDE_S)


def _annoncer(texte, erreur=False):
    if annonceur:
        return annonceur(texte, erreur)
    import jarvis_taches
    jarvis_taches._reglages["annoncer"](texte, erreur)


def _json_de(texte):
    m = re.search(r"\{.*\}", str(texte or ""), re.S)
    d = json.loads(m.group(0)) if m else {}
    return d if isinstance(d, dict) else {}


def _faux_resultats(liste):
    """Les prix rendus par Claude, sous la forme des résultats de recherche (pour la même fourchette prudente)."""
    sortie = []
    for p in liste:
        try:
            euros = float(str(p.get("euros")).replace(",", "."))
        except (TypeError, ValueError):
            continue
        url = str(p.get("url") or "")
        if euros < 5 or not url.startswith("http"):
            continue                                   # jamais un prix sans la page d'où il vient
        site = str(p.get("site") or urllib.parse.urlparse(url).netloc).lower().replace("www.", "")
        sortie.append({"titre": "", "url": url, "extrait": f"{euros:.2f} €".replace(".", ","), "site": site})
    return sortie


def phrase_claude(genre, a, b, d):
    """(phrase à dire, tableau ou None) à partir de la réponse de Claude."""
    prix = [p for p in (d.get("prix") or []) if isinstance(p, dict)]
    if genre == "prix":
        f = fourchette(_faux_resultats(prix))
        if not f:
            return f"Même avec la recherche de Claude, je n'ai pas trouvé de prix fiable pour {a}. Je préfère ne pas t'en donner un au hasard.", None
        return "D'après la recherche de Claude. " + _phrase_prix(a, f), None
    ra = _faux_resultats([p for p in prix if str(p.get("objet", "a")).lower() != "b"])
    rb = _faux_resultats([p for p in prix if str(p.get("objet", "")).lower() == "b"])
    fa, fb = fourchette(ra), fourchette(rb)
    diffs = []
    dp = difference_de_prix(a.capitalize(), b.capitalize(), fa, fb)
    if dp:
        diffs.append(dp[0].upper() + dp[1:])
    for x in (d.get("differences") or []):
        if not isinstance(x, dict) or not str(x.get("url") or "").startswith("http") or not x.get("texte"):
            continue                                   # une différence sans sa source n'est pas dite
        site = str(x.get("site") or urllib.parse.urlparse(x["url"]).netloc).lower().replace("www.", "")
        if len(diffs) < MAX_DIFFERENCES:
            diffs.append(f"Selon {site} : {str(x['texte']).strip().rstrip('.')}")
    table = _tableau(a.capitalize(), b.capitalize(), fa, fb, ra, rb)
    table += ("\n\nDifférences relevées (recherche de Claude) :\n" + "\n".join(f"- {x}" for x in diffs)) if diffs else \
        "\n\nAucune différence fiable trouvée."
    manque = [n.capitalize() for n, f in ((a, fa), (b, fb)) if not f]
    if diffs:
        dire = "Voici les différences, d'après la recherche de Claude. " + " ".join(
            f"{i}. {x.rstrip('.')}." for i, x in enumerate(diffs, 1)) + " "
    else:
        dire = f"Même avec la recherche de Claude, je n'ai pas trouvé de différence fiable entre {a.capitalize()} et {b.capitalize()}. "
    if manque:
        dire += f"Pas de prix trouvé pour {' ni pour '.join(manque)}. "
    return dire, table


def _par_claude(genre, a, b=None):
    """Lance la recherche de Claude en tâche de fond. Renvoie la phrase à dire tout de suite, ou None sans Claude."""
    if not _claude_dispo():
        return None
    if not _claude_en_cours.acquire(blocking=False):
        return "Je cherche déjà des prix avec Claude. Je te préviens dès que c'est prêt."

    def travail():
        try:
            if genre == "prix":
                question = f"Prix actuels en France de : {a} (neuf)."
            else:
                question = (f"Compare {a} (objet \"a\") et {b} (objet \"b\") : les prix actuels en France de chacun, "
                            "et 2 ou 3 différences importantes entre les deux, chacune avec la page d'où elle vient.")
            dire, table = phrase_claude(genre, a, b, _json_de(_demander_claude(question)))
            if table:
                garde, affiche = _garder(f"Comparaison {a} et {b}", table)
                dire += ("Je t'affiche le petit tableau à l'écran, il est aussi gardé dans ton dossier Rapports de Jarvis."
                         if affiche else "J'ai gardé le petit tableau dans ton dossier Rapports de Jarvis." if garde else "")
            _annoncer(dire.strip(), False)
        except Exception as erreur:
            print("Recherche web (Claude) :", type(erreur).__name__, erreur)
            _annoncer("Je n'ai pas pu chercher les prix avec Claude"
                      + (" : sa limite d'utilisation est atteinte." if "limite" in str(erreur) else ", il ne m'a pas répondu."), True)
        finally:
            _claude_en_cours.release()
    threading.Thread(target=travail, daemon=True).start()
    return ("Je ne trouve rien de fiable directement : je demande à Claude de chercher les prix sur Internet. "
            "Je te préviens dès que c'est prêt.")


def actualites(sujet):
    if lecteur_actualites:
        arts = lecteur_actualites(sujet)
    else:
        import jarvis_veille
        arts = jarvis_veille.actualites(sujet)
    arts = [a for a in arts if a.get("titre")][:MAX_TITRES]
    if not arts:
        return f"Je ne trouve pas d'actualité récente sur {sujet}."
    morceaux = []
    for a in arts:
        titre = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", a["titre"]).strip()      # le nom du journal est déjà dans « source »
        quand = _quand(a.get("date"))
        morceaux.append(f"{titre}" + (f", {quand}" if quand else "") + (f", selon {a['source']}" if a.get("source") else ""))
    return f"Sur {sujet}, voici les dernières nouvelles : " + " ; ".join(morceaux) + "."


# 08/12/2026 (bilan des conversations) : « les actualités sportives », « quelles sont les actualités locales »,
# « actualités de Niort », « faits divers dans les Deux-Sèvres » n'avaient jamais de réponse utile.
_ACTU_GENRE = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:donne|dis|lis)[- ]moi |quelles sont |c'est quoi )?(?:les |des |l')?"
                         r"(?:actualit[ée]s?|actus?|infos?|informations|nouvelles|news)\s+(?P<genre>sportives?|du sport|foot(?:ball)?|"
                         r"[ée]conomiques?|de l'[ée]conomie|politiques?|internationales?|people|culturelles?|"
                         r"technologiques?|high[- ]tech|locales?|r[ée]gionales?|de (?:ma|la) r[ée]gion|de (?:ma|la) ville|"
                         r"de chez moi|pr[èe]s de chez moi)(?:\s+(?:du jour|d'aujourd'hui|aujourd'hui))?\W*$")
_FAITS_DIVERS = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:donne|dis|lis)[- ]moi |quels sont )?(?:les |des )?faits divers"
                           r"(?:\s+(?:dans|à|a|en|de|du|des|près de)\s+(?:les |la |le |l')?(?P<lieu>.{2,50}?))?\W*$")
_ACTU_SANS_LES = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:lance|ouvre) google (?:et|puis) )?"
                            r"(?:(?:re)?cherche(?:[- ]moi)? |donne[- ]moi |quelles sont )?(?:les |des |l')?(?:derni[èe]res )?"
                            r"(?:actualit[ée]s?|actus?|infos?|news|nouvelles)\s+(?:(?:de|du|des|à|a|sur)\s+|d'\s*)"
                            r"(?P<sujet>.{3,60}?)\W*$")
_SUJETS_GENRE = {"foot": "football", "sport": "sport", "econom": "économie", "polit": "politique", "intern": "international",
                 "people": "people", "cultur": "culture", "techno": "technologie", "high": "technologie"}


def _ma_ville():
    try:
        import jarvis_commandes
        return jarvis_commandes.VILLE_DEFAUT[0]
    except Exception:
        return ""


def _sujet_genre(genre):
    g = genre.replace("é", "e").replace("è", "e")
    if re.search(r"local|region|ville|chez moi", g):
        return _ma_ville()
    for debut, sujet in _SUJETS_GENRE.items():
        if debut in g:
            return sujet
    return ""


def commande(t, enfant=False):
    """La phrase à dire, ou None si ce n'est pas une recherche de ce genre."""
    bas = str(t or "").lower().replace("’", "'").strip()
    sujet_direct = None
    if bas.endswith(" sur google") and bas.startswith(("cherche ", "recherche ")):
        return None  # le navigateur demandé conserve la priorité
    m = _ACTU_GENRE.match(bas)
    if m:
        sujet_direct = _sujet_genre(m.group("genre"))
    else:
        m = _FAITS_DIVERS.match(bas)
        if m:
            lieu = _objet(m.group("lieu") or "") or _ma_ville()
            sujet_direct = ("faits divers " + lieu).strip()
        else:
            m = _ACTU_SANS_LES.match(bas)
            if m and _objet(m.group("sujet")) not in _GENERIQUES:
                sujet_direct = _objet(m.group("sujet"))
    if sujet_direct:
        if enfant:
            return "Les recherches sur Internet ne sont pas disponibles en mode enfant."
        try:
            return actualites(sujet_direct)
        except Exception as erreur:
            print("Actualités :", type(erreur).__name__, erreur)
            return "Je n'ai pas pu chercher les actualités, la connexion ne répond pas."
    for motif, genre in ((_COMPARE, "comparaison"), (_PRIX, "prix"), (_ACTU, "actualites")):
        m = motif.match(bas)
        if not m:
            continue
        if genre == "actualites":
            sujet = _objet(m.group("sujet"))
            if not sujet or sujet in _GENERIQUES:
                return None
        if enfant:
            return "Les recherches sur Internet ne sont pas disponibles en mode enfant."
        try:
            if genre == "actualites":
                return actualites(sujet)
            if genre == "prix":
                objet = _objet(m.group("objet"))
                if _CARBURANT.search(objet):
                    return None   # les stations les moins chères : autre commande
                f = fourchette(chercher("prix " + objet))
                if f:
                    return _phrase_prix(objet, f)
                return _par_claude("prix", objet) or (
                    f"Je n'ai pas trouvé de prix fiable pour {objet}. Je préfère ne pas t'en donner un au hasard.")
            a, b = _objet(m.group("a")), _objet(m.group("b"))
            return comparer(a, b)[0]
        except Exception as erreur:
            print("Recherche web :", erreur)
            return "Je n'ai pas pu chercher sur Internet, la connexion ne répond pas."
    return None
