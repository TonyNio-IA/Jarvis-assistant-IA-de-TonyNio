# -*- coding: utf-8 -*-
"""2.24 (B3) : « connecte mon téléphone » ouvre le QR code de la tablette, avec le guide du téléphone. Faux QR code, fausse clé,
aucun serveur ouvert, aucune fenêtre, aucun réseau. À ranger dans essais/ avec le correctif."""
import os
import sys
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_demandes175 as d175
import jarvis_demandes218 as d218
import jarvis_demandes222 as d222
import jarvis_enfant
import jarvis_extras
import jarvis_tablette as t
import jarvis_telegram_ui as tg

ok = []


def verifier(nom, cond, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f"  → {detail}" if detail and not cond else ""))


montres, ecrits = [], []


def faux_qr(adresse, minutes=10, appareil="tablette"):
    montres.append(appareil)
    return True


class Monde:
    """L'accès, faux : ouvert ou fermé, adulte, enfant ou invité."""
    def __init__(self, ouvert=True, enfant=False, invite=False):
        self.pieces = [patch.object(t, "actif", lambda: ouvert), patch.object(t, "_lire", lambda: {"actif": ouvert, "cle": "fictive" if ouvert else ""}),
                       patch.object(t, "_ecrire", lambda *a, **k: ecrits.append(a)), patch.object(t, "demarrer", lambda *a, **k: True),
                       patch.object(t, "lien", lambda *a, **k: "https://192.0.2.10/#cle=fictive"), patch.object(t, "_montrer_qr", faux_qr),
                       patch.object(t, "pare_feu_manquant", lambda *a, **k: False, create=True), patch.object(t, "_autoriser_parefeu", lambda *a, **k: False, create=True),
                       patch.object(jarvis_enfant, "actif", lambda: enfant), patch.object(jarvis_extras, "invite", lambda: invite),
                       patch.object(d218, "_restreint", lambda: enfant or invite)]

    def __enter__(self):
        montres.clear(); ecrits.clear(); b.bloque.clear()
        for p in self.pieces: p.start()

    def __exit__(self, *a):
        for p in self.pieces: p.stop()


OUVRIR = (("connecte mon téléphone", "telephone"), ("Connecte-toi à mon téléphone.", "telephone"), ("relie mon portable", "telephone"), ("peux-tu te connecter à mon téléphone ?", "telephone"),
          ("je veux te relier à mon portable", "telephone"), ("comment te relier à mon téléphone", "telephone"), ("connecte mon iPhone", "iphone"), ("active Jarvis sur mon iPhone", "iphone"),
          ("connecte mon téléphone Android", "android"), ("jarvis sur mon samsung", "android"), ("je voudrais avoir Jarvis sur mon téléphone", "telephone"),
          ("montre le QR code du téléphone", "telephone"), ("affiche le QR code de mon iPhone", "iphone"), ("associe mon smartphone", "telephone"),
          ("si je t'installe sur mon téléphone, est-ce que tu pourrais faire la connexion", "telephone"))
for phrase, appareil in OUVRIR:
    with Monde():
        attente = []
        r = d222.ailleurs(phrase, attente.append)
        verifier(f"QR code et guide {appareil} : « {phrase} »", montres == [appareil] and r and "QR code" in r and not attente, (r, montres))
        verifier("   PC allumé, éveillé, Jarvis lancé ; rien d'écrit, pas de Telegram", r and "allumé et éveillé, avec Jarvis lancé" in r and "Telegram" not in r and "tablette" not in r and not ecrits, r)

AILLEURS = ("connecte mon téléphone en bluetooth", "connecte mon téléphone au wifi", "connecte mon téléphone au wi-fi", "appelle mon téléphone", "où est mon téléphone", "envoie la photo sur mon téléphone",
            "connecte la manette à mon pc", "active le partage de connexion de mon téléphone", "connecte mon téléphone en usb", "transfère les fichiers de mon téléphone", "désactive les notifications de mon téléphone",
            "ne connecte pas mon téléphone", "je ne veux pas jarvis sur mon téléphone", "active la tablette", "montre le qr code de la tablette", "active le wifi du téléphone", "connecte mon casque",
            "je voudrais installer jarvis sur mon portable android samsung.", "branche mon téléphone sur le chargeur", "active le mode avion de mon téléphone", "le qr code de mon billet", "connecte telegram à mon téléphone")
for phrase in AILLEURS:
    with Monde():
        r = d222.ailleurs(phrase, [].append)
        verifier(f"pas pour ici : « {phrase} »", r is None and not montres, r)

# loin de la maison, Telegram reste la réponse, et reste seulement proposé
for phrase in ("je veux te relier à mon téléphone en 4G", "peux-tu te connecter à mon téléphone à l'extérieur", "comment te relier à mon téléphone quand je suis en voiture"):
    with Monde():
        attente = []
        r = d222.ailleurs(phrase, attente.append)
        verifier(f"loin : Telegram proposé : « {phrase} »", not montres and r and "Telegram" in r and len(attente) == 1, r)
with patch.object(tg, "_verifier_lien", lambda *a, **k: None, create=True):
    verifier("« connecte mon téléphone » n'est pas pris par Telegram", tg.commande("connecte mon téléphone") is None)

