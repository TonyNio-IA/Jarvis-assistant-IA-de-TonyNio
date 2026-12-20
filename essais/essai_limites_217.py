# -*- coding: utf-8 -*-
"""2.17 (objectif 17) : ce que Jarvis ne fait pas est dit franchement (payer, acheter, réserver, SMS, appareil non relié,
mesure du corps, photo, scanner, impression, gravure, formatage), sans action, sans réseau, au tutoiement comme au
vouvoiement. Tout ce que Jarvis sait faire garde sa réponse : le module n'est consulté qu'à la dernière étape locale.
Autres phrases que celles du jeu de mesure. Bac à sable."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_limites as L
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        traitee, r, effets = b.essayer(q)
    return str(r), [e for e in effets if "powershell" not in str(e).lower()]


print("1. Chaque famille a sa phrase, sans aucune action")
for q, mot in [("fais-moi un virement de cent euros à Paul", "paiement"), ("paie mon loyer", "paiement"), ("règle la facture de téléphone", "paiement"),
               ("achète un billet de train pour Lyon", "commande"), ("commande des sushis", "commande"), ("réserve-moi un taxi pour 8 heures", "réservation"),
               ("prends-moi un rendez-vous chez le coiffeur", "réservation"), ("envoie un texto à maman", "SMS"), ("écris un sms à Julie", "SMS"),
               ("préchauffe le four", "pas relié"), ("éteins la cafetière", "pas relié"), ("verrouille la porte d'entrée", "piloter"),
               ("ouvre le portail", "piloter"), ("mets en route la bouilloire s'il te plaît", "pas relié"), ("mesure ma tension", "capteur"),
               ("prends mon pouls", "capteur"), ("prends-moi en photo", "Caméra"), ("numérise cette facture", "scanner"),
               ("imprime mon cv", "impression"), ("grave un dvd", "graver"), ("formate mon pc", "formate"), ("réinitialise l'ordinateur", "formate"),
               ("efface tout le disque dur", "formate"), ("jarvis, tu peux commander une pizza", "commande")]:
    r, effets = moteur(q)
    verifier(mot in r and not effets, f"« {q} » → refus franc ({mot}), aucune action", (r, effets))

print("2. Ce que Jarvis sait faire garde sa réponse")
for q in ["commande vocale", "achète", "prends une note : acheter du pain", "prends note que j'ai rendez-vous mardi", "quelle est la température dehors",
          "quelle est la température du processeur", "ouvre le portail captif", "ouvre la porte dérobée du jeu", "imprime en 3d", "lance le lave-vaisselle dans le jeu des sims",
          "allume la télé", "éteins la lumière du salon", "ferme la fenêtre", "ouvre le bloc-notes", "envoie un mail à Paul", "appelle Paul",
          "paye ta tournée", "formate ce texte en majuscules", "réserve", "prends ma défense", "démarre le minuteur de la machine à laver dans dix minutes",
          "combien coûte un virement", "c'est quoi un sms", "grave", "scanne", "mesure la distance entre paris et lyon"]:
    verifier(L.famille(q) is None, f"« {q} » : pas une limite", L.famille(q))
for q, attendu in [("monte le son", "Volume"), ("quelle heure est-il", "Il est"), ("ouvre le bloc-notes", "bloc-notes"), ("combien font 6 fois 7", "42")]:
    r, _ = moteur(q)
    verifier(attendu in r, f"moteur : « {q} » → réponse habituelle", r)
r, _ = moteur("quelle est la température dehors")
verifier("capteur" not in r, "moteur : la température dehors reste la météo", r)
r, effets = moteur("prends ma température")
verifier("capteur" in r and "météo" not in r and not effets, "moteur : « prends ma température » n'est plus pris pour la météo", (r, effets))

print("2 bis. Un appareil non relié n'est pas un programme introuvable")
for q in ["lance le lave-linge", "démarre la moto", "mets en route le sèche-linge", "arrête la tondeuse", "allume la hotte"]:
    r, effets = moteur(q)
    verifier("pas relié" in r and "Je ne trouve pas" not in r and not effets, f"moteur : « {q} » → appareil non relié, aucune action", (r, effets))
for q in ["lance l'application voiture", "ouvre le logiciel garage", "lance trucfictif"]:
    r, effets = moteur(q)
    verifier("pas relié" not in r, f"moteur : « {q} » garde la réponse des programmes", (r, effets))

print("3. Tutoiement et vouvoiement, sans mélange")
import jarvis_limites
for vous in (False, True):
    jarvis_limites._vouvoie = lambda v=vous: v
    for q in ["paie mon loyer", "commande des sushis", "envoie un texto à maman", "préchauffe le four", "mesure ma tension", "numérise cette facture",
              "imprime mon cv", "formate mon pc", "prends-moi en photo", "grave un dvd"]:
        r = jarvis_limites.commande(q)
        melange = bool(__import__("re").search(r"\b(?:tu|toi|ton|ta|tes|dis|appuies)\b", r, 2)) if vous else bool(__import__("re").search(r"\b(?:vous|votre|vos|dites|lancez|ouvrez|appuyez)\b", r, 2))
        verifier(r and not melange, f"{'vous' if vous else 'tu'} : « {q} »", r)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
