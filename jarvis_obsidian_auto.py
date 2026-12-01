"""1.85 - Obsidian s'installe tout seul (décidé avec Tonynio le 01/12/2026).

Nouvelles installations ET mises à jour : le même système, sans case à cocher.
- Obsidian n'est pas installé : Jarvis l'installe avec winget (le gestionnaire officiel de Windows, paquet Obsidian.Obsidian,
  gratuit en usage personnel), en tâche de fond, quand le PC est calme (portables modestes : aucun ralentissement).
- Obsidian est déjà là : jamais de réinstallation, et Jarvis ne touche pas aux notes de la personne : il ajoute seulement
  son dossier « Mémoire de Jarvis » dans son coffre.
- Au démarrage : si le profil n'a encore rien réglé pour Obsidian, Jarvis relie son coffre (le dernier coffre connu
  d'Obsidian, sinon un coffre « Notes de Jarvis » créé dans Documents) et allume les notes. Une personne qui a éteint les
  notes ou choisi un dossier n'est jamais reprise : ses réglages ne sont jamais modifiés.
- Si l'installation échoue (pas de winget, pas de réseau, disque plein...) : Jarvis continue sans Obsidian, comme avant.
  Trois essais au plus, espacés d'une semaine, sans bruit.
Jamais pour un profil enfant ni invité ; jamais si les installations sont « interdites » dans les permissions."""
import json
import os
import secrets
import shutil
import subprocess
import threading
import time

import jarvis_config
import jarvis_obsidian as O

FICHIER = jarvis_config.chemin("obsidian_auto.json")
IDENTIFIANT_WINGET = "Obsidian.Obsidian"
ATTENTE_DEMARRAGE = 180            # secondes après le démarrage de Jarvis avant d'y penser
ATTENTE_COFFRE = 20                # Obsidian déjà installé : le coffre est préparé presque tout de suite
CPU_CALME = 40                     # pour cent : en dessous, le PC est calme
ECHANTILLONS_CALMES = 6            # de suite, un toutes les 5 s
ATTENTE_CALME_MAX = 1800           # secondes : au-delà, on réessaiera au prochain démarrage
ESSAIS_MAX = 3
ENTRE_ESSAIS = 7 * 24 * 3600
DISQUE_MINIMUM = int(1.5 * 1024 ** 3)
DELAI_INSTALLATION = 900           # secondes
NOM_COFFRE = "Notes de Jarvis"
_verrou = threading.Lock()
_lance = {"fait": False}
_pret = {"oui": False}          # vrai seulement quand Jarvis a démarré pour de bon (jamais pendant les essais)
dernier_message = ""               # pour les essais et le journal


def _lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ecrire(d):
    with _verrou:
        try:
            tmp = FICHIER + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=1)
            os.replace(tmp, FICHIER)
        except OSError:
            pass


def _noter(**infos):
    d = _lire()
    d.update(infos)
    _ecrire(d)


def _dire(texte):
    global dernier_message
    dernier_message = texte
    print("Obsidian (1.85) :", texte)


# ---------- faut-il installer ? ----------

def peut_installer(maintenant=None, winget=None, libre=None, niveau_permission=None):
    """(oui/non, raison). Tout est injectable pour les essais."""
    maintenant = time.time() if maintenant is None else maintenant
    if os.name != "nt":
        return False, "pas Windows"
    if O.obsidian_installe():
        return False, "déjà installé"
    try:
        if niveau_permission is None:
            import jarvis_permissions
            niveau_permission = jarvis_permissions.niveau("installation")
        if niveau_permission == "interdit":
            return False, "installations interdites dans les permissions"
    except Exception:
        pass
    d = _lire()
    if int(d.get("essais", 0)) >= ESSAIS_MAX:
        return False, "trois essais déjà faits"
    if d.get("dernier") and maintenant - float(d["dernier"]) < ENTRE_ESSAIS:
        return False, "dernier essai trop récent"
    if (winget if winget is not None else shutil.which("winget")) in (None, "", False):
        return False, "winget absent"
    try:
        place = libre if libre is not None else shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").free
        if place < DISQUE_MINIMUM:
            return False, "pas assez de place sur le disque"
    except OSError:
        pass
    return True, ""


def attendre_calme(echantillon=None, dormir=time.sleep, horloge=time.time):
    """Vrai quand le processeur reste calme assez longtemps ; faux si le PC n'est jamais calme (on réessaiera plus tard)."""
    if echantillon is None:
        try:
            import psutil
            echantillon = lambda: psutil.cpu_percent(interval=1)
        except Exception:
            return True
    debut, calmes = horloge(), 0
    while horloge() - debut < ATTENTE_CALME_MAX:
        try:
            calmes = calmes + 1 if echantillon() < CPU_CALME else 0
        except Exception:
            return True
        if calmes >= ECHANTILLONS_CALMES:
            return True
        dormir(5)
    return False


