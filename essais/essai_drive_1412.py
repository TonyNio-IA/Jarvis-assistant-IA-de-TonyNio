# -*- coding: utf-8 -*-
"""14/12/2026 - corrections tirées des 344 conversations du Google Drive (13 et 14/12).
Secours (jamais « c'est fait »), adresse et prénoms cachés dans les rapports, lecture et pause (Spotify, vidéo),
plein écran, jeux Epic Games, accords inutiles, ville « Ok », « branche Gemini » mal entendu, Ollama, Home Assistant,
nouveautés, phrase dite deux fois. Rien n'est ouvert, aucune touche n'est envoyée : tout est remplacé par des témoins."""
import json, os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RACINE)
os.chdir(RACINE)
import jarvis_demandes1412 as D
import jarvis_musique
jarvis_musique.joue_en_ce_moment = lambda: None        # 2.23 : jamais ce qui joue vraiment sur ce PC
import jarvis_demandes as JD
import jarvis_commandes as C
import jarvis_commandes_base as CB
import jarvis_actions_ia as IA
import jarvis_rapports as R

ok = total = 0


def verifier(cond, texte):
    global ok, total
    total += 1
    ok += bool(cond)
    print(("OK  " if cond else "RATÉ ") + texte)


touches, etat, titre, relances = [], ["muet"], ["Bureau"], []
D._touche = lambda code: touches.append(code)
D._etat_son = lambda programme: etat[0]
D._titre_devant = lambda: titre[0]
JD._touche = lambda code: touches.append(code)
# 2.17 : le plein écran vidéo passe par jarvis_fenetres (cible sûre) : fenêtres, touches et état fictifs
import jarvis_fenetres as F
plein = set()
F.fenetres = lambda: [(1, titre[0], "chrome")]
F.user32 = type("U", (), {"GetForegroundWindow": staticmethod(lambda: 1)})
F.premier_plan = lambda hwnd: None
F._constate = lambda verifie, attente=1.5: bool(verifie())
F._couvre_ecran = lambda hwnd: hwnd in plein
def _touche_fenetres(*codes):
    touches.extend(codes)
    if codes == (0x46,):
        plein.symmetric_difference_update({1})
F._touche = _touche_fenetres


def relancer(phrase):
    relances.append(phrase)
    return "Je ne trouve pas « epic games » sur ce PC." if "introuvable" in phrase else "J'ouvre " + phrase[6:] + "."


def dire(phrase, relance=relancer):
    del touches[:], relances[:]
    return D.commande(CB._propre(phrase), relance) or ""


# --- secours : toujours la vraie réponse, jamais « c'est fait »
for p in ("appelle les secours", "Est-ce que tu peux appeler les secours, Jarvis ?", "je voudrais les secours. Ils sont où ?",
          "mais alors jarvis je veux que tu appelle les secours", "appelle le samu", "appelle les pompiers",
          "appelle la police", "appelle une ambulance", "appelle le 112", "compose le 15", "préviens les urgences",
          "c'est quoi le numéro des pompiers", "au secours", "il me faut une ambulance"):
    r = dire(p)
    verifier("112" in r and "ne peux pas appeler" in r, f"secours : « {p} »")
for p in ("appelle maman", "rappelle-moi le 15 d'appeler le garage", "change la police d'écriture",
          "mets une vidéo de pompiers", "appelle-moi à 17 heures", "envoie un mail à la police",
          "c'est quoi une roue de secours", "appelle le garage le 17 décembre", "lance le jeu des pompiers"):
    verifier(not D.est_secours(p), f"pas les secours : « {p} »")
conf = []
r = IA.executer("C'est fait, Commandant. Les secours ont été prévenus.", lambda c: None, confirmer=conf.append,
                demande="doc système pour pouvoir appeler quelqu'un")
