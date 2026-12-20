# -*- coding: utf-8 -*-
"""Essai (07/12/2026) : la retranscription Parakeet et ses corrections de texte (jarvis_parakeet, jarvis_nombres_ecrits),
et son branchement dans jarvis_claude (Whisper en secours). Sans micro ni modèle : seules les règles sont essayées,
plus une vraie retranscription si le modèle est déjà sur ce PC."""
import os, re, sys
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _RACINE)
import jarvis_parakeet as P
import jarvis_nombres_ecrits as N

reussis, rates = 0, []


def verifier(nom, condition, detail=""):
    global reussis
    if condition:
        reussis += 1
        print("  ok  ", nom)
    else:
        rates.append(nom)
        print("  RATE", nom, f" [{detail}]" if detail else "")


print("== Nombres en lettres -> chiffres")
for brut, attendu in (("Quel âge a une personne née le trois mars mille neuf cent quatre-vingt-dix ?",
                       "Quel âge a une personne née le 3 mars 1990 ?"),
                      ("le tiers de trente", "le tiers de 30"), ("né le quatre décembre deux mille dix-huit", "né le 4 décembre 2018"),
                      ("mets une vidéo", "mets une vidéo"), ("un PC neuf", "un PC neuf"), ("soixante et onze", "71"),
                      ("quatre-vingt-dix-sept", "97"), ("dans vingt-cinq minutes", "dans 25 minutes"),
                      ("la version un point quatre-vingt-trois", "la version 1.83"), ("deux mille vingt-huit", "2028"),
                      ("cent dollars", "100 dollars"), ("Mais France deux sur la télé", "Mais France 2 sur la télé"),
                      ("et alors", "et alors")):
    verifier(f"« {brut} »", N.convertir(brut) == attendu, N.convertir(brut))

print("== Le nom « Jarvis » mal entendu")
for brut in ("Já vis.", "J'en vis.", "Jean Vice.", "Jan Vice.", "Janvis?", "J'ai un vis.", "J'invise.", "Já vís.", "J'ai un bis."):
    verifier(f"« {brut} » seul -> Jarvis", P.corriger(brut) == "Jarvis", P.corriger(brut))
verifier("« Jan Vie, tu m'entends bien ? »", P.corriger("Jan Vie, tu m'entends bien ?").startswith("Jarvis, tu m'entends"))
verifier("« La mise à jour de Janvis »", "de Jarvis" in P.corriger("La mise à jour de Janvis n'a pas été installée."))
verifier("« j'en vis » dans une vraie phrase n'est pas touché", P.corriger("Moi j'en vis depuis dix ans") ==
         "Moi j'en vis depuis 10 ans", P.corriger("Moi j'en vis depuis dix ans"))

print("== Confusions de sons")
for brut, attendu in (("Ajoute mais notes que le garage est lundi", "Ajoute mes notes"), ("Éteigne le micro.", "éteins le micro"),
                      ("Lismo ma note du jour.", "lis-moi ma note"), ("L'ins YouTube sur l'Apple TV", "Lance YouTube"),
                      ("Mais le réacteur en visity", "Vice City"), ("Retiennent que Léo a piscine", "Retiens que"),
                      ("Brunch Gemini", "Branche Gemini")):
    verifier(f"« {brut} »", attendu.lower() in P.corriger(brut).lower(), P.corriger(brut))
verifier("« mais » ordinaire gardé", P.corriger("Mais oui, c'est ça") == "Mais oui, c'est ça")

print("== Quand Whisper doit réécouter")
for texte, attendu in (("", True), ("See you.", True), ("Charlie.", True), ("Fil.", True), ("Oui.", False), ("Merci.", False),
                       ("Jarvis", False), ("Quel âge as-tu ?", False), ("You mean that's the same.", True),
                       ("Ouvre my zone.", False), ("Stop", False), ("Brunch Gemini", True)):
    verifier(f"« {texte} » -> {'réécoute' if attendu else 'gardé'}", P.douteux(texte) == attendu, P.douteux(texte))

print("== Prénoms de la maison")
verifier("« pôle » -> Paul", P.prenoms("Quel est le programme de pôle ?", ["Paul", "Léo"]) == "Quel est le programme de Paul ?",
         P.prenoms("Quel est le programme de pôle ?", ["Paul", "Léo"]))
