"""Rapports complets. Sons synthétiques et dépôt en mémoire, sans réseau ni fenêtre."""
import base64
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch, MagicMock
import importlib

def verifier_interface(r, ui, e, choix, ok, d):
    """Interactions des deux fenêtres, sans créer de fenêtre ou lire un dossier réel."""
    faux = MagicMock()
    faux.POLICE = ("fictive", 10)
    faux.jarvis_config.chemin.return_value = str(Path(d) / 'vide')
    ecran = MagicMock()
    ecran.jarvis_extras.invite.return_value = False
    boutons = {}
    ecran.vider.side_effect = boutons.clear
    def bouton(cadre, nom, action):
        boutons[nom] = action
        return MagicMock()
    ecran.bouton.side_effect = bouton
    def controle(libelle):
        return next(v for k,v in boutons.items() if k.startswith(libelle))
    with patch.dict(sys.modules, {"jarvis_reglages_ui":faux, "tkinter":MagicMock()}), \
         patch.object(r.threading.Thread,"start",return_value=None):
        sys.modules.pop("jarvis_reglages_pages",None)
        pages = importlib.import_module("jarvis_reglages_pages")
        with patch.object(ui,"_accent",return_value="#123456"), patch.object(ui,"_fenetre",return_value=(MagicMock(),1)), \
             patch.object(ui, "_bouton",side_effect=lambda parent,nom,action,*a,**k:bouton(parent,nom,action)):
            sys.modules["tkinter"].StringVar.return_value.get.return_value = "complet"
            ui._accord()
            controle("Oui,")()
            ok(r.niveau(),"complet")
            ok(r.accord_long(), False)
        pages.page_rapports(ecran)
        ok(r.accord_long(),False)
        ok(e.plafond_s(),10)
        ok(ui.conditions_vues())
        confirmation = controle("Confirmer le rapport complet")
        choix["id"] = "c"*32
        confirmation()
        ok(r.accord_long(),False)
        choix["id"] = "b"*32
        pages.page_rapports(ecran)
        confirmation = controle("Confirmer le rapport complet")
        ecran.jarvis_extras.invite.return_value = True
        confirmation()
        ok(r.accord_long(),False)
        ok(len(boutons),0)
        ecran.jarvis_extras.invite.return_value = False
        pages.page_rapports(ecran)
        confirmation = controle("Confirmer le rapport complet")
        r.choisir_niveau("complet")
        confirmation()
        ok(r.accord_long(),False)
        controle("Confirmer le rapport complet")()
        ok(r.accord_long())
        ok(e.plafond_s(),20)
        pages.page_rapports(ecran)
        ok(e.plafond_s(),20)
        controle("Revenir à 10 secondes")()
        ok(e.plafond_s(),10)
        controle("Confirmer le rapport complet")()
        ok(r.accord_long())
        groupe = ecran.choix.call_args.args[3]
        groupe(r.NIVEAUX["technique"])
        ok(r.niveau(),"technique")
        ok(e.actif(),False)
        ok(r.accord_long(),False)
        ok(any("20 s" in k for k in boutons),False)
        groupe(r.NIVEAUX["complet"])
        ok(r.niveau(),"complet")
        ok(e.plafond_s(),10)
        ancien = controle("Confirmer le rapport complet")
        r.choisir_niveau("aucun")
        ancien()
        ok(r.niveau(),"aucun")
        ok(e.actif(),False)
        ok(any("20 s" in k for k in boutons),False)

