# -*- coding: utf-8 -*-
"""2.17 (objectifs 1 et 3) : façons de parler ramenées à une demande déjà connue (jeu G, 19/12), vérifiées sur d'AUTRES
phrases que celles du jeu. Trois causes : le « là » de fin de phrase, le « ne » avalé (« j'entends rien »), et le
contexte qui ne lisait pas la forme normalisée. Contrôles : ce qui était compris garde sa réponse, aucune action sur
une phrase voisine, la plainte suit la télé seulement si on vient d'en parler, jamais d'un profil à l'autre.
Bac à sable : aucun son, aucune fenêtre, aucun réseau, données provisoires."""
import contextlib, io, os, sys
sys.stdout.reconfigure(encoding="utf-8")
# Les réponses exactes vérifiées ici sont celles du style naturel, également hors de la suite.
os.environ["JARVIS_STYLE_ESSAI"] = "naturel"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    import bac_a_sable as b
    import jarvis_comprendre as K, jarvis_contexte as X
ok = []
N = K.normaliser


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:300]})" if not cond else ""), flush=True)


def moteur(q):
    with contextlib.redirect_stdout(io.StringIO()):
        traitee, r, effets = b.essayer(q)
    return traitee, str(r), effets


print("1. Le « là » de fin de phrase")
for q, attendu in [("c'est trop bruyant là", "c'est trop bruyant"), ("on est quel jour là", "on est quel jour"), ("monte le son là", "monte le son"),
                   ("jarvis, il fait quel temps là ?", "jarvis, il fait quel temps ?"), ("ouvre le bloc-notes, là", "ouvre le bloc-notes"), ("coupe le son là", "coupe le son"), ("mets pause là", "mets pause")]:
    verifier(N(q) == attendu, f"« {q} » → « {attendu} »", N(q))
for q in ["tu es là", "t'es là", "qui est là", "c'est là", "je suis là", "mets-le là", "pose ça là", "passe par là", "il n'est pas là", "celui-là",
          "à ce moment-là", "je ne suis plus là", "reste là", "va là", "est-ce que maman est là", "oh là là", "là", "viens là", "la fenêtre de la", "arrête là", "regarde là", "clique là", "mets ça là", "c'est par là"]:
    verifier(N(q) == q, f"« {q} » : inchangé", N(q))

print("2. Le « ne » avalé, la plainte et son complément")
for q in ["j'entends rien", "j'entends pas bien", "on entend rien du tout", "j'entends plus rien", "j'entends rien, augmente", "on entend pas, monte un peu le volume",
          "jarvis, j'entends rien monte le son"]:
    verifier(N(q).replace("jarvis, ", "") == "je n'entends rien", f"« {q} » → « je n'entends rien »", N(q))
for q in ["j'entends du bruit", "j'entends rien de spécial dans cette chanson", "tu m'entends", "j'entends pas ce que dit le film", "je t'entends plus", "j'entends rien, baisse"]:
    verifier(N(q) == q, f"« {q} » : inchangé", N(q))

print("3. Le contexte lit aussi la forme normalisée")
def suite(phrase, dernier="", age=None, p1="a", p2="a"):
    return X.reecrire(phrase, dernier, age, p1, p2)
for q in ["c'est trop fort", "ça fait trop de bruit", "on n'entend rien", "le son est trop bas"]:
    verifier(suite(q) == X._reecrire(q, "", None, "a", "a") and suite(q) is not None, f"« {q} » : même réponse qu'avant", suite(q))
for q, attendu in [("c'est trop fort là", "baisse le son"), ("ça fait trop de bruit là", "baisse le son"), ("j'entends rien", "monte le son"),
                   ("on entend rien, monte", "monte le son"), ("j'entends pas bien là", "monte le son")]:
    verifier(suite(q) == ("commande", attendu), f"sans rien avant : « {q} » → « {attendu} »", suite(q))
    verifier(suite(q, "monte le son de la télé", 20) == ("commande", attendu + " de la télé"), f"… 20 s après la télé → « {attendu} de la télé »", suite(q, "monte le son de la télé", 20))
    verifier(suite(q, "monte le son de la télé", 300) == ("commande", attendu), "… 5 minutes après la télé : le son du PC", suite(q, "monte le son de la télé", 300))
    verifier(suite(q, "monte le son de la télé", 20, "a", "b") == ("commande", attendu), "… autre profil : jamais la télé de l'autre", suite(q, "monte le son de la télé", 20, "a", "b"))
