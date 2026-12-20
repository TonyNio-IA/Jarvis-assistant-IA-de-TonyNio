import sys,os,contextlib,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_demandes175 as doc
doc._racines=lambda: []
b.c._menu_demarrer=lambda *a,**k:{}
b.c._store={}
b.c.applications_connues=lambda: {}
b.c._dossier_steam=lambda:None
b.c._jeu_lanceurs=lambda *a:None
b.c._jeu_riot=lambda *a:None
os.environ['ProgramData']=b.DOSSIER

from unittest.mock import Mock
import jarvis_profils_navigateur as nav,jarvis_web
from copy import deepcopy
nav.profils=lambda p:[("a","Travail"),("b","Personnelle")]
jarvis_web.navigateur_installe=lambda p:True
initial=deepcopy(b.c.jarvis_comprendre._sujet)
phrases=['ouvre Chrome sur le profil Travail','mets le son à 30 %','lance Firefox','ouvre le bloc-notes']
cadres=["{}","{}, s'il te plaît","{} si j'en ai besoin","{} quand j'aurai terminé","{} seulement si je te le demande","{} mais pas maintenant","{} dès que je rentre","{} sauf si je suis en réunion","{} dans une heure","je te dirai quand il faudra que tu {}","comment est-ce que je peux dire {}","{} c'est ce que je t'ai dit hier","si je dis {} que se passe-t-il","{} ou alors laisse tomber","{} enfin non ne fais rien","{} à condition que je sois là","quand je serai prêt, {}","dès que je suis rentré, {}","demain matin, {}","dans une demi-heure {}","{} dans vingt cinq minutes","{} à 18 h 30","{} demain soir","{} quand mon alarme sonne","{} dès que mon agenda est libre","{} après que le réveil sonne","{} si mon agenda est libre","{} dans 15 minutes s'il te plaît", "{} si mon appareil est prêt ?", "{} si jamais tu as le temps", "{} si tu peux détecter la présence de mon téléphone", "{} si c’est dimanche", "{} si tu me vois", "si jamais le téléchargement est terminé, {}", "quand je serai de retour {}", "{} si tu veux bien attendre mon retour"]
valides=[]
for i,fmt in enumerate(cadres):
    effets=[]
    for q in phrases:
        b.c.jarvis_comprendre._sujet=deepcopy(initial)
        b.c._derniere_locale.update(texte="",quand=0)
        nav.lancer=Mock(return_value=True)
        with contextlib.redirect_stdout(io.StringIO()):
            ok,r,e=b.essayer(fmt.format(q))
        attendu=i<2
        ok=bool(e or nav.lancer.called)==attendu and bool(r) and not str(r).startswith('ERREUR')
        if not ok: print("NON",fmt.format(q),str(r)[:85],e)
        valides.append(ok)
import jarvis_nature as n
for q in ("mets un minuteur dans dix minutes","rappelle-moi demain de lancer Chrome","note que je sors quand il pleut",
          "ouvre le document « Plus tard »","envoie un message à Léa pour demain","cherche comment allumer la télé plus tard",
          "ouvre Chrome si tu peux","lance Firefox maintenant","mets un réveil dans une heure","allume la cuisine tout de suite"):
    valides.append(not n._portee_action(q.lower()))
    if not valides[-1]:print("NON",q)
print(sum(valides),"réussis,",len(valides)-sum(valides),"ratés.")
assert all(valides)

