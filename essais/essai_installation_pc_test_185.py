# -*- coding: utf-8 -*-
"""1.85 : corrections après l'essai d'installation le PC de test (01/12/2026).
- processeur modeste (Celeron...) : mode léger d'emblée, donc l'ancien réacteur ;
- Obsidian noté « échec » alors qu'il s'est installé un peu plus tard : rattrapé, raccourci du Bureau retiré ;
- micro refusé par la voie habituelle : les voies DirectSound et WASAPI sont proposées.
Rien n'est touché sur le PC (dossiers temporaires, fonctions remplacées)."""
import ast, os, re, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if not cond else "")


# 1. processeur modeste (fonctions lues dans jarvis_claude.py sans le lancer)
source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
arbre = ast.parse(source)
morceaux = [n for n in arbre.body if (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "_PROCESSEUR_MODESTE" for t in n.targets))
            or (isinstance(n, ast.FunctionDef) and n.name in ("nom_processeur", "processeur_modeste", "_micros_de_secours"))]
espace = {"re": re, "os": os}
exec(compile(ast.Module(body=morceaux, type_ignores=[]), "jarvis_claude_extrait", "exec"), espace)
pm = espace["processeur_modeste"]
for nom in ["Intel(R) Celeron(R) J4115 CPU @ 1.80GHz", "Intel(R) Celeron(R) N4020 CPU @ 1.10GHz", "Intel(R) Pentium(R) Silver N5000 CPU",
            "Intel(R) Atom(TM) x5-Z8350", "AMD Athlon Silver 3050U with Radeon Graphics", "Intel(R) Processor N100",
            "Intel(R) Pentium(R) CPU N3710 @ 1.60GHz"]:
    verifier(f"modeste : {nom}", pm(nom, 4))
for nom in ["Intel(R) Core(TM) i5-10400F CPU @ 2.90GHz", "AMD Ryzen 7 5800X 8-Core Processor", "Intel(R) Core(TM) i3-1115G4",
            "13th Gen Intel(R) Core(TM) i7-13700H", "AMD Ryzen 5 3500U with Radeon Vega Mobile Gfx"]:
    verifier(f"pas modeste : {nom}", not pm(nom, 8))
verifier("2 fils de calcul : modeste", pm("Intel(R) Core(TM) i3 inconnu", 2))
verifier("nom du processeur de ce PC lisible", isinstance(espace["nom_processeur"](), str))
verifier("le démarrage écrit la raison « processeur »", 'raison="processeur"' in source and "elif processeur_modeste():" in source)


# 2. micros de secours : même micro par DirectSound puis WASAPI
class FauxSd:
    class default:
        device = (0, 1)

    @staticmethod
    def query_devices():
        return [{"name": "Microphone (Realtek(R) Audio)", "hostapi": 0, "max_input_channels": 2},
                {"name": "Haut-parleurs", "hostapi": 0, "max_input_channels": 0},
                {"name": "Pilote de capture audio principal", "hostapi": 1, "max_input_channels": 2},
                {"name": "Microphone (Realtek(R) Audio)", "hostapi": 1, "max_input_channels": 2},
                {"name": "Microphone (Realtek(R) Audio)", "hostapi": 2, "max_input_channels": 2}]

    @staticmethod
    def query_hostapis():
        return [{"name": "MME", "default_input_device": 0}, {"name": "Windows DirectSound", "default_input_device": 2},
                {"name": "Windows WASAPI", "default_input_device": 4}]

    @staticmethod
    def WasapiSettings(auto_convert=False):
        return ("wasapi", auto_convert)


espace["sd"] = FauxSd
espace["_micro_choisi"] = lambda: None
r = espace["_micros_de_secours"]()
voies = [(i, v) for i, _reg, v in r]
verifier("DirectSound d'abord, le même micro puis celui par défaut", voies[:2] == [(3, "DirectSound"), (2, "DirectSound")], voies)
verifier("puis WASAPI, avec conversion du son par Windows", (4, "WASAPI") in voies and r[-1][1] == ("wasapi", True), r)
verifier("ouverture du micro : les voies de secours sont essayées", "_micros_de_secours()" in source and "extra_settings=reglage" in source)

# 3. Obsidian rattrapé
import jarvis_obsidian_auto as A
D = tempfile.mkdtemp(prefix="obs_rattrape_")
bureau = os.path.join(D, "Bureau"); os.makedirs(bureau)
memoire = {"essais": 1, "dernier": time.time() - 30, "etat": "echec", "resultat": "code 0"}
A._lire = lambda: dict(memoire)
A._noter = lambda **k: memoire.update(k)
A._dire = lambda t: None
ancien = os.path.join(bureau, "Obsidian ancien.lnk"); open(ancien, "w").close()
os.utime(ancien, (time.time() - 86400, time.time() - 86400))
neuf = os.path.join(bureau, "Obsidian.lnk"); open(neuf, "w").close()
verifier("pas installé : rien n'est rattrapé", A.rattraper_installation(verifier=lambda: False, bureaux=[bureau]) is False
         and memoire["etat"] == "echec")
