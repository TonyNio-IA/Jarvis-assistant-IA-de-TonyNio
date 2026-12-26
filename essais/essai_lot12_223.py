# -*- coding: utf-8 -*-
"""2.23, lot 12 : souvenirs et listes dits naturellement (n° 102, 113, 143, 188, 197, 212, 245, 252, 266, 296, 297, 304, 327, 329, 341, 363).
Prénoms, lieux et souvenirs inventés. Tout se passe dans le bac à sable."""
import contextlib, io, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_memoire as M, jarvis_pratique as P, jarvis_listes as L, jarvis_souvenirs as S, jarvis_liste_dictee as D, jarvis_memoire_fts as F
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
FAITS = ["ma tante Odette habite à Nantes", "le code couleur du salon est bleu canard", "mon plat préféré est le gratin dauphinois", "Zoé fait du judo le mercredi", "la voiture est garée au sous-sol", "mon oncle Gaspard répare des vélos à Dijon",
         "Les tomates se plantent en mai", "le vélo rouge est chez Gaspard", "ma cousine s'appelle Lucie", "mon chat s'appelle Minou", "le parapluie est dans l'entrée", "je suis allergique aux noix"]
with contextlib.redirect_stdout(io.StringIO()):
    M.tout_effacer(); [M.retenir(f) for f in FAITS]
for q, m in (("où habite ma tante Odette ?", "Nantes"), ("quel est mon plat préféré", "gratin"), ("que fait Zoé le mercredi", "judo"), ("où est garée la voiture", "sous-sol"), ("quel est le code couleur du salon", "bleu"), ("comment s'appelle mon chat", "Minou"),
             ("où est le parapluie", "entrée"), ("tu te souviens où est la voiture", "sous-sol"), ("qui est Lucie", "cousine"), ("où est le vélo rouge", "Gaspard")):
    r = dire(q); v(m.lower() in r.lower() and "Google" not in r, f"« {q} » : retrouvé", r)
for q in ("quelle est la recette du gratin dauphinois", "c'est quoi un vélo", "quelle est la capitale de l'Australie", "quel temps fait-il à Nantes", "quand planter des tomates", "comment s'appelle mon frère", "quelle heure est-il", "quels sont mes rappels"):
    v(S.avant(q, lambda f: None) is None, f"« {q} » : pas un souvenir", S.avant(q, lambda f: None))
v(S.a_dire("je suis allergique aux noix") == "Tu es allergique aux noix" and S.a_dire("je pense que nous partirons").startswith("Voici ce qui"), "redit à la personne, ou ses mots exacts", S.a_dire("je suis allergique aux noix"))
for q in ("où sont mes clés", "où habite ma sœur", "quel âge a mon fils"):
    v(S.prive(q), f"« {q} » : question privée")
for q in ("où est la tour Eiffel", "comment réparer mon vélo", "comment accélérer mon ordinateur", "quel est le prix d'un vélo"):
    v(not S.prive(q), f"« {q} » : question ordinaire")
r = dire("où sont mes clés"); v("Google" not in r and "retiens que mes clés sont" in r, "« où sont mes clés » : jamais Google", r)
# corriger, oublier
r = dire("mon chat s'appelle Félix maintenant"); v("corrigé" in r and "mon chat s'appelle Félix" in M.faits() and "mon chat s'appelle Minou" not in M.faits(), "« mon chat s'appelle Félix maintenant »", r)
r = dire("oublie où est la voiture"); v("sous-sol" in r and "oui" in r.lower() and "la voiture est garée au sous-sol" in M.faits(), "« oublie où est la voiture » : relu, rien effacé", r)
r = dire("oui"); v("oublié" in r and "la voiture est garée au sous-sol" not in M.faits(), "puis « oui » : effacé", r)
r = dire("oublie le gratin dauphinois"); v("gratin" in r, "« oublie le gratin dauphinois »", r); dire("non"); v("mon plat préféré est le gratin dauphinois" in M.faits(), "puis « non » : gardé")
v(S.avant("oublie ça", lambda f: None) is None and S.avant("oublie ma demande", lambda f: None) is None, "« oublie ça » : inchangé")
# retenir passe avant l'agenda, la météo, les minuteurs
for q in ("retiens que mon rendez-vous est mardi à 14 h", "retiens que la météo était belle à Nice", "retiens que la musique de Zoé est dans le salon", "retiens que ma liste de courses est sur le frigo", "retiens que mon disque plein est rangé"):
    n = len(M.faits()); r = dire(q); v(len(M.faits()) == n + 1 and "retenu" in r, f"« {q} »", r)
