# -*- coding: utf-8 -*-
"""
JARVIS - les rappels sont aussi confiés à Windows (Planificateur de tâches).

Quand Jarvis tourne, c'est lui qui dit le rappel, comme avant. Mais si Jarvis est fermé ou planté à ce moment-là,
Windows lance ce fichier, qui affiche le rappel dans une petite fenêtre : un rappel n'est plus jamais perdu.
  - une tâche par rappel prévu dans plus de 5 minutes, rangée dans le dossier « Jarvis » du Planificateur ;
  - la tâche ne contient pas le texte du rappel, seulement un numéro ; le texte reste dans rappels.json ;
  - elle se supprime toute seule une fois passée, et Jarvis retire celles des rappels annulés ;
  - aucun droit d'administrateur : ce sont des tâches de l'utilisateur.
Lancé par Windows :  pythonw jarvis_rappels_windows.py <numéro>
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from xml.sax.saxutils import escape

import jarvis_config
import jarvis_fichier_partage

PREFIXE = "\\Jarvis\\Rappel-"
FICHIER_RAPPELS = jarvis_config.chemin("rappels.json")
FICHIER_VIE = jarvis_config.chemin("jarvis_en_vie.txt")      # Jarvis y écrit l'heure toutes les 20 secondes
AVANCE_MIN = 5 * 60          # un rappel à moins de 5 minutes n'est pas confié à Windows
RETARD_TACHE = 20            # la tâche part 20 secondes après l'heure : Jarvis, s'il tourne, a déjà dit le rappel
MAX_TACHES = 40
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_actif = False               # mis à Vrai par Jarvis à son démarrage (jamais pendant les essais)
_demande = threading.Event()
_verrou = threading.Lock()
_dernier_battement = 0.0
_erreur_dite = False
_marque_compte = None        # 2.24 : ce qui distingue les tâches de ce compte Windows
_anciennes_vues = False


def _marque():
    """2.24 (PC partagé) : le Planificateur est commun à tous les comptes Windows. Huit signes du numéro du compte (à sens unique,
    sans nom) sont ajoutés au nom de ses tâches. Vide si Windows ne donne pas de numéro : les noms d'avant."""
    global _marque_compte
    if _marque_compte is None:
        try:
            import jarvis_compte
            _marque_compte = (jarvis_compte.numero_compte() or "")[:8]
        except Exception:
            _marque_compte = ""
    return _marque_compte


def _suffixe(ident):
    return f"{_marque()}-{ident}" if _marque() else ident


def empreinte(r):
    """Le numéro d'un rappel : il change si l'heure ou le texte change (un rappel répété a donc une tâche par fois)."""
    return hashlib.sha256(f"{int(r.get('quand', 0))}|{r.get('message', '')}".encode("utf-8")).hexdigest()[:12]


def _schtasks(*arguments, delai=30):
    return subprocess.run(["schtasks", *arguments], capture_output=True, timeout=delai, creationflags=SANS_FENETRE)


def _python():
    dossier = os.path.dirname(sys.executable)
    sans_console = os.path.join(dossier, "pythonw.exe")
    return sans_console if os.path.exists(sans_console) else sys.executable


def _xml(quand, ident):
    debut = datetime.datetime.fromtimestamp(quand + RETARD_TACHE).replace(microsecond=0)
    fin = debut + datetime.timedelta(days=3)                   # PC éteint à l'heure dite : rattrapé pendant 3 jours
    utilisateur = (os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get("USERNAME", "")).strip("\\")
    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Rappel de Jarvis : affiché par Windows si Jarvis est fermé à ce moment-là.</Description></RegistrationInfo>
  <Triggers><TimeTrigger><StartBoundary>{debut.isoformat()}</StartBoundary><EndBoundary>{fin.isoformat()}</EndBoundary><Enabled>true</Enabled></TimeTrigger></Triggers>
  <Principals><Principal id="Author"><UserId>{escape(utilisateur)}</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><ExecutionTimeLimit>PT1H</ExecutionTimeLimit><DeleteExpiredTaskAfter>PT0S</DeleteExpiredTaskAfter><Enabled>true</Enabled></Settings>
  <Actions Context="Author"><Exec><Command>{escape(_python())}</Command><Arguments>"{escape(os.path.abspath(__file__))}" {_suffixe(ident)}</Arguments><WorkingDirectory>{escape(jarvis_config.DOSSIER)}</WorkingDirectory></Exec></Actions>
