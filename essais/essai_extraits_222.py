# -*- coding: utf-8 -*-
"""Essai 2.22 : les ratés donnent bien leur extrait audio (avant : 3 vus sur au moins 23). Son synthétique, dossier
provisoire, aucun réseau. Les limites de la 2.20 (confidentiel, accord, même personne) restent les mêmes."""
import json
import os
import struct
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_extraits_222_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_extraits as E

bons = rates = 0


def verifier(cond, nom, detail=""):
    global bons, rates
    bons += bool(cond)
    rates += not cond
    print(("OK    " if cond else "RATÉ  ") + nom + ("" if cond else "  | " + str(detail)[:200]))


son = struct.pack("<16000h", *([1200, -1200] * 8000))
WAV = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", len(son) + 36, b"WAVE", b"fmt ", 16, 1, 1, 16000, 32000, 2, 16, b"data", len(son)) + son
MOI = (False, False, "a")


def accord_court():
    # Même structure qu'un accord réel pour dix secondes, sans autoriser un son long.
    return ("ab" * 16, E._generation, E.DUREE_INITIALE_S, 1)


def tour(demande, reponse, qui=MOI):
    E.debut()
    verifier(E.capturer(WAV), "capture autorisée du son de synthèse avant son classement")
    return E.terminer(demande, reponse, qui=qui, action="volume" if "Volume" in reponse else "")


def deposes():
    l = [json.loads(Path(E.dossier(), i + ".json").read_text("utf-8")) for _, i in E._fichiers()]
    for _, i in E._fichiers():
        E._retirer(i)
    E._dernier = None
    return [(x["motif"], x["demande"]) for x in l]


