# -*- coding: utf-8 -*-
"""2.17 (objectif 15) : « change ta personnalité », « quelle est ta personnalité », « sois moins sarcastique »,
« passe en style naturel » / « redeviens majordome » (jusqu'ici : seulement dans les Réglages, ou envoyé à l'IA).
Bac à sable, réglages dans un dossier provisoire."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
os.environ.pop("JARVIS_STYLE_ESSAI", None)          # ici on essaie justement le style réglé
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_personnalite as P, jarvis_caractere as K
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p]) or "")

verifier(os.path.abspath(P.FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "réglages dans un dossier provisoire", P.FICHIER)
r = dit("change ta personnalité")
verifier("majordome" in r and "Denise" in r, "« change ta personnalité » : les choix possibles, sans IA", r)
r = dit("quelle est ta personnalité")
verifier("majordome" in r.lower() or "style" in r.lower(), "« quelle est ta personnalité » : répondu localement", r)
dit("humour impertinent")
n0 = K.niveau()
r = dit("sois moins sarcastique")
verifier(K.niveau() == n0 - 1 and r, "« sois moins sarcastique » baisse l'humour d'un cran", (r, n0, K.niveau()))
r = dit("passe en style naturel")
verifier(K.style() == "naturel" and "naturel" in r, "« passe en style naturel »", (r, K.style()))
r = dit("redeviens majordome")
verifier(K.style() == "majordome" and "majordome" in r, "« redeviens majordome »", (r, K.style()))
r = dit("arrête d'être un majordome")
verifier(K.style() == "naturel", "« arrête d'être un majordome »", (r, K.style()))
dit("redeviens majordome")
# rien d'autre ne change de style par erreur
for p in ("le majordome de mon voisin est sympa", "parle-moi de la nature", "quelle heure est-il"):
    s = K.style()
    dit(p)
    verifier(K.style() == s, f"« {p} » ne change pas le style")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
