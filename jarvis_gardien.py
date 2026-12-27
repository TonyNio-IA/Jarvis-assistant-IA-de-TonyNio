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
import math
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import threading
import time

DOSSIER = os.path.dirname(os.path.abspath(__file__))
try:
    import jarvis_compte                 # 2.24 : le journal et les états de la personne suivent son compte Windows
except Exception:                        # (abîmé : le gardien marche quand même ; Jarvis, lui, ne démarrera pas sans ce module)
    jarvis_compte = None


def _du_compte(*morceaux):
    try:
        if jarvis_compte:
            return jarvis_compte.chemin(*morceaux, base=DOSSIER)
    except Exception:
        # 2.24 : jarvis_compte n'a pas pu décider (dossier du compte impossible à préparer...). Ce qui est à la personne
        # ne retombe JAMAIS à côté des programmes (ce serait le dossier d'un autre compte) : son propre espace Windows.
        try:
            if morceaux and not jarvis_compte.commun(morceaux[0]):
                return os.path.join(jarvis_compte._dossier_du_compte(), *morceaux)
        except Exception:
            pass
    return os.path.join(DOSSIER, *morceaux)


def programme_d_un_autre_compte():
    """2.24 (PC partagé) : ce compte se sert des programmes installés par un autre compte Windows (jarvis_compte lui a
    donné un dossier à part). Il les utilise tels quels, en lecture : ni mise à jour, ni réparation, ni nettoyage, ni
    retour en arrière ici (même règle que jarvis_maj.programme_d_un_autre_compte). Dans le doute (jarvis_compte n'a pas
    pu décider) : oui. Sans jarvis_compte (abîmé) : comportement d'avant la 2.24."""
    if not jarvis_compte:
        return False
    try:
        if DOSSIER != jarvis_compte.PROGRAMME:
            return False                                       # dossier remplacé (essais) : comme jarvis_compte.chemin, rien à part
        return bool(jarvis_compte.dossier_a_part())
    except Exception:
        return True


def _dans_le_programme(chemin_):
    """Ce chemin est-il dans le dossier des programmes (ou ce dossier lui-même) ? Dans le doute : oui."""
    try:
        racine = os.path.normcase(os.path.realpath(DOSSIER))
        return os.path.commonpath([racine, os.path.normcase(os.path.realpath(chemin_))]) == racine
    except ValueError:
        return False                                           # autre disque : forcément hors du dossier des programmes
    except Exception:
        return True


def ecriture_permise(chemin_):
    """Le gardien peut-il créer, changer ou effacer ce chemin ? Toujours pour le compte qui a installé ; pour un autre
    compte, seulement hors du dossier des programmes (son journal, ses états à lui)."""
    return not (programme_d_un_autre_compte() and _dans_le_programme(chemin_))


_lecture_seule_notee = set()


def _noter_lecture_seule(quoi):
    """Une seule ligne par sujet et par démarrage : ce que ce compte ne fait pas sur les programmes d'un autre."""
    if quoi not in _lecture_seule_notee:
        _lecture_seule_notee.add(quoi)
        noter(f"programmes installés par un autre compte Windows : {quoi} laissé au compte qui a installé Jarvis "
              "(rien n'est changé ni effacé dans son dossier).")


JOURNAL = _du_compte("jarvis.log")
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

# --- 17/12/2026 : copie de sécurité absente ou inutilisable -> récupération sur la publication officielle signée ---
RECUPEREE = "version_recuperee"                # copie refaite d'après la publication officielle (jarvis_recuperation.py)
RECUP = "recuperation_en_attente.json"         # mise à jour récente SANS copie utilisable : {"avant", "apres", "quand"}
RECUP_ESSAIS = "recuperation_essais.json"      # limite les téléchargements (jamais de boucle sur GitHub)
VERSION_VUE = "derniere_version_gardien.json"  # la version installée vue par le gardien au dernier démarrage
SUIVI_MAJ = "mise_a_jour.json"                 # écrit par jarvis_maj au lancement d'une mise à jour : {"depuis", "vers"...}
RECUP_PAR_JOUR = 6
RECUP_ENTRE_ESSAIS = 600                       # secondes entre deux téléchargements
RECUP_ATTENTE_RETOUR = 150                     # secondes qu'on attend un téléchargement en cours avant le retour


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
    if programme_d_un_autre_compte():                      # 2.24 : python-env est celui du compte qui a installé
        return False, "programmes d'un autre compte Windows : modules non changés"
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
    return _du_compte(*morceaux)


def version_installee(dossier=None):
    """Le numéro de version écrit dans jarvis_claude.py, ou « » s'il est illisible."""
    try:
        with open(os.path.join(dossier or DOSSIER, "jarvis_claude.py"), encoding="utf-8", errors="replace") as f:
            trouve = re.search(r'(?m)^VERSION\s*=\s*"([^"]+)"', f.read(200_000))
        return trouve.group(1) if trouve else ""
    except OSError:
        return ""


def version_sure(dossier=None):
    """Comme version_installee, mais lève OSError si jarvis_claude.py est INACCESSIBLE (verrouillé, illisible) : un
    fichier inaccessible n'est ni « absent » ni « sans numéro de version » (17/12/2026)."""
    derniere = None
    for _ in range(3):
        try:
            with open(os.path.join(dossier or DOSSIER, "jarvis_claude.py"), encoding="utf-8", errors="replace") as f:
                trouve = re.search(r'(?m)^VERSION\s*=\s*"([^"]+)"', f.read(200_000))
            return trouve.group(1) if trouve else ""
        except OSError as erreur:
            derniere = erreur
            time.sleep(0.2)
    raise derniere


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

def _nombres(version):
    """Les nombres d'un numéro de version, sans zéros inutiles à la fin : 2.15.0 et 2.15 sont la même version."""
    n = [int(x) for x in re.findall(r"\d+", str(version or ""))]
    while n and n[-1] == 0:
        n.pop()
    return tuple(n)


def _lire_json(nom):
    try:
        with open(chemin(nom), encoding="utf-8") as f:
            infos = json.load(f)
        return infos if isinstance(infos, dict) else None
    except (OSError, ValueError):
        return None