verifier("installé après coup : rattrapé", A.rattraper_installation(verifier=lambda: True, bureaux=[bureau]) is True
         and memoire["etat"] == "installe", memoire)
verifier("le raccourci posé par l'installation est retiré", not os.path.exists(neuf))
verifier("un raccourci plus ancien est gardé", os.path.exists(ancien))
verifier("déjà noté installé : rien à refaire", A.rattraper_installation(verifier=lambda: True, bureaux=[bureau]) is False)

# installer() : winget répond « réussi » mais Obsidian.exe n'arrive qu'après 20 s
memoire.update(etat="", essais=0)
A._bureaux = lambda: [bureau]
vu = {"n": 0}


def plus_tard():
    vu["n"] += 1
    return vu["n"] > 20


class R:
    returncode = 0


verifier("installation lente (code 0) : Jarvis attend Obsidian", A.installer(lancer=lambda c: R(), verifier=plus_tard,
                                                                            pause=lambda s: None) is True)


class R1:
    returncode = 1


vu["n"] = 0
verifier("installation ratée (code 1) : il n'attend pas 3 minutes",
         A.installer(lancer=lambda c: R1(), verifier=lambda: (vu.__setitem__("n", vu["n"] + 1) or False),
                     pause=lambda s: None) is False and vu["n"] <= 10, vu)

# 4. Réglages : « Désinstallation » visible même en mode Essentiel
ui = (open(os.path.join(RACINE, "jarvis_reglages_ui.py"), encoding="utf-8").read()   # 15/12 : et les pages sorties
      + open(os.path.join(RACINE, "jarvis_reglages_pages.py"), encoding="utf-8").read())
m = re.search(r"AVANCEES = \{([^}]*)\}", ui)
verifier("mode Essentiel : la désinstallation n'est pas cachée", m and "Désinstallation" not in m.group(1)
         and 'section("Désinstallation")' in ui, m.group(1) if m else None)

# 5. Désinstallation : Obsidian part avec Jarvis (les notes restent)
import json, subprocess
import jarvis_desinstaller as DS
f = os.path.join(D, "obsidian_auto.json")
for contenu, attendu in (({"etat": "installe", "essais": 0}, True), ({"etat": "echec", "essais": 1}, True), ({}, False)):
    json.dump(contenu, open(f, "w", encoding="utf-8"))
    verifier(f"Obsidian installé par Jarvis ? {contenu} -> {attendu}", DS.obsidian_par_jarvis(f) is attendu)
verifier("pas de suivi : origine inconnue", DS.obsidian_par_jarvis(os.path.join(D, "absent.json")) is False)
commande = DS.preparer(retirer=["obsidian"], dossier=os.path.join(D, "faux-jarvis"), liens=[], autres=[], cle="HKCU:\\Software\\Rien-Essai")
plan = json.load(open(commande[-1], encoding="utf-8"))
verifier("le plan retire Obsidian quand la case est cochée", plan.get("obsidian") is True, plan)
plan2 = json.load(open(DS.preparer(retirer=[], dossier=os.path.join(D, "faux-jarvis"), liens=[], autres=[],
                                   cle="HKCU:\\Software\\Rien-Essai")[-1], encoding="utf-8"))
verifier("case décochée : Obsidian reste", plan2.get("obsidian") is False)
verifier("le programme de désinstallation a une étape Obsidian, sans toucher aux notes",
         "if ($p.obsidian)" in DS.SCRIPT and "Notes de Jarvis" not in DS.SCRIPT.split("if ($p.obsidian)")[1].split("# 6.")[0])
ps = os.path.join(D, "verif.ps1")
open(ps, "w", encoding="utf-8-sig").write(DS.SCRIPT)
r = subprocess.run(["powershell", "-NoProfile", "-Command",
                    f"$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{ps}',[ref]$null,[ref]$e);$e.Count"],
                   capture_output=True, text=True, creationflags=0x08000000)
verifier("le programme de désinstallation est du PowerShell valide", r.stdout.strip() == "0", r.stdout + r.stderr)
try:
    cles = [c for c, _l, _p in DS.composants()]
    verifier("Obsidian proposé dans la liste quand il est installé",
             ("obsidian" in cles) == (os.path.exists(DS.OBSIDIAN_EXE) or DS._programme_installe(
                 [(__import__("winreg").HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0)], r"^Obsidian\b")), cles)
except Exception as e:
    verifier("liste des composants lisible", False, e)

