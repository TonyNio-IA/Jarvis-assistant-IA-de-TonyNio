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
RESULTAT = "mise_a_jour_directe.json"  # ce qui s'est passé (lu par jarvis_maj au redémarrage)
TEXTES = (".py", ".md", ".txt", ".json", ".gitignore", ".gitattributes", ".ps1", ".bat", ".cs", ".gs", ".yml",
          ".yaml", ".html", ".css", ".js")
SANS_FENETRE = 0x08000000


class Echec(Exception):
    pass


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
        for rel in self.plan["fichiers"]:
            cible = self.chemin(*rel.split("/"))
            source = os.path.join(self.prete, "fichiers", *rel.split("/"))
            if os.path.exists(cible):
                copie = os.path.join(self.sauvegarde, *rel.split("/"))
                os.makedirs(os.path.dirname(copie), exist_ok=True)
                shutil.copy2(cible, copie)
                self.remplaces.append(rel)
            else:
                self.nouveaux.append(rel)
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            provisoire = cible + ".nouveau"
            shutil.copy2(source, provisoire)
            os.replace(provisoire, cible)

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

    def modules(self):
        if self.plan.get("modules"):
            if self.pip(["-r", self.chemin("requirements.txt")], "Modules de Jarvis") != 0:
                raise Echec("l'installation des nouveaux modules Python a échoué")
        if self.plan.get("modules_ps5"):
            # comme l'installateur : sans leurs dépendances, et un échec n'arrête jamais la mise à jour
            if self.pip(["--no-deps", "-r", self.chemin("requirements-ps5.txt")], "Modules de la PS5") != 0:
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
                shutil.rmtree(self.sauvegarde, ignore_errors=True)
            self.relancer()
            return False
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
