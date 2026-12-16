# -*- coding: utf-8 -*-
"""15/12/2026 - au retour à la version d'avant, les modules Python d'avant sont remis aussi.
Avant une mise à jour, la liste exacte des modules est notée ; si la mise à jour directe échoue, ou si le gardien
revient à la version d'avant, seuls les modules qui ont changé sont remis (--no-deps). Un faux « pip » joue le rôle du
vrai dans un dossier provisoire : aucun vrai module n'est installé ni retiré, aucun vrai dossier de Jarvis n'est touché."""
import json, os, subprocess, sys, tempfile, textwrap
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_appliquer_maj as A
import jarvis_gardien as G
import jarvis_maj as M

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


D = tempfile.mkdtemp(prefix="essai_modules_")
ETAT = os.path.join(D, "modules.json")              # les modules « installés » du faux Python
APPELS = os.path.join(D, "appels.txt")
FAUX_PIP = os.path.join(D, "faux_pip.py")
open(FAUX_PIP, "w", encoding="utf-8").write(textwrap.dedent(f"""
    import json, os, sys
    etat = json.load(open({ETAT!r}, encoding="utf-8"))
    args = sys.argv[1:]
    open({APPELS!r}, "a", encoding="utf-8").write(" ".join(args) + "\\n")
    if "freeze" in args:
        print("# un commentaire de pip")
        for nom, v in sorted(etat.items()):
            print(f"{{nom}}=={{v}}")
        print("monpaquet @ file:///C:/quelque/part")
        sys.exit(0)
    if "uninstall" in args:
        if os.environ.get("FAUX_PIP_PANNE"):
            sys.exit(1)
        for nom in args[args.index("uninstall") + 1:]:
            if not nom.startswith("-"):
                etat.pop(nom.lower(), None)
        json.dump(etat, open({ETAT!r}, "w", encoding="utf-8"))
        sys.exit(0)
    if "install" in args:
        if os.environ.get("FAUX_PIP_PANNE"):
            sys.exit(1)
        for ligne in open(args[args.index("-r") + 1], encoding="utf-8"):
            if "==" in ligne:
                nom, v = ligne.strip().split("==")
                etat[nom.lower()] = v
        json.dump(etat, open({ETAT!r}, "w", encoding="utf-8"))
        sys.exit(0)
    sys.exit(2)
"""))
FAUX_PYTHON = os.path.join(D, "faux_python.bat")
open(FAUX_PYTHON, "w").write(f'@"{sys.executable}" "{FAUX_PIP}" %*\n')


def etat(d=None):
    if d is not None:
        json.dump(d, open(ETAT, "w", encoding="utf-8"))
    return json.load(open(ETAT, encoding="utf-8"))


def appels():
    return open(APPELS, encoding="utf-8").read().splitlines() if os.path.exists(APPELS) else []


class _Sub:                                          # le « python.exe » de Jarvis devient le faux Python
    def __getattr__(self, nom):
        return getattr(subprocess, nom)

    @staticmethod
    def run(args, **k):
        if args and str(args[0]).lower().endswith("python.exe"):
            args = [FAUX_PYTHON] + list(args[1:])
        return subprocess.run(args, **k)


AUTRES = {"pillow": "11.0.0", "psutil": "6.1.0", "pyaudio": "0.2.14"}
AVANT = {"pip": "24.0", "setuptools": "70.0", "requests": "2.31.0", "numpy": "2.1.0", "vosk": "0.3.45", **AUTRES}
APRES = {"pip": "24.0", "setuptools": "70.0", "requests": "2.32.3", "numpy": "2.1.0", "vosk": "0.3.45", **AUTRES,
         "nouveau": "1.0"}

# --- 1. la liste notée : nom==version, sans pip, setuptools ni chemins locaux
etat(dict(AVANT))
n1 = os.path.join(D, "n1")
os.makedirs(n1)
verifier(A.noter_modules(FAUX_PYTHON, n1), "liste des modules notée")
lignes = [l for l in open(os.path.join(n1, "modules_avant.txt"), encoding="utf-8").read().splitlines()
          if not l.startswith("#")]          # 16/12/2026 : en-tête (nombre + empreinte) ajouté en 1re ligne
verifier(lignes == ["numpy==2.1.0", "pillow==11.0.0", "psutil==6.1.0", "pyaudio==0.2.14", "requests==2.31.0",
                    "vosk==0.3.45"], "liste propre : " + str(lignes))

# --- 2. rien n'a changé : rien n'est réinstallé
open(APPELS, "w").close()
r = A.remettre_modules(FAUX_PYTHON, os.path.join(n1, "modules_avant.txt"))
verifier(r[0] and "déjà" in r[1] and not any("install" in a for a in appels()), "rien de changé : aucune installation")

