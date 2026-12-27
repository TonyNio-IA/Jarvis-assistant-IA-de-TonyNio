# -*- coding: utf-8 -*-
"""
JARVIS - résumé de la dernière mise à jour d'un jeu, sans Claude (1.76).

Vu dans les rapports : « résumé de la dernière mise à jour de GTA 6 », « notes de patch de League of Legends »...
partaient vers Claude. Quand Claude n'est pas utilisable (pas installé, pas branché, limite atteinte), Jarvis le fait
lui-même :
  - il retrouve la page officielle : sites des jeux courants (League of Legends, Valorant), sinon la page Steam
    officielle du jeu (recherche Steam, puis annonces officielles) ;
  - il la lit et en tire 3 à 5 points, avec la date et le nom du site ;
  - il propose d'ouvrir la page (réponse « oui ») ;
  - si la page ne peut pas être lue (site qui demande un navigateur, jeu inconnu...), il le dit franchement et
    propose de l'ouvrir ou de chercher sur Google : jamais de résumé inventé.
Rien n'est envoyé : seules des pages publiques sont lues (aucune donnée personnelle, aucun compte).
"""

import datetime
import html
import json
import re
import unicodedata
import urllib.parse
import urllib.request

DELAI = 5
_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Jarvis", "Accept-Language": "fr-FR,fr;q=0.9"}
JOURS_VIEUX = 45                         # au-delà, Jarvis prévient que ce n'est peut-être pas la dernière note
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
        "décembre")


