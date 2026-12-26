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
with patch.object(tv,'executer',sim):
 for q,target in [('mets le son de la télévision à six pour cent',1),('sur ma télévision mets le volume à huit',8),('monte le son de la télé de 2',6),('baisse le son de la télé',1),('mets le son de la télévision à 120',4)]:
    ecran=Tv()
    r,e=parcours(q)
    check(ecran.volume_info["level"]==target,(q,target,ecran.volume_info))
    check(not any(str(x).startswith("son") for x in e),q)
 ecran=Tv()
 ecran.volume_info=None
 check("confirme pas" in tv.commande("mets le son de la télé à 8") and not ecran.touches,'pas de valeur')
 ecran=Tv()
 ecran.send_key_command=ecran.touches.append
 check('confirme pas' in tv.commande("mets le son de la télé à 8") and len(ecran.touches)==1,'pas de retour')
 ecran=Tv()
 ecran.volume_info['muted']=True
 check('sourdine' in tv.commande('mets la télé à un volume à 8') and not ecran.touches,'muet')
 ecran=Tv()
 check('aucun volume' in tv.commande("remets le volume du PC à 35 et la télévision à 8".lower()) and not ecran.touches,'conflit')
 ecran=Tv()
 for q in ["le son de la télé est à 8", "mets le volume de la télé de la cave à 7", "je pensais que tu allais mettre le son de la télé à 9"]:
    check(tv.commande(q) and not ecran.touches,q)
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
 for q,ident,act in [('allume la lumière du salon','light.salon','turn_on'),('éteins la lumière du salon','light.salon','turn_off'),('allume la lumière de la cuisine','light.cuisine','turn_on'),('allume la lampe du salon à 40 %','light.salon','turn_on'),('active le ventilateur du bureau','fan.b','turn_on'),('coupe la prise lampe','switch.lampe','turn_off'),('mets le volume de la télévision du salon à 6 %','media_player.tv','volume_set')]:
    actions.clear()
    r,e=parcours(q)
    check(len(actions)==1 and actions[0][1]['entity_id']==ident and actions[0][0].endswith(act), (q,actions))
    check(('confirm' in r or ' est allumé' in r or ' est éteint' in r) and not e,(r,e))
 for q in ["n'allume pas la lumière du salon","comment éteindre la lumière de la cuisine","éteins la lumière de la cave","éteins la lumière","allume la lumière du salon à 140 %"]:
    actions.clear()
    h.commande(q)
    check(not actions,q)
 for mod,key in [(jarvis_enfant,'actif'),(jarvis_extras,'invite')]:
    with patch.object(mod,key,lambda:True):
        check('adulte' in h.commande('éteins la lumière du salon') and not actions,'profil')
 etat['light.salon']['state']='unavailable'
 check('confirmer' in h.commande('allume la lampe du salon') and not actions,'hors ligne')
 with patch.object(jarvis_mails,'profil_actif',lambda:'autre'):
    check(h.commande('allume la lampe du salon') is None and not actions,'isolé')
check(h.origine("http://192.168.0.50:8123")==("http","192.168.0.50",8123) or bool(h.origine("http://192.168.0.50:8123")),"http local accepté (2.19)")
for invalid in ["http://example.invalid:8123","http://8.8.8.8:8123","https://user:pw@example.invalid","https://example.invalid/path"]:
    try: h.origine(invalid)
    except ValueError: check(True,invalid)
    else: raise AssertionError(invalid)
for q,part in [('je ne veux surtout pas éteindre mon ordinateur','pas'),('comment redémarrer mon ordinateur','Windows'),('quel programme utilise le plus mon processeur actuellement','processeur'),('remets le son du pc à 35','35'),('je veux faire une recherche sur internet','chercher'),('ouvre-moi la chaîne youtube de Nova','Nova'),('hum ouvre-moi chrome euh non finalement ouvrait youtube','YouTube')]:
    r,e=parcours(q)
    check(part.lower() in r.lower() and not c.confirmation_en_attente(),(q,r))
with patch.dict(os.environ, {"JARVIS_DONNEES_ESSAI": "1"}):
    for action in (lambda: h.charger("fictif"), lambda: h.appel({}, "/"), h.associer):
        try:
            action()
        except PermissionError:
            check(True, "maison isolée")
        else:
            raise AssertionError("Accès réel en essai")
print(n,'contrôles réussis')

