# -*- coding: utf-8 -*-
"""15/12/2026 - le carnet central des incidents (jarvis_incidents) et les sauvegardes qui ne ratent plus en silence.
Tout se passe dans un dossier provisoire : aucun vrai fichier de Jarvis n'est touché."""
import contextlib, io, json, os, sys, tempfile, time
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("JARVIS_DONNEES_ESSAI", tempfile.mkdtemp(prefix="jarvis_incidents_"))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_config
import jarvis_incidents as I

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


verifier(jarvis_config.chemin(I.FICHIER).startswith(os.environ["JARVIS_DONNEES_ESSAI"]),
         "le carnet va dans le dossier provisoire de l'essai")
I.oublier()

# 1. une fiche complète : module, sorte, nombre, première/dernière fois, détail, explication
sortie = io.StringIO()
with contextlib.redirect_stdout(sortie):
    for _ in range(12):
        I.noter("sauvegarde ratée", "regles.json", PermissionError(13, "accès refusé"), "La règle n'a pas été gardée.")
fiches = I.liste()
f = fiches[0] if fiches else {}
verifier(len(fiches) == 1 and f["nombre"] == 12 and f["module"] == "essai_incidents_1512",
         f"une seule fiche, 12 fois, module appelant reconnu ({f.get('module')})")
verifier("PermissionError" in f.get("detail", "") and f.get("explication") == "La règle n'a pas été gardée.",
         "détail technique et explication lisible gardés")
verifier(f.get("premier") <= f.get("dernier") and not f.get("resolu"), "première et dernière fois, non résolu")
lignes = [l for l in sortie.getvalue().splitlines() if l.startswith("(Incident")]
verifier(len(lignes) == 2 and "(10 fois)" in lignes[1], f"journal : 1re et 10e fois seulement ({len(lignes)} lignes)")

# 2. écrit sur le disque, relu au démarrage suivant
time.sleep(0.05)
I._vider()
donnees = json.load(open(jarvis_config.chemin(I.FICHIER), encoding="utf-8"))
verifier(any(v["nombre"] >= 1 for v in donnees.values()), "incidents.json écrit")
I._incidents = None                                    # comme un redémarrage
verifier(I.liste() and I.liste()[0]["sorte"] == "sauvegarde ratée", "relu après un redémarrage")

# 3. réussite : résolu ; nouvel échec : de nouveau ouvert et redit
I.reussite("sauvegarde ratée", "regles.json")
verifier(I.liste()[0]["resolu"] and not I.liste(non_resolus=True), "réussite : marqué résolu")
sortie = io.StringIO()
with contextlib.redirect_stdout(sortie):
    I.noter("sauvegarde ratée", "regles.json", "encore")
verifier("(Incident" in sortie.getvalue() and I.liste(non_resolus=True), "il revient : rouvert et redit")

# 4. il ne lève jamais d'erreur, même avec n'importe quoi
try:
    I.noter(None, None, object())
    I.reussite(None)
    I.liste(depuis_s="x")
    verifier(True, "ne lève jamais d'erreur")
except Exception as e:
    verifier(False, f"a levé {e!r}")

# 5. vieux incidents oubliés
I.oublier()
I.noter("vieux", "x", "y")
for v in I._charger().values():
    v["dernier"] -= 8 * 24 * 3600
I._ecrire_maintenant()
verifier(not I.liste(), "un incident de plus de 7 jours est oublié")

# 6. le diagnostic les montre (onglet Santé, « fais un diagnostic »)
import jarvis_sante
I.oublier()
verifier(jarvis_sante._incidents()[0] == jarvis_sante.OK, "diagnostic : aucun incident -> OK")
I.noter("effacement raté", "cle_api.txt", OSError("fichier verrouillé"), "La clé est encore dans le fichier.")
etat, detail = jarvis_sante._incidents()
verifier(etat == jarvis_sante.ATTENTION and "cle_api.txt" in detail and "encore dans le fichier" in detail,
         "diagnostic : à surveiller, avec la phrase lisible")
verifier("Incidents" in [n for n, _ in jarvis_sante.VERIFICATIONS] and jarvis_sante.conseil("Incidents", jarvis_sante.ATTENTION),
         "le point « Incidents » a son conseil")

# 7. une vraie sauvegarde qui rate est notée : la clé API qui ne s'efface pas du fichier
import jarvis_cle_api
I.oublier()
chemin = os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "cle_essai.txt")
open(chemin, "w", encoding="utf-8").write("sk-ant-api03-" + "x" * 90 + "\n")
vrai_open = jarvis_cle_api.__builtins__["open"] if isinstance(jarvis_cle_api.__builtins__, dict) else open


def open_refuse(fichier, mode="r", *a, **k):
    if "w" in mode and str(fichier) == chemin:
        raise PermissionError(13, "fichier verrouillé")
    return vrai_open(fichier, mode, *a, **k)


jarvis_cle_api.open = open_refuse
with contextlib.redirect_stdout(io.StringIO()):
    jarvis_cle_api.retirer(chemin)
del jarvis_cle_api.open
fiche = (I.liste() or [{}])[0]
verifier(fiche.get("sorte") == "effacement raté" and fiche.get("module") == "jarvis_cle_api",
         "clé API non effacée du fichier : incident noté (avant : silence)")
verifier("sk-ant" not in json.dumps(I.liste()), "la clé elle-même n'apparaît jamais dans le carnet")

# 8. incidents.json est bien rangé parmi les fichiers « passagers » (ni gardé, ni sauvegardé, ni publié)
import jarvis_personnels
verifier("incidents.json" in jarvis_personnels.PASSAGERS, "incidents.json : fichier passager")
verifier("incidents.json" in open(os.path.join(RACINE, ".gitignore"), encoding="utf-8").read(), "incidents.json : jamais publié")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
