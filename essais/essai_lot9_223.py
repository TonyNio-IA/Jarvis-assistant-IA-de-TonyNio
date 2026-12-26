# -*- coding: utf-8 -*-
"""2.23 : mode enfant (131, 132, 133, 166, 167, 172, 332, 27, 260), fichiers occupés (168, 184, 192), sauvegarde (127), mise à jour
coupée (170), agenda relié (229, 230), liste vidée après un oui (159), réponses sans IA (299). Données fictives, aucun réseau."""
import builtins, contextlib, datetime, hashlib, io, json, os, shutil, sys, tempfile, time
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="lot9_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
BONS = RATES = 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:280])


def dire(p, neuf=True):
    if neuf: c._annuler_confirmation(); c._derniere_locale.update(texte="", quand=0.0)
    del bac.bloque[:]
    with contextlib.redirect_stdout(io.StringIO()):
        return str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))


import jarvis_config, jarvis_donnees as D, jarvis_enfant as E, jarvis_profils as P


class Occupe:
    """Ce fichier est refusé à la lecture (antivirus, sauvegarde), comme Windows le fait."""
    def __init__(self, fichier): self.f = os.path.normcase(os.path.abspath(fichier))
    def __enter__(self):
        vrai = self.vrai = builtins.open
        def ouvrir(f, mode="r", *a, **k):
            if isinstance(f, (str, os.PathLike)) and os.path.normcase(os.path.abspath(f)) == self.f and "r" in mode: raise PermissionError(13, "occupé")
            return vrai(f, mode, *a, **k)
        builtins.open = ouvrir
        self.s, D.time.sleep = time.sleep, lambda s: None
    def __exit__(self, *a): builtins.open = self.vrai; D.time.sleep = self.s


# 1. la porte
A = {"https://www.google.com/search?q=armes": "safe=active", "https://www.google.fr/search?q=chats&tbm=isch": "tbm=isch", "https://www.youtube.com/results?search_query=guerre": "youtubekids.com/search?q=guerre", "https://www.youtube.com/watch?v=abc": "https://www.youtubekids.com",
     "https://youtu.be/abc": "https://www.youtubekids.com", "https://www.google.com": "safe=active", "https://www.bing.com/search?q=chien": "safe=active&q=chien", "https://www.google.com/maps/search/zoo": "https://www.google.com/maps/search/zoo", "https://fr.wikipedia.org/wiki/Chat": "https://fr.wikipedia.org/wiki/Chat", "ms-settings:sound": "ms-settings:sound"}
note(all(E.porte(a) == a for a in A), "adulte : aucune adresse changée")
E._regler(True)
for a, m in A.items(): note(m in E.porte(a), "porte : " + a, E.porte(a))
ADR = r"https?://\S+"
import re
for p in ("cherche des armes sur internet", "cherche des chats sur google", "recherche des chats sur le web", "cherche une vidéo de guerre sur youtube", "google les planètes", "fais une recherche sur les requins", "ouvre youtube", "cherche des images de chevaux sur google", "ouvre google"):
    dire(p); vues = [x for b in bac.bloque for x in re.findall(ADR, str(b))]
    note(all(("google" not in x or "safe=active" in x or "/maps" in x) and ("youtube" not in x or "youtubekids" in x) for x in vues), "mode enfant : " + p, vues)
note("n'ouvre pas" in dire("va sur amazone"), "amazone")
note("réservé" in dire("vide la corbeille"), "corbeille : refusée à un enfant", dire("vide la corbeille"))
note("adultes" in dire("vide la liste de courses"), "liste : refusée à un enfant")
for p in ("raconte-moi une histoire", "fais-moi un quiz"): note("je ne sais pas encore les faire" in dire(p), "promesse tenue : " + p, dire(p))
E._regler(False); note("tables de multiplication" in dire("active le mode enfant"), "activation : ce qui marche sans IA"); note("mode enfant est terminé" in dire("désactive le mode enfant"), "fin annoncée")

