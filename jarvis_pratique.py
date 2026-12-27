"""
JARVIS - commandes pratiques (sans Claude, donc instantanées et sans quota).

  - les calculs : « combien font 15 % de 80 », « calcule 12 fois 7 », « racine carrée de 144 » ;
  - les conversions : « 3 miles en kilomètres », « 20 degrés en fahrenheit », « 50 dollars en euros »
    (les taux de change viennent du service gratuit Frankfurter, données de la Banque centrale européenne) ;
  - le chronomètre : « lance un chrono », « où en est le chrono », « arrête le chrono » ;
  - les listes : « ajoute du pain à la liste », « enlève le pain de la liste », « lis-moi la liste »,
    « ajoute appeler le garage à la liste des tâches » (fichier liste.json, gardé sur ce PC) ;
  - les raccourcis clavier dans la fenêtre active : « copie », « colle », « coupe », « annule ça »,
    « refais », « enregistre », « sélectionne tout », « imprime », « nouvel onglet », « ferme l'onglet »,
    « actualise », « onglet suivant » ;
  - avancer ou reculer dans une vidéo : « avance de 30 secondes », « recule de 10 secondes » ;
  - le volume d'une seule application : « baisse le son du navigateur », « mets le son de Spotify à 30 » ;
  - le mode sombre ou clair de Windows ;
  - « qu'est-ce que tu sais faire ? ».
Chaque fonction « commande_... » renvoie la phrase à dire, ou None si la demande ne la concerne pas.
"""

import ast
import ctypes
import difflib
import json
import math
import operator
import re
from functools import lru_cache as _cache_motifs

# Réutiliser uniquement les motifs littéraux de ce module. Aucune phrase reçue en clé.
_motif_fixe = _cache_motifs(maxsize=39)(re.compile)
import threading
import time
import urllib.request

import os

import jarvis_config
import jarvis_donnees

FICHIER_LISTE = jarvis_config.chemin("liste.json")      # reste sur ce PC (jamais publié)


# ---------- Nombres dits en lettres ou écrits en chiffres ----------

_UNITES = {"zéro": 0, "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
           "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14,
           "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50,
           "soixante": 60, "cent": 100, "cents": 100}
_GRANDS = {"mille": 1000, "million": 10 ** 6, "millions": 10 ** 6, "milliard": 10 ** 9, "milliards": 10 ** 9}


def _mots_vers_nombre(mots):
    """« deux cent quarante et un » -> 241 ; « quatre vingt dix » -> 90. None si ce ne sont pas des nombres."""
    total, courant, vu = 0, 0, False
    for mot in mots:
        if mot == "et":
            continue
        if mot in _GRANDS:
            total += (courant or 1) * _GRANDS[mot]
            courant, vu = 0, True
        elif mot in ("cent", "cents"):
            courant = (courant or 1) * 100
            vu = True
        elif mot in _UNITES:
            v = _UNITES[mot]
            if v == 20 and courant % 100 == 4:
                courant += 76                         # quatre-vingt = 80
            else:
                courant += v
            vu = True
        else:
            return None
    return total + courant if vu else None


def _decouper(texte):
    """Découpe en mots et nombres ; « 12,5 » et « 12.5 » restent un seul nombre ; « 1 000 » aussi."""
    texte = _motif_fixe(r"(?<=\d) (?=\d{3}\b)").sub("", texte)            # « 1 000 » -> « 1000 »
    texte = texte.replace("-", " ").replace("’", "'")
    return re.findall(r"\d+(?:[.,]\d+)?|%|[a-zàâäçéèêëîïôöùûüœ']+|[+*/x×÷^()]", texte.lower())


def _lire_nombre(mots, i):
    """Lit un nombre à partir de la position i. Renvoie (valeur, position suivante) ou (None, i)."""
    if i < len(mots) and _motif_fixe(r"\d+(?:[.,]\d+)?").fullmatch(mots[i]):
        valeur, j = float(mots[i].replace(",", ".")), i + 1
    else:
        j = i
        while j < len(mots) and (mots[j] in _UNITES or mots[j] in _GRANDS or (mots[j] == "et" and j > i
                                                                            and j + 1 < len(mots)
                                                                            and mots[j + 1] in ("un", "une", "onze"))):
            j += 1
        valeur = _mots_vers_nombre(mots[i:j]) if j > i else None
        if valeur is None:
            return None, i
    # « douze virgule cinq »
    if j + 1 < len(mots) and mots[j] == "virgule":
        k = j + 1
        if _motif_fixe(r"\d+").fullmatch(mots[k]):
            return float(f"{int(valeur)}.{mots[k]}"), k + 1
        m = k
        while m < len(mots) and mots[m] in _UNITES:
            m += 1
        decimales = _mots_vers_nombre(mots[k:m]) if m > k else None
        if decimales is not None:
            zeros = 0
            while k + zeros < m and mots[k + zeros] in ("zéro", "zero"):
                zeros += 1
            return float(f"{int(valeur)}.{'0' * zeros}{int(decimales)}"), m
    return valeur, j


