# -*- coding: utf-8 -*-
"""2.17 (test vocal 2.16 dépouillé par Codex, constats V8, V9, V11, V12 et assistants). Tout est fictif : dossiers
provisoires, profils inventés, service météo simulé (deux villes fictives), aucun envoi, aucun navigateur lancé.
1. Météo : la ville et le jour sont gardés d'une phrase à la suivante.
2. « ouvre un CV dans mes documents » : l'endroit n'est pas le nom ; la recherche commence par cet endroit.
3. « ouvre le navigateur avec le profil Travail » : le navigateur habituel, sur le bon profil.
4. « tu peux envoyer un rapport ? » : une réponse, aucun envoi, aucune dictée ouverte.
5. « quels assistants sont branchés ? » : réponse locale, sans clé ni compte."""
import contextlib, io, json, os, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
base = tempfile.mkdtemp(prefix="essai_vocal_217_")
local = os.path.join(base, "Local")
os.makedirs(os.path.join(local, "Google", "Chrome", "User Data"))
json.dump({"profile": {"info_cache": {"Default": {"name": "Personnel"}, "Profile 1": {"name": "Travail"}}}},
          open(os.path.join(local, "Google", "Chrome", "User Data", "Local State"), "w", encoding="utf-8"))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
# Le bac isole le profil Windows à l'import. Lui fournir ensuite les données fictives.
    os.environ["LOCALAPPDATA"] = local
    import jarvis_commandes as c
    import jarvis_comprendre, jarvis_demandes175 as d175, jarvis_profils_navigateur as P, jarvis_web
    import jarvis_complements as comp, jarvis_rapports, jarvis_assistants
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
def dire(q):
    c._attente = None
    with contextlib.redirect_stdout(io.StringIO()):
        o, r, e = b.essayer(q)
    return str(r or ""), [str(x) for x in e]

print("1. Météo : ville et jour gardés")
VILLES = {"villefictive": ("Villefictive", 10.0, 1.0), "bourgfictif": ("Bourgfictif", 20.0, 2.0)}
demandes = []
def faux_lieu(nom):
    return VILLES.get(str(nom or "").lower().strip()) if nom else ("Chezmoi", 30.0, 3.0)
def faux_json(url):
    lat = url.split("latitude=")[1].split("&")[0]
    demandes.append(lat)
    return {"current": {"temperature_2m": 11, "apparent_temperature": 11, "weather_code": 0, "wind_speed_10m": 5},
            "daily": {"weather_code": [0, 1, 2], "temperature_2m_max": [11, 21, 31], "temperature_2m_min": [1, 2, 3],
                      "precipitation_probability_max": [0, 10, 20]}}
c._lieu, c._json = faux_lieu, faux_json
def meteo(q):
    del demandes[:]
    r, e = dire(q)
    return r, list(demandes)
r, vu = meteo("quel temps fera-t-il demain à Villefictive")
verifier(vu == ["10.0"] and "Villefictive" in r and "21" in r, "demain à Villefictive : ville et jour demandés", (r, vu))
r, vu = meteo("et à Bourgfictif")
verifier(vu == ["20.0"] and "Bourgfictif" in r and "21" in r and "demain" in r.lower(), "« et à Bourgfictif » : l'autre ville, toujours demain", (r, vu))
r, vu = meteo("et après-demain")
verifier(vu == ["20.0"] and "31" in r, "« et après-demain » : toujours Bourgfictif, le jour change", (r, vu))
r, vu = meteo("quel temps fait-il à Villefictive")
verifier(vu == ["10.0"] and "11" in r, "aujourd'hui à Villefictive", (r, vu))
r, vu = meteo("et demain")
verifier(vu == ["10.0"] and "21" in r, "« et demain » : toujours Villefictive (avant : la ville de la maison)", (r, vu))
r, vu = meteo("et à Bourgfictif")
verifier(vu == ["20.0"] and "21" in r, "puis « et à Bourgfictif » : demain est gardé", (r, vu))
r, vu = meteo("quel temps fait-il")
verifier(vu == ["30.0"] and "11" in r, "une nouvelle demande sans ville ni jour : chez soi, aujourd'hui", (r, vu))
r, vu = meteo("et demain")
verifier(vu == ["30.0"] and "21" in r, "« et demain » ensuite : chez soi, demain", (r, vu))
dire("quelle heure est-il")
r, vu = meteo("et à Bourgfictif")
verifier(vu == [], "après un autre sujet, « et à Bourgfictif » n'est plus une demande de météo", (r, vu))

