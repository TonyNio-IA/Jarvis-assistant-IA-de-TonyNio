# -*- coding: utf-8 -*-
"""2.18, volet « compréhension locale » : essais isolés, sans micro, sans réseau, sans fenêtre réelle, sans donnée personnelle.

- jarvis_nature : « je cherche pour les années 80 et non 50 » n'est plus abandonné (« je laisse la main ») ;
- jarvis_demandes218 : années 80 / fermer les programmes (confirmation) / ouvre ton application / page précédente / micro /
  température ; les commandes habituelles sont REMPLACÉES par un enregistreur (aucune action réelle) ;
- jarvis_contexte (suivi de la météo) : une ville dite seule, « non plutôt à Lyon » ;
- jarvis_memoire : un souvenir qui est une chose à faire est classé « Rappels » (lecture seule, rien n'est écrit).
Les fenêtres, la liste des programmes et la touche « retour » sont simulées : rien n'est jamais fermé ni envoyé au PC."""
import os, sys, tempfile, time, types
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_comprehension_218_")
os.environ.setdefault("JARVIS_JOURNAL_ESSAI", os.path.join(os.environ["JARVIS_DONNEES_ESSAI"], "journal.txt"))
os.environ.setdefault("JARVIS_STYLE_ESSAI", "naturel")
racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, racine)
import jarvis_nature as N
import jarvis_demandes218 as D
import jarvis_comprendre as K
import jarvis_contexte as X
import jarvis_memoire as M

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))


def enregistreur():
    appels = []

    def relancer(phrase):
        appels.append(phrase)
        return "OK : " + phrase
    return appels, relancer


# ------------------------------------------------------------------ 1. nature : « je cherche » est une demande
for phrase in ("Je cherche pour les années 80 et non 50", "je cherche les années 80", "Jarvis, je cherche de la musique des années 80"):
    verifier(N.enonce_sans_ordre(phrase) is None, f"« {phrase} » n'est plus abandonné", str(N.enonce_sans_ordre(phrase)))
    verifier(N.commande(phrase) is None, f"« {phrase} » : aucune négation ni abandon", str(N.commande(phrase)))
for constat in ("Je cherche.", "Je cherche déjà", "Je cherche sur Internet.", "Je cherche les clés moi-même"):
    verifier(N.enonce_sans_ordre(constat) == "D'accord, je laisse la main.",
             "autonomie respectée pour " + constat, str(N.enonce_sans_ordre(constat)))
verifier(N.enonce_sans_ordre("je vais chercher mes clés") == "D'accord, je laisse la main.",
         "« je vais chercher » garde « je laisse la main » (inchangé)", str(N.enonce_sans_ordre("je vais chercher mes clés")))
verifier(N.commande("n'éteins pas la télé") == "D'accord, je ne le fais pas.", "les négations restent faites (« n'éteins pas la télé »)")

# ------------------------------------------------------------------ 2. demandes218 : les années 80
appels, relancer = enregistreur()
r = D.commande("je cherche pour les années 80 et non 50", relancer)
verifier(not appels and "années 80 et pas les années 50" in r and "musique" in r, "correction sans autoriser la lecture", str(r))
for phrase in ("je cherche les années 80", "Je voudrais plutôt les années 1980 et pas 1950", "cherche pour les années 90, non les années 80"):
    appels, relancer = enregistreur()
    r = D.commande(phrase, relancer)
    verifier(not appels and "musique" in r, "aucune lecture implicite", str(r))
appels, relancer = enregistreur()
r = D.commande("je voudrais de la musique des années 80 et pas 50", relancer)
verifier(appels == ["mets de la musique années 80"] and "OK : mets de la musique années 80" in r, "demande musicale explicite", str(r))
appels, relancer = enregistreur()
r = D.commande("je cherche pour les années 80 et non 50", None)
verifier(r and "années 80" in r and ("dis «" in r or "dites «" in r), "sans commandes habituelles : une réponse honnête, rien de lancé", str(r))
for phrase in ("je cherche mes clés", "je cherche une recette de crêpes", "je cherche les années"):
    appels, relancer = enregistreur()
    verifier(D.commande(phrase, relancer) is None and not appels, f"« {phrase} » : pas pour ce module", str(appels))

for phrase in ("ouvre le", "change la couleur du texte", "mets le texte en bleu"):
    appels, relancer = enregistreur()
    r = D.commande(phrase, relancer)
    verifier(r and "?" in r and not appels, "ambiguïté clarifiée sans ouverture", str(r))

