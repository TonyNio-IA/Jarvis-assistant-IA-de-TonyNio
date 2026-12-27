# -*- coding: utf-8 -*-
"""17/12/2026 : aucun essai automatique ne doit pouvoir envoyer quoi que ce soit au VRAI dépôt Google (le Drive des rapports).
Vérifie : la suite impose le dépôt neutralisé à tous les essais ; aucun essai lancé par la suite ne contient l'adresse du
vrai dépôt, sauf derrière le garde-fou du lancement manuel ; avec l'environnement de la suite, le produit ne vise jamais le
vrai dépôt (ni le tchat) ; un envoi y échoue tout de suite sans réseau. Ne contacte rien."""
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
import shutil

sys.stdout.reconfigure(encoding="utf-8")
ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = ICI if os.path.exists(os.path.join(ICI, "jarvis_rapports.py")) else os.path.dirname(ICI)
erreurs = []


def verifier(cond, quoi):
    print(("OK  " if cond else "ÉCHEC ") + quoi)
    if not cond:
        erreurs.append(quoi)


def lire(f):
    with open(f, encoding="utf-8-sig", errors="replace") as h:
        return h.read()


# 1. la suite : plus d'essai « vrai dépôt », et l'environnement neutre est donné à tous les essais
suites = [f for f in (os.path.join(RACINE, "essais", "tous_les_essais.py"), os.path.join(RACINE, "tests", "tous_les_essais.py"))
          if os.path.exists(f)]
verifier(bool(suites), "la suite complète est présente")
for f in suites:
    s = lire(f)
    verifier(re.search(r"^VRAI_DEPOT\s*=\s*set\(\)", s, re.M) is not None,
             f"{os.path.basename(os.path.dirname(f))} : aucun essai n'est autorisé à parler au vrai dépôt")
    bloc = s[s.find("def _lancer"):s.find("def _lancer") + 1800]
    verifier("JARVIS_JOURNAL_ESSAI=JOURNAL_ESSAI" in bloc and "in VRAI_DEPOT" in bloc,
             f"{os.path.basename(os.path.dirname(f))} : l'environnement « dépôt neutralisé » est donné aux essais")

# 2. aucun essai lancé par la suite (essai_*.py de tests\ et essais\) ne contient l'adresse du vrai dépôt, sauf derrière le garde-fou
fichiers = sorted(set(glob.glob(os.path.join(RACINE, "essais", "essai_*.py")) + glob.glob(os.path.join(RACINE, "tests", "essai_*.py"))))
verifier(len(fichiers) > 100, f"{len(fichiers)} essais examinés")
sans_garde = []
gardes = []
for f in fichiers:
    if os.path.abspath(f) == os.path.abspath(__file__):
        continue
    t = lire(f)
    if re.search(r"script\.google\.com|AKfycb|macros/s/", t):
        if "--vrai-depot-autorise" in t and "JARVIS_ESSAI_VRAI_DEPOT" in t and "JARVIS_JOURNAL_ESSAI" in t:
            gardes.append(os.path.basename(f))
        else:
            sans_garde.append(os.path.basename(f))
verifier(not sans_garde, "aucun essai ne contient l'adresse du vrai dépôt sans garde-fou" + (f" : {sans_garde}" if sans_garde else ""))
print("   essais derrière le garde-fou du lancement manuel :", ", ".join(gardes) or "aucun")

