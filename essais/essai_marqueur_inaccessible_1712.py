# -*- coding: utf-8 -*-
"""Essai 17/12/2026 (dernier contrôle de ChatGPT) : « inaccessible » n'est pas « absent ».
- retour_en_cours.json illisible, verrouillé, vide, tronqué ou corrompu après une interruption ;
- jarvis_claude.py temporairement illisible pendant la récupération.
Dans tous ces cas : rien n'est effacé de ce qui sert à réparer, jamais de démarrage sur un mélange de versions, et la
réparation aboutit dès que c'est possible. VRAIS processus, dossiers provisoires, port du gardien détourné."""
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



import ctypes
from ctypes import wintypes
k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.CreateFileW.restype = wintypes.HANDLE
k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                            wintypes.DWORD, wintypes.HANDLE]
k32.CloseHandle.argtypes = [wintypes.HANDLE]


def verrouiller(chemin_):
    """Ouverture EXCLUSIVE : plus personne ne peut lire, ni remplacer, ni effacer ce fichier (comme un antivirus)."""
    h = k32.CreateFileW(chemin_, 0x80000000, 0, None, 3, 0, None)
    if h in (None, -1, 0xFFFFFFFFFFFFFFFF, 0xFFFFFFFF):
        raise OSError("verrou impossible")
    return h


def liberer(h):
    k32.CloseHandle(h)


def p(tmp, *n):
    return os.path.join(tmp, *n)


def existe(tmp, *n):
    return os.path.exists(p(tmp, *n))


def copies_gardees(tmp):
    return all(existe(tmp, n) for n in ("version_precedente", "retour_ancien", "retour_nouveau"))


GARDIEN_214 = sha(FIXTURE_GARDIEN_214)

# ==================================================================== 1. marqueur inaccessible
print("1. retour_en_cours.json verrouillé : on ne le prend pas pour une absence")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
verifier("coupure nette en plein retour", plante(tmp, compte=2) == 9)
verifier("(état mélangé, marqueur, double du marqueur et copies présents)",
         versions_fichiers(tmp) == {"2.14", "2.15"} and existe(tmp, "retour_en_cours.json") and existe(tmp, "retour_en_cours.json.sauv")
         and copies_gardees(tmp))
h1 = verrouiller(p(tmp, "retour_en_cours.json"))
h2 = verrouiller(p(tmp, "retour_en_cours.json.sauv"))
avant = {n: sha(p(tmp, n)) for n in AUTRES} if False else None
pr = demarrer_gardien(tmp)
time.sleep(8)
verifier("marqueur ET double inaccessibles : Jarvis n'est PAS lancé", pr.poll() is None and not lances(tmp), lances(tmp))
verifier("rien n'a été effacé : copies de réparation toujours là", copies_gardees(tmp))
verifier("rien n'a été touché : toujours le même mélange", versions_fichiers(tmp) == {"2.14", "2.15"}, versions_fichiers(tmp))
verifier("le journal explique que le marqueur est inaccessible", "inaccessible" in journal(tmp), journal(tmp)[-400:])
liberer(h1)
liberer(h2)
verifier("marqueur libéré : la réparation aboutit et Jarvis est lancé", attendre(lambda: lances(tmp), 40), journal(tmp)[-400:])
verifier("Jarvis est lancé sur UNE seule version", lances(tmp) and all(len(l["versions"]) == 1 for l in lances(tmp)), lances(tmp))
verifier("tous les fichiers sont d'une même version", len(versions_fichiers(tmp)) == 1, versions_fichiers(tmp))
pr.wait(timeout=30)
fin(tmp, pr)

print("   marqueur verrouillé mais son double lisible : le double sert, la réparation se fait")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, compte=2)
h1 = verrouiller(p(tmp, "retour_en_cours.json"))
pr = demarrer_gardien(tmp)
verifier("Jarvis est lancé", attendre(lambda: lances(tmp)), journal(tmp)[-400:])
verifier("sur UNE seule version (2.15 remise comme avant)", lances(tmp) and all(l["versions"] == ["2.15"] for l in lances(tmp)), lances(tmp))
pr.wait(timeout=30)
liberer(h1)
fin(tmp, pr)

