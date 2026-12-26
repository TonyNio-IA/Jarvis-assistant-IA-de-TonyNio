# -*- coding: utf-8 -*-
"""2.23 (n° 190) : trouver les télés Android TV et Google TV sur le réseau de la maison, quelle que soit la box.
Avant, l'adresse n'était lue que dans la Freebox. Ces télés s'annoncent elles-mêmes (« _androidtvremote2._tcp », le même service
que l'application Google TV) : Jarvis écoute ces annonces quelques secondes, sans rien commander et sans rien afficher à l'écran.
Module zeroconf : déjà installé avec Jarvis (pyatv). Essayé en vrai sur un Freebox Player seulement ; les autres marques sont compatibles
d'après le protocole, pas encore essayées par nous."""
import json
import os
import time

SERVICE = "_androidtvremote2._tcp.local."
_memo = {"quand": 0.0, "liste": []}


def _dossier():
    import jarvis_tele
    return jarvis_tele.DOSSIER_CERT


def _parcourir(duree):
    """[{"nom", "ip"}] des télés qui s'annoncent pendant « duree » secondes."""
    from zeroconf import ServiceBrowser, Zeroconf
    trouvees = {}
    zc = Zeroconf()

    class Ecoute:
        def add_service(self, z, type_, nom):
            info = z.get_service_info(type_, nom, timeout=1500)
            ips = [a for a in (info.parsed_addresses() if info else []) if ":" not in a]
            if ips:
                trouvees[ips[0]] = nom.removesuffix("." + SERVICE)

        def update_service(self, *a):
            pass

        def remove_service(self, *a):
            pass
    try:
        ServiceBrowser(zc, SERVICE, Ecoute())
        fin = time.monotonic() + duree
        while time.monotonic() < fin:
            time.sleep(0.1)
    finally:
        zc.close()
    return [{"nom": nom, "ip": ip} for ip, nom in sorted(trouvees.items(), key=lambda x: x[1].lower())]


def chercher(forcer=False, duree=3.0):
    """Les télés du réseau (gardées 10 minutes). [] si rien, ou si la recherche est impossible."""
    if not forcer and _memo["liste"] and time.monotonic() - _memo["quand"] < 600:
        return list(_memo["liste"])
    try:
        liste = _parcourir(duree)
    except Exception as erreur:
        print("Télés sur le réseau :", type(erreur).__name__)
        liste = []
    _memo.update(quand=time.monotonic(), liste=liste)
    return list(liste)


def choisie():
    """Le nom de la télé associée, choisi à l'association, ou None."""
    try:
        with open(os.path.join(_dossier(), "reseau.json"), encoding="utf-8") as f:
            return str(json.load(f).get("nom") or "") or None
    except (OSError, ValueError, AttributeError):
        return None


def garder(nom):
    try:
        os.makedirs(_dossier(), exist_ok=True)
        chemin = os.path.join(_dossier(), "reseau.json")
        with open(chemin + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"nom": str(nom)}, f, ensure_ascii=False)
        os.replace(chemin + ".tmp", chemin)
        return True
    except OSError as erreur:
        print("Télé choisie non retenue :", type(erreur).__name__)
        return False


def adresse(appareil=None, forcer=False):
    """L'adresse de la télé voulue, ou None. Plusieurs télés et aucun choix fait : None, on ne devine pas."""
    liste = chercher(forcer=forcer)
    nom = appareil if appareil and appareil.lower() != "player" else choisie()
    if nom:
        return next((t["ip"] for t in liste if t["nom"].strip().lower() == nom.strip().lower()), None)
    return liste[0]["ip"] if len(liste) == 1 else None
