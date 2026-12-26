# -*- coding: utf-8 -*-
"""
JARVIS - préparation du texte avant la voix (1.74, priorité 4 : une voix plus naturelle sans charge processeur).

La voix lit ce qu'on lui donne, mot à mot. Une réponse de Claude ou une page web contient souvent des choses qu'on ne
prononce pas : adresses de sites, émojis, symboles, tirets longs, numéros de téléphone en bloc... Cette fonction ne
change QUE le texte envoyé à la synthèse : ce qui s'affiche à l'écran reste tel quel. Rien de lourd : quelques
remplacements de texte, pas de second moteur de voix.

  « https://www.lemonde.fr/economie/article-12345 »  →  « lemonde.fr »
  « 21°C », « 80 km/h », « 12,5 % », « 30 € », « n° 5 »  →  « 21 degrés », « 80 kilomètres-heure », « 12,5 pour cent »…
  « 0612345678 »  →  « 06 12 34 56 78 »      « 😀 », « ✅ »  →  (rien)
  « — », « - », « * », « _ »  →  une pause naturelle (virgule)
"""
import re

_EMOJIS = re.compile("[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\U0000FE00-\U0000FE0F\U0000200D"
                     "\U000020E3\U0001F1E6-\U0001F1FF]+")
_URL = re.compile(r"\b(?:https?://|www\.)([^\s/<>\"')\]]+)([^\s<>\"')\]]*)", re.I)
_MAIL = re.compile(r"\b[\w.+-]+@([\w-]+(?:\.[\w-]+)+)\b")
_TEL10 = re.compile(r"(?<![\d,])(?<!\d\.)(0\d)[ .-]?(\d\d)[ .-]?(\d\d)[ .-]?(\d\d)[ .-]?(\d\d)(?!\d|[,.]\d)")
_TEL_INTER = re.compile(r"(?<![\d,])\+33\s?\(?0?\)?\s?([1-9])[ .-]?(\d\d)[ .-]?(\d\d)[ .-]?(\d\d)[ .-]?(\d\d)(?!\d|[,.]\d)")
_NOMBRE = r"(\d+(?:[.,]\d+)?)"
_UNITES = (
    (re.compile(_NOMBRE + r"\s?°\s?C\b"), r"\1 degrés"),
    (re.compile(_NOMBRE + r"\s?°\s?F\b"), r"\1 degrés Fahrenheit"),
    (re.compile(_NOMBRE + r"\s?°(?![A-Za-z])"), r"\1 degrés"),
    (re.compile(_NOMBRE + r"\s?km\s?/\s?h\b", re.I), r"\1 kilomètres-heure"),
    (re.compile(_NOMBRE + r"\s?m\s?/\s?s\b"), r"\1 mètres par seconde"),
    (re.compile(_NOMBRE + r"\s?%"), r"\1 pour cent"),
    (re.compile(_NOMBRE + r"\s?€"), r"\1 euros"),
    (re.compile(r"€\s?" + _NOMBRE), r"\1 euros"),
    (re.compile(_NOMBRE + r"\s?\$"), r"\1 dollars"),
    (re.compile(r"\$\s?" + _NOMBRE), r"\1 dollars"),
    (re.compile(_NOMBRE + r"\s?(?:Go|GB)\b"), r"\1 gigaoctets"),
    (re.compile(_NOMBRE + r"\s?(?:Mo|MB)\b"), r"\1 mégaoctets"),
    (re.compile(_NOMBRE + r"\s?(?:Ko|KB)\b"), r"\1 kilooctets"),
    (re.compile(_NOMBRE + r"\s?GHz\b", re.I), r"\1 gigahertz"),
    (re.compile(_NOMBRE + r"\s?MHz\b", re.I), r"\1 mégahertz"),
    (re.compile(_NOMBRE + r"\s?kWh\b", re.I), r"\1 kilowattheures"),
    (re.compile(_NOMBRE + r"\s?W\b"), r"\1 watts"),
    (re.compile(_NOMBRE + r"\s?kg\b"), r"\1 kilos"),
    (re.compile(_NOMBRE + r"\s?km\b"), r"\1 kilomètres"),
)
_UNITES_2 = tuple((re.compile(_NOMBRE + r"\s?" + u + r"(?![\w²³/])"), v) for u, v in (
    (r"Mbit/s", "mégabits par seconde"), (r"Gbit/s", "gigabits par seconde"), (r"Mo/s", "mégaoctets par seconde"), (r"To", "téraoctets"),
    (r"km²", "kilomètres carrés"), (r"m²", "mètres carrés"), (r"m³", "mètres cubes"), (r"cm", "centimètres"), (r"mm", "millimètres"),
    (r"kW", "kilowatts"), (r"cl", "centilitres"), (r"ml", "millilitres"), (r"mA", "milliampères"), (r"mAh", "milliampères-heure"), (r"V", "volts"), (r"Hz", "hertz")))
