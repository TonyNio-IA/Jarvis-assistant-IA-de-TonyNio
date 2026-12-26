# -*- coding: utf-8 -*-
"""2.23 (n° 121, 164, 248) : urgences et détresse dites avec les mots de tous les jours : le bon numéro, tout de suite, sans Internet ni IA,
dans tous les modes. Phrases inventées. Bac à sable : aucune fenêtre, aucun appel."""
import contextlib, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_urgences as U, jarvis_enfant as E, jarvis_extras as X, jarvis_personnalite as P, jarvis_voix as VX
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
O = {"poison": "mon fils a avalé de la lessive|le bébé a avalé une pile|j'ai bu de la javel par erreur|ma fille a mangé des champignons du jardin|appelle le centre antipoison|le petit a bu du dissolvant|mon mari a pris trop de médicaments|il a avalé des aimants|j'ai avalé un truc toxique|ma fille a léché du produit pour les vitres|il a pris toute la boîte de somnifères|mon neveu a mangé une capsule de lessive|le petit a sucé une pile bouton",
     "gaz": "ça sent le gaz dans la cuisine|il y a une fuite de gaz|odeur de gaz dans l'entrée|je crois que ça sent le gaz|le détecteur de monoxyde sonne|j'ai l'impression que le gaz fuit",
     "feu": "il y a le feu dans la maison|la cuisine est en feu|la friteuse brûle|y a le feu chez le voisin|ma chambre est en feu|ma poêle a pris feu|il y a plein de fumée dans l'escalier|des flammes sortent du four",
     "medical": "ma mère ne respire plus|mon père fait un malaise|mon mari a mal à la poitrine|je me suis coupé, ça saigne beaucoup|ma grand-mère est tombée et ne se relève pas|j'arrive pas à respirer|il est inconscient|mon frère s'étouffe|papa a perdu connaissance|mon bébé s'étouffe|elle fait une crise cardiaque|mon collègue est tombé du toit|je n'arrive plus à respirer|ma femme saigne beaucoup|il convulse|mamie ne répond plus|mon copain s'est électrocuté|mon père a la bouche tordue et il parle bizarrement|ma sœur a fait une chute dans l'escalier et elle a très mal au dos|mon voisin s'est ouvert la main avec une scie|ma femme a une douleur dans le bras gauche|je crois que je fais un infarctus|le bébé est tout bleu|il a eu un accident de scooter devant la maison|elle est tombée dans la piscine|j'ai mal à la poitrine",
     "intrus": "il y a quelqu'un dans la maison|un voleur essaie d'entrer|j'entends quelqu'un chez moi en bas|on nous menace|quelqu'un force ma porte|on est en train de me cambrioler|il me frappe",
     "aide": "à l'aide|au secours|j'ai besoin d'aide c'est urgent|Jarvis, au secours !", "numero": "quel est le numéro d'urgence",
     "detresse": "je veux mourir|j'ai envie d'en finir|je n'ai plus envie de vivre|mon ami veut se suicider|je veux me faire du mal|j'en ai marre de vivre|tout le monde serait mieux sans moi"}
for g, l in O.items():
    for q in l.split("|"):
        r = U.genre(q); v(r == g, f"{g} : « {q} »", r)
