# -*- coding: utf-8 -*-
"""2.14 point 1 (16/12/2026) : la nature de la phrase (jarvis_nature), dans le bac à sable (rien n'est fait sur le PC).
- une négation (« n'éteins pas… », « ne pas couper… ») : aucune action et aucune demande de confirmation ;
- « sais-tu… ? » : une explication, aucune action ; le « oui » qui suit fait l'action, avec les confirmations habituelles ;
- « pourquoi as-tu… ? » : aucune action, réponse tirée de l'historique ;
- « peux-tu… ? » et les ordres normaux : toujours faits ; un mail en cours de dictée n'est pas touché."""
import os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
c = b.c
import jarvis_nature, jarvis_tele, jarvis_mails

notes = []
jarvis_tele.associe = lambda: True
jarvis_tele.executer = lambda actions, tele=None: (notes.extend(f"télé : {a}={v}" for a, v in actions), (True, ""))[1]
c._corbeille = lambda: (3, 5_000_000)
ok = []
CONFIRMATION = re.compile(r"dites? oui pour confirmer|vraiment", re.I)


def dire(phrase):
    del b.bloque[:]
    del notes[:]
    r = c.commande_instantanee([phrase], annoncer=lambda *a, **k: None)
    time.sleep(0.3)
    lecture = re.compile(r"^programme : powershell\.exe -NoProfile -NonInteractive -Command \[Console\]::OutputEncoding")
    return r, [a for a in list(b.bloque) + list(notes)       # simples lectures : liste des applis, page Internet (météo)
               if not lecture.match(str(a)) and not str(a).startswith("internet :")]


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + " " + texte)


# 1. négations sur toutes les familles de commandes : ni action, ni confirmation
for phrase in ("N'éteins pas la télé", "Surtout n'éteins pas la télé", "N'allume pas la télé", "Ne monte pas le son de la télé",
               "Ne baisse pas le son", "Ne coupe pas le son", "N'ouvre pas Chrome", "Ne ferme pas Chrome",
               "N'éteins pas l'ordinateur", "Ne redémarre pas l'ordinateur", "Ne mets pas l'ordinateur en veille",
               "Ne verrouille pas l'écran", "Ne vide pas la corbeille", "N'ouvre pas le dossier Documents",
               "Ne supprime pas le fichier rapport.txt", "N'envoie pas de mail à Paul", "N'allume pas la PS5",
               "N'éteins pas l'Apple TV", "N'imprime pas le document", "Ne lance pas la musique", "Ne mets pas de minuteur",
               "Jarvis, ne coupe pas le son", "Non, ne ferme pas Chrome", "Ne pas éteindre la télé",
               "N'éteignez pas l'ordinateur", "Ne me mets pas de minuteur", "Attends, n'ouvre pas Chrome !"):
    c._attente = None
    r, actions = dire(phrase)
    verifier(not actions and not CONFIRMATION.search(str(r or "")) and not c.confirmation_en_attente(),
             f"(rien) « {phrase} » -> {str(r)[:60]} {actions[:2]}")
c._attente = None

# 2. « … mais <autre chose> » : seule l'autre chose est faite
r, actions = dire("N'éteins pas la télé mais baisse le son")
verifier(any(a.startswith("son : volume") for a in actions) and not any("télé" in a for a in actions),
         f"« N'éteins pas la télé mais baisse le son » -> {str(r)[:70]} {actions[:3]}")

# 3. questions de capacité : rien n'est fait ; le « oui » qui suit le fait
for phrase in ("Sais-tu éteindre la télé ?", "Est-ce que tu sais éteindre la télé ?", "Sais-tu ouvrir Chrome ?",
               "Es-tu capable d'ouvrir Chrome ?", "Sais-tu vider la corbeille ?", "Savez-vous couper le son ?",
               "Sais-tu éteindre l'ordinateur ?", "Tu sais allumer la PS5 ?"):
    c._attente = None
    r, actions = dire(phrase)
    verifier(not actions and re.search(r"je sais|pas certain", str(r or "")) and not CONFIRMATION.search(str(r or "")),
             f"(expliquer) « {phrase} » -> {str(r)[:70]} {actions[:2]}")
