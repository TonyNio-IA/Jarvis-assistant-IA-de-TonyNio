# -*- coding: utf-8 -*-
"""Essai 17/12/2026 (2e vérification de ChatGPT), avec de VRAIS processus :
1. coupure juste après le remplacement de jarvis_gardien.py par celui de la 2.14, puis redémarrage réel du gardien
   présent sur le disque dans un nouveau processus : la réparation fonctionne toujours ;
2. une remise en état incomplète au démarrage ne laisse jamais lancer Jarvis avec un mélange de versions.
Dossiers provisoires, port du gardien détourné : le vrai Jarvis de ce PC n'est jamais touché."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE_GARDIEN_214 = os.path.join(RACINE, "essais", "fixtures_recuperation", "jarvis_gardien_2_14.py")
if not os.path.isfile(FIXTURE_GARDIEN_214):
    FIXTURE_GARDIEN_214 = os.path.join(RACINE, "tests", "fixtures_recuperation", "jarvis_gardien_2_14.py")
reussis, rates = 0, []
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def verifier(nom, cond, detail=""):
    global reussis
    if cond:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATÉ", nom, f" [{detail}]" if detail else "")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write(texte)


AUTRES = ("jarvis_claude.py", "jarvis_outils.py", "jarvis_reacteur.py", "jarvis_voix.py")
REACTEUR = '''# jarvis_reacteur.py version {v}
import json, os, re, sys
d = os.path.dirname(os.path.abspath(__file__))
vs = {{}}
for n in sorted(os.listdir(d)):
    if n.startswith("jarvis_") and n.endswith(".py") and n not in ("jarvis_gardien.py", "jarvis_recuperation.py"):
        m = re.search(r"version (\\d+\\.\\d+)", open(os.path.join(d, n), encoding="utf-8").read().splitlines()[0])
        vs[n] = m.group(1) if m else "?"
with open(os.path.join(d, "lance.json"), "a", encoding="utf-8") as f:
    f.write(json.dumps({{"versions": sorted(set(vs.values())), "detail": vs}}) + "\\n")
sys.exit(0)
'''


def contenu(nom, v):
    if nom == "jarvis_reacteur.py":
        return REACTEUR.format(v=v)
    if nom == "jarvis_claude.py":
        return f'# jarvis_claude.py version {v}\nVERSION = "{v}"\n'
    return f"# {nom} version {v}\ndef f():\n    return '{nom} {v}'\n"


RUNNER = '''import os, runpy, socket, sys
_b = socket.socket.bind
def _bind(self, addr, *a):
    if isinstance(addr, tuple) and len(addr) > 1 and addr[1] == 47822:
        addr = (addr[0], 0)                      # l'essai ne prend pas la place du vrai gardien de ce PC
    return _b(self, addr, *a)
socket.socket.bind = _bind
gardien = sys.argv[1]
sys.argv = [gardien]
runpy.run_path(gardien, run_name="__main__")
'''
CRASH = '''import os, sys
sys.path.insert(0, {tmp!r})
os.chdir({tmp!r})
import jarvis_gardien as g
APRES, COMPTE = {apres!r}, {compte!r}
_r = os.replace
etat = {{"n": 0}}
def faux(src, dst, *a, **k):
    _r(src, dst, *a, **k)
    base = os.path.basename(str(dst))
    if "retour_" in str(src) and base.startswith("jarvis_"):
        etat["n"] += 1
        if (APRES and base == APRES) or (COMPTE and etat["n"] == COMPTE):
            os._exit(9)                          # coupure nette : aucun nettoyage, aucun "finally"
os.replace = faux
g.revenir_en_arriere()
os._exit(0)
'''


def monter(tmp, version_installee="2.15", gardien_copie="reel"):
    """Dossier de Jarvis en 2.15 + copie de la 2.14 (le gardien de la copie est le VRAI gardien de la 2.14)."""
    shutil.copy2(os.path.join(RACINE, "jarvis_gardien.py"), os.path.join(tmp, "jarvis_gardien.py"))
    shutil.copy2(os.path.join(RACINE, "jarvis_recuperation.py"), os.path.join(tmp, "jarvis_recuperation.py"))
    for n in AUTRES:
        ecrire(os.path.join(tmp, n), contenu(n, version_installee))
    for rel, texte in (("config.json", '{"cle": "secret"}'), ("profils/a.json", '{"nom": "T"}'), ("memoires/s.txt", "souvenirs")):
        ecrire(os.path.join(tmp, rel), texte)
    dest = os.path.join(tmp, "version_precedente")
    os.makedirs(dest)
    for n in AUTRES:
        ecrire(os.path.join(dest, n), contenu(n, "2.14"))
    if gardien_copie == "reel":
        shutil.copy2(FIXTURE_GARDIEN_214, os.path.join(dest, "jarvis_gardien.py"))
    else:                                                   # le gardien de la copie sait réparer (code actuel + une ligne)
        ecrire(os.path.join(dest, "jarvis_gardien.py"), open(os.path.join(RACINE, "jarvis_gardien.py"), encoding="utf-8", newline="").read() + "\n# copie 2.14\n")
    noms = sorted(n for n in os.listdir(dest) if n.endswith(".py"))
    ecrire(os.path.join(dest, "version.json"), json.dumps(
        {"version": "2.14", "vers": version_installee, "quand": int(time.time()) - 60, "fichiers": len(noms),
         "empreintes": {n: sha(os.path.join(dest, n)) for n in noms}}))
    ecrire(os.path.join(tmp, "mise_a_jour.json"), json.dumps({"depuis": "2.14", "vers": version_installee, "quand": "x",
                                                              "lance_le": time.time() - 100}))
    ecrire(os.path.join(os.path.dirname(tmp), os.path.basename(tmp) + "_runner.py"), RUNNER)


def runner(tmp):
    return os.path.join(os.path.dirname(tmp), os.path.basename(tmp) + "_runner.py")


def plante(tmp, apres=None, compte=None):
    code = CRASH.format(tmp=tmp, apres=apres, compte=compte)
    ecrire(os.path.join(os.path.dirname(tmp), os.path.basename(tmp) + "_crash.py"), code)
    r = subprocess.run([sys.executable, os.path.join(os.path.dirname(tmp), os.path.basename(tmp) + "_crash.py")],
                       capture_output=True, timeout=120, creationflags=SANS_FENETRE)
    return r.returncode


def demarrer_gardien(tmp, reprise_s="1"):
    env = dict(os.environ, JARVIS_GARDIEN_REPRISE_S=reprise_s)
    env.pop("JARVIS_GARDIEN", None)
    return subprocess.Popen([sys.executable, runner(tmp), os.path.join(tmp, "jarvis_gardien.py")], cwd=tmp, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=SANS_FENETRE)


def attendre(cond, secondes=40):
    fin = time.time() + secondes
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.3)
    return cond()


def lances(tmp):
    try:
        return [json.loads(l) for l in open(os.path.join(tmp, "lance.json"), encoding="utf-8") if l.strip()]
    except OSError:
        return []


def versions_fichiers(tmp):
    v = set()
    for n in AUTRES:
        v.add(re.search(r"version (\d+\.\d+)", open(os.path.join(tmp, n), encoding="utf-8").readline()).group(1))
    return v


def journal(tmp):
    try:
        return open(os.path.join(tmp, "jarvis.log"), encoding="utf-8").read()
    except OSError:
        return ""


def provisoire(tmp):
    return tempfile.mkdtemp(prefix="essai_red_")


def fin(tmp, *processus):
    for p in processus:
        try:
            p.kill()
        except Exception:
            pass
    shutil.rmtree(tmp, ignore_errors=True)
    for suffixe in ("_runner.py", "_crash.py"):
        try:
            os.remove(os.path.join(os.path.dirname(tmp), os.path.basename(tmp) + suffixe))
        except OSError:
            pass


GARDIEN_214 = sha(FIXTURE_GARDIEN_214)
verifier("(le gardien 2.14 de l'essai est bien le vrai, publié : fichier présent)", os.path.isfile(FIXTURE_GARDIEN_214))

# ==================================================================== 1. coupure juste après jarvis_gardien.py
print("1. coupure juste après le remplacement de jarvis_gardien.py par celui de la 2.14, puis vrai redémarrage")
tmp = provisoire(None)
monter(tmp)
dev = sha(os.path.join(tmp, "jarvis_gardien.py"))
rc = plante(tmp, apres="jarvis_gardien.py")
verifier("coupure nette (os._exit) juste après le remplacement du gardien", rc == 9, rc)
verifier("le gardien du disque est maintenant celui de la 2.14", sha(os.path.join(tmp, "jarvis_gardien.py")) == GARDIEN_214)
verifier("le gardien étant remplacé EN DERNIER, tous les autres programmes sont déjà ceux de la 2.14",
         versions_fichiers(tmp) == {"2.14"}, versions_fichiers(tmp))
verifier("le retour est déjà noté (retour_version.json écrit avant les remplacements)",
         os.path.isfile(os.path.join(tmp, "retour_version.json")))
p = demarrer_gardien(tmp)
verifier("redémarrage réel du gardien 2.14 du disque : il relance Jarvis", attendre(lambda: lances(tmp)), journal(tmp))
verifier("Jarvis est lancé avec une seule version (2.14) : jamais un mélange",
         all(l["versions"] == ["2.14"] for l in lances(tmp)) and lances(tmp), lances(tmp))
p.wait(timeout=30)
fin(tmp, p)

print("   coupure après le gardien, le gardien de la copie sait réparer : il termine proprement, sans revenir en arrière")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
rc = plante(tmp, apres="jarvis_gardien.py")
avant = {n: sha(os.path.join(tmp, n)) for n in AUTRES}
verifier("(le marqueur du retour coupé est resté sur le disque)", rc == 9 and os.path.isfile(os.path.join(tmp, "retour_en_cours.json")))
p = demarrer_gardien(tmp)
verifier("gardien du disque (qui sait réparer) : Jarvis est lancé", attendre(lambda: lances(tmp)), journal(tmp))
p.wait(timeout=30)
verifier("les programmes restent ceux de la 2.14 (le retour n'est PAS défait)",
         {n: sha(os.path.join(tmp, n)) for n in AUTRES} == avant and versions_fichiers(tmp) == {"2.14"})
verifier("marqueur, dossiers provisoires et copie de la 2.14 nettoyés",
         not [n for n in os.listdir(tmp) if n.startswith("retour_") and n != "retour_version.json"]
         and not os.path.isdir(os.path.join(tmp, "version_precedente")))
verifier("le journal dit que le retour a été terminé", "terminé après une interruption" in journal(tmp), journal(tmp)[-300:])
fin(tmp, p)

print("   marqueur resté, puis un fichier changé par une mise à jour ultérieure (3e contenu) : rien n'est défait")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, apres="jarvis_gardien.py")
ecrire(os.path.join(tmp, "jarvis_outils.py"), "# jarvis_outils.py version 2.14\ndef f():\n    return 'correctif ulterieur'\n")
avant = {n: sha(os.path.join(tmp, n)) for n in AUTRES}
p = demarrer_gardien(tmp)
verifier("Jarvis est lancé", attendre(lambda: lances(tmp)), journal(tmp))
p.wait(timeout=30)
verifier("aucun fichier n'est défait ni remplacé", {n: sha(os.path.join(tmp, n)) for n in AUTRES} == avant)
verifier("le marqueur est ignoré et effacé", not os.path.exists(os.path.join(tmp, "retour_en_cours.json"))
         and "ont été changés depuis" in journal(tmp), journal(tmp)[-300:])
fin(tmp, p)

print("   coupure au milieu (gardien encore celui de la 2.15) : le vrai redémarrage remet tout comme avant")
for apres, nom in (("jarvis_claude.py", "après le 1er fichier"), (None, "après le 3e fichier")):
    tmp = provisoire(None)
    monter(tmp)
    rc = plante(tmp, apres=apres, compte=None if apres else 3)
    verifier(f"coupure nette {nom}", rc == 9, rc)
    verifier(f"{nom} : état mélangé constaté avant le redémarrage", versions_fichiers(tmp) == {"2.14", "2.15"}, versions_fichiers(tmp))
    p = demarrer_gardien(tmp)
    verifier(f"{nom} : vrai redémarrage, Jarvis est lancé", attendre(lambda: lances(tmp)), journal(tmp))
    verifier(f"{nom} : Jarvis est lancé sur UNE seule version (2.15, remise comme avant)",
             lances(tmp) and all(l["versions"] == ["2.15"] for l in lances(tmp)), lances(tmp))
    p.wait(timeout=30)
    verifier(f"{nom} : réglages, profils, mémoires intacts",
             open(os.path.join(tmp, "config.json"), encoding="utf-8").read() == '{"cle": "secret"}'
             and open(os.path.join(tmp, "memoires", "s.txt"), encoding="utf-8").read() == "souvenirs")
    fin(tmp, p)

# ==================================================================== 2. remise en état impossible
print("2. remise en état incomplète au démarrage : Jarvis n'est PAS lancé tant que les fichiers sont mélangés")
tmp = provisoire(None)
monter(tmp)
plante(tmp, compte=2)                                       # claude et outils posés en 2.14, reacteur/voix/gardien encore en 2.15
verrous = [open(os.path.join(tmp, "jarvis_claude.py"), "rb"),      # déjà remplacé : empêche de revenir en 2.15
           open(os.path.join(tmp, "jarvis_voix.py"), "rb")]         # pas encore remplacé : empêche de finir vers la 2.14
verifier("(mélange constaté, deux fichiers verrouillés)", versions_fichiers(tmp) == {"2.14", "2.15"})
p = demarrer_gardien(tmp, reprise_s="1")
time.sleep(8)
verifier("remise en état impossible : le gardien attend, Jarvis N'EST PAS lancé", p.poll() is None and not lances(tmp), lances(tmp))
verifier("le journal explique pourquoi Jarvis n'est pas relancé", "n'est pas relancé" in journal(tmp), journal(tmp)[-300:])
verifier("aucun fichier n'a été touché pendant l'attente (toujours le même mélange)", versions_fichiers(tmp) == {"2.14", "2.15"})
for v in verrous:
    v.close()
verifier("fichiers libérés : la remise en état se termine et Jarvis est lancé", attendre(lambda: lances(tmp), 40), journal(tmp)[-400:])
verifier("Jarvis est lancé sur UNE seule version", lances(tmp) and all(len(l["versions"]) == 1 for l in lances(tmp)), lances(tmp))
verifier("les fichiers sont tous d'une même version après la remise en état", len(versions_fichiers(tmp)) == 1, versions_fichiers(tmp))
p.wait(timeout=30)
fin(tmp, p)

print("   même cas, mais le retour est coupé en cours de route dans le processus lui-même (sans nouveau démarrage)")
sys.path.insert(0, RACINE)
tmp = provisoire(None)
monter(tmp)
import importlib.util
sys.modules.pop("jarvis_recuperation", None)
sys.path.insert(0, tmp)
spec = importlib.util.spec_from_file_location("gard_red", os.path.join(tmp, "jarvis_gardien.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
verrous = [open(os.path.join(tmp, "jarvis_voix.py"), "rb")]
r = g.revenir_en_arriere()
verifier("fichier verrouillé pendant le retour : pas de retour, et tout est remis comme avant (aucun mélange)",
         r is None and versions_fichiers(tmp) == {"2.15"} and not os.path.exists(os.path.join(tmp, "retour_en_cours.json")), versions_fichiers(tmp))
verifier("retour_version.json retiré avec le retour annulé", not os.path.exists(os.path.join(tmp, "retour_version.json")))
for v in verrous:
    v.close()
sys.path.remove(tmp)
fin(tmp)

print("   marqueur d'un vieux retour (la version a changé depuis) : ignoré, rien n'est défait")
tmp = provisoire(None)
monter(tmp)
plante(tmp, apres="jarvis_gardien.py")
for n in AUTRES:
    ecrire(os.path.join(tmp, n), contenu(n, "2.16"))                  # mise à jour ultérieure vers la 2.16
avant = {n: sha(os.path.join(tmp, n)) for n in AUTRES}
shutil.copy2(os.path.join(RACINE, "jarvis_gardien.py"), os.path.join(tmp, "jarvis_gardien.py"))
p = demarrer_gardien(tmp)
verifier("la 2.16 démarre normalement", attendre(lambda: lances(tmp)), journal(tmp))
p.wait(timeout=30)
verifier("la 2.16 n'est pas défaite par le vieux marqueur", {n: sha(os.path.join(tmp, n)) for n in AUTRES} == avant)
verifier("le vieux marqueur est effacé", not os.path.exists(os.path.join(tmp, "retour_en_cours.json"))
         and "ancien marqueur de retour ignoré" in journal(tmp))
fin(tmp, p)

print(f"{reussis} réussis, {len(rates)} ratés.")
for r_ in rates:
    print("  RATÉ :", r_)
sys.exit(0 if not rates else 1)
