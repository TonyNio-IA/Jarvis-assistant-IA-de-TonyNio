# -*- coding: utf-8 -*-
"""
JARVIS - un fichier de données lu et écrit par PLUSIEURS PROGRAMMES (15/12/2026).

rappels.json est écrit par Jarvis (ajout, annulation, rappel dit) et par la tâche de secours de Windows
(jarvis_rappels_windows.py, lancée à part quand Jarvis est fermé). Avant, chacun avait son verrou à lui seul, et les deux
écrivaient par le même fichier provisoire : une écriture pouvait effacer celle de l'autre, et un fichier illisible était lu
comme « aucun rappel » puis réécrit, ce qui effaçait tous les rappels.

  verrou(chemin)        un seul programme à la fois lit-puis-réécrit le fichier (fichier « .verrou » à côté)
  lire_liste(chemin)    la liste ; fichier absent : [] ; fichier abîmé : mis de côté (rien n'est perdu), puis [] ;
                        toute autre erreur de lecture remonte (OSError) : elle n'est jamais prise pour une liste vide
  ecrire_liste(...)     écrit par un fichier provisoire propre à ce programme et à ce fil, puis le remplace d'un coup
"""
import contextlib
import json
import os
import threading
import time

try:
    import msvcrt
except ImportError:                     # hors Windows (jamais chez les utilisateurs) : le verrou ne fait rien
    msvcrt = None


@contextlib.contextmanager
def verrou(chemin, delai=15.0):
    """Verrou partagé entre programmes. TimeoutError (une OSError) si un autre le garde plus de `delai` secondes."""
    f = open(chemin + ".verrou", "a+b")
    pris = False
    try:
        fin = time.time() + delai
        while msvcrt is not None:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                pris = True
                break
            except OSError:
                if time.time() > fin:
                    raise TimeoutError(f"{os.path.basename(chemin)} est occupé par un autre programme")
                time.sleep(0.05)
        yield
    finally:
        if pris:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
        f.close()


def lire_liste(chemin):
    """Voir plus haut. Le fichier abîmé est renommé « <nom>.abime-<date> » à côté."""
    try:
        with open(chemin, encoding="utf-8") as f:
            texte = f.read()
    except FileNotFoundError:
        return []
    try:
        donnees = json.loads(texte)
        if isinstance(donnees, list):
            return donnees
        raise ValueError("ce n'est pas une liste")
    except ValueError as erreur:
        try:                                # 2.23 : la dernière bonne copie d'abord, sinon la liste repart vide
            import jarvis_config
            import jarvis_copies
            if jarvis_copies.reparer(chemin, os.path.dirname(jarvis_config.chemin("config.json"))):
                with open(chemin, encoding="utf-8") as f:
                    donnees = json.loads(f.read())
                if isinstance(donnees, list):
                    return donnees
        except Exception as e:
            print("(Copies des fichiers :", type(e).__name__, e, ")")
        cote = chemin + time.strftime(".abime-%Y%m%d-%H%M%S")
        os.replace(chemin, cote)            # s'il ne peut pas être mis de côté, l'erreur remonte : rien n'est écrasé
        print(f"({os.path.basename(chemin)} était abîmé ({erreur}) : mis de côté sous {os.path.basename(cote)}.)")
        try:
            import jarvis_incidents
            jarvis_incidents.noter("fichier abîmé", os.path.basename(chemin), erreur,
                                   "Un fichier de données était abîmé : il a été mis de côté, et Jarvis repart d'une liste "
                                   "vide pour ce fichier.")
        except Exception:
            pass
        return []


def ecrire_liste(chemin, donnees):
    provisoire = f"{chemin}.{os.getpid()}-{threading.get_ident()}.tmp"
    with open(provisoire, "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    for _ in range(40):                     # un antivirus ou un lecteur peut garder le fichier une fraction de seconde
        try:
            os.replace(provisoire, chemin)
            return
        except PermissionError:
            time.sleep(0.05)
    try:
        os.replace(provisoire, chemin)
    except OSError:
        try:
            os.remove(provisoire)
        except OSError:
            pass
        raise
