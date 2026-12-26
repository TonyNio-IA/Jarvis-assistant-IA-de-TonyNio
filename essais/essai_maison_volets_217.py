"""2.17 (objectif 13) : volets et aspirateur ASSOCIÉS (domaines cover et vacuum de Home Assistant). Logement FICTIF, faux
serveur en mémoire, aucun réseau, aucun appareil : on vérifie l'ordre envoyé, la relecture, la confirmation avant ouverture,
les capacités annoncées, les profils, et que le chauffage n'est toujours pas pilotable."""
import os, sys, contextlib, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
os.environ['LOCALAPPDATA'] = b.DOSSIER
import jarvis_maison as h, jarvis_commandes as c, jarvis_mails, jarvis_enfant, jarvis_extras
from unittest.mock import patch

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:260]})" if not cond else ""))
    sys.stdout.flush()


def parcours(q):
    with contextlib.redirect_stdout(io.StringIO()):
        _, r, e = b.essayer(q)
    return str(r), e


cfg = {'appareils': {'volet salon': 'cover.salon', 'volet chambre': 'cover.chambre', 'aspirateur maison': 'vacuum.robot',
                     'lumiere salon': 'light.salon'}}
etat, actions, lectures, panne, attentes = {}, [], [], [None], []
profil = ['fictif']
MOUVEMENT = [False]          # True : le volet répond « en cours » au lieu d'être déjà arrivé


def remise(volets='closed', aspi='docked'):
    etat.clear()
    etat.update({'cover.salon': {'entity_id': 'cover.salon', 'state': volets, 'attributes': {'current_position': 0 if volets == 'closed' else 100, 'supported_features': 15}},
                 'cover.chambre': {'entity_id': 'cover.chambre', 'state': volets, 'attributes': {'current_position': 0 if volets == 'closed' else 100}},
                 'vacuum.robot': {'entity_id': 'vacuum.robot', 'state': aspi, 'attributes': {'supported_features': 8192 | 16 | 8 | 4}},
                 'light.salon': {'entity_id': 'light.salon', 'state': 'off', 'attributes': {}}})
    actions.clear()
    lectures.clear()
    attentes.clear()
    panne[0] = None
    MOUVEMENT[0] = False
    profil[0] = 'fictif'


def appel(conf, path, data=None):
    if panne[0]:
        raise panne[0]
    if data is None:
        lectures.append(path)
        return etat[path.split('/')[-1]]
    service = path.split('/')[-1]
    actions.append((service, data))
    v = etat[data['entity_id']]
    if v.get('sourd'):
        return []
    if service in ('open_cover', 'close_cover'):
        fin = 'open' if service == 'open_cover' else 'closed'
        v['state'] = {'open': 'opening', 'closed': 'closing'}[fin] if MOUVEMENT[0] else fin
        if not MOUVEMENT[0]:
            v['attributes']['current_position'] = 100 if fin == 'open' else 0
    elif service == 'set_cover_position':
        if MOUVEMENT[0]:
            v['state'] = 'opening'
        else:
            v['attributes']['current_position'] = data['position']
            v['state'] = 'open' if data['position'] else 'closed'
    elif service == 'stop_cover':
        v['state'] = 'open'
    elif service in ('start', 'return_to_base', 'stop', 'pause'):
        v['state'] = {'start': 'cleaning', 'return_to_base': 'returning', 'stop': 'idle', 'pause': 'paused'}[service]
    else:
        v['state'] = 'off' if service == 'turn_off' else 'on'
    return []


def demander(action):
    attentes.append(action)
    return True


