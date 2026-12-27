# -*- coding: utf-8 -*-
"""2.24 : télés Samsung, LG et autres par Home Assistant. Faux serveur en mémoire : aucun réseau, aucune télé."""
import contextlib, io, json, os, sys, time
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
os.environ["LOCALAPPDATA"] = b.DOSSIER
import jarvis_appletv, jarvis_commandes, jarvis_enfant, jarvis_extras, jarvis_mails, jarvis_rapports, jarvis_tele
import jarvis_maison as h
ok = []


def v(cond, nom, detail=""):
    ok.append(bool(cond)); print("OK    " if cond else "NON   ", nom, "" if cond else f"| {str(detail)[:420]}", flush=True)


SAM, LG, FLOU, SON = "media_player.samsung_qe55", "media_player.lg_webos_tv_oled", "media_player.ecran", "media_player.barre"
TOUT = 1 | 4 | 8 | 16 | 32 | 128 | 256 | 512 | 1024 | 2048 | 16384
CFG, etat, ordres, notes = {"appareils": {}}, {}, [], []
droit, panne = {"enfant": False, "invite": False}, {}


def monde(appareils, **a):
    """Une maison neuve. panne : « muet » (jamais de réponse à l'ordre), « sourd » (réponse, mais rien ne change), « lent » (n lectures avant l'effet)."""
    CFG["appareils"] = dict(appareils); etat.clear(); ordres.clear(); notes.clear(); panne.clear(); droit.update(enfant=False, invite=False)
    for i in appareils.values():
        etat[i] = {"entity_id": i, "state": a.get("state", "on"), "attributes": {"device_class": "speaker" if i == SON else a.get("classe", "tv"), "volume_level": .2, "is_volume_muted": False,
                   "supported_features": a.get("peut", TOUT), "source": "TV", "source_list": a.get("sources", ["TV", "HDMI1", "HDMI 2", "Netflix", "Amazon Prime Video", "YouTube"])}}
        if a.get("peut") is False: del etat[i]["attributes"]["supported_features"]
    h._dernier.update(objet="", piece="", quand=0.0, profil=None)


def effet(e, service, d):
    x = e["attributes"]
    if service == "volume_up": x["volume_level"] = min(1, x["volume_level"] + .01)
    elif service == "volume_down": x["volume_level"] = max(0, x["volume_level"] - .01)
    elif service == "volume_set": x["volume_level"] = d["volume_level"]
    elif service == "volume_mute": x["is_volume_muted"] = d["is_volume_muted"]
    elif service == "select_source": x["source"] = d["source"]
    elif service in ("media_pause", "media_play"): e["state"] = "paused" if service == "media_pause" else "playing"
    elif service in ("turn_on", "turn_off"): e["state"] = "on" if service == "turn_on" else "off"


def appel(cfg, chemin, d=None):
    if d is None:
        if chemin == "states": return json.loads(json.dumps(list(etat.values())))
        if panne.get("lent"):
            panne["lent"] -= 1
            if not panne["lent"]: effet(*panne["attente"])
        return json.loads(json.dumps(etat[chemin.split("/")[-1]]))
    s = chemin.split("/")[-1]; ordres.append((s, d["entity_id"], {k: x for k, x in d.items() if k != "entity_id"}))
    if panne.get("muet"): raise h.SansReponse()
    if panne.get("lent"): panne["attente"] = (etat[d["entity_id"]], s, d)
    elif not panne.get("sourd"): effet(etat[d["entity_id"]], s, d)
    return []


ailleurs = {"android": False, "apple": False}
for p in (patch.object(h, "appel", appel), patch.object(h, "charger", lambda p: CFG), patch.object(jarvis_mails, "profil_actif", lambda: "fictif"), patch.object(time, "sleep", lambda s: None),
          patch.object(jarvis_enfant, "actif", lambda *a: droit["enfant"]), patch.object(jarvis_extras, "invite", lambda *a: droit["invite"]), patch.object(jarvis_rapports, "diagnostic", lambda f, c: notes.append(c)),
          patch.object(jarvis_tele, "associe", lambda: ailleurs["android"]), patch.object(jarvis_appletv, "associe", lambda: ailleurs["apple"])):
    p.start()
f = h.fichier("fictif"); f.parent.mkdir(parents=True, exist_ok=True); f.write_text("fictif")
dire = lambda q: str(h.commande(q))

