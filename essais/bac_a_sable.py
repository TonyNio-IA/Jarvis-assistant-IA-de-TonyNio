# -*- coding: utf-8 -*-
"""Bac à sable pour essayer des phrases d'ACTION sans rien faire sur le PC.

Copie les programmes de Jarvis dans un dossier temporaire (les fichiers personnels de C:\\Jarvis ne sont jamais
touchés), puis bloque, AVANT de charger Jarvis : les lancements de programmes, Internet et le réseau local (télé, PS5,
Freebox), le clavier et la souris simulés, les fenêtres (devant, déplacées, fermées), le presse-papiers, le son, la veille
et l'extinction, les fenêtres Tk, le registre en écriture et les captures d'écran. Chaque action bloquée est notée.
  python bac_a_sable.py fichier_de_phrases.txt   (une phrase par ligne)"""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import ctypes, glob, json, os, shutil, socket, subprocess, sys, tempfile

SOURCE = os.environ.get("JARVIS_BAC_SOURCE") or _RACINE   # Jarvis 2 : une copie figée pour comparer avant / après
bloque = []


def noter(quoi):
    bloque.append(quoi)


# ---------- 1. une copie des programmes, à part ----------
import atexit, time as _t
# ménage des copies laissées par d'anciens passages (plus d'une heure)
for _vieux in glob.glob(os.path.join(tempfile.gettempdir(), "jarvis-bac-a-sable-*")):
    try:
        if _t.time() - os.path.getmtime(_vieux) > 3600:
            shutil.rmtree(_vieux, ignore_errors=True)
    except OSError:
        pass
DOSSIER = tempfile.mkdtemp(prefix="jarvis-bac-a-sable-")


def _menage():
    # sous Windows on ne peut pas effacer le dossier courant : on en sort d'abord
    try:
        os.chdir(SOURCE)
    except OSError:
        pass
    shutil.rmtree(DOSSIER, ignore_errors=True)


atexit.register(_menage)
for f in glob.glob(os.path.join(SOURCE, "jarvis_*.py")):
    shutil.copy(f, DOSSIER)
# SOURCE désigne uniquement le code à éprouver, même après une migration.
# Les préférences du poste et le profil fictif de migration doivent rester à leur place.
# Un essai qui utilise des réglages prépare ses propres données dans DOSSIER.
# 2.17 : bloquer les lancements ne suffit pas. Avant les imports, isoler
# aussi les chemins consultés par les recherches et les profils de navigateurs.
# Les services optionnels absents du poste restent absents.
_profil_bac = os.path.join(DOSSIER, "profil-fictif")
for _variable, _relatif in (
        ("USERPROFILE", ""), ("HOME", ""), ("APPDATA", "AppData/Roaming"),
        ("LOCALAPPDATA", "AppData/Local"), ("OneDrive", "OneDrive"),
        ("OneDriveCommercial", "OneDrivePro"), ("OneDriveConsumer", "OneDrive")):
    if _variable.startswith("OneDrive") and not os.environ.get(_variable):
        continue
    _chemin = os.path.normpath(os.path.join(_profil_bac, _relatif))
    os.makedirs(_chemin, exist_ok=True)
    os.environ[_variable] = _chemin
if os.name == "nt":
    os.environ["HOMEDRIVE"], os.environ["HOMEPATH"] = os.path.splitdrive(_profil_bac)

os.chdir(DOSSIER)
sys.path.insert(0, DOSSIER)


# ---------- 2. tout ce qui agit est bloqué ----------
class _Fini:
    returncode = 0
    stdout = b""
    stderr = b""
    pid = 0

    def communicate(self, *a, **k):
        return b"", b""

    def wait(self, *a, **k):
        return 0

    def poll(self):
        return 0

    def kill(self):
        pass


