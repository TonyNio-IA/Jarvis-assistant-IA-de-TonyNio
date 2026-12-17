"""
JARVIS - gardien.

C'est lui que le raccourci lance. Il démarre Jarvis (jarvis_reacteur.py) et le surveille :
  - si Jarvis plante ou perd le micro, il le relance tout seul ;
  - si Jarvis reste figé (son affichage ne bat plus depuis 5 minutes), il l'arrête et le relance ;
  - si une nouvelle version ne démarre pas (3 arrêts de suite, juste après une mise à jour), il remet la version
    d'avant, gardée dans le dossier version_precedente ;
  - si tu choisis « Arrêter Jarvis » (clic droit sur le réacteur), il s'arrête aussi ;
  - « Jarvis, redémarre-toi » relance Jarvis proprement.
Après 5 relances en 10 minutes, il attend une minute entre deux essais, pour ne pas tourner en rond.
Il n'utilise aucun autre programme de Jarvis : il doit marcher même si l'un d'eux est abîmé.
"""

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
JOURNAL = os.path.join(DOSSIER, "jarvis.log")
CODE_REDEMARRER = 3          # Jarvis demande lui-même à être relancé
CODE_ARRET_EXTERIEUR = 0x40010004   # arrêté de l'extérieur (Gestionnaire des tâches, autre programme) : pas un plantage

# --- Jarvis figé ---
BATTEMENT = "battement.txt"  # l'affichage de Jarvis y écrit l'heure toutes les 10 secondes
FIGE_APRES = 300             # secondes sans battement avant de le dire figé
PAS = 5                      # secondes entre deux coups d'œil
BLOCAGES_PAR_HEURE = 2       # au-delà, on ne l'arrête plus (pour ne jamais tourner en rond)

# --- Retour à la version d'avant ---
PRECEDENT = "version_precedente"     # copie des programmes faite par Jarvis juste avant une mise à jour
RETOUR = "retour_version.json"       # dit à Jarvis quelle version ne démarrait pas (il ne la réinstalle pas)
ARRET_RAPIDE = 120           # un arrêt en moins de 2 minutes, juste après une mise à jour, compte comme « ne démarre pas »
ARRETS_AVANT_RETOUR = 3
VALIDEE_APRES = 600          # 10 minutes sans arrêt : la nouvelle version est bonne, la copie d'avant est effacée


# --- 15/12/2026 : les modules Python de la version d'avant ------------------------------------------------------------
# Une mise à jour peut installer de nouveaux modules Python. Si elle échoue, ou si la nouvelle version ne démarre pas,
# les programmes d'avant sont remis... mais les modules restaient ceux de la nouvelle version. Avant chaque mise à jour,
# la liste exacte des modules (nom==version) est notée dans « modules_avant.txt » ; au retour en arrière, seuls ceux qui
# ont changé sont remis à leur version d'avant (sans toucher aux autres : --no-deps, la liste notée est complète),
# et ceux que la mise à jour avait ajoutés sont retirés (liste « avant publication » du 15/12/2026).
MODULES_AVANT = "modules_avant.txt"
_MODULES_GARDES = ("pip", "setuptools", "wheel")        # jamais remis : pip ne se remplace pas pendant qu'il tourne


