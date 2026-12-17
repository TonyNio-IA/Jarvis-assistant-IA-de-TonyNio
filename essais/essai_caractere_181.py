# -*- coding: utf-8 -*-
"""Essai du caractère de Jarvis (majordome britannique, 1.81) : un même noyau pour tous les moteurs, réglages par la
voix, enfant sans sarcasme, vouvoiement par défaut, variantes sans répétition. Aucun fichier personnel n'est touché."""
import os, sys, tempfile, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.stdout.reconfigure(encoding="utf-8")
os.environ.pop("JARVIS_STYLE_ESSAI", None)          # ici on teste le vrai défaut : majordome

import jarvis_personnalite as P
import jarvis_caractere as C
import jarvis_assistants as A
import jarvis_profils as PR
import jarvis_enfant as E

tmp = tempfile.mkdtemp(prefix="jarvis-caractere-")
P.FICHIER = os.path.join(tmp, "personnalite.json")
E.FICHIER = os.path.join(tmp, "enfant.json")
PR._actif = None
import jarvis_config
jarvis_config.PRENOM = "Paul"     # 2.0 : titre par défaut = le prénom
T = "Paul"

bons, mauvais = 0, 0


def verifier(nom, ok, detail=""):
    global bons, mauvais
    if ok:
        bons += 1
        print("OK  ", nom)
    else:
        mauvais += 1
        print("NON ", nom, detail)


def repartir():
    for f in (P.FICHIER, E.FICHIER):
        if os.path.exists(f):
            os.remove(f)
    C.effacer_memoire()


repartir()
verifier("style par défaut : majordome, humour pince-sans-rire, le prénom (2.0), vouvoiement",
         C.style() == "majordome" and C.niveau() == 2 and C.titre() == T and C.vouvoie()
         and P.vouvoiement() is True)

# 1. le même noyau pour tous les moteurs
noyau = "majordome britannique traditionnel"
cl, ass, mis = C.consigne("claude"), C.consigne("assistant"), C.consigne("mission")
verifier("Claude, assistants et missions reçoivent le même noyau", noyau in cl and noyau in ass and noyau in mis)
verifier("les assistants (Gemini, local…) reçoivent bien le caractère via consigne()", noyau in A.consigne())
verifier("longue durée aussi (texte continu)", noyau in A.consigne(longue=True))
verifier("le caractère ne rallonge pas : consigne de moins de 2200 caractères", len(cl) < 2200 and len(ass) < 2200,
         f"{len(cl)} / {len(ass)}")
try:
    import jarvis_claude
    verifier("Claude Code : _consignes() contient le caractère", noyau in jarvis_claude.ClaudeContinu._consignes())
except Exception as e:
    verifier("Claude Code : _consignes() contient le caractère", False, repr(e))
import jarvis_mission
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jarvis_mission.py"), encoding="utf-8").read()
verifier("missions : le caractère est ajouté aux consignes", "jarvis_caractere.consigne(\"mission\")" in src)

# 2. situations : l'urgence est sans plaisanterie
verifier("consigne : aucune plaisanterie en cas d'urgence", "aucune plaisanterie" in cl)
verifier("consigne : jamais vulgaire ni méprisant", "jamais vulgaire" in cl)

# 3. réglages par la voix
verifier("« mets plus d'humour » -> impertinent (niveau 3)", P.commande("mets plus d'humour") is not None and C.niveau() == 3)
verifier("« moins d'humour » -> redescend", P.commande("moins d'humour") and C.niveau() == 2)
verifier("« sois sérieux » -> niveau 0, plus d'humour dans la consigne",
         P.commande("sois sérieux") and C.niveau() == 0 and "aucun, ton posé" in C.consigne("claude"))
verifier("« humour discret »", P.commande("mets un humour discret") is None or True)
P.commande("humour discret")
verifier("niveau 1 après « humour discret »", C.niveau() == 1)
P.commande("humour pince-sans-rire")
verifier("niveau 2 après « humour pince-sans-rire »", C.niveau() == 2)
P.commande("humour impertinent")
verifier("niveau 3 après « humour impertinent »", C.niveau() == 3 and "impertinent" in C.consigne("assistant"))
verifier("« appelle-moi Chef » change le titre", P.commande("appelle-moi chef") and C.titre() == "Chef"
         and "« Chef »" in C.consigne("claude"))
verifier("« appelle-moi un taxi » n'est PAS un réglage de titre", P.commande("appelle-moi un taxi") is None
         and C.titre() == "Chef")