print("2. Documents")
racine = os.path.join(base, "Maison")
arbre = {"Documents": ["CV Camille 2026.docx", "budget fictif.xlsx", "notes.txt"], "Downloads": ["CV ancien.pdf", "budget fictif.xlsx"],
         "Desktop": ["plan.txt"]}
for sous, fichiers in arbre.items():
    os.makedirs(os.path.join(racine, sous))
    for f in fichiers:
        open(os.path.join(racine, sous, f), "w").write("x")
d175._racines = lambda: [os.path.join(racine, n) for n in ("Desktop", "Documents", "Downloads")]
ouverts = []
os.startfile = lambda chemin, *a: ouverts.append(chemin)
def doc(q):
    del ouverts[:]
    d175._choix_fichier.update(liste=[], nom="", quand=0.0)
    r, e = dire(q)
    return r, list(ouverts)
r, o = doc("ouvre un CV dans mes documents")
verifier(len(o) == 1 and o[0].endswith(os.path.join("Documents", "CV Camille 2026.docx")) and "dans mes documents" not in r,
         "« ouvre un CV dans mes documents » : le CV des Documents, pas un fichier nommé « dans mes documents »", (r, o))
r, o = doc("ouvre le fichier budget dans mes téléchargements")
verifier(len(o) == 1 and os.sep + "Downloads" + os.sep in o[0], "« … budget dans mes téléchargements » : celui des Téléchargements", (r, o))
r, o = doc("ouvre le fichier budget")
verifier(o == [] and "budget" in r.lower(), "sans endroit, deux fichiers du même nom : Jarvis propose, n'ouvre rien", (r, o))
r, o = doc("ouvre le fichier plan dans mes documents")
verifier(not o and "plan.txt" in r and "dossier demandé" in r and "?" in r,
         "hors du dossier : le fichier trouvé est proposé avant ouverture", (r,o))
dire("non")
verifier(not ouverts and not d175._choix_fichier["liste"], "le refus annule le choix sans ouverture")
r, o = doc("ouvre le fichier plan dans mes documents")
verifier(not o, "aucune ouverture anticipée à la seconde demande")
dire("oui")
o = list(ouverts)
verifier(len(o) == 1 and o[0].endswith("plan.txt"), "fichier absent de l'endroit dit mais présent ailleurs : trouvé quand même", (r, o))
r, o = doc("ouvre un CV sur mon bureau")
verifier(len(o) == 1 or "cv" in r.lower(), "« un CV sur mon bureau » : cherché ailleurs faute de CV sur le Bureau, jamais « sur mon bureau » comme nom", (r, o))
verifier("sur mon bureau" not in r, "… l'endroit n'apparaît pas comme nom cherché", r)
r, o = doc("ouvre le fichier inexistantfictif dans mes documents")
verifier(o == [] and "inexistantfictif" in r, "fichier introuvable : dit, rien n'est ouvert", (r, o))

print("3. Navigateur habituel et profil")
lances = []
P.lancer = lambda prog, dossier, nom="": lances.append((prog, dossier)) or True
jarvis_web.navigateur_installe = lambda prog: "C:\\fictif\\" + prog + ".exe"
jarvis_web.navigateur_par_defaut = lambda: {"programme": "chrome", "nom": "Chrome", "exe": "C:\\fictif\\chrome.exe"}
def nav(q):
    del lances[:]
    r, e = dire(q)
    return r, list(lances)
r, l = nav("ouvre le navigateur avec le profil Travail")
verifier(l == [("chrome", "Profile 1")] and "Travail" in r, "« le navigateur avec le profil Travail » : navigateur habituel, profil Travail", (r, l))
r, l = nav("ouvre mon navigateur sur mon profil perso")
verifier(l == [("chrome", "Default")], "« mon navigateur sur mon profil perso » : profil Personnel", (r, l))
r, l = nav("ouvre le navigateur avec le profil Inconnufictif")
verifier(l == [] and "inconnufictif" in r.lower() and "Travail" in r, "profil absent : dit, avec les profils existants, rien n'est lancé", (r, l))
r, l = nav("ouvre Chrome avec le profil Travail")
verifier(l == [("chrome", "Profile 1")], "navigateur nommé : inchangé", (r, l))
jarvis_web.navigateur_par_defaut = lambda: {"programme": "navigateurinconnu", "nom": "Autre", "exe": None}
r, l = nav("ouvre le navigateur avec le profil Travail")
verifier(l == [], "navigateur habituel sans profils connus : aucun lancement au hasard", (r, l))