for qui in ({"enfant": True}, {"invite": True}):
    for phrase in ("connecte mon téléphone", "active Jarvis sur mon iPhone", "montre le QR code du téléphone", "désactive l'accès du téléphone", "si je t'installe sur mon téléphone, est-ce que tu pourrais faire la connexion"):
        for ouvert in (True, False):
            with Monde(ouvert=ouvert, **qui):
                r = d222.ailleurs(phrase, [].append)
                verifier(f"{list(qui)[0]}, accès {'ouvert' if ouvert else 'fermé'} : refus « {phrase} »", r and "adulte" in r and not montres and not ecrits, (r, montres))
    with Monde(**qui):
        r = d175.commande("donne-moi le QR code pour t'installer sur mon iPhone")
        verifier(f"{list(qui)[0]} : refus par l'autre chemin aussi", "adulte" in str(r) and not montres, r)
        r = t.commande("active la tablette", enfant=qui.get("enfant", False), invite=qui.get("invite", False))
        verifier(f"{list(qui)[0]} : la tablette reste refusée, mêmes mots", r == "Seul un adulte peut régler l'accès de la tablette.", r)

with Monde(ouvert=False):
    r = d222.ailleurs("connecte mon téléphone", [].append)
    verifier("accès fermé : il s'ouvre une seule fois, comme « active la tablette »", montres == ["telephone"] and len(ecrits) == 1, (r, montres, len(ecrits)))
with Monde():
    r = d222.ailleurs("désactive l'accès du téléphone", [].append)
    verifier("couper : dit que l'accès est commun, ne coupe rien", r and "désactive la tablette" in r and not ecrits and not montres, r)
with Monde():
    r = d222.ailleurs("jarvis ne se connecte pas à mon téléphone", [].append)
    verifier("panne : que vérifier, sans rien afficher", r and "Wi-Fi" in r and "éveillé" in r and not montres and not ecrits, r)
with Monde():
    r = t.commande("montre le qr code de la tablette")
    verifier("tablette : même QR code, sans mot d'appareil, avec le rappel du PC", montres == ["tablette"] and "tablette" in r and "éveillé" in r and not ecrits, r)
for phrase, appareil in (("donne-moi le QR code pour t'installer sur mon iPhone", "iphone"), ("montre le QR code pour installer Jarvis sur ma tablette", "tablette"),
                         ("donne-moi le QR code pour pouvoir te mettre sur un téléphone portable Android", "android"), ("redonne le QR code", "tablette")):
    with Monde():
        r = d175.commande(phrase)
        verifier(f"guide {appareil} par l'autre chemin : « {phrase} »", montres == [appareil], (r, montres))

# le mot juste, pour le bon appareil
t._telephones.clear(); t._telephones.add("faux-telephone")
verifier("un téléphone s'entend dire « téléphone »", t._mot("faux-telephone", "Pense à recharger ta tablette.") == "Pense à recharger ton téléphone.")
verifier("une tablette garde ses phrases", t._mot("fausse-tablette", "Pense à recharger ta tablette.") == "Pense à recharger ta tablette.")
t._telephones.clear()

# par le vrai chemin de Jarvis, de la phrase entendue à la réponse
for phrase, appareil in (("connecte mon téléphone", "telephone"), ("active Jarvis sur mon iPhone", "iphone"), ("montre le QR code du téléphone", "telephone"), ("montre le qr code de la tablette", "tablette")):
    with Monde():
        b.c._attente = None
        r = b.c.commande_instantanee([phrase])
        verifier(f"chemin complet : « {phrase} »", montres == [appareil], (str(r)[:200], montres))
# 2.24 accès extérieur. Pas de modification du pare-feu, aucune ouverture de guide non sollicitée.
for phrase in ("comment utiliser le réacteur sur mon iPhone en 5G",
               "connecte mon téléphone à distance sans VPN",
               "je veux avoir Jarvis sur ma tablette en déplacement",
               "le QR code de mon téléphone ne fonctionne pas en 4G",
               "comment utiliser l’interface de Jarvis sur Android à l’extérieur",
               "je voudrais utiliser le réacteur sur mon téléphone hors de la maison"):
    with Monde():
        attente=[]
        r=d222.ailleurs(phrase,attente.append)
        verifier("accès distant sans activation "+phrase, r and "VPN" in r and "éveillé" in r and "QR code seul" in r and "Telegram" not in r and not attente and not montres and not ecrits, r)
    with Monde():
        b.c._attente=None
        r=b.c.commande_instantanee([phrase])
        verifier("accès distant complet "+phrase, r and "VPN" in r and not b.c._attente and not montres and not ecrits, r)
    for enfant in (True,False):
        with Monde(enfant=enfant,invite=not enfant):
            attente=[]
            r=d222.ailleurs(phrase,attente.append)
            verifier("profil protégé "+phrase, r and "adulte" in r and not attente and not montres and not ecrits,r)
for phrase in ("connecte mon casque bluetooth à mon téléphone en voiture","comment installer Telegram sur mon téléphone en 5G","appelle mon téléphone à distance","transfère les photos de mon téléphone en 4G","active le partage de connexion de mon téléphone en 5G"):
    verifier("autre fonction "+phrase,d222._guide_exterieur(phrase,None) is None)

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
