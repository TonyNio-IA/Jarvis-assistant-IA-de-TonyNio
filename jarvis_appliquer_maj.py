"""
JARVIS - mise à jour sans installateur (07/12/2026).

Sur certains PC, un antivirus ou Windows bloque Installer-Jarvis.exe (« Permission denied », « une stratégie de
contrôle d'application a bloqué ce fichier ») : Jarvis ne se mettait plus à jour. Quand la nouvelle version le permet
(« mise_a_jour_directe » dans son manifeste signé), jarvis_maj.py prépare lui-même les nouveaux fichiers : il les
télécharge, vérifie chacun avec le manifeste signé par TonyNio, et les range dans le dossier « mise_a_jour_prete ».
Ce petit programme fait ensuite le reste, avec le Python de Jarvis (aucun .exe nouveau n'est lancé) :
  1. il revérifie chaque fichier préparé (empreinte notée dans plan.json) ;
  2. il arrête Jarvis (le gardien et le réacteur de CE dossier seulement) ;
  3. il garde une copie de chaque fichier qu'il va remplacer ;
  4. il met les nouveaux fichiers en place, et installe les modules Python seulement si leur liste a changé ;
  5. il vérifie que tous les programmes de Jarvis se lisent sans erreur ;
  6. il relance Jarvis.
Au moindre problème après l'arrêt de Jarvis, il remet tous les anciens fichiers, relance Jarvis et note l'échec :
Jarvis passera alors par l'installateur habituel. Il n'utilise aucun autre programme de Jarvis.
  pythonw jarvis_appliquer_maj.py <dossier de Jarvis>
"""

import hashlib
import json
import os
import py_compile
import shutil
import subprocess
import sys
import time

PRETE = "mise_a_jour_prete"          # les fichiers vérifiés de la nouvelle version, et plan.json
SAUVEGARDE = "mise_a_jour_sauvegarde"  # les fichiers remplacés, le temps de la mise à jour
TEMOIN = "mise_a_jour_en_cours.json"    # présent seulement pendant le remplacement des fichiers (n° 170)
RESULTAT = "mise_a_jour_directe.json"  # ce qui s'est passé (lu par jarvis_maj au redémarrage)
TEXTES = (".py", ".md", ".txt", ".json", ".gitignore", ".gitattributes", ".ps1", ".bat", ".cs", ".gs", ".yml",
          ".yaml", ".html", ".css", ".js")
SANS_FENETRE = 0x08000000


class Echec(Exception):
    pass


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


def empreinte(nom, donnees):
    """Même calcul que jarvis_maj.empreinte_canonique (fins de ligne ramenées à « \\n » pour les textes)."""
    if nom.lower().endswith(TEXTES) or os.path.basename(nom).startswith("."):
        donnees = donnees.replace(b"\r\n", b"\n")
    return hashlib.sha256(donnees).hexdigest().upper()


