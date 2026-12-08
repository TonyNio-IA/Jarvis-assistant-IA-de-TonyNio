# -*- coding: utf-8 -*-
"""Sécurité S1 à S6 (relecture de la 2.04, corrigée le 08/12/2026) :
S1 une erreur dans les permissions bloque une commande sensible (et seulement elle) ; le mode enfant / invité est
   supposé actif si sa vérification plante.
S2 après une lecture extérieure de l'IA (WebSearch, WebFetch, Read), ses actions demandent l'accord, sauf si
   l'utilisateur les a demandées lui-même.
S3 un logiciel de prise en main à distance ou un programme inconnu demande l'accord ; une application connue non.
S4 un souvenir identique de deux profils garde ses deux auteurs.
S5 la mémoire du profil et celle du foyer s'écrivent ensemble (un échec remet tout comme avant).
S6 une clé API gardée en clair (coffre de Windows refusé) est signalée à l'utilisateur."""
import json, os, sys, tempfile, types
sys.stdout.reconfigure(encoding="utf-8")
PROVISOIRE = tempfile.mkdtemp(prefix="jarvis_secu_0812_")
os.environ.setdefault("JARVIS_DONNEES_ESSAI", PROVISOIRE)
os.environ["JARVIS_GARDE_JOURNAL"] = os.path.join(PROVISOIRE, "garde.log")
os.environ["JARVIS_SANS_COFFRE"] = "1"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

ok = ko = 0


def verifier(nom, cond):
    global ok, ko
    ok, ko = ok + bool(cond), ko + (not cond)
    print(("OK   " if cond else "RATÉ ") + nom)


# ---------- S1 ----------
import jarvis_garde_jeux as G
import jarvis_permissions as P
vraie_decision = P.decision


def panne(_c):
    raise RuntimeError("panne simulée")


P.decision = panne
verifier("S1 erreur des permissions : suppression en masse bloquée",
         G.decision(r"Remove-Item C:\Users\x\Documents -Recurse -Force") == G.REFUS_ERREUR)
verifier("S1 erreur des permissions : installation bloquée", G.decision("winget install VideoLAN.VLC") == G.REFUS_ERREUR)
verifier("S1 erreur des permissions : antivirus bloqué",
         G.decision("Set-MpPreference -DisableRealtimeMonitoring $true") == G.REFUS_ERREUR)
verifier("S1 erreur des permissions : commande sans risque passe", G.decision("Get-Date") is None)
verifier("S1 erreur des permissions : lire un dossier passe", G.decision(r"Get-ChildItem C:\Users\x\Documents") is None)
P.decision = vraie_decision
verifier("S1 sans erreur : commande sans risque passe toujours", G.decision("Get-Date") is None)

vrai_enfant = sys.modules.get("jarvis_enfant")
casse = types.ModuleType("jarvis_enfant")
casse.actif = lambda: (_ for _ in ()).throw(RuntimeError("panne simulée"))
sys.modules["jarvis_enfant"] = casse
verifier("S1 vérification du mode enfant en panne : prudence (restreint)", P._restreint() is True)
if vrai_enfant is not None:
    sys.modules["jarvis_enfant"] = vrai_enfant
else:
    del sys.modules["jarvis_enfant"]

# ---------- S2 et S3 ----------
import jarvis_actions_ia as A
faits, accords = [], []


def executer(c):
    faits.append(c)
    return "Fait : " + c


def confirmer(action):
    accords.append(action)


def essai_s2(reponse, lecture, demande):
    faits.clear(), accords.clear()
    return A.executer(reponse, executer, confirmer=confirmer, lecture_exterieure=lecture, demande=demande)


_t, dit = essai_s2("Voici la recette.\nFAIRE: mets un minuteur de 10 minutes", True, "trouve-moi une recette de crêpes")
verifier("S2 action glissée après une lecture extérieure : pas faite, accord demandé",
         not faits and len(accords) == 1 and "accord" in dit)
_t, dit = essai_s2("Je cherche.\nFAIRE: mets un minuteur de 10 minutes", True,
                   "cherche la recette des crêpes et mets un minuteur de 10 minutes")
verifier("S2 action demandée par l'utilisateur lui-même : faite tout de suite", faits and not accords)
_t, dit = essai_s2("FAIRE: mets un minuteur de 10 minutes", False, "mets un minuteur de 10 minutes")
verifier("S2 sans lecture extérieure : rien ne change", faits and not accords)
faits.clear(), accords.clear()
_t, dit = A.executer("FAIRE: mets un minuteur de 10 minutes", executer, confirmer=None, lecture_exterieure=True,
                     demande="lis cette page")
verifier("S2 sans moyen de demander l'accord : refus", not faits and A.REFUS_SANS_ACCORD in dit)
verifier("S2 les mots de l'utilisateur suffisent (sans majuscules ni accents)",
         A.demandee_par("ajoute du lait à la liste de courses", "Ajoute du LAIT a la liste de courses stp"))
