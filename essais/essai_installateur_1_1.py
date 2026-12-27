# -*- coding: utf-8 -*-
"""Installateur 1.1 : exécute les contrôles PowerShell intégrés (syntaxe, reprise des fichiers personnels gardés), puis vérifie
que le bouton « Désinstaller Jarvis » des réglages ouvre bien la fenêtre. Rien n'est installé ni désinstallé."""
import os
import subprocess
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(ICI))
sys.stdout.reconfigure(encoding="utf-8")
erreurs = 0


def verifie(nom, ok):
    global erreurs
    print(("OK   " if ok else "ERREUR ") + nom)
    erreurs += not ok


# Le contrôle voyage avec la suite publique. Un « & fichier absent ; exit $LASTEXITCODE »
# retournait 0 sans exécuter les essais, puisque PowerShell n'avait lancé aucun programme.
from pathlib import Path
import tempfile
import hashlib

installateur = Path(ICI).parent / "installateur"
bat = (installateur / "Installer-Jarvis.bat").read_text(encoding="utf-8-sig")
corps = bat[bat.index("#==JARVIS-POWERSHELL==#"):]
# L'empreinte de référence est celle du corps PowerShell revu et incorporé au lanceur.
# La copie source locale doit également correspondre quand elle est présente.
verifie("script de l'installateur complet", hashlib.sha256(corps.encode("utf-8")).hexdigest() == "094dff3cd67a11c387f0ec96febe4a679b1ceb59cf2e651c2185665a7e450531")
script = r"""$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$erreurs = 0
function Verifie($nom, $ok) { if ($ok) { Write-Host "OK   $nom" } else { Write-Host "ERREUR $nom"; $script:erreurs++ } }

$bat = Join-Path $env:JARVIS_TEST_SOURCE 'Installer-Jarvis.bat'
$t = [IO.File]::ReadAllText($bat, [Text.Encoding]::UTF8)
$i = $t.IndexOf('#==JARVIS-POWERSHELL==' + '#')
$corps = $t.Substring($i)
$fautes = $null; $jetons = $null
$arbre = [Management.Automation.Language.Parser]::ParseInput($corps, [ref]$jetons, [ref]$fautes)
Verifie "syntaxe PowerShell de l'installateur ($($fautes.Count) faute(s))" ($fautes.Count -eq 0)
foreach ($f in $fautes) { Write-Host "       ligne $($f.Extent.StartLineNumber) : $($f.Message)" }
$copie = Join-Path $env:JARVIS_TEST_SOURCE 'corps.ps1'
if (Test-Path -LiteralPath $copie) {
    Verifie "corps.ps1 correspond à l'installateur" ([IO.File]::ReadAllText($copie, [Text.Encoding]::UTF8).Trim() -ceq $corps.Trim())
}
Verifie "la fenêtre se ferme seule après le lancement de la désinstallation (code 99)" ($t.Substring(0, $i) -match 'if "%CODE%"=="99" exit /b 0')

# On ne charge que les définitions utiles (aucune action de l'installateur n'est exécutée)
$fonctions = $arbre.FindAll({ param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] }, $false)
foreach ($nom in 'Journal', 'Dire', 'Bon', 'Attention', 'Fichiers-Gardes', 'Reprendre-Fichiers', 'Decompresser-Zip') {
    Invoke-Expression (($fonctions | Where-Object { $_.Name -eq $nom }).Extent.Text)
}
$ligne = ($corps -split "`n" | Where-Object { $_ -match '^\$PERSONNELS\s*=' } | Select-Object -First 1)
Invoke-Expression $ligne
$base = Join-Path $env:TEMP ("jarvis-essai-inst-" + [Guid]::NewGuid().ToString('N').Substring(0, 8))
$JOURNAL = Join-Path $base 'journal.log'
$TEMP = Join-Path $base 'temp'
$gardes = Join-Path $base 'Jarvis - fichiers personnels'
$cible = Join-Path $base 'Jarvis'
New-Item -ItemType Directory -Path $TEMP, $gardes, $cible, (Join-Path $gardes 'profils\lea') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $gardes 'config.json') -Value '{"prenom": "Alex"}'
Set-Content -LiteralPath (Join-Path $gardes 'memoire.json') -Value '{}'
Set-Content -LiteralPath (Join-Path $gardes 'profils\lea\voix.json') -Value '{}'
Set-Content -LiteralPath (Join-Path $gardes 'jarvis_piege.py') -Value 'print(1)'
Set-Content -LiteralPath (Join-Path $gardes 'Jarvis-demarrage-desactive.lnk') -Value 'x'

$env:JARVIS_GARDES = $gardes
Verifie "le dossier de fichiers gardés est retrouvé" ((Fichiers-Gardes) -eq $gardes)
$env:JARVIS_GARDES = Join-Path $base 'absent'
Verifie "rien à reprendre quand il n'y a pas de dossier" ($null -eq (Fichiers-Gardes))
Reprendre-Fichiers $gardes $cible | Out-Null
Verifie "réglages, mémoire et profils repris" ((Test-Path (Join-Path $cible 'config.json')) -and (Test-Path (Join-Path $cible 'memoire.json')) -and (Test-Path (Join-Path $cible 'profils\lea\voix.json')))
Verifie "aucun programme ni raccourci repris" (-not (Test-Path (Join-Path $cible 'jarvis_piege.py')) -and -not (Test-Path (Join-Path $cible 'Jarvis-demarrage-desactive.lnk')))

# Copie compressée
$zip = Join-Path $base 'Jarvis-sauvegarde-essai.zip'
Compress-Archive -Path (Join-Path $gardes 'config.json'), (Join-Path $gardes 'profils') -DestinationPath $zip
$cible2 = Join-Path $base 'Jarvis2'
New-Item -ItemType Directory -Path $cible2 -Force | Out-Null
$env:JARVIS_GARDES = $zip
Verifie "la copie compressée est retrouvée" ((Fichiers-Gardes) -eq $zip)
Reprendre-Fichiers $zip $cible2 | Out-Null
Verifie "copie compressée reprise" ((Test-Path (Join-Path $cible2 'config.json')) -and (Test-Path (Join-Path $cible2 'profils\lea\voix.json')))
$env:JARVIS_GARDES = $null
Write-Host "FIN_VERIFICATION_INSTALLATEUR"
Write-Host "erreurs : $erreurs"
exit $(if ($erreurs) { 1 } else { 0 })
"""
with tempfile.TemporaryDirectory(prefix="controle_inst_") as rep:
    f = Path(rep) / "verifier.ps1"
    f.write_text(script, encoding="utf-8-sig")
    env = dict(os.environ, TEMP=rep, TMP=rep, JARVIS_TEST_SOURCE=str(installateur))
    r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(f)],
                       env=env, cwd=rep, capture_output=True, timeout=300, creationflags=0x08000000)
