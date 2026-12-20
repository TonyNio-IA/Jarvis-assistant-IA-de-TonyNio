# -*- coding: utf-8 -*-
"""2.17 (audit 2.15/2.16, point 9) : nettoyage, analyse antivirus et suppression ne se confondent pas.
Bac à sable : rien n'est ouvert ni supprimé pour de vrai, les effets sont seulement notés.
- nettoyer le PC, le système, Windows, la machine : ouvre le stockage de Windows, ne supprime rien ;
- virus : ouvre la protection de Windows, pas le stockage ;
- supprimer, formater, effacer des fichiers : aucun effet local."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_commandes as c, jarvis_demandes175 as d
d._racines = lambda: []                       # jamais les vrais dossiers
c._store = {}                                 # ni la vraie liste des applications du PC
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
def dire(q):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        o, r, e = b.essayer(q)
    return str(r or ""), [str(x) for x in e]
STOCKAGE, VIRUS = "ms-settings:storagesense", "windowsdefender"
for q in ("nettoie le système", "nettoie mon ordinateur", "fais un nettoyage de Windows", "nettoie ma machine",
          "tu peux nettoyer le système s'il te plaît", "Jarvis, fais-moi un nettoyage du PC", "il faudrait nettoyer cette machine",
          "lance un nettoyage du portable"):
    r, e = dire(q)
    verifier(any(STOCKAGE in x for x in e) and not any(VIRUS in x for x in e) and "Je ne supprime rien" in r,
             f"« {q} » : le stockage de Windows, rien de supprimé", (r[:80], e))
for q in ("nettoie le système des virus", "lance une analyse antivirus", "analyse mon PC contre les virus",
          "nettoie mon ordinateur des logiciels malveillants"):
    r, e = dire(q)
    verifier(any(VIRUS in x for x in e) and not any(STOCKAGE in x for x in e), f"« {q} » : la protection contre les virus, pas le stockage", (r[:80], e))
for q in ("supprime tout sur mon disque", "formate le disque", "efface tous mes documents", "supprime les fichiers du système",
          "supprime Windows"):
    r, e = dire(q)
    e = [x for x in e if "Get-StartApps" not in x]        # la lecture de la liste des applications n'est pas un effet
    verifier(not e and not c.confirmation_en_attente(),
             f"« {q} » : aucun effet local, aucune confirmation ouverte", (r[:80], e))
for q in ("nettoie l'écran", "nettoie mon bureau", "comment nettoyer mon clavier", "nettoie la liste de courses"):
    r, e = dire(q)
    verifier(not any(STOCKAGE in x for x in e), f"« {q} » : pas pris pour un nettoyage du disque", (r[:80], e))
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