# 3. avec l'environnement de la suite, le produit ne vise jamais le vrai dépôt, et un envoi échoue tout de suite
code = r'''
import json, socket, sys, time
# Interdiction des connexions réseau EXTERNES dans ce sous-processus : seules les adresses locales sont permises
# (127.x, ::1) ; tout le reste est refusé AVANT de sortir, et compté.
REFUSEES = []
_connect, _connect_ex, _resoudre = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo
def _local(h):
    h = str(h or "")
    return h in ("localhost", "::1", "0.0.0.0") or h.startswith("127.")
def _refuser(adresse):
    h = adresse[0] if isinstance(adresse, (tuple, list)) and adresse else adresse
    if not _local(h):
        REFUSEES.append(str(h))
        raise OSError("réseau externe interdit pendant l'essai : " + str(h))
def connect(self, adresse):
    _refuser(adresse)
    return _connect(self, adresse)
def connect_ex(self, adresse):
    _refuser(adresse)
    return _connect_ex(self, adresse)
def resoudre(h, *a, **k):
    if h is not None and not _local(h):
        REFUSEES.append(str(h))
        raise socket.gaierror("résolution externe interdite pendant l'essai : " + str(h))
    return _resoudre(h, *a, **k)
socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = connect, connect_ex, resoudre
sys.path.insert(0, %r)
import jarvis_rapports as r
rep = {"depot": r.DEPOT}
try:
    import jarvis_chat
    rep["chat"] = jarvis_chat.relais()
except Exception as e:
    rep["chat"] = "?" + type(e).__name__
# 1. L'adresse est vérifiée AVANT tout envoi : si elle n'est pas neutralisée, on N'ENVOIE RIEN.
neutre = str(rep["depot"]).startswith("http://0.0.0.0:1/")
rep["envoi_tente"] = False
if neutre:
    rep["envoi_tente"] = True
    t = time.time()
    rep["ok"] = r._envoyer({"genre": "signal", "id": "essai-aucun-envoi-reel"})
    rep["duree"] = round(time.time() - t, 2)
rep["externes_refusees"] = list(REFUSEES)
try:                                   # contrôle : le blocage fonctionne vraiment (adresse externe refusée sans sortir)
    socket.create_connection(("93.184.216.34", 80), timeout=1)
    rep["blocage_actif"] = False
except OSError:
    rep["blocage_actif"] = True
print("JSON:" + json.dumps(rep))
'''
# Un simple import peut initialiser le compte. Copier uniquement les programmes,
# pour vérifier le journal à lui seul sans dépendre de la redirection des données.
with tempfile.TemporaryDirectory(prefix="hors_ligne_rapport_") as copie:
    for source in glob.glob(os.path.join(RACINE, "jarvis_*.py")):
        shutil.copyfile(source, os.path.join(copie, os.path.basename(source)))
    env = dict(os.environ, PYTHONIOENCODING="utf-8", JARVIS_JOURNAL_ESSAI=os.path.join(copie, "journal.jsonl"))
    env.pop("JARVIS_CHAT_RELAIS", None)
    env.pop("JARVIS_DONNEES_ESSAI", None)
    p = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", "-"], input=code % copie, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, cwd=copie, env=env,
                       creationflags=0x08000000 if os.name == "nt" else 0)
m = re.search(r"JSON:(\{.*\})", p.stdout)
rep = json.loads(m.group(1)) if m else {}
verifier(bool(rep), "le produit répond avec l'environnement de la suite" + ("" if rep else f" ({p.stderr[-200:]})"))
verifier(str(rep.get("depot", "")).startswith("http://0.0.0.0:1/"), f"avec l'environnement de la suite, le dépôt visé est neutralisé ({rep.get('depot')})")
verifier(str(rep.get("chat", "")).startswith("http://0.0.0.0:1/"), f"le tchat vise lui aussi le dépôt neutralisé ({rep.get('chat')})")
verifier(rep.get("envoi_tente") is True, "l'adresse neutralisée a été vérifiée AVANT l'envoi (sinon rien n'est envoyé)")
verifier(rep.get("ok") is False and rep.get("duree", 99) < 15, f"un envoi échoue tout de suite, sans réseau ({rep.get('duree')} s)")
verifier(rep.get("blocage_actif") is True, "le blocage des connexions externes est actif dans le sous-processus (contrôle)")
verifier(rep.get("externes_refusees") == [], f"aucune connexion réseau externe n'a même été tentée ({rep.get('externes_refusees')})")

print("\n" + ("TOUT EST BON" if not erreurs else f"{len(erreurs)} ÉCHEC(S)"))
sys.exit(int(bool(erreurs)))
