# -*- coding: utf-8 -*-
"""1.81 - « relance ta mise à jour » / « pourquoi ta mise à jour a échoué » (la mise à jour de Jarvis, pas celle d'un jeu),
« ferme toutes mes fenêtres » (avec confirmation), « ouvre mon dossier » sans nom, déplacement d'une fenêtre d'écran (les mots)."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_maj, jarvis_notes_maj, jarvis_extras, jarvis_fenetres, jarvis_demandes175

# 1. mise à jour de Jarvis : jamais confondue avec les notes de mise à jour d'un jeu
RELANCE = ["relance ta mise à jour", "Relance ta mise à jour s'il te plaît", "jarvis relance ta mise à jour", "réessaie ta mise à jour",
           "recommence ta mise à jour", "refais ta mise à jour", "retente la mise à jour", "relance la mise à jour",
           "réessaie de te mettre à jour"]
PROBLEME = ["pourquoi ta mise à jour a échoué", "pourquoi ta mise à jour a échoué deux fois", "ta mise à jour a raté",
            "ta mise à jour ne marche pas", "ta mise à jour n'a pas marché", "ta mise à jour est bloquée", "ta mise à jour a planté",
            "pourquoi tu n'arrives pas à te mettre à jour"]
for p in RELANCE:
    assert jarvis_maj._RELANCE_MAJ.search(p.lower()), ("relance", p)
for p in PROBLEME:
    assert jarvis_maj._PROBLEME_MAJ.search(p.lower()) and not jarvis_maj._RELANCE_MAJ.search(p.lower()), ("probleme", p)
for p in ["relance la mise à jour de Windows", "résumé de la dernière mise à jour de League of Legends", "pourquoi la mise à jour de fortnite a échoué"]:
    assert not jarvis_maj._RELANCE_MAJ.search(p.lower()), ("jeu/windows pas relancé", p)
for p in RELANCE[:7] + PROBLEME:
    assert jarvis_notes_maj.demande(p) is None, ("pris pour un jeu", p, jarvis_notes_maj.demande(p))
assert jarvis_notes_maj.demande("notes de patch de Fortnite")
assert "réessayer" in jarvis_maj.explication_echec_maj()

# 2. ferme toutes mes fenêtres : confirmation demandée, rien de fermé
for p in ["ferme toutes mes fenêtres", "ferme toutes les fenêtres ouvertes", "ferme toutes mes applications", "ferme tous mes programmes",
          "ferme tout", "ferme tout ce qui est ouvert", "ferme toutes les fenêtres s'il te plaît", "jarvis ferme tout"]:
    attente = []
    r = jarvis_extras.commande_ferme_tout(p, lambda action: attente.append(action))
    assert r and "confirmer" in r and len(attente) == 1, (p, r)
for p in ["ferme la fenêtre", "ferme chrome", "ferme-toi"]:
    assert jarvis_extras.commande_ferme_tout(p, lambda a: None) is None, p

# 3. « ouvre mon dossier » : on demande lequel ; les dossiers habituels restent ouverts par l'autre chemin
for p in ["ouvre mon dossier", "ouvre le dossier", "ouvre un dossier"]:
    assert "Quel dossier" in (jarvis_demandes175.ouvrir_par_nom(p) or ""), p
assert "Quel fichier" in jarvis_demandes175.ouvrir_par_nom("ouvre mon fichier")
for p in ["ouvre mon dossier téléchargements", "ouvre le dossier documents"]:
    assert jarvis_demandes175.ouvrir_par_nom(p) is None, p

# 4. les mots pour changer une fenêtre d'écran
for p in ["déplace la fenêtre sur l'autre écran", "mets cette fenêtre sur l'autre écran", "envoie la fenêtre sur mon deuxième écran",
          "déplace la fenêtre vers l'écran de droite", "passe la fenêtre sur l'écran de gauche", "mets chrome sur le deuxième écran",
          "bouge la fenêtre sur le second écran"]:
    assert re.search(jarvis_fenetres._AUTRE_ECRAN, p) and re.search(jarvis_fenetres._VERBE_ECRAN, p), p
for p in ["mets la fenêtre à gauche", "mets la fenêtre en plein écran", "ferme la fenêtre"]:
    assert not re.search(jarvis_fenetres._AUTRE_ECRAN, p), p
# 5. les nouveautés d'un jeu ne sont pas celles de Jarvis ; une demande de notes de patch n'est pas une note à enregistrer
assert jarvis_demandes175.nouveautes("quelles sont les nouveautes de la mise a jour de minecraft") is None
assert jarvis_demandes175.nouveautes("quoi de neuf") and jarvis_demandes175.nouveautes("quelles sont les nouveautes de la mise a jour")
import jarvis_commandes
assert jarvis_commandes._commande_notes("notes de patch de fortnite", "Notes de patch de Fortnite") is None
print("OK : 1.81 (mise à jour de Jarvis, ferme tout, dossier, écrans, nouveautés)")