def _modules_installes(python):
    """{nom : « nom==version »} des modules du Python de Jarvis, ou None si pip ne répond pas."""
    try:
        r = subprocess.run([python, "-m", "pip", "freeze", "--disable-pip-version-check", "--exclude-editable"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    modules = {}
    for ligne in (r.stdout or "").splitlines():
        ligne = ligne.strip()
        if "==" in ligne and " @ " not in ligne and not ligne.startswith(("#", "-")):
            nom = ligne.split("==")[0].strip().lower().replace("_", "-")
            if nom not in _MODULES_GARDES:
                modules[nom] = ligne
    return modules


def noter_modules(python, dossier):
    """Écrit la liste des modules dans dossier/modules_avant.txt. Renvoie True si elle a pu être notée."""
    modules = _modules_installes(python)
    if not modules:
        return False
    # 16/12/2026 (audit 2.13) : la liste porte son nombre de modules et son empreinte SHA-256, et elle est écrite d'un
    # coup (fichier provisoire puis remplacement) : une écriture interrompue ne remplace jamais une bonne liste.
    corps = "\n".join(sorted(modules.values())) + "\n"
    entete = f"{_ENTETE_MODULES} n={len(modules)} sha256={hashlib.sha256(corps.encode('utf-8')).hexdigest()}\n"
    cible = os.path.join(dossier, MODULES_AVANT)
    provisoire = cible + ".provisoire"
    try:
        with open(provisoire, "w", encoding="utf-8", newline="\n") as f:
            f.write(entete + corps)
            f.flush()
            os.fsync(f.fileno())
        os.replace(provisoire, cible)
        return True
    except (OSError, ValueError):
        try:
            os.remove(provisoire)
        except OSError:
            pass
        return False


_ENTETE_MODULES = "# jarvis-modules"


def _verifier_entete(brut, avant):
    """(corps sans en-tête, raison) ; raison non vide si l'en-tête ne correspond pas. Sans en-tête (liste notée par une
    version d'avant le 16/12/2026) : (brut, "") et les autres vérifications s'appliquent comme avant."""
    premiere, _, corps = brut.partition("\n")
    if not premiere.startswith(_ENTETE_MODULES):
        return brut, ""
    champs = dict(p.split("=", 1) for p in premiere[len(_ENTETE_MODULES):].split() if "=" in p)
    if not champs.get("n", "").isdigit() or len(champs.get("sha256", "")) != 64:
        return corps, "en-tête de la liste illisible"
    if hashlib.sha256(corps.encode("utf-8")).hexdigest() != champs["sha256"].lower():
        return corps, "empreinte de la liste différente (liste abîmée ou coupée)"
    if len(avant) != int(champs["n"]):
        return corps, f"nombre de modules différent ({len(avant)} lus, {champs['n']} notés)"
    return corps, ""


_MODULES_MIN = 5          # en dessous, une liste « complète » de Jarvis n'est pas crédible


def _liste_sure(brut, avant, actuels):
    """(True, "") si la liste notée peut servir à retirer des modules, sinon (False, raison)."""
    brut, raison = _verifier_entete(brut, avant)
    if raison:
        return False, raison
    if not brut.strip():
        return False, "liste vide"
    if not brut.endswith("\n"):
        return False, "liste coupée (écriture interrompue)"
    lignes = [l.strip() for l in brut.splitlines() if l.strip()]
    if any(l.count("==") != 1 or not l.split("==")[0].strip() or not l.split("==")[1].strip() for l in lignes):
        return False, "ligne illisible dans la liste"
    if len(avant) < _MODULES_MIN:
        return False, f"liste trop courte ({len(avant)} modules)"
    if len(avant) * 2 < len(actuels):
        return False, f"liste incomplète ({len(avant)} notés pour {len(actuels)} en place)"
    return True, ""


def _modules_requis(fichier):
    """Noms des modules que demande requirements.txt du dossier de Jarvis : jamais retirés."""
    noms = set()
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(fichier)), "requirements.txt"), encoding="utf-8") as f:
            for l in f:
                l = l.split("#")[0].strip()
                if l and not l.startswith("-"):
                    nom = l
                    for sep in ("==", ">=", "<=", "~=", "!=", ">", "<", "[", ";", " "):
                        nom = nom.split(sep)[0]
                    noms.add(nom.strip().lower().replace("_", "-"))
    except OSError:
        pass
    return noms