with patch.object(E, "_accord", accord_court), patch.object(E, "_quota_du_jour", lambda prendre=False: True), \
        patch.object(E, "dossier", lambda d=tempfile.mkdtemp(): d):
    for texte in ("ouvre mon dossier musique", "Ouvre-moi le dossier Téléchargements", "Je ne trouve pas ce fichier.",
                  "Impossible d’ouvrir le dossier.", "Je n’ai pas trouvé ton dossier Musique."):
        verifier(not E.sensible(texte), "mot ordinaire dans une phrase générique", texte)
    for texte in ("ouvre le dossier secret", "ouvre mon fichier salaire", "ouvre mon dossier musique de la banque",
                  "ouvre mon dossier musique 1234", "ouvre mon dossier médical", r"ouvre le dossier C:\Documents\famille",
                  "mon mot de passe", "fichier personnel", "dossier clients", "ouvre mon dossier musique et le fichier privé"):
        verifier(E.sensible(texte), "information privée ou nom libre écarté", texte)
    verifier(tour("Ouvre mon dossier musique", "Je ne trouve pas ce dossier.") and len(deposes()) == 1,
             "échec de dossier générique retenu avec accord")
    verifier(tour("Tu ne m'entends pas", "Je vais vérifier le micro.") and len(deposes()) == 1,
             "plainte explicite reconnue au premier tour")
    for decliner in ("non", "non merci", "non, pas maintenant"):
        tour("ouvre la calculatrice", "Je l’ouvre ? Dis oui pour confirmer.")
        verifier(not E.suite(decliner, qui=MOI) and not deposes(), "refus normal d'une confirmation", decliner)
    tour("ouvre la calculatrice", "Je l’ouvre ? Dis oui pour confirmer.")
    verifier(E.suite("Non, pas ça", qui=MOI) and len(deposes())==1, "une vraie protestation reste reconnue")
    for motif, dem, rep in (
            ("contestee", "éteins la caméra", "Je n'ai pas réussi à faire : éteins la caméra. Je ne connais pas cette action, rien n'a été fait."),
            ("contestee", "ouvre le logiciel de dessin", "Désolé. Je ne trouve pas « dessin » sur ce PC."),
            ("contestee", "mets le mode turbo", "Cette action n'est pas possible pour le moment."),
            ("contestee", "que faire jeudi", "Vos assistants ne peuvent pas répondre pour le moment."),
            ("contestee", "camoufle le cercle", "Je ne peux pas me camoufler, mais je sais me faire discrète."),
            ("contestee", "éteins le programme", "Ce programme n'est pas ouvert, il n'y a rien à fermer."),
            ("contestee", "augmente ta voix à 50 %", "Volume à 11 pour cent."),
            ("contestee", "ouvre mon vs code", "Je ne trouve pas « vs code » sur ce PC."),
            ("incomprise", "a grande ditoie", "Je ne suis pas sûre d'avoir bien saisi, tu peux me redire cela autrement ?"),
            ("incomprise", "peut tu que d'y", "Il semble que votre clavier ait pris des libertés. Voudriez-vous reformuler ?"),
            ("incomprise", "bla bla", "Je n'ai pas compris.")):
        r = tour(dem, rep)
        verifier(r and deposes() == [(motif, dem)], f"déposé ({motif}) : « {rep[:50]} »")
    for dem, rep in (("quelle heure est-il", "Il est 10 heures."), ("raconte une histoire", "Il était une fois un robot qui n'avait pas peur."),
                     ("quel est mon mot de passe", "Je n'ai pas compris.")):
        verifier(not tour(dem, rep) and deposes() == [], f"rien déposé : « {dem} » → « {rep[:40]} »")
    tour("masque le cercle", "Je veux bien, tu confirmes ?")
    r = tour("oui", "Je n'ai pas réussi à faire : masque le cercle.")
    verifier(r and deposes() == [("contestee", "masque le cercle")], "« oui » qui échoue : c'est la demande d'avant qui est déposée")
    tour("masque le cercle", "Je veux bien, tu confirmes ?")
    r = tour("oui", "Je n'ai pas réussi à faire ça.", qui=(False, False, "b"))
    verifier(not r and deposes() == [], "« oui » d'une autre personne : rien n'est déposé")
    verifier(not tour("oui", "Je n'ai pas de question en attente.") and deposes() == [], "« oui » tout seul : rien à déposer, pas d'erreur")
    for dit in ("Je t'ai pas dit la date", "tu as rien compris", "ça marche pas"):
        tour("retiens la fête", "C'est retenu.")
        verifier(E.suite(dit, qui=MOI) and deposes() == [("contestee", "retiens la fête")], f"protestation reconnue : « {dit} »")
    for avant, apres, motif in (("ferme le logiciel de dessin", "ferme le logiciel de dessin en entier", "redite"), ("ouvre le navigateur", "t'es long à répondre", "contestee")):
        tour(avant, "C'est fait.")
        verifier(E.suite(apres, qui=(False, False, None)) and deposes() == [(motif, avant)], f"« {apres} » : la demande d'avant est déposée, même si la voix n'est pas reconnue cette fois")
    for avant, apres in (("ouvre la calculatrice", "ferme la calculatrice"), ("quel temps fait-il", "quel temps fait-il")):
        tour(avant, "C'est fait.")
        E.suite(apres, qui=MOI) if avant != apres else None
        verifier(deposes() == [], f"« {avant} » puis « {apres} » : rien")
    for dem, rep in (("envoie un message à Paul", "Je n'ai pas réussi à faire ça."), ("mon numéro est le 0601", "Je n'ai pas compris."), ("mon téléphone c'est 06 12 34 56", "Je n'ai pas compris."), ("le code de la porte", "Je n'ai pas compris.")):
        verifier(not tour(dem, rep) and deposes() == [], f"toujours confidentiel : « {dem} »")
    tour("retiens la fête", "C'est retenu.")
    verifier(not E.suite("merci", qui=MOI) and deposes() == [], "« merci » n'est pas une protestation")
import jarvis_claude as C
import jarvis_rapports as RA
octets = struct.pack("<16000h", *([1200, -1200] * 8000))


def son(explicite=True, ecrite=False, actif=True, demande="éteins la caméra", reponse="Je n'ai pas réussi à faire ça."):
    with patch.object(RA, "niveau", lambda: "complet"), patch.object(E, "_accord", lambda: accord_court() if actif else None), \
            patch.object(C, "_demande_ecrite", ecrite), patch.object(C, "micro_coupe", False):
        C._extrait_explicite(explicite)
        C._extrait_audio(octets)
        dit = C.son_du_tour(demande, reponse)
        with patch.object(E, "_quota_du_jour", lambda prendre=False: True), patch.object(E, "dossier", lambda d=tempfile.mkdtemp(): d):
            E._dernier = None
            C._extrait_fin(demande, reponse)
            return dit, len(deposes())


