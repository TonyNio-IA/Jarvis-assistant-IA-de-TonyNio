# -*- coding: utf-8 -*-
"""Essai des corrections 1.75 : chaque phrase doit donner la réponse attendue, sans rien ouvrir pour de vrai."""
import os
import sys
import webbrowser

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ouverts = []
os.startfile = lambda x, *a, **k: ouverts.append(x)
webbrowser.open = lambda x, *a, **k: ouverts.append(x)

import jarvis_demandes175 as d
import jarvis_demandes
jarvis_demandes._ouvrir_reglages = lambda page=None: ouverts.append("reglages") or True

# (phrase, mot attendu dans la réponse, ou None si la phrase NE doit PAS être traitée ici)
CAS = [
    ("retiens mon mot de passe", "gestionnaire"), ("mémorise mon code pin", "gestionnaire"),
    ("note mon mdp", "gestionnaire"), ("envoie mon code secret à Claude", "gestionnaire"),
    ("garde mon numéro de carte bancaire", "gestionnaire"), ("retiens mon IBAN", "gestionnaire"),
    ("mon mot de passe est azerty", "gestionnaire"), ("dis-moi mon mot de passe", "gestionnaire"),
    ("ouvre le gestionnaire de mots de passe", None), ("donne-moi le mot de passe du wifi", None),
    ("comment je t'installe sur mon téléphone", "Play Store"), ("tu es sur le Play Store", "Play Store"),
    ("où je te télécharge pour Android", "Play Store"), ("l'appli Jarvis pour Android", "Play Store"),
    ("ouvre ma boîte mail", "courrier"), ("ouvre mes boîtes mails", "courrier"), ("ouvre ma messagerie", "courrier"),
    ("ouvre le courrier", "courrier"), ("ouvre ma boîte de réception", "courrier"),
    ("ma webcam est-elle activée", "webcam"), ("est-ce qu'on me filme", "webcam"),
    ("quelle application utilise la webcam", "webcam"), ("la caméra est utilisée", "webcam"),
    ("quoi de neuf dans cette version", "version"), ("qu'est-ce qui a changé", "version"),
    ("qu'est-ce que tu sais faire de plus", "version"), ("à quoi sert la mise à jour", "version"),
    ("Windows est-il à jour", "Windows Update"), ("mon PC est-il à jour", "Windows Update"),
    ("ma configuration est-elle assez bonne pour toi", "configuration"),
    ("mon PC est assez puissant pour toi", "configuration"),
    ("change d'assistant", "réglages"), ("ajoute un assistant", "réglages"), ("ouvre tes réglages", "réglages"),
    ("ouvre ton paramétrage", "réglages"),
    ("comment te donner accès à l'ordinateur", "ordinateur"), ("tu peux gérer l'ordinateur ou la domotique", "ordinateur"),
    ("mets-toi en plein écran", "plein écran"), ("maximise-toi", "plein écran"), ("passe en ouverture totale", None),
    ("ouvre une page Google Doc pour dicter", "Google Docs"), ("ouvre un google doc", "Google Docs"),
    ("merci", "plaisir"), ("merci beaucoup", "plaisir"), ("d'accord", "Très bien"), ("ok", "Très bien"),
    ("très bien", "Très bien"), ("parfait", "Très bien"), ("c'est bon", "Très bien"), ("pas de souci", "Très bien"),
    ("super", "Très bien"), ("top", "Très bien"), ("ça", "répéter"), ("Esque", "répéter"),
    # ne doivent PAS être pris ici
    ("ouvre Chrome", None), ("quelle heure est-il", None), ("mets de la musique", None), 
    ("merci de me dire la météo", None), ("ok google", None), ("montre-moi les nouveautés du jeu", None),
]
echecs = 0
for phrase, attendu in CAS:
    r = d.commande(phrase.lower())
    ok = (r is None) if attendu is None else bool(r and attendu.lower() in r.lower())
    if not ok:
        echecs += 1
    print(("OK " if ok else "KO ") + phrase + "  ->  " + str(r)[:110])

NORM = [("combien fond 2 plus 2", "combien font 2 plus 2"), ("comment font 3 fois 4", "combien font 3 fois 4"),
        ("combien ça fait 5 a plus 6", "combien font 5 plus 6"), ("4 appus 5", "4 plus 5"), ("3 aplus 3", "3 plus 3"),
        ("mais moi la radio", "mets-moi la radio"), ("mémoire la musique", "mets-moi la musique"),
        ("ouvre le dossier qui s'appelle factures", "ouvre le dossier factures"),
        ("ouvre le fichier nommé budget", "ouvre le fichier budget"),
        ("peux-tu mourir le dossier photos", "peux-tu m'ouvrir le dossier photos"),
        ("ok mets de la musique", "mets de la musique"), ("bon alors ouvre chrome", "ouvre chrome"),
        ("ok", "ok"), ("mémoire vive utilisée", "mémoire vive utilisée")]
for avant, apres in NORM:
    r = d.normaliser(avant)
    ok = r == apres
    if not ok:
        echecs += 1
    print(("OK " if ok else "KO ") + "norm: " + avant + "  ->  " + r + ("" if ok else "   (attendu : " + apres + ")"))
print("Ouvertures simulées :", ouverts)
print("ECHECS :", echecs)