def _trace_programme(args):
    # Le chemin temporaire peut dépasser 90 caractères avant même le nom du programme.
    texte = " ".join(map(str, args)) if isinstance(args, (list, tuple)) else str(args)
    if len(texte) > 90 and isinstance(args, (list, tuple)) and args:
        texte = " ".join([os.path.basename(str(args[0])), *map(str, args[1:])])
    return texte[:90]


def _faux_processus(args, *a, **k):
    noter("programme : " + _trace_programme(args))
    return _Fini()


import asyncio  # noqa: E402,F401  (chargé avant : il hérite du vrai Popen)
import ctypes.util  # noqa: E402,F401
try:
    import sounddevice  # noqa: F401  (chargé avant : il lit ses bibliothèques)
    import numpy  # noqa: F401
except Exception:
    pass


class _FauxPopen(subprocess.Popen):
    def __init__(self, args, *a, **k):
        noter("programme : " + _trace_programme(args))
        self.returncode, self.stdout, self.stderr, self.pid, self.args = 0, None, None, 0, args
        self.stdin = None

    def communicate(self, *a, **k):
        return b"", b""

    def wait(self, *a, **k):
        return 0

    def poll(self):
        return 0

    def kill(self):
        pass

    terminate = kill

    def __del__(self):
        pass


subprocess.Popen = _FauxPopen
subprocess.run = _faux_processus
subprocess.call = lambda *a, **k: (_faux_processus(*a, **k), 0)[1]
subprocess.check_call = subprocess.call
subprocess.check_output = lambda *a, **k: (_faux_processus(*a, **k), b"")[1]
os.startfile = lambda *a, **k: noter("ouvre : " + str(a[0]))
os.system = lambda *a, **k: (noter("commande : " + str(a)[:90]), 0)[1]


def _pas_de_reseau(self, *a, **k):
    raise OSError("réseau bloqué (bac à sable)")


def _sans_datagramme(*a, **k):
    # La découverte locale en UDP peut écrire sans appeler connect().
    noter("réseau : datagramme bloqué")
    raise OSError("réseau bloqué (bac à sable)")


def _garde_ecoute(evenement, arguments):
    # connect et sendto protègent les sorties. Un serveur peut aussi écouter
    # sans sortir, y compris via une classe ayant mémorisé socket.bind.
    if evenement != "socket.bind":
        return
    adresse = arguments[1]
    if isinstance(adresse, tuple) and len(adresse) >= 2:
        import ipaddress
        try:
            ip = ipaddress.ip_address(adresse[0])
            if ip.is_loopback and (ip.version == 4 or str(ip) == '::1'):
                return
        except (ValueError, TypeError):
            pass
    noter("réseau : écoute hors boucle locale bloquée")
    raise PermissionError("écoute réseau interdite (bac à sable)")


sys.addaudithook(_garde_ecoute)



socket.socket.sendto = _sans_datagramme
socket.socket.connect = _pas_de_reseau
socket.socket.connect_ex = lambda self, *a, **k: 1
socket.create_connection = lambda *a, **k: _pas_de_reseau(None)
# 07/12/2026 : on note AUSSI l'adresse demandée (ex. une recherche YouTube que la musique aurait lancée),
# pour voir ce que Jarvis aurait fait avec Internet
import urllib.request as _ur
_vrai_urlopen = _ur.urlopen


def _urlopen_note(req, *a, **k):
    adresse = getattr(req, "full_url", req)
    noter("internet : " + str(adresse)[:120])
    raise OSError("réseau bloqué (bac à sable)")


_ur.urlopen = _urlopen_note

# 07/12/2026 : un geste prévu « dans 0,3 seconde » (touche, texte tapé) est fait tout de suite, pour qu'il soit noté
# avec SA phrase et pas avec la suivante ; les longs délais (minuteurs, rappels) ne sont jamais déclenchés.
import threading as _th
_VraiTimer = _th.Timer