# ------------------------------------------------------------------ 3. ouvre ton application
for phrase in ("ouvre ton application", "Ouvre ton appli", "tu peux ouvrir ton application s'il te plaît", "lance ta fenêtre"):
    appels, relancer = enregistreur()
    r = D.commande(phrase, relancer)
    verifier(appels == ["ouvre tes paramètres"] and r and r.startswith("Mon application"), f"« {phrase} » : mes réglages", f"{appels} {r}")
for phrase in ("ouvre ton application de photos", "ouvre chrome", "ouvre mon application"):
    appels, relancer = enregistreur()
    verifier(D.commande(phrase, relancer) is None and not appels, f"« {phrase} » : pas pour ce module", str(appels))

# ------------------------------------------------------------------ 4. page précédente (touche simulée, navigateur simulé)
touches = []
D._touche_retour = lambda: touches.append("alt+gauche")
for devant, attendu_touches, morceau in ((True, ["alt+gauche"], "page précédente"), (False, [], "navigateur"),
                                          (None, [], "Je ne peux pas voir")):
    touches.clear()
    D._navigateur_devant = lambda d=devant: d
    for phrase in ("page précédente", "Retourne à la page précédente", "peux-tu revenir à la page précédente"):
        touches.clear()
        r = D.commande(phrase, None)
        verifier(touches == attendu_touches and r and morceau in r, f"« {phrase} » (navigateur devant : {devant})", f"{touches} {r}")
verifier(D.commande("page suivante", None) is None, "« page suivante » n'est pas ce module")

# ------------------------------------------------------------------ 5. micro dit seul
for phrase in ("micro", "le micro", "mon micro ?", "Jarvis micro"):
    appels, relancer = enregistreur()
    D.commande(phrase.replace("Jarvis ", ""), relancer)
    verifier(appels == ["est-ce que mon micro fonctionne"], f"« {phrase} » -> l'état du micro", str(appels))
for phrase in ("coupe le micro", "micro ouvert", "change de micro"):
    appels, relancer = enregistreur()
    verifier(D.commande(phrase, relancer) is None and not appels, f"« {phrase} » : pas pour ce module", str(appels))

# ------------------------------------------------------------------ 6. température
for phrase, attendu in (("température", "quel temps fait-il"), ("la température", "quel temps fait-il"),
                        ("quelle température", "quel temps fait-il"), ("quelle température dehors", "quel temps fait-il"),
                        ("quelle température fait-il", "quel temps fait-il"),
                        ("quelle est la température demain", "quel temps fait-il demain"),
                        ("quelle est la température demain à Lyon", "quel temps fait-il demain à lyon"),
                        ("température de Lyon", "quel temps fait-il à lyon")):
    appels, relancer = enregistreur()
    D.commande(phrase, relancer)
    verifier(appels == [attendu], f"« {phrase} » -> {attendu}", str(appels))
for phrase in ("la température du processeur", "température du pc"):     # 2.19 : dite directement (mesure ou limite), sans relance
    appels, relancer = enregistreur()
    r = D.commande(phrase, relancer)
    verifier(not appels and r and "processeur" in r.lower() and "temps" not in r.lower(),
             f"« {phrase} » -> la température du processeur, dite directement", f"{appels} {r}")
for phrase in ("température du four", "quelle température pour cuire un poulet", "température de l'eau", "ma température monte"):
    appels, relancer = enregistreur()
    verifier(D.commande(phrase, relancer) is None and not appels, f"« {phrase} » : pas la météo", str(appels))

# ------------------------------------------------------------------ 7. fermer les programmes : jamais sans « oui »
ouvertes = [(1, "Document - Word", "Word"), (2, "Google", "Chrome"), (3, "Dossier", "explorer"), (4, "console", "python"),
            (5, "Autre page", "Chrome")]
fermees = []
D._restreint = lambda: False
D.time = types.SimpleNamespace(sleep=lambda s: None, time=time.time)        # pas d'attente réelle
D._fenetres = lambda: list(ouvertes)


def fermer_simule(hwnd, fermables=None):
    fermees.append(hwnd)
    if fermables is None or hwnd in fermables:
        ouvertes[:] = [f for f in ouvertes if f[0] != hwnd]


