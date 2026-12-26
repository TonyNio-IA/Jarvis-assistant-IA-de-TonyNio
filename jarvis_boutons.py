# -*- coding: utf-8 -*-
"""
JARVIS - lire et cliquer les boutons d'une fenêtre Windows (1.85, décidé avec Tonynio le 01/12/2026).

« Jarvis, quels sont les boutons ? »  : il lit à voix haute les boutons de la fenêtre au premier plan.
« Jarvis, clique sur Suivant »         : il demande « Je clique sur Suivant dans … ? » et ne clique QU'APRÈS ton « oui ».
Activé par défaut (Réglages > Système, « Contrôle du PC »), avec une confirmation avant CHAQUE clic.
Boutons interdits, même avec ton accord : Supprimer, Envoyer, Payer, Installer (et leurs cousins : effacer, acheter,
désinstaller, retirer, delete, send, pay, install, buy, remove…). Jarvis refuse et te dit de le faire toi-même.
Rien en mode enfant ni invité. Rien ne sort du PC : la fenêtre est lue avec l'accessibilité de Windows (UI Automation).
Avant le clic, Jarvis revérifie que la fenêtre au premier plan est toujours la même et que le bouton est toujours là.
"""
import json
import os
import re
import subprocess
import time
import unicodedata

ACTIF = True                     # réglage « Contrôle du PC » (Réglages > Système), activé par défaut
DELAI_CONFIRMATION_S = 60
MAX_LUS = 12
INTERDITS = ("supprim", "effac", "envoy", "pay", "paie", "achet", "install", "desinstall", "retir", "delete", "remove", "send",
             "buy", "purchase", "uninstall", "commander", "regler la facture")
lecteur = None                   # essais : fonction() -> {"hwnd", "titre", "boutons": [...]}
cliqueur = None                  # essais : fonction(hwnd, nom) -> (ok, raison)
_attente = {}                    # {"hwnd", "titre", "nom", "quand"}

_PS_COMMUN = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; public class JV { [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern IntPtr SendMessage(IntPtr h, int m, IntPtr w, IntPtr l); }'
$h = [JV]::GetForegroundWindow()
if ($env:JARVIS_ESSAI -eq '1' -and $env:JARVIS_HWND) { $h = [IntPtr][int64]$env:JARVIS_HWND }
if ([int64]$h -eq 0) { @{hwnd = 0; titre = ''; boutons = @()} | ConvertTo-Json -Compress; exit }
$racine = [System.Windows.Automation.AutomationElement]::FromHandle($h)
$cond = New-Object System.Windows.Automation.OrCondition((New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)), (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ClassNameProperty, 'Button')))
"""
_PS_LIRE = _PS_COMMUN + r"""
$noms = @()
foreach ($b in $racine.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)) {
  $c = $b.Current
  if ($c.Name -and -not $c.IsOffscreen -and $c.IsEnabled) { $noms += $c.Name.Trim() }
}
@{hwnd = [int64]$h; titre = [string]$racine.Current.Name; boutons = @($noms | Select-Object -Unique)} | ConvertTo-Json -Compress
"""
_PS_CLIQUER = _PS_COMMUN + r"""
$voulu = [int64]$env:JARVIS_HWND
if ([int64]$h -ne $voulu -and $env:JARVIS_ESSAI -ne '1') { @{ok = $false; raison = 'fenetre'} | ConvertTo-Json -Compress; exit }
foreach ($b in $racine.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)) {
  $c = $b.Current
  if ($c.Name.Trim() -eq $env:JARVIS_BOUTON -and $c.IsEnabled -and -not $c.IsOffscreen) {
    $obj = $null
    if ($b.TryGetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern, [ref]$obj)) { $obj.Invoke() }
    elseif ($c.NativeWindowHandle -ne 0) { [void][JV]::SendMessage([IntPtr]$c.NativeWindowHandle, 0xF5, [IntPtr]::Zero, [IntPtr]::Zero) }
    else { @{ok = $false; raison = 'bouton'} | ConvertTo-Json -Compress; exit }
    @{ok = $true; raison = ''} | ConvertTo-Json -Compress; exit
  }
}
@{ok = $false; raison = 'bouton'} | ConvertTo-Json -Compress
"""


def normaliser(t):
    t = unicodedata.normalize("NFD", str(t or "").lower().replace("’", "'").replace("&", ""))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^0-9a-z]+", " ", t).strip()


def interdit(texte):
    """2.23 : au début d'un mot (« pays », « paysage » ne sont pas « payer »)."""
    n = normaliser(texte)
    return any(re.search(r"\b" + re.escape(mot) + (r"(?!s\b|sag|san)" if mot == "pay" else ""), n) for mot in INTERDITS)


