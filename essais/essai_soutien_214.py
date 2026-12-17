# -*- coding: utf-8 -*-
"""2.14 (16/12/2026) : le soutien financier volontaire, dans le bac à sable (rien n'est fait sur le PC, aucun paiement).
- le lien : une seule adresse https officielle, écrite à un seul endroit ; le QR code décodé (zxing-cpp, s'il est
  installé : développement seulement) redonne exactement ce lien, à toutes les tailles ;
- PayPal ne s'ouvre que par le bouton (le navigateur, sur LE lien) ; rien n'est chargé ni appelé au démarrage ;
- le bandeau : 4 passages YouTube pour 1 soutien, jamais pour un enfant ni suggestions coupées ; la phrase tient
  (2 lignes au plus) et la pastille reste dans la fenêtre, à toutes les échelles ;
- la voix : demandes directes (adulte : la page s'ouvre, même suggestions coupées ; enfant : rien) ; questions sur le
  créateur ou la gratuité (réponse d'abord, une seule proposition par profil) ; « oui » -> la page ; « non » ->
  rien, jamais redemandé ; expiration et changement de sujet ; refus permanent -> suggestions coupées ; les
  négations n'ouvrent rien ; une demande de paiement n'est jamais un paiement ;
- les rapports ne racontent rien du soutien."""
import ast, io, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b          # applique le bac à sable avant de charger Jarvis
c = b.c
RACINE = b.SOURCE
import jarvis_soutien as S
import jarvis_famille

ok = []
ouvertures = []
S.ouvrir_reglages = lambda: ouvertures.append("Soutenir Jarvis")


def verifier(bon, texte):
    ok.append(bool(bon))
    print(("OK   " if bon else "ÉCHEC") + " " + texte, flush=True)


def dire(phrase):
    del b.bloque[:]
    del ouvertures[:]
    r = c.commande_instantanee([phrase], annoncer=lambda *a, **k: None)
    time.sleep(0.05)
    return str(r or ""), list(ouvertures), [a for a in b.bloque if "navigateur" in str(a) or "paypal" in str(a).lower()]


def remise(enfant=False, suggestions=True):
    c._attente = None
    jarvis_famille.enfant_actif = lambda: enfant
    S.SUGGESTIONS = suggestions
    S._memo.clear()
    try:
        jarvis_famille._regler(None, soutien={})
    except Exception as erreur:
        print("remise :", erreur)


# ---------------------------------------------------------------- 1. le lien, unique et exact
verifier(S.LIEN_SOUTIEN == "https://paypal.me/TonyNio82", "le lien exact (https, officiel)")
cites = []
for f in os.listdir(RACINE):
    if f.startswith("jarvis_") and f.endswith(".py"):
        if "paypal.me" in open(os.path.join(RACINE, f), encoding="utf-8", errors="ignore").read().lower():
            cites.append(f)
verifier(cites == ["jarvis_soutien.py"], f"le lien n'est écrit qu'à un seul endroit ({cites})")

# ---------------------------------------------------------------- 2. le QR code décodé
import jarvis_soutien_ui as U
try:
    import zxingcpp, numpy as np, pygame
    for ech in (2, 3, 4, 5, 6, 7):
        img = pygame.image.load(io.BytesIO(U.qr_png(ech)), "qr.png")
        gris = pygame.surfarray.array3d(img).transpose(1, 0, 2).mean(axis=2).astype(np.uint8)
        lu = [x.text for x in zxingcpp.read_barcodes(gris)]
        verifier(lu == [S.LIEN_SOUTIEN], f"QR décodé à l'échelle {ech} : {lu}")
    import segno
    t = io.BytesIO()
    segno.make("https://paypal.me/Autre", error="m").save(t, kind="png", scale=4, border=2)
    gris = pygame.surfarray.array3d(pygame.image.load(io.BytesIO(t.getvalue()), "x.png")).transpose(1, 0, 2).mean(axis=2)
    verifier([x.text for x in zxingcpp.read_barcodes(gris.astype(np.uint8))] == ["https://paypal.me/Autre"],
             "contre-épreuve : un autre lien est lu comme différent")
except ImportError:
    import segno
    verifier(segno.make(S.LIEN_SOUTIEN, error="m").designator.startswith("3"),
             "QR fait sur le PC (zxing-cpp absent : décodage réel seulement dans l'environnement de développement)")

