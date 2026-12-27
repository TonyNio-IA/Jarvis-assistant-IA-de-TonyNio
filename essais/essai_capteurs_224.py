# -*- coding: utf-8 -*-
"""2.24 : capteurs Home Assistant en LECTURE SEULE : humidité, batterie, mouvement, présence, ouverture de porte ou de fenêtre.
Logement FICTIF, faux serveur en mémoire : aucun réseau, aucun appareil, aucune fenêtre, aucun ordre. Cas positifs et négatifs."""
import builtins
import contextlib
import getpass
import io
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_assistants
import jarvis_enfant
import jarvis_extras
import jarvis_mails
import jarvis_maison as h
import jarvis_maison_ui as ui

ok, partie = [], [""]


def verifier(cond, nom, detail=""):
    ok.append((partie[0], bool(cond)))
    print(("OK    " if cond else "NON   ") + partie[0] + " | " + nom + (f"  → {str(detail)[:300]}" if not cond else ""), flush=True)


def capteur(ident, etat, classe=None, unite=None, nom="", **plus):
    return {"entity_id": ident, "state": etat, "attributes": {**({"device_class": classe} if classe else {}), **({"unit_of_measurement": unite} if unite else {}), "friendly_name": nom, **plus}}


NOMS = {"humidite salon": "sensor.hum_salon", "humidite salle de bain": "sensor.hum_sdb", "batterie capteur entree": "sensor.pile_entree", "batterie salon": "binary_sensor.pile_salon",
        "mouvement salon": "binary_sensor.mvt_salon", "mouvement couloir": "binary_sensor.mvt_couloir", "presence bureau": "binary_sensor.pres_bureau", "porte entree": "binary_sensor.porte_entree",
        "fenetre salon": "binary_sensor.fen_salon", "fenetre chambre": "binary_sensor.fen_chambre", "temperature salon": "sensor.temp_salon", "lumiere salon": "light.salon"}
CFG, etat, ordres, lectures, panne, profil = {"appareils": {}}, {}, [], [], [None], ["fictif"]


def remise(noms=None, **changes):
    CFG["appareils"] = dict(NOMS if noms is None else noms)
    etat.clear()
    for e in (capteur("sensor.hum_salon", "54.6", "humidity", "%"), capteur("sensor.hum_sdb", "70", "humidity", "%"), capteur("sensor.pile_entree", "12", "battery", "%", "Porte entrée batterie"),
              capteur("binary_sensor.pile_salon", "off", "battery"), capteur("binary_sensor.mvt_salon", "on", "motion"), capteur("binary_sensor.mvt_couloir", "off", "motion"),
              capteur("binary_sensor.pres_bureau", "on", "occupancy"), capteur("binary_sensor.porte_entree", "off", "door", None, "Porte d'entrée"), capteur("binary_sensor.fen_salon", "on", "window"),
              capteur("binary_sensor.fen_chambre", "off", "opening"), capteur("sensor.temp_salon", "21", "temperature", "°C"), capteur("light.salon", "off")):
        etat[e["entity_id"]] = e
    etat.update(changes)
    for l in (ordres, lectures):
        l.clear()
    panne[0], profil[0] = None, "fictif"


def appel(cfg, chemin, donnees=None):
    if donnees is not None:
        ordres.append((chemin, donnees))
        return []
    lectures.append(chemin)
    if panne[0]:
        raise panne[0]
    return list(etat.values()) if chemin == "states" else json.loads(json.dumps(etat[chemin.split("/")[-1]]))


pieces = [patch.object(h, "appel", appel), patch.object(h, "charger", lambda p: CFG), patch.object(jarvis_mails, "profil_actif", lambda: profil[0]),
          patch.object(jarvis_enfant, "actif", lambda: False), patch.object(jarvis_extras, "invite", lambda: False)]
for p in pieces: p.start()
f = h.fichier("fictif"); f.parent.mkdir(parents=True, exist_ok=True)


