@echo off
rem Installateur de Jarvis, assistant IA de TonyNio : double-clique sur ce fichier.
rem https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio
setlocal
title Installer Jarvis
chcp 65001 >nul
echo.
echo   Préparation de l'installateur de Jarvis (quelques secondes)...
set "JARVIS_FICHIER=%~f0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText($env:JARVIS_FICHIER,[Text.Encoding]::UTF8); $i=$t.IndexOf('#==JARVIS-POWERSHELL=='+'#'); Invoke-Expression $t.Substring($i)"
set "CODE=%ERRORLEVEL%"
if "%CODE%"=="99" exit /b 0
if not defined JARVIS_AUTO pause
exit /b %CODE%
#==JARVIS-POWERSHELL==#
# ---------------------------------------------------------------------------------------------
#  Installateur de Jarvis, assistant IA de TonyNio
#  Installe, met à jour ou désinstalle Jarvis. Presque tout se fait dans ton dossier personnel ;
#  seuls les composants Microsoft Visual C++ (s'ils manquent) et l'accès des tablettes au pare-feu
#  demandent l'autorisation de Windows.
#  Rien n'est installé avant ton accord.
#  https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio
# ---------------------------------------------------------------------------------------------

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$env:PYTHONIOENCODING = 'utf-8'
# Un clic dans la fenêtre ne doit pas mettre l'installation en pause (« mode d'édition rapide » de la console)
try {
    Add-Type -Name Console -Namespace JarvisInstallateur -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern IntPtr GetStdHandle(int n);
[DllImport("kernel32.dll")] public static extern bool GetConsoleMode(IntPtr h, out uint m);
[DllImport("kernel32.dll")] public static extern bool SetConsoleMode(IntPtr h, uint m);
'@
    $entree = [JarvisInstallateur.Console]::GetStdHandle(-10); $mode = [uint32]0
    if ([JarvisInstallateur.Console]::GetConsoleMode($entree, [ref]$mode)) {
        [void][JarvisInstallateur.Console]::SetConsoleMode($entree, (($mode -band (-bnot [uint32]0x40)) -bor [uint32]0x80))
    }
} catch {}
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$VERSION_INSTALLATEUR = '1.2'
$DEPOT      = 'TonyNio-IA/Jarvis-assistant-IA-de-TonyNio'
# Clés publiques de TonyNio (principale, secours) : le code téléchargé n'est installé que si son manifeste est signé par l'une d'elles
$CLES_SIGNATURE = @(
    '<RSAKeyValue><Modulus>ybCA8Kk7xHDqWkgiqox/5pdReNlmviBQFcC2l2sBOXRmMqWs6nV58pDSZiu5DoUoRLqiR8GwPuwzvPeyJp1oIKaNp2EMCnfDeSLr2Wenl112c98IuewF71BDR8lNNVCQb4GmSaC7YbTzf+by0cZI8hh9oClVG/x0fzUvTXfmq8R2nEyE+7EJEgnmpXnCiaJfDM8WXbiI+H3N0hdh1I5JdV2QqKzLhG2DcZpa4C+VHSIjnEDV2TgMictz5xKZiFHFBSQxl880q6+cUzRRdSmqBsXWvxfq7Ww+psLcJ+CGj4dz5EfNUBemqzZM5wvTFhyNRoACfGdmhN6txIuA7j8eSgd1fQxvnpc8t+yP66rfABiqv9ffD0Gv3jYNeSYarhuxeg5LAYY/hR+bKrqLO6Vn3a9D90pKjK7WmYYcqG288Ws5x7cMEsbAr6AlwIiyMIPdI6l8OifYqSUFp782RMuP/ZW2kAByXKWsxnY0Al4Y4cX/TrceHaOgQSyZ7qOZD/7P</Modulus><Exponent>AQAB</Exponent></RSAKeyValue>',
    '<RSAKeyValue><Modulus>1EYKlOz7NQHGX/kBSaqUrpuDl7I8id7y91Su5COWL5bN/6qce0D+TFSUg/eom5lBJVlgI2UhdakjQv7BY31MIIqtExqHkixquJgq3fvcaAHfbJ4YSNLDbW1/FXiBwwdH58cxrSTkeEdKo4HDfUJbxvz8vR4ZxUHFMCsdSZF1qqGr20xqf55eHr6cWIxpfwwYKsm/9pNCb1Tzf2MzQLU/3Ek49BDY1usyHbP1UuaFtMqtbLm5UUXtOn7RWV+oomO7T8/0Hocpb5ck4w2bzgWtSHhNJFI/Eg3BJ9KsaRIn3wJNJOfgUxfN4oIjCQ4xHJJFlmUhLkEq0+uT4kV0lAz/Whpw0md1c5N1XwZqjyPz1QX5ycx/PqijKYmHFRjrRNhS955DEHd2fK/edCHsAkHwI3BxyoTiVng+G3BLfPxpY7p3EON9S/asvB2IuPRbrPLiIk0/qJ3SO+AjubXKVGQVnsx6noxjCV7GfyXvh8BW5lDatpbL+iAY1BkPsRhak2lH</Modulus><Exponent>AQAB</Exponent></RSAKeyValue>'
)
$PYTHON_VER = '3.14.10'
$PYTHON_URL = "https://www.python.org/ftp/python/$PYTHON_VER/python-$PYTHON_VER-amd64.exe"
$VC_URL     = 'https://aka.ms/vs/17/release/vc_redist.x64.exe'      # composants Microsoft Visual C++ (site de Microsoft)
$VOSK_NOM   = 'vosk-model-small-fr-0.22'
$VOSK_URL   = "https://alphacephei.com/vosk/models/$VOSK_NOM.zip"
$VOIX_NOM   = 'vosk-model-spk-0.4'            # empreintes de voix : reconnaître qui parle (profils du foyer)
$VOIX_URL   = "https://alphacephei.com/vosk/models/$VOIX_NOM.zip"
# Empreintes SHA-256 des deux fichiers officiels (relevées le 29/11/2026) : un fichier différent est refusé, jamais décompressé.
$SECOURS_URL = 'https://github.com/TonyNio-IA/Jarvis-fichiers-de-secours/releases/download/vosk-fr'     # copies de secours (2.22)
$VOSK_SHA256 = 'CABF6180E177EB9B3A9A9D43A437BD5E549F3A7D09525E5D69A3FED787BE12AD'
$VOIX_SHA256 = 'A74D8F51144484813E16AF689BB0F916B7A111E2347F467C4933C1166097B5A7'
$CLAUDE_EXE = Join-Path $env:USERPROFILE '.local\bin\claude.exe'
$URL_CONDITIONS = 'https://github.com/TonyNio-IA/Jarvis-assistant-IA-de-TonyNio/blob/main/CONDITIONS.md'
$CLE        = 'HKCU:\Software\Jarvis-TonyNio'
$AUTO       = [bool]$env:JARVIS_AUTO          # mode sans question (essais automatiques)
$JOURNAL    = Join-Path $env:TEMP 'Jarvis-installation.log'
$TEMP       = Join-Path $env:TEMP 'Jarvis-installation'
$PERSONNELS = 'config.json','ville.txt','position.txt','volumes.json','reglages_voix.json','apparence.json','accueil.json','preferences.json','enfant.json','profils.json','personnalite.json','nom_appel.json','mode_leger.json','obsidian.json','rapports.json','permissions.json','jeux_autorisation.json','bonjour_ouverture.json','applications.json','cameras.json','tablette.json','vigilance.json','modules_etat.json','veille.json','alertes.json','audio_choix.json','messagerie_choisie.txt','memoire.json','memoire_foyer.json','memoire.avant_foyer.json','memoire_index.db','notes.txt','liste.json','rappels.json','rappels_faits.json','calendrier.json','messages.json','recette.json','infos.json','routines.json','routines_prog.json','anniversaires.date','salutation.date','mails_ton.json','sites_perso.json','corrections.json','apprentissage.json','initiative.json','regles.json','assistants.json','assistants_journal.jsonl','historique_actions.db','mission.json','mission_rapport.txt','mise_a_jour.json','reprise.json','profils','tele','mot_appel','tablette','Jarvis-demarrage-desactive.lnk'   # = jarvis_personnels.py (outils\ligne_personnels_ps.py)
$UTF8       = New-Object Text.UTF8Encoding $false
$FERMER     = $false                          # vrai quand la fenêtre de l'installateur peut se fermer sans attendre

function Noter($nom) {
    # Retient, dans le registre, ce que cet installateur a installé lui-même (Python, Visual C++, Claude Code) :
    # la désinstallation ne retirera d'office que cela, jamais ce qui était déjà sur le PC avant Jarvis.
    try {
        if (-not (Test-Path -Path $CLE)) { New-Item -Path $CLE -Force | Out-Null }
        Set-ItemProperty -Path $CLE -Name $nom -Value '1'
    } catch { Journal "Note « $nom » impossible : $($_.Exception.Message)" }
}

function Journal($texte) {
    try { Add-Content -LiteralPath $JOURNAL -Value ("[{0}] {1}" -f (Get-Date -Format 'dd/MM HH:mm:ss'), $texte) -Encoding UTF8 } catch {}
}
function Dire($texte, $couleur = 'Gray', $important = $false) { Write-Host $texte -ForegroundColor $couleur; Journal $texte; if ($FEN) { Fenetre-Ligne $texte $important } }
function Titre($texte) { Write-Host ''; Write-Host ("  " + $texte) -ForegroundColor Cyan; Journal ("== " + $texte); if ($FEN) { Fenetre-Etape $texte } }
function Bon($texte) { Dire ("  [OK] " + $texte) 'Green' }
function Attention($texte) { Dire ("  [!]  " + $texte) 'Yellow' }
function Echec($texte) { throw $texte }
function Decompresser-Zip($zip, $destination) {
    # Décompression par .NET, sans Expand-Archive : le module Microsoft.PowerShell.Archive ne se charge pas
    # sur les Windows en français auxquels manque sa traduction (fr-FR\ArchiveResources.psd1) quand
    # $ErrorActionPreference vaut 'Stop' (vu le 07/12/2026 sur un Windows neuf). Écrase les fichiers existants,
    # comme Expand-Archive -Force, et refuse tout chemin qui sortirait du dossier de destination.
    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $racine = [IO.Path]::GetFullPath($destination).TrimEnd('\') + '\'
    [void][IO.Directory]::CreateDirectory($racine)
    $archive = [IO.Compression.ZipFile]::OpenRead($zip)
    try {
        foreach ($e in $archive.Entries) {
            $chemin = [IO.Path]::GetFullPath([IO.Path]::Combine($racine, $e.FullName))
            if (-not $chemin.StartsWith($racine, [StringComparison]::OrdinalIgnoreCase)) { throw "chemin refusé dans l'archive : $($e.FullName)" }
            if ($e.FullName.EndsWith('/') -or $e.FullName.EndsWith('\')) { [void][IO.Directory]::CreateDirectory($chemin); continue }
            [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($chemin))
            [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $chemin, $true)
        }
    } finally { $archive.Dispose() }
}

# ---------- La fenêtre de l'installateur (au lieu de la console noire) ----------
# Pour un nouvel utilisateur, une console noire où défilent des lignes fait peur. L'installateur montre donc une
# vraie fenêtre : les questions avec des cases, puis une barre de progression et des phrases simples. La console
# reste cachée derrière (elle revient si la fenêtre ne peut pas s'ouvrir, ou avec JARVIS_CONSOLE=1).
$FEN = $null                 # la fenêtre de progression, quand elle est ouverte
$REPONSES = @{}              # les réponses données dans la fenêtre, lues par Demander
$ETAPE = 0
$NB_ETAPES = 8
$FOND = $null; $ACCENT = $null; $GRIS = $null

function Fenetre-Possible($malgreAuto = $false) {
    if (($AUTO -and -not $malgreAuto) -or $env:JARVIS_CONSOLE) { return $false }
    try {
        Add-Type -AssemblyName System.Windows.Forms, System.Drawing
        if (-not $script:FOND) {
            [Windows.Forms.Application]::EnableVisualStyles()
            $script:FOND = [Drawing.Color]::FromArgb(19, 23, 50)
            $script:ACCENT = [Drawing.Color]::FromArgb(84, 231, 255)
            $script:GRIS = [Drawing.Color]::FromArgb(180, 191, 210)
        }
        return $true
    } catch { return $false }
}
function Console-Visible($oui) {
    try {
        if (-not ('JarvisInstallateur.Fenetre' -as [type])) {
            Add-Type -Name Fenetre -Namespace JarvisInstallateur -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
'@
        }
        [void][JarvisInstallateur.Fenetre]::ShowWindow([JarvisInstallateur.Fenetre]::GetConsoleWindow(), $(if ($oui) { 5 } else { 0 }))
    } catch {}
}
function Pomper { if ($FEN) { try { [Windows.Forms.Application]::DoEvents() } catch {} } }
function Patienter($p) { $null = $p.Handle; while (-not $p.WaitForExit(150)) { Pomper } }

function Patienter-Longtemps($p, $quoi) {
    # 2.23 (n° 390) : sur un PC chargé, la fenêtre avait l'air bloquée : un mot chaque minute, et la fenêtre reste vivante
    $null = $p.Handle
    $debut = Get-Date; $dit = 0
    while (-not $p.WaitForExit(150)) {
        Pomper
        $minutes = [int][Math]::Floor(((Get-Date) - $debut).TotalMinutes)
        if ($minutes -gt $dit) {
            $dit = $minutes
            if ($minutes -eq 3) { Dire "  C'est plus long que d'habitude sur ce PC. Laissez faire, tout va bien." }
            else { Dire "  $quoi toujours... ($minutes minute$(if ($minutes -gt 1) { 's' }))" }
        }
    }
}

function Nouvelle-Fenetre($titre, $largeur, $hauteur) {
    $f = New-Object Windows.Forms.Form
    $f.Text = $titre
    $f.StartPosition = 'CenterScreen'
    $f.FormBorderStyle = 'FixedDialog'
    $f.MaximizeBox = $false
    $f.MinimizeBox = $true
    $f.BackColor = $FOND
    $f.ForeColor = [Drawing.Color]::White
    $f.Font = New-Object Drawing.Font('Segoe UI', 10)
    $f.AutoScaleMode = 'Font'
    $f.ClientSize = New-Object Drawing.Size($largeur, $hauteur)
    $f.TopMost = $true
    try {
        if ($env:JARVIS_LANCEUR -and (Test-Path -LiteralPath $env:JARVIS_LANCEUR)) {
            $f.Icon = [Drawing.Icon]::ExtractAssociatedIcon($env:JARVIS_LANCEUR)
        }
    } catch {}
    return $f
}
# --- Habillage des fenêtres : bandeau avec le réacteur, cartes arrondies, boutons arrondis, barre d'avancement.
# Chaque dessin est fait dans un « try » : si Windows refuse un effet, la fenêtre reste lisible, seulement plus simple.
function Fenetre-Tampon($controle) {
    # dessin sans scintillement (propriété protégée de Windows Forms)
    try {
        [Windows.Forms.Control].GetProperty('DoubleBuffered', [Reflection.BindingFlags]'NonPublic,Instance').SetValue($controle, $true, $null)
    } catch {}
}
function Fenetre-Ajuster($f) {
    # petit écran (ou grande échelle d'affichage) : la fenêtre ne dépasse jamais de l'écran, elle défile
    try {
        $haut = [Windows.Forms.Screen]::PrimaryScreen.WorkingArea.Height
        if ($env:JARVIS_ESSAI_ECRAN) { $haut = [int]$env:JARVIS_ESSAI_ECRAN }       # essais : hauteur d'écran simulée
        if ($f.Height -gt $haut) {
            $f.AutoScroll = $true
            $f.ClientSize = New-Object Drawing.Size(($f.ClientSize.Width + 20), [Math]::Max(240, $haut - 60))
        }
    } catch {}
}
function Fenetre-Entete($f, $titre, $sousTitre, $hauteur = 88) {
    $p = New-Object Windows.Forms.Panel
    $p.Location = New-Object Drawing.Point(0, 0)
    $p.Size = New-Object Drawing.Size($f.ClientSize.Width, $hauteur)
    $p.BackColor = [Drawing.Color]::FromArgb(23, 38, 55)
    $p.Tag = @{ T = "$titre"; S = "$sousTitre" }
    $p.Anchor = 'Top,Left,Right'                  # petit écran : le bandeau suit la largeur de la fenêtre qui défile
    Fenetre-Tampon $p
    $p.Add_Paint({
        try {
            $g = $_.Graphics
            $g.SmoothingMode = 'AntiAlias'
            $g.TextRenderingHint = 'ClearTypeGridFit'
            $l = $this.Width; $h = $this.Height
            $zone = New-Object Drawing.Rectangle 0, 0, $l, $h
            $fondu = New-Object Drawing.Drawing2D.LinearGradientBrush($zone, [Drawing.Color]::FromArgb(25, 45, 66), [Drawing.Color]::FromArgb(20, 26, 59), [single]0)
            $g.FillRectangle($fondu, $zone); $fondu.Dispose()
            # le réacteur de Jarvis : un halo, un anneau, un cœur
            $cx = 52; $cy = [int]($h / 2)
            $halo = New-Object Drawing.Drawing2D.GraphicsPath
            $halo.AddEllipse(($cx - 34), ($cy - 34), 68, 68)
            $lueur = New-Object Drawing.Drawing2D.PathGradientBrush($halo)
            $lueur.CenterColor = [Drawing.Color]::FromArgb(150, 84, 231, 255)
            $lueur.SurroundColors = [Drawing.Color[]]@([Drawing.Color]::FromArgb(0, 84, 231, 255))
            $g.FillPath($lueur, $halo); $lueur.Dispose(); $halo.Dispose()
            $anneau = New-Object Drawing.Pen([Drawing.Color]::FromArgb(84, 231, 255), 3)
            $g.DrawEllipse($anneau, ($cx - 21), ($cy - 21), 42, 42)
            $anneau.Width = 2; $anneau.Color = [Drawing.Color]::FromArgb(190, 244, 255)
            $g.DrawEllipse($anneau, ($cx - 13), ($cy - 13), 26, 26)
            for ($a = 0; $a -lt 360; $a += 45) {
                $rad = $a * [Math]::PI / 180
                $g.DrawLine($anneau, [single]($cx + 15 * [Math]::Cos($rad)), [single]($cy + 15 * [Math]::Sin($rad)), [single]($cx + 19 * [Math]::Cos($rad)), [single]($cy + 19 * [Math]::Sin($rad)))
            }
            $anneau.Dispose()
            $coeur = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(235, 250, 255))
            $g.FillEllipse($coeur, ($cx - 7), ($cy - 7), 14, 14); $coeur.Dispose()
            # titre et sous-titre
            $d = $this.Tag
            $grand = New-Object Drawing.Font('Segoe UI', 16, [Drawing.FontStyle]::Bold)
            $petit = New-Object Drawing.Font('Segoe UI', 9.5)
            $blanc = New-Object Drawing.SolidBrush([Drawing.Color]::White)
            $doux = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(180, 191, 210))
            $lignes = @("$($d.S)" -split "`n").Count
            $haut = [int](($h - 34 - 18 * $lignes) / 2)
            $g.DrawString($d.T, $grand, $blanc, [single]96, [single]$haut)
            $g.DrawString($d.S, $petit, $doux, (New-Object Drawing.RectangleF 98, ($haut + 34), ($l - 116), (18 * $lignes + 4)))
            $grand.Dispose(); $petit.Dispose(); $blanc.Dispose(); $doux.Dispose()
            # filet lumineux sous le bandeau
            $bas = New-Object Drawing.Rectangle 0, ($h - 2), $l, 2
            $filet = New-Object Drawing.Drawing2D.LinearGradientBrush($bas, [Drawing.Color]::FromArgb(84, 231, 255), [Drawing.Color]::FromArgb(0, 84, 231, 255), [single]0)
            $g.FillRectangle($filet, $bas); $filet.Dispose()
        } catch {}
    })
    $f.Controls.Add($p)
    return $p
}
function Fenetre-Carte($f, $x, $y, $l, $h) {
    # un bloc aux coins arrondis, un peu plus clair que le fond : les éléments posés dedans prennent sa couleur
    $p = New-Object Windows.Forms.Panel
    $p.Location = New-Object Drawing.Point($x, $y)
    $p.Size = New-Object Drawing.Size($l, $h)
    $p.BackColor = [Drawing.Color]::FromArgb(23, 38, 55)
    Fenetre-Tampon $p
    $p.Add_Paint({
        try {
            $g = $_.Graphics
            $g.SmoothingMode = 'AntiAlias'
            $g.Clear($this.Parent.BackColor)
            $k = 20; $d = $this.Width - 1; $b = $this.Height - 1
            $c = New-Object Drawing.Drawing2D.GraphicsPath
            $c.AddArc(0, 0, $k, $k, 180, 90); $c.AddArc(($d - $k), 0, $k, $k, 270, 90)
            $c.AddArc(($d - $k), ($b - $k), $k, $k, 0, 90); $c.AddArc(0, ($b - $k), $k, $k, 90, 90); $c.CloseFigure()
            $fond = New-Object Drawing.SolidBrush($this.BackColor)
            $bord = New-Object Drawing.Pen([Drawing.Color]::FromArgb(37, 80, 101), 1)
            $g.FillPath($fond, $c); $g.DrawPath($bord, $c)
            $fond.Dispose(); $bord.Dispose(); $c.Dispose()
            # Prisme : un trait lumineux en haut à gauche et de petites hachures à droite
            $zone = New-Object Drawing.Rectangle 20, 0, ([Math]::Max(40, [int]($d * 0.34))), 2
            $trait = New-Object Drawing.Drawing2D.LinearGradientBrush($zone, [Drawing.Color]::FromArgb(84, 231, 255), [Drawing.Color]::FromArgb(0, 84, 231, 255), [single]0)
            $g.FillRectangle($trait, $zone); $trait.Dispose()
            $hachure = New-Object Drawing.Pen([Drawing.Color]::FromArgb(130, 84, 231, 255), 2)
            foreach ($i in 0..3) { $hx = $d - 38 + 6 * $i; $g.DrawLine($hachure, $hx, 8, ($hx + 3), 3) }
            $hachure.Dispose()
        } catch {}
    })
    $f.Controls.Add($p)
    return $p
}
function Etiquette($f, $texte, $x, $y, $l, $h, $taille = 10, $gras = $false, $couleur = $null) {
    $e = New-Object Windows.Forms.Label
    $e.Text = $texte
    $e.Location = New-Object Drawing.Point($x, $y)
    $e.Size = New-Object Drawing.Size($l, $h)
    $e.Font = New-Object Drawing.Font('Segoe UI', $taille, $(if ($gras) { [Drawing.FontStyle]::Bold } else { [Drawing.FontStyle]::Regular }))
    if ($couleur) { $e.ForeColor = $couleur }
    $f.Controls.Add($e)
    return $e
}
function Case($f, $texte, $x, $y, $l, $coche) {
    $c = New-Object Windows.Forms.CheckBox
    $c.Text = $texte
    $c.Location = New-Object Drawing.Point($x, $y)
    $c.Size = New-Object Drawing.Size($l, 44)
    $c.Checked = [bool]$coche
    $f.Controls.Add($c)
    return $c
}
function Saisie($f, $x, $y, $l) {
    # champ de saisie sombre aux coins arrondis ; son contour s'allume quand on écrit dedans
    $cadre = New-Object Windows.Forms.Panel
    $cadre.Location = New-Object Drawing.Point($x, $y)
    $cadre.Size = New-Object Drawing.Size($l, 34)
    $cadre.BackColor = [Drawing.Color]::FromArgb(7, 8, 18)
    $cadre.Tag = $false
    Fenetre-Tampon $cadre
    $cadre.Add_Paint({
        try {
            $g = $_.Graphics
            $g.SmoothingMode = 'AntiAlias'
            $g.Clear($this.Parent.BackColor)
            $k = 12; $d = $this.Width - 1; $b = $this.Height - 1
            $c = New-Object Drawing.Drawing2D.GraphicsPath
            $c.AddArc(0, 0, $k, $k, 180, 90); $c.AddArc(($d - $k), 0, $k, $k, 270, 90)
            $c.AddArc(($d - $k), ($b - $k), $k, $k, 0, 90); $c.AddArc(0, ($b - $k), $k, $k, 90, 90); $c.CloseFigure()
            $fond = New-Object Drawing.SolidBrush($this.BackColor)
            $bord = New-Object Drawing.Pen($(if ($this.Tag) { [Drawing.Color]::FromArgb(84, 231, 255) } else { [Drawing.Color]::FromArgb(47, 85, 112) }), $(if ($this.Tag) { 2 } else { 1 }))
            $g.FillPath($fond, $c); $g.DrawPath($bord, $c)
            $fond.Dispose(); $bord.Dispose(); $c.Dispose()
        } catch {}
    })
    $cadre.Add_Click({ try { $this.Controls[0].Focus() } catch {} })
    $s = New-Object Windows.Forms.TextBox
    $s.BorderStyle = 'None'
    $s.BackColor = $cadre.BackColor
    $s.ForeColor = [Drawing.Color]::White
    $s.Font = New-Object Drawing.Font('Segoe UI', 11)
    $s.Location = New-Object Drawing.Point(10, 7)
    $s.Size = New-Object Drawing.Size(($l - 20), 22)
    $s.Add_Enter({ try { $this.Parent.Tag = $true; $this.Parent.Invalidate() } catch {} })
    $s.Add_Leave({ try { $this.Parent.Tag = $false; $this.Parent.Invalidate() } catch {} })
    $cadre.Controls.Add($s)
    $f.Controls.Add($cadre)
    return $s
}
function Bouton($f, $texte, $x, $y, $l, $principal) {
    $b = New-Object Windows.Forms.Button
    $b.Text = $texte
    $b.Location = New-Object Drawing.Point($x, $y)
    $b.Size = New-Object Drawing.Size($l, 38)
    $b.FlatStyle = 'Flat'
    $b.FlatAppearance.BorderSize = 0
    $b.FlatAppearance.BorderColor = $ACCENT
    $b.Cursor = [Windows.Forms.Cursors]::Hand
    $b.Tag = @{ P = [bool]$principal; H = $false }
    if ($principal) { $b.BackColor = $ACCENT; $b.ForeColor = $FOND; $b.Font = New-Object Drawing.Font('Segoe UI', 10, [Drawing.FontStyle]::Bold) }
    $b.Add_MouseEnter({ try { $this.Tag.H = $true; $this.Invalidate() } catch {} })
    $b.Add_MouseLeave({ try { $this.Tag.H = $false; $this.Invalidate() } catch {} })
    $b.Add_Paint({
        # bouton aux coins arrondis : dégradé bleu pour le bouton principal, simple contour pour l'autre
        try {
            $g = $_.Graphics
            $g.SmoothingMode = 'AntiAlias'
            $g.TextRenderingHint = 'ClearTypeGridFit'
            $g.Clear($this.Parent.BackColor)
            $k = 16; $d = $this.Width - 1; $bas = $this.Height - 1
            $c = New-Object Drawing.Drawing2D.GraphicsPath
            $c.AddArc(0, 0, $k, $k, 180, 90); $c.AddArc(($d - $k), 0, $k, $k, 270, 90)
            $c.AddArc(($d - $k), ($bas - $k), $k, $k, 0, 90); $c.AddArc(0, ($bas - $k), $k, $k, 90, 90); $c.CloseFigure()
            $zone = New-Object Drawing.Rectangle 0, 0, $this.Width, $this.Height
            if ($this.Tag.P) {
                $haut = $(if ($this.Tag.H) { [Drawing.Color]::FromArgb(156, 241, 255) } else { [Drawing.Color]::FromArgb(84, 231, 255) })
                $fond = New-Object Drawing.Drawing2D.LinearGradientBrush($zone, $haut, [Drawing.Color]::FromArgb(80, 150, 255), [single]90)
                $g.FillPath($fond, $c); $fond.Dispose()
                $encre = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(6, 18, 32))
            } else {
                $fond = New-Object Drawing.SolidBrush($(if ($this.Tag.H) { [Drawing.Color]::FromArgb(37, 56, 82) } else { [Drawing.Color]::FromArgb(19, 30, 50) }))
                $bord = New-Object Drawing.Pen([Drawing.Color]::FromArgb(84, 231, 255), 1)
                $g.FillPath($fond, $c); $g.DrawPath($bord, $c); $fond.Dispose(); $bord.Dispose()
                $encre = New-Object Drawing.SolidBrush([Drawing.Color]::White)
            }
            if ($this.Focused) {
                $tour = New-Object Drawing.Pen([Drawing.Color]::FromArgb(200, 255, 255, 255), 1)
                $g.DrawPath($tour, $c); $tour.Dispose()
            }
            $milieu = New-Object Drawing.StringFormat
            $milieu.Alignment = 'Center'; $milieu.LineAlignment = 'Center'
            $g.DrawString($this.Text, $this.Font, $encre, (New-Object Drawing.RectangleF 0, 0, $this.Width, $this.Height), $milieu)
            $encre.Dispose(); $milieu.Dispose(); $c.Dispose()
        } catch {}
    })
    $f.Controls.Add($b)
    return $b
}

