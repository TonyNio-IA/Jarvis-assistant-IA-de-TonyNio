# -*- coding: utf-8 -*-
"""2.23 : installer le bon logiciel, donner des nouvelles, savoir le retirer (n° 70, 71, 72, 80, 94, 371). Faux winget : rien n'est installé."""
import contextlib, io, os, sys, tempfile, threading
sys.stdout.reconfigure(encoding="utf-8")
os.environ["JARVIS_DONNEES_ESSAI"] = tempfile.mkdtemp(prefix="inst_")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as bac
c = bac.c
import jarvis_installation as I, jarvis_enfant, jarvis_extras, jarvis_permissions as Pm
BONS = RATES = 0


def note(ok, quoi, detail=""):
    global BONS, RATES
    BONS, RATES = BONS + bool(ok), RATES + (not ok)
    if not ok:
        print("NON  " + quoi, "|", str(detail)[:260])


def tableau(lignes, lien=False):
    e = "Name                                     Id                                       Version      " + ("Match                  " if lien else "") + "Source"
    return "\n".join(["   - ", e, "-" * len(e)] + [f"{a:<41}{b:<41}{v:<13}" + (f"{l:<23}" if lien else "") + "winget" for a, b, v, l in lignes])


APPELS, INSTALLES, CATALOGUE, ECHEC = [], {}, {}, {"code": 0, "marche": True}


def winget(args, delai=60):
    APPELS.append(args[:1] + [x for x in args[1:] if not x.startswith("--")])
    if args[0] == "search": return 0, tableau(CATALOGUE.get(args[1].lower(), []), True)
    if args[0] == "list":
        if "--id" in args:
            i = args[args.index("--id") + 1]; return (0, tableau([(INSTALLES[i], i, "1.0", "")])) if i in INSTALLES else (1, "No installed package found")
        return 0, tableau([(n, i, "1.0", "") for i, n in INSTALLES.items()])
    i = args[args.index("--id") + 1]
    note(I._du_magasin(i) == ("msstore" in args) if args[0] == "install" else True, "bonne source pour " + i, args)
    if ECHEC["marche"]:
        INSTALLES.update({i: i}) if args[0] == "install" else INSTALLES.pop(i, None)
    return ECHEC["code"], ""


I.winget = winget
import time as _t, types; I.time = types.SimpleNamespace(time=_t.time, sleep=lambda s: None)
Pm.session_historique = lambda: ("essai", "A")
Pm.niveau = lambda x: "confirmer"
DITS = []; c.annonceur = DITS.append
OCC = []; I._occupation = OCC.append


class Fil(threading.Thread):
    def start(self):
        if getattr(self._target, '__module__', '') == 'jarvis_installation': self.run()          # les autres fils (boucles sans fin) ne partent pas


def dire(p):
    del APPELS[:], DITS[:], OCC[:]
    vrai, threading.Thread = threading.Thread, Fil
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return str(c.commande_instantanee([p], annoncer=lambda *a, **k: None))
    finally:
        threading.Thread = vrai


# 1. les logiciels courants : l'identifiant officiel, sans chercher
for p, ident in (("installe WhatsApp", "9NKSQGP7F2NH"), ("installe Notepad++", "Notepad++.Notepad++"), ("installe VLC", "VideoLAN.VLC"), ("télécharge LibreOffice", "TheDocumentFoundation.LibreOffice"), ("installe 7 zip", "7zip.7zip"), ("installe Google Chrome", "Google.Chrome"), ("installe Discord", "Discord.Discord"), ("installe Netflix", "9WZDNCRFJ3TJ")):
    INSTALLES.clear(); r = dire(p); note("Je l'installe" in r and not any(a[0] in ("install", "search") for a in APPELS), p + " : demande d'abord", (r, APPELS))
    r = dire("oui"); note(any(a[0] == "install" and a[1] == ident for a in APPELS) and "préviens" in r, p + " : le bon", (r, APPELS))
    note(len(DITS) == 1 and "est installé" in DITS[0] and OCC[0].startswith("Installe ") and OCC[-1] == "", p + " : annonce et petit texte", (DITS, OCC))
r = dire("installe Discord"); note("déjà installé" in dire("installe Netflix"), "déjà installé : c'est dit", r)