# ==================================================================== 2. marqueur vide, tronqué, corrompu
print("2. marqueur abîmé (vide, tronqué, déchets, sans champs, mauvais type) : refait à partir des copies conservées")
for nom, fabrique in (("vide", lambda t: ""), ("tronqué", lambda t: t[: len(t) // 2]), ("déchets", lambda t: "\x00\x00\x00\x00"),
                      ("JSON sans les champs", lambda t: "{}"), ("liste au lieu d'un objet", lambda t: "[]")):
    tmp = provisoire(None)
    monter(tmp, gardien_copie="dev")
    plante(tmp, compte=2)
    for fichier in ("retour_en_cours.json", "retour_en_cours.json.sauv"):
        texte = open(p(tmp, fichier), encoding="utf-8").read()
        ecrire(p(tmp, fichier), fabrique(texte))
    pr = demarrer_gardien(tmp)
    verifier(f"{nom} : Jarvis est lancé (copies conservées, donc réparation possible)", attendre(lambda: lances(tmp)), journal(tmp)[-400:])
    verifier(f"{nom} : UNE seule version, remise comme avant (2.15)", lances(tmp) and all(l["versions"] == ["2.15"] for l in lances(tmp)), lances(tmp))
    verifier(f"{nom} : le journal parle du marqueur abîmé", "abîmé" in journal(tmp), journal(tmp)[-300:])
    pr.wait(timeout=30)
    verifier(f"{nom} : réglages, profils, mémoires intacts",
             open(p(tmp, "config.json"), encoding="utf-8").read() == '{"cle": "secret"}' and open(p(tmp, "memoires", "s.txt"), encoding="utf-8").read() == "souvenirs")
    fin(tmp, pr)

print("   marqueur vide ET double vide, coupure juste après le gardien (état complet) : le retour est TERMINÉ, pas défait")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, apres="jarvis_gardien.py")
avant = {n: sha(p(tmp, n)) for n in AUTRES}
ecrire(p(tmp, "retour_en_cours.json"), "")
ecrire(p(tmp, "retour_en_cours.json.sauv"), "{\"cible\": ")
pr = demarrer_gardien(tmp)
verifier("Jarvis est lancé", attendre(lambda: lances(tmp)), journal(tmp)[-400:])
pr.wait(timeout=30)
verifier("les programmes restent ceux de la 2.14", {n: sha(p(tmp, n)) for n in AUTRES} == avant and versions_fichiers(tmp) == {"2.14"})
verifier("Jarvis lancé sur la seule 2.14", lances(tmp) and all(l["versions"] == ["2.14"] for l in lances(tmp)), lances(tmp))
verifier("copies et marqueurs nettoyés une fois le retour terminé",
         not any(existe(tmp, n) for n in ("retour_ancien", "retour_nouveau", "retour_en_cours.json", "retour_en_cours.json.sauv", "version_precedente")))
fin(tmp, pr)

print("   marqueur absent mais son double présent (effacé par un antivirus ?) : le double sert")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, compte=2)
os.remove(p(tmp, "retour_en_cours.json"))
pr = demarrer_gardien(tmp)
verifier("Jarvis est lancé sur UNE seule version (2.15)", attendre(lambda: lances(tmp)) and all(l["versions"] == ["2.15"] for l in lances(tmp)), journal(tmp)[-300:])
pr.wait(timeout=30)
fin(tmp, pr)

