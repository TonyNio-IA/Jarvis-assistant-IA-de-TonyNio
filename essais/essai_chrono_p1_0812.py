# -*- coding: utf-8 -*-
"""P1 (08/12/2026) : une réponse de 3 s ou plus dit dans le rapport quelles étapes ont été longues (compte, Claude,
rattrapage, assistants, Wikipédia, notes, agenda, commandes...). Sans Claude, la réponse reste immédiate."""
import os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_chrono_0812_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_SANS_COFFRE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


import jarvis_claude as JC
JC.CLAUDE_EXE = os.path.join(PROVISOIRE, "absent", "claude.exe")
JC.recherche_seule = lambda demande: None          # pas d'Internet dans l'essai
import jarvis_assistants
jarvis_assistants.utilisable_maintenant = lambda: False   # ni Gemini ni IA locale branchés (comme sur le PC 1716b1)

# le détail n'apparaît qu'à partir de 3 s, et seulement les étapes d'au moins 0,5 s
JC._chrono.clear()
JC._chrono.update({"avant": 0.1, "notes": 25.2, "claude": 0.2})
verifier("réponse de 27 s : l'étape longue est nommée", JC._chrono_detail(27.5) == " (notes 25.2 s)")
verifier("réponse de 1 s : aucun détail", JC._chrono_detail(1.0) == "")
JC._chrono.clear()
verifier("aucune étape longue : aucun détail", JC._chrono_detail(5) == "")
t = time.time() - 2
JC._chrono_noter("essai", t)
JC._chrono_noter("essai", t)
verifier("une étape répétée s'additionne", 3.9 < JC._chrono["essai"] < 4.5)
JC._chrono_noter("mauvais", "pas un nombre")        # ne doit jamais lever d'erreur
verifier("une valeur fausse ne casse rien", True)

# sans Claude : réponse immédiate, et les étapes sont chronométrées
JC._chrono.clear()
debut = time.time()
r, erreur = JC.demander_avec_secours("raconte-moi une blague sur les chats", "raconte-moi une blague sur les chats")
duree = time.time() - debut
verifier(f"sans Claude, réponse en moins de 2 s ({duree:.2f} s)", duree < 2)
verifier("une réponse est donnée", bool(r))
verifier("étapes compte et claude chronométrées", "compte" in JC._chrono and "claude" in JC._chrono)
print(f"\n{ok} OK, {ko} RATÉ(S)")
sys.exit(1 if ko else 0)