# --- 3. une mise à jour a changé un module et en a ajouté un : seul le changé est remis
etat(dict(APRES))
open(APPELS, "w").close()
r = A.remettre_modules(FAUX_PYTHON, os.path.join(n1, "modules_avant.txt"))
inst = [a for a in appels() if a.startswith("-m pip install") or " pip install " in " " + a]
verifier(r[0] and etat()["requests"] == "2.31.0", "le module changé est remis à sa version d'avant : " + r[1])
verifier(len(inst) == 1 and "--no-deps" in inst[0], "une seule installation, sans toucher aux autres modules")
verifier("nouveau" not in etat() and "retiré" in r[1], "un module AJOUTÉ par la mise à jour est retiré : " + r[1])
verifier(etat().get("numpy") == "2.1.0" and etat().get("vosk") == "0.3.45", "les modules inchangés ne bougent pas")
# seulement un module ajouté (aucun changé) : il est retiré, sans réinstallation
etat(dict(AVANT, ajoute="3.0"))
open(APPELS, "w").close()
r = A.remettre_modules(FAUX_PYTHON, os.path.join(n1, "modules_avant.txt"))
verifier(r[0] and "ajoute" not in etat() and not any(" install " in " " + a + " " for a in appels()),
         "seulement un module ajouté : retiré, rien d'installé (" + r[1] + ")")

# --- 4. pip en panne : l'échec est dit
etat(dict(APRES))
os.environ["FAUX_PIP_PANNE"] = "1"
r = A.remettre_modules(FAUX_PYTHON, os.path.join(n1, "modules_avant.txt"))
del os.environ["FAUX_PIP_PANNE"]
verifier(not r[0] and ("non remis" in r[1] or "non retiré" in r[1]), "pip en panne : échec dit (" + r[1] + ")")

# --- 5. mise à jour directe : modules installés puis échec -> fichiers ET modules d'avant remis
J = os.path.join(D, "jarvis")
os.makedirs(os.path.join(J, "python-env", "Scripts"))
open(os.path.join(J, "python-env", "Scripts", "python.exe"), "w").close()     # remplacé par le faux Python (_Sub)
open(os.path.join(J, "jarvis_essai.py"), "w").write("X = 1\n")
open(os.path.join(J, "requirements.txt"), "w").write("requests==2.31.0\n")
A.subprocess = _Sub()
etat(dict(AVANT))
app = A.Application(J)
app.plan = {"version": "9.9", "modules": True, "fichiers": {"jarvis_essai.py": "", "requirements.txt": ""}}
os.makedirs(os.path.join(app.prete, "fichiers"))
open(os.path.join(app.prete, "fichiers", "jarvis_essai.py"), "w").write("X = (\n")          # ne se lit pas
open(os.path.join(app.prete, "fichiers", "requirements.txt"), "w").write("requests==2.32.3\nnouveau==1.0\n")
app.mettre_en_place()
app.modules()
verifier(etat()["requests"] == "2.32.3", "la mise à jour a installé ses modules")
try:
    app.verifier()
    rate = False
except A.Echec:
    rate = True
soucis = app.revenir_en_arriere()
verifier(rate and soucis == 0, "la mise à jour échoue, le retour se fait sans souci")
verifier(open(os.path.join(J, "jarvis_essai.py")).read() == "X = 1\n", "les fichiers d'avant sont remis")
verifier(etat()["requests"] == "2.31.0", "les modules d'avant sont remis")
journal = open(os.path.join(J, "jarvis.log"), encoding="utf-8").read()
verifier("remis à leur version d'avant" in journal, "c'est noté dans le journal")
# sans installation de modules (liste inchangée) : aucun pip au retour
app2 = A.Application(J)
app2.plan = {"version": "9.9", "modules": False, "fichiers": {"jarvis_essai.py": ""}}
app2.mettre_en_place()
app2.modules()
open(APPELS, "w").close()
app2.revenir_en_arriere()
verifier(not appels(), "mise à jour sans nouveaux modules : pip n'est pas lancé au retour")

# --- 5 bis. mise à jour qui ne touche QUE les modules de la PS5 : liste notée, modules remis au retour
open(os.path.join(J, "requirements-ps5.txt"), "w").write("pyps5==1.0\n")
etat(dict(AVANT))
app3 = A.Application(J)
app3.plan = {"version": "9.9", "modules": False, "modules_ps5": True, "fichiers": {"jarvis_essai.py": "", "requirements-ps5.txt": ""}}
os.makedirs(os.path.join(app3.prete, "fichiers"), exist_ok=True)
open(os.path.join(app3.prete, "fichiers", "jarvis_essai.py"), "w").write("X = (\n")
open(os.path.join(app3.prete, "fichiers", "requirements-ps5.txt"), "w").write("pyps5==2.0\n")
app3.mettre_en_place()
app3.modules()
verifier(os.path.isfile(os.path.join(app3.sauvegarde, "modules_avant.txt")), "PS5 seule : la liste d'avant est notée")
verifier(etat().get("pyps5") == "2.0", "PS5 seule : le module de la PS5 a été installé")
soucis = app3.revenir_en_arriere()
verifier(soucis == 0 and "pyps5" not in etat() and etat() == AVANT, "PS5 seule : au retour, les modules sont exactement ceux d'avant")

