# -*- coding: utf-8 -*-
"""
JARVIS - santé et vitesse du PC, sans Claude (1.74).

Vu dans les rapports du 28 et 29/11/2026 : ces demandes partaient toutes vers Claude, ou lançaient le diagnostic
de Jarvis au lieu de celui du PC. Tout est mesuré ici, sur le PC, en lecture seule : Jarvis ne change RIEN
(il ouvre au plus une page des Paramètres de Windows, où la personne décide elle-même).

  « fais un bilan de santé de mon PC », « est-ce que mon ordinateur va bien ? », « analyse mon PC »...
  « qu'est-ce qui fait ramer mon PC ? », « qu'est-ce qui prend le plus de mémoire / d'énergie / de processeur ? »
  « combien de mémoire tu consommes ? », « combien de puissance tu prends ? »          (Jarvis lui-même)
  « comment rendre mon PC plus rapide ? », « comment augmenter ma RAM disponible ? »    (conseils mesurés)
  « quel est le composant le plus faible de mon PC ? »
  « tu as accès à ma configuration ? », « quelle est ma configuration ? »
  « quels programmes se lancent au démarrage ? », « enlève Netmarble du démarrage »  (ouvre la page de Windows)
"""
import os
import re
import subprocess
import time
import unicodedata

import psutil

SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DOSSIER_JARVIS = os.path.dirname(os.path.abspath(__file__))
JOURS_REDEMARRER = 7             # allumé depuis plus longtemps : conseiller de redémarrer
DEMARRAGE_TROP = 10              # programmes lancés au démarrage : au-delà, conseiller d'en retirer
RAM_HAUTE, RAM_A_SURVEILLER = 85, 70
CPU_HAUT = 80
NOMS = {   # noms de programmes parlés (sinon : le nom du fichier sans « .exe »)
    "chrome": "Chrome", "msedge": "Edge", "firefox": "Firefox", "opera": "Opera", "brave": "Brave",
    "discord": "Discord", "steam": "Steam", "steamwebhelper": "Steam", "spotify": "Spotify", "teams": "Teams",
    "ms-teams": "Teams", "explorer": "l'Explorateur Windows", "msmpeng": "l'antivirus de Windows",
    "searchhost": "la recherche Windows", "dwm": "l'affichage de Windows", "code": "Visual Studio Code",
    "winword": "Word", "excel": "Excel", "outlook": "Outlook", "olk": "Outlook", "onedrive": "OneDrive",
    "leagueclient": "League of Legends", "leagueclientux": "League of Legends", "league of legends": "League of Legends",
    "riotclientservices": "Riot Client", "riotclientux": "Riot Client", "epicgameslauncher": "Epic Games",
    "battle.net": "Battle.net", "obs64": "OBS", "vlc": "VLC", "whatsapp": "WhatsApp", "claude": "l'application Claude",
    "memory compression": "la compression de mémoire de Windows", "vmmem": "une machine virtuelle",
    "nvcontainer": "les outils NVIDIA", "radeonsoftware": "les outils AMD", "system": "Windows",
    "svchost": "les services de Windows", "msedgewebview2": "les fenêtres web de Windows", "csrss": "Windows",
    "runtimebroker": "Windows", "wmiprvse": "Windows", "lsass": "Windows", "services": "Windows",
    "searchindexer": "l'indexation de Windows", "audiodg": "le son de Windows", "taskmgr": "le Gestionnaire des tâches",
    "python": "Python", "pythonw": "Python", "node": "Node.js", "java": "Java", "javaw": "Java",
    # 2.23 (n° 17)
    "notepad": "le Bloc-notes", "mspaint": "Paint", "calculatorapp": "la Calculatrice", "calc": "la Calculatrice", "powerpnt": "PowerPoint", "soffice.bin": "LibreOffice",
    "soffice": "LibreOffice", "windowsterminal": "le Terminal", "cmd": "l'invite de commandes", "powershell": "PowerShell", "snippingtool": "l'Outil Capture d'écran",
    "systemsettings": "les Paramètres de Windows", "photos": "Photos", "acrobat": "Acrobat", "acrord32": "Acrobat Reader", "gimp-2.10": "GIMP", "gimp-3": "GIMP", "thunderbird": "Thunderbird",
    "msteams": "Teams", "wmplayer": "le Lecteur Windows Media", "eadesktop": "l'application EA", "upc": "Ubisoft Connect", "galaxyclient": "GOG Galaxy",
}
# Au démarrage : jamais conseillé de désactiver Jarvis lui-même, ni la sécurité de Windows
DEMARRAGE_A_GARDER = re.compile(r"jarvis|securityhealth|windows defender|ctfmon", re.I)
IGNORES = {"system idle process", "idle", "registry"}


# ---------- petites aides ----------

def _simple(texte):
    t = unicodedata.normalize("NFD", str(texte or "").lower().replace("’", "'"))
    return re.sub(r"\s+", " ", "".join(c for c in t if unicodedata.category(c) != "Mn")).strip()


def _vous():
    try:
        import jarvis_personnalite
        return bool(jarvis_personnalite.vouvoiement())
    except Exception:
        return False


_VOUS = ((r"\bTon\b", "Votre"), (r"\bton\b", "votre"), (r"\bta\b", "votre"), (r"\btes\b", "vos"), (r"\bTa\b", "Votre"),
         (r"\bferme (ce|les)\b", r"fermez \1"), (r"\bredémarre le\b", "redémarrez le"), (r"\bdésactive\b", "désactivez"),
         (r"\blibère\b", "libérez"), (r"\bdis :", "dites :"), (r"\bdis «", "dites «"), (r"\bdis par\b", "dites par"),
         (r"\bdemande-moi\b", "demandez-moi"), (r"\bOuvre le\b", "Ouvrez le"), (r"\btu n'utilises\b", "vous n'utilisez"),
         (r"\btu joues\b", "vous jouez"), (r"\bsi tu\b", "si vous"), (r"\btu peux\b", "vous pouvez"),
         (r"\bTu peux\b", "Vous pouvez"), (r"\bsans toi\b", "sans vous"))


def _au_vous(texte):
    """Les phrases de ce module sont écrites au « tu » : leur version « vous » (formes connues, vérifiées par l'essai)."""
    for motif, remplace in _VOUS:
        texte = re.sub(motif, remplace, texte)
    return texte


def _dire(texte):
    return _au_vous(texte) if _vous() else texte


def _taille(octets):
    go = octets / 1024 ** 3
    if go >= 1:
        return f"{go:.1f} Go".replace(".", ",").replace(",0 ", " ")
    return f"{octets / 1024 ** 2:.0f} Mo"


def _nom_programme(nom):
    base = str(nom or "").lower()
    base = base[:-4] if base.endswith(".exe") else base
    if base in NOMS:
        return NOMS[base]
    return base[:1].upper() + base[1:] if base else "un programme"


def _liste(noms):
    noms = [n for n in noms if n]
    if len(noms) <= 1:
        return "".join(noms)
    return ", ".join(noms[:-1]) + " et " + noms[-1]


# ---------- mesures ----------

