# -*- coding: utf-8 -*-
"""Essai (07/12/2026) : mise à jour sans installateur (jarvis_maj.preparer_directe + jarvis_appliquer_maj.py).
Tout se passe dans des dossiers provisoires : un faux Jarvis « 2.06 » et une fausse version « 2.07 ». Le vrai Jarvis
n'est jamais touché ; les seuls processus arrêtés sont des faux, lancés par l'essai lui-même."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, time
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _RACINE)
import jarvis_config, jarvis_maj, jarvis_appliquer_maj as A
try:
    import jarvis_rapports
    jarvis_rapports.erreur = lambda *a, **k: None          # aucun vrai rapport pendant l'essai
except Exception:
    pass

reussis, rates = 0, []


def verifier(nom, condition, detail=""):
    global reussis
    if condition:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATE", nom, f" [{detail}]" if detail else "")


BASE = tempfile.mkdtemp(prefix="jarvis-essai-majdirecte-")


def ecrire(dossier, rel, texte):
    chemin = os.path.join(dossier, *rel.split("/"))
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "wb") as f:
        f.write(texte.encode("utf-8") if isinstance(texte, str) else texte)


def lire(dossier, rel):
    try:
        with open(os.path.join(dossier, *rel.split("/")), "rb") as f:
            return f.read()
    except OSError:
        return None


ANCIEN = {"jarvis_claude.py": 'VERSION = "2.06"\nprint("ancien")\n', "jarvis_gardien.py": "x = 1\n",
          "jarvis_reacteur.py": "y = 1\n", "jarvis_appliquer_maj.py": open(os.path.join(_RACINE, "jarvis_appliquer_maj.py"), encoding="utf-8").read(),
          "README.md": "ancien\n", "requirements.txt": "numpy==1\n", "requirements-ps5.txt": "a==1\n",
          "docs/aide.md": "ancienne aide\n", "config.json": '{"prenom": "Essai"}', "memoire.json": "[1, 2]"}
NOUVEAU = {"jarvis_claude.py": 'VERSION = "2.07"\r\nprint("nouveau")\r\n', "jarvis_gardien.py": "x = 2\n",
           "jarvis_reacteur.py": "y = 2\n", "jarvis_appliquer_maj.py": ANCIEN["jarvis_appliquer_maj.py"],
           "jarvis_nouveau_module.py": "z = 3\n", "README.md": "nouveau\n", "requirements.txt": "numpy==1\n",
           "requirements-ps5.txt": "a==1\n", "docs/aide.md": "nouvelle aide\n", "docs/image.png": b"\x89PNG\r\n\x00\x01",
           "android/MainActivity.java": "pas copié\n", "tests/essai.py": "pas copié\n"}


def manifeste_de(fichiers, **extra):
    code = {rel: jarvis_maj.empreinte_canonique(rel, c.encode("utf-8") if isinstance(c, str) else c)
            for rel, c in fichiers.items()}
    m = {"version": "2.07", "etiquette": "v2.07", "code": code, "mise_a_jour_directe": True}
    m.update(extra)
    return m


def preparer_jarvis(nom):
    """Un faux dossier de Jarvis en 2.06 ; jarvis_config / jarvis_maj pointent dessus pendant l'essai."""
    d = os.path.join(BASE, nom)
    for rel, c in ANCIEN.items():
        ecrire(d, rel, c)
    jarvis_config.chemin = lambda *m: os.path.join(d, *m)
    jarvis_maj.DOSSIER_PRETE = os.path.join(d, "mise_a_jour_prete")
    jarvis_maj.RESULTAT_DIRECTE = os.path.join(d, "mise_a_jour_directe.json")
    jarvis_maj.FICHIER_SUIVI = os.path.join(d, "mise_a_jour.json")
    jarvis_maj.FICHIER_SIGNATURE = os.path.join(d, "signature_refusee.json")     # jamais dans le vrai dossier
    jarvis_maj.DOSSIER_PRECEDENT = os.path.join(d, "version_precedente")
    return d


def source_de(nom, fichiers):
    s = os.path.join(BASE, nom)
    for rel, c in fichiers.items():
        ecrire(s, rel, c)
    os.environ["JARVIS_MAJ_SOURCE"] = s
    return s


