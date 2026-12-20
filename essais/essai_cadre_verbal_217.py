"""Dispense, récit ou constat. Les demandes réellement impératives restent exécutables."""
import sys, os, io, contextlib
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_nature as N
from pathlib import Path
apps=Path(os.environ["LOCALAPPDATA"]).resolve()
assert apps.is_relative_to(Path(b.DOSSIER).resolve())
(apps/"Packages"/"Microsoft.WindowsCalculator_8wekyb3d8bbwe").mkdir(parents=True,exist_ok=True)
resultats=[]
def verifier(t, aucun):
    b.bloque.clear()
    b.c._attente=None
    with contextlib.redirect_stdout(io.StringIO()):
        r=b.c.commande_instantanee([t])
    ok=(bool(r) and not b.bloque and not b.c.confirmation_en_attente()) if aucun else bool(b.bloque)
    resultats.append(ok)
    if not ok: print("NON",t,str(r)[:65],len(b.bloque))
for cadre in ("inutile de ", "pas la peine de ", "tu n'as pas besoin de ", "vous n'avez pas besoin de ", "ce n'est pas nécessaire de ", "j'aurais dû ", "j'allais "):
    for action in ("monter le volume","lancer Spotify","fermer la fenêtre","couper le son"):
        verifier(cadre+action,True)
for phrase in ("n'agrandis pas la fenêtre","ne réduis pas la fenêtre","je ne veux pas que tu augmentes la luminosité",
               "le volume est déjà au maximum","le voisin monte toujours le son le soir","ma sœur baisse le volume",
               "j'ai déjà mis la vidéo en pause","j'ai fermé la fenêtre hier","j'allais lancer Spotify mais j'ai changé d'avis",
               "la musique adoucit les mœurs, tu es d'accord","j'adore quand il pleut le dimanche","la luminosité est déjà au maximum",
               "ce n'est pas la peine d'ouvrir mes téléchargements","inutile d'éteindre le PC"):
    verifier(phrase,True)
for phrase in ("baisse le son","tu ne peux pas monter un peu le volume","je n'entends pas bien, monte le son",
               "mets la vidéo en pause","ne tarde pas, ouvre la calculatrice","n'hésite pas à couper le son"):
    verifier(phrase,False)
for phrase in ("mon mot de passe est fictif", "ma mémoire est vide", "le plombier passe jeudi",
               "attends ma réponse pour ouvrir Chrome", "ma clé est vide", "mon frère passe le dimanche"):
    resultats.append(N.enonce_sans_ordre(phrase) is None)
print(sum(resultats),len(resultats))
assert all(resultats)