def dire_nombre(x):
    """12.5 -> « 12,5 » ; 3.0 -> « 3 » ; arrondi lisible à voix haute."""
    if x != x or abs(x) == float("inf"):
        return "un nombre impossible"
    if abs(x) >= 1000 or x == int(x):
        x = round(x, 2 if abs(x) < 10 ** 6 else 0)
    else:
        chiffres = max(2, 4 - len(str(int(abs(x)))))
        x = round(x, chiffres)
    texte = (f"{x:.10f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x))
    if texte in ("-0", ""):
        texte = "0"
    return texte.replace(".", ",")


# ---------- Calculs ----------

_DEBUT_CALCUL = re.compile(r"^\W*(?:jarvis\W+)?(?:combi(?:en)? (?:font|fait|ça fait|ca fait|égale|egale|vaut)|"
                           r"calcule(?:-moi)?|ça fait combien|ca fait combien|c'est combien|quel est le résultat de|"
                           r"quel est le resultat de|résous|résultat de)\b[\s:,]*", re.I)
_OPERATEURS = [
    (("multiplié", "par"), "*"), (("multipliée", "par"), "*"), (("divisé", "par"), "/"), (("divisée", "par"), "/"),
    (("puissance",), "**"), (("exposant",), "**"),
    (("plus",), "+"), (("moins",), "-"), (("fois",), "*"), (("x",), "*"), (("×",), "*"), (("*",), "*"),
    (("divisé",), "/"), (("÷",), "/"), (("/",), "/"), (("+",), "+"), (("^",), "**"),
]
_PERMIS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def _evaluer(noeud):
    if isinstance(noeud, ast.Expression):
        return _evaluer(noeud.body)
    if isinstance(noeud, ast.Constant) and isinstance(noeud.value, (int, float)):
        return float(noeud.value)
    if isinstance(noeud, ast.BinOp) and type(noeud.op) in _PERMIS:
        gauche, droite = _evaluer(noeud.left), _evaluer(noeud.right)
        if isinstance(noeud.op, ast.Pow) and abs(droite) > 100:
            raise ValueError("puissance trop grande")
        return _PERMIS[type(noeud.op)](gauche, droite)
    if isinstance(noeud, ast.UnaryOp) and type(noeud.op) in _PERMIS:
        return _PERMIS[type(noeud.op)](_evaluer(noeud.operand))
    if isinstance(noeud, ast.Call) and isinstance(noeud.func, ast.Name) and noeud.func.id == "racine" \
            and len(noeud.args) == 1:
        return math.sqrt(_evaluer(noeud.args[0]))
    raise ValueError("expression non permise")


def _expression(mots):
    """Transforme les mots d'un calcul en expression Python sûre (« 15 % de 80 » -> « (15/100*80) »).
    Renvoie None si un mot n'est pas compris."""
    sortie, i, attend_nombre = [], 0, True
    while i < len(mots):
        mot = mots[i]
        if mot in ("le", "la", "de", "d'", "du", "des", "à", "a", "égal", "egal", "combien", "?") and not attend_nombre:
            i += 1
            continue
        if attend_nombre:
            if mot in ("racine", "la") and "racine" in mots[i:i + 2]:
                k = mots.index("racine", i) + 1
                while k < len(mots) and mots[k] in ("carrée", "carree", "carré", "carre", "de", "d'"):
                    k += 1
                valeur, j = _lire_nombre(mots, k)
                if valeur is None:
                    return None
                sortie.append(f"racine({valeur})")
                i, attend_nombre = j, False
                continue
            if mot == "moins":
                sortie.append("-")
                i += 1
                continue
            valeur, j = _lire_nombre(mots, i)
            if valeur is None:
                return None
            # « 15 % de 80 », « 15 pour cent de 80 »
            if j < len(mots) and (mots[j] == "%" or mots[j:j + 2] == ["pour", "cent"]):
                j += 1 if mots[j] == "%" else 2
                if j < len(mots) and mots[j] in ("de", "d'", "du", "des", "sur"):
                    autre, k = _lire_nombre(mots, j + 1)
                    if autre is None:
                        return None
                    sortie.append(f"({valeur}/100*{autre})")
                    i, attend_nombre = k, False
                    continue
                sortie.append(f"({valeur}/100)")
                i, attend_nombre = j, False
                continue
            sortie.append(repr(valeur))
            i, attend_nombre = j, False
            # « au carré », « au cube »
            if mots[i:i + 2] in (["au", "carré"], ["au", "carre"]):
                sortie.append("**2")
                i += 2
            elif mots[i:i + 2] == ["au", "cube"]:
                sortie.append("**3")
                i += 2
            continue
        for forme, symbole in _OPERATEURS:
            if tuple(mots[i:i + len(forme)]) == forme:
                sortie.append(symbole)
                i += len(forme)
                attend_nombre = True
                break
        else:
            return None
    if attend_nombre or not sortie:
        return None
    return "".join(sortie)


# 2.17 : « et divisé par deux », « fois trois » juste après un calcul : l'opération porte sur le résultat précédent
_dernier_calcul = {"valeur": None, "quand": 0.0, "profil": ""}
DUREE_SUITE_CALCUL = 120
_SUITE_CALCUL = re.compile(r"^\W*(?:jarvis\W+)?(?:et |puis |et puis |maintenant )?((?:plus|moins|fois|divisé par|multiplié par) .+)$")


def _profil_calcul():
    try:
        import jarvis_contexte
        return jarvis_contexte.profil_actuel()
    except Exception:
        return ""


def _suite_calcul(t):
    """Le résultat de « <résultat précédent> <opération dite> », ou None : rien de récent, autre profil, pas une opération."""
    m = _SUITE_CALCUL.match(t)
    v = _dernier_calcul["valeur"]
    if not m or v is None or time.time() - _dernier_calcul["quand"] > DUREE_SUITE_CALCUL \
            or _dernier_calcul["profil"] != _profil_calcul():
        return None
    expression = _expression(_decouper("1 " + m.group(1).strip(" ?.!")))
    debut = _motif_fixe(r"1(?:\.0)?(?=[+\-*/].)").match(expression or "")
    if not debut:
        return None
    return ("(0-%r)" % abs(v) if v < 0 else "(%r)" % v) + expression[debut.end():]


_CALCUL_ORAL_BREF = re.compile(
    r"(?P<gauche>\d{1,3}|[a-zéû]+)\s*(?P<signe>\+|×|\*|÷|/|plus\b|moins\b|fois\b|divisé par\b)"
    r"\s*(?P<droite>\d{1,3}|[a-zéû]*)\s*[.?!…]*$")


def calcul_oral_bref(texte):
    """Deux nombres simples et un opérateur uniquement. Jamais d'interprétation d'une commande."""
    if not texte or len(texte) > 85:
        return None
    t = _DEBUT_CALCUL.sub("", texte.strip().lower())
    m = _CALCUL_ORAL_BREF.fullmatch(t)
    if not m:
        return None
    a, op, b = m.groups()
    premier = int(a) if a.isdigit() else _UNITES.get(a)
    if premier is None:
        return None
    signe = {"+": "plus", "×": "fois", "*": "fois", "÷": "divisé par", "/": "divisé par"}.get(op, op)
    dernier = int(b) if b.isdigit() else _UNITES.get(b)
    if dernier is None and (len(b) > 3 or not any(mot.startswith(b) for mot in _UNITES)):
        return None
    return premier, signe, dernier, b


def complete_calcul(debut, nouvelle_lecture):
    """Ne pas confondre « s » avec « six » ou « sept » sans nouvelle information acoustique."""
    suite = calcul_oral_bref(nouvelle_lecture)
    return bool(debut and debut[2] is None and debut[3] and suite and suite[:2] == debut[:2]
                and suite[2] is not None and any(mot.startswith(debut[3]) and n == suite[2] for mot, n in _UNITES.items()))


def commande_calcul(t):
    fragment = calcul_oral_bref(t)
    if fragment and fragment[2] is None:
        return f"Quel nombre vient après « {fragment[1]} » ?"
    suite = _suite_calcul(t)
    if suite:
        try:
            resultat = _evaluer(ast.parse(suite, mode="eval"))
        except ZeroDivisionError:
            return "On ne peut pas diviser par zéro."
        except (ValueError, SyntaxError, OverflowError):
            return None
        _dernier_calcul.update(valeur=resultat, quand=time.time(), profil=_profil_calcul())
        return f"Ça fait {dire_nombre(resultat)}."
    m = _DEBUT_CALCUL.match(t)
    reste = t[m.end():] if m else t
    reste = reste.strip(" ?.!")
    # Conserver le signe arithmétique avant le découpage des mots composés.
    # Les dates et les suites de chiffres séparées de tirets sont ambiguës.
    if (_motif_fixe(r"[0-9., +×*/÷()−-]{1,120}").fullmatch(reste)
            and (m or re.search(r"[+×*÷−]|\s-\s", reste))):
        reste = re.sub(r"(?<=[0-9)])\s*[-−]\s*(?=[0-9(])", " moins ", reste)
    mots = _decouper(reste)
    # Sans « combien », « calcule »... : seulement une opération nette (« 12 fois 7 »), pas une phrase quelconque
    racine = bool(_motif_fixe(r"(?:la )?racine carr").match(reste))
    if not m and not racine and not (len(mots) >= 3 and any(o in mots for o in ("plus", "moins", "fois", "divisé",
                                                                                "multiplié", "x", "×", "*", "/", "+"))
                                     and _lire_nombre(mots, 0)[0] is not None):
        return None
    if not mots:
        return None
    expression = _expression(mots)
    if expression is None or not _motif_fixe(r"[+\-*/]|racine").search(expression):
        return None
    try:
        resultat = _evaluer(ast.parse(expression, mode="eval"))
    except ZeroDivisionError:
        return "On ne peut pas diviser par zéro."
    except (ValueError, SyntaxError, OverflowError):
        return None
    if isinstance(resultat, (int, float)) and not isinstance(resultat, bool) and abs(resultat) < 1e15:
        _dernier_calcul.update(valeur=resultat, quand=time.time(), profil=_profil_calcul())
    return f"Ça fait {dire_nombre(resultat)}."


# ---------- Conversions ----------

# (noms possibles, grandeur, valeur dans l'unité de base, nom à dire)
_UNITES_MESURE = [
    (("kilomètres par heure", "kilomètres heure", "kilomètre heure", "kilomètres à l'heure", "km/h", "km h"),
     "vitesse", 1 / 3.6, "kilomètres heure"),
    (("miles par heure", "miles à l'heure", "mph"), "vitesse", 0.44704, "miles par heure"),
    (("mètres par seconde", "m/s"), "vitesse", 1.0, "mètres par seconde"),
    (("nœuds", "noeuds", "nœud", "noeud"), "vitesse", 0.514444, "nœuds"),
    (("kilomètres", "kilomètre", "km"), "longueur", 1000.0, "kilomètres"),
    (("centimètres", "centimètre", "cm"), "longueur", 0.01, "centimètres"),
    (("millimètres", "millimètre", "mm"), "longueur", 0.001, "millimètres"),
    (("mètres", "mètre", "m"), "longueur", 1.0, "mètres"),
    (("miles", "mile", "milles", "mille"), "longueur", 1609.344, "miles"),
    (("pieds", "pied", "feet", "foot"), "longueur", 0.3048, "pieds"),
    (("pouces", "pouce", "inches", "inch"), "longueur", 0.0254, "pouces"),
    (("yards", "yard"), "longueur", 0.9144, "yards"),
    (("tonnes", "tonne"), "masse", 1000.0, "tonnes"),
    (("kilogrammes", "kilogramme", "kilos", "kilo", "kg"), "masse", 1.0, "kilos"),
    (("grammes", "gramme", "g"), "masse", 0.001, "grammes"),
    (("livres", "livre", "lbs", "lb"), "masse", 0.45359237, "livres"),
    (("onces", "once", "oz"), "masse", 0.028349523125, "onces"),
    (("litres", "litre", "l"), "volume", 1.0, "litres"),
    (("centilitres", "centilitre", "cl"), "volume", 0.01, "centilitres"),
    (("millilitres", "millilitre", "ml"), "volume", 0.001, "millilitres"),
    (("gallons", "gallon"), "volume", 3.785411784, "gallons"),
]
_TEMPERATURES = [
    (("degrés celsius", "degré celsius", "celsius"), "celsius"),
    (("degrés fahrenheit", "degré fahrenheit", "fahrenheit"), "fahrenheit"),
    (("kelvins", "kelvin"), "kelvin"),
    (("degrés", "degré"), "celsius"),
]
_MONNAIES = [
    (("euros", "euro", "€"), "EUR", "euros"),
    (("dollars américains", "dollars us", "dollars", "dollar", "$"), "USD", "dollars"),
    (("dollars canadiens", "dollar canadien"), "CAD", "dollars canadiens"),
    (("livres sterling", "livre sterling", "livres anglaises"), "GBP", "livres sterling"),
    (("francs suisses", "franc suisse"), "CHF", "francs suisses"),
    (("yens", "yen"), "JPY", "yens"),
    (("yuans", "yuan"), "CNY", "yuans"),
]


def _trouver(texte, table, position_nom=0):
    """Unité dite au début de « texte » : renvoie (entrée de la table, longueur reconnue)."""
    meilleur = None
    for entree in table:
        for nom in entree[position_nom]:
            if re.match(re.escape(nom) + r"(?![a-zàâäçéèêëîïôöùûüœ])", texte):
                if meilleur is None or len(nom) > meilleur[1]:
                    meilleur = (entree, len(nom))
    return meilleur


_INFINITIF_CONVERSION = re.compile(
    r"^\W*(?:jarvis\W+)?(?:(?:peux|pourrais)[- ]tu|tu peux|(?:pouvez|pourriez)[- ]vous|vous pouvez) "
    r"(?:me )?convertir\s+", re.I)


def normaliser_conversion(t):
    """Même demande polie devant une durée, une masse ou une autre unité."""
    t = _INFINITIF_CONVERSION.sub("convertis ", t, count=1)
    t = re.sub(r"^\W*(?:jarvis\W+)?(?:[çc]a|cela) repr[ée]sente combien (?:de |d')?", "convertis ", t, count=1)
    # La préposition « à » n'est une destination qu'après un verbe de conversion.
    # _convertir exige ensuite deux unités connues et compatibles.
    if re.match(r"^\W*(?:jarvis\W+)?convertis(?:-moi)?\s+", t):
        t = re.sub(r"\s+[àa]\s+(?=[a-zA-Zéè])", " en ", t, count=1)
    return t


_CONVERSION = re.compile(r"^\W*(?:jarvis\W+)?(?:convertis(?:-moi)?|conversion de|combi(?:en)? (?:font|fait|ça fait|ca fait|vaut|valent|"
                         r"de|d')|ça fait combien|c'est combien|ça donne combien)?[\s:,]*(?P<nombre>.+?)\s+"
                         r"(?P<de>[a-zàâäçéèêëîïôöùûüœ$€/' ]+?)\s+(?:en|dans|vers|un|1)\s+(?P<vers>[a-zàâäçéèêëîïôöùûüœ$€/' ]+?)\W*$")


def _taux(de, vers, montant):
    """Montant converti par le service gratuit Frankfurter (Banque centrale européenne)."""
    for adresse in ("https://api.frankfurter.dev/v1/latest", "https://api.frankfurter.app/latest"):
        try:
            requete = urllib.request.Request(f"{adresse}?amount={montant}&from={de}&to={vers}",
                                             headers={"User-Agent": "Jarvis"})
            with urllib.request.urlopen(requete, timeout=5) as r:
                return float(json.load(r)["rates"][vers])
        except Exception:
            continue
    return None


def _accorde(nom, valeur):
    """« 1 gallons » -> « 1 gallon » : au singulier sous 2 (« 1,5 kilo »), au pluriel ensuite."""
    if abs(valeur) < 2:
        return re.sub(r"(?<=[a-zàâäçéèêëîïôöùûüœ])s\b", "", nom, count=1)
    return nom


# 2.17 : « vingt et un centimètres en millimètres » : le « un » du nombre n'est pas le séparateur (« dans un mètre »)
_CONVERSION_SANS_UN = re.compile(_CONVERSION.pattern.replace("|un|1)", ")"))
assert _CONVERSION_SANS_UN.pattern != _CONVERSION.pattern


def commande_conversion(t):
    t = normaliser_conversion(t)
    r = _convertir(t, _CONVERSION)
    if r is None and _motif_fixe(r"\bet[ -]une?\b").search(t.replace("’", "'")):
        r = _convertir(t, _CONVERSION_SANS_UN)
    return r


def _convertir(t, motif):
    m = motif.match(t.replace("’", "'"))
    if not m:
        return None
    mots = _decouper(m.group("nombre"))
    valeur, j = _lire_nombre(mots, 0)
    de, vers = m.group("de").strip(), m.group("vers").strip()
    if valeur is not None and j == len(mots) and " " in de:
        # 2.17 : « deux cents grammes en kilos » : le nombre peut continuer sur le mot suivant (« deux » + « cents grammes »)
        suite = de.split()
        for k in range(len(suite) - 1, 0, -1):
            plus = _decouper(m.group("nombre") + " " + " ".join(suite[:k]))
            v2, j2 = _lire_nombre(plus, 0)
            if v2 is not None and j2 == len(plus):
                valeur, de = v2, " ".join(suite[k:])
                break
    if valeur is None or j != len(mots):
        return None
    de = _motif_fixe(r"^(?:de |d')").sub("", de)
    vers = _motif_fixe(r"^(?:des |de |d'|le |la |les )").sub("", vers)
    # Monnaies
    a, b = _trouver(de, _MONNAIES), _trouver(vers, _MONNAIES)
    if a and b and a[1] == len(de) and b[1] == len(vers):
        if a[0][1] == b[0][1]:
            return None
        resultat = _taux(a[0][1], b[0][1], valeur)
        if resultat is None:
            return "Je n'arrive pas à obtenir le taux de change pour le moment."
        return (f"{dire_nombre(valeur)} {_accorde(a[0][2], valeur)}, ça fait environ "
                f"{dire_nombre(round(resultat, 2))} {_accorde(b[0][2], resultat)}.")
    # Températures
    a, b = _trouver(de, _TEMPERATURES), _trouver(vers, _TEMPERATURES)
    if a and b and a[1] == len(de) and b[1] == len(vers) and a[0][1] != b[0][1]:
        celsius = {"celsius": valeur, "fahrenheit": (valeur - 32) * 5 / 9, "kelvin": valeur - 273.15}[a[0][1]]
        resultat = {"celsius": celsius, "fahrenheit": celsius * 9 / 5 + 32, "kelvin": celsius + 273.15}[b[0][1]]
        noms = {"celsius": "degrés Celsius", "fahrenheit": "degrés Fahrenheit", "kelvin": "kelvins"}
        return (f"{dire_nombre(valeur)} {_accorde(noms[a[0][1]], valeur)}, ça fait "
                f"{dire_nombre(round(resultat, 1))} {_accorde(noms[b[0][1]], resultat)}.")
    # Longueurs, masses, volumes, vitesses
    a, b = _trouver(de, _UNITES_MESURE), _trouver(vers, _UNITES_MESURE)
    if not (a and b and a[1] == len(de) and b[1] == len(vers)) or a[0][1] != b[0][1] or a[0] is b[0]:
        return None
    resultat = valeur * a[0][2] / b[0][2]
    return (f"{dire_nombre(valeur)} {_accorde(a[0][3], valeur)}, ça fait "
            f"{dire_nombre(resultat)} {_accorde(b[0][3], resultat)}.")


# ---------- Chronomètre ----------

_chrono = {"debut": None, "fin": None}


def _duree_chrono(secondes):
    if secondes < 60:
        return f"{dire_nombre(round(secondes, 1))} seconde{'s' if secondes >= 2 else ''}"
    h, reste = divmod(int(secondes), 3600)
    m, s = divmod(reste, 60)
    parties = []
    if h:
        parties.append(f"{h} heure{'s' if h > 1 else ''}")
    if m:
        parties.append(f"{m} minute{'s' if m > 1 else ''}")
    if s:
        parties.append(f"{s} seconde{'s' if s > 1 else ''}")
    return " et ".join(parties)


def commande_chrono(t):
    if not _motif_fixe(r"\b(chrono|chronos|chronomètre|chronometre)\b").search(t):
        return None
    maintenant = time.time()
    debut, fin = _chrono["debut"], _chrono["fin"]
    if _motif_fixe(r"\b(?:remets?|remettre|remise)\b.*\bzéro\b|\b(?:réinitialise|reinitialise|efface)\b").search(t):
        _chrono.update(debut=None, fin=None)
        return "Le chronomètre est remis à zéro."
    if _motif_fixe(r"\b(arrête|arrete|stoppe|stop|termine|fin|pause|bloque)\b").search(t):
        if debut is None:
            return "Aucun chronomètre ne tourne."
        if fin is None:
            _chrono["fin"] = fin = maintenant
        return f"Chronomètre arrêté : {_duree_chrono(fin - debut)}."
    if _motif_fixe(r"\b(lance|lances|démarre|demarre|commence|déclenche|declenche|part|pars|go|relance|nouveau)\b").search(t):
        if debut is not None and fin is None and not _motif_fixe(r"\b(relance|nouveau)\b").search(t):
            return f"Le chronomètre tourne déjà, depuis {_duree_chrono(maintenant - debut)}."
        _chrono.update(debut=maintenant, fin=None)
        return "Chronomètre lancé."
    if debut is None:
        return "Aucun chronomètre n'est lancé. Dis : lance un chrono."
    ecoule = (fin or maintenant) - debut
    return f"Le chronomètre {'est arrêté à' if fin else 'en est à'} {_duree_chrono(ecoule)}."


# ---------- Listes (courses, tâches) ----------

_verrou_liste = threading.Lock()
_NOM_LISTE = r"(?:la |ma |sur la |sur ma |dans la |dans ma )?liste(?P<quelle> (?:de|des|à) (?:courses|tâches|taches|choses à faire|faire))?"


def _quelle_liste(quelle):
    return "tâches" if quelle and _motif_fixe(r"tâches|taches|faire").search(quelle) else "courses"


class ListeIllisible(Exception):
    pass


def _lire_listes():
    """Les listes enregistrées. Un fichier présent mais illisible n'est jamais écrasé : il lève ListeIllisible."""
    if not os.path.exists(FICHIER_LISTE):
        return {}
    try:
        with open(FICHIER_LISTE, encoding="utf-8-sig") as f:     # « -sig » : accepte aussi un fichier enregistré avec BOM
            listes = json.load(f)
    except (OSError, ValueError) as erreur:
        raise ListeIllisible(str(erreur))
    if isinstance(listes, list):                                  # une simple liste : ce sont les courses
        return {"courses": [str(e) for e in listes]}
    if not isinstance(listes, dict):
        raise ListeIllisible("contenu inattendu")
    return {str(nom): [str(e) for e in (elements or [])] for nom, elements in listes.items()}


def _ecrire_listes(listes):
    jarvis_donnees.ecrire_json_ou_erreur(FICHIER_LISTE, listes, indent=1)


COURSES_COURANTES = [
    "pain", "baguette", "lait", "œufs", "beurre", "farine", "sucre", "sel", "poivre", "huile", "vinaigre", "riz",
    "pâtes", "café", "thé", "chocolat", "eau", "jus d'orange", "yaourts", "fromage", "gruyère", "emmental", "jambon",
    "poulet", "viande hachée", "steaks hachés", "poisson", "saumon", "thon", "sardines", "pommes", "poires", "bananes",
    "oranges", "citrons", "fraises", "raisin", "tomates", "salade", "carottes", "pommes de terre", "oignons", "ail",
    "échalotes", "courgettes", "aubergines", "poivrons", "concombre", "champignons", "haricots verts", "petits pois",
    "épinards", "brocolis", "lessive", "liquide vaisselle", "papier toilette", "essuie-tout", "mouchoirs",
    "dentifrice", "shampooing", "gel douche", "savon", "éponges", "sacs poubelle", "croquettes", "biscuits",
    "céréales", "confiture", "miel", "crème fraîche", "lardons", "saucisses", "pizza", "glaces", "bière", "vin",
    "soda", "compote", "moutarde", "mayonnaise", "ketchup", "sauce tomate", "chips", "brioche", "croissants",
    "jus de pomme", "lait de coco", "crème", "mozzarella", "parmesan", "pâte feuilletée", "pâte à pizza", "levure",
]


def _cle(mot):
    return _motif_fixe(r"[^a-z' ]").sub("", _sans_accents(mot.lower().replace("œ", "oe")))


def _sans_accents(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _connu(element, seuil=0.8):
    """« des oufs » -> (« des œufs », 0.89) si le mot ressemble à une course courante ; sinon (element, 0)."""
    m = re.match(r"^((?:du |de la |de l'|des |de |d'|le |la |les |l'|un |une |deux |trois |quatre |\d+ )?)(.+)$",
                 element.strip(), re.I)
    article, nom = m.group(1), m.group(2)
    cles = {_cle(c): c for c in COURSES_COURANTES}
    proche = difflib.get_close_matches(_cle(nom), list(cles), n=1, cutoff=seuil)
    if not proche:
        return element, 0.0
    if _cle(nom).rstrip("sx") == proche[0].rstrip("sx"):     # 1.86 : « deux baguettes » reste au pluriel
        return element, 1.0
    juste = cles[proche[0]]
    return article + juste, difflib.SequenceMatcher(None, _cle(nom), proche[0]).ratio()


def _sans_article(texte):
    return _motif_fixe(r"^(?:du |de la |de l'|des |de |d'|le |la |les |l'|un |une )").sub("", texte.strip().lower())


def _enumerer(elements):
    return elements[0] if len(elements) == 1 else ", ".join(elements[:-1]) + " et " + elements[-1]


def commande_liste(t):
    try:
        return _commande_liste(t)
    except ListeIllisible as erreur:
        print("Liste illisible :", erreur)
        return ("Je n'arrive pas à lire le fichier de ta liste, alors je n'y touche pas. "
                "Il s'appelle liste.json, dans mon dossier.")
    except OSError as erreur:                                         # 2.23 (n° 331)
        print("Liste non enregistrée :", type(erreur).__name__)
        return "Je n'ai pas pu enregistrer ta liste : le fichier est occupé. Redemande-le-moi dans un instant."


_QUOI_ACHETER = re.compile(     # 2.17 (corpus D) : « qu'est-ce que je dois acheter ? » partait à l'IA
    r"^\W*(?:jarvis\W+)?(?:qu'est-ce que|qu'est ce que|que|quoi)\s+(?:je dois|j'ai à|il (?:me )?faut|on doit|il faut que j')"
    r"\s*(?:acheter|achète|racheter|rach[eè]te|prendre aux courses|prendre au magasin)"
    r"(?:\s+(?:aux courses|au magasin|au supermarché))?\W*$"
    r"|^\W*(?:jarvis\W+)?(?:je dois|il (?:me )?faut|j'ai à|il faut que j') ?(?:acheter|racheter|achète|rachète) quoi\W*$"
    r"|^\W*(?:jarvis\W+)?(?:que|qu'est-ce que) (?:dois-je|faut-il|me faut-il) (?:acheter|racheter)\W*$"
    # (corpus E) « qu'est-ce qu'il me faut au supermarché », « il nous faut quoi pour les courses »
    r"|^\W*(?:jarvis\W+)?(?:qu'est-ce qu'il (?:me |nous )?faut|il (?:me |nous )?faut quoi|que (?:me |nous )?faut-il)\s+"
    r"(?:au supermarché|au magasin|aux courses|pour les courses|chez le primeur|à l'épicerie)\W*$",
    re.I)


def _liste_visee(m):
    nom = _quelle_liste(m.group("quelle"))
    import jarvis_liste_dictee
    jarvis_liste_dictee.toucher(nom)
    return nom


def retirer_dernier_article(cible):
    nom, chemin, attendu = cible
    with _verrou_liste:
        try:
            listes = _lire_listes()
            if chemin != FICHIER_LISTE or tuple(listes.get(nom, ())) != attendu:
                return "La liste a changé. Je n'ai rien retiré."
            article = listes[nom].pop()
            _ecrire_listes(listes)
        except (ListeIllisible, OSError):
            return "Je n'ai pas pu retirer cet article."
    return f"Je retire {article} de la liste de {nom}."


def _commande_liste(t):
    if _QUOI_ACHETER.match(t.replace("’", "'")):
        t = "lis ma liste de courses"
    if not _motif_fixe(r"\bliste\b").search(t):
        return None
    t = t.replace("’", "'")
    if _motif_fixe(r"\bliste (?:de |des |du |d')(?!(?:mes |nos |les |la )?(?:courses?|commissions|achats|t[âa]ches|choses|faire)\b)").search(t):
        return None                                       # 2.23 (n° 296) : « c'est quoi la liste de Schindler » n'est pas la liste de courses
    t = _motif_fixe(r"(?<=\d),(?=\d)").sub("§", t)        # 2.23 (n° 341) : « 1,5 litre de lait » est un seul article
    nom = None
    # Ajouter
    m = re.match(r"^\W*(?:jarvis\W+)?(?:ajoutes?|ajouter|ajout|rajoutes?|rajouter|mets|mettre|inscris|note)\s+(?P<quoi>.+?)\s+"
                 r"(?:à|a|sur|dans)\s+" + _NOM_LISTE + r"\W*$", t)
    if m:
        nom = _liste_visee(m)
        elements = [e.strip(" ,.") for e in re.split(r",| et (?=(?:du|de la|de l'|des|un|une|deux|trois|quatre|"
                                                       r"cinq|six|\d+|le|la|les|l')\b)", m.group("quoi"))
                    if e.strip(" ,.")]
        if not elements:
            return None
        elements = [_connu(e)[0].replace("§", ",") for e in elements]
        with _verrou_liste:
            listes = _lire_listes()
            liste = listes.setdefault(nom, [])
            ajoutes = [e for e in elements if _sans_article(e) not in {_sans_article(x) for x in liste}]
            liste.extend(ajoutes)
            _ecrire_listes(listes)
            if len(ajoutes) == 1:
                import jarvis_commandes
                jarvis_commandes._memoriser_ajout("liste", (nom, FICHIER_LISTE, tuple(liste)))
        if not ajoutes:
            return f"C'est déjà sur ta liste de {nom}."
        return f"J'ajoute {_enumerer(ajoutes)} à ta liste de {nom}."
    # Enlever
    m = re.match(r"^\W*(?:jarvis\W+)?(?:enlève|enleve|enlever|retire|retirer|supprime|supprimer|raye|rayer|efface|"
                 r"effacer|barre|barrer)\s+(?P<quoi>.+?)\s+(?:de|d'|du|sur)\s*" + _NOM_LISTE + r"\W*$", t)
    if m and not _motif_fixe(r"(?:la |ma )?liste|tout(?: ce qu'il y a)?|tous|tout le reste").fullmatch(m.group("quoi")):
        nom = _liste_visee(m)
        cherche = _sans_article(m.group("quoi"))
        with _verrou_liste:
            listes = _lire_listes()
            liste = listes.get(nom, [])
            noms = [_sans_article(e) for e in liste]
            import jarvis_listes                              # 2.23 (n° 297) : « les pâtes » enlève « deux paquets de pâtes »
            vus = jarvis_listes.viser(cherche, liste)
            proche = [] if vus else difflib.get_close_matches(cherche, noms, n=1, cutoff=0.6)
            if not vus and not proche:
                return f"Je ne trouve pas {m.group('quoi').replace('§', ',')} sur ta liste de {nom}."
            retire = liste.pop(vus[0] if vus else noms.index(proche[0]))
            _ecrire_listes(listes)
        return f"J'enlève {retire} de ta liste de {nom}."
    # Vider
    # « vide la liste », « supprime tout de la liste des courses », « efface tout ce qu'il y a sur ma liste »
    m = re.match(r"^\W*(?:jarvis\W+)?(?:vide|vider|efface|effacer|supprime|supprimer|enlève|enleve|retire|remets à zéro)\s+"
                 r"(?:tout\s+(?:ce qu'il y a\s+)?(?:(?:de|du|sur|dans)\s+)?)?" + _NOM_LISTE + r"\W*$", t)
    if m:
        nom = _liste_visee(m)
        import jarvis_commandes
        import jarvis_enfant
        import jarvis_extras
        if jarvis_enfant.actif() or jarvis_extras.invite():          # 2.23 (n° 172)
            return "Vider la liste est réservé aux adultes de la maison. Tu peux y ajouter quelque chose."
        contenu = list(_lire_listes().get(nom, []))
        if not contenu:
            return f"Ta liste de {nom} est déjà vide."

        def vider(chemin=FICHIER_LISTE):
            try:
                with _verrou_liste:
                    listes = _lire_listes()
                    if chemin != FICHIER_LISTE or listes.get(nom, []) != contenu:
                        return "La liste a changé entre-temps. Je n'ai rien effacé."
                    listes[nom] = []
                    _ecrire_listes(listes)
            except (ListeIllisible, OSError):
                return "Je n'ai pas pu vider la liste."
            return f"Ta liste de {nom} est vide."
        jarvis_commandes.demander_confirmation(vider)                 # 2.23 (n° 159)
        n = len(contenu)
        return (f"Il y a {n} article{'s' if n > 1 else ''} sur ta liste de {nom} : je {'les efface tous' if n > 1 else 'l' + chr(39) + 'efface'} ? "
                "Dis oui pour confirmer.")
    # Lire (aussi quand « lis-moi » est mal entendu : « lit moins la liste », « Limois, la liste »)
    m = (re.search(r"\b(?:lis|lire|relis|dis-moi|donne-moi|qu'est-ce qu'il y a|qu'y a-t-il|quoi|c'est quoi|rappelle-moi)\b.*?"
                   + _NOM_LISTE, t)
         or re.fullmatch(r"\W*(?:jarvis\W+)?(?:[a-zàâäçéèêëîïôöùûüœ-]+[\s,]+){0,2}(?:la |ma )liste"
                         r"(?P<quelle> (?:de|des) (?:courses|tâches|taches))?\W*", t))
    if m:
        nom = _liste_visee(m)
        liste = _lire_listes().get(nom, [])
        if not liste:
            return f"Ta liste de {nom} est vide."
        return f"Sur ta liste de {nom} : {_enumerer(liste)}."
    return None


# ---------- Aide ----------

# 08/12/2026 (bilan des conversations) : « qu'est ce que tu sais faire » (sans trait d'union) n'était pas reconnu.
_AIDE = re.compile(r"\b(qu'?est[- ]?ce que tu (?:sais|peux) faire|que sais[- ]tu faire|tu sais faire quoi|"
                   r"que peux[- ]tu faire|tu peux faire quoi|quelles sont tes (?:commandes|fonctions|capacit[ée]s)|"
                   r"liste de tes commandes|comment (?:on |je )?t'utiliser|à quoi tu sers|a quoi tu sers|"
                   r"tu fais quoi comme (?:trucs?|choses?)|qu'est[- ]ce que tu fais comme (?:trucs?|choses?))\b")


def _claude_installe():
    """Vrai si Claude Code est installé sur ce PC (sans lui, certaines demandes ne peuvent pas être traitées)."""
    try:
        import jarvis_claude_reglages          # le même test que celui de Jarvis (~\\.local\\bin\\claude.exe)
        return bool(jarvis_claude_reglages.installe())
    except Exception:
        return False


def commande_aide(t, claude=None):
    if not _AIDE.search(t.replace("’", "'")):
        return None
    relie = _claude_installe() if claude is None else claude
    parties = [
        "Je réponds tout de suite à l'heure, la météo, les calculs et les conversions. ",
        "Je lance un dé ou une pièce, je donne les dates et les fêtes, le lever du soleil, la lune, "
        "et des infos sur ton PC comme la batterie ou l'espace disque. Je peux aussi te raconter une blague. ",
        "Je gère les minuteurs, les rappels, même répétés comme « tous les lundis à 20 heures », "
        "le réveil, le chronomètre et ta liste de courses. ",
        "J'ouvre et je ferme les applications, je place les fenêtres, je règle le son, "
        "je mets de la musique sur YouTube, et je fais les raccourcis comme copier ou coller. ",
        ("Je peux aussi lire ou résumer un texte que tu as copié, et regarder ton écran. " if relie
         else "Je peux aussi lire un texte que tu as copié. "),
        ("Dis « active le mode nuit » pour que je réponde par écrit, ou « active le mode enfant » "
         "pour les vidéos YouTube Kids, les quiz, les devinettes et les longues histoires. " if relie
         else "Dis « active le mode nuit » pour que je réponde par écrit, ou « active le mode enfant » "
              "pour les vidéos YouTube Kids. "),
        ("Je te donne l'heure dans une autre ville, les alertes météo, une recette étape par étape, "
         "les anniversaires de tes proches, et je rouvre ton dernier téléchargement ou tes onglets. " if relie
         else "Je te donne l'heure dans une autre ville, les alertes météo, "
              "les anniversaires de tes proches, et je rouvre ton dernier téléchargement ou tes onglets. "),
        "Il y a aussi le mode cinéma et le mode invité. ",
        ("Pour la famille : les profils, le calendrier, les messages, le quiz, les devoirs et le défi du jour. " if relie
         else "Pour la famille : les profils, le calendrier et les messages. "),
        "Je connais aussi le prix des carburants près de chez toi, les vacances scolaires, les jours fériés, "
        "l'éphéméride du jour, et je te rappelle quelle poubelle sortir. ",
        "Avec la Freebox : qui t'a appelé, l'état d'Internet, les appareils connectés et un Wi-Fi invité avec "
        "son QR code. Je pilote aussi la télé et l'Apple TV, je regarde l'encre de l'imprimante, je lis ton "
        "agenda (Google, Outlook, iCloud : dis « relie mon agenda »), et je lis ou j'envoie tes mails après ton accord (dis « relie mes mails »). ",
        "Tu peux aussi créer tes routines (dis « crée une routine » : par exemple mode travail pour ouvrir plusieurs choses d'un coup) "
        "et me demander « qu'est-ce que j'ai manqué ? » pour tes notifications. ",
        "Tu peux aussi régler ma façon de te parler : plus bref, plus détaillé, plus ou moins d'humour. ",
        "Et dis « ouvre les réglages » pour tout régler, avec l'aide complète. ",
        ("Pour tout le reste, pose-moi simplement ta question : je la confie à Claude." if relie
         else "Claude n'est pas relié à ce PC : avec lui, je répondrais aussi à n'importe quelle question, "
              "je résumerais une page et j'écrirais des textes. Dis « premiers pas » pour savoir comment l'ajouter."),
    ]
    return "".join(parties)


# ---------- Clavier ----------

class _CLAVIER(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.c_size_t)]


class _SOURIS(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.c_size_t)]


