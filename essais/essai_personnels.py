# -*- coding: utf-8 -*-
"""Essai de LA liste des fichiers personnels (jarvis_personnels, 02/12/2026) et de l'installateur qui en dépend.
Ne touche aucun fichier : tout est lu (sources, installateur, .gitignore), et la reprise de l'installateur est jouée
sur des dossiers provisoires."""
import ast, glob, os, re, subprocess, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
import jarvis_personnels as P

BONS, RATES = [], []


def verifier(nom, ok, detail=""):
    (BONS if ok else RATES).append(nom)
    print(("OK   " if ok else "NON  ") + nom + ("" if ok or not detail else f"  [{detail}]"))


lire = lambda *c: open(os.path.join(RACINE, *c), encoding="utf-8").read()
F, D = set(P.FICHIERS), set(P.DOSSIERS)
verifier("aucun doublon dans la liste", len(F) == len(P.FICHIERS) and len(D) == len(P.DOSSIERS))
verifier("passagers et secrets hors de la liste", not (F & (set(P.PASSAGERS) | set(P.SECRETS))))
verifier("sauvegarde comprise dans la liste", set(P.SAUVEGARDE) <= F and set(P.DOSSIERS_SAUVEGARDE) <= D)
verifier("sauvegarde sans clé ni appareil du PC",
         not (set(P.SAUVEGARDE) & {"tablette.json", "cameras.json", "rapports.json", "assistants.json", "cle_api.txt"}))

# 2.17 (objectif 22) : lancé depuis un dossier INSTALLÉ par le contrôle « comme un utilisateur », l'installateur n'est pas
# là : il n'est jamais copié dans une installation (téléchargé au moment d'une mise à jour). Seul ce contrôle le dit, par
# JARVIS_CONTROLE_DOSSIER_INSTALLE=1, et seulement APRÈS avoir fait passer cet essai en entier (parties 1, 3 et 5) sur la
# copie exacte de la publication. Les parties 1 et 5 (et 3 sans .gitignore) sont alors DITES sautées. Sans cet indicateur,
# un installateur absent arrête l'essai, comme avant : aucun fichier trouvé sur place ne suffit à sauter quoi que ce soit.
INSTALLE = (os.environ.get("JARVIS_CONTROLE_DOSSIER_INSTALLE") == "1"
            and not os.path.isfile(os.path.join(RACINE, "installateur", "Installer-Jarvis.bat")))
if INSTALLE:
    print("SAUTÉ dans un dossier installé : installateur (parties 1 et 5)" + ("" if os.path.isfile(os.path.join(RACINE, ".gitignore"))
          else " et .gitignore (partie 3)") + ", absents d'une installation ; vérifiés sur la publication")
if not INSTALLE:
    # 1. l'installateur a EXACTEMENT la même liste, et le .bat contient bien corps.ps1
    marque = b"#==JARVIS-POWERSHELL==#"
    bat = open(os.path.join(RACINE, "installateur", "Installer-Jarvis.bat"), "rb").read()
    CORPS = os.path.join(RACINE, "installateur", "corps.ps1")
    if not os.path.exists(CORPS):  # copie publiée (GitHub) : corps.ps1 n'est pas publié, on le reprend dans le .bat
        CORPS = os.path.join(tempfile.mkdtemp(prefix="essai-corps-"), "corps.ps1")
        open(CORPS, "wb").write(b"\xef\xbb\xbf" + bat[bat.index(marque):])
    corps = open(CORPS, encoding="utf-8-sig").read()
    ligne = re.search(r"^\$PERSONNELS = ([^\r\n#]+)", corps, re.M)
    PS = set(re.findall(r"'([^']+)'", ligne.group(1))) if ligne else set()
    attendu = F | D | set(P.RACCOURCIS)
    verifier("installateur ($PERSONNELS) = liste unique", PS == attendu,
             f"manque {sorted(attendu - PS)[:5]}, en trop {sorted(PS - attendu)[:5]}")
    c = open(CORPS, "rb").read()
    verifier("Installer-Jarvis.bat = amorce + corps.ps1", marque in bat and bat[bat.index(marque):] == c[c.index(marque):])

# 2. désinstalleur et sauvegarde prennent la liste unique (pas une copie qui vieillirait)
for fichier, noms in (("jarvis_desinstaller.py", ("FICHIERS_PERSONNELS", "DOSSIERS_PERSONNELS")),
                      ("jarvis_reglages_ui.py", ("FICHIERS_SAUVEGARDE", "DOSSIERS_SAUVEGARDE"))):
    arbre = ast.parse(lire(fichier))
    for nom in noms:
        val = [n.value for n in arbre.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == nom]
        verifier(f"{fichier} : {nom} vient de jarvis_personnels",
                 len(val) == 1 and isinstance(val[0], ast.Attribute) and getattr(val[0].value, "id", "") == "jarvis_personnels")

if not (INSTALLE and not os.path.isfile(os.path.join(RACINE, ".gitignore"))):
    # 3. jamais publiés : chaque fichier personnel, passager ou secret est dans .gitignore
    # dans un dépôt git provisoire qui n'a que le .gitignore de Jarvis (sur GitHub, Jarvis est copié SANS son dossier .git)
    DEPOT_GI = tempfile.mkdtemp(prefix="essai-gitignore-")
    subprocess.run(["git", "init", "-q", DEPOT_GI], capture_output=True)
    open(os.path.join(DEPOT_GI, ".gitignore"), "wb").write(open(os.path.join(RACINE, ".gitignore"), "rb").read())
    # (les dossiers avec « / » : ils n'existent pas dans ce dépôt provisoire, et « profils/ » ne vise que des dossiers)
    r = subprocess.run(["git", "-C", DEPOT_GI, "check-ignore", "--no-index"] + sorted(F | set(P.PASSAGERS) | set(P.SECRETS))
                       + sorted(d + "/" for d in D), capture_output=True, text=True)
    ignores = {x.rstrip("/") for x in r.stdout.split()}
    manque = sorted((F | D | set(P.PASSAGERS) | set(P.SECRETS)) - ignores)
    verifier("tous dans .gitignore (jamais publiés)", not manque, ", ".join(manque[:6]))

