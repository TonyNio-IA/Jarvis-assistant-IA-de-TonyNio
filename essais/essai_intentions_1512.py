# -*- coding: utf-8 -*-
"""15/12/2026 - registre des intentions et « Jarvis, pourquoi cette réponse ? » (jarvis_intentions).
Rien n'est fait sur le PC : seules les fonctions du registre sont essayées, et le texte des programmes est lu."""
import os, re, sys, tempfile, time
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_intentions_"))   # par prudence
sys.path.insert(0, RACINE)
os.chdir(RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_intentions as I

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


# 1. la question est reconnue sous ses formes courantes
QUESTIONS = ["pourquoi tu as répondu ça", "pourquoi tu m'as répondu ça ?", "pourquoi cette réponse",
             "Jarvis, pourquoi cette réponse ?", "pourquoi tu as dit ça", "pourquoi t'as fait ça",
             "pourquoi vous avez répondu cela", "qu'est-ce qui t'a fait répondre ça", "comment tu as compris ma demande",
             "quelle partie de Jarvis a répondu", "qui a répondu", "pourquoi ta réponse", "pourquoi tu m’as dit ça"]
I._historique.clear()
verifier(all("rien à expliquer" in (I.commande(q) or "") for q in QUESTIONS), "les 13 formes de la question sont reconnues")

# 2. jamais une autre question
AUTRES = ["pourquoi le ciel est bleu", "pourquoi tu ne réponds pas", "pourquoi tu as dit que la météo était mauvaise",
          "qui a répondu au téléphone hier", "pourquoi ça ne marche pas", "réponds-moi", "dis-moi pourquoi les chats ronronnent",
          "qui a gagné le match", "pourquoi tu as ouvert Chrome"]
verifier(all(I.commande(a) is None for a in AUTRES), "aucune autre question n'est prise (dont « pourquoi tu as ouvert Chrome » sans action récente)")

# 3. l'explication dit qui a répondu
I.noter("monte le son", "volume", "local")
r = I.commande("pourquoi cette réponse")
verifier("« monte le son »" in r and "volume" in r and "sans l'intelligence artificielle" in r, "commande locale : l'étape est nommée")
I.noter("raconte-moi une histoire", None, "ia")
verifier("intelligence artificielle" in I.commande("pourquoi tu as dit ça") and "aucune commande" in I.commande("pourquoi tu as dit ça"),
         "demande partie à l'IA : c'est dit")
I.noter("ferme l'ordi", "aiguilleur:commandes", "local")
verifier("traduite en une commande connue" in I.pourquoi(), "aiguilleur : la traduction est dite")
I.noter("meteo demain", "meteo.commande", "local")
verifier("jarvis_meteo.py" in I.pourquoi(), "étape « module.fonction » : le bon fichier")
I.noter("x", "demandes1412", "local")
verifier("jarvis_demandes1412.py" in I.pourquoi(), "étape du registre : son fichier")

# 4. la question ne remplace pas la demande qu'elle explique
I.noter("ouvre Chrome", "ouvrir", "local")
I.noter("pourquoi cette réponse", "pourquoi", "local")
verifier("ouvre Chrome" in I.pourquoi(), "la question elle-même n'est pas retenue")
verifier("ouvre Chrome" in (I.commande("pourquoi tu as ouvert Chrome") or ""), "« pourquoi tu as ouvert Chrome » juste après : expliqué")
for x in I._historique:
    x["t"] -= 3600
verifier(I.commande("pourquoi tu as ouvert Chrome") is None, "... mais une heure après, elle repart à l'IA comme avant")

# 5. le registre couvre chaque étape nommée dans la cascade de jarvis_commandes
src = open(os.path.join(RACINE, "jarvis_commandes.py"), encoding="utf-8").read()
noms = set(re.findall(r'\(\s*"([a-z0-9_]+)",\s*lambda', src)) | set(re.findall(r'DERNIER_MODULE\["nom"\] = "([a-z_]+)"', src))
manquants = sorted(n for n in noms if n not in I.ETAPES)
verifier(not manquants, f"chaque étape nommée a sa ligne dans le registre ({len(noms)} noms){' : manque ' + ', '.join(manquants) if manquants else ''}")
fichiers = {f for _, f in I.ETAPES.values()}
absents = sorted(f for f in fichiers if not os.path.exists(os.path.join(RACINE, f + ".py")))
verifier(not absents, "chaque fichier du registre existe" + (f" (absents : {absents})" if absents else ""))

# 6. branchements : jarvis_claude note chaque demande (locale, tâches, IA), jarvis_commandes pose la question en premier
cl = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier(cl.count("_noter_intention(") >= 4 and '"ia")' in cl and '"taches", "taches")' in cl, "jarvis_claude note les trois cas")
verifier(src.index("jarvis_intentions.commande(") < src.index("textes = jarvis_comprendre.suivi(textes, _propre) or textes"),
         "la question passe avant le suivi de conversation")

# 7. pas d'erreur sur des entrées étranges
try:
    I.commande(None), I.commande(""), I.noter(None), I.pourquoi({"dit": "", "etape": None, "par": "local"})
    verifier(True, "entrées vides : pas d'erreur")
except Exception as e:
    verifier(False, f"erreur : {e!r}")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