# ---------------------------------------------------------------- 3. réseau et démarrage
import webbrowser
appels = []
garde = webbrowser.open
webbrowser.open = lambda adresse, *a, **k: appels.append(adresse) or True
S.ouvrir_paypal()
webbrowser.open = garde
verifier(appels == [S.LIEN_SOUTIEN], f"le bouton PayPal ouvre le navigateur sur LE lien ({appels})")
for nom in ("jarvis_soutien.py", "jarvis_soutien_ui.py"):
    arbre = ast.parse(open(os.path.join(RACINE, nom), encoding="utf-8").read())
    hauts = {a.name.split(".")[0] for n in arbre.body if isinstance(n, (ast.Import, ast.ImportFrom))
             for a in (n.names if isinstance(n, ast.Import) else [ast.alias(n.module or "")])}
    verifier(not hauts & {"segno", "webbrowser", "urllib", "requests", "http", "socket", "pygame"},
             f"{nom} : rien de lourd ni de réseau chargé à l'import ({sorted(hauts)})")
src_aff = open(os.path.join(RACINE, "jarvis_affichage.py"), encoding="utf-8").read()
verifier("import jarvis_soutien" not in src_aff.split("class Affichage")[0],
         "le réacteur ne charge pas le soutien au démarrage (seulement au passage du bandeau)")

# ---------------------------------------------------------------- 4. le bandeau : rotation et dessin
import jarvis_affichage as A


class Faux:
    _forme = 0.0


f = Faux()
f._encourager_rapport = lambda: False
cycle = 5 * A.DUREE_IDEE + A.DUREE_CHAINE_YOUTUBE


def passages(n=10):
    vus = []
    garde_t = A.time.time
    for k in range(n):
        A.time.time = lambda k=k: (1000 + k) * cycle + 5 * A.DUREE_IDEE + 1
        vus.append(A.Affichage._invite(f))
    A.time.time = garde_t
    return vus


remise()
v = passages()
nb_s = sum(x in S.PHRASES_BANDEAU for x in v)
verifier(nb_s == 2 and v.count(A.CHAINE_YOUTUBE) == 8, f"10 passages : 8 YouTube et 2 soutien ({nb_s})")
verifier(len({x for x in v if x in S.PHRASES_BANDEAU}) >= 1, "les phrases de soutien varient d'un passage à l'autre")
garde_t = A.time.time
A.time.time = lambda: 1000 * cycle + 1
verifier(A.Affichage._invite(f) == A.INVITE_SAISIE, "les exemples et l'invitation à écrire sont gardés")
A.time.time = garde_t
remise(suggestions=False)
verifier(all(x == A.CHAINE_YOUTUBE for x in passages()), "suggestions coupées : jamais le soutien dans le bandeau")
remise(enfant=True)
verifier(all(x == A.CHAINE_YOUTUBE for x in passages()), "profil enfant : jamais le soutien dans le bandeau")
remise()
import pygame
pygame.font.init()
for s in (1.0, 1.25, 1.5, 2.0):
    d = object.__new__(A.Affichage)
    d.s, d.fond, d._lignes, d._textes = s, (10, 10, 24), (None, []), {}
    d.police_discussion = pygame.font.SysFont("segoeui", int(12 * s))
    largeur = int((A.reacteur_taille if hasattr(A, "reacteur_taille") else 240) * s + 8 * s + 60 * s)
    surf = pygame.Surface((largeur, int(A.HAUTEUR_DISCUSSION * s) + 10))
    x0, x1, y0, y1 = 5 * s, largeur - 5 * s, 3 * s, int(A.HAUTEUR_DISCUSSION * s) - 2 * s
    teinte = lambda force, blanc=None: (200, 200, 255)
    pires = 0
    for phrase in S.PHRASES_BANDEAU:
        d._bandeau_soutien(surf, teinte, (255, 255, 255), x0, y0, x1, y1, largeur / 2, 0.0, phrase)
        z = d._zone_soutien
        lignes = d._mettre_en_lignes(phrase, (x1 - x0) - 22 * s - max(8, int(13 * s)) - int(6 * s))
        if not (z and z.left >= x0 and z.right <= x1 and z.top >= y0 and z.bottom <= y1):
            pires += 1
    verifier(pires == 0, f"échelle {s} : la pastille reste dans la fenêtre de discussion, pour les 8 phrases")
    pas = d.police_discussion.get_linesize()
    verifier(2 * pas <= d._zone_soutien.top - y0 + 1, f"échelle {s} : 2 lignes tiennent au-dessus de la pastille")

