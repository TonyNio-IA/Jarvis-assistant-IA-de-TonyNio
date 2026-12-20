"""2.17 (objectif 13) : capteurs de température ASSOCIÉS (domaine sensor de Home Assistant), en LECTURE SEULE. Logement
FICTIF, faux serveur en mémoire, aucun réseau, aucun appareil : une seule lecture par capteur, aucun ordre, valeur dite
seulement si elle est annoncée comme une température plausible, profils respectés, météo et PC laissés aux autres modules."""
import os, sys, contextlib, io
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
os.environ['LOCALAPPDATA'] = b.DOSSIER
import jarvis_maison as h, jarvis_mails, jarvis_enfant, jarvis_extras
from unittest.mock import patch

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:260]})" if not cond else ""))
    sys.stdout.flush()


def parcours(q):
    with contextlib.redirect_stdout(io.StringIO()):
        traitee, r, e = b.essayer(q)
    return traitee, str(r), e


def capteur(ident, valeur, classe='temperature', unite='°C'):
    return {'entity_id': ident, 'state': valeur, 'attributes': {'device_class': classe, 'unit_of_measurement': unite}}


cfg = {'appareils': {'temperature salon': 'sensor.salon_temperature', 'temperature chambre': 'sensor.chambre_temperature',
                     'volet salon': 'cover.salon', 'lumiere salon': 'light.salon'}}
etat, actions, lectures, panne = {}, [], [], [None]
profil = ['fictif']


def remise():
    etat.clear()
    etat.update({'sensor.salon_temperature': capteur('sensor.salon_temperature', '21.5'),
                 'sensor.chambre_temperature': capteur('sensor.chambre_temperature', '18'),
                 'cover.salon': {'entity_id': 'cover.salon', 'state': 'closed', 'attributes': {}},
                 'light.salon': {'entity_id': 'light.salon', 'state': 'off', 'attributes': {}}})
    actions.clear()
    lectures.clear()
    panne[0] = None
    profil[0] = 'fictif'


def appel(conf, path, data=None):
    if panne[0]:
        raise panne[0]
    if data is None:
        lectures.append(path)
        return etat[path.split('/')[-1]]
    actions.append((path, data))
    return []


