"""Discours rapporté et constats, indépendamment du logiciel ou de la cible. Aucun effet réel."""
import sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_nature as n
c=b.c
ok=[]
def verifier(q, condition):
    ok.append(bool(condition))
    if not condition: print("NON",q)
with patch.object(c,"_menu_demarrer",return_value={"minecraft":("Minecraft","jeu.lnk"),"discord":("Discord","d.lnk")}),patch.object(c,"_store",{}),patch.object(c,"_apprendre"):
    for q in ["je ferme Firefox moi-même","j'ouvre Chrome","je lance Minecraft","je vais éteindre le PC moi-même",
              "je n'ai pas demandé de lancer Minecraft","je t’ai pas demandé d’ouvrir Chrome",
              "je n'ai jamais demandé de fermer Firefox","je ne t'ai pas dit de lancer Discord",
              "il a dit ouvre Discord","elle m'a dit de lancer Minecraft","on m'a dit ouvre Chrome et ferme Firefox",
              "il vient de dire coupe le son","mon frère a dit ouvre Discord","tu as dit ferme Chrome",
              "Discord ne s'ouvre plus","mon navigateur ne se lance pas","Firefox ne se ferme jamais",
              "Si j'ouvre Chrome, il se passe quoi ?", "si je lance Discord que se passe-t-il",
              "et si on supprime les fichiers", "si tu fermes Firefox", "Si on coupe le son ?",
              "Non, on ne coupe pas le son.", "on ne ferme jamais Chrome", "on n'ouvre pas Discord",
              "ouvrir une application est parfois lent","lancer un jeu est compliqué"]:
        c._attente=None
        _, r, effets=b.essayer(q)
        verifier(q,not effets and not c.confirmation_en_attente() and c.DERNIER_MODULE.get("nom")=="enonce")
    for q in ["ouvre Discord","lance Minecraft","ferme Firefox"]:
        _, r, effets=b.essayer(q)
        verifier(q,bool(effets))
print(sum(ok),"/",len(ok))
sys.exit(0 if all(ok) else 1)

