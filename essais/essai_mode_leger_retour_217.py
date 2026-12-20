# -*- coding: utf-8 -*-
"""2.17 (objectif 6) : le mode léger décidé pour lenteur s'arrête tout seul quand le PC redevient nettement rapide
(5 phrases de suite en moins de 3,5 s) ; jamais s'il a été choisi (« toujours ») ou décidé pour la mémoire ou le
processeur ; pas d'oscillation (7 s pour y entrer, 3,5 s pour en sortir). Bac à sable : mode_leger.json de la copie."""
import contextlib, io, os, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as j
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

def noter(*durees):
    with contextlib.redirect_stdout(io.StringIO()):
        for d in durees:
            j.noter_duree_whisper(d)

def depart(**etat):
    j.MODE_LEGER_ACTIF = False
    j.jarvis_commandes.MODE_LEGER = False
    j._durees_whisper.clear()
    with open(j.MODE_LEGER_FICHIER, "w", encoding="utf-8") as f:
        f.write("{}")
    j._ecrire_mode_leger(**etat)

verifier(os.path.abspath(j.MODE_LEGER_FICHIER).lower().startswith(os.path.abspath(tempfile.gettempdir()).lower()),
         "mode_leger.json de la copie (dossier provisoire)", j.MODE_LEGER_FICHIER)
# 1. décidé pour lenteur, puis le PC redevient rapide
depart(choix="auto", actif=False, mesures=[])
noter(12.0, 13.0)
verifier(j.MODE_LEGER_ACTIF, "deux phrases à plus de 10 s : mode léger (comme avant)")
noter(2.0, 2.5, 1.8, 3.0)
verifier(j.MODE_LEGER_ACTIF, "4 phrases rapides seulement : on reste en mode léger")
noter(2.2)
verifier(not j.MODE_LEGER_ACTIF and not j.jarvis_commandes.MODE_LEGER, "5e phrase rapide : retour au mode normal")
e = j.etat_mode_leger()
verifier(e.get("actif") is False and e.get("revenu_le") and e.get("secondes") == [12.0, 13.0],
         "retour gardé pour les prochains démarrages ; les mesures d'origine restent", e)
# 2. une phrase lente au milieu remet le compte à zéro
depart(choix="auto", actif=False, mesures=[])
noter(12.0, 13.0, 2.0, 2.0, 5.0, 2.0, 2.0)
verifier(j.MODE_LEGER_ACTIF, "une phrase à 5 s parmi les 5 dernières : on reste en mode léger")
noter(2.0, 2.0, 2.0)
verifier(not j.MODE_LEGER_ACTIF, "puis 5 rapides de suite : retour")
# 3. pas d'oscillation : après le retour, des phrases à 4-6 s ne relancent pas le mode léger
noter(5.0, 6.0, 5.5, 4.0)
verifier(not j.MODE_LEGER_ACTIF, "après le retour, 4 à 6 s par phrase : pas de nouvelle bascule")
# 4. jamais de retour automatique quand ce n'est pas la lenteur qui l'a décidé
for etat, nom in ((dict(choix="toujours", actif=True), "choisi « toujours » dans les réglages"),
                  (dict(choix="auto", actif=True, raison="memoire"), "décidé pour la mémoire (moins de 7 Go)"),
                  (dict(choix="auto", actif=True, raison="processeur"), "décidé pour le processeur")):
    depart(**etat)
    j._appliquer_mode_leger()
    noter(*[1.0] * 8)
    verifier(j.MODE_LEGER_ACTIF, f"{nom} : reste en mode léger malgré des phrases rapides")
# 5. « jamais » : aucun mode léger, comme avant
depart(choix="jamais", actif=False)
noter(20.0, 20.0, 20.0)
verifier(not j.MODE_LEGER_ACTIF, "choisi « jamais » : jamais de mode léger")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
