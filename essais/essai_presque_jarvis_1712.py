# -*- coding: utf-8 -*-
"""Rattrapage par le début compris par Vosk (PRESQUE_JARVIS), 17/12/2026 : « j'en vis » et « tu vis » ajoutés.
Contrôle : rien de l'existant n'est retiré, les nouveaux débuts rattrapent bien les cas mesurés, aucune phrase ordinaire
ne les déclenche, aucune phrase sans « Jarvis » des enregistrements locaux (s'ils sont là) ne commence par eux,
et Whisper confirme toujours avant tout réveil (le rattrapage ne réveille jamais seul sauf le détecteur ≥ 0,7)."""
import ast, os, re, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
reussis = rates = 0


def verifier(libelle, condition):
    global reussis, rates
    if condition:
        reussis += 1
        print("  ok  ", libelle)
    else:
        rates += 1
        print("  RATÉ", libelle)


source = open(os.path.join(RACINE, "jarvis_claude.py"), encoding="utf-8").read()
arbre = ast.parse(source)
presque = None
for noeud in arbre.body:
    if isinstance(noeud, ast.Assign) and any(getattr(c, "id", "") == "PRESQUE_JARVIS" for c in noeud.targets):
        presque = ast.literal_eval(noeud.value)
verifier("PRESQUE_JARVIS existe et est un tuple de textes", isinstance(presque, tuple) and all(isinstance(x, str) for x in presque))
presque = presque or ()

ANCIENS = ("j'ai envie", "j'envie", "envie", "je vis", "genre vie", "j'en vie", "gervais", "jervis", "j'arrive", "jarre", "djar",
           "charlie", "j'ai vis", "jadis", "jarvi")
verifier("aucun des débuts d'avant n'a été retiré", all(x in presque for x in ANCIENS))
verifier("les deux nouveaux débuts sont là", "j'en vis" in presque and "tu vis" in presque)
verifier("aucun début en double", len(set(presque)) == len(presque))
verifier("aucun début vide (il attraperait toutes les phrases)", all(x.strip() for x in presque))

# Les cas réellement mesurés (ce que Vosk a compris à la place de « Jarvis »)
for compris in ("j'en vis", "tu vis arrête", "j'ai envie charlie", "j'envie", "j'ai envie"):
    verifier(f"« {compris} » est rattrapé (Whisper vérifiera)", compris.startswith(presque))

# Des phrases ordinaires ne doivent pas lancer de vérification en plus
for ordinaire in ("quelle heure est-il", "tu es là", "il vit à paris", "allume la lumière", "ouvre ma note du jour",
                  "bonjour comment vas tu", "tu peux m'aider", "j'ai besoin d'aide", "vis"):
    nouveau = ordinaire.startswith(("j'en vis", "tu vis")) and not ordinaire.startswith(ANCIENS)
    verifier(f"« {ordinaire} » ne déclenche pas les nouveaux débuts", not nouveau)

# Aucune phrase sans « Jarvis » des enregistrements locaux ne commence par un nouveau début (corpus de mesure)
index = os.path.join(RACINE, "enregistrements", "index.txt")
if os.path.exists(index):
    gens = 0
    parasites = []
    for ligne in open(index, encoding="utf-8"):
        morceaux = [x.strip() for x in ligne.split("|")]
        if len(morceaux) < 2:
            continue
        texte = " | ".join(morceaux[1:]).lower()
        if "jarvis" in texte:
            continue
        gens += 1
        vosk = texte.split("| vosk :")[-1].strip() if "| vosk :" in texte else ""
        if vosk.startswith(("j'en vis", "tu vis")):
            parasites.append(vosk[:50])
    verifier(f"enregistrements locaux : 0 phrase sans « Jarvis » ne commence par un nouveau début (sur {gens})", not parasites)
else:
    print("  (enregistrements absents : contrôle sur le corpus sauté)")

# Le rattrapage ne réveille toujours pas seul : Whisper confirme, ou le détecteur au-dessus du seuil strict
verifier("le début compris par Vosk passe toujours par Whisper avant le réveil",
         bool(re.search(r"presque = phrase\.startswith\(PRESQUE_JARVIS\)", source))
         and bool(re.search(r"if whisper is not None and presque:\s+precise = transcrire\(audio, phrase\)", source)))
verifier("le réveil direct garde son seuil strict (0,7)", bool(re.search(r"SEUIL_REVEIL_DIRECT\s*=\s*0\.7\b", source)))

print(f"\n{reussis} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
