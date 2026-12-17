# -*- coding: utf-8 -*-
"""Essai 17/12/2026 (suite de l'anomalie de la mise à jour 2.14) : la copie de sécurité faite avant une mise à jour.
 1. une date absente, illisible, absurde ou dans le futur n'autorise JAMAIS l'effacement automatique ;
 2. mise à jour interrompue : l'ancienne version redémarre, puis la copie n'est effacée qu'après 10 minutes de CE
    démarrage-là (et jamais par le gardien qui tournait déjà avant la copie) ;
 3. l'effacement n'est annoncé dans le journal que s'il a vraiment eu lieu (une seule ligne d'échec, un essai par minute) ;
 4. la création de la copie qui échoue : un deuxième essai, aucune copie à moitié faite ni ancienne copie d'une autre
    version, et une ligne claire dans le journal.
Tout se passe dans des dossiers provisoires, avec une fausse horloge : rien n'est lancé, rien n'est touché."""
import importlib.util, json, math, os, shutil, stat, subprocess, sys, tempfile

sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
SRC = os.path.join(RACINE, "jarvis_gardien.py")
reussis, rates = 0, []


def verifier(nom, cond, detail=""):
    global reussis
    if cond:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATÉ", nom, f" [{detail}]" if detail else "")


class Horloge:
    def __init__(self):
        self.t = 1_800_000_000.0
    def time(self): return self.t
    def sleep(self, s): self.t += s
    def strftime(self, f, *a): return "00/00 00:00:00"
    def __getattr__(self, n): return getattr(__import__("time"), n)


class Faux:
    def __init__(self, h, fin):
        self.h, self.fin = h, fin
    def wait(self, timeout=None):
        if self.h.t >= self.fin:
            return 0
        self.h.t += timeout
        raise subprocess.TimeoutExpired("x", timeout)
    def kill(self): pass


def nouveau():
    tmp = tempfile.mkdtemp(prefix="essai_copie_")
    shutil.copy2(SRC, os.path.join(tmp, "jarvis_gardien.py"))
    spec = importlib.util.spec_from_file_location("gard_copie", os.path.join(tmp, "jarvis_gardien.py"))
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    h = Horloge()
    g.time = h
    return tmp, g, h


def ecrire_copie(g, quand, present=True):
    dest = g.chemin(g.PRECEDENT)
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    for n in ("jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py"):
        with open(os.path.join(dest, n), "w", encoding="utf-8") as f:
            f.write('VERSION = "2.13"\n' if n == "jarvis_claude.py" else "# x\n")
    infos = {"version": "2.13", "vers": "2.14", "fichiers": 3}
    if present:
        infos["quand"] = quand
    with open(os.path.join(dest, "version.json"), "w", encoding="utf-8") as f:
        json.dump(infos, f)


def existe(g):
    return os.path.isdir(g.chemin(g.PRECEDENT))


