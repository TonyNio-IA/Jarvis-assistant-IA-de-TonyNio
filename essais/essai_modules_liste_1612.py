# -*- coding: utf-8 -*-
"""16/12/2026 (audit 2.13, point 5) - la liste « modules_avant.txt » doit être sûre avant de retirer un module.
  - elle est écrite d'un coup (fichier provisoire puis remplacement) : une écriture interrompue ne laisse jamais une
    liste à moitié écrite à la place de la bonne ;
  - elle porte le nombre de modules et une empreinte SHA-256 : une liste coupée PILE en fin de ligne (qui passait
    toutes les anciennes vérifications) n'est plus jugée sûre, donc aucun module n'est désinstallé ;
  - une liste notée par une ancienne version (sans en-tête) reste lue comme avant.
Tout se passe dans un dossier provisoire ; aucun vrai module n'est installé ni retiré (pip n'est pas appelé)."""
import io, os, shutil, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_appliquer_maj as A
import jarvis_gardien as G

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


MODULES = {f"paquet{i}": f"paquet{i}=={i}.0" for i in range(12)}
D = tempfile.mkdtemp(prefix="essai_modules_liste_")
try:
    for nom, mod in (("appliquer_maj", A), ("gardien", G)):
        d = os.path.join(D, nom)
        os.makedirs(d)
        mod._modules_installes = lambda python: dict(MODULES)
        fichier = os.path.join(d, mod.MODULES_AVANT)

        # 1. liste notée : en-tête avec nombre et empreinte
        verifier(mod.noter_modules("python", d), f"{nom} : liste notée")
        brut = io.open(fichier, encoding="utf-8").read()
        verifier(brut.startswith("#") and "12" in brut.splitlines()[0] and "sha256" in brut.splitlines()[0].lower(),
                 f"{nom} : en-tête avec le nombre de modules et l'empreinte SHA-256")
        verifier(os.listdir(d) == [mod.MODULES_AVANT], f"{nom} : aucun fichier provisoire laissé ({os.listdir(d)})")

        avant = {k: v for k, v in MODULES.items()}
        sure, pourquoi = mod._liste_sure(brut, avant, dict(MODULES))
        verifier(sure, f"{nom} : liste intacte jugée sûre ({pourquoi})")

        # 2. liste coupée pile en fin de ligne (une ligne de moins) : plus sûre
        lignes = brut.splitlines(keepends=True)
        coupee = "".join(lignes[:-1])
        avant_c = {l.split("==")[0]: l.strip() for l in coupee.splitlines() if "==" in l}
        sure, pourquoi = mod._liste_sure(coupee, avant_c, dict(MODULES))
        verifier(not sure, f"{nom} : liste coupée en fin de ligne refusée ({pourquoi or 'jugée sûre !'})")

        # 3. une ligne changée (même nombre) : plus sûre
        abimee = brut.replace("paquet3==3.0", "paquet3==9.9")
        sure, pourquoi = mod._liste_sure(abimee, avant, dict(MODULES))
        verifier(not sure, f"{nom} : liste modifiée refusée ({pourquoi or 'jugée sûre !'})")

        # 4. ancienne liste sans en-tête : lue comme avant
        ancienne = "\n".join(sorted(MODULES.values())) + "\n"
        sure, pourquoi = mod._liste_sure(ancienne, avant, dict(MODULES))
        verifier(sure, f"{nom} : ancienne liste (sans en-tête) toujours acceptée ({pourquoi})")

        # 5. écriture interrompue : l'ancienne bonne liste reste en place
        vrai_open = open

        class Panne(io.StringIO):
            def write(self, s):
                raise OSError("disque plein (simulé)")

        def open_en_panne(chemin, mode="r", *a, **k):
            if "w" in mode:
                vrai_open(chemin, mode, *a, **k).close()      # le fichier est créé/vidé, comme un vrai open("w")
                return Panne()
            return vrai_open(chemin, mode, *a, **k)

        mod.open = open_en_panne
        try:
            resultat = mod.noter_modules("python", d)
        finally:
            del mod.open
        verifier(not resultat, f"{nom} : écriture en panne signalée")
        verifier(io.open(fichier, encoding="utf-8").read() == brut,
                 f"{nom} : la bonne liste d'avant est restée intacte")
        verifier(os.listdir(d) == [mod.MODULES_AVANT], f"{nom} : aucun reste d'écriture ({os.listdir(d)})")
finally:
    shutil.rmtree(D, ignore_errors=True)

print(f"{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
