# -*- coding: utf-8 -*-
"""
JARVIS - la recherche approfondie à citations vérifiées (1.85, décidé avec Tonynio le 01/12/2026).

« Fais une recherche approfondie sur les voitures électriques d'occasion » : Claude cherche sur Internet (dix minutes au plus)
et rend des affirmations, chacune avec l'adresse de la page et une citation copiée de cette page. Si Claude est à court de
quota, c'est Gemini (s'il est branché) qui prend la suite.
Puis JARVIS VÉRIFIE LUI-MÊME, sur le PC : il ouvre chaque page et cherche la citation, mot pour mot. Seules les affirmations
dont la citation existe vraiment sont dites à voix haute. Trois états, partout :
  - fait          : la page a été lue et la citation s'y trouve ;
  - non vérifié   : la page a été lue mais la citation n'y est pas (ou n'a pas de rapport avec l'affirmation) ;
  - échec         : la page n'a pas pu être lue (adresse refusée, page absente, Internet coupé).
Le rapport complet (vérifié, non vérifié, échec) est gardé dans « Rapports de Jarvis », dans tes Documents.
Jamais d'adresse locale ou privée ouverte. Jamais en mode enfant ni invité.
"""
import html
import ipaddress
import json
import re
import socket
import unicodedata
import urllib.parse
import urllib.request

DELAI_MAX_S = 600                # dix minutes pour tout le travail de recherche
DELAI_PAGE_S = 10
TAILLE_PAGE_MAX = 1_500_000
MAX_POINTS = 12
MOTS_CITATION_MINI = 5
MAX_DITS = 4                     # affirmations vérifiées dites à voix haute
AGENT = "Mozilla/5.0 (Jarvis verification des citations)"
lecteur_page = None              # essais : fonction(url) -> texte de la page (ou lève une exception)

CONSIGNE_JSON = (
    "Tu fais une recherche approfondie pour un utilisateur francophone : cherche sur Internet, LIS réellement les pages, puis "
    "réponds UNIQUEMENT par un objet JSON valide (aucun texte autour, pas de markdown, pas de balises) de la forme : "
    '{"resume": "deux à quatre phrases en français", "points": [{"affirmation": "une phrase en français", '
    '"url": "l\'adresse exacte de la page lue", "citation": "un extrait EXACT copié mot pour mot de cette page, huit à vingt-cinq '
    'mots"}]}. Donne cinq à dix points, chacun venant d\'une page différente si possible. La citation doit figurer TELLE QUELLE '
    "dans la page, dans sa langue d'origine : l'utilisateur la vérifiera automatiquement et jettera tout point dont la citation "
    "est introuvable. N'invente AUCUNE adresse, AUCUNE citation : si tu n'as pas trouvé, donne moins de points. "
    "Pas d'adresse locale, pas de page privée.")


# ---------- vérifier une citation ----------

def normaliser(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'").replace("‘", "'").replace("«", " ").replace("»", " "))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^0-9a-z]+", " ", t).strip()


def url_permise(url):
    """Seulement des pages publiques : http(s), pas d'adresse locale ni privée."""
    try:
        p = urllib.parse.urlparse(str(url).strip())
    except ValueError:
        return False
    if p.scheme not in ("http", "https") or not p.hostname:
        return False
    h = p.hostname.lower()
    if h in ("localhost",) or h.endswith((".local", ".localhost", ".internal", ".lan", ".home", ".corp")) or "." not in h and ":" not in h:
        return False
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_global
    except ValueError:
        pass
    try:                                         # un nom public qui pointe vers une adresse privée est refusé aussi
        for info in socket.getaddrinfo(h, None):
            if not ipaddress.ip_address(info[4][0]).is_global:
                return False
    except (OSError, ValueError):
        pass                                     # DNS muet : la lecture échouera d'elle-même (état « échec »)
    return True