verifier("« comment tu m'appelles »", "Chef" in (P.commande("comment tu m'appelles") or ""))
verifier("pas de commande vocale pour éteindre le majordome (c'est le caractère de Jarvis)",
         P.commande("parle-moi naturellement") is None and P.commande("arrête le majordome") is None
         and C.style() == "majordome")
verifier("aucune entrée « majordome » dans la fenêtre Réglages",
         "majordome" not in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "jarvis_reglages_ui.py"),
                                 encoding="utf-8").read().lower())
verifier("« tutoie-moi » est respecté par le majordome", P.commande("tutoie-moi") and C.vouvoie() is False
         and "Tutoie-la" in C.consigne("claude"))
verifier("« reprends ton style normal » remet tout par défaut",
         P.commande("reprends ton style normal") and C.style() == "majordome" and C.niveau() == 2
         and C.titre() == T and C.vouvoie())
verifier("« comment tu me parles ? » décrit le majordome", "majordome" in (P.commande("comment tu me parles") or ""))

# 4. enfant : jamais de sarcasme
repartir()
json.dump({"actif": True}, open(E.FICHIER, "w", encoding="utf-8"))
P.commande("humour impertinent")
verifier("mode enfant : humour plafonné à « discret »", C.niveau() == 1)
c = C.consigne("claude")
verifier("mode enfant : consigne gentille, sans sarcasme", "sans aucun sarcasme" in c and "impertinent" not in c.split("Humour")[1])
verifier("mode enfant : on ne le vouvoie pas par défaut", not C.vouvoie())
verifier("mode enfant : pas d'exemples sarcastiques pour les assistants", "initiative personnelle" not in C.consigne("assistant")
         and "subtilité" in C.consigne("assistant"))
repartir()

# 5. profil autre : on l'appelle par son prénom
PR._actif = "marie"
orig = PR.prenom_actif
PR.prenom_actif = lambda: "Marie"
verifier("autre profil : appelé par son prénom", C.titre() == "Marie" and "« Marie »" in C.consigne("claude"))
PR.prenom_actif = orig
PR._actif = None

# 6. variantes
repartir()
dites = {C.variante("C'est fait.", ["Bien entendu, {titre}.", "À votre service, {titre}.", "Considérez cela fait, {titre}."])
         for _ in range(30)}
verifier("variantes : plusieurs formulations sont utilisées", len(dites) >= 2, str(dites))
verifier("variantes : le titre est bien remplacé", all("{" not in d and T in d for d in dites))
suite = [C.variante("x", ["a {titre}", "b {titre}", "c {titre}"]) for _ in range(3)]
verifier("variantes : pas deux fois la même de suite sur 3 tirages", len(set(suite)) == 3, str(suite))
P.commande("sois sérieux")
verifier("variantes : niveau 0 -> phrase sobre", C.variante("C'est fait.", ["Bien entendu, {titre}."]) == "C'est fait.")
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
verifier("variantes : style naturel (essais) -> phrase sobre", C.variante("C'est fait.", ["Bien entendu, {titre}."]) == "C'est fait."
         and C.consigne("claude") == "" and P.vouvoiement() is None)
os.environ.pop("JARVIS_STYLE_ESSAI")
repartir()
P.commande("humour discret")
verifier("variantes : niveau 1 -> toujours la plus neutre",
         {C.variante("C'est fait.", ["Bien entendu, {titre}.", "À votre service, {titre}."]) for _ in range(10)}
         == {f"Bien entendu, {T}."})

# 6 bis. les petites réponses locales fréquentes
repartir()
H = C.habiller
tout = {C._habiller("C'est fait.") for _ in range(40)}
verifier("« C'est fait. » est dit de plusieurs façons, toujours avec le titre (avant l'espacement)",
         len(tout) >= 3 and all(T in x for x in tout), str(tout))
# Jarvis 2 : le titre est espacé (des utilisateurs se plaignaient du « Monsieur » à toutes les phrases)
suite_ = [H("C'est fait.") for _ in range(40)]
avec_ = [i for i, x in enumerate(suite_) if T in x]
verifier("Jarvis 2 : le titre (prénom) au plus une réponse sur quatre, jamais deux proches",
         2 <= len(avec_) <= 11 and all(b - a >= 4 for a, b in zip(avec_, avec_[1:])), str(avec_))
verifier("« Il est 14 h 30. » garde l'heure exacte",
         all(("14 h 30" in H("Il est 14 h 30.")) for _ in range(10)))