def lire(phrase, attendu, nb=1, noms=None, sans=(), **changes):
    remise(noms, **changes)
    r = str(h.commande(phrase))
    verifier(all(a in r for a in ([attendu] if isinstance(attendu, str) else attendu)) and not any(x in r for x in sans) and not ordres and (nb is None or len(lectures) == nb), f"« {phrase} »", (r, lectures, ordres))
    return r


# =============================================================== 1. rien d'associé
partie[0] = "rien d'associé"
for phrase, mot in (("quelle est l'humidité du salon", "d'humidité"), ("y a-t-il quelqu'un dans le salon", "présence"), ("est-ce que la porte de l'entrée est fermée", "porte"), ("il y a du mouvement dans la cuisine", "mouvement"),
                    ("quel est le niveau de batterie du capteur du salon", "batterie"), ("est-ce que la fenêtre de la chambre est bien fermée", "fenêtre")):
    remise({})
    r = str(h.commande(phrase, signaler_absence=True))
    verifier("Aucun capteur" in r and mot in r and "n'est associé à ce profil" in r and not lectures, f"« {phrase} » : le dit, rien lu", r)
    verifier(h.commande(phrase) is None, "   sonde directe : silencieuse, comme pour la température")
f.write_text("fictif")

# =============================================================== 2. lectures
partie[0] = "lecture"
for phrase in ("quelle est l'humidité du salon", "quel est le taux d'humidité dans le salon ?", "il y a combien d'humidité dans le salon", "quel taux d'humidité il y a dans le salon", "Jarvis, l'humidité du salon"):
    lire(phrase, "l'humidité du salon est de 54,6 pour cent")
lire("quelle est l'humidité de la salle de bain", "l'humidité de la salle de bain est de 70 pour cent")
for phrase in ("quelle est la batterie du capteur de l'entrée", "quel est le niveau de batterie du capteur de l'entrée", "combien de batterie il reste au capteur de l'entrée"):
    lire(phrase, "la batterie du capteur de l'entrée est à 12 pour cent")
lire("la batterie du détecteur du salon est faible ?", "la batterie du salon n'est pas signalée faible")
lire("la batterie du capteur du salon est faible ?", "est signalée faible", sans=("n'est pas",), **{"binary_sensor.pile_salon": capteur("binary_sensor.pile_salon", "on", "battery")})
for phrase in ("est-ce qu'il y a du mouvement dans le salon", "y a-t-il un mouvement au salon", "est-ce que ça bouge dans le salon", "le détecteur du salon détecte quelque chose ?"):
    lire(phrase, "le capteur de mouvement du salon détecte un mouvement")
lire("il y a du mouvement dans le couloir", "ne détecte aucun mouvement")
lire("est-ce qu'il y a quelqu'un dans le bureau", ("le capteur de présence du bureau indique une présence", "sans certitude"))
lire("le bureau est vide ?", ("n'indique aucune présence", "sans certitude"), **{"binary_sensor.pres_bureau": capteur("binary_sensor.pres_bureau", "off", "presence")})
for phrase in ("est-ce que la porte de l'entrée est fermée", "la porte d'entrée est ouverte ?", "la porte est bien fermée ?", "j'ai laissé la porte d'entrée ouverte ?"):
    lire(phrase, "la porte de l'entrée est fermée")
lire("est-ce que la fenêtre du salon est bien fermée", "la fenêtre du salon est ouverte")
lire("la fenêtre de la chambre est ouverte ?", "la fenêtre de la chambre est fermée")
lire("quelles fenêtres de la maison sont ouvertes", ("ouvertes : la fenêtre du salon", "fermées : la fenêtre de la chambre"), 2)
lire("est-ce que toutes les fenêtres de la maison sont fermées", ("ouvertes : la fenêtre du salon",), 2)
lire("quelles portes sont ouvertes", "fermées : la porte de l'entrée", 1)