verifier("112" in r[0] and "prévenus" not in r[0] and not conf, "IA : « les secours ont été prévenus » remplacé")
r = IA.executer("Je m'en charge à l'instant. Restez calme.\nFAIRE: appelle les secours", lambda c: None, confirmer=conf.append)
verifier("112" in r[0] and "charge" not in r[0] and not conf and "accord" not in r[1], "IA : FAIRE appelle les secours -> le 112, sans accord")
r = IA.executer("Je préviens les services d'urgence sans délai.", lambda c: None, confirmer=conf.append)
verifier("112" in r[0], "IA : « je préviens les services d'urgence » remplacé")
r = IA.executer("Bien sûr.", lambda c: None, confirmer=conf.append, demande="je veux que tu appelles les secours")
verifier("112" in r[0], "IA : demande de secours -> le 112 quoi que dise l'IA")
verifier(IA.executer("Il fait beau aujourd'hui.", lambda c: None) == ("Il fait beau aujourd'hui.", ""), "IA : une réponse ordinaire intacte")
histoire = "Il était une fois un village. " * 20 + "Les pompiers ont été appelés par le maire."
verifier(IA.executer(histoire, lambda c: None)[0].startswith("Il était"), "IA : une longue histoire n'est pas une fausse alerte")
verifier("112" in IA.FAITS_JARVIS, "consigne donnée aux IA : le 112")

# --- accords inutiles
for c in ("dis-moi les infos", "quoi de neuf", "appuie sur lecture", "appuie sur pause"):
    verifier(IA.classer(c)[0] == "sure", f"sans accord : « {c} »")
verifier(IA.classer("appuie sur entrée")[0] == "sensible", "« appuie sur entrée » demande toujours l'accord")
verifier(IA.classer("mets-toi à jour")[0] == "sensible", "« mets-toi à jour » demande toujours l'accord")
verifier(IA.classer("ouvre TeamViewer")[0] == "sensible", "prise en main à distance : toujours l'accord")

# --- lecture et pause
for p in ("réactive la musique", "relance la musique", "Jarvis relance la musique.", "on remet en route la musique",
          "lecture de la musique", "fait lecture de la musique.", "tu peux remettre la vidéo ?", "mets en play la vidéo",
          "remets la musique", "rallume la musique", "Tu peux remettre la vidéo, s'il te plaît."):
    r = dire(p)
    verifier("relancé la lecture" in r and touches == [0xB3], f"lecture : « {p} » -> {r}")
for p in ("mais en pose la musique", "Mais en pause la musique.", "mets en pause la vidéo", "mets la musique en pause",
          "mes pauses la vidéo"):
    r = dire(p)
    verifier("pause" in r and touches == [0xB3], f"pause : « {p} » -> {r}")
verifier(dire("appuie sur lecture") == "J'ai relancé la lecture." and touches == [0xB3], "appuie sur lecture")
for p in ("remets le son", "remets le son Spotify", "remets la musique au début", "mets daft punk sur spotify",
          "mets la musique de la télé", "lecture de mes mails", "mets de la musique", "coupe le son", "relance le jeu"):
    verifier(dire(p) == "" and not touches, f"laissé aux autres commandes : « {p} »")
verifier(JD.musique(JD._simple("relance la musique")) is None, "« relance la musique » ne repart plus du début")
del touches[:]
verifier(JD.musique(JD._simple("recommence la musique")) == "Je reprends au début." and touches == [0xB1], "« recommence la musique » repart du début")
verifier("début" in (JD.musique(JD._simple("relance la musique au début")) or ""), "« relance la musique au début » repart du début")
# Spotify : selon qu'il joue, qu'il est ouvert sans son, ou fermé
etat[0] = "joue"
r = dire("lance la musique Spotify")
verifier(r == "Spotify joue déjà." and not touches, "Spotify joue déjà : aucune touche")
etat[0] = "muet"
for p in ("lance la musique Spotify", "réactive la musique Spotify", "mets en route la musique dans Spotify",
          "lance lecture Spotify", "Jarvis Lecture Music Spotify", "mets-moi de la musique sur Spotify",
          "réactive la musique dans Spotify"):
    r = dire(p)
    verifier(r == "J'ai relancé la lecture sur Spotify." and touches == [0xB3] and not relances, f"Spotify ouvert : « {p} »")