function Fenetre-Choix-Double($carte, $x, $y, $titre, $largeurTitre, $premier, $largeur1, $second, $largeur2) {
    # Un titre suivi de deux choix (un seul à la fois), sur une ligne. Renvoie les deux boutons ; le premier est coché.
    [void](Etiquette $carte $titre $x ($y + 5) $largeurTitre 20 9 $false $GRIS)
    $groupe = New-Object Windows.Forms.Panel             # son propre groupe : les deux paires ne se décochent pas l'une l'autre
    $groupe.Location = New-Object Drawing.Point(($x + $largeurTitre), $y)
    $groupe.Size = New-Object Drawing.Size(($largeur1 + $largeur2 + 4), 30)
    $carte.Controls.Add($groupe)
    $boutons = @()
    $gauche = 0
    foreach ($paire in @(@($premier, $largeur1), @($second, $largeur2))) {
        $r = New-Object Windows.Forms.RadioButton
        $r.Text = $paire[0]
        $r.Font = New-Object Drawing.Font('Segoe UI', 9.5)
        $r.Location = New-Object Drawing.Point($gauche, 2)
        $r.Size = New-Object Drawing.Size($paire[1], 26)
        $groupe.Controls.Add($r)
        $boutons += $r
        $gauche += $paire[1] + 4
    }
    $boutons[0].Checked = $true
    return $boutons
}

function Texte-PC-Modeste($nom, $go, $fils) {
    # Renvoie la phrase qui prévient, ou $null quand le PC est assez rapide. Mesuré dans les rapports des utilisateurs :
    # 6 à 9 s par phrase sur un Celeron J4115, plus de 30 s sur un Pentium N4200 avec 4 Go, 2 à 4 s sur un PC récent.
    $petit = "$nom" -match 'Celeron|Pentium|Atom|Sempron|Athlon (Silver|Gold|II|X2)|\bA[469]-\d|\bE[12]-\d'
    $peuDeMemoire = ($go -gt 0 -and $go -lt 6)
    $peuDeFils = ($fils -gt 0 -and $fils -le 2)
    if (-not ($petit -or $peuDeMemoire -or $peuDeFils)) { return $null }
    $quoi = @()
    if ("$nom".Trim()) { $quoi += "$nom".Trim() }
    if ($go -gt 0) { $quoi += "$go Go de mémoire" }
    $detail = $(if ($quoi.Count) { ' (' + ($quoi -join ', ') + ')' } else { '' })
    return ("Votre PC est modeste$detail : Jarvis fonctionnera, mais il mettra plusieurs secondes à comprendre " +
            "chaque phrase. Il passera tout seul en « mode léger » pour répondre plus vite aux commandes courantes.")
}
function PC-Modeste {
    # Regarde le processeur et la mémoire de ce PC. Ne bloque jamais l'installation : au moindre doute, rien n'est affiché.
    try {
        $proc = @(Get-CimInstance Win32_Processor -ErrorAction Stop)[0]
        $nom = ("$($proc.Name)" -replace '\(R\)|\(TM\)|\(tm\)|CPU|Processor|@.*$', '' -replace '\s+', ' ').Trim()
        $fils = 0
        foreach ($p in @(Get-CimInstance Win32_Processor -ErrorAction Stop)) { $fils += [int]$p.NumberOfLogicalProcessors }
        $go = [int][Math]::Round((Get-CimInstance Win32_ComputerSystem -ErrorAction Stop).TotalPhysicalMemory / 1GB)
        return Texte-PC-Modeste $nom $go $fils
    } catch { return $null }
}
function Fenetre-Questions($gardes) {
    # Les trois petites questions d'une nouvelle installation, dans une seule fenêtre. Renvoie $true pour installer.
    $f = Nouvelle-Fenetre 'Installer Jarvis' 600 560
    Console-Visible $false
    $script:FERMER = $true                      # console cachée : elle se fermera toute seule à la fin
    $carteFond = [Drawing.Color]::FromArgb(23, 38, 55)
    [void](Fenetre-Entete $f 'Bienvenue dans Jarvis' ("Votre assistant vocal en français. Répondez à ces questions,`n" +
                                                      "puis choisissez un bouton en bas : le reste se fait tout seul (10 à 20 min).") 96)
    # 1. Qui es-tu ?
    $y1 = 108
    $lent = PC-Modeste
    if ($lent) {
        # PC modeste : on le dit tout de suite, en orange, sans empêcher d'installer
        $c0 = Fenetre-Carte $f 24 $y1 552 74
        [void](Etiquette $c0 $lent 16 9 520 56 9 $false ([Drawing.Color]::FromArgb(255, 196, 92)))
        $y1 = $c0.Bottom + 10
    }
    $c1 = Fenetre-Carte $f 24 $y1 552 124
    $etiquettePrenom = Etiquette $c1 "Votre prénom (obligatoire)" 16 10 182 20 9 $false $GRIS
    $prenom = Saisie $c1 16 36 170
    [void](Etiquette $c1 'Votre ville, pour la météo' 200 10 210 20 9 $false $GRIS)
    $ville = Saisie $c1 200 36 210
    [void](Etiquette $c1 'Code postal' 424 10 112 20 9 $false $GRIS)
    $codePostal = Saisie $c1 424 36 112
    $codePostal.MaxLength = 5                      # le code postal départage les villes qui portent le même nom
    # la voix de Jarvis et la façon dont il s'adresse à toi : choisies ici, Jarvis n'a plus à les demander ensuite
    $choixVoix = Fenetre-Choix-Double $c1 16 84 'Voix' 46 "d'homme" 86 'de femme' 92
    $choixVous = Fenetre-Choix-Double $c1 280 84 'Jarvis me' 74 'tutoie' 76 'vouvoie' 90
    # 2. Les options : d'abord Gemini (gratuit mais limité), puis Claude (payant). Pas de case pour Gemini :
    #    sans Claude, le guide Gemini s'ouvre tout seul au premier lancement (voir Ecrire-Repere-Gemini).
    $c2 = Fenetre-Carte $f 24 ($c1.Bottom + 10) 552 $(if ($gardes) { 252 } else { 208 })
    [void](Etiquette $c2 "Si vous voulez que Jarvis soit entièrement gratuit, connectez Gemini, un assistant IA gratuit mais limité." 16 8 520 40 9.5 $true ([Drawing.Color]::FromArgb(0, 150, 60)))
    [void](Etiquette $c2 "Je vous guiderai pas à pas juste après l'installation, ou plus tard : dis « branche Gemini »." 16 48 520 20 9 $false $GRIS)
    $claude = Case $c2 "J'ai un abonnement Claude (Pro ou supérieur) : Jarvis pourra répondre à toutes mes questions" 16 78 520 $false
    [void](Etiquette $c2 ("Claude est payant : l'abonnement Pro est nécessaire pour profiter de tout son potentiel, car Jarvis a été " +
                          "développé d'abord pour lui. Vous pourrez l'ajouter plus tard.") 35 122 500 40 9 $false $GRIS)
    $demarrage = Case $c2 'Lancer Jarvis au démarrage de Windows' 16 168 520 $true
    $reprendre = $null
    if ($gardes) {
        $reprendre = Case $c2 "Reprendre mes fichiers personnels d'une ancienne installation (réglages, profils, mémoire)" 16 212 520 $true
    }
    # 3. Ce qui sera installé
    $liste = @('Jarvis et son modèle de voix (environ 800 Mo en tout)')
    if (-not (Python-314)) { $liste += 'Python, le langage de Jarvis (dans votre dossier personnel)' }
    $liste += 'Un raccourci « Jarvis » sur le Bureau'
    $avecAccord = -not (VC-Present)
    $y = $c2.Bottom + 10
    $h3 = 20 + 17 * ($liste.Count + 1) + $(if ($avecAccord) { 38 } else { 0 })
    $c3 = Fenetre-Carte $f 24 $y 552 $h3
    [void](Etiquette $c3 'Ce qui sera installé' 16 9 520 18 9 $true $ACCENT)
    [void](Etiquette $c3 ('•  ' + ($liste -join "`n•  ")) 16 28 520 (17 * $liste.Count) 9 $false $GRIS)
    if ($avecAccord) {
        # la demande de Windows, en vert et à part, pour qu'on ne la manque pas
        [void](Etiquette $c3 '•  Des composants de Microsoft : Windows demandera votre accord, cliquez sur le bouton « Oui »' 16 (30 + 17 * $liste.Count) 520 36 9 $true ([Drawing.Color]::FromArgb(90, 235, 125)))
    }
    # 4. Les conditions d'utilisation et les rapports : un clic sur l'un des deux boutons vaut acceptation, et choisit le rapport
    $c4 = Fenetre-Carte $f 24 ($c3.Bottom + 10) 552 156
    [void](Etiquette $c4 "Rapports et conditions d'utilisation" 16 9 520 18 9 $true $ACCENT)
    [void](Etiquette $c4 ("Pour corriger Jarvis plus vite, il envoie des rapports : le rapport « technique » (erreurs, phrases mal comprises, " +
                          "version et matériel du PC) ou le rapport « complet », qui ajoute tes conversations avec Jarvis. Jamais tes mots de passe " +
                          "ni tes fichiers. Tu peux tout changer ou couper quand tu veux : Réglages, rubrique Rapports.") 16 30 520 76 9 $false $GRIS)
    $lien = New-Object Windows.Forms.LinkLabel
    $lien.Text = "Lire les conditions d'utilisation et la façon dont tes données sont traitées"
    $lien.Location = New-Object Drawing.Point(16, 108)
    $lien.Size = New-Object Drawing.Size(520, 20)
    $lien.Font = New-Object Drawing.Font('Segoe UI', 9, [Drawing.FontStyle]::Underline)
    $lien.LinkColor = $ACCENT; $lien.ActiveLinkColor = [Drawing.Color]::White
    $lien.Tag = $f
    $lien.Add_LinkClicked({
        try { $this.Tag.TopMost = $false; Start-Process $URL_CONDITIONS } catch {}      # le navigateur doit passer devant
    })
    $c4.Controls.Add($lien)
    [void](Etiquette $c4 "En cliquant sur l'un des deux boutons ci-dessous, tu acceptes ces conditions d'utilisation." 16 130 520 20 9 $false $GRIS)
    $yb = $c4.Bottom + 14
    $installer = Bouton $f "J'accepte et j'active le rapport complet (recommandé)" 24 $yb 552 $true
    $minimal = Bouton $f "J'accepte, avec un rapport minimal" 24 ($yb + 46) 392 $false
    $annuler = Bouton $f 'Annuler' 428 ($yb + 46) 148 $false
    $script:CHOIX_RAPPORT = 'complet'
    $installer.Add_Click({ $script:CHOIX_RAPPORT = 'complet' })
    $minimal.Add_Click({ $script:CHOIX_RAPPORT = 'technique' })
    $minimal.DialogResult = 'OK'
    $f.ClientSize = New-Object Drawing.Size(600, ($yb + 46 + 38 + 16))
    $installer.DialogResult = 'OK'
    $annuler.DialogResult = 'Cancel'
    $f.AcceptButton = $installer
    $f.CancelButton = $annuler
    $f.Add_Shown({ $prenom.Focus() })
    # 2.0 : le prénom est obligatoire (Jarvis appelle chacun par son prénom) ; sauf reprise d'une ancienne installation,
    # qui apporte le sien. Prénom vide : la fenêtre ne se ferme pas, le message passe en orange, le curseur y revient.
    $f.Tag = @{ Prenom = $prenom; Etiquette = $etiquettePrenom; Reprendre = $reprendre }
    $f.Add_FormClosing({
        param($s, $e)
        $t = $s.Tag
        $repris = $t.Reprendre -and $t.Reprendre.Checked
        if ($s.DialogResult -eq 'OK' -and -not $repris -and -not $t.Prenom.Text.Trim()) {
            $e.Cancel = $true
            $s.DialogResult = 'None'
            $t.Etiquette.Text = 'Écrivez votre prénom ici'
            $t.Etiquette.ForeColor = [Drawing.Color]::FromArgb(255, 196, 92)
            $t.Prenom.Focus()
        }
    })
    Fenetre-Ajuster $f
    if ($f.ShowDialog() -ne 'OK') { return $false }
    $script:REPONSES['JARVIS_PRENOM'] = $prenom.Text.Trim()
    $script:REPONSES['JARVIS_VILLE'] = $ville.Text.Trim()
    $script:REPONSES['JARVIS_CP'] = $codePostal.Text.Trim()
    $script:REPONSES['JARVIS_VOIX'] = $(if ($choixVoix[1].Checked) { 'femme' } else { 'homme' })
    $script:REPONSES['JARVIS_VOUS'] = $(if ($choixVous[1].Checked) { 'vous' } else { 'tu' })
    $script:REPONSES['JARVIS_CLAUDE'] = $(if ($claude.Checked) { 'o' } else { 'n' })
    $script:REPONSES['JARVIS_RAPPORT'] = $script:CHOIX_RAPPORT
    if ($reprendre) { $script:REPONSES['JARVIS_REPRENDRE'] = $(if ($reprendre.Checked) { 'o' } else { 'n' }) }
    $script:REPONSES['JARVIS_OK'] = 'o'
    if (-not $demarrage.Checked) { $env:JARVIS_DEMARRAGE = 'n' }
    return $true
}