# =============================================================== 3. un mouvement n'est pas une présence, un état absent n'est rien d'autre
partie[0] = "prudence"
lire("est-ce qu'il y a quelqu'un dans le salon", ("détecte un mouvement", "ne prouve pas que quelqu'un est là"), sans=("indique une présence", "oui"))
lire("y a-t-il quelqu'un dans le couloir", ("ne détecte aucun mouvement", "quelqu'un peut être là sans bouger"), sans=("personne",))
lire("il y a quelqu'un à la maison", ("sans certitude", "ne prouve pas"), 3)
DOUTEUX = (("indisponible", "unavailable", {}), ("inconnu", "unknown", {}), ("vide", "", {}), ("restauré", "off", {"restored": True}), ("supposé", "off", {"assumed_state": True}), ("état étrange", "peut-être", {}))
for nom, valeur, plus in DOUTEUX:
    for phrase, ident, classe, dit, jamais in (("la porte d'entrée est fermée ?", "binary_sensor.porte_entree", "door", "je ne sais pas si elle est ouverte ou fermée", ("est fermée", "est ouverte")),
                                               ("la fenêtre du salon est ouverte ?", "binary_sensor.fen_salon", "window", "je ne sais pas si elle est ouverte ou fermée", ("est fermée", "est ouverte")),
                                               ("est-ce qu'il y a quelqu'un dans le bureau", "binary_sensor.pres_bureau", "occupancy", "je ne sais pas si quelqu'un est là", ("aucune présence", "indique", "personne")),
                                               ("il y a du mouvement dans le salon", "binary_sensor.mvt_salon", "motion", "je ne sais pas si quelque chose bouge", ("aucun mouvement", "détecte"))):
        remise(**{ident: capteur(ident, valeur, classe, **plus)})
        r = str(h.commande(phrase))
        reste = r.replace(dit, "")                        # sans la phrase de doute elle-même, aucune affirmation ne doit rester
        verifier("aucun état disponible" in r and dit in r and not any(j in reste for j in jamais), f"état {nom} : « {phrase} » ne conclut rien", r)
for valeur in ("unavailable", "unknown", "", "nan", "inf", "-1", "101", "sec"):
    for phrase, ident, classe in (("quelle est l'humidité du salon", "sensor.hum_salon", "humidity"), ("quelle est la batterie du capteur de l'entrée", "sensor.pile_entree", "battery")):
        remise(**{ident: capteur(ident, valeur, classe, "%")})
        r = str(h.commande(phrase))
        verifier("aucun état disponible" in r and "pour cent" not in r, f"valeur « {valeur} » : aucun chiffre ({classe})", r)
lire("quelle est l'humidité du salon", "est de 0 pour cent", **{"sensor.hum_salon": capteur("sensor.hum_salon", "0", "humidity", "%")})
for nom, faux in (("autre type", capteur("binary_sensor.porte_entree", "off", "lock")), ("type absent", capteur("binary_sensor.porte_entree", "off")), ("porte de garage", capteur("binary_sensor.porte_entree", "off", "garage_door")),
                  ("devenue serrure", capteur("binary_sensor.porte_entree", "off", "door", None, "Serrure entrée")), ("fenêtre", capteur("binary_sensor.porte_entree", "off", "window"))):
    lire("la porte d'entrée est fermée ?", "n'annonce plus un capteur de ce type", sans=("est fermée",), **{"binary_sensor.porte_entree": faux})
for unite in (None, "g/m³", "V"):
    lire("quelle est l'humidité du salon", "n'annonce plus", sans=("pour cent",), **{"sensor.hum_salon": capteur("sensor.hum_salon", "54", "humidity", unite)})