# 4. tout fichier de données à la racine de Jarvis a choisi son camp (personnel, passager ou secret)
AILLEURS = {  # cités dans le code mais pas à la racine : sous-dossiers, Internet, dossier provisoire, coffre Obsidian
    "CDP_CARTE_EXTERNE.json", "Jarvis-aide-Windows.txt", "Jarvis-tablette.json", "LISEZ-MOI.txt", "annonces.json",
    "app.json", "appearance.json", "core-plugins.json", "daily-notes.json", "etoiles.json", "index.txt",
    "jarvis-essai-erreurs.txt", "jarvis-essai-modules-erreurs.txt", "jarvis-essai-modules.txt", "jarvis-essai.txt",
    "journal.jsonl", "manifeste.json", "minuteurs.json", "plan.json", "tablettes_vues.json", "teles.json",
    "version.json", "vigilance-hexagone-tree.json", "voix.json", "voix_auto.json",
    "RiotClientInstalls.json",   # 2.17 : fichier du client Riot (ProgramData\Riot Games), seulement lu, jamais écrit
    "apprentissage_du_profil.json",
    "_empreintes.txt"}   # 2.22 : fin du nom d'une liste provisoire de la mise à jour, effacée aussitôt (jarvis_appliquer_maj.installer_modules) ;   # 2.17 : écrit dans profils\<profil supprimé>\ (dossier personnel « profils »), jamais à la racine
# fichiers du programme lui-même (publiés, jamais des données) que la mise à jour sans installateur lit (07/12/2026)
PROGRAMME = {"requirements.txt", "requirements-ps5.txt",
             "tokenizer.json", "vocabulary.txt",   # 2.22 : fichiers du modèle Whisper (dossier whisper/, jamais publié, téléchargés une fois)
           "vocab.txt"}   # 07/12/2026 : un fichier du modèle Parakeet (dossier parakeet/, jamais publié, téléchargé une fois)
connus = F | set(P.PASSAGERS) | set(P.SECRETS) | AILLEURS | PROGRAMME
motif = re.compile(r"[\"']([A-Za-z0-9_\-]+\.(?:json|jsonl|db|txt|date))[\"']")
inconnus = {}
for f in sorted(glob.glob(os.path.join(RACINE, "jarvis_*.py"))):
    for m in set(motif.findall(open(f, encoding="utf-8").read())) - connus:
        inconnus.setdefault(m, os.path.basename(f))
verifier("chaque fichier de données est classé (personnel / passager / secret)", not inconnus,
         "à classer dans jarvis_personnels : " + ", ".join(f"{k} ({v})" for k, v in sorted(inconnus.items())[:6]))

if not INSTALLE:
    # 5. la reprise de l'installateur (Reprendre-Fichiers) sur des dossiers provisoires : tout est repris, rien d'autre
    gardes, nouveau = tempfile.mkdtemp(prefix="essai-gardes-"), tempfile.mkdtemp(prefix="essai-nouveau-")
    for n in F:
        open(os.path.join(gardes, n), "w").write("x")
    for d in D:
        os.makedirs(os.path.join(gardes, d, "sous"))
        open(os.path.join(gardes, d, "sous", "a.txt"), "w").write("x")
    for intrus in ("jarvis_claude.py", "Jarvis.lnk", "cle_api.txt", "inconnu.json"):
        open(os.path.join(gardes, intrus), "w").write("x")
    script = os.path.join(tempfile.mkdtemp(prefix="essai-ps-"), "reprise.ps1")
    open(script, "w", encoding="utf-8-sig").write(r"""
    $ErrorActionPreference = 'Stop'
    $texte = [IO.File]::ReadAllText('%s', [Text.Encoding]::UTF8)
    $j = $null; $f = $null
    $arbre = [Management.Automation.Language.Parser]::ParseInput($texte, [ref]$j, [ref]$f)
    function Bon($t) {} ; function Attention($t) { Write-Output "ATTENTION $t" } ; function Journal($t) { Write-Output "JOURNAL $t" }
    foreach ($fn in $arbre.FindAll({ param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
        if ($fn.Name -eq 'Reprendre-Fichiers') { Invoke-Expression $fn.Extent.Text } }
    Invoke-Expression (($texte -split "`n" | Where-Object { $_ -match '^\$PERSONNELS\s*=' } | Select-Object -First 1))
    $TEMP = '%s'
    Reprendre-Fichiers '%s' '%s'
    """ % (CORPS, tempfile.mkdtemp(prefix="essai-temp-"), gardes, nouveau))
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    repris = set(os.listdir(nouveau))
    verifier("reprise : sans erreur", r.returncode == 0 and "ATTENTION" not in r.stdout, (r.stdout + r.stderr)[-200:])
    verifier("reprise : tous les fichiers et dossiers personnels repris", repris == F | D, f"manque {sorted((F | D) - repris)[:5]}")
    verifier("reprise : les dossiers gardent leur contenu",
             all(os.path.isfile(os.path.join(nouveau, d, "sous", "a.txt")) for d in D))
    verifier("reprise : ni programme, ni raccourci, ni secret, ni inconnu",
             not repris & {"jarvis_claude.py", "Jarvis.lnk", "cle_api.txt", "inconnu.json"})

print(f"\n{len(BONS)} / {len(BONS) + len(RATES)} essais réussis.")
sys.exit(1 if RATES else 0)
