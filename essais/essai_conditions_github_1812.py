# -*- coding: utf-8 -*-
"""Essai de non-regression des conditions de GitHub (18/12/2026) : la publication 2.15 s'etait arretee sur deux essais que
ce PC ne voyait pas (fins de ligne converties sur Windows, .gitignore de la publication incomplet).
Donnees fictives uniquement : un petit depot temporaire ; rien du vrai depot n'est touche."""
import os, re, shutil, subprocess, sys, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
echecs = 0
def verif(nom, ok):
    global echecs
    print("ok  " if ok else "ECHEC", nom)
    if not ok:
        echecs += 1

def git(*args, cwd=None):
    return subprocess.run(["git", "-c", "user.name=essai", "-c", "user.email=essai@example.invalid", *args], cwd=cwd,
                          capture_output=True, text=True, timeout=60, creationflags=0x08000000 if os.name == "nt" else 0)

if git("--version").returncode != 0:
    print("ok   git absent : essai des fins de ligne non applicable")
else:
    SIGNE = b'{"fictif": true}\n{"signature": "AAAA"}\n'          # octets avec fins de ligne Unix, comme un manifeste signe
    for regle, doit_changer in (("", True), ("fixtures/* -text\n", False)):
        tmp = tempfile.mkdtemp(prefix="gh-")
        try:
            src, clone = os.path.join(tmp, "src"), os.path.join(tmp, "clone")
            os.makedirs(os.path.join(src, "fixtures"))
            open(os.path.join(src, "fixtures", "manifeste.json"), "wb").write(SIGNE)
            open(os.path.join(src, ".gitattributes"), "w", newline="").write(regle)
            git("init", "-q", cwd=src)
            git("-c", "core.autocrlf=false", "add", "-A", cwd=src)
            git("-c", "core.autocrlf=false", "commit", "-q", "-m", "fictif", cwd=src)
            r = git("-c", "core.autocrlf=true", "clone", "-q", "-c", "core.autocrlf=true", src, clone)
            verif("le clone Windows est bien lisible", r.returncode == 0)
            lu = open(os.path.join(clone, "fixtures", "manifeste.json"), "rb").read() if r.returncode == 0 else b""
            if os.name == "nt":                 # la conversion n'existe que sous Windows (comme l'executeur de GitHub)
                if doit_changer:
                    verif("sans la regle -text : Windows convertit les fins de ligne (le piege existe bien)", lu == SIGNE.replace(b"\n", b"\r\n"))
                else:
                    verif("avec la regle -text : octets identiques apres clonage autocrlf=true", lu == SIGNE)
            else:
                verif("clonage fictif reussi", r.returncode == 0 and lu != b"")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

# la regle reelle du depot pour les manifestes signes de recuperation
ga = os.path.join(RACINE, ".gitattributes")
# 18/12/2026 : vérifiée dans un dépôt (.git), sur GitHub (GITHUB_ACTIONS) ou dès que le fichier est là. Dans une INSTALLATION
# de Jarvis (contrôle « comme un utilisateur ») il n'y a ni dépôt ni .gitattributes (l'installateur ne le copie pas) :
# la règle n'y a pas de sens, c'est dit, sans compter de succès.
depot = os.path.exists(os.path.join(RACINE, ".git")) or os.environ.get("GITHUB_ACTIONS") == "true" or os.path.isfile(ga)
if os.path.isdir(os.path.join(RACINE, "essais", "fixtures_recuperation")) and depot:
    texte = open(ga, encoding="utf-8", errors="replace").read() if os.path.isfile(ga) else ""
    verif(".gitattributes : essais/fixtures_recuperation/* -text", bool(re.search(r"^essais/fixtures_recuperation/\* -text\s*$", texte, re.M)))
elif os.path.isdir(os.path.join(RACINE, "essais", "fixtures_recuperation")):
    print("info .gitattributes : non applicable (installation de Jarvis : pas un dépôt git, fichier non copié par l'installateur)")

# fichiers propres a chaque PC : jamais publies, donc dans le .gitignore de ce dossier
gi = os.path.join(RACINE, ".gitignore")
motifs = [x.strip() for x in open(gi, encoding="utf-8", errors="replace").read().splitlines()] if os.path.isfile(gi) else []
for nom in ("derniere_version_gardien.json", "recuperation_en_attente.json", "recuperation_essais.json",
            "retour_en_cours.json", "retour_en_cours.json.sauv", "retour_en_cours.json.tmp"):
    verif(f".gitignore : {nom}", nom in motifs)

print("ECHECS :", echecs)
sys.exit(1 if echecs else 0)