lire("la porte d'entrée est fermée ?", "aucun état disponible", **{"binary_sensor.porte_entree": capteur("binary_sensor.autre", "off", "door")})
remise(); panne[0] = ConnectionRefusedError("simulé")
r = str(h.commande("est-ce que toutes les fenêtres de la maison sont fermées"))
verifier("ne répond pas" in r and "fermée" not in r and len(lectures) == 1, "serveur coupé : une seule attente, rien d'inventé", (r, lectures))
remise(); panne[0] = ConnectionRefusedError("simulé")
r = str(h.commande("y a-t-il quelqu'un dans le bureau"))
verifier("ne répond pas" in r and "je ne sais pas si quelqu'un est là" in r, "serveur coupé : la présence reste inconnue", r)
for panne_dite in (TimeoutError("simulé"), OSError(10065, "simulé")):
    remise(); panne[0] = panne_dite
    r = str(h.commande("quelles portes sont ouvertes"))
    verifier("ne répond pas" in r and len(lectures) == 1, f"{type(panne_dite).__name__} : serveur injoignable, dit comme tel", r)
remise(); CFG["appareils"]["fenetre cave"] = "binary_sensor.supprime"
d_origine = h.appel


def supprime(cfg, chemin, donnees=None):
    if chemin.endswith("supprime"):
        raise OSError("Réponse du serveur domotique refusée.")
    return d_origine(cfg, chemin, donnees)


with patch.object(h, "appel", supprime):
    r = str(h.commande("est-ce que toutes les fenêtres de la maison sont fermées"))
verifier("état inconnu : la fenêtre de la cave" in r and "ouvertes : la fenêtre du salon" in r and "ne répond pas" not in r, "un capteur supprimé : état inconnu, les autres sont lus", r)
lire("est-ce que toutes les fenêtres de la maison sont fermées", ("état inconnu : la fenêtre de la chambre", "ouvertes : la fenêtre du salon"), 2, sans=("fermées : ",),
     **{"binary_sensor.fen_chambre": capteur("binary_sensor.fen_chambre", "unavailable", "opening")})

# =============================================================== 4. noms ambigus, voisins
partie[0] = "noms"
AMBIGU = {"porte entree": "binary_sensor.porte_entree", "porte cave": "binary_sensor.fen_chambre"}
r = lire("la porte est ouverte ?", ("Quelle porte", "l'entrée", "la cave"), 0, AMBIGU)
r = lire("la fenêtre de la chambre est fermée ?", ("sous ce nom", "chambre parents", "chambre enfants"), 0, {"fenetre chambre parents": "binary_sensor.fen_salon", "fenetre chambre enfants": "binary_sensor.fen_chambre"})
r = lire("quelle est la batterie du capteur du salon", "Plusieurs capteurs correspondent", 0, {"batterie capteur salon": "sensor.pile_entree", "batterie detecteur salon": "binary_sensor.pile_salon"})
r = lire("quelle est l'humidité de la cuisine", ("sous ce nom", "l'humidité du salon"), 0)
for phrase in ("la fenêtre est ouverte", "quelles fenêtres sont ouvertes", "la fenêtre de chrome est ouverte", "quelle est l'humidité dehors", "quel est le taux d'humidité à Lyon", "quel est le niveau de la batterie",
               "quelle est la batterie du téléphone", "quelle est la batterie du PC", "est-ce que quelqu'un me regarde", "le verre est vide", "la porte des étoiles est ouverte", "ferme la fenêtre", "est-ce que la porte d'entrée est verrouillée",
               "y a-t-il quelqu'un", "il y a quelqu'un dans ma vie", "la poubelle est vide"):
    remise()
    verifier(h._capteurs(h.normaliser(phrase), True) is h._RIEN and not lectures, f"« {phrase} » : laissé aux autres modules")
remise()
r = str(h.commande("quels appareils sont associés"))
verifier("porte entree" in r and "lecture seule" in r, "l'inventaire dit que les capteurs sont en lecture seule", r)
for phrase in ("quelle température fait-il dans le salon", "allume la lumière du salon"):
    remise()
    r = str(h.commande(phrase))
    verifier(("21 degrés" in r) if "temp" in phrase else [o[1]["entity_id"] for o in ordres] == ["light.salon"], f"« {phrase} » : comme avant", (r, ordres))

