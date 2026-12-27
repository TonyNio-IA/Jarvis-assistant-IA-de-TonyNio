"""Contrôles locaux, sans connexion réelle, sans stockage hors du dossier de test."""
from pathlib import Path
import json
import os
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # lancé depuis tests ou essais : les modules de Jarvis
import jarvis_maison as maison
import jarvis_maison_ui as module

def interdit(*a, **k):
    raise AssertionError("Accès réel interdit")
def refuse(action, erreur=ValueError):
    try:
        action()
    except erreur:
        return
    raise AssertionError("Refus attendu")

def etat(ident, **attrs):
    return dict(entity_id=ident, state="off", attributes=attrs)

etats = [etat("light.tuya_bureau", friendly_name="Bureau"),
         etat("light.cuisine"), etat("switch.tuya_prise",device_class="outlet"),
         etat("cover.volet",device_class="shutter"), etat("cover.porte",device_class="garage"),
         etat("sensor.bureau",device_class="temperature",unit_of_measurement="°C"),
         etat("sensor.fuite",device_class="water"), etat("climate.thermostat"),
         etat("switch.chauffage"), etat("switch.tuya",friendly_name="Radiateur"),
         etat("lock.entree"), etat("light../danger"), dict(entity_id="light.perdue",state="unavailable"),
         etat("switch.bouilloire"), etat("switch.tuya2",friendly_name="Fer à repasser"),
         etat("switch.kitchen_oven"), etat("switch.tuya3",friendly_name="Sèche-linge"), etat("switch.gas_valve")]
assert maison.interdit("switch.convecteur_chambre") and maison.interdit("switch.tuya", "Plaque de cuisson")
assert not maison.interdit("switch.tuya_prise", "Prise salon") and not maison.interdit("light.gaspard")
assert set(module._catalogue(etats)) == {"light.tuya_bureau","switch.tuya_prise","sensor.bureau","light.cuisine","cover.volet"}
for nom in ("", "chauffage", "salon puis cuisine", "partout"):
    refuse(lambda:module._alias("light.x",nom))

profil=["adulte"]
enfant=[False]
invite=[False]
faux = dict(jarvis_profils=SimpleNamespace(actif=lambda:profil[0]),
            jarvis_enfant=SimpleNamespace(actif=lambda:enfant[0]),
            jarvis_extras=SimpleNamespace(invite=lambda:invite[0]),
            jarvis_mails=SimpleNamespace(profil_actif=lambda:profil[0]),
            jarvis_assistants=SimpleNamespace(chiffrer_cle=lambda s:s.encode().hex(),
                                              dechiffrer_cle=lambda s:bytes.fromhex(s).decode()))
def lire(cfg,chemin):
    assert chemin == "states"
    assert cfg["url"]=="https://maison.invalid:8123"
    return etats
