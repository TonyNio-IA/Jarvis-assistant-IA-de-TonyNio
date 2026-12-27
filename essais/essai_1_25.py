# -*- coding: utf-8 -*-
"""Essai 1.25 : informations du quotidien (jarvis_infos), par le circuit complet des commandes instantanées.
Réglages réels intacts : fichier temporaire, ville de test (Toulouse). Affiche ÉCHEC en cas de problème."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import os, re, sys, tempfile
sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
import jarvis_infos as _ji, shutil as _sh   # jamais le vrai infos.json (son cache est réécrit quand il est périmé)
_copie = os.path.join(tempfile.mkdtemp(), "infos.json")
_ji.FICHIER = _copie
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import jarvis_infos as i
import jarvis_commandes as c

i.FICHIER = _copie
# Dates relatives et réponses fictives. Les services réels restent disponibles uniquement sur demande.
if "--avec-services-reels" not in sys.argv:
    import datetime
    def reponse_publique(url):
        jour = datetime.date.today()
        if url.startswith(i.URL_VACANCES):
            return {"results":[{"description":"Vacances d'hiver","population":"Élèves",
                               "start_date":(jour+datetime.timedelta(days=6)).isoformat(),
                               "end_date":(jour+datetime.timedelta(days=22)).isoformat()}]}
        if url.startswith(i.URL_FERIES.split("{")[0]):
            return {(jour+datetime.timedelta(days=9)).isoformat():"Fête nationale"}
        if url.startswith(i.URL_CARBURANTS.split("{")[0]):
            # Prix frais et distincts pour tester le choix du moins cher, y compris pour l'essence.
            return {"results":[dict({"ville": "Toulouse", "adresse": adresse},
                **{nom+"_prix": prix for nom in i._NOMS_CARBURANTS},
                **{nom+"_maj": jour.isoformat() for nom in i._NOMS_CARBURANTS})
                for adresse, prix in (("Station des Lilas", 1.99), ("Station des Roses", 1.72))]}
        if url.startswith(i.URL_EPHEMERIDE.split("{")[0]):
            return {"selected":[{"year":1789, "text":"Prise de la Bastille à Paris."}]}
        raise AssertionError("Requête inattendue dans l'essai")
    i._json = reponse_publique
i._ville = lambda: ("Toulouse", 43.6045, 1.4442)
i._departement = lambda: "31"
erreurs = 0


def verifie(phrase, attendu):
    """attendu : motif que la réponse doit contenir, ou None si la demande ne doit PAS être prise par jarvis_infos."""
    global erreurs
    reponse = c.commande_instantanee([phrase]) if attendu else i.commande(c._propre(phrase))
    ok = (reponse is not None and re.search(attendu, reponse)) if attendu else reponse is None
    if not ok:
        erreurs += 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » -> {reponse}")


verifie("Jarvis, quelle poubelle je sors ce soir ?", r"ne connais pas encore")
verifie("la poubelle jaune passe le mercredi des semaines paires", r"C'est noté : la poubelle jaune")
verifie("les ordures ménagères passent le lundi et le jeudi", r"C'est noté : les ordures")
verifie("le verre c'est le premier vendredi du mois", r"premier vendredi du mois")
verifie("c'est quand la poubelle jaune ?", r"poubelle jaune : prochain ramassage mercredi")
verifie("quelle poubelle je sors ce soir", r"(Ce soir|Aujourd'hui|Rien à sortir)")
verifie("quels sont les jours de ramassage ?", r"Voici ce que je connais")
verifie("oublie la poubelle jaune", r"C'est oublié")
verifie("c'est quand les prochaines vacances ?", r"vacances")
verifie("on est en vacances ?", r"vacances")
verifie("c'est quand la rentrée ?", r"rentrée")
verifie("c'est quand le prochain jour férié ?", r"Le prochain jour férié")
verifie("est-ce que demain est férié ?", r"férié")
verifie("combien coûte le gazole ?", r"gazole le moins cher|aucune station|Aucune station|n'arrive pas")
verifie("quel est le prix de l'essence ?", r"moins cher|Aucune station|n'arrive pas")
if "--avec-services-reels" not in sys.argv:
    verifie("quel est le prix de l'essence ?", r"moins cher.*1 euro 72.*roses")
verifie("l'éphéméride", r"Wikipédia|n'arrive pas|pas d'histoire")
verifie("qu'est-ce qui s'est passé un 14 juillet ?", r"14 juillet|n'arrive pas")
for phrase in ["quelle heure est-il", "mets un minuteur de 10 minutes", "quel temps fait-il demain",
               "ajoute du pain à la liste", "j'aimerais partir en vacances en Espagne", "combien font 15 % de 80",
               "note que je dois appeler le garage", "quel est le prix d'une baguette ?", "c'est quoi un jour férié ?",
               "rappelle-moi de sortir la poubelle à 20 heures", "retiens que j'aime les crêpes",
               "quand est l'anniversaire de Marie ?", "c'est quand le dentiste ?"]:
    verifie(phrase, None)
os.remove(i.FICHIER)

# ----- Rappels répétés et rappels un jour précis (fichier de rappels temporaire) -----
import datetime, json, time
c.FICHIER_RAPPELS = os.path.join(tempfile.gettempdir(), "jarvis_rappels_essai.json")
if os.path.exists(c.FICHIER_RAPPELS):
    os.remove(c.FICHIER_RAPPELS)


def rappel(phrase, attendu, jours=None, texte=None):
    global erreurs
    avant = len(c._lire_rappels())
    reponse = c.commande_instantanee([phrase])
    rappels = c._lire_rappels()
    nouveau = rappels[-1] if len(rappels) > avant else {}
    ok = reponse is not None and re.search(attendu, reponse)
    if ok and jours is not None:
        q = datetime.datetime.fromtimestamp(nouveau.get("quand", 0))
        ok = (nouveau.get("repete") == jours if isinstance(jours, list) else q.weekday() == jours and not nouveau.get("repete"))
    if ok and texte is not None:
        ok = nouveau.get("message") == texte
    if not ok:
        erreurs += 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » -> {reponse} | {nouveau.get('message')} {nouveau.get('repete')}")


rappel("rappelle-moi de sortir les poubelles tous les lundis à 20 heures", r"tous les lundis à 20 heures",
       [0], "Rappel : sortir les poubelles.")
rappel("rappelle-moi tous les jours à 8 heures de prendre mes vitamines", r"tous les jours à 8 heures",
       list(range(7)), "Rappel : prendre mes vitamines.")
rappel("réveille-moi à 7 heures en semaine", r"du lundi au vendredi à 7 heures", list(range(5)))
rappel("rappelle-moi le week-end à 10 heures d'arroser les plantes", r"le week-end à 10 heures", [5, 6],
       "Rappel : arroser les plantes.")
rappel("rappelle-moi les mardis et jeudis à 18 heures d'aller au sport", r"tous les mardis et jeudis", [1, 3],
       "Rappel : aller au sport.")
rappel("rappelle-moi samedi à 9 heures d'appeler le garage", r"je (?:te|vous) préviendrai", 5, "Rappel : appeler le garage.")
rappel("rappelle-moi demain à 14 heures d'appeler maman", r"demain à 14 heures", None, "Rappel : appeler maman.")
liste = c.commande_instantanee(["quels sont mes rappels ?"])
ok = bool(liste and "du lundi au vendredi" in liste and "tous les jours" in liste)
erreurs += 0 if ok else 1
print(("OK   " if ok else "ÉCHEC ") + f"liste -> {liste}")
# un rappel répété qui sonne est reprogrammé une semaine plus tard, pas supprimé
r = dict(c._lire_rappels()[0])
q = time.localtime(r["quand"])
suivant = c._prochaine_fois(r["repete"], q.tm_hour, q.tm_min, r["quand"] + 1)
ok = abs(suivant - r["quand"] - 7 * 86400) < 2 * 3600
erreurs += 0 if ok else 1
print(("OK   " if ok else "ÉCHEC ") + "reprogrammation d'un rappel du lundi : une semaine plus tard")
print(("OK   " if c.commande_instantanee(["annule tous mes rappels"]) else "ÉCHEC ") + "annulation")
os.remove(c.FICHIER_RAPPELS)

# ----- Façon de parler par profil (fichier temporaire) -----
import jarvis_personnalite as p
p.FICHIER = os.path.join(tempfile.gettempdir(), "jarvis_personnalite_essai.json")
if os.path.exists(p.FICHIER):
    os.remove(p.FICHIER)
for phrase, attendu, consigne in [
        ("comment tu me parles ?", r"style habituel|majordome", r"^$"),
        ("réponds-moi plus brièvement", r"plus bref", r"très courtes"),
        ("sois plus drôle", r"fantaisie", r"Façon de parler"),
        ("vouvoie-moi", r"vouvoierai", r"Vouvoie-la"),
        ("quel est ton style avec moi ?", r"réponses courtes.*humour.*vouvoiement", r"Vouvoie-la"),
        ("donne-moi des réponses plus détaillées", r"détaillées", r"plus détaillées"),
        ("sois plus sérieux", r"sérieux", r"ton sérieux"),
        ("reprends ton style normal", r"style habituel", r"^$")]:
    reponse = c.commande_instantanee([phrase])
    ok = bool(reponse and re.search(attendu, reponse) and re.search(consigne, p.consigne()))
    erreurs += 0 if ok else 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » -> {reponse} | consigne : {p.consigne()[:90]}")
for phrase in ["parle plus vite", "parle moins fort", "raconte-moi une blague", "c'est quoi l'humour anglais ?",
               "fais une réponse courte à ce mail", "quelle heure est-il"]:
    ok = p.commande(c._propre(phrase)) is None
    erreurs += 0 if ok else 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » n'est pas pris par la personnalité")
if os.path.exists(p.FICHIER):
    os.remove(p.FICHIER)

# ----- Tâches de fond (Claude simulé : aucun quota consommé) -----
import jarvis_taches as tf
import jarvis_local as _jl; _jl._claude_installe = lambda: True      # Claude simulé : sans IA branchée, la recherche approfondie est refusée (2.23)
annonces = []
tf.configurer("claude.exe", "sonnet", "WebSearch,WebFetch", "auto", [], _RACINE,
              lambda texte, erreur: annonces.append((texte, erreur)))
tf._executer = lambda tache: (time.sleep(0.5), (f"Résultat pour : {tache}", False))[1]
for phrase, attendu in [
        ("où en est ma recherche ?", r"Aucune tâche de fond"),
        ("Jarvis, en tâche de fond, compare les trois meilleurs aspirateurs robots, préviens-moi quand c'est prêt",
         r"C'est parti"),
        ("où en est ma recherche ?", r"J'y travaille encore"),
        ("fais une recherche approfondie sur les voitures électriques", r"C'est parti"),
        ("fais une recherche approfondie sur les trains de nuit", r"déjà sur deux tâches de fond")]:
    reponse = tf.commande([phrase])
    ok = bool(reponse and re.search(attendu, reponse))
    erreurs += 0 if ok else 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » -> {reponse}")
time.sleep(1.2)
ok = annonces == [("Ta tâche de fond est prête, à propos de « compare les trois meilleurs aspirateurs robots » . "
                   "Résultat pour : compare les trois meilleurs aspirateurs robots", False)] or (
    any("Résultat pour : compare les trois meilleurs aspirateurs robots" in x[0] for x in annonces))
erreurs += 0 if ok else 1
print(("OK   " if ok else "ÉCHEC ") + f"annonce : {annonces}")
ok = tf.commande(["prends ton temps et trouve-moi des idées de sorties"], enfant=True).startswith("Les tâches de fond ne sont pas")
erreurs += 0 if ok else 1
print(("OK   " if ok else "ÉCHEC ") + "refus en mode enfant")
for phrase in ["cherche des aspirateurs sur amazon", "quelle heure est-il", "lance une recherche sur youtube",
               "annule le minuteur", "mets la vidéo en arrière-plan", "en arrière-plan mets de la musique",
               "passe chrome en arrière-plan", "joue la musique en tâche de fond"]:
    ok = tf.commande([phrase]) is None
    erreurs += 0 if ok else 1
    print(("OK   " if ok else "ÉCHEC ") + f"« {phrase} » n'est pas une tâche de fond")
print(f"erreurs : {erreurs}")
sys.exit(1 if erreurs else 0)