# =============================================================== 5. protections
partie[0] = "protections"
SENSIBLES = ("est-ce que la porte de l'entrée est fermée", "y a-t-il quelqu'un dans le bureau", "il y a du mouvement dans le salon", "quelle est l'humidité du salon", "quelle est la batterie du capteur de l'entrée")
for module, cle in ((jarvis_enfant, "actif"), (jarvis_extras, "invite")):
    for phrase in SENSIBLES + ("la porte est ouverte ?", "quelles portes sont ouvertes"):
        with patch.object(module, cle, lambda: True):
            remise()
            r = h.commande(phrase, signaler_absence=True)
        verifier((r is None or "réservé au profil adulte" in r) and not lectures, f"{module.__name__} : « {phrase} » refusé, rien lu", r)
for phrase in SENSIBLES:
    remise(); profil[0] = "autre"
    r = str(h.commande(phrase, signaler_absence=True))
    verifier("n'est associé à ce profil" in r and not lectures, f"autre profil : « {phrase} » ne lit pas les capteurs du premier", r)
for phrase in ("ouvre la porte de l'entrée", "ferme la porte de l'entrée", "ferme la fenêtre du salon", "ouvre la fenêtre du salon", "verrouille la porte d'entrée", "déverrouille la porte d'entrée", "éteins le capteur du salon", "désactive le détecteur de mouvement du salon",
               "allume le capteur de présence du bureau", "active l'alarme", "désactive l'alarme", "ouvre le portail", "ouvre la porte du garage", "éteins la porte de l'entrée", "coupe la batterie du capteur de l'entrée", "mets l'humidité du salon à 50 %"):
    remise()
    r = h.commande(phrase, signaler_absence=True)
    verifier(not ordres and "confirmé" not in str(r), f"« {phrase} » : aucun ordre par la maison", (r, ordres))
remise({"lumiere salon": "binary_sensor.mvt_salon", "prise bureau": "sensor.hum_salon", "volet salon": "binary_sensor.fen_salon", "tele salon": "binary_sensor.pres_bureau", "aspirateur maison": "binary_sensor.porte_entree"})
for phrase in ("allume la lumière du salon", "éteins la prise du bureau", "ferme le volet du salon", "éteins la télé du salon", "lance l'aspirateur", "éteins toutes les lumières"):
    h.commande(phrase)
verifier(not ordres, "association falsifiée (nom d'appareil vers un capteur) : jamais d'ordre", ordres)
remise({"porte entree": "lock.entree", "presence bureau": "alarm_control_panel.maison", "fenetre salon": "cover.portail", "humidite salon": "climate.salon"})
for phrase in ("la porte d'entrée est fermée ?", "y a-t-il quelqu'un dans le bureau", "la fenêtre du salon est ouverte ?", "quelle est l'humidité du salon"):
    h.commande(phrase)
verifier(not ordres and not lectures, "association falsifiée (capteur vers serrure, alarme, portail) : ni lu ni commandé", (ordres, lectures))
for classe in ("lock", "alarm_control_panel", "cover", "binary_sensor", "sensor"):
    verifier(classe not in h._TYPES, f"« {classe} » absent des appareils pilotés par un ordre simple")

# =============================================================== 6. choix et autorisation
partie[0] = "association"
CATALOGUE = [capteur("sensor.h1", "50", "humidity", "%", "Salon humidité"), capteur("sensor.b1", "80", "battery", "%", "Porte entrée batterie"), capteur("binary_sensor.m1", "off", "motion", None, "Salon"),
             capteur("binary_sensor.p1", "off", "occupancy", None, "Bureau"), capteur("binary_sensor.d1", "off", "door", None, "Porte d'entrée"), capteur("binary_sensor.o1", "off", "opening", None, "Contact"),
             capteur("binary_sensor.d2", "off", "door", None, "Entrée"), capteur("sensor.t1", "20", "temperature", "°C", "Salon"), capteur("light.l1", "off", None, None, "Lampe")]