def _powershell(script, env=None, delai=20):
    e = dict(os.environ)
    e.update(env or {})
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=delai, env=e,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    sortie = (r.stdout or "").strip()
    if not sortie:
        raise RuntimeError((r.stderr or "pas de réponse de Windows").strip()[:120])
    return json.loads(sortie.splitlines()[-1])


def lister():
    """{"hwnd", "titre", "boutons"} de la fenêtre au premier plan."""
    if lecteur:
        return lecteur()
    d = _powershell(_PS_LIRE)
    if isinstance(d.get("boutons"), str):
        d["boutons"] = [d["boutons"]]
    return d


def cliquer(hwnd, nom):
    if cliqueur:
        return cliqueur(hwnd, nom)
    d = _powershell(_PS_CLIQUER, {"JARVIS_HWND": str(hwnd), "JARVIS_BOUTON": nom})
    return bool(d.get("ok")), str(d.get("raison") or "")


def choisir(voulu, boutons):
    """Le bouton qui correspond à ce qui a été dit : ('un', nom) | ('plusieurs', [noms]) | ('aucun', None)."""
    v = normaliser(voulu)
    for _ in range(3):
        v = re.sub(r"^(?:le |la |l |les |sur |bouton )+", "", v).strip()
    if not v:
        return "aucun", None
    exacts = [b for b in boutons if normaliser(b) == v]
    if len(exacts) == 1:
        return "un", exacts[0]
    proches = [b for b in boutons if v in normaliser(b) or (len(normaliser(b)) > 2 and normaliser(b) in v)]
    proches = list(dict.fromkeys(proches))
    if len(proches) == 1:
        return "un", proches[0]
    if proches:
        return "plusieurs", proches
    return "aucun", None


_LIRE = re.compile(r"\b(?:quels?|lis|liste|dis[- ]moi)\b.{0,25}\bboutons?\b|\bboutons?\b.{0,20}\b(?:fen[êe]tre|[ée]cran|disponibles?|cliquables?)\b|"
                   r"\bqu'est[- ]ce que (?:je peux|on peut) cliquer\b")
_CLIC = re.compile(r"^\W*(?:jarvis\W+)?(?:(?:peux[- ]tu |tu peux )?(?:clique|cliquer|appuie|appuyer|presse|choisis)(?:-moi)?)\s+(?:sur\s+)?"
                   r"(?P<cible>.{2,60}?)\W*$")
_OUI = re.compile(r"^\W*(?:jarvis\W+)?(?:oui|ouais|ok|d'accord|vas[- ]y|go|fais[- ]le|c'est bon|bien s[ûu]r|clique)\b")
_NON = re.compile(r"^\W*(?:jarvis\W+)?(?:non|nan|annule|laisse tomber|stop|surtout pas|ne clique pas)\b")


def _dire_liste(boutons):
    if not boutons:
        return "Je ne vois aucun bouton cliquable dans cette fenêtre."
    lus = boutons[:MAX_LUS]
    plus = f", et {len(boutons) - MAX_LUS} autres" if len(boutons) > MAX_LUS else ""
    return "Je vois " + ("un seul bouton : " if len(lus) == 1 else f"{len(lus)} boutons : ") + ", ".join(lus) + plus + "."


