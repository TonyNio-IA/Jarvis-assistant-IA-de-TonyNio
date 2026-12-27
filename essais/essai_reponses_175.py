import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, shutil, tempfile, json
d = tempfile.mkdtemp(); shutil.copy(os.path.join(_RACINE, "jarvis_rapports.py"), d)
for f in ("jarvis_compte.py", "jarvis_config.py", "jarvis_donnees.py", "jarvis_prive.py"):
    p = os.path.join(_RACINE, f)
    if os.path.exists(p): shutil.copy(p, d)
os.chdir(d); sys.path.insert(0, d)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_rapports as R
# 20/12/2026 : un vrai verdict. Avant, cet essai affichait ses résultats sans jamais pouvoir être rouge.
_notes = []
def verifier(nom, cond, detail=""):
    _notes.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail != "" and not cond else ""))
secrets = " ".join(R.anonymiser(t) for t in ("ma boite mail machin@exemple.fr mot de passe : Zorglub42 garde ça", "c'est H-A-R-A-L, 46 arobase hotmail point fr, code pin 1234"))
verifier("adresses, mot de passe et code jamais gardés", not any(x in secrets for x in ("machin", "Zorglub42", "H-A-R-A-L", "hotmail", "1234")), secrets)
verifier("une phrase ordinaire reste entière", R.anonymiser("ouvre le Bluetooth et mets une musique d'un manga") == "ouvre le Bluetooth et mets une musique d'un manga")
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
parti = rap.get("conversations") or []
verifier("rapport technique : la réponse simple faite sur le PC n'y est pas", len(parti) == 3 and not any("heure" in x["demande"] for x in parti), parti)
verifier("rapport technique : ni mot de passe ni contenu lié aux mails", "Zorglub42" not in json.dumps(rap, ensure_ascii=False) and not any("boites mails" in x["reponse"] for x in parti), parti)
R.choisir_niveau("aucun")
print("a_demander (aucun):", R.a_demander())
print(f"{sum(_notes)} / {len(_notes)} essais réussis.")
sys.exit(0 if all(_notes) else 1)