for q, service, plus, dit in (
        ("monte le son de la télé", "volume_up", {}, "20 à 23"), ("baisse le son de la télé du salon", "volume_down", {}, "20 à 17"), ("baisse un peu la télé", "volume_down", {}, "20 à 18"),
        ("augmente le volume de la télé Samsung", "volume_up", {}, "20 à 23"), ("monte le son de la télé de 5", "volume_up", {}, "20 à 25"), ("monte le son de la télé de 50", "volume_up", {}, "20 à 23"),
        ("mets le son de la télé à 30", "volume_set", {"volume_level": .3}, "30 pour cent"), ("mets le volume de la télé du salon à 30 %", "volume_set", {"volume_level": .3}, "30 pour cent"),
        ("coupe le son de la télé", "volume_mute", {"is_volume_muted": True}, "coupé"), ("mets la télé en sourdine", "volume_mute", {"is_volume_muted": True}, "coupé"),
        ("mets la télé en pause", "media_pause", {}, "en pause"), ("mets la télé sur HDMI 2", "select_source", {"source": "HDMI 2"}, "HDMI 2"), ("passe sur HDMI 1 sur la télé Samsung", "select_source", {"source": "HDMI1"}, "HDMI1"),
        ("lance Netflix sur la télé", "select_source", {"source": "Netflix"}, "Netflix"), ("mets Prime Video sur la télé du salon", "select_source", {"source": "Amazon Prime Video"}, "Amazon Prime Video"),
        ("mets la chaîne 3 sur la télé", "play_media", {"media_content_type": "channel", "media_content_id": "3"}, "ne peux pas le confirmer"), ("mets la 2 sur la télé", "play_media", {"media_content_type": "channel", "media_content_id": "2"}, "Chaîne 2"),
        ("mets M6 sur la télé du salon", "play_media", {"media_content_type": "channel", "media_content_id": "6"}, "Chaîne 6"), ("chaîne suivante sur la télé", "media_next_track", {}, "suivante"),
        ("éteins la télé Samsung", "turn_off", {}, "est éteinte"), ("allume la télé Samsung du salon", "turn_on", {}, "est allumée"), ("éteins la Samsung", "turn_off", {}, "est éteinte"), ("éteins la télé", "turn_off", {}, "est éteinte")):
    monde({"tele salon": SAM}, state="off" if q.startswith("allume") else "on")
    r = dire(q)
    n = 3 if q.endswith("de 50") else None
    v(ordres and {o[0] for o in ordres} == {service} and {o[1] for o in ordres} == {SAM} and ordres[0][2] == plus and (dit in r or n), f"« {q} » : {service}", (r, ordres))
    v(len(ordres) == {"20 à 25": 5, "20 à 18": 2}.get(dit, 3) if service in ("volume_up", "volume_down") and not n else len(ordres) <= 10, "   le bon nombre d'ordres", ordres)
monde({"tele salon": SAM}); etat[SAM]["attributes"]["is_volume_muted"] = True
v("remis" in dire("remets le son de la télé") and ordres[0][2] == {"is_volume_muted": False}, "« remets le son de la télé »", ordres)

# ---- aucun ordre dans le doute
for nom, app, q, attendu, k in (
        ("télé éteinte", {"tele salon": SAM}, "monte le son de la télé", "éteinte", {"state": "off"}), ("capacité non proposée", {"tele salon": SAM}, "mets la télé en pause", "ne propose pas", {"peut": 4 | 128 | 256}),
        ("source inconnue", {"tele salon": SAM}, "mets la télé sur HDMI 4", "Home Assistant propose", {}), ("source ambiguë", {"tele salon": SAM}, "mets la télé sur HDMI 1", "pas une seule source", {"sources": ["HDMI 1", "HDMI1"]}),
        ("aucune liste de sources", {"tele salon": SAM}, "lance Netflix sur la télé", "liste des sources", {"sources": []}), ("volume trop grand", {"tele salon": SAM}, "mets le son de la télé à 130", "0 à 100", {}),
        ("en fait une enceinte", {"tele salon": SON}, "monte le son de la télé du salon", "enceinte", {}), ("deux télés, aucune nommée", {"tele salon": SAM, "tele chambre": LG}, "monte le son de la télé", "Quelle télé", {}),
        ("mauvaise marque pour la pièce", {"tele salon": SAM, "tele chambre": LG}, "éteins la télé LG du salon", "Samsung", {}), ("marque impossible à reconnaître", {"tele salon": FLOU}, "éteins la télé Samsung", "Je ne sais pas quelle télé", {}),
        ("deux Samsung", {"tele salon": SAM, "tele chambre": SAM + "_2"}, "éteins la télé Samsung", "Précise la pièce", {}), ("ne sait pas l'allumer", {"tele salon": SAM}, "allume la télé du salon", "réveil par le réseau", {"state": "off", "peut": 4 | 256})):
    monde(app, **k); r = dire(q)
    v(not ordres and attendu in r, f"{nom}, « {q} » : aucun ordre, et c'est dit", (r, ordres))