D._fermer_fenetre = fermer_simule
attente = []
for phrase in ("ferme les programmes en cours d'utilisation", "ferme tous les programmes ouverts", "ferme tout ce qui est ouvert",
               "ferme les applications qui tournent", "peux-tu fermer toutes les fenêtres ouvertes", "ferme tout"):
    attente.clear()
    fermees.clear()
    r = D.commande(phrase, None, lambda action: attente.append(action))
    verifier(len(attente) == 1 and not fermees and r and ("Dis oui" in r or "Dites oui" in r) and "Word" in r and "Chrome" in r
             and "xplorer" not in r and "ython" not in r,
             f"« {phrase} » : liste dite, confirmation demandée, rien fermé", f"{attente} {fermees} {r}")
sauvegarde = list(ouvertes)
attente.clear(); fermees.clear()
D.commande("ferme les programmes en cours d'utilisation", None, lambda action: attente.append(action))
reponse = attente[0]()                                   # le « oui »
verifier(sorted(fermees) == [1, 2, 5] and 3 not in fermees and 4 not in fermees and reponse.startswith("C'est fait : 3 fenêtres"),
         "après « oui » : seulement Word et Chrome sont fermés, jamais l'explorateur ni Python", f"{fermees} {reponse}")
ouvertes[:] = list(sauvegarde)
attente.clear(); fermees.clear()
D.commande("ferme tout ce qui est ouvert", None, lambda action: attente.append(action))
D._fermer_fenetre = lambda h: fermer_simule(h, fermables={2, 5})        # Word attend une réponse (enregistrer ?)
reponse = attente[0]()
verifier("Il en reste d'ouvertes" in reponse and "Word" in reponse and "rien forcé" in reponse,
         "un programme qui refuse de se fermer est dit, jamais forcé", reponse)
ouvertes[:] = list(sauvegarde)
attente.clear(); fermees.clear()
D._fermer_fenetre = fermer_simule
D.commande("ferme tout ce qui est ouvert", None, lambda action: attente.append(action))
ouvertes[:] = [f for f in ouvertes if f[0] not in (1, 2, 5)]                    # tout a été fermé entre-temps à la main
reponse = attente[0]()
verifier(not fermees and "déjà fermés" in reponse, "déjà fermés entre la question et le « oui » : rien n'est fait", f"{fermees} {reponse}")
ouvertes[:] = [(3, "Dossier", "explorer"), (4, "console", "python")]
attente.clear()
r = D.commande("ferme tout ce qui est ouvert", None, lambda action: attente.append(action))
verifier(not attente and "aucun programme" in r, "rien à fermer (seulement explorateur et Python) : aucune confirmation", f"{attente} {r}")
ouvertes[:] = list(sauvegarde)
import jarvis_enfant as _enfant, jarvis_extras as _extras
_enfant_avant, _invite_avant = _enfant.actif, _extras.invite
D._restreint = lambda: True
# 2.19 : la phrase dit pourquoi (enfant : demander à un adulte ; invité ; droits non vérifiables), toujours sans rien fermer
for est_enfant, est_invite, mot in ((True, False, "adulte"), (False, True, "invité"), (False, False, "autorisations")):
    _enfant.actif, _extras.invite = (lambda v=est_enfant: v), (lambda v=est_invite: v)
    attente.clear(); fermees.clear()
    r = D.commande("ferme tout ce qui est ouvert", None, lambda action: attente.append(action))
    verifier(not attente and not fermees and mot in r,
             f"mode enfant ou invité ({mot}) : refusé, rien n'est demandé ni fermé", f"{attente} {r}")
_enfant.actif, _extras.invite = _enfant_avant, _invite_avant
D._restreint = lambda: False
for phrase in ("ferme chrome", "ferme les programmes que je n'utilise pas", "ferme la fenêtre", "ferme le navigateur"):
    attente.clear()
    verifier(D.commande(phrase, None, lambda action: attente.append(action)) is None and not attente,
             f"« {phrase} » : pas pour ce module (ses commandes habituelles)", str(attente))

# ------------------------------------------------------------------ 8. la météo : une ville dite seule, « non plutôt à Lyon »
profil = {"id": ""}
K._profil_en_cours = lambda: profil["id"]


def sujet(ville, jour):
    K._sujet.update(nom="meteo", quand=time.time(), profil="", ville=ville, jour=jour)


def suite(phrase, jour=None):
    recente = K._sujet.get("nom") == "meteo"
    r = X.reecrire(phrase, "", None, "", "", recente, K._sujet.get("jour", "") if jour is None else jour)
    return r[1] if r else None