def _ecrire_json(nom, contenu):
    if not ecriture_permise(chemin(nom)):
        return False                                           # 2.24 : programmes d'un autre compte
    try:
        with open(chemin(nom), "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False)
        return True
    except OSError:
        return False


def _supprimer(nom):
    if not ecriture_permise(chemin(nom)):
        return False                                           # 2.24 : programmes d'un autre compte
    try:
        os.remove(chemin(nom))
        return True
    except OSError:
        return False


def sauvegarde_en_attente():
    """Les informations de la copie faite avant la dernière mise à jour, ou None s'il n'y en a pas (ou plus)."""
    try:
        with open(chemin(PRECEDENT, "version.json"), encoding="utf-8") as f:
            infos = json.load(f)
        return infos if isinstance(infos, dict) and infos.get("version") else None
    except (OSError, ValueError):
        return None


def _sha(fichier):
    h = hashlib.sha256()
    with open(fichier, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def _version_d_avant(nouvelle):
    """La version d'où l'on vient pour la version installée, si le gardien le sait de façon sûre."""
    suivi = _lire_json(SUIVI_MAJ)
    if suivi and _nombres(suivi.get("vers")) == _nombres(nouvelle) and _nombres(suivi.get("depuis")):
        return str(suivi["depuis"])
    vue = _lire_json(VERSION_VUE) or {}
    if _nombres(vue.get("version")) == _nombres(nouvelle) and _nombres(vue.get("precedente")):
        return str(vue["precedente"])
    return None


def integrite_copie(source, infos):
    """None si la copie est intègre, sinon la raison. Chaque programme doit exister, être lisible, non vide et se
    compiler (un fichier tronqué ou remplacé par du texte quelconque ne passe pas) ; quand la copie porte des empreintes
    SHA-256, la liste des fichiers et chaque empreinte doivent correspondre exactement. Les copies faites avant le
    17/12/2026 n'ont pas d'empreintes : elles ne sont contrôlées que par le nombre de fichiers et la compilation."""
    try:
        fichiers = sorted(n for n in os.listdir(source) if n.startswith("jarvis_") and n.endswith(".py"))
    except OSError as e:
        return f"dossier illisible ({type(e).__name__})"
    try:
        attendus = int(infos.get("fichiers") or 1)
    except (TypeError, ValueError):
        return "nombre de fichiers illisible"
    if len(fichiers) < attendus:
        return "fichiers manquants"
    if "jarvis_reacteur.py" not in fichiers or "jarvis_gardien.py" not in fichiers:
        return "réacteur ou gardien absent"
    empreintes = infos.get("empreintes")
    if empreintes is not None:
        if (not isinstance(empreintes, dict) or sorted(empreintes) != fichiers
                or not all(isinstance(v, str) for v in empreintes.values())):
            return "liste des fichiers différente de celle des empreintes"
    for nom in fichiers:
        chemin_ = os.path.join(source, nom)
        try:
            if empreintes is not None and _sha(chemin_).lower() != empreintes[nom].lower():
                return f"{nom} différent de l'original (empreinte)"
            with open(chemin_, "rb") as f:
                contenu = f.read()
            if not contenu.strip():
                return f"{nom} vide"
            compile(contenu, nom, "exec")
        except (OSError, SyntaxError, ValueError, MemoryError) as e:
            return f"{nom} illisible ou tronqué ({type(e).__name__})"
    return None


def _copie_de(nom):
    """(infos, dossier) si la copie « nom » peut servir au retour, sinon None. Une copie ne sert que si elle est
    intègre (empreintes SHA-256, compilation), d'une version PLUS ANCIENNE que celle installée, annonce le numéro que
    ses fichiers portent vraiment, et a été faite POUR la version installée (« vers » : texte égal à la version
    installée ; absent, dans une très vieille copie, il faut que le gardien sache d'où l'on vient et que ce soit cette
    version). 17/12/2026 : une copie d'une autre mise à jour ne ramène jamais vers une mauvaise version."""
    source = chemin(nom)
    try:
        with open(os.path.join(source, "version.json"), encoding="utf-8") as f:
            infos = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(infos, dict) or not infos.get("version") or not isinstance(infos["version"], str):
        return None
    ancienne, nouvelle = version_installee(source), version_installee()
    if not ancienne or not nouvelle or _nombres(ancienne) >= _nombres(nouvelle):
        return None
    if _nombres(infos["version"]) != _nombres(ancienne):
        return None                                            # version.json ne dit pas ce que contiennent les fichiers
    vers = infos.get("vers")
    if vers in (None, ""):
        origine = _version_d_avant(nouvelle)                   # très vieille copie sans « vers » : il faut une preuve
        if not origine or _nombres(origine) != _nombres(ancienne):
            return None
    elif not isinstance(vers, str) or _nombres(vers) != _nombres(nouvelle):
        return None                                            # faite pour une autre mise à jour, ou illisible
    if integrite_copie(source, infos) is not None:
        return None
    return infos, source


def copie_utilisable():
    return _copie_de(PRECEDENT) or _copie_de(RECUPEREE)


def recuperation_en_attente():
    """Le marqueur « mise à jour récente sans copie utilisable », s'il concerne bien la version installée."""
    infos = _lire_json(RECUP)
    if not infos:
        return None
    nouvelle = version_installee()
    if not nouvelle:
        return infos                                           # numéro illisible : « inaccessible » n'est pas « périmé »
    if (not _nombres(infos.get("avant")) or _nombres(infos.get("apres")) != _nombres(nouvelle)
            or _nombres(infos["avant"]) >= _nombres(nouvelle)):
        _supprimer(RECUP)                                      # marqueur d'une autre version : périmé
        return None
    return infos


def mise_a_jour_en_attente():
    """Une mise à jour récente attend sa validation (10 minutes) : avec copie locale, ou avec le marqueur seul."""
    return sauvegarde_en_attente() or recuperation_en_attente()


def preparer_recuperation():
    """Au démarrage du gardien : si une mise à jour vient d'avoir lieu et qu'aucune copie ne peut servir au retour,
    noter de quelle version on vient. Ne fait jamais d'Internet ici, et ne plante jamais le gardien."""
    if programme_d_un_autre_compte():
        return                                                 # 2.24 : le suivi des versions est celui du compte qui a installé
    try:
        nouvelle = version_installee()
        if not nouvelle:
            return
        vue = _lire_json(VERSION_VUE) or {}
        if _nombres(vue.get("version")) != _nombres(nouvelle):
            _ecrire_json(VERSION_VUE, {"version": nouvelle, "quand": int(time.time()),
                                       "precedente": vue.get("version") if _nombres(vue.get("version")) else None})
        if copie_utilisable() or recuperation_en_attente():
            return
        avant = None
        suivi = _lire_json(SUIVI_MAJ)
        if suivi and _nombres(suivi.get("vers")) == _nombres(nouvelle) and _nombres(suivi.get("depuis")):
            try:
                recent = time.time() - float(suivi.get("lance_le") or 0) < 24 * 3600
            except (TypeError, ValueError):
                recent = False
            if recent and _nombres(suivi["depuis"]) < _nombres(nouvelle):
                avant = str(suivi["depuis"])
        if not avant and _nombres(vue.get("version")) and _nombres(vue["version"]) < _nombres(nouvelle):
            avant = str(vue["version"])
        if avant:
            _ecrire_json(RECUP, {"avant": avant, "apres": nouvelle, "quand": int(time.time())})
            noter(f"mise à jour {avant} -> {nouvelle} sans copie de sécurité utilisable : la version {avant} pourra être "
                  "reprise sur la publication officielle signée si la nouvelle ne démarre pas.")
    except Exception as erreur:                                # jamais d'incident pour le gardien
        noter(f"préparation de la récupération impossible : {type(erreur).__name__} {erreur}")


_effacement_tente_le = 0.0
_effacement_signale = False


def _lecture_seule(fonction, chemin_, _info):
    """rmtree : un fichier en lecture seule bloque l'effacement ; on le libère et on réessaie."""
    try:
        os.chmod(chemin_, stat.S_IWRITE)
        fonction(chemin_)
    except OSError:
        pass


def valider_version():
    """La nouvelle version tourne bien : la copie de l'ancienne ne sert plus. Renvoie True seulement si tout ce qui devait
    disparaître a VRAIMENT disparu (17/12/2026 : avant, le journal annonçait l'effacement même quand il avait échoué, et
    le gardien réessayait toutes les 5 secondes)."""
    global _effacement_tente_le, _effacement_signale
    if programme_d_un_autre_compte():                      # 2.24 : la copie d'un autre compte n'est jamais effacée ici
        _noter_lecture_seule("l'effacement de la copie de la version d'avant")
        return False
    if any(os.path.exists(chemin(n)) for n in (RETOUR_EN_COURS, RETOUR_SAUV, RETOUR_ANCIEN, RETOUR_NOUVEAU)):
        return False                                       # les copies servent peut-être encore à réparer un retour
    dossiers = [chemin(n) for n in (PRECEDENT, RECUPEREE) if os.path.isdir(chemin(n))]
    marqueur = os.path.isfile(chemin(RECUP))
    if not dossiers and not marqueur:
        return False
    if time.time() - _effacement_tente_le < 60:            # au plus un essai par minute
        return False
    _effacement_tente_le = time.time()
    for dossier in dossiers:
        shutil.rmtree(dossier, onerror=_lecture_seule)
    if marqueur:
        _supprimer(RECUP)
    if any(os.path.isdir(d) for d in dossiers) or os.path.isfile(chemin(RECUP)):
        if not _effacement_signale:                        # une seule ligne dans le journal, pas une toutes les minutes
            _effacement_signale = True
            noter("la version installée tourne bien, mais la copie de la version d'avant n'a pas pu être effacée "
                  "(nouvel essai chaque minute).")
        return False
    _effacement_signale = False
    noter("la version installée tourne bien : copie de la version d'avant effacée.")
    return True


# ---------- récupération sur la publication officielle ----------
_recup = {"fil": None}


def _essai_autorise():
    """Au plus RECUP_PAR_JOUR téléchargements par jour, espacés d'au moins RECUP_ENTRE_ESSAIS secondes."""
    e = _lire_json(RECUP_ESSAIS) or {}
    jour = time.strftime("%Y%m%d")
    n = e.get("n", 0) if e.get("jour") == jour else 0
    try:
        dernier = float(e.get("dernier") or 0)
    except (TypeError, ValueError):
        dernier = 0
    if not isinstance(n, int) or n >= RECUP_PAR_JOUR or time.time() - dernier < RECUP_ENTRE_ESSAIS:
        return False
    _ecrire_json(RECUP_ESSAIS, {"jour": jour, "n": n + 1, "dernier": time.time()})
    return True


def lancer_recuperation():
    """Au premier arrêt rapide d'une mise à jour sans copie utilisable : refait la copie en arrière-plan (le téléchargement
    ne retarde jamais la relance de Jarvis)."""
    if programme_d_un_autre_compte():
        return                                                 # 2.24 : rien n'est téléchargé dans le dossier d'un autre compte
    marqueur = recuperation_en_attente()
    fil = _recup.get("fil")
    if not marqueur or not version_installee() or copie_utilisable() or (fil is not None and fil.is_alive()):
        return
    if not _essai_autorise():
        return
    avant, apres = str(marqueur["avant"]), str(marqueur["apres"])

    def travail():
        try:
            import jarvis_recuperation as R
        except Exception as erreur:                       # module absent ou cassé : on continue comme avant
            noter(f"récupération de la version {avant} impossible : module illisible ({type(erreur).__name__}).")
            return
        try:
            r = R.recuperer(avant, chemin(RECUPEREE), apres=apres)
            noter(f"version {avant} reprise sur la publication officielle signée : {r['fichiers']} programmes "
                  f"vérifiés (signature, empreintes, numéro de version).")
        except R.Echec as erreur:
            noter(f"version {avant} non récupérée ({erreur.genre}) : {erreur.detail}")
        except Exception as erreur:
            noter(f"version {avant} non récupérée : {type(erreur).__name__} {erreur}")

    fil = threading.Thread(target=travail, daemon=True)
    _recup["fil"] = fil
    fil.start()


def _copie_pour_retour():
    """La copie à utiliser pour le retour : celle de jarvis_maj, sinon celle reprise sur la publication officielle (on
    attend au plus RECUP_ATTENTE_RETOUR secondes un téléchargement déjà commencé)."""
    trouvee = copie_utilisable()
    if trouvee:
        return trouvee
    if not recuperation_en_attente():
        return None
    lancer_recuperation()
    fil = _recup.get("fil")
    if fil is not None:
        fil.join(timeout=RECUP_ATTENTE_RETOUR)
    return copie_utilisable()


RETOUR_EN_COURS = "retour_en_cours.json"       # le retour a commencé à remplacer des fichiers (voir _remplacer_fichiers)
RETOUR_SAUV = RETOUR_EN_COURS + ".sauv"        # double du marqueur, écrit AVANT lui (le marqueur peut être abîmé ou verrouillé)
RETOUR_ANCIEN = "retour_ancien"                # les fichiers d'avant le retour, de quoi tout remettre tel quel
RETOUR_NOUVEAU = "retour_nouveau"              # les fichiers à poser, déjà vérifiés
RETOUR_ATTENTE_S = float(os.environ.get("JARVIS_GARDIEN_REPRISE_S", "30"))   # entre deux essais de remise en état
PORT_GARDIEN = int(os.environ.get("JARVIS_GARDIEN_PORT", "47822"))           # (changé seulement par les essais)
_retour_signale = {"ok": False}


def _nettoyer_retour():
    if programme_d_un_autre_compte():
        return                                                 # 2.24 : jamais de nettoyage dans le dossier d'un autre compte
    shutil.rmtree(chemin(RETOUR_ANCIEN), ignore_errors=True)
    shutil.rmtree(chemin(RETOUR_NOUVEAU), ignore_errors=True)
    for nom in (RETOUR_SAUV, RETOUR_SAUV + ".tmp", RETOUR_EN_COURS + ".tmp"):
        _supprimer(nom)
    _supprimer(RETOUR_EN_COURS)                            # le marqueur part EN DERNIER
    if os.path.exists(chemin(RETOUR_EN_COURS)):
        _retour_signale["traite"] = True                   # il reste (verrouillé) : ce processus a déjà tout remis en ordre


INACCESSIBLE = "<inaccessible>"


def _sha_ou_none(fichier):
    """Empreinte du fichier ; None s'il n'existe pas ; INACCESSIBLE s'il existe mais ne peut pas être lu (verrouillé...)."""
    try:
        return _sha(fichier)
    except FileNotFoundError:
        return None
    except OSError:
        return INACCESSIBLE


def _ecrire_json_atomique(nom, contenu):
    """Écrit à côté puis remplace d'un seul geste : jamais de fichier à moitié écrit."""
    provisoire = chemin(nom) + ".tmp"
    if not ecriture_permise(provisoire):
        return False                                           # 2.24 : programmes d'un autre compte
    try:
        with open(provisoire, "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(provisoire, chemin(nom))
        return True
    except OSError:
        try:
            os.remove(provisoire)
        except OSError:
            pass
        return False


def _ecrire_marqueur(marque):
    ok = _ecrire_json_atomique(RETOUR_SAUV, marque) and _ecrire_json_atomique(RETOUR_EN_COURS, marque)
    if ok:
        _retour_signale["traite"] = False
    return ok


def _marque_valide(m):
    try:
        return (isinstance(m, dict) and isinstance(m.get("cible"), dict) and bool(m["cible"])
                and isinstance(m.get("ancien"), dict) and isinstance(m.get("remplaces"), list)
                and isinstance(m.get("nouveaux"), list)
                and all(isinstance(k, str) and isinstance(v, str) for k, v in list(m["cible"].items()) + list(m["ancien"].items()))
                and all(isinstance(n, str) and os.path.basename(n) == n for n in m["remplaces"] + m["nouveaux"] + list(m["cible"])))
    except Exception:
        return False


def _lire_un_marqueur(nom):
    """('absent'|'ok'|'illisible'|'abime', contenu). « illisible » = le fichier existe mais on n'y accède pas (verrouillé) ;
    « abime » = lu mais vide, tronqué ou incohérent. Jamais confondus avec « absent »."""
    for _ in range(3):
        try:
            with open(chemin(nom), encoding="utf-8") as f:
                brut = f.read()
        except FileNotFoundError:
            return "absent", None
        except OSError:
            time.sleep(0.2)
            continue
        try:
            infos = json.loads(brut)
        except ValueError:
            return "abime", None
        return ("ok", infos) if _marque_valide(infos) else ("abime", None)
    return "illisible", None


def _lire_marqueur():
    statut, marque = _lire_un_marqueur(RETOUR_EN_COURS)
    if statut == "ok":
        return statut, marque
    statut2, sauv = _lire_un_marqueur(RETOUR_SAUV)
    if statut2 == "ok":
        return "ok", sauv                                  # le double remplace un marqueur absent, abîmé ou verrouillé
    if statut == "absent" and statut2 == "absent":
        return "absent", None
    if "illisible" in (statut, statut2):
        return "illisible", None
    return "abime", None


def _marque_reconstruite():
    """Marqueur abîmé : on le refait à partir des copies conservées (l'état d'avant dans retour_ancien, la version visée
    dans la copie de sécurité), vérifiées par empreintes. None s'il n'y a rien pour le refaire."""
    ancien_dossier = chemin(RETOUR_ANCIEN)

    def noms(dossier):
        try:
            return sorted(n for n in os.listdir(dossier) if n.startswith("jarvis_") and n.endswith(".py"))
        except (FileNotFoundError, NotADirectoryError):
            return []                                      # dossier réellement absent : pas de données de réparation
        except OSError:
            raise                                          # dossier présent mais inaccessible : ce n'est PAS une absence

    def empreinte(fichier):
        try:
            return _sha(fichier)
        except FileNotFoundError:
            return None                                    # fichier réellement disparu
        # tout autre OSError (verrou, accès refusé...) remonte : donnée présente mais inaccessible pour l'instant

    try:
        ancien = {}
        for n in noms(ancien_dossier):
            h = empreinte(os.path.join(ancien_dossier, n))
            if h is not None:
                ancien[n] = h
    except OSError:
        return INACCESSIBLE
    premier = None
    for source in (PRECEDENT, RECUPEREE):                  # (retour_nouveau se vide au fil des remplacements : il ne peut pas servir)
        try:
            cibles = noms(chemin(source))
        except OSError:
            return INACCESSIBLE
        if not cibles or not set(ancien) <= set(cibles):
            continue                                       # une copie qui ne couvre pas tous les fichiers remplacés ne dit pas la cible
        try:
            cible = {n: h for n, h in ((n, empreinte(os.path.join(chemin(source), n))) for n in cibles) if h is not None}
        except OSError:
            return INACCESSIBLE                            # copie de la version visée présente mais verrouillée : on attend
        ordre = [n for n in cibles if n != "jarvis_gardien.py"] + [n for n in cibles if n == "jarvis_gardien.py"]
        marque = {"remplaces": [n for n in ordre if n in ancien], "nouveaux": [n for n in ordre if n not in ancien],
                  "cible": cible, "ancien": dict(ancien), "ordre": ordre, "source": source, "reconstruite": True,
                  "revenue": version_installee(chemin(source)) or None, "retour_precedent": None}
        if _etat_retour(marque) in ("complet", "initial"):
            return marque
        premier = premier or marque
    if premier is None and ancien:                         # plus de copie de la version visée : on peut encore tout remettre comme avant
        premier = {"remplaces": sorted(ancien), "nouveaux": [], "cible": {}, "ancien": dict(ancien), "ordre": sorted(ancien),
                   "source": PRECEDENT, "reconstruite": True, "revenue": None, "retour_precedent": None}
    return premier


def _etat_retour(marque):
    """« complet » : tous les fichiers du retour sont ceux de la version visée ; « initial » : tous ceux d'avant le retour
    (et rien de plus) ; « melange » sinon. Les empreintes du marqueur font foi, pas le nombre de fichiers."""
    cible, ancien = marque.get("cible") or {}, marque.get("ancien") or {}
    if cible and all(_sha_ou_none(chemin(n)) == cible[n] for n in cible):
        return "complet"
    if (ancien and all(_sha_ou_none(chemin(n)) == ancien[n] for n in ancien)
            and all(_sha_ou_none(chemin(n)) is None for n in marque.get("nouveaux", []))):
        return "initial"
    return "melange"


def _poser(source, nom):
    """Copie source -> chemin(nom) en deux temps (copie à côté, puis remplacement d'un seul geste)."""
    provisoire = chemin(nom) + ".retour"
    if not ecriture_permise(provisoire):
        raise PermissionError(f"{nom} : programmes d'un autre compte Windows, non remplacés")
    shutil.copy2(source, provisoire)
    try:
        os.replace(provisoire, chemin(nom))
    finally:
        if os.path.exists(provisoire):
            try:
                os.remove(provisoire)
            except OSError:
                pass


def _annuler(marque):
    """Remet les fichiers dans l'état d'AVANT le retour (empreintes vérifiées). True si c'est fait."""
    if programme_d_un_autre_compte():
        return False                                           # 2.24 : programmes d'un autre compte, jamais touchés
    ancien_dossier, ancien =chemin(RETOUR_ANCIEN), marque.get("ancien") or {}
    for nom in marque.get("remplaces", []):
        if _sha_ou_none(chemin(nom)) == ancien.get(nom):
            continue
        source = os.path.join(ancien_dossier, nom)
        try:
            if ancien.get(nom) and _sha(source) != ancien[nom]:
                return False                                   # la sauvegarde de l'état d'avant est abîmée : on n'y touche pas
            _poser(source, nom)
        except OSError:
            return False
    for nom in marque.get("nouveaux", []):
        try:
            os.remove(chemin(nom))
        except FileNotFoundError:
            pass
        except OSError:
            return False
    precedent = marque.get("retour_precedent")
    try:
        if precedent is None:
            _supprimer(RETOUR)
        else:
            with open(chemin(RETOUR), "w", encoding="utf-8") as f:
                f.write(precedent)
    except OSError:
        return False
    return _etat_retour(marque) == "initial"


def _completer(marque):
    """Achève le retour (l'autre sens) quand la remise à l'état d'avant est impossible. True si tout est posé."""
    cible = marque.get("cible") or {}
    if not cible or programme_d_un_autre_compte():        # 2.24 : programmes d'un autre compte, jamais touchés
        return False
    for nom, empreinte in cible.items():
        if _sha_ou_none(chemin(nom)) == empreinte:
            continue
        for dossier in (chemin(RETOUR_NOUVEAU), chemin(marque.get("source") or PRECEDENT)):
            candidat = os.path.join(dossier, nom)
            if _sha_ou_none(candidat) == empreinte:
                try:
                    _poser(candidat, nom)
                except OSError:
                    return False
                break
        else:
            return False
    return _etat_retour(marque) == "complet"


def annuler_retour(marque=None):
    if programme_d_un_autre_compte():
        return False                                           # 2.24 : rien n'est remis ni effacé chez un autre compte
    marque =marque or _lire_json(RETOUR_EN_COURS)
    if not marque:
        return True
    ok = _annuler(marque)
    if ok:
        _nettoyer_retour()
    return ok


def _finaliser_retour(marque):
    """Ce qui suit un retour réussi (reprenable : le marqueur n'est effacé qu'à la fin)."""
    if programme_d_un_autre_compte():
        return                                                 # 2.24 : ni modules, ni copies, ni marqueurs d'un autre compte
    source =chemin(marque.get("source") or PRECEDENT)
    _supprimer("mise_a_jour.json")                         # le bilan « la mise à jour n'a pas abouti » serait en trop
    if os.path.isfile(os.path.join(source, MODULES_AVANT)):       # 15/12/2026 : les modules Python d'avant aussi
        ok, detail = remettre_modules(chemin("python-env", "Scripts", "python.exe"), os.path.join(source, MODULES_AVANT))
        noter(("retour à la version d'avant : " if ok else "retour à la version d'avant, ATTENTION : ") + detail)
    shutil.rmtree(chemin(PRECEDENT), ignore_errors=True)
    shutil.rmtree(chemin(RECUPEREE), ignore_errors=True)
    _supprimer(RECUP)
    _nettoyer_retour()


def retour_coherent_en_lecture():
    """2.24, programmes d'un autre compte Windows : le même diagnostic que reparer_retour, en LECTURE SEULE (rien n'est
    posé, remis, effacé ni réécrit). True si les programmes peuvent servir tels quels : aucun retour à moitié fait, ou un
    marqueur que le compte qui a installé ignorerait lui aussi. False tant qu'un mélange de versions est possible ou
    qu'un élément est inaccessible : Jarvis n'est pas lancé, c'est au compte qui a installé de remettre en ordre."""
    _retour_signale["raison"] = ""
    attente = " Ce compte n'y touche pas : le compte Windows qui a installé Jarvis le remettra en ordre."
    statut, marque = _lire_marqueur()
    if statut == "absent":
        return True
    if statut == "illisible":
        _retour_signale["raison"] = "Le marqueur d'un retour à la version d'avant est inaccessible." + attente
        return False
    if statut == "abime":
        marque = _marque_reconstruite()                    # (lecture seule : listes et empreintes)
        if marque == INACCESSIBLE:
            _retour_signale["raison"] = "Le marqueur d'un retour est abîmé et une copie est inaccessible." + attente
            return False
        if marque is None:
            return True                                    # le compte qui a installé l'ignorerait aussi
    try:
        installee = version_sure()
    except OSError as erreur:
        _retour_signale["raison"] = f"jarvis_claude.py est inaccessible ({type(erreur).__name__})." + attente
        return False
    if (installee and not marque.get("reconstruite")
            and _nombres(installee) not in (_nombres(marque.get("refusee")), _nombres(marque.get("revenue")))):
        return True                                        # marqueur d'un vieux retour : la version a changé depuis
    ancien_connu = marque.get("ancien") or {}
    for nom, empreinte in (marque.get("cible") or {}).items():
        actuel = _sha_ou_none(chemin(nom))
        if actuel == INACCESSIBLE:
            _retour_signale["raison"] = f"{nom} est inaccessible." + attente
            return False
        if actuel is not None and actuel not in (empreinte, ancien_connu.get(nom)):
            return True                                    # changé depuis (mise à jour ultérieure) : marqueur périmé
    if _etat_retour(marque) in ("complet", "initial"):
        return True                                        # une seule version en place : rien de mélangé
    _retour_signale["raison"] = "Un retour à la version d'avant est à moitié fait dans les programmes." + attente
    return False


def reparer_retour():
    """Remet de l'ordre après un retour interrompu (plantage, coupure, erreur). Renvoie True quand plus rien n'est à
    moitié fait (tout est posé, ou tout est remis comme avant), False si c'est impossible pour l'instant.
    17/12/2026 : un marqueur ou un fichier INACCESSIBLE (verrouillé, illisible) n'est jamais pris pour une absence : on
    n'efface rien, on ne décide rien, et Jarvis n'est pas lancé tant que ce n'est pas éclairci. Un marqueur abîmé est
    refait à partir des copies conservées.
    2.24 : pour les programmes d'un autre compte Windows, seulement le diagnostic, en lecture (retour_coherent_en_lecture)."""
    if programme_d_un_autre_compte():
        return retour_coherent_en_lecture()
    _retour_signale["raison"] = ""
    statut, marque = _lire_marqueur()
    if statut == "illisible" and _retour_signale.get("traite"):
        return True                                        # reste d'un retour que CE processus a déjà réparé (marqueur verrouillé)
    if statut == "illisible":
        _retour_signale["raison"] = "Le marqueur du retour est inaccessible (verrouillé ?) : rien n'est effacé ni décidé."
        return False
    if statut == "absent":
        shutil.rmtree(chemin(RETOUR_NOUVEAU), ignore_errors=True)          # préparation abandonnée : rien n'avait été touché
        shutil.rmtree(chemin(RETOUR_ANCIEN), ignore_errors=True)
        return True
    if statut == "abime":
        marque = _marque_reconstruite()
        if marque == INACCESSIBLE:
            _retour_signale["raison"] = ("Le marqueur du retour est abîmé et un fichier de réparation est inaccessible "
                                         "(verrouillé ?) : rien n'est effacé ni décidé.")
            return False
        if marque is None:
            noter("le marqueur d'un retour interrompu est abîmé et aucune copie ne permet de le refaire : il est ignoré.")
            _nettoyer_retour()
            return True
        noter("le marqueur d'un retour interrompu est abîmé : refait à partir des copies conservées (rien n'a été effacé).")
    try:
        installee = version_sure()
    except OSError as erreur:
        _retour_signale["raison"] = f"jarvis_claude.py est inaccessible ({type(erreur).__name__}) : rien n'est effacé ni décidé."
        return False
    if (installee and not marque.get("reconstruite")
            and _nombres(installee) not in (_nombres(marque.get("refusee")), _nombres(marque.get("revenue")))):
        _nettoyer_retour()                                 # marqueur d'un vieux retour (la version a changé depuis) : on n'y touche pas
        noter("ancien marqueur de retour ignoré (la version installée a changé depuis).")
        return True
    ancien_connu = marque.get("ancien") or {}
    for nom, empreinte in (marque.get("cible") or {}).items():
        actuel = _sha_ou_none(chemin(nom))
        if actuel == INACCESSIBLE:
            _retour_signale["raison"] = f"{nom} est inaccessible (verrouillé ?) : rien n'est effacé ni décidé."
            return False
        if actuel is not None and actuel not in (empreinte, ancien_connu.get(nom)):
            _nettoyer_retour()                             # un fichier a un 3e contenu : changé depuis (mise à jour ultérieure)
            noter("ancien marqueur de retour ignoré (des fichiers ont été changés depuis).")
            return True
    etat = _etat_retour(marque)
    if etat == "complet":
        _finaliser_retour(marque)
        noter(f"retour à la version {marque.get('revenue')} terminé après une interruption : tous les programmes sont ceux de cette version.")
        return True
    if _annuler(marque):
        _nettoyer_retour()
        noter("un retour à la version d'avant avait été interrompu : tout a été remis comme avant.")
        return True
    if _completer(marque):
        _finaliser_retour(marque)
        noter(f"un retour à la version {marque.get('revenue')} avait été interrompu : il a été terminé.")
        return True
    return False


def terminer_retour_interrompu(attendre=True):
    """Au démarrage et avant chaque lancement : tant qu'un retour est à moitié fait et ne peut être ni annulé ni terminé,
    JARVIS N'EST PAS LANCÉ (jamais deux versions mélangées) ; nouvel essai toutes les RETOUR_ATTENTE_S secondes (un
    fichier verrouillé un instant par un antivirus se libère)."""
    try:
        if reparer_retour():
            return True
    except Exception as erreur:
        noter(f"remise en état d'un retour interrompu : {type(erreur).__name__} {erreur}")
    if not attendre:
        return False
    essais = 0
    while True:
        if essais % max(1, int(600 / max(RETOUR_ATTENTE_S, 1))) == 0:          # une ligne toutes les 10 minutes au plus
            noter("remise en état incomplète après un retour interrompu : Jarvis n'est pas relancé tant que les "
                  "fichiers ne sont pas cohérents (nouvel essai toutes les "
                  f"{int(RETOUR_ATTENTE_S)} secondes). " + (_retour_signale.get("raison") or ""))
        essais += 1
        time.sleep(RETOUR_ATTENTE_S)
        try:
            if reparer_retour():
                noter("remise en état terminée : les fichiers sont cohérents, Jarvis est relancé.")
                return True
        except Exception as erreur:
            noter(f"remise en état d'un retour interrompu : {type(erreur).__name__} {erreur}")


def _remplacer_fichiers(source, fichiers, nouvelle, ancienne):
    """Pose les fichiers de « source » dans le dossier de Jarvis de façon transactionnelle : tout est copié et vérifié à
    côté, l'état d'avant est mis de côté, puis chaque fichier est remplacé ; la moindre erreur remet tout comme avant.
    jarvis_gardien.py est remplacé EN DERNIER : jusqu'au bout, le gardien du disque est celui qui sait réparer ; une
    fois remplacé, tous les autres fichiers le sont déjà. Renvoie True si tout est posé et vérifié."""
    if programme_d_un_autre_compte():
        return False                                           # 2.24 : programmes d'un autre compte, jamais remplacés
    nouveau, ancien_dossier =chemin(RETOUR_NOUVEAU), chemin(RETOUR_ANCIEN)
    _nettoyer_retour()
    ordre = [n for n in fichiers if n != "jarvis_gardien.py"] + [n for n in fichiers if n == "jarvis_gardien.py"]
    existants = [n for n in ordre if os.path.isfile(chemin(n))]
    cible, ancien = {}, {}
    try:
        os.makedirs(nouveau)
        os.makedirs(ancien_dossier)
        for nom in ordre:                                  # 1. à côté, et vérifiés contre l'original
            shutil.copy2(os.path.join(source, nom), os.path.join(nouveau, nom))
            cible[nom] = _sha(os.path.join(source, nom))
            if _sha(os.path.join(nouveau, nom)) != cible[nom]:
                raise OSError(f"{nom} mal copié")
        for nom in existants:                              # 2. l'état d'avant, de quoi tout remettre
            shutil.copy2(chemin(nom), os.path.join(ancien_dossier, nom))
            ancien[nom] = _sha(chemin(nom))
            if _sha(os.path.join(ancien_dossier, nom)) != ancien[nom]:
                raise OSError(f"{nom} mal sauvegardé")
    except OSError as erreur:
        noter(f"retour à la version d'avant annulé avant tout changement : {erreur}")
        _nettoyer_retour()
        return False
    try:
        with open(chemin(RETOUR), encoding="utf-8") as f:
            retour_precedent = f.read()
    except OSError:
        retour_precedent = None
    marque = {"remplaces": existants, "nouveaux": [n for n in ordre if n not in existants], "cible": cible,
              "ancien": ancien, "ordre": ordre, "source": os.path.basename(source), "refusee": nouvelle,
              "revenue": ancienne, "retour_precedent": retour_precedent}
    try:
        if not _ecrire_marqueur(marque):
            raise OSError("marqueur impossible à écrire")
        with open(chemin(RETOUR), "w", encoding="utf-8") as f:            # écrit AVANT : une coupure ne l'oublie pas
            json.dump({"refusee": nouvelle, "revenue": ancienne, "quand": int(time.time())}, f)
    except OSError as erreur:
        noter(f"retour à la version d'avant annulé avant tout changement : {erreur}")
        _supprimer(RETOUR)
        if retour_precedent is not None:
            try:
                with open(chemin(RETOUR), "w", encoding="utf-8") as f:
                    f.write(retour_precedent)
            except OSError:
                pass
        _nettoyer_retour()
        return False
    try:
        for nom in ordre:                                  # 3. chaque fichier d'un coup (remplacement atomique)
            os.replace(os.path.join(nouveau, nom), chemin(nom))
        for nom in ordre:                                  # 4. contrôle final contre l'original
            if _sha(chemin(nom)) != cible[nom]:
                raise OSError(f"{nom} différent après remplacement")
    except OSError as erreur:
        ok = _annuler(marque)
        if ok:
            _nettoyer_retour()
        noter(f"retour à la version d'avant impossible ({erreur}) : " +
              ("tout a été remis comme avant, aucun mélange de versions." if ok else
               "remise en état incomplète : Jarvis ne sera pas relancé avant que les fichiers soient cohérents."))
        return False
    _finaliser_retour(marque)
    return True


def revenir_en_arriere():
    """Remet les programmes de la version d'avant. Renvoie (version qui ne démarrait pas, version remise), ou None
    si ce n'est pas possible (pas de copie, copie non intègre, d'une autre mise à jour ou de la même version, ou
    erreur pendant le remplacement : dans ce cas rien n'a changé, ou la remise en état est reprise au démarrage)."""
    if programme_d_un_autre_compte():
        _noter_lecture_seule("le retour à la version d'avant")
        return None
    try:
        lisible = version_sure()
    except OSError as erreur:
        noter(f"retour à la version d'avant reporté : jarvis_claude.py est inaccessible ({type(erreur).__name__}). "
              "Rien n'a été changé ni effacé.")
        return None
    if not lisible:
        noter("retour à la version d'avant impossible : le numéro de la version installée est illisible. Rien n'a été changé.")
        return None
    trouvee = _copie_pour_retour()
    if not trouvee:
        return None
    infos, source = trouvee
    fichiers = sorted(n for n in os.listdir(source) if n.startswith("jarvis_") and n.endswith(".py"))
    ancienne, nouvelle = version_installee(source), version_installee()
    if not _remplacer_fichiers(source, fichiers, nouvelle, ancienne):
        return None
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


def copie_faite_avant(infos, debut, maintenant=None):
    """17/12/2026 (mise à jour 2.14, 3 PC) : la copie faite juste avant une mise à jour ne compte que pour la version
    lancée APRÈS elle. Le gardien d'avant la mise à jour, lancé depuis plus de 10 minutes, la croyait validée et
    l'effaçait avant même que la nouvelle version démarre : plus de retour possible si elle ne démarrait pas.
    Une date absente, illisible, avant 2020 ou dans le futur ne prouve rien : la copie est alors GARDÉE (elle sera
    remplacée à la prochaine mise à jour), jamais effacée."""
    try:
        quand = float(infos.get("quand"))
    except (TypeError, ValueError, AttributeError):
        return False
    if not math.isfinite(quand) or quand < 1_577_836_800:        # 01/01/2020
        return False
    if quand > (time.time() if maintenant is None else maintenant) + 300:     # dans le futur (horloge déréglée)
        return False
    return quand <= debut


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
        infos = mise_a_jour_en_attente() if maintenant - debut >= VALIDEE_APRES else None
        if infos and copie_faite_avant(infos, debut, maintenant):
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
    infos = mise_a_jour_en_attente()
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
    if duree >= ARRET_RAPIDE or programme_d_un_autre_compte():
        return 0                                           # 2.24 : un autre compte ne décide jamais d'un retour en arrière
    if exterieur or not mise_a_jour_en_attente():
        return arrets_rapides
    arrets_rapides += 1                                    # juste après une mise à jour : elle ne démarre pas ?
    if arrets_rapides == 1 and not copie_utilisable():
        lancer_recuperation()                              # pas de copie utilisable : on la refait pendant que Jarvis se relance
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


def _reparer_maj_coupee(verrou):
    """Le compte qui a installé : mise à jour coupée (2.23, n° 170), exactement comme avant. True : le gardien s'arrête."""
    try:                                                   # 2.23 (n° 170) : mise à jour coupée par une panne de courant
        import jarvis_maj_coupee
        suite = jarvis_maj_coupee.reparer(DOSSIER, noter)
        if suite in ("en cours", "impossible"):
            return True                                    # la mise à jour travaille encore : c'est elle qui relancera Jarvis
        if suite == "remis":                               # ce gardien-ci peut être le nouveau : on repart avec l'ancien, entier
            verrou.close()
            subprocess.Popen([sys.executable, chemin("jarvis_gardien.py")], cwd=DOSSIER)
            return True
    except Exception as erreur:
        noter(f"mise à jour coupée : {type(erreur).__name__}")
        if os.path.exists(chemin("mise_a_jour_en_cours.json")):
            return True
    return False


def demarrage_sans_toucher():
    """2.24 : un autre compte Windows démarre sur des programmes déjà là (souvent en lecture seule pour lui). Rien n'est
    réparé ni écrit dans leur dossier : jarvis_maj_coupee.reparer y travaillerait, et un échec d'écriture empêchait Jarvis
    de démarrer. Seule vérification, en lecture : une mise à jour en cours ou coupée chez le compte qui a installé
    (programmes peut-être à moitié remplacés) -> Jarvis n'est pas lancé, rien n'est changé. True : on peut lancer."""
    en_cours = chemin("mise_a_jour_en_cours.json")
    try:
        present = jarvis_compte.existe(en_cours)
    except Exception:
        present = True                                     # dans le doute, jamais deux versions mélangées
    if present:
        noter("une mise à jour des programmes est en cours ou a été coupée chez le compte Windows qui a installé Jarvis : "
              "Jarvis n'est pas lancé pour ce compte tant qu'elle n'est pas terminée (rien n'a été changé ni effacé).")
        return False
    noter("programmes installés par un autre compte Windows : utilisés tels quels, en lecture ; "
          "les données de ce compte sont dans son propre dossier.")
    return True


def main():
    verrou = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        verrou.bind(("127.0.0.1", PORT_GARDIEN))   # un seul gardien à la fois
    except OSError:
        verrou.close()
        if not (jarvis_compte and jarvis_compte.verrou(PORT_GARDIEN, "gardien")):     # 2.24 : un seul par compte Windows
            return
    environnement = dict(os.environ, JARVIS_GARDIEN="1")
    relances, blocages, arrets_rapides = [], [], 0
    if programme_d_un_autre_compte():                      # 2.24 : programmes d'un autre compte, utilisés tels quels
        if not demarrage_sans_toucher():
            return
    elif _reparer_maj_coupee(verrou):
        return
    terminer_retour_interrompu()
    preparer_recuperation()
    while True:
        terminer_retour_interrompu()                       # jamais de lancement avec deux versions mélangées
        try:                                               # 2.23 : un fichier abîmé est remis avant que Jarvis le lise
            import jarvis_copies
            jarvis_copies.verifier()
        except Exception as erreur:
            noter(f"copies des fichiers : {type(erreur).__name__}")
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