# ==================================================================== 3. jarvis_claude.py illisible
print("3. jarvis_claude.py temporairement illisible pendant la réparation : rien n'est décidé, rien n'est effacé")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, compte=2)
h = verrouiller(p(tmp, "jarvis_claude.py"))
pr = demarrer_gardien(tmp)
time.sleep(8)
verifier("jarvis_claude.py inaccessible : Jarvis n'est PAS lancé", pr.poll() is None and not lances(tmp), lances(tmp))
verifier("le marqueur et toutes les copies sont conservés (le marqueur n'est pas pris pour un vieux marqueur)",
         copies_gardees(tmp) and existe(tmp, "retour_en_cours.json"))
verifier("le journal explique que jarvis_claude.py est inaccessible", "jarvis_claude.py est inaccessible" in journal(tmp), journal(tmp)[-400:])
verifier("aucun ancien marqueur « ignoré » à tort", "ancien marqueur de retour ignoré" not in journal(tmp))
liberer(h)
verifier("fichier libéré : la réparation aboutit et Jarvis est lancé", attendre(lambda: lances(tmp), 40), journal(tmp)[-400:])
verifier("Jarvis est lancé sur UNE seule version", lances(tmp) and all(len(l["versions"]) == 1 for l in lances(tmp)), lances(tmp))
pr.wait(timeout=30)
fin(tmp, pr)

print("   même cas avec un retour complet (coupure après le gardien) : terminé une fois le fichier libéré, jamais défait")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, apres="jarvis_gardien.py")
h = verrouiller(p(tmp, "jarvis_claude.py"))
pr = demarrer_gardien(tmp)
time.sleep(6)
verifier("Jarvis n'est pas lancé tant que jarvis_claude.py est inaccessible", pr.poll() is None and not lances(tmp))
verifier("copies conservées", copies_gardees(tmp) or existe(tmp, "version_precedente"))
liberer(h)
verifier("libéré : Jarvis est lancé", attendre(lambda: lances(tmp), 40), journal(tmp)[-400:])
pr.wait(timeout=30)
verifier("les programmes sont ceux de la 2.14 (retour terminé, pas défait)", versions_fichiers(tmp) == {"2.14"}, versions_fichiers(tmp))
fin(tmp, pr)

