"""2.17 (objectif 13) : lacunes de la maison, de la box et de la télé relevées par sonde. Logement, box et télés FICTIFS,
aucun réseau : Home Assistant est remplacé par un faux serveur en mémoire, l'opérateur est imposé, aucune télé réelle."""
import os, sys, contextlib, io
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
os.environ['LOCALAPPDATA'] = b.DOSSIER
import jarvis_maison as h, jarvis_box as B, jarvis_tele as tv, jarvis_appareils as A, jarvis_mails, jarvis_enfant, jarvis_extras
from unittest.mock import patch

ok = []


def verifier(cond, nom, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f" ({str(detail)[:200]})" if not cond else ""))
    sys.stdout.flush()


def parcours(q):
    """La phrase dans tout l'aiguillage du bac à sable : (réponse, effets)."""
    with contextlib.redirect_stdout(io.StringIO()):
        _, r, e = b.essayer(q)
    return str(r), e


cfg = {'appareils': {'lumiere salon': 'light.salon', 'lumiere salle de bain': 'light.sdb', 'ventilateur bureau': 'fan.b',
                     'prise lampe': 'switch.lampe', 'prise pc': 'switch.pc', 'tele salon': 'media_player.tv'}}
etat, actions, lectures, panne = {}, [], [], [None]


def remise():
    etat.clear()
    etat.update({x: {'entity_id': x, 'state': 'off', 'attributes': {}} for x in cfg['appareils'].values()})
    actions.clear()
    lectures.clear()
    panne[0] = None


def appel(conf, path, data=None):
    if panne[0]:
        raise panne[0]
    if path == 'states':
        lectures.append(path)
        return list(etat.values())
    if data is None:
        lectures.append(path)
        return etat[path.split('/')[-1]]
    actions.append((path.split('/')[-1], data))
    v = etat[data['entity_id']]
    if v.get('sourd'):
        return []                                     # l'appareil reçoit l'ordre et ne change pas
    v['state'] = 'off' if path.endswith('turn_off') else 'on'
    if 'brightness_pct' in data:
        v['attributes']['brightness'] = round(data['brightness_pct'] * 2.55)
        if not data['brightness_pct']:
            v['state'] = 'off'
    return []


