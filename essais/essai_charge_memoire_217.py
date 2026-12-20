# -*- coding: utf-8 -*-
"""2.17 (objectifs 6 et 7) : le diagnostic de lenteur dit aussi la mémoire occupée, et l'activation du mode léger garde
l'état du PC (processeur, mémoire) juste avant la phrase qui l'a décidée. Diagnostic seul : la décision d'entrer en mode
léger et d'en sortir ne change pas (mêmes seuils, mêmes phrases). Tout est simulé : ni micro, ni moteur, ni charge réelle ;
mode_leger.json est celui du bac à sable."""
import contextlib, io, json, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as J
ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:240]})" if not cond else ""))


def depart(**etat):
    J.MODE_LEGER_ACTIF = False
    J.jarvis_commandes.MODE_LEGER = False
    J._durees_whisper.clear()
    J._etat_pc_avant.update(charge=None, memoire=None)
    with open(J.MODE_LEGER_FICHIER, "w", encoding="utf-8") as f:
        f.write("{}")
    J._ecrire_mode_leger(**etat)


def noter(*durees, **pc):
    sortie = io.StringIO()
    with contextlib.redirect_stdout(sortie):
        for d in durees:
            J._etat_pc_avant.update(charge=pc.get("charge"), memoire=pc.get("memoire"))
            J.noter_duree_whisper(d)
    return sortie.getvalue()


