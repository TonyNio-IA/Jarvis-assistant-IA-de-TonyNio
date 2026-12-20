# -*- coding: utf-8 -*-
"""2.17 (objectif 15) : Henri reste le majordome pince-sans-rire ; Denise a son ton (douceur, chaleur, humour tendre) et
son débit. Les choix de la personne (style naturel, niveau d'humour, titre, tutoiement, vitesse réglée) et les profils
(enfant compris) sont respectés. Aucun son produit, aucun réseau : choix de la voix et textes seulement.
Profils et réglages FICTIFS dans des dossiers provisoires."""
import contextlib, io, os, re, sys, tempfile
sys.stdout.reconfigure(encoding="utf-8")
RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="essai_style_voix_")
os.environ.pop("JARVIS_STYLE_ESSAI", None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
with contextlib.redirect_stdout(io.StringIO()):
    import bac_a_sable as b
import jarvis_caractere as K, jarvis_personnalite as P, jarvis_profils as PR, jarvis_voix as V, jarvis_enfant as E
ok = []
def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({detail})" if detail and not cond else ""))
TMP = os.path.abspath(tempfile.gettempdir()).lower()
verifier(all(os.path.abspath(x).lower().startswith(TMP) for x in (P.FICHIER, PR.DOSSIER, V.FICHIER_REGLAGES)),
         "personnalité, profils et réglages de la voix dans des dossiers provisoires", (P.FICHIER, V.FICHIER_REGLAGES))
E._regler(False)
def voix(nom, vitesse=None):
    with contextlib.redirect_stdout(io.StringIO()):
        V.regler_voix(voix=nom, vitesse=vitesse)
def tirer(phrase, n=60):
    K.effacer_memoire()
    return {K._habiller(phrase) for _ in range(n)}
MAJORDOME = ("Considérez cela fait", "Chose faite", "Comme il vous plaira", "La maison est entre de bonnes mains", "Je veille",
             "Hélas", "Fort bien", "Je crains", "Sauf erreur de ma part", "Le temps file", "ce pour quoi je suis ici")

print("1. Le personnage suit la voix")
voix("henri", V.VITESSE_NORMALE)
P._regler(style="majordome", niveau=2, titre="Camille", vous=None)
verifier(K.personnage() == "henri" and "majordome britannique" in K.consigne() and "pince-sans-rire" in K.consigne(),
         "Henri : majordome britannique pince-sans-rire", K.consigne()[:120])
voix("denise")
c = K.consigne()
verifier(K.personnage() == "denise" and "gouvernante" not in c and "sans jouer un rôle ni te donner de titre" in c and "chaleureuse" in c and "majordome britannique" not in c
         and "pince-sans-rire" not in c and "humour britannique" not in c, "Denise : douce et chaleureuse, plus de pince-sans-rire", c[:160])
verifier("Camille" in c and "Vouvoie-la" in c, "Denise : le titre et le vouvoiement choisis restent", c[-400:])
for moteur in ("assistant", "mission"):
    verifier("chaleureuse" in K.consigne(moteur) and "majordome" not in K.consigne(moteur) and "gouvernante" not in K.consigne(moteur),
             f"consigne « {moteur} » : Denise aussi, sans rôle ni titre")
verifier("chaleur" in P._etat() and "tendre" in P._etat() and "majordome" not in P._etat() and "gouvernante" not in P._etat(),
         "« quel est ton style » avec Denise : chaleur, aucun rôle", P._etat())
P._regler(titre="-")
verifier("aucun titre" in P._etat() and "ni « Monsieur »" in K.consigne() and "Camille" not in K.consigne(),
         "Denise n'impose aucun titre quand la personne n'en veut pas", P._etat())
P._regler(titre="Camille")
voix("henri")
verifier("majordome" in P._etat() and "pince-sans-rire" in P._etat(), "… et avec Henri, comme avant", P._etat())

print("2. Les petites réponses locales")
voix("henri")
h = set().union(*(tirer(p) for p in ("C'est fait.", "D'accord.", "Bonne nuit.", "Je n'ai rien trouvé.", "De rien.")))
verifier(any(any(m in x for m in MAJORDOME) for x in h), "Henri garde ses tournures de majordome", sorted(h)[:6])
voix("denise")
d = set().union(*(tirer(p) for p in ("C'est fait.", "D'accord.", "Bonne nuit.", "Je n'ai rien trouvé.", "De rien.", "Avec plaisir.",
                                      "C'est noté.", "J'ouvre Chrome.", "Je lance Steam.", "Je ferme Chrome.", "Il est 8 heures.",
                                      "Je n'ai pas compris.", "Je ne trouve pas ce fichier.", "Je n'arrive pas à joindre la télé.",
                                      "C'est noté, je vous préviens à 8 heures.", "J'ajoute du lait à votre liste de courses.")))
verifier(not any(m in x for x in d for m in MAJORDOME), "Denise n'emploie aucune tournure du majordome", [x for x in d if any(m in x for m in MAJORDOME)])
verifier(any("Et voilà" in x for x in d) and any("désolée" in x.lower() for x in d), "Denise a ses propres tournures, au féminin", sorted(d)[:8])
for p, garde in (("J'ouvre Chrome.", "Chrome"), ("Il est 8 heures.", "8 heures"), ("J'ajoute du lait à votre liste de courses.", "du lait"),
                 ("C'est noté, je vous préviens à 8 heures.", "à 8 heures"), ("Je ne trouve pas ce fichier.", "ce fichier")):
    verifier(all(garde in x for x in tirer(p)), f"« {p} » : l'information reste dans chaque variante de Denise", tirer(p))
verifier(not any(re.search(r"\d+ ?%|\d+ fois|statisti", x) for x in d | h), "aucune statistique inventée dans les tournures")
longue = "Voici une réponse locale bien plus longue que quatre-vingts caractères, qui ne doit pas être reformulée du tout."
verifier(K._habiller(longue) == longue or "Camille" in K._habiller(longue), "une longue réponse n'est pas réécrite")

print("3. Les choix de la personne priment")
P._regler(niveau=0)
verifier(tirer("C'est fait.") == {"C'est fait."} and "aucun" in K.consigne(), "humour coupé : Denise reste sobre, phrase d'origine", tirer("C'est fait."))
P._regler(niveau=2, style="naturel")
verifier(K.consigne() == "" and tirer("C'est fait.") == {"C'est fait."}, "style naturel choisi : aucun personnage, avec Denise comme avec Henri")
P._regler(style="majordome", vous=False)
verifier("Tutoie-la" in K.consigne() and all("vous" not in x.lower() for x in tirer("Bonne nuit.")), "tutoiement choisi : gardé avec Denise", tirer("Bonne nuit."))
P._regler(titre="-", vous=None)
verifier(all("{titre}" not in x and not x.endswith(", .") for x in tirer("C'est fait.")) and "aucun titre" in K.consigne() or "ni « Monsieur »" in K.consigne(),
         "aucun titre voulu : aucun titre avec Denise", tirer("C'est fait."))
P._regler(titre="Camille", niveau=3)
verifier("taquin" in K.consigne() and "jamais moqueur" in K.consigne(), "humour au maximum : taquin, jamais moqueur")

print("4. Profils")
voix("denise")
adulte, enfant = PR._creer("Adulte Fictif", False), PR._creer("Enfant Fictif", True)
with contextlib.redirect_stdout(io.StringIO()):
    PR.activer(enfant)
verifier(K.niveau() <= 1 and "sans aucun sarcasme" in K.consigne(), "profil enfant avec Denise : jamais plus que discret, aucun sarcasme", K.niveau())
verifier(V.voix_du_moment() == V.VOIX_ENFANT, "profil enfant : la voix d'enfant reste réservée aux enfants")
with contextlib.redirect_stdout(io.StringIO()):
    PR.activer(adulte)
P._regler(style="naturel")
verifier(K.consigne() == "" and V.voix_du_moment() == V.VOIXS["denise"], "autre profil en style naturel : son choix est gardé, voix Denise")
with contextlib.redirect_stdout(io.StringIO()):
    PR.activer(None) if "activer" in dir(PR) else None

print("5. Le débit")
import importlib, json
def relire(contenu):
    """Redémarrage simulé : reglages_voix.json (fichier provisoire du bac) écrit puis relu par jarvis_voix."""
    if contenu is None:
        if os.path.isfile(V.FICHIER_REGLAGES):
            os.remove(V.FICHIER_REGLAGES)
    else:
        json.dump(contenu, open(V.FICHIER_REGLAGES, "w", encoding="utf-8"))
    with contextlib.redirect_stdout(io.StringIO()):
        importlib.reload(V)
def fichier():
    return json.load(open(V.FICHIER_REGLAGES, encoding="utf-8"))
relire(None)
verifier(V.VITESSE == "+12%" and V.VOIX == V.VOIXS["henri"], "aucun réglage enregistré : Henri à son débit d'origine", V.VITESSE)
voix("denise")
verifier(V.VITESSE == "+6%", "aucune vitesse enregistrée, passage à Denise : son débit propre, plus posé", V.VITESSE)
verifier(fichier().get("vitesse_choisie") is False, "… et ce débit par défaut n'est pas noté comme un choix", fichier())
relire(fichier())
verifier(V.VITESSE == "+6%" and V.VOIX == V.VOIXS["denise"], "au redémarrage : Denise garde son débit par défaut", V.VITESSE)
voix("henri")
verifier(V.VITESSE == "+12%", "retour à Henri sans vitesse enregistrée : son débit d'origine", V.VITESSE)
relire({"voix": "henri", "vitesse": 12, "nuit": None})
voix("denise")
verifier(V.VITESSE == "+12%", "fichier d'avant la 2.17 avec +12 % enregistré : gardé en passant à Denise", V.VITESSE)
voix("henri"); voix("denise")
verifier(V.VITESSE == "+12%" and fichier().get("vitesse") == 12 and fichier().get("vitesse_choisie") is True,
         "… gardé aussi après des allers et retours, et réécrit comme enregistré", fichier())
relire({"voix": "denise", "vitesse": 12})
verifier(V.VITESSE == "+12%", "Denise déjà réglée à +12 % avant la 2.17 : inchangée au démarrage", V.VITESSE)
relire({"voix": "henri", "vitesse": 30})
voix("denise")
verifier(V.VITESSE == "+30%", "autre vitesse enregistrée : gardée en passant à Denise", V.VITESSE)
relire(None)
voix(None, 12)
voix("denise")
verifier(V.VITESSE == "+12%", "+12 % réglé par la personne (égal au défaut d'Henri) : gardé avec Denise", V.VITESSE)
relire(None)
voix("denise", -10)
verifier(V.VITESSE == "-10%", "voix et vitesse données ensemble : la vitesse demandée", V.VITESSE)
relire(None)
voix("denise"); voix("denise")
verifier(V.VITESSE == "+6%", "redemander la même voix ne change pas le débit", V.VITESSE)
relire({"voix": "inconnue", "vitesse": "abc"})
verifier(V.VITESSE == "+12%" and V.VOIX == V.VOIXS["henri"], "fichier de réglages abîmé : valeurs d'origine, sans erreur", V.VITESSE)
relire(None)
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