with patch.object(h, 'appel', appel), patch.object(h, 'charger', lambda p: cfg), patch.object(jarvis_mails, 'profil_actif', lambda: 'fictif'):
    f = h.fichier('fictif')
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text('test')

    # --- réglage d'une lumière
    for q, ident, pct in [("mets la lumière du salon à 50 %", 'light.salon', 50), ("règle la lampe de la salle de bain à 20 pour cent", 'light.sdb', 20),
                          ("baisse la lumière du salon à 10 %", 'light.salon', 10), ("mets la lumière du salon à 0 %", 'light.salon', 0)]:
        remise()
        r, e = parcours(q)
        verifier(actions == [('turn_on', {'entity_id': ident, 'brightness_pct': pct})] and 'confirmé à' in r and not e, f"« {q} » : un seul ordre, relu", (r, actions, e))
    for q in ["mets la lumière du salon", "règle la lumière du salon"]:
        remise()
        r, e = parcours(q)
        verifier(not actions and 'niveau' in r and 'rien changé' in r, f"« {q} » sans niveau : demande le niveau, aucun ordre", (r, actions))
    # --- variation relative : niveau lu, un pas, relu
    for q, depart, voulu in [("baisse la lumière du salon", 128, 30), ("tamise la lumière du salon", 128, 30), ("monte la lumière du salon", 128, 70),
                             ("augmente un peu la lumière du salon", 128, 60), ("baisse légèrement la lumière du salon", 128, 40),
                             ("baisse la lumière du salon un peu", 128, 40), ("baisse la lumière du salon", 26, 5), ("monte la lumière du salon", 242, 100),
                             ("monte la lumière du salon", None, 20)]:
        remise()
        if depart is not None:
            etat['light.salon'].update(state='on', attributes={'brightness': depart})
        r, e = parcours(q)
        verifier(actions == [('turn_on', {'entity_id': 'light.salon', 'brightness_pct': voulu})] and f'confirmé à {voulu} pour cent' in r and not e,
                 f"« {q} » depuis {depart} : un ordre à {voulu} %, relu", (r, actions, e))
    for q, depart, mot in [("baisse la lumière du salon", None, "déjà éteinte"), ("monte la lumière du salon", 255, "déjà au maximum"),
                           ("baisse la lumière du salon", 13, "déjà au plus bas")]:
        remise()
        if depart is not None:
            etat['light.salon'].update(state='on', attributes={'brightness': depart})
        r = h.commande(q)
        verifier(not actions and mot in r and 'rien changé' in r, f"« {q} » depuis {depart} : {mot}, aucun ordre", (r, actions))
    remise()
    etat['light.salon'].update(state='on')
    r = h.commande("baisse la lumière du salon")
    verifier(not actions and 'ne donne pas son niveau' in r, "lumière sans niveau lisible : aucun ordre, demande le niveau", r)
    remise()
    etat['light.salon'].update(state='on', attributes={'brightness': 128}, sourd=True)
    r = h.commande("baisse la lumière du salon")
    verifier(len(actions) == 1 and 'pas confirmé' in r, "variation qui ne suit pas : dite non confirmée", r)
    remise()
    etat['light.salon']['state'] = 'unavailable'
    verifier('pas pu confirmer' in h.commande("baisse la lumière du salon") and not actions, "variation, appareil muet : aucun ordre")
    for q in ["baisse un peu le son", "monte un peu le volume", "baisse la télé du salon", "baisse un peu la télé du salon", "baisse le ventilateur du bureau"]:
        remise()
        # Le module sait désormais régler le son des télés associées. Vérifier
        # aussi l'ancien parcours dans une maison sans télé associée.
        if "télé" in q:
            r = h.commande(q)
            verifier(not actions and lectures == ["states/media_player.tv"] and "éteinte" in str(r)
                     and "rien changé" in r, f"« {q} » : seule la télé est consultée, rien ne s'allume", (r, lectures, actions))
            remise()
        sans_tele = {k: v for k, v in cfg["appareils"].items() if v != "media_player.tv"}
        with patch.dict(cfg, {"appareils": sans_tele} if "télé" in q else {}):
            verifier(h.commande(q) is None and not actions and not lectures, f"« {q} » : pas une lumière, laissé aux autres modules")
    # --- niveau dit en toutes lettres
    for q, pct in [("mets la lumière du salon à cinquante pour cent", 50), ("mets la lumière du salon à quatre-vingts pour cent", 80),
                   ("allume la lampe du salon à vingt et un pour cent", 21), ("mets la lumière du salon à soixante-quinze pour cent", 75),
                   ("mets la lumière du salon à cent pour cent", 100)]:
        remise()
        r, e = parcours(q)
        verifier(actions == [('turn_on', {'entity_id': 'light.salon', 'brightness_pct': pct})] and f'confirmé à {pct} pour cent' in r,
                 f"« {q} » : {pct} %", (r, actions))
    for q in ["mets la lumière du salon à cent vingt pour cent", "mets la lumière du salon à fond pour cent", "mets la lumière du salon à cinquante"]:
        remise()
        r = h.commande(q)
        verifier(not actions, f"« {q} » : aucun ordre", (r, actions))
    for q in ["mets la lumière du salon à 140 %", "mets la lumière du salon à 50", "mets la lumière de la cave à 50 %", "mets la prise lampe à 50 %"]:
        remise()
        r = h.commande(q)
        verifier(not actions, f"« {q} » : aucun ordre", (r, actions))
    remise()
    etat['light.salon']['sourd'] = True
    r = h.commande("mets la lumière du salon à 50 %")
    verifier(len(actions) == 1 and 'pas confirmé' in r, "lumière qui ne suit pas : dit que ce n'est pas confirmé", r)

    # --- rallumer, pièce seule
    remise()
    r, e = parcours("rallume la lumière du salon")
    verifier(actions == [('turn_on', {'entity_id': 'light.salon'})] and 'La lumière du salon est allumée' in r, "« rallume la lumière du salon »", (r, actions))
    remise()
    r, e = parcours("allume le salon")
    verifier(actions == [('turn_on', {'entity_id': 'light.salon'})] and 'La lumière du salon est allumée' in r and not e, "« allume le salon » : la lumière associée à cette pièce", (r, actions, e))
    remise()
    r, e = parcours("éteins la salle de bain")
    verifier(actions == [('turn_off', {'entity_id': 'light.sdb'})] and 'est éteinte' in r, "« éteins la salle de bain »", (r, actions))
    for q in ["allume le bureau", "allume la cave", "éteins le pc", "allume la console"]:
        remise()
        verifier(h.commande(q) is None and not actions and not lectures, f"« {q} » : aucune lumière sous ce nom, laissé aux autres modules")

    # --- toutes les lumières
    for q, act in [("éteins toutes les lumières", 'turn_off'), ("allume toutes les lumières", 'turn_on'), ("éteins les lumières de la maison", 'turn_off'),
                   ("éteins toutes les lampes", 'turn_off')]:
        remise()
        r, e = parcours(q)
        verifier(sorted(a[1]['entity_id'] for a in actions) == ['light.salon', 'light.sdb'] and all(a[0] == act for a in actions)
                 and 'confirmé' in r and 'Non confirmé' not in r, f"« {q} » : les deux lumières, rien d'autre", (r, actions))
    remise()
    etat['light.sdb']['state'] = 'unavailable'
    r = h.commande("allume toutes les lumières")
    verifier('Allumage confirmé : la lumière du salon.' in r and 'Non confirmé : la lumière de la salle de bain.' in r, "une lumière muette : dite non confirmée, l'autre faite", r)
    remise()
    r = h.commande("éteins toutes les prises")
    verifier(sorted(a[1]['entity_id'] for a in actions) == ['switch.lampe', 'switch.pc'], "« éteins toutes les prises » : les prises seulement", actions)
    for q in ["éteins tout", "éteins toutes les télés", "éteins toutes les fenêtres", "éteins les lumières", "n'éteins pas toutes les lumières",
              "éteins toutes les lumières à 50 %"]:
        remise()
        r = h.commande(q)
        verifier(not actions, f"« {q} » : aucun ordre", (r, actions))

    # --- état (lecture seule)
    remise()
    etat['light.salon']['state'] = 'on'
    for q, mot in [("est-ce que la lumière du salon est allumée", "est allumée"), ("la lumière du salon est allumée ?", "est allumée"),
                   ("est-ce que j'ai laissé la lumière de la salle de bain allumée", "est éteinte"), ("le ventilateur du bureau est en marche ?", "est éteint."),
                   ("est-ce que la lumière du salon est éteinte", "est allumée")]:
        r, e = parcours(q)
        verifier(mot in r and not actions and not e, f"« {q} » → {mot}, aucun ordre", (r, actions, e))
    etat['light.salon']['state'] = 'unavailable'
    r = h.commande("est-ce que la lumière du salon est allumée")
    verifier('pas pu confirmer' in r and not actions, "état d'un appareil muet : ne l'invente pas", r)
    remise()
    verifier('pas associé' in h.commande("est-ce que la lumière de la cave est allumée"), "état d'une pièce non associée : le dit")
    verifier(h.commande("est-ce que la télé est allumée") is None, "« est-ce que la télé est allumée » sans pièce : laissé au module des télés")
    verifier(h.commande("la lumière du clavier est allumée ?") is None and h.commande("allume la lumière du clavier") is None,
             "lumière du clavier : pas un appareil de la maison")
    remise()
    r = h.commande("coupe la prise du pc")
    verifier(actions == [('turn_off', {'entity_id': 'switch.pc'})], "« coupe la prise du pc » : associée sous ce nom, donc pilotée", (r, actions))

    # --- inventaire et disponibilité
    remise()
    etat['fan.b']['state'] = 'unavailable'
    for q in ["quels appareils je peux piloter", "quels appareils sont associés", "liste les appareils domotiques"]:
        r, e = parcours(q)
        verifier('lumiere salon' in r and 'Sans réponse en ce moment : ventilateur bureau.' in r and not actions, f"« {q} » : liste et dit lequel ne répond pas", r)
    etat['fan.b']['state'] = 'off'
    verifier('Tous répondent' in h.commande("quels appareils je peux piloter"), "inventaire : tous répondent")
    panne[0] = OSError("simulé")
    r = h.commande("quels appareils je peux piloter")
    verifier('lumiere salon' in r and 'ne répond pas' in r, "inventaire, serveur muet : le dit sans inventer la disponibilité", r)
    for q in ["allume la lumière du salon", "éteins toutes les lumières", "est-ce que la lumière du salon est allumée", "mets la lumière du salon à 50 %"]:
        r = h.commande(q)
        verifier(not actions and ('pas pu confirmer' in r or 'Non confirmé' in r), f"serveur muet, « {q} » : échec dit", r)
    remise()
    verifier(h.commande("quels appareils sont connectés") is None and h.commande("quels appareils sont connectés au wifi") is None,
             "appareils connectés au réseau : pas l'inventaire de la maison")

    # --- profils
    for mod, cle in [(jarvis_enfant, 'actif'), (jarvis_extras, 'invite')]:
        with patch.object(mod, cle, lambda: True):
            for q in ["éteins toutes les lumières", "mets la lumière du salon à 50 %", "est-ce que la lumière du salon est allumée", "quels appareils sont associés"]:
                remise()
                r = h.commande(q)
                verifier('adulte' in r and not actions and not lectures, f"{mod.__name__}, « {q} » : refusé sans lecture ni ordre", (r, actions, lectures))
            remise()
            verifier(h.commande("allume le salon") is None and not actions and not lectures, f"{mod.__name__}, « allume le salon » : rien")
    with patch.object(jarvis_mails, 'profil_actif', lambda: 'autre'):
        for q in ["allume la lumière du salon", "éteins toutes les lumières", "allume le salon", "quels appareils sont associés", "mets la lumière du salon à 50 %"]:
            remise()
            verifier(h.commande(q) is None and not actions and not lectures, f"autre profil sans association, « {q} » : rien du logement du premier")
    f.unlink()