function Fenetre-Choix($version, $dossier, $sansClaude, $claudeInstalle) {
    # Jarvis est déjà installé : mettre à jour, désinstaller, ajouter Claude, ou rien. Renvoie '1', '2', '3' ou '0'.
    $f = Nouvelle-Fenetre 'Installer Jarvis' 540 330
    Console-Visible $false
    $script:FERMER = $true
    [void](Fenetre-Entete $f "Jarvis $version est déjà installé" "Dossier : $dossier`nQue voulez-vous faire ?" 92)
    $choix = @()
    $textes = @('Mettre à jour (ou réparer) — vos réglages et votre mémoire sont gardés', 'Désinstaller Jarvis')
    if ($sansClaude) { $textes += $(if ($claudeInstalle) { 'Connecter Claude à mon compte' } else { 'Ajouter Claude (demande un abonnement Claude)' }) }
    $carte = Fenetre-Carte $f 24 106 492 (20 + 36 * $textes.Count)
    $y = 10
    foreach ($t in $textes) {
        $r = New-Object Windows.Forms.RadioButton
        $r.Text = $t
        $r.Location = New-Object Drawing.Point(16, $y)
        $r.Size = New-Object Drawing.Size(460, 30)
        $carte.Controls.Add($r)
        $choix += $r
        $y += 36
    }
    $choix[0].Checked = $true
    $yb = $carte.Bottom + 16
    $ok = Bouton $f 'Continuer' 266 $yb 130 $true
    $non = Bouton $f 'Fermer' 406 $yb 110 $false
    $f.ClientSize = New-Object Drawing.Size(540, ($yb + 38 + 16))
    $ok.DialogResult = 'OK'
    $non.DialogResult = 'Cancel'
    $f.AcceptButton = $ok
    $f.CancelButton = $non
    Fenetre-Ajuster $f
    if ($f.ShowDialog() -ne 'OK') { return '0' }
    for ($i = 0; $i -lt $choix.Count; $i++) { if ($choix[$i].Checked) { $script:REPONSES['JARVIS_OK'] = 'o'; return [string]($i + 1) } }
    return '0'
}

