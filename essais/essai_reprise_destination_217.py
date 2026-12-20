"""Vérification de la cible finale et de l'absence de double effet en cas de correction."""
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import unquote
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_profils_navigateur as nav
c=b.c
ok=[]
with patch.object(c.jarvis_web,"ouvrir_devant") as ouvrir, patch.object(c,"_menu_demarrer",return_value={}), patch.object(c,"_store",{}), patch.object(c,"applications_connues",return_value={}), patch.object(c,"_programme_sans_raccourci",return_value=None), patch.object(c,"_application_windows",return_value=None),patch.object(nav,"profils",return_value=[("Profile 3","Travail"),("Default","Maison")]),patch.object(nav,"lancer",return_value=True) as choix,patch.object(c.jarvis_web,"navigateur_installe",return_value="test.exe"):
    def verifier(p,cible):
        ouvrir.reset_mock()
        choix.reset_mock()
        c._derniere_locale.clear()
        c._attente=None
        _,r,effets=b.essayer(p)
        sorties=[unquote(a.args[0]).lower() for a in ouvrir.call_args_list]+[str(a.args).lower() for a in choix.call_args_list]
        bon=not effets and (len(sorties)==1 and all(x in sorties[0] for x in cible) if cible else not sorties)
        ok.append(bon)
        if not bon: print("RATÉ",p,sorties,str(r)[:40],str(effets)[:45])
    for lien in ["non,","plutôt","en fait"]:
        verifier("mets Stromae sur Spotify, "+lien+" sur Deezer",("deezer.com/search/stromae",))
        verifier("cherche le film Coco sur Netflix, "+lien+" sur Prime Video",("primevideo.com/search/?phrase=coco",))
        verifier("ouvre Gmail dans Chrome avec le profil Travail, "+lien+" dans Firefox",("firefox","profile 3","mail.google.com"))
        verifier("ouvre Gmail dans Chrome avec le profil Travail, "+lien+" avec le profil Maison",("chrome","default","mail.google.com"))
    for q in ["mets Stromae sur Spotify, non sur Netflix","mets Stromae sur Spotify, non sur le service inconnu","mets Stromae sur Spotify, non finalement annule","ouvre Gmail dans Chrome avec le profil Travail, non sur Spotify"]:
        verifier(q,None)
    with patch.object(c,"_jeu_sur_client",return_value="Demande simulée.") as jeu:
        for cible,nom in [("epic","Epic Games"),("gog","GOG Galaxy"),("ubisoft","Ubisoft Connect")]:
            jeu.reset_mock()
            verifier("lance Nova sur Steam, non sur "+cible,None)
            ok.append(jeu.call_count==1 and jeu.call_args.args[0].lower()=="nova" and jeu.call_args.args[1]==nom)
            if not ok[-1]: print("RATÉ",cible,jeu.call_args)
        with patch.object(c,"_catalogues_destinations",side_effect=OSError):
            jeu.reset_mock()
            verifier("lance Nova sur Steam, non sur Epic",None)
            ok.append(not jeu.called)
        with patch.object(c.jarvis_enfant,"actif",return_value=True):
            jeu.reset_mock()
            verifier("lance Nova sur Steam, non sur Epic",None)
            ok.append(not jeu.called)
            verifier("ouvre Gmail dans Chrome avec le profil Travail, plutôt dans Firefox",None)
import jarvis_reprise as R
catalogue={"audio":{"mixora","tessia"},"video":{"visiona","netli"},"jeu":{"arcadia","plate forme"},"navigateur":{"navi","furet"}}
for famille,paire in catalogue.items():
    for a,z in (sorted(paire),sorted(paire,reverse=True)):
        for verbe in ("cherche","mets","ouvre","lance"):
            for mot in ("non","plutôt","en fait","je voulais dire","pardon","finalement"):
                demande=f"{verbe} Objet 42 sur {a}, {mot} sur "
                autres="jeu" if famille!="jeu" else "audio"
                for terme,attendu in [(z,f"{verbe} Objet 42 sur {z}"),("hasard",False),(sorted(catalogue[autres])[0],False),(z+" puis ferme ça",False)]:
                    ok.append(R.reviser_destination(demande+terme,lambda:catalogue)==attendu)
                    if not ok[-1]:print("RATÉ",demande,terme)
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)