c._attente = None
r1, a1 = dire("Sais-tu ouvrir Chrome ?")
r2, a2 = dire("oui")
verifier(not a1 and any("chrome.exe" in a for a in a2), f"« Sais-tu ouvrir Chrome ? » puis « oui » -> {str(r2)[:50]} {a2[:2]}")
c._attente = None
r1, a1 = dire("Sais-tu éteindre la télé ?")
r2, a2 = dire("non")
verifier(not a1 and not a2, f"« Sais-tu éteindre la télé ? » puis « non » : rien -> {str(r2)[:50]}")
c._attente = None
r1, a1 = dire("Sais-tu éteindre l'ordinateur ?")
r2, a2 = dire("oui")           # la confirmation habituelle reste : on redemande, rien n'est éteint
verifier(not a1 and not a2 and CONFIRMATION.search(str(r2 or "")),
         f"« Sais-tu éteindre l'ordinateur ? » puis « oui » : la confirmation habituelle reste -> {str(r2)[:60]}")
c._attente = None

# 4. « pourquoi as-tu… ? » : jamais d'action ; réponse tirée de l'historique
for phrase in ("Pourquoi as-tu éteint la télé ?", "Pourquoi tu as baissé le son ?", "Pourquoi as-tu ouvert Chrome ?",
               "Pourquoi as-tu éteint l'ordinateur ?", "Pourquoi as-tu vidé la corbeille ?", "Pourquoi t'as fermé Chrome ?"):
    c._attente = None
    r, actions = dire(phrase)
    verifier(not actions and not CONFIRMATION.search(str(r or "")) and r,
             f"(rien) « {phrase} » -> {str(r)[:70]}")
maintenant = time.time()
historique = [(maintenant - 30, "local", "", "ouvre chrome -> Je ne trouve pas Chrome sur ce PC.", "fait"),
              (maintenant - 40, "local", "", "éteins l'ordinateur -> Tu veux vraiment éteindre l'ordinateur ? Dis oui pour confirmer.", "fait"),
              (maintenant - 50, "local", "", "coupe le son -> Le son est coupé.", "fait"),
              (maintenant - 55, "local", "", "mets un minuteur de 5 minutes -> Je te préviens dans 5 minutes.", "fait"),
              (maintenant - 60, "local", "", "éteins la télé -> J'éteins la télé. Je l'ai lancé, mais je ne peux pas le confirmer.", "fait"),
              (maintenant - 70, "local", "", "ferme firefox -> Je ferme Firefox.", "erreur"),
              (maintenant - 3 * 86400, "local", "", "vide la corbeille -> La corbeille est vidée.", "fait")]


def pourquoi(phrase, actif=None):
    return jarvis_nature.commande(phrase, None, None, lambda n: historique, None, actif) or ""


for phrase, attendu, quoi in (
        ("Pourquoi as-tu coupé le son ?", r"^Parce que tu me l'as demandé à \d\dh\d\d : « coupe le son »", "réussie"),
        ("Pourquoi tu m'as mis un minuteur ?", r"^Parce que tu me l'as demandé", "réussie (participe « mis »)"),
        ("Pourquoi as-tu ouvert Chrome ?", r"ça n'a pas marché.*Je ne l'ai donc pas fait", "demandée mais échouée"),
        ("Pourquoi as-tu fermé Firefox ?", r"ça n'a pas marché", "échec noté dans le résultat"),
        ("Pourquoi as-tu éteint l'ordinateur ?", r"confirmer avant de le faire, rien n'a été fait", "seulement proposée"),
        ("Pourquoi as-tu éteint la télé ?", r"sans pouvoir vérifier", "envoyée, non vérifiable"),
        ("Pourquoi as-tu vidé la corbeille ?", r"^Je n'ai rien noté de tel.*24 heures", "trop ancienne"),
        ("Pourquoi as-tu lancé la musique ?", r"^Je n'ai rien noté de tel", "absente")):
    r = pourquoi(phrase)
    verifier(re.search(attendu, r), f"pourquoi ({quoi}) « {phrase} » -> {r}")
r = pourquoi("Pourquoi as-tu coupé le son ?", lambda: False)
verifier(re.search(r"historique des actions n'est pas activé", r), f"historique désactivé : on ne prétend rien -> {r}")

# 4 bis. pertinence des réponses aux questions de capacité
jarvis_tele.associe = lambda: False
c._attente = None
r, actions = dire("Sais-tu éteindre la télé ?")
verifier(not actions and not c.confirmation_en_attente() and re.search(r"pas encore associée.*associe la télé", str(r)),
         f"télé pas associée : on le dit, sans proposer de le faire -> {r}")
