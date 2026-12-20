# -*- coding: utf-8 -*-
"""2.17 (objectif 3) : se reprendre et enchaîner sans tout redire.
« en fait 20 », « euh… attends, plutôt 8 minutes », « ah non, 50 » ; « combien de temps il reste » (minuteur) ;
« non, à 19 h » après un rappel (remplacé, jamais deux, le minuteur voisin intact) ; « annule » juste après un rappel ;
« non, Edge » après « ouvre Chrome » ; « et à New York ? », « et de chiens » (consultations seulement).
Bac à sable : rien n'est ouvert, rappels dans un dossier provisoire, aucune donnée réelle."""
import contextlib, io, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
# Comme la suite, comparer le texte naturel. Les deux tons sont testes par essai_tons_memoire_217.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_reprise as R
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

def rappels():
    return [r for r in c._lire_rappels() if r.get("quand", 0) > time.time()]

def vider():
    with c._verrou_rappels:
        c._ecrire_rappels([])

verifier(os.path.abspath(c.jarvis_config.chemin("rappels.json")).lower().startswith(
    os.path.abspath(tempfile.gettempdir()).lower()), "rappels dans un dossier provisoire")
vider()
dit("mets un minuteur de 10 minutes")
dit("non, 15 minutes")
r = dit("en fait 20")
verifier("20 minutes" in r and len(rappels()) == 1, "« en fait 20 » corrige le minuteur (un seul)", (r, rappels()))
r = dit("combien de temps il reste")
verifier("19 minutes" in r or "20 minutes" in r, "« combien de temps il reste » : le minuteur en cours", r)
vider()
dit("mets un minuteur de 5 minutes")
r = dit("euh... attends, plutôt 8 minutes")
verifier("8 minutes" in r and len(rappels()) == 1, "« euh… attends, plutôt 8 minutes »", (r, rappels()))
vider()
r = dit("combien de temps il reste")
verifier("reste" not in r.lower() or "aucun" in r.lower() or r == "", "sans minuteur : pas de réponse inventée", r)
dit("mets le volume à 30")
r = dit("ah non, 50")
verifier("50" in r, "« ah non, 50 » après le volume", r)

# rappel corrigé : jamais deux, le minuteur voisin n'est pas touché
vider()
dit("mets un minuteur de 4 minutes")
dit("rappelle-moi de sortir le linge à 20 heures")
r = dit("non, à 21 heures")
rs = rappels()
linge = [x for x in rs if "linge" in str(x.get("message"))]
minut = [x for x in rs if str(x.get("message", "")).startswith("Le minuteur")]
verifier("21 heures" in r and len(linge) == 1 and len(minut) == 1 and abs(minut[0]["quand"] - time.time() - 240) < 30,
         "« non, à 21 heures » : rappel remplacé, minuteur de 4 min intact", (r, rs))
r = dit("annule")
verifier("annule ce rappel" in r and not [x for x in rappels() if "linge" in str(x.get("message"))] and len(rappels()) == 1,
         "« annule » juste après : ce rappel seulement", (r, rappels()))
r = dit("annule")
verifier("annule ce rappel" not in r, "un 2e « annule » ne supprime rien d'autre", r)

# objets et suites
r1 = dit("ouvre chrome")
r2 = dit("non, edge")
attendu = dit("ouvre edge")
verifier(r2 == attendu, "« non, edge » après « ouvre chrome » = « ouvre edge »", (r2, attendu))
dit("ouvre chrome")
r = dit("non merci")
verifier("ouvre" not in r.lower() or "merci" not in r.lower(), "« non merci » n'ouvre rien", r)
dit("quelle heure est-il")
r = dit("et à New York ?")
verifier("New York" in r, "« et à New York ? » après l'heure", r)
r = dit("et à Tokyo")
verifier("Tokyo" in r, "« et à Tokyo » enchaîné", r)
dit("cherche des images de chats")
r = dit("et de chiens")
verifier("chiens" in r and "chats" not in r, "« et de chiens » après des images de chats", r)
# fonctions pures
verifier(R.suite_et("et à Paris", "quel temps fera-t-il demain à Lyon") == "quel temps fera-t-il demain à Paris",
         "suite_et : météo, le lieu remplacé")
verifier(R.suite_et("et à Paris", "météo de Lyon") == "météo à Paris", "suite_et : « de Lyon » → « à Paris »")
verifier(R.suite_et("et à Paris", "mets un minuteur de 5 minutes") is None, "suite_et : jamais pour une action")
verifier(R.corriger("ouvre chrome", "merci", objets=True) is None and R.corriger("ouvre chrome", "pas maintenant", objets=True) is None,
         "corriger : une remarque n'est pas un nom")
verifier(R.corriger("ouvre chrome", "edge", objets=True) == "ouvre edge" and R.corriger("ouvre chrome", "edge") is None,
         "corriger : le nom remplacé seulement après coup (dans la phrase : jarvis_multi)")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
