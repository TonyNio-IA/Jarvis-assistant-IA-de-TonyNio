"""Pause limitée de l'écoute, sans périphérique ni réglage réel."""
import sys
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).parent.resolve()))
import bac_a_sable as b
import jarvis_claude as J, jarvis_reglages_ui as ui
import jarvis_commandes_base as base
ok=[]
def verifier(val, texte):
    ok.append(bool(val))
    print("OK" if val else "RATE",texte)
with patch.object(ui,"regler") as sauver, patch("jarvis_profils.actif",return_value="principal") as profil:
    for phrase,duree in (("arrête de m'écouter cinq minutes",300),("coupe ton micro pendant dix minutes",600),
                         ("coupe le micro pour 30 secondes",30),("arrête d'écouter une demi-heure",1800),
                         ("coupe mon micro une heure et demie",5400),("coupe le micro 2 minutes et 15 secondes",135)):
        J.regler_micro(False)
        traite,r,act=b.essayer(phrase)
        pause=getattr(J,"_pause_micro",None)
        verifier(traite and J.micro_coupe and pause and not act, (phrase,r,act))
        if not pause:
            continue
        fin=pause[0]
        verifier(abs(fin-J.time.monotonic()-duree)<2, "durée exacte")
        reco=Mock()
        with patch.object(J,"vider_audio") as vider:
            verifier(not J._reprise_micro(reco,fin-0.01) and J.micro_coupe and not vider.called,"encore coupé")
            verifier(J._reprise_micro(reco,fin) and not J.micro_coupe and vider.called and reco.Reset.called,"repris sans ancien son")
            verifier(not J._reprise_micro(reco,fin+1) and vider.call_count==1,"une seule fois")
    for fin in ("deux cinq minutes","une heure 90 minutes","pendant","dans cinq minutes","jusqu'à demain","pendant zéro minute","deux ou dix minutes","cinq minutes si je pars","-2 minutes","1,5 minutes","deux minutes ou trois minutes"):
        J.regler_micro(False)
        r=base.commande_micro("coupe le micro "+fin)
        verifier(not J.micro_coupe and r, (fin,r))
    for s,n in (("vingt et une minutes",1260),("quatre-vingts secondes",80),("quatre-vingt-dix minutes",5400)):
        verifier(base._temps_micro(s)==n,s)
    if hasattr(J,"_reprise_micro"):
        for cause in ("menu","écrit","profil","préférences","désactivation"):
            profil.return_value="principal"
            J.regler_micro(False)
            base.commande_micro("coupe le micro cinq minutes")
            fin=J._pause_micro[0]
            if cause=="menu":
                J.regler_micro(False)
                J.regler_micro(True)
            elif cause=="écrit":
                base.commande_micro("coupe le micro")
            elif cause=="profil":
                profil.return_value="autre"
            elif cause=="préférences":
                ui._appliquer("micro_coupe",True)
            else:
                J.regler_micro(False)
            verifier(not J._reprise_micro(Mock(),fin+1) and J.micro_coupe==(cause!="désactivation") and not J._pause_micro,cause)
        J.regler_micro(True)
        base.commande_micro("coupe le micro deux minutes")
        verifier(J.micro_coupe and not J._pause_micro,"ne raccourcit pas une coupure existante")
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)