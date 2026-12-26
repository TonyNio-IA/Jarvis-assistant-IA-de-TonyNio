# -*- coding: utf-8 -*-
"""JARVIS 2.23 - petits calculs, jeux et informations que Jarvis sait donner seul (problèmes n° 169, 206, 208, 238, 242, 243,
261, 302, 303, 318, 336, 366). Rien ne sort du PC ; rien n'est ouvert, sauf les cartes routières demandées."""
import ast
import datetime
import math
import operator
import random
import re
import threading
import time
import unicodedata

_verrou = threading.Lock()
_calcul = {"valeur": None, "quand": 0.0, "profil": None}
_jeu = {"nom": None, "quand": 0.0, "profil": None}
DUREE_SUITE = 120
DUREE_JEU = 300

_NB = {w: i for i, w in enumerate("zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split())}
_NB.update(une=1, vingt=20, trente=30, quarante=40, cinquante=50, soixante=60, cent=100)


def plat(t):
    t = str(t or "").lower().replace("’", "'").replace("œ", "oe").replace("€", " euros ").replace("%", " pour cent ")
    t = "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))
    t = re.sub(r"\s+", " ", t).strip(" .!?;:,")
    t = re.sub(r"^(?:(?:dis|hey|ok) )?jarvis[ ,]+", "", t)
    return re.sub(r"[ ,]+(?:s'il te plait|s'il vous plait|stp|svp|jarvis)$", "", t)


def _n(x):
    x = x.strip().replace(" ", "")
    return float(x.replace(",", ".")) if re.fullmatch(r"\d+(?:[.,]\d+)?", x) else float(_NB[x]) if x in _NB else None


def nombre(v):
    v = round(float(v), 2)
    if v == int(v):
        return f"{int(v):,}".replace(",", " ") if abs(v) >= 10000 else str(int(v))
    return f"{v:.2f}".rstrip("0").replace(".", ",")


def euros(v):
    v = round(float(v) + 1e-9, 2)
    entier, cents = int(v), int(round((v - int(v)) * 100))
    return f"{entier} euro{'s' if v >= 2 else ''}" + (f" {cents:02d}" if cents else "")


# ---------- Calculs ----------

_OP = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg}
_N = r"(\d+(?:[.,]\d+)?|" + "|".join(sorted(_NB, key=len, reverse=True)) + r")"
_TETE = r"^(?:combien (?:fait|font|vaut|ca fait) |calcule[rz]? |quel(?:le)? est |c'est (?:quoi|combien) |donne[- ]moi |dis[- ]moi )?"


def _evaluer(texte):
    def f(n):
        if isinstance(n, ast.Expression):
            return f(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OP:
            return _OP[type(n.op)](f(n.left), f(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OP:
            return _OP[type(n.op)](f(n.operand))
        raise ValueError
    return f(ast.parse(texte, mode="eval"))


def _forme(s):
    m = re.search(_TETE + r"(?:la |le |l')?(perimetre|diagonale|surface|aire|volume) d'une? (carre|rectangle|cercle|cube|sphere|boule)(?: de)?(?: cote| rayon| diametre)?(?: de)? (.+)$", s)
    if not m:
        return None
    quoi, forme, reste = m.groups()
    n = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", reste)] or [v for v in (_n(x) for x in reste.split()) if v is not None]
    if not n:
        return None
    quoi = "surface" if quoi == "aire" else quoi
    a = n[0] / (2 if "diametre" in s and forme in ("cercle", "sphere", "boule") else 1)
    pi = math.pi
    v = {("perimetre", "carre"): 4 * a, ("surface", "carre"): a * a, ("diagonale", "carre"): a * math.sqrt(2), ("perimetre", "cercle"): 2 * pi * a, ("surface", "cercle"): pi * a * a,
         ("volume", "cube"): a ** 3, ("surface", "cube"): 6 * a * a, ("volume", "sphere"): 4 / 3 * pi * a ** 3, ("volume", "boule"): 4 / 3 * pi * a ** 3}.get((quoi, forme))
    if forme == "rectangle" and len(n) > 1:
        v = {"perimetre": 2 * (n[0] + n[1]), "surface": n[0] * n[1], "diagonale": math.hypot(n[0], n[1])}.get(quoi)
    return v


def calcul(s):
    """(valeur, phrase) ou None."""
    v = _forme(s)
    if v is not None:
        return v, f"Ça fait {nombre(v)}."
    m = re.fullmatch(r"(?:combien (?:font|fait|ca fait)|calcule|ca fait combien) ?([\d\s+\-*/x×÷(),.]+)", s)
    if m and "(" in m[1] and m[1].count("(") == m[1].count(")") and len(m[1]) < 120:
        try:
            v = _evaluer(re.sub(r"(\d|\))\s*(?=\()", r"\1*", m[1].replace("×", "*").replace("x", "*").replace("÷", "/").replace(",", ".")).strip().replace("**", "*"))
            return v, f"Ça fait {nombre(v)}."
        except ZeroDivisionError:
            return None, "On ne peut pas diviser par zéro."
        except (ValueError, SyntaxError, OverflowError):
            return None
    m = re.fullmatch(r"(?:(?:combien (?:font|fait|ca fait)|ca fait combien|c'est combien) )?" + _N + r" pour cent de (?:reduction|remise|rabais|moins) sur " + _N + r" euros?|" +
                     r"(?:c'est combien |ca fait combien )?" + _N + r" euros? (?:moins|avec) " + _N + r" pour cent(?: de (?:reduction|remise|rabais))?", s)
    if m:
        taux, prix = (_n(m[1]), _n(m[2])) if m[1] else (_n(m[4]), _n(m[3]))
        v = prix * (1 - taux / 100)
        return v, f"Avec {nombre(taux)} pour cent de réduction, {euros(prix)} deviennent {euros(v)} : {euros(prix - v)} de moins."
    m = re.fullmatch(r"(?:combien (?:font|fait|coutent?|ca fait)|(?:quel est le )?prix de|ca fait combien) ?" + _N + r" [a-z' -]{2,30}? a " + _N + r" euros?(?: (\d{1,2}))?(?: (?:chacune?|piece|l'une?))?", s)
    if m:
        v = _n(m[1]) * (_n(m[2]) + (int(m[3]) / 100 if m[3] else 0))
        return v, f"Ça fait {euros(v)}."
    m = re.fullmatch(r"(?:combien (?:font|fait|ca fait) )?" + _N + r" euros? (?:divises?(?: par)?|partages?(?: entre| en| par)?|entre|pour) " + _N + r"(?: personnes?| amis?| parts?| enfants?)?(?: ca fait combien(?: chacun)?)?", s)
    if m and _n(m[2]):
        v = _n(m[1]) / _n(m[2])
        return v, f"Ça fait {euros(v)} par personne." if v == round(v, 2) else f"Ça fait environ {euros(v)} par personne."
    m = re.search(r"\bje (?:paie|paye|regle|donne) (?:avec )?" + _N + r" euros? (?:avec|sur) un billet de " + _N + r"\b", s) or re.search(r"\b(?:monnaie|rend\w*) sur " + _N + r" euros? (?:pour|si je paie) " + _N, s)
    if m:
        a, b = _n(m[1]), _n(m[2])
        if max(a, b) != min(a, b):
            v = abs(b - a)
            return v, f"On doit vous rendre {euros(v)}."
    m = re.fullmatch(r"combien (?:de |il y a de |y a-t-il de )?(grammes?|metres?|centimetres?|centilitres?|minutes?|secondes?) (?:dans|en|il y a dans|y a-t-il dans) " + _N + r" (kilos?|kilometres?|metres?|litres?|heures?) et demie?", s)
    if m:
        base = {("gramme", "kilo"): 1000, ("metre", "kilometre"): 1000, ("centimetre", "metre"): 100, ("centilitre", "litre"): 100, ("minute", "heure"): 60, ("seconde", "heure"): 3600}.get((m[1].rstrip("s"), m[3].rstrip("s")))
        if base:
            v = (_n(m[2]) + .5) * base
            return v, f"Ça fait {nombre(v)} {m[1].rstrip('s')}s.".replace("metres", "mètres").replace("centim", "centim")
    return None


def _suite_calcul(s, profil):
    m = re.fullmatch(r"(?:et )?(?:si (?:tu|on|je|vous) )?(?:maintenant )?(divise[sz]?|multiplie[sz]?|ajoute[sz]?|enleve[sz]?|retire[sz]?)(?: (?:le resultat|ca|tout))?(?: (?:par|de))? " + _N + r"(?: (?:au|du) resultat)?", s)
    if not m or _calcul["valeur"] is None or _calcul["profil"] != profil or time.monotonic() - _calcul["quand"] > DUREE_SUITE:
        return None
    n, k, v = _n(m[2]), m[1][:3], _calcul["valeur"]
    if k == "div" and n == 0:
        return v, "On ne peut pas diviser par zéro."
    r = {"div": lambda: v / n, "mul": lambda: v * n, "ajo": lambda: v + n, "enl": lambda: v - n, "ret": lambda: v - n}[k]()
    return r, f"Ça fait {nombre(r)}."


def noter_reponse(reponse, profil):
    """« Ça fait 100. » : le résultat sert si la demande suivante est « divise par 2 »."""
    m = re.search(r"\b[Çç]a fait (?:environ )?(-?\d[\d\s\u202f]*(?:,\d+)?)\.?(?:$| )", str(reponse or ""))
    with _verrou:
        try:
            _calcul.update(valeur=float(re.sub(r"[\s\u202f]", "", m[1]).replace(",", ".")) if m else None, quand=time.monotonic(), profil=profil)
        except ValueError:
            _calcul["valeur"] = None


# ---------- L'heure plus tard ----------

def heure_plus_tard(s, maintenant=None):
    if re.fullmatch(r"(?:il sera quelle heure|quelle heure il sera) dans .+", s):
        return None                                           # jarvis_eventail le dit déjà, avec le jour
    m = (re.fullmatch(r"(?:il (?:est|sera) quelle heure|quelle heure (?:est-il|sera-t-il|il sera|il est)) dans (.+)", s)
         or re.fullmatch(r"dans (.+?) (?:il (?:est|sera) quelle heure|quelle heure (?:est-il|sera-t-il|il sera))", s))
    if not m:
        return None
    try:
        import jarvis_quand
        d = jarvis_quand.duree(m[1])
    except Exception:
        return None
    if not d:
        return None
    q = (maintenant or datetime.datetime.now()) + datetime.timedelta(seconds=int(d))
    return f"Dans {m[1].strip()}, il sera {q.hour} heure{'s' if q.hour > 1 else ''}{' ' + str(q.minute) if q.minute else ''}."


# ---------- Cuisson ----------

_CUISSON = {"pates": "Les pâtes : 8 à 12 minutes dans l'eau bouillante. Le temps exact est écrit sur le paquet.", "spaghetti": "Les spaghettis : 8 à 12 minutes dans l'eau bouillante. Le temps exact est écrit sur le paquet.",
            "riz": "Le riz blanc : 10 à 12 minutes dans l'eau bouillante. Le riz complet, plutôt 25 à 30 minutes. Le temps exact est écrit sur le paquet.",
            "lentille": "Les lentilles vertes : 20 à 25 minutes dans l'eau frémissante. Les lentilles corail : 10 à 15 minutes.",
            "pommes de terre": "Les pommes de terre entières : 20 à 25 minutes dans l'eau bouillante. Elles sont cuites quand un couteau y entre facilement.",
            "patate": "Les pommes de terre entières : 20 à 25 minutes dans l'eau bouillante. Elles sont cuites quand un couteau y entre facilement."}


def cuisson(s):
    if not re.search(r"\b(?:combien de (?:temps|minutes)|temps de cuisson|cuisson d)", s) or re.search(r"\b(?:minuteur|reste|chrono)\b", s):
        return None
    if not re.search(r"\b(?:cui\w+|four|vapeur|eau bouillante)\b", s) or re.search(r"\boeufs?\b", s):
        return None
    for mot, dit in _CUISSON.items():
        if re.search(r"\b" + mot + r"s?\b", s):
            return dit
    return "Je n'ai pas ce temps de cuisson. Le plus sûr est de regarder sur l'emballage. Si vous me donnez la durée, je mets un minuteur : « mets un minuteur de 20 minutes »."


# ---------- Météo : un moment qui n'est pas une ville, ou trop loin (n° 206, 336) ----------

_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MOIS = "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre".split()
_METEO = re.compile(r"\b(?:meteo|quel temps|neiger|neige|pleuvoir|pleut|pleuvra|temperature|fera-t-il|il fera|faire (?:beau|froid|chaud))\b")
PORTEE = 14


def _paques(a):
    g = a % 19; c = a // 100; h = (c - c // 4 - (8 * c + 13) // 25 + 19 * g + 15) % 30
    i = h - (h // 28) * (1 - (29 // (h + 1)) * ((21 - g) // 11)); j = (a + a // 4 + i + 2 - c + c // 4) % 7
    x = i - j; m = 3 + (x + 40) // 44
    return datetime.date(a, m, x + 28 - 31 * (m // 4))


_FETES = {"reveillon de noel": (12, 24), "noel": (12, 25), "jour de l'an": (1, 1), "nouvel an": (1, 1), "saint-sylvestre": (12, 31), "saint sylvestre": (12, 31), "reveillon": (12, 31),
          "14 juillet": (7, 14), "toussaint": (11, 1), "halloween": (10, 31), "paques": _paques}


def meteo(t, s, aujourdhui=None):
    """("dire", trop loin) ou ("phrase", la même demande avec un jour que la météo comprend) ou None."""
    if not _METEO.search(s) or re.search(r"\b(?:processeur|carte graphique|pc|ordinateur|disque|four|musique|chanson)\b", s):
        return None
    auj = aujourdhui or datetime.date.today()
    loin = lambda quoi: ("dire", f"La météo n'est sûre que pour les jours qui viennent : pour {quoi}, c'est trop tôt pour le dire.")
    m = re.search(r"\bdans (\d+|" + "|".join(_NB) + r") (semaines?|mois|ans?)\b", s)
    if m:
        n = int(_n(m[1])) * {"s": 7, "m": 30, "a": 365}[m[2][0]]
        return loin(f"dans {m[1]} {m[2]}") if n > PORTEE else None
    m = re.search(r"\bl'?(ete|hiver|printemps|automne|annee|mois) prochaine?\b|\ble (mois) prochain\b", s)
    if m:
        return loin({"ete": "l'été", "hiver": "l'hiver", "printemps": "le printemps", "automne": "l'automne", "annee": "l'année prochaine", "mois": "le mois prochain"}[m[1] or m[2]])
    jour = nom = None
    for f in sorted(_FETES, key=len, reverse=True):
        m = re.search(r"\b(?:a |pour |au |le |la |a la |pour le |pour la )*" + re.escape(f) + r"\b", s)
        if m:
            v = _FETES[f]
            fait = lambda a: v(a) if callable(v) else datetime.date(a, *v)
            jour, nom, coupe = fait(auj.year), f, m
            jour = jour if jour >= auj else fait(auj.year + 1)
            break
    if jour is None:
        m = re.search(r"\b(?:le |pour le )?(\d{1,2}|1er|premier) (" + "|".join(_MOIS) + r")\b", s)
        if m:
            try:
                jour = datetime.date(auj.year, _MOIS.index(m[2]) + 1, 1 if m[1] in ("1er", "premier") else int(m[1]))
            except ValueError:
                return ("dire", "Cette date n'existe pas.")
            jour = jour if jour >= auj else jour.replace(year=auj.year + 1)
            nom, coupe = "le " + m[1] + " " + m[2], m
    if jour is None:
        return None
    ecart = (jour - auj).days
    if ecart > PORTEE:
        return loin({"noel": "Noël", "paques": "Pâques", "toussaint": "la Toussaint", "reveillon": "le réveillon"}.get(nom, nom if nom.startswith("le ") else "le " + nom))
    dit = "aujourd'hui" if ecart == 0 else "demain" if ecart == 1 else "après-demain" if ecart == 2 else _JOURS[jour.weekday()]
    if ecart > 6:
        return None
    ville = re.search(r"\b(?:a|en|au) ([a-z-]{3,}(?: [a-z-]+)?)$", (s[:coupe.start()] + s[coupe.end():]).strip())
    base = "va-t-il neiger " if "neig" in s else "va-t-il pleuvoir " if re.search(r"pleu|pluie", s) else "quel temps fera-t-il "
    return ("phrase", base + dit + (" à " + ville[1] if ville and not re.search(r"\b(?:maison|montagne|midi|minuit|campagne|plage)\b", ville[1]) else ""))


# ---------- Jeux (n° 169, 261) ----------

_MOTS_PENDU = ("maison", "jardin", "soleil", "bateau", "fromage", "voiture", "chocolat", "montagne", "papillon", "ordinateur", "parapluie", "girafe", "banane", "cuisine", "fenetre", "musique", "printemps", "tortue", "chateau", "lumiere")
_INSTR = r"\b(?:piano|guitare|violon|batterie|basse|flute|saxo\w*|trompette|accordeon|violoncelle|harpe|orgue)\b"
_JOUER = re.compile(r"(?:(?:tu veux|on|viens|veux-tu|tu peux|allez|si on|je veux|j'ai envie de|j'aimerais|je voudrais|ca te dit de) )*(?:jou(?:e|er|ons|ait)|fait une partie|faire une partie)(?: un peu| ensemble| avec moi| tous les deux)*(?: (?:a la |a l'|a un |au |aux |a |de |d')?(?P<jeu>.+?))?(?: avec moi| ensemble)?")


def _montrer(mot, vues):
    return " ".join(c if c in vues else "trait" for c in mot)


def jeu(s, profil, choisir=random.choice, tirer=random.randint):
    """La réponse d'un jeu, ou None. Un jeu commencé attend la réponse 5 minutes."""
    en_cours = _jeu["nom"] if _jeu["profil"] == profil and time.monotonic() - _jeu["quand"] < DUREE_JEU else None
    if en_cours and re.fullmatch(r"(?:stop|arrete|on arrete|j'abandonne|j'arrete|fin du jeu|je donne ma langue au chat|c'est quoi la reponse|la reponse)(?: le jeu| de jouer)?", s):
        fin = {"nombre": f" C'était {_jeu.get('secret')}.", "pendu": f" Le mot était « {_jeu.get('secret')} »."}.get(en_cours, "")
        _jeu["nom"] = None
        return "D'accord, on arrête." + fin
    if en_cours == "nombre":
        m = re.fullmatch(r"(?:c'est |je dis |le |est-ce que c'est |disons )*(\d{1,3})", s) or (re.fullmatch(r"(?:c'est |je dis |le )*([a-z-]+)", s) if s.split()[-1] in _NB else None)
        if m:
            n = int(_n(m[1])); _jeu["quand"] = time.monotonic(); _jeu["essais"] += 1
            if n == _jeu["secret"]:
                _jeu["nom"] = None
                return f"Bravo, c'était {n} ! Trouvé en {_jeu['essais']} essai{'s' if _jeu['essais'] > 1 else ''}."
            return "C'est plus." if n < _jeu["secret"] else "C'est moins."
    if en_cours == "pendu":
        m = re.fullmatch(r"(?:la lettre |lettre |je dis |est-ce qu'il y a (?:un |une |la lettre )?|un |une )?([a-z])", s)
        mot = re.fullmatch(r"(?:c'est |le mot est |je dis |est-ce que c'est )?([a-z]{4,})", s)
        if m or (mot and (mot[1] in _MOTS_PENDU)):
            _jeu["quand"] = time.monotonic()
            secret = _jeu["secret"]
            if mot and not m:
                if mot[1] == secret:
                    _jeu["nom"] = None
                    return f"Bravo, c'était bien « {secret} » !"
                _jeu["reste"] -= 1
            elif m[1] in _jeu["vues"]:
                return f"La lettre {m[1].upper()} a déjà été dite. " + _montrer(secret, _jeu["vues"]) + "."
            else:
                _jeu["vues"].add(m[1])
                if m[1] not in secret:
                    _jeu["reste"] -= 1
                elif all(c in _jeu["vues"] for c in secret):
                    _jeu["nom"] = None
                    return f"Bravo, le mot est « {secret} » !"
                else:
                    return "Oui ! " + _montrer(secret, _jeu["vues"]) + "."
            if _jeu["reste"] <= 0:
                _jeu["nom"] = None
                return f"Perdu ! Le mot était « {secret} ». On rejoue ? Dites « on joue au pendu »."
            return f"Non. Il reste {_jeu['reste']} erreur{'s' if _jeu['reste'] > 1 else ''} possible{'s' if _jeu['reste'] > 1 else ''}. " + _montrer(secret, _jeu["vues"]) + "."
    m = re.fullmatch(r"(?:pierre|feuille|ciseaux)", s)
    if m and en_cours == "pfc":
        moi = choisir(("pierre", "feuille", "ciseaux")); _jeu["nom"] = None
        if moi == s:
            fin = "Égalité !"
        elif (s, moi) in (("pierre", "ciseaux"), ("feuille", "pierre"), ("ciseaux", "feuille")):
            fin = "C'est gagné, bravo !"
        else:
            fin = "J'ai gagné !"
        return f"{moi.capitalize()}. {fin}"
    if re.fullmatch(r"(?:(?:on (?:fait|joue a)|fais|joue a|un) )?(?:pierre|papier|chi)[ ,-]+(?:feuille|papier|fou|caillou)[ ,-]+(?:ciseaux?|mi)(?: avec moi)?", s):
        _jeu.update(nom="pfc", quand=time.monotonic(), profil=profil)
        return "D'accord ! J'ai choisi. Et vous : pierre, feuille ou ciseaux ?"
    m = _JOUER.fullmatch(s)
    if not m:
        m2 = re.fullmatch(r"(?:devine|trouve) (?:un|le|mon) nombre|devine le nombre", s)
        if not m2:
            return None
        quoi = "nombre"
    else:
        quoi = m["jeu"] or ""
        prep = bool(re.search(r"\bjou\w+(?: un peu| ensemble| avec moi| tous les deux)* (?:a la |a l'|a un |au |aux |a )|partie", s))
        if quoi and (not prep or (re.search(_INSTR, quoi) and "partie" not in s) or re.search(r"\b(?:\d+ ?pour cent|fond|maximum|volume|moitie|salon|cuisine|chambre|tele|casque|enceintes?)\b", quoi)):
            return None                                              # de la musique, pas un jeu
        if not quoi and not re.search(r"\b(?:avec moi|ensemble|tous les deux|on joue|veux jouer|envie de jouer)\b", s):
            return None
    if re.search(r"\bnombre\b", quoi) or quoi == "nombre":
        _jeu.update(nom="nombre", quand=time.monotonic(), profil=profil, secret=tirer(1, 100), essais=0)
        return "D'accord ! J'ai choisi un nombre entre 1 et 100. Proposez-en un, je dirai si c'est plus ou moins."
    if "pendu" in quoi:
        secret = choisir(_MOTS_PENDU)
        _jeu.update(nom="pendu", quand=time.monotonic(), profil=profil, secret=secret, vues={secret[0]}, reste=7)
        return f"D'accord ! Mon mot a {len(secret)} lettres et commence par {secret[0].upper()}. Proposez une lettre. 7 erreurs sont possibles."
    if re.search(r"\b(?:pierre|papier|chifoumi)\b", quoi):
        _jeu.update(nom="pfc", quand=time.monotonic(), profil=profil)
        return "D'accord ! J'ai choisi. Et vous : pierre, feuille ou ciseaux ?"
    if re.search(r"\b(?:quiz|devinettes?|pile ou face|des?|dés?)\b", quoi):
        return None                                                  # les commandes habituelles savent le faire
    return ("Je ne sais pas jouer à ça. " if quoi and not re.fullmatch(r"(?:un )?(?:jeu|truc|quelque chose)", quoi) else "Avec plaisir ! ") + \
        "Je connais le pendu, « devine le nombre », pierre-feuille-ciseaux, les devinettes, le dé et pile ou face. À quoi jouons-nous ?"


# ---------- Imprimantes (n° 318) : lire l'état, sans rien imprimer ----------

def _imprimantes():
    """[(nom, choisie, documents en attente)] d'après Windows ; None si Windows ne répond pas."""
    import winreg
    noms, choisie = [], ""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Devices") as c:
            for i in range(winreg.QueryInfoKey(c)[1]):
                noms.append(winreg.EnumValue(c, i)[0])
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Windows") as c:
            choisie = winreg.QueryValueEx(c, "Device")[0].split(",")[0]
    except OSError:
        if not noms:
            return None
    return [(n, n == choisie) for n in noms]


_VIRTUELLES = re.compile(r"pdf|xps|onenote|fax|root print", re.I)


def imprimantes(s, lire=None):
    if not re.search(r"\bimprimantes?\b|\bimpression\b|\b(?:s'est |est )?imprime\b", s):
        return None
    lesquelles = re.search(r"\b(?:quelles?|liste|combien d')\b.*\bimprimantes?\b.*\b(?:installe\w*|branche\w*|connecte\w*|j'ai|ai-je|disponibles?|sur (?:mon|ce|le) pc)\b|^(?:mes |quelles sont (?:mes|les) )imprimantes$|^(?:j'ai )?quelles imprimantes(?: j'ai)?$", s)
    choix = re.search(r"\bimprimante (?:par defaut|choisie|utilisee|actuelle)\b|\bsur quelle imprimante\b|\bquelle est (?:mon|l')imprimante\b|\bquelle imprimante\b.*\b(?:utilise|choisie|defaut)\b", s)
    etat = re.search(r"\bou en est (?:l'|mon |mes )impressions?\b|\b(?:l'impression|le document|c'est|ca) (?:est|s'est)?\s?(?:finie?|terminee?|bien )?\s?imprimee?\b.*|\bl'impression est (?:finie|terminee)\b|\bimpressions? en cours\b", s)
    if not (lesquelles or choix or etat):
        return None
    if etat and not (lesquelles or choix):
        return "Je ne vois pas où en est l'impression. Elle se suit dans Windows : l'icône de l'imprimante, près de l'horloge, ou « ouvre les imprimantes »."
    tout = (lire or _imprimantes)()
    if tout is None:
        return "Windows ne me donne pas la liste des imprimantes. Dites « ouvre les imprimantes » pour la voir."
    vraies = [x for x in tout if not _VIRTUELLES.search(x[0])]
    choisie = next((n for n, c in tout if c), "")
    if choix:
        return f"L'imprimante choisie dans Windows est « {choisie} »." if choisie else "Aucune imprimante n'est choisie dans Windows."
    if not vraies:
        return "Aucune vraie imprimante n'est installée sur ce PC" + (", seulement de quoi enregistrer en PDF." if tout else ".")
    return ("Une imprimante est installée : " if len(vraies) == 1 else f"{len(vraies)} imprimantes sont installées : ") + ", ".join(n for n, _ in vraies) + "." + (f" Celle qui est choisie : {choisie}." if choisie and len(vraies) > 1 else "")


# ---------- Trafic ----------

def trafic(s):
    if re.search(r"\b(?:bouchons?|embouteillages?|trafic routier|info trafic|circulation|ca (?:roule|circule|bouchonne))\b", s) and not re.search(r"\b(?:internet|reseau|wifi|sang|sanguine|oreilles?|liege|bouteille|musique|son)\b", s) and len(s.split()) <= 9:
        m = re.search(r"\b(?:a|vers|sur|autour de|pour) ([a-z][a-z -]{2,})$", s)
        ou = m[1] if m and not re.search(r"matin|soir|midi|route|autoroute", m[1]) else ""
        import urllib.parse
        return ("carte", "https://www.google.com/maps/" + ("search/" + urllib.parse.quote("trafic " + ou) if ou else "@?api=1&map_action=map&layer=traffic"), "J'ouvre la carte avec la circulation : vert ça roule, rouge c'est bouché.")
    return None


# ---------- L'entrée ----------

def repondre(texte, profil=None, invite=False):
    """("dire", réponse) | ("phrase", demande mieux dite) | ("carte", adresse, réponse) | None."""
    t, s = str(texte or ""), plat(texte)
    if not s or len(s) > 160:
        return None
    r = jeu(s, profil)
    if r:
        return ("dire", r)
    r = _suite_calcul(s, profil) or calcul(s)
    if r:
        return ("dire", r[1])
    for f in (heure_plus_tard, cuisson, imprimantes):
        dit = f(s)
        if dit:
            return ("dire", dit)
    return meteo(t, s) or trafic(s)