# --- rien d'associé : dit en fin d'aiguillage, sans rien prendre aux autres modules
with patch.object(jarvis_mails, 'profil_actif', lambda: 'fictif'):
    for q in ["allume la lumière du salon", "éteins la lumière", "allume le ventilateur du bureau", "éteins toutes les lumières", "mets la lumière du salon à 50 %"]:
        verifier(h.commande(q) is None, f"rien d'associé, « {q} » : le module de la maison se tait (comme avant)")
        r, e = parcours(q)
        verifier("Aucun appareil de la maison n'est associé" in r and not e, f"rien d'associé, « {q} » : dit localement, aucun effet", (r, e))
    for q in ["allume la lumière du clavier", "active la prise en charge du HDR", "allume les lumières connectées", "allume la télé du salon"]:
        verifier(h.sans_association(q) is None, f"« {q} » : pas le message de la maison")

# --- appareils jamais pilotés
A._noter = lambda cle: None
for q, mot in [("monte le chauffage", "chauffage"), ("éteins les radiateurs", "chauffage"), ("allume la clim", "climatisation"), ("ferme la porte d'entrée", "serrures"),
               ("déverrouille la porte", "serrures"), ("ferme les volets", "volets")]:
    r = A.commande(q) or ""
    verifier("ne sais pas encore piloter" in r and mot in r, f"« {q} » : limite dite ({mot})", r)