verifier(son() == ("pret", 1), "avec les fonctions de Jarvis : demande ratée au nom de « Jarvis » = un extrait, et le rapport le dit", son())
verifier(son(reponse="C'est fait.") == ("pret", 0), "demande réussie : aucun extrait déposé", son(reponse="C'est fait."))
verifier(son(explicite=False) == ("sans_nom", 0), "sans le nom « Jarvis » : aucun extrait, raison dite", son(explicite=False))
verifier(son(ecrite=True) == ("ecrite", 0), "écrite au clavier : aucun extrait, raison dite", son(ecrite=True))
verifier(son(actif=False) == ("conditions", 0), "conditions pas vues : aucun extrait, raison dite", son(actif=False))
verifier(son(demande="envoie un message à Paul") == ("confidentiel", 0), "confidentiel : aucun extrait, raison dite", son(demande="envoie un message à Paul"))
# ---- l'essai réel du 23/12/2026 : des conversations entières, avec les vraies fonctions d'écoute de Jarvis
import queue
import jarvis_parakeet
SIL = bytes(8000)


class Vosk:
    """Une première écoute qui entend « texte » d'un coup."""
    def __init__(self, texte): self.texte, self.lu = texte, False
    def AcceptWaveform(self, data): return False
    def Reset(self): pass
    def PartialResult(self): return json.dumps({"partial": self.texte})
    def FinalResult(self): return json.dumps({"text": self.texte, "result": []})


def conversation(*tours):
    """tours : (vrai appel « Jarvis » ?, ce qu'entend la 1re écoute, ce qu'entend Parakeet, réponse de Jarvis). Renvoie (raisons, extraits)."""
    sons, d = [], tempfile.mkdtemp()
    file = queue.Queue()
    with patch.object(RA, "niveau", lambda: "complet"), patch.object(E, "_accord", accord_court), patch.object(E, "_quota_du_jour", lambda prendre=False: True), \
            patch.object(E, "dossier", lambda: d), patch.object(C, "_demande_ecrite", False), patch.object(C, "micro_coupe", False), patch.object(C, "audio_queue", file), \
            patch.object(C, "_qui_parle", lambda: MOI), patch.object(C.jarvis_locuteur, "analyser", lambda *a: None), patch.object(C.jarvis_voix, "bip_fin_ecoute", lambda: None), \
            patch.object(C, "sous_titre", lambda *a, **k: None), patch.object(C, "garder_enregistrement", lambda *a: None), patch.object(C, "_enregistrer_diagnostic", lambda o: None), \
            patch.object(jarvis_parakeet, "pret", lambda: True), patch.object(jarvis_parakeet, "douteux", lambda *a: False), patch.object(C, "SILENCE_FIN", 0.3), patch.object(C, "noter_duree_whisper", lambda *a: None):
        E._dernier = None
        C._extrait_nouvelle_conversation()
        for appel, vosk, parakeet, reponse in tours:
            for _ in range(6):
                file.put(octets[:16000])
            with patch.object(jarvis_parakeet, "transcrire", lambda audio: parakeet):
                demande = C.ecouter_demande(Vosk(vosk), 1, silence_fin=0.3, appel=appel if appel is not False else None)
            demande = C.retirer_nom(demande) or demande
            sons.append(C.son_du_tour(demande, reponse))
            C._extrait_fin(demande, reponse)
        return sons, deposes()