def appliquer(d, arret=True):
    """Lance l'application comme le ferait Jarvis, sans arrêter de vrais processus ni relancer Jarvis."""
    app = A.Application(d)
    relances = []
    app.arreter_jarvis = lambda attente=25: arret
    app.relancer = lambda: relances.append(1)
    ok = app.faire()
    return ok, relances, app


print("1. Quels fichiers sont copiés (même règle que l'installateur)")
verifier("programme jarvis_*.py copié", jarvis_maj.a_copier("jarvis_claude.py"))
verifier("docs/ copié", jarvis_maj.a_copier("docs/aide.md"))
verifier("requirements copié", jarvis_maj.a_copier("requirements.txt"))
verifier("tests/ jamais copié", not jarvis_maj.a_copier("tests/essai.py"))
verifier("android/ jamais copié", not jarvis_maj.a_copier("android/MainActivity.java"))
verifier("installateur jamais copié", not jarvis_maj.a_copier("installateur/corps.ps1"))
verifier("config.json (personnel) jamais copié", not jarvis_maj.a_copier("config.json"))

print("2. Quand la mise à jour directe est permise")
d = preparer_jarvis("permis")
verifier("manifeste sans la marque : non", not jarvis_maj.directe_possible({"version": "2.07"}, "2.07"))
verifier("marque à False : non", not jarvis_maj.directe_possible({"mise_a_jour_directe": False}, "2.07"))
verifier("sans le Python de Jarvis : non", not jarvis_maj.directe_possible({"mise_a_jour_directe": True}, "2.07"))
ecrire(d, "python-env/Scripts/pythonw.exe", b"MZ")
verifier("marque + Python de Jarvis + programme : oui", jarvis_maj.directe_possible({"mise_a_jour_directe": True}, "2.07"))
ecrire(d, "mise_a_jour_directe.json", json.dumps({"ok": False, "version": "2.07"}))
verifier("déjà ratée vers 2.07 : non (installateur)", not jarvis_maj.directe_possible({"mise_a_jour_directe": True}, "2.07"))
verifier("ratée vers 2.07, mais 2.08 : oui", jarvis_maj.directe_possible({"mise_a_jour_directe": True}, "2.08"))
os.environ["JARVIS_SANS_MAJ_DIRECTE"] = "1"
verifier("coupée par JARVIS_SANS_MAJ_DIRECTE : non", not jarvis_maj.directe_possible({"mise_a_jour_directe": True}, "2.08"))
del os.environ["JARVIS_SANS_MAJ_DIRECTE"]

print("3. Préparation : tout est vérifié avec le manifeste")
d = preparer_jarvis("prepa")
source_de("src_ok", NOUVEAU)
m = manifeste_de(NOUVEAU)
plan = jarvis_maj.preparer_directe(m)
attendus = sorted(r for r in NOUVEAU if jarvis_maj.a_copier(r))
verifier("plan : exactement les fichiers à copier", sorted(plan["fichiers"]) == attendus, sorted(plan["fichiers"]))
verifier("plan : version 2.07, depuis 2.06", plan["version"] == "2.07" and plan["depuis"] == "2.06", plan)
verifier("modules inchangés : pas de pip", plan["modules"] is False and plan["modules_ps5"] is False)
verifier("fichiers rangés dans mise_a_jour_prete",
         lire(jarvis_maj.DOSSIER_PRETE, "fichiers/jarvis_nouveau_module.py") == b"z = 3\n")
verifier("fin de ligne Windows acceptée (empreinte canonique)", "jarvis_claude.py" in plan["fichiers"])

for titre, modif, motif in (
        ("fichier modifié", lambda f: f.update({"jarvis_gardien.py": "x = 666\n"}), "modifié"),
        ("fichier en trop", lambda f: f.update({"jarvis_intrus.py": "mal = 1\n"}), "pas dans la version signée"),
        ("fichier manquant", lambda f: f.pop("jarvis_reacteur.py"), "manque")):
    d = preparer_jarvis("refus_" + titre.split()[1])
    f = dict(NOUVEAU)
    modif(f)
    source_de("src_" + titre.split()[1], f)
    try:
        jarvis_maj.preparer_directe(manifeste_de(NOUVEAU))
        verifier(f"{titre} : refusé", False, "accepté !")
    except ValueError as e:
        verifier(f"{titre} : refusé ({e})", motif in str(e), e)
    verifier(f"{titre} : rien n'est gardé", not os.path.exists(jarvis_maj.DOSSIER_PRETE))
    verifier(f"{titre} : vrai Jarvis intact", lire(d, "jarvis_gardien.py") == b"x = 1\n")

