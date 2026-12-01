# -*- coding: utf-8 -*-
"""1.85, chantier 3 (plan, à la lettre) : l'appareil choisi disparaît -> retour au choix automatique et Jarvis le dit ;
il reprend l'appareil à son retour. Listes d'appareils inventées : rien n'est touché sur le PC."""
import os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
D = tempfile.mkdtemp(prefix="son_annonce_")
os.environ["JARVIS_JOURNAL_ESSAI"] = os.path.join(D, "journal.jsonl")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_audio_choix as A
A._fichier = lambda: os.path.join(D, "audio_choix.json")
BONS, RATES = [], []


def verifier(nom, cond, detail=""):
    (BONS if cond else RATES).append(nom)
    print(("  ok   " if cond else "  NON  "), nom, ("| " + str(detail)) if not cond else "")


MICROS = ["Microphone (2- KLIM Voice)", "Microphone (Realtek(R) Audio)"]   # noms coupés à 31 signes par Windows
SORTIES = ["Casque (Bluetooth Jabra Evolve2", "Haut-parleurs (Realtek(R) Audi"]
verifier("rien de choisi : rien à dire", A.annonce_changement(MICROS, SORTIES) is None)
A.regler("micro", "Microphone (2- KLIM Voice)")
A.regler("voix", "Casque (Bluetooth Jabra Evolve2 65 A")   # nom complet ; Windows ne montre que le début
verifier("premier regard : rien à dire", A.annonce_changement(MICROS, SORTIES) is None)
verifier("rien n'a changé : rien à dire", A.annonce_changement(MICROS, SORTIES) is None)
r = A.annonce_changement(MICROS[1:], SORTIES)
verifier("micro débranché : Jarvis le dit", r == "Ton micro « Microphone (2- KLIM Voice) » n'est plus branché : j'utilise "
                                               "celui de Windows en attendant qu'il revienne.", r)
A._source_appareils = lambda: [{"index": 0, "hostapi": 0, "name": "Microphone (Realtek(R) Audio)", "max_input_channels": 1,
                                 "max_output_channels": 0}]
verifier("micro débranché : retour au micro de Windows", A.index_micro() is None)
verifier("Réglages : l'état dit « non branché »", "non branché" in A.texte_etat("micro"), A.texte_etat("micro"))
A._source_appareils = lambda: [{"index": 3, "hostapi": 0, "name": "Microphone (2- KLIM Voice)", "max_input_channels": 1,
                                 "max_output_channels": 0}]
verifier("micro rebranché : Jarvis le reprend", A.index_micro() == 3)
verifier("une seule fois", A.annonce_changement(MICROS[1:], SORTIES) is None)
r = A.annonce_changement(MICROS, SORTIES)
verifier("micro rebranché : Jarvis le reprend et le dit", r == "Ton micro « Microphone (2- KLIM Voice) » est de nouveau branché : je le reprends.", r)
r = A.annonce_changement(MICROS, SORTIES[1:])
verifier("casque débranché (nom coupé par Windows reconnu)", r and r.startswith("Ton haut-parleur « Casque (Bluetooth Jabra"), r)
verifier("sonneries « comme la voix » : pas dit deux fois", r and r.count("n'est plus branché") == 1, r)
A.annonce_changement(MICROS, SORTIES)
A.regler("sons", "Haut-parleurs (Realtek(R) Audio)")
verifier("nouveau choix : rien à dire", A.annonce_changement(MICROS, SORTIES) is None)
r = A.annonce_changement([], [])
verifier("tout débranché : chaque appareil dit une fois", r and r.count("n'est plus branché") == 3 and "sonneries" in r, r)
A.regler("micro", "")
r = A.annonce_changement(MICROS, SORTIES)
verifier("le micro revient sur Windows (choix effacé) : rien sur le micro", r and "micro" not in r, r)
# barre de niveau des sorties (plan : « bouton Tester et barre de niveau pour chacun »)
cretes = iter([0.0, 0.2, 0.47, 0.3] + [0.1] * 200)
A._source_crete = lambda cle: (lambda: next(cretes))
joues = []
phrase, n = A.tester_sortie_niveau("voix", jouer=lambda son, freq, device=None: joues.append(device), duree=0.2)
verifier("sortie : le son est joué", joues and phrase.startswith("Tu as dû"), phrase)
verifier("sortie : niveau mesuré (crête la plus haute)", n == 47, n)
A._source_crete = lambda cle: (lambda: 0.0)
verifier("sortie muette : niveau 0", A.tester_sortie_niveau("sons", jouer=lambda *a, **k: None, duree=0.1)[1] == 0)
def panne(cle):
    raise OSError("pas de compteur")
A._source_crete = panne
verifier("Windows ne dit pas le niveau : None, mais le son est joué",
         A.tester_sortie_niveau("voix", jouer=lambda *a, **k: None, duree=0.1)[1] is None)
A.regler("voix", "Casque X")
A.regler("sons", A.MEME)
verifier("sonneries « comme la voix » : même haut-parleur", A._nom_sortie("sons") == "Casque X")
A.regler("sons", A.WINDOWS)
verifier("sonneries « Windows » : celui de Windows", A._nom_sortie("sons") == "")
print("\n%d réussis, %d ratés." % (len(BONS), len(RATES)))
sys.exit(1 if RATES else 0)