for q in ("éteins la télé LG", "baisse le son de la télé LG", "mets la télé LG sur HDMI 2"):
    monde({"tele salon": SAM, "tele chambre": LG}); r = dire(q)
    v(ordres and {o[1] for o in ordres} == {LG}, f"deux marques, « {q} » : la bonne", (r, ordres))
monde({"tele salon": SAM}, peut=False); dire("mets la télé en pause")
v(len(ordres) == 1, "capacités non annoncées : l'ordre part, comme pour les volets", ordres)
# ---- profils
for qui in ("enfant", "invite"):
    for q in ("monte le son de la télé", "éteins la télé Samsung", "mets la télé sur HDMI 2", "mets la chaîne 3 sur la télé"):
        monde({"tele salon": SAM}); droit[qui] = True; r = dire(q)
        v(not ordres and "réservé au profil adulte" in r, f"{qui}, « {q} » : refusé", (r, ordres))
# ---- sort inconnu, télé lente, télé sourde
monde({"tele salon": SAM}); panne["muet"] = True; r = dire("monte le son de la télé")
v(len(ordres) == 1 and "ne recommence pas" in r and "pas confirmé" in r, "aucune réponse : un seul cran, jamais renvoyé, et c'est dit", (r, ordres))
monde({"tele salon": SAM}); panne["sourd"] = True; r = dire("mets la télé sur HDMI 2")
v(len(ordres) == 1 and "pas confirmé" in r, "l'état ne suit pas : non confirmé, un seul ordre", (r, ordres))
for q, dit in (("éteins la télé du salon", "est éteinte"), ("mets la télé sur HDMI 2", "est sur HDMI 2")):
    monde({"tele salon": SAM}); panne["lent"] = 4; r = dire(q)
    v(len(ordres) == 1 and dit in r, f"télé lente, « {q} » : relue, un seul ordre", (r, ordres))
v(all(n in ("confirme", "non_confirme", "erreur") for n in notes), "diagnostics : codes connus seulement", notes)
# ---- les autres télés gardent la priorité, les autres demandes ne sont pas prises
for cle in ailleurs:
    ailleurs[cle] = True
    for q in ("monte le son de la télé", "mets la télé en pause", "mets la chaîne 3"):
        monde({"tele salon": SAM}); r = h.commande(q)
        v(r is None and not ordres, f"télé {cle} déjà associée, « {q} » : laissée à son module", (r, ordres))
    monde({"tele salon": SAM}); dire("monte le son de la télé Samsung"); v(ordres, "   mais « la télé Samsung » va à Home Assistant", ordres)
    ailleurs[cle] = False
for q in ("monte le son", "mets le son à 30", "mets la vidéo en pause", "lance Netflix", "mets un film sur la télé", "mets de la musique sur la télé", "mets la télé en veille", "cherche une télé Samsung sur Amazon",
          "quel est le prix d'une télé LG", "mets la lumière du salon à 30 %", "la télé est trop forte", "ne monte pas le son de la télé", "baisse le chauffage", "remets la télé"):
    monde({"tele salon": SAM}); r = h.commande(q)
    v(not ordres and "télé associée est une" not in str(r), f"« {q} » : aucun ordre à la télé, et la question n'est pas prise", (r, ordres))
monde({"lumiere salon": "light.salon"}); etat["light.salon"] = {"entity_id": "light.salon", "state": "off", "attributes": {}}
v(h.commande("monte le son de la télé") is None and not ordres, "aucune télé dans Home Assistant : rien ne change", ordres)
# ---- la phrase entière, par tout l'aiguillage de Jarvis
def parcours(q):
    with contextlib.redirect_stdout(io.StringIO()): _, r, e = b.essayer(q)
    return str(r), e
for q, service in (("Jarvis, monte le son de la télé Samsung", "volume_up"), ("éteins la télé Samsung", "turn_off"), ("mets la télé Samsung sur HDMI 2", "select_source"), ("lance Netflix sur la télé du salon", "select_source"),
                   ("coupe le son de la télé du salon", "volume_mute"), ("mets la télé du salon en pause", "media_pause")):
    monde({"tele salon": SAM}); r, e = parcours(q)
    v(ordres and ordres[0][0] == service and not e, f"aiguillage, « {q} » : {service}, rien d'autre sur le PC", (r, ordres, e))
monde({}); f.unlink(missing_ok=True)
r, e = parcours("allume la télé Samsung"); v("guide des télés" in r and not ordres, "rien d'associé, « allume la télé Samsung » : dit comment faire", r)
for qui in ("enfant", "invite"):
    droit.update(enfant=False, invite=False); droit[qui] = True; r, e = parcours("allume la télé LG"); v("guide des télés" not in r and not ordres, f"   {qui} : aucune invitation à relier la télé", r)
print(f"\n{sum(ok)} réussis, {len(ok) - sum(ok)} ratés."); sys.stdout.flush(); os._exit(0 if all(ok) else 1)
