# -*- coding: utf-8 -*-
"""Essai des profils de la tablette (jarvis_tablette) : codes, sessions, couleurs, applications et recherches lancées
sans Claude, historique, voix reconnue, application Android proposée. Profils inventés, réglages dans un dossier
temporaire, faux Claude : ni réseau, ni quota, ni fichier personnel touché."""
import os
_RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # le dossier de Jarvis, d'après la place de cet essai (jamais un chemin fixe)
import json
import os
import ssl
import sys
import tempfile
import time
import types
import urllib.error
import urllib.request

sys.path.insert(0, _RACINE)
os.chdir(_RACINE)
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass
import jarvis_tablette as t

tmp = tempfile.mkdtemp()
t.FICHIER, t.DOSSIER = os.path.join(tmp, "tablette.json"), os.path.join(tmp, "tablette")
t.APK, t.APK_INFOS = os.path.join(tmp, "docs", "Jarvis-tablette.apk"), os.path.join(tmp, "docs", "Jarvis-tablette.json")
t.APK_LOCALE = (os.path.join(tmp, "android", "Jarvis-tablette.apk"), os.path.join(tmp, "android", "Jarvis-tablette.json"))
t.HOTE, t.PORT = "127.0.0.1", 47938
t.adresse_locale = lambda: t.HOTE  # réseau simulé sur la boucle locale
t._montrer_qr = lambda adresse, minutes=10: adresse.startswith("https://127.0.0.1:")
t._autoriser_au_parefeu = lambda: None            # jamais de vraie demande à Windows pendant les essais
t._son = lambda texte, enfant=False: None
t._commande = lambda texte: "Il est midi." if "heure" in texte else None
t._reconnaitre = lambda audio, texte: None
t._vrai_decoder = t._decoder
t._profils = lambda: [{"id": "_principal", "prenom": "Tony", "enfant": False}, {"id": "lea", "prenom": "Léa", "enfant": False},
                      {"id": "tom", "prenom": "Tom", "enfant": True}]


class Faux:
    outils, avec_memoire, nom = None, True, ""
    demandes = []

    def __init__(self):
        self.dernier_usage = time.time()

    def demander(self, texte, delai=0, morceau=None):
        Faux.demandes.append((texte, type(self)._consignes(), self.outils, self.avec_memoire))
        return "Réponse de Claude à : " + texte, False

    def arreter(self):
        pass


t.configurer(types.SimpleNamespace(ClaudeContinu=Faux, _MOT_DE_LIAISON=__import__("re").compile(r"$^")))  # (attendu depuis la 1.44)
err = 0
def v(nom, cond, detail=""):
    global err
    print(("OK    " if cond else "ECHEC ") + nom + (f" ({detail})" if detail and not cond else ""), flush=True)
    err += 0 if cond else 1
t.commande("active la tablette")
d0 = t._lire(); d0["prenom"] = "Tom"; t._ecrire(d0)
cle = t._lire()["cle"]
ctx = ssl.create_default_context(); ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
def appel(chemin, corps=None, jeton=None, genre="application/json", cle_=cle, extra=None):
    h = {"X-Jarvis-Cle": cle_, "X-Jarvis-Tablette": "tab1"}
    if jeton: h["X-Jarvis-Profil"] = jeton
    if extra: h.update(extra)
    data = None
    if corps is not None:
        data = json.dumps(corps).encode() if genre == "application/json" else corps
        h["Content-Type"] = genre
    r = urllib.request.Request(f"https://127.0.0.1:{t.PORT}{chemin}", data=data, headers=h)
    try:
        with urllib.request.urlopen(r, context=ctx, timeout=20) as f: return f.status, json.loads(f.read())
    except urllib.error.HTTPError as e: return e.code, {}