class _UNION(ctypes.Union):
    _fields_ = [("clavier", _CLAVIER), ("souris", _SOURIS)]


class _ENTREE(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("u", _UNION)]


CTRL, MAJ, ALT = 0x11, 0x10, 0x12
_ETENDUES = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E}   # flèches, Page préc./suiv., Début, Fin


def touches(*codes, repetitions=1):
    """Appuie ensemble sur les touches données (ex. CTRL, 0x43 = Ctrl+C), puis les relâche."""
    sequence = []
    for _ in range(repetitions):
        sequence += [(c, 0) for c in codes] + [(c, 2) for c in reversed(codes)]
    entrees = (_ENTREE * len(sequence))()
    for i, (code, drapeau) in enumerate(sequence):
        entrees[i].type = 1
        entrees[i].u.clavier = _CLAVIER(code, 0, drapeau | (1 if code in _ETENDUES else 0), 0, 0)
    return ctypes.windll.user32.SendInput(len(entrees), entrees, ctypes.sizeof(_ENTREE))


def _plus_tard(*codes, repetitions=1):
    """La touche part 0,3 s plus tard : le temps que Jarvis ait fini d'écouter, la bonne fenêtre reste au premier plan."""
    threading.Timer(0.3, touches, args=codes, kwargs={"repetitions": repetitions}).start()