def _de_jarvis(p, racine):
    """Vrai si ce processus est un programme de Jarvis (son Python à lui, ou un script de son dossier)."""
    try:
        exe = os.path.normcase(p.exe() or "")
        return exe.startswith(racine) or any(racine in os.path.normcase(a) for a in (p.cmdline() or [])[:3])
    except Exception:
        return False


def _pids_jarvis():
    """Les processus de Jarvis et tout ce qu'ils ont lancé (Claude, la voix...) : on remonte de Jarvis lui-même
    jusqu'au plus haut parent qui est encore Jarvis (le gardien), puis on prend tous ses descendants. Rapide : seuls
    ces quelques processus sont lus, pas tous ceux du PC."""
    racine = os.path.normcase(DOSSIER_JARVIS)
    try:
        moi = psutil.Process()
        haut = moi
        for _ in range(6):                          # (lanceur du dossier python-env, gardien, réacteur...)
            parent = haut.parent()
            if parent is None or not _de_jarvis(parent, racine):
                break
            haut = parent
        if not _de_jarvis(haut, racine):            # (essai lancé hors de Jarvis : on ne compte que lui)
            return {moi.pid}
        miens = {haut.pid}
        for e in haut.children(recursive=True):       # 2.23 (n° 354) : seulement ses programmes, pas ceux qu'il a ouverts
            try:
                if _de_jarvis(e, racine) or e.name().lower().startswith("claude"):
                    miens.add(e.pid)
            except Exception:
                pass
        return miens
    except Exception:
        return set()


_mesure = {"cpu": 0.0}


def charge_processeur():
    """Charge du processeur : la moyenne que Jarvis mesure déjà chaque seconde (jarvis_systeme) si elle est prête,
    sinon celle de la dernière mesure faite ici. Une seule mesure instantanée trompe (pics d'une fraction de seconde)."""
    try:
        import jarvis_systeme
        if jarvis_systeme.mesures.get("pret"):
            return float(jarvis_systeme.mesures["cpu"])
    except Exception:
        pass
    return float(_mesure["cpu"])


def demarrage_a_conseiller(liste):
    """Les programmes de démarrage qu'on peut conseiller de désactiver (pas Jarvis, pas la sécurité de Windows)."""
    return [n for n in liste if not DEMARRAGE_A_GARDER.search(n)]


def processus(duree=0.5):
    """Mesure pendant « duree » secondes : {nom parlé: [processeur %, mémoire en octets]} pour les programmes
    de l'utilisateur, et la même chose pour Jarvis (ses processus et ceux qu'il a lancés)."""
    jarvis = _pids_jarvis()  # AVANT la mesure : sinon cette recherche compterait dans le processeur de Jarvis

    def releve():
        """{pid: (nom, temps processeur cumulé, mémoire)} en un seul passage (le plus lent : environ 0,5 s)."""
        vus = {}
        for p in psutil.process_iter(["name", "cpu_times", "memory_info"]):
            try:
                nom_fichier = p.info["name"] or ""
                if nom_fichier.lower() in IGNORES or p.pid == 0 or p.info["cpu_times"] is None:
                    continue
                t = p.info["cpu_times"]
                vus[p.pid] = (nom_fichier, t.user + t.system, getattr(p.info["memory_info"], "rss", 0) or 0)
            except Exception:
                pass
        return vus, time.time()

    psutil.cpu_percent(None)
    avant, debut = releve()
    time.sleep(max(0.0, duree - 0.4))                 # le relevé lui-même dure déjà presque une demi-seconde
    apres, fin = releve()
    _mesure["cpu"] = psutil.cpu_percent(None)        # charge totale du processeur pendant la même mesure
    coeurs = psutil.cpu_count() or 1
    ecart = max(0.2, fin - debut)
    par_nom, moi = {}, {"cpu": 0.0, "ram": 0, "claude_cpu": 0.0, "claude_ram": 0}
    for pid, (nom_fichier, temps, ram) in apres.items():
        if pid in avant and avant[pid][0] == nom_fichier:
            cpu = max(0.0, (temps - avant[pid][1]) / ecart / coeurs * 100)
        else:
            cpu = 0.0                                  # programme qui vient de démarrer : pas encore mesurable
        if pid in jarvis:
            if nom_fichier.lower().startswith("claude"):
                moi["claude_cpu"] += cpu
                moi["claude_ram"] += ram
            else:
                moi["cpu"] += cpu
                moi["ram"] += ram
            continue
        nom = _nom_programme(nom_fichier)
        valeur = par_nom.setdefault(nom, [0.0, 0])
        valeur[0] += cpu
        valeur[1] += ram
    return par_nom, moi


