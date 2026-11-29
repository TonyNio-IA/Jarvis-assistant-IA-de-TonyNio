# -*- coding: utf-8 -*-
"""Essai (sans internet) : résumé de la dernière mise à jour d'un jeu quand Claude n'est pas utilisable (1.76)."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_notes_maj as m

# (phrase, texte que le nom du jeu doit contenir, en minuscules sans accents)
POSITIFS = [
    ("résumé de la dernière mise à jour de League of Legends", "league of legends"),
    ("Jarvis, résume-moi la dernière mise à jour de League of Legends", "league of legends"),
    ("notes de patch de lol", "league of legends"),
    ("dernier patch lol", "league of legends"),
    ("quoi de neuf dans lol", "league of legends"),
    ("c'est quoi la dernière mise à jour de league of legends", "league of legends"),
    ("donne-moi les notes de patch de League of Legends", "league of legends"),
    ("peux-tu me résumer la mise à jour de lol", "league of legends"),
    ("qu'est-ce qu'il y a de nouveau dans le dernier patch de league of legends", "league of legends"),
    ("notes de patch valorant", "valorant"),
    ("la dernière mise à jour de valorant", "valorant"),
    ("résume le dernier patch de Valorant s'il te plaît", "valorant"),
    ("quelles sont les nouveautés de la dernière mise à jour de counter strike 2", "counter-strike 2"),
    ("dernier patch cs2", "counter-strike 2"),
    ("mise à jour de dota 2", "dota 2"),
    ("résumé de la dernière mise à jour de GTA 6", "gta 6"),
    ("quelles sont les nouveautés de GTA 6", "gta 6"),
    ("gta vi patch notes", "gta 6"),
    ("dernier patch de fortnite", "fortnite"),
    ("quoi de neuf dans fortnite", "fortnite"),
    ("notes de mise à jour fortnite", "fortnite"),
    ("la dernière mise à jour de minecraft", "minecraft"),
    ("résumé de la mise à jour de call of duty", "call of duty"),
    ("dernière mise à jour de Helldivers 2", "helldivers 2"),
    ("résume-moi la dernière mise à jour de helldivers 2", "helldivers 2"),
    ("notes de patch de elden ring", "elden ring"),
    ("elden ring dernier patch", "elden ring"),
    ("patch notes cyberpunk 2077", "cyberpunk 2077"),
    ("résume la mise à jour de baldur's gate 3", "baldur's gate 3"),
    ("nouveautés de la mise à jour de stardew valley", "stardew valley"),
    ("quels sont les changements de la dernière mise à jour de terraria", "terraria"),
    ("quoi de neuf sur rust", "rust"),
    ("changelog de palworld", "palworld"),
    ("update de apex legends", "apex legends"),
    ("peux-tu me lire les notes de mise à jour du jeu Zorblax Quest Online", "zorblax quest online"),
]
NEGATIFS = [
    "mise à jour de Windows", "installe la mise à jour de Jarvis", "mets à jour mon PC", "mise à jour de mes applications",
    "y a-t-il une mise à jour de Chrome", "quoi de neuf", "quoi de neuf aujourd'hui", "mise à jour du pilote nvidia",
    "mise à jour de la box", "mise à jour de la PS5", "mise à jour de ma tablette", "les nouveautés de Jarvis",
    "quelle est la météo", "ouvre la dernière mise à jour", "fais une mise à jour", "mise à jour", "patch",
    "quoi de neuf chez toi", "mise à jour de android", "résumé de mon dernier mail", "quelle heure est-il",
    "mets à jour le logiciel", "mise à jour de l'antivirus", "c'est quoi la dernière mise à jour",
]
GOOGLE = ["fais une recherche google", "fais une recherche sur google", "lance une recherche google", "fais-moi une recherche google",
          "Jarvis fais une recherche sur internet", "peux-tu faire une recherche google", "recherche google", "cherche sur google",
          "ouvre une recherche google", "fais une recherche google s'il te plaît"]
PAS_GOOGLE = ["fais une recherche sur les tortues", "cherche la recette de la quiche", "fais une recherche google sur les tortues",
              "ouvre google chrome", "quelle est la capitale de la France"]

erreurs = []
for phrase, attendu in POSITIFS:
    jeu = m.demande(phrase)
    if not jeu or attendu not in m._simple(jeu):
        erreurs.append(f"RATÉ     : « {phrase} » → {jeu!r} (attendu {attendu})")
for phrase in NEGATIFS:
    jeu = m.demande(phrase)
    if jeu:
        erreurs.append(f"À TORT   : « {phrase} » → {jeu!r}")
for phrase in GOOGLE:
    if not m.google_nu(phrase):
        erreurs.append(f"GOOGLE RATÉ : « {phrase} »")
for phrase in PAS_GOOGLE:
    if m.google_nu(phrase):
        erreurs.append(f"GOOGLE À TORT : « {phrase} »")

# --- le parcours complet, sans internet : résumé simulé, « oui » qui ouvre la bonne page, Google direct
ouvertes, attentes = [], []
m.resumer = lambda nom, vous=False: (f"RESUME[{nom}]", "https://exemple.test/" + nom.replace(" ", "-"))
texte = m.repondre("résumé de la dernière mise à jour de Helldivers 2", lambda f: attentes.append(f), ouvertes.append, False)
if texte != "RESUME[helldivers 2]" or len(attentes) != 1:
    erreurs.append(f"PARCOURS : texte={texte!r} attentes={len(attentes)}")
else:
    attentes[0]()
    if ouvertes != ["https://exemple.test/helldivers-2"]:
        erreurs.append(f"« oui » n'ouvre pas la bonne page : {ouvertes}")
ouvertes.clear()
if m.repondre("fais une recherche google", lambda f: None, ouvertes.append, False) != "J'ouvre Google." or ouvertes != ["https://www.google.com/"]:
    erreurs.append(f"Google direct : {ouvertes}")
if m.repondre("quelle heure est-il", lambda f: None, ouvertes.append, False) is not None:
    erreurs.append("une phrase sans rapport a été prise")

# --- vraie fonction de lecture avec des pages simulées (aucun accès internet)
import importlib
importlib.reload(m)
PAGE_LISTE = '<a href="/fr-fr/news/tags/patch-notes/">tags</a><a href="/fr-fr/news/game-updates/league-of-legends-patch-26-23-notes">p</a>'
PAGE_ARTICLE = ('<html><head><meta property="og:description" content="La carte hivernale revient. Le chat vocal arrive."></head><body>'
                '<h1>Notes de patch 26.23 de League of Legends</h1><time>2026-11-17T19:00:00.000Z</time>'
                '<p>Bienvenue dans le patch 26.23 ! Le chat vocal d\'équipe arrive en test dans deux régions.</p>'
                '<h2>Chat vocal d\'équipe</h2><h2>Carte d\'hiver</h2><h2>Champions</h2><h2>Articles liés</h2></body></html>')
m._lire = lambda url: PAGE_LISTE if "/tags/" in url else PAGE_ARTICLE
texte, adresse = m.resumer("League of Legends")
for attendu in ("site officiel de League of Legends", "26.23", "17 novembre", "La carte hivernale revient", "Chat vocal d'équipe",
                "Veux-tu que j'ouvre la page"):
    if attendu not in texte:
        erreurs.append(f"RÉSUMÉ SIMULÉ : « {attendu} » absent de : {texte}")
if "Articles liés" in texte or not adresse.endswith("league-of-legends-patch-26-23-notes"):
    erreurs.append(f"RÉSUMÉ SIMULÉ : {texte} / {adresse}")
texte2, _ = m.resumer("League of Legends", True)
if "Voulez-vous" not in texte2:
    erreurs.append("vouvoiement absent")


def panne(url):
    raise OSError("pas d'internet")


m._lire = panne
for jeu in ("League of Legends", "Fortnite", "Zorblax Quest"):
    texte, adresse = m.resumer(jeu)
    if not adresse or ("Je n'arrive pas" not in texte and "Je ne trouve pas" not in texte) or "Dis oui" not in texte:
        erreurs.append(f"PANNE ({jeu}) : {texte}")

# --- ancienneté : une page vieille de plus de 45 jours est signalée
import datetime
vieux = datetime.date.today() - datetime.timedelta(days=90)
t, _ = m._resultat("X", "le site officiel de X", "Notes 1.0", vieux, ["Un point."], "https://x.test", False)
if "ce n'est peut-être pas la toute dernière" not in t:
    erreurs.append("avertissement d'ancienneté absent")

# --- branchement dans jarvis_local.sans_claude (Claude non utilisable)
try:
    import jarvis_local
    importlib.reload(m)
    appels = []
    m.resumer = lambda nom, vous=False: (f"RESUME[{nom}]", "https://exemple.test/x")
    jarvis_local._claude_installe = lambda: False
    import jarvis_assistants
    jarvis_assistants.utilisable_maintenant = lambda: False        # aucun assistant branché
    r = jarvis_local.sans_claude(jarvis_local._phrase("résumé de la dernière mise à jour de valorant") if hasattr(jarvis_local, "_phrase") else "",
                                 "résumé de la dernière mise à jour de valorant", lambda f: appels.append(f), lambda a: None)
    if r != "RESUME[Valorant]" and not (r or "").startswith("RESUME["):
        erreurs.append(f"BRANCHEMENT sans_claude : {r!r}")
except Exception as e:
    erreurs.append(f"BRANCHEMENT impossible : {type(e).__name__} {e}")

total = len(POSITIFS) + len(NEGATIFS) + len(GOOGLE) + len(PAS_GOOGLE)
print(f"{total - len([e for e in erreurs if e.startswith(('RATÉ', 'À TORT', 'GOOGLE'))])}/{total} phrases bien classées, {len(erreurs)} problème(s)")
for e in erreurs:
    print(" ", e)
sys.exit(1 if erreurs else 0)