_MOIS_COURTS = (("janv", "janvier"), ("févr", "février"), ("juill", "juillet"), ("sept", "septembre"), ("oct", "octobre"), ("nov", "novembre"), ("déc", "décembre"))
_SINGULIER = re.compile(r"(?<![\d,.])((?:0|1)(?:,\d+)?) (euro|dollar|kilo|kilomètre|degré|gigaoctet|mégaoctet|kilooctet|téraoctet|centimètre|millimètre|centilitre|millilitre|watt|kilowatt|volt|kilowattheure)s\b")


def _signes(t):
    """2.23 (n° 241) : le moins d'une température, un score, un petit calcul, un langage de programmation."""
    t = re.sub(r"\bC#", "C dièse", t)
    t = re.sub(r"(?<=\d)\s?[*×]\s?(?=\d)", " fois ", t)
    t = re.sub(r"(?<=\d)\s?<\s?(?=\d)", " plus petit que ", t)
    t = re.sub(r"(?<=\d)\s?>\s?(?=\d)", " plus grand que ", t)
    t = re.sub(r"(?<=\d)\s?=\s?(?=\d)", " égale ", t)
    t = re.sub(r"(?<![\w°])(?<!\d\s)[-−–]\s?(?=\d+(?:[.,]\d+)?\s?(?:°|degr))", "moins ", t)
    t = re.sub(r"(?<![\d\w/-])(\d{1,3})\s[-–]\s(\d{1,3})(?![\d\w/-]|\s?[-–]|\s?(?:°|degr))", r"\1 à \2", t)
    t = re.sub(r"\benv\.\s?(?=\d)", "environ ", t, flags=re.I)
    for court, entier in _MOIS_COURTS:
        t = re.sub(r"(?<=\d )" + court + r"\.", entier, t, flags=re.I)
    return t


_NUMERO = re.compile(r"\bn\s?°\s?(?=\d)", re.I)
_ETC = re.compile(r"\betc\.(?=\s|$)", re.I)


def _site(m):
    """Le nom du site seul ; le point ou la virgule qui terminait la phrase reste."""
    adresse = (m.group(1) + m.group(2)).rstrip()
    fin = adresse[-1] if adresse and adresse[-1] in ".,;:!?" else ""
    hote = re.sub(r"^www\.", "", m.group(1)).rstrip(".,;:!?")
    return hote + fin


def _tel(m):
    return " ".join(m.groups())


def pour_la_voix(texte):
    """Le texte tel qu'il doit être prononcé. Renvoie toujours un texte (jamais d'erreur) ; vide reste vide."""
    if not texte:
        return texte or ""
    try:
        import jarvis_modules
        if not jarvis_modules.actif("parole"):          # module coupé par l'utilisateur : texte lu tel quel
            return str(texte)
    except Exception:
        pass
    try:
        t = str(texte)
        t = _URL.sub(_site, t)
        t = _MAIL.sub(lambda m: "une adresse e-mail chez " + m.group(1), t)
        t = _EMOJIS.sub(" ", t)
        t = _TEL_INTER.sub(lambda m: "plus trente-trois " + " ".join(m.groups()), t)
        t = _TEL10.sub(_tel, t)
        t = _NUMERO.sub("numéro ", t)
        t = _signes(t)
        for motif, mot in _UNITES_2:
            t = motif.sub(lambda m, mot=mot: f"{m[1]} {mot}", t)
        for motif, remplacement in _UNITES:
            t = motif.sub(remplacement, t)
        t = _SINGULIER.sub(r"\1 \2", t)
        t = _ETC.sub("et cetera.", t) if re.search(r"\betc\.\s+\S", t) else _ETC.sub("et cetera", t)
        t = re.sub(r"\s+[–—]\s+|\s*—\s*", ", ", t)           # tirets longs : une pause
        t = re.sub(r"(?<=\s)-(?=\s)", ",", t)                # tiret seul entre deux mots
        t = re.sub(r"[*_#`~|<>]+", " ", t)                   # restes de mise en forme
        t = re.sub(r"\s*&\s*", " et ", t)
        t = re.sub(r"\.{4,}", "…", t)
        t = re.sub(r"([,;:!?])\1+", r"\1", t)
        t = re.sub(r"\s+([,.…])", r"\1", t)
        t = re.sub(r"\s+", " ", t).strip()
        return t or str(texte).strip()
    except Exception:
        return str(texte)
