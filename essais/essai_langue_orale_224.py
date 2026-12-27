"""Paroles fictives. Respect du français, des marques et des choix de langue."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_parakeet as ecoute
import jarvis_langage as langue
from jarvis_conversation import Flux

faits = 0
erreurs = []
def controle(nom, valide):
    global faits
    faits += 1
    if not valide:
        erreurs.append(nom)
        print("NON", nom)

for t in ("Do you know?", "Can you hear?", "I don't understand.", "Where are we?", "What time is it?", "Turn it off",
          "Hello there", "Tell me more", "How are you?", "Open the window", "I want help", "Jarvis, stop it now!"):
    controle("réécoute " + t, ecoute.douteux(t))
    controle("langue " + t, langue.en_anglais(t))
    controle("précision " + t, "répéter" in str(langue.repondre(t)))

for t in ("Joue Let It Be", "Lis Game of Thrones", "Ouvre The Last of Us", "Traduis how are you",
          "Ferme Windows Media Player", "Baisse le son de YouTube Music", "Mets The Voice sur la télé",
          "Montre-moi Windows Update", "Comment dit-on I am hungry en anglais ?", "Cherche You Are Here",
          "Ouvre my zone.", "Quelle heure est-il ?", "Jarvis", "Oui.", "Non", "Merci.", "Stop", "D'accord", "Ouvre Chrome.", "Lance Steam", "Merci, Jarvis", "Bonjour Jarvis"):
    controle("pas d'écoute superflue " + t, not ecoute.douteux(t))
    controle("pas de faux anglais " + t, not langue.en_anglais(t))

for t in ("Chrome", "Brunch Gemini", "", "Charlie.", "Fil.", "See you.", "Coupe Chrome", "Ferme Chrome", "Ouvre Chloé", "Lance sept", "Ouvre Crâne", "Éteins tout"):
    controle("précaution courte " + t, ecoute.douteux(t))

en = "I can help you with that."
for demande in ("Comment je fais ?", "Que sais-tu faire ?", "À quoi sers-tu ?"):
    controle("français par défaut " + demande, langue.reponse_francaise(demande, en) == langue._REPONSE_ANGLAISE)
for demande in ("Traduis cette phrase", "Réponds-moi en anglais", "Lis ce message", "Cite le texte", "Répète cette phrase en anglais", "Montre le code source"):
    controle("demande explicite " + demande, langue.reponse_francaise(demande, en) == en)
for titre in ("Je peux t'aider à utiliser Windows Update.", "Windows Media Player", "The Last of Us", "Game of Thrones", "Spotify",
              "Ça fait douze.", "« I can help you with that. »", "Tu peux sélectionner Play now.", "https://example.test/you/can/do/it", ""):
    controle("réponse préservée " + titre, langue.reponse_francaise("Quelle application ?", titre) == titre)

for t in ("Intel i5 16 Go", "i7 8 Go RTX", "i9-12900K 16 Go", "i3 4 Go", "Ryzen 5 8 Go", "Intel Core i5, 32 Go de RAM"):
    controle("configuration " + t, not langue.en_anglais(t))
    controle("configuration sans fausse relance " + t, "répéter" not in str(langue.repondre(t)))
for t in ("and piano and suite", "quand ... and ... piano and keyboard", "to downtown to station", "the moon the stars"):
    controle("fragment incompris " + t, "répéter" in str(langue.repondre(t)))
for t in ("Traduis rock and roll and more", "Joue Rock and Roll and Blues", "Lance The Way of the World", "Thank you!"):
    controle("titre ou demande comprise " + t, "répéter" not in str(langue.repondre(t)))

flux = Flux.__new__(Flux)
flux.prefixe = ""
flux.demande = "Que sais-tu faire ?"
controle("voix en français", flux._morceaux(en) == [langue._REPONSE_ANGLAISE])
controle("pas de répétition", not flux._morceaux("What do you need?"))
flux = Flux.__new__(Flux)
flux.prefixe = ""
flux.demande = "Traduis ce message en anglais"
controle("voix anglaise explicitement demandée", flux._morceaux(en) == [en])
print(f"{faits-len(erreurs)} réussis, {len(erreurs)} ratés.")
sys.exit(int(bool(erreurs)))