_RACCOURCIS = [
    # zoom avec le pavé numérique (+, -, 0) : marche quelle que soit la disposition du clavier (AZERTY, QWERTY...)
    (r"(?:fais un |fait un )?zoom(?:e)? (?:avant|plus)|zoome|agrandis (?:le texte|la page|l'écran)|zoom in", (CTRL, 0x6B), "Zoom avant."),
    (r"(?:fais un |fait un )?zoom(?:e)? (?:arrière|arriere|moins)|dézoome?|dezoome?|rapetisse (?:le texte|la page)|zoom out",
     (CTRL, 0x6D), "Zoom arrière."),
    (r"zoom normal|(?:remets le |remet le )?zoom (?:à|a) cent|taille normale|réinitialise le zoom", (CTRL, 0x60), "Zoom normal."),
    (r"(?:copie|copier|copies)(?: ça| ca| ceci| le texte| la sélection| la selection| tout)?", (CTRL, 0x43), "Copié."),
    (r"(?:colle|coller|colles)(?: ça| ca| ici| le texte)?", (CTRL, 0x56), "Collé."),
    (r"(?:coupe|couper)(?: le texte| la sélection| la selection)", (CTRL, 0x58), "Coupé."),
    # 2.17 : « annule ça » seul ne désigne rien (voir commande_raccourci) : il n'envoie plus Contrôle Z à la fenêtre devant
    (r"(?:annule|annuler)(?: la dernière action| la derniere action| la frappe| ce que j'ai fait)|"
     r"(?:fais )?(?:contrôle|controle|ctrl) z", (CTRL, 0x5A), "Annulé."),
    (r"(?:refais|refaire|rétablis|retablis)(?: ça| ca| la dernière action)?|(?:fais )?(?:contrôle|controle|ctrl) y",
     (CTRL, 0x59), "Je refais."),
    (r"(?:enregistre|enregistrer|sauvegarde|sauvegarder)(?: ça| ca| le fichier| le document| mon travail)?",
     (CTRL, 0x53), "Enregistré."),
    (r"(?:sélectionne|selectionne|sélectionner) tout(?: le texte)?|tout sélectionner|tout selectionner",
     (CTRL, 0x41), "Tout est sélectionné."),
    (r"(?:imprime|imprimer)(?: ça| ca| la page| le document)?", (CTRL, 0x50), "J'ouvre l'impression."),
    (r"(?:ouvre )?(?:un )?nouvel onglet", (CTRL, 0x54), "Nouvel onglet."),
    (r"ferme (?:l'onglet|cet onglet|l'onglet actuel)", (CTRL, 0x57), "Onglet fermé."),
    (r"(?:rouvre|réouvre|rouvrir) (?:l'onglet|le dernier onglet)(?: fermé)?", (CTRL, MAJ, 0x54), "Onglet rouvert."),
    (r"onglet suivant", (CTRL, 0x09), "Onglet suivant."),
    (r"onglet précédent|onglet precedent", (CTRL, MAJ, 0x09), "Onglet précédent."),
    (r"(?:actualise|rafraîchis|rafraichis|recharge)(?: la page| ça)?", (0x74,), "J'actualise."),
]