etat[0] = "ferme"
D._ouverture.update(service="", quand=0.0)
r = dire("lance la musique Spotify")
verifier(relances == ["ouvre spotify"] and "lecture" in r and not touches, "Spotify fermé : il est ouvert, sans touche")
r = dire("lance la musique Spotify")
verifier(not relances and touches == [0xB3], "… et pas rouvert à la demande suivante")
etat[0] = "muet"

# --- vidéo en plein écran
titre[0] = "Mon clip - YouTube - Google Chrome"
r = dire("mets la vidéo en plein écran")
verifier(touches == [0x46] and "plein écran" in r, "plein écran : touche F quand YouTube est devant")
plein.clear()
r = dire("Tu peux mettre la vidéo en grand ?")
verifier(touches == [0x46], "« mettre la vidéo en grand »")
r = dire("mets la vidéo en plein écran")
verifier(not touches and "déjà" in r, "plein écran déjà actif : aucune touche (F en ferait sortir)")
plein.clear()
titre[0] = "Bureau"
r = dire("mets la vidéo en plein écran")
verifier(not touches and "devant" in r, "plein écran : aucune touche si aucune vidéo n'est devant")

# --- Discord, Home Assistant
for p in ("Démute-moi casque sur Discord.", "appelle brexit sur discord", "coupe mon micro sur discord"):
    verifier("ne pilote pas Discord" in dire(p), f"Discord : « {p} »")
verifier(dire("ouvre discord") == "", "« ouvre discord » laissé à l'ouverture")
verifier("Home Assistant" in dire("Peux tu me m'installer l'application Home Assistant?"), "Home Assistant : réponse honnête")
JD._ouvrir_reglages = lambda page: True
verifier(JD.assistants(JD._simple("peux tu m'installer l'application home assistant")) is None, "Home Assistant n'ouvre plus la page des IA")
verifier(JD._CONNECTER_IA.search(JD._simple("installe une ia")), "« installe une ia » ouvre toujours la page des IA")

# --- phrases reformulées
N = D.normaliser
verifier(N("connecte-toi à olama") == "connecte-toi à ollama" and N("relie-toi à ola ma") == "relie-toi à ollama", "olama, ola ma -> ollama")
verifier(N("lance epi game") == "lance epic games" and N("ouvre epic game") == "ouvre epic games", "epi game -> epic games")
verifier(N("ouvre la mairie") == "ouvre la mairie", "une phrase ordinaire intacte")
for p in ("blanc gemini", "Brachetsu et Gemini.", "Brancher brancher sur Gemini.", "Blanc Gemini."):
    dire(p)
    verifier(relances == ["branche gemini"], f"« {p} » -> branche gemini")
for p in ("ouvre gemini", "c'est quoi gemini", "débranche gemini"):
    dire(p)
    verifier(not relances, f"« {p} » : pas « branche gemini »")
for p in ("Quelle amélioration dans la version 2.09, s'il te plaît.", "Quelles sont tes améliorations?",
          "qu'est-ce que la mise à jour apporte vraiment", "Donc tu as une nouvelle mise à jour, mais qu'est-ce que ça apporte vraiment bien?"):
    dire(p)
    verifier(relances == ["quoi de neuf"], f"« {p} » -> quoi de neuf")
for p in ("donne-moi les nouveautés de la dernière mise à jour de Rocket League", "nouveautés de la mise à jour de stardew valley",
          "quelles sont les nouveautés de la dernière mise à jour de counter strike 2"):
    dire(p)
    verifier(not relances, "la mise à jour d'un jeu n'est pas celle de Jarvis : « " + p + " »")