def _fenetre_jarvis(titre):
    return "jarvis" in normaliser(titre).split()


def commande(textes, enfant=False, invite=False):
    """La phrase à dire, ou None si ce n'est pas pour les boutons."""
    if isinstance(textes, str):                    # 2.23 (n° 256, 257) : une phrase seule était lue lettre par lettre : cette
        textes = [textes]                          # protection n'était jamais atteinte
    for brut in textes:
        if not brut:
            continue
        t = brut.replace("’", "'").strip()      # refonte : l'ancien remplaçait ' par ' (sans effet) au lieu de ’
        bas = t.lower()
        if _attente:
            if time.time() - _attente["quand"] > DELAI_CONFIRMATION_S:
                _attente.clear()
            elif _NON.match(bas):
                _attente.clear()
                return "D'accord, je ne clique pas."
            elif _OUI.match(bas):
                a = dict(_attente)
                _attente.clear()
                if not ACTIF:
                    return "Le contrôle des boutons est désactivé dans les Réglages, je ne clique pas."
                if interdit(a["nom"]):                      # filet de sécurité : jamais, même après un oui
                    return "Ce bouton fait partie de ceux que je ne clique jamais. Fais-le toi-même."
                try:
                    ok, raison = cliquer(a["hwnd"], a["nom"])
                except Exception as erreur:
                    print("Boutons (clic) :", erreur)
                    return "Je n'ai pas réussi à cliquer, Windows ne m'a pas répondu."
                if ok:
                    return f"C'est fait, j'ai cliqué sur {a['nom']}."
                if raison == "fenetre":
                    return "La fenêtre a changé entre-temps, je n'ai rien cliqué. Redis-moi sur quoi cliquer."
                return "Ce bouton n'est plus là, je n'ai rien cliqué."
        if _LIRE.search(bas):
            if enfant or invite:
                return "Je ne lis pas les boutons des fenêtres en mode enfant ou invité."
            if not ACTIF:
                return "La lecture des boutons est désactivée. Tu peux la remettre dans les Réglages, onglet Système."
            try:
                d = lister()
            except Exception as erreur:
                print("Boutons (lecture) :", erreur)
                return "Je n'ai pas réussi à lire cette fenêtre, Windows ne m'a pas répondu."
            if _fenetre_jarvis(d.get("titre", "")):
                return "La fenêtre au premier plan est celle de Jarvis. Passe d'abord sur la fenêtre à lire."
            titre = (d.get("titre") or "").strip()
            return (f"Fenêtre {titre}. " if titre else "") + _dire_liste(d.get("boutons") or [])
        m = _CLIC.match(bas)
        if m and ACTIF:
            cible = m.group("cible")
            if enfant or invite:
                if re.match(r"^(?:le |la )?bouton\b", cible):
                    return "Je ne clique pas sur les boutons des fenêtres en mode enfant ou invité."
                return None
            try:
                d = lister()
            except Exception as erreur:
                print("Boutons (lecture) :", erreur)
                return None                                   # « clique sur … » peut être autre chose : on laisse faire les autres
            if _fenetre_jarvis(d.get("titre", "")):
                return None
            genre, nom = choisir(cible, d.get("boutons") or [])
            if genre == "aucun":
                return None
            if genre == "plusieurs":
                return "Plusieurs boutons s'appellent presque pareil : " + ", ".join(nom[:4]) + ". Dis-moi le nom exact."
            if interdit(nom) or interdit(cible):
                return (f"Je ne clique jamais sur « {nom} », même si tu me le demandes : c'est trop risqué. "
                        f"Fais-le toi-même, je ne touche pas à ce bouton.")
            _attente.clear()
            _attente.update(hwnd=d.get("hwnd"), titre=d.get("titre", ""), nom=nom, quand=time.time())
            titre = (d.get("titre") or "").strip()
            return f"Je clique sur {nom}" + (f" dans {titre}" if titre else "") + " ? Dis oui pour que je le fasse."
    return None