# 2. fichier du mode enfant occupé ou abîmé
E._regler(True); E._cache = (None, None)
with Occupe(E.FICHIER): note(E.actif(), "occupé : protections gardées")
E._cache = (None, None); E._connu = None
with Occupe(E.FICHIER): note(E.actif(), "occupé, sans état connu : protégé")
D._NON_LUS.clear(); E._regler(False); note(not E.actif(), "éteint par l'adulte"); E._cache = (None, None)
with Occupe(E.FICHIER): note(not E.actif(), "occupé : l'adulte n'est pas bloqué")
D._NON_LUS.clear()

# 3. profil enfant et redémarrage
P._creer("Zoé", True); P._creer("Marc", False); zoe = P._trouver("Zoé"); marc = P._trouver("Marc")
P.activer(zoe); note(E.actif() and json.load(open(P.FICHIER, encoding="utf-8")).get("enfant_en_cours") == {"profil": zoe, "avant": False}, "profil enfant noté sur le disque")


def relancer():                                       # comme un Jarvis tout neuf qui relit le disque
    P._actif = P._enfant_avant = P._reprise_notee = None; E._cache = (None, None); E._connu = None; P.reprendre()


relancer(); note(P.actif() == zoe and E.actif(), "après le redémarrage : toujours Zoé, protégée", P.actif())
r = P._passer(""); note("mode enfant est terminé" in r and not E.actif() and P.actif() is None, "quitter : annoncé, mode enfant éteint", r)
relancer(); note(P.actif() is None and not E.actif(), "redémarrage suivant : profil principal")
E._regler(True); P.activer(zoe); relancer(); P.activer(None); note(E.actif(), "mode enfant allumé par l'adulte avant : gardé"); E._regler(False)
r = P._passer(marc); note("terminé" not in r, "adulte vers adulte : rien à annoncer", r); relancer(); note(P.actif() is None, "un profil adulte n'est pas repris"); P.activer(None)
q = time.time() + 5000
with contextlib.redirect_stdout(io.StringIO()): c._ecrire_rappels([{"quand": q, "message": "Rappel : appeler le docteur", "debut": 1}, {"quand": q, "message": "Rappel : piscine", "pour": "Zoé", "debut": 1}])
P.activer(zoe); r = dire("quels sont mes rappels"); note("piscine" in r and "docteur" not in r, "l'enfant n'entend que ses rappels", r); P.activer(None); r = dire("quels sont mes rappels"); note("docteur" in r, "l'adulte les entend", r)

# 4. fichiers occupés une fois : rien n'est perdu
import jarvis_corrections as K, jarvis_telegram as TG, jarvis_tablette as TB, jarvis_foyer as F, jarvis_infos as I
K._ecrire([("imou", "ima")]); K._caches.clear()
with Occupe(K.FICHIER): K._lire_fichier(K.FICHIER); ok = K._ecrire([("x", "y")])
note(not ok and json.load(open(K.FICHIER, encoding="utf-8")) == [["imou", "ima"]], "corrections de mots gardées"); D._NON_LUS.clear(); K._caches.clear(); note(K._lire_fichier(K.FICHIER) == [("imou", "ima")], "relues ensuite")
f = jarvis_config.chemin(TG.FICHIER)
with contextlib.redirect_stdout(io.StringIO()):
    TG._ecrire(proprietaire=42, actif=True); sommeil, TG.time.sleep = TG.time.sleep, lambda s: None
    with Occupe(f): TG._ecrire(dernier=7)
    TG.time.sleep = sommeil
note(json.load(open(f, encoding="utf-8")).get("proprietaire") == 42, "Telegram toujours relié"); D._NON_LUS.clear(); TG._ecrire(dernier=8); note(json.load(open(f, encoding="utf-8")) == {"proprietaire": 42, "actif": True, "dernier": 8}, "puis écrit normalement")
for m, contenu in ((TB, {"cle": "fictive", "actif": True}), (I, {"poubelles": 1})):
    m._ecrire(contenu)
    with contextlib.redirect_stdout(io.StringIO()), Occupe(m.FICHIER):
        d = m._lire(); d["couleur"] = "rouge"
        try: m._ecrire(d)
        except OSError: pass
    note(json.load(open(m.FICHIER, encoding="utf-8")) == contenu, m.__name__ + " : rien d'effacé"); D._NON_LUS.clear()

