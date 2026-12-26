# -*- coding: utf-8 -*-
"""2.23, lot 21 : suites de demande, petites demandes, garde-fous (n° 18, 73, 116, 126, 154, 201, 214, 216, 219, 254, 265, 273, 281, 305, 306, 308, 328, 335, 339, 353, 360). Phrases inventées, bac à sable, rien ne s'ouvre."""
import contextlib, datetime, io, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_demandes223_b as B, jarvis_langage as L, jarvis_apprentissage as A, jarvis_affichage as AF, jarvis_local as LO, jarvis_ps5 as P, jarvis_foyer as FO, jarvis_ia_locale as IA, jarvis_assistants as AS, jarvis_courant as CO
ok = []
def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK   " if cond else "NON  ", nom, "" if cond else f"| {str(detail)[:300]}")
def dire(t):
    with contextlib.redirect_stdout(io.StringIO()): return str(c.commande_instantanee([t], annoncer=lambda *a, **k: None))
def suite(*l):
    c._annuler_confirmation()
    return [dire(t) for t in l]

# --- images : filtre de Google toujours demandé, photos de la personne sur son PC
x = L.repondre("montre-moi des images de chats"); v(x is None, "images : la recherche habituelle, avec le filtre de Google", x)
v(L.repondre("cherche des photos de mon voyage") is None, "« des photos de mon voyage » : pas sur Google"); v(L.repondre("montre-moi des images de chats", enfant=True) is None, "enfant : les règles du mode enfant")
r = suite("reviens au début de la page"); v("navigateur" in r[0], "« reviens au début de la page » sans navigateur : dit", r)

# --- suites
r = suite("ajoute du lait à la liste de courses", "non pas du lait, du beurre", "lis ma liste de courses"); v("beurre" in r[2] and "lait" not in r[2], "« non pas du lait, du beurre »", r)
r = suite("monte le son", "ajoute des citrons à ma liste", "annule ce que tu viens de faire", "lis ma liste de courses"); v("citrons" not in r[3], "« annule ce que tu viens de faire » : le dernier ajout", r)
r = suite("mets un minuteur de 10 minutes", "et dans 5 minutes aussi", "où en est mon minuteur"); v("5 minutes" in r[1] and "minuteur" in r[2].lower() and "encore" in r[2], "deuxième minuteur, puis « où en est mon minuteur »", r)
r = suite("si je dis ouvre Chrome, qu'est-ce que tu comprends"); v("ouvre Chrome" in r[0] and "pas fait" in r[0], "« si je dis ouvre Chrome… »", r)
r = suite("mon chat s'appelle Félix", "oui", "comment s'appelle mon chat"); v("?" in r[0] and "Félix" in r[2], "une chose dite : proposée, puis retrouvée", r)
r = suite("note que je dois acheter des piles", "note que je dois acheter des piles", "supprime une des deux notes sur les piles"); v("?" in r[2] and "piles" in r[2], "une des deux notes : demandé avant", r)

# --- petites demandes
for q, a in (("bon anniversaire", "Merci"), ("de rien", "service"), ("divise 250 grammes par 3", "83,33"), ("divise 300 grammes par 3", "100 grammes"), ("3 cuillères à soupe en millilitres", "45"), ("deux cuillères à café en millilitres", "10"), ("3 cuillères à soupe en centilitres", "4,5"),
             ("les régions de France", "Occitanie"), ("les départements bretons", "Morbihan"), ("les départements d'Île-de-France", "Yvelines")):
    x = B.repondre(q); v(x and x[0] == "dire" and a in x[1], f"« {q} »", x)
for q in ("les départements de la galaxie", "mon chat est malade", "divise la liste en deux", "traduis bonjour en anglais", "mets le thème galaxie", "mets un minuteur de 5 minutes", "supprime la note sur les piles", "comment s'appelle mon chat", "ma sœur s'appelle comment"):
    x = B.repondre(q); v(x is None, f"« {q} » : laissé", x)