function Fenetre-Progression($titre, $etapes = 0) {
    if ($FEN -or -not (Fenetre-Possible ($AUTO -and $env:JARVIS_FENETRE_MAJ -eq '1'))) { return }   # mise à jour lancée par Jarvis : la fenêtre montre l'avancée
    # $etapes : le vrai nombre d'étapes de ce chemin (la barre et « Étape N sur M » ne promettent rien de faux)
    if ($etapes -gt 0) { $script:NB_ETAPES = $etapes }
    $script:ETAPE = 0
    $f = Nouvelle-Fenetre 'Installer Jarvis' 600 478
    $f.ControlBox = $false                      # pas de croix pendant l'installation : elle s'arrêterait au milieu
    $f.TopMost = $false                         # le navigateur (connexion à Claude) doit pouvoir passer devant
    [void](Fenetre-Entete $f $titre "Tout se fait tout seul : laissez cette fenêtre ouverte jusqu'à la fin." 84)
    $etape = Etiquette $f 'Préparation...' 24 98 552 26 12 $true
    # barre d'avancement arrondie, en dégradé bleu
    $barre = New-Object Windows.Forms.Panel
    $barre.Location = New-Object Drawing.Point(24, 130)
    $barre.Size = New-Object Drawing.Size(552, 14)
    $barre.Tag = @{ V = 0; M = [Math]::Max(1, $NB_ETAPES) }
    Fenetre-Tampon $barre
    $barre.Add_Paint({
        try {
            $g = $_.Graphics
            $g.SmoothingMode = 'AntiAlias'
            $g.Clear($this.Parent.BackColor)
            $h = $this.Height - 1
            foreach ($passe in 0, 1) {
                $l = $(if ($passe) { [int](($this.Width - 1) * [Math]::Min(1.0, $this.Tag.V / $this.Tag.M)) } else { $this.Width - 1 })
                if ($l -lt $h) { if ($passe) { continue }; $l = $h }
                $c = New-Object Drawing.Drawing2D.GraphicsPath
                $c.AddArc(0, 0, $h, $h, 90, 180); $c.AddArc(($l - $h), 0, $h, $h, 270, 180); $c.CloseFigure()
                if ($passe) {
                    $zone = New-Object Drawing.Rectangle 0, 0, ($l + 1), ($h + 1)
                    $fond = New-Object Drawing.Drawing2D.LinearGradientBrush($zone, [Drawing.Color]::FromArgb(80, 107, 255), [Drawing.Color]::FromArgb(84, 231, 255), [single]0)
                } else { $fond = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(41, 44, 68)) }
                $g.FillPath($fond, $c); $fond.Dispose(); $c.Dispose()
            }
        } catch {}
    })
    $f.Controls.Add($barre)
    $detail = Etiquette $f '' 24 152 552 42 10 $false $GRIS
    $carte = Fenetre-Carte $f 24 200 552 212
    $texte = New-Object Windows.Forms.RichTextBox
    $texte.DetectUrls = $false
    $texte.Multiline = $true
    $texte.ReadOnly = $true
    $texte.ScrollBars = 'Vertical'
    $texte.Location = New-Object Drawing.Point(12, 10)
    $texte.Size = New-Object Drawing.Size(530, 192)
    $texte.BackColor = $carte.BackColor
    $texte.ForeColor = [Drawing.Color]::White
    $texte.BorderStyle = 'None'
    $texte.Font = New-Object Drawing.Font('Segoe UI', 9)
    $carte.Controls.Add($texte)
    $bouton = Bouton $f 'Terminer' 446 424 130 $true
    $bouton.Visible = $false
    $bouton.Add_Click({ $this.FindForm().Close() })
    Fenetre-Ajuster $f
    $f.Show()
    Console-Visible $false
    $script:FEN = @{ Form = $f; Etape = $etape; Barre = $barre; Detail = $detail; Texte = $texte; Bouton = $bouton }
    Pomper
}
function Fenetre-Barre($valeur) {
    try { $FEN.Barre.Tag.V = $valeur; $FEN.Barre.Invalidate() } catch {}
}
function Fenetre-Ligne($texte, $important = $false) {
    # $important : consigne à ne pas manquer (« clique sur Oui »), écrite en vert
    $t = "$texte".Trim()
    if (-not $t -or $t -match '^-{5,}$') { return }
    try {
        $VERT = [Drawing.Color]::FromArgb(90, 235, 125); $GRIS_ = [Drawing.Color]::FromArgb(180, 191, 210)
        $FEN.Detail.ForeColor = $(if ($important) { $VERT } else { $GRIS_ })
        $FEN.Detail.Text = $t
        $FEN.Texte.SelectionStart = $FEN.Texte.TextLength
        $FEN.Texte.SelectionLength = 0
        $FEN.Texte.SelectionColor = $(if ($important) { $VERT } else { [Drawing.Color]::White })
        $FEN.Texte.AppendText($t + "`r`n")
        $FEN.Texte.ScrollToCaret()
    } catch {}
    Pomper
}
function Fenetre-Etape($texte) {
    $script:ETAPE++
    try {
        # la barre compte les étapes FINIES : au début de l'étape 1, elle est vide
        Fenetre-Barre ([Math]::Min($ETAPE - 1, $NB_ETAPES))
        $FEN.Etape.Text = $(if ($ETAPE -le $NB_ETAPES) { "Étape $ETAPE sur $NB_ETAPES · $texte" } else { $texte })
    } catch {}
    Pomper
}
function Fenetre-Fin($titre) {
    # La fenêtre reste ouverte : on lit « À retenir », puis on clique sur Terminer
    try {
        Fenetre-Barre $NB_ETAPES
        $FEN.Etape.Text = $titre
        $FEN.Etape.ForeColor = [Drawing.Color]::FromArgb(84, 231, 255)       # le vert reste réservé aux consignes « clique sur Oui »
        $FEN.Detail.ForeColor = [Drawing.Color]::White
        $FEN.Detail.Text = $(if ($AUTO) { 'Jarvis redémarre tout seul : cette fenêtre se ferme.' } else { 'Lisez « À RETENIR » ci-dessous, puis cliquez sur Terminer.' })
        $FEN.Bouton.Visible = $true
        $FEN.Form.ControlBox = $true
        $FEN.Form.AcceptButton = $FEN.Bouton
        $FEN.Texte.SelectionStart = $FEN.Texte.Text.Length
        $FEN.Texte.ScrollToCaret()
        $limite = (Get-Date).AddSeconds(8)
        while ($FEN.Form.Visible) {
            [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 80
            if ($AUTO -and (Get-Date) -gt $limite) { $FEN.Form.Close() }       # mise à jour automatique : personne ne clique
        }
    } catch {}
    $script:FEN = $null
}
function Fenetre-Message($proprietaire, $message) {
    # Les messages de l'installateur dans l'habillage des autres fenêtres. Renvoie $false si la fenêtre ne peut pas
    # s'ouvrir : l'appelant montre alors la boîte de Windows.
    try {
        $f = Nouvelle-Fenetre 'Installer Jarvis' 540 260
        $police = New-Object Drawing.Font('Segoe UI', 10)
        $mesure = [Windows.Forms.TextRenderer]::MeasureText($message, $police, (New-Object Drawing.Size(460, 0)), [Windows.Forms.TextFormatFlags]'WordBreak, TextBoxControl')
        $h = [Math]::Max(60, $mesure.Height + 24)
        [void](Fenetre-Entete $f 'Installer Jarvis' 'J A R V I S' 84)
        $carte = Fenetre-Carte $f 24 100 492 ($h + 24)
        $zone = New-Object Windows.Forms.TextBox
        $zone.Multiline = $true; $zone.ReadOnly = $true; $zone.BorderStyle = 'None'; $zone.TabStop = $false
        $zone.Font = $police
        $zone.BackColor = $carte.BackColor; $zone.ForeColor = [Drawing.Color]::White
        $zone.Location = New-Object Drawing.Point(16, 14)
        $zone.Size = New-Object Drawing.Size(460, $h)
        $zone.Text = $message -replace "`r?`n", "`r`n"
        $carte.Controls.Add($zone)
        $yb = $carte.Bottom + 16
        $ok = Bouton $f 'OK' 386 $yb 130 $true
        $ok.DialogResult = 'OK'
        $f.ClientSize = New-Object Drawing.Size(540, ($yb + 38 + 16))
        $f.AcceptButton = $ok
        $f.CancelButton = $ok
        $f.Add_Shown({ try { $this.Activate(); $this.AcceptButton.Focus() } catch {} })
        Fenetre-Ajuster $f
        if ($proprietaire) { [void]$f.ShowDialog($proprietaire) } else { [void]$f.ShowDialog() }
        $f.Dispose()
        return $true
    } catch { return $false }
}
function Fenetre-Erreur($message) {
    if (-not (Fenetre-Possible)) { return }
    try {
        if ($FEN) { $FEN.Form.Hide() }
        Console-Visible $true                   # la console montre aussi l'erreur, et attend une touche pour se fermer
        $texte = ("L'installation s'est arrêtée :`n`n" + $message +
            "`n`nQue faire :`n  1. Vérifiez que le PC est connecté à Internet.`n  2. Relancez l'installateur : il reprendra sans rien casser." +
            "`n  3. Si ça recommence, le journal explique ce qui s'est passé :`n     $JOURNAL"),
            'Installer Jarvis'
        if (-not (Fenetre-Message $null $texte)) { [void][Windows.Forms.MessageBox]::Show($texte, 'Installer Jarvis', 'OK', 'Warning') }
    } catch {}
    $script:FEN = $null
}

function Demander($question, $defaut, $variable) {
    if ($variable -and $REPONSES.ContainsKey($variable)) {     # déjà répondu dans la fenêtre
        $valeur = $REPONSES[$variable]
        if ([string]::IsNullOrWhiteSpace($valeur)) { $valeur = $defaut }
        Journal "$question -> (réponse de la fenêtre)"
        return "$valeur"
    }
    if ($AUTO) {
        $valeur = [Environment]::GetEnvironmentVariable($variable)
        if ([string]::IsNullOrWhiteSpace($valeur)) { $valeur = $defaut }
        Journal "$question -> $valeur (automatique)"
        return $valeur
    }
    $valeur = Read-Host ("  " + "$question".TrimEnd(' ', ':'))     # Read-Host ajoute lui-même « : »
    # On retire les espaces, guillemets, parenthèses ou crochets tapés autour de la réponse
    $valeur = "$valeur".Trim().Trim('"', "'", '(', ')', '[', ']', '«', '»').Trim()
    if ([string]::IsNullOrWhiteSpace($valeur)) { $valeur = $defaut }
    Journal "$question -> (réponse saisie)"
    return "$valeur"
}
function Demander-Prenom {
    # 2.0 : le prénom est obligatoire (Jarvis appelle chacun par son prénom). En console, la question revient tant qu'il
    # est vide. Sans prénom (essais automatiques), Jarvis ne met rien.
    $p = Demander "Votre prénom (obligatoire : Jarvis vous appellera ainsi), puis Entrée" '' 'JARVIS_PRENOM'
    while (-not $AUTO -and [string]::IsNullOrWhiteSpace($p) -and -not $REPONSES.ContainsKey('JARVIS_PRENOM')) {
        $p = Demander "Votre prénom est obligatoire. Écrivez-le, puis Entrée" '' ''
    }
    return $p
}
function OuiNon($question, $defautOui, $variable) {
    $defaut = if ($defautOui) { 'o' } else { 'n' }
    while ($true) {
        $r = (Demander "$question Tapez o (oui) ou n (non), puis Entrée. Entrée seule = $(if ($defautOui) { 'oui' } else { 'non' })" $defaut $variable).ToLower()
        if ($r -in 'o','oui','y','yes','1') { return $true }
        if ($r -in 'n','non','no','0') { return $false }
    }
}

function Pip($env_py, $arguments, $quoi) {
    # pip travaille dans l'ombre : ses lignes techniques (en anglais) vont dans le journal, et une ligne
    # « ... toujours en cours » rassure toutes les 30 secondes. Renvoie le code de sortie de pip.
    $sortie = Join-Path $TEMP 'pip-sortie.txt'
    $erreurs = Join-Path $TEMP 'pip-erreurs.txt'
    $p = Start-Process -FilePath $env_py -ArgumentList $arguments -WindowStyle Hidden -PassThru `
         -RedirectStandardOutput $sortie -RedirectStandardError $erreurs
    $null = $p.Handle                                  # sans cela, le code de sortie peut rester vide
    $debut = Get-Date
    $prochaine = 30
    while (-not $p.WaitForExit(200)) {
        Pomper
        $ecoule = (Get-Date) - $debut
        if ($ecoule.TotalSeconds -lt $prochaine) { continue }
        $prochaine += 30
        Dire ("  ... {0} : toujours en cours ({1} min {2:00} s)" -f $quoi, [int][math]::Floor($ecoule.TotalMinutes), $ecoule.Seconds)
    }
    $p.WaitForExit()
    foreach ($f in $sortie, $erreurs) {
        Get-Content -LiteralPath $f -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Journal "pip | $_" }
    }
    if ($p.ExitCode -ne 0) {
        Get-Content -LiteralPath $erreurs -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 8 |
            ForEach-Object { Dire "    $_" 'DarkGray' }
    }
    return $p.ExitCode
}

function Controle-Applications {
    # « Contrôle intelligent des applications » (Windows 11) : il vérifie un à un les fichiers de Jarvis, ce qui peut
    # rendre l'installation et le premier démarrage beaucoup plus longs (vu sur un portable : 107 s pour un seul module)
    try {
        $etat = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy' -Name VerifiedAndReputablePolicyState -ErrorAction Stop).VerifiedAndReputablePolicyState
    } catch { return }
    Journal "Contrôle intelligent des applications : $etat (0 désactivé, 1 activé, 2 évaluation)"
    if ($etat -in 1, 2) {
        Attention "Le « Contrôle intelligent des applications » de Windows est $(if ($etat -eq 1) { 'activé' } else { 'en évaluation' }) sur ce PC."
        Dire "       Il vérifie un à un les fichiers de Jarvis : l'installation et le premier démarrage peuvent être"
        Dire "       bien plus longs que d'habitude (jusqu'à 20 minutes). C'est normal : ne fermez pas cette fenêtre."
    }
}

function Telecharger($adresse, $fichier, $quoi, $secours) {
    # 2.22 : $secours = la même copie, sur le dépôt de secours du projet, essayée en deuxième (l'empreinte est contrôlée après)
    Dire "  Téléchargement : $quoi"
    # Jusqu'à trois tentatives espacées : un raté passager du réseau (ex. : « Could not resolve host ») ne doit pas tout arrêter
    foreach ($attente in 0, 10, 30) {
        if ($attente) {
            Dire "  Le téléchargement n'a pas abouti : nouvel essai dans $attente secondes..." 'DarkYellow'
            Start-Sleep -Seconds $attente
        }
        $de = if ($secours -and $attente -eq 10) { $secours } else { $adresse }
        if (Test-Path -LiteralPath $fichier) { Remove-Item -LiteralPath $fichier -Force }
        $p = Start-Process -FilePath curl.exe -ArgumentList ('-L --fail --retry 2 --connect-timeout 30 -sS -o "' + $fichier + '" "' + $de + '"') -WindowStyle Hidden -PassThru
        Patienter $p
        $LASTEXITCODE = $p.ExitCode
        if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $fichier) -and (Get-Item -LiteralPath $fichier).Length -ge 1000) { return }
        Journal "Téléchargement raté (code curl $LASTEXITCODE) : $de"
    }
    Echec "Le téléchargement a échoué : $quoi.`n  Adresse : $adresse`n  Vérifiez votre connexion Internet, puis relancez l'installateur. Si l'erreur persiste, l'adresse a peut-être changé : signalez-le sur la page GitHub du projet."
}

function Dossier-Installe {
    try {
        $d = (Get-ItemProperty -Path $CLE -ErrorAction Stop).Dossier
        if ($d -and (Test-Path -LiteralPath (Join-Path $d 'jarvis_gardien.py'))) { return $d }
    } catch {}
    return $null
}
function Installation-D-Un-Autre($dossier, $moi = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value,
                                $enregistre = $true, $administrateur = $null, $machine = $null) {
    # Même règle que jarvis_compte : une entrée du registre périmée ne donne pas accès aux données d'un autre compte.
    # Le repère technique est le seul fichier lu. Un refus de lecture n'est jamais une absence.
    if (-not $moi) { return $true }
    try { $racine = Get-Item -LiteralPath $dossier -Force -ErrorAction Stop }
    catch [Management.Automation.ItemNotFoundException] { return $false }
    catch { return $true }
    if (-not $racine.PSIsContainer -or ($racine.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $true }
    $temoins = 'config.json','rapports.json','profils.json','memoire.json','accueil.json','preferences.json','personnalite.json','reglages_voix.json','rappels.json','notes.txt','liste.json','permissions.json','assistants.json','historique_actions.db','apparence.json','ville.txt','corrections.json','apprentissage.json','cle_api.txt','telegram.json','memoire_foyer.json','calendrier.json','jarvis.log','profils','proprietaire.json'
    try {
        $presents = @(Get-ChildItem -LiteralPath $dossier -Force -ErrorAction Stop | Where-Object { $_.Name -in $temoins })
    } catch { return $true }
    if (-not $presents.Count) { return $false }
    if ($presents | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }) { return $true }
    $repere = $presents | Where-Object { $_.Name -eq 'proprietaire.json' }
    if ($repere) {
        try {
            if ($repere.PSIsContainer -or $repere.Length -gt 4096) { return $true }
            $note = [IO.File]::ReadAllText($repere.FullName) | ConvertFrom-Json -ErrorAction Stop
            if ($null -eq $machine) {
                $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine','Registry64')
                try {
                    $clePC = $base.OpenSubKey('SOFTWARE\Microsoft\Cryptography')
                    try { $machine = [string]$clePC.GetValue('MachineGuid') } finally { if ($clePC) { $clePC.Dispose() } }
                } finally { $base.Dispose() }
            }
            $machine = $machine.Trim().ToLowerInvariant()
            if ($machine.Length -lt 8 -or [string]$note.compte -cnotmatch '^[0-9a-f]{32}$') { return $true }
            $algo = [Security.Cryptography.SHA256]::Create()
            try {
                $numeros = foreach ($valeur in "jarvis-compteur-v1:$machine","jarvis-compte-windows-v1:$($machine):$moi") {
                    $octets = $algo.ComputeHash([Text.Encoding]::UTF8.GetBytes($valeur))
                    ([BitConverter]::ToString($octets) -replace '-','').ToLowerInvariant().Substring(0,32)
                }
            } finally { $algo.Dispose() }
            return ($note.pc -cne $numeros[0] -or $note.compte -cne $numeros[1])
        } catch { return $true }
    }
    $miens = 0
    $autres = 0
    foreach ($f in $presents) {
        try {
            $sid = (Get-Acl -LiteralPath $f.FullName -ErrorAction Stop).GetOwner([Security.Principal.SecurityIdentifier]).Value
        } catch { return $true }
        if (-not $sid) { return $true }
        if ($sid -eq $moi) { $miens++ }
        elseif ($sid -notin 'S-1-5-32-544', 'S-1-5-18') { $autres++ }
    }
    if ($autres) { return (-not $enregistre -or $miens -le $autres) }
    if ($miens) { return $false }
    if ($null -eq $administrateur) {
        $administrateur = [Security.Principal.WindowsIdentity]::GetCurrent().Groups.Value -contains 'S-1-5-32-544'
    }
    return (-not ($enregistre -and $administrateur))
}
function Donnees-D-Un-Autre-Compte($dossier) {
    return (Installation-D-Un-Autre $dossier -enregistre $false)
}
function Version-Installee($dossier) {
    try {
        $ligne = Select-String -LiteralPath (Join-Path $dossier 'jarvis_claude.py') -Pattern '^VERSION\s*=\s*"([^"]+)"' | Select-Object -First 1
        if ($ligne) { return $ligne.Matches[0].Groups[1].Value }
    } catch {}
    return '?'
}
function Arreter-Jarvis($dossier) {
    # Le chemin de cette installation, dans la session de ce compte uniquement.
    $n = 0
    $sessionCourante = [Diagnostics.Process]::GetCurrentProcess().SessionId
    $moi = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $racine = [regex]::Escape([IO.Path]::GetFullPath($dossier).TrimEnd('\') + '\')
    $cible = '(?:^|\s)"?' + $racine + 'jarvis_(?:gardien|reacteur)\.py"?(?:\s|$)'
    Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.SessionId -eq $sessionCourante -and $_.CommandLine -match $cible } |
        ForEach-Object {
            try {
                $proprietaire = Invoke-CimMethod -InputObject $_ -MethodName GetOwnerSid -ErrorAction Stop
                if ($proprietaire.ReturnValue -eq 0 -and $proprietaire.Sid -eq $moi) {
                    Stop-Process -Id $_.ProcessId -Force -ErrorAction Stop
                    $n++
                }
            } catch {}
        }
    if ($n) { Start-Sleep 2; Dire "  Jarvis était en marche : il a été arrêté." }
}
function Python-314 {
    $ErrorActionPreference = 'SilentlyContinue'     # une erreur d'un Python cassé ne doit pas arrêter l'installateur
    $pistes = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314\python.exe'),
        (Join-Path $env:ProgramFiles 'Python314\python.exe')
    )
    $surChemin = Get-Command python.exe -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*WindowsApps*' } | Select-Object -First 1
    if ($surChemin) { $pistes += $surChemin.Source }
    foreach ($p in $pistes) {
        if ($p -and (Test-Path -LiteralPath $p)) {
            $v = (& $p -c "import sys; print('%d.%d' % sys.version_info[:2])") 2>$null
            if ($v -eq '3.14') { return $p }
        }
    }
    return $null
}
function VC-Present {
    return (Test-Path -LiteralPath (Join-Path $env:WINDIR 'System32\msvcp140.dll')) -and (Test-Path -LiteralPath (Join-Path $env:WINDIR 'System32\vcruntime140_1.dll'))
}
function Installer-VC {
    # Sans ces composants de Microsoft, la reconnaissance précise (Whisper) ne se charge pas. Beaucoup de PC les ont déjà.
    if (VC-Present) { Bon "Composants Microsoft Visual C++ déjà présents."; return }
    $programme = Join-Path $TEMP 'vc_redist.x64.exe'
    try { Telecharger $VC_URL $programme "composants Microsoft Visual C++ (environ 25 Mo)" }
    catch {
        # Pas indispensables : l'installation continue sans eux
        Journal "Composants Microsoft non téléchargés : $($_.Exception.Message)"
        Attention "Les composants Microsoft Visual C++ n'ont pas pu être téléchargés : l'installation continue sans eux."
        Attention "Jarvis fonctionnera, mais comprendra moins bien (reconnaissance simple seulement)."
        Attention "Pour corriger plus tard : relancez ce fichier et choisissez 1 (mettre à jour ou réparer)."
        return
    }
    Dire "  Windows va vous demander l'autorisation de les installer : cliquez sur le bouton « Oui » (Entrée seule répondrait « Non »)." 'Green' $true
    try {
        $p = Start-Process -FilePath $programme -ArgumentList '/install','/quiet','/norestart' -Wait -PassThru
        if ($p.ExitCode -in 0, 3010) { Noter 'VCInstalle' }       # 1638 : une version plus récente était déjà là
        if ($p.ExitCode -in 0, 3010, 1638) { Bon "Composants Microsoft Visual C++ installés." }
        else { Attention "Les composants Microsoft n'ont pas pu être installés (code $($p.ExitCode))." }
    } catch { Attention "Installation des composants Microsoft refusée ou impossible." }
    if (-not (VC-Present)) {
        Attention "Sans eux, Jarvis fonctionne quand même, mais comprend moins bien (reconnaissance simple seulement)."
        Attention "Pour corriger plus tard : relancez cet installateur et répondez Oui à la demande de Windows."
    }
}
function Raccourci($chemin, $pythonw, $dossier) {
    $shell = New-Object -ComObject WScript.Shell
    $r = $shell.CreateShortcut($chemin)
    $r.TargetPath = $pythonw
    $r.Arguments = '"' + (Join-Path $dossier 'jarvis_gardien.py') + '"'
    $r.WorkingDirectory = $dossier
    $r.Description = 'Jarvis, assistant vocal'
    $icone = Join-Path $dossier 'docs\jarvis.ico'
    if (Test-Path -LiteralPath $icone) { $r.IconLocation = "$icone,0" }
    $r.Save()
}
function Chemins-Raccourcis {
    return @{
        Bureau    = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Jarvis.lnk'
        Demarrage = Join-Path ([Environment]::GetFolderPath('Startup')) 'Jarvis.lnk'
    }
}

# ---------- Fichiers personnels gardés lors d'une désinstallation ----------
function Fichiers-Gardes {
    # Le dossier « Jarvis - fichiers personnels » du Bureau, sinon la copie compressée la plus récente, sinon rien
    $ErrorActionPreference = 'SilentlyContinue'
    $bureau = [Environment]::GetFolderPath('Desktop')
    $d = if ($env:JARVIS_GARDES) { $env:JARVIS_GARDES } else { Join-Path $bureau 'Jarvis - fichiers personnels' }
    if ($d -like '*.zip') { if (Test-Path -LiteralPath $d) { return $d } else { return $null } }
    if ((Test-Path -LiteralPath $d -PathType Container) -and (Get-ChildItem -LiteralPath $d -Force | Where-Object { $_.Name -in $PERSONNELS } | Select-Object -First 1)) { return $d }
    if ($env:JARVIS_GARDES) { return $null }
    $zip = Get-ChildItem -LiteralPath $bureau -Filter 'Jarvis-sauvegarde-*.zip' -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($zip) { return $zip.FullName }
    return $null
}
function Reprendre-Fichiers($source, $dossier) {
    # Seuls des fichiers personnels connus sont repris : jamais de programme ni de raccourci
    try {
        $origine = $source
        if ($source -like '*.zip') {
            $origine = Join-Path $TEMP 'fichiers-gardes'
            if (Test-Path -LiteralPath $origine) { Remove-Item -LiteralPath $origine -Recurse -Force }
            Decompresser-Zip $source $origine
        }
        $n = 0
        Get-ChildItem -LiteralPath $origine -Force | Where-Object { $_.Name -in $PERSONNELS -and $_.Name -notlike '*.lnk' } | ForEach-Object {
            Copy-Item -LiteralPath $_.FullName -Destination $dossier -Recurse -Force
            $n++
        }
        Bon "Vos fichiers personnels sont repris ($n éléments). Vous pouvez garder ou supprimer « $(Split-Path -Leaf $source) » sur le Bureau."
    } catch {
        Journal "Reprise des fichiers personnels : $($_.Exception.Message)"
        Attention "Vos fichiers personnels n'ont pas pu être repris. Ils sont toujours ici : $source"
    }
}

# ---------- Récupérer les fichiers de Jarvis ----------
function Version-Stable-Choisie($client) {
    # installation-stable.txt (à la racine du dépôt, branche main) : l'étiquette de la version publiée par laquelle commence
    # une PREMIÈRE installation (ex. v1.47). Rien d'exploitable (fichier absent, illisible, « latest », étiquette inconnue,
    # pas de réseau) : on renvoie $null et l'installateur prend la dernière version publiée, comme avant.
    $adresse = if ($env:JARVIS_URL_VERSION_STABLE) { $env:JARVIS_URL_VERSION_STABLE } else { "https://raw.githubusercontent.com/$DEPOT/main/installation-stable.txt" }
    try {
        $lignes = @($client.DownloadString($adresse) -split "`n" | ForEach-Object { $_.Trim() } | Where-Object { $_ -and -not $_.StartsWith('#') })
        $choisie = if ($lignes.Count) { [string]$lignes[0] } else { '' }
        if ($choisie -match '^v\d+(\.\d+){1,3}$') {
            # la version existe-t-elle ? (son archive répond : pas l'API de GitHub, limitée à 60 appels par heure et par adresse)
            $p = Start-Process -FilePath curl.exe -ArgumentList ('-L --head --fail --silent --connect-timeout 20 --max-time 40 -o NUL "https://github.com/' + $DEPOT + '/archive/refs/tags/' + $choisie + '.zip"') -WindowStyle Hidden -PassThru -Wait
            if ($p.ExitCode -eq 0) {
                Journal "Première installation : version stable choisie $choisie."
                return $choisie
            }
            Journal "La version stable choisie ($choisie) est introuvable (code curl $($p.ExitCode)) : dernière version publiée à la place."
        } elseif ($choisie) { Journal "installation-stable.txt : « $choisie » n'est pas une étiquette de version : dernière version publiée à la place." }
    } catch { Journal "Version stable non lue ($($_.Exception.Message)) : dernière version publiée à la place." }
    return $null
}

