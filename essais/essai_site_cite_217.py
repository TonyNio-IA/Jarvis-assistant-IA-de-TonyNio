# -*- coding: utf-8 -*-
"""2.17 (objectifs 1/11) : le nom d'un site connu au milieu d'une description est compris (« va sur la plateforme de
streaming musical Deezer ») ; une page précise d'un site n'est pas devinée (« la page Facebook de la mairie » : cherchée) ;
deux sites cités : rien n'est deviné. Bac à sable (le navigateur n'est pas ouvert, l'adresse est notée)."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
import jarvis_web
OUVERTES = []
jarvis_web.ouvrir_devant = lambda adresse, *a, **k: OUVERTES.append(adresse)
import jarvis_commandes_base as B
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del OUVERTES[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", list(OUVERTES)

CAS = [("Va sur la plateforme de streaming musical Deezer", "deezer.com"), ("va sur le site officiel de la CAF", "caf.fr"),
       ("ouvre la page d'accueil de YouTube", "youtube.com"), ("va sur le site des impôts pour ma déclaration", "impots.gouv.fr"),
       # inédites
       ("va sur la boutique en ligne Vinted", "vinted.fr"), ("va sur l'application web de Doctolib", "doctolib.fr")]
for p, adresse in CAS:
    r, o = dit(p)
    verifier(o and adresse in o[0] and "google.com" not in o[0], f"« {p} » → {adresse}", (o, r))
r, o = dit("va sur la page facebook de la mairie")
verifier(o and "google.com/search" in o[0], "page précise d'un site : cherchée, pas l'accueil deviné", o)
verifier(B._site_cite("netflix ou youtube") is None, "deux sites cités : rien n'est deviné")
verifier(B._site_cite("google ça pour moi") is None, "« google » seul (verbe) n'est pas cité comme site")
verifier(B._de("YouTube") == "de YouTube" and B._de("Amazon") == "d'Amazon" and B._de("Instagram") == "d'Instagram",
         "« de YouTube », « d'Amazon » (élision juste)")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