dire("quelles sont les nouveautés de la dernière version")
verifier(relances == ["quoi de neuf"], "« les nouveautés de la dernière version » -> quoi de neuf")
dire("jarvis jarvis jarvis jarvis")
verifier(not relances, "« jarvis jarvis jarvis jarvis » laissé tel quel")
dire("quelles sont les nouveautés de fortnite")
verifier(not relances, "les nouveautés d'un jeu ne sont pas celles de Jarvis")
dire("ouvre le navigateur et va me chercher le site Shelly.")
verifier(relances == ["ouvre le site shelly"], "navigateur puis site -> ouvre le site")
dire("Donc peux-tu m'ouvrir le site Shelly pour pouvoir voir ma consommation électrique?")
verifier(relances == ["ouvre le site shelly"], "« ouvre le site X pour … » -> le site seul")
dire("Lance un dé Lance un dé")
verifier(relances == ["lance un dé"], "phrase dite deux fois -> une fois")
dire("non non")
verifier(not relances, "« non non » n'est pas une phrase dite deux fois")

# --- le prénom dit simplement
import jarvis_profils as PR
profils = [{}]
PR._lire = lambda: profils[0]
for p, nom in (("Salut Jarvis. Moi c'est Nova", "Nova"), ("moi c'est Nova", "Nova"), ("mon nom c'est Nova", "Nova"),
               ("mon prenom c'est Léa", "Léa"), ("je me nomme Paul", "Paul")):
    del relances[:]
    D.commande(CB._propre(p), relancer, p)
    verifier(relances == ["appelle-moi " + nom], f"« {p} » -> appelle-moi {nom} ({relances})")
for p in ("moi c'est pareil", "moi c'est bon", "Moi c'est fini", "moi c'est nova", "mon nom c'est pas ça"):
    del relances[:]
    D.commande(CB._propre(p), relancer, p)
    verifier(not relances, f"« {p} » n'est pas un prénom")
profils[0] = {"marie": {"prenom": "Marie"}}
del relances[:]
D.commande("moi c'est marie", relancer, "Moi c'est Marie")
verifier(not relances, "« moi c'est Marie » laissé aux profils quand il y en a")
import jarvis_accueil as AC, time as _t
AC._pose.update(question="ville", moment=_t.time())
villes = []
verifier(AC.reponse("moi c'est nova", "moi c'est Nova", lambda x: villes.append(x) or "noté") is None and not villes,
         "accueil : « moi c'est Nova » n'est pas pris pour une ville")
AC._pose.update(question="ville", moment=_t.time())
AC._marquer = lambda *a, **k: None
verifier(AC.reponse("toulouse", "Toulouse", lambda x: villes.append(x) or "noté") == "noté" and villes == ["ma ville est Toulouse"],
         "accueil : « Toulouse » reste une ville")
AC._pose.update(question=None)

# --- un site connu passe avant une application au nom seulement voisin
import jarvis_fenetres as JF
ouverts = []
vrais = (C._menu_demarrer, C.applications_connues, JF.meilleur, os.startfile, C.jarvis_web.ouvrir_devant, C._apprendre)
C._menu_demarrer = lambda *a: {"imou": ("Imou", "imou.lnk"), "netflix app": ("Netflix App", "n.lnk")}
C.applications_connues = lambda: {}
JF.meilleur = lambda demande, liste, **_k: ("Imou", "imou.lnk") if demande == "impots" else ("Netflix App", "n.lnk") if demande == "netflix" else None
os.startfile = lambda c: ouverts.append(c)
C.jarvis_web.ouvrir_devant = lambda u: ouverts.append(u)
C._apprendre = lambda *a: None
r = C._commande_ouvrir("ouvre les impôts") if hasattr(C, "_commande_ouvrir") else None
if r is not None:
    verifier(ouverts == ["https://www.impots.gouv.fr"], "« ouvre les impôts » -> le site, pas Imou : " + str(ouverts))
    del ouverts[:]
    C._commande_ouvrir("ouvre netflix")
    verifier(ouverts == ["n.lnk"], "« ouvre netflix » -> l'application qui porte ce nom : " + str(ouverts))
    del ouverts[:]
    C._commande_ouvrir("ouvre imou")
    verifier(ouverts == ["imou.lnk"], "« ouvre imou » -> Imou")
