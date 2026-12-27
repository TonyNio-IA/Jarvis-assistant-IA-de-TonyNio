# -*- coding: utf-8 -*-
"""2.24 (lot mobile) : reconnexion de l'application Android et de la page web quand le PC est injoignable.

Essai autonome et déterministe, bibliothèque standard seulement : aucun PC, aucun réseau, aucun navigateur, aucune
compilation. La vraie page (jarvis_tablette_page.PAGE, importée telle quelle) et le vrai MainActivity.java sont lus et
découpés par fonction ; rien n'est réécrit ni simulé. Faute de moteur JavaScript et de compilateur Java dans la
bibliothèque standard, les contrôles portent sur la structure du code : équilibre des blocs, dépendances présentes,
ordre des vérifications, chemins qui ne renvoient jamais une demande, liaison et certificats jamais réécrits.
À ranger dans essais/ avec le correctif (la page et android/ sont cherchés ici ou dans le dossier parent)."""
import importlib.util
import os
import re
import sys

ok = []


def verifier(nom, cond, detail=""):
    ok.append(bool(cond))
    print(("OK    " if cond else "NON   ") + nom + (f"  → {detail}" if detail and not cond else ""))


ICI = os.path.dirname(os.path.abspath(__file__))


def trouver(*morceaux):
    for base in (ICI, os.path.dirname(ICI)):
        chemin = os.path.join(base, *morceaux)
        if os.path.isfile(chemin):
            return chemin
    return None


# ---------- Découpage : chaînes, commentaires et expressions régulières vidés, pour suivre les accolades sans se tromper