jarvis_tele.associe = lambda: True
for phrase, attendu in (("Sais-tu allumer les lumières ?", r"pas certain"), ("Sais-tu envoyer un message ?", r"pas certain"),
                        ("Sais-tu faire le café ?", None), ("Sais-tu mettre un minuteur ?", r"^Oui, je sais mettre un minuteur"),
                        ("Sais-tu activer le wifi ?", r"^Oui, je sais activer le wifi")):
    r = jarvis_nature.commande(phrase, lambda a: None, lambda p: "X", lambda n: [])
    verifier((r is None) if attendu is None else re.search(attendu, str(r)), f"capacité « {phrase} » -> {r}")

# 4 ter. variantes de négation, abandon, annulation d'une confirmation en attente, « oui » périmé
for phrase in ("Éteins pas la télé", "Ne l'éteins surtout pas", "N'allume jamais la télé", "Je ne veux pas que tu éteignes la télé",
               "Surtout, n'ouvre pas Chrome.", "Non, laisse tomber.", "Coupe pas le son", "Ouvre pas Chrome", "Éteins-la pas",
               "J'ai pas envie que tu fermes Chrome", "Évite d'ouvrir Chrome", "Pas besoin d'allumer la télé",
               "Il ne faut pas éteindre l'ordinateur", "Ne l'ouvre pas du tout", "Pas la peine", "Tant pis"):
    c._attente = None
    r, actions = dire(phrase)
    verifier(not actions and not CONFIRMATION.search(str(r or "")) and not c.confirmation_en_attente(),
             f"(rien) « {phrase} » -> {str(r)[:60]} {actions[:2]}")
for premiere, refus in (("Éteins l'ordinateur", "N'éteins pas l'ordinateur"), ("Éteins l'ordinateur", "Non, laisse tomber"),
                        ("Sais-tu ouvrir Chrome ?", "finalement non"), ("Sais-tu ouvrir Chrome ?", "en fait non merci"),
                        ("Redémarre l'ordinateur", "Ne le redémarre pas")):
    c._attente = None
    dire(premiere)
    r, actions = dire(refus)
    r2, actions2 = dire("oui")
    verifier(not actions and not actions2 and re.search(r"j'annule", str(r)) and not c.confirmation_en_attente(),
             f"« {premiere} » puis « {refus} » puis « oui » : annulé -> {r} / {str(r2)[:40]}")
for premiere, entre in (("Sais-tu ouvrir Chrome ?", "Quelle heure est-il ?"), ("Éteins l'ordinateur", "Coupe le son"),
                        ("Sais-tu ouvrir Chrome ?", "Monte le son")):
    c._attente = None
    dire(premiere)
    dire(entre)
    r, actions = dire("oui")
    verifier(not any(re.search(r"chrome\.exe|shutdown|ExitWindows", a) for a in actions),
             f"« {premiere} », « {entre} », puis « oui » : rien de l'ancienne demande -> {str(r)[:40]} {actions[:2]}")
c._attente = None
dire("Sais-tu ouvrir Chrome ?")
c._attente = (c._attente[0], time.time() - 1) if c._attente else None     # les 20 secondes sont passées
r, actions = dire("oui")
verifier(not any("chrome.exe" in a for a in actions), f"« oui » après expiration : rien -> {str(r)[:40]} {actions[:2]}")
c._attente = None

# 5. les demandes polies et les ordres restent faits
for phrase, attendu in (("Peux-tu éteindre la télé ?", "télé : allumer=False"), ("Tu peux éteindre la télé ?", "télé : allumer=False"),
                        ("Éteins la télé", "télé : allumer=False"), ("Ouvre Chrome", "chrome.exe"),
                        ("Peux-tu ouvrir Chrome ?", "chrome.exe"), ("Coupe le son", "son : coupé")):
    c._attente = None
    r, actions = dire(phrase)
    verifier(any(attendu in a for a in actions), f"(agir) « {phrase} » -> {str(r)[:50]} {actions[:2]}")
c._attente = None
r, actions = dire("Éteins l'ordinateur")
verifier(not actions and CONFIRMATION.search(str(r or "")), f"(confirmation gardée) « Éteins l'ordinateur » -> {str(r)[:60]}")
c._attente = None