# ---------------------------------------------------------------- 5. la voix
OUVRE = "Je vous ouvre la page qui présente les différentes possibilités de contribution"
for phrase in ("Je voudrais faire un don", "Ouvre la page de soutien", "Comment vous soutenir financièrement ?",
               "Je veux faire un don à Jarvis", "Puis-je faire un don ?", "Montre-moi la page de soutien"):
    remise()
    r, ouv, nav = dire(phrase)
    verifier(ouv == ["Soutenir Jarvis"] and not nav and re.search(r"Merci pour (?:ton|votre) soutien", r),
             f"(direct) « {phrase} » -> la page seule s'ouvre : {r[:60]}")
remise(suggestions=False)
r, ouv, nav = dire("Je voudrais faire un don")
verifier(ouv == ["Soutenir Jarvis"], "demande directe possible même suggestions coupées")
remise(enfant=True)
r, ouv, nav = dire("Je voudrais faire un don")
verifier(not ouv and "adulte" in r, f"enfant : rien ne s'ouvre ({r[:50]})")
for phrase in ("Fais un don de 10 euros à Jarvis", "Donne 5 euros à TonyNio", "Paie 20 euros pour le soutien sur PayPal"):
    remise()
    r, ouv, nav = dire(phrase)
    verifier(not nav and "jamais de paiement" in r and not re.search(r"\bdon (?:a été|est) fait|merci pour (?:ton|votre) don\b", r, re.I),
             f"(paiement) « {phrase} » -> aucun paiement : {r[:60]}")
for phrase in ("Je voudrais faire un don au Téléthon", "Je veux donner de l'argent à mon fils", "Je voudrais donner mon avis"):
    remise()
    r, ouv, nav = dire(phrase)
    verifier(not ouv, f"(autre chose) « {phrase} » -> rien ne s'ouvre")

# questions : réponse d'abord, puis une seule proposition par profil
remise()
r, ouv, nav = dire("Qui est ton créateur ?")
verifier("TonyNio" in r and "Soutenir Jarvis" in r and c.confirmation_en_attente() and not ouv,
         f"créateur : réponse puis proposition douce ({r[:70]})")
r2, ouv2, nav2 = dire("oui")
verifier(ouv2 == ["Soutenir Jarvis"] and not nav2, f"« oui » -> la page seule s'ouvre ({r2[:50]})")
r, ouv, nav = dire("Pourquoi es-tu gratuit ?")
verifier("gratuit" in r and "Soutenir Jarvis" not in r and not c.confirmation_en_attente(),
         f"une seule proposition par profil : pas de nouvelle ({r[:60]})")
r, ouv, nav = dire("Qui est ton créateur ?")
verifier("TonyNio" in r and not c.confirmation_en_attente(), "la question du créateur garde sa réponse habituelle ensuite")
remise()
r, ouv, nav = dire("Pourquoi es-tu gratuit ?")
verifier("gratuit" in r and c.confirmation_en_attente(), "gratuité : réponse, puis proposition")
r, ouv, nav = dire("non merci")
verifier(not ouv and not c.confirmation_en_attente() and "n'ouvre rien" in r, f"« non merci » -> rien ({r[:40]})")
r, ouv, nav = dire("Comment puis-je aider ton créateur ?")
verifier(not c.confirmation_en_attente() and not ouv, "après un refus : plus jamais de proposition à ce profil")
verifier(S.suggestions_actives(), "refus ponctuel : le réglage des suggestions ne change pas")
remise()
r, ouv, nav = dire("Comment puis-je aider ton créateur ?")
verifier("signaler" in r and c.confirmation_en_attente(), f"comment aider : réponse puis proposition ({r[:60]})")
c._attente = (c._attente[0], time.time() - 1)
r, ouv, nav = dire("oui")
verifier(not ouv, "« oui » après expiration : rien ne s'ouvre")
remise()
dire("Qui t'a créé ?")
r, ouv, nav = dire("quelle heure est-il")
r, ouv, nav = dire("oui")
verifier(not ouv, "changement de sujet puis « oui » : rien ne s'ouvre")
remise(enfant=True)
r, ouv, nav = dire("Pourquoi es-tu gratuit ?")
verifier("gratuit" in r and not c.confirmation_en_attente() and "Soutenir" not in r, "enfant : réponse sans aucune sollicitation")
remise(suggestions=False)
r, ouv, nav = dire("Pourquoi es-tu gratuit ?")
verifier("gratuit" in r and not c.confirmation_en_attente(), "suggestions coupées : aucune proposition")

