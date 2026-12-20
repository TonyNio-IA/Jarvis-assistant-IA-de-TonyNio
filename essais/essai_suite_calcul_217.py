# -*- coding: utf-8 -*-
"""2.17 (objectifs 1 et 3) : « et divisé par deux », « fois trois » juste après un calcul portent sur le résultat précédent.
Jamais sans calcul récent, jamais d'un profil à l'autre, jamais sur une phrase qui n'est pas une opération. Bac à sable."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_pratique as P
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def dialogue(*phrases, vide=True):
    if vide:
        P._dernier_calcul.update(valeur=None, quand=0.0, profil="")
        b.c._derniere_locale.clear()
    b.c._attente = None
    tours = []
    for q in phrases:
        del b.bloque[:]
        with contextlib.redirect_stdout(io.StringIO()):
            r = b.c.commande_instantanee([q], annoncer=lambda *a, **k: None)
        tours.append((str(r), [str(e) for e in b.bloque]))
    return tours


for phrases, attendu in [(("combien font douze fois douze", "et divisé par deux"), "Ça fait 72."), (("combien font 8 plus 2", "fois trois"), "Ça fait 30."),
                         (("calcule 100 moins 40", "et moins 10", "puis fois 2"), "Ça fait 100."), (("combien font 3 moins 10", "fois 2"), "Ça fait -14."),
                         (("combien font 10 divisé par 4", "et multiplié par 4"), "Ça fait 10."), (("combien font 2 plus 2", "plus 3 fois 2"), "Ça fait 10."),
                         (("combien font 5 fois 5", "divisé par zéro"), "On ne peut pas diviser par zéro.")]:
    t = dialogue(*phrases)
    verifier(t[-1][0] == attendu and not t[-1][1], f"« {' » puis « '.join(phrases)} » → {attendu}", t)
for q in ["et divisé par deux", "fois trois", "plus 5", "moins fort", "plus tard", "et plus de lumière"]:
    t = dialogue(q)
    verifier("Ça fait" not in t[0][0], f"sans calcul avant : « {q} » n'est pas un calcul", t)
for q in ["plus fort", "moins vite", "et plus tard", "fois", "plus de son", "moins de bruit s'il te plaît"]:
    t = dialogue("combien font 6 fois 7", q)
    verifier("Ça fait" not in t[-1][0], f"après un calcul : « {q} » n'est pas une opération", t)
dialogue("combien font 6 fois 7")
P._dernier_calcul["quand"] -= 200
verifier(P.commande_calcul("fois deux") is None, "plus de deux minutes après : rien")
dialogue("combien font 6 fois 7")
P._dernier_calcul["profil"] = "autre-profil-fictif"
verifier(P.commande_calcul("fois deux") is None, "autre profil : jamais le résultat de l'autre")
for q, attendu in [("combien font douze fois douze", "Ça fait 144."), ("7 fois 8", "Ça fait 56."), ("calcule 9 plus 1", "Ça fait 10.")]:
    t = dialogue(q)
    verifier(t[0][0] == attendu, f"« {q} » : réponse habituelle", t)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