# 5. liste de courses : un oui avant de tout effacer
dire("ajoute du lait et du pain à la liste de courses"); r = dire("vide la liste de courses"); note("2 articles" in r and "oui" in r, "vider : demande", r); dire("non", neuf=False); note("lait" in dire("lis la liste de courses"), "non : rien n'est effacé")
dire("vide la liste de courses"); r = dire("oui", neuf=False); note("est vide" in r and "vide" in dire("lis la liste de courses"), "oui : vidée", r); note("déjà vide" in dire("vide la liste de courses"), "déjà vide")

# 6. sauvegardes de la même minute
import jarvis_reglages_ui as RU
RU.DOSSIER_SAUVEGARDES = tempfile.mkdtemp(); a = RU.sauvegarder(); h = hashlib.sha256(open(a, "rb").read()).hexdigest(); b = RU.sauvegarder(); x = RU.sauvegarder()
note(len({a, b, x}) == 3 and hashlib.sha256(open(a, "rb").read()).hexdigest() == h, "la sauvegarde choisie n'est jamais écrasée", (a, b, x))

# 7. mise à jour coupée à chaque remplacement
import jarvis_appliquer_maj as M, jarvis_maj_coupee as MC
V1 = {f"m{i}.py": f"v1 {i}".encode() for i in range(12)}; V2 = {f"m{i}.py": f"v2 {i}".encode() for i in range(2, 15)}


class Coupure(BaseException): pass


def dossier():
    J = tempfile.mkdtemp(prefix="maj_"); os.makedirs(os.path.join(J, "mise_a_jour_prete", "fichiers"))
    for n, o in V1.items(): open(os.path.join(J, n), "wb").write(o)
    for n, o in V2.items(): open(os.path.join(J, "mise_a_jour_prete", "fichiers", n), "wb").write(o)
    json.dump({"version": "9.99", "fichiers": {n: hashlib.sha256(o).hexdigest().upper() for n, o in V2.items()}}, open(os.path.join(J, "mise_a_jour_prete", "plan.json"), "w")); return J


def etat(J): return {n: open(os.path.join(J, n), "rb").read() for n in os.listdir(J) if n.endswith(".py")}


vrai, bilan, melanges = os.replace, [], 0
for k in range(1, 16):
    J = dossier(); ap = M.Application(J); ap.noter = lambda m: None; ap.lire_plan(); n = [0]
    def remplacer(a, b):
        n[0] += 1
        if n[0] == k: raise Coupure()
        return vrai(a, b)
    os.replace = remplacer
    try: ap.mettre_en_place()
    except Coupure: pass
    os.replace = vrai; melanges += etat(J) not in (V1, {**V1, **V2}); r = MC.reparer(J, lambda m: None, travaille=lambda pid: False)
    bilan.append(etat(J) == V1 and (r in ("remis", "rien")) or (k == 15 and r == "remis" and etat(J) == V1)); shutil.rmtree(J, ignore_errors=True)
note(all(bilan) and melanges > 5, "coupée à chaque étape : ancienne version entière", (bilan, melanges))
J = dossier(); ap = M.Application(J); ap.noter = lambda m: None; ap.lire_plan(); ap.mettre_en_place(); note(MC.reparer(J, lambda m: None, travaille=lambda pid: True) == "en cours", "mise à jour encore au travail : on attend")
ap.temoin(False); note(MC.reparer(J, lambda m: None) == "rien" and all(etat(J)[n] == o for n, o in V2.items()), "terminée : nouvelle version gardée")
open(os.path.join(J, MC.TEMOIN), "w").write("{"); note(MC.reparer(J, lambda m: None) == "impossible", "témoin abîmé : rien n'est changé")
json.dump({"pid": 1, "remplaces": {"..\\autre.py": "0"}, "nouveaux": []}, open(os.path.join(J, MC.TEMOIN), "w")); note(MC.reparer(J, lambda m: None, travaille=lambda pid: False) == "impossible", "chemin refusé"); shutil.rmtree(J, ignore_errors=True)