_RESTAURER_ONGLET = re.compile(
    r"(?:jarvis[ ,]+)?(?:(?:tu peux|peux[- ]tu|pourrais[- ]tu|vous pouvez|pouvez[- ]vous) )?"
    r"(?:r[ée]?ouvr(?:e|ez|ir)|restaur(?:e|ez|er)|r[ée]tabli(?:s|ssez|r))"
    r"(?:[- ]moi)? (?:l'|le dernier |mon dernier |cet )onglet"
    r"(?: (?:que (?:je viens de fermer|j'ai ferm[ée])|ferm[ée])(?: (?:par erreur|par accident|[àa] l'instant))?)?"
    r"(?: s'il (?:te|vous) pla[iî]t)?", re.I)


_A_DIRE = {"Copié.": "J'ai demandé de copier.", "Collé.": "J'ai demandé de coller.", "Coupé.": "J'ai demandé de couper.",
           "Enregistré.": "J'ai demandé d'enregistrer.", "Annulé.": "J'ai demandé d'annuler.", "Onglet rouvert.": "J'ai demandé de rouvrir l'onglet."}
_AVEC_ONGLETS = {"notepad", "explorer", "windowsterminal", "code", "notepad++"}     # d'autres programmes à onglets


def _devant():
    """(fenêtre, programme) de la fenêtre au premier plan ; programme None : c'est Jarvis lui-même."""
    import jarvis_fenetres, jarvis_web
    h = _premiere_fenetre()
    if h and jarvis_fenetres._programme(h) is None:
        return h, None
    return h, (jarvis_web._programme_actif() or "").lower()