def remettre_modules(python, fichier, delai=900):
    """Remet les modules notés dans `fichier` qui ont changé depuis. Renvoie (réussi, explication)."""
    try:
        with open(fichier, encoding="utf-8") as f:
            brut = f.read()
    except OSError as e:
        return False, f"liste des modules d'avant illisible ({e})"
    avant = {l.split("==")[0].strip().lower().replace("_", "-"): l.strip() for l in brut.splitlines()
             if l.count("==") == 1 and all(p.strip() for p in l.split("=="))}      # une ligne abîmée n'est jamais passée à pip
    actuels = _modules_installes(python)
    if actuels is None:
        return False, "pip ne répond pas : modules d'avant non remis"
    a_remettre = sorted(v for k, v in avant.items() if actuels.get(k) != v)
    # 15/12/2026 : avant de retirer quoi que ce soit, la liste notée doit être sûre. Une liste vide, coupée (écriture
    # interrompue : pas de fin de ligne finale, ligne illisible) ou bien plus courte que les modules en place ferait
    # passer des modules légitimes pour « ajoutés » : dans ce cas on ne désinstalle RIEN (on remet seulement les versions).
    sure, pourquoi = _liste_sure(brut, avant, actuels)
    en_trop = sorted(k for k in actuels if k not in avant and k not in _modules_requis(fichier)) if sure else []
    if not a_remettre and not en_trop:
        return True, "les modules étaient déjà ceux d'avant" + (f" (aucun retiré : {pourquoi})" if not sure else "")
    retires = ""
    if en_trop:
        try:
            r = subprocess.run([python, "-m", "pip", "uninstall", "-y", "--disable-pip-version-check", *en_trop],
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=delai,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (OSError, subprocess.SubprocessError) as e:
            return False, f"{len(en_trop)} module(s) ajouté(s) non retiré(s) ({type(e).__name__})"
        if r.returncode != 0:
            return False, f"{len(en_trop)} module(s) ajouté(s) non retiré(s) (pip, code {r.returncode})"
        retires = f"{len(en_trop)} module(s) ajouté(s) retiré(s) : " + ", ".join(en_trop[:6])
        if not a_remettre:
            return True, retires
    liste = fichier + ".a_remettre.txt"
    try:
        with open(liste, "w", encoding="utf-8") as f:
            f.write("\n".join(a_remettre) + "\n")
        r = subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location",
                            "--no-deps", "-r", liste], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=delai, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"{len(a_remettre)} module(s) d'avant non remis ({type(e).__name__})"
    finally:
        try:
            os.remove(liste)
        except OSError:
            pass
    if r.returncode != 0:
        return False, f"{len(a_remettre)} module(s) d'avant non remis (pip, code {r.returncode})"
    return True, (retires + " ; " if retires else "") + \
        f"{len(a_remettre)} module(s) remis à leur version d'avant : " + ", ".join(a_remettre[:6]) + \
        (f" (aucun retiré : {pourquoi})" if not sure else "")


def noter(message):
    try:
        with open(chemin("jarvis.log"), "a", encoding="utf-8") as f:
            f.write(f"[gardien {time.strftime('%d/%m %H:%M:%S')}] {message}\n")
    except OSError:
        pass


def chemin(*morceaux):
    return os.path.join(DOSSIER, *morceaux)


def version_installee(dossier=None):
    """Le numéro de version écrit dans jarvis_claude.py, ou « » s'il est illisible."""
    try:
        with open(os.path.join(dossier or DOSSIER, "jarvis_claude.py"), encoding="utf-8", errors="replace") as f:
            trouve = re.search(r'(?m)^VERSION\s*=\s*"([^"]+)"', f.read(200_000))
        return trouve.group(1) if trouve else ""
    except OSError:
        return ""


# ---------- Jarvis figé ----------

def age_du_battement(debut, maintenant=None):
    """Depuis combien de secondes l'affichage de Jarvis n'a pas battu. None tant que CE lancement n'a pas encore
    battu une première fois (démarrage en cours, ou ancienne version qui ne bat pas)."""
    try:
        dernier = os.path.getmtime(chemin(BATTEMENT))
    except OSError:
        return None
    if dernier < debut:
        return None
    return (maintenant or time.time()) - dernier