with patch.object(h, 'appel', appel), patch.object(h, 'charger', lambda p: cfg), patch.object(jarvis_mails, 'profil_actif', lambda: profil[0]):
    print("1. Rien d'associé à ce profil")
    remise()
    for q in ["quelle température fait-il dans le salon", "il fait combien dans la chambre", "quelle est la température de la cuisine"]:
        traitee, r, e = parcours(q)
        verifier(traitee and "Aucun capteur de température n'est associé" in r and not e and not lectures and not actions,
                 f"« {q} » : dit localement, rien lu", (traitee, r, e))
    for q in ["quelle température fait-il", "quelle est la température du processeur", "quelle température fait-il à Lyon"]:
        verifier(h.commande(q, signaler_absence=True) is None and h.sans_association(q) is None, f"« {q} » : pas la maison")

    f = h.fichier('fictif')
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('test')

    print("2. Capteur associé : une lecture, aucun ordre")
    for q, attendu in [("quelle température fait-il dans le salon", "température salon : 21,5 degrés"),
                       ("quelle température il fait dans le salon", "21,5 degrés"),
                       ("il fait combien dans la chambre", "température chambre : 18 degrés"),
                       ("quelle est la température de la chambre", "18 degrés"), ("la température du salon", "21,5 degrés"),
                       ("combien fait-il dans le salon en ce moment", "21,5 degrés"),
                       ("Jarvis, dis-moi quelle température il fait dans le salon", "21,5 degrés"),
                       ("il fait quelle température dans la chambre ?", "18 degrés")]:
        remise()
        r = h.commande(q)
        verifier(r and r.startswith("D'après Home Assistant, ") and attendu.replace("température", "temperature") in r
                 and len(lectures) == 1 and not actions, f"« {q} » → {attendu}", (r, lectures, actions))
    remise()
    traitee, r, e = parcours("quelle température fait-il dans le salon")
    verifier(traitee and "21,5 degrés" in r and not e and not actions, "par le moteur : réponse locale, aucun effet", (traitee, r, e))
    remise()
    r = h.commande("quelle température fait-il dans la maison")
    verifier(r and "21,5 degrés" in r and "18 degrés" in r and len(lectures) == 2 and not actions, "« dans la maison » : tous les capteurs associés", r)

    print("3. Jamais une valeur douteuse")
    for nom, e_faux in [("humidité annoncée", capteur('sensor.salon_temperature', '55', classe='humidity', unite='%')),
                        ("unité inconnue", capteur('sensor.salon_temperature', '21', unite='K')),
                        ("valeur non numérique", capteur('sensor.salon_temperature', 'chaud')),
                        ("valeur invraisemblable", capteur('sensor.salon_temperature', '900')),
                        ("capteur indisponible", capteur('sensor.salon_temperature', 'unavailable')),
                        ("autre identifiant renvoyé", capteur('sensor.autre', '21'))]:
        remise()
        etat['sensor.salon_temperature'] = e_faux
        r = h.commande("quelle température fait-il dans le salon")
        verifier(r == "D'après Home Assistant, temperature salon : mesure illisible." and not actions, f"{nom} : « mesure illisible », aucun chiffre", r)
    remise()
    etat['sensor.salon_temperature'] = capteur('sensor.salon_temperature', '70', unite='°F')
    r = h.commande("quelle température fait-il dans le salon")
    verifier(r and "70 degrés Fahrenheit" in r, "Fahrenheit : l'unité est dite", r)
    remise()
    etat['sensor.salon_temperature'] = capteur('sensor.salon_temperature', '-3.2')
    r = h.commande("quelle température fait-il dans le salon")
    verifier(r and "-3,2 degrés" in r, "valeur négative lue telle quelle", r)
    remise()
    etat['sensor.salon_temperature'] = capteur('sensor.salon_temperature', '1')
    verifier("1 degré." in h.commande("quelle température fait-il dans le salon"), "un degré : singulier")
    remise()
    panne[0] = OSError("serveur fictif coupé")
    r = h.commande("quelle température fait-il dans le salon")
    verifier(r and "mesure illisible" in r and not actions, "Home Assistant muet : dit, rien inventé", r)

    print("4. Pièce, profils, voisins")
    remise()
    r = h.commande("quelle température fait-il dans la cuisine")
    verifier(r and "Aucun capteur de température n'est associé sous ce nom" in r and "temperature salon" in r and not lectures,
             "pièce sans capteur : dit, avec les capteurs associés, rien lu", r)
    remise()
    with patch.object(jarvis_enfant, 'actif', lambda: True):
        r = h.commande("quelle température fait-il dans le salon")
    verifier(r == "Le pilotage de la maison est réservé au profil adulte associé." and not lectures, "profil enfant : refusé, rien lu", r)
    remise()
    with patch.object(jarvis_extras, 'invite', lambda: True):
        r = h.commande("quelle température fait-il dans le salon")
    verifier(r == "Le pilotage de la maison est réservé au profil adulte associé." and not lectures, "invité : refusé, rien lu", r)
    remise()
    profil[0] = 'autre'
    r = h.commande("quelle température fait-il dans le salon", signaler_absence=True)
    verifier(r and "Aucun capteur de température n'est associé à ce profil" in r and not lectures, "autre profil : ses propres associations seulement", r)
    for q in ["quelle température fait-il", "quelle température fait-il dehors", "quelle est la température du processeur",
              "quelle est la température de la carte graphique", "quelle température fait-il à Marseille",
              "quelle est la température de cuisson du poulet", "il fait combien à Lille"]:
        remise()
        verifier(h._temperature(h.normaliser(q)) is h._RIEN and not lectures, f"« {q} » : laissé aux autres modules")
    for q in ["mets le chauffage à 21 degrés", "monte la température du salon", "règle la température de la chambre à 19", "allume le chauffage du salon"]:
        remise()
        r = h.commande(q)
        verifier(not actions and not lectures and (r is None or "degr" not in r), f"« {q} » : aucun ordre, aucune lecture (le chauffage reste hors pilotage)", r)
    remise()
    r = h.commande("ferme le volet du salon")
    verifier(r and "fermeture confirmée" in r or (r and "volet" in r), "les volets répondent toujours", r)
    remise()
    r = h.commande("quels appareils peux-tu piloter")
    verifier(r is None or "temperature salon" in r, "l'inventaire cite les capteurs associés", r)

print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