def _derniere_fenetre():
    """La fenêtre utilisée juste avant Jarvis : (fenêtre, programme), ou (None, "")."""
    import jarvis_fenetres
    return next(((h, (p or "").lower()) for h, _, p in jarvis_fenetres.fenetres() if not jarvis_fenetres.user32.IsIconic(h)), (None, ""))


def _raccourci_sur(codes, reponse):
    """2.23 (n° 87, 98, 160, 316) : la touche ne part que vers la bonne fenêtre, et Jarvis ne dit « fait » que s'il l'a constaté.
    Avant, « ferme l'onglet » pouvait fermer un document, et « Onglet fermé » était dit sans rien contrôler."""
    import jarvis_fenetres, jarvis_web
    touche = codes[-1]
    onglet, page = touche in (0x54, 0x57, 0x09), touche == 0x74
    h, programme = _devant()
    if onglet or page:
        def convient(p):
            return p in jarvis_web.NAVIGATEURS or (touche in (0x54, 0x09) and p in _AVEC_ONGLETS)
        if not convient(programme):
            autre, son = _derniere_fenetre() if programme is None else (None, "")
            if not (autre and convient(son)) and touche != 0x57:      # un navigateur ouvert derrière : jamais pour fermer
                autre = next((x for x, _, p in jarvis_fenetres.fenetres() if (p or "").lower() in jarvis_web.NAVIGATEURS), None)
            elif not convient(son):
                autre = None
            if not autre:
                if reponse == "Nouvel onglet.":
                    lance = jarvis_web.lancer_navigateur()
                    return f"Aucun navigateur n'était ouvert : j'ouvre {lance}." if lance else "Je ne trouve aucun navigateur sur ce PC."
                return ("La fenêtre devant n'est pas un navigateur : je ne ferme pas d'onglet, pour ne rien te faire perdre." if touche == 0x57 else
                        "Je ne vois aucun navigateur ouvert. Je n'ai rien envoyé.")
            jarvis_fenetres.premier_plan(autre)
            if jarvis_fenetres._constate(lambda: _premiere_fenetre() == autre) is not True:
                return "Je n'ai pas pu mettre le navigateur devant. Je n'ai rien envoyé."
            h = autre
        avant = jarvis_fenetres._texte(h)
        if touches(*codes) != 2 * len(codes):
            return "Je n'ai pas pu envoyer la commande au navigateur."
        if page:
            return reponse
        change = jarvis_fenetres._constate(lambda: not jarvis_fenetres.user32.IsWindow(h) or jarvis_fenetres._texte(h) != avant)
        if change:
            return reponse
        return {"Nouvel onglet.": "J'ai demandé un nouvel onglet.", "Onglet fermé.": "J'ai demandé de fermer l'onglet, mais je n'ai vu aucun changement."}.get(
            reponse, "Je l'ai demandé, mais je n'ai vu aucun changement : il n'y a peut-être qu'un seul onglet.")
    if not h and "Zoom" in reponse:                   # 2.23 (n° 85) : rien d'ouvert, rien à agrandir
        return "Je ne vois aucune fenêtre ouverte. Je n'ai rien envoyé."
    if programme is None:
        return "Je ne sais pas à quelle fenêtre l'envoyer. Clique dans la fenêtre voulue, puis redis-le-moi à la voix."
    _plus_tard(*codes)
    return _A_DIRE.get(reponse, reponse)


def _premiere_fenetre():
    return ctypes.windll.user32.GetForegroundWindow()


def restaurer_onglet(t):
    """Limiter le raccourci de restauration au navigateur qui a le focus."""
    if not _RESTAURER_ONGLET.fullmatch(t.replace("’", "'").strip(" .?!")):
        return None
    import jarvis_web, jarvis_enfant, jarvis_extras
    if jarvis_enfant.actif() or jarvis_extras.invite():
        return "Je ne peux pas restaurer l'historique du navigateur avec ce profil."
    fenetre = _premiere_fenetre()
    if not fenetre or not jarvis_web.navigateur_actif() or fenetre != _premiere_fenetre():
        return "Il faut mettre le navigateur au premier plan pour restaurer le dernier onglet."
    if touches(CTRL, MAJ, 0x54) != 6:
        return "Je n'ai pas pu envoyer la commande de restauration au navigateur."
    return "J'ai demandé au navigateur de restaurer le dernier onglet fermé."


def commande_raccourci(t):
    phrase = _motif_fixe(r"^\W*(?:jarvis\W+)?").sub("", t.replace("’", "'")).strip(" .!?")
    # Les références déjà résolues par le contexte ont ici une cible explicite.
    # Sans cible, ne jamais couper arbitrairement la sélection Windows.
    if _motif_fixe(r"couper?(?: ça| ca| cela)?").fullmatch(phrase):
        return "Que faut-il couper ? Le son, le micro ou la sélection ?"
    restauration = restaurer_onglet(phrase)
    if restauration:
        return restauration
    # 2.17 (objectif 3) : « annule ça » sans cible : ma dernière action, ou la dernière frappe dans la fenêtre devant ?
    # Aucune touche n'est envoyée au hasard ; « contrôle Z » et « annule la frappe » restent des ordres directs.
    if _motif_fixe(r"(?:annule|annuler)[rz]? (?:ça|ca|cela)").fullmatch(phrase):
        try:
            import jarvis_permissions
            mienne = jarvis_permissions.annulable()
        except Exception:
            mienne = False
        if mienne:
            return ("Annuler quoi ? Pour défaire ma dernière action, dis « annule ta dernière action » ; pour défaire ta dernière "
                    "frappe dans la fenêtre devant, dis « contrôle Z ». Je n'ai rien envoyé.")
        return ("Je n'ai rien en cours à annuler. Pour défaire ta dernière frappe dans la fenêtre devant, dis « contrôle Z ». "
                "Je n'ai rien envoyé.")
    for motif, codes, reponse in _RACCOURCIS:
        if re.fullmatch(motif, phrase):
            return _raccourci_sur(codes, reponse)
    return None


def _fenetre_active():
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    n = user32.GetWindowTextLengthW(hwnd)
    tampon = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, tampon, n + 1)
    return tampon.value


