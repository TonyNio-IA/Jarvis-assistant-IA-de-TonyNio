"""Simulation avant le premier mot d'appel. Aucune charge réelle."""
import sys, os, time, tempfile, contextlib, io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
    import jarvis_claude as j
c=b.c
ok=[]
def teste(nom, bon):
    ok.append(bool(bon))
    if not bon: print("RATÉ",nom)
def essai():
    actif=j.MODE_LEGER_ACTIF
    with patch.object(j,"_ecrire_mode_leger") as ecrire, patch.object(j,"_temps_processeur",return_value=None):
        j._releve_charge[:]=[0,None]
        for quand,occupe,attendu in [(100,0,False),(105,95,True),(110,180,True),(115,250,False),(120,345,True)]:
            j.relever_charge(quand,(occupe,(quand-100)*20))
            teste(("cpu",quand),j._charge_soutenue(quand)==attendu)
        teste("relevé périmé",not j._charge_soutenue(160))
        j.relever_charge(165,(970,1300))
        teste("interruption de mesure",not j._charge_soutenue(165))
        for t,pertes,attente,attendu in [(0,0,0,False),(1,0,6,True),(2,0,0,True),(10,0,0,False),(11,1,0,True),(19,1,0,False)]:
            j._noter_capture(.01,t,pertes)
            j._ajuster_priorite(t,attente,False)
            teste(("audio",t),j._ecoute_prioritaire(t)==attendu)
        teste("pas de reconfiguration",not ecrire.called and actif==j.MODE_LEGER_ACTIF)
        j._ajuster_priorite(20,0,True)
        teste("avant toute transcription",j._ecoute_prioritaire(20))
        teste("fin sans nouveau relevé",not j._ecoute_prioritaire(60))
    with tempfile.TemporaryDirectory() as dossier:
        for i in range(3): Path(dossier,"jarvis_fictif%d.py"%i).touch()
        with patch.object(c,"_priorite_audio",side_effect=[True,False,False,False]), patch("compileall.compile_file") as compiler, patch.object(c,"time",wraps=time) as horloge:
            horloge.sleep.return_value=None
            teste("tous les fichiers", c.preparer_programmes(dossier,0)==3 and compiler.call_count==3)
            teste("attente temporaire",sum(x.args[0] for x in horloge.sleep.call_args_list)>0)
        with patch.object(c,"_priorite_audio",return_value=True), patch.object(c,"time",wraps=time) as horloge:
            horloge.sleep.return_value=None
            c._ceder_ecoute()
            teste("attente bornée",0<horloge.sleep.call_count<=8)
essai()
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
