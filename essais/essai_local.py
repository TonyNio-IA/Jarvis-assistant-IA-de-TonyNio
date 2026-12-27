# -*- coding: utf-8 -*-
"""Essai des commandes locales de jarvis_local.py (phrases à effet de bord exclues)."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, re, sys, tempfile, datetime
sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
sys.stdout.reconfigure(encoding="utf-8")
from types import SimpleNamespace
from unittest.mock import Mock
tentatives = []
def interdire_reseau(evenement, args):
    if evenement in ("socket.connect", "socket.getaddrinfo", "socket.sendto", "socket.gethostbyname"):
        tentatives.append(evenement)
        raise PermissionError("Cet essai doit rester hors ligne")
sys.addaudithook(interdire_reseau)
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp())
import jarvis_commandes as c, jarvis_pratique as p, jarvis_extras as x, jarvis_local as l

tmp = tempfile.mkdtemp()
c.FICHIER_RAPPELS = os.path.join(tmp, "rappels.json")
p.FICHIER_LISTE = os.path.join(tmp, "liste.json")
if hasattr(x, "FICHIER_ANNIVERSAIRES"):
    x.FICHIER_ANNIVERSAIRES = os.path.join(tmp, "anniv.json")

# Date fixe cohérente avec Pâques, le 14 juillet et les dates calculées ci-dessous.
class DateEssai(datetime.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 27)

auj = DateEssai.today()
l.datetime = SimpleNamespace(date=DateEssai, datetime=datetime.datetime, timedelta=datetime.timedelta, timezone=datetime.timezone)
import jarvis_personnalite as pe
pe.vouvoiement = lambda: False
# Seules les entrées externes sont simulées, la mise en mots et le choix de l'action restent réels.
carte = Mock()
carte.getsockname.return_value = ("192.0.2.1", 1)
l.socket = SimpleNamespace(AF_INET=2, SOCK_DGRAM=2, socket=Mock(return_value=carte),
                           create_connection=Mock(), getaddrinfo=Mock(return_value=[()]))
c._lieu = lambda ville: ("Ville exemple", 45.0, 3.0)
l._ville = lambda: c._lieu(None)
jours = [(auj + datetime.timedelta(days=i)).isoformat() for i in range(7)]
meteo = {
    "daily": {"time": jours, "precipitation_probability_max": [65] * 7, "precipitation_sum": [2] * 7,
              "snowfall_sum": [0] * 7, "weather_code": [61] * 7, "temperature_2m_min": [3] * 7,
              "temperature_2m_max": [12] * 7, "wind_speed_10m_max": [20] * 7, "wind_gusts_10m_max": [30] * 7},
    "current": {"temperature_2m": 10, "apparent_temperature": 9, "wind_speed_10m": 15, "wind_gusts_10m": 28, "weather_code": 61},
    "hourly": {"time": [f"{d}T{h:02d}:00" for d in jours for h in range(24)],
               "precipitation_probability": [65] * 168, "temperature_2m": [10] * 168, "weather_code": [61] * 168}}
def previsions(adresse, *args, **kwargs):
    if "forecast" not in adresse or "precipitation_probability_max" not in adresse:
        raise AssertionError("Requête inattendue")
    return meteo
c._json = previsions
_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _num(d):
    return "premier" if d.day == 1 else str(d.day)


def _date(d):
    """« mardi premier décembre 2026 », comme Jarvis le dit."""
    return f"{_JOURS[d.weekday()]} {_num(d)} {_MOIS[d.month - 1]} {d.year}"


def _semaine():
    lun = auj - datetime.timedelta(days=auj.weekday())
    dim = lun + datetime.timedelta(days=6)
    if lun.month == dim.month:
        plage = f"du lundi {_num(lun)} au dimanche {_num(dim)} {_MOIS[dim.month - 1]}"
    else:
        plage = f"du lundi {_num(lun)} {_MOIS[lun.month - 1]} au dimanche {_num(dim)} {_MOIS[dim.month - 1]}"
    return f"^Nous sommes en semaine {auj.isocalendar()[1]}, {plage}\\.$"


_E = re.escape
# (phrase, motif attendu dans la réponse ; None = doit partir chez Claude)
CAS = [
    ("lance un dé", r"^Le dé tombe sur [1-6]\.$"),
    ("lance un dé à vingt faces", r"^Le dé à 20 faces tombe sur \d+\.$"),
    ("lance deux dés", r"^Les dés donnent \d et \d : ça fait \d+\.$"),
    ("pile ou face", r"^(Pile|Face)\.$"),
    ("tire un nombre entre un et dix", r"^Je choisis (\d+)\.$"),
    ("choisis un nombre entre 1 et 100", r"^Je choisis \d+\.$"),
    ("tire au sort entre Paul, Marie et Léo", r"^Le sort a choisi : (paul|marie|léo)\.$"),
    ("choisis entre pizza ou pâtes", r"^Je choisis : (pizza|pâtes)\.$"),
    ("décide entre rouge ou bleu", r"^Je choisis : (rouge|bleu)\.$"),
    ("dans combien de jours c'est Noël", r"^Il reste \d+ jours avant Noël, le \w+ 25 décembre 20\d\d"),
    ("combien de jours avant le premier janvier", r"^Il reste \d+ jours avant le 1|premier janvier|jour de l'an"),
    ("combien de jours avant le 14 juillet", r"^Il reste \d+ jours avant"),
    ("c'est quand Pâques", r"^Pâques, c'est le dimanche 28 mars 2027"),
    ("quand est la fête des mères", r"^La fête des mères, c'est le dimanche"),
    ("quel jour tombe le 14 juillet", r"^Le 14 juillet( 2027)?, c'est un (mercredi|jeudi)\.$"),
    ("quel jour sera-t-on dans dix jours", r"^Dans 10 jours, nous serons le "),
    ("quelle date serons-nous dans trois semaines", "^Dans 3 semaines, nous serons le " + _E(_date(auj + datetime.timedelta(days=21)))),
    ("quel jour on était il y a dix jours", r"^Il y a 10 jours, nous étions le "),
    ("quelle est la date de demain", "^Demain, nous serons le " + _E(_date(auj + datetime.timedelta(days=1))) + "\\.$"),
    ("quel jour était-on hier", "^Hier, nous étions le " + _E(_date(auj - datetime.timedelta(days=1))) + "\\.$"),
    ("quelle est la date", "^Nous sommes le " + _E(_date(auj)) + "\\.$"),
    ("on est quel jour", "^Nous sommes le " + _E(_date(auj)) + "\\.$"),
    ("quel est le numéro de la semaine", _semaine()),
    ("est-ce que 2028 est bissextile", r"^Oui, 2028 est une année bissextile"),
    ("est-ce que cette année est bissextile", r"^Non, 2026 n'est pas"),
    ("combien il me reste d'espace disque", r"gigaoctets libres sur"),
    ("combien de mémoire vive j'utilise", r"gigaoctets de mémoire vive"),
    ("combien de RAM j'ai", r"gigaoctets de mémoire vive"),
    ("depuis combien de temps le PC est allumé", r"^Ton PC est allumé depuis "),
    ("quelle est mon adresse IP", r"^L'adresse de ce PC sur ton réseau est \d+ point \d+ point \d+ point \d+\.$"),
    ("suis-je connecté à internet", r"Internet"),
    ("quel est le niveau de la batterie", r"batterie"),
    ("quel processeur j'ai", r"^Ton processeur est un "),
    ("quelle carte graphique j'ai", r"^Ta carte graphique est une "),
    ("quelle version de Windows j'ai", r"^Tu as Windows 1[01], version"),
    ("quelle résolution a mon écran", r"^Ton écran fait \d+ sur \d+ pixels"),
    ("quel est le nom de mon PC", r"^Ce PC s'appelle "),
    ("à quelle heure se lève le soleil", r"^À .+, aujourd'hui, le soleil (s'est levé|se lève) vers \d+ heures?"),
    ("à quelle heure se couche le soleil demain", r"^À .+, demain, le soleil se couche vers \d+ heures"),
    ("quelle est la phase de la lune", r"^Phase de la lune aujourd'hui : .+ pour cent éclairée"),
    ("quand est la prochaine pleine lune", r"^(La prochaine pleine lune sera vers le |C'est la pleine lune aujourd'hui)"),
    ("quand est la prochaine nouvelle lune", r"^La prochaine nouvelle lune sera vers le "),
    ("dis-moi une blague", r"\?"),
    ("fais-moi rire", r"\?"),
    ("dis-moi une devinette", r"Qui suis-je|Qu'est-ce|\?"),
    ("la réponse", r"^La réponse : "),
    ("dis-moi un proverbe", r"^Voici un proverbe : "),
    ("dis-moi un fait amusant", r"\."),
    ("épelle bonjour", r"^bonjour s'écrit : B, O, N, J, O, U, R\.$"),
    ("merci", r"^(Avec plaisir|De rien|Pas de souci|Je vous en prie)\.$"),      # 3 réponses au hasard (vouvoiement : « Je vous en prie »)
    ("merci beaucoup Jarvis", r"^(Avec plaisir|De rien|Pas de souci|Je vous en prie)\.$"),
    ("ça va", r"^Très bien, merci"),
    ("qui es-tu", r"^Je m'appelle Jarvis"),
    ("comment tu t'appelles", r"^Je m'appelle Jarvis"),
    ("tu m'entends", r"^Oui, je suis là"),
    ("je m'ennuie", r"blague"),
    ("fais-moi un compliment", r"."),
    ("bonne journée", r"^Merci, à (toi|vous) aussi"),      # tutoiement ou vouvoiement selon les réglages du PC
    ("va-t-il pleuvoir demain", r"^Demain à .+, (oui, il devrait pleuvoir|il pourrait pleuvoir|non, peu de risque de pluie) : risque de pluie de \d+ pour cent"),
    ("dois-je prendre un parapluie", r"^(Oui, prends un parapluie|Pas besoin de parapluie)\. Aujourd'hui à"),
    ("quelle température fait-il dehors", r"^À .+, il fait -?\d+ degrés"),
    ("y a-t-il du vent aujourd'hui", r"le vent est (faible|modéré|assez fort|fort) : \d+ kilomètres heure"),
    ("quelle est la météo cette semaine", r"^Cette semaine à .+ : aujourd'hui .+ ; demain .+"),
    ("quel temps ce week-end", r"^Ce week-end à .+ : samedi|^Ce week-end à .+ : (aujourd'hui|demain)"),
    ("quel temps ce soir", r"^Ce soir à .+, vers 21 heures"),
    ("quel temps fait-il demain matin", r"^Demain matin à .+, vers 8 heures"),
    ("quel temps fait-il samedi", r"^Samedi à .+ : |^Aujourd'hui à .+ : "),
    ("va-t-il neiger demain", r"neige"),
    # ne doit PAS être pris par le local
    ("quelle est la capitale de la France", None),
    ("qui est le président de la France", None),
    ("combien de jours avant les vacances", None),
    ("quel temps fait-il", None),               # météo de base, traitée par _commande_meteo (réponse existante)
    ("ouvre le bloc-notes et dis-moi la météo de la semaine", None),
    ("j'ai froid", None),
    ("merci pour la météo de demain à Paris", None),
]
erreurs = 0
for phrase, motif in CAS:
    try:
        r = l.commande(c._propre(phrase), phrase)
    except Exception as e:
        r = "ERREUR " + repr(e)
    if motif is None:
        ok = r is None or phrase == "quel temps fait-il"
        if phrase == "quel temps fait-il":
            ok = r is None                   # pas pour le module local
    else:
        ok = bool(r) and bool(re.search(motif, r))
    if not ok:
        erreurs += 1
    print(("OK    " if ok else "ÉCHEC ") + f"{phrase!r} -> {r}")

# Réponse à la devinette seulement après une devinette
l._devinette_en_cours["reponse"] = None
r = l.commande(c._propre("la réponse"), "la réponse")
print(("OK    " if r is None else "ÉCHEC ") + f"'la réponse' sans devinette -> {r}")
erreurs += r is not None

# Vouvoiement
pe.vouvoiement = lambda: True
r = l.commande(c._propre("ça va"), "ça va")
print(("OK    " if r and "vous" in r else "ÉCHEC ") + f"vouvoiement -> {r}")
erreurs += not (r and "vous" in r)
r = l.commande("dois je prendre un parapluie", "dois-je prendre un parapluie")
erreurs += not (r and r.startswith("Oui, prenez un parapluie."))
pe.vouvoiement = lambda: False
meteo["daily"]["precipitation_probability_max"][0] = 0
r = l.commande("dois je prendre un parapluie", "dois-je prendre un parapluie")
erreurs += not (r and r.startswith("Pas besoin de parapluie."))
meteo["daily"]["precipitation_probability_max"][0] = 65

# Sans Claude : proposition de recherche Google, après un « oui ».
# Ici on se place dans le cas « ni Claude, ni Gemini, ni réponse trouvée sur Internet » (sur ce PC, Gemini est
# branché : sans cela, c'est lui qui répondrait, et c'est voulu).
import jarvis_assistants, jarvis_notes_maj, jarvis_recherche, jarvis_wikipedia
_sauve = (jarvis_assistants.utilisable_maintenant, jarvis_notes_maj.repondre, jarvis_recherche.repondre, jarvis_wikipedia.repondre)
jarvis_assistants.utilisable_maintenant = lambda *a, **k: False
jarvis_notes_maj.repondre = lambda *a, **k: None
jarvis_recherche.repondre = lambda *a, **k: None
jarvis_wikipedia.repondre = lambda *a, **k: None
l._claude_installe = lambda: False
ouvertes = []
attendu = []
def demander(action):
    attendu.append(action)
for q in ["quelle est la capitale de la France", "qui est le président de la France", "combien de calories dans une pomme",
          "donne-moi les nouvelles", "comment dit-on merci en espagnol"]:
    attendu.clear()
    ouvertes.clear()
    r = l.sans_claude(c._propre(q), q, demander, ouvertes.append)
    ok = bool(r) and "Veux-tu que je cherche" in r and len(attendu) == 1 and not ouvertes
    if ok:
        suite = attendu[0]()
        ok = bool(ouvertes) and ouvertes[-1].startswith("https://")
    print(("OK    " if ok else "ÉCHEC ") + f"sans Claude {q!r} -> {r} | {ouvertes[-1] if ouvertes else ''}")
    erreurs += not ok
for q in ["qu'est-ce qu'il y a", "merci", "ouvre chrome", "il fait beau", "quoi"]:
    r = l.sans_claude(c._propre(q), q, demander, ouvertes.append)
    ok = r is None
    print(("OK    " if ok else "ÉCHEC ") + f"sans Claude (bruit) {q!r} -> {r}")
    erreurs += not ok
# Gemini branché (sans Claude) : Jarvis le laisse répondre, pas de proposition Google
jarvis_assistants.utilisable_maintenant = lambda *a, **k: True
r = l.sans_claude(c._propre("quelle est la capitale de la France"), "quelle est la capitale de la France", demander, ouvertes.append)
print(("OK    " if r is None else "ÉCHEC ") + f"sans Claude mais avec Gemini -> {r}")
erreurs += r is not None
(jarvis_assistants.utilisable_maintenant, jarvis_notes_maj.repondre, jarvis_recherche.repondre, jarvis_wikipedia.repondre) = _sauve
l._claude_installe = lambda: True
r = l.sans_claude(c._propre("quelle est la capitale de la France"), "quelle est la capitale de la France", demander, ouvertes.append)
print(("OK    " if r is None else "ÉCHEC ") + f"avec Claude installé -> {r}")
erreurs += r is not None
if tentatives:
    print("ÉCHEC Réseau extérieur sollicité", sorted(set(tentatives)))
    erreurs += 1
print(f"\n=== {erreurs} ÉCHEC(S) ===")
sys.exit(1 if erreurs else 0)