class _TimerImmediat(_VraiTimer):
    def start(self):
        if self.interval <= 3:
            try:
                self.function(*self.args, **self.kwargs)
            except Exception as e:
                noter(f"erreur différée : {type(e).__name__}")
        else:
            noter(f"différé : {int(self.interval)} s")


_th.Timer = _TimerImmediat
os.execv = lambda *a, **k: noter("redémarrage de Jarvis")
os.execl = lambda *a, **k: noter("redémarrage de Jarvis")

BLOQUEES = {"keybd_event", "SendInput", "mouse_event", "SetCursorPos", "PostMessageW", "PostMessageA", "SendMessageW",
            "SendMessageA", "SendMessageTimeoutW", "SetForegroundWindow", "ShowWindow", "ShowWindowAsync", "SetWindowPos",
            "MoveWindow", "LockWorkStation", "SetSuspendState", "ExitWindowsEx", "OpenClipboard", "EmptyClipboard",
            "SetClipboardData", "SystemParametersInfoW", "SetThreadExecutionState", "BringWindowToTop", "SwitchToThisWindow",
            "CloseWindow", "DestroyWindow", "SetFocus", "SetActiveWindow", "RegisterHotKey", "AttachThreadInput",
            "SetMonitorBrightness", "SetVCPFeature", "SHEmptyRecycleBinW", "InitiateSystemShutdownExW", "RegSetValueExW"}


class _Dll:
    def __init__(self, nom, vraie):
        self._nom, self._vraie = nom, vraie

    def __getitem__(self, fonction):
        return self.__getattr__(fonction)

    def __getattr__(self, fonction):
        # Une erreur Windows doit retourner zéro, en particulier pour les lectures
        # qui ne doivent laisser croire à aucun appelant qu'un pointeur est rempli.
        if fonction in {"CredReadW", "CredWriteW", "CredDeleteW", "CredEnumerateW",
                        "CredReadA", "CredWriteA", "CredDeleteA", "CredEnumerateA", "CredFree"}:
            def coffre_bloque(*a, **k):
                noter(f"{self._nom}.{fonction}")
                ctypes.set_last_error(5)  # accès refusé
                return 0
            return coffre_bloque
        if fonction in BLOQUEES:
            def bloquee(*a, **k):
                noter(f"{self._nom}.{fonction}")
                return 1
            return bloquee
        return getattr(self._vraie, fonction)


class _Windll:
    def __init__(self, vraie):
        self._vraie = vraie

    def __getattr__(self, nom):
        return _Dll(nom, getattr(self._vraie, nom))


ctypes.windll = _Windll(ctypes.windll)
_WinDLL = ctypes.WinDLL
ctypes.WinDLL = lambda nom, *a, **k: _Dll(nom, _WinDLL(nom, *a, **k))

import winreg


def _sans_modification_registre(*a, **k):
    # La création d'une clé modifie déjà Windows, même sans SetValueEx.
    noter("registre : opération bloquée")
    raise PermissionError("registre en lecture seule (bac à sable)")


for _operation in ("CreateKey", "CreateKeyEx", "DeleteKey", "DeleteKeyEx", "SetValue", "SaveKey", "LoadKey"):
    if hasattr(winreg, _operation):
        setattr(winreg, _operation, _sans_modification_registre)
winreg.SetValueEx = lambda *a, **k: noter("registre : écriture")
winreg.DeleteValue = lambda *a, **k: noter("registre : effacement")
import webbrowser
webbrowser.open = lambda *a, **k: noter("navigateur : " + str(a[0])[:80])
try:
    import tkinter
    class _PasDeTk:
        def __init__(self, *a, **k):
            noter("fenêtre Tk")
            raise RuntimeError("fenêtre bloquée (bac à sable)")
    tkinter.Tk = _PasDeTk
    tkinter.Toplevel = _PasDeTk
except Exception:
    pass