# partagé ou pour soi
avant = S.plusieurs
try:
    S.plusieurs = lambda: True
    v(all(S.garder_pour_soi(x) for x in ("je prends un traitement", "mon salaire est de 10 euros", "le code du portail est 0000", "le cadeau de Zoé est un vélo")) and not S.garder_pour_soi("Zoé fait du judo"), "santé, argent, codes, cadeaux : pour la personne")
    r1 = dire("retiens que le jardinier passe le lundi"); r2 = dire("retiens que le facteur passe tôt")
    v("en secret" in r1 and "en secret" not in r2, "avertissement une seule fois", (r1, r2))
    r = dire("retiens que le code du portail est 0000"); v("rien que pour" in r and any(f.get("prive") for f in M._charger()["faits"] if "portail" in f["texte"]), "code : gardé pour la personne", r)
    r = dire("retiens pour tout le monde que le code du garage est 1111"); f = [x for x in M._charger()["faits"] if "garage" in x["texte"]]
    v(f and not f[0].get("prive") and f[0]["texte"].startswith("le code"), "« pour tout le monde » : partagé", (r, f))
finally:
    S.plusieurs = avant
# conversations
E = [("qui est Zinédine Zidane", "Zinédine Zidane est un footballeur. En 2006, il décide d'arrêter sa carrière."), ("on prend du bois ou de la pierre pour la terrasse ?", "Le bois demande un entretien. Vous avez choisi la pierre."), ("on part où en vacances cet été ?", "Vous hésitiez entre la Bretagne et le Portugal."), ("note que Paul vient samedi", "C'est noté.")]
F.vider(); [F.archiver(f"2026-12-2{i} 10:00", d, r) for i, (d, r) in enumerate(E)]
v("terrasse" in str(F.chercher_echanges("ce qu'on avait décidé pour la terrasse")) and not F.chercher_echanges("ce qu'on avait décidé pour la cuisine") and "Paul" in str(F.chercher_echanges("la visite de Paul")), "retrouver un échange : le bon, ou rien", F.chercher_echanges("ce qu'on avait décidé pour la cuisine"))
# Obsidian : l'oubli efface aussi le journal et la corbeille
import jarvis_obsidian_memoire as OM
B = tempfile.mkdtemp(prefix="essai12-"); O = OM.O
v1, v2 = OM.dossier_memoire, O._dans
try:
    OM.dossier_memoire = lambda coffre: os.path.join(coffre, "Cerveau"); O._dans = lambda a, b: True
    j = os.path.join(B, "Cerveau", OM.DOSSIER_JOURNAL); os.makedirs(j); os.makedirs(os.path.join(B, ".trash"))
    open(os.path.join(j, "Appris le 2026-12-24.md"), "w", encoding="utf-8").write("# Appris\n- 10:02 · retenu : ma tante [[Odette]] habite à Trifouilly\n- 10:05 · retenu : le chien s'appelle Biscuit\n")
    open(os.path.join(B, ".trash", "Odette.md"), "w", encoding="utf-8").write("---\njarvis: lien\n---\n# Odette\n- ma tante [[Odette]] habite à Trifouilly\n")
    open(os.path.join(B, ".trash", "Perso.md"), "w", encoding="utf-8").write("# à moi\n- ma tante Odette habite à Trifouilly\n")
    with contextlib.redirect_stdout(io.StringIO()): OM._noter_oublis(B, ["ma tante Odette habite à Trifouilly"])
    tout = "".join(open(os.path.join(j, x), encoding="utf-8").read() for x in os.listdir(j))
    v("Trifouilly" not in tout and "Biscuit" in tout and "un souvenir oublié" in tout, "journal : l'heure seulement, les autres lignes gardées", tout)
    v(not os.path.exists(os.path.join(B, ".trash", "Odette.md")) and os.path.exists(os.path.join(B, ".trash", "Perso.md")), "corbeille : la note de Jarvis part, celle de la personne reste")