verifier("sans prénom connu, rien ne change", P.prenoms("le pôle nord", []) == "le pôle nord")
verifier("un prénom déjà juste reste", P.prenoms("C'est Léo", ["Léo"]) == "C'est Léo")

print("== Silences retirés")
import numpy as np
son = np.concatenate((np.zeros(32000, np.float32), 0.3 * np.sin(np.arange(16000) / 5).astype(np.float32),
                      np.zeros(48000, np.float32)))
coupe = P.sans_silence(son)
verifier("le son est raccourci", len(coupe) < len(son), len(coupe))
verifier("la parole est gardée entière", np.abs(coupe).max() > 0.29 and np.count_nonzero(np.abs(coupe) > 0.2) >=
         np.count_nonzero(np.abs(son) > 0.2), np.count_nonzero(np.abs(coupe) > 0.2))
verifier("un son trop court est rendu tel quel", len(P.sans_silence(np.zeros(100, np.float32))) == 100)

print("== Branchement dans jarvis_claude (Whisper reste en secours)")
code = open(os.path.join(_RACINE, "jarvis_claude.py"), encoding="utf-8").read()
verifier("Parakeet est essayé avant Whisper", code.index("jarvis_parakeet.transcrire(audio)") < code.index("whisper.transcribe(audio"))
verifier("Whisper réécoute quand Parakeet n'est pas sûr", "jarvis_parakeet.douteux(texte, texte_vosk)" in code)
verifier("Whisper prend le relais si Parakeet échoue", re.search(r"except Exception as erreur_parakeet:.*?texte = None", code, re.S))
verifier("pas de « réparation » par Vosk sur un texte de Parakeet", "if mots_vosk and not par_parakeet:" in code)
verifier("Vosk n'est plus donné aux commandes avec Parakeet", "derniers_textes = [texte_whisper]" in code)
verifier("la détection de conversation à côté garde les deux écoutes", "_suite_incoherente(deux_ecoutes)" in code)
# Exécuter le vrai chargeur avec des doublures sans matériel. Son ancienne
# écriture en une seule expression ne prouvait ni son appel ni la fin signalée.
import ast
from types import SimpleNamespace
arbre = ast.parse(code)
chargeur = next(n for n in arbre.body if isinstance(n, ast.FunctionDef) and n.name == "_charger_modeles")
ordre = []
env = dict(charger_whisper=lambda: ordre.append("Whisper"),
           jarvis_parakeet=SimpleNamespace(charger=lambda: ordre.append("Parakeet")),
           _modeles_charges=SimpleNamespace(set=lambda: ordre.append("fin")))
exec(compile(ast.Module(body=[chargeur], type_ignores=[]), "jarvis_claude.py", "exec"), env)
env["_charger_modeles"]()
verifier("Parakeet se charge après Whisper", ordre == ["Whisper", "Parakeet", "fin"], str(ordre))
verifier("le démarrage lance le chargeur", "threading.Thread(target=_charger_modeles, daemon=True).start()" in code)
ordre.clear()
def panne():
    ordre.append("panne")
    raise OSError("simulée")
env["jarvis_parakeet"].charger = panne
try:
    env["_charger_modeles"]()
except OSError:
    pass
verifier("fin signalée aussi après panne", ordre == ["Whisper", "panne", "fin"], str(ordre))
verifier("désactivable dans config.json", 'jarvis_config._lu.get("parakeet", True)' in open(os.path.join(_RACINE, "jarvis_parakeet.py"),
                                                                                       encoding="utf-8").read())
gi = open(os.path.join(_RACINE, ".gitignore"), encoding="utf-8").read().splitlines()
verifier("le modèle (640 Mo) n'est jamais publié", "parakeet/" in gi)
req = open(os.path.join(_RACINE, "requirements.txt"), encoding="utf-8").read()
verifier("onnxruntime et onnx-asr dans requirements.txt", "onnxruntime==" in req and "onnx-asr==" in req)

if P.present():
    print("== Vraie retranscription (le modèle est sur ce PC)")
    P.charger()
    verifier("Parakeet se charge", P.pret(), P.etat)
    if P.pret():
        verifier("un silence donne un texte vide (Whisper réécoutera)", P.douteux(P.transcrire(np.zeros(16000, np.float32))))
else:
    print("(modèle Parakeet absent de ce PC : vraie retranscription non essayée)")

print()
print(f"{reussis} réussis, {len(rates)} ratés.")
sys.exit(1 if rates else 0)
