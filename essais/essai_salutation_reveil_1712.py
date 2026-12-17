# -*- coding: utf-8 -*-
"""Réveil par « Bonjour Jarvis », « Merci Jarvis »... (2.15, 17/12/2026).
Contrôle de la vraie fonction chercher_reveil avec un faux Whisper et un faux détecteur : les formulations naturelles
réveillent, « J'ai installé Jarvis hier » et les phrases où l'on parle de Jarvis ne réveillent pas, le réveil par
« Jarvis » en début de phrase est inchangé, et une phrase de salutation sans Jarvis (même confirmée par Whisper) ne réveille pas."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ.get("TEMP", "."), "journal_essai_salut.txt"))
reussis = rates = 0


def verifier(libelle, condition):
    global reussis, rates
    if condition:
        reussis += 1
        print("  ok  ", libelle)
    else:
        rates += 1
        print("  RATÉ", libelle)


import jarvis_claude as jc

jc.whisper = object()                         # « Whisper est prêt »
jc.jarvis_motappel.note_debut = lambda audio: 0.0   # le détecteur n'entend rien (cas des « Bonjour Jarvis » mesurés : 0,001)
verifier("SALUTATIONS_REVEIL existe", hasattr(jc, "SALUTATIONS_REVEIL"))


def reveil(vosk, whisper_dit):
    jc.transcrire = lambda audio, phrase: whisper_dit
    return jc.chercher_reveil({"text": vosk, "result": [{"word": m, "start": i * 0.3, "end": i * 0.3 + 0.2}
                                                       for i, m in enumerate(vosk.split())]}, b"")


# 1. Vosk comprend déjà « Bonjour Jarvis » : réveil direct, la demande est ce qui suit
for sal in ("bonjour", "bonsoir", "salut", "coucou", "dis", "hé", "hey", "merci"):
    verifier(f"« {sal} jarvis » réveille (Vosk)", reveil(f"{sal} jarvis", "") == "")
verifier("« bonjour jarvis comment vas-tu » donne la demande", reveil("bonjour jarvis comment vas-tu", "") == "comment vas-tu")

# 2. Vosk se trompe sur Jarvis, Whisper confirme
verifier("« bonjour je révise » + Whisper « Bonjour Jarvis »", reveil("bonjour je révise comment vas-tu", "Bonjour Jarvis, comment vas-tu ?") is not None)
verifier("« bonjour avez » + Whisper « Bonjour Jarvis »", reveil("bonjour avez", "Bonjour Jarvis") is not None)
verifier("« merci » + Whisper « Merci Jarvis »", reveil("merci john lewis", "Merci Jarvis.") is not None)

# 3. Aucune fausse alerte
verifier("« bonjour tout le monde » ne réveille pas", reveil("bonjour tout le monde", "Bonjour tout le monde.") is None)
verifier("« merci beaucoup » ne réveille pas", reveil("merci beaucoup", "Merci beaucoup.") is None)
verifier("« j'ai installé jarvis hier » ne réveille pas", reveil("j'ai installé jarvis hier", "J'ai installé Jarvis hier.") is None)
verifier("« tu as vu jarvis hier » ne réveille pas", reveil("tu as vu jarvis hier", "Tu as vu Jarvis hier ?") is None)
verifier("« merci pour jarvis » ne réveille pas", reveil("merci pour jarvis", "Merci pour Jarvis.") is None)
verifier("« bonjour à tous jarvis est installé » ne réveille pas", reveil("bonjour à tous jarvis est installé", "Bonjour à tous, Jarvis est installé.") is None)
verifier("« salut les amis jarvis marche bien » ne réveille pas", reveil("salut les amis jarvis marche bien", "Salut les amis, Jarvis marche bien.") is None)
verifier("« dis moi si jarvis marche » ne réveille pas", reveil("dis moi si jarvis marche", "Dis-moi si Jarvis marche.") is None)

# 4. Existant inchangé
verifier("« jarvis quelle heure est-il » réveille toujours", reveil("jarvis quelle heure est-il", "") == "quelle heure est-il")
verifier("« j'ai envie » + Whisper « Jarvis » réveille toujours", reveil("j'ai envie", "Jarvis") is not None)
verifier("une phrase ordinaire ne réveille pas", reveil("quelle heure est-il", "Quelle heure est-il ?") is None)

print(f"\n{reussis} réussis, {rates} ratés")
print("TOUT EST BON" if rates == 0 else "ÉCHEC")
sys.exit(1 if rates else 0)
