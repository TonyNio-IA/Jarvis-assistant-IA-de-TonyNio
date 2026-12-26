"""Vérifie le routage, la télé et les appareils d'un logement fictif, hors réseau."""
import os,sys,contextlib,io,tempfile,asyncio
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bac_a_sable as b
os.environ['LOCALAPPDATA']=b.DOSSIER
import jarvis_maison as h,jarvis_commandes as c,jarvis_tele as tv,jarvis_mails,jarvis_enfant,jarvis_extras
from unittest.mock import patch
n=0
def check(ok,what):
    global n
    if not ok: raise AssertionError(str(what))
    n+=1
class Tv:
    def __init__(self,l=4,m=20):
        self.is_on=True
        self.volume_info=dict(level=l,max=m,muted=False)
        self.touches=[]
    def send_key_command(self,k):
        self.touches.append(k)
        self.volume_info["level"]+=1 if k.endswith("UP") else -1
def sim(actions,cible=None):
    async def sans_pause(s): pass
    with patch.object(asyncio,'sleep',sans_pause):
        try: tv._envoyer(ecran,actions).send(None)
        except StopIteration: pass
        else: raise AssertionError('attente non simulée')
    return True,None
def parcours(q):
    with contextlib.redirect_stdout(io.StringIO()):
        _,r,e=b.essayer(q)
    print(q, str(r)[:65], [str(x).split(':')[0][:10] for x in e])
    return str(r),e
cfg={'appareils':{'lumiere salon':'light.salon','lumiere cuisine':'light.cuisine','ventilateur bureau':'fan.b','prise lampe':'switch.lampe','tele salon':'media_player.tv'}}
etat={x:{'entity_id':x,'state':'off','attributes':{}} for x in cfg['appareils'].values()}
etat['media_player.tv'].update(state='on',attributes={'volume_level':.2})
actions=[]
def appel(conf,path,data=None):
    if data is None: return etat[path.split('/')[-1]]
    actions.append((path,data))
    v=etat[data['entity_id']]
    v['state']='off' if path.endswith('turn_off') else 'on'
    if 'brightness_pct' in data:v['attributes']['brightness']=round(data['brightness_pct']*2.55)
    if 'volume_level' in data:v['attributes']['volume_level']=data['volume_level']
    return []
with patch.object(h,'appel',appel),patch.object(h,'charger',lambda p:cfg),patch.object(jarvis_mails,'profil_actif',lambda:'fictif'):
 f=h.fichier('fictif')
 f.parent.mkdir(parents=True,exist_ok=True)
 f.write_text('test')
 from copy import deepcopy
 def verifier(q,rep,attendu=None,verbe=None,niveau=None,mutation=None):
    actions.clear()
    r,e=parcours(q)
    check(not e and not actions and "pièce" in r,(q,r,e,actions))
    if mutation:mutation()
    r,e=parcours(rep)
    if attendu:
        check(not e and len(actions)==1 and actions[0][1].get("entity_id")==attendu and actions[0][0].endswith(verbe)
              and actions[0][1].get("brightness_pct")==niveau and ("confirm" in r or " est allumé" in r or " est éteint" in r),(q,rep,r,e,actions))
    else:check(not actions and not str(r).startswith("ERREUR"),(q,rep,r,actions))
    if rep in ("annule","non","salon ||| cuisine","salon ||| autre"):check(not e and r!="None",rep)
 for q,rep,dest,op,niv in [
    ("allume la lumière","le salon","light.salon","turn_on",None),
    ("éteins la lampe","dans la cuisine","light.cuisine","turn_off",None),
    ("mets la lumière à 35 %","cuisine","light.cuisine","turn_on",35),
    ("active le ventilateur","du bureau","fan.b","turn_on",None),
    ("allume la lumière","salon ||| le salon","light.salon","turn_on",None)]:
    verifier(q,rep,dest,op,niv)
 for rep in ("annule","salon ||| cuisine","cave","non","pas la cuisine","le salon et la cuisine","salon ||| autre"):
    verifier("allume la lumière",rep)
    parcours("salon")
    check(not actions,"choix périmé")
 with patch.object(c,"_profil_ctx",return_value="A") as ctx:
    verifier("allume la lumière","salon",mutation=lambda:setattr(ctx,"return_value","B"))
 for mod,cle in [(jarvis_enfant,"actif"),(jarvis_extras,"invite")]:
    with patch.object(mod,cle,return_value=False) as ctx:
        verifier("allume la lumière","salon",mutation=lambda:setattr(ctx,"return_value",True))
 with patch.dict(cfg['appareils']):
    verifier("allume la lumière","salon",mutation=lambda:cfg["appareils"].update({"lumiere salon":"light.autre"}))
 def expirer():
    p,instant,choix=c._derniere_locale["piece_maison"]
    c._derniere_locale["piece_maison"]=(p,instant-21,choix)
 verifier("allume la lumière","salon",mutation=expirer)
 verifier("allume la lumière","cuisine",mutation=lambda:f.write_text("autre installation"))
 actions.clear()
 parcours("allume la lumière")
 parcours("quelle heure est-il")
 parcours("salon")
 check(not actions,"sujet changé")
 actions.clear(); r_,e_=parcours("mets le volume de la télévision à 6 %"); check(not e_ and "confirmé à 6 pour cent" in r_ and actions[0][1].get("entity_id")=="media_player.tv",(r_,e_,actions))      # 2.23 (n° 135) : une seule télé, plus de question
 check(actions[0][1].get("volume_level")==0.06,"niveau télé")
 with patch.dict(cfg["appareils"]):
    cfg["appareils"].update({"lumiere bureau":"light.b","lumiere le salon":"light.duplicate","lumiere salle de bain":"light.bain","lumiere atelier 2":"light.atelier2"})
    for nom in ("light.b","light.duplicate","light.bain","light.atelier2"):
        etat[nom]={"entity_id":nom,"state":"off","attributes":{}}
    for texte,ident in [("le bureau","light.b"),("la salle de bain","light.bain"),("dans l'atelier 2","light.atelier2"),("le salon",None),("ouvre le bureau",None),("allume mon ordinateur",None),("plutôt pas le bureau",None),("surtout pas le bureau",None),("la cuisine ou le bureau",None),("le bureau, non, la cuisine",None),("la cuisine ||| le bureau",None)]:
        verifier("allume la lumière",texte,ident,"turn_on")
    actions.clear()
    parcours("allume la lumière")
    r,e=parcours("le salon")
    check("pièce" in r and not e and not actions,"collision entre deux pièces avec et sans article")
 print(n,"contrôles")