def commande_avance(t):
    """« avance de 30 secondes », « recule d'une minute » dans la vidéo ou la musique de la fenêtre active."""
    t = t.replace("’", "'")
    # « avance » est souvent mal entendu : « avant de », « à vent de », « six de », « va de »...
    t = re.sub(r"^\W*(?:jarvis\W+)?(?:avant|à vent|a vent|avant ce|six|cie|va|vas|avancé|avancez|avances)"
               r"(?=\s+(?:de |d')\s*\S+\s+(?:secondes?|minutes?)\b)", "avance", t)
    t = _motif_fixe(r"^\W*(?:jarvis\W+)?(?:recul|reculent|reculez|reculé|recules|requiert)(?=\s+(?:de |d'))").sub("recule", t)
    m = re.match(r"^\W*(?:jarvis\W+)?(?P<sens>avance|avancer|recule|reculer|reviens|revenir|retourne)"
                 r"(?: la vidéo| la video| la musique| le film)?(?: en arrière| en avant)?\s+(?:de |d')\s*(?P<duree>.+?)\W*$", t)
    if not m:
        # 2.17 : « reviens 30 secondes en arrière (dans la vidéo) », « va deux minutes en avant » : la durée avant le sens
        m2 = re.match(r"^\W*(?:jarvis\W+)?(?:reviens|revenir|retourne|recule|reculer|va|vas|avance|avancer)\s+"
                      r"(?P<duree>(?:\S+\s+){0,2}?(?:secondes?|minutes?))\s+(?P<sens>en arrière|en arriere|en avant)"
                      r"(?:\s+(?:dans|sur) (?:la |le )?(?:vidéo|video|musique|film|chanson))?\W*$", t)
        if m2:                                    # réécrit en « recule de 30 secondes », la forme déjà connue
            t = ("recule" if "arri" in m2.group("sens") else "avance") + " de " + m2.group("duree")
            m = _motif_fixe(r"^(?P<sens>avance|recule) de (?P<duree>.+)$").match(t)
    if not m:
        # « de 30 secondes » tout seul (le verbe s'est perdu) : on avance, si une vidéo est au premier plan
        m = _motif_fixe(r"^\W*(?:jarvis\W+)?(?P<sens>)(?:de |d')\s*(?P<duree>\S+\s+(?:secondes?|minutes?))\W*$").match(t)
        if not m or not _motif_fixe(r"youtube|netflix|vlc|lecteur|film|vidéo|video|prime video|disney").search(_fenetre_active().lower()):
            return None
    mots = _decouper(m.group("duree"))
    if mots and mots[0] in ("une", "un") and len(mots) == 2:
        valeur, j = 1, 1
    else:
        valeur, j = _lire_nombre(mots, 0)
    if valeur is None or j >= len(mots):
        return None
    unite = mots[j]
    secondes = valeur * (60 if unite.startswith("minute") else 1 if unite.startswith("seconde") else 0)
    if not secondes:
        return None
    en_arriere = m.group("sens").startswith(("recul", "revien", "reven", "retourn"))
    try:
        import jarvis_navigateur_voix
        jarvis_navigateur_voix._navigateur_devant()    # 2.23 : si c'est Jarvis qui est devant, le navigateur d'avant repasse devant
    except Exception as erreur:
        print("Avance :", type(erreur).__name__, erreur)
    import jarvis_musique
    if not _motif_fixe(r"vlc|lecteur|film|netflix|prime video|disney|media player|mpv|plex").search(_fenetre_active().lower()) \
            and jarvis_musique.lectures() == []:       # 2.23 : rien n'est lancé : ne pas dire que c'est fait
        return "Aucune vidéo n'est lancée : je n'ai rien changé."
    if "youtube" in _fenetre_active().lower():
        # Sur YouTube, J et L reculent ou avancent de 10 secondes, les flèches de 5 secondes
        dizaines, reste = divmod(int(secondes), 10)
        cinq = round(reste / 5) if dizaines else max(1, round(reste / 5))

        def appuyer():
            if dizaines:
                touches(0x4A if en_arriere else 0x4C, repetitions=dizaines)
            if cinq:
                touches(0x25 if en_arriere else 0x27, repetitions=cinq)
        threading.Timer(0.3, appuyer).start()
    else:
        # Ailleurs, les flèches gauche et droite : 5 secondes dans la plupart des lecteurs (YouTube, Netflix...)
        _plus_tard(0x25 if en_arriere else 0x27, repetitions=max(1, round(secondes / 5)))
    duree = _duree_chrono(secondes)
    duree = "d'une minute" if duree == "1 minute" else "de " + duree        # « je recule d'une minute »
    return ("Je recule " if en_arriere else "J'avance ") + duree + "."


# ---------- 2.17 (objectif 2) : revenir sur un passage sans dire de durée ----------
# « Je n'ai pas entendu le passage précédent », « j'ai raté ce qu'il a dit », « reviens un peu en arrière » : l'intention
# est de réécouter, la durée est implicite (10 s, comme la touche J de YouTube). (« Remets au début » : jarvis_demandes.)
# Seulement si une vidéo ou une musique est au premier plan : sinon la phrase reste pour le reste de Jarvis (« répète »).
_LECTEUR = r"youtube|netflix|vlc|lecteur|film|vidéo|video|prime video|disney|twitch|spotify|deezer|crunchyroll|molotov|canal"
_PASSAGE = re.compile(
    r"\b(?:(?:j'ai|on a|je n'ai|j'ai pas|on n'a|on a pas)\s+(?:pas\s+)?(?:bien\s+)?(?:entendu|compris|suivi|capté|capte|raté|rate|loupé|loupe)"
    r"(?:\s+(?:le|ce|la|cette|les|ces)\s+(?:passage|phrase|réplique|replique|moment|bout|scène|scene|dialogue|explication)s?"
    r"|\s+ce qu(?:'il|'elle|'ils|'elles|'on)\s+(?:a|ont|vient de|viennent de)\s+\w+))"
    r"|\b(?:remets|remet|rejoue|rejouer|repasse|repasser|réécoute|reecoute)(?:-moi| moi|-le| le)?\s+(?:le|ce|la|cette)\s+"
    r"(?:passage|phrase|réplique|replique|moment|bout|scène|scene)"
    r"|\b(?:reviens|revenir|retourne|recule|reculer|rembobine|rembobiner)\s+(?:un\s+)?(?:peu|petit peu|légèrement|legerement)"
    r"(?:\s+en arrière|\s+en arriere)?\b(?!\s+plus tard)"
    r"|\b(?:rembobine|rembobiner)\b(?!\s+(?:de|d'))", re.I)
_PASSAGE_PRECEDENT = re.compile(r"\b(?:précédent|precedent|d'avant|juste avant|d'il y a un instant)\b", re.I)
def commande_passage(t):
    t = (t or "").replace("'", "'")
    fenetre = _fenetre_active().lower()
    if not re.search(_LECTEUR, fenetre):
        return None
    if _PASSAGE.search(t):
        # « le passage précédent » : un peu plus loin (20 s) ; sinon 10 s. On passe par commande_avance (mêmes touches,
        # même cas YouTube) pour ne pas refaire la mécanique.
        secondes = 20 if _PASSAGE_PRECEDENT.search(t) else 10
        return commande_avance(f"recule de {secondes} secondes")
    return None


# ---------- Volume d'une seule application ----------

_ALIAS_APPLIS = {"chrome": "chrome", "google chrome": "chrome", "google": "@navigateur", "edge": "msedge",
                 "microsoft edge": "msedge", "firefox": "firefox", "spotify": "spotify", "discord": "discord",
                 "vlc": "vlc", "teams": "ms-teams", "steam": "steam", "deezer": "deezer", "opera": "opera",
                 "brave": "brave", "netflix": "netflix", "youtube": "@navigateur", "le navigateur": "@navigateur",
                 "navigateur": "@navigateur", "internet": "@navigateur", "cet onglet": "@navigateur", "l'onglet": "@navigateur",
                 "onglet": "@navigateur", "l'onglet actuel": "@navigateur", "cette vidéo": "@navigateur", "cette page": "@navigateur", "jeu": "", "whatsapp": "whatsapp", "zoom": "zoom", "skype": "skype"}


def _sessions_son():
    from pycaw.pycaw import AudioUtilities
    sessions = []
    for session in AudioUtilities.GetAllSessions():
        try:
            if session.Process:
                sessions.append((session.Process.name().lower().removesuffix(".exe"), session))
        except Exception:
            continue
    return sessions


_PART_VOLUME = re.compile(
    r"(?P<base>.+?)\s+(?P<lien>d'|de |[àa] |au |aux )?(?:la |un )?"
    r"(?P<part>moiti[ée]|mi[- ](?:volume|hauteur)|quart|trois[- ]quarts?)[.!? ]*$")
_SENS_VOLUME = re.compile(
    r"^\W*(?:jarvis\W+)?(?P<verbe>baisse|baisser|diminue|diminuer|monte|monter|augmente|augmenter|"
    r"mets|met|règle|regle|passe)(?:[- ]moi)?\s+(?:le |ton |du |la )?(?:son|volume|musique|vidéo|video|chanson|film)\b")


def part_volume(t):
    """Séparer la cible de la quantité. Une variation porte sur le niveau actuel."""
    sens = _SENS_VOLUME.match(t)
    if not sens:
        return t, None
    m = _PART_VOLUME.fullmatch(t.replace("’", "'"))
    if not m:
        return t, None
    part = m["part"]
    pourcent = 75 if part.startswith("trois") else 25 if part == "quart" else 50
    if m["lien"] in ("de ", "d'"):
        if sens["verbe"].startswith(("baiss", "diminu")):
            return m["base"], (-1, pourcent)
        if sens["verbe"].startswith(("mont", "augment")):
            return m["base"], (1, pourcent)
        return t, None
    return m["base"], (0, pourcent)


