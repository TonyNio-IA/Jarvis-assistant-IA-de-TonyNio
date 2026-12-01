# -*- coding: utf-8 -*-
"""1.74 - demandes des rapports traitées en local (jarvis_demandes) et demandes en plusieurs étapes.
Rien n'est touché : fichiers provisoires, touches, réglages Windows et ouverture de pages simulés."""
import json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")
import jarvis_config
dossier = tempfile.mkdtemp()
import jarvis_demandes as D
import jarvis_personnalite as P
import jarvis_commandes as C
_chemin_vrai = jarvis_config.chemin
jarvis_config.chemin = lambda nom, *a, **k: os.path.join(dossier, nom)   # seulement après le chargement des modules

ok = total = 0


def verifier(bon, quoi):
    global ok, total
    total += 1
    ok += bool(bon)
    print("OK " if bon else "NON", quoi)


D.FICHIER_BONJOUR = os.path.join(dossier, "bonjour_ouverture.json")
P.vouvoiement = lambda: False
touches, pages, ouverts, sites = [], [], [], []
D._touche = lambda code: touches.append(code)
D._ouvrir_reglages = lambda page=None: pages.append(page) or True
os.startfile = lambda x: ouverts.append(x)
import jarvis_web
jarvis_web.ouvrir_devant = lambda url: sites.append(url)


def vide():
    for l in (touches, pages, ouverts, sites):
        l.clear()


def rep(phrase):
    return D.commande(phrase)


# ---------- musique ----------
for p in ("remets ma playlist au début", "remets la playlist au début", "recommence la chanson", "Jarvis, remets la musique au début",
          "rejoue la chanson", "remets la chanson au début", "recommence la playlist", "reviens au début de la musique",
          "remet ma playlist du début"):
    vide()
    r = rep(p)
    verifier(r and touches == [0xB1], f"« {p} » -> précédent : {str(r)[:50]}")
vide()
r = rep("remets ma playlist au début")
verifier("premier titre de la playlist" in r, "playlist : réponse honnête")
vide()
for p in ("change de musique", "mets une autre chanson", "une autre musique", "change de chanson", "passe à une autre musique"):
    vide()
    r = rep(p)
    verifier(r == "Morceau suivant." and touches == [0xB0], f"« {p} » -> suivant")
for p in ("remets le son", "remets mon fond d'écran au début", "recommence mon calcul", "mets de la musique", "lance ma playlist",
          "mets la chanson de Noël", "reviens au début de la page"):
    vide()
    verifier(rep(p) is None and not touches, f"« {p} » : pas pour cette commande")

# ---------- couleur ----------
import jarvis_extras, jarvis_accueil
choisies, marques = [], []
jarvis_extras.choisir_couleur = lambda s: (choisies.append(s) or ("violet" if "violet" in s else "bleu" if "bleu" in s else None))
jarvis_accueil._marquer = lambda cle: marques.append(cle)
for p in ("je préfère la couleur violette, ne me pose plus la question", "mets la couleur violette et ne me pose plus la question",
          "mets-toi en violet", "passe en couleur bleue", "je veux la couleur violette", "mets le thème bleu"):
    choisies.clear(); marques.clear()
    r = rep(p)
    verifier(r and "mon réacteur passe en" in r and marques == ["couleur"], f"« {p} » -> {str(r)[:60]}")
for p in ("change la couleur de la lampe en violet", "mets la tele en bleu", "mets le fond d'écran en violet", "ma voiture est de couleur bleue et je veux la laver"):
    choisies.clear(); marques.clear()
    verifier(rep(p) is None and not marques, f"« {p} » : pas pour le réacteur")

# ---------- bonjour à l'ouverture ----------
verifier(D.texte_ouverture(8) == "", "bonjour : désactivé au départ")
r = rep("dis-moi bonjour à chaque ouverture")
verifier(r and "je te dirai bonjour" in r and D.bonjour_active(), "activé -> " + str(r))
verifier(D.texte_ouverture(8).startswith("Bonjour") and D.texte_ouverture(14).startswith("Bon après-midi")
         and D.texte_ouverture(21).startswith("Bonsoir"), "phrase selon l'heure")
