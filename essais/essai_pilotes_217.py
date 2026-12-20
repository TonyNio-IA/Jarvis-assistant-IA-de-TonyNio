# -*- coding: utf-8 -*-
"""2.17 (test vocal 2.16, question Q-C217-014) : les pilotes. Jarvis n'installe jamais un pilote.
Une demande ou une question reçoit une explication locale, sans rien ouvrir ; la page des mises à jour facultatives de
Windows ne s'ouvre que sur une demande d'ouverture. Bac à sable : rien n'est ouvert pour de vrai, les effets sont notés."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_commandes as c, jarvis_demandes175 as d
d._racines = lambda: []
c._store = {}
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
def dire(q):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        o, r, e = b.essayer(q)
    return str(r or ""), [str(x) for x in e]
PAGE = "ms-settings:windowsupdate-optionalupdates"
INSTALLE = ("winget", "pnputil", "dism", "msiexec", "devmgmt", "install")
for q in ("mets à jour mes pilotes", "tu peux mettre à jour les pilotes de ma carte graphique", "installe le pilote de mon imprimante",
          "est-ce que mes pilotes sont à jour", "comment mettre à jour mes drivers", "vérifie les pilotes du PC",
          "Jarvis, il faudrait réinstaller le pilote audio", "mes pilotes sont anciens"):
    r, e = dire(q)
    verifier("Je n'installe jamais de pilote" in r and not e and not c.confirmation_en_attente(),
             f"« {q} » : explication locale, rien d'ouvert, aucune confirmation", (r[:90], e))
for q in ("ouvre les mises à jour facultatives", "ouvre la page des pilotes à mettre à jour", "montre-moi les mises à jour des pilotes",
          "oui, ouvre les mises à jour de pilotes"):
    r, e = dire(q)
    verifier(e == ["ouvre : " + PAGE] and "je n'installe rien" in r, f"« {q} » : la page de Windows, et rien d'autre", (r[:90], e))
for q in ("mets à jour mes pilotes", "installe le pilote de mon imprimante", "ouvre les mises à jour facultatives"):
    r, e = dire(q)
    verifier(not any(m in x.lower() for x in e for m in INSTALLE), f"« {q} » : aucun programme d'installation lancé", e)
for q in ("mets Windows à jour", "est-ce que mon PC est à jour"):
    r, e = dire(q)
    verifier(e == ["ouvre : ms-settings:windowsupdate"], f"« {q} » : Windows Update comme avant", (r[:80], e))
for q in ("mets le pilote automatique", "qui est le meilleur pilote de formule 1", "mon frère est pilote de ligne",
          "mets à jour Jarvis", "ouvre le gestionnaire de périphériques"):
    r, e = dire(q)
    verifier("pilote moi-même" not in r and not any(PAGE in x for x in e), f"« {q} » : pas pris pour les pilotes du PC", (r[:80], e))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