verifier(os.path.abspath(J.MODE_LEGER_FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "mode_leger.json du bac à sable (dossier provisoire)", J.MODE_LEGER_FICHIER)

print("1. La mémoire occupée")
m = J.memoire_occupee()
verifier(m is None or 0 <= m <= 100, "lecture réelle : un pourcentage cohérent, ou rien", m)
verifier(J._dire_etat_pc(85.4, 91.6) == "processeur occupé à 85 %, mémoire occupée à 92 %", "les deux connus", J._dire_etat_pc(85.4, 91.6))
verifier(J._dire_etat_pc(None, 40) == "mémoire occupée à 40 %" and J._dire_etat_pc(12, None) == "processeur occupé à 12 %"
         and J._dire_etat_pc(None, None) == "", "seulement ce qui est connu, aucun nombre inventé")

print("2. La ligne du journal")
avant = "Reconnaissance lente : 15.3 s de calcul pour 4.2 s de son (3.6 fois la durée du son) ; processeur du PC occupé à 85 % juste avant, mode léger."
verifier(J.bilan_lenteur(15.3, 4.2, 85.4, leger=True) == avant, "sans mémoire connue : la ligne d'avant, au caractère près")
l = J.bilan_lenteur(15.3, 4.2, 85.4, True, 93.2)
verifier(l == avant.replace(", mode léger.", " ; mémoire occupée à 93 %, mode léger."), "mémoire connue : ajoutée à la ligne", l)
l = J.bilan_lenteur(8.0, 3.0, None, memoire=50)
verifier("charge inconnue" in l and "mémoire occupée à 50 %" in l, "charge inconnue mais mémoire connue", l)
verifier(J.bilan_lenteur(2.0, 4.0, 99.0, memoire=99) is None and J.bilan_lenteur(J.WHISPER_LENT, 4.0, 50.0, memoire=99) is None,
         "phrase pas lente : aucune ligne, même PC saturé (le seuil ne change pas)")

print("3. L'activation du mode léger garde l'état du PC")
depart(choix="auto", actif=False, mesures=[])
s = noter(12.0, 13.0, charge=88.0, memoire=94.0)
e = J.etat_mode_leger()
verifier(J.MODE_LEGER_ACTIF and e.get("actif") and e.get("contexte") == {"charge": 88, "memoire": 94}, "contexte gardé dans mode_leger.json", e)
verifier("Mode léger activé" in s and "processeur occupé à 88 %, mémoire occupée à 94 %" in s, "contexte dit dans le journal", s)
depart(choix="auto", actif=False, mesures=[])
s = noter(12.0, 13.0)
e = J.etat_mode_leger()
verifier(J.MODE_LEGER_ACTIF and e.get("contexte") == {} and "État du PC" not in s and s.strip().endswith("reconnaissance précise."),
         "état du PC inconnu : rien d'inventé, la phrase d'avant", (e, s))
depart(choix="auto", actif=False, mesures=[])
s = noter(12.0, 13.0, charge="beaucoup", memoire=250)
verifier(J.MODE_LEGER_ACTIF and J.etat_mode_leger().get("contexte") == {}, "valeurs incohérentes : ignorées, le mode léger s'active quand même")

print("4. La décision ne dépend pas de l'état du PC")
for pc in ({}, {"charge": 0.0, "memoire": 5.0}, {"charge": 100.0, "memoire": 100.0}):
    depart(choix="auto", actif=False, mesures=[])
    noter(6.9, 6.9, 6.9, **pc)
    pas_lent = not J.MODE_LEGER_ACTIF
    depart(choix="auto", actif=False, mesures=[])
    noter(12.0, 13.0, **pc)
    lent = J.MODE_LEGER_ACTIF
    noter(2.0, 2.5, 1.8, 3.0, **pc)
    reste = J.MODE_LEGER_ACTIF
    noter(3.49, **pc)
    verifier(pas_lent and lent and reste and not J.MODE_LEGER_ACTIF, f"mêmes entrées, mêmes décisions avec l'état {pc or 'inconnu'}")
depart(choix="jamais")
noter(30.0, 30.0, 30.0, charge=99.0, memoire=99.0)
verifier(not J.MODE_LEGER_ACTIF, "« jamais » choisi : toujours respecté, même PC saturé")
depart(choix="auto", actif=True, raison="memoire")
J.MODE_LEGER_ACTIF = True
noter(1.0, 1.0, 1.0, 1.0, 1.0, charge=1.0, memoire=10.0)
verifier(J.MODE_LEGER_ACTIF, "mode léger décidé pour la mémoire du PC : pas de retour automatique, même PC au repos")

print("5. Rien de personnel dans mode_leger.json")
depart(choix="auto", actif=False, mesures=[])
noter(12.0, 13.0, charge=70.0, memoire=80.0)
contenu = json.load(open(J.MODE_LEGER_FICHIER, encoding="utf-8"))
verifier(set(contenu) <= {"choix", "actif", "mesures", "secondes", "depuis", "contexte", "retour", "revenu_le", "raison"}
         and all(isinstance(v, int) for v in contenu["contexte"].values()), "seulement des durées, des dates et deux pourcentages", contenu)

print("6. Mesure indisponible : la reconnaissance et le mode léger continuent")


class _Piege:
    """Une valeur qui casse toute comparaison : pire cas d'une mesure illisible."""
    def __le__(self, autre):
        raise RuntimeError("mesure illisible")
    __ge__ = __lt__ = __gt__ = __le__


depart(choix="auto", actif=False, mesures=[])
J._durees_whisper.extend([12.0])
J._etat_pc_avant.update(charge=_Piege(), memoire=None)
with contextlib.redirect_stdout(io.StringIO()) as s:
    J.noter_duree_whisper(13.0)
verifier(J.MODE_LEGER_ACTIF and J.etat_mode_leger().get("contexte") == {} and "Mode léger activé" in s.getvalue(),
         "état du PC illisible : le mode léger s'active quand même, sans contexte", s.getvalue())
J._etat_pc_avant["intrus"] = 50
depart(choix="auto", actif=False, mesures=[])
J._etat_pc_avant["intrus"] = 50
with contextlib.redirect_stdout(io.StringIO()):
    J._durees_whisper.extend([12.0])
    J.noter_duree_whisper(13.0)
verifier("intrus" not in J.etat_mode_leger().get("contexte", {}), "seuls le processeur et la mémoire sont gardés")
J._etat_pc_avant.pop("intrus", None)

import numpy as np


class FauxParakeet:
    duree = 0.0
    pret = staticmethod(lambda: True)
    douteux = staticmethod(lambda texte, vosk: False)
    prenoms = staticmethod(lambda texte, connus: texte)
    compter = staticmethod(lambda *a, **k: None)

    @staticmethod
    def transcrire(audio):
        J.time.time = lambda: horloge[0] + FauxParakeet.duree      # le calcul « dure » sans attendre
        return "phrase fictive entendue"


vrai_temps, horloge, notes = J.time.time, [5000.0], []
vrai_noter = J.noter_duree_whisper
J.jarvis_parakeet = FauxParakeet
J.whisper = None
J._enregistrer_diagnostic = lambda octets: None
J.jarvis_locuteur.analyser = lambda *a, **k: None
J.charge_recente = lambda *a, **k: 64.0
son = (np.sin(np.arange(16000 * 4) / 20.0) * 8000).astype(np.int16).tobytes()      # 4 s de son synthétique


def passer(duree):
    del notes[:]
    FauxParakeet.duree = duree
    J.MODE_LEGER_ACTIF = False
    J.time.time = lambda: horloge[0]
    J._releve_charge[:] = [4990.0, (1.0, 2.0)]
    J.noter_duree_whisper = lambda calcul: notes.append((round(calcul, 1), dict(J._etat_pc_avant)))
    with contextlib.redirect_stdout(io.StringIO()) as s:
        try:
            r = J._transcrire(son, "phrase fictive")
        finally:
            J.time.time = vrai_temps
            J.noter_duree_whisper = vrai_noter
    return r, s.getvalue()


J.memoire_occupee = lambda: 87.0
r, sortie = passer(12.0)
verifier(r and notes == [(12.0, {"charge": 64.0, "memoire": 87.0})] and "occupé à 64 % juste avant ; mémoire occupée à 87 %." in sortie,
         "chemin réel : l'état du PC est relevé avant le calcul et dit dans la ligne", (notes, sortie[-200:]))
verifier("phrase fictive" not in "".join(x for x in sortie.splitlines() if x.startswith("Reconnaissance lente")), "la ligne ne contient pas la phrase entendue")
J.memoire_occupee = lambda: (_ for _ in ()).throw(OSError("mesure indisponible"))
r, sortie = passer(12.0)
verifier(r and notes == [(12.0, {"charge": 64.0, "memoire": None})] and "Reconnaissance lente" in sortie and "mémoire" not in sortie,
         "mémoire illisible : la phrase est reconnue, la durée notée, la ligne dite sans mémoire", (r, notes, sortie[-200:]))
J.charge_recente = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("panne fictive"))
r, sortie = passer(12.0)
verifier(r and notes == [(12.0, {"charge": None, "memoire": None})] and "charge inconnue" in sortie,
         "processeur et mémoire illisibles : la phrase est reconnue quand même", (r, notes, sortie[-200:]))
r, sortie = passer(1.0)
verifier(r and "Reconnaissance lente" not in sortie, "phrase rapide : aucune ligne")
verifier(J.WHISPER_LENT == 7.0 and J.WHISPER_TRES_LENT == 10.0 and J.RETOUR_NORMAL_S == 3.5 and J.RETOUR_NORMAL_NB == 5,
         "aucun seuil du mode léger n'a été modifié")

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