with patch.object(h, 'appel', appel), patch.object(h, 'charger', lambda p: cfg), patch.object(jarvis_mails, 'profil_actif', lambda: profil[0]):
    f = h.fichier('fictif')
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('test')
    with patch.object(h, '_demander', demander):
        # --- fermeture : directe, relue
        for q, idents in [("ferme le volet du salon", ['cover.salon']), ("baisse le volet de la chambre", ['cover.chambre']), ("descends le store du salon", ['cover.salon']),
                          ("ferme les volets", ['cover.chambre', 'cover.salon']), ("ferme tous les volets", ['cover.chambre', 'cover.salon']),
                          ("tu peux fermer le volet roulant du salon", ['cover.salon'])]:
            remise('open')
            r = h.commande(q)
            verifier([a[0] for a in actions] == ['close_cover'] * len(idents) and [a[1]['entity_id'] for a in actions] == idents
                     and r.count('fermeture confirmée') == len(idents) and not attentes, f"« {q} » : fermé sans question, relu", (r, actions))
        # --- ouverture : jamais sans « oui »
        for q, idents in [("ouvre le volet du salon", ['cover.salon']), ("remonte le volet de la chambre", ['cover.chambre']), ("lève les volets", ['cover.chambre', 'cover.salon']),
                          ("ouvre tous les volets", ['cover.chambre', 'cover.salon'])]:
            remise('closed')
            r = h.commande(q)
            verifier(not actions and not lectures and len(attentes) == 1 and 'Dis oui' in r, f"« {q} » : aucun ordre avant le oui", (r, actions))
            r = attentes[0]()
            verifier([a[0] for a in actions] == ['open_cover'] * len(idents) and [a[1]['entity_id'] for a in actions] == idents
                     and r.count('ouverture confirmée') == len(idents), f"« {q} » puis oui : ouvert, relu", (r, actions))
        # --- le oui est revérifié au moment d'agir
        for nom, avant_oui in [("autre profil", lambda: profil.__setitem__(0, 'autre')), ("fichier d'association retiré", None)]:
            remise('closed')
            h.commande("ouvre le volet du salon")
            if avant_oui:
                avant_oui()
                r = attentes[0]()
            else:
                f.rename(str(f) + '.x')
                r = attentes[0]()
                os.rename(str(f) + '.x', f)
            verifier(not actions and 'autre profil' in r, f"oui dit après : {nom} → rien n'est ouvert", (r, actions))
        for mod, cle in [(jarvis_enfant, 'actif'), (jarvis_extras, 'invite')]:
            remise('closed')
            h.commande("ouvre le volet du salon")
            with patch.object(mod, cle, lambda: True):
                r = attentes[0]()
            verifier(not actions and 'autre profil' in r, f"oui dit en {mod.__name__} : rien n'est ouvert", (r, actions))
        remise('closed')
        h.commande("ouvre le volet du salon")
        with patch.dict(cfg['appareils'], {'volet salon': 'cover.autre'}):
            r = attentes[0]()
        verifier(not actions and "plus associé" in r, "association changée entre la demande et le oui : rien n'est ouvert", r)
        # --- position
        remise('closed')
        r = h.commande("ouvre le volet du salon à 50 %")
        verifier(not actions and 'à 50 pour cent ?' in r and len(attentes) == 1, "position 50 % : demande le oui", r)
        r = attentes[0]()
        verifier(actions == [('set_cover_position', {'entity_id': 'cover.salon', 'position': 50})] and 'position confirmée à 50' in r, "position 50 % après oui : relue", (r, actions))
        remise('open')
        r = h.commande("mets le volet du salon à 0 %")
        verifier(actions == [('set_cover_position', {'entity_id': 'cover.salon', 'position': 0})] and not attentes and 'confirmée à 0' in r, "position 0 % : fermeture, sans question", (r, actions))
        for q in ["mets le volet du salon à 150 %", "ouvre le volet du salon à 50", "mets le volet du salon"]:
            remise('closed')
            r = h.commande(q)
            verifier(not actions and not attentes, f"« {q} » : aucun ordre, aucune question", r)
        # --- en mouvement, déjà fait, arrêt, appareil sourd ou muet
        remise('open')
        MOUVEMENT[0] = True
        r = h.commande("ferme le volet du salon")
        verifier(len(actions) == 1 and 'fermeture en cours' in r and "pas attendu" in r, "volet en mouvement : dit « en cours », pas « confirmé »", r)
        r = h.commande("arrête le volet du salon")
        verifier(actions[-1][0] == 'stop_cover' and 'arrêt confirmé' in r, "« arrête le volet du salon » pendant le mouvement", (r, actions))
        remise('closed')
        r = h.commande("ferme le volet du salon")
        verifier(not actions and 'déjà fermé' in r, "déjà fermé : aucun ordre", r)
        r = h.commande("arrête le volet du salon")
        verifier(not actions and 'ne bouge pas' in r, "arrêt d'un volet immobile : aucun ordre", r)
        remise('open')
        h.commande("ouvre le volet du salon")
        verifier('déjà ouvert' in attentes[0]() and not actions, "déjà ouvert : aucun ordre même après oui")
        remise('open')
        etat['cover.salon']['sourd'] = True
        r = h.commande("ferme le volet du salon")
        verifier(len(actions) == 1 and "pas confirmé" in r, "volet qui ne suit pas : dit non confirmé", r)
        remise('open')
        etat['cover.salon']['state'] = 'unavailable'
        r = h.commande("ferme le volet du salon")
        verifier(not actions and 'non confirmé' in r, "volet muet : aucun ordre, dit non confirmé", r)
        remise('open')
        etat['cover.chambre']['state'] = 'unavailable'
        r = h.commande("ferme tous les volets")
        verifier([a[1]['entity_id'] for a in actions] == ['cover.salon'] and 'volet chambre : non confirmé' in r and 'volet salon : fermeture confirmée' in r,
                 "tous les volets, l'un muet : l'autre fermé, le muet dit non confirmé", (r, actions))
        # --- capacités annoncées
        remise('open')
        etat['cover.salon']['attributes']['supported_features'] = 1 | 2
        r = h.commande("mets le volet du salon à 0 %")
        verifier(not actions and 'ne sait pas faire cela' in r, "volet sans réglage de position : refusé avant tout ordre", r)
        r = h.commande("ferme le volet du salon")
        verifier(len(actions) == 1, "ce même volet se ferme (capacité annoncée)", r)
        # --- état, lecture seule
        remise('open')
        etat['cover.salon']['attributes']['current_position'] = 40
        for q, mot in [("est-ce que le volet du salon est fermé", "volet salon est ouvert, à 40 pour cent"), ("le volet de la chambre est ouvert ?", "volet chambre est ouvert."),
                       ("est-ce que les volets sont fermés", "volet chambre est ouvert ; volet salon est ouvert")]:
            r = h.commande(q)
            verifier(mot in r and not actions and not attentes, f"« {q} » : état lu, aucun ordre", r)
        # --- noms
        remise('closed')
        verifier('pas associé' in h.commande("ferme le volet de la cave") and not actions, "volet non associé : le dit")
        for q in ["ouvre le store", "ouvre le volet de navigation", "ferme le volet des notifications", "n'ouvre pas le volet du salon", "comment ouvrir le volet du salon",
                  "ouvre la fenêtre du salon", "j'ai ouvert le volet du salon"]:
            remise('closed')
            verifier(h.commande(q) is None and not actions and not attentes and not lectures, f"« {q} » : pas un ordre à un volet de la maison")
        with patch.dict(cfg['appareils'], {'volet bureau': 'cover.bureau'}):
            remise('closed')
            etat['cover.bureau'] = {'entity_id': 'cover.bureau', 'state': 'open', 'attributes': {}}
            verifier('Quel volet' in h.commande("ferme le volet") and not actions, "plusieurs volets, « ferme le volet » : demande lequel")

        # --- aspirateur
        for q, service, mot in [("lance l'aspirateur", 'start', 'nettoie'), ("démarre le robot aspirateur", 'start', 'nettoie'), ("passe l'aspirateur", 'start', 'nettoie')]:
            remise()
            r = h.commande(q)
            verifier(actions == [(service, {'entity_id': 'vacuum.robot'})] and 'confirmé' in r and mot in r and not attentes, f"« {q} » : lancé, relu", (r, actions))
        for q, service, depart, mot in [("renvoie l'aspirateur à sa base", 'return_to_base', 'cleaning', 'rentre'), ("rentre l'aspirateur", 'return_to_base', 'cleaning', 'rentre'),
                                        ("arrête l'aspirateur", 'stop', 'cleaning', "à l'arrêt"), ("mets en pause l'aspirateur", 'pause', 'cleaning', 'en pause')]:
            remise(aspi=depart)
            r = h.commande(q)
            verifier(actions == [(service, {'entity_id': 'vacuum.robot'})] and 'confirmé' in r and mot in r, f"« {q} » : {service}, relu", (r, actions))
        for q, depart in [("lance l'aspirateur", 'cleaning'), ("renvoie l'aspirateur à sa base", 'docked'), ("arrête l'aspirateur", 'docked')]:
            remise(aspi=depart)
            r = h.commande(q)
            verifier(not actions and 'déjà' in r, f"« {q} » alors que c'est déjà le cas : aucun ordre", r)
        remise(aspi='error')
        verifier('erreur' in h.commande("lance l'aspirateur") and not actions, "aspirateur en erreur : rien lancé, erreur dite")
        remise()
        etat['vacuum.robot']['attributes']['supported_features'] = 16
        verifier('ne sait pas faire cela' in h.commande("lance l'aspirateur") and not actions, "aspirateur sans capacité de démarrage annoncée : refusé")
        remise()
        etat['vacuum.robot']['sourd'] = True
        r = h.commande("lance l'aspirateur")
        verifier(len(actions) == 1 and "pas confirmé" in r, "aspirateur qui ne démarre pas : dit non confirmé", r)
        remise()
        r = h.commande("passe l'aspirateur dans le salon")
        verifier(not actions and 'pièce précise' in r, "« passe l'aspirateur dans le salon » : pas de nettoyage par pièce, aucun ordre", r)
        for q, depart, mot in [("où en est l'aspirateur", 'cleaning', 'nettoie'), ("est-ce que l'aspirateur a fini", 'docked', 'à sa base'), ("que fait l'aspirateur", 'returning', 'rentre')]:
            remise(aspi=depart)
            r = h.commande(q)
            verifier(mot in r and not actions, f"« {q} » : état lu ({mot}), aucun ordre", r)
        for q in ["achète un aspirateur", "n'arrête pas l'aspirateur", "quel aspirateur choisir", "lance aspirateur simulator"]:
            remise()
            verifier(h.commande(q) is None and not actions, f"« {q} » : pas un ordre à l'aspirateur")

        # --- profils et pannes
        for mod, cle in [(jarvis_enfant, 'actif'), (jarvis_extras, 'invite')]:
            with patch.object(mod, cle, lambda: True):
                for q in ["ferme le volet du salon", "ouvre le volet du salon", "lance l'aspirateur", "est-ce que le volet du salon est fermé"]:
                    remise('open')
                    r = h.commande(q)
                    verifier('adulte' in r and not actions and not lectures and not attentes, f"{mod.__name__}, « {q} » : refusé sans lecture, ordre ni question", r)
        for q in ["ferme le volet du salon", "ouvre le volet du salon", "lance l'aspirateur", "ferme tous les volets"]:
            remise('open')
            profil[0] = 'autre'
            verifier(h.commande(q) is None and not actions and not lectures and not attentes, f"profil sans association, « {q} » : rien du logement du premier")
        remise('open')
        panne[0] = OSError("simulé")
        for q in ["ferme le volet du salon", "lance l'aspirateur", "est-ce que le volet du salon est fermé"]:
            r = h.commande(q)
            verifier(not actions and ('pas pu confirmer' in r or 'non confirmé' in r), f"serveur muet, « {q} » : échec dit", r)
        # --- les lumières n'ont pas changé, le chauffage reste hors de portée
        remise()
        r = h.commande("allume la lumière du salon")
        verifier(actions == [('turn_on', {'entity_id': 'light.salon'})] and 'La lumière du salon est allumée' in r, "lumière : comme avant", (r, actions))
        r = h.commande("quels appareils je peux piloter")
        verifier('volet salon' in r and 'aspirateur maison' in r, "inventaire : volets et aspirateur cités", r)
        for q in ["monte le chauffage", "mets le chauffage à 20 degrés", "allume le radiateur du salon", "éteins la clim"]:
            remise()
            verifier(h.commande(q) is None and not actions and not lectures, f"« {q} » : toujours aucun pilotage du chauffage")

    # --- sans confirmation disponible : jamais d'ouverture
    remise('closed')
    with patch.object(h, '_demander', lambda action: False):
        r = h.commande("ouvre le volet du salon")
    verifier(not actions and "je n'ouvre pas" in r, "confirmation indisponible : rien n'est ouvert", r)
    # --- confirmation commune de Jarvis, de bout en bout
    remise('closed')
    with contextlib.redirect_stdout(io.StringIO()):
        r = h.commande("ouvre le volet du salon")
    verifier('Dis oui' in r and c.confirmation_en_attente() and not actions, "la question passe par la confirmation commune de Jarvis", r)
    r, e = parcours("non")
    verifier(not actions and not c.confirmation_en_attente(), "« non » : rien n'est ouvert, la question est close", (r, actions))
    remise('closed')
    h.commande("ouvre le volet du salon")
    r, e = parcours("oui")
    verifier(actions == [('open_cover', {'entity_id': 'cover.salon'})] and 'ouverture confirmée' in r, "« oui » dans l'aiguillage : ouvert, relu", (r, actions, e))
    remise('open')
    r, e = parcours("ferme le volet du salon")
    print("      aiguillage complet, « ferme le volet du salon » →", r[:90], [str(x)[:30] for x in e])
    f.unlink()

# --- association : les domaines proposés
verifier(set(h._AUTRES_TYPES) == {"cover", "vacuum"} and not ({"climate", "lock", "alarm_control_panel", "water_heater"} & (set(h._TYPES) | set(h._AUTRES_TYPES))),
         "association : volets et aspirateur ajoutés, ni chauffage, ni serrure, ni alarme")
print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