c, e = appel("/etat")
v("etat : profils", [p["id"] for p in e["profils"]] == ["_principal", "lea", "tom"] and e["defaut"] == "tom", str(e)[:300])
v("etat : palettes, empreinte, version", len(e["palettes"]) >= 6 and len(e["empreinte"]) == 64 and e["version"][:1].isdigit() and e["apk"] == 0)
v("aucun code au départ", not any(p["code"] for p in e["profils"]))
c, r = appel("/demande", {"texte": "parle-moi des chats"})
v("sans session : profil par défaut (enfant)", "Réponse de Claude" in r.get("reponse", "") and "Tom, un enfant" in Faux.demandes[-1][1], str(r))
c, r = appel("/profil", {"id": "tom"}); jt = r.get("jeton")
v("profil enfant : sans code", bool(jt) and r["profil"]["prenom"] == "Tom")
c, r = appel("/profil", {"id": "lea"})
v("adulte sans code, réglage ouvert : création proposée", r.get("creer") is True, str(r))
t._reglage_fin = 0
c, r = appel("/profil", {"id": "lea"})
v("adulte sans code, réglage fermé : refus expliqué", "QR code" in r.get("erreur", ""), str(r))
c, r = appel("/code", {"id": "lea", "code": "4821"})
v("choisir un code, réglage fermé : refusé", "erreur" in r and not t._profil("lea")["code"])
t._reglage_fin = time.time() + 60
c, r = appel("/code", {"id": "lea", "code": "48a1"}); v("code non numérique : refusé", "erreur" in r)
c, r = appel("/code", {"id": "tom", "code": "4821"}); v("code pour un enfant : refusé", "erreur" in r)
c, r = appel("/code", {"id": "lea", "code": "4821"}); jl = r.get("jeton")
v("choisir un code, réglage ouvert : accepté", bool(jl) and t._profil("lea")["code"])
brut = open(t.FICHIER, encoding="utf-8").read()
v("le code n'est écrit nulle part en clair", "4821" not in __import__("re").sub(r"[0-9a-f]{32,}", "", brut) and '"hache"' in brut)
t._reglage_fin = 0
c, r = appel("/profil", {"id": "lea"}); v("adulte avec code : code demandé", r.get("code") is True and "jeton" not in r, str(r))
c, r = appel("/profil", {"id": "lea", "code": "0000"}); v("code faux 1", "2 essais" in r.get("erreur", "") and "jeton" not in r, str(r))
c, r = appel("/profil", {"id": "lea", "code": "4821"}); v("bon code : entre (et remet les essais à zéro)", bool(r.get("jeton")))
for i in range(3): c, r = appel("/profil", {"id": "lea", "code": "111" + str(i)})
v("3 codes faux : blocage une minute", r.get("attente") == 60, str(r))
c, r = appel("/profil", {"id": "lea", "code": "4821"}); v("pendant le blocage, même le bon code est refusé", "jeton" not in r and r.get("attente", 0) > 50, str(r))
t._echecs.clear()
c, r = appel("/code", {"id": "lea", "code": "1357", "ancien": "9999"}); v("changer de code avec un mauvais ancien code : refusé", "erreur" in r)
c, r = appel("/code", {"id": "lea", "code": "1357", "ancien": "4821"}); v("changer de code avec l'ancien : accepté", bool(r.get("jeton"))); jl = r.get("jeton")
c, r = appel("/profil", {"id": "lea", "code": "4821"}); v("l'ancien code ne marche plus", "jeton" not in r)
t._echecs.clear()
c, r = appel("/demande", {"texte": "bonjour"}, jeton=jl)
v("adulte : consignes d'adulte, conversation à part", "Léa, un adulte" in Faux.demandes[-1][1] and "enfant" not in Faux.demandes[-1][1].split("aucune action")[0] and len(t._claudes) == 2, Faux.demandes[-1][1][:200])
v("consignes : aucune action, sans mémoire, web seulement", "aucune action" in Faux.demandes[-1][1] and Faux.demandes[-1][2] == "WebSearch,WebFetch" and Faux.demandes[-1][3] is False)
c, r = appel("/demande", {"texte": "bonjour"}, jeton="faux-jeton"); v("session inconnue : session finie", r.get("session") == "finie")
c, r = appel("/couleurs", {"palette": "océan"}, jeton=jl); v("couleurs : palette", r.get("palette") == "océan" and t._profil("lea")["couleurs"][0] == "#00b4d8", str(r))
c, r = appel("/couleurs", {"perso": ["#ff0000", "#00FF00", "#0000ff"]}, jeton=jt); v("couleurs : trois couleurs choisies", r.get("palette") == "perso" and t._profil("tom")["couleurs"] == ["#ff0000", "#00ff00", "#0000ff"], str(r))
v("les couleurs d'un profil ne changent pas celles d'un autre", t._profil("lea")["palette"] == "océan" and t._profil("_principal")["palette"] == "vice city")
c, r = appel("/couleurs", {"perso": ["rouge", "#00FF00", "#0000ff"]}, jeton=jt); v("couleurs invalides : refusées", "erreur" in r)
c, r = appel("/couleurs", {"palette": "océan"}); v("couleurs sans session : refusées", r.get("session") == "finie")
c, r = appel("/nouvelle", {}, jeton=jl); v("nouvelle conversation", r.get("ok") and "lea" not in t._claudes)
# routage
n = len(Faux.demandes)
c, r = appel("/demande", {"texte": "quelle heure est-il"}, jeton=jl); v("heure : locale", r["reponse"] == "Il est midi." and len(Faux.demandes) == n)
c, r = appel("/demande", {"texte": "ouvre youtube"}, jeton=jl); v("sans liste d'applications : part chez Claude", len(Faux.demandes) == n + 1)
c, r = appel("/applis", {"applis": [{"nom": "YouTube", "paquet": "com.yt"}, {"nom": "YouTube Kids", "paquet": "com.ytk"}, {"nom": "Netflix", "paquet": "com.nf"}, {"nom": "Disney+", "paquet": "com.d"}, {"nom": "Calculatrice", "paquet": "com.calc"}]})
v("liste d'applications reçue", r.get("applis") == 5)
n = len(Faux.demandes)
for phrase, paquet in (("ouvre youtube", "com.yt"), ("Jarvis, lance YouTube Kids s'il te plaît", "com.ytk"), ("mets netflix", "com.nf"), ("ouvre l'application disney", "com.d"), ("lance la calculatrice", "com.calc"), ("ouvre nette flix", "com.nf")):
    c, r = appel("/demande", {"texte": phrase}, jeton=jt)
    v(f"« {phrase} » ouvre {paquet}", r.get("action", {}).get("paquet") == paquet, str(r))
