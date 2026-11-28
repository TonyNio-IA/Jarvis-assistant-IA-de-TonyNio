"""Ouvre la fenêtre des Réglages (dans une copie isolée de Jarvis) directement sur l'onglet « Conversation vocale bêta »,
laisse la page se dessiner puis la ferme. Aucun clic, aucune frappe. Un traceback ou un message d'erreur = raté.
À lancer par : python tests\\lancer_isole.py essai_onglet_conversation.py"""
import os
import sys
import tempfile
import threading
import time

os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(tempfile.mkdtemp(prefix="onglet_conv_"), "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_reglages_ui as ui

erreurs = []
_ancien = threading.excepthook
threading.excepthook = lambda a: (erreurs.append(repr(a.exc_value)), _ancien(a))

ui._fenetre["page"] = os.environ.get("JARVIS_PAGE_ESSAI", "Conversation vocale bêta")
ui.ouvrir()
for _ in range(60):                                  # jusqu'à 6 s pour dessiner la fenêtre
    time.sleep(0.1)
    if erreurs:
        break
time.sleep(1.5)
lignes = [e for e in ui.REGLAGES if e[1] == "Conversation vocale bêta"]
print("Réglages de l'onglet :", [e[0] for e in lignes])
print("Fenêtre ouverte :", ui._fenetre.get("ouverte"), "| fil vivant :", ui._fenetre.get("fil").is_alive())
bon = not erreurs and len(lignes) == 5 and ui._fenetre.get("fil").is_alive()
print("RÉSULTAT :", "bon" if bon else "RATÉ", erreurs)
sys.stdout.flush()
os._exit(0 if bon else 1)