for q in ["c'est trop fort ce film", "il est trop fort ce joueur", "t'es trop fort", "j'entends rien de neuf", "c'est fort là-bas", "trop fort là-dedans, non"]:
    verifier(suite(q) is None, f"« {q} » : une remarque, aucune commande", suite(q))
verifier(suite("encore un peu là", "monte le son", 10) == suite("encore un peu", "monte le son", 10) and suite("encore un peu", "monte le son", 10) is not None,
         "« encore un peu là » après « monte le son » : comme « encore un peu »", suite("encore un peu là", "monte le son", 10))
verifier(suite("encore un peu là") is None, "« encore un peu là » sans rien avant : rien", suite("encore un peu là"))

print("4. Suivant, précédent, d'avant, d'après")
for q, attendu in [("mets la précédente", "chanson précédente"), ("joue la suivante", "chanson suivante"), ("la suivante", "chanson suivante"),
                   ("jarvis, envoie la suivante", "jarvis, chanson suivante"), ("remets la suivante", "chanson suivante"), ("reviens à la précédente", "chanson précédente"),
                   ("signale quand ça fait 45 minutes", "préviens-moi dans 45 minutes"), ("remets la musique d'avant", "remets la musique précédente"),
                   ("passe à la vidéo d'après", "passe à la vidéo suivante"), ("reviens à l'onglet d'avant", "reviens à l'onglet précédent"),
                   ("mets le morceau d'après", "mets le morceau suivant"), ("va sur la fenêtre suivante", "passe à la fenêtre suivante")]:
    verifier(N(q) == attendu, f"« {q} » → « {attendu} »", N(q))
for q in ["mets la suivante de stromae", "la semaine d'après", "le jour d'avant", "mets la chanson d'après toi la plus belle", "la suivante dans la liste de courses",
          "d'après toi il va pleuvoir", "passe à la télé"]:
    verifier(N(q) == q, f"« {q} » : inchangé", N(q))
for q, attendu in [("mets la précédente", "Précédent."), ("joue la suivante", "Suivant."), ("passe à la chanson d'après", "Suivant.")]:
    traitee, r, effets = moteur(q)
    verifier(traitee and r == attendu, f"moteur : « {q} » → {attendu}", (r, effets))
traitee, r, effets = moteur("mets la suivante")
verifier("YouTube" not in r and not any("youtube" in e.lower() for e in effets), "« mets la suivante » ne propose plus de chercher « suivante » sur YouTube", (r, effets))

print("5. Minuteur et rappel dits autrement")
for q, attendu in [("tu me préviens quand ça fait vingt minutes", "préviens-moi dans vingt minutes"), ("avertis-moi dès que ça fait 5 minutes", "préviens-moi dans 5 minutes"),
                   ("dis-moi lorsque ça fait une heure", "préviens-moi dans une heure"), ("fais-moi penser à sortir les poubelles ce soir", "rappelle-moi de sortir les poubelles ce soir"),
                   ("tu me fais penser à arroser les plantes demain", "rappelle-moi d'arroser les plantes demain"), ("fais moi penser à prendre mes clés", "rappelle-moi de prendre mes clés")]:
    verifier(N(q) == attendu, f"« {q} » → « {attendu} »", N(q))
for q in ["dis-moi quand tu as fini", "préviens-moi quand ça fait mal", "dis-moi quand ça fait du bruit", "fais-moi penser à ça", "ça me fait penser à mon frère",
          "fais-moi penser à marie", "dis-moi quand il pleut"]:
    verifier(N(q) == q, f"« {q} » : inchangé", N(q))