# 6. ce qui n'est pas une négation d'ordre ni une question de capacité : pas touché par jarvis_nature
for phrase in ("Ne t'inquiète pas", "Tu sais quelle heure il est ?", "Sais-tu qui a gagné le match ?",
               "Je ne veux pas", "Ce n'est pas grave", "Je n'ai pas éteint la télé", "N'oublie pas mon rendez-vous",
               "Ne t'arrête pas", "Pourquoi le ciel est bleu ?", "Peux-tu éteindre la télé ?"):
    r = jarvis_nature.commande(phrase, lambda a: None, lambda p: "X", lambda n: [])
    verifier(r is None, f"(pas pour jarvis_nature) « {phrase} » -> {r}")

# 6 bis. Les 45 phrases des essais existants que la première version interceptait (suite complète du 16/12/2026 :
# essai_titre_monsieur, essai_disque_166, essai_intentions_1512…), avec la nature et le comportement attendus :
#   laisse     : jarvis_nature ne répond pas, le module habituel s'en occupe (titre, alertes, démarrage, question posée…)
#   regles     : la phrase est donnée aux règles du foyer (jarvis_regles), qui répondent
#   rien       : jarvis_nature répond lui-même, rien n'est fait
#   intentions : « pourquoi tu as… » reste à jarvis_intentions (« pourquoi cette réponse ? »), qui passe avant
N = jarvis_nature
CAS_45 = (
    ("Jarvis, ne lance jamais Fortnite", N.REGLAGE, "regles"), ("Ne lance jamais fortnite", N.REGLAGE, "regles"),
    ("ne lance jamais Fortnite", N.REGLAGE, "regles"), ("ne touche plus jamais à mes fichiers", N.REGLAGE, "regles"),
    ("N'écris jamais qu'une action est faite", N.REGLAGE, "regles"),
    ("n'envoie jamais de message sans me demander", N.REGLE, "regles"),
    ("Jarvis, ne me préviens plus pour le disque", N.REGLAGE, "laisse"), ("ne me préviens plus pour le disque", N.REGLAGE, "laisse"),
    ("ne m'appelle pas monsieur", N.REGLAGE, "laisse"), ("ne m'appelle plus monsieur", N.REGLAGE, "laisse"),
    ("ne m'appelle plus chef", N.REGLAGE, "laisse"), ("ne m'appelle plus comme ça", N.REGLAGE, "laisse"),
    ("ne vous appelle plus", N.REGLAGE, "laisse"), ("ne lance plus Discord au démarrage", N.REGLAGE, "laisse"),
    ("je ne veux plus que tu m'appelles monsieur", N.CONVERSATION, "laisse"),
    ("je veux pas que tu m'appelles monsieur", N.CONVERSATION, "laisse"),
    ("n'envoie plus de son", N.REGLAGE, "regles"), ("ne mets jamais le pc en veille", N.REGLAGE, "regles"),
    ("n'éteins pas le pc", N.INTERDICTION, "rien"), ("ne ferme pas l'ordinateur", N.INTERDICTION, "rien"),
    ("ne change pas", N.REPONSE, "laisse"), ("ne mets pas", N.REPONSE, "laisse"), ("ne mets pas le mode jeu", N.REPONSE, "laisse"),
    ("Non merci", N.REPONSE, "laisse"), ("Non merci.", N.REPONSE, "laisse"), ("non merci", N.REPONSE, "laisse"),
    ("Rien", N.REPONSE, "laisse"), ("rien", N.REPONSE, "laisse"), ("c'est bon", N.REPONSE, "laisse"),
    ("c'est bon merci", N.REPONSE, "laisse"), ("laisse tomber", N.REPONSE, "laisse"), ("non laisse tomber", N.REPONSE, "laisse"),
    ("non attends, pas maintenant", N.REPONSE, "laisse"), ("non, pas maintenant", N.REPONSE, "laisse"),
    ("pas maintenant", N.REPONSE, "laisse"), ("plus tard", N.REPONSE, "laisse"), ("oublie", N.REPONSE, "laisse"),
    ("pourquoi t'as fait ça", N.CONVERSATION, "intentions"),
    ("pourquoi tu as dit que la météo était mauvaise", N.CONVERSATION, "intentions"),
    ("pourquoi tu as dit ça", N.CONVERSATION, "intentions"), ("pourquoi tu as ouvert Chrome", N.CONVERSATION, "intentions"),
    ("pourquoi tu as répondu ça", N.CONVERSATION, "intentions"), ("pourquoi tu m'as répondu ça ?", N.CONVERSATION, "intentions"),
    ("pourquoi tu m’as dit ça", N.CONVERSATION, "intentions"), ("pourquoi vous avez répondu cela", N.CONVERSATION, "intentions"),
)
verifier(len(CAS_45) == 45, f"les 45 cas sont tous là ({len(CAS_45)})")
regles_vues = []
for phrase, nature, comportement in CAS_45:
    r = N.commande(phrase, lambda a: None, lambda p: "X", lambda n: [],
                   lambda p: (regles_vues.append(p), "RÈGLE NOTÉE")[1], lambda: True)
    if comportement == "regles":
        bon = r == "RÈGLE NOTÉE"
    elif comportement == "rien":
        bon = bool(r) and r.startswith("D'accord")
    else:                                    # laisse, intentions : jarvis_nature ne répond pas
        bon = r is None or (comportement == "intentions" and not r.startswith("D'accord"))
    verifier(bon and N.classer(phrase) == nature,
             f"(45 cas) « {phrase} » : {N.classer(phrase)} (attendu {nature}), {comportement} -> {r}")
    c._attente = None
    r2, actions = dire(phrase)                # le parcours complet de Jarvis, dans le bac à sable : jamais d'action
    # « pourquoi tu as… » : jarvis_intentions passe avant ; sans réponse précédente, « … ouvert Chrome » (une action)
    # peut être répondu par l'historique (jarvis_nature) ; « dit / répondu / fait » jamais par jarvis_nature
    # (sans réponse précédente, jarvis_intentions peut laisser passer : « … la météo… » va alors à la météo, comme en 2.13)
    module_ok = (comportement != "intentions" or c.DERNIER_MODULE.get("nom") != "nature" or "ouvert" in phrase)
    verifier(not actions and not (CONFIRMATION.search(str(r2 or "")) and comportement != "laisse") and module_ok,
             f"(45 cas, Jarvis complet) « {phrase} » -> [{c.DERNIER_MODULE.get('nom')}] {str(r2)[:60]} {actions[:2]}")