d = preparer_jarvis("modules")
f = dict(NOUVEAU, **{"requirements.txt": "numpy==2\n"})
source_de("src_modules", f)
plan = jarvis_maj.preparer_directe(manifeste_de(f))
verifier("requirements changé : pip prévu", plan["modules"] is True and plan["modules_ps5"] is False)

print("4. Application réussie")
d = preparer_jarvis("reussie")
source_de("src_reussie", NOUVEAU)
jarvis_maj.preparer_directe(manifeste_de(NOUVEAU))
ok, relances, _ = appliquer(d)
verifier("réussie", ok)
verifier("programmes remplacés", lire(d, "jarvis_gardien.py") == b"x = 2\n" and b"2.07" in lire(d, "jarvis_claude.py"))
verifier("nouveau module ajouté", lire(d, "jarvis_nouveau_module.py") == b"z = 3\n")
verifier("docs remplacée", lire(d, "docs/aide.md") == b"nouvelle aide\n" and lire(d, "docs/image.png") == NOUVEAU["docs/image.png"])
verifier("fichiers personnels intacts", lire(d, "config.json") == ANCIEN["config.json"].encode() and lire(d, "memoire.json") == b"[1, 2]")
verifier("rien de tests/ ni android/", lire(d, "tests/essai.py") is None and lire(d, "android/MainActivity.java") is None)
verifier("dossiers provisoires effacés", not os.path.exists(os.path.join(d, A.PRETE)) and not os.path.exists(os.path.join(d, A.SAUVEGARDE)))
r = json.load(open(os.path.join(d, A.RESULTAT), encoding="utf-8"))
verifier("résultat noté : ok, 2.07", r["ok"] is True and r["version"] == "2.07", r)
verifier("Jarvis relancé une fois", relances == [1])
verifier("aucun fichier .nouveau oublié", not [n for n in os.listdir(d) if n.endswith((".nouveau", ".ancien"))])

print("5. Échec après l'arrêt de Jarvis : tout revient comme avant")
d = preparer_jarvis("echec")
f = dict(NOUVEAU, **{"jarvis_reacteur.py": "def casse(:\n"})      # ne se lit pas
source_de("src_echec", f)
jarvis_maj.preparer_directe(manifeste_de(f))
avant = {rel: lire(d, rel) for rel in ANCIEN}
ok, relances, _ = appliquer(d)
verifier("échec signalé", not ok)
verifier("tous les anciens fichiers remis à l'identique", all(lire(d, rel) == avant[rel] for rel in ANCIEN),
         [rel for rel in ANCIEN if lire(d, rel) != avant[rel]])
verifier("nouveau module retiré", lire(d, "jarvis_nouveau_module.py") is None)
verifier("nouvelle docs retirée", lire(d, "docs/image.png") is None)
r = json.load(open(os.path.join(d, A.RESULTAT), encoding="utf-8"))
verifier("résultat : raté vers 2.07, avec la raison", r["ok"] is False and r["version"] == "2.07" and "jarvis_reacteur.py" in r["erreur"], r)
verifier("Jarvis relancé (ancienne version)", relances == [1])
verifier("dossiers provisoires effacés (tout est revenu)",
         not os.path.exists(os.path.join(d, A.PRETE)) and not os.path.exists(os.path.join(d, A.SAUVEGARDE)))
verifier("prochain essai : installateur", not jarvis_maj.directe_possible({"mise_a_jour_directe": True}, "2.07"))

print("6. Échec des modules Python (pip impossible) : retour en arrière")
d = preparer_jarvis("pip")
f = dict(NOUVEAU, **{"requirements.txt": "numpy==99\n"})
source_de("src_pip", f)
jarvis_maj.preparer_directe(manifeste_de(f))
ok, relances, _ = appliquer(d)            # pas de python-env dans le faux Jarvis : pip impossible
verifier("échec signalé", not ok)
verifier("anciens fichiers remis", lire(d, "jarvis_gardien.py") == b"x = 1\n" and lire(d, "requirements.txt") == b"numpy==1\n")