def est_fige(debut, repit, blocages, maintenant=None):
    """Vrai si Jarvis est figé : plus de battement depuis FIGE_APRES secondes, hors sortie de veille du PC (repit)
    et sans dépasser BLOCAGES_PAR_HEURE."""
    maintenant = maintenant or time.time()
    age = age_du_battement(debut, maintenant)
    if age is None or age < FIGE_APRES or maintenant - repit < FIGE_APRES:
        return False
    return len([b for b in blocages if maintenant - b < 3600]) < BLOCAGES_PAR_HEURE


# ---------- Retour à la version d'avant ----------

def sauvegarde_en_attente():
    """Les informations de la copie faite avant la dernière mise à jour, ou None s'il n'y en a pas (ou plus)."""
    try:
        with open(chemin(PRECEDENT, "version.json"), encoding="utf-8") as f:
            infos = json.load(f)
        return infos if isinstance(infos, dict) and infos.get("version") else None
    except (OSError, ValueError):
        return None


def valider_version():
    """La nouvelle version tourne bien : la copie de l'ancienne ne sert plus."""
    if os.path.isdir(chemin(PRECEDENT)):
        shutil.rmtree(chemin(PRECEDENT), ignore_errors=True)
        noter("la version installée tourne bien : copie de la version d'avant effacée.")


def revenir_en_arriere():
    """Remet les programmes de la version d'avant. Renvoie (version qui ne démarrait pas, version remise), ou None
    si ce n'est pas possible (pas de copie, copie incomplète, ou même version)."""
    infos = sauvegarde_en_attente()
    if not infos:
        return None
    source = chemin(PRECEDENT)
    try:
        fichiers = [n for n in os.listdir(source) if n.startswith("jarvis_") and n.endswith(".py")]
    except OSError:
        return None
    ancienne, nouvelle = version_installee(source), version_installee()
    # copie complète (le nombre de fichiers noté au départ), lisible, et bien d'une autre version
    try:
        attendus = int(infos.get("fichiers") or 1)
    except (TypeError, ValueError):
        attendus = 1
    if (not ancienne or ancienne == nouvelle or len(fichiers) < attendus
            or "jarvis_reacteur.py" not in fichiers or "jarvis_gardien.py" not in fichiers):
        return None
    try:
        for nom in fichiers:
            shutil.copy2(os.path.join(source, nom), chemin(nom))
    except OSError as erreur:
        noter(f"retour à la version {ancienne} impossible : {erreur}")
        return None
    try:
        with open(chemin(RETOUR), "w", encoding="utf-8") as f:
            json.dump({"refusee": nouvelle, "revenue": ancienne, "quand": int(time.time())}, f)
    except OSError:
        pass
    try:
        os.remove(chemin("mise_a_jour.json"))              # le bilan « la mise à jour n'a pas abouti » serait en trop
    except OSError:
        pass
    if os.path.isfile(os.path.join(source, MODULES_AVANT)):       # 15/12/2026 : les modules Python d'avant aussi
        ok, detail = remettre_modules(chemin("python-env", "Scripts", "python.exe"), os.path.join(source, MODULES_AVANT))
        noter(("retour à la version d'avant : " if ok else "retour à la version d'avant, ATTENTION : ") + detail)
    shutil.rmtree(source, ignore_errors=True)
    return nouvelle, ancienne


def ecrire_reprise(cause, detail):
    reprise = chemin("reprise.json")                       # Jarvis dira au redémarrage qu'il s'est relancé
    if cause in ("retour", "blocage") or not os.path.exists(reprise):   # (sauf s'il a déjà noté la cause lui-même)
        try:
            with open(reprise, "w", encoding="utf-8") as f:
                json.dump({"quand": int(time.time()), "cause": cause, "detail": detail}, f)
        except OSError:
            pass