print("   retour demandé alors que jarvis_claude.py est illisible : reporté, rien n'est changé ni effacé")
sys.path.insert(0, RACINE)
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
import importlib.util
sys.modules.pop("jarvis_recuperation", None)
sys.path.insert(0, tmp)
spec = importlib.util.spec_from_file_location("gard_ill", p(tmp, "jarvis_gardien.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
empreintes = {n: sha(p(tmp, n)) for n in os.listdir(tmp) if n.endswith(".py")}
ecrire(p(tmp, "recuperation_en_attente.json"), json.dumps({"avant": "2.14", "apres": "2.15", "quand": int(time.time())}))
h = verrouiller(p(tmp, "jarvis_claude.py"))
verifier("revenir_en_arriere : pas de retour (None)", g.revenir_en_arriere() is None)
verifier("aucun marqueur de retour créé, aucun fichier changé", not existe(tmp, "retour_en_cours.json")
         and all(existe(tmp, n) for n in ("version_precedente",)) and not existe(tmp, "retour_version.json"))
verifier("le marqueur « récupération en attente » n'est PAS effacé comme périmé", g.recuperation_en_attente() is not None
         and existe(tmp, "recuperation_en_attente.json"))
ecrire(p(tmp, "retour_en_cours.json"), "{}")
verifier("valider_version n'efface pas la copie tant qu'un marqueur de retour existe", g.valider_version() is False and existe(tmp, "version_precedente"))
os.remove(p(tmp, "retour_en_cours.json"))
liberer(h)
verifier("(les fichiers n'ont pas changé)", {n: sha(p(tmp, n)) for n in empreintes} == empreintes)
verifier("fichier libéré : le retour se fait normalement", g.revenir_en_arriere() == ("2.15", "2.14") and versions_fichiers(tmp) == {"2.14"},
         versions_fichiers(tmp))
sys.path.remove(tmp)
fin(tmp)

print("   jarvis_claude.py lisible mais sans numéro de version (abîmé) : le marqueur n'est pas jeté, les empreintes décident")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, apres="jarvis_gardien.py")
# jarvis_claude.py d'origine de la 2.14 abîmé APRÈS le retour : on le répare via les empreintes ? non : il est « changé depuis »
ecrire(p(tmp, "jarvis_claude.py"), "# jarvis_claude.py version 2.14\n# (numéro effacé)\n")
avant = {n: sha(p(tmp, n)) for n in AUTRES}
pr = demarrer_gardien(tmp)
verifier("Jarvis est lancé (fichier abîmé reconnu comme « changé depuis »)", attendre(lambda: lances(tmp)), journal(tmp)[-300:])
pr.wait(timeout=30)
verifier("rien n'est défait ni remplacé", {n: sha(p(tmp, n)) for n in AUTRES} == avant)
fin(tmp, pr)

# ==================================================================== 4. deux marqueurs abîmés ET un fichier de réparation verrouillé
print("4. marqueur et double abîmés + un fichier de réparation verrouillé : impossibilité TEMPORAIRE, pas absence de données")
for nom, cible_verrou in (("copie de l'état d'avant (retour_ancien) verrouillée", ("retour_ancien", "jarvis_voix.py")),
                          ("copie de la version visée (version_precedente) verrouillée", ("version_precedente", "jarvis_claude.py")),
                          ("autre fichier de l'état d'avant verrouillé", ("retour_ancien", "jarvis_claude.py"))):
    tmp = provisoire(None)
    monter(tmp, gardien_copie="dev")
    plante(tmp, compte=2)
    ecrire(p(tmp, "retour_en_cours.json"), "")
    ecrire(p(tmp, "retour_en_cours.json.sauv"), "{\"cible\": ")
    h = verrouiller(p(tmp, *cible_verrou))
    pr = demarrer_gardien(tmp)
    time.sleep(7)
    verifier(f"{nom} : Jarvis n'est PAS lancé", pr.poll() is None and not lances(tmp), lances(tmp))
    verifier(f"{nom} : les copies ne sont pas nettoyées", copies_gardees(tmp))
    verifier(f"{nom} : toujours le même mélange, rien n'a été touché", versions_fichiers(tmp) == {"2.14", "2.15"}, versions_fichiers(tmp))
    verifier(f"{nom} : le journal dit que c'est inaccessible, pas absent", "inaccessible" in journal(tmp)
             and "aucune copie ne permet" not in journal(tmp), journal(tmp)[-400:])
    liberer(h)
    verifier(f"{nom} : verrou levé, la réparation aboutit et Jarvis est lancé", attendre(lambda: lances(tmp), 40), journal(tmp)[-500:])
    verifier(f"{nom} : UNE seule version (2.15, remise comme avant)", lances(tmp) and all(l["versions"] == ["2.15"] for l in lances(tmp)), lances(tmp))
    pr.wait(timeout=30)
    fin(tmp, pr)

print("   vraie absence de données de réparation (marqueurs abîmés, copies disparues) : pas d'attente infinie, c'est dit au journal")
tmp = provisoire(None)
monter(tmp, gardien_copie="dev")
plante(tmp, compte=2)
ecrire(p(tmp, "retour_en_cours.json"), "")
ecrire(p(tmp, "retour_en_cours.json.sauv"), "")
shutil.rmtree(p(tmp, "retour_ancien"))
shutil.rmtree(p(tmp, "version_precedente"))
pr = demarrer_gardien(tmp)
verifier("absence réelle : le gardien ne reste pas bloqué, Jarvis est lancé", attendre(lambda: lances(tmp), 30), journal(tmp)[-400:])
verifier("le journal dit qu'aucune copie ne permet de réparer", "aucune copie ne permet" in journal(tmp), journal(tmp)[-300:])
pr.wait(timeout=30)
fin(tmp, pr)

print(f"{reussis} réussis, {len(rates)} ratés.")
for r_ in rates:
    print("  RATÉ :", r_)
sys.exit(0 if not rates else 1)