# 2. la règle du catalogue
CATALOGUE.update({"truc": [("Truc AI Pro", "Louche.TrucAIPro", "1.0", ""), ("Truc", "Editeur.Truc", "2.0", "Moniker: truc")], "machin": [("MachinPad", "X.MachinPad", "1.0", ""), ("SkyMachin", "Sky.SkyMachin", "1.0", "")], "bidule": [("Bidule Editor", "Y.BiduleEditor", "3.0", ""), ("Bidule Beta", "Y.Bidule.Beta", "4.0", "")],
                  "logi": [("工具 Logi", "Z.Logi", "1.0", "")]})
r = dire("installe truc"); note("« Truc »" in r, "le vrai Truc, pas Truc AI Pro", r); dire("non")
r = dire("installe machin"); note("sûr" in r or "rien trouvé" in r, "un nom ressemblant n'est jamais proposé comme sûr", r); dire("non")
r = dire("installe zzyzx quux"); note("rien trouvé" in r, "introuvable : c'est tout", r)
note(I.lire_tableau(tableau([("工具 Logi", "Z.Logi", "1.0", "")]))[0][1].endswith("Logi"), "noms chinois lus")

# 3. échecs dits tels quels
INSTALLES.clear(); ECHEC.update(marche=False, code=0x8A150102 - (1 << 32)); dire("installe VLC"); dire("oui")
note("pas pu être installé" in DITS[0] and "autre installation" in DITS[0], "échec avec sa raison", DITS)
ECHEC.update(code=0); dire("installe VLC"); dire("oui"); note("ne me le confirme pas" in DITS[0], "code 0 mais absent : pas « installé »", DITS)
ECHEC.update(marche=True, code=0)

# 4. payants et IA
r = dire("installe Word"); note("payant" in r and "LibreOffice" in r and not APPELS, "Word est payant", r)
r = dire("je l'ai déjà acheté"); note("Microsoft 365" in r and "Je l'installe" in r, "déjà acheté : proposé", r); dire("non")
r = dire("installe Photoshop"); note("payant" in r and "GIMP" in r, "Photoshop est payant", r)
for ia in ("ChatGPT", "Claude", "Copilot"):
    r = dire("installe " + ia); note("ou " in r and "avec moi" in r, "installe " + ia, r)
    r = dire("l'application"); note("Je l'installe" in r, ia + " : l'application", r); dire("non")
dire("installe chatgpt"); r = dire("avec toi"); note("branche ChatGPT" in r, "avec moi", r)

# 5. retirer
INSTALLES.update({"7zip.7zip": "7-Zip 24.09 (x64)", "VideoLAN.VLC": "VLC media player", "Microsoft.Edge": "Microsoft Edge", "Python.Python.3.12": "Python 3.12.4 (64-bit)", "A.Calc": "LibreOffice Calc", "A.Writer": "LibreOffice Writer", "X.Avast": "Avast Free Antivirus"})
r = dire("désinstalle 7-Zip"); note("7-Zip" in r and "désinstalle" in r and "oui" in r and "7zip.7zip" in INSTALLES, "désinstalle 7-Zip : demande", r)
r = dire("oui"); note("7zip.7zip" not in INSTALLES and "est désinstallé" in DITS[0], "7-Zip retiré et vérifié", (r, DITS))
r0 = dire("tu peux désinstaller VLC s'il te plaît"); r = dire("non"); note("VideoLAN.VLC" in INSTALLES and "ne désinstalle rien" in r, "non : rien n'est retiré", (r0, r))
for p in ("désinstalle Microsoft Edge", "désinstalle Python", "désinstalle Avast"):
    r = dire(p); note("ne le retire pas" in r, p + " : refusé", r)
r = dire("désinstalle LibreOffice"); note("plusieurs" in r and "Calc" in r and "Writer" in r, "plusieurs : lesquels", r)
r = dire("désinstalle Fortnite"); note("Je ne trouve pas" in r, "absent : c'est dit", r)
r = dire("désinstalle Jarvis"); note("À propos" in r, "désinstaller Jarvis : comme avant", r)
avant = dict(INSTALLES)
for quoi, module, nom in (("enfant", jarvis_enfant, "actif"), ("invité", jarvis_extras, "invite")):
    vrai = getattr(module, nom); setattr(module, nom, lambda *a, **k: True)
    r = dire("désinstalle VLC"); r2 = dire("oui"); setattr(module, nom, vrai)
    note(INSTALLES == avant, "profil " + quoi + " : jamais", (r, r2))
print(f"TOTAL {BONS} sur {BONS + RATES}")
sys.exit(1 if RATES else 0)