x = B.repondre("mets mon thème coucher de soleil"); v("pas de thème" in x[1], "thème inconnu : dit", x)
AF._presse_papiers = lambda: "Bonjour à tous"; x = B.repondre("traduis le texte copié en anglais"); v(x[0] == "ouvrir" and "Bonjour" in x[1] and "tl=en" in x[1], "traduire le texte copié", x)
AF._presse_papiers = lambda: ""; x = B.repondre("traduis le texte copié en anglais"); v("Rien n'est copié" in x[1], "rien de copié : dit", x)
r = suite("crée une routine du matin", "annule"); v("première action" in r[0], "« crée une routine du matin »", r)

# --- rendez-vous du même jour déjà passé : la semaine suivante
J = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")[datetime.date.today().weekday()]
if time.localtime().tm_hour >= 1:
    with contextlib.redirect_stdout(io.StringIO()): x = FO.commande_ajout(f"j'ai dentiste {J} à 0 h 05", lambda t: (0, 5))
    q = max(e["quand"] for e in FO._lire(FO.FICHIER_CALENDRIER, [])); v("noté" in x and 5 * 86400 < q - time.time() < 7 * 86400, "jour d'aujourd'hui, heure passée : la semaine prochaine", x)

# --- apprentissage : rien de proposé entre deux phrases sans rapport
v(not A._meme_verbe("cree un fichier texte", "ouvre le fichier essai") and not A._meme_verbe("mon chat s appelle felix", "comment s appelle mon chat") and A._meme_verbe("lance chrome", "ouvre chrome") and A._meme_verbe("musique", "mets de la musique"), "même sens demandé avant d'apprendre")

# --- divers
v(AF._rgb("#0f0") == (0, 255, 0) and AF._rgb("4aa3ff") == (74, 163, 255) and AF._rgb((1, 2, 3)) == (1, 2, 3) and AF._rgb("rouge") == (74, 163, 255) and AF._rgb("#ff0000") == (255, 0, 0), "couleurs dans un autre format : jamais de plantage")
m = datetime.datetime(2026, 12, 25, 12).timestamp(); v((c._jour_manque(m - 3600, m), c._jour_manque(m - 86400, m), c._jour_manque(m - 2 * 86400, m), c._jour_manque(m - 4 * 86400, m)) == ("", "hier ", "avant-hier ", "le lundi 21 décembre "), "jour d'un rappel manqué")
t0 = time.time(); dire("village" + " " * 5000 + "calme"); v(time.time() - t0 < 5, "5 000 espaces : pas de blocage", time.time() - t0)
vrai = LO.socket.create_connection; LO.socket.create_connection = lambda *a, **k: type("S", (), {"close": lambda s: None})()
LO._sites_trouves = lambda *a, **k: False; x = LO._internet(); v("panne" in x, "réseau sans sites : dit", x); LO._sites_trouves = lambda *a, **k: True; x = LO._internet(); v(x.startswith("Oui"), "tout va bien : dit", x); LO.socket.create_connection = vrai
AS.utilisable_maintenant = lambda: True; AS._utilisables = lambda d=None: [{"id": 1}]; AS.nom_affiche = lambda k: "Google Gemini"; x = IA.commande_tot("quelle IA utilises-tu"); v("Google Gemini" in str(x), "« quelle IA utilises-tu » : nommée", x)
P._consoles = lambda: []; P._demander = lambda ip, attente=1.5: ("veille", {"host-name": "PS5-Salon", "_ip": "192.0.2.9"}); vus = []; P.pilotage_disponible = lambda: True; P.allumer = lambda nom, ip, seule=True: vus.append((nom, ip)) or "J'allume la PS5."
x = P.commande("allume la ps5"); v(vus == [("PS5-Salon", "192.0.2.9")], "PS5 sans Freebox : trouvée (fausse console)", (x, vus))
print(f"{sum(ok)}/{len(ok)}")
sys.exit(0 if all(ok) else 1)