def nettoyer(src, js):
    """Même longueur que src ; le contenu des chaînes, commentaires et (en JS) expressions régulières devient des espaces."""
    out, i, n, dernier = list(src), 0, len(src), ""

    def vider(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    def mot_avant(k):
        fin = k
        while k >= 0 and (src[k].isalnum() or src[k] in "_$"):
            k -= 1
        return src[k + 1:fin + 1]

    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j < 0 else j
            vider(i, j); i = j; continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            vider(i, j); i = j; continue
        if c in "\"'" or (js and c == "`"):
            j = i + 1
            while j < n and src[j] != c:
                if src[j] == "\\":
                    j += 1
                elif src[j] == "\n" and c != "`":
                    break
                j += 1
            vider(i + 1, j); i = j + 1; dernier = c; continue
        if js and c == "/":
            k = i - 1
            while k >= 0 and src[k].isspace():
                k -= 1
            avant = src[k] if k >= 0 else ""
            regex = avant == "" or avant in "(,=:[!&|?{};+-*%<>~^" or (avant.isalnum() and mot_avant(k) in ("return", "typeof", "case", "in", "of", "void", "delete"))
            if regex:
                j, classe = i + 1, False
                while j < n:
                    if src[j] == "\\":
                        j += 2; continue
                    if src[j] == "[":
                        classe = True
                    elif src[j] == "]":
                        classe = False
                    elif src[j] == "/" and not classe:
                        break
                    elif src[j] == "\n":
                        break
                    j += 1
                vider(i + 1, j); i = j + 1
                while i < n and src[i].isalpha():
                    i += 1
                dernier = "/"; continue
        if not c.isspace():
            dernier = c
        i += 1
    return "".join(out)


def equilibre(propre):
    paires, pile = {")": "(", "]": "[", "}": "{"}, []
    for k, c in enumerate(propre):
        if c in "([{":
            pile.append((c, k))
        elif c in ")]}":
            if not pile or pile[-1][0] != paires[c]:
                return False, k
            pile.pop()
    return (not pile), (pile[-1][1] if pile else -1)


def bloc(brut, propre, debut):
    """Le texte brut depuis debut jusqu'à l'accolade qui ferme la première accolade ouverte après debut."""
    i = propre.index("{", debut)
    profondeur = 0
    for j in range(i, len(propre)):
        if propre[j] == "{":
            profondeur += 1
        elif propre[j] == "}":
            profondeur -= 1
            if profondeur == 0:
                return brut[debut:j + 1]
    raise ValueError("bloc non fermé")


# ---------- La page web

chemin_page = trouver("jarvis_tablette_page.py")
verifier("la page jarvis_tablette_page.py est trouvée", chemin_page, ICI)
if not chemin_page:
    print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
    sys.exit(1)
spec = importlib.util.spec_from_file_location("jarvis_tablette_page_essai224", chemin_page)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
PAGE = module.PAGE
debut_js, fin_js = PAGE.index("<script>") + len("<script>"), PAGE.index("</script>")
JS = PAGE[debut_js:fin_js]
HTML = PAGE[:debut_js] + PAGE[fin_js:]
JS_PROPRE = nettoyer(JS, True)

bon, ou = equilibre(JS_PROPRE)
verifier("le script de la page a ses parenthèses, crochets et accolades équilibrés", bon, JS[max(0, ou - 80):ou + 40])


def fonction(nom):
    m = re.search(r"\bfunction\s+" + re.escape(nom) + r"\s*\(", JS_PROPRE)
    if not m:
        return ""
    return bloc(JS, JS_PROPRE, m.start())


def apres(motif):
    k = JS.find(motif)
    return bloc(JS, JS_PROPRE, k) if k >= 0 else ""


NOUVELLES = ("lireReponse", "entetesBase", "sonder", "liaisonSure", "arreterGarde", "surveillerLiaison", "coupure", "montrerEntendu",
             "texteDe", "verifierReprise", "revoque", "refuse", "horsLigne", "proposerRelire", "cacherRelire", "repliVoix", "voixTablette")
for nom in NOUVELLES:
    n = len(re.findall(r"\bfunction\s+" + nom + r"\s*\(", JS_PROPRE))
    verifier(f"fonction {nom} définie une seule fois", n == 1, n)
for nom in ("INCIDENT", "SONDE_MS", "GARDE_MS", "DOUTE_MS", "contact", "garde", "demandeVue", "enPanne", "ctrlDemande", "relire",
            "cleRefusee", "REFUS_MICRO", "repriseEnCours"):
    verifier(f"variable {nom} déclarée", re.search(r"\bvar\s+(?:[^;]*?[,\s])?" + nom + r"\s*=", JS_PROPRE), nom)

# les éléments de la page dont dépend le correctif existent bien
for ident in ("relire", "entendu", "bulle", "ouvrir", "propose", "champ", "envoi", "rond", "lecteur", "etat", "hors",
              "p_verifier", "b_verif_encore", "b_verif_fermer"):
    verifier(f"élément #{ident} présent dans la page", re.search(r'\bid="' + ident + r'"', HTML), ident)
verifier("le bouton de relecture est un bouton de la page, caché par défaut (classe pastille)",
         re.search(r'<button id="relire" class="pastille" type="button">', HTML))

# vérification légère : /etat, lecture seule, authentifiée comme le reste, bornée
aff = fonction("liaison")
mise = fonction("ajuster")
verifier("le bandeau est annoncé et réserve une hauteur au lieu de recouvrir les commandes",
         'id="hors" role="status"' in HTML and "var(--bandeau,0px)" in HTML and 'setProperty("--bandeau"' in mise
         and 'H - bandeau' in mise and 'b.style.display = afficher; ajuster()' in aff)
verifier("la page de vérification garde toute la hauteur du téléphone", "height:var(--ecran,100%)" in HTML and 'setProperty("--ecran"' in mise)

s = fonction("sonder")
verifier("sonder interroge /etat", '"/etat"' in s, s[:200])
verifier("sonder est en lecture seule (ni POST ni corps)", "method" not in s and "body" not in s, s)
verifier("sonder est borné par SONDE_MS et s'interrompt (AbortController)", "SONDE_MS" in s and "AbortController" in s and "abort()" in s, s)
verifier("sonder sépare refus (403), incident et injoignable", all(x in s for x in ('status === 403', '"refus"', '"incident"', '"injoignable"', '"ok"')), s)
verifier("sonder s'authentifie avec les en-têtes habituels", "entetesBase()" in s)
e, a = fonction("entetesBase"), fonction("api")
for entete in ("X-Jarvis-Cle", "X-Jarvis-Tablette", "X-Jarvis-Appareil", "X-Jarvis-Profil"):
    verifier(f"en-tête {entete} identique à api()", entete in e and entete in a)
m = re.search(r"var SONDE_MS = (\d+), GARDE_MS = (\d+), DOUTE_MS = (\d+)", JS)
verifier("délais bornés et adaptés (sonde 2-10 s, garde ≥ 10 s, doute ≥ 10 s)",
         m and 2000 <= int(m.group(1)) <= 10000 and int(m.group(2)) >= 10000 and int(m.group(3)) >= 10000, m and m.groups())

# une vraie demande lente n'a pas de limite ; seule une coupure constatée l'interrompt
env = fonction("envoyer")
verifier("envoyer : aucune limite de durée sur /demande", 'fetch("/demande"' in env and "setTimeout" not in env, env)
verifier("envoyer surveille la liaison de CETTE demande", "surveillerLiaison(ceTour" in env)
verifier("envoyer : les mots montrés sont ceux de la demande en cours", "demandeVue = texteDe(corps, type)" in env)
verifier("envoyer : réponse lue par lireReponse (403 vérifié ensuite)", "lireReponse(r)" in env)
verifier("seule la coupure interrompt la demande en cours", JS.count("ctrlDemande.abort()") == 1 and "ctrlDemande.abort()" in fonction("coupure"))
rec = fonction("recevoir")
verifier("recevoir : pas de délai arbitraire sur /resultat", "setTimeout" not in rec and 'api("/resultat"' in rec)
verifier("recevoir : la longue attente est surveillée", "surveillerLiaison(ceTour, GARDE_MS)" in rec)

# pas de voix de patience tant que le PC n'a pas donné signe de vie
p = fonction("suivantePatience")
verifier("patience : liaison vérifiée avant toute phrase et toute voix",
         "liaisonSure()" in p and p.index("liaisonSure()") < p.index("speechSynthesis.speak") and p.index("liaisonSure()") < p.index("phrasePatience()"), p)
verifier("patience : silence/nuit et page cachée respectés", "!silencieux()" in p and "!document.hidden" in p, p)
g = fonction("surveillerLiaison")
verifier("garde : deux silences de suite avant de conclure à la coupure", "echecs >= 2" in g and "coupure()" in g, g)
verifier("garde : un refus de /etat est la vraie révocation", re.search(r'"refus"\)\s*\{\s*return revoque\(\)', g), g)
verifier("garde : ignore les rappels périmés (autre demande, autre état)", 'tour !== g.tour' in g and 'mode !== "reflechit"' in g, g)

# aucune reprise ne renvoie une demande
gestion_encore = apres('$("b_verif_encore").onclick')
for nom, corps in (("coupure", fonction("coupure")), ("verifierReprise", fonction("verifierReprise")), ("refuse", fonction("refuse")),
                   ("horsLigne", fonction("horsLigne")), ("Réessayer de Que vérifier", gestion_encore), ("revoque", fonction("revoque"))):
    verifier(f"{nom} ne renvoie aucune demande", corps and "envoyer(" not in corps and "reprise =" not in corps and '"/demande"' not in corps
             and "dernier" not in corps, corps[:300])
verifier("Réessayer de « Que vérifier » vérifie en lecture seule (/etat), sans note", "sonder(" in gestion_encore and 'api("/note"' not in gestion_encore, gestion_encore)
verifier("coupure : la réponse tardive sera ignorée", "tour++" in fonction("coupure"))
verifier("reprise au retour du réseau et de la page", 'addEventListener("online"' in JS and "verifierReprise" in apres('document.addEventListener("visibilitychange"'))

# refus de fonction, incident, session expirée : pas confondus avec la révocation
r = fonction("refuse")
verifier("refuse vérifie /etat avant de révoquer", "sonder(" in r and r.index("sonder(") < r.index("revoque()") and "bloquer(" not in r, r)
verifier("refuse : PC injoignable → hors ligne, pas révocation", "horsLigne(vu)" in r)
verifier("refuse : session finie → profil rouvert, rien de renvoyé", 'detail.session === "finie"' in r and "choisir(" in r)
verifier("refuse : la clé valide garde la page utilisable (message, pas de blocage)", "La liaison avec Jarvis reste en place" in r)
rv = fonction("revoque")
MESSAGE = "Cette tablette n'est plus reliée à Jarvis. Demande à un adulte de montrer le QR code de la tablette."
verifier("vraie révocation : même message, seulement dans revoque", JS.count(MESSAGE) == 1 and MESSAGE in rv, JS.count(MESSAGE))
verifier("vraie révocation : même blocage et bouton « Relier de nouveau » (appli.oublier)", "bloquer(mots(" in rv and "appli.oublier" in fonction("bloquer"))
appels = [mm.start() for mm in re.finditer(r"revoque\(\)", JS_PROPRE) if not JS_PROPRE[max(0, mm.start() - 9):mm.start()].endswith("function ")]
lignes = [JS[JS.rfind("\n", 0, k) + 1:JS.find("\n", k)] for k in appels]
verifier("revoque n'est appelé qu'après un refus constaté", lignes and all("refus" in l for l in lignes), [l.strip() for l in lignes if "refus" not in l])
verifier("au démarrage, le refus de /etat reste la révocation", "if (d && d.refus) { return revoque(); }" in JS)
statuts = [mm.start() for mm in re.finditer(r"status === 403", JS_PROPRE)]
lr, so = JS.find("function lireReponse"), JS.find("function sonder")
verifier("403 interprété seulement dans lireReponse et sonder",
         len(statuts) == 2 and lr <= statuts[0] <= lr + len(fonction("lireReponse")) and so <= statuts[1] <= so + len(s), statuts)
verifier("plus de 403 transformé directement en révocation", "r.status === 403 ? { refus: true } : r.json()" not in JS)
l = fonction("lireReponse")
verifier("lireReponse : réponse illisible = incident passager, pas hors ligne", "incident" in l and "INCIDENT" in l)
verifier("écoute permanente : réponse lue par lireReponse", "lireReponse(r)" in fonction("phraseEntendue"))

# les mots entendus avec l'erreur, jamais une ancienne demande, lisibles même couché
h = fonction("horsLigne")
verifier("hors ligne : « Que vérifier ? » conservé", "Que vérifier ?" in h and 'ouvrir("p_verifier")' in h, h)
verifier("hors ligne : les mots de la demande en cours sont montrés", "montrerEntendu(vu)" in h)
verifier("erreur reçue : les mots entendus restent affichés", "montrerEntendu(d.entendu || demandeVue)" in rec, rec)
verifier("recevoir : les mots reçus deviennent ceux de la demande en cours", "demandeVue = d.entendu" in rec)
verifier("écoute permanente : aucun mot d'une ancienne demande", 'demandeVue = ""' in fonction("phraseEntendue"))
verifier("jamais les mots d'une ancienne demande recopiés", not re.search(r"demandeVue\s*=\s*(entenduDernier|dernier)", JS))
me = fonction("montrerEntendu")
verifier("montrerEntendu marque les mots (classe vu) ou efface", 'entendu.className = vu ? "vu" : ""' in me and 'entendu.textContent = vu ?' in me, me)
verifier("paysage serré et ateliers : les mots marqués restent visibles",
         re.search(r"body\.mince #entendu\.vu,body\.atelier #entendu\.vu\{display:block", HTML) and "#entendu.vu:empty{display:none}" in HTML)

# le micro seul en panne : la saisie reste utilisable
mr = fonction("microRefuse")
verifier("micro : refus et panne distingués", "REFUS_MICRO[raison]" in mr, mr)
dm = re.search(r"var REFUS_MICRO = \{([^}]*)\}", JS)
verifier("micro : seule une autorisation refusée est un « pas le droit »", dm and "NotAllowedError" in dm.group(1) and "refus" in dm.group(1)
         and "NotFoundError" not in dm.group(1) and "NotReadableError" not in dm.group(1), dm and dm.group(1))
verifier("micro : la saisie reste utilisable", "disabled = false" in mr and "disabled = true" not in mr, mr)
verifier("micro absent du navigateur : message au lieu d'une exception", "try { demandeMicro = navigator.mediaDevices.getUserMedia" in fonction("ecouter"))

# la voix : celle du PC d'abord ; pas de silence muet ; rien ne démarre tout seul ; silence/nuit respectés
pr = fonction("proposerRelire")
verifier("relecture : jamais en silence/nuit, seulement pour la réponse en cours", "silencieux()" in pr and 'mode !== "repond"' in pr and "tour: tour" in pr, pr)
verifier("relecture : rien ne joue tout seul", "play(" not in pr and "speak(" not in pr)
cl = apres('$("relire").onclick')
verifier("relecture sur appui : voix du PC d'abord, demande en cours seulement",
         "r.tour !== tour" in cl and "silencieux()" in cl and "lecteur.play()" in cl and cl.index("lecteur.play()") < cl.rindex("voixTablette(r.texte)"), cl)
rp = fonction("repliVoix")
verifier("lecture refusée (verrouillage) ou page cachée : le bouton, pas une autre voix",
         re.search(r"if \(bloque \|\| document\.hidden\) \{ proposerRelire\(texte, true\); return fin\(\); \}", rp), rp)
vt = fonction("voixTablette")
verifier("synthèse absente, cachée ou muette : indication au lieu du silence",
         "document.hidden" in vt and "onstart" in vt and "4000" in vt and vt.count("proposerRelire(") >= 3, vt)
j = fonction("jouer")
verifier("voix du PC refusée par le navigateur : NotAllowedError reconnu", "NotAllowedError" in j and "repliVoix(" in j and "voixTablette(" not in j, j)
verifier("passage en silence/nuit : le bouton disparaît", "if (silencieux()) { cacherRelire(); }" in fonction("appliquer"))
verifier("nouvelle demande ou interruption : le bouton disparaît", "cacherRelire()" in fonction("seTaire") and "cacherRelire()" in env)
verifier("rien sur l'écran verrouillé (ni mediaSession ni notification)", "mediaSession" not in JS and "new Notification" not in JS)
verifier("voix du PC redemandée une fois sur un raté réseau", "essaisVoix++ < 1" in fonction("dire"))

# ---------- L'application Android

chemin_java = trouver("android", "src", "fr", "tonynio", "jarvis", "MainActivity.java")
verifier("MainActivity.java est trouvé", chemin_java, ICI)
if chemin_java:
    with open(chemin_java, encoding="utf-8") as f:
        JAVA = f.read()
    JAVA_PROPRE = nettoyer(JAVA, False)
    bon, ou = equilibre(JAVA_PROPRE)
    verifier("MainActivity.java a ses blocs équilibrés", bon, JAVA[max(0, ou - 80):ou + 40])

    def methode(nom):
        m = re.search(r"(?:private|public|protected)[^;{}()]*\b" + re.escape(nom) + r"\s*\(", JAVA_PROPRE)
        return bloc(JAVA, JAVA_PROPRE, m.start()) if m else ""

    def executable(nom):
        m = re.search(r"Runnable\s+" + re.escape(nom) + r"\s*=", JAVA_PROPRE)
        return bloc(JAVA, JAVA_PROPRE, m.start()) if m else ""

    verifier("un seul chargement de la page, dans lancer()", JAVA.count("loadUrl(") == 1 and "loadUrl(" in methode("lancer"))
    la = methode("lancer")
    verifier("chaque chargement est numéroté et surveillé", "essai++" in la and "postDelayed(essaiBloque, ESSAI_BLOQUE)" in la, la)
    ac = methode("arreterChargement")
    verifier("un chargement bloqué est arrêté proprement", "stopLoading()" in ac and "removeCallbacks(essaiBloque)" in ac and "arrete = true" in ac, ac)
    fin_page = methode("onPageFinished")
    verifier("fin de page : la page est vérifiée avant d'être montrée",
             "evaluateJavascript(PAGE_PRETE" in fin_page and "numero != essai" in fin_page and "pageChargee()" in fin_page and "View.GONE" not in fin_page, fin_page)
    verifier("fin de page : seulement le PC relié", "hote().equals(Uri.parse(ici).getAuthority())" in fin_page)
    mp = re.search(r'PAGE_PRETE = "([^"]*)"', JAVA)
    verifier("la page de Jarvis a bien les éléments attendus par l'application",
             mp and all(f"getElementById('{i}')" in mp.group(1) and re.search(r'\bid="' + i + '"', HTML) for i in ("rond", "bulle")), mp and mp.group(1))
    pc = methode("pageChargee")
    verifier("l'écran d'explication ne s'efface qu'une fois la page chargée", "View.GONE" in pc and pc.index("surEcranRelier()") < pc.index("View.GONE"), pc)
    verifier("tentative silencieuse : jamais par-dessus un chargement en route", "essaiDepuis == 0" in executable("nouvelEssai"))
    ch = methode("charger")
    verifier("charger : une tentative silencieuse ne relance pas un chargement en route",
             re.search(r"if \(essaiDepuis != 0\) \{[^}]*if \(!annoncer\) \{\s*return;", ch) and "majEtat(EN_COURS)" in ch, ch)
    eh = methode("ecranHorsLigne")
    verifier("explication : boutons « Réessayer » et « Relier de nouveau » conservés", "this::reessayer" in eh and "Relier de nouveau" in eh, eh)
    verifier("explication : état explicite (tentative en cours / je réessaie)", "texteHorsLigne()" in eh and "EN_COURS" in eh and "REESSAIE" in eh, eh)
    re_ = methode("reessayer")
    verifier("Réessayer : l'explication reste affichée pendant la tentative", "majEtat(EN_COURS)" in re_ and "montrer(" not in re_, re_)
    ep = methode("erreurPage")
    verifier("erreur d'un chargement arrêté par l'application : ignorée", "if (arrete)" in ep and ep.index("if (arrete)") < ep.index("ecranHorsLigne()"), ep)
    verifier("l'écran « relier » n'est jamais remplacé par une erreur", "surEcranRelier()" in ep and ep.index("surEcranRelier()") < ep.index("ecranHorsLigne()"))
    verifier("anciennes versions d'Android : ancien rappel d'erreur pris en compte", "Build.VERSION.SDK_INT < 23" in JAVA and "onReceivedError(WebView v, int code" in JAVA)
    verifier("retour dans l'application : nouvelle tentative aussitôt", "planifier(500)" in methode("onResume"))
    verifier("écran « relier » : plus de relance après arrêt", "removeCallbacks(apresArret)" in methode("ecranRelier"))
    cst = re.search(r"ESSAI_TOUTES_LES = (\d+), ATTENTE_MAX = (\d+);", JAVA)
    cst2 = re.search(r"ESSAI_BLOQUE = (\d+), ESSAI_EN_ROUTE = (\d+), REPRISE_APRES_ARRET = (\d+);", JAVA)
    verifier("délais Android bornés et cohérents (chargement bloqué après l'annonce, reprise courte)",
             cst and cst2 and int(cst2.group(1)) > int(cst.group(2)) and 200 <= int(cst2.group(3)) <= 1000 and int(cst.group(1)) >= 5000,
             (cst and cst.groups(), cst2 and cst2.groups()))
    # la liaison et les certificats : jamais réécrits par le correctif
    verifier("liaison : garder() appelé aux trois mêmes endroits", len(re.findall(r"\bgarder\(", JAVA_PROPRE)) == 4, len(re.findall(r"\bgarder\(", JAVA_PROPRE)))
    verifier("liaison : clé et adresse écrites seulement dans garder()",
             JAVA.count('putString("cle"') == 1 and JAVA.count('putString("hote"') == 1 and 'putString("cle"' in methode("garder"))
    verifier("certificat : empreinte écrite aux deux mêmes endroits", JAVA.count('putString("empreinte"') == 2)
    verifier("aucun effacement de la liaison", not re.search(r'\.remove\("(cle|hote|empreinte)"\)|edit\(\)\.clear\(\)', JAVA))
    ssl = methode("onReceivedSslError")
    verifier("certificat : même contrôle d'empreinte, refus sinon", "attendue.equalsIgnoreCase(recue)" in ssl and "suite.cancel()" in ssl and "mauvaisPc = true" in ssl, ssl)
    ou_ = methode("oublier")
    verifier("« Relier de nouveau » de la page n'efface rien", "ecranRelier(" in ou_ and "putString" not in ou_ and "remove" not in ou_, ou_)
    verifier("rien sur l'écran verrouillé", "setShowWhenLocked" not in JAVA and "FLAG_SHOW_WHEN_LOCKED" not in JAVA)

print(f"{sum(ok)} réussis, {len(ok) - sum(ok)} ratés.")
sys.exit(0 if all(ok) else 1)