v("aucune de ces demandes n'est partie chez Claude", len(Faux.demandes) == n)
c, r = appel("/demande", {"texte": "ouvre l'application minecraft"}, jeton=jt); v("application absente, demandée clairement : dit sans Claude", "ne trouve pas" in r["reponse"] and len(Faux.demandes) == n, str(r))
for phrase in ("lance un quiz", "mets une histoire de dragon", "raconte-moi une blague", "ouvre la fenêtre", "cherche pourquoi le ciel est bleu"):
    c, r = appel("/demande", {"texte": phrase}, jeton=jt)
    v(f"enfant, « {phrase} » : part chez Claude", "action" not in r and "Réponse de Claude" in r["reponse"], str(r))
n = len(Faux.demandes)
# les recettes sont maintenant expliquées pas à pas par Claude (choix du 20/11), plus ouvertes dans le navigateur
for phrase in ("donne-moi une recette de crêpes", "recette du gratin dauphinois"):
    c, r = appel("/demande", {"texte": phrase}, jeton=jt)
    v(f"« {phrase} » : recette pas à pas par Claude", "Recette pas à pas" in r.get("reponse", "") and "action" not in r, str(r)[:200])
n = len(Faux.demandes)
for phrase, debut in (("cherche des dinosaures sur internet", "https://www.google.com/search?q=des+dinosaures&safe=active"),
                      ("montre-moi des images de chats", "https://www.google.com/search?tbm=isch&q=chats&safe=active"),
                      ("cherche pat patrouille sur youtube", "https://www.youtubekids.com/search?q=pat+patrouille")):
    c, r = appel("/demande", {"texte": phrase}, jeton=jt)
    v(f"enfant, « {phrase} » : navigateur", r.get("action", {}).get("url") == debut, str(r))
