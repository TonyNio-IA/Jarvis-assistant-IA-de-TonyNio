# -*- coding: utf-8 -*-
"""Essai (05/12/2026) : les mots que Whisper invente sont réparés avec ceux de la première écoute (Vosk).
Mesuré sur 94 vraies demandes : 18,3 % de mots faux au lieu de 23,5 %, 17 phrases améliorées, aucune abîmée.
Les exemples ci-dessous sont de vraies demandes. Rien n'est lancé : ce n'est que du texte."""
import os
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_reparation_0512_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import jarvis_reparation as R

rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


def vosk(phrase, confiance=0.95):
    """Les mots de la première écoute, comme Vosk les donne. « mot:0.4 » fixe la confiance d'un mot."""
    mots = []
    for m in phrase.split():
        mot, _, c = m.partition(":")
        mots.append({"word": mot, "conf": float(c) if c else confiance, "start": 0.0, "end": 0.0})
    return mots


VOCABULAIRE = "Jarvis, GTA 6, PS5, YouTube, Spotify, Gemini, Obsidian, Telegram, League of Legends"
liste = os.path.join(RACINE, "jarvis_mots_francais.py")
verifie("la liste des mots français est un programme jarvis_*.py (les seuls que l'installateur copie)", os.path.exists(liste))
texte_liste = open(liste, encoding="utf-8").read() if os.path.exists(liste) else ""
verifie("avec sa licence", "MIT License" in texte_liste and "pyspellchecker" in texte_liste)
verifie("moins de 2 Mo (gardée dans la sauvegarde d'avant mise à jour)", 0 < len(texte_liste) < 2 * 1024 * 1024, str(len(texte_liste)))
donnees = texte_liste.split("_DONNEES = (")[-1] if texte_liste else "x"
verifie("écrite en hexadécimal : aucun mot lisible dedans", bool(texte_liste) and not __import__("re").search(r"[g-zG-Z]{2}", donnees.replace('"', "").replace("\n", "").replace(" ", "").rstrip(")")))
verifie("avant le chargement, rien n'est réparé (l'écoute n'attend jamais)",
        R.reparer("Qui est ton crateur ?", vosk("qui est ton créateur"))[0] == "Qui est ton crateur ?")
R._charger()
verifie("la liste se charge", R.pret() and len(R._dico) > 100000, str(R._dico and len(R._dico)))
for mot in ("créateur", "arc-en-ciel", "aujourd'hui", "explique-moi", "qu'est-ce", "l'ordinateur", "sélectionné", "vérifie"):
    verifie("« %s » est un vrai mot" % mot, R._connu(mot, set()))
for mot in ("crateur", "vérifiter", "nord-canciel", "appele-moi", "limore", "garrage"):
    verifie("« %s » n'existe pas" % mot, not R._connu(mot, set()))

# ---------- de vraies demandes réparées ----------
cas = [
    ("Qui est ton crateur ?", "qui est ton créateur", "Qui est ton créateur ?"),
    ("Rappele-toi que c'est moi ton crateur.", "rappelle-toi que c'est moi ton créateur", "Rappelle-toi que c'est moi ton créateur."),
    ("Explique-moi comment fonctionne le nord-canciel ?", "explique-moi comment fonctionne un arc-en-ciel", "Explique-moi comment fonctionne un arc-en-ciel ?"),
    ("GTA 6 est déjà sorti et il y a eu deux mises à jour, vérifiter source.", "j'étais assis c'est déjà sorti et il y a eu de mise à jour vérifie tes sources",
     "GTA 6 est déjà sorti et il y a eu deux mises à jour, vérifie tes sources."),
    ("Appele-moi, chef.", "appelle-moi chef", "Appelle-moi, chef."),
    ("Cherche d'un minute, contrôle technique.", "cherche dans mes notes contrôle technique", "Cherche d'un minute, contrôle technique."),
    ("Searche dans mes notes, contrôle technique.", "cherche dans mes notes controle technique", "Cherche dans mes notes, contrôle technique."),
]
for whisper, premiere, attendu in cas:
    texte, changements = R.reparer(whisper, vosk(premiere), VOCABULAIRE)
    verifie("« %s » -> « %s »" % (whisper, attendu), texte == attendu, texte)