print("4. Rapport : question ou ordre")
envois = []
jarvis_rapports.envoyer_rapport = lambda force=False: envois.append(force)
jarvis_rapports.niveau = lambda: "complet"
for q in ("est-ce que tu peux envoyer un rapport", "tu peux envoyer un rapport à ton créateur", "comment envoyer un rapport",
          "peux-tu envoyer ton rapport à Tonynio"):
    del envois[:]
    r, e = dire(q)
    time.sleep(0.1)
    verifier(r.startswith("Oui") and "rien envoyé" in r and not envois and "je t'écoute" not in r and not e,
             f"« {q} » : réponse, aucun envoi, aucune dictée", (r, envois, e))
del envois[:]
r, e = dire("envoie ton rapport")
time.sleep(0.3)
verifier(envois == [True] and "J'envoie mon rapport" in r, "« envoie ton rapport » : l'ordre envoie toujours (envoi simulé)", (r, envois))
del envois[:]
import jarvis_caractere
from unittest.mock import patch
with patch.object(jarvis_caractere, "actif", return_value=True), \
        patch.object(jarvis_caractere, "_enfant", return_value=False), patch.object(jarvis_caractere, "titre", return_value=""):
    for vous, attendu in ((False, "Oui, je t'écoute."), (True, "Oui, je vous écoute.")):
        with patch.object(jarvis_caractere, "vouvoie", return_value=vous):
            c._attente = None
            b.bloque.clear()
            r = c.commande_instantanee(["envoie un message à ton créateur"], annoncer=lambda *a, **k: None)
            e = list(b.bloque)
            verifier(not envois and r == attendu and not e and c.dictee_createur_en_attente(),
                     "Dictée au créateur sans envoi, " + ("vouvoiement" if vous else "tutoiement"), (r, e))
c._attente = None
for q in ("tu peux m'envoyer un mail avec le rapport de stage", "tu peux envoyer le rapport de stage à Dominique"):
    r, e = dire(q)
    verifier("rien envoyé" not in r and not envois, f"« {q} » : pas pris pour le rapport de Jarvis", r)
jarvis_rapports.niveau = lambda: "aucun"
r, e = dire("est-ce que tu peux envoyer un rapport")
verifier("éteints" in r and not envois, "rapports éteints : dit, sans envoi", r)

print("5. Assistants branchés")

class FauxClaude:
    etat = "ok"
    @staticmethod
    def etat_compte_claude(force=False):
        return FauxClaude.etat
sys.modules["jarvis_claude"] = FauxClaude
jarvis_assistants.charger = lambda: {"comptes": [{"id": "x", "fournisseur": "gemini", "cle": "CLEFICTIVE-NE-PAS-DIRE", "actif": True}]}
jarvis_assistants.pourquoi_indisponible = lambda: ""
r, e = dire("quels assistants sont branchés")
verifier("Claude est installé et relié" in r and "Gemini" in r and "CLEFICTIVE" not in r and not e, "Claude relié et Gemini branché : dit, sans la clé", r)
FauxClaude.etat = "deconnecte"
jarvis_assistants.charger = lambda: {"comptes": []}
r, e = dire("est-ce que Claude est disponible")
verifier("pas encore relié" in r and "Aucun autre assistant" in r, "Claude pas relié, aucun autre assistant", r)
FauxClaude.etat = ""
r, e = dire("quel assistant tu utilises")
verifier("Je ne sais pas dire" in r, "état de Claude inconnu : Jarvis le dit, sans inventer", r)
for q in ("est-ce que Gemini est gratuit", "Claude est un bon assistant"):
    r, e = dire(q)
    verifier("Aucun autre assistant" not in r and "Je ne sais pas dire" not in r, f"« {q} » : pas pris pour une question d'état", r)
del sys.modules["jarvis_claude"]
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