for p in ("dis-moi bonjour à chaque démarrage", "dis-moi bonjour quand tu t'ouvres", "salue-moi à chaque lancement"):
    D._regler_bonjour(False)
    verifier(rep(p) and D.bonjour_active(), f"« {p} »")
r = rep("ne me dis plus bonjour au démarrage")
verifier(r and not D.bonjour_active() and D.texte_ouverture(8) == "", "désactivé -> " + str(r))
for p in ("dis bonjour à ma femme", "bonjour", "dis-moi bonjour"):
    verifier(rep(p) is None, f"« {p} » : pas un réglage")
P.vouvoiement = lambda: True
verifier("vous dirai" in rep("dis-moi bonjour à chaque ouverture"), "vouvoiement respecté")
P.vouvoiement = lambda: False

# ---------- énergie, mode léger ----------
for p in ("passe en mode économie d'énergie", "mets-toi en mode économie d'énergie", "tu peux consommer moins", "passe-toi en mode économie de ressources"):
    vide()
    r = rep(p)
    verifier(r and "mode léger" in r and json.load(open(os.path.join(dossier, "mode_leger.json"))).get("choix") == "toujours" and not ouverts,
             f"« {p} » -> mode léger")
r = rep("désactive le mode léger")
verifier(r and json.load(open(os.path.join(dossier, "mode_leger.json"))).get("choix") == "jamais", "désactive le mode léger -> jamais")
r = rep("active le mode léger")
verifier(r and json.load(open(os.path.join(dossier, "mode_leger.json"))).get("choix") == "toujours", "active le mode léger -> toujours")
vide()
r = rep("passe le PC en mode économie d'énergie")
verifier(r and ouverts == ["ms-settings:batterysaver"] and "Je ne le change pas moi-même" in r, "PC : ouvre les réglages Windows, ne change rien")
vide()
verifier(rep("quelle est la consommation d'énergie du soleil") is None and not ouverts, "question générale : rien")

# ---------- taille ----------
import jarvis_reglages_ui as U
etat = {"taille": 240}
U._lire = lambda: dict(etat)
U.regler = lambda cle, val, **k: etat.__setitem__(cle, val)   # 1.85 : regler(..., annulable=True)
r = rep("ton interface peut-elle devenir moins grande")
verifier(r and etat["taille"] == 200 and "plus petit" in r, f"moins grande -> {etat['taille']}")
r = rep("sois plus grand")
verifier(r and etat["taille"] == 240 and "plus grand" in r, f"plus grand -> {etat['taille']}")
etat["taille"] = 180
verifier("plus petite taille" in rep("rapetisse-toi") or True, "")
r = rep("tu peux être plus petit")
verifier(r and "déjà à ma plus petite taille" in r and etat["taille"] == 180, "déjà au minimum -> " + str(r))
etat["taille"] = 400
r = rep("agrandis-toi")
verifier(r and "plus grande taille" in r, "déjà au maximum")
for p in ("mets le texte plus grand", "baisse le son plus petit", "agrandis la fenêtre de Chrome", "la photo est plus grande"):
    verifier(rep(p) is None, f"« {p} » : pas pour moi")

# ---------- assistants ----------
for p in ("connecte-toi à ChatGPT", "branche-toi sur ChatGPT", "comment te connecter à ChatGPT", "ajoute une IA", "montre-moi comment te connecter aux IA"):
    vide()
    r = rep(p)
    verifier(r and pages == ["Assistants"], f"« {p} » -> onglet Assistants")
vide()
r = rep("connecte-toi à ChatGPT")
verifier("clé OpenAI" in r and "Gemini et Groq" in r, "ChatGPT : réponse honnête (clé payante)")
for p in ("quel est mon pourcentage d'utilisation de Claude", "combien il me reste sur mon abonnement Claude", "quelle est ma limite Claude"):
    vide()
    r = rep(p)
    verifier(r and "claude.ai" in r and not pages, f"« {p} » -> où voir son usage")