class Application:
    def __init__(self, dossier):
        self.dossier = os.path.abspath(dossier)
        self.prete = os.path.join(self.dossier, PRETE)
        self.sauvegarde = os.path.join(self.dossier, SAUVEGARDE)
        self.remplaces = []          # fichiers relatifs déjà remplacés (pour le retour en arrière)
        self.nouveaux = []           # fichiers qui n'existaient pas avant
        self.plan = None
        self.modules_touches = False     # vrai dès que pip a commencé à installer

    def noter(self, message):
        ligne = f"[mise à jour directe {time.strftime('%d/%m %H:%M:%S')}] {message}\n"
        for nom in ("jarvis.log", "installation.log"):
            try:
                with open(os.path.join(self.dossier, nom), "a", encoding="utf-8") as f:
                    f.write(ligne)
            except OSError:
                pass

    def chemin(self, *morceaux):
        return os.path.join(self.dossier, *morceaux)

    # --- 1. le plan et les fichiers préparés ---
    def lire_plan(self):
        try:
            with open(os.path.join(self.prete, "plan.json"), encoding="utf-8") as f:
                plan = json.load(f)
        except (OSError, ValueError) as e:
            raise Echec(f"plan de mise à jour illisible ({e})")
        if not isinstance(plan, dict) or not isinstance(plan.get("fichiers"), dict) or not plan["fichiers"]:
            raise Echec("plan de mise à jour vide")
        for rel in plan["fichiers"]:
            if rel.startswith(("/", "\\")) or ".." in rel.replace("\\", "/").split("/") or ":" in rel:
                raise Echec(f"chemin refusé dans le plan : {rel}")
        self.plan = plan

    def reverifier(self):
        for rel, attendue in self.plan["fichiers"].items():
            chemin = os.path.join(self.prete, "fichiers", *rel.split("/"))
            try:
                with open(chemin, "rb") as f:
                    donnees = f.read()
            except OSError as e:
                raise Echec(f"fichier préparé illisible : {rel} ({e})")
            if empreinte(rel, donnees) != str(attendue).upper():
                raise Echec(f"le fichier préparé {rel} a changé depuis sa vérification")

    # --- 2. arrêter Jarvis (ce dossier seulement, jamais ce programme-ci) ---
    def processus_de_jarvis(self):
        trouves = []
        moi = os.getpid()
        import psutil            # absent : ImportError, et la mise à jour s'arrête AVANT de toucher à quoi que ce soit
        cibles = (os.path.normcase(self.chemin("jarvis_gardien.py")), os.path.normcase(self.chemin("jarvis_reacteur.py")))
        for p in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                if p.info["pid"] == moi or not str(p.info.get("name") or "").lower().startswith("python"):
                    continue
                ligne = " ".join(p.info.get("cmdline") or [])
                ligne_n = os.path.normcase(ligne)
                if any(c in ligne_n for c in cibles) or (
                        ("jarvis_gardien.py" in ligne or "jarvis_reacteur.py" in ligne) and os.path.normcase(
                            os.path.abspath(p.cwd() or "")) == os.path.normcase(self.dossier)):
                    trouves.append(p)
            except Exception:
                continue
        return trouves

    def arreter_jarvis(self, attente=25):
        fin = time.time() + attente
        while time.time() < fin:
            restants = self.processus_de_jarvis()
            if not restants:
                return True
            # le gardien d'abord : sinon il relancerait le réacteur
            restants.sort(key=lambda p: 0 if "gardien" in " ".join(p.info.get("cmdline") or []) else 1)
            for p in restants:
                try:
                    p.kill()
                except Exception:
                    pass
            time.sleep(1.5)
        return not self.processus_de_jarvis()

    # --- 3 et 4. sauvegarder, remplacer ---
    def mettre_en_place(self):
        shutil.rmtree(self.sauvegarde, ignore_errors=True)
        os.makedirs(self.sauvegarde, exist_ok=True)
        # 2.23 (n° 170) : TOUT est copié d'abord, puis le témoin est écrit, puis seulement les fichiers sont remplacés. Courant
        # coupé au milieu : au démarrage suivant, le gardien remet l'ancienne version entière (jarvis_maj_coupee).
        for rel in self.plan["fichiers"]:
            cible = self.chemin(*rel.split("/"))
            if os.path.exists(cible):
                copie = os.path.join(self.sauvegarde, *rel.split("/"))
                os.makedirs(os.path.dirname(copie), exist_ok=True)
                shutil.copy2(cible, copie)
                self.remplaces.append(rel)
            else:
                self.nouveaux.append(rel)
        self.temoin(True)
        for rel in self.plan["fichiers"]:
            cible = self.chemin(*rel.split("/"))
            source = os.path.join(self.prete, "fichiers", *rel.split("/"))
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            provisoire = cible + ".nouveau"
            shutil.copy2(source, provisoire)
            os.replace(provisoire, cible)

    def temoin(self, present):
        """« une mise à jour est en cours » : écrit d'un coup, et retiré quand une version entière est en place."""
        fichier = self.chemin(TEMOIN)
        if not present:
            try:
                os.remove(fichier)
            except OSError:
                pass
            return
        empreintes = {}
        for rel in self.remplaces:
            with open(os.path.join(self.sauvegarde, *rel.split("/")), "rb") as f:
                empreintes[rel] = hashlib.sha256(f.read()).hexdigest()
        with open(fichier + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "quand": int(time.time()), "version": str(self.plan.get("version") or ""),
                       "remplaces": empreintes, "nouveaux": self.nouveaux}, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(fichier + ".tmp", fichier)

    def revenir_en_arriere(self):
        """Remet chaque fichier remplacé et retire ceux qui étaient nouveaux. Renvoie le nombre de soucis."""
        soucis = 0
        for rel in self.remplaces:
            try:
                cible = self.chemin(*rel.split("/"))
                provisoire = cible + ".ancien"
                shutil.copy2(os.path.join(self.sauvegarde, *rel.split("/")), provisoire)
                os.replace(provisoire, cible)
            except OSError as e:
                soucis += 1
                self.noter(f"retour impossible pour {rel} : {e}")
        for rel in self.nouveaux:
            try:
                os.remove(self.chemin(*rel.split("/")))
            except OSError:
                pass
        liste = os.path.join(self.sauvegarde, MODULES_AVANT)
        if self.modules_touches and os.path.isfile(liste):        # 15/12/2026 : les modules Python d'avant aussi
            ok, detail = remettre_modules(self.chemin("python-env", "Scripts", "python.exe"), liste)
            self.noter(detail)
            if not ok:
                soucis += 1
        return soucis

    # --- modules Python (seulement si leur liste a changé) ---
    def pip(self, arguments, quoi, delai=3600):
        python = self.chemin("python-env", "Scripts", "python.exe")
        if not os.path.exists(python):
            raise Echec("le Python de Jarvis est introuvable")
        commande = [python, "-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location",
                    "--progress-bar", "off"] + arguments
        self.noter(f"{quoi} : installation des modules...")
        r = subprocess.run(commande, cwd=self.dossier, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=delai, creationflags=SANS_FENETRE)
        for ligne in (r.stdout or "").splitlines()[-15:] + (r.stderr or "").splitlines()[-15:]:
            self.noter("pip | " + ligne[:300])
        return r.returncode

    def installer_modules(self, quoi, demande, options, titre):
        """2.22 : versions exactes et empreintes contrôlées (jarvis_modules_verrou). Si cette liste ne convient pas à ce Python,
        installation comme avant. Un fichier refusé par son empreinte est un échec : jamais réessayé sans contrôle."""
        liste = self.chemin(quoi + "_empreintes.txt")
        try:
            verrou = self.chemin("jarvis_modules_verrou.py")
            if os.path.isfile(verrou):
                r = subprocess.run([self.chemin("python-env", "Scripts", "python.exe"), verrou, quoi, liste], capture_output=True,
                                   timeout=60, creationflags=SANS_FENETRE)
                if r.returncode == 0 and os.path.isfile(liste):
                    return self.pip(options + ["--require-hashes", "-r", liste], titre)
            self.noter(f"{titre} : liste avec empreintes non utilisable sur ce PC, versions de {demande}")
        except (OSError, subprocess.SubprocessError) as e:
            self.noter(f"{titre} : liste avec empreintes illisible ({type(e).__name__}), versions de {demande}")
        finally:
            try:
                os.remove(liste)
            except OSError:
                pass
        return self.pip(options + ["-r", self.chemin(demande)], titre)

    def modules(self):
        if self.plan.get("modules") or self.plan.get("modules_ps5"):     # (aussi une mise à jour PS5 seule)
            if not noter_modules(self.chemin("python-env", "Scripts", "python.exe"), self.sauvegarde):
                self.noter("liste des modules d'avant non notée : en cas d'échec, ils ne pourront pas être remis")
        if self.plan.get("modules"):
            self.modules_touches = True
            if self.installer_modules("modules", "requirements.txt", [], "Modules de Jarvis") != 0:
                raise Echec("l'installation des nouveaux modules Python a échoué")
        if self.plan.get("modules_ps5"):
            self.modules_touches = True
            # comme l'installateur : sans leurs dépendances, et un échec n'arrête jamais la mise à jour
            if self.installer_modules("ps5", "requirements-ps5.txt", ["--no-deps"], "Modules de la PS5") != 0:
                self.noter("modules de la PS5 non installés (la mise à jour continue)")

    # --- 5. vérifier que les programmes se lisent ---
    def verifier(self):
        for rel in self.plan["fichiers"]:
            if rel.endswith(".py"):
                try:
                    py_compile.compile(self.chemin(*rel.split("/")), doraise=True,
                                       cfile=os.path.join(self.sauvegarde, "_essai.pyc"))
                except py_compile.PyCompileError as e:
                    raise Echec(f"{rel} ne se lit pas : {str(e)[:200]}")

    # --- 6. relancer Jarvis ---
    def relancer(self):
        raccourci = self.chemin("Jarvis.lnk")
        try:
            if os.path.exists(raccourci):
                os.startfile(raccourci)
                return
        except OSError:
            pass
        pythonw = self.chemin("python-env", "Scripts", "pythonw.exe")
        try:
            subprocess.Popen([pythonw, self.chemin("jarvis_gardien.py")], cwd=self.dossier, creationflags=SANS_FENETRE)
        except OSError as e:
            self.noter(f"relance de Jarvis impossible : {e}")

    def noter_version_windows(self):
        try:
            import winreg
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Jarvis-TonyNio") as cle:
                winreg.SetValueEx(cle, "Version", 0, winreg.REG_SZ, str(self.plan.get("version") or ""))
        except Exception:
            pass

    def ecrire_resultat(self, ok, erreur=""):
        try:
            with open(self.chemin(RESULTAT), "w", encoding="utf-8") as f:
                json.dump({"ok": ok, "version": str((self.plan or {}).get("version") or ""), "erreur": str(erreur)[:300],
                           "quand": int(time.time())}, f, ensure_ascii=False)
        except OSError:
            pass

    def faire(self):
        """Renvoie True si la nouvelle version est en place."""
        try:
            self.lire_plan()
            self.reverifier()
        except Echec as e:                       # Jarvis n'a pas été arrêté : rien n'a changé
            self.noter(f"abandon avant de commencer : {e}")
            self.ecrire_resultat(False, e)
            shutil.rmtree(self.prete, ignore_errors=True)
            return False
        self.noter(f"vers la version {self.plan.get('version')} : {len(self.plan['fichiers'])} fichiers vérifiés.")
        try:
            arrete = self.arreter_jarvis()
        except Exception as e:                   # psutil absent ou cassé : on ne sait pas arrêter Jarvis proprement
            self.noter(f"abandon : impossible de chercher Jarvis ({type(e).__name__} {e}).")
            arrete = False
        if not arrete:
            self.noter("abandon : Jarvis ne s'est pas arrêté.")
            self.ecrire_resultat(False, "Jarvis ne s'est pas arrêté")
            shutil.rmtree(self.prete, ignore_errors=True)
            return False
        try:
            self.mettre_en_place()
            self.modules()
            self.verifier()
        except Exception as e:                   # Echec, OSError, délai de pip dépassé...
            soucis = self.revenir_en_arriere()
            self.noter(f"échec ({e}) : anciens fichiers remis{' (avec ' + str(soucis) + ' souci(s))' if soucis else ''}.")
            self.ecrire_resultat(False, e)
            shutil.rmtree(self.prete, ignore_errors=True)
            if not soucis:                       # tout est revenu : la copie ne sert plus (sinon on la garde)
                self.temoin(False)
                shutil.rmtree(self.sauvegarde, ignore_errors=True)
            self.relancer()
            return False
        self.temoin(False)
        self.noter_version_windows()
        self.noter(f"terminée : version {self.plan.get('version')} en place, Jarvis redémarre.")
        self.ecrire_resultat(True)
        shutil.rmtree(self.prete, ignore_errors=True)
        shutil.rmtree(self.sauvegarde, ignore_errors=True)
        self.relancer()
        return True


def main():
    dossier = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    Application(dossier).faire()


if __name__ == "__main__":
    main()
