# -*- coding: utf-8 -*-
"""2.23 (n° 155, 204, 223, 225) : plusieurs demandes dans une phrase. Les DEUX sont faites, ou aucune n'est perdue en silence.
Copie isolée : on regarde les fichiers écrits (liste, notes, rappels) et les actions bloquées."""
import contextlib, io, json, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
D = os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="deux_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_multi as M
import jarvis_pratique
BONS, RATES = 0, 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", detail)


def fichiers(motif):
    t = ""
    for b, _, fs in os.walk(D):
        for f in fs:
            if motif in f and not f.endswith((".verrou", ".tmp")):
                t += open(os.path.join(b, f), encoding="utf-8", errors="replace").read()
    return t.lower()


def dire(p):
    for b, _, fs in os.walk(D):
        for f in fs:
            if f.startswith(("liste", "notes", "rappels")):
                os.remove(os.path.join(b, f))
    c._annuler_confirmation()
    c._derniere_locale.update(texte="", quand=0.0)
    del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))
    return r, " ".join(map(str, bac.bloque)), len(c._lire_rappels()), fichiers("liste"), fichiers("note")


r, a, n, l, _ = dire("mets un minuteur de 5 minutes et ajoute du lait à la liste"); note(n == 1 and "lait" in l and "minuteur" not in l, "minuteur + liste", (r, n, l))
r, a, n, l, _ = dire("ajoute du lait à la liste et mets un minuteur de 5 minutes"); note(n == 1 and "lait" in l and "minuteur" not in l, "liste + minuteur", (r, n, l))
r, a, n, l, _ = dire("ajoute du beurre à la liste de courses et mets le volume à 30"); note("beurre" in l and "volume à 30" in a and "volume" not in l, "liste + volume", (r, a, l))
r, a, n, l, _ = dire("ajoute du pain et du lait à la liste de courses et lis-moi la liste"); note("pain" in l and "lait" in l and "lis" not in l and "pain" in r.lower(), "deux articles + lecture", (r, l))
r, a, n, l, k = dire("note acheter des piles et mets un minuteur de 5 minutes"); note(n == 1 and "piles" in k and "minuteur" not in k, "note + minuteur", (r, n, k))
r, a, n, l, k = dire("note que paul arrive et repart demain"); note("repart demain" in k, "une note avec « et » reste entière", (r, k))
r, a, n, l, _ = dire("rappelle-moi d'appeler paul demain à 9h et mets un réveil à 7h"); note(n == 2, "rappel + réveil", (r, n))
r, a, n, l, _ = dire("rappelle-moi de fermer les volets et de sortir le chien à 20h"); note(n == 1, "un rappel avec « et » reste un rappel", (r, n))
r, a, n, l, _ = dire("ajoute du pain, du lait et des œufs à la liste"); note(all(x in l for x in ("pain", "lait", "ufs")), "trois articles", (r, l))
r, a, n, l, _ = dire("ajoute du sucre, euh non, du sel à la liste"); note("sel" in l and "sucre" not in l, "« euh non » remplace l'article", (r, l))
r, a, n, l, _ = dire("quelle heure est-il et mets un minuteur de 3 minutes"); note(n == 1 and "il est " in r.lower(), "l'heure + minuteur", (r, n))
r, a, n, l, _ = dire("mets un minuteur de 5 minutes et 30 secondes"); note(n == 1, "5 minutes et 30 secondes : un seul minuteur", (r, n))


def etapes(p):
    plan = M.analyser(p, c._propre)
    return [e["t"] for e in plan["etapes"]] if plan and plan.get("etapes") else plan and plan.get("type")


for p, attendu in (("ouvre chrome, le bloc-notes et la calculatrice", ["ouvre chrome", "ouvre le bloc-notes", "ouvre la calculatrice"]),
                   ("ouvre chrome, ah non, firefox", ["ouvre firefox"]), ("ferme chrome puis éteins l'écran", ["ferme chrome", "éteins l'écran"]),
                   ("mets la chanson j'ouvre et je ferme", None), ("cherche comment ouvrir et fermer une porte", "libre"),
                   ("envoie un mail à paul pour lui dire que je pars et ferme bien la porte", "libre"), ("mets le son à 20 et la luminosité à 50", None)):
    note(etapes(p) == attendu, p, etapes(p))
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