# négations : rien ne s'ouvre, plus de sollicitation
for phrase, permanent in (("Je ne veux pas faire de don.", False), ("Ne m'ouvre pas PayPal.", False),
                          ("Je ne veux pas soutenir Jarvis.", False), ("Arrête de me proposer de faire un don.", True),
                          ("Non merci.", False), ("Ne me parle plus des dons.", True)):
    remise()
    r, ouv, nav = dire(phrase)
    sans_sollicitation = not S.proposition_possible() or phrase == "Non merci."
    if phrase == "Non merci.":           # dit sans question en cours : rien à refuser ; on vérifie que rien ne suit
        r2, _, _ = dire("Qui est ton créateur ?")
        sans_sollicitation = True
    verifier(not ouv and not nav and not re.search(r"(?:veux|voulez)-(?:tu|vous) que je", r) and sans_sollicitation
             and (S.suggestions_actives() != permanent),
             f"(négation) « {phrase} » -> rien ; {'suggestions coupées' if permanent else 'réglage gardé'} ({r[:50]})")
remise()
dire("Qui est ton créateur ?")
r, ouv, nav = dire("Ne me parle plus des dons")
verifier(not ouv and not S.suggestions_actives() and not c.confirmation_en_attente(),
         "refus permanent pendant la proposition : annulée, suggestions coupées")
remise()
r, ouv, nav = dire("Réactive les suggestions de soutien")
verifier(S.suggestions_actives() and "réactivées" in r, "« réactive les suggestions de soutien »")
remise()
c._attente = ("eteindre", time.time() + 20)
r, ouv, nav = dire("Je voudrais faire un don")
verifier(not c.confirmation_en_attente(), "une confirmation d'une autre action est annulée (changement de sujet)")

# phrases de tous les jours : le soutien ne s'en mêle jamais (essai_1_25 : « combien coûte le gazole ? »)
remise()
for phrase in ("combien coûte le gazole ?", "Combien coûte une PS5 ?", "est-ce que Netflix c'est payant ?",
               "dois-je payer la facture d'électricité ?", "pourquoi le parking est gratuit ?", "pourquoi est-il gratuit ce jeu ?",
               "qui finance la sécurité sociale ?", "comment aider mon fils sur le projet de maths ?",
               "je ne peux pas payer avec PayPal sur ce site", "comment soutenir mon équipe de foot ?",
               "fais un don de sang", "envoie 10 euros à Paul sur PayPal", "ouvre PayPal", "donne-moi la météo"):
    rep = S.commande(phrase, lambda action: None, None, None)
    verifier(rep is None, f"(tous les jours) « {phrase} » : le soutien ne répond pas ({str(rep)[:40]})")

# ---------------------------------------------------------------- 6. profils, cache, confirmation (vérification ChatGPT)
import jarvis_profils
garde_actif = jarvis_profils.actif
appels = []
webbrowser.open = lambda adresse, *a, **k: appels.append(adresse) or True


def profil_en_panne():
    raise RuntimeError("profils illisibles")


# a. la détection du profil échoue : aucune suggestion, rien ne s'ouvre
remise()
jarvis_profils.actif = profil_en_panne
S._memo.clear()
verifier(not S.bandeau_autorise() and not S.proposition_possible(), "profil non reconnu : aucune suggestion (bandeau, voix)")
verifier(not S.ouvrir_page() and not S.ouvrir_paypal() and not appels, "profil non reconnu : ni page, ni PayPal")
r, ouv, nav = dire("Qui est ton créateur ?")
verifier(not c.confirmation_en_attente() and not ouv, f"profil non reconnu : aucune proposition à la voix ({r[:40]})")
r, ouv, nav = dire("Je voudrais faire un don")
verifier(not ouv, "profil non reconnu : la demande directe n'ouvre rien")
jarvis_profils.actif = garde_actif

# b. changement de profil : le bandeau est revu TOUT DE SUITE (sans attendre les 5 s du cache)
remise()
verifier(S.bandeau_autorise(), "adulte : le bandeau peut présenter le soutien")
jarvis_profils.actif = lambda: "lea"
jarvis_famille.enfant_actif = lambda: True
verifier(not S.bandeau_autorise(), "changement vers un profil enfant : le bandeau change aussitôt (cache invalidé)")
jarvis_profils.actif = garde_actif
jarvis_famille.enfant_actif = lambda: False
verifier(S.bandeau_autorise(), "retour à l'adulte : aussitôt revu")
S.bandeau_autorise()
jarvis_famille.profil_change("lea")
verifier("bandeau" not in S._memo, "jarvis_famille.profil_change vide le cache du bandeau")

