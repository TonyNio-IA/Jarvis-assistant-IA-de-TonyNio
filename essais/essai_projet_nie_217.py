"""Le verbe principal détermine si une action doit être exécutée."""
import os,sys
from unittest.mock import patch,MagicMock
sys.path.insert(0,os.path.dirname(__file__))
import bac_a_sable as b
import jarvis_nature as n
ok=[]
with patch.object(b.c,'_volume',return_value=MagicMock()) as volume:
    for debut in ("je vais moi-même ","on ne va pas ","ce serait une erreur de ","j'ai oublié de ","ne va surtout pas ","ils ne doivent jamais "):
        for action in ("monter le volume à 73","baisser le son de huit","régler le son à 23 %","fermer le navigateur","lancer Firefox","supprimer mes notes","éteindre le PC"):
            phrase=debut.rstrip("e ")+"'"+action if debut.endswith("de ") and action.startswith("é") else debut+action
            volume.reset_mock()
            local,r,act=b.essayer(phrase)
            bon=n.enonce_sans_ordre(phrase) and local and not act and not volume.called
            ok.append(bool(bon))
            if not bon: print("NON",phrase,r,act)
for q in ("peux-tu convertir","pourriez-vous me convertir","tu peux convertir","vous pouvez convertir"):
    local,r,act=b.essayer(q+" vingt et un mètres en centimètres")
    ok.append(local and "2100" in r and not act)
for q in ("monte le volume","règle le son à 42","note que je vais moi-même fermer Firefox","cherche comment ne pas fermer le navigateur"):
    ok.append(not n.enonce_sans_ordre(q))
print(sum(ok),len(ok))
sys.exit(not all(ok))