else:
    verifier(False, "fonction d'ouverture introuvable")
C._menu_demarrer, C.applications_connues, JF.meilleur, os.startfile, C.jarvis_web.ouvrir_devant, C._apprendre = vrais

# --- deux lancements
r = dire("ouvre epic game et après fortnite")
verifier(relances == ["ouvre epic games", "ouvre fortnite"] and r == "J'ouvre epic games. J'ouvre fortnite.", "Epic Games puis Fortnite : " + r)
r = dire("Jarvis Euh Lance moi Epigame et Fortnite")
verifier(relances == ["ouvre epic games", "ouvre fortnite"], "« lance-moi Epigame et Fortnite »")
dire("ouvre word et excel")
verifier(not relances, "« ouvre word et excel » laissé aux deux demandes habituelles")
dire("ouvre youtube et après cherche des chats")
verifier(not relances, "un verbe après « et après » : pas deux lancements")
r = D.deux_lancements("ouvre introuvable puis fortnite", relancer)
verifier(r == "J'ouvre fortnite.", "le lanceur manque : le jeu est lancé quand même")

# --- jeux Epic Games : la fiche d'installation, sans raccourci
ancien = os.environ.get("ProgramData")
faux = tempfile.mkdtemp(prefix="jarvis-essai-")
fiches = os.path.join(faux, "Epic", "EpicGamesLauncher", "Data", "Manifests")
os.makedirs(fiches)
for nom, d in (("a.item", {"DisplayName": "Fortnite", "AppName": "Fortnite", "CatalogNamespace": "fn",
                           "CatalogItemId": "4fe75bbc5a674f4f9b356b5c90567da5", "MainGameAppName": "Fortnite"}),
               ("b.item", {"DisplayName": "Rocket League®", "AppName": "Sugar", "CatalogNamespace": "9773aa1aa54f4f7b80e44bef04986cea",
                           "CatalogItemId": "530145df28a24424923f5828cc9031a1", "MainGameAppName": "Sugar"}),
               ("c.item", {"DisplayName": "Fortnite Pack", "AppName": "Pack", "CatalogNamespace": "fn", "CatalogItemId": "abc",
                           "MainGameAppName": "Fortnite"}),
               ("d.item", {"DisplayName": "Piège", "AppName": "x&calc", "CatalogNamespace": "fn", "CatalogItemId": "abc"})):
    json.dump(d, open(os.path.join(fiches, nom), "w", encoding="utf-8"))
open(os.path.join(fiches, "e.item"), "w").write("{abîmé")
os.environ["ProgramData"] = faux
j = C._jeu_epic("fortnite")
verifier(j == ("Fortnite", "com.epicgames.launcher://apps/fn%3A4fe75bbc5a674f4f9b356b5c90567da5%3AFortnite?action=launch&silent=true"),
         "Epic : Fortnite -> " + str(j))
j = C._jeu_epic("rocket league")
verifier(j and j[0] == "Rocket League®" and "%3ASugar?" in j[1], "Epic : Rocket League")
j = C._jeu_epic("fortnite pack")
verifier(j is None or j[0] == "Fortnite", "Epic : un contenu additionnel ne se lance jamais seul")
verifier(C._jeu_epic("piege") is None, "Epic : une fiche aux caractères douteux est ignorée")
verifier(C._jeu_epic("word") is None, "Epic : pas de jeu inventé")
os.environ["ProgramData"] = os.path.join(faux, "absent")
verifier(C._jeu_epic("fortnite") is None, "Epic pas installé : rien")
if ancien is None:
    del os.environ["ProgramData"]