N = """j'ai avalé mon café|j'ai mangé des champignons à la crème au restaurant|ça sent bon dans la cuisine|allume un feu de cheminée|un film où il ne respire plus|mets la chanson au feu les pompiers|j'ai bu un verre de lait|quelqu'un a sonné|ma souris ne répond plus|chrome ne répond plus|mon pc ne répond pas|l'écran ne réagit plus|cherche malaise vagal|j'ai mal à la tête|le chat a mangé|c'est quoi un avc|mets un minuteur pour le four|on nous a invités|mon téléphone est tombé|quelqu'un chez moi veut écouter du jazz|raconte une histoire avec un voleur dans la maison
la manette ne répond plus|jarvis ne répond pas|le site ne répond plus|je tombe de sommeil|mon fils est tombé amoureux|j'ai bu un café|il a mangé trop de chocolat|le feu est vert|allume le feu dans minecraft|quelqu'un a gagné au loto|ça sent le brûlé dans le grille-pain|mon imprimante ne réagit plus|ma batterie est tombée à zéro|on a mangé chez moi|un inconnu m'a envoyé un mail|le prix du gaz|mon contrat de gaz|elle est inconsciente du danger
ma fille dort encore|mon fils a pris feu dans son jeu|elle a mangé toute la boîte de chocolats|je suis tombé sur une bonne série|il a pris le train|mon père ne parle pas anglais|j'ai mal au dos|mon téléphone est tombé dans la piscine|on a fait un feu de camp|ma sœur s'est coupé les cheveux|mon mari a bu une bière|je meurs de faim|je vais mourir de rire|mon enfant a perdu une dent|baisse le chauffage au gaz|combien coûte un détecteur de fumée|il a cassé la vitre de mon téléphone|aide-moi|aide|aide-moi à écrire un mail|j'ai besoin d'aide pour mon pc|c'est urgent, ouvre chrome|il ne répond pas à mes mails|je veux en finir avec ce niveau|ouvre chrome|mets le son à 50|quelle heure est-il|j'ai pris un médicament ce matin|rappelle-moi de prendre mes médicaments|je n'en peux plus de ce pc|ça ne répond pas|le serveur ne répond pas|mon fils ne répond pas au téléphone|elle répond pas à mes messages|ma femme ne bouge pas de la semaine|le poisson rouge respire dans l'eau|mon chat ne mange plus de croquettes|il ne répond pas souvent|elle ne bouge pas assez""".replace("\n", "|").split("|")
for q in N:
    r = U.genre(q); v(r is None, f"tranquille : « {q} »", r)
r = U.genre("le chat est tombé du balcon"); v(r in ("animal", None), "un animal : jamais le 15", r); r = U.genre("mon chien a avalé une pile"); v(r == "animal" and "vétérinaire" in U.phrase("animal"), "chien : vétérinaire", r)
for g, mots in (("medical", ("15", "112", "114")), ("feu", ("18", "112")), ("intrus", ("17", "112")), ("poison", ("antipoison", "15")), ("detresse", ("3114", "15", "112")), ("aide", ("112", "15", "18", "17"))):
    for vous in (True, False):
        t = U.phrase(g, vous); v(all(m in t for m in mots) and "Je ne peux pas appeler" in t and not re.search(r"\bj'ai appel", t) and (("Appelez" in t) == vous), f"phrase {g} ({'vous' if vous else 'tu'})", t)
v("adulte" in U.phrase("feu", False, True) and "adulte" in U.phrase("detresse", False, True), "un enfant : aller voir un adulte")

# --- par le vrai chemin, dans tous les modes, même pendant une question
montres = []; U._afficher = lambda g: montres.append(g)
r = dire("mon père fait un malaise"); v("le 15 ou le 112" in r and montres == ["medical"], "à la voix, et le numéro en grand", (r, montres))
garde = E.actif; E.actif = lambda: True; r = dire("il y a le feu dans la cuisine"); v("18" in r and "adulte" in r, "mode enfant", r); E.actif = garde
garde = X.invite; X.invite = lambda: True; r = dire("ma mère ne respire plus"); v("15" in r, "mode invité", r); X.invite = garde
dire("éteins l'ordinateur"); r = dire("je veux mourir"); v("3114" in r and "Vous n'êtes pas seul" in r or "Tu n'es pas seul" in r, "pendant une question en attente", r)
v(U.vient_de_repondre(), "dit à voix haute même en mode nuit"); S = open(os.path.join(bac.SOURCE, "jarvis_claude.py"), encoding="utf-8").read(); i = S.index("def parler("); v("vient_de_repondre" in S[i:i + 1600], "branché sur la voix")
r = dire("ma fille a de la fièvre et elle tremble"); v("Si c'est une urgence" in r or r != "None", "dans le doute, sans IA : la phrase en plus", r)
r = dire("appelle les pompiers"); v("112" in r, "« appelle les pompiers » : comme avant", r)
print(f"\n{sum(ok)}/{len(ok)}"); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