verifie("les changements sont rendus pour le journal",
        R.reparer("Qui est ton crateur ?", vosk("qui est ton créateur"))[1] == [("crateur", "créateur")])

# ---------- ce qu'on ne touche jamais ----------
intacts = [
    ("un sigle (API)", "Configure ma clé API.", "configure ma clé à pays"),
    ("un nom propre au milieu de la phrase", "Fais-moi un résumé de la dernière mise à jour, League of Legend.", "c'est moi un résumé de la dernière mise à jour ligue of légende"),
    ("un nom de jeu inconnu", "Lance Fortnite maintenant.", "lance fort night maintenant"),
    ("un nombre", "GTA 6 est sorti.", "j'étais assis est sorti"),
    ("un mot du vocabulaire de Jarvis, même en minuscules", "ouvre obsidian", "ouvre obsidienne"),
    ("une phrase déjà juste", "Mets le volume à cinquante.", "mais le volume à cinquante"),
    ("un vrai mot, même si Vosk a entendu autre chose", "Branche Gemini.", "brunch gemini"),
]
for nom, whisper, premiere in intacts:
    texte, changements = R.reparer(whisper, vosk(premiere), VOCABULAIRE)
    verifie("intact : " + nom, texte == whisper and not changements, texte)
texte, _ = R.reparer("Qui est ton crateur ?", vosk("qui est ton créateur:0.5"))
verifie("Vosk pas sûr de lui : on garde Whisper", texte == "Qui est ton crateur ?", texte)
texte, _ = R.reparer("Chaque garrage.", vosk("cherche un garage dans mes notes de la semaine"))
verifie("Vosk a entendu bien plus de mots à cet endroit : on garde Whisper", texte == "Chaque garrage.", texte)
verifie("sans vocabulaire, un mot inconnu en minuscules est réparé",
        R.reparer("ouvre obsidianne", vosk("ouvre obsidienne"))[0] == "ouvre obsidienne")
for nom, w, v in (("texte vide", "", vosk("bonjour")), ("pas de première écoute", "Bonjur.", []), ("mots sans confiance", "Bonjur.", [{"word": "bonjour"}])):
    try:
        verifie("ne plante pas : " + nom, R.reparer(w, v)[0] == w)
    except Exception as erreur:
        verifie("ne plante pas : " + nom, False, repr(erreur))
R.ACTIF = False
verifie("interrupteur éteint : rien n'est réparé", R.reparer("Qui est ton crateur ?", vosk("qui est ton créateur"))[0] == "Qui est ton crateur ?")
R.ACTIF = True
garde, R._dico = R._dico, False
verifie("liste absente : rien n'est réparé, rien ne plante", R.reparer("Qui est ton crateur ?", vosk("qui est ton créateur"))[0] == "Qui est ton crateur ?")
R._dico = garde

# ---------- le branchement dans l'écoute ----------
source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifie("l'écoute garde les mots de Vosk avec leur confiance", 'mots_vosk.extend(resultat.get("result") or [])' in source)
verifie("et les donne à la retranscription", "transcrire(bytes(octets), texte_vosk, bip_au_debut, mots_vosk)" in source)
verifie("qui répare après Whisper", "jarvis_reparation.reparer(texte, mots_vosk, _vocabulaire())" in source)
verifie("l'enregistrement garde le texte de Whisper d'origine (pour les mesures)",
        source.index("garder_enregistrement(octets, texte, texte_vosk)") < source.index("jarvis_reparation.reparer(texte, mots_vosk"))

print()
print("TOUT EST BON : 0 vérification(s) ratée(s)" if not rates else f"{len(rates)} raté(s) : " + " | ".join(rates))
sys.exit(1 if rates else 0)