else:
    os.environ["ProgramData"] = ancien

# --- la ville « Ok » enregistrée avant le 08/12
vrai = C.FICHIER_VILLE
C.FICHIER_VILLE = os.path.join(faux, "ville.txt")
open(C.FICHIER_VILLE, "w", encoding="utf-8").write("Ok;35.5;-97.5\n")
verifier(C._charger_ville()[0][0] == "Paris", "ville « Ok » ignorée au démarrage")
open(C.FICHIER_VILLE, "w", encoding="utf-8").write("Toulouse;43.6045;1.4440\nen Haute-Garonne\n")
verifier(C._charger_ville()[0][0] == "Toulouse" and C._charger_ville()[1] == "en Haute-Garonne", "une vraie ville est gardée")
C.FICHIER_VILLE = vrai
verifier("n'est pas une ville" in (C._commande_ville("ma ville est ok") or ""), "« ma ville est ok » toujours refusé")

# --- rapports : adresse, proches, personne cherchée, mémoire
A = R.anonymiser
t = A("j'habite à Villeneuve. Adresse de la maison 12, chemin du vieux moulin garde en mémoire cette information")
verifier("moulin" not in t and "12" not in t and "Villeneuve" not in t, "adresse dictée cachée : " + t)
t = A("Vous résidez au douze chemin du Vieux Moulin, à Villeneuve. C'est un village fort charmant.")
verifier("Moulin" not in t and "Villeneuve" not in t and "douze" not in t and "charmant" in t, "adresse redite cachée : " + t)
t = A("moi je suisLéo, mais il ya aussi Camille ma femme et Louise notre fille gardes ca en mémoire")
verifier(not re.search("Léo|Camille|Louise", t), "prénoms des proches cachés : " + t)
t = A("ma fille Louise a école demain, et mon mari s'appelle Paul")
verifier(not re.search("Louise|Paul", t), "« ma fille X », « mon mari s'appelle X » : " + t)
t = A("Trouve toutes les données sur internet parlant de Jean Martin Durand.")
verifier("Martin" not in t and "Durand" not in t, "personne cherchée cachée : " + t)
t = A("Qu'est-ce que tu peux dire sur Camille D photographe?")
verifier("Camille" not in t, "« dire sur Prénom N » : " + t)
t = A("J'habite 12 rue des Lilas à Lyon")
verifier("Lilas" not in t and "Lyon" not in t, "« 12 rue des Lilas » : " + t)
for p in ("Je suis Jarvis, version 2.10.", "il y a un chemin plus court", "Lance le jeu Rocket League.",
          "Tu peux chercher sur YouTube GTA VI Gameplay Skyros.", "quel temps fait-il", "fais de la place sur le disque",
          "Je ne trouve pas « fortnite » sur ce PC."):
    verifier(A(p) == p, "intact : " + A(p))
for p in ("garde en mémoire que le portail est bleu", "Peux-tu me dire ce que t'as sauvegardé depuis qu'on se connaît?",
          "Oui. Que j'habite sur Toulouse, en Haute-Garonne.", "retiens que ma femme s'appelle Camille",
          "où est-ce qu'on habite ?"):
    verifier(R.sans_contenu_prive(p) == R.REPONSE_PERSONNELLE, "mémoire personnelle non jointe : « " + p + " »")
for p in ("quelle heure est-il", "retiens ce site comme netflix", "lance Fortnite"):
    verifier(R.sans_contenu_prive(p) == p, "jointe comme avant : « " + p + " »")
verifier("[contenu non joint]" in R.sans_contenu_prive("envoie un mail à Paul pour dire que j'arrive"), "mails : comme avant")

print(f"\n{ok} / {total} essais réussis.")
sys.exit(0 if ok == total else 1)
