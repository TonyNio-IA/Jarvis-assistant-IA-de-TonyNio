# -*- coding: utf-8 -*-
"""P2 (08/12/2026) : quand une mise à jour forcée arrive pendant autre chose, Jarvis rassure sans IA (elle ne touche
qu'à lui), l'annonce une minute avant, et « attends » la repousse de dix minutes (trois fois au plus)."""
import os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_p2_0812_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_SANS_COFFRE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


import jarvis_maj as M


def etat(forcee=True, lancee=False, depuis_demarrage=600):
    M.disponible = ("2.08", "") if forcee else None
    M.forcee = forcee
    M._forcee_lancee = lancee
    M._forcee_lancee_le = time.time() if lancee else 0.0
    M._repousse_jusqua = 0.0
    M._repousse_fois = 0
    M._preavis_le = 0.0
    M._activite_tablette = 0.0
    M.DEMARRAGE = time.time() - depuis_demarrage


# 1. Inquiétudes : rassurées sans IA, avec ou sans mise à jour en attente
etat(forcee=False)
for p in ("j'ai un jeu qui s'installe t'arrêter maintenant risque de le stopper",
          "ta mise à jour va couper mon téléchargement ?", "si tu te mets à jour ça va fermer mes fenêtres ?",
          "ta mise à jour va arrêter mon jeu ?", "tu vas redémarrer, ça va pas couper ma partie ?"):
    r = M.rassurer(p)
    verifier(f"« {p} » -> rassuré", bool(r) and "ne touche qu'à moi" in r)
etat(forcee=True)
for p in ("ça va couper mon téléchargement ?", "tu vas fermer mes fenêtres ?", "ça risque de bloquer ma partie"):
    r = M.rassurer(p)
    verifier(f"« {p} » (mise à jour en attente) -> rassuré, avec « dis attends »", bool(r) and "attends" in r)

# 2. Ce qui n'est PAS une inquiétude sur la mise à jour
etat(forcee=False)
for p in ("attends", "pas maintenant", "ferme mes fenêtres", "arrête la musique", "mets à jour Windows",
          "coupe le son", "je suis en pleine partie", "lance le téléchargement", "tu vas fermer mes fenêtres ?"):
    verifier(f"« {p} » sans mise à jour en attente -> rien", M.rassurer(p) is None)
etat(forcee=True)
for p in ("arrête la musique", "ferme Chrome", "quelle heure est-il", "attends que le minuteur sonne pour me prévenir de "
          "sortir le gâteau du four et ensuite rappelle-moi d'appeler maman ce soir vers huit heures"):
    verifier(f"« {p[:40]} » (mise à jour en attente) -> rien", M.rassurer(p) is None)

# 3. « attends » repousse de dix minutes, trois fois au plus
etat(forcee=True)
for p in ("attends", "non attends, pas maintenant", "je suis en pleine partie", "repousse la mise à jour"):
    etat(forcee=True)
    r = M.rassurer(p)
    verifier(f"« {p} » -> repoussée de dix minutes", bool(r) and "dix minutes" in r and M._repousse_jusqua > time.time() + 500)
    verifier(f"« {p} » -> plus en attente pendant ce temps", not M.forcee_en_attente())
etat(forcee=True)
for i in range(3):
    M.rassurer("attends")
r = M.rassurer("attends")
verifier("4e « attends » -> refusé poliment", "trois fois" in r and M._repousse_fois == 3)
etat(forcee=True, lancee=True)
r = M.rassurer("attends")
verifier("installation déjà lancée -> on le dit, sans promettre", "déjà lancée" in r)

# 4. Préavis d'une minute (pas juste après le démarrage)
etat(forcee=True)
verifier("pas d'installation sans préavis", not M.forcee_a_installer())
p1 = M.preavis_a_dire()
verifier("préavis dit, avec « attends »", bool(p1) and "dans une minute" in p1 and "attends" in p1)
verifier("préavis dit une seule fois", M.preavis_a_dire() is None)
verifier("pas d'installation avant la minute", not M.forcee_a_installer())
M._preavis_le = time.time() - 61
verifier("installation après la minute", M.forcee_a_installer())
etat(forcee=True, depuis_demarrage=10)
verifier("juste après le démarrage : pas de préavis", M.preavis_a_dire() is None)
verifier("juste après le démarrage : installation sans attendre", M.forcee_a_installer())
etat(forcee=True)
M.preavis_a_dire()
M.rassurer("attends")
verifier("après « attends », le préavis sera redit", M._preavis_le == 0.0)
M._repousse_jusqua = time.time() - 1
verifier("dix minutes après : nouveau préavis", bool(M.preavis_a_dire()))

# 5. Branché dans les commandes instantanées (sans IA)
import jarvis_commandes as C
etat(forcee=True)
r = C.commande_instantanee(["j'ai un jeu qui s'installe t'arrêter maintenant risque de le stopper"])
verifier("commande instantanée : rassuré sans IA", bool(r) and "ne touche qu'à moi" in r)
etat(forcee=False)
print(f"\n{ok} OK, {ko} RATÉ(S)")
sys.exit(1 if ko else 0)
