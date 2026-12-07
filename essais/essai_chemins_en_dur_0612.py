# -*- coding: utf-8 -*-
"""Essai (06/12/2026) : aucun essai publié n'a le chemin du dossier de Jarvis écrit en dur.

Pourquoi : le 05/12/2026, d'anciens essais visaient un dossier fixe ; lancés depuis un autre endroit, ils ont tourné
sur le Jarvis de tous les jours de TonyNio. Désormais chaque essai trouve Jarvis d'après sa propre place, et cet essai
refuse tout retour en arrière. Seul le code compte : les explications (notices, commentaires) ne sont pas regardées.
Ne lance rien et ne modifie rien : il lit seulement les fichiers de son dossier."""
import ast, os, re, sys, tempfile
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis-essai-chemins-"))   # isolé : rien d'écrit nulle part
ICI = os.path.dirname(os.path.abspath(__file__))
EN_DUR = re.compile("C" + r":(?:\\\\|\\|/)+Jarvis(?: 2)?(?![\w-])", re.I)      # (écrit en deux morceaux : cet essai se lit aussi)
reussis, rates = 0, []


def verifier(nom, condition, detail=""):
    global reussis
    if condition:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATE", nom, f" [{detail}]" if detail else "")


def chemins_en_dur(texte):
    """Les (ligne, chaîne) du CODE qui contiennent un chemin fixe vers Jarvis ; les notices ne comptent pas."""
    arbre = ast.parse(texte)
    notices = set()
    for n in ast.walk(arbre):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            notices.add(id(n.body[0].value))
    return [(n.lineno, n.value[:60]) for n in ast.walk(arbre)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in notices and EN_DUR.search(n.value)]


print("1. Le détecteur reconnaît les formes connues")
lettre = "C" + ":"
for forme in ('import sys\nsys.path.insert(0, r"%s\\Jarvis")' % lettre, 'import os\nos.chdir("%s/Jarvis 2")' % lettre,
              'x = open(r"%s\\Jarvis 2\\jarvis_claude.py")' % lettre, 'nom = 1\ny = rf"%s\\Jarvis\\tests\\image_{nom}.png"' % lettre,
              'RACINE = "%s\\\\Jarvis"' % lettre):
    verifier("vu : " + forme.split("\n")[-1][:50], bool(chemins_en_dur(forme)))
for forme in ('"""Lancer depuis %s\\\\Jarvis 2."""\nx = 1' % lettre, '# copie de %s\\Jarvis\nx = 1' % lettre,
              'x = r"%s\\Jarvis-Createur\\outil.txt"' % lettre, 'def f():\n    """Ne touche pas à %s\\\\Jarvis."""\n    return 1' % lettre,
              'import os\nR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))'):
    verifier("laissé : " + forme.split("\n")[0][:50], not chemins_en_dur(forme))

print("2. Aucun essai de ce dossier n'a un chemin fixe vers Jarvis")
fichiers = sorted(f for f in os.listdir(ICI) if f.endswith(".py"))
verifier("des essais sont bien lus", len(fichiers) > 50, str(len(fichiers)))
fautifs, illisibles = [], []
for f in fichiers:
    try:
        with open(os.path.join(ICI, f), encoding="utf-8-sig") as fichier:
            trouves = chemins_en_dur(fichier.read())
    except Exception as erreur:
        illisibles.append(f"{f} ({type(erreur).__name__})")
        continue
    if trouves:
        fautifs.append(f"{f} ligne {trouves[0][0]}")
verifier("tous les fichiers sont lisibles", not illisibles, ", ".join(illisibles[:6]))
verifier("aucun chemin de Jarvis écrit en dur", not fautifs, " ; ".join(fautifs[:10]))

print(f"{reussis} réussis, {len(rates)} ratés.")
if rates:
    print("Ratés :", " | ".join(rates))
    sys.exit(1)