print("7. Fichier préparé changé entre-temps : abandon AVANT d'arrêter Jarvis")
d = preparer_jarvis("change")
source_de("src_change", NOUVEAU)
jarvis_maj.preparer_directe(manifeste_de(NOUVEAU))
ecrire(jarvis_maj.DOSSIER_PRETE, "fichiers/jarvis_gardien.py", "piege = 1\n")
arrets = []
app = A.Application(d)
app.arreter_jarvis = lambda attente=25: arrets.append(1) or True
app.relancer = lambda: None
verifier("abandon", not app.faire())
verifier("Jarvis jamais arrêté", arrets == [])
verifier("rien de changé", lire(d, "jarvis_gardien.py") == b"x = 1\n")

print("8. Plan piégé (chemin qui sort du dossier) : refusé")
d = preparer_jarvis("piege")
os.makedirs(os.path.join(d, A.PRETE, "fichiers"), exist_ok=True)
ecrire(d, A.PRETE + "/plan.json", json.dumps({"version": "2.07", "fichiers": {"../dehors.py": "AA"}}))
app = A.Application(d)
app.arreter_jarvis = lambda attente=25: arrets.append(2) or True
verifier("abandon", not app.faire())
verifier("rien écrit hors du dossier", not os.path.exists(os.path.join(BASE, "dehors.py")) and arrets == [])

print("9. Jarvis ne s'arrête pas : abandon, rien de changé")
d = preparer_jarvis("bloque")
source_de("src_bloque", NOUVEAU)
jarvis_maj.preparer_directe(manifeste_de(NOUVEAU))
ok, relances, _ = appliquer(d, arret=False)
verifier("abandon", not ok)
verifier("rien de changé", lire(d, "jarvis_gardien.py") == b"x = 1\n")

print("10. Arrêt de vrais processus : seulement ceux de CE dossier")
d = preparer_jarvis("processus")
dort = "import time\ntime.sleep(120)\n"
autre = os.path.join(BASE, "autre_jarvis")
for dossier in (d, autre):
    ecrire(dossier, "jarvis_gardien.py", dort)
    ecrire(dossier, "jarvis_reacteur.py", dort)
procs = [subprocess.Popen([sys.executable, os.path.join(d, n)], cwd=d) for n in ("jarvis_gardien.py", "jarvis_reacteur.py")]
temoin = subprocess.Popen([sys.executable, os.path.join(autre, "jarvis_gardien.py")], cwd=autre)
time.sleep(2)
app = A.Application(d)
trouves = app.processus_de_jarvis()
# le python.exe d'un environnement Python lance le vrai Python en processus enfant : 2 processus par programme,
# exactement comme le vrai Jarvis (gardien x2, réacteur x2)
import psutil
nos_pids = {p.pid for p in procs}
for p in procs:
    nos_pids |= {e.pid for e in psutil.Process(p.pid).children(recursive=True)}
verifier("les 2 faux Jarvis de ce dossier trouvés (avec leurs processus enfants), et rien d'autre",
         {p.pid for p in procs} <= {p.pid for p in trouves} <= nos_pids, ([p.pid for p in trouves], nos_pids))
verifier("arrêtés", app.arreter_jarvis(15))
time.sleep(1)
verifier("vraiment arrêtés", all(p.poll() is not None for p in procs))
verifier("le Jarvis d'un autre dossier n'est pas touché", temoin.poll() is None)
temoin.kill()

print("11. La phrase dite et le suivi (sans lancer quoi que ce soit)")
d = preparer_jarvis("phrase")
jarvis_maj.ATTENTE_AVANT_INSTALLATION = 3600          # le minuteur ne part jamais pendant l'essai
phrase = jarvis_maj._lancer_directe("2.07", {"version": "2.07"})
verifier("phrase de lancement", "2.07" in phrase and "redémarrerai" in phrase, phrase)
s = json.load(open(jarvis_maj.FICHIER_SUIVI, encoding="utf-8"))
verifier("suivi : depuis 2.06 vers 2.07", s["depuis"] == "2.06" and s["vers"] == "2.07", s)

