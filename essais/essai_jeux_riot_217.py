# -*- coding: utf-8 -*-
"""2.17 (objectif 10) : « lance League of Legends » lance le jeu par le client Riot (comme ses propres raccourcis), quand il
est installé ; sinon, comme avant. Données FICTIVES (dossier ProgramData provisoire, faux client) ; rien n'est lancé
(le lancement est remplacé par un témoin)."""
import contextlib, io, json, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base = tempfile.mkdtemp(prefix="essai_riot_")
riot = os.path.join(base, "Riot Games")
os.makedirs(os.path.join(riot, "Metadata", "league_of_legends.live"))
os.makedirs(os.path.join(riot, "Metadata", "valorant.live"))
client = os.path.join(base, "Riot Client", "RiotClientServices.exe")
os.makedirs(os.path.dirname(client))
open(client, "wb").write(b"faux")
json.dump({"rc_default": client}, open(os.path.join(riot, "RiotClientInstalls.json"), "w", encoding="utf-8"))
os.environ["ProgramData"] = base
sys.path.insert(0, os.path.join(RACINE, "tests"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
c = b.c
LANCES = []
class _Faux:
    def __init__(self, args, **k):
        LANCES.append(list(args))
c.subprocess.Popen = _Faux
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def dit(p):
    del LANCES[:]
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        r = c.commande_instantanee([p])
    return r or "", [x for x in LANCES if x and x[0] == client]

for p, produit in (("lance League of Legends", "league_of_legends"), ("ouvre valorant", "valorant"),
                   # inédites
                   ("Jarvis, lance-moi lol", "league_of_legends"), ("démarre league of legend", "league_of_legends")):
    r, l = dit(p)
    verifier(l == [[client, f"--launch-product={produit}", "--launch-patchline=live"]] and "client Riot" in r,
             f"« {p} » → {produit}", (l, r))
r, l = dit("lance legends of runeterra")
verifier(not l, "jeu Riot non installé : rien n'est lancé", (l, r))
verifier(c._jeu_riot("chrome") is None and c._jeu_riot("steam") is None, "les autres noms ne sont pas des jeux Riot")
os.remove(client)
verifier(c._jeu_riot("league of legends") is None, "client Riot absent : rien (pas de lancement aveugle)")
shutil.rmtree(base, ignore_errors=True)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