url="https://maison.invalid:8123"
with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp, patch.dict(sys.modules,faux), \
     patch.dict(os.environ,LOCALAPPDATA=tmp), patch("socket.socket.connect",interdit), \
     patch.object(maison, "os", SimpleNamespace(**vars(os))), \
     patch.object(maison,"appel",side_effect=lire) as appel:
    # La protection doit interdire l'association en mode essai, avant toute requête.
    os.environ["JARVIS_DONNEES_ESSAI"] = tmp
    refuse(module.Association, PermissionError)
    assert not appel.called and not maison.fichier("adulte").exists()
    # Reproduire ensuite le mode normal uniquement dans ce contexte restauré
    # à la sortie du bloc. Tous les accès réseau sont interdits, l'appel est fictif.
    assert maison.fichier("adulte").resolve().is_relative_to(Path(tmp).resolve())
    # La fenêtre importe le thème et le compte. Eux gardent le dossier provisoire.
    maison.os.environ = {k:v for k,v in os.environ.items() if k != "JARVIS_DONNEES_ESSAI"}
    assert module.os.environ["JARVIS_DONNEES_ESSAI"] == tmp and maison.os.environ["LOCALAPPDATA"] == tmp
    enfant[0]=True
    refuse(module.Association,PermissionError)
    enfant[0]=False
    invite[0]=True
    refuse(module.Association,PermissionError)
    invite[0]=False
    a=module.Association()
    for adresse in ("http://maison.invalid","https://moi@maison.invalid","https://maison.invalid/api/"):
        refuse(lambda:a.tester(adresse,"fictif"))
    appel.assert_not_called()
    a.tester(url,"fictif")
    a.autoriser("light.tuya_bureau","Bureau")
    a.autoriser("switch.tuya_prise","Salon")
    refuse(lambda:a.autoriser("light.cuisine","buréau"))
    refuse(lambda:a.autoriser("switch.chauffage","Salon"))
    profil[0]="autre"
    refuse(a.enregistrer,PermissionError)
    profil[0]="adulte"
    a.enregistrer()
    assert "fictif" not in maison.fichier("adulte").read_text()
    assert maison.charger("adulte")["appareils"]=={"lumiere bureau":"light.tuya_bureau","prise salon":"switch.tuya_prise"}
    assert not maison.fichier("autre").exists()
    ordres=[]
    sim={"light.tuya_bureau":"off", "switch.tuya_prise":"on"}
    def commande_fictive(cfg,chemin,donnees=None):
        if donnees is None:
            ident=chemin.removeprefix("states/")
            return {"entity_id":ident,"state":sim[ident]}
        ident=donnees["entity_id"]
        ordres.append((chemin,ident))
        sim[ident]="on" if chemin.endswith("turn_on") else "off"
    with patch.object(maison,"appel",side_effect=commande_fictive), patch.object(maison,"diagnostic"):
        assert "La lumière du bureau est allumée" in maison.commande("allume lampe bureau")
        assert "La prise du salon est éteinte" in maison.commande("éteins la prise du salon")
        assert "pas associé" in maison.commande("allume la lampe de la cuisine")
        enfant[0]=True
        assert "adulte" in maison.commande("allume la prise du salon")
        enfant[0]=False
        profil[0]="autre"
        assert not maison.commande("allume lampe bureau")
        profil[0]="adulte"
        assert ordres==[("services/light/turn_on","light.tuya_bureau"),("services/switch/turn_off","switch.tuya_prise")]
        # 2.19 : une prise de chauffage associée avant le filtre n'est plus pilotée, ni allumée ni éteinte
        for sens in (True, False):
            assert maison._agir({}, "prise salon", "switch.radiateur_salon", "switch", sens)[0] is False
        assert len(ordres) == 2

    refuse(a.enregistrer,PermissionError)
    b=module.Association()
    refuse(lambda:b.tester("https://autre.invalid",""))
    assert appel.call_count == 1
    b.tester(url,"")
    assert b.choix==a.choix
    profil[0]="autre"
    refuse(b.deconnecter,PermissionError)
    profil[0]="adulte"
    with patch.object(maison, "appel", side_effect=OSError("fictif")):
        refuse(lambda:b.tester(url,""),OSError)
        refuse(b.enregistrer)
    assert maison.charger("adulte")["jeton"]=="fictif"
    # 2.19 : une ancienne association au nom refusé est nommée, et ne bloque pas l'ajout d'un autre appareil
    b.tester(url, "")
    b.choix["light.cuisine"] = "porte"
    b.autoriser("switch.tuya_prise", "Chambre")
    refuse(b.enregistrer, module.NomRefuse)
    del b.choix["light.cuisine"]
    b.deconnecter()
    assert not maison.fichier("adulte").exists()
    # 2.19 : suppression d'un profil ou désinstallation : plus aucune association chiffrée
    for nom in ("un", "deux"):
        maison.fichier(nom).write_text("00")
    assert maison.oublier("un") and not maison.fichier("un").exists() and maison.fichier("deux").exists()
    assert maison.oublier("absent") and maison.oublier() and not maison.fichier("deux").exists()
    import tkinter as tk
    from tkinter import ttk, messagebox
    racine=tk.Tk()
    racine.withdraw()
    ui=SimpleNamespace(tk=tk,racine=racine,px=lambda x:x)
    def widgets(parent):
        for fils in parent.winfo_children():
            yield fils
            yield from widgets(fils)
    def clic(texte):
        next(x for x in widgets(fen) if isinstance(x,ttk.Button) and x.cget("text")==texte).invoke()
    with patch.object(messagebox,"askyesno",return_value=True), patch.object(messagebox,"showinfo"), \
            patch.object(messagebox,"showwarning",side_effect=interdit):
        fen=module.ouvrir(ui)
        fen.withdraw()
        serveur,jeton,piece=[x for x in widgets(fen) if isinstance(x,ttk.Entry)]
        tableau=next(x for x in widgets(fen) if isinstance(x,ttk.Treeview))
        assert jeton.cget("show")
        # 2.19 : guide pas à pas. Presse-papiers et navigateur simulés : rien du PC n'est lu ni ouvert.
        copie=["rien d'utile"]
        fen.clipboard_get=lambda: copie[0]
        pages=[]
        with patch.object(module,"_ouvrir_navigateur",side_effect=pages.append):
            clic("Créer un jeton")
            assert not pages                      # sans adresse : rien n'est ouvert, la marche à suivre est dite
            serveur.insert(0,url)
            clic("Créer un jeton")
            assert pages==[url+"/profile/security"]
        clic("Coller le jeton")
        assert not jeton.get()                    # rien qui ressemble à un jeton : la case reste vide
        faux_jeton="eyJ"+"a"*20+"."+"b"*30+"."+"c"*40
        copie[0]="Voici : "+faux_jeton+" (à garder secret)"
        clic("Coller le jeton")
        assert jeton.get()==faux_jeton
        jeton.delete(0,"end")
        fin=time.monotonic()+1.6                  # repéré tout seul, sans cliquer
        while not jeton.get() and time.monotonic()<fin:
            racine.update()
            time.sleep(.025)
        assert jeton.get()==faux_jeton
        jeton.delete(0,"end")
        copie[0]=""
        jeton.insert(0,"fictif")
        clic("Tester la connexion")
        fin=time.monotonic()+4
        while not tableau.get_children() and time.monotonic()<fin:
            racine.update()
            time.sleep(.025)
        assert not jeton.get() and "light.tuya_bureau" in tableau.get_children()
        tableau.selection_set("light.tuya_bureau")
        racine.update()
        piece.insert(0,"Bureau")
        clic("Autoriser")
        clic("Enregistrer")
        assert maison.charger("adulte")["appareils"]=={"lumiere bureau":"light.tuya_bureau"}
        fen=module.ouvrir(ui)
        fen.withdraw()
        clic("Déconnecter")
        assert not maison.fichier("adulte").exists()
    racine.destroy()
print("OK — catalogue, profils, refus, connexion fictive, sauvegarde, relecture et retrait via Tk.")