print("12. installer() : passe d'abord par la mise à jour directe, sinon par l'installateur comme avant")
ecrits = []
jarvis_maj._ecrire_installateur = lambda programme: ecrits.append(programme) or (_ for _ in ()).throw(OSError("essai : pas de téléchargement"))
jarvis_maj.noter_echec = lambda *a, **k: False
for titre, m_essai, sources, attendu_directe in (
        ("version qui le permet", manifeste_de(NOUVEAU), NOUVEAU, True),
        ("ancienne version (sans la marque)", manifeste_de(NOUVEAU, mise_a_jour_directe=None), NOUVEAU, False),
        ("fichier modifié", manifeste_de(NOUVEAU), dict(NOUVEAU, **{"jarvis_gardien.py": "piege\n"}), False)):
    d = preparer_jarvis("installer_" + str(len(ecrits)) + titre[:3])
    ecrire(d, "python-env/Scripts/pythonw.exe", b"MZ")
    source_de("src_installer_" + titre[:3], sources)
    jarvis_maj.charger_manifeste = lambda cible, _m=m_essai: (dict(_m, _cle="essai"), b"{}", b"sig")
    jarvis_maj.disponible = ("2.07", "Jarvis 2.07")
    jarvis_maj._installation_lancee_le = 0.0
    avant = len(ecrits)
    phrase = jarvis_maj.installer()
    if attendu_directe:
        verifier(f"{titre} : mise à jour directe préparée, aucun .exe téléchargé",
                 len(ecrits) == avant and os.path.exists(os.path.join(jarvis_maj.DOSSIER_PRETE, "plan.json")), phrase)
    elif titre == "fichier modifié":
        verifier(f"{titre} : refusée par sécurité, ni directe ni .exe", len(ecrits) == avant and "signature" in phrase, phrase)
    else:
        verifier(f"{titre} : installateur .exe comme avant", len(ecrits) == avant + 1, phrase)

print("13. Antivirus qui refuse d'ENREGISTRER le .exe : le .bat prend le relais (avant : abandon)")
import time as _t
lances = []
class _FauxPopen:
    def __init__(self, args, **k):
        lances.append(list(args))
jarvis_maj.subprocess.Popen = _FauxPopen            # rien n'est vraiment lancé
jarvis_maj.sauvegarder_version = lambda cible=None: 0
jarvis_maj._installateur_tourne = lambda: False
jarvis_maj.ATTENTE_AVANT_INSTALLATION = 0.2
for titre, erreur_exe, lot_ok, attendu in (
        ("Permission denied", PermissionError(13, "Permission denied"), True, "bat"),
        ("écriture refusée (Errno 22)", OSError(22, "Invalid argument"), True, "bat"),
        ("Permission denied, .bat introuvable aussi", PermissionError(13, "Permission denied"), False, "rien"),
        ("panne d'Internet", OSError(10060, "délai dépassé"), True, "rien")):
    d = preparer_jarvis("lot_" + str(len(lances)) + titre[:4])
    jarvis_maj._dossiers_secours = lambda: []
    jarvis_maj.charger_manifeste = lambda cible: (dict(manifeste_de(NOUVEAU, mise_a_jour_directe=None), _cle="essai"), b"{}", b"sig")
    jarvis_maj._ecrire_installateur = lambda programme, _e=erreur_exe: (_ for _ in ()).throw(_e)
    lot = os.path.join(d, "Installer-Jarvis.bat")
    jarvis_maj._telecharger_lot = lambda dossier, _ok=lot_ok, _l=lot: _l if _ok else None
    jarvis_maj.disponible = ("2.07", "Jarvis 2.07")
    jarvis_maj._installation_lancee_le = 0.0
    avant = len(lances)
    phrase = jarvis_maj.installer()
    _t.sleep(0.8)
    nouveaux = lances[avant:]
    if attendu == "bat":
        verifier(f"{titre} : le .bat est lancé par cmd.exe, pas le .exe",
                 len(nouveaux) == 1 and nouveaux[0][0].lower().endswith("cmd.exe") and nouveaux[0][-1] == lot, (phrase, nouveaux))
        s = json.load(open(jarvis_maj.FICHIER_SUIVI, encoding="utf-8"))
        verifier(f"{titre} : suivi noté avec le .bat", s.get("programme") == lot, s)
    else:
        verifier(f"{titre} : rien n'est lancé (comme avant)", not nouveaux, (phrase, nouveaux))

shutil.rmtree(BASE, ignore_errors=True)
print()
print(f"{reussis} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
