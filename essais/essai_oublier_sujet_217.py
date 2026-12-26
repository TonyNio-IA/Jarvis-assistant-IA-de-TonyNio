# -*- coding: utf-8 -*-
"""2.17 (objectif 14) : « oublie le nom de mon chien », « oublie ce que tu sais sur ma voisine » partaient à l'IA. Un seul
souvenir sur le sujet : il est oublié ; plusieurs : Jarvis les cite et demande lequel (rien n'est effacé au hasard).
Bac à sable : mémoire dans un dossier provisoire, souvenirs FICTIFS."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Comme la suite, comparer le texte naturel. Les deux tons sont testes par essai_tons_memoire_217.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_memoire as M
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return c.commande_instantanee([p]) or ""

def faits():
    return [f["texte"] for f in M._charger()["faits"]]

verifier(os.path.abspath(M.FICHIER).lower().startswith(os.path.abspath(__import__("tempfile").gettempdir()).lower()),
         "mémoire dans un dossier provisoire", M.FICHIER)
for p in ("retiens que mon chien s'appelle Rex", "retiens que ma voisine Julie a deux chats",
          "retiens que ma voisine Julie part en vacances lundi"):
    dit(p)
# rappel à la 2e personne (« ton chien », pas « mon chien ») et questions « où habite / quel âge a … »
r = dit("comment s'appelle mon chien")
verifier("ton chien s'appelle rex" in r.lower() and "mon chien" not in r, "rappel à la 2e personne", r)
dit("retiens que ma soeur habite à Lyon")
r = dit("où habite ma soeur")
verifier("ta soeur habite à lyon" in r.lower(), "« où habite ma soeur » répondu par la mémoire", r)
dit("retiens que je suis né à Brest")
r = dit("qu'est-ce que tu as retenu")
verifier("je suis né à Brest" in r and "ta soeur" in r, "phrase avec « je » laissée intacte (pas de mélange)", r)
verifier(dit("où habite mon cousin") in ("", None) or "cousin" not in dit("où habite mon cousin") or dit("où habite mon cousin").startswith("Je ne le sais pas"),   # 2.23 (n° 102) : dit franchement
        
         "rien retenu : la question continue son chemin (pas de réponse inventée)", dit("où habite mon cousin"))
dit("oublie que ma soeur habite à Lyon")
dit("oublie que je suis né à Brest")
avant = len(faits())
r = dit("oublie le nom de mon chien")
verifier("oublié" in r and not any("Rex" in f for f in faits()) and len(faits()) == avant - 1,
         "« oublie le nom de mon chien » : seul le souvenir du chien est oublié", (r, faits()))
avant = len(faits())
r = dit("oublie ce que tu sais sur ma voisine")
verifier("lequel" in r and len(faits()) == avant, "deux souvenirs sur la voisine : demande lequel, rien d'effacé", (r, faits()))
r = dit("Jarvis, efface de ta mémoire l'adresse de mon dentiste")
verifier("rien retenu" in r and len(faits()) == avant, "sujet inconnu : le dit, rien d'effacé", r)
r = dit("oublie que ma voisine Julie part en vacances lundi")
verifier("oublié" in r and len(faits()) == avant - 1, "« oublie que … » (forme existante) inchangée", (r, faits()))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