# 6. L'installateur installe Obsidian avant le premier lancement de Jarvis
# (15/12/2026) l'installateur n'est pas copié dans un Jarvis installé : cette partie ne se vérifie que dans le dépôt
if os.path.isfile(os.path.join(RACINE, "installateur", "Installer-Jarvis.bat")):
    bat = open(os.path.join(RACINE, "installateur", "Installer-Jarvis.bat"), encoding="utf-8-sig").read()
    FICHIER_CORPS = os.path.join(RACINE, "installateur", "corps.ps1")
    if os.path.exists(FICHIER_CORPS):           # sur le PC du créateur (corps.ps1 n'est pas publié : sur GitHub, on lit le .bat)
        corps = open(FICHIER_CORPS, encoding="utf-8-sig").read()
        verifier("Installer-Jarvis.bat contient exactement corps.ps1", bat[bat.index("#==JARVIS-POWERSHELL==#"):] == corps)
    else:
        import tempfile
        corps = bat[bat.index("#==JARVIS-POWERSHELL==#"):]
        FICHIER_CORPS = os.path.join(tempfile.mkdtemp(), "corps.ps1")
        open(FICHIER_CORPS, "w", encoding="utf-8-sig").write(corps)
    i_obs, i_lance = corps.find("    Installer-Obsidian $dossier"), corps.find("Start-Process -FilePath (Join-Path $dossier 'Jarvis.lnk')")
    verifier("Obsidian est installé avant le lancement de Jarvis", 0 < i_obs < i_lance, (i_obs, i_lance))
    fonction = corps[corps.find("function Installer-Obsidian"):corps.find("function Claude-Connecte")]
    verifier("installation notée pour la désinstallation (ObsidianInstalle)", "Noter 'ObsidianInstalle'" in fonction)
    verifier("le raccourci Obsidian du Bureau est retiré par l'installateur", "Remove-Item -LiteralPath $lien" in corps[corps.find("function Retirer-Raccourci-Obsidian"):corps.find("function Installer-Obsidian")] and "Retirer-Raccourci-Obsidian" in fonction)
    verifier("Jarvis sait que l'installateur l'a installé (obsidian_auto.json)", "obsidian_auto.json" in fonction and '"etat": "installe"' in fonction)
    verifier("désinstallation : la note ObsidianInstalle est lue", '("obsidian", "ObsidianInstalle")' in open(
        os.path.join(RACINE, "jarvis_desinstaller.py"), encoding="utf-8").read())
    r = subprocess.run(["powershell", "-NoProfile", "-Command",
                        "$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('"
                        + FICHIER_CORPS + "',[ref]$null,[ref]$e);$e.Count"],
                       capture_output=True, text=True, creationflags=0x08000000)
    verifier("l'installateur est du PowerShell valide", r.stdout.strip() == "0", r.stdout + r.stderr)
else:
    print("info : pas d'installateur dans ce dossier (Jarvis installé) : partie 6 non applicable")
# au démarrage : Obsidian déjà là -> coffre préparé après 20 s, pas 3 minutes
import threading
lances = []
A2 = __import__("importlib").reload(A)
A2.O.obsidian_installe = lambda: True
A2.threading = type("T", (), {"Thread": lambda *a, **k: type("X", (), {"start": lambda s: lances.append(k.get("args"))})()})
A2.demarrer()
verifier("Obsidian déjà installé : le coffre est créé dès le démarrage", lances == [(A2.ATTENTE_COFFRE,)] and A2.ATTENTE_COFFRE <= 30, lances)

# 7. Obsidian jamais encore ouvert : pas de lien « obsidian:// » dans Windows, mais il est bien installé
import types
import jarvis_obsidian as OB
OB = __import__("importlib").reload(OB)          # l'étape 6 avait remplacé obsidian_installe par un faux
faux_reg = types.ModuleType("winreg")
faux_reg.HKEY_CLASSES_ROOT = faux_reg.HKEY_CURRENT_USER = faux_reg.HKEY_LOCAL_MACHINE = 0


def _refuse(*a, **k):
    raise OSError("absent")


faux_reg.OpenKey = _refuse
faux_reg.CloseKey = lambda k: None
vrai_reg = sys.modules.get("winreg")
anciens = {k: os.environ.get(k) for k in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)")}
L = os.path.join(D, "LocalAppData")
try:
    sys.modules["winreg"] = faux_reg
    os.environ.update({"LOCALAPPDATA": L, "ProgramFiles": os.path.join(D, "pf"), "ProgramFiles(x86)": os.path.join(D, "pf86")})
    verifier("rien d'installé : Obsidian absent", OB.obsidian_installe() is False)
    os.makedirs(os.path.join(L, "Programs", "Obsidian"))
    open(os.path.join(L, "Programs", "Obsidian", "Obsidian.exe"), "w").close()
    verifier("juste installé, jamais ouvert : Obsidian vu quand même", OB.obsidian_installe() is True)
finally:
    if vrai_reg is not None:
        sys.modules["winreg"] = vrai_reg
    for k, v in anciens.items():
        if v is not None:
            os.environ[k] = v

print(f"\n{len(BONS)} OK, {len(RATES)} raté(s)")
sys.exit(1 if RATES else 0)