def journal(g):
    try:
        with open(g.chemin("jarvis.log"), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


# ---------- 1. dates invalides ----------
print("1. dates absentes, invalides ou incohérentes")
base = 1_800_000_000
cas = [("absente", None, False), ("texte", "abc", True), ("vide (null)", None, True), ("zéro", 0, True),
       ("négative", -5, True), ("avant 2020", 1_000_000_000, True), ("dans un an", base + 365 * 86400, True),
       ("booléen", True, True), ("liste", [1, 2], True), ("infinie", 1e999, True)]
for nom, valeur, presente in cas:
    for qui, age in (("ancien gardien (15 min)", 900), ("nouveau gardien (15 min)", 900)):
        tmp, g, h = nouveau()
        ecrire_copie(g, valeur, presente)
        debut = h.t - age if qui.startswith("ancien") else h.t
        g.surveiller(Faux(h, h.t + age + 5), debut, [])
        verifier(f"date {nom} : copie gardée ({qui})", existe(g))
        shutil.rmtree(tmp, ignore_errors=True)
tmp, g, h = nouveau()
verifier("copie_faite_avant refuse NaN", not g.copie_faite_avant({"quand": float("nan")}, h.t))
verifier("copie_faite_avant accepte une date correcte", g.copie_faite_avant({"quand": int(h.t) - 5}, h.t))
verifier("copie_faite_avant accepte une date en texte numérique", g.copie_faite_avant({"quand": str(int(h.t) - 5)}, h.t))
shutil.rmtree(tmp, ignore_errors=True)

# ---------- 2. mise à jour interrompue, redémarrage de l'ancienne version ----------
print("2. mise à jour interrompue puis redémarrage de l'ancienne version")
tmp, g, h = nouveau()
ecrire_copie(g, int(h.t))
ancien_debut = h.t - 900
g.surveiller(Faux(h, h.t + 30), ancien_debut, [])                     # l'ancien gardien passe (pas arrêté à temps)
verifier("l'ancien gardien (déjà vieux) ne l'efface pas", existe(g))
g.surveiller(Faux(h, h.t + 1200), ancien_debut, [])                   # il continue 20 minutes de plus
verifier("même 20 minutes plus tard, l'ancien gardien ne l'efface pas", existe(g))
h.t += 5                                                              # installation interrompue : l'ancienne version redémarre
debut_redemarrage = h.t
g.surveiller(Faux(h, h.t + 590), debut_redemarrage, [])
verifier("redémarrage : copie encore là à 9 min 50", existe(g))
g.surveiller(Faux(h, h.t + 20), debut_redemarrage, [])
verifier("redémarrage : copie effacée après 10 min de CE démarrage", not existe(g))
verifier("redémarrage : effacement annoncé une seule fois", journal(g).count("copie de la version d'avant effacée") == 1)
shutil.rmtree(tmp, ignore_errors=True)

# ---------- 3. effacement confirmé avant d'être annoncé ----------
print("3. effacement confirmé avant d'être annoncé")
tmp, g, h = nouveau()
ecrire_copie(g, int(h.t) - 10)
vrai_rmtree = g.shutil.rmtree
g.shutil.rmtree = lambda *a, **k: None                                # l'effacement échoue (fichier verrouillé...)
ok = g.valider_version()
verifier("effacement impossible : valider_version renvoie faux", ok is False)
verifier("effacement impossible : la copie est toujours là", existe(g))
verifier("effacement impossible : aucune annonce « effacée »", "effacée" not in journal(g).replace("pas pu être effacée", ""))
verifier("effacement impossible : une ligne d'échec", "n'a pas pu être effacée" in journal(g))
for _ in range(10):                                                   # 10 passages de 5 s : un seul essai par minute
    g.valider_version(); h.t += 5
verifier("moins d'un essai par minute (pas de ligne répétée)", journal(g).count("n'a pas pu être effacée") == 1)
h.t += 120
g.shutil.rmtree = vrai_rmtree                                         # le fichier est libéré
ok = g.valider_version()
verifier("après libération : effacée pour de bon", ok is True and not existe(g))
verifier("après libération : annoncé une fois", journal(g).count("copie de la version d'avant effacée") == 1)
shutil.rmtree(tmp, ignore_errors=True)

tmp, g, h = nouveau()
ecrire_copie(g, int(h.t) - 10)
os.chmod(os.path.join(g.chemin(g.PRECEDENT), "jarvis_claude.py"), stat.S_IREAD)       # fichier en lecture seule
ok = g.valider_version()
verifier("fichier en lecture seule : copie quand même effacée", ok is True and not existe(g))
shutil.rmtree(tmp, ignore_errors=True)

# ---------- 4. la création de la copie échoue ----------
print("4. échec de la création de la copie de sécurité")
import jarvis_config, jarvis_maj as M

racine = tempfile.mkdtemp(prefix="essai_copie_maj_")
notes = []
M._noter = lambda *a, **k: notes.append(" ".join(str(x) for x in a))
vrai_chemin, vrai_prec = jarvis_config.chemin, M.DOSSIER_PRECEDENT
jarvis_config.chemin = lambda *m: os.path.join(racine, *m)
M.DOSSIER_PRECEDENT = os.path.join(racine, "version_precedente")
M._noter_modules_avant = lambda: True
M.version_actuelle = lambda: "2.13"
M.time.sleep = lambda s: None
for n in ("jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py", "jarvis_maj.py"):
    with open(os.path.join(racine, n), "w", encoding="utf-8") as f:
        f.write("# x\n")
try:
    n = M.sauvegarder_avant_maj("2.14")
    infos = json.load(open(os.path.join(M.DOSSIER_PRECEDENT, "version.json"), encoding="utf-8"))
    verifier("copie normale : fichiers copiés et date notée", n == 4 and infos["fichiers"] == 4 and infos["quand"] > 1_577_836_800)
    verifier("copie normale : aucun avertissement", not any("SANS copie" in x for x in notes))

    vrai_copy2, appels = M.shutil.copy2, []
    def copy2_ko(*a, **k):
        appels.append(1)
        raise OSError("disque plein")
    M.shutil.copy2 = copy2_ko
    notes.clear()
    n = M.sauvegarder_avant_maj("2.14")
    verifier("copie impossible : renvoie 0", n == 0)
    verifier("copie impossible : deuxième essai fait", len(appels) >= 2)
    verifier("copie impossible : aucune copie à moitié faite, ni ancienne copie", not os.path.isdir(M.DOSSIER_PRECEDENT))
    verifier("copie impossible : ligne claire dans le journal", any("SANS copie de sécurité" in x for x in notes))

    M.shutil.copy2 = vrai_copy2
    tentatives = []
    def copy2_une_fois(*a, **k):
        tentatives.append(1)
        if len(tentatives) == 1:
            raise OSError("verrou passager")
        return vrai_copy2(*a, **k)
    M.shutil.copy2 = copy2_une_fois
    notes.clear()
    n = M.sauvegarder_avant_maj("2.14")
    verifier("échec passager : le 2e essai réussit, copie complète", n == 4 and os.path.isfile(os.path.join(M.DOSSIER_PRECEDENT, "version.json")))
    verifier("échec passager : aucun avertissement", not any("SANS copie" in x for x in notes))
    M.shutil.copy2 = vrai_copy2

    # l'ancienne copie (d'une autre version) ne peut pas être effacée : on ne la mélange pas, on la rend inutilisable
    vrai_rm = M.shutil.rmtree
    M.shutil.rmtree = lambda *a, **k: None
    notes.clear()
    n = M.sauvegarder_avant_maj("2.14")
    verifier("ancienne copie impossible à effacer : renvoie 0", n == 0)
    verifier("ancienne copie rendue inutilisable (plus de version.json)",
             not os.path.isfile(os.path.join(M.DOSSIER_PRECEDENT, "version.json")))
    M.shutil.rmtree = vrai_rm
finally:
    jarvis_config.chemin, M.DOSSIER_PRECEDENT = vrai_chemin, vrai_prec
    shutil.rmtree(racine, ignore_errors=True)

print(f"{reussis} réussis, {len(rates)} ratés.")
for r in rates:
    print("  RATÉ :", r)
sys.exit(0 if not rates else 1)