</Task>"""


def creer(r):
    """Crée (ou remplace) la tâche Windows de ce rappel. Renvoie True si Windows l'a acceptée."""
    ident = empreinte(r)
    fichier = os.path.join(tempfile.gettempdir(), f"jarvis-rappel-{ident}.xml")
    try:
        with open(fichier, "w", encoding="utf-16") as f:
            f.write(_xml(r["quand"], ident))
        resultat = _schtasks("/Create", "/TN", PREFIXE + _suffixe(ident), "/XML", fichier, "/F")
        if resultat.returncode != 0:
            raise OSError((resultat.stderr or resultat.stdout).decode("cp850", "replace").strip()[:200])
        return True
    finally:
        try:
            os.remove(fichier)
        except OSError:
            pass


def supprimer(ident):
    return _schtasks("/Delete", "/TN", PREFIXE + _suffixe(ident), "/F").returncode == 0


def existantes():
    """Les numéros des tâches « Rappel » de CE compte déjà dans le Planificateur (jamais celles d'un autre compte)."""
    debut = _suffixe("")
    return {n[len(debut):] for n in _noms() if n.startswith(debut) and re.fullmatch("[0-9a-f]{12}", n[len(debut):])}


def _ancienne_a_moi(nom):
    """Le texte et l'heure peuvent coïncider chez deux comptes. Vérifier la tâche elle-même."""
    try:
        import xml.etree.ElementTree as ET
        import jarvis_compte
        sid = jarvis_compte.sid_courant()
        if not sid or not re.fullmatch(r"S-1-(?:\d+-)+\d+", sid):
            return False
        resultat = _schtasks("/Query", "/TN", PREFIXE + nom, "/XML")
        if resultat.returncode or not 0 < len(resultat.stdout) <= 131072:
            return False
        brut = resultat.stdout
        if brut.startswith((b"\xff\xfe", b"\xfe\xff")):
            texte = brut.decode("utf-16")
        else:
            texte = brut.decode("utf-8-sig")
        if "<!DOCTYPE" in texte:
            return False
        racine = ET.fromstring(texte.strip())
        principaux = racine.findall("./{*}Principals/{*}Principal")
        actions = racine.findall("./{*}Actions/*")
        if len(principaux) != 1 or len(actions) != 1 or actions[0].tag.split("}")[-1] != "Exec":
            return False
        personnes = principaux[0].findall("{*}UserId")
        if len(personnes) != 1 or personnes[0].text != sid:
            return False
        commande = actions[0].findtext("{*}Arguments", "")
        return commande == f'"{os.path.abspath(__file__)}" {nom}'
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError, ET.ParseError):
        return False


def _retirer_anciennes(voulus):
    """Une fois par démarrage : les tâches au nom d'avant la 2.24 ne sont retirées que si leur rappel est à ce compte et a déjà sa
    nouvelle tâche. Les autres (peut-être à un autre compte) sont laissées : Windows les efface après leur date."""
    global _anciennes_vues
    if _anciennes_vues or not _marque():
        return
    for nom in _noms() & set(voulus):
        if _ancienne_a_moi(nom):
            _schtasks("/Delete", "/TN", PREFIXE + nom, "/F")
    _anciennes_vues = True


def _noms():
    """La fin du nom de toutes les tâches « Rappel » de Jarvis que Windows montre à ce compte."""
    sortie = _schtasks("/Query", "/FO", "CSV", "/NH", delai=60).stdout.decode("cp850", "replace")
    trouvees = set()
    for ligne in sortie.splitlines():
        nom = ligne.split('","')[0].strip('"')
        if nom.lower().startswith(PREFIXE.lower()):
            trouvees.add(nom[len(PREFIXE):])
    return trouvees


