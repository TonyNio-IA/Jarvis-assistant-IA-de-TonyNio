# -*- coding: utf-8 -*-
"""2.17 (objectif 9) : ouvrir un navigateur sur le profil demandé. Données FICTIVES (profils inventés dans un dossier
provisoire), aucun navigateur réel n'est lancé : le lancement est remplacé par un témoin. Vérifie la lecture des profils
(Chrome, Edge, Firefox), le choix (exact, synonymes « perso » / « travail », nom proche), les cas ambigus ou introuvables,
et que la phrase n'est plus prise pour un profil de Jarvis (cas cité par le cahier 2.17)."""
import contextlib, io, json, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

base = tempfile.mkdtemp(prefix="essai_profils_nav_")
local, roaming = os.path.join(base, "Local"), os.path.join(base, "Roaming")
def etat(chemin, cache):
    os.makedirs(chemin, exist_ok=True)
    json.dump({"profile": {"info_cache": cache}}, open(os.path.join(chemin, "Local State"), "w", encoding="utf-8"))
etat(os.path.join(local, "Google", "Chrome", "User Data"),
     {"Default": {"name": "Personnel"}, "Profile 1": {"name": "Travail"}, "Profile 2": {"name": "Léa"},
      "Profile 3": {"name": "Travail Ancien"}})
etat(os.path.join(local, "Microsoft", "Edge", "User Data"), {"Default": {"name": "Profil 1"}})
os.makedirs(os.path.join(roaming, "Mozilla", "Firefox"))
open(os.path.join(roaming, "Mozilla", "Firefox", "profiles.ini"), "w", encoding="utf-8").write(
    "[Profile0]\nName=Maison\nIsRelative=1\nPath=Profiles/abc.default-release\n\n[General]\nStartWithLastProfile=1\n")

sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
# Le bac isole le profil Windows à l'import. Lui fournir ensuite les données fictives.
os.environ["LOCALAPPDATA"], os.environ["APPDATA"] = local, roaming
c = b.c
import jarvis_profils_navigateur as P
import jarvis_web
LANCES = []
VRAI_LANCER = P.lancer
P.lancer = lambda prog, dossier, nom="": LANCES.append((prog, dossier)) or True
jarvis_web.navigateur_installe = lambda prog: "C:\\fictif\\" + prog + ".exe"

verifier([n for _, n in P.profils("chrome")] == ["Personnel", "Travail", "Léa", "Travail Ancien"], "profils Chrome lus (Default d'abord)")
verifier(P.profils("firefox") == [("Profiles/abc.default-release", "Maison")], "profil Firefox lu dans profiles.ini")
verifier(P.profils("brave") == [], "navigateur sans profils : liste vide, pas d'erreur")

def dit(p):
    del LANCES[:]
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", c.DERNIER_MODULE.get("nom", ""), list(LANCES)

CAS = [  # (phrase, lancement attendu ou None, mot attendu dans la réponse)
    ("ouvre chrome avec mon profil perso", ("chrome", "Default"), "Personnel"),
    ("ouvre Chrome avec le profil Léa", ("chrome", "Profile 2"), "Léa"),
    ("lance edge avec mon profil", ("msedge", "Default"), "Profil 1"),          # un seul profil : il est ouvert
    ("ouvre firefox sur le profil maison", ("firefox", "Profiles/abc.default-release"), "Maison"),
    # inédites
    ("Jarvis, ouvre le profil Léa dans Chrome", ("chrome", "Profile 2"), "Léa"),
    ("tu peux ouvrir google chrome avec mon compte personnel s'il te plaît", ("chrome", "Default"), "Personnel"),
    ("ouvre chrome sur ma session lea", ("chrome", "Profile 2"), "Léa"),
]
for p, attendu, mot in CAS:
    r, m, lances = dit(p)
    verifier(lances == [attendu] and mot in r, f"« {p} » → {attendu} ({m})", f"{lances} {r}")
r, m, lances = dit("ouvre chrome avec mon profil travail")
verifier(lances == [("chrome", "Profile 1")], "nom exact « Travail » : ce profil-là, pas « Travail Ancien »", r)
r, m, lances = dit("ouvre chrome avec mon profil pro")
verifier(not lances and "Lequel" in r and "Travail Ancien" in r, "« pro » convient à deux profils : Jarvis demande lequel, rien n'est ouvert", r)
r, m, lances = dit("ouvre chrome avec le profil Mamie")
verifier(not lances and "Personnel" in r and "mamie" in r.lower(), "profil introuvable : dit et cite les profils, Chrome n'est PAS ouvert seul", r)
r, m, lances = dit("ouvre chrome avec mon profil")
verifier(not lances and "Quel profil" in r, "plusieurs profils et aucun nom : Jarvis demande lequel", r)
r, m, lances = dit("quels sont mes profils chrome ?")
verifier(not lances and "4 profils" in r and "Léa" in r, "liste des profils Chrome", r)
verifier("qui vous êtes" not in r and "qui parle" not in r, "plus jamais pris pour un profil de Jarvis")
# les autres demandes ne sont pas prises
for p in ("ouvre chrome", "crée un profil pour Marie", "passe sur le profil de Marie", "ouvre mon profil",
          "ouvre le site de la CAF dans chrome"):
    r, m, lances = dit(p)
    verifier(m != "profils_navigateur" and not lances, f"« {p} » : pas traité comme un profil de navigateur ({m})")
# les arguments réellement donnés au navigateur (sans le lancer : lancer_navigateur remplacé par un témoin)
ARGS = []
jarvis_web.lancer_navigateur = lambda *a, programme=None: ARGS.append((programme, a)) or "X"
VRAI_LANCER("chrome", "Profile 2", "Léa"); VRAI_LANCER("firefox", "Profiles/abc.default-release", "Maison")
verifier(ARGS == [("chrome", ("--profile-directory=Profile 2",)), ("firefox", ("-P", "Maison", "-no-remote"))],
         "arguments : Chrome par le dossier du profil, Firefox par le NOM du profil", ARGS)
shutil.rmtree(base, ignore_errors=True)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
