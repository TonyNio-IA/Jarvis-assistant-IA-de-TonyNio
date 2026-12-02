"""1.80 : les réponses données par Gemini sont notées « gemini » dans les rapports (et plus « claude »). Réglages et journal temporaires."""
import ast, os, sys, json, time, tempfile
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_rapports as R

echecs = []
def verifier(nom, ok):
    print(("OK   " if ok else "ECHEC"), nom)
    if not ok:
        echecs.append(nom)

# 1. qui répond : la fonction de jarvis_claude, extraite sans importer tout Jarvis
arbre = ast.parse(open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read())
ns = {"_secours_dernier": {"nom": None}}
for n in arbre.body:
    if isinstance(n, ast.FunctionDef) and n.name == "_qui_a_repondu":
        exec(compile(ast.Module([n], []), "x", "exec"), ns)
f, d = ns["_qui_a_repondu"], ns["_secours_dernier"]
verifier("personne d'autre que Claude : « claude »", f() == "claude")
d["nom"] = "Gemini (Google)"; verifier("Gemini : « gemini »", f() == "gemini")
d["nom"] = "gemini"; verifier("gemini en minuscules : « gemini »", f() == "gemini")
d["nom"] = "Groq"; verifier("Groq : « secours »", f() == "secours")
d["nom"] = "Ollama"; verifier("Ollama : « locale » (1.86 : IA sur le PC)", f() == "locale")
d["nom"] = ""; verifier("nom vide : « claude »", f() == "claude")

# 2. les rapports gardent « gemini » (réglages temporaires, rien d'envoyé)
dossier = tempfile.mkdtemp()
R.FICHIER = os.path.join(dossier, "rapports.json")
R._donnees = None
with open(R.FICHIER, "w", encoding="utf-8") as fh:
    json.dump({"niveau": "complet", "choisi_le": time.time() - 9999, "bascule_165": True, "bascule_175": True, "bascule_176": True}, fh)
notes = []
R.noter = lambda genre, **kw: notes.append((genre, kw))
R.reponse("quelle est la capitale de la France", "gemini", 2.5)
verifier("réponse Gemini : par = gemini", any(g == "reponse" and k.get("par") == "gemini" for g, k in notes))
verifier("demande Gemini gardée (comme pour Claude)", any(g == "demande_claude" for g, k in notes))
notes.clear()
R.reponse("quelle heure est-il", "local", 0.1)
verifier("réponse locale : pas de demande_claude", not any(g == "demande_claude" for g, k in notes))
notes.clear()
R.conversation("raconte une blague", "Voici une blague", "gemini", "")
verifier("conversation Gemini : par = gemini", any(g == "conversation" and k.get("par") == "gemini" for g, k in notes))
notes.clear()
R.conversation("raconte une blague", "Voici une blague", "secours", "")
verifier("conversation autre assistant : par = secours", any(g == "conversation" and k.get("par") == "secours" for g, k in notes))

# 3. le bilan compte les réponses de Gemini à part
evenements = [{"genre": "reponse", "par": "claude", "duree_s": 4.0, "t": 1}, {"genre": "reponse", "par": "gemini", "duree_s": 2.0, "t": 2},
              {"genre": "reponse", "par": "gemini", "duree_s": 3.0, "t": 3}, {"genre": "reponse", "par": "local", "duree_s": 0.1, "t": 4}]
R._lire_journal = lambda ignores=None: list(evenements)
try:
    rap = R.construire_rapport()[0]
    s = rap["statistiques"]
    verifier("bilan : 1 Claude, 2 Gemini, 1 local", (s["claude"], s["gemini"], s["locales"], s["demandes"]) == (1, 2, 1, 4))
except Exception as erreur:
    verifier("bilan : construire_rapport a échoué : %r" % (erreur,), False)

print("TOUT EST BON" if not echecs else "%d ECHEC(S)" % len(echecs))
sys.exit(1 if echecs else 0)
