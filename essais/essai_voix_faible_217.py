"""Entrée audio isolée, sans vrai matériel, envoi ni ouverture de fenêtre."""
import os, sys, time
from pathlib import Path
from unittest.mock import patch
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bac_a_sable as b
import jarvis_conversation as j
import jarvis_faits as faits
import jarvis_commandes_base as base
import jarvis_local as local

ok = []
def controle(nom, bon):
    ok.append(bool(bon))
    if not bon:
        print("NON", nom)

rng = np.random.default_rng(217)
fond = rng.normal(0, 0.00006, 16000).astype("f")
a = fond.copy()
a[5120:10240] *= 32
with patch.object(j, "probabilite_voix", return_value=np.ones(31)):
    for p in (0.004, 0.0099, 0.01, 0.0101, 0.02, 0.04):
        x = (a / np.max(abs(a)) * p).astype("f")
        copie = x.copy()
        y, actif = j.parole_faible(x)
        controle(("parole",p), actif and np.max(abs(y)) > p and np.max(abs(y)) <= p*12.01)
        controle("fond intact", np.array_equal(y[:5120],x[:5120]) and np.array_equal(y[10240:],x[10240:]))
        controle("entrée intacte", np.array_equal(x,copie))
        son, detecte = j.parole_faible(x, detection_seule=True)
        controle("pré-écoute sans gain", detecte and son is x)
    for bruit in (fond*20, fond*0, np.zeros(0), np.ones(5120,dtype="f")*.009, a*1000, a[:512], np.eye(1,16000,dtype="f")[0]*.01):
        y, actif = j.parole_faible(bruit)
        controle("bruit ou hors plage", not actif and y is bruit)
with patch.object(j, "probabilite_voix", side_effect=RuntimeError()):
    controle("détecteur absent", j.parole_faible(a)[0] is a)
with patch.object(j, "probabilite_voix", return_value=np.zeros(31)):
    controle("pas de parole", j.parole_faible(a)[0] is a)

for q in ("changer le nom d'une application", "modifier le nom du fichier", "changer le nom de ma box"):
    controle(q, not faits.commande(q))
controle("prénom", "prénom" in faits.commande("comment changer mon prénom"))
# La capture continue pendant que les modules se chargent. Une mesure unique
# prise avant les neuf commandes devenait périmée sur un PC chargé.
class Capture:
    micro_coupe = False
    age = 0.0
    def _nom_micro_utilise(self):
        return "Casque fictif"

    @property
    def _etat_capture(self):
        t = time.monotonic() - self.age
        j.derniere_voix_faible = t
        return t, t, None

hote = Capture()
with patch.dict(sys.modules, {"jarvis_claude":hote}), patch.object(j,"derniere_voix_faible",None):
    hote.age = 3.1
    controle("capture périmée après trois secondes", "pas reçu de bloc audio récent" in local._diagnostic_capture())
    hote.age = 0.0
    controle("faible", "faible" in local._diagnostic_capture())
    for q, attendu in [
        ("mon micro de casque ne semble pas fonctionner","faible"),
        ("aucun micro ne semble fonctionner","faible"),
        ("mon micro ne semble toujours pas fonctionner","faible"),
        ("mon microphone ne capte plus rien","faible"),
        ("le microphone est trop faible","faible"),
        ("WO Mic ne s'affiche pas dans les choix de micros","entrée"),
        ("monte le son du micro au maximum","aucun volume"),
        ("pourrais-tu connecter mon mobile comme micro","téléphone"),
        ("y a-t-il un problème avec mon micro","faible")]:
        _, r, effets = b.essayer(q)
        controle((q,str(r)[:85],str(effets)[:65]), attendu in str(r).casefold() and not effets)
    for q in ("le micro-ondes ne fonctionne pas","monte le son du pc","ouvre chrome"):
        controle(q, not base.commande_choix_micro(q))
    hote.micro_coupe=True
    controle("micro coupé prioritaire", "coupée" in local._diagnostic_capture())
for q, attendu in (("12+7-2+9", "26"), ("calcule 19-4", "15"), ("20 − 3", "17")):
    _, r, effets = b.essayer(q)
    controle((q,r), attendu in str(r) and not effets)
import jarvis_pratique
for q in ("2026-12-20","01-02-03-04-05","ouvre mon fichier 2026-12-20"):
    controle("numéro ou date", jarvis_pratique.commande_calcul(q) is None)
import jarvis_corrections as corr
for phrase in ("ouvre 10 heures", "va sur dix heures", "lance la playlist du soir sur 10 heures"):
    controle(phrase, corr.corriger(phrase).endswith("deezer"))
for phrase in ("réveille-moi à 10 heures", "lance un minuteur de dix heures", "ouvre chrome à 10 heures", "mets de la musique pendant dix heures", "rappelle-moi à dix heures", "10 heures"):
    controle(phrase, corr.corriger(phrase) == phrase)
for service in ("deezer", "spotify"):
    _, r, effets = b.essayer("joue la chanson exemple sur la plateforme de streaming " + service)
    controle((service,r),service in str(r).casefold())
print(sum(ok), "/", len(ok), "contrôles")
sys.exit(0 if all(ok) else 1)