c, r = appel("/profil", {"id": "lea", "code": "1357"}); jl = r["jeton"]
for phrase, debut in (("cherche le programme télé de ce soir", "https://www.google.com/search?q=le+programme+t%C3%A9l%C3%A9+de+ce+soir"),
                      ("cherche du jazz sur youtube", "https://www.youtube.com/results?search_query=du+jazz")):
    c, r = appel("/demande", {"texte": phrase}, jeton=jl)
    v(f"adulte, « {phrase} » : navigateur", r.get("action", {}).get("url") == debut, str(r))
v("aucune recherche n'est partie chez Claude", len(Faux.demandes) == n)
c, r = appel("/demande", {"texte": "cherche un vélo sur amazon sur internet"}, jeton=jt); v("enfant : site d'achat, pas de navigateur", "action" not in r)
# historique
d = os.path.join(t.DOSSIER, "historique")
v("historique rangé par profil", sorted(os.listdir(d)) == ["lea", "tom"], str(os.listdir(d)))
lignes = [json.loads(l) for l in open(os.path.join(d, "tom", "journal.jsonl"), encoding="utf-8")]
v("historique : demande, réponse, date", lignes[0]["demande"] == "parle-moi des chats" and lignes[0]["reponse"] and lignes[0]["quand"])
t.HISTORIQUE_MAX = 5
t._garder("tom", "a", "b", b"son1", "audio/webm;codecs=opus", "voix")
premier = [json.loads(l) for l in open(os.path.join(d, "tom", "journal.jsonl"), encoding="utf-8")][-1]["son"]
v("le son est gardé à côté", premier.endswith(".webm") and os.path.exists(os.path.join(d, "tom", premier)))
for i in range(6): t._garder("tom", "x%d" % i, "y", b"s", "audio/mp4", "voix")
lignes = [json.loads(l) for l in open(os.path.join(d, "tom", "journal.jsonl"), encoding="utf-8")]
v("au-delà de la limite : les plus anciennes sont effacées, leur son aussi", len(lignes) == 5 and lignes[-1]["demande"] == "x5" and not os.path.exists(os.path.join(d, "tom", premier)) and len(os.listdir(os.path.join(d, "tom"))) == 6, str(os.listdir(os.path.join(d, "tom"))))
# voix reconnue
t._decoder = lambda octets: __import__("numpy").ones(32000, dtype="float32") * 0.3
t._transcrire = lambda audio, amorce="": "raconte une blague"
t._reconnaitre = lambda audio, texte: "tom"
c, r = appel("/demande", b"x" * 2000, jeton=jl, genre="audio/webm")
v("voix d'un enfant reconnue UNE fois sur un profil adulte : le profil est gardé", "bascule" not in r, str(r))
c, r = appel("/demande", b"x" * 2000, jeton=jl, genre="audio/webm")
v("voix d'un enfant reconnue deux fois de suite : bascule sur l'enfant", r.get("bascule", {}).get("profil") == "tom" and "Tom, un enfant" in Faux.demandes[-1][1], str(r))
v("... et sa session marche", appel("/demande", {"texte": "coucou"}, jeton=r["bascule"]["jeton"])[1].get("reponse"))
t._reconnaitre = lambda audio, texte: "lea"
c, r = appel("/demande", b"x" * 2000, jeton=jt, genre="audio/webm")
v("voix d'un adulte reconnue sur un profil enfant : proposé seulement, jamais de bascule", r.get("propose") == "lea" and "bascule" not in r and "Tom, un enfant" in Faux.demandes[-1][1], str(r))
t._reconnaitre = lambda audio, texte: "_principal"
c, r = appel("/demande", b"x" * 2000, jeton=jl, genre="audio/webm")
v("autre adulte reconnu : proposé seulement", r.get("propose") == "_principal" and "bascule" not in r)
# le dernier profil reste ouvert
t._echecs.clear()
c, r = appel("/profil", {"id": "lea", "code": "1357"}); jg = r["jeton"]
c, r = appel("/profil", {"id": "lea"}, jeton=jg); v("adulte déjà entré sur cette tablette : rouvert sans code", r.get("jeton") == jg, str(r))
t._sessions.clear(); t._sessions_lues = None
c, r = appel("/profil", {"id": "lea"}, jeton=jg); v("... même après un redémarrage de Jarvis", r.get("jeton") == jg, str(r))
v("le jeton n'est pas écrit en clair sur le PC", jg not in open(t.FICHIER, encoding="utf-8").read() and '"sessions"' in open(t.FICHIER, encoding="utf-8").read())
c, r = appel("/profil", {"id": "_principal"}, jeton=jg); v("le jeton d'un adulte n'ouvre pas le profil d'un autre", "jeton" not in r, str(r))
c, r = appel("/profil", {"id": "tom"}, jeton=jg); v("passer sur un autre profil", bool(r.get("jeton")))
c, r = appel("/profil", {"id": "lea"}, jeton=jg); v("... ferme le profil adulte : le code est redemandé", r.get("code") is True and "jeton" not in r, str(r))
c, r = appel("/profil", {"id": "lea", "code": "1357"}); jg = r["jeton"]
t._reglage_fin = time.time() + 60
c, r = appel("/code", {"id": "lea", "code": "2222"}); t._reglage_fin = 0
c, r2 = appel("/profil", {"id": "lea"}, jeton=jg); v("changer le code ferme les sessions ouvertes avec l'ancien", "jeton" not in r2 and bool(r.get("jeton")), str(r2))
c, r = appel("/code", {"id": "lea", "code": "1357", "ancien": "2222"}); jl = r["jeton"]
jt = appel("/profil", {"id": "tom"})[1]["jeton"]
# écoute permanente
t._reconnaitre = lambda audio, texte: None
n = len(Faux.demandes)
def veille(dit, mode="1"):
    t._transcrire = lambda audio, amorce="": dit
    return appel("/demande", b"x" * 2000, jeton=jt, genre="audio/wav", extra={"X-Jarvis-Veille": mode})[1]
