# -*- coding: utf-8 -*-
"""2.17 (objectif 7, défaut du parc) : à quel moment le micro perd-il du son ?
1. Les pertes sont rangées par moment (démarrage, reconnaissance précise, veille ou écoute), hors du rappel du micro.
2. Une ligne de détail, au plus une par minute, seulement si le détail a changé ; l'ancienne ligne « Audio : input
   overflow » n'est pas modifiée (le Centre la reconnaît).
3. Pendant transcrire() le moment est « reconnaissance », puis il revient, même si la reconnaissance échoue.
4. En mode léger, une phrase dont la reconnaissance précise dépasse encore le seuil existant est signalée au journal.
Tout est simulé : ni micro, ni moteur de reconnaissance, ni horloge réelle."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as J
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
def zero():
    for cle in J.pertes_par_phase:
        J.pertes_par_phase[cle] = 0
    J._pertes_rangees[:] = [0, 0.0, None]
    J._phase_audio[0] = "demarrage"
def ranger(t, total):
    with contextlib.redirect_stderr(io.StringIO()) as s:
        ligne = J._ranger_pertes(maintenant=t, total=total)
    return ligne, s.getvalue()

print("1. Rangement par moment")
zero()
ligne, ecrit = ranger(1000.0, 0)
verifier(ligne is None and not ecrit, "aucune perte : aucune ligne")
ligne, ecrit = ranger(1000.1, 5)
verifier(J.pertes_par_phase == {"demarrage": 5, "reconnaissance": 0, "veille": 0}, "5 pertes au démarrage", J.pertes_par_phase)
verifier(ligne and "démarrage x5" in ligne and ligne.startswith("Audio (détail)") and ecrit.strip() == ligne, "première ligne de détail écrite", ligne)
verifier("input overflow" not in ligne, "la ligne de détail ne se confond pas avec « Audio : input overflow »")
J._phase_audio[0] = "reconnaissance"
ligne, ecrit = ranger(1010.0, 17)
verifier(J.pertes_par_phase["reconnaissance"] == 12 and ligne is None, "12 pertes pendant la reconnaissance, pas de 2e ligne avant une minute", (J.pertes_par_phase, ligne))
J._phase_audio[0] = "veille"
ligne, ecrit = ranger(1030.0, 19)
verifier(J.pertes_par_phase == {"demarrage": 5, "reconnaissance": 12, "veille": 2}, "2 pertes en veille", J.pertes_par_phase)
ligne, ecrit = ranger(1061.0, 19)
verifier(ligne and "démarrage x5" in ligne and "reconnaissance précise x12" in ligne and "veille ou écoute x2" in ligne, "après une minute : le détail complet", ligne)
ligne, ecrit = ranger(1200.0, 19)
verifier(ligne is None, "rien de nouveau : pas de ligne répétée")
J._phase_audio[0] = "moment inconnu"
ranger(1300.0, 20)
verifier(J.pertes_par_phase["veille"] == 3 and sum(J.pertes_par_phase.values()) == 20, "moment inconnu : compté en veille, le total reste exact", J.pertes_par_phase)

print("2. Le moment suit la reconnaissance")
zero()
J._phase_audio[0] = "veille"
vus = []
def faux(octets, texte_vosk, bip_au_debut=False, mots_vosk=None):
    vus.append(J._phase_audio[0])
    J.sons_perdus_total += 7                    # le micro perd du son pendant le calcul
    return "texte fictif"
vrai_total, vrai = J.sons_perdus_total, J._transcrire
J.sons_perdus_total = 3                          # 3 pertes arrivées en veille, pas encore rangées
J._transcrire = faux
with contextlib.redirect_stderr(io.StringIO()):
    r = J.transcrire(b"\0\0" * 1600, "phrase fictive")
verifier(r == "texte fictif" and vus == ["reconnaissance"] and J._phase_audio[0] == "veille", "pendant transcrire : « reconnaissance », puis retour à « veille »", (vus, J._phase_audio[0]))
verifier(J.pertes_par_phase == {"demarrage": 0, "reconnaissance": 7, "veille": 3}, "les pertes d'avant restent en veille, celles du calcul vont à la reconnaissance", J.pertes_par_phase)
def casse(*a, **k):
    raise RuntimeError("panne fictive")
J._transcrire = casse
try:
    with contextlib.redirect_stderr(io.StringIO()):
        J.transcrire(b"\0\0" * 1600, "phrase fictive")
    leve = False
except RuntimeError:
    leve = True
verifier(leve and J._phase_audio[0] == "veille", "reconnaissance qui échoue : l'erreur remonte, le moment revient à « veille »", J._phase_audio[0])
J._transcrire, J.sons_perdus_total = vrai, vrai_total
J._phase_audio[0] = "demarrage"
J._charger_whisper = lambda: None
J.charger_whisper()
verifier(J._phase_audio[0] == "veille", "fin du chargement : le démarrage est terminé")
J._phase_audio[0] = "reconnaissance"
J.charger_whisper()
verifier(J._phase_audio[0] == "reconnaissance", "un chargement tardif ne change pas un autre moment")

print("3. Mode léger : lenteur persistante signalée")
J._retour_mode_normal = lambda calcul: None
J.MODE_LEGER_ACTIF = True
with contextlib.redirect_stdout(io.StringIO()) as s:
    J.noter_duree_whisper(J.WHISPER_TRES_LENT + 5.3)
verifier("Mode léger" in s.getvalue() and "15 s" in s.getvalue(), "15,3 s en mode léger : une ligne au journal", s.getvalue())
with contextlib.redirect_stdout(io.StringIO()) as s:
    J.noter_duree_whisper(J.WHISPER_TRES_LENT - 1)
verifier(s.getvalue() == "", "sous le seuil : aucune ligne")
verifier(J.WHISPER_LENT == 7.0 and J.WHISPER_TRES_LENT == 10.0 and J.RETOUR_NORMAL_S == 3.5 and J.RETOUR_NORMAL_NB == 5, "aucun seuil du mode léger n'a été modifié")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
