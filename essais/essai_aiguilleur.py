# -*- coding: utf-8 -*-
"""Essai de l'aiguilleur (jarvis_aiguilleur) : ce qu'il doit traduire, et surtout ce qu'il doit laisser tranquille.
Ne lit ni n'écrit aucun fichier.   python essais\\essai_aiguilleur.py"""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_aiguilleur as A

ETEINDRE, CE_PC, VEILLE = "éteins l'ordinateur", "ouvre ce pc", "mets le pc en veille"
DOIT = {
    # vues dans les rapports (retranscriptions réelles)
    "Ferme l'Ordie.": ETEINDRE, "ferme l'ordi": ETEINDRE, "ouver cepc": CE_PC, "ouvre ordinater": CE_PC,
    "ouvre ordinateur": CE_PC, "met mon pc en veille": VEILLE, "PC en veille": VEILLE,
    "Jarvis, relis mes melles.": "lis mes mails", "Rouvre mes notes.": "ouvre mes notes", "ouvre reglage": "ouvre les réglages",
    "ouvre ses musices, MP3.": "ouvre le dossier musique", "ouver le dossier de telechargement": "ouvre le dossier téléchargements",
    "Je veux que tu fermes toutes mes fenêtres, je te confirme.": "ferme toutes les fenêtres",
    "Jarvis lance-moi un morceau.": "mets de la musique",
    # variantes imaginées (même sens)
    "Jarvis ferme l'ordinateur s'il te plaît": ETEINDRE, "éteins le pc": ETEINDRE, "éteint l'ordi stp": ETEINDRE,
    "est-ce que tu peux fermer l'ordinateur": ETEINDRE, "tu peux éteindre mon ordi": ETEINDRE,
    "ouvre mon ordinateur": CE_PC, "affiche ce PC": CE_PC, "mets l'ordi en veille": VEILLE, "mon pc en veille merci": VEILLE,
    "ouvre le dossier photo": "ouvre le dossier images", "montre-moi mes photos": "ouvre le dossier images",
    "ouvre mes vidéos": "ouvre le dossier vidéos", "ouvre mes documents": "ouvre le dossier documents",
    "affiche mes téléchargements": "ouvre le dossier téléchargements", "lis mes emails": "lis mes mails",
    "relis-moi mes mails": "lis mes mails", "ouvre le navigateur internet": "ouvre le navigateur",
    "ferme toutes les fenêtres s'il vous plaît": "ferme toutes les fenêtres", "joue une chanson": "mets de la musique",
    "passe-moi de la musique": "mets de la musique", "ouvre mes réglages": "ouvre les réglages",
}
JAMAIS = [
    # déjà la commande connue (rien à traduire : sinon elle tournerait en rond)
    ETEINDRE, CE_PC, VEILLE, "lis mes mails", "ouvre le dossier musique", "mets de la musique",
    # questions, négations, conseils
    "comment éteindre l'ordinateur", "pourquoi mon pc est en veille", "ne ferme pas l'ordinateur",
    "n'éteins pas le pc", "ne mets jamais le pc en veille", "comment ouvrir mes mails", "quand est-ce que tu lis mes mails",
    "faut-il éteindre l'ordinateur", "aide-moi à ouvrir ce pc", "comment faire pour ouvrir mes notes",
    # constats
    "le pc est en veille", "mon ordinateur est éteint",
    # un mot de plus que l'aiguilleur ne connaît pas : la phrase suit son chemin habituel
    "ferme la porte", "ferme l'ordinateur de Paul", "ouvre la fenêtre de la cuisine", "éteins la lumière",
    "ferme l'onglet", "ouvre mes notes et fais-moi un programme de sport", "mets de la musique de Daft Punk",
    "lis mes mails de Paul", "ouvre le dossier Claude", "Offre mon dossier image.", "Oui, pour mon dossier photo.",
    "musique.", "de la musique, merci.", "ouvre mon dossier.", "ferme", "ouvre", "Ordinateur.",
    "achète un ordinateur", "le meilleur ordinateur portable", "écris une chanson", "mets la table",
    # mots proches d'un mot connu mais qui veulent dire autre chose
    "ouvre mes votes", "lance une liste", "mets une note",
    # trouvés par le banc sur 21 203 phrases (02/12/2026) : un verbe proche d'un verbe connu n'est jamais corrigé
    "accélère l'ordinateur", "accélère mon PC", "accélère la musique", "mets pause à la musique", "relie mes mails",
    "relie mes courriels", "ouvert mon ordinateur", "efface mes mails", "lie mes mails",
]
ok = ko = 0
for p, attendu in DOIT.items():
    r = A.traduire(p)
    if r == attendu:
        ok += 1
    else:
        ko += 1
        print(f"NON « {p} » -> {r!r} (attendu {attendu!r})  {A.analyser(p)}")
for p in JAMAIS:
    r = A.traduire(p)
    if r is None:
        ok += 1
    else:
        ko += 1
        print(f"NON « {p} » ne doit rien donner -> {r!r}  {A.analyser(p)}")
# chaque traduction est une commande que Jarvis connaît (elle ne se retraduit pas elle-même)
for canon in set(A._REGLES.values()):
    if A.traduire(canon) is None:
        ok += 1
    else:
        ko += 1
        print(f"NON la commande « {canon} » se retraduit")
print(f"{ok} / {ok + ko} essais réussis.")
sys.exit(1 if ko else 0)
