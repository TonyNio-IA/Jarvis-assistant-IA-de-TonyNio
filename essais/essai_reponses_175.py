import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, shutil, tempfile, json
d = tempfile.mkdtemp(); shutil.copy(os.path.join(_RACINE, "jarvis_rapports.py"), d)
for f in ("jarvis_config.py", "jarvis_donnees.py"):
    p = os.path.join(_RACINE, f)
    if os.path.exists(p): shutil.copy(p, d)
os.chdir(d); sys.path.insert(0, d)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_rapports as R
print(R.anonymiser("ma boite mail machin@exemple.fr mot de passe : Zorglub42 garde ça"))
print(R.anonymiser("c'est H-A-R-A-L, 46 arobase hotmail point fr, code pin 1234"))
print(R.anonymiser("ouvre le Bluetooth et mets une musique d'un manga"))
R.choisir_niveau("technique")
R.conversation("pourquoi tu es lent", "Parce que Claude est lent.", "claude")
R.conversation("quelle heure est-il", "Il est midi.", "local")
R.conversation("ouvre mes mails", "Je ne trouve pas boites mails", "local")
R.conversation("mot de passe : Zorglub42", "C'est retenu", "claude")
rap, n = R.construire_rapport()
print(json.dumps(rap.get("conversations"), ensure_ascii=False, indent=1))
R.choisir_niveau("aucun")
print("a_demander (aucun):", R.a_demander())