for q in ["monte le chauffage", "ferme la porte d'entrée"]:
    r, e = parcours(q)
    verifier("ne sais pas encore piloter" in r and not e, f"aiguillage, « {q} » : limite dite, aucun effet", (r, e))
for q in ["comment régler le chauffage", "cherche un chauffage d'appoint", "ferme la porte", "quel est le prix du chauffage"]:
    verifier(A.commande(q) is None, f"« {q} » : pas un ordre à un appareil")

# --- box
B._noter = lambda cle: None
OP = {"v": "orange"}
relances = []


def relancer(p):
    relances.append(p)
    return "RELANCE"


with patch.object(B, 'operateur', lambda attendre=False: OP["v"]), patch.object(B, 'retenir', lambda cle: None):
    for cle, nom in [("orange", "la Livebox"), ("sfr", "la box SFR"), ("bouygues", "la Bbox")]:
        OP["v"] = cle
        for q in ["qui est connecté au wifi", "combien d'appareils sont connectés au réseau", "active le wifi invité", "quels appareils sont connectés au wifi"]:
            r = B.commande(q, relancer=relancer) or ""
            verifier(nom in r and "Freebox" in r and "connecte-toi" not in r, f"{cle}, « {q} » : limite de {nom}, pas « connecte-toi à la Freebox »", r)
        r = B.commande("qu'est-ce que tu sais faire avec ma box") or ""
        verifier(nom in r and "débit" in r and "mot de passe" in r and "connecte-toi à la box" in r, f"{cle} : capacités réelles", r)
        verifier(B.commande("quels appareils je peux piloter") is None, f"{cle}, « quels appareils je peux piloter » : pas la box")
    OP["v"] = "sfr"
    r = B.commande("redémarre la livebox") or ""
    verifier("la box SFR" in r and "pas encore la piloter" in r, "Livebox nommée, box SFR reconnue : limite de la box reconnue (comme avant)", r)
    OP["v"] = "orange"
    verifier("pas encore la piloter" in (B.commande("redémarre la livebox") or ""), "Livebox nommée et reconnue : limite (comme avant)")
    verifier("pas une Freebox" in (B.commande("redémarre la freebox") or ""), "Freebox nommée, Livebox reconnue (comme avant)")
    OP["v"] = ""
    r = B.commande("redémarre la livebox") or ""
    verifier("piloter la Livebox" in r and "connecte-toi" not in r, "opérateur inconnu, « redémarre la livebox » : limite de la Livebox", r)
    r = B.commande("redémarre la bbox") or ""
    verifier("piloter la Bbox" in r, "opérateur inconnu, « redémarre la bbox »", r)
    B._freebox_reliee = lambda: False                                                  # aucune Freebox reliée (simulé)
    r = B.commande("qui est connecté au wifi", relancer=relancer) or ""        # 2.23 : dit pourquoi, au lieu de se taire
    verifier("quelle box" in r and B.commande("connecte-toi à la box", relancer=relancer) is None,
             "opérateur inconnu : appareils connectés, la limite est dite ; connexion laissée à la Freebox (comme avant)", r)
    r = B.commande("qu'est-ce que tu sais faire avec ma box") or ""
    verifier("débit" in r and "laquelle" in r, "opérateur inconnu : capacités réelles", r)
    OP["v"] = "free"
    r = B.commande("qu'est-ce que tu peux faire avec la freebox") or ""
    verifier("Wi-Fi invité" in r and "appels" in r and "pas la redémarrer" in r, "Freebox : capacités réelles", r)
    for q in ["redémarre la box", "relance le routeur", "éteins la box"]:
        relances.clear()
        r = B.commande(q, relancer=relancer) or ""
        verifier("ne sais pas redémarrer" in r and "rien changé" in r and not relances, f"Freebox, « {q} » : limite dite", r)
    verifier(B.commande("qui est connecté au wifi", relancer=relancer) is None, "Freebox, « qui est connecté au wifi » : laissé au module Freebox")
    relances.clear()
    verifier(B.commande("connecte-toi à la box", relancer=relancer) == "RELANCE" and "freebox" in relances[0], "Freebox, « connecte-toi à la box » (comme avant)")
    for cle in ("orange", "free", ""):
        OP["v"] = cle
        for q in ["la box ne marche plus", "ma box est en panne", "le routeur ne répond pas"]:
            relances.clear()
            verifier(B.commande(q, relancer=relancer) == "RELANCE" and relances == ["est-ce qu'internet marche"], f"{cle or 'inconnu'}, « {q} » : vérifie Internet depuis le PC")
        verifier("Laquelle" in (B.commande("j'ai changé de box") or ""), f"{cle or 'inconnu'}, « j'ai changé de box » : demande laquelle")
    for q in ["mets un match de boxe", "ouvre dropbox", "la xbox ne marche plus", "la télé ne marche plus", "internet ne marche plus", "qu'est-ce que tu sais faire"]:
        relances.clear()
        verifier(B.commande(q, relancer=relancer) is None and not relances, f"« {q} » : pas la box")