def synchroniser(rappels=None):
    """Met le Planificateur d'accord avec rappels.json : crée les tâches qui manquent, retire celles en trop."""
    global _erreur_dite
    with _verrou:
        try:
            rappels = _lire(strict=True) if rappels is None else rappels
            maintenant = time.time()
            voulus = {}
            for r in sorted(rappels, key=lambda x: x.get("quand", 0)):
                if r.get("quand", 0) - maintenant > AVANCE_MIN and len(voulus) < MAX_TACHES:
                    voulus[empreinte(r)] = r
            deja = existantes()
            for ident in deja - set(voulus):
                supprimer(ident)
            crees = sum(1 for ident, r in voulus.items() if ident not in deja and creer(r))
            if crees + len(deja & set(voulus)) == len(voulus):
                _retirer_anciennes(voulus)
            if crees or deja - set(voulus):
                print(f"(Rappels confiés à Windows : {len(voulus)} en place.)")
            return len(voulus)
        except Exception as erreur:
            if not _erreur_dite:                               # dit une fois, pas à chaque rappel
                _erreur_dite = True
                print("(Rappels : Windows n'a pas pris la tâche de secours :", type(erreur).__name__, erreur, ")")
            return None


def activer():
    """Au démarrage de Jarvis : les rappels sont désormais doublés par Windows."""
    global _actif
    if _actif or os.name != "nt":
        return
    _actif = True

    def boucle():
        while True:
            _demande.wait()
            time.sleep(1.5)                                    # plusieurs écritures de suite : une seule mise à jour
            _demande.clear()
            synchroniser()
    threading.Thread(target=boucle, daemon=True, name="rappels-windows").start()
    _demande.set()


def a_change():
    """rappels.json vient d'être écrit : le Planificateur sera mis d'accord, en arrière-plan."""
    if _actif:
        _demande.set()


def battement():
    """Jarvis signale qu'il tourne (au plus une écriture toutes les 20 secondes)."""
    global _dernier_battement
    if time.time() - _dernier_battement < 20:
        return
    _dernier_battement = time.time()
    try:
        with open(FICHIER_VIE, "w", encoding="utf-8") as f:
            f.write(str(int(_dernier_battement)))
    except OSError:
        pass


# ---------- Côté Windows : Jarvis est-il là ? Sinon, on affiche le rappel ----------

def _lire(strict=False):
    """Les rappels ; None si le fichier ne peut pas être lu pour l'instant (strict : l'erreur remonte). 15/12/2026 : une
    erreur de lecture n'est plus prise pour « aucun rappel » (ça faisait retirer toutes les tâches, ou ne pas afficher
    le rappel)."""
    try:
        return jarvis_fichier_partage.lire_liste(FICHIER_RAPPELS)
    except OSError:
        if strict:
            raise
        return None


def _ecrire(rappels):
    jarvis_fichier_partage.ecrire_liste(FICHIER_RAPPELS, rappels)


def jarvis_en_vie():
    try:
        return time.time() - os.path.getmtime(FICHIER_VIE) < 50
    except OSError:
        return False


def _prochaine_fois(jours, h, m, apres):
    base = datetime.datetime.fromtimestamp(apres)
    for ecart in range(0, 8):
        cible = (base + datetime.timedelta(days=ecart)).replace(hour=h, minute=m, second=0, microsecond=0)
        if cible.weekday() in jours and cible.timestamp() > apres:
            return cible.timestamp()
    return apres + 7 * 86400


def texte_du_rappel(r):
    message, pour = str(r.get("message", "")), r.get("pour")
    if pour and message.startswith("Rappel : "):
        return f"Rappel pour {pour} : " + message[len("Rappel : "):]
    return message