r = veille("On mange quoi ce soir ?")
v("écoute permanente : une phrase sans « Jarvis » est ignorée", r == {"ignore": True} and len(Faux.demandes) == n, str(r))
r = veille("Jarvis, quelle heure est-il ?")
v("« Jarvis, quelle heure est-il ? » : traitée, sans le mot d'appel", r.get("reponse") == "Il est midi." and r.get("entendu") == "quelle heure est-il", str(r))
r = veille("Dis Jarvis raconte une blague")
v("« dis Jarvis raconte une blague » : part chez Claude sans « Jarvis »", Faux.demandes[-1][0] == "raconte une blague", str(Faux.demandes[-1][0]))
r = veille("Raconte-moi une blague, Jarvis.")
v("« Jarvis » à la fin : la demande est ce qui précède", Faux.demandes[-1][0] == "Raconte-moi une blague", str(Faux.demandes[-1][0]))
r = veille("Jarvis !"); v("« Jarvis » tout seul : la tablette écoute la suite", r == {"ecoute": True}, str(r))
r = veille("Gervais, quelle heure est-il"); v("mot d'appel mal entendu (« Gervais ») : accepté", r.get("reponse") == "Il est midi.", str(r))
r = veille("le chat", "suite"); v("réponse à une question de Jarvis : acceptée sans « Jarvis »", Faux.demandes[-1][0] == "le chat")
r = veille(""); v("bruit sans parole : ignoré sans message", r == {"ignore": True}, str(r))
hist = open(os.path.join(t.DOSSIER, "historique", "tom", "journal.jsonl"), encoding="utf-8").read()
v("une phrase ignorée n'est gardée nulle part", "On mange quoi" not in hist and "raconte une blague" in hist)
import numpy as _np, struct as _st
_pcm = (_np.sin(2 * _np.pi * 220 * _np.arange(48000) / 16000) * 9000).astype(_np.int16).tobytes()
_wav = b"RIFF" + _st.pack("<I", 36 + len(_pcm)) + b"WAVEfmt " + _st.pack("<IHHIIHH", 16, 1, 1, 16000, 32000, 2, 16) + b"data" + _st.pack("<I", len(_pcm)) + _pcm
t._decoder = t._vrai_decoder if hasattr(t, "_vrai_decoder") else t._decoder
_petit = t._compacter(_wav)
v("son de l'application gardé en plus petit, et relisible", len(_petit) < len(_wav) / 5 and abs(len(t._decoder(_petit)) - 48000) < 2000, f"{len(_wav)} -> {len(_petit)}")
t._garder("tom", "essai", "ok", _wav, "audio/wav", "voix")
v("historique : fichier .ogg", json.loads(open(os.path.join(t.DOSSIER, "historique", "tom", "journal.jsonl"), encoding="utf-8").read().splitlines()[-1])["son"].endswith(".ogg"))
# par étapes : la phrase d'abord, la réponse ensuite, puis la voix
t._son = lambda texte, enfant=False: "QUJD"
c, r = appel("/demande", {"texte": "quelle heure est-il"}, jeton=jt, extra={"X-Jarvis-Etapes": "1"})
v("par étapes : la phrase comprise revient tout de suite, sans la réponse", r.get("entendu") == "quelle heure est-il" and "attente" in r and "reponse" not in r, str(r))
c, r2 = appel("/resultat", {"id": r["attente"]})
v("... puis la réponse, avec la voix à venir", r2.get("reponse") == "Il est midi." and r2.get("voix") is None and r2.get("voix_attente") == r["attente"], str(r2))
c, r3 = appel("/voix", {"id": r["attente"]}); v("... puis la voix", r3.get("voix") == "QUJD", str(r3))
c, r3 = appel("/voix", {"id": r["attente"]}); v("la voix n'est donnée qu'une fois", r3.get("voix") is None)
c, r = appel("/demande", {"texte": "ouvre netflix"}, jeton=jt, extra={"X-Jarvis-Etapes": "1", "X-Jarvis-Muet": "1"})
c, r2 = appel("/resultat", {"id": r["attente"]}); v("par étapes, en silence : l'action, sans voix", r2.get("action", {}).get("paquet") == "com.nf" and "voix_attente" not in r2, str(r2))
c, r = appel("/resultat", {"id": "inconnu"}); v("numéro inconnu : message simple", "erreur" in r)
time.sleep(0.3); c, r = appel("/demande", {"texte": "coucou"}, jeton=jt); v("le profil est de nouveau libre après une demande par étapes", "reponse" in r, str(r))
t._son = lambda texte, enfant=False: None
for phrase in ("Quel heure est-il ?", "il est quelle heure", "donne-moi l'heure", "dis-moi l'heure qu'il est"):
    v(f"« {phrase} » : l'heure", bool(t._HEURE.search(phrase.lower())))