verifier("S2 une action d'une autre nature n'est pas « demandée »",
         not A.demandee_par("ouvre Discord", "quel temps fait-il à Paris ?"))

for commande, attendu in (("ouvre TeamViewer", "sensible"), ("lance AnyDesk", "sensible"),
                          ("ouvre l'assistance rapide", "sensible"), ("démarre le bureau à distance", "sensible"),
                          ("ouvre RustDesk", "sensible"), ("ouvre Discord", "sure"), ("lance Spotify", "sure"),
                          ("ouvre YouTube", "sure"), ("lance la musique", "sure"), ("mets un minuteur de 10 minutes", "sure"),
                          ("ouvre la calculatrice", "sure"), ("ouvre le site de la SNCF", "sure"),
                          ("ouvre Bidulator", "inconnue"), ("lance Zorglub", "inconnue"), ("lance setup.exe", "sensible")):
    verifier(f"S3 « {commande} » -> {attendu}", A.classer(commande)[0] == attendu)

# ---------- S4 ----------
import jarvis_memoire as M
racine = tempfile.mkdtemp(prefix="foyer_", dir=PROVISOIRE)
os.makedirs(os.path.join(racine, "profils", "marie"))
with open(os.path.join(racine, "memoire.json"), "w", encoding="utf-8") as f:
    json.dump({"faits": [{"texte": "Le code du portail est l'anniversaire de mamie", "date": "2026-12-01 10:00"}]}, f)
with open(os.path.join(racine, "profils", "marie", "memoire.json"), "w", encoding="utf-8") as f:
    json.dump({"faits": [{"texte": "Le code du portail est l'anniversaire de mamie", "date": "2026-12-02 10:00"},
                         {"texte": "Marie aime le thé", "date": "2026-12-02 11:00"}]}, f)
M._racine_officielle = lambda: racine
M._enfants = lambda: set()
commun = M._ranger_dans_le_foyer(os.path.join(racine, "foyer.json"), {}, ecrire=False)
portail = [x for x in commun["faits"] if "portail" in x["texte"]]
verifier("S4 souvenir identique gardé une seule fois", len(portail) == 1)
verifier("S4 ... avec ses deux auteurs", portail and portail[0].get("auteur") == "" and portail[0].get("aussi") == ["marie"])
verifier("S4 l'autre souvenir garde son auteur", any(x["texte"] == "Marie aime le thé" and x.get("auteur") == "marie"
                                                    for x in commun["faits"]))

# ---------- S5 ----------
d5 = tempfile.mkdtemp(prefix="ensemble_", dir=PROVISOIRE)
a, b = os.path.join(d5, "profil.json"), os.path.join(d5, "foyer.json")
M._ecrire_ensemble([(a, {"v": 1}), (b, {"v": 1})])
verifier("S5 écriture normale des deux fichiers",
         json.load(open(a, encoding="utf-8"))["v"] == 1 and json.load(open(b, encoding="utf-8"))["v"] == 1)
vrai_replace = os.replace


def replace_casse(src, dst):
    if os.path.abspath(dst) == os.path.abspath(b):
        raise OSError("disque plein (simulé)")
    return vrai_replace(src, dst)


os.replace = replace_casse
try:
    M._ecrire_ensemble([(a, {"v": 2}), (b, {"v": 2})])
    leve = False
except OSError:
    leve = True
finally:
    os.replace = vrai_replace
verifier("S5 échec du second fichier : l'erreur est signalée (rien n'est annoncé comme fait)", leve)
verifier("S5 ... et le premier revient comme avant (pas de divergence)",
         json.load(open(a, encoding="utf-8"))["v"] == 1 and json.load(open(b, encoding="utf-8"))["v"] == 1)
verifier("S5 ... sans fichier provisoire ni copie oubliés", sorted(os.listdir(d5)) == ["foyer.json", "profil.json"])

# ---------- S6 ----------
import jarvis_cle_api as K
cle = "sk-ant-" + "a" * 40
chemin = os.path.join(PROVISOIRE, "cle_api.txt")
verifier("S6 clé écrite dans un fichier : enregistrer le dit (« fichier »)", K.enregistrer(cle, chemin) == "fichier")
K._coffre_force = True
K.lire = lambda: cle
K.tester = lambda c, delai=60: "ok"
K.en_clair = lambda: True
verifier("S6 « est-ce que ma clé API marche ? » prévient que la clé est en clair",
         "coffre de Windows" in K._etat_vocal())
K.en_clair = lambda: False
verifier("S6 clé au coffre : pas d'avertissement", "coffre de Windows" not in K._etat_vocal())
K._coffre_force = None

print(f"\n{ok} OK, {ko} RATÉ(S)")
sys.exit(1 if ko else 0)