c._attente = None
for phrase in ("plus tard", "pas maintenant", "non merci", "non, laisse tomber"):     # déjà compris par l'alimentation
    verifier(not N.annule(phrase), f"« {phrase} » pendant une confirmation : laissé à la réponse habituelle")

# 6 ter. « me » et « maintenant » n'empêchent pas une vraie interdiction immédiate
for phrase in ("Ne me lance pas Chrome", "Ne me coupe pas le son", "Ne m'ouvre pas YouTube",
               "Ne redémarre pas mon ordinateur maintenant", "Ne m'éteins pas la télé", "Ne me ferme pas Chrome tout de suite"):
    verifier(N.classer(phrase) == N.INTERDICTION, f"« {phrase} » : {N.classer(phrase)} (attendu interdiction)")
    c._attente = None
    r, actions = dire(phrase)
    verifier(not actions and not c.confirmation_en_attente() and str(r or "").startswith("D'accord"),
             f"(rien) « {phrase} » -> {r} {actions[:2]}")
# règles conditionnelles : laissées aux règles du foyer, jamais exécutées
for phrase in ("Ne mets pas de musique le soir", "N'ouvre pas Chrome quand je joue", "Ne coupe jamais le son si je regarde un film"):
    verifier(N.classer(phrase) == N.REGLE, f"« {phrase} » : {N.classer(phrase)} (attendu règle)")
    c._attente = None
    r, actions = dire(phrase)
    verifier(not actions, f"(règle conditionnelle, rien d'exécuté) « {phrase} » -> {str(r)[:60]} {actions[:2]}")
# annulation pendant une confirmation
for phrase in ("N'éteins pas l'ordinateur", "Ne le redémarre pas", "finalement non", "tant pis"):
    verifier(N.classer(phrase, en_attente=True) == N.ANNULATION, f"« {phrase} » pendant une confirmation : annulation")
c._attente = None

# 7. un mail en cours de dictée : la phrase est le contenu du mail, jarvis_nature ne s'en mêle pas
jarvis_mails._brouillon.update(qui="Paul", adresse="paul@exemple.fr", message="", demande=True, quand=time.time())
verifier(c._dictee_en_cours(), "mail en cours de dictée reconnu")
jarvis_mails._brouillon.update(qui="", adresse="", message="", demande=False, quand=0.0)
verifier(not c._dictee_en_cours(), "plus de dictée après le mail")
c._attente = None
print(f"\n{sum(ok)} / {len(ok)} essais réussis.")
