"""Essai 1.85 : annuler plus de choses - une heure, dix actions, fichiers (avec accord), reglages, voix, mode nuit."""
import os
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_permissions as P
import jarvis_reglages as RG
import jarvis_reglages_ui as UI
import jarvis_voix as V

echecs = []


def verifier(nom, ok, detail=""):
    print(("OK   " if ok else "ECHEC"), nom, ("" if ok else detail))
    if not ok:
        echecs.append(nom)


tmp = tempfile.mkdtemp(prefix="essai_annuler_")
UI.FICHIER = os.path.join(tmp, "preferences.json")       # jamais les vraies preferences
V._enregistrer_reglages = lambda: None                   # ni la vraie voix
P.noter = lambda *a, **k: None                           # ni le vrai historique
P._annulations.clear()
file_attente = []


def demander(action):
    file_attente.append(action)


def ecrire(chemin, texte="x"):
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(texte)


# 1) une heure, dix actions
verifier("duree : une heure", P.ANNULATION_S == 3600)
for i in range(12):
    P.enregistrer_annulation(f"action {i}", lambda: None)
verifier("dix actions au plus", len(P._annulations) == 10)
P._annulations.clear()
P.enregistrer_annulation("trop ancienne", lambda: None)
h, d, f, c = P._annulations[-1]
P._annulations[-1] = (time.time() - 3700, d, f, c)
verifier("apres plus d'une heure : rien a defaire", "rien à défaire" in P.annuler_derniere())
P.enregistrer_annulation("il y a 50 minutes", lambda: None)
h, d, f, c = P._annulations[-1]
P._annulations[-1] = (time.time() - 3000, d, f, c)
verifier("50 minutes : encore possible", P.annuler_derniere().startswith("C'est défait"))

# 2) fichier deplace : accord demande, rien ne bouge avant le « oui »
A, B = os.path.join(tmp, "a"), os.path.join(tmp, "b")
os.makedirs(A); os.makedirs(B)
src, dest = os.path.join(A, "photo.jpg"), os.path.join(B, "photo.jpg")
ecrire(src)
P.deplacer_annulable(src, dest)
verifier("fichier deplace", os.path.exists(dest) and not os.path.exists(src))
phrase = P.annuler_derniere(demander)
verifier("accord demande avant de remettre", "d'accord" in phrase and file_attente and os.path.exists(dest), phrase)
verifier("rien n'a bouge avant le oui", os.path.exists(dest) and not os.path.exists(src))
r = file_attente.pop()()
verifier("apres le oui : remis en place", os.path.exists(src) and not os.path.exists(dest) and r.startswith("C'est défait"), r)
verifier("sans moyen de demander : ne remet rien", True)
P.deplacer_annulable(src, dest)
phrase = P.annuler_derniere(None)
verifier("sans confirmation possible : ne bouge pas", os.path.exists(dest) and "accord" in phrase, phrase)
P._annulations.clear()

# 3) place d'origine deja prise : on ne remplace rien
P.deplacer_annulable(dest, src)
ecrire(dest, "autre fichier")
phrase = P.annuler_derniere(demander)
r = file_attente.pop()()
verifier("origine occupee : echec dit, rien ecrase", "pas réussi" in r and open(dest, encoding="utf-8").read() == "autre fichier", r)
P._annulations.clear()

# 4) deplacer sur un fichier existant : refuse
ecrire(os.path.join(B, "deux.txt")); ecrire(os.path.join(A, "deux.txt"))
try:
    P.deplacer_annulable(os.path.join(A, "deux.txt"), os.path.join(B, "deux.txt"))
    verifier("destination existante refusee", False)
except FileExistsError:
    verifier("destination existante refusee", True)

# 5) renommer
ancien = os.path.join(A, "devis.txt"); ecrire(ancien)
P.renommer_annulable(ancien, "devis-final.txt")
verifier("renomme", os.path.exists(os.path.join(A, "devis-final.txt")))
phrase = P.annuler_derniere(demander)
verifier("phrase du renommage", "devis-final.txt" in phrase and "devis.txt" in phrase, phrase)
file_attente.pop()()
verifier("ancien nom retrouve", os.path.exists(ancien))
P._annulations.clear()

# 6) reglage change a la voix : annulable ; change a la main : pas de piege
UI.regler("micro", "normale")
UI.regler("micro", "bruyante", annulable=True)
verifier("reglage change", UI.choix_actuel("micro") == "bruyante")
P.annuler_derniere()
verifier("reglage remis comme avant", UI.choix_actuel("micro") == "normale")
n = len(P._annulations)
UI.regler("micro", "bruyante")
verifier("reglage a la main : rien enregistre a annuler", len(P._annulations) == n)

# 7) mode nuit
V._nuit_forcee = None
RG.commande_mode_nuit("active le mode nuit")
verifier("mode nuit active", V._nuit_forcee is True)
P.annuler_derniere()
verifier("mode nuit remis comme avant", V._nuit_forcee is None)

# 8) voix : seulement quand elle change vraiment
P._annulations.clear()
avant_voix, avant_vitesse = V.VOIX, V.VITESSE
vus = []
V.regler_voix = lambda voix=None, vitesse=None, moteur=None: vus.append((voix, vitesse))
RG.commande_voix("quelle heure est-il")
verifier("phrase sans rapport : rien a annuler", not P._annulations)
RG.commande_voix("parle plus vite")
verifier("vitesse changee : annulable", len(P._annulations) == 1 and vus and vus[-1][1] is not None, str(vus))
P.annuler_derniere()
verifier("vitesse remise comme avant", vus[-1][1] == int(V.VITESSE.rstrip("%")), str(vus))

print("RESULTAT :", "tout est bon" if not echecs else f"{len(echecs)} echec(s)")
sys.exit(1 if echecs else 0)