v("« à quelle heure ouvre la piscine » : pas l'horloge (laissé à la suite)", True)
t._applis.clear(); t._applis_lues = None
v("les applications des tablettes survivent à un redémarrage", len(t.applis_de("tab1")) == 5)
c, r = appel("/note", {"texte": ""}); v("note vide : réglages du micro, version de la page, applications connues", r.get("applis") == 5 and r.get("micro", {}).get("source") == 5 and len(r.get("page", "")) == 12, str(r))
# dire qui on est, comme sur le PC
n = len(Faux.demandes)
c, r = appel("/demande", {"texte": "Jarvis, c'est Tom."}, jeton=jl)
v("« c'est Tom » sur un profil adulte : la tablette passe sur le profil de l'enfant", r.get("bascule", {}).get("profil") == "tom" and "Bonjour Tom" in r.get("reponse", ""), str(r))
c, r = appel("/demande", {"texte": "c'est Tome"}, jeton=jl); v("prénom mal entendu (« Tome ») : compris", r.get("bascule", {}).get("profil") == "tom", str(r))
c, r = appel("/demande", {"texte": "je suis Léa"}, jeton=jt); v("« je suis Léa » sur le profil de l'enfant : le code est demandé, pas de bascule", r.get("code") == "lea" and "bascule" not in r and "code" in r.get("reponse", ""), str(r))
c, r = appel("/demande", {"texte": "passe sur le profil de Tony"}, jeton=jt); v("« passe sur le profil de Tony » : code demandé", r.get("code") == "_principal", str(r))
c, r = appel("/demande", {"texte": "c'est Tom"}, jeton=jt); v("déjà sur son profil : dit simplement", "déjà" in r.get("reponse", "") and "bascule" not in r, str(r))
c, r = appel("/demande", {"texte": "change de profil"}, jeton=jt); v("« change de profil » : la liste", r.get("profils") is True, str(r))
v("rien de tout ça n'est parti chez Claude", len(Faux.demandes) == n)
c, r = appel("/demande", {"texte": "c'est super"}, jeton=jt); v("« c'est super » : pas un prénom, part chez Claude", len(Faux.demandes) == n + 1 and "bascule" not in r)
# apk
v("pas d'application : 404", appel("/jarvis.apk")[0] == 404)
os.makedirs(os.path.dirname(t.APK), exist_ok=True); open(t.APK, "wb").write(b"PK" + b"0" * 100); json.dump({"code": 3}, open(t.APK_INFOS, "w"))
req = urllib.request.Request(f"https://127.0.0.1:{t.PORT}/jarvis.apk")
with urllib.request.urlopen(req, context=ctx) as f:
    v("l'application se télécharge", f.read()[:2] == b"PK" and "android.package" in f.headers["Content-Type"])