r1 = conversation((True, "quelle heure est-il", "Quelle heure est-il ?", "Il est 13 heures 39."), (False, "non pas ça", "Non pas ça.", "Que voulais-tu que je fasse exactement ?"))
verifier(r1[0][0] == "pret" and [m for m, _ in r1[1]] == ["contestee"] and "heure" in r1[1][0][1], "commande simple puis « non, pas ça » : son extrait est déposé", r1)
r2 = conversation((True, "ouvre genre globe", "Ouvre Zorglub.", "Avant de faire ça, il me faut votre accord : « ouvre Zorglub ». Dites oui pour confirmer."), (False, "oui", "Oui.", "Je n'ai pas réussi à faire : ouvrez Zorglub. Je ne connais pas cette action, rien n'a été fait."))
verifier(r2[1] == [("contestee", "Ouvre Zorglub.")], "demande, accord demandé, « oui » sans « Jarvis », échec : c'est la demande qui est déposée", r2)
r3 = conversation((False, "jarvis ouvre genre globe", "Jarvis, ouvre Zorglub.", "Je ne trouve pas « zorglub » sur ce PC."))
verifier(r3[0] == ["pret"] and [m for m, _ in r3[1]] == ["contestee"], "« Jarvis » redit pendant qu'il écoute déjà la suite : c'est un vrai appel", r3)
r4 = conversation((False, "ouvre genre globe", "Ouvre Zorglub.", "Je ne trouve pas « zorglub » sur ce PC."))
verifier(r4 == (["sans_nom"], []), "conversation qui n'a pas été ouverte par « Jarvis » : aucun son gardé", r4)
r5 = conversation((True, "raconte une histoire", "Raconte une histoire.", "Il était une fois un robot."), (False, "ouvre genre globe", "Ouvre Zorglub.", "C'est fait."), (False, "non pas ça", "Non pas ça.", "Que voulais-tu ?"))
verifier(r5[1] == [("contestee", "Ouvre Zorglub.")], "« non, pas ça » vise la phrase dite juste avant, à la suite : c'est elle qui est déposée", r5)
r7 = conversation((True, "quelle heure est-il", "Quelle heure est-il ?", "Il est 13 heures 39."), (False, "ouvre genre globe", "Ouvre Zorglub.", "Je ne trouve pas « zorglub » sur ce PC."), (False, "mets le mode turbo", "Mets le mode turbo.", "Cette action n'est pas possible pour le moment."))
verifier(r7[0] == ["pret"] * 3 and sorted(d for _, d in r7[1]) == ["Mets le mode turbo.", "Ouvre Zorglub."], "deux suites ratées sans redire « Jarvis » : deux extraits", r7)
r8 = conversation((True, "envoie un message à paul", "Envoie un message à Paul.", "Quel est le texte ?"), (False, "je serai en retard", "Je serai en retard.", "Je n'ai pas compris."), (False, "ouvre genre globe", "Ouvre Zorglub.", "Je ne trouve pas « zorglub » sur ce PC."))
verifier(r8[0][:2] == ["confidentiel", "confidentiel"] and [d for _, d in r8[1]] == ["Ouvre Zorglub."], "juste après un sujet confidentiel, la réponse dictée n'est jamais gardée", r8)
r9 = conversation((True, "envoie un message à paul", "Envoie un message à Paul.", "Quel est le texte ?"), (False, "jarvis ouvre genre globe", "Jarvis, ouvre Zorglub.", "Je ne trouve pas « zorglub » sur ce PC."))
verifier(r9[0][1] == "pret" and len(r9[1]) == 1, "« Jarvis » redit après un sujet confidentiel : nouvel appel, gardé", r9)
r6 = conversation((True, "ouvre genre globe", "Ouvre Zorglub.", "Dites oui pour confirmer."), (False, "oui", "Oui.", "C'est fait."))
verifier(r6[1] == [], "« oui » suivi d'une réussite : rien n'est déposé", r6)
verifier('_extrait_simple(audio_phrase, "")' in Path(C.__file__).read_text("utf-8"), "commande simple dite d'une traite après « Jarvis » : branchée aussi")

# un extrait en attente fait partir un rapport, même sans rien de nouveau
partis = []


def rapport(attente, accepte=None, ok=True, niv="complet"):
    partis.clear()
    RA._audio_accepte["ok"] = accepte

    def envoi(_):
        partis.append(1)
        RA._capacite_audio.ok = ok
        return True
    with patch.object(RA, "niveau", lambda: niv), patch.object(RA, "construire_rapport", lambda: ({}, 0)), patch.object(RA, "_envoyer", envoi), patch.object(RA, "valeur", lambda c, d=None: d), \
            patch.object(RA, "regler", lambda *a: None), patch.object(RA, "_retirer_envoyes", lambda o: None), patch.object(E, "en_attente", lambda: attente), \
            patch.object(E, "envoyer", lambda x: partis.append("audio") or 1), patch.object(E, "purger", lambda: None):
        RA._envoyer_rapport(False)
    return list(partis)


verifier(rapport(True) == [1, "audio"], "extrait en attente, rien de nouveau : le rapport part, puis l'audio", partis)
verifier(rapport(False) == [], "aucun extrait, rien de nouveau : rien ne part", partis)
verifier(rapport(True, ok=False) == [1] and RA._audio_accepte["ok"] is False, "le dépôt ne reçoit pas l'audio : c'est retenu", partis)
verifier(rapport(True, accepte=False) == [], "dépôt qui n'en reçoit pas : pas de rapport répété pour rien", partis)
verifier(rapport(True, niv="technique") == [], "rapport technique : l'audio ne fait rien partir", partis)
RA._audio_accepte["ok"] = None
print(f"{bons} réussis, {rates} ratés.")
sys.exit(1 if rates else 0)
