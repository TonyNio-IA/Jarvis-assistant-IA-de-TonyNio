"""Rappels partagés et protection des annonces. Bac à sable et file fictive, aucune voix réelle."""
import ast, hashlib, queue, re, sys, threading, time
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_extras as x
import jarvis_foyer as fo
import jarvis_enfant as enfant

c = b.c
tests = []
def verifier(nom, bon):
    tests.append(bool(bon))
    if not bon:
        print("RATÉ", nom)

def extraire(module, nom, **env):
    p = Path(__file__).resolve().parents[1] / module
    arbre = ast.parse(p.read_text(encoding="utf-8-sig"))
    fonction, = [f for f in arbre.body if isinstance(f, ast.FunctionDef) and f.name == nom]
    env.update(time=time, queue=queue, re=re, hashlib=hashlib)
    exec(compile(ast.Module(body=[fonction], type_ignores=[]), str(p), "exec"), env)
    return env[nom]

file = queue.Queue()
parole = extraire("jarvis_claude.py", "_prochaine_parole", point_pret=file, jarvis_extras=x)
source = (Path(__file__).resolve().parents[1]/"jarvis_claude.py").read_text("utf8")
for emetteur in ("demarrer_rappels", "surveiller_calendrier"):
    verifier(emetteur, any(emetteur+"(" in l and '"rappel_prive"' in l for l in source.splitlines()))
with patch.dict(sys.modules, jarvis_mode_jeu=SimpleNamespace(garder=lambda *args: False)):
    for invite in (True, False):
        file.put(("privé", "rappel_prive"))
        file.put(("disque", "rappel"))
        with patch.object(x,"invite",return_value=invite):
            verifier("annonce", parole() == ("Tu as un rappel." if invite else "privé", "rappel"))
            verifier("autres alertes", parole() == ("disque","rappel"))

tablette = extraire("jarvis_tablette.py", "minuteurs_de", _verrou_minuteurs=threading.Lock(),
                    _lire_minuteurs=lambda: {}, _ident_foyer=lambda p: "enfant")
rappels = [dict(quand=time.time()+1800, message="ancien"),
           dict(quand=time.time()+1900, message="privé", pour="Alix"),
           dict(quand=time.time()+2000, message="enfant", pour="Iris")]
with patch.object(c, "_pour_qui", return_value="Alix") as personne, \
     patch.object(c, "_lire_rappels",side_effect=lambda strict=False:list(rappels)), \
     patch.object(c, "_ecrire_rappels",side_effect=lambda v:rappels.__setitem__(slice(None),v)), \
     patch.object(fo,"evenements_a_venir",return_value=[]):
    def dire(t):
        return c.commande_instantanee([t])
    dire("rappelle-nous demain à 9 heures de sortir le pain")
    assert rappels[-1].get("foyer")
    commun = rappels[-1]
    commun["quand"] = time.time()+2600
    verifier("tablette enfant", [r["message"] for r in tablette("T",dict(prenom="Iris",enfant=True))]
             == ["enfant",commun["message"]])
    verifier("tablette déconnectée", not tablette("T"))
    avant = list(rappels)
    annuler = "annule le rappel du foyer"
    personne.return_value = "Iris"
    dire(annuler)
    verifier("autre profil", rappels == avant)
    personne.return_value = "Alix"
    for module, nom in ((x, "invite"), (enfant, "actif")):
        with patch.object(module,nom,return_value=True):
            c._annulation_ciblee(annuler)
            verifier(nom, rappels == avant)
    rappels.append(dict(commun, message="deuxième"))
    dire(annuler)
    verifier("ambiguïté", len(rappels)==len(avant)+1)
    rappels.pop()
    dire(annuler)
    verifier("seulement le rappel partagé demandé", rappels == avant[:-1])
print(sum(tests), "/", len(tests))
sys.exit(0 if all(tests) else 1)
