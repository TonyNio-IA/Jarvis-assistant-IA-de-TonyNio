# -*- coding: utf-8 -*-
"""Essai (04/12/2026 au soir) : les demandes des rapports du Drive traitées sans IA, la box de tous les opérateurs,
le test de débit, « recherche Google » comme accord, et l'écho de la réponse de Jarvis. Données provisoires, aucun
appel au réseau (les mesures sont simulées)."""
import os
import sys
import tempfile
import time

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_rapports0412_"))
os.environ["JARVIS_SANS_VOIX"] = "1"
sys.path.insert(0, RACINE)
os.chdir(RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import jarvis_actions_ia as A
import jarvis_box as B
import jarvis_config as _config
with open(_config.chemin("box.json"), "w", encoding="utf-8") as _f:   # 05/12 : départ sans box connue (la copie
    _f.write("{}")                                                    # provisoire reprenait sinon celle du PC)
import jarvis_conversation as CV
import jarvis_demandes0412 as D

rates = []


def verifie(nom, condition, detail=""):
    print(("OK   " if condition else "NON  ") + nom + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        rates.append(nom)


# ---------------------------------------------------------------- 1. phrases reformulées sans IA
D._noms_actuels = lambda: {"prenom", "[prenom]", "paul", "monsieur"}
ATTENDU = {
    "Arrête le minuteur.": "annule le minuteur", "stoppe le minuteur": "annule le minuteur",
    "coupe les minuteurs": "annule les minuteurs", "arrêtez le minuteur": "annule le minuteur",
    "Jarvis, tu peux arrêter le minuteur": None,                      # « arrêter » à l'infinitif après « tu peux » : voir plus bas
    "éteins le minuteur du four": "annule le minuteur du four", "stop le minuteur": "annule le minuteur",
    "affiche les alarmes": "quelles sont mes alarmes", "montre mes réveils": "quelles sont mes alarmes",
    "montre-moi mes rappels": "quels sont mes rappels", "liste les minuteurs": "quels sont mes minuteurs",
    "connexion avec gimini": "connecte gemini", "connexion avec Gemini": "connecte gemini", "branche jimini": "connecte gemini",
    "connecter gemini": "connecte gemini", "est-ce que la connexion avec gemini est faite": "est-ce que gemini est connecté",
    "connecte mon ai local": "installe une ia locale", "connect mon ai local": "installe une ia locale",
    "installe mon IA en local": "installe une ia locale", "branche une ia locale": "installe une ia locale",
    "remplace mon prénom par commandant": "appelle-moi commandant",
    "est-ce que tu pourrais changer le Paul pour commandant": "appelle-moi commandant",
    "change monsieur en capitaine": "appelle-moi capitaine",
    "c'est quoi la nouvelle mise a jour": "quoi de neuf", "c'est quoi la dernière version": "quoi de neuf",
    "explique-moi la nouvelle mise à jour": "quoi de neuf",
}
for phrase, attendu in ATTENDU.items():
    if attendu is None:
        continue
    verifie(f"reformulée : {phrase}", D.reecrire(phrase) == attendu, str(D.reecrire(phrase)))
INTACTES = ["arrête la musique", "arrête l'alarme", "arrête le minuteur et fais-moi un résumé", "arrête le minuteur de 10 minutes",
            "annule le minuteur", "affiche les rappels sur la tablette", "change le fond pour bleu", "remplace le lait par du soja",
            "connecte Claude", "c'est quoi la nouvelle mise à jour de Windows", "mets un minuteur de 5 minutes",
            "quelle heure est-il", "stoppe tout", "connecte-toi au wifi", "coupe le son", "montre-moi la météo"]
for phrase in INTACTES:
    verifie(f"laissée telle quelle : {phrase}", D.reecrire(phrase) is None, str(D.reecrire(phrase)))
relancees = []
verifie("la phrase reformulée est redonnée à Jarvis",
        D.commande("stoppe le minuteur", relancer=lambda p: relancees.append(p) or "Fait.") == "Fait." and relancees == ["annule le minuteur"])
verifie("sans reformulation : rien", D.commande("quelle heure est-il", relancer=lambda p: "x") is None)
for phrase in ("active le mode jeu", "mode gaming", "Madgaming", "mets-toi en mode gamer"):
    r = D.commande(phrase, relancer=lambda p: None) or ""          # 2.04 : le vrai mode jeu (jarvis_mode_jeu)
    verifie(f"mode jeu, il s'active : {phrase}", r.startswith("Mode jeu activé"), r[:60])
    D.commande("fin du mode jeu", relancer=lambda p: None)
verifie("le mode jeu de Windows n'est pas celui de Jarvis", D.commande("c'est quoi le mode jeu de windows") is None)

# ---------------------------------------------------------------- 2. quel opérateur
for texte, cle in {"AS3215 Orange S.A.": "orange", "AS12322 Free SAS": "free", "AS15557 Societe Francaise Du Radiotelephone - SFR SA": "sfr",
                   "AS5410 Bouygues Telecom SA": "bouygues", "AS16276 OVH SAS": "", "": "", "AS21502 SFR Numericable": "sfr"}.items():
    verifie(f"opérateur reconnu : {texte or '(vide)'}", B.reconnaitre(texte) == cle, B.reconnaitre(texte))
verifie("pas de réseau pendant les essais", B._reseau_permis() is False and B.operateur() == "")
B._force_reseau = True
B._demander_au_reseau = lambda: "AS3215 Orange S.A."
verifie("opérateur trouvé par le réseau", B.operateur(attendre=True) == "orange" and B._lire().get("source") == "reseau")
B._demander_au_reseau = lambda: (_ for _ in ()).throw(OSError("pas d'Internet"))
verifie("la valeur trouvée est gardée une semaine (pas de nouvel appel)", B.operateur(attendre=True) == "orange")
B.retenir("bouygues")
B._demander_au_reseau = lambda: "AS12322 Free SAS"
verifie("ce que la personne a dit n'est jamais remplacé", B.operateur(attendre=True) == "bouygues" and B.chercher() == "free"
        and B.operateur() == "bouygues")
os.remove(B.FICHIER)
B._demander_au_reseau = lambda: (_ for _ in ()).throw(OSError("pas d'Internet"))
verifie("réseau en panne : opérateur inconnu, sans erreur", B.operateur(attendre=True) == "" and B.nom() == "ta box")
B._force_reseau = False

# ---------------------------------------------------------------- 3. test de débit (mesure simulée)
verifie("débit : phrase rapide", "environ 310 mégabits" in B.phrase_debit(312.4, 14.2) and "14 millisecondes" in B.phrase_debit(312.4, 14.2))
verifie("débit : phrase lente", "3,4 mégabits" in B.phrase_debit(3.42, None) and "c'est lent" in B.phrase_debit(3.42, None))
verifie("débit : pas d'Internet", "joindre Internet" in B.phrase_debit(None, None))
verifie("débit : Internet répond mais pas de mesure", "pas réussi à mesurer" in B.phrase_debit(None, 20))
verifie("mesure : calcul", abs(B.mesurer(lambda a, d: (25_000_000, 2.0), lambda: 12)[0] - 100.0) < 0.01)
verifie("mesure : première source en panne, la seconde sert",
        B.mesurer(lambda a, d: (_ for _ in ()).throw(OSError()) if "cloudflare" in a else (5_000_000, 4.0), lambda: 30)[0] == 10.0)
verifie("mesure : tout en panne", B.mesurer(lambda a, d: (0, 1.0), lambda: None) == (None, None))
mesure = lambda: (95.0, 18.0)
for phrase in ("fais un test de débit", "teste le débit", "Non, fais un test de débit.", "test le débit de la boxe", "Test le DB de la box.",
               "speedtest", "mesure la vitesse de ma connexion", "lance un test de débit", "quel est mon débit", "teste la vitesse d'internet"):
    r = B.commande(phrase, mesure=mesure)
    attendu = phrase != "Test le DB de la box."          # « DB » : Whisper s'est trompé, c'est Vosk (« débit ») qui passe
    verifie(f"test de débit : {phrase}", (bool(r) and "95 mégabits" in r) == attendu, str(r)[:70])
annonces = []
r = B.commande("teste le débit", annoncer=annonces.append, mesure=mesure)
for _ in range(50):
    if annonces:
        break
    time.sleep(0.05)
verifie("test de débit : réponse tout de suite, résultat annoncé ensuite",
        "quelques secondes" in r and annonces and "95 mégabits" in annonces[0])
for phrase in ("mets le son moins fort", "quelle heure est-il", "ouvre le débit de boisson", "le match de boxe", "ouvre dropbox",
               "mets la chaîne 2 sur la box", "allume la xbox"):
    verifie(f"pas concerné : {phrase}", B.commande(phrase, mesure=mesure) is None, str(B.commande(phrase, mesure=mesure))[:60])

# ---------------------------------------------------------------- 4. la box selon l'opérateur
PHRASES_BOX = ["connecte-toi à la box", "Peut-tu te connecter à la live box ?", "récupère le mot de passe de la livebox",
               "redémarre la box", "combien d'appareils sont connectés à la box", "état de la box", "rentre dans la box"]
for cle, nom in (("orange", "la Livebox"), ("sfr", "la box SFR"), ("bouygues", "la Bbox")):
    B.retenir(cle)
    for phrase in PHRASES_BOX:
        r = B.commande(phrase, relancer=lambda p: "RELANCE " + p, mesure=mesure) or ""
        verifie(f"{nom} : {phrase}", nom in r and "pas encore la piloter" in r and "teste le débit" in r and "RELANCE" not in r, r[:70])
    verifie(f"{nom} : jamais « connecte-toi à la Freebox »",
            "pas une Freebox" in (B.commande("connecte-toi à la freebox", relancer=lambda p: "RELANCE") or ""))
    verifie(f"{nom} : le débit se teste quand même", "95 mégabits" in (B.commande("teste le débit de la box", mesure=mesure) or ""))
    verifie(f"{nom} : l'IA est prévenue", nom in B.consigne() and "pas une Freebox" in B.consigne() and nom in A.consigne())
B.retenir("free")
verifie("Freebox : « la box » devient « la freebox »",
        B.commande("connecte-toi à la box", relancer=lambda p: "RELANCE " + p) == "RELANCE connecte-toi a la freebox")
verifie("Freebox : « connecte-toi à la freebox » reste à jarvis_freebox", B.commande("connecte-toi à la freebox", relancer=lambda p: "x") is None)
verifie("Freebox : « quel est mon débit » reste à jarvis_freebox", B.commande("quel est mon débit", mesure=mesure) is None)
verifie("Freebox : « teste le débit » mesure depuis le PC", "95 mégabits" in (B.commande("teste le débit", mesure=mesure) or ""))
verifie("Freebox : rien de changé pour l'IA (sauf le débit)", "Freebox" not in B.consigne() and "teste le débit" in B.consigne())
os.remove(B.FICHIER)
verifie("opérateur inconnu : comme avant", B.commande("connecte-toi à la box", relancer=lambda p: "x") is None)
for phrase, cle in {"j'ai une livebox": "orange", "je suis chez Bouygues": "bouygues", "ma box c'est une bbox": "bouygues",
                    "on a une box SFR": "sfr", "j'ai une freebox": "free", "je suis chez Orange": "orange"}.items():
    r = B.commande(phrase) or ""
    verifie(f"« {phrase} » est retenu", B._lire().get("operateur") == cle and B._lire().get("source") == "dit" and "C'est noté" in r, r[:50])
verifie("une question n'est pas une déclaration", B.commande("est-ce que j'ai une livebox ?") is None or "C'est noté" not in B.commande("est-ce que j'ai une livebox ?"))
B.retenir("orange")
verifie("« quelle box j'ai »", "la Livebox" in (B.commande("quelle box j'ai") or ""))
verifie("« teste le débit » est une action sans risque pour l'IA", A.classer("teste le débit")[0] == "sure")

# ---------------------------------------------------------------- 5. l'écho de la réponse de Jarvis
REPONSE = ("Ah, vous cherchez à conjuguer le subjonctif dans vos défauts ? Une approche... originale. Pour le subjonctif présent "
           "de avoir, c'est que j'aie, que tu aies, qu'il ait.")
verifie("écho : la réponse revient telle quelle", CV.est_copie_de_reponse(REPONSE[:110], REPONSE))
verifie("écho : avec un mot mal retranscrit",
        CV.est_copie_de_reponse("Ah vous cherchez à conjuguer le subjonctif dans vos défaux une approche originale", REPONSE))
verifie("écho : un morceau du milieu", CV.est_copie_de_reponse("pour le subjonctif présent de avoir c'est que j'aie que tu aies", REPONSE))
for demande in ("oui", "non merci", "quelle heure est-il", "et le subjonctif du verbe être alors", "répète plus lentement s'il te plaît",
                "oui je veux bien que tu me conjugues le verbe avoir au subjonctif présent"):
    verifie(f"pas un écho : {demande}", not CV.est_copie_de_reponse(demande, REPONSE))
verifie("écho : pas de réponse précédente", not CV.est_copie_de_reponse("une phrase de plus de six mots pour voir", ""))

# ---------------------------------------------------------------- 6. dans le code de Jarvis
lire = lambda n: open(os.path.join(RACINE, n), encoding="utf-8").read()
commandes, claude, local = lire("jarvis_commandes.py"), lire("jarvis_claude.py"), lire("jarvis_local.py")
verifie("cascade : les deux modules sont appelés", '__import__("jarvis_demandes0412").commande(' in commandes
        and '__import__("jarvis_box").commande(' in commandes)
verifie("cascade : avant la Freebox", commandes.index('__import__("jarvis_box")') < commandes.index("lambda: jarvis_freebox.commande(t)"))
verifie("écho : vérifié avant de traiter une demande", "jarvis_conversation.est_copie_de_reponse(demande, derniere_reponse)" in claude)
verifie("Google : les deux propositions sont marquées", local.count("lancer.recherche_google = True") == 2)
import re
import jarvis_commandes
for phrase in ("recherche google", "cherche-la", "cherche sur google", "recherche", "google", "lance la recherche", "oui cherche"):
    verifie(f"accord pour Google : {phrase}", bool(jarvis_commandes._OUI_GOOGLE.match(phrase)))
for phrase in ("cherche une recette de crêpes", "ouvre youtube", "non", "cherche sur google des recettes", "quelle heure est-il"):
    verifie(f"pas un accord pour Google : {phrase}", not jarvis_commandes._OUI_GOOGLE.match(phrase))
import jarvis_sante_pc
for phrase in ("libere la memoire", "libere ma ram", "liberer de la ram", "libere un peu de memoire vive"):
    verifie(f"mémoire : {phrase}", bool(jarvis_sante_pc._ACCELERER.search(phrase)))

print()
print(f"{'TOUT EST BON' if not rates else 'ÉCHEC'} : {len(rates)} vérification(s) ratée(s)")
for nom in rates:
    print("  -", nom)
sys.exit(1 if rates else 0)