def _bureaux():
    """Les dossiers Bureau de la personne et le Bureau commun (y compris un Bureau déplacé dans OneDrive)."""
    dossiers = []
    try:
        import ctypes
        for csidl in (0x10, 0x19):                         # Bureau de la personne, Bureau commun
            tampon = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, tampon) == 0 and tampon.value:
                dossiers.append(tampon.value)
    except Exception:
        pass
    profil = os.environ.get("USERPROFILE", "")
    for nom in ("Desktop", "Bureau", os.path.join("OneDrive", "Desktop"), os.path.join("OneDrive", "Bureau")):
        dossiers.append(os.path.join(profil, nom))
    dossiers.append(os.path.join(os.environ.get("PUBLIC", ""), "Desktop"))
    vus, uniques = set(), []
    for d in dossiers:
        cle = os.path.normcase(os.path.abspath(d)) if d else ""
        if cle and cle not in vus and os.path.isdir(d):
            vus.add(cle)
            uniques.append(d)
    return uniques


def _raccourcis_obsidian(bureaux=None):
    trouves = set()
    for d in (bureaux if bureaux is not None else _bureaux()):
        try:
            for nom in os.listdir(d):
                if nom.lower().startswith("obsidian") and nom.lower().endswith(".lnk"):
                    trouves.add(os.path.join(d, nom))
        except OSError:
            pass
    return trouves


def retirer_raccourci_bureau(avant, bureaux=None):
    """Retire du Bureau le raccourci Obsidian que l'installation vient de poser (1.85, demande de TonyNio : sinon on
    clique dessus pendant l'installation et on va dérégler des choses). Un raccourci qui existait avant est gardé."""
    retires = []
    for chemin in _raccourcis_obsidian(bureaux) - set(avant or ()):
        try:
            os.remove(chemin)
            retires.append(chemin)
        except OSError as erreur:
            print("Obsidian : raccourci du Bureau non retiré :", erreur)
    return retires


def installer(lancer=None, verifier=None, maintenant=None, pause=time.sleep):
    """Installe Obsidian avec winget. Renvoie True s'il est là ensuite. Note l'essai dans obsidian_auto.json."""
    maintenant = time.time() if maintenant is None else maintenant
    d = _lire()
    _noter(essais=int(d.get("essais", 0)) + 1, dernier=maintenant)
    lancer = lancer or (lambda commande: subprocess.run(
        commande, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=DELAI_INSTALLATION,
        creationflags=0x08000000 | 0x00004000))                  # sans fenêtre, et sans gêner le reste du PC
    verifier = verifier or O.obsidian_installe
    commande = ["winget", "install", "--id", IDENTIFIANT_WINGET, "-e", "--silent", "--scope", "user",
                "--accept-package-agreements", "--accept-source-agreements"]
    try:
        avant = _raccourcis_obsidian()
    except Exception:
        avant = set()
    try:
        r = lancer(commande)
        code = getattr(r, "returncode", 1)
    except Exception as erreur:
        _noter(etat="echec", resultat=type(erreur).__name__)
        _dire(f"installation impossible ({type(erreur).__name__}), je continue sans.")
        return False
    # Windows met un instant à connaître le nouveau programme. Sur un petit PC (Celeron du PC de test, 01/12/2026),
    # winget répondait « réussi » (code 0) bien avant qu'Obsidian.exe soit en place : on attend alors jusqu'à 3 minutes.
    for _ in range(180 if code == 0 else 10):
        if verifier():
            for _ in range(3):                                    # le raccourci arrive parfois juste après
                retirer_raccourci_bureau(avant)
                pause(1.0)
            _noter(etat="installe", resultat="ok", essais=0)
            _dire("installé.")
            return True
        pause(1.0)
    _noter(etat="echec", resultat=f"code {code}")
    _dire(f"l'installation n'a pas abouti (code {code}), je continue sans.")
    return False


# ---------- le coffre ----------

def _obsidian_tourne():
    try:
        import psutil
        return any((p.info.get("name") or "").lower() == "obsidian.exe" for p in psutil.process_iter(["name"]))
    except Exception:
        return True                       # dans le doute, on ne touche pas à sa configuration


def _fichier_obsidian():
    return os.path.join(os.environ.get("APPDATA", ""), "obsidian", "obsidian.json")


def creer_coffre(dossier):
    """Un coffre vide : le dossier et son sous-dossier .obsidian (c'est ce qui en fait un coffre pour Obsidian)."""
    os.makedirs(os.path.join(dossier, ".obsidian"), exist_ok=True)
    for nom in ("app.json", "appearance.json", "core-plugins.json"):
        chemin = os.path.join(dossier, ".obsidian", nom)
        if not os.path.exists(chemin):
            with open(chemin, "w", encoding="utf-8") as f:
                f.write("{}" if nom != "core-plugins.json" else
                        '["file-explorer","global-search","switcher","graph","backlink","outgoing-link","tag-pane",'
                        '"page-preview","daily-notes","templates","command-palette","outline"]')
    return dossier