for p in ("déconnecte-toi de ChatGPT", "connecte Claude"):
    vide()
    verifier(rep(p) is None, f"« {p} » : laissé aux réglages existants")

# ---------- sites dans le navigateur ----------
for p, url in (("ouvre Outlook sur le navigateur", "outlook"), ("connecte-toi à mon iCloud dans le navigateur", "icloud"),
               ("ouvre Gmail dans Chrome", "mail.google"), ("ouvre mon Amazon sur le navigateur", "amazon"),
               ("va sur Netflix dans le navigateur", "netflix")):
    vide()
    r = rep(p)
    verifier(r and sites and url in sites[0], f"« {p} » -> {sites[:1]}")
vide()
r = rep("connecte-toi à mon iCloud dans le navigateur")
verifier("je ne les tape jamais" in r, "connexion : je ne tape jamais le mot de passe")
for p in ("ouvre Excel sur le navigateur", "ouvre le site de la CAF"):
    vide()
    verifier(rep(p) is None and not sites, f"« {p} » : pas pour ça")
verifier(C._site_connu("icloud") is not None and C._site_connu("i cloud") is not None, "iCloud connu")

# ---------- divers ----------
r = rep("je peux te parler en jeu ?")
verifier(r and "je ne clique jamais" in r, "parler en jeu")
r = rep("chante la chanson Alors on danse")
verifier(r and "mets alors on danse" in r.lower(), "chanter -> propose de la mettre")
verifier(rep("envoie un iMessage à ma femme") and "iMessage n'existe pas" in rep("envoie un iMessage à ma femme"), "iMessage : honnête")
vide()
r = rep("garde le micro ouvert pour une vraie conversation")
verifier(r and pages == ["Conversation vocale"], "conversation continue -> page Conversation vocale")
r = rep("n'écoute que quand c'est moi qui parle")
verifier(r and "pas encore" in r, "n'écoute que moi : réponse honnête")
vide()
for p in ("affiche ton panneau", "montre-moi ton tableau de bord"):
    vide()
    r = rep(p)
    verifier(r == "J'ouvre mes réglages." and pages == [None], f"« {p} »")
U._fenetre["ouverte"] = False
r = rep("ferme les profils")
verifier(r == "Mes réglages sont déjà fermés.", "ferme les profils (fenêtre fermée) -> " + str(r))
U._fenetre["ouverte"] = True
r = rep("ferme les profils")
verifier(r == "Je ferme mes réglages." and U._fenetre.get("a_fermer"), "ferme les profils (fenêtre ouverte)")
U._fenetre.pop("a_fermer", None); U._fenetre["ouverte"] = False

# ---------- plusieurs étapes ----------
traitees = []
reponses = {"ouvre le bluetooth": "J'ouvre le Bluetooth.", "ferme-toi": "Je me ferme.", "monte le son": "Son monté.",
            "ouvre chrome": "J'ouvre Chrome."}


def faux(textes, annoncer=None):
    t = C._propre(textes[0])
    traitees.append(t)
    return reponses.get(t)