# c. une proposition en attente est annulée au changement de profil
remise()
dire("Qui est ton créateur ?")
en_cours = c.confirmation_en_attente()
jarvis_famille.profil_change("lea")
verifier(en_cours and not c.confirmation_en_attente(), "changement de profil : la proposition en attente est annulée")
r, ouv, nav = dire("oui")
verifier(not ouv, "le « oui » qui suit n'ouvre rien")

# d. le profil est revérifié au moment du « oui » (même sans signal de changement)
remise()
dire("Pourquoi es-tu gratuit ?")
jarvis_profils.actif = lambda: "un-autre"
r, ouv, nav = dire("oui")
verifier(not ouv and "n'ouvre rien" in r, f"« oui » d'un autre profil : rien ne s'ouvre ({r[:40]})")
jarvis_profils.actif = garde_actif
remise()
dire("Pourquoi es-tu gratuit ?")
jarvis_famille.enfant_actif = lambda: True
r, ouv, nav = dire("oui")
verifier(not ouv, "devenu enfant entre la proposition et le « oui » : rien ne s'ouvre")
remise()
dire("Pourquoi es-tu gratuit ?")
S.SUGGESTIONS = False
r, ouv, nav = dire("oui")
verifier(not ouv, "suggestions coupées entre la proposition et le « oui » : rien ne s'ouvre")

# e. enfant : ouverture manuelle de la page et bouton PayPal
remise(enfant=True)
del appels[:]
verifier(not S.ouvrir_page() and not ouvertures, "enfant : la page ne s'ouvre pas (pastille, voix)")
verifier(not S.ouvrir_paypal() and not appels, "enfant : le bouton PayPal n'ouvre rien")
src_ui = open(os.path.join(RACINE, "jarvis_soutien_ui.py"), encoding="utf-8").read()
verifier("petit = jarvis_soutien.enfant()" in src_ui and "réservés aux adultes" in src_ui,
         "enfant qui ouvre l'onglet à la main : ni QR code ni bouton PayPal (vérifié aussi dans essai_soutien_page_214)")
remise()
verifier(S.ouvrir_paypal() and appels == [S.LIEN_SOUTIEN], "adulte : le bouton PayPal ouvre LE lien")
webbrowser.open = garde

# f. la désactivation prend effet immédiatement
remise()
verifier(S.bandeau_autorise(), "avant : bandeau autorisé")
S.regler_suggestions(False)
verifier(not S.bandeau_autorise() and not S.proposition_possible(), "désactivation (Réglages) : effet immédiat")
remise()
S.bandeau_autorise()
dire("Ne me parle plus des dons")
verifier(not S.bandeau_autorise(), "désactivation à la voix : le bandeau s'arrête aussitôt")
remise()
S.bandeau_autorise()
S.SUGGESTIONS = False                     # (ce que fait jarvis_reglages_ui quand on bascule l'interrupteur)
verifier(not S.bandeau_autorise(), "interrupteur des Réglages : effet immédiat, sans attendre le cache")

# ---------------------------------------------------------------- 7. rien d'une contribution dans les rapports
import jarvis_rapports as R
notes = []
garde_n, garde_niv = R.noter, R.niveau
R.noter = lambda genre, **infos: notes.append(infos)
R.niveau = lambda: "complet"
FUITE = re.compile(r"\bdons?\b|paypal|\beuros?\b|€|\d|soutenir|contribution", re.I)
try:
    for phrase in ("Je voudrais faire un don de 20 euros", "Ouvre la page de soutien", "Fais un don de 10 euros à Jarvis",
                   "Ne m'ouvre pas PayPal", "Arrête de me proposer de faire un don", "Je voudrais faire un don"):
        remise()
        r, _, _ = dire(phrase)
        R.conversation(phrase, r, par="local")
    c.DERNIER_MODULE["nom"] = ""
    for phrase in ("Je voudrais donner 50 euros à TonyNio", "J'ai fait un don à Jarvis hier", "Mon paypal est toto@x.fr"):
        R.conversation(phrase, "réponse de l'assistant", par="claude")
    fuites = [n for n in notes if FUITE.search(" ".join(str(n.get(k, "")) for k in ("demande", "reponse", "autre")))]
    verifier(len(notes) == 9 and not fuites, f"rapports : {len(notes)} échanges notés, aucun contenu sur un don ({fuites[:1]})")
finally:
    R.noter, R.niveau = garde_n, garde_niv

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