# --- télé
with patch.object(tv, 'associe', lambda: False), patch.object(tv, 'teles', lambda: []):
    for q in ["quelle télé est associée", "est-ce que la télé est associée", "quelles télés sont configurées"]:
        r = tv.commande(q) or ""
        verifier("Aucune télé n'est associée" in r, f"« {q} » sans télé : le dit", r)
    verifier("adulte" in (tv.commande("quelle télé est associée", enfant=True) or ""), "profil enfant : associations réservées à un adulte")
envoyes = []
with patch.object(tv, 'associe', lambda: True), patch.object(tv, 'teles', lambda: [{"nom": "salon", "appareil": "x", "mots": ["salon"]}]), \
        patch.object(tv, 'executer', lambda *a, **k: (envoyes.append(a), (True, None))[1]):
    r = tv.commande("quelle télé est associée") or ""
    verifier("enregistrée" in r and "salon" in r and "pas vérifié" in r and not envoyes, "télé associée : citée, disponibilité non affirmée", r)
    r = tv.commande("éteins la télé dans dix minutes") or ""                   # 2.23 : l'extinction plus tard est possible
    verifier("j'éteindrai la télé" in r and "annule" in r and not envoyes, "« éteins la télé dans dix minutes » : prévu, rien d'envoyé tout de suite", (r, envoyes))
    for q in ["allume la télé dans 2 heures", "éteins la télé tout à l'heure"]:
        r = tv.commande(q) or ""
        verifier("programmer" in r and "rien changé" in r and not envoyes, f"« {q} » : rien n'est programmé ni envoyé", (r, envoyes))
    r = tv.commande("éteins la télé de la cave") or ""
    verifier("pas identifié" in r and not envoyes, "pièce inconnue : toujours refusée (comme avant)", r)
    tv.commande("éteins la télé")
    verifier(len(envoyes) == 1, "« éteins la télé » : ordre envoyé (comme avant)", envoyes)