# 8. agenda relié (faux agenda)
import jarvis_agenda as AG
def jours(ligne, regle, d1, d2, plus=""):
    ics = "BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:1\r\n" + ligne + "\r\n" + (f"RRULE:{regle}\r\n" if regle else "") + "SUMMARY:Essai\r\n" + plus + "END:VEVENT\r\nEND:VCALENDAR"
    AG._telecharger = lambda *a, **k: ics; return AG.evenements(datetime.datetime(*d1), datetime.datetime(*d2))
g = lambda L: [e["debut"].strftime("%d/%m %H:%M") for e in L]
paris = time.timezone == -3600
for quoi, l, regle, attendu in (("2e mardi", "DTSTART:20261208T100000", "FREQ=MONTHLY;BYDAY=2TU", ["12/01 10:00"]), ("dernier vendredi", "DTSTART:20261225T100000", "FREQ=MONTHLY;BYDAY=-1FR", ["29/01 10:00"]), ("tous les jours depuis 2010", "DTSTART:20100101T080000", "FREQ=DAILY", 30),
                                ("du lundi au vendredi", "DTSTART:20261207T090000", "FREQ=DAILY;BYDAY=MO,TU,WE,TH,FR", 21), ("une semaine sur deux", "DTSTART:20261207T090000", "FREQ=WEEKLY;INTERVAL=2", ["04/01 09:00", "18/01 09:00"]), ("simple", "DTSTART:20270112T150000", "", ["12/01 15:00"])):
    r = jours(l, regle, (2027, 1, 1), (2027, 1, 30 if quoi != "tous les jours depuis 2010" else 31)); note((len(r) == attendu) if isinstance(attendu, int) else g(r) == attendu, quoi, g(r))
if paris:
    for z, h, att in (("America/New_York", "090000", "15:00"), ("Europe/London", "100000", "11:00"), ("Europe/Paris", "140000", "14:00"), ("Romance Standard Time", "100000", "10:00")):
        r = jours(f"DTSTART;TZID={z}:20270112T{h}", "", (2027, 1, 12), (2027, 1, 13)); note(r and r[0]["debut"].strftime("%H:%M") == att, z, g(r))
r = jours("DTSTART:20270112T100000", "", (2027, 1, 12), (2027, 1, 13), "DURATION:PT30M\r\nBEGIN:VALARM\r\nSUMMARY:Alarm notification\r\nTRIGGER:-PT15M\r\nEND:VALARM\r\n"); note(r[0]["titre"] == "Essai" and (r[0]["fin"] - r[0]["debut"]).seconds == 1800, "le titre reste, la durée est lue", r)

# 9. sans IA : l'invitation deux fois par jour au plus
import jarvis_sans_ia as S
R = [S.phrase(False, lambda: i == 0) for i in range(9)]; note("branche Gemini" in R[0] and not any(m in x for x in R[1:] for m in ("Gemini", "Claude", "IA ")) and all(a != b for a, b in zip(R, R[1:])), "réponses courtes et variées", R)
note(all(S.est(x) for x in R) and "Dites" in S.INVITATION[1], "reconnues comme « pas de réponse »")
import jarvis_rates as RA
note(all(RA._NON_COMPRISE.search(RA.simple(x)) or RA._NON_FAITE.search(RA.simple(x)) or RA._ASSISTANT.search(RA.simple(x)) for x in list(S.INVITATION) + [y for p in S.COURTES for y in p]), "toujours comptées parmi les réponses ratées", [x for x in S.TOUTES if not (RA._NON_COMPRISE.search(RA.simple(x)) or RA._NON_FAITE.search(RA.simple(x)) or RA._ASSISTANT.search(RA.simple(x)))])
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
