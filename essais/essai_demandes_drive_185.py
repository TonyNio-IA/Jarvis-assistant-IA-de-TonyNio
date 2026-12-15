# -*- coding: utf-8 -*-
"""1.85 : demandes relevées sur le Google Drive du 01/12/2026, qui partaient vers l'IA ou étaient mal comprises.
Rejouées dans le bac à sable (copie temporaire de Jarvis, rien n'est touché sur le PC)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding="utf-8")
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
import jarvis_caractere
jarvis_caractere.actif = lambda: False
import jarvis_demandes185 as D
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if not cond else "")


# 1. Réécritures (sans rien lancer)
R = {
    "Jarvis, peux-tu me mettre de la musique ?": ("relancer", "mets de la musique"),
    "peux tu me mettre une musique douce": ("relancer", "mets musique douce"),
    "de la musique, merci.": ("relancer", "mets de la musique"),
    "une musique douce sans publicité si te plaît.": ("relancer", "mets musique douce"),
    "Jarvis, mets la musique.": ("relancer", "mets de la musique"),
    "met de lamusique rock anne 80": ("relancer", "mets musique rock années 80"),
    "mets de la musique douce": ("relancer", "mets musique douce"),
    "Jarvis lance-moi un morceau.": ("relancer", "mets un morceau"),
    "ouvre ma musique.": ("relancer", "ouvre mon dossier Musique"),
    "mets de la musique, qu'il y a dans ma livrairie.": ("relancer", "mets ma musique"),
    "change ta voix.": ("relancer", "change de voix"),
    "Jarvis se change ta voix en homme.": ("relancer", "prends une voix d'homme"),
    "Change ta voix en masculin.": ("relancer", "prends une voix d'homme"),
    "change ta voix en femme": ("relancer", "prends une voix de femme"),
    "couleur en rouge.": ("relancer", "mets-toi en rouge"),
    "Jarvis, orange.": ("relancer", "mets-toi en orange"),
    "passe en violet": ("relancer", "mets-toi en violet"),
    "ANALYSE MON CPU": ("relancer", "analyse mon pc"),
    "Je peux examiner mon CPU ?": ("relancer", "analyse mon pc"),
    "Fermes le micro.": ("relancer", "ferme le micro"),
    "branche le micro !": ("relancer", "rallume le micro"),
    "connecte le micro du casque": ("relancer", "change de micro"),
    "est-tu a jour maintenant ?": ("relancer", "est-ce que tu es à jour"),
    "ya t il de mise ajour": ("relancer", "est-ce que tu es à jour"),
    "parle moi de toi": ("relancer", "présente-toi"),
    "comment puis je te parler sans taper": ("relancer", "comment te parler"),
    "comment activer le mode vocal": ("relancer", "comment te parler"),
    "ouvre les assistant": ("relancer", "ouvre la page assistants des réglages"),
    "ouvre assistant beta": ("relancer", "ouvre la page assistants des réglages"),
    "ouvre ton assistant de configuration": ("relancer", "ouvre la page assistants des réglages"),
    "ouvre reglage": ("relancer", "ouvre tes réglages"),
    "ouvre tes fichiers de configuration": ("relancer", "ouvre tes réglages"),
    "branche ollama": ("ollama", "ouvre la page assistants des réglages"),
    "je veut que, tu utilise ollama !": ("ollama", "ouvre la page assistants des réglages"),
    "arrête de m'appeler monsieur": ("titre", "Monsieur"),
    "ne m'appelle plus chef": ("titre", "Chef"),
    "Je veux que tu m'appelles Paul.": ("relancer", "appelle-moi paul"),
    "je préfère qu'on se tutoie": ("relancer", "tutoie-moi"),
    "je préfère que tu me vouvoies": ("relancer", "vouvoie-moi"),
}
# 2e relevé du Drive (01/12/2026 après-midi)
R.update({
    "ouver cepc": ("ce_pc", ""),
    "ouvre ce pc": ("ce_pc", ""),
    "ouver le dossier de telechargement": ("relancer", "ouvre le dossier de téléchargements"),
    "Offre mon dossier image.": ("relancer", "ouvre mon dossier image"),
    "Offre une navigateur internet.": ("relancer", "ouvre une navigateur internet"),
    "Peut-tu m'ouvrir ma boîte g-mail": ("relancer", "ouvre gmail"),
    "ouvre ma boîte gmail": ("relancer", "ouvre gmail"),
    "Est-ce que j'ai de nouveaux messages s'il te plaît ?": ("relancer", "est-ce que j'ai des nouveaux mails"),
    "Comment je m'appelle ?": ("prenom", ""),
    "Jarvis, je voudrais bien que tu arrête de m'appeler monsieur.": ("titre", "Monsieur"),
    "Tu as entendu ma requête de ne plus m'appeler monsieur ?": ("titre", "Monsieur"),
    "ce que je voudrais c'est que t'arrête de m'appeler monsieur mais que tu m'appelles Paul": ("relancer", "appelle-moi paul"),
    "Arrête le vous-voiement et tu me tutois.": ("relancer", "tutoie-moi"),
    "Je préfère qu'on se tutois.": ("relancer", "tutoie-moi"),
    "trouve un micro dans mes appareil": ("relancer", "change de micro"),
    "connectoi a casque pour le micro": ("relancer", "change de micro"),
    "connecte mon haut parleur en micro en plus": ("relancer", "change de micro"),
    "je n ai pas de micro qui fonctionne sur cette appareil": ("relancer", "change de micro"),
    "possible chat gpt ?": ("chatgpt", "ouvre la page assistants des réglages"),
    "connectoi toi a chat gpt": ("chatgpt", "ouvre la page assistants des réglages"),
    "J'ai envie de faire un bilogue comme fait de ma batterie.": ("relancer", "état de la batterie"),
    "musique, relaxante, sans publicité. Merci.": ("relancer", "mets musique relaxante"),
    "musique.": ("relancer", "mets de la musique"),
    "Ça va ouvre non, Jarvis ouvre mon dossier musique.": ("relancer", "ouvre mon dossier musique"),
    "comment ouvrir le réacteur": ("reacteur", ""),
    "Jarvis, ouvre les réglages du réacteur": ("reacteur", ""),
    "comment je peux régler le réacteur ?": ("reacteur", ""),
})
for phrase in ("ferme le réacteur", "le réacteur est joli", "mets-toi en vert"):
    verifier(f"réacteur : pas pris « {phrase} »", D.reecrire(phrase) is None, D.reecrire(phrase))
for phrase, attendu in R.items():
    r = D.reecrire(phrase)
    verifier(f"« {phrase} »", r == attendu, r)
# phrases qui ne doivent PAS être prises ici
for phrase in ["mets de la musique", "prends une voix d'homme", "mets-toi en vert", "appelle-toi chef", "quelle heure est-il",
               "ouvre YouTube", "mets ma musique", "rouge ou vert ?", "la couleur du ciel", "orange mécanique est un bon film",
               "appelle maman", "j'aime la musique douce", "change de voix", "ferme le micro"]:
    verifier(f"pas pour ce module : « {phrase} »", D.reecrire(phrase) is None, D.reecrire(phrase))
r = D.reecrire("Jarvis en rose.")
verifier("rose : couleur inconnue, Jarvis le dit", r and r[0] == "dire" and "pas de couleur rose" in r[1], r)
r = D.reecrire("Jarvis change ta couleur de ton truc.")
verifier("« change ta couleur » : Jarvis demande laquelle", r and r[0] == "dire" and "bleu, vert, rouge" in r[1], r)
r = D.reecrire("Peut-tu passer un appel ?")
verifier("appel téléphonique : réponse honnête", r and r[0] == "dire" and "appel" in r[1], r)

# 2. Dans Jarvis (bac à sable) : traité en local, avec la bonne action
CAS = [
    ("Jarvis, peux-tu me mettre de la musique ?", "youtube.com"),
    ("une musique douce sans publicité si te plaît.", "musique%20douce"),
    ("ouvre ma musique.", "my music"),
    ("Jarvis se change ta voix en homme.", None),
    ("couleur en rouge.", None),
    ("ANALYSE MON CPU", None),
    ("ouvre les assistant", None),
    ("branche ollama", None),
    ("parle moi de toi", None),
    ("je préfère qu'on se tutoie", None),
    ("Peut-tu passer un appel ?", None),
]
for phrase, action in CAS:
    traitee, reponse, actions = b.essayer(phrase)
    del b.bloque[:]
    ok = traitee and bool(reponse) and (action is None or any(action.lower() in str(a).lower() for a in actions))
    verifier(f"local : « {phrase} »", ok, (reponse, actions[:2]))
# PC 9283e4 : « ouvre mon dossier musique » proposait trois dossiers « musique » d'un programme (plugins)
for phrase, lien in (("Jarvis, ouvre mon dossier musique.", "shell:My Music"), ("ouvre ma musique.", "shell:My Music"),
                     ("ouvre mon dossier photos", "shell:My Pictures"), ("ouvre le dossier vidéos", "shell:My Video")):
    traitee, reponse, actions = b.essayer(phrase)
    del b.bloque[:]
    verifier(f"dossier de Windows : « {phrase} »", traitee and any(lien.lower() in str(a).lower() for a in actions)
             and "plugins" not in str(reponse), (reponse, actions[:2]))
traitee, reponse, _ = b.essayer("couleur en rouge.")
verifier("rouge : le réacteur change", "rouge" in str(reponse), reponse)
traitee, reponse, _ = b.essayer("Jarvis, comment activer le mode vocal")
verifier("pas de mot répété (« immédiatement immédiatement »)", "immédiatement immédiatement" not in str(reponse), reponse)
traitee, reponse, _ = b.essayer("arrête de m'appeler monsieur")
verifier("« arrête de m'appeler Monsieur » : traité", traitee and "Monsieur" in str(reponse), reponse)
import jarvis_caractere as C
verifier("le titre n'est plus Monsieur", C.titre() != "Monsieur", C.titre())
traitee, reponse, _ = b.essayer("Je veux que tu m'appelles Paul.")
verifier("« je veux que tu m'appelles Paul »", "Paul" in str(reponse) and C.titre() == "Paul", (reponse, C.titre()))
# mode enfant : la musique passe par YouTube Kids, jamais le YouTube ordinaire
import jarvis_enfant
ancien = jarvis_enfant.actif
jarvis_enfant.actif = lambda: True
try:
    traitee, reponse, actions = b.essayer("Jarvis, peux-tu me mettre de la musique ?")
    del b.bloque[:]
    verifier("mode enfant : jamais le YouTube ordinaire", not any("www.youtube.com" in str(a) for a in actions), actions)
finally:
    jarvis_enfant.actif = ancien

print(f"\n{len(BONS)} OK, {len(RATES)} raté(s)")
if RATES:
    print("RATÉS :", RATES)
sys.exit(1 if RATES else 0)