finally:
    OM.dossier_memoire, O._dans = v1, v2
# listes
def vide():
    with contextlib.redirect_stdout(io.StringIO()): P._ecrire_listes({})
vide(); r = dire("crée une liste vacances"); v("vacances" in P._lire_listes(), "« crée une liste vacances »", r)
r = dire("ajoute maillot de bain et crème solaire à la liste vacances"); v(len(P._lire_listes()["vacances"]) == 2, "deux choses ajoutées", r)
r = dire("lis la liste vacances"); v("maillot de bain" in r and "crème solaire" in r, "« lis la liste vacances »", r)
r = dire("enlève la crème solaire de la liste vacances"); v(P._lire_listes()["vacances"] == ["maillot de bain"], "enlever", r)
r = dire("quelles sont mes listes"); v("vacances" in r, "« quelles sont mes listes »", r)
r = dire("supprime la liste vacances"); v("oui" in r.lower() and "vacances" in P._lire_listes(), "supprimer : demande", r); dire("oui"); v("vacances" not in P._lire_listes(), "puis « oui »")
r = dire("ajoute une tente à la liste camping"); v(P._lire_listes().get("camping") == ["une tente"], "liste créée en ajoutant", r)
v(L.commande("c'est quoi la liste de Schindler", lambda f: None) is None and "courses" not in dire("c'est quoi la liste de Schindler"), "« la liste de Schindler » : pas la liste de courses")
vide(); [dire(f"ajoute {a} à la liste de courses") for a in ("deux paquets de pâtes", "trois tomates", "500 grammes de farine", "un kilo de pommes de terre")]
r = dire("enlève les pâtes de la liste"); v(not any("pâtes" in x for x in P._lire_listes()["courses"]), "« deux paquets de pâtes » enlevés par leur nom", r)
r = dire("ajoute 1,5 litre de lait à ma liste de courses"); v("1,5 litre de lait" in P._lire_listes()["courses"], "« 1,5 litre de lait » : un seul article", (r, P._lire_listes()))
vide(); r = dire("ajoute du lait, non pardon, du beurre à ma liste"); v(P._lire_listes().get("courses") == ["du beurre"], "se reprendre", (r, P._lire_listes()))
dire("ajoute du beurre à ma liste, sauf s'il y est déjà"); v(P._lire_listes()["courses"] == ["du beurre"], "« sauf s'il y est déjà »", P._lire_listes())
v(L.reprise("rappelle-moi demain à 9 heures, non plutôt 10 heures, d'appeler le garage") == "rappelle-moi demain à 10 heures d'appeler le garage", "rappel : 10 heures", L.reprise("rappelle-moi demain à 9 heures, non plutôt 10 heures, d'appeler le garage"))
for q in ("ajoute du chocolat non sucré à ma liste", "ajoute du riz, des pâtes et du sel à ma liste", "rappelle-moi demain à 15 heures d'appeler Paul", "mets un réveil à 7 heures"):
    v(L.reprise(q) == q, f"« {q} » : inchangé", L.reprise(q))
vide(); D.etat["dictee"] = False
for q in ("fais-moi une liste de courses", "du pain", "non, pas du pain", "euh", "attends deux secondes", "du beurre et des œufs", "non pas du beurre, de la margarine", "oups je me suis trompé", "remplace les œufs par du tofu", "il faut aussi du lait", "maman est au téléphone", "trois pommes et un kilo de farine", "c'est bon merci"):
    dire(q)
l = " ".join(P._lire_listes().get("courses", [])).lower(); v(all(x in l for x in ("margarine", "tofu", "lait", "pommes", "farine")) and not any(x in l for x in ("pain", "beurre", "euh", "maman", "trompé", "secondes")) and not D.etat["dictee"], "dictée : seulement les articles", l)
print("TOTAL", sum(ok), "sur", len(ok)); sys.exit(0 if all(ok) else 1)