def texte_html(octets, charset=None):
    for cs in (charset, "utf-8", "cp1252"):
        if not cs:
            continue
        try:
            t = octets.decode(cs)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    else:
        t = octets.decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1>", " ", t)
    t = re.sub(r"(?s)<!--.*?-->", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def lire_page(url):
    """Le texte de la page. Lève une exception si elle est refusée ou illisible."""
    if lecteur_page:
        return lecteur_page(url)
    if not url_permise(url):
        raise ValueError("adresse refusée")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "fr,en;q=0.7"})
    with urllib.request.urlopen(req, timeout=DELAI_PAGE_S) as r:
        genre = (r.headers.get("Content-Type") or "").lower()
        if genre and not any(x in genre for x in ("html", "text/plain", "xml")):
            raise ValueError("type de page non lu : " + genre.split(";")[0])
        octets = r.read(TAILLE_PAGE_MAX)
        charset = r.headers.get_content_charset()
    return texte_html(octets, charset)


_MOTS_VIDES = {"dans", "pour", "avec", "sont", "elle", "elles", "cette", "ainsi", "plus", "moins", "tout", "tous", "mais", "comme",
               "entre", "leur", "leurs", "chez", "sans", "sous", "vers", "etre", "avoir", "fait", "faire", "selon", "alors"}


def _significatifs(t):
    return {m for m in normaliser(t).split() if len(m) > 4 and m not in _MOTS_VIDES}


def verifier_point(p, cache=None):
    """("fait" | "non vérifié" | "échec", raison)."""
    url, citation, affirmation = str(p.get("url") or "").strip(), str(p.get("citation") or "").strip(), str(p.get("affirmation") or "").strip()
    if not url or not citation or not affirmation:
        return "non vérifié", "il manque l'adresse, la citation ou l'affirmation"
    cache = {} if cache is None else cache
    if url not in cache:
        try:
            cache[url] = normaliser(lire_page(url))
        except Exception as erreur:
            cache[url] = erreur
    page = cache[url]
    if isinstance(page, Exception):
        return "échec", "page illisible (" + (str(page)[:60] or type(page).__name__) + ")"
    cit = normaliser(citation)
    if len(cit.split()) < MOTS_CITATION_MINI:
        return "non vérifié", "citation trop courte pour prouver quoi que ce soit"
    if cit not in page:
        return "non vérifié", "la citation n'est pas dans la page"
    if _significatifs(affirmation) and not (_significatifs(affirmation) & _significatifs(citation)):
        return "non vérifié", "la citation existe mais ne parle pas de l'affirmation"
    return "fait", "citation retrouvée dans la page"


# ---------- lire ce que rend l'assistant ----------

def analyser_sortie(texte):
    """{"resume", "points": [...]} ou None si la réponse n'est pas du JSON utilisable."""
    t = str(texte or "")
    t = re.sub(r"```(?:json)?", "", t)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        d = json.loads(t[i:j + 1])
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("points"), list):
        return None
    points = [p for p in d["points"] if isinstance(p, dict)][:MAX_POINTS]
    return {"resume": str(d.get("resume") or "").strip(), "points": points} if points else None


# ---------- le rapport ----------