sujet("Paris", "")
for phrase, attendu in (("Non plutôt à Lyon", "quel temps fait-il à lyon"), ("non, plutôt à Lyon", "quel temps fait-il à lyon"),
                        ("à Lyon plutôt", "quel temps fait-il à lyon"), ("Lyon", "quel temps fait-il à lyon"),
                        ("Lyon ?", "quel temps fait-il à lyon"), ("et Lyon", "quel temps fait-il à lyon"),
                        ("non, Lyon", "quel temps fait-il à lyon"), ("Lyon alors", "quel temps fait-il à lyon"),
                        ("Saint-Étienne", "quel temps fait-il à saint etienne"), ("Marseille", "quel temps fait-il à marseille")):
    verifier(suite(phrase) == attendu, f"après la météo de Paris, « {phrase} » : {attendu}", str(suite(phrase)))
sujet("Paris", "demain")
verifier(suite("Non plutôt à Lyon") == "quel temps fait-il demain à lyon", "« Non plutôt à Lyon » garde le jour (demain)", str(suite("Non plutôt à Lyon")))
verifier(suite("Lyon") == "quel temps fait-il demain à lyon", "la ville seule garde le jour (demain)", str(suite("Lyon")))
verifier(suite("Paris") is None, "la même ville redite : rien à réécrire", str(suite("Paris")))
for phrase in ("merci", "super", "pourquoi", "d'accord", "stop", "bonne idée", "ah bon", "oui", "non", "ok", "parfait",
               "je ne sais pas", "pareil", "peut-être", "musique", "demain matin", "lundi"):
    verifier(suite(phrase) is None or "lundi" in phrase or "demain" in phrase,
             f"« {phrase} » n'est pas une ville", str(suite(phrase)))
for phrase in ("merci", "super", "pourquoi", "d'accord", "stop", "bonne idée", "ah bon", "oui", "non", "parfait", "musique", "discord", "aide", "et à demain", "photographie mon écran", "note cette idée", "traduis bonjour"):
    verifier(suite(phrase) is None, f"« {phrase} » : aucune réécriture de météo", str(suite(phrase)))
K._sujet.update(nom=None)
for phrase in ("Lyon", "Non plutôt à Lyon"):
    r = X.reecrire(phrase, "", None, "", "", False, "")
    verifier(r is None, f"sans météo récente, « {phrase} » n'est pas réécrit", str(r))

# ------------------------------------------------------------------ 9. mémoire : une chose à faire est un rappel
for texte in ("de sortir le plat dans 20 minutes", "n'oublie pas de sortir le plat", "je dois appeler le plombier demain",
              "que je dois passer à la banque à 15h", "il faut que j'appelle Paul ce soir", "pense à acheter du pain"):
    verifier(M.est_a_faire(texte), f"« {texte} » est une chose à faire", "")
for texte in ("je dois porter des lunettes", "mon dentiste s'appelle docteur Martin", "il faut 2 verres de lait demain",
              "ma voiture est une Clio", "", "j'habite à Lyon"):
    verifier(not M.est_a_faire(texte), f"« {texte} » reste un souvenir", "")
verifier(M.categorie("n'oublie pas de sortir le plat") == "Rappels", "souvenir « n'oublie pas de… » : classé Rappels",
         M.categorie("n'oublie pas de sortir le plat"))
verifier(M.categorie("je dois appeler Paul demain") == "Rappels", "souvenir « je dois appeler Paul demain » : classé Rappels",
         M.categorie("je dois appeler Paul demain"))
verifier(M.categorie("je dois porter des lunettes") == "Santé", "« je dois porter des lunettes » reste en Santé", M.categorie("je dois porter des lunettes"))
verifier(M.categorie("mon dentiste s'appelle docteur Martin") == "Santé", "le dentiste reste en Santé")
verifier(M.categorie("Mon chien s'appelle Rex") == "Animaux", "le chien reste en Animaux")
rangs = dict(M.ranger([{"texte": "n'oublie pas de sortir le plat"}, {"texte": "Mon chien s'appelle Rex"}]))
verifier(set(rangs) == {"Rappels", "Animaux"}, "le rangement montre un thème Rappels à part", str(list(rangs)))

print()
print(f"{sum(ok)} / {len(ok)} réussis")
if not all(ok):
    sys.exit(1)
