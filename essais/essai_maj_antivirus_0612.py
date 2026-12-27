# -*- coding: utf-8 -*-
"""Essai (06/12/2026, PC 921d80) : quand Windows refuse d'enregistrer le fichier de mise à jour partout
(« [Errno 22] Invalid argument »), Jarvis parle d'antivirus, jamais de la connexion Internet.
Tout est faux et provisoire : aucun téléchargement, aucune fenêtre, aucun Bloc-notes, rien d'écrit hors d'un dossier provisoire."""
import os, sys, tempfile
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis-essai-maj-antivirus-")
os.environ["JARVIS_DONNEES_ESSAI"] = PROVISOIRE
os.environ["TMPDIR"] = os.environ["TEMP"] = os.environ["TMP"] = os.path.join(PROVISOIRE, "temp")
os.environ["LOCALAPPDATA"] = os.path.join(PROVISOIRE, "local")
os.environ["USERPROFILE"] = os.environ["HOME"] = os.path.join(PROVISOIRE, "profil")   # dossier de secours n° 2 (~)
os.makedirs(os.environ["USERPROFILE"], exist_ok=True)
os.makedirs(os.environ["TEMP"], exist_ok=True)
os.makedirs(os.environ["LOCALAPPDATA"], exist_ok=True)
tempfile.tempdir = None
sys.path.insert(0, _RACINE)
import jarvis_maj as M

reussis, rates = 0, []


def verifier(nom, condition, detail=""):
    global reussis
    if condition:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATE", nom, f" [{detail}]" if detail else "")


verifier("tout se passe dans le dossier provisoire", M.FICHIER_ECHECS.startswith(PROVISOIRE)
         and tempfile.gettempdir().startswith(PROVISOIRE), M.FICHIER_ECHECS)

print("1. La cause d'après l'erreur")
e22 = OSError(22, "Invalid argument", "C:\\x")
verifier("Errno 22 : antivirus", M._cause_de(e22) == "antivirus")
e225 = OSError(22, "virus", "C:\\x")
e225.winerror = 225
verifier("WinError 225 (fichier infecté selon Windows) reconnu", M._ecriture_refusee(e225) and M._cause_de(e225) == "antivirus")
verifier("accès refusé : reste « droits »", M._cause_de(PermissionError(13, "Permission denied")) == "droits")
verifier("plus de place : reste « disque »", M._cause_de(OSError(28, "No space")) == "disque")
import urllib.error
verifier("vraie coupure Internet : reste « réseau »", M._cause_de(urllib.error.URLError("hors ligne")) == "reseau")
verifier("fichier disparu : antivirus", M._cause_de(FileNotFoundError(2, "x")) == "antivirus")

print("2. Le vrai parcours d'une mise à jour bloquée (manifeste reçu, fichier refusé partout)")
ecrits = []


def refuse(programme):
    ecrits.append(programme)
    raise OSError(22, "Invalid argument", programme)


class FauxProcessus:
    def __init__(self, *a, **k):
        pass

    def communicate(self, *a, **k):
        return b"", b""


M.charger_manifeste = lambda cible=None: ({"_cle": "essai", "code": {}}, b"{}", b"sig")
M._ecrire_installateur = refuse
M._ouvrir_aide = lambda *a, **k: None
M.subprocess.Popen = FauxProcessus
M.diagnostiquer = lambda reseau=False: {"cause": "", "libre_mo": 50000, "ecriture": True, "reseau": True}
M.disponible = ("2.06", "Jarvis 2.06")
M._installation_lancee_le = 0
phrase1 = M.installer()
print("     1er essai :", phrase1)
verifier("le fichier a été essayé dans le dossier temporaire puis dans un dossier de secours", len(ecrits) >= 2, str(ecrits))
dedans = lambda e: os.path.normcase(os.path.realpath(os.path.dirname(e))).startswith(os.path.normcase(os.path.realpath(PROVISOIRE)))
verifier("aucun essai d'écriture hors du dossier provisoire", all(dedans(e) for e in ecrits), str(ecrits))
verifier("1er essai : il parle d'antivirus", "antivirus" in phrase1.lower(), phrase1)
verifier("1er essai : il ne demande pas de vérifier la connexion", "vérifie la connexion" not in phrase1.lower(), phrase1)
verifier("1er essai : il dit que ce n'est pas la connexion", "pas ta connexion" in phrase1.lower(), phrase1)
M._installation_lancee_le = 0
phrase2 = M.installer()
print("     2e essai :", phrase2)
verifier("2e essai : l'aide est donnée, avec l'antivirus", "antivirus" in phrase2.lower() and "bloc-notes" in phrase2.lower(), phrase2)
verifier("2e essai : pas « vérifie la connexion »", "vérifie la connexion" not in phrase2.lower(), phrase2)
echecs = M._lire_echecs()
verifier("cause notée pour le rapport : antivirus", echecs.get("cause") == "antivirus", str(echecs))
aide = M.texte_aide_blocage("telechargement", "antivirus", {})
verifier("la marche à suivre commence par l'antivirus", "CE QUI BLOQUE : un antivirus" in aide, aide[:200])
explication = M.explication_echec_maj()
verifier("« pourquoi ta mise à jour a raté » : antivirus, pas la connexion",
         "antivirus" in explication and "souvent la connexion" not in explication, explication)

print("3. Une vraie coupure Internet garde son message")
def coupure(programme):
    raise urllib.error.URLError("hors ligne")
M._ecrire_installateur = coupure
M._lire_echecs = lambda: {}
M.FICHIER_ECHECS = os.path.join(PROVISOIRE, "echecs_reseau.json")
M._installation_lancee_le = 0
M.disponible = ("2.07", "Jarvis 2.07")
phrase3 = M.installer()
verifier("coupure Internet : il demande bien de vérifier la connexion", "connexion internet" in phrase3.lower(), phrase3)

print(f"{reussis} réussis, {len(rates)} ratés.")
if rates:
    print("Ratés :", " | ".join(rates))
    sys.exit(1)