def construire(question, donnees, par):
    """Vérifie tous les points. Renvoie un dict : voix, rapport, sources, erreur, faits, total."""
    cache, lignes = {}, []
    classes = {"fait": [], "non vérifié": [], "échec": []}
    for p in donnees["points"]:
        etat, raison = verifier_point(p, cache)
        classes[etat].append((p, raison))
    faits, total = len(classes["fait"]), len(donnees["points"])
    rapport = [f"Question : {question}", f"Recherche faite par : {par}",
               f"Résultat : {faits} point{'s' if faits > 1 else ''} vérifié{'s' if faits > 1 else ''} sur {total}.", ""]
    if classes["fait"]:
        rapport.append("POINTS VÉRIFIÉS (la citation a été retrouvée dans la page, mot pour mot) :")
        for p, _ in classes["fait"]:
            rapport += [f"- {p['affirmation'].strip()}", f"    Source : {p['url'].strip()}", f"    Citation : « {p['citation'].strip()} »"]
        rapport.append("")
    for titre, cle in (("NON VÉRIFIÉS (à ne pas croire sans contrôle)", "non vérifié"), ("ÉCHECS (page impossible à lire)", "échec")):
        if classes[cle]:
            rapport.append(titre + " :")
            for p, raison in classes[cle]:
                rapport += [f"- {str(p.get('affirmation') or '(sans affirmation)').strip()}", f"    Source : {str(p.get('url') or '').strip()}",
                            f"    Raison : {raison}"]
            rapport.append("")
    if donnees.get("resume"):
        rapport += ["RÉSUMÉ DE L'ASSISTANT (NON VÉRIFIÉ, jamais dit à voix haute) :", donnees["resume"], ""]
    rapport.append("Ce que « vérifié » veut dire : la citation figure bien dans la page. Juge toi-même si elle prouve l'affirmation.")
    sources = list(dict.fromkeys(p["url"].strip() for p, _ in classes["fait"]))
    if faits:
        dits = " ; ".join(p["affirmation"].strip().rstrip(".") for p, _ in classes["fait"][:MAX_DITS]) + "."
        voix = (f"Recherche approfondie faite, {par}. J'ai vérifié {faits} point{'s' if faits > 1 else ''} sur {total} dans les pages elles-mêmes. "
                f"Voici ce qui est confirmé : {dits}")
        reste = total - faits
        if faits > MAX_DITS:
            voix += f" Il y a {faits - MAX_DITS} autre{'s' if faits - MAX_DITS > 1 else ''} point{'s' if faits - MAX_DITS > 1 else ''} vérifié{'s' if faits - MAX_DITS > 1 else ''} dans le rapport."
        if reste:
            voix += f" {reste} point{'s' if reste > 1 else ''} non vérifié{'s' if reste > 1 else ''} ou illisible{'s' if reste > 1 else ''} : je ne les dis pas, ils sont à part dans le rapport."
    else:
        voix = (f"Recherche approfondie faite, {par}, mais je n'ai pu vérifier aucun des {total} points : aucune citation n'a été retrouvée "
                f"dans les pages. Je ne te dis donc rien de non confirmé. Le détail est dans le rapport.")
    return {"voix": voix, "rapport": "\n".join(rapport), "sources": sources, "erreur": faits == 0, "faits": faits, "total": total, "par": par}


def faire(question, executeurs):
    """executeurs : [(nom, fonction(question) -> texte brut)] dans l'ordre de préférence (Claude, puis Gemini).
    Renvoie le dict de construire(), ou un dict d'échec (erreur=True, rapport=None)."""
    raisons = []
    for nom, executer in executeurs:
        try:
            brut = executer(question)
        except Exception as erreur:
            raisons.append(f"{nom} : {str(erreur)[:100] or type(erreur).__name__}")
            continue
        donnees = analyser_sortie(brut)
        if not donnees:
            raisons.append(f"{nom} : réponse inutilisable (pas de points avec sources)")
            continue
        return construire(question, donnees, nom)
    detail = " ; ".join(raisons) or "aucun assistant disponible"
    return {"voix": "Je n'ai pas pu faire la recherche approfondie : " + detail + ".", "rapport": None, "sources": [], "erreur": True,
            "faits": 0, "total": 0, "par": ""}


def executer_gemini(question):
    """Le texte brut d'un autre assistant branché (Gemini d'abord), jamais en mode enfant ou invité ni sans l'accord donné."""
    import jarvis_assistants as A
    if not A.utilisable_maintenant():
        raise RuntimeError("aucun autre assistant n'est prêt")
    comptes = sorted(A._utilisables(A.charger()), key=lambda c: 0 if c.get("fournisseur") == "gemini" else 1)
    derniere = None
    for c in comptes[:2]:
        corps = {"model": c["modele"], "max_tokens": 3000,
                 "messages": [{"role": "system", "content": CONSIGNE_JSON}, {"role": "user", "content": question}]}
        try:
            r = A._requete(c, "/chat/completions", corps, delai=180)
            sortie = (r["choices"][0]["message"].get("content") or "").strip()
            if sortie:
                return sortie
        except Exception as erreur:
            derniere = erreur
    raise RuntimeError(str(derniere) if derniere else "réponse vide")