def faire_connaitre_a_obsidian(dossier, fichier=None, tourne=None):
    """Ajoute le coffre à la liste d'Obsidian (pour qu'il s'ouvre au bon endroit). Jamais pendant qu'Obsidian tourne :
    il réécrirait sa liste par-dessus. Renvoie True si c'est fait ou déjà fait."""
    fichier = fichier or _fichier_obsidian()
    if (tourne() if tourne else _obsidian_tourne()):
        return False
    try:
        try:
            with open(fichier, encoding="utf-8") as f:
                d = json.load(f)
            if not isinstance(d, dict):
                return False
        except FileNotFoundError:
            d = {}
        coffres = d.setdefault("vaults", {})
        voulu = os.path.normcase(os.path.realpath(dossier))
        if any(os.path.normcase(os.path.realpath(str((v or {}).get("path") or ""))) == voulu for v in coffres.values()):
            return True
        coffres[secrets.token_hex(8)] = {"path": dossier, "ts": int(time.time() * 1000)}
        os.makedirs(os.path.dirname(fichier), exist_ok=True)
        tmp = fichier + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(tmp, fichier)
        return True
    except (OSError, ValueError):
        return False


def preparer_coffre(documents=None, coffres=None):
    """Relie Jarvis à un coffre pour le profil en cours, SEULEMENT s'il n'a encore rien réglé pour Obsidian.
    Renvoie la phrase de ce qui a été fait, ou "" si rien."""
    try:
        if not O.obsidian_installe():
            return ""
        if O._enfant_ou_invite():
            return ""
        if O._tout().get(O._profil()):                       # a déjà choisi (même « éteint ») : on ne change rien
            return ""
        import jarvis_obsidian_memoire as OM
        if not OM.processus_principal():
            return ""
        connus = coffres() if coffres else O.coffres_connus()
        dossier = ""
        for _nom, chemin in connus:
            if not O.dossier_refuse(chemin):
                dossier = chemin                             # son coffre à lui : Jarvis n'y ajoute que son dossier
                break
        nouveau = False
        if not dossier:
            base = documents or O.dossier_documents()
            dossier = os.path.join(base, NOM_COFFRE)
            if not os.path.isdir(os.path.join(dossier, ".obsidian")):
                nouveau = True
            creer_coffre(dossier)
            faire_connaitre_a_obsidian(dossier)
        if O.dossier_refuse(dossier):
            return ""
        O.regler(actif=True, dossier=dossier)
        try:
            OM.planifier()                                    # écrit tout de suite le dossier « Mémoire de Jarvis »
        except Exception:
            pass
        phrase = (f"coffre « {NOM_COFFRE} » créé et relié." if nouveau else f"relié au coffre « {os.path.basename(dossier)} ».")
        _dire(phrase)
        return phrase
    except Exception as erreur:
        _dire(f"coffre non préparé ({type(erreur).__name__}).")
        return ""


# ---------- au démarrage ----------

def profil_change():
    """Appelé quand on change de profil : relie le coffre de ce profil, mais seulement une fois Jarvis bien démarré."""
    if _pret["oui"]:
        preparer_coffre()


def rattraper_installation(verifier=None, bureaux=None):
    """Obsidian noté « échec » alors qu'il est bien là (installation finie après l'attente) : on le note installé et
    on retire le raccourci que l'installation a posé sur le Bureau (créé après l'essai de Jarvis)."""
    d = _lire()
    if d.get("etat") != "echec" or not d.get("dernier") or not (verifier or O.obsidian_installe)():
        return False
    depuis = float(d["dernier"]) - 60
    for chemin in _raccourcis_obsidian(bureaux):
        try:
            if os.path.getmtime(chemin) >= depuis:
                os.remove(chemin)
        except OSError:
            pass
    _noter(etat="installe", resultat="ok (vu au démarrage suivant)", essais=0)
    _dire("installé (vu après coup).")
    return True


def _travail(attente):
    time.sleep(attente)
    _pret["oui"] = True
    try:
        rattraper_installation()
        oui, raison = peut_installer()
        if oui and attendre_calme():
            installer()
        elif not oui and raison not in ("déjà installé",):
            print("Obsidian (1.85) : pas d'installation (", raison, ")")
        preparer_coffre()
    except Exception as erreur:
        print("Obsidian (1.85) :", type(erreur).__name__, erreur)


def demarrer(attente=None):
    """Lancé une fois par Jarvis, en tâche de fond. Ne bloque rien."""
    if _lance["fait"]:
        return
    _lance["fait"] = True
    if attente is None:
        # 1.85 : Obsidian déjà là (posé par l'installateur) : le coffre est créé dès le démarrage, sans attendre 3 minutes
        try:
            attente = ATTENTE_COFFRE if O.obsidian_installe() else ATTENTE_DEMARRAGE
        except Exception:
            attente = ATTENTE_DEMARRAGE
    t = threading.Thread(target=_travail, args=(attente,), daemon=True,
                         name="obsidian-auto")
    t.start()