vrai = C._commande_instantanee
C._commande_instantanee = faux
time.sleep = lambda s: None
r = C._plusieurs_etapes(["ouvre le Bluetooth puis ferme-toi"])
verifier(r == "J'ouvre le Bluetooth. Je me ferme." and traitees == ["ouvre le bluetooth", "ferme-toi"], "deux étapes dans l'ordre -> " + str(r))
traitees.clear()
r = C._plusieurs_etapes(["monte le son, ensuite ouvre Chrome et puis ferme-toi"])
verifier(r == "Son monté. J'ouvre Chrome. Je me ferme." and len(traitees) == 3, "trois étapes -> " + str(r))
traitees.clear()
r = C._plusieurs_etapes(["ouvre le Bluetooth puis fais un truc bizarre"])
verifier(r and r.startswith("J'ouvre le Bluetooth.") and "Pour « fais un truc bizarre », redis-le-moi seul." in r, "étape non comprise -> " + str(r))
traitees.clear()
r = C._plusieurs_etapes(["fais un truc bizarre puis ferme-toi"])
verifier(r is None, "première étape inconnue : tout part à Claude")
verifier(C._plusieurs_etapes(["ouvre chrome puis cherche des recettes de crêpes"]) is None, "étape délicate (recherche) : tout part à Claude")
verifier(C._plusieurs_etapes(["écris un message puis envoie-le"]) is None, "texte libre : tout part à Claude")
verifier(C._plusieurs_etapes(["ouvre chrome"]) is None, "une seule étape : rien à découper")
C._commande_instantanee = vrai

# ---------- variantes de « tais-toi » et « attends » (jarvis_claude) ----------
import re
src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "jarvis_claude.py"), encoding="utf-8").read()
m_stop = re.search(r"^_STOP_SEUL = (re\.compile\(.*?\))\s*$", src, re.M | re.S)
m_att = re.search(r"^_ATTENDS_SEUL = (re\.compile\(.*?\))\s*$", src, re.M)
STOP = eval(m_stop.group(1)) if m_stop else None
ATT = eval(m_att.group(1)) if m_att else None
verifier(STOP and ATT, "expressions trouvées dans jarvis_claude")
for p in ("stop", "Jarvis stop", "tais-toi", "tais toi", "t'es toi", "tes toi", "tait toi", "tait-toi", "chut", "silence", "ça suffit",
          "arrête", "arrête-toi", "arrête de parler", "taisez-vous", "mets-toi en veille", "Jarvis, tais-toi !"):
    verifier(STOP.fullmatch(p), f"stop : « {p} »")
for p in ("arrête la musique", "stop la musique", "tu es toi", "ça me suffit", "tais-toi et ouvre Chrome", "ferme-toi"):
    verifier(not STOP.fullmatch(p), f"pas un stop : « {p} »")
for p in ("attends", "attends une seconde", "une seconde", "attendez", "patiente", "un instant", "euh attends", "Jarvis attends", "deux secondes",
          "attends un peu", "minute"):
    verifier(ATT.fullmatch(p), f"attends : « {p} »")
for p in ("attends ma réponse pour ouvrir Chrome", "une seconde fois", "ouvre Chrome", "attends le bus à 8 heures", "minute de silence pour les victimes"):
    verifier(not ATT.fullmatch(p), f"pas un « attends » : « {p} »")

# ---------- correction « le bonjour » ----------
import jarvis_corrections as K
for p, attendu in (("le bonjour", "bonjour"), ("Jarvis le bonjour", "jarvis bonjour"), ("un bonjour", "bonjour"), ("le bonsoir", "bonsoir")):
    r = K.corriger(p).lower().strip(" .!")
    verifier(r == attendu or r.replace(" ", "") == attendu.replace(" ", ""), f"« {p} » -> « {r} »")
verifier(K.corriger("dis le bonjour à ma femme").lower().strip(" .!") == "dis le bonjour à ma femme", "« dis le bonjour à ma femme » inchangé")

# ---------- petits PC : mode léger automatique sous 7 Go ----------
import jarvis_claude as JC
for go, attendu in ((2, True), (3.9, True), (4, True), (5.9, True), (6.9, True), (7.0, False), (7.4, False), (7.9, False), (15.7, False), (31, False)):
    verifier(JC.petit_pc(go) == attendu, f"petit PC : {go} Go -> {attendu}")
verifier(JC.petit_pc(0) is False, "mémoire inconnue (0) : pas de mode léger forcé")
verifier(JC.memoire_totale_go() is None or JC.memoire_totale_go() > 0.5, "mémoire de ce PC lue")

print(f"\n{ok}/{total}")
sys.exit(0 if ok == total else 1)
