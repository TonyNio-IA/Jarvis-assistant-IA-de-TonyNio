# -*- coding: utf-8 -*-
"""2.23 : les demandes polies (n° 290, 293) et la création d'une routine (n° 139, 264). Copie isolée, rien n'est fait sur le PC."""
import contextlib, io, os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="poli_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_nature as N, jarvis_routines as R
BONS = RATES = 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:260])


def dire(p, neuf=True):
    if neuf: c._annuler_confirmation(); c._derniere_locale.update(texte="", quand=0.0)
    del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p], annoncer=lambda *a, **k: None)


# 1. la mise au propre
FORM = ["serait-il possible de {i}", "est-ce que tu pourrais {i}", "j'aimerais que tu {s}", "tu peux {i} s'il te plaît", "je voudrais que tu {s}", "ça te dérange de {i}", "tu veux bien {i}", "essaie de {i}", "il faudrait {i}", "bon {o}", "euh {o}", "{o} merci", "{o} stp", "pouvez-vous {i} s'il vous plaît ?"]
O = [("mets un minuteur de 5 minutes", "mettre", "mettes"), ("baisse le son", "baisser", "baisses"), ("ajoute du lait à la liste de courses", "ajouter", "ajoutes"), ("raconte une blague", "raconter", "racontes"), ("lis ma liste de courses", "lire", "lises"),
     ("lance un chronomètre", "lancer", "lances"), ("traduis bonjour en anglais", "traduire", "traduises"), ("ouvre youtube", "ouvrir", "ouvres"), ("note que Paul arrive lundi", "noter", "notes")]
for o, i, s in O:
    dire(o); ref = dire(o); module = c.DERNIER_MODULE.get("nom"); suite = o.split(" ", 1)[1]
    for f in FORM:
        p = f.replace("de {i}", ("d'" if i[0] in "aàeéiouh" else "de ") + "{i}").format(o=o, i=i + " " + suite, s=s + " " + suite)
        r = dire(p)
        note(r is not None and c.DERNIER_MODULE.get("nom") == module and not re.search(r"minuteur (?!de |pour|en )\w+", str(r).lower()), p, (r, c.DERNIER_MODULE, module))
for p in ("est-ce que tu peux lire dans les pensées", "il faudrait que je dorme", "tu veux jouer", "je voudrais une pizza", "merci", "allez les bleus", "ça te dérange", "bon courage", "tu peux chanter ?", "tu peux faire quoi ?", "n'oublie pas de fermer la porte", "est-il possible de vivre sur mars",
          "mets de la musique", "ouvre la calculatrice", "tu peux envoyer des mails ?", "bonjour jarvis", ""):
    note(N.sans_politesse(p) == p, f"« {p} » reste telle quelle", N.sans_politesse(p))

# 2. la routine
R._garder_vrai = R._garder; GARDEES = []
R._garder = lambda profil, nom, actions: GARDEES.append((nom, list(actions)))


def creer(*suite):
    R._remise_a_zero(); del GARDEES[:]
    return [str(dire(p, neuf=False)) for p in ("crée une routine",) + suite]


for fin in ("c'est tout", "C'est tout, merci.", "non c'est bon", "rien d'autre", "stop", "voilà", "terminé"):
    L = creer("mode essai", "ouvre chrome", "mets le volume à 30", fin, "oui")
    note(len(GARDEES) == 1 and len(GARDEES[0][1]) == 2 and "gard" in L[-1].lower(), f"« {fin} » finit la routine", (L[-2:], GARDEES))
L = creer("mode essai", "ouvre chrome", "est-ce que j'ai un rappel pour le garage ?", "c'est tout", "oui")
note("Noté" not in L[3] and "ensuite" not in L[3] and len(GARDEES) == 1 and len(GARDEES[0][1]) == 1, "une question reçoit sa réponse, la routine continue", (L, GARDEES))
L = creer("mode essai", *["mets le volume à %d" % n for n in range(10, 90, 10)], "quelle heure est-il ?", "oui")
note("huit actions" not in L[-2] and len(GARDEES) <= 1, "à huit actions, les autres demandes ne sont plus avalées", L[-3:])
L = creer("mode essai", "ouvre chrome", "annule"); note("annulé" in L[-1] and not GARDEES, "annule", L)
R._remise_a_zero()
note("routine" not in str(dire("c'est tout")).lower(), "« c'est tout » hors routine : comme avant", dire("c'est tout"))
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
