# -*- coding: utf-8 -*-
"""2.17 (objectifs 12 et 17) : « éteins l'écran » et « crée un dossier … sur le bureau ». Écran et dossiers FICTIFS : la
demande d'extinction est seulement notée, les dossiers sont créés dans le dossier du bac à sable. Un dossier n'est créé
qu'à l'emplacement dit, après « oui », profil, emplacement et collision revérifiés ; aucun succès sans relecture, rien de
remplacé, noms refusés par Windows refusés ici, voisins (PC, télé, fichiers) laissés tranquilles."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_actions_bureau as B, jarvis_extras, jarvis_enfant, jarvis_profils
from unittest.mock import patch
ok, ecran = [], []
c = b.c
RACINE = os.path.join(b.DOSSIER, "essai-bureau")
LIEUX = {k: os.path.join(RACINE, k) for k in ("bureau", "documents", "telechargements")}
for d in LIEUX.values():
    os.makedirs(d, exist_ok=True)


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        return b.essayer(q)


def dire(q):
    """Par le moteur, sans effacer la confirmation en attente (b.essayer l'efface à chaque phrase)."""
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([q], annoncer=lambda *a, **k: None)
    return str(r), list(b.bloque)


def demander(q):
    """La question de confirmation, puis l'action qui attend le « oui » (ou None si rien n'attend)."""
    c._attente = None
    r = B.commande(q, q)
    action = c._attente[0] if c._attente else None
    c._attente = None
    return r, action


def contenu():
    return {k: sorted(os.listdir(d)) for k, d in LIEUX.items()}


print("0. Le vrai PC est hors d'atteinte pendant les essais")
for nom, appel in [("éteindre l'écran", B._eteindre_ecran), ("trouver le bureau", lambda: B._emplacement("bureau"))]:
    try:
        appel()
        verifier(False, f"{nom} : refusé pendant les essais")
    except PermissionError:
        verifier(True, f"{nom} : refusé pendant les essais")
r = B.commande("éteins l'écran")
verifier(r == "Je n'ai pas pu demander à Windows d'éteindre l'écran. " + B.RIEN, "sans double : l'échec est dit, pas un succès", r)
r = B.commande("crée un dossier vacances sur le bureau", "crée un dossier vacances sur le bureau")
verifier(r == "Je n'ai pas trouvé le bureau sur ce PC. " + B.RIEN and b.c._attente is None, "sans double : aucun dossier, aucune confirmation, dit", r)
B._action_ecran = lambda: ecran.append("demande")
B._source_emplacement = lambda cle: LIEUX[cle]

print("1. Écran")
for q in ["éteins l'écran", "Jarvis, éteins l'écran s'il te plaît", "mets l'écran en veille", "tu peux éteindre mon écran", "coupe les écrans", "éteins le moniteur"]:
    del ecran[:]
    r = B.commande(q)
    verifier(ecran == ["demande"] and r.startswith("J'ai demandé à Windows d'éteindre l'écran.") and "C'est fait" not in r, f"« {q} » : une demande, annoncée comme une demande", r)
del ecran[:]
traitee, r, effets = moteur("éteins l'écran")
verifier(traitee and ecran == ["demande"] and not effets, "par le moteur : réponse locale, aucun autre effet", (r, effets))
B._action_ecran = lambda: (_ for _ in ()).throw(OSError("fictif"))
r = B.commande("éteins l'écran")
verifier(r == "Je n'ai pas pu demander à Windows d'éteindre l'écran. " + B.RIEN, "Windows refuse : dit", r)
B._action_ecran = lambda: ecran.append("demande")
del ecran[:]
for q in ["éteins le pc", "éteins la télé", "éteins l'écran de la télé", "éteins la lumière", "mets le pc en veille", "éteins l'ordinateur", "allume l'écran",
          "fais une capture d'écran", "partage l'écran", "éteins tout", "mets en veille", "l'écran est éteint"]:
    verifier(B.commande(q) is None and not ecran, f"« {q} » : pas cette action")

print("2. Dossier : question, « oui », création relue")
vide = contenu()
for q, cle, nom, ou in [("crée un dossier vacances sur le bureau", "bureau", "vacances", "sur le bureau"),
                        ("Crée un dossier Factures 2026 dans mes documents", "documents", "Factures 2026", "dans tes documents"),
                        ("tu peux créer un nouveau dossier Été à Rome sur le bureau", "bureau", "Été à Rome", "sur le bureau"),
                        ("fais-moi un dossier nommé Projet Jardin dans les téléchargements", "telechargements", "Projet Jardin", "dans tes téléchargements"),
                        ("crée un répertoire qui s'appelle Photos de Noël sur mon bureau", "bureau", "Photos de Noël", "sur le bureau"),
                        ("crée un dossier Crée sur le bureau", "bureau", "Crée", "sur le bureau")]:
    avant = contenu()
    r, effets = dire(q)
    verifier(r == f"Créer un dossier vide « {nom} » {ou} ? Dis oui pour confirmer." and contenu() == avant and not effets,
             f"« {q} » : la question relit le nom et l'emplacement, rien n'est créé", (r, effets))
    r, effets = dire("oui")
    crees = {k: sorted(set(contenu()[k]) - set(avant[k])) for k in LIEUX}
    verifier(crees == {k: ([nom] if k == cle else []) for k in LIEUX} and os.path.isdir(os.path.join(LIEUX[cle], nom))
             and r == f"C'est fait, le dossier « {nom} » est créé {ou}." and not effets, f"… « oui » : un seul dossier, « {nom} », au seul endroit dit", (r, crees))
verifier(sorted(os.listdir(RACINE)) == sorted(LIEUX), "rien n'a été créé à côté des trois emplacements", os.listdir(RACINE))
for reponse in ["non", "annule", "peut-être", "oui mais pas maintenant"]:
    avant = contenu()
    dire("crée un dossier refusé sur le bureau")
    dire(reponse)
    dire("oui")
    verifier(contenu() == avant, f"réponse « {reponse} », puis « oui » tardif : rien créé")
avant = contenu()
dire("crée un dossier tardif sur le bureau")
c._attente = (c._attente[0], 0)
dire("oui")
verifier(contenu() == avant, "« oui » après le délai : rien créé")
with patch.dict(sys.modules, {"jarvis_commandes": None}):
    r = B.commande("crée un dossier seul sur le bureau", "crée un dossier seul sur le bureau")
verifier(r == "Je ne peux pas te demander confirmation ici, donc je ne crée pas le dossier. " + B.RIEN and contenu() == avant, "sans confirmation possible : rien créé", r)

print("3. Collisions : jamais remplacé, jamais fusionné")
open(os.path.join(LIEUX["bureau"], "vacances", "photo fictive.txt"), "w").write("contenu fictif")
open(os.path.join(LIEUX["documents"], "notes fictives"), "w").write("x")
avant = contenu()
for q, dit in [("crée un dossier vacances sur le bureau", "« vacances » existe déjà sur le bureau. "), ("crée un dossier VACANCES sur le bureau", "« VACANCES » existe déjà sur le bureau. "),
               ("crée un dossier notes fictives dans mes documents", "« notes fictives » existe déjà dans tes documents. ")]:
    r, action = demander(q)
    verifier(r == dit + B.RIEN and action is None and contenu() == avant, f"« {q} » : dit, aucune confirmation ouverte", r)
verifier(os.listdir(os.path.join(LIEUX["bureau"], "vacances")) == ["photo fictive.txt"] and os.path.isfile(os.path.join(LIEUX["documents"], "notes fictives")),
         "le dossier existant garde son contenu, le fichier homonyme est intact")
r, action = demander("crée un dossier course sur le bureau")
os.mkdir(os.path.join(LIEUX["bureau"], "course"))
open(os.path.join(LIEUX["bureau"], "course", "arrivé entre-temps.txt"), "w").write("x")
r = action()
verifier(r == "« course » existe déjà sur le bureau. " + B.RIEN and os.listdir(os.path.join(LIEUX["bureau"], "course")) == ["arrivé entre-temps.txt"],
         "le dossier apparaît entre la demande et le « oui » : refus, contenu intact", r)
r, action = demander("crée un dossier fichier tardif sur le bureau")
open(os.path.join(LIEUX["bureau"], "fichier tardif"), "w").write("x")
r = action()
verifier("existe déjà" in r and os.path.isfile(os.path.join(LIEUX["bureau"], "fichier tardif")), "un fichier du même nom apparaît avant le « oui » : refus, fichier intact", r)

print("4. Emplacement : seulement celui qui est dit")
avant = contenu()
for q, debut in [("crée un dossier vacances", "Où veux-tu le dossier « vacances » ?"), ("crée un dossier", "Quel nom pour ce dossier, et où ?"),
                 ("crée un dossier photos dans le dossier système sur le bureau", "Je crée un dossier seulement sur le bureau"),
                 ("crée un dossier photos dans windows", "Je crée un dossier seulement sur le bureau"),
                 ("crée un dossier photos sur le disque d", "Je crée un dossier seulement sur le bureau"),
                 ("crée un dossier CON sur le bureau", "« CON » n'est pas un nom de dossier accepté"), ("crée un dossier nul.txt sur le bureau", "« nul.txt » n'est pas"),
                 ("crée un dossier a/b sur le bureau", "« a/b » n'est pas un nom"), ("crée un dossier ..\\ailleurs sur le bureau", "« ..\\ailleurs » n'est pas un nom"),
                 ("crée un dossier .. sur le bureau", None), ("crée un dossier c:temp sur le bureau", "« c:temp » n'est pas un nom"),
                 ("crée un dossier rapport. sur le bureau", None), ("crée un dossier " + "x" * 70 + " sur le bureau", "« " + "x" * 70)]:
    r, action = demander(q)
    verifier(r and r.endswith(B.RIEN) and (debut is None or r.startswith(debut)) and action is None and contenu() == avant, f"« {q[:62]} » : refusé, aucune confirmation ouverte", r)
B._source_emplacement = lambda cle: os.path.join(RACINE, "absent")
r, action = demander("crée un dossier perdu sur le bureau")
verifier(r == "Je n'ai pas trouvé le bureau sur ce PC. " + B.RIEN and action is None and not os.path.exists(os.path.join(RACINE, "absent")), "bureau introuvable : dit, rien créé ailleurs", r)
B._source_emplacement = lambda cle: "bureau relatif"
r, action = demander("crée un dossier relatif sur le bureau")
verifier(r == "Je n'ai pas trouvé le bureau sur ce PC. " + B.RIEN and action is None and not os.path.exists("bureau relatif"), "emplacement non absolu : refusé", r)
B._source_emplacement = lambda cle: LIEUX[cle]
r, action = demander("crée un dossier déplacé sur le bureau")
ailleurs = os.path.join(RACINE, "ailleurs")
os.makedirs(ailleurs, exist_ok=True)
B._source_emplacement = lambda cle: ailleurs
r = action()
verifier(r == "L'emplacement a changé depuis la demande. " + B.RIEN and os.listdir(ailleurs) == [] and contenu() == avant, "le bureau change d'endroit avant le « oui » : rien créé nulle part", r)
B._source_emplacement = lambda cle: LIEUX[cle]

print("5. Profils")
for nom, cible, fonction in [("mode invité", jarvis_extras, "invite"), ("profil enfant", jarvis_enfant, "actif")]:
    with patch.object(cible, fonction, lambda: True):
        r, action = demander("crée un dossier interdit sur le bureau")
    verifier(r == "Je ne crée pas de dossier sur ce PC en mode invité ni pour un profil enfant. " + B.RIEN and action is None and contenu() == avant, f"{nom} : refusé dès la demande", r)
    r, action = demander("crée un dossier interdit sur le bureau")
    with patch.object(cible, fonction, lambda: True):
        r = action()
    verifier(r.startswith("Je ne crée pas de dossier sur ce PC") and contenu() == avant, f"{nom} activé avant le « oui » : refusé", r)
r, action = demander("crée un dossier autre profil sur le bureau")
with patch.object(jarvis_profils, "actif", lambda: "profil-fictif-different"):
    r = action()
verifier(r == "Le profil a changé depuis la demande. " + B.RIEN and contenu() == avant, "autre profil au moment du « oui » : refusé", r)
with patch.object(jarvis_profils, "actif", lambda: (_ for _ in ()).throw(OSError("fictif"))):
    r, action = demander("crée un dossier illisible sur le bureau")
verifier(r == "Je n'ai pas pu vérifier le profil en cours. " + B.RIEN and action is None and contenu() == avant, "profil illisible : refusé", r)

print("6. Windows refuse ou ne confirme pas : jamais « c'est fait »")
r, action = demander("crée un dossier plein sur le bureau")
with patch.object(B.os, "mkdir", lambda p: (_ for _ in ()).throw(OSError("disque fictif plein"))):
    r = action()
verifier(r == "Windows a refusé de créer le dossier « plein ». " + B.RIEN and contenu() == avant, "Windows refuse : dit", r)
r, action = demander("crée un dossier fantôme sur le bureau")
with patch.object(B.os, "mkdir", lambda p: None):
    r = action()
verifier(r == "Je n'ai pas pu confirmer la création du dossier « fantôme »." and contenu() == avant, "création non relue : dit", r)
for q in ["ouvre le dossier vacances", "supprime le dossier vacances", "crée un rappel pour demain", "crée une note", "crée un fichier texte sur le bureau",
          "range le bureau", "cherche le dossier factures", "crée un raccourci sur le bureau", "ouvre mes documents", "renomme le dossier vacances"]:
    r, action = demander(q)
    verifier(r is None and action is None and contenu() == avant, f"« {q} » : pas cette action")

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