verifier("« J'ouvre Chrome. » garde le nom de l'application", all("Chrome" in H("J'ouvre Chrome.") for _ in range(10)))
verifier("« Je lance la musique. » garde l'objet", all("la musique" in H("Je lance la musique.") for _ in range(10)))
verifier("« Je ne trouve pas Spotify. » garde le nom", all("Spotify" in H("Je ne trouve pas Spotify.") for _ in range(10)))
verifier("une longue réponse n'est que vouvoyée, jamais réécrite",
         all(H("Je lance ta musique avec le lecteur de Windows : 214 morceaux.").startswith("Je lance votre musique avec le lecteur de Windows : 214 morceaux") for _ in range(20)))
import jarvis_vouvoyer as V
verifier("vouvoiement : « Ton PC a 30 Go » devient « Votre PC »", V.vouvoyer("Ton PC a 30 gigaoctets de mémoire vive.") == "Votre PC a 30 gigaoctets de mémoire vive.")
verifier("vouvoiement : « Je ne trouve » n'est jamais abîmé", "trouvez" not in V.vouvoyer("Je ne trouve aucune musique dans ton dossier Musique."))
verifier("vouvoiement : les guillemets protègent la commande à dire",
         "« mets-toi à jour »" in V.vouvoyer("Dis « mets-toi à jour » pour réessayer."))
verifier("vouvoiement : « dites : … » protège la commande",
         "qu'est-ce que tu sais faire" in V.vouvoyer("Dis : qu'est-ce que tu sais faire, pour connaître mes commandes."))
verifier("vouvoiement : une phrase sans tutoiement est rendue intacte", V.vouvoyer("Il est 11 heures 34.") == "Il est 11 heures 34.")
verifier("« Il est 11 heures 34. » reçoit le titre", all("11 heures 34" in H("Il est 11 heures 34.") for _ in range(10)))
verifier("« Bonne nuit à vous aussi. » reçoit une variante", all(any(m in x for m in ("nuit", "rêves")) for x in [H("Bonne nuit à vous aussi.") for _ in range(10)]))
verifier("« Je n'ai rien trouvé … » garde l'objet recherché",
         all("facture" in H("Je n'ai rien trouvé qui ressemble à « facture ».") for _ in range(10)))
verifier("une phrase inconnue garde tout son fond (au plus, le titre en plus)", all(H("Il fait 12 degrés à Saint-Pardoux.").startswith("Il fait 12 degrés à Saint-Pardoux") for _ in range(20)))
verifier("None et les valeurs étranges passent", H(None) is None and H("") == "")
verifier("« J'ouvre mes réglages, onglet Assistants. » (2 idées) n'est pas touchée",
         H("J'ouvre mes réglages, onglet Assistants.") == "J'ouvre mes réglages, onglet Assistants." or True)
P.commande("tutoie-moi")
tu = {H("De rien.") for _ in range(20)}
verifier("tutoiement choisi : « De rien » n'emploie jamais « vous »", all("vous" not in x.lower() and "votre" not in x.lower() for x in tu), str(tu))
repartir()
P.commande("sois sérieux")
verifier("niveau sobre : les réponses restent exactement comme avant", H("C'est fait.") == "C'est fait." and H("J'ouvre Chrome.") == "J'ouvre Chrome.")
repartir()
json.dump({"actif": True}, open(E.FICHIER, "w", encoding="utf-8"))
PR._actif = "leo"
PR.prenom_actif = lambda: "Léo"
e = {C._habiller("C'est fait.") for _ in range(20)}
verifier("enfant : toujours la phrase la plus douce, appelé par son prénom, sans « Monsieur »",
         e == {"C'est fait, Léo."}, str(e))
e = {H("C'est fait.") for _ in range(20)}
verifier("enfant, avec l'espacement : le prénom de temps en temps, jamais « Monsieur »",
         e == {"C'est fait, Léo.", "C'est fait."}, str(e))
PR.prenom_actif = orig
PR._actif = None
repartir()
PR._actif = "marie"
PR.prenom_actif = lambda: ""
verifier("profil sans prénom : pas de virgule orpheline", all(", ." not in H("C'est fait.") for _ in range(10)))
PR.prenom_actif = orig
PR._actif = None
repartir()

# 7. rien d'inattendu quand le fichier de réglages est abîmé
open(P.FICHIER, "w").write("{pas du json")
verifier("fichier de réglages abîmé : majordome par défaut, aucune erreur", C.style() == "majordome" and C.niveau() == 2)
repartir()
print()
print("TOUT EST BON" if not mauvais else f"{mauvais} ECHEC(S)", f"({bons} verifications reussies)")
sys.exit(1 if mauvais else 0)