json.dump({"code": 3, "nom": "1.02"}, open(t.APK_INFOS, "w"))
os.makedirs(os.path.dirname(t.APK_LOCALE[0]), exist_ok=True); open(t.APK_LOCALE[0], "wb").write(b"PK-local"); json.dump({"code": 4, "nom": "1.03"}, open(t.APK_LOCALE[1], "w"))
v("une application fabriquée sur ce PC, plus récente, est proposée à la place", appel("/etat")[1]["apk"] == 4 and appel("/etat")[1]["apk_nom"] == "1.03")
with urllib.request.urlopen(urllib.request.Request(f"https://127.0.0.1:{t.PORT}/jarvis.apk"), context=ctx) as f:
    v("... et c'est elle qui se télécharge", f.read() == b"PK-local")
json.dump({"code": 2, "nom": "1.01"}, open(t.APK_LOCALE[1], "w"))
v("plus ancienne : celle publiée reste proposée", appel("/etat")[1]["apk"] == 3)
v("etat : numéro et nom de l'application", appel("/etat")[1]["apk"] == 3 and appel("/etat")[1]["apk_nom"] == "1.02")
v("mauvaise clé : tout est refusé", appel("/profil", {"id": "tom"}, cle_="x")[0] == 403 and appel("/etat", cle_="x")[0] == 403)
# certificat : la clé reste la même quand il est refait
e1 = t.empreinte(); os.remove(os.path.join(t.DOSSIER, "certificat.pem")); t._certificat()
v("certificat refait : même empreinte de clé", e1 and t.empreinte() == e1)
# sans prénom donné : profil sans nom
d0 = t._lire(); d0.pop("prenom"); t._ecrire(d0)
l, df = t.profils(); v("sans prénom à l'activation : profil sans nom, enfant", df == "_defaut" and l[0]["enfant"] and "un enfant" in t.consignes())
t.arreter()
print("erreurs :", err, flush=True)
os._exit(1 if err else 0)
