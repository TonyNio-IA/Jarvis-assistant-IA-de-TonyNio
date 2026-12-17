# -*- coding: utf-8 -*-
"""Essai 17/12/2026 : scenario isole du gardien : la sauvegarde faite juste avant la mise a jour directe peut-elle etre
effacee par l'ANCIEN gardien (lance depuis plus de 10 minutes) avant que la nouvelle version ne demarre ?
Tout se passe dans un dossier temporaire. Rien n'est lance, rien n'est touche chez les utilisateurs."""
import importlib.util, json, os, shutil, subprocess, sys, tempfile

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_gardien.py")
MODE = "essai"


def charger(tmp):
    shutil.copy2(SRC, os.path.join(tmp, "jarvis_gardien.py"))
    spec = importlib.util.spec_from_file_location("gard_" + MODE, os.path.join(tmp, "jarvis_gardien.py"))
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    return g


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


def fichiers(dossier, version):
    os.makedirs(dossier, exist_ok=True)
    for n in ("jarvis_reacteur.py", "jarvis_gardien.py", "jarvis_claude.py"):
        with open(os.path.join(dossier, n), "w", encoding="utf-8") as f:
            f.write(f'VERSION = "{version}"\n' if n == "jarvis_claude.py" else "# x\n")


def sauvegarder(g, h):
    """Equivalent de jarvis_maj.sauvegarder_version (meme format de version.json)."""
    dest = g.chemin(g.PRECEDENT)
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    n = 0
    for nom in os.listdir(g.DOSSIER):
        if nom.startswith("jarvis_") and nom.endswith(".py"):
            shutil.copy2(os.path.join(g.DOSSIER, nom), os.path.join(dest, nom)); n += 1
    with open(os.path.join(dest, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": "2.13", "vers": "2.14", "quand": int(h.t), "fichiers": n}, f)


def existe(g):
    return os.path.isdir(g.chemin(g.PRECEDENT))


def nouveau():
    tmp = tempfile.mkdtemp(prefix="scen_gardien_")
    g = charger(tmp); h = Horloge(); g.time = h
    return tmp, g, h


def installer_214(tmp):
    with open(os.path.join(tmp, "jarvis_claude.py"), "w", encoding="utf-8") as f:
        f.write('VERSION = "2.14"\n')


def plantages(g, n=3):
    c = 0
    for _ in range(n):
        c = g.apres_arret(2, 20, c)


def main():
    r = []
    # Scenario principal : 1 ancienne version depuis 11 min, 2 sauvegarde, 3 passage du gardien, 4 installation,
    # 5 trois plantages rapides, 6 retour reel
    tmp, g, h = nouveau()
    fichiers(tmp, "2.13")
    debut_ancien = h.t - 660
    sauvegarder(g, h)
    r.append(("2. sauvegarde creee", existe(g)))
    g.surveiller(Faux(h, h.t + 12), debut_ancien, [])          # l'ancien gardien passe pendant la preparation (12 s)
    r.append(("3. sauvegarde encore presente apres le passage de l'ancien gardien", existe(g)))
    installer_214(tmp)
    plantages(g)
    r.append(("6. retour reel a la version precedente (2.13) apres 3 plantages rapides", g.version_installee() == "2.13"))
    shutil.rmtree(tmp, ignore_errors=True)

    # 7. la copie reste jusqu'a 10 min de fonctionnement de la NOUVELLE version
    tmp, g, h = nouveau()
    fichiers(tmp, "2.13"); sauvegarder(g, h)
    g.surveiller(Faux(h, h.t + 12), h.t - 660, [])             # ancien gardien
    installer_214(tmp)
    debut_nouveau = h.t
    g.surveiller(Faux(h, h.t + 590), debut_nouveau, [])
    r.append(("7a. copie encore la a 9 min 50 de la NOUVELLE version", existe(g)))
    g.surveiller(Faux(h, h.t + 20), debut_nouveau, [])
    r.append(("7b. copie effacee apres 10 min de la nouvelle version", not existe(g)))
    shutil.rmtree(tmp, ignore_errors=True)

    # 7c. ancienne version depuis moins de 10 min : pas d'effacement (cas qui marchait deja)
    tmp, g, h = nouveau()
    fichiers(tmp, "2.13"); sauvegarder(g, h)
    g.surveiller(Faux(h, h.t + 12), h.t - 120, [])
    r.append(("7c. ancienne version depuis 2 min : copie conservee", existe(g)))
    shutil.rmtree(tmp, ignore_errors=True)

    # 8. sauvegarde initiale impossible : aucune copie
    tmp, g, h = nouveau()
    fichiers(tmp, "2.14")
    try:
        plantages(g)
        r.append(("8. sans copie : pas d'exception, version inchangee", g.version_installee() == "2.14"))
    except Exception as e:
        r.append(("8. sans copie : exception " + repr(e), False))
    shutil.rmtree(tmp, ignore_errors=True)

    # 9. copie a moitie faite (sans version.json) : jamais utilisee
    tmp, g, h = nouveau()
    fichiers(tmp, "2.14")
    fichiers(g.chemin(g.PRECEDENT), "2.13")
    plantages(g)
    r.append(("9. copie sans version.json : aucun retour a moitie", g.version_installee() == "2.14"))
    shutil.rmtree(tmp, ignore_errors=True)

    # 10. installation interrompue : sauvegarde faite, nouvelle version jamais installee, ancien Jarvis relance
    tmp, g, h = nouveau()
    fichiers(tmp, "2.13"); sauvegarder(g, h)
    g.surveiller(Faux(h, h.t + 12), h.t - 660, [])             # ancien gardien efface-t-il ?
    r.append(("10. MAJ interrompue : copie gardee pour la prochaine tentative", existe(g)))
    shutil.rmtree(tmp, ignore_errors=True)

    print(f"=== gardien {MODE} ({SRC}) ===")
    for nom, ok in r:
        print(("OK   " if ok else "RAT\u00c9 ") + nom)
    sys.exit(0 if all(ok for _, ok in r) else 1)


main()

