import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import sys, time; sys.path.insert(0, _RACINE)
import jarvis_rapports as r, jarvis_tablette as t
sys.stdout.reconfigure(encoding="utf-8")
# 20/12/2026 : un vrai verdict. Avant, cet essai affichait ses résultats sans jamais pouvoir être rouge.
_notes = []
def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))
notes = []
r.noter = lambda genre, **i: notes.append((genre, i))
t.mode_essai = lambda: False
r.niveau = lambda: "technique"   # 22/12/2026 : niveau fixé par l'essai (avant, il dépendait du niveau réel du PC)
t._rapport_tablette("raconte-moi une histoire de pirates", "claude", time.time() - 2, {"enfant": True})
t._rapport_tablette("quelle heure est-il", "local", time.time() - 0.3, {"enfant": False})
t._rapport_tablette("c'est quoi la capitale du Pérou", "claude", time.time() - 4, {"enfant": False}, reponse="Lima.")
for g, i in notes: print(g, i)
enfant_textes = [i for g, i in notes[:1]]
print("enfant : aucun texte envoyé :", all("demande" not in i and "texte" not in i for g, i in notes[:1]) and len([n for n in notes if n[0]=="demande_claude"]) == 1)
enfant, adulte = str(notes[:1]), str(notes[1:])
verifier("enfant : la demande est comptée", len(notes) == 4 and notes[0][0] == "reponse", notes)
verifier("enfant : ni texte ni mot de sa demande", not any(x in enfant for x in ("pirates", "histoire", "demande", "texte")), enfant)
verifier("enfant : rien d'autre noté à son sujet", "pirates" not in adulte, adulte)
verifier("adulte : sa demande à Claude est notée une seule fois", [i.get("demande") for g, i in notes if g == "demande_claude"] == ["c'est quoi la capitale du Pérou"], adulte)
# 22/12/2026 : en rapport complet, la conversation de l'adulte est notée en plus, jamais celle de l'enfant
notes.clear()
r.niveau = lambda: "complet"
t._rapport_tablette("raconte-moi une histoire de pirates", "claude", time.time() - 2, {"enfant": True}, reponse="Il était une fois.")
t._rapport_tablette("c'est quoi la capitale du Pérou", "claude", time.time() - 4, {"enfant": False}, reponse="Lima.")
conversations = [i for g, i in notes if g == "conversation"]
verifier("rapport complet : seule la conversation de l'adulte est notée", len(conversations) <= 1 and "pirates" not in str(conversations)
         and "Il était une fois" not in str(notes), notes)
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
