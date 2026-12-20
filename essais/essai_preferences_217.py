# -*- coding: utf-8 -*-
"""2.17 (objectif 14) : préférences confirmées, consultables, rectifiables et supprimables.
« j'aime le café sans sucre » -> Jarvis PROPOSE de le retenir (rien sans « oui ») ; « quelles sont mes préférences »,
« est-ce que j'aime le jazz » (jamais inventé), « oublie mes préférences » (après confirmation), « arrête de me proposer
des routines ». Bac à sable, mémoire dans un dossier provisoire, goûts FICTIFS."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
# Comme la suite, comparer le texte naturel. Les deux tons sont testes par essai_tons_memoire_217.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_memoire as M
import jarvis_initiative as I
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

def faits():
    return [f["texte"] for f in M._charger()["faits"]]

verifier(os.path.abspath(M.FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "mémoire dans un dossier provisoire", M.FICHIER)
c._attente = None
r = dit("j'aime le café sans sucre")
verifier("retienne que tu aimes le café sans sucre" in r and faits() == [], "goût dit : question, rien retenu avant le oui", (r, faits()))
r = dit("oui")
verifier(faits() == ["j'aime le café sans sucre"], "« oui » : retenu tel quel", (r, faits()))
dit("je préfère le thé au café")
r = dit("non")
verifier("préfère" not in " ".join(faits()), "« non » : rien retenu", (r, faits()))
dit("j'aime pas les épinards"); dit("oui")
dit("j'ai horreur d'attendre"); dit("oui")
verifier("je n'aime pas les épinards" in faits() and "j'ai horreur d'attendre" in faits(),
         "« j'aime pas » remis en bon français ; « d'attendre » sans espace", faits())
for p in ("j'aime ça", "j'aime quand tu parles", "je préfère que tu sois bref", "j'aime ta voix", "est-ce que tu aimes le jazz"):
    c._attente = None
    r = dit(p)
    verifier("retienne" not in r, f"« {p} » : pas pris pour un goût à retenir", r)
r = dit("j'aime le café sans sucre")
verifier("déjà" in r, "goût déjà retenu : pas de 2e question", r)
r = dit("quelles sont mes préférences")
verifier("tu aimes le café sans sucre" in r and "tu n'aimes pas les épinards" in r, "« quelles sont mes préférences »", r)
r = dit("est-ce que j'aime le rap")
verifier("jamais dit" in r, "« est-ce que j'aime le rap » : jamais inventé", r)
r = dit("est-ce que j'aime les épinards")
verifier("tu n'aimes pas les épinards" in r, "« est-ce que j'aime les épinards » : ce qui a été dit", r)
r = dit("quelles sont mes habitudes")
verifier("habitudes" in r and "météo" in r, "« quelles sont mes habitudes » : dit aussi ce que Jarvis remarque", r)
M.retenir("mon chien s'appelle Rex")
r = dit("oublie mes préférences")
verifier("Dis oui" in r and len(faits()) == 4, "« oublie mes préférences » : demande d'abord", (r, faits()))
r = dit("oui")
verifier(faits() == ["mon chien s'appelle Rex"], "après « oui » : seules les préférences sont oubliées", (r, faits()))
r = dit("arrête de me proposer des routines")
verifier(not I.actif(), "« arrête de me proposer des routines » coupe les propositions", r)
dit("tu peux de nouveau me proposer des choses")
verifier(I.actif(), "« tu peux de nouveau me proposer » les remet")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
