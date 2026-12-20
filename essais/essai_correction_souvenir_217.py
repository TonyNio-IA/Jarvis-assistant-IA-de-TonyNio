# -*- coding: utf-8 -*-
"""2.17 (objectifs 3 et 14) : « non, docteur Bernard » juste après un souvenir en remplace la fin. Seulement dans la
minute, par la même personne, quand la correction reprend le premier mot de la fin remplacée. Souvenirs fictifs, bac à sable."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_memoire as M
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def dire(q):
    b.c._attente = None
    del b.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        r = b.c.commande_instantanee([q], annoncer=lambda *a, **k: None)
    return str(r)


def textes():
    return [f["texte"] if isinstance(f, dict) else str(f) for f in M.faits()]


r1 = dire("retiens que mon dentiste fictif s'appelle docteur Martin")
verifier("retenu" in r1.lower() and any("docteur Martin" in t for t in textes()), "le souvenir est retenu", (r1, textes()))
r = dire("non, docteur Bernard")
verifier(any(t.endswith("docteur Bernard") for t in textes()) and not any("Martin" in t for t in textes()), "« non, docteur Bernard » remplace la fin du souvenir", (r, textes()))
verifier("Bernard" in r, "la correction est dite", r)
dire("retiens que le code fictif du portail est le 1234")
r = dire("pardon, le 4321")
verifier(any(t.endswith("le 4321") for t in textes()) and not any("1234" in t for t in textes()), "« pardon, le 4321 » remplace la fin", (r, textes()))
dire("retiens que ma sœur fictive habite à Lyon")
avant = textes()
for q in ["non merci", "non, laisse tomber", "en fait non", "non", "non, Marseille", "plutôt bien", "non, baisse le son", "ah non, c'est trop fort", "non, à quelle heure"]:
    r = dire(q)
    verifier(textes() == avant, f"« {q} » : le souvenir ne change pas", (r, textes()))
r = dire("en fait à Marseille")
verifier(any(t.endswith("à Marseille") for t in textes()) and not any("Lyon" in t for t in textes()), "« en fait à Marseille » remplace la fin", (r, textes()))
dire("retiens que mon garagiste fictif s'appelle monsieur Durand")
avant = textes()
M._dernier_retenu["quand"] -= 120
dire("non, monsieur Dupont")
verifier(textes() == avant, "deux minutes après : rien ne change", textes())
dire("retiens que mon voisin fictif s'appelle monsieur Petit")
avant = textes()
M._dernier_retenu["auteur"] = "autre-personne-fictive"
dire("non, monsieur Grand")
verifier(textes() == avant, "autre personne : jamais le souvenir de l'autre", textes())
M._dernier_retenu.update(texte="", quand=0.0)
dire("non, monsieur Grand")
verifier(textes() == avant, "sans souvenir récent : rien", textes())

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