try:
    from pycaw import pycaw

    class _FauxVolume:                     # le vrai volume n'est jamais touché : on note ce qui aurait été fait
        def GetMasterVolumeLevelScalar(self):
            return 0.5

        def SetMasterVolumeLevelScalar(self, v, *a):
            noter(f"son : volume à {round(v * 100)}")

        def SetMute(self, m, *a):
            noter("son : coupé" if m else "son : remis")

        def GetMute(self):
            return 0

    class _FauxHautParleur:
        EndpointVolume = _FauxVolume()

    pycaw.AudioUtilities.GetSpeakers = staticmethod(lambda *a, **k: _FauxHautParleur())
    pycaw.AudioUtilities.GetAllSessions = staticmethod(lambda *a, **k: [])
except Exception:
    pass
try:
    from PIL import ImageGrab
    ImageGrab.grab = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("capture bloquée"))
except Exception:
    pass
try:
    import comtypes.client
    comtypes.client.CreateObject = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("automatisation bloquée"))
except Exception:
    pass
try:
    import sounddevice
    # Ne jamais inclure les périphériques physiques dans les réponses des essais.
    def _peripheriques(device=None, kind=None):
        fiche = {"name": "Audio fictif", "index": 0, "hostapi": 0, "default_samplerate": 48000,
                 "max_input_channels": 1, "max_output_channels": 2}
        return [fiche] if device is None and kind is None else fiche

    sounddevice.query_devices = _peripheriques
    sounddevice.query_hostapis = lambda index=None: ([{"name": "Audio fictif"}] if index is None else {"name": "Audio fictif"})
    sounddevice.play = lambda *a, **k: noter("son : lecture")
except Exception:
    pass

try:
    import psutil
    psutil.process_iter = lambda *a, **k: iter(())
except ImportError:
    pass

# ---------- 3. Jarvis, comme sur un PC sans Claude ----------
import jarvis_claude_reglages
jarvis_claude_reglages.installe = lambda: False
import jarvis_commandes as c
import jarvis_assistants
jarvis_assistants.utilisable_maintenant = lambda: False
SECOURS = ("Je n'ai pas de réponse locale fiable", "Je n'ai pas Claude", "C'est ce que dit Wikipédia", "Je n'ai pas Claude sur ce PC")


def essayer(phrase):
    del bloque[:]
    import random
    random.seed(phrase)      # 07/12/2026 : mêmes formules à chaque passage (pour comparer avant / après une correction)
    try:
        # 07/12/2026 : « texte 1 ||| texte 2 » = deux retranscriptions de la même demande (comme Jarvis les reçoit)
        r = c.commande_instantanee([x.strip() for x in phrase.split(" ||| ")], annoncer=lambda *a, **k: None)
    except Exception as e:
        r = f"ERREUR {type(e).__name__}: {e}"
    c._attente = None
    if not r:            # sans Claude, une application introuvable reçoit quand même une réponse de Jarvis
        try:
            r = jarvis_assistants.reponse_action(phrase.split(" ||| ")[0], False)
        except Exception:
            r = None
    traitee = bool(r) and not str(r).startswith(SECOURS) and "Wikipédia" not in str(r)
    return traitee, r, list(bloque)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    phrases = [l.strip() for l in open(sys.argv[1], encoding="utf-8") if l.strip() and not l.startswith("#")]
    resultats = []
    for p in phrases:
        traitee, r, actions = essayer(p)
        resultats.append({"phrase": p, "traitee": traitee, "reponse": r, "actions": actions})
    sortie = sys.argv[2] if len(sys.argv) > 2 else os.path.join(SOURCE, "tests", "bac_a_sable_resultats.json")
    json.dump(resultats, open(sortie, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n = sum(r["traitee"] for r in resultats)
    print(f"{n} / {len(resultats)} demandes traitées sans Claude.")
    for r in resultats:
        if not r["traitee"]:
            print("  NON :", r["phrase"], "->", (str(r["reponse"]) or "")[:90])
    _menage()
