# -*- coding: utf-8 -*-
"""15/12/2026 - corrections tirées des conversations du Google Drive du 14 et du 15/12.
Adresse de site ouverte, gestionnaire de périphériques, « on lance la musique », « retiens » + un seul mot, autre nom en
plusieurs mots, « appelle-toi » mal entendu, « brnche gemini », « associé à Apple TV », actualités lancées sans demande,
« connette », « contente manager ». Rien n'est ouvert : les ouvertures sont remplacées par des témoins."""
import os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_web
import jarvis_demandes1412 as D
import jarvis_commandes as C
import jarvis_commandes_base as CB
import jarvis_actions_ia as IA

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


ouverts, relances = [], []
jarvis_web.ouvrir_devant = lambda u: ouverts.append(u)


def relancer(phrase):
    relances.append(phrase)
    return "Fait : " + phrase


def dire(phrase):
    del ouverts[:], relances[:]
    return D.commande(CB._propre(phrase), relancer, phrase) or ""


# --- adresses de sites
for p, url in (("ouvre https://chatgpt.com", "https://chatgpt.com"), ("ouvre chatgpt.com", "https://chatgpt.com"),
               ("va sur www.impots.gouv.fr", "https://www.impots.gouv.fr"), ("Ouvre https://chatgpt.com/ .", "https://chatgpt.com/"),
               ("ouvre le site openai.com", "https://openai.com"), ("affiche-moi https://exemple.fr/page?a=1", "https://exemple.fr/page?a=1")):
    r = dire(p)
    verifier(ouverts == [url] and r.startswith("J'ouvre "), f"adresse : « {p} » -> {ouverts} {r}")
for p in ("ouvre youtube", "ouvre le fichier rapport.pdf", "ouvre javascript:alert(1)", "ouvre file:///c:/windows", "ouvre chrome",
          "ouvre mon document.docx", "lance le jeu"):
    dire(p)
    verifier(not ouverts, f"pas une adresse : « {p} »")
verifier(IA.classer("ouvre https://chatgpt.com")[0] != "sure", "une adresse écrite par l'IA demande toujours l'accord")

# --- gestionnaire de périphériques
trouve = [(m, c, n) for m, c, n in CB.APPLICATIONS if re.fullmatch(m, "gestionnaire de périphériques")]
verifier(trouve and trouve[0][1] == "devmgmt.msc", "gestionnaire de périphériques -> devmgmt.msc")
trouve = [(m, c, n) for m, c, n in CB.APPLICATIONS if re.fullmatch(m, "gestionnaire des tâches")]
verifier(trouve and trouve[0][1] == "taskmgr", "gestionnaire des tâches inchangé")
verifier(IA.classer("ouvre le gestionnaire de périphériques")[0] == "sure", "IA : gestionnaire de périphériques sans accord")

# --- normalisation
N = lambda p: D.normaliser(p.lower())
verifier(N("on lance la musique") == "lance la musique", "on lance la musique -> " + N("on lance la musique"))
verifier(N("jarvis on met la musique") == "jarvis met la musique", "jarvis on met la musique")
verifier(N("on a lancé la musique") == "on a lancé la musique", "« on a lancé » intact")
verifier(N("on dit que la lune") == "on dit que la lune", "« on dit » intact")
for p in ("apple toi moseur", "appeltois, mouser", "appel toi eva", "appelle toi eva"):
    verifier(N(p).startswith("appelle-toi"), f"« {p} » -> {N(p)}")
verifier(N("rappelle-toi de mon rendez-vous") == "rappelle-toi de mon rendez-vous", "« rappelle-toi » intact")
verifier(N("appelle-moi paul") == "appelle-moi paul", "« appelle-moi » intact")
verifier(N("associé à appel tv") == "associe-toi à l'apple tv", "associé à appel tv -> " + N("associé à appel tv"))
verifier(N("associé à apple tv") == "associe-toi à l'apple tv", "associé à apple tv")
verifier(N("j'ai un appel téléphonique") == "j'ai un appel téléphonique", "« appel téléphonique » intact")
verifier(N("connette-toi") == "connecte-toi" and N("connetter claude") == "connecter claude", "connette -> connecte")
verifier(N("lance contente manager") == "lance content manager" and N("ouvre contente, ma nature") != "", "contente manager")
verifier(N("je suis contente") == "je suis contente", "« je suis contente » intact")

# --- « retiens » + un seul mot
for p in ("retiens truckbook", "Retiens opentrack.", "retiens wesplay"):
    r = dire(p)
    verifier("Un seul mot" in r and "lance" in r, f"« {p} » -> réponse honnête")
for p in ("retiens virtual dj", "retiens que le portail est bleu", "retiens ça", "retiens bien"):
    verifier("Un seul mot" not in dire(p), f"« {p} » laissé à la mémoire")

# --- autre nom en plusieurs mots
for p in ("appelle-toi mot heureux", "Appelle-toi, Tony Stark", "apple toi le grand chef"):
    verifier("un seul mot" in dire(p), f"« {p} » -> un seul mot")
for p in ("appelle-toi Eva", "apple toi moseur", "appelle-moi Paul"):
    verifier("un seul mot" not in dire(p), f"« {p} » laissé au nom d'appel")

# --- Gemini mal écrit
verifier(CB._propre("brache gemini") == "branche gemini", "« brache gemini » déjà corrigé avant")
for p in ("brnche gemini", "branch gemini"):
    dire(p)
    verifier(relances == ["branche gemini"], f"« {p} » -> branche gemini")

# --- actualités proposées par l'IA sans demande
lancees = []
r = IA.executer("Je veille sur ce poste.\nFAIRE: dis-moi les infos", lambda c: lancees.append(c) or "Voici les titres.",
                demande="tu koi ici")
verifier(not lancees and "titres" not in r[1], "« tu koi ici » : pas d'actualités")
r = IA.executer("Bien sûr.\nFAIRE: dis-moi les infos", lambda c: lancees.append(c) or "Voici les titres.",
                demande="Dis-moi un peu toutes les actualités du jour.")
verifier(lancees == ["dis-moi les infos"], "actualités demandées : lancées sans accord")
del lancees[:]
r = IA.executer("Voici.\nFAIRE: dis-moi les infos", lambda c: lancees.append(c) or "Voici les titres.")
verifier(lancees == ["dis-moi les infos"], "sans phrase connue : comme avant")
del lancees[:]
r = IA.executer("Je m'en occupe.\nFAIRE: mets un minuteur de 5 minutes\nFAIRE: dis-moi les infos",
                lambda c: lancees.append(c) or "ok", demande="mets un minuteur de cinq minutes")
verifier(lancees == ["mets un minuteur de 5 minutes"], "une autre action n'est pas retirée avec les actualités")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
