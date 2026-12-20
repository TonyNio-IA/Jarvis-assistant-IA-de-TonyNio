"""Le rattrapage ne rejoue jamais une action tronquée ni une ancienne autorisation."""
import sys,time,io,contextlib
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_claude as j,jarvis_commandes as c,jarvis_assistants as a
import jarvis_enfant as enfant,jarvis_extras as extras
tests=[]
def check(b,nom):
    tests.append(bool(b))
    if not b: print("NON",nom)
with patch.object(a,"reponse_action",return_value=None),patch.object(c,"commande_instantanee",return_value="outil") as routage:
    for debut in ("N'exécute pas la phrase suivante.","Voici ce qu'il m'a dit.","Je te donne un exemple.","Seulement demain !"):
        for fin in ("Ouvre Chrome.", "Coupe le son.", "Supprime mes rappels.", "Éteins la lumière du salon."):
            routage.reset_mock()
            j.rattrapage_local(debut+" "+fin)
            check(not routage.called,debut+fin)
for q in ("Quelle heure est-il ?", "Il est quelle heure ?", "Tu aurais l'heure ?","Quel jour sommes-nous ?"):
    r=j.rattrapage_local("Je répète. "+q)
    check(r and ("il est" in r.lower() or "sommes" in r.lower() or "on est" in r.lower()),(q,r))
with patch.object(j,"_ouvrir_assistants",return_value=True) as ouvrir,patch.object(c,"_profil_ctx",return_value="A") as ctx,patch.object(j,"_etat_du_message",return_value="deconnecte"),patch.object(j,"_une_fois_par_heure",return_value=True),patch.object(enfant,"actif",return_value=False) as petit,patch.object(extras,"invite",return_value=False) as invite:
    for cas in ("oui","non puis oui","profil","enfant","invite","ancienne action","expiré","autre demande"):
        ouvrir.reset_mock()
        ctx.return_value="A"
        petit.return_value=invite.return_value=False
        j.proposer_un_assistant("test")
        ancien=j._proposition["action"]
        c._attente=None
        if cas=="profil":ctx.return_value="B"
        if cas=="enfant":petit.return_value=True
        if cas=="invite":invite.return_value=True
        if cas=="non puis oui":j.rattrapage_local("non")
        if cas=="autre demande":j.rattrapage_local("Une autre question.")
        if cas=="expiré":j._proposition["fin"]=time.time()-1
        if cas=="ancienne action":
            j.proposer_un_assistant("test")
            ancien()
        else:
            j.rattrapage_local("oui")
            j.rattrapage_local("oui")
        check(ouvrir.call_count==int(cas=="oui"),cas)
    for cas in ("oui","non","autre demande","profil"):
        ouvrir.reset_mock()
        ctx.return_value="A"
        j.proposer_un_assistant("test")
        if cas=="profil":ctx.return_value="B"
        if cas=="autre demande":c.commande_instantanee(["Quelle heure est-il ?"])
        if cas=="non":c.commande_instantanee(["non"])
        else:c.commande_instantanee(["oui"])
        j.rattrapage_local("oui")
        check(ouvrir.call_count==int(cas=="oui"),"réponse habituelle "+cas)
print(sum(tests),"/",len(tests))
assert all(tests)