traitee, r, _ = moteur("tu me préviens quand ça fait vingt minutes")
verifier(traitee and r == "C'est noté, je te préviens dans 20 minutes.", "moteur : le minuteur de 20 minutes", r)
traitee, r, _ = moteur("fais-moi penser à arroser les plantes à 19 heures")
verifier(traitee and "19 heures" in r and "préviendrai" in r, "moteur : le rappel de 19 heures", r)
traitee, r, _ = moteur("fais-moi penser à arroser les plantes")
t2, r2, _ = moteur("rappelle-moi d'arroser les plantes")
verifier(traitee == t2 and r == r2 and "C'est noté" not in r, "moteur : sans heure, exactement comme « rappelle-moi de… » (aucun rappel créé au hasard)", (r, r2))

print("6. Site, micro, verbe sans objet")
for q, attendu in [("trouve-moi le site de la caf", "ouvre le site de la caf"), ("montre-moi le site d'ameli", "ouvre le site d'ameli"), ("trouve le site du gouvernement", "ouvre le site du gouvernement")]:
    verifier(N(q) == attendu, f"« {q} » → « {attendu} »", N(q))
for q in ["trouve-moi le site", "trouve-moi un site de recettes", "trouve le fichier du site", "montre-moi le site archéologique"]:
    verifier(N(q) == q, f"« {q} » : inchangé", N(q))
verifier(N("arrête de m'écouter") == "arrête d'écouter" and N("cesse de nous écouter.") == "arrête d'écouter.", "« arrête de m'écouter » → « arrête d'écouter »")
for q in ["arrête de m'écouter cinq minutes", "arrête de m'écouter quand je téléphone", "arrête de m'embêter", "arrête d'écouter aux portes"]:
    verifier(N(q) == q, f"« {q} » : inchangé (la coupure existante ne sait pas se rallumer seule)", N(q))
for q, exemple in [("baisse un peu", "baisse le son"), ("monte encore", "monte le son"), ("baisse-moi ça un tout petit peu", "baisse le son"), ("ferme ça", "ferme Chrome"), ("monte ça", "monte le son")]:
    traitee, r, effets = moteur(q)
    verifier(traitee and r == f"Que veux-tu que je fasse exactement ? Dis par exemple : {exemple}." and not effets, f"sans rien avant : « {q} » → une question, aucune action", (r, effets))
# Même avec une fenêtre au premier plan, sans cible on n'en ferme aucune.
from unittest.mock import patch
import jarvis_fenetres as fenetres
with patch.object(fenetres, "active", return_value=12345), patch.object(fenetres, "fermer") as fermeture:
    traitee, r, effets = moteur("ferme ça")
    verifier(traitee and "Que veux-tu que je fasse" in r and not effets and not fermeture.called,
             "cible ambiguë, fenêtre active : question sans fermeture", (r, effets))
for q, attendu in [("baisse le son un peu", "Volume"), ("monte le son", "Volume"), ("ferme la fenêtre", None), ("coupe le son", "coupé")]:
    traitee, r, _ = moteur(q)
    verifier(traitee and "Que veux-tu que je fasse" not in r and (attendu is None or attendu in r), f"« {q} » : réponse habituelle", r)

print("7. Corrections et pronoms juste après un réglage")
for q, dernier, attendu in [("baisse-le", "monte le son", "baisse le son"), ("monte-le un peu", "baisse le volume", "monte le volume"),
                            ("baisse un peu", "monte le son", "baisse le son"), ("remonte ça", "baisse le son de 10", "monte le son"),
                            ("baisse-la de trois", "monte le son de la télé de 5", "baisse le son de la télé de 3"),
                            ("baisse-le un peu", "monte le son de la télé", "baisse le son de la télé de 2"),
                            ("coupe-le", "monte le son", "coupe le son"), ("coupe ça", "monte le son de la télé", "coupe le son de la télé"),
                            ("non, moins fort", "monte le son", "baisse le son"), ("ah non, baisse-le", "monte le son", "baisse le son"),
                            ("en fait, un peu plus fort", "baisse le son", "monte le son"), ("non, c'est trop fort là", "monte le son", "baisse le son"),
                            ("en fait ferme-le", "ouvre le bloc-notes", "ferme bloc notes"), ("finalement éteins-la", "allume la télé", "éteins la télé")]:
    verifier(suite(q, dernier, 10) == ("commande", attendu), f"après « {dernier} » : « {q} » → « {attendu} »", suite(q, dernier, 10))
