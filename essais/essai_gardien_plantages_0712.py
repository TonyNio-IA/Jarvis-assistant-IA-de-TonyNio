# -*- coding: utf-8 -*-
"""2.07 (PC e955ca, 07/12/2026) : un PC qui plantait déjà en accès mémoire avec la version d'avant ne doit pas
refuser la nouvelle version pour ces mêmes plantages ; et le rapport d'un arrêt inattendu garde le fil qui a planté."""
import datetime, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_gardien as G
import jarvis_rapports as R

ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


maj = time.mktime((2026, 12, 6, 21, 0, 0, 0, 0, -1))


def journal(lignes):
    f = tempfile.NamedTemporaryFile("w", delete=False, suffix=".log", encoding="utf-8")
    f.write("\n".join(lignes) + "\n")
    f.close()
    return f.name


def ligne(jour, h, code, duree):
    return f"[gardien {jour}/12 {h}] Jarvis s'est arrêté tout seul (code {code}) après {duree} s : relance."


G.sauvegarde_en_attente = lambda: {"version": "2.05", "vers": "2.07", "quand": maj, "fichiers": 80}
j = journal([ligne("05", "10:00:00", 3221225477, 25), ligne("06", "08:00:00", 3221225477, 44),
             ligne("06", "20:30:00", 3221225477, 70), ligne("06", "21:05:00", 3221225477, 30)])
verifier("3 plantages mémoire rapides avant la mise à jour : pas de retour en arrière", G.plantait_deja_avant(j))
j = journal([ligne("05", "10:00:00", 3221225477, 25), ligne("06", "21:05:00", 3221225477, 30),
             ligne("06", "21:06:00", 3221225477, 30), ligne("06", "21:07:00", 3221225477, 30)])
verifier("plantages seulement après la mise à jour : retour possible", not G.plantait_deja_avant(j))
j = journal([ligne("05", "10:00:00", 3221225477, 300), ligne("06", "08:00:00", 3221225477, 400),
             ligne("06", "20:30:00", 1, 20), ligne("06", "20:40:00", 1, 20)])
verifier("plantages lents ou d'un autre code : retour possible", not G.plantait_deja_avant(j))
j = journal([ligne("01", "10:00:00", -1073741819, 25), ligne("02", "08:00:00", -1073741819, 44),
             ligne("03", "20:30:00", -1073741819, 70)])
verifier("code négatif reconnu aussi", G.plantait_deja_avant(j))
G.sauvegarde_en_attente = lambda: None
verifier("pas de mise à jour en attente : rien", not G.plantait_deja_avant(j))

# apres_arret : 3 arrêts rapides après la mise à jour, PC qui plantait déjà -> pas de retour en arrière
appels = []
G.sauvegarde_en_attente = lambda: {"version": "2.05", "vers": "2.07", "quand": maj, "fichiers": 80}
G.revenir_en_arriere = lambda: appels.append(1) or ("2.07", "2.05")
G.alleger_affichage = lambda: False
G.ecrire_reprise = lambda *a: None
G.noter = lambda *a: None
G.JOURNAL = journal([ligne("05", "10:00:00", 3221225477, 25), ligne("06", "08:00:00", 3221225477, 44),
                     ligne("06", "20:30:00", 3221225477, 70)])
n = 0
for _ in range(3):
    n = G.apres_arret(G.CODE_ACCES_MEMOIRE, 30, n)
verifier("apres_arret : pas de retour quand la version d'avant plantait déjà", not appels)
G.JOURNAL = journal([])
n = 0
for _ in range(3):
    n = G.apres_arret(G.CODE_ACCES_MEMOIRE, 30, n)
verifier("apres_arret : retour quand la nouvelle version est seule en cause", appels == [1])

# rapport d'un arrêt inattendu : le fil qui a planté passe avant les autres
session = ["Windows fatal exception: access violation", "",
           "Current thread 0x00001a2c (most recent call first):",
           '  File "D:\\Assistant\\python-env\\Lib\\site-packages\\vosk\\__init__.py", line 147 in __init__',
           '  File "D:\\Assistant\\jarvis_claude.py", line 3722 in main',
           "", "Thread 0x00000cb8 (most recent call first):",
           '  File "D:\\Assistant\\jarvis_reacteur.py", line 2958 in lancer',
           "[gardien 06/12 21:20:00] Jarvis s'est arrêté tout seul (code 3221225477) après 25 s : relance."]
a = R.arrets_inattendus(session)
texte = " | ".join(a[0]["avant"]) if a else ""
print("   ", texte)
verifier("le rapport garde l'erreur et le fil fautif", "access violation" in texte and "Current thread" in texte
         and "in __init__" in texte and "lancer" not in texte)
verifier("le nom du module est gardé, pas le dossier", "vosk" in texte and "Assistant\\python-env" not in texte)

print(f"{ok} réussis, {ko} ratés.")
sys.exit(1 if ko else 0)
