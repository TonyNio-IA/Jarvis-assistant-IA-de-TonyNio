# -*- coding: utf-8 -*-
"""2.17 (objectif 15) : le passage au vouvoiement échouait sur « tu m'entends » (« en » et « te » pris au milieu du verbe) et
sur un impératif après « : » ; la phrase restait alors au tutoiement, ou mi-tu mi-vous. Les règles de sûreté restent :
ce qui est entre guillemets n'est jamais touché, et si un « tu » résiste, la phrase est rendue telle quelle."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import jarvis_vouvoyer as V
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))

for tu, vous in (("Si tu m'entends, dis oui.", "Si vous m'entendez, dites oui."),
                 ("Si tu ne m'entends pas, regarde le volume.", "Si vous ne m'entendez pas, regardez le volume."),
                 ("Le son sort ailleurs : choisis le bon haut-parleur.", "Le son sort ailleurs : choisissez le bon haut-parleur."),
                 ("tu en as deux", "vous en avez deux"), ("tu te trompes", "vous vous trompez"),
                 ("tu n'as rien", "vous n'avez rien"), ("tu l'as vu", "vous l'avez vu"), ("tu y vas", "vous y allez"),
                 ("Ton PC a 30 gigaoctets.", "Votre PC a 30 gigaoctets.")):
    r = V.vouvoyer(tu)
    verifier(r == vous, f"« {tu} »", r)
# sûreté inchangée
t = "Si tu ne m'entends pas, dis : « Jarvis, rallume ton micro »."
verifier(V.vouvoyer(t) == "Si vous ne m'entendez pas, dites : « Jarvis, rallume ton micro ».", "guillemets jamais touchés",
         V.vouvoyer(t))
t = "Tu bidouilles un truc et tu grinces ?"
verifier(V.vouvoyer(t) in (t, "Vous bidouillez un truc et vous grincez ?"), "pas de mélange tu / vous", V.vouvoyer(t))
r = V.vouvoyer("Je réponds déjà à voix haute. Si tu ne m'entends pas, le son sort sur un autre appareil : choisis le bon "
               "haut-parleur dans mes réglages.")
verifier(not V.RESTE_TU.search(r) and "choisissez" in r and "m'entendez" in r, "phrase réelle (« je ne t'entends pas »)", r)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
