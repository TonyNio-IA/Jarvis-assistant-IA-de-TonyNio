# -*- coding: utf-8 -*-
"""JARVIS 2.23 - trouver le BON article, et la phrase qui répond (problèmes n° 238, 351, 352, 355).

  - page(sujet) : le titre exact d'abord (« les abeilles » -> Abeille), la recherche ensuite, et tous les mots du sujet dans le titre ;
  - mesure(sujet, « taille » ou « poids ») : la phrase de l'article qui donne ce chiffre, sinon None (jamais un autre animal) ;
  - auteur(sujet, verbe) : l'inventeur, le peintre ou l'écrivain, pris dans la case prévue de Wikidata.
Lecture seule de Wikipédia et Wikidata, seulement quand la personne pose une question de savoir."""
import json
import re
import urllib.parse
import urllib.request

DELAI = 5
WIKIDATA = "https://www.wikidata.org/w/api.php"
_CASES = (("invent", ("P61",), "inventé par"), ("découv", ("P61",), "découvert par"), ("decouv", ("P61",), "découvert par"), ("peint", ("P170",), "peint par"), ("réalis", ("P57", "P170"), "réalisé par"), ("realis", ("P57", "P170"), "réalisé par"),
          ("écri", ("P50",), "écrit par"), ("ecri", ("P50",), "écrit par"), ("compos", ("P86",), "composé par"), ("fond", ("P112",), "fondé par"), ("cré", ("P112", "P170", "P61", "P50"), "créé par"), ("cree", ("P112", "P170", "P61", "P50"), "créé par"),
          ("con", ("P287", "P84", "P61"), "conçu par"))
_TAILLE = re.compile(r"(?:mesur\w+|taille|hauteur|longueur|haut\w* de|long\w* de|altitude|culmin\w+|garrot)[^.]{0,90}?\d[\d\s\u202f\u00a0,.]*\s*(?:m\b|mètres|cm\b|centimètres|km\b|kilomètres)", re.I)
_POIDS = re.compile(r"(?:pès\w+|pes\w+|poids|masse)[^.]{0,90}?\d[\d\s\u202f\u00a0,.]*\s*(?:kg\b|kilogrammes|kilos|tonnes?|g\b|grammes|t\b)", re.I)


def _lire(base, **p):
    import jarvis_wikipedia as W
    r = urllib.request.Request(base + "?" + urllib.parse.urlencode({**p, "format": "json"}), headers={"User-Agent": W.AGENT})
    with urllib.request.urlopen(r, timeout=DELAI) as f:
        return json.load(f)


def _bonne(p):
    return "missing" not in p and "disambiguation" not in (p.get("pageprops") or {}) and len(p.get("extract") or "") >= 40


def formes(s):
    """Les titres possibles : sans article, au singulier, avec les majuscules d'un nom propre."""
    nu = re.sub(r"^(?:l'|le |la |les |un |une |des |du |d')", "", s.strip(), flags=re.I).strip()
    singulier = " ".join(re.sub(r"(?<=\w{3})s$", "", m) for m in nu.split())
    vus = []
    for x in (nu, " ".join(m[:1].upper() + m[1:] for m in nu.split()), singulier):
        x = x[:1].upper() + x[1:]
        if x and x not in vus:
            vus.append(x)
    return nu, vus


def page(s, phrases=4):
    """La page {title, extract} qui porte vraiment sur le sujet, ou None."""
    import jarvis_wikipedia as W
    nu, titres = formes(s)
    if not nu:
        return None
    commun = dict(action="query", prop="extracts|pageprops", exintro="1", explaintext="1", exsentences=str(phrases), exlimit="max", redirects="1", ppprop="disambiguation")
    d = _lire(W.ADRESSE, titles="|".join(titres), **commun).get("query") or {}
    pages = {p.get("title"): p for p in (d.get("pages") or {}).values()}
    suite = {x.get("from"): x.get("to") for x in (d.get("normalized") or []) + (d.get("redirects") or [])}
    for t in titres:
        for _ in range(3):
            t = suite.get(t, t)
        if t in pages and _bonne(pages[t]):
            return pages[t]
    d = _lire(W.ADRESSE, generator="search", gsrsearch=nu, gsrlimit="5", gsrnamespace="0", **commun).get("query") or {}
    choix = [p for p in sorted((d.get("pages") or {}).values(), key=lambda p: p.get("index", 0)) if _bonne(p) and W.du_sujet(str(p.get("title")), nu)]
    return min(choix, key=lambda p: (len(str(p.get("title")).split()), p.get("index", 0))) if choix else None


def _phrases(texte):
    import jarvis_wikipedia as W
    t = W.sans_parentheses(re.sub(r"\[[^\]]{0,40}\]", "", texte or ""))
    return [p.strip() for l in t.split("\n") if not l.startswith("=") for p in re.split(r"(?<=[.!?])\s+(?=[A-ZÉÈÀÂÎÔ])", l) if 25 < len(p.strip()) < 420]


def mesure(s, sorte):
    """(titre, phrase) avec la taille ou le poids demandé, lue dans l'article du sujet ; None si l'article ne le dit pas."""
    import jarvis_wikipedia as W
    p = page(s)
    if not p:
        return None
    motif = _POIDS if sorte == "poids" else _TAILLE
    d = _lire(W.ADRESSE, action="query", titles=p["title"], prop="extracts", explaintext="1", redirects="1")
    texte = next(iter((d.get("query") or {}).get("pages", {}).values()), {}).get("extract", "")
    for ph in _phrases(texte):
        if motif.search(ph):
            return p["title"], ph
    return None


def auteur(s, verbe):
    """(titre, « La Joconde : peint par Léonard de Vinci. ») d'après Wikidata, ou None si la case est vide."""
    cases = next(((p, dit) for debut, p, dit in _CASES if verbe.startswith(debut)), None)
    if not cases:
        return None
    p = page(s)
    if not p:
        return None
    d = _lire(WIKIDATA, action="wbgetentities", sites="frwiki", titles=p["title"], normalize="1", props="claims")
    fiche = next(iter(d.get("entities", {}).values()), {})
    ids = []
    for case in cases[0]:
        c = [x for x in fiche.get("claims", {}).get(case, []) if x.get("rank") != "deprecated"]
        c = [x for x in c if x.get("rank") == "preferred"] or c
        ids = [x["mainsnak"]["datavalue"]["value"]["id"] for x in c if x.get("mainsnak", {}).get("datavalue")]
        if ids:
            break
    if not ids:
        return None
    n = _lire(WIKIDATA, action="wbgetentities", ids="|".join(ids[:4]), props="labels", languages="fr|mul|en").get("entities", {})
    noms = [next((l[k]["value"] for k in ("fr", "mul", "en") if k in l), "") for l in (n.get(i, {}).get("labels", {}) for i in ids[:4])]
    noms = [x for x in noms if x]
    if not noms:
        return None
    return p["title"], f"{p['title']} : {cases[1]} {' et '.join([', '.join(noms[:-1]), noms[-1]] if len(noms) > 1 else noms)}."