sortie = r.stdout.decode("utf-8", "replace")
print(sortie.replace("erreurs :", "sous-total :"))
if r.returncode or "FIN_VERIFICATION_INSTALLATEUR" not in sortie:
    print(r.stderr.decode("utf-8", "replace")[-600:])
verifie("essai PowerShell de l'installateur", r.returncode == 0 and "FIN_VERIFICATION_INSTALLATEUR" in sortie
        and sortie.count("OK   ") >= 8 and "erreurs : 0" in sortie and "ERREUR " not in sortie)

# Le bouton des réglages : la fenêtre des réglages est construite pour de vrai, mais tout ce qui agit est neutralisé
import tkinter as tk
import jarvis_desinstaller as d
import jarvis_reglages_ui as ui

d.lancer = lambda *a, **k: None
d.preparer = lambda *a, **k: []
d.garder = lambda *a, **k: ("", 0)
d.sauvegarde = lambda *a, **k: ""
vu = {}


def tous(w):
    for e in w.winfo_children():
        yield e
        yield from tous(e)


def clic(racine, texte):
    for e in tous(racine):
        if isinstance(e, tk.Label) and str(e.cget("text")).strip() == texte:
            e.event_generate("<Button-1>")
            racine.update()
            return True
    return False


def faux_mainloop(racine, *a):
    try:
        racine.update()
        vu["onglet"] = clic(racine, "Aide") and any(e.invoke() or True for e in list(tous(racine)) if isinstance(e, tk.Button)
                                                     and str(e.cget("text")) == "À propos")      # 2.24 : dans la rubrique Aide
        vu["bouton"] = clic(racine, "Désinstaller Jarvis…")
        fenetres = [w for w in racine.winfo_children() if isinstance(w, tk.Toplevel)]
        vu["fenetre"] = bool(fenetres) and "Désinstaller" in fenetres[-1].title()
        if fenetres:
            vu["annuler"] = clic(fenetres[-1], "Annuler")
            racine.update()
            vu["fermee"] = not [w for w in racine.winfo_children() if isinstance(w, tk.Toplevel)]
    finally:
        racine.destroy()


tk.Tk.mainloop = faux_mainloop
try:
    ui._construire()
except Exception as erreur:
    print("      réglages :", erreur)
verifie("onglet « À propos » trouvé", vu.get("onglet"))
verifie("bouton « Désinstaller Jarvis… » trouvé", vu.get("bouton"))
verifie("la fenêtre de désinstallation s'ouvre", vu.get("fenetre"))
verifie("« Annuler » la referme sans rien faire", vu.get("annuler") and vu.get("fermee"))
verifie("le vrai Jarvis est intact", os.path.isfile(os.path.join(os.path.dirname(ICI), "jarvis_gardien.py")))
print("erreurs :", erreurs)
sys.exit(1 if erreurs else 0)