REFUSES = [capteur("binary_sensor.g1", "off", "door", None, "Porte de garage"), capteur("binary_sensor.g2", "off", "garage_door", None, "Entrée"), capteur("binary_sensor.g3", "off", "opening", None, "Portail"),
           capteur("binary_sensor.s1", "off", "lock", None, "Entrée"), capteur("binary_sensor.s2", "off", "door", None, "Serrure"), capteur("binary_sensor.s3", "off", "motion", None, "Alarme salon"), capteur("binary_sensor.f1", "off", "smoke"),
           capteur("binary_sensor.f2", "off", "gas"), capteur("binary_sensor.x1", "off"), capteur("sensor.x2", "3", "battery", "V"), capteur("sensor.x3", "3", "humidity"), capteur("sensor.x4", "3", "power", "W"), capteur("binary_sensor.u1", "unavailable", "door"),
           capteur("lock.l1", "locked", None, None, "Entrée"), capteur("alarm_control_panel.a1", "armed_home"), capteur("light.porte", "off", None, None, "Lampe porte"), capteur("switch.porte", "off", "outlet"), capteur("sensor.t2", "20", "temperature", "°C", "Porte four")]


def ouvrir(anciens=None):
    f.unlink(missing_ok=True)
    CFG.clear(); CFG.update(url="https://maison.invalid:8123", jeton="fictif", appareils=dict(anciens or {}))
    if anciens:
        f.write_text("fictif")
    with patch.object(ui, "_profil", lambda: profil[0]), patch.object(h, "appel", lambda cfg, chemin, donnees=None: CATALOGUE + REFUSES):
        a = ui.Association()
        a.tester("https://maison.invalid:8123", "fictif")
    return a


def autoriser(a, ident, piece):
    with patch.object(ui, "_profil", lambda: profil[0]):
        try:
            a.autoriser(ident, piece)
            return ""
        except (ValueError, PermissionError) as e:
            return str(e) or type(e).__name__


def enregistrer(a):
    with patch.object(ui, "_profil", lambda: profil[0]), patch.object(jarvis_assistants, "chiffrer_cle", lambda s: s.encode().hex()):
        a.enregistrer()
    return json.loads(bytes.fromhex(f.read_text()).decode())["appareils"]


a = ouvrir()
verifier(set(a.catalogue) == {e["entity_id"] for e in CATALOGUE}, "proposés : les capteurs validés, et eux seuls", set(a.catalogue) ^ {e["entity_id"] for e in CATALOGUE})
verifier(not a.choix, "rien n'est autorisé tant que la personne n'a pas choisi")
for ident, piece, dit in (("sensor.h1", "Salon", ""), ("sensor.b1", "porte entrée", ""), ("binary_sensor.m1", "Salon", ""), ("binary_sensor.p1", "Bureau", ""), ("binary_sensor.d1", "Entrée", ""),
                          ("binary_sensor.o1", "chambre", "porte ou une fenêtre"), ("binary_sensor.o1", "fenêtre chambre", ""), ("binary_sensor.d2", "entrée", "déjà pris"), ("binary_sensor.d2", "porte garage", "nom de pièce"),
                          ("binary_sensor.d2", "alarme", "nom de pièce"), ("binary_sensor.d2", "", "nom de pièce"), ("binary_sensor.g1", "salon", "appareil disponible"), ("lock.l1", "entrée", "appareil disponible"), ("light.l1", "porte", "nom de pièce")):
    r = autoriser(a, ident, piece)
    verifier((dit in r) if dit else not r, f"autoriser {ident} « {piece} » : {dit or 'accepté'}", r)