verifier(suite("coupe-la", "monte le son de la télé", 10) == X._reecrire("coupe-la", "monte le son de la télé", 10, "a", "a") == ("commande", "éteins la télé"),
         "« coupe-la » après la télé : comme avant, la télé elle-même", suite("coupe-la", "monte le son de la télé", 10))
for q, dernier, age, p2 in [("baisse-le", "", None, "a"), ("baisse-le", "monte le son", 500, "a"), ("baisse-le", "monte le son", 10, "b"),
                            ("baisse-le", "ouvre le bloc-notes", 10, "a"), ("monte un peu", "chanson suivante", 10, "a"), ("coupe", "monte le son", 10, "a"),
                            ("non, moins fort", "monte le son", 10, "b"), ("non, moins fort", "monte le son", 500, "a"), ("non merci", "monte le son", 10, "a"),
                            ("non", "monte le son", 10, "a"), ("finalement non", "monte le son", 10, "a"), ("en fait j'aime bien", "monte le son", 10, "a"),
                            ("non, baisse le chauffage", "monte le son", 10, "a")]:
    verifier(suite(q, dernier, age, "a", p2) is None, f"« {q} » (avant : « {dernier} », {age} s, profil {p2}) : rien", suite(q, dernier, age, "a", p2))
for q, attendu in [("non, la précédente", "non, chanson précédente"), ("en fait la suivante", "en fait chanson suivante"), ("ah non, j'entends rien", "ah non, je n'entends rien"),
                   ("finalement, fais-moi penser à sortir le chien ce soir", "finalement, rappelle-moi de sortir le chien ce soir")]:
    verifier(N(q) == attendu, f"« {q} » → « {attendu} »", N(q))
for q in ["non merci", "non, à 10 heures", "non, baisse le son", "non", "en fait non", "finalement c'est bon", "non, pas là", "non, docteur bernard"]:
    verifier(N(q) == q, f"« {q} » : inchangé", N(q))


def dialogue(*phrases):
    """Plusieurs tours à la suite dans le moteur (le contexte est remis à zéro avant) : [(réponse, effets)]."""
    b.c._derniere_locale.clear(); b.c._attente = None
    tours = []
    for q in phrases:
        del b.bloque[:]
        with contextlib.redirect_stdout(io.StringIO()):
            r = b.c.commande_instantanee([q], annoncer=lambda *a, **k: None)
        tours.append((str(r), [str(e) for e in b.bloque]))
    b.c._attente = None
    return tours


for phrases, attendu in [(("monte le son", "non, moins fort"), "Volume à 40 pour cent."), (("monte le son", "baisse-le"), "Volume à 40 pour cent."),
                         (("monte le son", "baisse un peu"), "Volume à 40 pour cent."), (("baisse le son", "non, monte-le"), "Volume à 60 pour cent."),
                         (("chanson suivante", "non, la précédente"), "Précédent."), (("chanson précédente", "en fait la suivante"), "Suivant."),
                         (("ouvre le bloc-notes", "non, ferme-le"), "Je ferme le bloc-notes.")]:
    t = dialogue(*phrases)
    verifier(t[-1][0] == attendu, f"moteur : « {phrases[0]} » puis « {phrases[1]} » → {attendu}", t)
t = dialogue("monte le son", "coupe-le")
verifier("oup" in t[-1][0] and "ferme ou éteigne" not in t[-1][0] and not any("taskkill" in e for e in t[-1][1]), "moteur : « monte le son » puis « coupe-le » → le son coupé, rien de fermé", t)
for q in ["baisse-le", "monte-la un peu", "coupe-les"]:
    t = dialogue(q)
    verifier(t[0][0].startswith("Que veux-tu que je fasse exactement ?") and not t[0][1], f"moteur, sans rien avant : « {q} » → une question, aucune action", t)
t = dialogue("éteins l'ordinateur", "non, moins fort")
verifier(t[-1][0] == "D'accord, j'annule." and not t[-1][1], "moteur : « non, … » pendant une confirmation l'annule, sans autre action", t)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