# --- 6. le gardien revient à la version d'avant : modules d'avant remis aussi
G.subprocess = _Sub()
G.DOSSIER = J
prec = os.path.join(J, G.PRECEDENT)
os.makedirs(prec, exist_ok=True)
for nom in ("jarvis_reacteur.py", "jarvis_gardien.py"):
    open(os.path.join(prec, nom), "w").write("# ancienne\n")
open(os.path.join(prec, "jarvis_claude.py"), "w").write('VERSION = "9.8"\n')
open(os.path.join(J, "jarvis_claude.py"), "w").write('VERSION = "9.9"\n')
json.dump({"version": "9.8", "vers": "9.9", "quand": 0, "fichiers": 3}, open(os.path.join(prec, "version.json"), "w"))
etat(dict(AVANT))
A.noter_modules(FAUX_PYTHON, prec)
etat(dict(APRES))
r = G.revenir_en_arriere()
verifier(r == ("9.9", "9.8"), "le gardien revient à la version d'avant : " + str(r))
verifier(etat()["requests"] == "2.31.0", "le gardien remet aussi les modules d'avant")
verifier(not os.path.exists(prec), "la copie d'avant est ensuite effacée")
verifier("remis à leur version d'avant" in open(os.path.join(J, "jarvis.log"), encoding="utf-8").read(),
         "le gardien l'a noté dans le journal")

# --- 7. Jarvis note bien la liste avant une mise à jour (vrai pip du Python de Jarvis, en lecture seule)
M.DOSSIER_PRECEDENT = os.path.join(D, "precedente_reelle")
os.makedirs(M.DOSSIER_PRECEDENT)
reel = M._noter_modules_avant()
f = os.path.join(M.DOSSIER_PRECEDENT, "modules_avant.txt")
contenu = open(f, encoding="utf-8").read() if os.path.exists(f) else ""
if os.path.isfile(os.path.join(RACINE, "python-env", "Scripts", "python.exe")):
    verifier(reel and "==" in contenu and "pip==" not in contenu, "vrai Python de Jarvis : liste notée (" +
             str(len(contenu.split())) + " modules)")
else:
    verifier(not reel, "sans Python de Jarvis (GitHub) : rien de noté, sans erreur")

# --- 8. liste d'avant pas sûre (vide, coupée, illisible, trop courte, incomplète) : AUCUN module n'est retiré
A.subprocess = subprocess
n8 = os.path.join(D, "n8")
os.makedirs(n8)
f8 = os.path.join(n8, "modules_avant.txt")
PLEINE = "".join(f"{k}=={v}\n" for k, v in sorted(AVANT.items()) if k not in ("pip", "setuptools"))
for nom_cas, contenu in (("vide", ""),
                         ("coupée (sans fin de ligne)", PLEINE.rstrip("\n")),
                         ("ligne illisible", PLEINE + "abime==\n"),
                         ("trop courte", "requests==2.31.0\nnumpy==2.1.0\n"),
                         ("incomplète", "requests==2.31.0\nnumpy==2.1.0\nvosk==0.3.45\npillow==11.0.0\npsutil==6.1.0\n")):
    plein = dict(APRES, **{f"autre{i}": "1.0" for i in range(8)})     # beaucoup de modules en place
    etat(plein)
    open(f8, "w", encoding="utf-8", newline="").write(contenu)
    open(APPELS, "w").close()
    r = A.remettre_modules(FAUX_PYTHON, f8)
    retire = [a for a in appels() if "uninstall" in a]
    verifier(not retire and all(k in etat() for k in plein),
             f"liste {nom_cas} : aucun module retiré ({r[1]})")
# la bonne liste remet quand même les versions (requests) même si on ne retire rien : cas « incomplète »
verifier(etat()["requests"] == "2.31.0", "liste incomplète : les versions notées sont quand même remises")
# un module demandé par le requirements.txt de la version d'avant n'est jamais retiré
open(os.path.join(n8, "requirements.txt"), "w", encoding="utf-8").write("requests==2.31.0\nnouveau>=1.0  # garde\n")
open(f8, "w", encoding="utf-8", newline="").write(PLEINE)
etat(dict(APRES))
open(APPELS, "w").close()
r = A.remettre_modules(FAUX_PYTHON, f8)
verifier("nouveau" in etat() and not [a for a in appels() if "uninstall" in a],
         "module demandé par requirements.txt : jamais retiré (" + r[1] + ")")
os.remove(os.path.join(n8, "requirements.txt"))
# même règle dans le gardien (copie identique)
etat(dict(APRES, **{f"autre{i}": "1.0" for i in range(8)}))
open(f8, "w", encoding="utf-8", newline="").write("")
open(APPELS, "w").close()
r = G.remettre_modules(FAUX_PYTHON, f8)
verifier(not [a for a in appels() if "uninstall" in a], "gardien, liste vide : aucun module retiré (" + r[1] + ")")
etat(dict(APRES))
open(f8, "w", encoding="utf-8", newline="").write(PLEINE)
r = G.remettre_modules(FAUX_PYTHON, f8)
verifier("nouveau" not in etat() and etat()["requests"] == "2.31.0", "gardien, bonne liste : ajouté retiré, version remise")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