def _demarrage():
    """Programmes lancés au démarrage de Windows (activés), lus dans le registre et les dossiers « Démarrage ».
    Rien n'est modifié. Les applications du Microsoft Store n'y sont pas toutes."""
    import winreg
    vus = {}
    cles = ((winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "Run"),
            (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Run", "Run32"))
    for racine, chemin, genre in cles:
        try:
            with winreg.OpenKey(racine, chemin) as k:
                i = 0
                while True:
                    try:
                        nom, _, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    i += 1
                    if _desactive(racine, genre, nom):
                        continue
                    vus[nom.lower()] = nom
        except OSError:
            pass
    for dossier in (os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup"),
                    os.path.join(os.environ.get("PROGRAMDATA", ""), r"Microsoft\Windows\Start Menu\Programs\StartUp")):
        try:
            for f in os.listdir(dossier):
                if f.lower() == "desktop.ini":
                    continue
                nom = os.path.splitext(f)[0]
                if not _desactive(None, "StartupFolder", f):
                    vus[nom.lower()] = nom
        except OSError:
            pass
    return sorted(vus.values(), key=str.lower)


def _desactive(racine, genre, nom):
    """Vrai si l'entrée a été désactivée dans le Gestionnaire des tâches ou les Paramètres (clé StartupApproved)."""
    import winreg
    sous = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\\" + genre
    for r in ((racine,) if racine is not None else (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE)):
        try:
            with winreg.OpenKey(r, sous) as k:
                donnees, _ = winreg.QueryValueEx(k, nom)
                return bool(donnees) and donnees[0] % 2 == 1          # 02 = activé, 03 = désactivé
        except OSError:
            continue
    return False


_cache = {}


def _type_disque():
    """« SSD », « HDD » ou « » (inconnu) pour le disque où est Windows (C:), lu dans Windows (« le disque a-t-il un
    temps de recherche ? » : oui = disque dur à plateaux). Lecture seule, sans droits administrateur, quelques ms."""
    if "disque" in _cache:
        return _cache["disque"]
    resultat = ""
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        k32.CreateFileW.restype = wintypes.HANDLE
        k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                    wintypes.DWORD, wintypes.HANDLE]
        poignee = k32.CreateFileW("\\\\.\\C:", 0, 3, None, 3, 0, None)       # accès 0 : seulement des questions
        if poignee and poignee != wintypes.HANDLE(-1).value:
            try:
                question = (ctypes.c_uint32 * 3)(7, 0, 0)        # StorageDeviceSeekPenaltyProperty, PropertyStandardQuery
                reponse = (ctypes.c_uint8 * 12)()                # Version, Size, IncursSeekPenalty
                lu = wintypes.DWORD(0)
                if k32.DeviceIoControl(poignee, 0x2D1400, ctypes.byref(question), 12, ctypes.byref(reponse), 12,
                                       ctypes.byref(lu), None) and lu.value >= 9:
                    resultat = "HDD" if reponse[8] else "SSD"
            finally:
                k32.CloseHandle(poignee)
    except Exception as erreur:
        print("Type de disque :", type(erreur).__name__, erreur)
    _cache["disque"] = resultat
    return resultat


def _materiel():
    """Le matériel (processeur, mémoire, cartes graphiques...), gardé 10 minutes."""
    if _cache.get("materiel") and time.time() - _cache.get("materiel_quand", 0) < 600:
        return _cache["materiel"]
    try:
        import jarvis_rapports
        m = jarvis_rapports._materiel()
    except Exception:
        m = {}
    _cache.update(materiel=m, materiel_quand=time.time())
    return m


def _batterie():
    try:
        b = psutil.sensors_battery()
    except Exception:
        b = None
    return b


# ---------- réponses ----------

def bilan():
    """Bilan complet, court à dire : un verdict, les chiffres utiles, au plus deux conseils."""
    par_nom, _ = processus()
    ram = psutil.virtual_memory()
    cpu = charge_processeur()
    jours = (time.time() - psutil.boot_time()) / 86400 + 1e-6
    try:
        disque = psutil.disk_usage("C:\\")
    except Exception:
        disque = None
    demarrage = demarrage_a_conseiller(_demarrage())
    points, conseils = 0, []
    if disque:
        libre_pct = disque.free / disque.total * 100
        if libre_pct < 10 or disque.free < 15 * 1024 ** 3:
            points += 2
            conseils.append(f"libère de la place sur le disque C : il ne reste que {_taille(disque.free)}")
        elif libre_pct < 20:
            points += 1
    if ram.percent >= RAM_HAUTE:
        points += 2
        gros = max(par_nom.items(), key=lambda x: x[1][1])[0] if par_nom else ""
        conseils.append("ferme les programmes que tu n'utilises pas" + (f", à commencer par {gros}" if gros else ""))
    elif ram.percent >= RAM_A_SURVEILLER:
        points += 1
    if jours >= JOURS_REDEMARRER:
        points += 1
        conseils.append(f"redémarre le PC : il est allumé depuis {int(jours)} jours")
    if len(demarrage) > DEMARRAGE_TROP:
        points += 1
        conseils.append(f"désactive des programmes au démarrage : il y en a {len(demarrage)}")
    if cpu >= CPU_HAUT:
        points += 2
        gros = max(par_nom.items(), key=lambda x: x[1][0])[0] if par_nom else ""
        conseils.append(f"regarde {gros}, qui fait travailler le processeur" if gros else "le processeur est très occupé")
    verdict = ("Ton PC va bien." if points == 0 else
               "Ton PC va bien, avec un point à surveiller." if points == 1 else
               "Ton PC mérite un petit coup de pouce." if points <= 3 else
               "Ton PC a besoin d'attention.")
    morceaux = [verdict, f"Processeur à {cpu:.0f} %, mémoire utilisée à {ram.percent:.0f} % sur {_taille(ram.total)}"
                         + (f", {_taille(disque.free)} libres sur le disque C." if disque else ".")]
    if jours >= 1:
        morceaux.append(f"Il est allumé depuis {int(jours)} jour{'s' if int(jours) > 1 else ''}.")
    b = _batterie()
    if b is not None and b.percent is not None:
        morceaux.append(f"Batterie à {b.percent:.0f} %{', sur secteur' if b.power_plugged else ''}.")
    if conseils:
        morceaux.append("Conseil : " + " ; puis ".join(conseils[:2]) + ".")
    morceaux.append("Je n'ai rien changé. Pour le détail, dis : qu'est-ce qui prend le plus de mémoire.")
    return _dire(" ".join(morceaux))


def gourmands(quoi="tout", *, temperature=None):
    """Les programmes qui prennent le plus de mémoire et/ou de processeur, en ce moment."""
    par_nom, moi = processus()
    par_nom = dict(par_nom)
    if moi.get("cpu") or moi.get("ram"):
        par_nom["moi, Jarvis"] = [moi.get("cpu", 0), moi.get("ram", 0)]                      # 2.23 (n° 270)
    if moi.get("claude_ram"):
        par_nom["Claude, que je fais tourner"] = [moi.get("claude_cpu", 0), moi["claude_ram"]]
    ram = psutil.virtual_memory()
    top_ram = sorted(par_nom.items(), key=lambda x: -x[1][1])[:3]
    top_cpu = [x for x in sorted(par_nom.items(), key=lambda x: -x[1][0])[:3] if x[1][0] >= (5 if x[0] == "moi, Jarvis" else 2)]
    morceaux = [temperature] if temperature else []
    if quoi in ("tout", "cpu"):
        if top_cpu:
            morceaux.append("Ce qui fait le plus travailler le processeur : "
                            + _liste([f"{n} ({v[0]:.0f} %)" for n, v in top_cpu]) + ".")
        else:
            morceaux.append(f"Le processeur est calme ({charge_processeur():.0f} %) : aucun programme ne le charge vraiment.")
    if quoi in ("tout", "ram"):
        morceaux.append(f"Mémoire utilisée à {ram.percent:.0f} % sur {_taille(ram.total)}."
                        + (" Ce qui en prend le plus : " + _liste([f"{n} ({_taille(v[1])})" for n, v in top_ram]) + "." if top_ram else ""))
        if moi["ram"] and "moi, Jarvis" not in [n for n, _ in top_ram]:
            morceaux.append(f"Moi, j'en prends {_taille(moi['ram'])}.")
    if top_cpu and top_cpu[0][0] == "moi, Jarvis":
        morceaux.append("Le plus gourmand, c'est moi : pour m'alléger, dis « active le mode léger ».")
    if quoi == "tout" and (ram.percent >= RAM_A_SURVEILLER or top_cpu):
        morceaux.append("Tu peux fermer ceux que tu n'utilises pas ; je ne ferme rien moi-même.")
    return _dire(" ".join(morceaux))


def consommation_jarvis():
    """Ce que Jarvis prend lui-même (et Claude, qu'il fait tourner)."""
    _, moi = processus(0.8)
    ram_totale = psutil.virtual_memory().total
    morceaux = [f"En ce moment, je prends {_taille(moi['ram'])} de mémoire, soit {moi['ram'] / ram_totale * 100:.0f} % "
                f"de ce PC, et {moi['cpu']:.0f} % du processeur."]
    if moi["claude_ram"]:
        morceaux.append(f"Claude, que je fais tourner pour répondre, prend en plus {_taille(moi['claude_ram'])}"
                        f" et {moi['claude_cpu']:.0f} % du processeur.")
    morceaux.append("C'est surtout la reconnaissance de la voix qui travaille, quand on me parle. Le mode léger, dans "
                    "mes réglages, me rend plus économe.")
    return _dire(" ".join(morceaux))


def _faiblesses(m, disque_type):
    """Liste ordonnée (de la plus gênante à la moins gênante) des points faibles mesurés : (texte, conseil)."""
    f = []
    if disque_type == "HDD":
        f.append(("le disque : Windows est sur un disque dur classique, bien plus lent qu'un SSD",
                  "un SSD est l'amélioration qui se sent le plus, au démarrage comme à l'ouverture des programmes"))
    ram = float(m.get("memoire_go") or psutil.virtual_memory().total / 1024 ** 3)
    if ram < 9:                          # « 8 Go » : Windows en montre souvent 7,6 ou 7,7
        f.append((f"la mémoire : {ram:.0f} Go, c'est juste pour Windows 11 et un navigateur",
                  "passer à 16 Go, si ton PC le permet"))
    fils = int(m.get("fils_de_calcul") or psutil.cpu_count() or 0)
    if fils and fils <= 4:
        f.append((f"le processeur : {fils} fils de calcul, c'est peu aujourd'hui", "le processeur limite le reste"))
    cartes = m.get("cartes_graphiques") or []
    vram = max([float(c.get("memoire_go") or 0) for c in cartes] or [0])
    if cartes and vram < 4:
        f.append(("la carte graphique, pour les jeux : " + str(cartes[0].get("nom") or "carte intégrée")
                  + f", {vram:g} Go de mémoire", "une carte graphique dédiée, si tu joues"))
    elif 9 <= ram < 15 and not f:
        f.append((f"la mémoire : {ram:.0f} Go, correct, mais 16 Go sont plus confortables pour jouer ou ouvrir beaucoup "
                  "d'onglets", "passer à 16 Go, si ton PC le permet"))
    return f


def composant_faible():
    m = _materiel()
    f = _faiblesses(m, _type_disque())
    resume = _config_courte(m)
    if not f:
        return _dire(f"D'après ce que je mesure, rien n'est vraiment faible : {resume}. Pour un jeu précis, "
                     "demande-moi en le citant.")
    texte, conseil = f[0]
    return _dire(f"D'après ce que je mesure, le point le plus faible est {texte}. Ce qui aiderait le plus : {conseil}. "
                 f"Pour mémoire : {resume}.")


def _config_courte(m):
    morceaux = []
    if m.get("processeur"):
        morceaux.append(f"processeur {m['processeur']} ({m.get('coeurs', '?')} cœurs)")
    if m.get("memoire_go"):
        morceaux.append(f"{float(m['memoire_go']):.0f} Go de mémoire")
    cartes = m.get("cartes_graphiques") or []
    if cartes:
        c = max(cartes, key=lambda c: float(c.get("memoire_go") or 0))
        morceaux.append(f"carte graphique {c.get('nom')} ({float(c.get('memoire_go') or 0):g} Go)")
    if m.get("disque_go"):
        morceaux.append(f"disque C de {m['disque_go']} Go dont {m.get('disque_libre_go', '?')} libres")
    return ", ".join(morceaux) or "je n'ai pas pu lire ta configuration"


def configuration():
    m = _materiel()
    return _dire(f"Oui, je peux lire ta configuration, sans rien envoyer : {_config_courte(m)}, "
                 f"{m.get('windows', 'Windows')}. Pour savoir comment elle se porte, dis : bilan de santé de mon PC.")


def accelerer(ram_seulement=False):
    """Conseils tirés des mesures (et seulement d'elles), du plus utile au moins utile. Rien n'est changé."""
    par_nom, _ = processus()
    ram = psutil.virtual_memory()
    jours = (time.time() - psutil.boot_time()) / 86400 + 1e-6
    demarrage = demarrage_a_conseiller(_demarrage())
    top_ram = [n for n, _ in sorted(par_nom.items(), key=lambda x: -x[1][1])[:2]]
    conseils = []
    if top_ram and (ram.percent >= RAM_A_SURVEILLER or ram_seulement):
        conseils.append(f"ferme ce que tu n'utilises pas : {_liste(top_ram)} prennent le plus de mémoire")
    if jours >= 3:
        conseils.append(f"redémarre le PC, allumé depuis {int(jours)} jours : ça vide la mémoire")
    if len(demarrage) > 5:
        conseils.append(f"désactive des programmes au démarrage ({len(demarrage)} se lancent avec Windows, sans compter "
                        "moi et la sécurité de Windows) : dis « quels programmes se lancent au démarrage »")
    if not ram_seulement:
        try:
            d = psutil.disk_usage("C:\\")
            if d.free / d.total < 0.15:
                conseils.append(f"libère de la place sur le disque C (il reste {_taille(d.free)})")
        except Exception:
            pass
        f = _faiblesses(_materiel(), _type_disque())
        if f:
            conseils.append("côté matériel : " + f[0][1])
    else:
        total = ram.total / 1024 ** 3
        if total < 15:
            conseils.append(f"pour avoir vraiment plus de mémoire, il faut en ajouter : ton PC a {total:.0f} Go")
    if not conseils:
        allume = (f"allumé depuis {int(jours)} jour{'s' if int(jours) > 1 else ''}" if jours >= 1
                  else "allumé depuis moins d'un jour")
        nombre = (f"{len(demarrage)} programme{'s' if len(demarrage) > 1 else ''} au démarrage" if demarrage
                  else "aucun programme en trop au démarrage")
        return _dire(f"Ton PC n'a rien de bloquant en ce moment : mémoire à {ram.percent:.0f} %, {allume}, {nombre}. "
                     "Je n'ai rien changé.")
    debut = f"Mémoire utilisée à {ram.percent:.0f} % sur {_taille(ram.total)}. " if ram_seulement else ""
    return _dire(debut + "Ce qui aiderait le plus : " + " ; ".join(conseils[:3]) + ". Je ne change rien sans toi.")


_MOTS_ORDRE = set("""annule annuler enleve enlever retire retirer desactive desactiver supprime supprimer empeche empecher
arrete arreter bloque bloquer stoppe stopper vire virer ote oter demarrage demarre demarrer lancement lance lancer
programme programmes logiciel logiciels application applications appli applis automatique automatiquement windows
ordinateur ordi plus pour avec quand que qui les des du de la le mon ton son une un au aux est sur pas ne se""".split())


def demarrage(nom_demande=""):
    """Liste les programmes au démarrage, ou ouvre la page de Windows pour en retirer un (la personne décide)."""
    liste = _demarrage()
    if nom_demande:
        mots = [m for m in re.findall(r"[a-z0-9]+", _simple(nom_demande)) if len(m) >= 3 and m not in _MOTS_ORDRE]
        trouves = [n for n in liste
                   if any(m in re.sub(r"[^a-z0-9]", "", _simple(n)) for m in mots)
                   or re.sub(r"[^a-z0-9]", "", _simple(n)) in re.sub(r"[^a-z0-9]", "", _simple(nom_demande))]
        try:
            os.startfile("ms-settings:startupapps")
        except Exception as erreur:
            print("Démarrage :", erreur)
            return _dire("Ouvre le Gestionnaire des tâches, onglet Démarrage, pour le désactiver.")
        if trouves:
            return _dire(f"J'ouvre les applications de démarrage de Windows : désactive « {trouves[0]} ». "
                         "Il ne sera plus lancé avec Windows, sans être désinstallé.")
        return _dire("Je ne le vois pas dans les programmes de démarrage que je peux lire. J'ouvre la page de Windows : "
                     "tu peux le chercher dans la liste et le désactiver.")
    if not liste:
        return _dire("Je ne vois aucun programme lancé au démarrage de Windows.")
    texte = (f"{len(liste)} programme{'s' if len(liste) > 1 else ''} se lance{'nt' if len(liste) > 1 else ''} avec "
             f"Windows : {_liste(liste[:8])}{' et d’autres' if len(liste) > 8 else ''}.")
    autres = demarrage_a_conseiller(liste)
    if autres:
        texte += f" Pour en retirer un, dis par exemple : enlève {autres[0]} du démarrage."
    return _dire(texte)


# ---------- compréhension ----------

_PC = r"(?:pc|ordinateur|ordi|ordinateurs|machine|systeme|config|configuration|becane)"
_BILAN = re.compile(
    r"\b(?:bilan|diagnostic|check[- ]?up|etat de sante|sante|examen|analyse|scan|scanne|verification|controle|audit)\b"
    r".{0,40}\b" + _PC + r"\b"
    r"|\b(?:analyse|examine|scanne|verifie|controle|inspecte|teste|diagnostique|ausculte)(?:r|s|z)?\b.{0,12}\b(?:mon|ma|le|la|ce|cet|cette|l')\s?"
    + _PC + r"\b(?!.{0,30}\b(?:faible|lent|rapide|ram|memoire)\b)"
    r"|\b(?:est-ce que|est ce que)?\s*(?:mon|le) " + _PC + r" (?:va bien|est en bonne sante|est en forme|est en bon etat|est en bonne forme|tient le coup|a un probleme|a des problemes)\b"
    r"|\b(?:mon|ma|le|la) " + _PC + r" (?:est|va)[- ](?:t[- ])?il (?:en )?(?:bonne sante|bon etat|bonne forme|forme|bien)\b"
    r"|\b(?:quel est|donne[- ]moi|dis[- ]moi) (?:l'|le )?etat (?:general )?(?:de|du) (?:mon |ma |le |la |l')?" + _PC + r"\b"
    r"|\btout va bien (?:sur|avec) (?:mon|ma|le|la) " + _PC + r"\b"
    r"|\bfai(?:s|t|tes|re) (?:moi )?(?:le|un) point (?:sur|de) (?:mon |ma |le |la |l')?" + _PC + r"\b"
    r"|\bcomment (?:va|se porte) (?:mon|le) " + _PC + r"\b"
    r"|\b(?:mon|le) " + _PC + r" (?:va|est) (?:bien|mal)\b"
    r"|\bsante (?:de|du) (?:mon |le |l')?" + _PC + r"\b")
_GOURMAND = re.compile(
    r"\b(?:qu'est-ce qui|qu'est ce qui|quel programme|quels programmes|quelle application|quelles applications|"
    r"quelle appli|quelles applis|qui|quoi)\b.{0,25}\b(?:rame|ramer|ralenti\w*|consomme|consomment|bouffe\w*|"
    r"prend|prennent|utilise|utilisent|occupe|occupent|mange\w*|charge|chargent|sollicite\w*|plombe\w*)\b"
    r"|\bpourquoi\b.{0,30}\b(?:rame|lent|lente|ralenti\w*|lag\w*|freeze\w*|bloque|saccade)\b"
    r"|\b(?:mon|le) " + _PC + r" (?:rame|est (?:trop |vraiment |tres |si )?lent|ralentit|lag\w*|freeze\w*|saccade|chauffe)\b"
    r"|\b(?:programmes|applications|applis|processus)\b.{0,15}\b(?:gourmand\w*|lourd\w*|qui tournent|ouverts?)\b")
_SUJET_PC = (r"\b(?:memoire|ram|processeur|cpu|puissance|energie|batterie|ressources|rame|ramer|ralenti\w*|lent|lente|"
             r"lag\w*|freeze\w*|saccade|chauffe|gourmand\w*|" + _PC + r")\b")
_RAM = r"\b(?:memoire|ram)\b"
_RESSOURCE = (r"\b(?:memoire|ram|processeur|cpu|puissance|energie|batterie|ressources|rame|ramer|ralenti\w*|lent|lente|"
              r"lag\w*|freeze\w*|saccade|chauffe|gourmand\w*)\b")      # « qui utilise mon ordinateur » : pas une ressource
_MEMOIRE_LIBRE = re.compile(r"\bcombien (?:de |d')?(?:memoire|ram)\b.{0,20}\b(?:libre|disponible|reste|il me reste)\b"
                            r"|\b(?:memoire|ram) (?:libre|disponible)\b.{0,10}\b(?:combien|reste|quelle)\b"
                            r"|\bquelle (?:quantite de )?(?:memoire|ram) (?:libre|disponible)\b")
_CPU = r"\b(?:processeur|cpu|puissance|energie|batterie|ressources)\b"
_JARVIS = re.compile(
    r"\b(?:tu|jarvis)\b.{0,20}\b(?:consommes?|prends|utilises?|occupes?|bouffes?|manges?|demandes?|pompes?)\b.{0,30}"
    r"\b(?:ram|memoire|cpu|processeur|puissance|energie|ressources)\b"
    r"|\b(?:ta|ton) (?:consommation|empreinte|utilisation)\b"
    r"|\b(?:consommation|utilisation|empreinte)\b.{0,25}\b(?:de|du|par) jarvis\b"
    r"|\bjarvis (?:consomme|prend|utilise|occupe|pompe)\b.{0,12}\b(?:beaucoup|trop|combien|peu)\b"
    r"|\b(?:tu|jarvis) (?:consommes?|prends|utilises?|occupes?|pompes?)\b.{0,12}\b(?:beaucoup|trop|combien|peu)\b"
    r"|\b(?:tu|jarvis) (?:ralentis|ralentit|alourdis|alourdit|surcharges?|plombes?)\b.{0,15}\b" + _PC + r"\b"
    r"|\bes[- ]tu (?:gourmand|lourd|lent)\b"
    r"|\bcombien (?:de |d')?(?:ram|memoire|puissance|processeur|cpu|ressources|energie)\b.{0,15}\b(?:tu|jarvis)\b"
    r"|\b(?:tu|jarvis) (?:es|est) (?:gourmand|lourd)\b|\best-ce que tu (?:es|consommes) (?:gourmand|beaucoup)\b")
_ACCELERER = re.compile(
    r"\b(?:plus rapide|plus vite|plus fluide|plus performant|accelerer|accelere[rz]?|booster|booste[rz]?|optimiser|"
    r"optimise[rz]?|ameliorer? (?:les )?performances?|ameliorer (?:mon|le) " + _PC + r"|gagner en (?:vitesse|performance)|"
    r"(?:que|quoi) (?:dois[- ]je|je dois|faut[- ]il|il faut) (?:changer|ameliorer|faire)|qu'est-ce que je dois changer|"
    r"qu'est[- ]ce que (?:je )?(?:peux|pourrais|pourrait) (?:ameliorer|changer|upgrader|optimiser|accelerer)|"
    r"(?:que|quoi) (?:peux|pourrais)[- ]je (?:ameliorer|changer|upgrader|optimiser|accelerer)|comment (?:puis[- ]je|je peux) (?:ameliorer|optimiser|accelerer)|"
    r"qu'est ce que je dois changer|liberer? (?:de la |la |ma |de |du |un peu de )?(?:ram|memoire)(?: vive)?|"
    r"augmenter (?:ma |la )?(?:ram|memoire)(?: disponible| libre| vive)?|plus de (?:ram|memoire) (?:disponible|libre))\b")
_FAIBLE = re.compile(r"\b(?:composant|piece|element|point|maillon)s? (?:le |la )?(?:plus )?faibles?\b|\bpoint faible\b|"
                     r"\bgoulot\b|\b(?:que|quoi) (?:dois[- ]je|je dois|faut[- ]il) (?:upgrader|ameliorer|changer) en premier\b|\bupgrader\b.{0,20}\ben premier\b|\bqu'est-ce qui (?:limite|bride)\b|\b(?:quoi|que) (?:upgrader|ameliorer en premier|changer en premier)\b")
_CONFIG = re.compile(r"\b(?:acces|accede[sz]?)\b.{0,20}\b(?:ma |la |toute ma )?(?:configuration|config|materiel)\b"
                     r"|\b(?:quelle est|c'est quoi|donne[- ]moi|dis[- ]moi|connais[- ]tu|tu connais) (?:ma|la) (?:configuration|config)\b"
                     r"|\bma (?:configuration|config) (?:complete|de mon " + _PC + r")\b")
_DEMARRAGE_LISTE = re.compile(r"\b(?:quels?|quelles?|liste)\b.{0,30}\b(?:programmes?|applications?|applis?|logiciels?)\b.{0,30}"
                              r"\b(?:demarrage|demarrent|se lancent|lancent)\b|\b(?:qu'est-ce qui|qu'est ce qui|quoi) se lance\b.{0,20}\bdemarrage\b"
                              r"|\bprogrammes? (?:au|du) demarrage\b")
_DEMARRAGE_RETIRER = re.compile(r"\b(?:enleve|retire|desactive|annule|supprime|empeche|arrete|bloque|stoppe|vire|ote)[rsz]?\b"
                                r"(?P<nom>.{0,60}?)\b(?:au|du|de|des|a|pour le)\s+(?:demarrage|lancement)\b"
                                r"|\b(?:ne (?:lance|demarre) plus|ne se lance plus)\b(?P<nom2>.{0,40})")


# ---------- virus (1.84, rapport du 01/12/2026 : « J'ai un virus sur mon ordinateur, peut-on l'enlever ? » partait vers Claude) ----------
# Jarvis ne lance ni ne règle rien lui-même : il ouvre la page « Protection contre les virus et menaces » de Sécurité Windows,
# où la personne lance l'analyse (Jarvis n'a pas le droit de toucher à la sécurité, voir jarvis_permissions).
_MENACE = (r"(?:virus|malware|maliciel|logiciels? malveillants?|programmes? malveillants?|cheval de troie|chevaux de troie|"
           r"trojan|ransomware|rancongiciel|spyware|logiciels? espions?|adware|vers? informatiques?)")
_VIRUS = re.compile(
    r"\b(?:j'ai|j'aurais|je pense avoir|je crois avoir|il y a|y a|y'a|on a|j ai)\b.{0,25}\b" + _MENACE +
    r"|\b(?:mon|ma|le|la|cet|cette|ce) " + _PC + r"\b.{0,25}\b(?:a|aurait|attrape|chope|choppe|contient|est infecte|est contamine)\b.{0,20}" + _MENACE +
    r"|\b(?:mon|ma|le|la) " + _PC + r" (?:est|serait) (?:infecte|contamine|vérole|verole)\b"
    r"|\b(?:enleve|enlever|retire|retirer|supprime|supprimer|elimine|eliminer|nettoie|nettoyer|vire|virer|detruis|detruire|"
    r"cherche|chercher|trouve|trouver|detecte|detecter|verifie|verifier|scanne|scanner|analyse|analyser|traque|traquer)[rsz]?\b.{0,30}\b" + _MENACE +
    r"|\b(?:analyse|scan|verification|recherche|detection) (?:anti[- ]?virus|antivirale?|de virus|des virus|virale)\b"
    r"|\b(?:ouvre|lance|demarre|active|affiche|montre)[rsz]?\b.{0,12}\b(?:l'|mon |le |ton )?(?:anti[- ]?virus|windows defender|defender|"
    r"securite (?:de )?windows|protection contre les virus)\b"
    r"|\b(?:est-ce que|est ce que|est-ce qu'|est ce qu')?\s*(?:j'ai|il y a|mon " + _PC + r" a)\b.{0,10}\bun " + _MENACE + r"\s*\?*$"
    r"|\bpirate\b.{0,15}\b(?:mon|ma|le) " + _PC + r"\b|\b(?:mon|ma|le) " + _PC + r" (?:est|a ete|s'est fait) pirate\b")
_PAS_INFORMATIQUE = re.compile(r"\b(?:grippe|covid|corona\w*|rhume|gastro|biologie|sante humaine|vaccin\w*|medecin|malade|fievre|"
                               r"blague|devinette|chanson|film|jeu video|c'est quoi un virus|qu'est-ce qu'un virus|comment (?:fonctionne|marche) un virus)\b")


def virus():
    ouvert = False
    for adresse in ("windowsdefender://threat", "windowsdefender:"):
        try:
            os.startfile(adresse)
            ouvert = True
            break
        except Exception:
            continue
    if ouvert:
        tu = ("J'ouvre la protection contre les virus de Windows. Clique sur « Analyse rapide » pour vérifier ton PC ; "
              "si Windows trouve une menace, il te propose de la supprimer. Si tu utilises un autre antivirus, comme Avast ou Norton, "
              "lance plutôt son analyse. Et ne donne jamais tes mots de passe à quelqu'un qui t'appelle pour un virus.")
        vous = ("J'ouvre la protection contre les virus de Windows. Cliquez sur « Analyse rapide » pour vérifier votre PC ; "
                "si Windows trouve une menace, il vous propose de la supprimer. Si vous utilisez un autre antivirus, comme Avast ou Norton, "
                "lancez plutôt son analyse. Et ne donnez jamais vos mots de passe à quelqu'un qui vous appelle pour un virus.")
    else:
        tu = ("Je n'arrive pas à ouvrir Sécurité Windows. Tape « Sécurité Windows » dans le menu Démarrer, puis "
              "« Protection contre les virus et menaces », et lance une analyse rapide.")
        vous = ("Je n'arrive pas à ouvrir Sécurité Windows. Tapez « Sécurité Windows » dans le menu Démarrer, puis "
                "« Protection contre les virus et menaces », et lancez une analyse rapide.")
    return vous if _vous() else tu


def est_virus(s):
    return bool(_VIRUS.search(s)) and not _PAS_INFORMATIQUE.search(s)


# ---------- santé de la batterie (1.84, rapport du 01/12/2026 : « faire un bilan de ma batterie » partait vers Gemini, qui répondait « impossible ») ----------
# Le niveau de charge existait déjà (jarvis_local) ; ici : l'USURE. Windows sait la dire : « powercfg /batteryreport » écrit un rapport
# (capacité d'origine, capacité à pleine charge, nombre de cycles). Lecture seule, sans droits d'administrateur, rien n'est modifié.
_BATTERIE = re.compile(r"\bbatterie\b")
_BATTERIE_SANTE = re.compile(
    r"\b(?:sante|usure|use|usee|uses|usees|fatigue|fatiguee|vieille|vieillit|vieillie|vieillissement|capacite|cycles?|bilan|diagnostic|"
    r"rapport|longevite|degradee|abimee|fichue|foutue|morte|hs|bonne|bon etat|mauvais etat|en forme|tient encore|tient toujours|"
    r"a remplacer|faut[- ]il la remplacer|dois[- ]je la remplacer|remplacer)\b")
_BATTERIE_AUTRE = re.compile(r"\b(?:telephone|portable de|tablette|manette|casque|souris|clavier|telecommande|montre|voiture|auto|moto|velo|"
                             r"trottinette|enceinte|camera|drone|musique|chanson|solo|cuisine|groupe|rock|joue|joueur|jouer|"
                             r"comment (?:changer|remplacer)|tuto\w*)\b")


def est_batterie_sante(s):
    return bool(_BATTERIE.search(s) and _BATTERIE_SANTE.search(s) and not _BATTERIE_AUTRE.search(s))


def _lire_rapport_batterie():
    """(capacité d'origine, capacité à pleine charge, cycles) en mWh, ou None si Windows ne donne rien."""
    import tempfile
    import xml.etree.ElementTree as ET
    fichier = os.path.join(tempfile.gettempdir(), "jarvis_rapport_batterie.xml")
    try:
        os.remove(fichier)
    except OSError:
        pass
    try:
        subprocess.run(["powercfg", "/batteryreport", "/xml", "/output", fichier, "/duration", "1"],
                       capture_output=True, timeout=30, creationflags=0x08000000)
        if not os.path.isfile(fichier):
            return None
        valeurs = {}
        for el in ET.parse(fichier).getroot().iter():
            nom = el.tag.split("}")[-1]
            if nom in ("DesignCapacity", "FullChargeCapacity", "CycleCount") and nom not in valeurs:
                try:
                    valeurs[nom] = int((el.text or "0").strip())
                except ValueError:
                    pass
        origine, pleine = valeurs.get("DesignCapacity", 0), valeurs.get("FullChargeCapacity", 0)
        if origine <= 0 or pleine <= 0:
            return None
        return origine, pleine, valeurs.get("CycleCount", 0)
    except Exception:
        return None
    finally:
        try:
            os.remove(fichier)
        except OSError:
            pass


def batterie_sante():
    try:
        presente = psutil.sensors_battery() is not None
    except Exception:
        presente = True
    if not presente:
        return _dire("Ce PC n'a pas de batterie : il est branché sur le secteur, il n'y a donc rien à vérifier.")
    rapport = _lire_rapport_batterie()
    if not rapport:
        return _dire("Windows ne me donne pas le rapport de la batterie de ce PC, je ne peux pas dire dans quel état elle est. "
                     "Tu peux essayer toi-même : ouvre le Terminal et tape « powercfg /batteryreport ».")
    origine, pleine, cycles = rapport
    pourcent = min(100, round(pleine * 100 / origine))
    if pourcent >= 85:
        verdict = "Elle est en très bonne santé."
    elif pourcent >= 70:
        verdict = "Elle est un peu usée, mais c'est normal avec le temps. Rien d'urgent."
    elif pourcent >= 50:
        verdict = "Elle est assez usée : elle tiendra moins longtemps qu'avant. Pense à la faire remplacer si l'autonomie te gêne."
    else:
        verdict = "Elle est très usée : il vaut mieux la faire remplacer."
    texte = f"Ta batterie garde {pourcent} % de sa capacité d'origine ({pleine // 1000} sur {origine // 1000} wattheures). " + verdict
    if cycles > 0:
        texte += f" Elle a fait {cycles} cycles de charge."
    return _dire(texte)


# ---------- « Utilise le GPU plutôt que la RAM », « libère ma RAM pour jouer » (05/12/2026) ----------
# Demandé par trois utilisateurs le même jour (PC 4f6d84, fca49c, b5c708) : les IA répondaient à côté. Jarvis dit
# simplement pourquoi ce n'est pas possible tel quel, ce qui prend la mémoire, où tourne l'IA locale, et propose le mode jeu.
# (la reconnaissance vocale écrit souvent « rame », « ranne » ou « rome » pour « RAM »)
_GRAPHIQUE = r"\b(?:gpu|g p u|carte graphique|carte video|memoire video|vram)\b"
_MEMOIRE_DITE = r"\b(?:ram|rame|ranne|rome|memoire(?: vive)?|cpu|processeur)\b"
_GPU_PLUTOT = re.compile(
    _GRAPHIQUE + r".{0,40}\b(?:plutot que|au lieu|a la place|plus que|moins|que de)\b.{0,25}" + _MEMOIRE_DITE + "|"
    + r"\b(?:plus de|plutot|mieux)\b.{0,15}" + _GRAPHIQUE + r".{0,30}\b(?:que|moins)\b.{0,25}" + _MEMOIRE_DITE + "|"
    + r"^\W*(?:jarvis\W+)?(?:utilise[rsz]?|sers[- ]toi d[eu]|passe[rsz]? (?:sur|par)|bascule[rsz]? sur|prends?|privilegie[rsz]?)"
    + r" (?:le |la |du |de la |ta |ton |ma |mon )?" + _GRAPHIQUE + r"\W*$")
_RAM_POUR_JOUER = re.compile(
    r"\b(?:libere[rsz]?|vide[rsz]?|nettoie[rsz]?|recupere[rsz]?)\b.{0,25}\b(?:ram|rame|ranne|memoire)\b.{0,50}"
    r"\b(?:jeux?|jouer|joue|gaming|game|partie)\b|"
    r"\b(?:jeux?|jouer|joue|gaming|game|partie)\b.{0,60}\b(?:libere[rsz]?|vide[rsz]?|nettoie[rsz]?|recupere[rsz]?)\b.{0,25}"
    r"\b(?:ram|rame|ranne|memoire)\b")


def _ia_locale_ou():
    """Où tourne l'IA locale (Ollama) en ce moment : une phrase, ou « » si elle n'est pas ouverte ou qu'aucun modèle
    n'est chargé. On ne demande rien si le programme Ollama ne tourne pas (pas une seconde perdue)."""
    try:
        if not any("ollama" in (p.info.get("name") or "").lower() for p in psutil.process_iter(["name"])):
            return ""
        import json
        import urllib.request
        with urllib.request.urlopen("http://localhost:11434/api/ps", timeout=1.5) as r:
            modeles = (json.loads(r.read().decode("utf-8", "replace")) or {}).get("models") or []
    except Exception as erreur:
        print("IA locale (où tourne-t-elle) :", type(erreur).__name__, erreur)
        return ""
    for m in modeles:
        taille, video = float(m.get("size") or 0), float(m.get("size_vram") or 0)
        if taille <= 0:
            continue
        nom = str(m.get("name") or "ton IA locale").split(":")[0]
        part = video / taille
        if part >= 0.95:
            return f"Ton IA locale, {nom}, tourne déjà entièrement sur la carte graphique."
        if part <= 0.05:
            return (f"Ton IA locale, {nom}, tourne sur le processeur et la mémoire vive, pas sur la carte graphique : "
                    "c'est ce qui la rend lente. Un modèle plus petit tiendrait dans la carte graphique.")
        return (f"Ton IA locale, {nom}, tourne à {part * 100:.0f} % sur la carte graphique : le reste déborde dans la "
                "mémoire vive, ce qui la ralentit. Un modèle plus petit tiendrait en entier dans la carte graphique.")
    return ""


def gpu_et_memoire():
    """« Utilise le GPU plutôt que la RAM » : pourquoi ce n'est pas possible tel quel, et ce que Jarvis peut faire."""
    par_nom, _ = processus()
    ram = psutil.virtual_memory()
    top = sorted(par_nom.items(), key=lambda x: -x[1][1])[:3]
    morceaux = ["Je ne peux pas remplacer la mémoire vive par la carte graphique : elles ne font pas le même travail, "
                "et c'est chaque programme qui choisit laquelle il utilise.",
                f"En ce moment, il te reste {_taille(ram.available)} de mémoire libre sur {_taille(ram.total)}."]
    if top:
        morceaux.append("Ce qui en prend le plus : " + _liste([f"{n} ({_taille(v[1])})" for n, v in top]) + ".")
    locale = _ia_locale_ou()
    if locale:
        morceaux.append(locale)
    morceaux.append("Pour jouer tranquille, dis « active le mode jeu » : je me fais discret. "
                    "Je ne ferme aucun programme moi-même.")
    return _dire(" ".join(morceaux))


def commande(t):
    """La réponse à dire, ou None si la demande n'est pas l'une de celles-ci."""
    s = _simple(t)
    if not s or len(s.split()) > 30:
        return None
    # 13/12/2026 (Drive) : « contrôler mon ordinateur avec mon téléphone » n'est pas un bilan de santé
    if re.search(r"\bcontrole[rsz]?\b", s) and re.search(r"\b(?:telephone|smartphone|portable|tablette|distance|manette|voix)\b", s):
        return None
    if est_virus(s):
        return virus()
    if est_batterie_sante(s):
        return batterie_sante()
    if (re.fullmatch(r"(?:pourquoi ca rame|analyse (?:mon|ce|le) (?:pc|ordinateur)(?: par toi[- ]meme)?)[ ?.!]*", s)
            or (re.search(r"\b(?:jeu|jeux|fivem|five m)\b", s)
                and re.search(r"\b(?:lent[es]*|rame[nt]*|lag(?:ue)?|saccad\w*|bugu?e[nt]*|bug|freeze\w*|se fige\w*)\b", s)
                and not re.search(r"\b(?:wi[- ]?fi|reseau|internet)\b", s))):
        try:
            return bilan()
        except (psutil.Error, OSError, ValueError, ZeroDivisionError, TypeError):
            return "Le bilan du PC est incomplet. Impossible de déterminer la cause des lenteurs."
    if _GPU_PLUTOT.search(s) or _RAM_POUR_JOUER.search(s):
        return gpu_et_memoire()
    if _DEMARRAGE_RETIRER.search(s):
        return demarrage(s)                    # le nom est cherché dans toute la phrase
    if _DEMARRAGE_LISTE.search(s):
        return demarrage()
    if _JARVIS.search(s):
        return consommation_jarvis()
    if _MEMOIRE_LIBRE.search(s) and not re.search(r"\b(?:ta|tes|souvenirs?|retenu)\b", s):
        ram = psutil.virtual_memory()
        return _dire(f"Mémoire vive : {_taille(ram.available)} libres sur {_taille(ram.total)} "
                     f"({ram.percent:.0f} % utilisés).")
    if _FAIBLE.search(s):
        return composant_faible()
    if re.search(r"\bsur quel(?:le)? (?:machine|ordinateur|ordi|pc) (?:est[- ]ce que )?(?:tu (?:tournes?|fonctionnes?)|"
                 r"(?:tournes?|fonctionnes?)[- ]tu|jarvis (?:tourne|fonctionne))(?: (?:actuellement|en ce moment))?[ ?.!\s]*$", s):
        return configuration()
    if re.fullmatch(r"(?:jarvis[, ]+)?(?:est[- ]ce que )?(?:mon|le|ce|cet|notre) (?:ordinateur|ordi|pc|processeur|cpu) "
                    r"est(?:[- ]il)? (?:tres |beaucoup |trop |fortement )?(?:sollicite|charge|sature)"
                    r"(?: (?:actuellement|en ce moment|maintenant))?[ ?.!\s]*", s):
        import jarvis_systeme
        cpu = charge_processeur() if jarvis_systeme.mesures.get("pret") else psutil.cpu_percent(interval=0.25)
        ram = psutil.virtual_memory()
        return _dire(f"Le processeur est utilisé à {cpu:.0f} % et la mémoire vive à {ram.percent:.0f} %.")
    if _CONFIG.search(s):
        return configuration()
    if _ACCELERER.search(s) and re.search(_SUJET_PC, s):      # « parle plus vite » n'est pas pour le PC
        return accelerer(ram_seulement=bool(re.search(r"\b(?:ram|memoire)\b", s)) and not re.search(r"\b(?:rapide|vite)\b", s))
    if re.search(r"\b(?:pc|ordinateur|ordi|processeur|cpu)\b", s) and re.search(r"\b(?:chauffe|surchauffe|temperature)\b", s):
        try:
            sondes = psutil.sensors_temperatures()
            valeurs = [m.current for k, liste in sondes.items() for m in liste
                       if re.search(r"cpu|coretemp|k10temp|zenpower", k, re.I) and m.current and 0 < m.current < 130]
        except (AttributeError, OSError, TypeError, NotImplementedError, psutil.Error):
            valeurs = []
        mesure = (f"La sonde la plus chaude du processeur indique {max(valeurs):.0f} degrés."
                  if valeurs else "Je ne peux pas lire la température du processeur sur ce PC. Sa charge ne suffit pas à savoir s'il chauffe.")
        if re.search(r"\b(?:chauffe|surchauffe)\b", s) and not re.search(r"\btemperature\b", s):
            return gourmands("cpu", temperature=mesure)
        return mesure
    if (re.search(r"\b(?:quel\w*|qui|montre\w*|liste)\b", s)
            and re.search(r"\b(?:programme|processus|appli|application|logiciel)s?\b", s)
            and re.search(r"\b(?:utilise\w*|consomme\w*|occupe\w*|sollicite\w*|prend\w*|gourmand\w*)\b", s)
            and re.search(r"\b(?:processeur|cpu|ram|memoire vive)\b", s)):
        return gourmands("cpu" if re.search(_CPU, s) else "ram")
    if _GOURMAND.search(s) and (re.search(_RESSOURCE, s) or re.search(r"\bconsomme\w*\b.{0,12}\ble plus\b|\bplombe\w*\b", s)) and not re.search(r"\bpourquoi tu\b|\bpourquoi (?:est-ce que )?jarvis\b", s):
        if re.search(_RAM, s) and not re.search(_CPU, s):
            return gourmands("ram")
        if re.search(_CPU, s) and not re.search(_RAM, s):
            return gourmands("cpu")
        return gourmands("tout")
    if _BILAN.search(s):
        return bilan()
    return None