attendu = {"humidite salon": "sensor.h1", "batterie porte entree": "sensor.b1", "mouvement salon": "binary_sensor.m1", "presence bureau": "binary_sensor.p1", "porte entree": "binary_sensor.d1", "fenetre chambre": "binary_sensor.o1"}
r = enregistrer(a)
verifier(r == attendu, "enregistré : seulement les capteurs choisis, avec leur pièce", r)
a = ouvrir({**attendu, "temperature salon": "sensor.t1", "lumiere salon": "light.l1"})
verifier(enregistrer(a) == {**attendu, "temperature salon": "sensor.t1", "lumiere salon": "light.l1"}, "rouvrir puis enregistrer : aucune association changée")
a = ouvrir({"porte chambre": "binary_sensor.o1"})
verifier(not autoriser(a, "binary_sensor.o1", "bureau") and enregistrer(a) == {"porte bureau": "binary_sensor.o1"}, "type déjà précisé (porte) : gardé quand on change la pièce")
a = ouvrir()
profil[0] = "autre"
verifier(autoriser(a, "sensor.h1", "salon") == "PermissionError", "profil changé pendant le choix : refusé")
profil[0] = "fictif"
rep, dits = iter(["https://maison.invalid:8123", "NUM binary_sensor.d1", "entrée", "NUM binary_sensor.o1", "salon", "NUM binary_sensor.o1", "fenêtre salon", "NUM sensor.h1", "garage", "NUM sensor.t1", "salon", "", "oui"]), []


def saisie(*_):
    r = next(rep)
    return r if not r.startswith("NUM ") else next(str(d[0]) for d in dits if len(d) > 1 and d[1] == r[4:])


f.unlink(missing_ok=True)
with patch.object(builtins, "input", saisie), patch.object(getpass, "getpass", lambda *_: "fictif"), patch.object(h, "_verifier_contexte", lambda: None), patch.object(h, "appel", lambda *_: CATALOGUE + REFUSES), \
        patch.object(jarvis_assistants, "chiffrer_cle", lambda s: s.encode().hex()), patch.object(builtins, "print", lambda *x, **k: dits.append(x)):
    h.associer()
r = json.loads(bytes.fromhex(f.read_text()).decode())["appareils"]
verifier(r == {"porte entree": "binary_sensor.d1", "fenetre salon": "binary_sensor.o1", "temperature salon": "sensor.t1"}, "outil en console : mêmes règles", (r, dits))
verifier({d[1] for d in dits if len(d) > 1 and isinstance(d[0], int)} == set(a.catalogue), "outil en console : mêmes capteurs proposés que la fenêtre")

# =============================================================== 7. par tout l'aiguillage de Jarvis
partie[0] = "aiguillage"
CFG.clear(); f.write_text("fictif")


def parcours(phrase):
    with contextlib.redirect_stdout(io.StringIO()):
        traitee, r, effets = b.essayer(phrase)
    return str(r), effets


for phrase, attendu in (("quelle est l'humidité du salon", "54,6 pour cent"), ("quel est le niveau de batterie du capteur de l'entrée", "12 pour cent"), ("quelle est la batterie du capteur de l'entrée", "12 pour cent"),
                        ("est-ce qu'il y a quelqu'un dans le salon", "ne prouve pas"), ("est-ce que la porte d'entrée est fermée", "est fermée"), ("est-ce que la fenêtre du salon est bien fermée", "est ouverte")):
    remise()
    r, effets = parcours(phrase)
    verifier(attendu.lower() in r.lower() and not effets and not ordres, f"« {phrase} » : réponse locale, aucun effet", (r, effets))
remise()
r, effets = parcours("quel est le niveau de la batterie")
verifier("PC" in r and not lectures, "« niveau de la batterie » : toujours celle du PC", r)
f.unlink(missing_ok=True); remise({})
for phrase in ("quel est le niveau de batterie du capteur du salon", "est-ce qu'il y a quelqu'un dans la cuisine"):
    r, effets = parcours(phrase)
    verifier("Aucun capteur" in r and not effets, f"rien d'associé, « {phrase} » : le dit, sans Internet ni batterie du PC", (r, effets))

for p in reversed(pieces): p.stop()
for nom in dict.fromkeys(p for p, _ in ok):
    n = [c for p, c in ok if p == nom]
    print(f"BILAN {nom} : {sum(n)} sur {len(n)}")
print(f"{sum(c for _, c in ok)} réussis, {len(ok) - sum(c for _, c in ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(c for _, c in ok) else 1)