def arret_exterieur(code):
    """Code 1 sans « Erreur Jarvis » ni « s'arrête de lui-même » juste avant dans le journal : fermé de l'extérieur."""
    if code == CODE_ARRET_EXTERIEUR:
        return True
    if code != 1:
        return False
    try:
        journal = chemin("jarvis.log")
        with open(journal, encoding="utf-8", errors="replace") as f:
            f.seek(max(0, os.path.getsize(journal) - 4000))
            fin = f.read()
        fin = fin[fin.rfind("===== "):] if "===== " in fin else fin
        return ("Erreur Jarvis" not in fin and "s'arrête de lui-même" not in fin and "Traceback" not in fin
                and "Fatal Python error" not in fin and "SyntaxError" not in fin)
    except OSError:
        return False


def surveiller(processus, debut, blocages):
    """Attend la fin de Jarvis. Renvoie son code de sortie, ou « blocage » s'il a fallu l'arrêter parce qu'il était figé."""
    repit = dernier_tour = time.time()
    while True:
        try:
            return processus.wait(timeout=PAS)
        except subprocess.TimeoutExpired:
            pass
        maintenant = time.time()
        if maintenant - dernier_tour > 60:                 # le PC sort de veille : on laisse à Jarvis le temps de repartir
            repit = maintenant
        dernier_tour = maintenant
        if maintenant - debut >= VALIDEE_APRES and sauvegarde_en_attente():
            valider_version()
        if est_fige(debut, repit, blocages, maintenant):
            noter(f"Jarvis est figé (son affichage ne bat plus depuis {age_du_battement(debut, maintenant):.0f} s) : "
                  "arrêt, puis relance.")
            blocages.append(maintenant)
            try:
                processus.kill()
                processus.wait(timeout=20)
            except Exception:
                pass
            return "blocage"


CODE_ACCES_MEMOIRE = 0xC0000005     # plantage dans un module natif : presque toujours l'affichage (pilote graphique)
PLANTAGES_AVANT_LEGER = 2
_plantages_memoire = 0


def alleger_affichage():
    """2.04 (rapport du PC 0b1577, 04/12/2026) : Jarvis plantait en boucle dans le dessin du réacteur holographique, avec
    n'importe quelle version. Le gardien passe alors au réacteur léger (réglage « mode léger : toujours », que la personne
    peut changer dans les Réglages). Rien n'est changé si elle a déjà choisi « toujours » ou « jamais ».
    Renvoie True si le réglage vient d'être changé."""
    import json
    fichier = chemin("mode_leger.json")
    try:
        with open(fichier, encoding="utf-8") as f:
            d = json.load(f)
        d = d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        d = {}
    if d.get("choix") in ("toujours", "jamais"):
        return False
    d.update(choix="toujours", raison="arrêts répétés de l'affichage (réglé par le gardien)")
    try:
        with open(fichier, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError:
        return False
    return True


def plantait_deja_avant(journal=None):
    """2.07 (PC e955ca, 07/12/2026) : ce PC plante en accès mémoire 20 à 110 s après chaque démarrage, quelle que soit
    la version. Après la mise à jour 2.06, ces mêmes plantages ont été pris pour « la 2.06 ne démarre pas » : retour en
    2.05 et 2.06 refusée, donc PC bloqué pour toujours. Vrai si le journal montre au moins 3 plantages rapides en accès
    mémoire dans les 14 jours AVANT la mise à jour en attente (donc avec la version d'avant)."""
    import datetime
    infos = sauvegarde_en_attente()
    if not isinstance(infos, dict):
        return False
    try:
        quand = float(infos.get("quand") or 0)
    except (TypeError, ValueError):
        quand = 0
    if not quand:
        return False
    maj = datetime.datetime.fromtimestamp(quand)
    try:
        with open(journal or JOURNAL, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 3_000_000))
            texte = f.read().decode("utf-8", "replace")
    except OSError:
        return False
    n = 0
    for m in re.finditer(r"\[gardien (\d\d)/(\d\d) (\d\d):(\d\d):(\d\d)\] Jarvis s'est arrêté tout seul "
                         r"\(code (3221225477|-1073741819)\) après (\d+) s", texte):
        j, mo, h, mi, s, _, duree = (int(x) for x in m.groups())
        try:
            t = datetime.datetime(maj.year, mo, j, h, mi, s)
        except ValueError:
            continue
        if t > maj + datetime.timedelta(days=1):           # passage d'une année à l'autre
            t = t.replace(year=maj.year - 1)
        if duree < ARRET_RAPIDE and maj - datetime.timedelta(days=14) <= t < maj:
            n += 1
    return n >= 3