def secours(ident, attente=40, attente_jarvis=90, afficher=None):
    """Lancé par Windows à l'heure du rappel. Si Jarvis s'en est occupé, rien. Sinon : la fenêtre du rappel.
    Renvoie le texte affiché, ou None."""
    if "-" in str(ident) and (not _marque() or not str(ident).startswith(_marque()+"-") or str(ident).count("-") != 1):
        return None
    ident = str(ident).rsplit("-", 1)[-1]                      # (« compte-numéro », ou le numéro seul d'une tâche d'avant)
    debut = time.time()
    limite = debut + attente
    r = None
    while True:
        liste = _lire()
        if liste is not None:                                  # illisible pour l'instant : on attend, sans conclure
            r = next((x for x in liste if empreinte(x) == ident), None)
            if r is None:
                return None                                    # Jarvis l'a dit (ou le rappel a été annulé)
        if jarvis_en_vie():
            limite = max(limite, debut + attente_jarvis)       # Jarvis tourne : on lui laisse le temps
        if time.time() >= limite:
            break
        time.sleep(min(3, max(0.2, limite - time.time())))
    if r is None:
        return None                                            # jamais lu : rien de sûr à afficher
    suivant = None
    try:                                                       # sous le verrou partagé avec Jarvis
        with jarvis_fichier_partage.verrou(FICHIER_RAPPELS):
            actuels = _lire(strict=True)
            if not any(empreinte(x) == ident for x in actuels):
                return None                                    # Jarvis vient de le dire
            restants = [x for x in actuels if empreinte(x) != ident]
            if r.get("repete"):                                # rappel répété : la fois suivante est reprogrammée
                q = time.localtime(r["quand"])
                suivant = dict(r, quand=_prochaine_fois(r["repete"], q.tm_hour, q.tm_min, time.time()))
                restants.append(suivant)
            _ecrire(restants)
    except OSError:
        suivant = None                                         # fichier non mis à jour : le rappel est affiché quand même
    if suivant:
        try:
            creer(suivant)
        except Exception:
            pass
    texte = texte_du_rappel(r)
    (afficher or _fenetre)(texte, r.get("quand", time.time()))
    return texte


def _fenetre(texte, quand):
    import tkinter as tk
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
    except Exception:
        pass
    racine = tk.Tk()
    racine.title("Jarvis - Rappel")
    try:
        import jarvis_theme_fenetre
        T = jarvis_theme_fenetre.appliquer(racine)
        jarvis_theme_fenetre.bandeau(racine, T, "J A R V I S    /    RAPPEL")
    except Exception:
        T = {"FOND": "#0b1420", "ACCENT": "#ff8c42", "TEXTE": "#e8eef5", "DISCRET": "#8a9bb0", "ENCRE": "#0b1420"}
    racine.configure(bg=T["FOND"])
    racine.attributes("-topmost", True)
    heure = time.strftime("%H h %M", time.localtime(quand))
    tk.Label(racine, text="Rappel de Jarvis", bg=T["FOND"], fg=T["ACCENT"], font=("Segoe UI Semibold", 15)).pack(padx=28, pady=(20, 4))
    tk.Label(racine, text=texte, bg=T["FOND"], fg=T["TEXTE"], font=("Segoe UI", 13), wraplength=440, justify="center").pack(padx=28, pady=8)
    tk.Label(racine, text=f"Prévu à {heure}. Jarvis était fermé : c'est Windows qui te le rappelle.", bg=T["FOND"],
             fg=T["DISCRET"], font=("Segoe UI", 9), wraplength=440, justify="center").pack(padx=28, pady=(2, 10))
    tk.Button(racine, text="D'accord", command=racine.destroy, bg=T["ACCENT"], fg=T["ENCRE"], relief="flat", activebackground=T["TEXTE"],
              font=("Segoe UI Semibold", 11), padx=22, pady=6, cursor="hand2").pack(pady=(0, 20))
    racine.update_idletasks()
    largeur, hauteur = racine.winfo_reqwidth(), racine.winfo_reqheight()
    racine.geometry(f"+{(racine.winfo_screenwidth() - largeur) // 2}+{(racine.winfo_screenheight() - hauteur) // 3}")
    racine.mainloop()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        secours(sys.argv[1])
