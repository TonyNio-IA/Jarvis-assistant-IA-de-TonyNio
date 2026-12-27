# Essai (03/12/2026) : pas de second lancement de la mise a jour + journal de mise a jour du rapport propre.
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, sys, tempfile, time, json, types
sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
bac = tempfile.mkdtemp(prefix="essai_maj_")
tempfile.gettempdir = lambda: bac            # rien n'est ecrit dans le vrai dossier temporaire
import jarvis_maj as m
import jarvis_rapports as r
AIDES = []
m._ouvrir_aide = lambda texte=None: AIDES.append(texte)   # 19/12/2026 : jamais de vrai Bloc-notes ouvert pendant l'essai
ok = True
def verif(nom, cond):
    global ok
    print(("OK   " if cond else "ECHEC"), nom)
    ok = ok and bool(cond)

# 1) journal : seules les vraies lignes de mise a jour
bonnes = ["20:16:45 Mise à jour : version 2.0 disponible (mise à jour forcée).",
          "Mise à jour forcée : Je lance la mise à jour vers la version 2.0.",
          "JARVIS : Une mise à jour importante de Jarvis vient d'arriver : je l'installe maintenant.",
          "JARVIS : Mise à jour terminée : je suis maintenant en version 2.0.",
          "11:21:50 Mise à jour : Jarvis est à jour.",
          "20:17:09 Mise à jour : installateur .exe lancé (accepté par Windows).",
          "20:30:00 Téléchargement de la mise à jour impossible : x"]
mauvaises = ["Demande : « Alors cette nouvelle mise à jour 2.0, elle te plaît ? »",
             "Claude : Ah, la 2.0 ! Je dois avouer que je n'ai pas encore pu en faire le tour, la prochaine mise à jour",
             "JARVIS : Bonsoir ! Ah, la 2.0 ! ... mise à jour devait être la 1.83",
             "Reste le site spécialisé Logic-Sunrise : Sony déploie la mise à jour système 26.08-14.40.00.",
             "Entendu : c'est la mise à jour de moins zéro non",
             "Mémoire dans Obsidian : oublié : le prochain Jarvis, en 1.83, sera la prochaine mise à jour",
             "Whisper : Quel est la prochaine mise à jour que je vais faire de Tony ?"]
for l in bonnes: verif("garde : " + l[:50], r._LIGNE_MAJ.match(l))
for l in mauvaises: verif("ecarte : " + l[:50], not r._LIGNE_MAJ.match(l))

# 2) version precedente : des numeros, pas le fichier brut
dossier = tempfile.mkdtemp(prefix="jarvis_cfg_")
os.makedirs(os.path.join(dossier, "version_precedente"))
with open(os.path.join(dossier, "version_precedente", "version.json"), "w", encoding="utf-8") as f:
    json.dump({"version": "1.85", "vers": "2.0", "quand": 1796235000, "fichiers": 122}, f)
avant = r.jarvis_config.chemin
r.jarvis_config.chemin = lambda nom: os.path.join(dossier, nom)
try:
    etat = r._etat_mises_a_jour()
finally:
    r.jarvis_config.chemin = avant
verif("version_precedente = '1.85'", etat.get("version_precedente") == "1.85")
verif("version_cible = '2.0'", etat.get("version_cible") == "2.0")

# 3) deuxieme demande pendant que l'installateur tourne : rien n'est relance
appels = []
def jamais(*a, **k):
    appels.append(a); raise AssertionError("telechargement lance a tort")
m.charger_manifeste = jamais
m._installation_lancee_le = time.time() - 14      # lance il y a 14 secondes (cas reel du 03/12)
phrase = m.installer()
verif("2e demande : phrase 'deja en cours'", "déjà en cours" in phrase)
verif("2e demande : aucun telechargement", not appels)
verif("2e demande : Jarvis reste en 'lancee'", m.lancee is True or m._installation_lancee_le > 0)

# 4) marqueur expire (15 min) : une nouvelle demande peut repartir (ici : echec reseau simule)
m._installation_lancee_le = time.time() - m.NOUVEL_ESSAI_INSTALLATION - 5
m.charger_manifeste = lambda cible: ({"_cle": "principale", "code": {}}, b"{}", b"x")
class PasAcces(PermissionError): pass
import urllib.request
def ouvrir(*a, **k): raise PermissionError(13, "Permission denied")
urllib.request.urlopen = ouvrir
# L'installateur verrouille le fichier. Aucun processus réel ne doit être consulté ou arrêté.
from types import SimpleNamespace
def liste(*args, **kw):
    assert args[0][0] == "tasklist" and kw.get("errors")=="replace"
    return SimpleNamespace(returncode=0, stdout="Installer-Jarvis.exe")
m.subprocess = SimpleNamespace(run=liste)
m._arreter_installateur_bloque = lambda: 0

phrase = m.installer()
verif("Permission denied : message juste (pas 'connexion Internet')", "Internet" not in phrase and "déjà utilisé" in phrase)
verif("Permission denied : lancee remis a False", m.lancee is False)
verif("Permission denied : pas compte comme echec de connexion", m._telechargement_rate is False)
print("\nRESULTAT :", "TOUT EST BON" if ok else "IL Y A DES ECHECS")
sys.exit(0 if ok else 1)