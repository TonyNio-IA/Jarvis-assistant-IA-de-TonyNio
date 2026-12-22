# -*- coding: utf-8 -*-
"""Essai 2.20 : demandes ratées vues dans les rapports du 22/12/2026 (jarvis_demandes2212.normaliser) et mots d'arrêt
grossiers (« ferme ta gueule » = « tais-toi »). Phrases fictives, aucun fichier, aucune action."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_demandes2212 as D

bons = rates = 0


def verifier(ok, nom, detail=""):
    global bons, rates
    bons += bool(ok)
    rates += not ok
    print(("OK    " if ok else "RATÉ  ") + nom + ("" if ok else "  | " + str(detail)[:200]))


ATTENDU = [
    # volume mal entendu
    ("manque le volume", "monte le volume"), ("Jarvis, manque le son", "Jarvis, monte le son"),
    ("manque un peu le volume", "monte le volume"), ("monde le volume", "monte le volume"),
    # réglages de l'ordi = ceux de Windows
    ("ouvre les paramètres de mon ordi", "ouvre les paramètres de mon ordinateur"),
    ("ouvre les réglages de l'ordi", "ouvre les réglages de l'ordinateur"),
    ("va dans les paramètres du ordi", "va dans les paramètres du ordinateur"),
    # fermer : adverbes, politesse, fautes de frappe
    ("ferme complétement dicord", "ferme discord"), ("ferme complètement discord", "ferme discord"),
    ("ferme discord tout de suite", "ferme discord"), ("Jarvis, ferme entièrement Chrome maintenant", "Jarvis, ferme Chrome"),
    ("quitte totalement Spotify s'il te plaît", "quitte Spotify"), ("ferme-moi vite Steam", "ferme-moi Steam"),
    ("ouvre dicord", "ouvre discord"), ("lance discorde", "lance discord"), ("ferme discrod", "ferme discord"),
    # silence
    ("ferme ta gueule", "tais-toi"), ("Jarvis, ferme ta gueule", "Jarvis, tais-toi"), ("ta gueule", "tais-toi"),
    ("ferme-la", "tais-toi"), ("la ferme", "tais-toi"), ("ferme ta grande bouche", "tais-toi"),
    # assistants : une question, pas une demande de branchement
    ("tu est connécter a Groq", "est-ce que groq est connecté"), ("es-tu connecté à Groq ?", "est-ce que groq est connecté"),
    ("tu es connecté à Claude ?", "est-ce que claude est connecté"), ("t'es bien branché à Gemini", "est-ce que gemini est connecté"),
    ("est-ce que tu es toujours connecté à Mistral ?", "est-ce que mistral est connecté"),
]
for phrase, voulu in ATTENDU:
    r = D.normaliser(phrase)
    verifier(r == voulu, f"« {phrase} » → « {voulu} »", r)

INTACT = ["ferme la fenêtre", "ferme la porte", "ferme la porte du garage", "ferme Chrome", "ferme tout", "ferme maintenant",
          "ferme tout de suite", "monte le volume", "montre le volume", "le monde est grand", "il manque du lait",
          "ouvre les réglages", "ouvre tes réglages", "ouvre les paramètres de Windows", "c'est la discorde entre eux",
          "connecte-toi à Groq", "branche Gemini", "tu es connecté à Internet ?", "la ferme de mon oncle", "quelle heure est-il",
          "ferme la session", "ferme les volets maintenant", "", "   "]
for phrase in INTACT:
    r = D.normaliser(phrase)
    verifier(r == phrase or (phrase == "ferme les volets maintenant" and r == "ferme les volets"),
             f"« {phrase} » n'est pas transformée à tort", r)
verifier(D.normaliser(None) is None and D.normaliser("x" * 300) == "x" * 300, "valeurs hors sujet rendues telles quelles")

# les mots d'arrêt grossiers coupent la parole comme « tais-toi », sans toucher aux vraies commandes « ferme la … »
import jarvis_claude
for p in ("ferme ta gueule", "Jarvis, ferme ta gueule", "ta gueule", "ferme-la", "la ferme", "ta gueule Jarvis", "tais-toi", "stop"):
    verifier(bool(jarvis_claude._STOP_SEUL.fullmatch(p)), f"« {p} » arrête Jarvis")
for p in ("ferme la fenêtre", "ferme la porte", "ferme Chrome", "la ferme de mon oncle", "ferme la session"):
    verifier(not jarvis_claude._STOP_SEUL.fullmatch(p), f"« {p} » n'est pas pris pour un arrêt")

# branché dans la normalisation commune
import jarvis_commandes_base as B
source = open(B.__file__, encoding="utf-8").read()
import re as _re
commune = _re.findall(r"^def (\w+)\(", source[:source.index('__import__("jarvis_demandes2212")')], _re.M)[-1]
sortie = getattr(B, commune)("manque le volume")
verifier("monte" in str(sortie) and "manque" not in str(sortie), f"la normalisation commune ({commune}) corrige vraiment « manque le volume »", sortie)
verifier('__import__("jarvis_demandes2212").normaliser(t)' in source, "la normalisation du 22/12 est appelée par la normalisation commune")

# ville mal entendue : aucune ville française sous ce nom → la commune française proche est proposée, à confirmer
import jarvis_commandes_base as BASE
_vrai_json = BASE._json


def _faux_json(reponses):
    def lire(url, *a, **k):
        for morceau, valeur in reponses:
            if morceau in url:
                return valeur
        raise AssertionError("adresse imprévue : " + url)
    return lire


ETRANGER = {"results": [{"name": "Tolose", "latitude": 1.0, "longitude": 2.0, "country_code": "US", "country": "États-Unis"}]}
COMMUNES = [{"nom": "Toulouse", "centre": {"coordinates": [1.44, 43.6]}, "departement": {"nom": "Haute-Garonne"}},
            {"nom": "Toulouges", "centre": {"coordinates": [2.83, 42.67]}, "departement": {"nom": "Pyrénées-Orientales"}}]
try:
    BASE._json = _faux_json([("geocoding-api", ETRANGER), ("geo.api.gouv.fr/communes", COMMUNES)])
    r = BASE._chercher_ville("Toulouze")
    verifier(r and r["name"] == "Toulouse" and r["country_code"] == "FR" and r.get("a_confirmer") is True
             and r["admin1"] == "Haute-Garonne", "nom mal entendu : la commune française proche, à confirmer", r)
    BASE._json = _faux_json([("geocoding-api", ETRANGER), ("geo.api.gouv.fr/communes", [])])
    r = BASE._chercher_ville("Tolose")
    verifier(r and r["country_code"] == "US", "aucune commune proche : la ville étrangère reste proposée (elle sera confirmée)", r)
    BASE._json = _faux_json([("geocoding-api", {"results": [{"name": "Paris", "latitude": 48.85, "longitude": 2.35, "country_code": "FR"}]})])
    r = BASE._chercher_ville("Paris")
    verifier(r and r["name"] == "Paris" and not r.get("a_confirmer"), "ville française trouvée : inchangé, pas d'autre service appelé", r)
    DEUX = [{"nom": "Vilar", "centre": {"coordinates": [0, 0]}, "departement": {"nom": "A"}},
            {"nom": "Vilas", "centre": {"coordinates": [1, 1]}, "departement": {"nom": "B"}}]
    BASE._json = _faux_json([("geocoding-api", {"results": []}), ("geo.api.gouv.fr/communes", DEUX)])
    _vraie_note = BASE.jarvis_fenetres.ressemblance
    BASE.jarvis_fenetres.ressemblance = lambda a, b: 0.9          # les deux communes se valent exactement
    try:
        r = BASE._chercher_ville("Vilat")
    finally:
        BASE.jarvis_fenetres.ressemblance = _vraie_note
    verifier(r is None, "deux communes différentes aussi proches : aucune n'est choisie à la place de l'utilisateur", r)

    def _panne(url, *a, **k):
        if "geo.api.gouv.fr" in url:
            raise OSError("service coupé")
        return ETRANGER
    BASE._json = _panne
    r = BASE._chercher_ville("Tolose")
    verifier(r and r["country_code"] == "US", "service des communes en panne : pas d'erreur, comportement d'avant", r)
finally:
    BASE._json = _vrai_json

print(f"\n{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