def apres_arret(code, duree, arrets_rapides):
    """Jarvis vient de s'arrêter (ni arrêt demandé, ni redémarrage à la voix) : note la cause, et remet la version
    d'avant si la nouvelle ne démarre pas. Renvoie le nouveau compte d'arrêts rapides."""
    if code == "blocage":
        ecrire_reprise("blocage", "affichage figé")
        return arrets_rapides
    exterieur = arret_exterieur(code)
    noter((f"Jarvis a été arrêté de l'extérieur (code {code}, sans message d'erreur : sans doute un autre programme)"
           if exterieur else f"Jarvis s'est arrêté tout seul (code {code})") + f" après {duree:.0f} s : relance.")
    ecrire_reprise("exterieur" if exterieur else "plantage", f"code {code}")
    global _plantages_memoire
    if code == CODE_ACCES_MEMOIRE and duree < ARRET_RAPIDE:
        _plantages_memoire += 1
        if _plantages_memoire >= PLANTAGES_AVANT_LEGER and alleger_affichage():
            noter(f"{_plantages_memoire} plantages de suite dans l'affichage : passage au réacteur léger avant de relancer.")
            _plantages_memoire = 0
            return 0               # ce n'est pas la nouvelle version qui est en cause : pas de retour en arrière
    else:
        _plantages_memoire = 0
    if duree >= ARRET_RAPIDE:
        return 0
    if exterieur or not sauvegarde_en_attente():
        return arrets_rapides
    arrets_rapides += 1                                    # juste après une mise à jour : elle ne démarre pas ?
    if arrets_rapides < ARRETS_AVANT_RETOUR:
        return arrets_rapides
    if code == CODE_ACCES_MEMOIRE and plantait_deja_avant():
        noter("arrêts rapides après la mise à jour, mais la version d'avant plantait déjà de la même façon sur ce PC : "
              "ce n'est pas la nouvelle version, pas de retour en arrière.")
        return 0
    retour = revenir_en_arriere()
    if retour:
        noter(f"la version {retour[0]} ne démarre pas sur ce PC ({ARRETS_AVANT_RETOUR} arrêts de suite) : "
              f"retour à la version {retour[1]}.")
        ecrire_reprise("retour", f"{retour[0]} -> {retour[1]}")
    return 0


def main():
    verrou = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        verrou.bind(("127.0.0.1", 47822))          # un seul gardien à la fois
    except OSError:
        return
    environnement = dict(os.environ, JARVIS_GARDIEN="1")
    relances, blocages, arrets_rapides = [], [], 0
    while True:
        debut = time.time()
        processus = subprocess.Popen([sys.executable, chemin("jarvis_reacteur.py")], cwd=DOSSIER, env=environnement)
        code = surveiller(processus, debut, blocages)
        if code == 0:
            return                                 # arrêt demandé (ou Jarvis tournait déjà)
        if code == CODE_REDEMARRER:
            noter("redémarrage demandé à la voix.")
            time.sleep(1)
            continue
        arrets_rapides = apres_arret(code, time.time() - debut, arrets_rapides)
        relances = [t for t in relances if time.time() - t < 600] + [time.time()]
        time.sleep(60 if len(relances) > 5 else 3)


if __name__ == "__main__":
    main()