def verification():
    with tempfile.TemporaryDirectory(prefix="audio224_") as d:
        os.environ.update(JARVIS_DONNEES_ESSAI=d, JARVIS_JOURNAL_ESSAI=str(Path(d) / 'journal.txt'))
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        import jarvis_rapports as r
        import jarvis_rapports_ui as ui
        import jarvis_extraits as e
        import jarvis_enfant
        import jarvis_extras
        import jarvis_prive
        t = 0
        def ok(v, attendu=True):
            nonlocal t
            t+=1
            if v!=attendu:
                raise AssertionError(f"Vérification {t} non satisfaite")
        def son(s):
            b=int(s*16000)*2
            return e._ENTETE.pack(b"RIFF",b+36,b"WAVE",b"fmt ",16,1,1,16000,32000,2,16,b"data",b) + b'\x11\x12'*(b//2-1)+b'\x56\x34'
        def tour(s=14.7,msg="allume la cuisine"):
            e.debut()
            return e.capturer(son(s)) and e.terminer(msg,"Je n'ai pas compris.",True,contexte={"duree":s})
        d1={"id":"b"*32,"niveau":"complet","choisi_le":1,"choisi_version":"2.22","conditions_vues":"2.22"}
        envois=[]
        def depot(req, timeout=None):
            data=json.loads(req.data)
            envois.append(data)
            if data["genre"]=="rapport":
                return io.BytesIO(b'{"ok":true,"audio220_disponible":true,"audio224_max_s":20}')
            return io.BytesIO(json.dumps(dict(ok=True,extrait=data["extrait"])).encode())
        def niveau(n,accord=False):
            with patch.object(r.threading.Thread,"start",return_value=None):
                r.choisir_niveau(n,accord_audio224=accord)
        with patch.object(r,"_donnees",d1),patch.object(r,"_version_notee",["2.24"]),patch.object(r,"_version_jarvis",lambda:"2.24"), \
             patch.object(r,"FICHIER",str(Path(d)/'rapport.json')),patch.object(r,"_vider_journal",lambda:None), \
             patch.object(r,"DEPOT",e.PREFIXE_DEPOT+"ESSAI/exec"),patch.object(r,"a_demander",lambda:False), \
             patch.object(e,"dossier",lambda:d),patch.object(r,"ouvrir_relais",depot), \
             patch.object(jarvis_enfant,"actif",lambda:False),patch.object(jarvis_extras,"invite",lambda:False), \
             patch.object(e.urllib.request,"urlopen",side_effect=AssertionError("réseau interdit")):
            for choix_ancien in ("2.20","2.21","2.22","2.23","invalide",None):
                d1["choisi_version"]=choix_ancien
                ok(ui.conditions_a_montrer());ok(tour(),False)
            d1["choisi_version"]="2.24"
            ok(ui.conditions_a_montrer(),False)
            ok(ui.conditions_vues())
            ok(r.accord_long(),False)
            ok(e.plafond_s(),10)
            d1.pop("conditions_audio224")
            d1["choisi_version"]="2.22"
            ok(ui.conditions_a_montrer());ok(tour(),False)
            ui.noter_conditions_vues()
            ok(ui.conditions_a_montrer(),False);ok(r.accord_long(),False)
            ok(e.plafond_s(),10);ok(tour());ok(e.envoyer(True),1)
            ok(len(base64.b64decode(envois[-1]["son"])),320044);ok("accord_audio224" in envois[-1],False)
            niveau("complet",True)
            ok(r.accord_long());ok(e.plafond_s(),20)
            ok("vingt" in jarvis_prive.ce_qui_part())
            ok(tour());ok(e.envoyer(False),0)
            ok(tour(1));ok(e.envoyer(True),1);ok(len(e._fichiers()),1)
            ok(r._envoyer(dict(genre="rapport",niveau="complet")));ok(r._capacite_audio.long)
            ok(e.envoyer(True),1);ok(base64.b64decode(envois[-1]["son"]),son(14.7))
            for s in (0.1,9.999,10,10.1,14.7,19.5,20,20.2):
                ok(tour(s));ok(e.envoyer(True),1)
                char=envois[-1];wav=base64.b64decode(char["son"])
                ok(char.get("accord_audio224",False),s>10)
                ok(len(wav),int(min(s,20)*16000)*2+44)
                if s<=20:ok(wav,son(s))
            ok(tour(msg="indique mon mot de passe"),False)
            with patch.object(jarvis_enfant,"actif",lambda:True):
                ok(tour(),False)
            with patch.object(jarvis_extras,"invite",lambda:True):
                ok(tour(),False)
            e.debut();niveau("complet",False)
            ok(e.capturer(son(14.7)),False);ok(e.plafond_s(),10)
            niveau("complet",True);ok(tour())
            with patch.object(jarvis_extras,"invite",lambda:True):
                ok(e.envoyer(True),0)
            niveau("complet")
            ok(e.envoyer(True),0);ok(e.en_attente(),False)
            for x in ("technique","aucun"):
                niveau("complet",True);ok(tour())
                niveau(x);ok(r.accord_long(),False);ok(e.en_attente(),False);ok(tour(),False)
            niveau("complet",True);ok(tour())
            (Path(d)/(e._fichiers()[0][1]+'.wav')).write_bytes(son(15)[:-2])
            ok(tour(2));ok(e.envoyer(True),1);ok(e.en_attente(),False)
            d1["id"]="c"*32;ok(r.accord_long(),False)
            d1["id"]="b"*32;d1.pop("choisi_le");ok(tour(),False)
            for champ in (None,False,1,"oui",{},{"version":"2.24"}):
                d1["accord_audio224"]=champ;ok(r.accord_long(),False)
            ok(ui.VERSION_CONDITIONS_LONGUES,e.VERSION_CONDITIONS_LONGUES)
            ok("20 secondes" in ui.DETAIL and "10 secondes" in ui.DETAIL)
            verifier_interface(r,ui,e,d1,ok,d)
            niveau("complet",True)
            for valeur in (True,0,False,None,"1",float("inf"),-1):
                d1["accord_audio224"]["date"]=d1["choisi_le"]=valeur
                ok(r.accord_long(),False)
            for version in ("", "test", "2.23", "2.23.99", "2.24b", "2.23.10000000"):
                ok(r.gere_audio224(version),False)
            print(f"{t} réussis, 0 ratés.")
if __name__=="__main__":
    verification()
