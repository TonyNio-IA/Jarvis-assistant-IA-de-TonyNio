# -*- coding: utf-8 -*-
"""2.17 (objectif 2, exemple du cahier) : « Je n'ai pas entendu le passage précédent » recule la vidéo, sans durée dite.
Bac à sable : aucune touche n'est envoyée (les touches sont remplacées par un témoin) ; la fenêtre au premier plan est
simulée. Vérifie aussi qu'aucun recul n'a lieu sans vidéo devant, et que « recule de 30 secondes » marche toujours."""
import contextlib, io, os, sys, threading
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_pratique as P
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

TOUCHES = []
P.touches = lambda *codes, repetitions=1: TOUCHES.append((codes, repetitions))
P._plus_tard = lambda *codes, repetitions=1: TOUCHES.append((codes, repetitions))
class _Minuteur:                         # les touches partent tout de suite, dans l'essai
    def __init__(self, d, f): self.f = f
    def start(self): self.f()
P.threading = type("T", (), {"Timer": _Minuteur, "Thread": threading.Thread})
FENETRE = {"titre": ""}
P._fenetre_active = lambda: FENETRE["titre"]

def dit(p, titre):
    FENETRE["titre"] = titre
    del TOUCHES[:]
    c._attente = None
    c.DERNIER_MODULE["nom"] = ""
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", c.DERNIER_MODULE.get("nom", ""), list(TOUCHES)

YT, VLC, BLOC = "Ma vidéo - YouTube - Google Chrome", "film.mkv - Lecteur multimédia VLC", "notes.txt - Bloc-notes"
CAS_RECUL = [("je n'ai pas entendu le passage précédent", YT, 20), ("j'ai pas compris ce qu'il a dit", YT, 10),
             ("reviens un peu en arrière", VLC, 10),
             # inédites
             ("on a raté la réplique d'avant", YT, 20), ("Jarvis, remets-moi ce passage", VLC, 10),
             ("j'ai loupé ce qu'elle vient de dire", YT, 10), ("rembobine un petit peu", VLC, 10)]
for p, titre, s in CAS_RECUL:
    r, m, t = dit(p, titre)
    verifier(m == "pratique.passage" and f"Je recule de {s} secondes" in r and t, f"« {p} » : recule de {s} s ({m})", f"{r} {t}")
r, m, t = dit("je n'ai pas entendu le passage précédent", YT)
verifier(t == [((0x4A,), 2)], "YouTube : touche J deux fois pour 20 s (mécanique existante réutilisée)", t)
# « au début » : la règle EXISTANTE de jarvis_demandes (touche « précédent » du clavier multimédia), étendue en 2.17
import jarvis_demandes as D
D._touche = lambda code: TOUCHES.append(((code,), 1))
for p in ("remets la vidéo au début", "redémarre la vidéo", "recommence le film", "recommence l'épisode"):
    r, m, t = dit(p, VLC)
    verifier("début" in r and t == [((0xB1,), 1)], f"« {p} » : retour au début ({m})", f"{r} {t}")
for p in ("je n'ai pas entendu le passage précédent", "reviens un peu en arrière"):
    r, m, t = dit(p, BLOC)
    verifier(m != "pratique.passage" and not t, f"sans vidéo devant : « {p} » n'appuie sur rien ({m or '-'})")
r, m, t = dit("recule de 30 secondes", YT)
verifier("Je recule de 30 secondes" in r and t, "« recule de 30 secondes » marche toujours", r)
r, m, t = dit("reviens un peu plus tard", YT)
verifier(m != "pratique.passage", "« reviens un peu plus tard » n'est pas un recul", m)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