def _simple(s):
    s = unicodedata.normalize("NFD", (s or "").lower().replace("’", "'"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip()


# (motif du nom, nom affiché, page qui liste les notes, site, adresse du site)
_PAGES = [
    (r"league of legends|\blol\b|(?<!rocket )\bleague\b", "League of Legends", "https://www.leagueoflegends.com/fr-fr/news/tags/patch-notes/",
     "https://www.leagueoflegends.com"),
    (r"valorant", "Valorant", "https://playvalorant.com/fr-fr/news/tags/patch-notes/", "https://playvalorant.com"),
]
# jeux dont la page Steam officielle est connue (les autres jeux Steam sont retrouvés par la recherche Steam)
_STEAM = [
    (r"counter[- ]?strike|\bcs ?2\b|\bcs ?go\b|\bcsgo\b", "Counter-Strike 2", 730),
    (r"dota ?2?\b", "Dota 2", 570),
    (r"apex( legends)?", "Apex Legends", 1172470),
    (r"marvel rivals", "Marvel Rivals", 2767030),
    (r"palworld", "Palworld", 1623730),
    (r"team fortress|\btf2\b", "Team Fortress 2", 440),
    (r"pubg|battlegrounds", "PUBG", 578080),
    (r"among us", "Among Us", 945360),
]
# jeux dont la page officielle ne peut pas être lue par Jarvis (demande un navigateur ou refuse les programmes)
_OUVRIR = [
    (r"fortnite", "Fortnite", "https://www.fortnite.com/news?lang=fr"),
    (r"gta ?(?:6|vi)\b|grand theft auto ?(?:6|vi)\b", "GTA 6", "https://www.rockstargames.com/newswire"),
    (r"gta ?(?:5|v|online)\b|grand theft auto ?(?:5|v)\b", "GTA 5", "https://www.rockstargames.com/newswire"),
    (r"minecraft", "Minecraft", "https://www.minecraft.net/fr-fr/updates"),
    (r"call of duty|\bcod\b|warzone", "Call of Duty", "https://www.callofduty.com/fr/blog"),
    (r"\bea ?fc\b|\bfifa\b", "EA Sports FC", "https://www.ea.com/fr-fr/games/ea-sports-fc/news"),
    (r"overwatch", "Overwatch", "https://overwatch.blizzard.com/fr-fr/news/patch-notes/"),
    (r"rocket league", "Rocket League", "https://www.rocketleague.com/fr/news"),
    (r"genshin", "Genshin Impact", "https://genshin.hoyoverse.com/fr/news"),
    (r"roblox", "Roblox", "https://devforum.roblox.com/c/updates/36"),
]

_MAJ = (r"mises? a jour|\bmaj\b|\bpatch(?:s|e?notes?)?\b|notes? de (?:patch|mise a jour|version)|nouveautes?|changelog|"
        r"\bupdates?\b|derniers? changements|derniers? ajouts|quoi de neuf")
_NON_JEU = re.compile(r"^(?:windows|android|ios|iphone|ipad|jarvis|pc|ordinateur|ordi|telephone|tablette|navigateur|chrome|"
                      r"application|appli|pilotes?|logiciel|systeme|mon |ma |mes |claude|meteo|actualites?|infos?|"
                      r"google|firefox|edge|word|excel|office|antivirus|defender|bios|drivers?|box|freebox|tele|tv|television|console|"
                      r"ps5|ps4|playstation|xbox|nintendo|switch|appareils?|telecommande|routeur|wifi|imprimante|apple|samsung|galaxy|"
                      r"firmware|nas|aujourd|ce matin|ce soir|demain|hier|cette semaine|ici|chez|en ce moment|de beau|de bon|monde)\b")
_VERBES = (r"(?:jarvis\W+)?(?:(?:peux|peut|pourrais|pourrait)[- ]tu |(?:veux|voudrais)[- ]tu )?(?:s'il te plait |stp )?"
           r"(?:(?:fais|fait|donne|dis|lis|montre|raconte|explique|resume|resumer|resumes|cherche|trouve|recherche|"
           r"liste|sors)(?:-moi| moi)?\s+)?")


_MOTS_VIDES = frozenset("ouvre ouvrir lance lancer fais fait faire une un la le les l des du de d c est quoi ca ce cet cette moi toi "
                        "lui elle qui que qu donne dis lis montre resume resumer jarvis peux peut tu me te y a il jeu jeux video "
                        "ce nouveau nouvelle".split())

_PAS_UN_JEU = frozenset("oui non tu je il on nous vous peux peut pouvez dois doit faut vas va installer installe "
                        "installes installez installation attends attendre attend lance lancer lancez fais faire telecharge "
                        "telecharger importante important urgente urgent critique obligatoire disponible disponibles "
                        "terminee termine finie fini prete pret encours".split())


def demande(brut):
    """Le nom du jeu si la phrase demande les notes de mise à jour / de patch d'un jeu, sinon None."""
    s = _simple(brut).strip(" .!?,;:\"'")
    if not s or len(s.split()) > 22 or not re.search(_MAJ, s):
        return None
    # le jeu est connu : peu importe la façon de le dire
    for liste in (_PAGES, _STEAM, _OUVRIR):
        for ligne in liste:
            if re.search(ligne[0], s):
                return ligne[1]
    # 1.81 : « relance ta mise à jour », « pourquoi ta mise à jour a échoué » = la mise à jour de Jarvis, pas celle d'un jeu
    if re.search(r"\b(?:ta|ton|tes|votre|vos)\s+(?:(?:derniere|nouvelle)\s+)?(?:mises? a jour|maj|installation)\b", s) or \
            re.search(r"\b(?:relance\w*|reessa\w*|recommenc\w*|retent\w*)\s+(?:la |cette |une )?(?:mises? a jour|maj)\s*$", s) or \
            re.search(r"\b(?:mises? a jour|maj)\s+(?:a |ont |n'a pas |n'ont pas |ne )?(?:echou\w*|rate\w*|plant\w*|bloqu\w*|march\w*|fonction\w*)", s):
        return None
    s = re.sub(r"\b(?:dernier|derniere|derniers|dernieres|nouvelle|nouvelles|nouveau|recente?s?|recents?|officiel(?:le)?s?|"
               r"complete?s?|toute?s?)\b", " ", s)
    s = re.sub(r"\s+(?:s'il te plait|s'il vous plait|stp|svp|merci)\b.*$", "", s)
    s = re.sub(r"[,;.].*$", "", s)
    candidat = None
    for _ in range(3):                                   # « nouveautés de la mise à jour de X » : on lit jusqu'au nom du jeu
        trouve = None
        for motif in (r"(?:(?:mises? a jour|\bmaj\b|\bpatch(?:s|e?notes?)?|notes? de patch|notes? de mise a jour|notes? de version|"
                      r"changelog|\bupdates?)\s+(?:(?:de|du|des|d'|sur|dans|pour|a propos de|concernant)\s*)?"
                      r"|(?:nouveautes?|quoi de neuf)\s+(?:de|du|des|d'|sur|dans|pour|a propos de|concernant)\s*)"
                      r"(?:(?:la|le|l'|les|jeu|du jeu|de la)\s+)*(?P<j>[a-z0-9][a-z0-9' :\-\.&]*)$",
                      r"^(?:(?:le|la|les)\s+|l')?(?:(?:jeu|du jeu)\s+)?(?P<j>[a-z0-9][a-z0-9' :\-\.&]*?)\s+"
                      r"(?:mises? a jour|\bmaj\b|\bpatch(?:s|e?notes?)?|notes? de patch|nouveautes?|changelog|\bupdates?)$"):
            m = re.search(motif, s)
            if m:
                trouve = m.group("j").strip(" -:'")
                break
        if not trouve:
            break
        candidat = trouve
        if re.search(_MAJ, candidat):
            s = candidat
            continue
        break
    if not candidat or re.search(_MAJ, candidat):
        return None
    if set(re.split(r"[\s']+", candidat)) & _PAS_UN_JEU:     # (avant de retirer les verbes : « lance la mise à jour »)
        return None
    candidat = re.sub(r"^(?:" + _VERBES + r")", "", candidat).strip()
    candidat = re.sub(r"^(?:de |du |d'|des |la |le |l'|jeu |du jeu )+", "", candidat).strip()
    if not candidat or len(candidat) > 40 or len(candidat.split()) > 5 or _NON_JEU.match(candidat):
        return None
    if not [w for w in re.split(r"[\s']+", candidat) if w and w not in _MOTS_VIDES]:
        return None                                   # « ouvre la dernière mise à jour », « fais une mise à jour »
    # 30/11 : « mise à jour importante », « oui tu peux installer la mise à jour », « attends une mise à jour »,
    # « je m'installe » : une phrase de conversation ou un adjectif, pas le nom d'un jeu
    if set(re.split(r"[\s']+", candidat)) & _PAS_UN_JEU:
        return None
    return candidat


def google_nu(brut):
    """« fais une recherche google » tout court : Google s'ouvre directement."""
    s = _simple(brut).strip(" .!?,;:\"'")
    s = re.sub(r"^jarvis\W+", "", s)
    s = re.sub(r"\s+(?:s'il te plait|s'il vous plait|stp|svp|merci)$", "", s)
    return bool(re.fullmatch(r"(?:(?:peux|peut)[- ]tu )?(?:fais|fait|faire|lance|lancer|ouvre|ouvrir|va|aller)(?:-moi| moi)? "
                             r"(?:une |la |moi une )?(?:(?:nouvelle )?recherche )?(?:sur |avec |dans |en )?(?:google|internet|le web|le net)"
                             r"|(?:une )?recherche (?:sur )?(?:google|internet)|cherche (?:sur |avec )?(?:google|internet)", s))


# ---------- lecture des pages ----------

def _lire(url):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=DELAI) as r:
        brut = r.read(3_000_000)
        charset = r.headers.get_content_charset() or "utf-8"
    return brut.decode(charset, "replace")


def _texte(fragment):
    t = re.sub(r"(?is)<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def _phrases(texte):
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+", texte) if len(p.strip()) >= 25]


def _court(texte, n=170):
    texte = re.sub(r"\s+", " ", texte).strip()
    if len(texte) <= n:
        return texte
    coupe = texte[:n].rsplit(" ", 1)[0].rstrip(",;:")
    return coupe + "…"


def _ponctuer(p):
    p = (p or "").strip()
    return p if not p or p[-1] in ".!?…" else p + "."


def _date_fr(d):
    if not d:
        return ""
    return f"{d.day} {MOIS[d.month - 1]}"


def _date_iso(texte):
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", texte or "")
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


_TITRES_INUTILES = {"articles liés", "articles lies", "partager", "sommaire", "pc uniquement", "console uniquement",
                    "notes de patch", "mises à jour du jeu", "related articles", "share", "menu"}


def _points_article(page):
    """Titre, date et 3 à 5 points d'une page d'article : résumé de l'éditeur, premières phrases, grandes parties."""
    propre = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", page)
    m = re.search(r"(?is)<h1[^>]*>(.*?)</h1>", propre)
    titre = _texte(m.group(1)) if m else ""
    if not titre:
        m = re.search(r'(?is)<meta[^>]+property="og:title"[^>]+content="([^"]*)"', propre)
        titre = html.unescape(m.group(1)).strip() if m else ""
    m = re.search(r'(?is)<meta[^>]+(?:property="og:description"|name="description")[^>]+content="([^"]*)"', propre)
    resume = html.unescape(m.group(1)).strip() if m else ""
    date = _date_iso(page)
    points = []

    def ajouter(p):
        p = _court(p)
        bas = p.lower()
        if len(p) < 20 or re.search(r"20\d\d-\d\d-\d\d", p):
            return
        if titre and (titre.lower()[:30] in bas or bas in titre.lower()):
            return
        if not any(bas[:40] == q[:40].lower() or bas[:40] in q.lower() for q in points):
            points.append(p)

    for p in _phrases(resume)[:2] or ([resume] if len(resume) >= 20 else []):
        ajouter(p)
    for p in re.findall(r"(?is)<p[^>]*>(.*?)</p>", propre):
        t = _texte(p)
        if 70 <= len(t) <= 900:
            for ph in _phrases(t)[:2]:
                if len(points) < 3:
                    ajouter(ph)
            if len(points) >= 3:
                break
    titres = []
    for h in re.findall(r"(?is)<h[2-4][^>]*>(.*?)</h[2-4]>", propre):
        if "<a" in h.lower():
            continue
        t = _texte(h)
        if (4 <= len(t) <= 60 and t.lower() not in _TITRES_INUTILES and not t.lower().startswith("temps forts")
                and " - " not in t and ":" not in t and t.lower() not in [x.lower() for x in titres]):
            titres.append(t if not t.isupper() else t.capitalize())
    if titres:
        points.append("Au programme : " + ", ".join(titres[:4]) + ".")
    return titre, date, points[:5]


def _nettoyer_steam(contenu):
    c = contenu or ""
    c = re.sub(r"(?is)\[img[^\]]*\].*?\[/img\]|\[previewyoutube[^\]]*\].*?\[/previewyoutube\]|\{STEAM_CLAN_IMAGE\}\S*", " ", c)
    c = c.replace("[*]", "\n• ")
    c = re.sub(r"(?i)\[/(?:h[1-6]|p|list|olist|\*|quote|table|tr)\]|\[/?(?:list|olist|hr)\]", "\n", c)
    c = re.sub(r"\[/?[a-zA-Z0-9*]+(?:[ =][^\]]*)?\]", " ", c)          # les autres balises : [b], [url=...], [h2]...
    c = re.sub(r"\[ [^\]]{1,40} \]", " ", c)                          # « [ MAPS ] »
    c = re.sub(r"https?://\S+", " ", c)
    c = c.replace("\\n", "\n").replace("\\", " ")
    c = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f\u200d]", "", c)        # emojis : inutiles à l'oral
    return html.unescape(c)


def _chercher_steam(nom):
    s = _simple(nom)
    url = "https://store.steampowered.com/api/storesearch/?term=" + urllib.parse.quote(nom) + "&l=french&cc=fr"
    items = json.loads(_lire(url)).get("items") or []
    mots = [m for m in re.split(r"\W+", s) if m]
    for it in items:
        n = _simple(it.get("name", ""))
        if mots and all(m in n for m in mots):
            return it.get("name", nom), int(it["id"])
    return None


def _annonce_steam(appid):
    j = json.loads(_lire("https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=%d&count=20&maxlength=0&format=json" % appid))
    items = [i for i in (j.get("appnews", {}).get("newsitems") or []) if i.get("feedname") == "steam_community_announcements"]
    if not items:
        return None
    mise = [i for i in items if re.search(r"(?i)update|patch|notes|mise a jour|mise à jour|hotfix|version|v?\d+\.\d+", i.get("title", ""))]
    choisi = (mise or items)[0]
    contenu = _nettoyer_steam(choisi.get("contents", ""))
    lignes = [re.sub(r"\s+", " ", l).strip() for l in contenu.split("\n")]
    puces = [l.lstrip("• ").strip() for l in lignes if l.startswith("•") and len(l) > 12]
    if puces:
        points = [_court(p) for p in puces[:4]]
    else:
        points = [_court(p) for p in _phrases(" ".join(l for l in lignes if l))[:3]]
    date = datetime.date.fromtimestamp(int(choisi.get("date", 0))) if choisi.get("date") else None
    return choisi.get("title", "").strip(), date, points, choisi.get("url", ""), bool(mise)


def _en_anglais(*textes):
    t = " " + _simple(" ".join(textes)) + " "
    fr = len(re.findall(r" (?:le|la|les|des|du|de|et|un|une|pour|dans|avec|sur) ", t))
    en = len(re.findall(r" (?:the|and|of|to|with|for|in|is|are|we|you|this) ", t))
    return en > fr + 1


def _ancien(date):
    return bool(date) and (datetime.date.today() - date).days > JOURS_VIEUX


def _resultat(nom, source, titre, date, points, adresse, vous, anglais=False, annonce=False):
    """(texte lu à voix haute, adresse de la page à ouvrir après « oui »)."""
    morceaux = []
    quand = f", du {_date_fr(date)}" if date else ""
    morceaux.append(f"Voici ce que dit {source} : {_ponctuer((titre + quand) if titre else quand.lstrip(', '))}" if (titre or quand) else f"Voici ce que dit {source}.")
    for i, p in enumerate(points[:5], 1):
        morceaux.append(f"{i}. {_ponctuer(p)}")
    if anglais:
        morceaux.append("La page est en anglais, je te la résume telle quelle." if not vous else
                        "La page est en anglais, je vous la résume telle quelle.")
    if annonce:
        morceaux.append("Je n'ai pas trouvé de notes de patch : c'est la dernière annonce officielle." if not vous else
                        "Je n'ai pas trouvé de notes de patch : c'est la dernière annonce officielle.")
    if _ancien(date):
        jours = (datetime.date.today() - date).days
        morceaux.append(f"Attention, cette page date d'il y a {jours} jours : ce n'est peut-être pas la toute dernière.")
    morceaux.append("Veux-tu que j'ouvre la page ? Dis oui." if not vous else "Voulez-vous que j'ouvre la page ? Dites oui.")
    return " ".join(morceaux), adresse


def _illisible(nom, adresse, vous):
    return ((f"Je n'arrive pas à lire la page officielle de {nom}, je vous l'ouvre ? Dites oui." if vous else
             f"Je n'arrive pas à lire la page officielle de {nom}, je te l'ouvre ? Dis oui."), adresse)


def resumer(nom, vous=False):
    """(texte à dire, adresse à ouvrir après « oui ») pour le jeu demandé. Jamais de résumé inventé."""
    s = _simple(nom)
    nom = nom if re.search(r"[A-Z]", nom) else nom.title()
    google = "https://www.google.com/search?q=" + urllib.parse.quote(nom + " notes de mise à jour")
    for motif, titre_jeu, liste, base in _PAGES:                      # sites officiels lus directement
        if re.search(motif, s):
            try:
                page = _lire(liste)
                liens = []
                for l in re.findall(r'href="(/fr-fr/news/[^"#?]+)"', page):
                    if "/tags/" not in l and l not in liens:
                        liens.append(l)
                liens = [l for l in liens if re.search(r"patch|notes", l)] or liens
                if not liens:
                    return _illisible(titre_jeu, liste, vous)
                adresse = base + liens[0]
                titre, date, points = _points_article(_lire(adresse))
                if not points:
                    return _illisible(titre_jeu, adresse, vous)
                return _resultat(titre_jeu, f"le site officiel de {titre_jeu}", titre, date, points, adresse, vous)
            except Exception as erreur:
                print("Notes de mise à jour :", type(erreur).__name__, erreur)
                return _illisible(titre_jeu, liste, vous)
    for motif, titre_jeu, adresse in _OUVRIR:                          # page que Jarvis ne peut pas lire : honnête
        if re.search(motif, s):
            return _illisible(titre_jeu, adresse, vous)
    try:                                                                  # tout autre jeu : sa page Steam officielle
        trouve = next(((n, a) for motif, n, a in _STEAM if re.search(motif, s)), None) or _chercher_steam(nom)
        if not trouve:
            raise LookupError("jeu introuvable sur Steam")
        titre_jeu, appid = trouve
        annonce = _annonce_steam(appid)
        if not annonce or not annonce[2]:
            raise LookupError("aucune annonce lisible")
        titre, date, points, adresse, est_patch = annonce
        return _resultat(titre_jeu, f"la page Steam officielle de {titre_jeu}", titre, date, points,
                         adresse or f"https://store.steampowered.com/news/app/{appid}", vous,
                         anglais=_en_anglais(titre, *points), annonce=not est_patch)
    except Exception as erreur:
        print("Notes de mise à jour (Steam) :", type(erreur).__name__, erreur)
    return ((f"Je ne trouve pas la page officielle de {nom}. Voulez-vous que je cherche ses notes de mise à jour sur Google ? Dites oui."
             if vous else
             f"Je ne trouve pas la page officielle de {nom}. Veux-tu que je cherche ses notes de mise à jour sur Google ? Dis oui."),
            google)


def repondre(brut, demander_confirmation, ouvrir, vous=False):
    """Appelée seulement quand Claude n'est pas utilisable. Texte à dire, ou None si la phrase n'est pas concernée."""
    import jarvis_panne
    if google_nu(brut):
        if jarvis_panne.hors_ligne():
            return jarvis_panne.indisponible(vous)
        ouvrir("https://www.google.com/")
        return "J'ouvre Google."
    jeu = demande(brut)
    if not jeu:
        return None
    if jarvis_panne.hors_ligne():
        return jarvis_panne.indisponible(vous)
    texte, adresse = resumer(jeu, vous)

    def lancer():
        if jarvis_panne.hors_ligne():
            return jarvis_panne.indisponible(vous)
        ouvrir(adresse)
        return "J'ouvre la page."

    demander_confirmation(lancer)             # le jeu et l'adresse restent en mémoire pour le « oui » qui suit
    return texte