# ---------- Vérifier que le code vient bien de TonyNio (1.69) ----------
$TEXTES_SIGNES = '.py', '.md', '.txt', '.json', '.gitignore', '.gitattributes', '.ps1', '.bat', '.cs', '.gs', '.yml', '.yaml', '.html', '.css', '.js'
function Empreinte-Canonique($chemin) {
    # SHA-256 ; fichiers texte : fins de ligne ramenées à LF (même calcul qu'à la publication et que dans Jarvis)
    $octets = [IO.File]::ReadAllBytes($chemin)
    $nom = [IO.Path]::GetFileName($chemin).ToLowerInvariant()
    $texte = $nom.StartsWith('.')
    foreach ($e in $TEXTES_SIGNES) { if ($nom.EndsWith($e)) { $texte = $true } }
    if ($texte) {
        $latin = [Text.Encoding]::GetEncoding(28591)            # un octet = un caractère : rien n'est transformé d'autre
        $octets = $latin.GetBytes($latin.GetString($octets).Replace("`r`n", "`n"))
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return ([BitConverter]::ToString($sha.ComputeHash($octets)) -replace '-', '') } finally { $sha.Dispose() }
}
function Verifier-Signature([byte[]]$octets, $signatureTexte) {
    try { $sig = [Convert]::FromBase64String(("$signatureTexte" -replace '\s', '')) } catch { return $false }
    foreach ($xml in $CLES_SIGNATURE) {
        $rsa = New-Object Security.Cryptography.RSACryptoServiceProvider
        try { $rsa.FromXmlString($xml); if ($rsa.VerifyData($octets, 'SHA256', $sig)) { return $true } } catch {} finally { $rsa.Dispose() }
    }
    return $false
}
function Telecharger-Petit($adresse, $fichier) {
    if (Test-Path -LiteralPath $fichier) { Remove-Item -LiteralPath $fichier -Force }
    foreach ($attente in 0, 5, 15) {
        if ($attente) { Start-Sleep -Seconds $attente }
        $p = Start-Process -FilePath curl.exe -ArgumentList ('-L --fail --retry 2 --connect-timeout 30 -sS -o "' + $fichier + '" "' + $adresse + '"') -WindowStyle Hidden -PassThru
        Patienter $p
        if ($p.ExitCode -eq 0 -and (Test-Path -LiteralPath $fichier) -and (Get-Item -LiteralPath $fichier).Length -gt 0) { return $true }
        if ($p.ExitCode -eq 22) { break }                       # 404 : le fichier n'existe pas, inutile d'insister
    }
    return $false
}
function Lire-Manifeste($etiquette) {
    # Le manifeste signé de cette version : celui que Jarvis a déjà vérifié (mise à jour), sinon téléchargé sur GitHub.
    # $etiquette = 'main' : la dernière version publiée (son étiquette est lue dans le manifeste lui-même).
    $json = Join-Path $TEMP 'manifeste.json'
    $sig = Join-Path $TEMP 'manifeste.sig'
    if ($env:JARVIS_MANIFESTE -and (Test-Path -LiteralPath $env:JARVIS_MANIFESTE) -and $env:JARVIS_MANIFESTE_SIG -and (Test-Path -LiteralPath $env:JARVIS_MANIFESTE_SIG)) {
        Copy-Item -LiteralPath $env:JARVIS_MANIFESTE -Destination $json -Force
        Copy-Item -LiteralPath $env:JARVIS_MANIFESTE_SIG -Destination $sig -Force
    } else {
        $base = if ($etiquette -eq 'main') { "https://github.com/$DEPOT/releases/latest/download" } else { "https://github.com/$DEPOT/releases/download/$etiquette" }
        if ($env:JARVIS_URL_MANIFESTES) { $base = $env:JARVIS_URL_MANIFESTES + '/' + $etiquette }     # essais
        if (-not (Telecharger-Petit "$base/manifeste.json" $json) -or -not (Telecharger-Petit "$base/manifeste.sig" $sig)) {
            Echec "Par sécurité, l'installation s'arrête : la version $etiquette n'a pas de manifeste signé (ou il n'a pas pu être téléchargé).`n  Rien n'a été modifié sur ce PC. Vérifiez la connexion Internet, puis relancez l'installateur."
        }
    }
    $octets = [IO.File]::ReadAllBytes($json)
    if (-not (Verifier-Signature $octets ([IO.File]::ReadAllText($sig)))) {
        Echec "Par sécurité, l'installation s'arrête : la signature de la version $etiquette ne correspond pas à celle de TonyNio.`n  Rien n'a été modifié sur ce PC."
    }
    $m = [Text.Encoding]::UTF8.GetString($octets) | ConvertFrom-Json
    if ($etiquette -ne 'main' -and $m.etiquette -ne $etiquette) {
        Echec "Par sécurité, l'installation s'arrête : le manifeste signé est celui de $($m.etiquette), pas de $etiquette.`n  Rien n'a été modifié sur ce PC."
    }
    Journal "Manifeste signé vérifié : $($m.etiquette) ($(@($m.code.PSObject.Properties).Count) fichiers)."
    return $m
}
function A-Copier($relatif) {
    # Les fichiers que l'installateur met dans le dossier de Jarvis (le reste du dépôt n'est jamais copié)
    if ($relatif -like 'docs/*') { return $true }
    if ($relatif.Contains('/')) { return $false }
    return ($relatif -like 'jarvis_*.py' -or $relatif -like '*.md' -or $relatif -in 'requirements.txt', 'requirements-ps5.txt', 'config.exemple.json', '.gitignore')
}
function Controler-Code($source, $m) {
    # Chaque fichier qui sera copié doit être dans le manifeste signé, avec la même empreinte ; aucun ne doit manquer.
    $attendu = @{}
    foreach ($p in $m.code.PSObject.Properties) { $attendu[$p.Name] = "$($p.Value)".ToUpperInvariant() }
    $vus = @{}
    $fichiers = @(Get-ChildItem -LiteralPath $source -File -Force)
    $docs = Join-Path $source 'docs'
    if (Test-Path -LiteralPath $docs) { $fichiers += @(Get-ChildItem -LiteralPath $docs -File -Recurse -Force) }
    $racine = (Get-Item -LiteralPath $source).FullName.TrimEnd('\') + '\'
    foreach ($f in $fichiers) {
        $relatif = $f.FullName.Substring($racine.Length).Replace('\', '/')
        if (-not (A-Copier $relatif)) { continue }
        $vus[$relatif] = $true
        if (-not $attendu.ContainsKey($relatif)) { Echec "Par sécurité, l'installation s'arrête : le fichier $relatif n'est pas dans la version signée.`n  Rien n'a été modifié sur ce PC." }
        if ((Empreinte-Canonique $f.FullName) -ne $attendu[$relatif]) { Echec "Par sécurité, l'installation s'arrête : le fichier $relatif a été modifié depuis la signature.`n  Rien n'a été modifié sur ce PC." }
    }
    foreach ($relatif in $attendu.Keys) {
        if ((A-Copier $relatif) -and -not $vus.ContainsKey($relatif)) { Echec "Par sécurité, l'installation s'arrête : le fichier $relatif manque dans ce qui a été téléchargé.`n  Rien n'a été modifié sur ce PC." }
    }
    Bon "Fichiers de Jarvis vérifiés : signés par TonyNio ($($vus.Count) fichiers)."
}

function Preparer-Programme($dossier) {
    # Télécharge et vérifie le code AVANT d'arrêter Jarvis : si quelque chose ne va pas, rien n'est touché.
    $miseAJour = Test-Path -LiteralPath (Join-Path $dossier 'jarvis_gardien.py')       # Jarvis est déjà là : c'est une mise à jour
    $source = $env:JARVIS_SOURCE                       # dossier local (essais avant publication)
    $etiquette = 'copie locale'
    if (-not $source) {
        $etiquette = 'main'
        try {
            $client = New-Object Net.WebClient
            $client.Headers['User-Agent'] = 'Jarvis-Installateur'
            $client.Encoding = [Text.Encoding]::UTF8
            # JARVIS_ETIQUETTE : la version voulue (une pre-version pour un testeur volontaire) ; sinon la derniere publiee
            if ($env:JARVIS_ETIQUETTE) { $etiquette = $env:JARVIS_ETIQUETTE }
            else {
                if (-not $miseAJour) {                 # première installation : la version stable choisie, sinon la dernière
                    $choisie = Version-Stable-Choisie $client
                    if ($choisie) { $etiquette = $choisie }
                }
                if ($etiquette -eq 'main') { $etiquette = ($client.DownloadString("https://api.github.com/repos/$DEPOT/releases/latest") | ConvertFrom-Json).tag_name }
            }
        } catch { Journal "Dernière version introuvable par l'API GitHub : $($_.Exception.Message)" }
        if (-not $etiquette) { $etiquette = 'main' }
        $manifeste = Lire-Manifeste $etiquette
        $etiquette = "$($manifeste.etiquette)"          # 'main' : l'étiquette signée de la dernière version publiée
        $zip = Join-Path $TEMP 'jarvis.zip'
        Telecharger "https://github.com/$DEPOT/archive/refs/tags/$etiquette.zip" $zip "Jarvis ($etiquette)"
        $extrait = Join-Path $TEMP 'jarvis'
        if (Test-Path -LiteralPath $extrait) { Remove-Item -LiteralPath $extrait -Recurse -Force }
        Decompresser-Zip $zip $extrait
        $source = (Get-ChildItem -LiteralPath $extrait -Directory | Select-Object -First 1).FullName
        if (-not (Test-Path -LiteralPath (Join-Path $source 'jarvis_gardien.py'))) { Echec "Les fichiers de Jarvis sont incomplets (jarvis_gardien.py absent de $source)." }
        Controler-Code $source $manifeste
    }
    if (-not (Test-Path -LiteralPath (Join-Path $source 'jarvis_gardien.py'))) { Echec "Les fichiers de Jarvis sont incomplets (jarvis_gardien.py absent de $source)." }
    return @{ Source = $source; Etiquette = $etiquette }
}

function Copier-Programme($dossier, $pret) {
    New-Item -ItemType Directory -Path $dossier -Force | Out-Null
    $source = $pret.Source
    # Seuls les fichiers du programme sont copiés : les réglages et la mémoire ne sont jamais touchés.
    Get-ChildItem -LiteralPath $source -File | Where-Object {
        $_.Name -like 'jarvis_*.py' -or $_.Name -like '*.md' -or $_.Name -in 'requirements.txt','requirements-ps5.txt','config.exemple.json','.gitignore'
    } | ForEach-Object { Copy-Item -LiteralPath $_.FullName -Destination (Join-Path $dossier $_.Name) -Force }
    $docs = Join-Path $source 'docs'
    if (Test-Path -LiteralPath $docs) { Copy-Item -LiteralPath $docs -Destination $dossier -Recurse -Force }
    Bon "Fichiers de Jarvis en place ($($pret.Etiquette), version $(Version-Installee $dossier))."
}

function Arguments-Modules($dossier, $env_py, $quoi, $demande) {
    # 2.22 : la liste avec versions exactes et empreintes (jarvis_modules_verrou.py). Absente (version plus ancienne) ou pas
    # faite pour ce Python : comme avant. Avec elle, pip refuse un fichier qui n'est pas exactement celui essayé.
    $verrou = Join-Path $dossier 'jarvis_modules_verrou.py'
    $liste = Join-Path $TEMP ($quoi + '_empreintes.txt')
    try {
        Remove-Item -LiteralPath $liste -Force -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $verrou) {
            & $env_py $verrou $quoi $liste | Out-Null
            if ($LASTEXITCODE -eq 0 -and (Test-Path -LiteralPath $liste)) {
                Journal "Modules ($quoi) : versions exactes et empreintes contrôlées."
                return '--require-hashes -r "' + $liste + '"'
            }
        }
    } catch { Journal "Liste avec empreintes ($quoi) : $($_.Exception.Message)" }
    Journal "Modules ($quoi) : liste avec empreintes non utilisée, versions de $demande."
    return '-r "' + (Join-Path $dossier $demande) + '"'
}

function Installer-Modules($dossier, $python) {
    $env_py = Join-Path $dossier 'python-env\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $env_py)) {
        Dire "  Création de l'espace Python réservé à Jarvis..."
        & $python -m venv (Join-Path $dossier 'python-env') | Out-Host
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $env_py)) { Echec "Impossible de créer l'espace Python de Jarvis." }
    }
    Dire "  Installation des modules de Jarvis (environ 600 Mo : 3 à 10 minutes selon le PC et la connexion)..."
    Dire "  Ne fermez pas la fenêtre : une ligne « toujours en cours » s'affiche de temps en temps."
    $code = Pip $env_py ('-m pip install --disable-pip-version-check --no-warn-script-location --progress-bar off ' + (Arguments-Modules $dossier $env_py 'modules' 'requirements.txt')) "Modules de Jarvis"
    if ($code -ne 0) { Echec "L'installation des modules de Jarvis a échoué (le détail est dans le journal : $JOURNAL). Vérifiez la connexion à Internet, puis relancez l'installateur ; si l'erreur revient, signalez-la sur GitHub." }
    Bon "Modules Python installés."
    Installer-Modules-PS5 $dossier $env_py
    return $env_py
}

function Installer-Modules-PS5($dossier, $env_py) {
    # Pilotage de la PlayStation 5 (allumer, mettre en veille). Ces modules s'installent sans leurs dépendances
    # (« --no-deps ») : l'une d'elles, « netifaces », ne s'installe pas sur Windows avec Python 3.14, et Jarvis la remplace
    # lui-même. Cette étape n'arrête jamais l'installation : en cas d'échec, seule la lecture de l'état de la PS5 reste.
    $liste = Join-Path $dossier 'requirements-ps5.txt'
    if (-not (Test-Path -LiteralPath $liste)) { return }
    Dire "  Installation des modules de la PlayStation 5..."
    $ErrorActionPreference = 'Continue'
    try {
        $ok = ((Pip $env_py ('-m pip install --disable-pip-version-check --no-warn-script-location --progress-bar off --no-deps ' + (Arguments-Modules $dossier $env_py 'ps5' 'requirements-ps5.txt')) "Modules de la PlayStation 5") -eq 0)
    } catch { $ok = $false; Journal "Modules PS5 : $($_.Exception.Message)" }
    if ($ok) { Bon "Modules de la PlayStation 5 installés." }
    else {
        Attention "Les modules de la PlayStation 5 n'ont pas pu être installés : l'installation continue sans eux."
        Attention "Jarvis dira quand même si la PS5 est allumée. Pour réessayer : relancez ce fichier et choisissez 1."
    }
}

function Verifier-Empreinte-Fichier($fichier, $attendue, $quoi) {
    # Vrai si l'empreinte SHA-256 du fichier téléchargé est exactement celle attendue (sinon : faux, et le journal le dit)
    try { $vraie = (Get-FileHash -LiteralPath $fichier -Algorithm SHA256 -ErrorAction Stop).Hash }
    catch { Journal "Empreinte de $quoi illisible : $($_.Exception.Message)"; return $false }
    if ($vraie -eq "$attendue".ToUpperInvariant()) { Journal "Empreinte conforme : $quoi."; return $true }
    Journal "Empreinte DIFFÉRENTE pour $quoi : $vraie (attendue $attendue)."
    return $false
}

function Installer-Vosk($dossier) {
    $cible = Join-Path $dossier $VOSK_NOM
    if (Test-Path -LiteralPath (Join-Path $cible 'am')) { Bon "Modèle vocal déjà présent."; return }
    $zip = Join-Path $TEMP 'vosk.zip'
    Telecharger $VOSK_URL $zip "modèle de reconnaissance vocale (environ 40 Mo)" "$SECOURS_URL/$VOSK_NOM.zip"
    if (-not (Verifier-Empreinte-Fichier $zip $VOSK_SHA256 'le modèle vocal')) {
        Telecharger "$SECOURS_URL/$VOSK_NOM.zip" $zip "modèle de reconnaissance vocale (nouvel essai)" $VOSK_URL       # un téléchargement abîmé : un seul nouvel essai
        if (-not (Verifier-Empreinte-Fichier $zip $VOSK_SHA256 'le modèle vocal')) {
            Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
            Echec "Par sécurité, l'installation s'arrête : le modèle vocal téléchargé n'est pas celui attendu (empreinte différente).`n  Rien n'a été décompressé. Relancez l'installateur ; si cela se répète, signalez-le sur la page GitHub du projet."
        }
    }
    Decompresser-Zip $zip $dossier
    if (-not (Test-Path -LiteralPath (Join-Path $cible 'am'))) { Echec "Le modèle vocal n'a pas pu être décompressé dans $cible." }
    Bon "Modèle vocal installé."
}

function Installer-Vosk-Voix($dossier) {
    # Petit modèle des empreintes de voix (environ 13 Mo) : Jarvis reconnaît qui parle et passe tout seul sur son profil
    # (« Jarvis, apprends ma voix »). Facultatif : en cas d'échec, l'installation continue sans lui.
    $cible = Join-Path $dossier $VOIX_NOM
    if (Test-Path -LiteralPath (Join-Path $cible 'final.ext.raw')) { Bon "Modèle des empreintes de voix déjà présent."; return }
    try {
        $zip = Join-Path $TEMP 'vosk-voix.zip'
        Telecharger $VOIX_URL $zip "modèle des empreintes de voix (environ 13 Mo)" "$SECOURS_URL/$VOIX_NOM.zip"
        if (-not (Verifier-Empreinte-Fichier $zip $VOIX_SHA256 'le modèle des empreintes de voix')) {
            Telecharger "$SECOURS_URL/$VOIX_NOM.zip" $zip "modèle des empreintes de voix (nouvel essai)" $VOIX_URL
            if (-not (Verifier-Empreinte-Fichier $zip $VOIX_SHA256 'le modèle des empreintes de voix')) {
                Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
                throw "empreinte différente de celle attendue : fichier refusé"
            }
        }
        Decompresser-Zip $zip $dossier
        if (-not (Test-Path -LiteralPath (Join-Path $cible 'final.ext.raw'))) { throw "fichiers absents après décompression" }
        Bon "Modèle des empreintes de voix installé (reconnaissance de qui parle)."
    } catch {
        Journal "Modèle des empreintes de voix : $($_.Exception.Message)"
        Attention "Le modèle des empreintes de voix n'a pas pu être installé : l'installation continue sans lui."
        Attention "Jarvis marche normalement, mais ne reconnaîtra pas qui parle. Pour réessayer : relancez ce fichier et choisissez 1."
    }
}

# ---------- La ville de la météo : nom + code postal ----------
# Avant, l'installateur prenait le premier résultat du monde entier pour le nom tapé : « bouret » donnait une commune de
# Roumanie, et « saint-martin » l'une des communes de ce nom, au hasard. Maintenant : l'annuaire officiel des
# communes françaises d'abord (avec le code postal quand il est donné), le reste du monde ensuite.
function Ville-Simple($t) {
    $s = "$t".ToLowerInvariant().Normalize([Text.NormalizationForm]::FormD)
    $s = [regex]::Replace($s, '\p{Mn}', '')
    $s = [regex]::Replace($s, '[^a-z0-9]+', ' ').Trim()
    $s = [regex]::Replace($s, '\bste\b', 'sainte')
    return [regex]::Replace($s, '\bst\b', 'saint')
}
function Ville-Ressemblance($a, $b) {
    # 1 = même nom ; sinon la part de lettres communes (distance d'édition rapportée à la longueur)
    $a = Ville-Simple $a; $b = Ville-Simple $b
    if (-not $a -or -not $b) { return 0.0 }
    if ($a -eq $b) { return 1.0 }
    $n = $a.Length; $m = $b.Length
    $avant = New-Object int[] ($m + 1)
    for ($j = 0; $j -le $m; $j++) { $avant[$j] = $j }
    for ($i = 1; $i -le $n; $i++) {
        $ligne = New-Object int[] ($m + 1)
        $ligne[0] = $i
        for ($j = 1; $j -le $m; $j++) {
            $cout = $(if ($a[$i - 1] -eq $b[$j - 1]) { 0 } else { 1 })
            $ligne[$j] = [Math]::Min([Math]::Min($avant[$j] + 1, $ligne[$j - 1] + 1), $avant[$j - 1] + $cout)
        }
        $avant = $ligne
    }
    return 1.0 - ($avant[$m] / [double][Math]::Max($n, $m))
}
function Ville-Lire($adresse) {
    # Une page d'un service de villes, avec un délai court : l'installation n'attend pas un service en panne
    $demande = [Net.WebRequest]::Create($adresse)
    $demande.Timeout = 12000
    $demande.UserAgent = 'Jarvis-Installateur'
    $reponse = $demande.GetResponse()
    try {
        $lecteur = New-Object IO.StreamReader($reponse.GetResponseStream(), [Text.Encoding]::UTF8)
        return $lecteur.ReadToEnd()
    } finally { $reponse.Close() }
}
function Communes-France($requete) {
    # Annuaire officiel des communes françaises (geo.api.gouv.fr). Liste vide si rien, ou si le service ne répond pas.
    try {
        $texte = Ville-Lire ("https://geo.api.gouv.fr/communes?$requete&fields=nom,centre,population,departement,codesPostaux&format=json")
        return @($texte | ConvertFrom-Json | ForEach-Object { $_ } | Where-Object { $_.centre -and $_.nom })
    } catch { Journal "Annuaire des communes ($requete) : $($_.Exception.Message)"; return @() }
}
function Ville-Resultat($commune, $note) {
    $cp = @($commune.codesPostaux)[0]
    $ou = @($commune.departement.nom, $cp) | Where-Object { $_ }
    return @{ Nom = [string]$commune.nom; Lat = [double]$commune.centre.coordinates[1]; Lon = [double]$commune.centre.coordinates[0]
              Ou = ($ou -join ', '); Note = $note }
}
function Trouver-Ville($ville, $codePostal) {
    # Renvoie @{ Nom; Lat; Lon; Ou; Note } ou $null. « Note » : une phrase à montrer quand le choix n'est pas certain.
    $nom = "$ville".Trim()
    $cp = "$codePostal" -replace '\D', ''
    if ($cp.Length -ne 5) { $cp = '' }
    $plusieurs = $null
    # 1. Le code postal : la commune de ce code qui porte (à peu près) ce nom
    if ($cp) {
        $communes = @(Communes-France "codePostal=$cp")
        if ($communes.Count) {
            if ($nom) {
                $meilleure = @($communes | Sort-Object { Ville-Ressemblance $nom $_.nom } -Descending)[0]
                if ((Ville-Ressemblance $nom $meilleure.nom) -ge 0.6) { return Ville-Resultat $meilleure '' }
                $debut = @($communes | Where-Object { (Ville-Simple $_.nom).StartsWith((Ville-Simple $nom) + ' ') })
                if ($debut.Count -eq 1) { return Ville-Resultat $debut[0] '' }
            } elseif ($communes.Count -eq 1) { return Ville-Resultat $communes[0] '' }
            $plusieurs = @($communes | Sort-Object { [int]$_.population } -Descending)[0]
            if (-not $nom) {
                return Ville-Resultat $plusieurs ("Plusieurs communes ont le code postal $cp : j'ai pris la plus peuplée. Si ce n'est pas la vôtre, dis « Jarvis, ma ville est … » avec son nom.")
            }
        }
    }
    # 2. Le nom, parmi les communes françaises
    if ($nom) {
        $simple = Ville-Simple $nom
        $communes = @(Communes-France ("nom=" + [uri]::EscapeDataString($simple) + "&boost=population&limit=10"))
        $departement = $(if ($cp) { $(if ($cp.StartsWith('97') -or $cp.StartsWith('98')) { $cp.Substring(0, 3) } else { $cp.Substring(0, 2) }) } else { '' })
        if ($departement) {
            $duCoin = @($communes | Where-Object { $_.departement.code -eq $departement })
            if ($duCoin.Count) { $communes = $duCoin }
        }
        $exactes = @($communes | Where-Object { (Ville-Simple $_.nom) -eq $simple } | Sort-Object { [int]$_.population } -Descending)
        if ($exactes.Count -eq 1) {
            $note = $(if ($cp -and @($exactes[0].codesPostaux) -notcontains $cp) { "Le code postal $cp ne correspond pas à $($exactes[0].nom) : j'ai gardé la ville." } else { '' })
            return Ville-Resultat $exactes[0] $note
        }
        if ($exactes.Count -gt 1) {
            return Ville-Resultat $exactes[0] ("Il existe $($exactes.Count) communes nommées $($exactes[0].nom) : j'ai pris la plus peuplée. Si ce n'est pas la vôtre, dis « Jarvis, ma ville est $($exactes[0].nom), » suivi de votre code postal.")
        }
        $proches = @($communes | Sort-Object { Ville-Ressemblance $nom $_.nom } -Descending)
        if ($proches.Count -and (Ville-Ressemblance $nom $proches[0].nom) -ge 0.75) {
            return Ville-Resultat $proches[0] ("Je n'ai pas trouvé « $nom » : j'ai pris « $($proches[0].nom) ». Si ce n'est pas votre ville, dis « Jarvis, ma ville est … ».")
        }
        $debut = @($communes | Where-Object { (Ville-Simple $_.nom).StartsWith($simple + ' ') } | Sort-Object { [int]$_.population } -Descending)
        if ($plusieurs) {
            return Ville-Resultat $plusieurs ("Je n'ai pas trouvé « $nom » avec le code postal $cp : j'ai pris la commune la plus peuplée de ce code. Si ce n'est pas la vôtre, dis « Jarvis, ma ville est … ».")
        }
        # 3. Ailleurs dans le monde (une ville de France passe d'abord, puis le nom le plus proche)
        try {
            $r = @((Ville-Lire ('https://geocoding-api.open-meteo.com/v1/search?count=10&language=fr&format=json&name=' + [uri]::EscapeDataString($nom)) | ConvertFrom-Json).results | Where-Object { $_ })
            $memes = @($r | Where-Object { (Ville-Simple $_.name) -eq $simple })
            $choix = @($memes | Where-Object { $_.country_code -eq 'FR' })[0]
            if (-not $choix) { $choix = $memes[0] }
            if (-not $choix -and $debut.Count) {
                return Ville-Resultat $debut[0] ("Je n'ai pas trouvé « $nom » : j'ai pris « $($debut[0].nom) ». Si ce n'est pas votre ville, dis « Jarvis, ma ville est … ».")
            }
            if (-not $choix) { $choix = @($r | Where-Object { $_.country_code -eq 'FR' })[0] }
            if (-not $choix) { $choix = $r[0] }
            if ($choix) {
                $ou = @($choix.admin1, $choix.country) | Where-Object { $_ }
                $note = $(if ((Ville-Simple $choix.name) -ne $simple) { "Je n'ai pas trouvé « $nom » : j'ai pris « $($choix.name) ». Si ce n'est pas votre ville, dis « Jarvis, ma ville est … »." } else { '' })
                return @{ Nom = [string]$choix.name; Lat = [double]$choix.latitude; Lon = [double]$choix.longitude; Ou = ($ou -join ', '); Note = $note }
            }
        } catch { Journal "Recherche de la ville dans le monde : $($_.Exception.Message)" }
        if ($debut.Count) {
            return Ville-Resultat $debut[0] ("Je n'ai pas trouvé « $nom » : j'ai pris « $($debut[0].nom) ». Si ce n'est pas votre ville, dis « Jarvis, ma ville est … ».")
        }
    }
    return $null
}