# --- « est restée allumée », « restent allumées » : la même question que « est allumée »
for q, piece in [("est-ce que la lumière de la cuisine est restée allumée", "cuisine"), ("la lumière du salon est restée allumée ?", "salon"),
                 ("les lumières du garage restent allumées", "garage"), ("est-ce que la prise du bureau est restée en marche", "bureau"),
                 ("est-ce que la lumière du couloir est encore allumée", "couloir"), ("la lumière de la chambre est allumée", "chambre")]:
    m = h._ETAT.fullmatch(h.normaliser(q).rstrip(" ?"))
    verifier(m and m["piece"] == piece, f"« {q} » : question d'état, pièce « {piece} »", m and m.groupdict())
for q, piece in [("est-ce que le volet de la chambre est resté ouvert", "chambre"), ("les volets du salon restent fermés", "salon"),
                 ("le volet du bureau est ouvert", "bureau")]:
    m = h._ETAT_VOLET.fullmatch(h.normaliser(q).rstrip(" ?"))
    verifier(m and m["piece"] == piece, f"« {q} » : question d'état du volet, pièce « {piece} »", m and m.groupdict())
for q in ["reste allumée", "la lumière reste une invention récente", "il reste du café allumé"]:
    verifier(not h._ETAT.fullmatch(h.normaliser(q)), f"« {q} » : pas une question d'état")

# --- aspirateur sans rien d'associé : dit localement en fin d'aiguillage, au lieu de partir vers l'IA
with patch.object(jarvis_mails, 'profil_actif', lambda: 'fictif'):
    for q in ["renvoie l'aspirateur à sa base", "arrête l'aspirateur", "où en est l'aspirateur", "lance l'aspirateur"]:
        r = h.sans_association(q)
        verifier(r and "Aucun aspirateur n'est associé" in r and "rien changé" in r, f"rien d'associé, « {q} » : dit localement", r)
    r, e = parcours("renvoie l'aspirateur à sa base")
    verifier("Aucun aspirateur n'est associé" in str(r) and not e, "« renvoie l'aspirateur à sa base » par le moteur : réponse locale, aucun effet", (r, e))
    for q in ["est-ce que la lumière de la cuisine est restée allumée", "la lumière du salon est allumée ?", "où en est l'aspirateur"]:
        r, e = parcours(q)
        verifier("n'est associé à ce profil" in str(r) and not e, f"rien d'associé, « {q} » par le moteur : réponse locale, aucun effet", (r, e))
    for q in ["passe l'aspirateur sur le sujet", "aspire à mieux", "achète un aspirateur"]:
        verifier(h.sans_association(q) is None, f"« {q} » : pas le message de l'aspirateur")

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.stdout.flush()
os._exit(0 if all(ok) else 1)