def niveau_fraction(actuel, part):
    sens, pourcent = part
    if not sens:
        return pourcent
    return min(100, max(0, round(actuel * (100 + sens * pourcent) / 100)))


_CIBLE_PC = re.compile(
    r"\b(son|volume) (?:du |de (?:mon |cet |ce |l['’])?|sur (?:mon |le |cet |ce |l['’])?)"
    r"(?:pc|ordinateur|ordi|syst[èe]me|windows)(?: portable)?"
    r"(?: (de|à|a|sur) ([\w -]+?)(?:\s*(?:points?|crans?|%|pour ?cents?))?)?[.!?]*$", re.I)


def volume_pc(t):
    """Sépare la cible PC du niveau avant toute recherche de session audio."""
    m = _CIBLE_PC.search(t)
    if not m:
        return None
    niveau = ""
    if m[2]:
        from jarvis_reprise import _chiffres
        n = _chiffres(m[3].strip()).strip()
        if not re.fullmatch(r"\d{1,3}", n):
            return None
        niveau = " " + m[2] + " " + n
    debut = re.sub(r"\b(baisse|monte|augmente|diminue)z\b", r"\1", t[:m.start()])
    return debut + m[1] + niveau


def commande_volume_appli(t):
    if volume_pc(t) is not None:
        return None
    t, part = part_volume(t)
    m = re.search(r"\b(?:son|volume)\s+(?:de |du |d'|des |sur )(?:l'application |l'appli |la fenêtre )?(?P<appli>.+?)"
                  r"(?:\s+(?:à|a|sur)\s+(?P<niveau>\S+)(?: pour cent| %)?)?\W*$", t.replace("’", "'"))
    if not m:
        return None
    appli = m.group("appli").strip()
    appli = _motif_fixe(r"^(?:le |la |les )").sub("", appli)
    if appli in ("pc", "l'ordinateur", "ordinateur", "ordi", "système", "systeme", "base", "fond"):
        return None
    if _motif_fixe(r"^(?:t[ée]l[ée]\w*|tv|television|player|freebox)\b").match(appli):
        return None                          # 2.14 : « le volume du téléviseur » : la télé, pas une application
    try:                                     # 2.14 : « monte le son de cinq » : un nombre, pas une application
        import jarvis_reprise
        nombre = jarvis_reprise._chiffres(appli)
    except Exception:
        nombre = appli
    if _motif_fixe(r"\d+(?:[.,]\d+)?\s*(?:%|pour ?cents?|points?|crans?|fois|niveaux?)?").fullmatch(nombre.strip()):
        return None
    sessions = _sessions_son()
    cible = _ALIAS_APPLIS.get(appli, appli.replace(" ", ""))
    noms = sorted({n for n, _ in sessions})
    if cible == "@navigateur":
        # le navigateur qui joue du son, celui de Windows en priorité
        import jarvis_web
        defaut = jarvis_web.navigateur_par_defaut()["programme"]
        cible = next((p for p in [defaut] + list(jarvis_web.NAVIGATEURS) if p in noms), defaut)
        if _motif_fixe(r"onglet|cette (?:vidéo|page)").search(appli):
            appli = jarvis_web.nom_navigateur(cible) + " (tous ses onglets)" if cible in noms else "le navigateur"
    if cible not in noms:
        proches = difflib.get_close_matches(cible, noms, n=1, cutoff=0.6)
        if not proches:
            proches = [n for n in noms if cible and (cible in n or n in cible)][:1]
        if not proches:
            return f"{appli.capitalize()} ne joue aucun son en ce moment."
        cible = proches[0]
    volumes = [s.SimpleAudioVolume for n, s in sessions if n == cible]
    actuel = round(volumes[0].GetMasterVolume() * 100)
    pas = 15
    niveau = niveau_fraction(actuel, part) if part else None
    if m.group("niveau"):
        valeur, _ = _lire_nombre(_decouper(m.group("niveau")), 0)
        if valeur is not None:
            niveau = max(0, min(100, int(valeur)))
    if _motif_fixe(r"\b(coupe|couper|sourdine|muet|mute)\b").search(t):
        for v in volumes:
            v.SetMute(1, None)
        return f"Le son de {appli} est coupé."
    if _motif_fixe(r"\b(remets|remet|réactive|rétablis|rallume)\b").search(t) and niveau is None:
        for v in volumes:
            v.SetMute(0, None)
        return f"Le son de {appli} est remis."
    if niveau is None:
        if _motif_fixe(r"\b(monte|monter|augmente|augmenter|plus fort)\b").search(t):
            niveau = min(100, actuel + pas)
        elif _motif_fixe(r"\b(baisse|baisser|diminue|diminuer|moins fort)\b").search(t):
            niveau = max(0, actuel - pas)
        elif _motif_fixe(r"\b(quel|combien)\b").search(t):
            return f"Le son de {appli} est à {actuel} pour cent."
        else:
            return None
    for v in volumes:
        v.SetMute(0, None)
        v.SetMasterVolume(niveau / 100, None)
    return f"Son de {appli} à {niveau} pour cent."


# ---------- Mode sombre ou clair de Windows ----------

def commande_theme(t):
    m = _motif_fixe(r"\b(?:mode|thème|theme)\s+(?P<quoi>sombre|clair|noir|blanc|foncé|fonce)\b").search(t)
    if not m:
        return None
    sombre = m.group("quoi") in ("sombre", "noir", "foncé", "fonce")
    import winreg
    import jarvis_nature
    cle = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
    sens = jarvis_nature.sens_mode(t)
    if sens == "rien":
        return "D'accord, je ne change rien."
    if sens == "question":
        dit = "sombre" if sombre else "clair"
        if _motif_fixe(r"\b(?:comment|c'est quoi|qu'est|à quoi|a quoi|explique|sert)\b").search(t):
            return f"Le mode {dit} change les couleurs de Windows et des logiciels. Pour le mettre, dis « mets le mode {dit} »."
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle) as k:
                est_sombre = not winreg.QueryValueEx(k, "AppsUseLightTheme")[0]
        except OSError:
            est_sombre = False                               # valeur absente : Windows est en clair
        return f"Windows est en mode {'sombre' if est_sombre else 'clair'}. Je n'ai rien changé."
    if sens == "couper":
        sombre = not sombre
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, cle, 0, winreg.KEY_SET_VALUE) as k:
        for nom in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(k, nom, 0, winreg.REG_DWORD, 0 if sombre else 1)
    def prevenir():                               # prévient Windows et les applications du changement
        resultat = ctypes.c_size_t()
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 0x0002, 1000,
                                                 ctypes.byref(resultat))
    # 2.22 : à part, car Windows attend chaque fenêtre figée l'une après l'autre (réponse en 29 s chez un utilisateur)
    __import__("threading").Thread(target=prevenir, daemon=True, name="theme-windows").start()
    return "Mode sombre activé." if sombre else "Mode clair activé."


def rapide(t):
    """Vrai pour une commande pratique comprise sans la retranscription précise (Whisper) : environ 2 s de gagnées."""
    phrase = _motif_fixe(r"^\W*(?:jarvis\W+)?").sub("", t.replace("’", "'")).strip(" .!?")
    return (any(re.fullmatch(motif, phrase) for motif, _, _ in _RACCOURCIS)
            or bool(_motif_fixe(r"\b(chrono|chronomètre)\b").search(t)) or bool(_AIDE.search(t))
            or bool(_motif_fixe(r"\b(?:mode|thème|theme)\s+(?:sombre|clair)\b").search(t)))


def liste_parmi(textes):
    """Ajout à une liste : Whisper invente parfois des mots (« du ping » pour « du pain ») alors que Vosk, qui ne
    connaît que de vrais mots français, a bien entendu. Si les deux versions sont comprises, celle de Vosk (la
    dernière) est retenue ; sinon, la première comprise."""
    textes = [x.lower().replace("’", "'").strip(" .!?") for x in textes if x]
    analyses = [commande_liste_essai(x) for x in textes]
    if len(textes) < 2 or not all(analyses):
        return None
    # Chaque élément : la version qui ressemble le plus à une course courante, sinon celle de Vosk (la dernière)
    morceaux = [[e.strip(" ,.") for e in re.split(r",| et ", a.group("quoi")) if e.strip(" ,.")] for a in analyses]
    if len({len(m) for m in morceaux}) == 1:
        choisis = []
        for versions in zip(*morceaux):
            notes = [_connu(v) for v in versions]
            meilleur = max(range(len(versions)), key=lambda i: (notes[i][1], i))
            choisis.append(notes[meilleur][0] if notes[meilleur][1] else versions[-1])
        quelle = analyses[-1].group("quelle") or ""
        return commande_liste(f"ajoute {', '.join(choisis)} à la liste{quelle}")
    return commande_liste(textes[-1])


def commande_liste_essai(t):
    """L'analyse d'un ajout à une liste (sans rien écrire), ou None."""
    t = t.lower().replace("’", "'").strip(" .!?")
    return re.match(r"^\W*(?:jarvis\W+)?(?:ajoutes?|ajouter|ajout|rajoutes?|rajouter|mets|mettre|inscris|note)\s+(?P<quoi>.+?)\s+"
                    r"(?:à|a|sur|dans)\s+" + _NOM_LISTE + r"\W*$", t)