function Ecrire-Rapport($dossier, $choix) {
    # Le choix fait dans la fenêtre d'installation (« complet » ou « technique », après lecture des conditions) : il est
    # enregistré comme un choix de la personne (choisi_le), donc jamais changé ensuite par une mise à jour de Jarvis.
    if ($choix -notin @('complet', 'technique', 'aucun')) { return }
    $fichier = Join-Path $dossier 'rapports.json'
    $d = $null
    if (Test-Path -LiteralPath $fichier) {
        try { $d = [IO.File]::ReadAllText($fichier, [Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $d = $null }
    }
    if (-not $d) { $d = New-Object PSObject }
    $maintenant = [double]([DateTimeOffset]::Now.ToUnixTimeMilliseconds()) / 1000
    $d | Add-Member -NotePropertyName niveau -NotePropertyValue $choix -Force
    $d | Add-Member -NotePropertyName choisi_le -NotePropertyValue $maintenant -Force
    $d | Add-Member -NotePropertyName conditions_acceptees_le -NotePropertyValue $maintenant -Force
    foreach ($repere in 'bascule_165', 'bascule_175', 'bascule_176', 'complet_vu') { $d | Add-Member -NotePropertyName $repere -NotePropertyValue $true -Force }
    if ($choix -eq 'technique') { $d | Add-Member -NotePropertyName accord_reponses -NotePropertyValue $true -Force }
    if ($choix -eq 'aucun') { $d | Add-Member -NotePropertyName refuse_le -NotePropertyValue $maintenant -Force }
    foreach ($ancien in 'par_defaut', 'complet_defaut_le') { if ($d.PSObject.Properties[$ancien]) { $d.PSObject.Properties.Remove($ancien) } }
    try {
        [IO.File]::WriteAllText($fichier, ($d | ConvertTo-Json -Depth 6), $UTF8)
        Bon $(switch ($choix) { 'complet' { 'Rapport complet activé (tu peux le changer dans les Réglages, rubrique Rapports).' } 'technique' { 'Rapport minimal (technique) activé (modifiable dans les Réglages, rubrique Rapports).' } default { 'Rapports : aucun.' } })
    } catch { Attention "Le choix des rapports n'a pas pu être enregistré : Jarvis le demandera au premier démarrage." }
}

function Ecrire-Repere-Gemini($dossier) {
    # Sans Claude : au premier lancement, quand le réacteur est affiché, Jarvis ouvre une seule fois le guide Gemini
    # (la page de Google ne s'ouvre que si la personne clique sur « Ouvrir Google AI Studio » dans le guide).
    try { [IO.File]::WriteAllText((Join-Path $dossier 'guide_gemini.flag'), '1', $UTF8) } catch {}
}

function Ecrire-Reglages($dossier, $prenom, $ville, $codePostal = '', $voix = '', $vous = '') {
    $config = Join-Path $dossier 'config.json'
    if (Test-Path -LiteralPath $config) { Bon "Réglages déjà présents : conservés." }
    else {
        $texte = [IO.File]::ReadAllText((Join-Path $dossier 'config.exemple.json'), [Text.Encoding]::UTF8)
        $propre = ($prenom -replace '["\\\r\n]', '').Trim()
        # 2.0 : sans prénom (essais automatiques), Jarvis ne met rien (« Bonjour. », « C'est fait. »)
        if ($propre -ceq $propre.ToLower()) { $propre = (Get-Culture).TextInfo.ToTitleCase($propre) }   # « alex » -> « Alex »
        $texte = [regex]::Replace($texte, '"prenom"\s*:\s*"[^"]*"', ('"prenom": "' + $propre.Replace('$', '$$') + '"'))
        [IO.File]::WriteAllText($config, $texte, $UTF8)
        Bon "Réglages créés ($(if ($propre) { "prénom : $propre" } else { 'sans prénom' })). Vous pourrez les changer en disant « Jarvis, ouvre les réglages »."
        # nouvel utilisateur : Jarvis fera connaissance pendant les premières conversations (voix, tutoiement...)
        # ... sauf pour ce qui a déjà été choisi dans l'installateur : la voix et le tutoiement ou le vouvoiement
        $faites = @()
        $accueil = '{"nouveau": true'
        $v = "$voix".Trim().ToLower()
        $voixChoisie = $(if ($v -match '^(f|femme|denise)') { 'denise' } elseif ($v -match '^(h|homme|henri)') { 'henri' } else { '' })
        if ($voixChoisie) {
            $faites += '"voix"'
            $fichierVoix = Join-Path $dossier 'reglages_voix.json'
            if (-not (Test-Path -LiteralPath $fichierVoix)) {
                [IO.File]::WriteAllText($fichierVoix, ('{"voix": "' + $voixChoisie + '", "vitesse": 12, "nuit": null}'), $UTF8)
            }
        }
        $t = "$vous".Trim().ToLower()
        $vousChoisi = $(if ($t -match '^(v|vous|vouvoie)') { 'true' } elseif ($t -match '^(t|tu|tutoie)') { 'false' } else { '' })
        if ($vousChoisi) { $faites += '"tutoiement"'; $accueil += ', "vous": ' + $vousChoisi }
        if ($faites.Count) { $accueil += ', "faites": [' + ($faites -join ', ') + ']' }
        [IO.File]::WriteAllText((Join-Path $dossier 'accueil.json'), ($accueil + '}'), $UTF8)
        $dit = @()
        if ($voixChoisie) { $dit += "parlera avec une voix $(if ($voixChoisie -eq 'denise') { 'de femme' } else { "d'homme" })" }
        if ($vousChoisi) { $dit += "vous $(if ($vousChoisi -eq 'true') { 'vouvoiera' } else { 'tutoiera' })" }
        if ($dit.Count) { Bon ("Jarvis " + ($dit -join ' et ') + ".") }
    }
    $fichierVille = Join-Path $dossier 'ville.txt'
    if ((Test-Path -LiteralPath $fichierVille) -or -not ("$ville$codePostal".Trim())) { return }
    try {
        $trouvee = Trouver-Ville $ville $codePostal
        if (-not $trouvee) { Attention "Ville « $("$ville $codePostal".Trim()) » introuvable : la météo sera celle de Paris. Plus tard, dis « Jarvis, ma ville est … » (avec le nom de votre ville)."; return }
        $ic = [Globalization.CultureInfo]::InvariantCulture
        $ligne = '{0};{1};{2}' -f ($trouvee.Nom -replace ';', ' '), $trouvee.Lat.ToString('0.####', $ic), $trouvee.Lon.ToString('0.####', $ic)
        [IO.File]::WriteAllText($fichierVille, $ligne + "`r`n", $UTF8)
        Bon "Ville de la météo : $($trouvee.Nom)$(if ($trouvee.Ou) { " ($($trouvee.Ou))" })."
        if ($trouvee.Note) { Attention $trouvee.Note }
    } catch { Attention "La ville n'a pas pu être vérifiée (pas de réponse du service) : la météo sera celle de Paris. Plus tard, dis « Jarvis, ma ville est … »." }
}

function Installer-Claude {
    if (Test-Path -LiteralPath $CLAUDE_EXE) { Bon "Claude Code déjà installé." }
    else {
        Dire "  Installation de Claude Code (programme officiel d'Anthropic, environ 370 Mo : plusieurs minutes)..."
        # Les messages (en anglais) de l'installation officielle vont dans le journal : ils parlent de « PATH », ce qui
        # inquiétait pour rien (Jarvis trouve Claude tout seul)
        $sortieClaude = Join-Path $TEMP 'claude-installation.txt'
        $p = Start-Process -FilePath powershell.exe -ArgumentList '-NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference=''SilentlyContinue''; irm https://claude.ai/install.ps1 | iex"' `
             -WindowStyle Hidden -PassThru -RedirectStandardOutput $sortieClaude -RedirectStandardError ($sortieClaude + '.err')
        Patienter $p
        foreach ($f in $sortieClaude, ($sortieClaude + '.err')) {
            Get-Content -LiteralPath $f -Encoding UTF8 -ErrorAction SilentlyContinue | ForEach-Object { Journal "claude | $_" }
        }
        if (-not (Test-Path -LiteralPath $CLAUDE_EXE)) {
            Attention "Claude Code n'a pas pu être installé. Jarvis fonctionnera avec les commandes immédiates. Vous pourrez réessayer en relançant ce fichier (« Ajouter Claude »)."
            return
        }
        Noter 'ClaudeInstalle'
        Bon "Claude Code installé."
    }
    if ($AUTO) { return }
    Connecter-Claude
}

function Raccourcis-Obsidian {
    $bureaux = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('CommonDesktopDirectory'),
                 (Join-Path $env:USERPROFILE 'OneDrive\Desktop'), (Join-Path $env:USERPROFILE 'OneDrive\Bureau')) |
               Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique
    @($bureaux | ForEach-Object { Get-ChildItem -LiteralPath $_ -Filter 'Obsidian*.lnk' -ErrorAction SilentlyContinue } | ForEach-Object { $_.FullName })
}

function Retirer-Raccourci-Obsidian {
    # pas de raccourci sur le Bureau : on n'y va pas fouiner ; un raccourci qui existait avant est gardé
    if ($null -eq $script:ObsidianAvant) { return }
    foreach ($lien in (Raccourcis-Obsidian)) {
        if ($script:ObsidianAvant -notcontains $lien) { Remove-Item -LiteralPath $lien -Force -ErrorAction SilentlyContinue }
    }
}

function Installer-Obsidian($dossier) {
    # 1.85 (TonyNio, 01/12/2026) : Obsidian, le carnet de notes de Jarvis, s'installe avec Jarvis, avant son premier
    # lancement. Au démarrage, Jarvis crée son coffre « Notes de Jarvis ». Gratuit (usage personnel), sans compte.
    # En cas d'échec, Jarvis réessaie tout seul plus tard (jarvis_obsidian_auto).
    $exe = Join-Path $env:LOCALAPPDATA 'Programs\Obsidian\Obsidian.exe'
    if (Test-Path -LiteralPath $exe) { Bon "Obsidian déjà installé."; return }
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        Attention "Obsidian est facultatif. Jarvis continue sans lui. Pour l'installer automatiquement, installez ou mettez à jour le Programme d'installation d'application (winget) depuis le Microsoft Store puis relancez Jarvis."
        return
    }
    $avant = @(Raccourcis-Obsidian)
    Dire "  Installation d'Obsidian, le carnet de notes de Jarvis (gratuit, une à trois minutes)..."
    $sortie = Join-Path $TEMP 'obsidian-installation.txt'
    try {
        $p = Start-Process -FilePath winget.exe -ArgumentList 'install','--id','Obsidian.Obsidian','-e','--silent','--scope','user',
             '--accept-package-agreements','--accept-source-agreements' -WindowStyle Hidden -PassThru -RedirectStandardOutput $sortie
        Patienter $p
        Get-Content -LiteralPath $sortie -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 5 | ForEach-Object { Journal "obsidian | $_" }
    } catch { Journal "Obsidian : $($_.Exception.Message)" }
    # sur un petit PC, Obsidian.exe arrive après la réponse de winget : on l'attend jusqu'à 3 minutes
    $fin = (Get-Date).AddMinutes(3)
    while (-not (Test-Path -LiteralPath $exe) -and (Get-Date) -lt $fin) { Start-Sleep -Milliseconds 500; Pomper }
    if (-not (Test-Path -LiteralPath $exe)) {
        Attention "Obsidian n'a pas pu être installé maintenant : Jarvis réessaiera tout seul plus tard."
        return
    }
    Noter 'ObsidianInstalle'
    $script:ObsidianAvant = $avant
    for ($i = 0; $i -lt 20; $i++) {                       # 2.23 (n° 1) : le raccourci arrive parfois plusieurs secondes après
        Start-Sleep -Milliseconds 500; Pomper
        if (@(Raccourcis-Obsidian | Where-Object { $avant -notcontains $_ }).Count) { break }
    }
    Retirer-Raccourci-Obsidian
    try {                                                 # Jarvis sait que c'est lui qui l'a installé
        $suivi = '{"etat": "installe", "essais": 0, "resultat": "ok (installateur)", "dernier": ' + [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() + '}'
        [IO.File]::WriteAllText((Join-Path $dossier 'obsidian_auto.json'), $suivi, $UTF8)
    } catch {}
    Bon "Obsidian installé."
}

function Claude-Connecte {
    # « claude auth status » répond en JSON ; on n'en garde que « connecté ou non » (rien n'est affiché ni gardé)
    $ErrorActionPreference = 'SilentlyContinue'
    if (-not (Test-Path -LiteralPath $CLAUDE_EXE)) { return $false }
    try { return [bool](((& $CLAUDE_EXE auth status 2>$null) | Out-String) | ConvertFrom-Json).loggedIn } catch { return $false }
}

function Connecter-Claude {
    if (Claude-Connecte) { Bon "Claude est déjà connecté à votre compte."; return }
    Dire ''
    Dire "  Dernière étape pour Claude : la connexion à votre compte Claude." 'White'
    Dire "    1. Votre navigateur va s'ouvrir sur la page de connexion de Claude."
    Dire "       Sur un PC neuf, il montre peut-être d'abord son propre écran d'accueil : passe-le"
    Dire "       (sur Microsoft Edge : « Commencer sans vos données »)."
    Dire "    2. Connectez-vous au compte Claude de votre abonnement, puis acceptez l'autorisation."
    Dire "    3. Reviens dans cette fenêtre : la suite se fait toute seule."
    Dire "  Les messages en anglais qui vont s'afficher viennent du programme de Claude : c'est normal."
    Dire "  Si le navigateur ne s'ouvre pas, copiez dans votre navigateur l'adresse qui va s'afficher."
    $ErrorActionPreference = 'Continue'
    if ($FEN) {
        $consigne = ("Dernière étape : la connexion à votre compte Claude.`n`n" +
            "1. Cliquez sur OK : votre navigateur s'ouvre sur la page de connexion de Claude (une petite fenêtre noire " +
            "de Claude s'ouvre aussi : laissez-la, elle se fermera toute seule).`n" +
            "2. Connectez-vous au compte de votre abonnement, puis acceptez l'autorisation.`n" +
            "3. Reviens ici : la suite se fait toute seule.")
        if (-not (Fenetre-Message $FEN.Form $consigne)) { [void][Windows.Forms.MessageBox]::Show($FEN.Form, $consigne, 'Installer Jarvis', 'OK', 'Information') }
        try { $p = Start-Process -FilePath $CLAUDE_EXE -ArgumentList 'auth','login','--claudeai' -PassThru; Patienter $p }
        catch { Journal "Connexion à Claude : $($_.Exception.Message)" }
    } else {
        Read-Host "  Appuie sur Entrée pour commencer" | Out-Null
        try { & $CLAUDE_EXE auth login --claudeai } catch { Journal "Connexion à Claude : $($_.Exception.Message)" }
    }
    try { $Host.UI.RawUI.WindowTitle = 'Installer Jarvis' } catch {}     # Claude renomme la fenêtre « claude »
    if (Claude-Connecte) { Bon "Claude est connecté à votre compte." }
    else { Attention "La connexion à Claude n'a pas abouti. Pour la refaire : relancez ce fichier et choisissez 3 (« Connecter Claude »)." }
}

function Essai-Python($env_py, $dossier, $instructions, $delai = 120) {
    # Lance un petit essai Python et attend au plus $delai secondes : l'installateur ne peut pas rester bloqué ici.
    # Renvoie ce que l'essai a affiché, ou $null s'il a échoué ou n'a pas fini à temps.
    $sortie = Join-Path $env:TEMP 'jarvis-essai.txt'
    $erreurs = Join-Path $env:TEMP 'jarvis-essai-erreurs.txt'
    try {
        $p = Start-Process -FilePath $env_py -ArgumentList ('-c "' + $instructions + '"') -WorkingDirectory $dossier -WindowStyle Hidden -PassThru -RedirectStandardOutput $sortie -RedirectStandardError $erreurs
        $null = $p.Handle                 # sans cela, Windows PowerShell ne renvoie pas le code de fin du programme
        $limite = (Get-Date).AddSeconds($delai)
        while (-not $p.WaitForExit(200) -and (Get-Date) -lt $limite) { Pomper }
        if (-not $p.HasExited) { try { $p.Kill() } catch {}; Journal "Essai trop long : $instructions"; return $null }
        if ($p.ExitCode -ne 0) { Journal ("Essai en échec : $instructions | " + ((Get-Content -LiteralPath $erreurs -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 2) -join ' ')); return $null }
        $texte = (Get-Content -LiteralPath $sortie -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 1)
        if ($texte) { return "$texte" } else { return 'ok' }
    } catch { Journal "Essai impossible : $($_.Exception.Message)"; return $null }
}

function Verifier-Modules($env_py, $dossier) {
    # Charge les modules un par un en affichant l'avancée. La toute première fois, le chargement peut prendre
    # plusieurs minutes sans occuper le processeur (mesuré sur un Windows 11 neuf : 4 min, dont 130 s pour « av ») ;
    # les protections de Windows examinent sans doute chaque nouveau fichier. Ce n'est pas une panne.
    $modules = 'numpy','sounddevice','vosk','pygame','psutil','pycaw.pycaw','av','edge_tts','faster_whisper','jarvis_config'
    $script = Join-Path $env:TEMP 'jarvis-essai-modules.py'
    $sortie = Join-Path $env:TEMP 'jarvis-essai-modules.txt'
    $erreurs = Join-Path $env:TEMP 'jarvis-essai-modules-erreurs.txt'
    $code = "import ctypes, os, sys, time`nk = ctypes.windll.kernel32`nk.SetErrorMode(k.GetErrorMode() | 0x8001)`nos.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'`nsys.path.insert(0, os.getcwd())`nfor nom in ['" + ($modules -join "','") + "']:`n" +
            "    debut = time.time()`n    try:`n        __import__(nom)`n        print('OK', nom, round(time.time() - debut, 1), flush=True)`n" +
            "    except BaseException as e:`n        fichier = getattr(e, 'path', None) or ''`n        t = e.__traceback__`n        while t is not None and t.tb_next is not None:`n            t = t.tb_next`n        if not fichier and t is not None:`n            for v in list(t.tb_frame.f_locals.values()):`n                if isinstance(v, str) and v.lower().endswith(('.dll', '.pyd')): fichier = v`n        print('ECHEC', nom, type(e).__name__, str(e).replace(chr(10), ' ')[:300], fichier, flush=True)`n"
    [IO.File]::WriteAllText($script, $code, $UTF8)
    Remove-Item -LiteralPath $sortie, $erreurs -Force -ErrorAction SilentlyContinue
    $debut = Get-Date
    $lignes = @()
    $fini = $false
    try {
        $p = Start-Process -FilePath $env_py -ArgumentList ('"' + $script + '"') -WorkingDirectory $dossier -WindowStyle Hidden -PassThru -RedirectStandardOutput $sortie -RedirectStandardError $erreurs
        $null = $p.Handle
        $vus = -1
        while ($true) {
            $fini = $p.WaitForExit(1000)
            Pomper
            # Seules les lignes « OK ... » ou « ECHEC ... » comptent (certains modules écrivent leur propre message)
            $lignes = @(Get-Content -LiteralPath $sortie -Encoding UTF8 -ErrorAction SilentlyContinue | Where-Object { $_ -match '^(OK|ECHEC) ' })
            if ($lignes.Count -ne $vus) {
                $vus = $lignes.Count
                Write-Host ("`r  Modules vérifiés : {0} sur {1}..." -f $vus, $modules.Count) -NoNewline
                if ($FEN) { try { $FEN.Detail.Text = ("Vérification : {0} modules sur {1}..." -f $vus, $modules.Count) } catch {} }
            }
            if ($fini -or ((Get-Date) - $debut).TotalSeconds -gt 900) { break }
        }
        Write-Host ''
        if (-not $fini) { try { $p.Kill() } catch {} }
    } catch { Write-Host ''; Journal "Vérification des modules impossible : $($_.Exception.Message)" }
    $duree = [int]((Get-Date) - $debut).TotalSeconds
    foreach ($l in $lignes) { Journal "Module : $l" }
    $echecs = @($lignes | Where-Object { $_ -like 'ECHEC *' })
    $whisper = @($echecs | Where-Object { $_ -like 'ECHEC faster_whisper *' })
    $autres = @($echecs | Where-Object { $_ -notlike 'ECHEC faster_whisper *' })
    if ($lignes.Count -lt $modules.Count) {
        $dernier = if ($lignes.Count) { ($lignes[-1] -split ' ')[1] } else { 'aucun' }
        Journal "Vérification des modules interrompue après $duree s (dernier module : $dernier). Erreurs : $((Get-Content -LiteralPath $erreurs -Encoding UTF8 -ErrorAction SilentlyContinue | Select-Object -Last 3) -join ' ')"
        if ($fini) { Attention "La vérification des modules s'est arrêtée en cours de route : relancez ce fichier et choisissez 1 (mettre à jour ou réparer)." }
        else {
            Attention "La vérification des modules n'est pas finie au bout de 15 minutes. Ce n'est pas forcément une panne"
            Attention "(Windows examine peut-être encore les nouveaux fichiers). Si Jarvis ne démarre pas, relancez ce fichier et choisissez 1."
        }
        return
    }
    if ($autres.Count) {
        $noms = ($autres | ForEach-Object { ($_ -split ' ')[1] }) -join ', '
        Attention "Module de Jarvis qui ne se charge pas : $noms. Relancez ce fichier et choisissez 1 (mettre à jour ou réparer)."
    } else { Bon "Les modules de Jarvis se chargent." }
    if ($whisper.Count) {
        if (($whisper -join ' ') -match '4551|contr.le d.application|application control') {
            Attention "Reconnaissance précise (Whisper) indisponible : Windows (Contrôle intelligent des applications) bloque un de ses fichiers."
            Attention "Jarvis utilisera la reconnaissance simple : les commandes courantes (heure, météo, minuteur) marchent, les phrases libres seront moins bien comprises."
        } else { Attention "Reconnaissance précise (Whisper) indisponible : il manque sans doute les composants Microsoft Visual C++. Jarvis utilisera la reconnaissance simple." }
    }
    else { Bon "Reconnaissance précise (Whisper) disponible." }
    if ($duree -ge 60) {
        Dire ("  Cette première vérification a pris {0} min {1:00} s. C'est normal sur un PC neuf : les protections de Windows" -f [int][Math]::Floor($duree / 60), ($duree % 60))
        Dire "  examinent sans doute chaque nouveau fichier la première fois. Les lancements suivants de Jarvis sont bien plus rapides."
    }
}

function Verifier($dossier, $env_py) {
    Titre "Vérifications"
    Dire "  Quelques essais (une à deux minutes en général ; plus longtemps sur un PC lent, la première fois)..."
    Verifier-Modules $env_py $dossier
    if (Test-Path -LiteralPath (Join-Path $dossier 'requirements-ps5.txt')) {
        if (Essai-Python $env_py $dossier "import jarvis_ps5; jarvis_ps5.preparer_netifaces(); import pyremoteplay, pyremoteplay.profile, pyremoteplay.ddp; print('ok')" 120) {
            Bon "Pilotage de la PlayStation 5 disponible (à relier une fois : « Jarvis, relie la PS5 »)."
        } else { Attention "Pilotage de la PlayStation 5 indisponible : Jarvis dira seulement si elle est allumée." }
    }
    $micro = Essai-Python $env_py $dossier "import sounddevice as sd; n = sd.query_devices(kind='input')['name']; l = [d['name'] for d in sd.query_devices() if d['max_input_channels'] > 0 and len(d['name']) > len(n) and d['name'].startswith(n)]; print(max(l, key=len) if l else n)" 60
    if ($micro) { Bon "Micro détecté : $micro" }
    else { Attention "Aucun micro détecté. Jarvis en a besoin pour vous entendre : branchez un micro, puis relancez Jarvis." }
    if (-not $env:JARVIS_SANS_VOIX) {
        if (Essai-Python $env_py $dossier "import jarvis_voix; jarvis_voix.speak('Bonjour. Je suis Jarvis. Tout est en place.')" 60) { Bon "Voix : vous devriez avoir entendu Jarvis." }
        else { Attention "La voix n'a pas pu être testée (pas de haut-parleur ou pas d'Internet)." }
    }
}

function Ranger-Installateur($dossier) {
    # Range une copie de l'installateur dans le dossier de Jarvis, pour mettre à jour, réparer ou désinstaller plus tard.
    # Si c'est la version .exe (avec l'icône du réacteur) qui a été lancée, c'est elle qui est rangée.
    $nom = 'Installer-Jarvis.bat'
    try {
        $source = $env:JARVIS_FICHIER
        if ($env:JARVIS_LANCEUR -and (Test-Path -LiteralPath $env:JARVIS_LANCEUR)) { $source = $env:JARVIS_LANCEUR; $nom = 'Installer-Jarvis.exe' }
        if ($source -and (Test-Path -LiteralPath $source)) {
            $cible = Join-Path $dossier $nom
            if ([IO.Path]::GetFullPath($source) -ne [IO.Path]::GetFullPath($cible)) {
                Copy-Item -LiteralPath $source -Destination $cible -Force
                Unblock-File -LiteralPath $cible -ErrorAction SilentlyContinue   # déjà accepté une fois : Windows ne le redemandera pas
            }
            if ($nom -like '*.exe') { Remove-Item -LiteralPath (Join-Path $dossier 'Installer-Jarvis.bat') -Force -ErrorAction SilentlyContinue }
        }
    } catch { Journal "Copie de l'installateur impossible : $($_.Exception.Message)" }
    return $nom
}

function Supprimer-Apres($chemins, $dossierFinal) {
    # L'installateur lancé depuis le dossier de Jarvis ne peut pas s'effacer pendant qu'il tourne :
    # un petit programme caché attend que cette fenêtre soit fermée, puis le supprime (et le dossier, s'il le faut).
    $parent = (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId
    $liste = ($chemins | ForEach-Object { "'" + $_.Replace("'", "''") + "'" }) -join ','
    $final = if ($dossierFinal) { "'" + $dossierFinal.Replace("'", "''") + "'" } else { '$null' }
    $commande = "Wait-Process -Id $parent -ErrorAction SilentlyContinue; " +
                "foreach (`$f in @($liste)) { for (`$i = 0; `$i -lt 60 -and (Test-Path -LiteralPath `$f); `$i++) { Start-Sleep 1; Remove-Item -LiteralPath `$f -Force -ErrorAction SilentlyContinue } }; " +
                "`$d = $final; if (`$d -and (Test-Path -LiteralPath `$d)) { Remove-Item -LiteralPath `$d -Recurse -Force -ErrorAction SilentlyContinue }"
    $code = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($commande))
    Start-Process powershell.exe -WindowStyle Hidden -ArgumentList "-NoProfile -ExecutionPolicy Bypass -EncodedCommand $code"
}

# ---------- Les trois actions ----------
function Autoriser-Tablettes {
    # Ouvre au pare-feu de Windows le port de Jarvis, pour les tablettes du réseau de la maison seulement.
    $nom = 'Jarvis - tablettes'
    try { & netsh.exe advfirewall firewall show rule name="$nom" | Out-Null } catch {}
    if ($LASTEXITCODE -eq 0) { return }
    if ($AUTO) { return }                          # mise à jour automatique : personne pour répondre à Windows
    Titre "Tablettes"
    Dire "  Pour que les tablettes de la maison puissent joindre Jarvis, Windows va demander une autorisation : cliquez sur le bouton « Oui » (Entrée seule répondrait « Non »)." 'Green' $true
    $regle = 'advfirewall firewall add rule name="' + $nom + '" dir=in action=allow protocol=TCP localport=47826 ' +
             'remoteip=LocalSubnet,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16 profile=any'
    try {
        $p = Start-Process -FilePath netsh.exe -ArgumentList $regle -Verb RunAs -WindowStyle Hidden -Wait -PassThru
        if ($p.ExitCode -eq 0) { Bon "Pare-feu : les tablettes de la maison peuvent joindre Jarvis." }
        else { Attention "Le pare-feu n'a pas été réglé. Plus tard, dis « Jarvis, autorise les tablettes »." }
    } catch {
        Attention "Autorisation refusée : les tablettes ne pourront pas joindre Jarvis. Plus tard, dis « Jarvis, autorise les tablettes »."
    }
}

function Installer($dossierExistant) {
    $maj = [bool]$dossierExistant
    Titre $(if ($maj) { "Mise à jour de Jarvis" } else { "Installation de Jarvis" })

    # 1. Le PC convient-il ?
    $os = [Environment]::OSVersion.Version
    if (-not [Environment]::Is64BitOperatingSystem) { Echec "Jarvis demande un Windows 64 bits." }
    if ($os.Build -lt 22000) { Attention "Jarvis est prévu pour Windows 11. Sur ce Windows, certaines fonctions peuvent ne pas marcher." }
    if (-not (Get-Command curl.exe -ErrorAction SilentlyContinue)) { Echec "L'outil de téléchargement de Windows (curl) est introuvable." }
    Controle-Applications
    if (-not $env:JARVIS_SOURCE) {
        & curl.exe -sS -I --connect-timeout 15 -o NUL "https://github.com/$DEPOT"
        if ($LASTEXITCODE -ne 0) { Echec "Pas de connexion à Internet (GitHub injoignable). Connectez le PC, puis relancez l'installateur." }
    }

    if ($maj) {
        $dossier = $dossierExistant
        Dire "  Jarvis $(Version-Installee $dossier) est installé dans $dossier."
        Dire "  La mise à jour remplace le programme. Vos réglages, votre mémoire et vos rappels sont conservés."
        if (-not (OuiNon "Mettre Jarvis à jour maintenant ?" $true 'JARVIS_OK')) { Dire "  Rien n'a été modifié."; return }
        $avecClaude = Test-Path -LiteralPath $CLAUDE_EXE
        $prenom = ''; $ville = ''; $codePostal = ''; $voix = ''; $vous = ''; $auDemarrage = Test-Path -LiteralPath (Chemins-Raccourcis).Demarrage
    } else {
        $gardesVus = Fichiers-Gardes
        if ((Fenetre-Possible) -and -not (Fenetre-Questions $gardesVus)) { Dire "  Installation annulée : rien n'a été installé."; return }
        Dire "  Bienvenue. Trois petites questions (votre prénom, votre ville, et Claude), puis l'installation se fait toute seule."
        $lent = PC-Modeste
        if ($lent) { if (Fenetre-Possible) { Journal $lent } else { Attention $lent } }
        Dire ''
        # Fichiers personnels gardés lors d'une désinstallation (dossier ou copie compressée sur le Bureau)
        $gardes = Fichiers-Gardes
        $reprendre = $false
        if ($gardes) {
            Dire "  Des fichiers personnels d'une ancienne installation de Jarvis ont été trouvés :" 'White'
            Dire "    $gardes"
            $reprendre = OuiNon "Les reprendre (vos réglages, les profils et les voix, la mémoire, les rappels, les notes) ?" (-not $AUTO) 'JARVIS_REPRENDRE'
            Dire ''
        }
        $prenom = ''
        if (-not $reprendre) { $prenom = Demander-Prenom }
        # La ville, pour la météo (sinon Paris). Le dossier et le démarrage avec Windows restent ceux par défaut.
        $ville = Demander "Votre ville, pour la météo (ou Entrée seule pour la donner plus tard)" '' 'JARVIS_VILLE'
        $codePostal = Demander "Votre code postal, pour trouver la bonne ville (ou Entrée seule)" '' 'JARVIS_CP'
        $voix = Demander "La voix de Jarvis : tapez h (voix d'homme) ou f (voix de femme), ou Entrée seule pour choisir plus tard" '' 'JARVIS_VOIX'
        $vous = Demander "Jarvis vous tutoie ou vous vouvoie ? Tapez t (tutoie) ou v (vouvoie), ou Entrée seule pour choisir plus tard" '' 'JARVIS_VOUS'
        $dossier = if ($env:JARVIS_DOSSIER) { $env:JARVIS_DOSSIER } else { 'C:\Jarvis' }
        $dossier = [IO.Path]::GetFullPath($dossier.Trim('"'))
        $aPart = Donnees-D-Un-Autre-Compte $dossier
        if (-not $env:JARVIS_DOSSIER -and -not $aPart) {
            try {
                $aPart = (Test-Path -LiteralPath $dossier -ErrorAction Stop) -and (Get-ChildItem -LiteralPath $dossier -Force -ErrorAction Stop | Select-Object -First 1) -and -not (Test-Path -LiteralPath (Join-Path $dossier 'jarvis_gardien.py') -ErrorAction Stop)
            } catch { $aPart = $true }
        }
        if ($aPart) {
            if ($env:JARVIS_DOSSIER) { Echec "Le dossier $dossier appartient à un autre compte Windows ou ne peut pas être vérifié. Choisissez un autre dossier." }
            $dossier = Join-Path $env:LOCALAPPDATA 'Jarvis'
            if (Donnees-D-Un-Autre-Compte $dossier) { Echec "Impossible de vérifier le propriétaire du dossier $dossier. Rien n'a été remplacé." }
            Dire "  Le dossier habituel est déjà utilisé ou inaccessible. Votre Jarvis sera installé à part, avec ses propres réglages."
        }
        $auDemarrage = $env:JARVIS_DEMARRAGE -notin 'n','non','0'
        Dire ''
        Dire "  Pour que Jarvis soit entièrement gratuit, connectez Gemini, un assistant IA gratuit mais limité : un guide s'ouvrira"
        Dire "  juste après l'installation. Claude, lui, est payant (l'abonnement Pro est nécessaire pour tout son potentiel)."
        Dire ''
        Dire "  Sans abonnement, Jarvis répond seul à ses commandes immédiates : l'heure, la météo, les minuteurs et les rappels,"
        Dire "  la musique, les fenêtres et les applications du PC."
        Dire "  Avec un abonnement Claude (Pro ou supérieur), il fait beaucoup plus : de vraies conversations, des réponses à"
        Dire "  toutes vos questions, et tout ce qui demande de réfléchir, de rédiger ou de chercher sur Internet."
        Dire "  Sans cet abonnement, vous aurez donc accès à moins de fonctionnalités de Jarvis." 'White'
        Dire "  Vous pourrez le relier plus tard, quand vous voudrez, en relançant cet installateur."
        $avecClaude = OuiNon "Avez-vous un abonnement Claude et voulez-vous l'utiliser avec Jarvis ?" $false 'JARVIS_CLAUDE'
        # « maison » et « invitations » : rangés là par Jarvis lui-même quand ce compte utilisait le programme d'un autre (2.24)
        if ((Test-Path -LiteralPath $dossier) -and (Get-ChildItem -LiteralPath $dossier -Force | Where-Object { $_.Name -notin 'maison', 'invitations' } | Select-Object -First 1) -and -not (Test-Path -LiteralPath (Join-Path $dossier 'jarvis_gardien.py'))) {
            Echec "Le dossier $dossier existe déjà et contient autre chose. Choisissez un dossier vide ou nouveau."
        }
        $libre = (Get-PSDrive -Name ([IO.Path]::GetPathRoot($dossier).Substring(0, 1))).Free
        if ($libre -lt 3GB) { Echec ("Il faut environ 3 Go libres sur le disque ; il n'y en a que {0:N1}." -f ($libre / 1GB)) }
    }

    # 2. Annoncer, puis attendre l'accord
    $python = Python-314
    if (-not $maj) {
        Titre "Ce qui va être installé"
        Dire "  - Jarvis, dans $dossier"
        if (-not $python) { Dire "  - Python $PYTHON_VER (depuis python.org), dans votre dossier personnel" }
        if (-not (VC-Present)) { Dire "  - Les composants Microsoft Visual C++ (depuis microsoft.com) : Windows demandera votre autorisation, cliquez sur le bouton « Oui »" 'Green' $true }
        Dire "  - Les modules Python de Jarvis, dans son propre dossier (environ 600 Mo), y compris ceux de la PlayStation 5"
        Dire "  - Le modèle de reconnaissance vocale Vosk (environ 40 Mo) et celui qui reconnaît qui parle (environ 13 Mo)"
        if ($avecClaude -and -not (Test-Path -LiteralPath $CLAUDE_EXE)) { Dire "  - Claude Code (depuis claude.ai, environ 370 Mo)" }
        Dire "  - Un raccourci « Jarvis » sur le Bureau$(if ($auDemarrage) { ' et au démarrage de Windows' })"
        Dire "  Au premier lancement, Jarvis téléchargera aussi ses modèles vocaux : Whisper (environ 150 Mo), puis Parakeet, sa meilleure écoute (environ 640 Mo), en arrière-plan. Jarvis marche déjà pendant ce temps."
        Dire ''
        if (-not (OuiNon "Lancer l'installation ?" $true 'JARVIS_OK')) { Dire "  Installation annulée : rien n'a été installé."; return }
    }
    New-Item -ItemType Directory -Path $TEMP -Force | Out-Null
    # étapes de la fenêtre : Python, Jarvis, (Claude), Raccourcis ; « terminée » vient après
    Fenetre-Progression $(if ($maj) { 'Mise à jour de Jarvis' } else { 'Installation de Jarvis' }) $(if ($avecClaude -and -not $maj) { 4 } else { 3 })
    $pret = Preparer-Programme $dossier          # téléchargé et vérifié AVANT d'arrêter Jarvis : un refus ne casse rien
    if (Installation-D-Un-Autre $dossier -enregistre $maj) { Echec "Le propriétaire de ce dossier ne peut pas être confirmé. Installation interrompue." }
    Arreter-Jarvis $dossier

    # 3. Python
    Titre "Python"
    if ($python) { Bon "Python 3.14 déjà présent." }
    else {
        $programme = Join-Path $TEMP "python-$PYTHON_VER-amd64.exe"
        Telecharger $PYTHON_URL $programme "Python $PYTHON_VER (environ 30 Mo)"
        Dire "  Installation de Python (une à deux minutes)..."
        $p = Start-Process -FilePath $programme -ArgumentList '/quiet','InstallAllUsers=0','PrependPath=0','Include_launcher=0','Include_test=0','Include_doc=0' -PassThru
        Patienter-Longtemps $p "Python s'installe"
        $python = Python-314
        if (-not $python) { Echec "Python n'a pas pu être installé (code $($p.ExitCode)). Installez Python 3.14 depuis https://www.python.org/downloads/ puis relancez l'installateur." }
        Noter 'PythonInstalle'
        Bon "Python $PYTHON_VER installé."
    }

    Installer-VC

    # 4 à 7. Jarvis, ses modules, le modèle vocal, les réglages
    Titre "Jarvis"
    $ancienneVersion = if ($maj) { Version-Installee $dossier } else { '' }
    Copier-Programme $dossier $pret
    # 2.0 : une mise à jour faite en relançant l'installateur (et non par « Jarvis, mets-toi à jour ») est annoncée
    # aussi au démarrage (« Mise à jour terminée... » et la phrase de la nouvelle version) : même suivi que jarvis_maj.
    $suivi = Join-Path $dossier 'mise_a_jour.json'
    $nouvelleVersion = Version-Installee $dossier
    if ($maj -and $ancienneVersion -and $ancienneVersion -ne '?' -and $ancienneVersion -ne $nouvelleVersion -and -not (Test-Path -LiteralPath $suivi)) {
        try {
            $texteSuivi = (@{ depuis = $ancienneVersion; vers = $nouvelleVersion; quand = (Get-Date -Format 'dd/MM/yyyy HH:mm') } | ConvertTo-Json -Compress)
            [IO.File]::WriteAllText($suivi, $texteSuivi, $UTF8)
        } catch { Journal "Suivi de la mise à jour non écrit : $($_.Exception.Message)" }
    }
    $env_py = Installer-Modules $dossier $python
    Installer-Vosk $dossier
    Installer-Vosk-Voix $dossier
    if (-not $maj -and $reprendre) {
        Reprendre-Fichiers $gardes $dossier
        if (-not (Test-Path -LiteralPath (Join-Path $dossier 'config.json'))) { $prenom = Demander-Prenom }
    }
    Ecrire-Reglages $dossier $prenom $ville $codePostal $voix $vous
    if (-not $maj -and $REPONSES.ContainsKey('JARVIS_RAPPORT')) { Ecrire-Rapport $dossier $REPONSES['JARVIS_RAPPORT'] }
    if (-not $maj -and -not $avecClaude -and -not (Test-Path -LiteralPath $CLAUDE_EXE)) { Ecrire-Repere-Gemini $dossier }

    Installer-Obsidian $dossier

    # 8. Claude
    if ($avecClaude -and -not $maj) { Titre "Claude"; Installer-Claude }

    # 9. Raccourcis et repère d'installation
    Titre "Raccourcis"
    $pythonw = Join-Path $dossier 'python-env\Scripts\pythonw.exe'
    $liens = Chemins-Raccourcis
    Raccourci (Join-Path $dossier 'Jarvis.lnk') $pythonw $dossier
    Raccourci $liens.Bureau $pythonw $dossier
    if ($auDemarrage) { Raccourci $liens.Demarrage $pythonw $dossier }
    if (-not (Test-Path -Path $CLE)) { New-Item -Path $CLE -Force | Out-Null }     # sans effacer ce qui y est déjà noté
    Set-ItemProperty -Path $CLE -Name Dossier -Value $dossier
    Set-ItemProperty -Path $CLE -Name Version -Value (Version-Installee $dossier)
    $fichierInstallateur = Ranger-Installateur $dossier
    $nomInstallateur = if ($fichierInstallateur -like '*.exe') { "« Installer-Jarvis » (l'icône du réacteur)" } else { "« Installer-Jarvis.bat »" }
    Bon "Raccourci « Jarvis » créé sur le Bureau$(if ($auDemarrage) { ' et au démarrage de Windows' })."

    # 9 bis. Pare-feu : une seule autorisation de Windows, pour les tablettes de la maison
    Autoriser-Tablettes

    # 10. Essais, puis lancement
    Verifier $dossier $env_py
    Titre $(if ($maj) { "Mise à jour terminée" } else { "Installation terminée" })
    Dire "  Jarvis $(Version-Installee $dossier) est installé dans $dossier." 'White'
    if (-not (Test-Path -LiteralPath $CLAUDE_EXE)) {
        Dire ''
        Dire "  Claude n'est pas installé : Jarvis répond aux commandes immédiates (heure, météo, minuteurs, fenêtres, musique)." 'White'
        Dire "  Pour un assistant IA gratuit (mais limité), dis « Jarvis, branche Gemini » : il vous guide pas à pas." 'White'
        Dire "  Pour ajouter Claude plus tard, et lui poser toutes vos questions :"
        Dire "    1. Prends un abonnement Claude (Pro ou supérieur) sur https://claude.ai"
        Dire "    2. Dis « Jarvis, ouvre les réglages », allez dans l'onglet « Assistants », cliquez sur « Installer Claude »,"
        Dire "       puis sur « Connecter mon compte »."
        Dire "    Autre façon : double-cliquez sur le fichier $nomInstallateur (une copie est rangée dans $dossier)"
        Dire "    et choisissez « Ajouter Claude »."
        Dire ''
    } elseif (-not $AUTO -and -not (Claude-Connecte)) {
        Dire ''
        Dire "  Claude est installé mais pas connecté à votre compte : dis « Jarvis, ouvre les réglages », allez dans l'onglet" 'White'
        Dire "  « Assistants » et cliquez sur « Connecter mon compte ». Autre façon : double-cliquez sur $nomInstallateur" 'White'
        Dire "  (une copie est rangée dans $dossier) et choisissez « Connecter Claude à mon compte »." 'White'
        Dire ''
    }
    Dire ''
    Dire '  ------------------------------------------------------------' 'Cyan'
    Dire '   À RETENIR' 'Cyan'
    Dire '  ------------------------------------------------------------' 'Cyan'
    Dire "   Lui parler : dis « Jarvis », attends le bip, puis ta demande. Exemple : « Jarvis, quelle heure est-il ? »" 'White'
    if (-not (Test-Path -LiteralPath (Join-Path $dossier 'ville.txt'))) {
        Dire "   La météo de chez vous : dites-lui une fois « Jarvis, ma ville est Toulouse » (avec le nom de votre ville)."
    }
    Dire "   Ses réglages : dis « Jarvis, ouvre les réglages ». Vous y choisissez aussi s'il se lance avec Windows (onglet Système)."
    Dire "   L'arrêter : clic droit sur le réacteur."
    Dire "   Le mettre à jour : dis « Jarvis, mets-toi à jour », ou relancez ce fichier."
    Dire "   Le désinstaller : dans ses réglages, onglet « À propos », bouton « Désinstaller Jarvis » (ou relancez ce fichier)." 'White'
    Dire "   Tout ce qui a été installé pour lui est alors retiré, après votre confirmation, et Windows revient comme avant."
    Dire "   Une copie de cet installateur est rangée dans $dossier (touche Windows + R, tapez $dossier, puis Entrée)."
    Dire '  ------------------------------------------------------------' 'Cyan'
    if (-not $env:JARVIS_SANS_LANCEMENT) {
        Start-Process -FilePath (Join-Path $dossier 'Jarvis.lnk')
        Retirer-Raccourci-Obsidian
        if (-not $AUTO -and -not $maj) {                  # 2.23 (n° 2) : le premier jour, seulement « Premiers pas » ; l'invitation attend le lendemain
            try { [IO.File]::WriteAllText((Join-Path $dossier 'invitation_discord.flag'), '1', $UTF8) } catch {}
        }
        Dire "  Jarvis démarre (le premier lancement prend une minute ou deux : il prépare sa reconnaissance vocale)." 'Green'
    }
    try { Copy-Item -LiteralPath $JOURNAL -Destination (Join-Path $dossier 'installation.log') -Force } catch {}
    if ($FEN) {                             # la fenêtre attend : on lit « À RETENIR », puis Terminer
        Fenetre-Fin $(if ($maj) { 'Mise à jour terminée !' } else { 'Installation terminée !' })
        $script:FERMER = $true
    } elseif (-not $AUTO) {                 # la console attend aussi, pour qu'on puisse lire « À RETENIR »
        Dire ''
        Read-Host "  Appuie sur Entrée pour fermer cette fenêtre" | Out-Null
        $script:FERMER = $true
    }
}

function Desinstaller($dossier) {
    Titre "Désinstallation de Jarvis"
    Dire "  Jarvis est installé dans $dossier."
    # La désinstallation complète se fait dans la fenêtre de Jarvis (jarvis_desinstaller.py) : elle demande quoi faire
    # des fichiers personnels, montre tout ce qui sera retiré (Python et Claude Code compris, s'ils ont été installés
    # pour Jarvis) et attend le mot « confirmer ». Sans elle (ancienne version, essais automatiques) : méthode simple.
    $fenetre = Join-Path $dossier 'jarvis_desinstaller.py'
    $pythonw = Join-Path $dossier 'python-env\Scripts\pythonw.exe'
    if (-not $AUTO -and (Test-Path -LiteralPath $fenetre) -and (Test-Path -LiteralPath $pythonw)) {
        Dire "  La fenêtre de désinstallation de Jarvis s'ouvre : suivez ses indications." 'White'
        Dire "  Elle vous demande si vous voulez garder vos fichiers personnels, puis une dernière confirmation."
        Dire "  Rien n'est supprimé avant cette confirmation. Cette fenêtre noire va se fermer toute seule."
        Start-Process -FilePath $pythonw -ArgumentList ('"' + $fenetre + '"') -WorkingDirectory $env:TEMP
        Start-Sleep -Seconds 6
        $script:FERMER = $true
        return
    }
    if (-not (OuiNon "Désinstaller Jarvis de ce PC ?" $false 'JARVIS_OK')) { Dire "  Rien n'a été modifié."; return }
    $garder = -not (OuiNon "Supprimer aussi vos réglages, sa mémoire, vos rappels et vos notes ?" $false 'JARVIS_TOUT_SUPPRIMER')
    # Garde-fou : on ne supprime qu'un vrai dossier de Jarvis, jamais un disque ni le dossier personnel
    $complet = [IO.Path]::GetFullPath($dossier).TrimEnd('\')
    if ($complet.Length -le 3 -or $complet -eq $env:USERPROFILE.TrimEnd('\') -or -not (Test-Path -LiteralPath (Join-Path $complet 'jarvis_gardien.py'))) {
        Echec "Par sécurité, le dossier $complet n'est pas supprimé automatiquement."
    }
    if (Installation-D-Un-Autre $dossier) { Echec "Le propriétaire de ce dossier ne peut pas être confirmé. Désinstallation interrompue." }
    Arreter-Jarvis $dossier
    $liens = Chemins-Raccourcis
    foreach ($lien in $liens.Bureau, $liens.Demarrage) { if (Test-Path -LiteralPath $lien) { Remove-Item -LiteralPath $lien -Force } }
    # L'installateur en cours d'utilisation, s'il est rangé dans le dossier, sera effacé après la fermeture de la fenêtre
    $plusTard = @(@($env:JARVIS_LANCEUR, $env:JARVIS_FICHIER) | Where-Object {
        $_ -and (Test-Path -LiteralPath $_) -and ([IO.Path]::GetFullPath($_)).StartsWith($complet + '\', [StringComparison]::OrdinalIgnoreCase) } |
        ForEach-Object { [IO.Path]::GetFullPath($_) })
    Set-Location $env:TEMP
    $restes = 0
    Get-ChildItem -LiteralPath $complet -Force | Where-Object { -not (($garder -and $_.Name -in $PERSONNELS) -or $_.FullName -in $plusTard) } | ForEach-Object {
        try { Remove-Item -LiteralPath $_.FullName -Recurse -Force -ErrorAction Stop } catch { $restes++; Journal "Non supprimé : $($_.TargetObject)" }
    }
    if ($plusTard.Count) { Supprimer-Apres $plusTard $(if ($garder) { $null } else { $complet }) }
    elseif (-not $garder) { Remove-Item -LiteralPath $complet -Recurse -Force -ErrorAction SilentlyContinue }
    if ($restes) { Attention "Certains fichiers n'ont pas pu être supprimés (voir le journal) : supprime le dossier $complet à la main." }
    elseif ($garder) { Bon "Jarvis est désinstallé. Vos réglages et sa mémoire sont gardés dans $complet." }
    else { Bon "Jarvis et toutes ses données sont supprimés." }
    if ($plusTard.Count) { Dire "  Le fichier de l'installateur, encore ouvert, s'effacera tout seul quand vous fermerez cette fenêtre." }
    Remove-Item -Path $CLE -Recurse -Force -ErrorAction SilentlyContinue
    Dire "  Python et Claude Code ne sont pas désinstallés : d'autres programmes peuvent s'en servir."
    Dire "  Pour les retirer : Paramètres de Windows, Applications, Applications installées."
}

function Ajouter-Claude($dossier) {
    $installe = Test-Path -LiteralPath $CLAUDE_EXE
    Titre $(if ($installe) { "Connexion de Claude" } else { "Ajout de Claude" })
    Dire "  Claude Code permet à Jarvis de répondre aux questions libres. Il demande un abonnement Claude (Pro ou supérieur)."
    if (-not (OuiNon $(if ($installe) { "Connecter Claude à votre compte maintenant ?" } else { "Installer Claude Code maintenant ?" }) $true 'JARVIS_OK')) { Dire "  Rien n'a été modifié."; return }
    New-Item -ItemType Directory -Path $TEMP -Force | Out-Null
    Installer-Claude
    if (Test-Path -LiteralPath $CLAUDE_EXE) {
        Arreter-Jarvis $dossier
        if (-not $env:JARVIS_SANS_LANCEMENT) { Start-Process -FilePath (Join-Path $dossier 'Jarvis.lnk') }
        Bon "Jarvis redémarre avec Claude."
    }
}

# ---------- Déroulement ----------
$code = 0
try {
    Journal "===== Installateur $VERSION_INSTALLATEUR ====="
    Write-Host ''
    Write-Host '  ============================================================' -ForegroundColor Cyan
    Write-Host '   JARVIS, assistant vocal en français pour Windows 11' -ForegroundColor Cyan
    Write-Host "   Installateur $VERSION_INSTALLATEUR   (version alpha, en cours de développement)" -ForegroundColor Cyan
    Write-Host '  ============================================================' -ForegroundColor Cyan
    $existant = Dossier-Installe
    if ($existant -and (Installation-D-Un-Autre $existant)) {
        # jamais mis à jour ni désinstallé d'ici : ce serait toucher au programme et aux données d'une autre personne
        if ($AUTO) { Echec "Ce Jarvis appartient à un autre compte Windows de ce PC ou son propriétaire est inconnu. Rien n'a été modifié." }
        Dire "  Le Jarvis installé dans $existant appartient à un autre compte Windows ou ne peut pas être vérifié. Il restera intact." 'White'
        $existant = $null
    }
    if (-not $existant) { Installer $null }
    else {
        Dire ''
        Dire "  Jarvis $(Version-Installee $existant) est déjà installé sur ce PC ($existant)." 'White'
        $claudeInstalle = Test-Path -LiteralPath $CLAUDE_EXE
        $sansClaude = -not ($claudeInstalle -and (Claude-Connecte))
        Dire "    1. Mettre à jour (ou réparer)"
        Dire "    2. Désinstaller"
        if ($sansClaude) {
            if ($claudeInstalle) { Dire "    3. Connecter Claude à votre compte (pour les questions libres)" }
            else { Dire "    3. Ajouter Claude (pour les questions libres ; demande un abonnement Claude)" }
        }
        Dire "    0. Ne rien faire"
        if (Fenetre-Possible) { $script:REPONSES['JARVIS_ACTION'] = Fenetre-Choix (Version-Installee $existant) $existant $sansClaude $claudeInstalle }
        $choix = Demander "Votre choix, puis Entrée" '0' 'JARVIS_ACTION'
        if ($choix -eq '1') { Installer $existant }
        elseif ($choix -eq '2') { Desinstaller $existant }
        elseif ($choix -eq '3' -and $sansClaude) {
            Fenetre-Progression 'Ajout de Claude' 1
            Ajouter-Claude $existant
            if ($FEN) { Fenetre-Fin 'Terminé !'; $script:FERMER = $true }
        }
        else { Dire "  Rien n'a été modifié." }
    }
} catch {
    $code = 1
    Write-Host ''
    Write-Host ("  ERREUR : " + $_.Exception.Message) -ForegroundColor Red
    Journal ("ERREUR : " + $_.Exception.Message + " | " + $_.ScriptStackTrace)
    Write-Host "  L'installation s'est arrêtée. Vous pouvez relancer ce fichier : il reprendra sans rien casser." -ForegroundColor Yellow
    Write-Host "  Journal : $JOURNAL" -ForegroundColor DarkGray
    Fenetre-Erreur $_.Exception.Message
} finally {
    try { if (Test-Path -LiteralPath $TEMP) { Remove-Item -LiteralPath $TEMP -Recurse -Force -ErrorAction SilentlyContinue } } catch {}
}
Write-Host ''
if ($FERMER -and -not $code) { exit 99 }      # 99 : la fenêtre se ferme sans « Appuyez sur une touche »
exit $code
