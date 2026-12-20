# -*- coding: utf-8 -*-
"""2.17 (objectifs 6 et 7) : avant la reconnaissance précise, Jarvis connaît la durée du son à traiter et la charge du PC.
Quand une phrase est lente (seuil existant, inchangé), le journal dit pourquoi : beaucoup de son, PC déjà chargé, ou PC
lent même au repos. Mesure seule : aucun réglage n'est modifié, aucune phrase entendue n'est écrite.
Tout est simulé : ni micro, ni moteur réel, ni horloge réelle, ni charge réelle."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    # Le spectre prélève la vraie charge toutes les 100 ms. Il ne doit pas
    # écraser le relevé simulé entre la transcription et sa vérification.
    import threading
    from unittest.mock import patch
    depart = threading.Thread.start
    def lancer_sauf_spectre(fil):
        cible = getattr(fil, "_target", None)
        if (getattr(cible, "__module__", ""), getattr(cible, "__name__", "")) != ("jarvis_claude", "_calculer_spectre"):
            return depart(fil)
    with patch.object(threading.Thread, "start", lancer_sauf_spectre):
        import jarvis_claude as J
    import numpy as np
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

print("1. Charge du processeur sur les dernières secondes")
J._releve_charge[:] = [0.0, None]
verifier(J.charge_recente(100.0, (50.0, 400.0)) is None, "aucun relevé : charge inconnue, pas de nombre inventé")
J.relever_charge(100.0, (50.0, 400.0))
verifier(J.charge_recente(100.2, (50.1, 400.8)) is None, "relevé pris à l'instant : charge inconnue")
verifier(round(J.charge_recente(103.0, (59.0, 412.0))) == 75, "9 s occupées sur 12 s de cœurs : 75 %", J.charge_recente(103.0, (59.0, 412.0)))
J.relever_charge(104.0, (99.0, 999.0))
verifier(J._releve_charge == [100.0, (50.0, 400.0)], "le relevé de référence n'est pas renouvelé avant 5 s", J._releve_charge)
J.relever_charge(105.5, (60.0, 422.0))
verifier(J._releve_charge == [105.5, (60.0, 422.0)], "après 5 s : relevé renouvelé", J._releve_charge)
verifier(J.charge_recente(108.0, (60.0, 432.0)) == 0.0 and J.charge_recente(108.0, (80.0, 432.0)) == 100.0, "bornes 0 et 100")
verifier(J.charge_recente(108.0, (60.0, 422.0)) is None, "temps total inchangé : charge inconnue, pas de division par zéro")
r = J._temps_processeur()
verifier(r is None or (len(r) == 2 and 0 <= r[0] <= r[1]), "lecture réelle des temps du processeur : deux nombres cohérents (ou rien)", r)

print("2. La ligne du journal")
verifier(J.bilan_lenteur(J.WHISPER_LENT, 4.0, 50.0) is None and J.bilan_lenteur(2.0, 4.0, 99.0) is None, "phrase pas lente : aucune ligne")
l = J.bilan_lenteur(15.3, 4.2, 85.4, leger=True)
verifier(l == "Reconnaissance lente : 15.3 s de calcul pour 4.2 s de son (3.6 fois la durée du son) ; processeur du PC occupé à "
              "85 % juste avant, mode léger.", "PC déjà chargé, en mode léger", l)
l = J.bilan_lenteur(9.0, 22.0, 12.0)
verifier("22.0 s de son (0.4 fois" in l and "occupé à 12 %" in l and "mode léger" not in l, "beaucoup de son : le calcul va plus vite que le son", l)
l = J.bilan_lenteur(8.0, 3.0, None)
verifier("charge inconnue" in l, "charge inconnue : dite telle quelle", l)
verifier(J.bilan_lenteur(8.0, 0.0, 10.0) is None, "pas de son : aucune ligne, pas de division par zéro")

print("3. Dans le chemin de la reconnaissance précise")
class FauxParakeet:
    duree = 0.0
    @staticmethod
    def pret():
        return True
    @staticmethod
    def transcrire(audio):
        J.time.time = lambda: horloge[0] + FauxParakeet.duree      # le calcul « dure » sans attendre
        return "phrase fictive entendue"
    @staticmethod
    def douteux(texte, vosk):
        return False
    @staticmethod
    def prenoms(texte, connus):
        return texte
    @staticmethod
    def compter(*a, **k):
        return None
vrai_temps = J.time.time
horloge = [5000.0]
J.jarvis_parakeet = FauxParakeet
J.whisper = None
J._enregistrer_diagnostic = lambda octets: None
J.jarvis_locuteur.analyser = lambda *a, **k: None
notes = []
J.noter_duree_whisper = lambda calcul: notes.append(round(calcul, 1))
J.charge_recente = lambda *a, **k: 91.0
son = (np.sin(np.arange(16000 * 4) / 20.0) * 8000).astype(np.int16).tobytes()      # 4 s de son synthétique
def passer(duree, leger):
    del notes[:]
    FauxParakeet.duree = duree
    J.MODE_LEGER_ACTIF = leger
    J.time.time = lambda: horloge[0]
    J._releve_charge[:] = [4990.0, (1.0, 2.0)]
    with contextlib.redirect_stdout(io.StringIO()) as s:
        try:
            r = J._transcrire(son, "phrase fictive")
        finally:
            J.time.time = vrai_temps
    return r, s.getvalue()
r, sortie = passer(12.0, True)
ligne = [x for x in sortie.splitlines() if x.startswith("Reconnaissance lente")]
verifier(notes == [12.0], "la durée est toujours notée pour le mode léger, comme avant", notes)
verifier(len(ligne) == 1 and "12.0 s de calcul pour 4.0 s de son (3.0 fois" in ligne[0] and "91 %" in ligne[0] and ligne[0].endswith("mode léger."),
         "phrase lente : une ligne avec le son, le rapport et la charge d'avant", ligne or sortie[-300:])
verifier(ligne and "phrase fictive" not in ligne[0], "la ligne ne contient pas la phrase entendue")
verifier(J._releve_charge[1] is None, "après le calcul, le relevé repart de zéro (la charge de Jarvis lui-même n'est pas comptée ensuite)")
r, sortie = passer(1.2, False)
verifier("Reconnaissance lente" not in sortie and notes == [1.2], "phrase rapide : aucune ligne", sortie[-200:])
J.charge_recente = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("panne fictive"))
r, sortie = passer(9.0, False)
verifier("charge inconnue" in sortie and notes == [9.0] and r, "mesure de charge en panne : la reconnaissance continue, charge dite inconnue", sortie[-200:])
verifier(J.WHISPER_LENT == 7.0 and J.WHISPER_TRES_LENT == 10.0 and J.RETOUR_NORMAL_S == 3.5 and J.RETOUR_NORMAL_NB == 5,
         "aucun seuil du mode léger n'a été modifié")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
