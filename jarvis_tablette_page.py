# -*- coding: utf-8 -*-
"""JARVIS 2 - la page web de la tablette (HTML, CSS et JavaScript) et le dessin de son réacteur.

Sortis de jarvis_tablette.py (qui les réimporte) : 1 800 lignes de page n'encombrent plus le serveur.
Ce fichier ne contient que du texte : aucun calcul sauf le dessin du réacteur, fait une fois au chargement."""


def _reacteur_svg():
    """Le réacteur de la tablette, au style de celui du PC : anneau de filaments qui ondulent semé d'étincelles,
    fins filaments au bord et au centre, poussière lumineuse, couronne de graduations.
    Les courbes sont calculées ici une fois pour toutes (toujours les mêmes) ; sur la tablette, chaque calque est
    peint une seule fois puis seulement tourné, et les calques tournent en sens contraires : les filaments se croisent
    sans cesse, comme sur le PC, sans aucun calcul pendant l'animation."""
    import math
    import random
    alea = random.Random(42)

    def courbe(r, amp, ondes, n=144):
        pts = []
        for i in range(n):
            th = 2 * math.pi * i / n
            onde = sum(w * math.sin(k * th + ph) for k, w, ph in ondes)
            rr = r * (1 + amp * onde)
            pts.append("%.1f %.1f" % (100 + rr * math.cos(th), 100 + rr * math.sin(th)))
        return "M" + " L".join(pts) + "Z", pts

    def calque(classe, corps):
        return '<i class="%s"><svg viewBox="0 0 200 200">%s</svg></i>' % (classe, corps)

    def filaments(nombre, r, amp, ks, couleur, epais, halo, ecart=0.04):
        traits, points = "", []
        for f in range(nombre):
            ondes = [(k, w, alea.uniform(0, 6.3)) for k, w in ks]
            d, pts = courbe(r * (1 + alea.uniform(-ecart, ecart)), amp * alea.uniform(0.6, 1.4), ondes)
            traits += ('<path d="%s" fill="none" style="stroke:var(%s)" stroke-width="%s" opacity=".16"/>'
                       '<path d="%s" fill="none" style="stroke:var(%s)" stroke-width="%s" opacity=".8"/>'
                       % (d, couleur, halo, d, couleur, epais))
            points += pts[f % 6::6]
        return traits, points

    def etincelles(points, couleur):
        corps = ""
        for p in alea.sample(points, min(len(points), 22)):
            x, y = p.split()
            t = alea.uniform(0.7, 1.5)
            corps += ('<circle cx="%s" cy="%s" r="%.1f" style="fill:var(%s)" opacity=".35"/>'
                      '<circle cx="%s" cy="%s" r="%.1f" fill="#fff"/>' % (x, y, t * 2.2, couleur, x, y, t))
        return corps

    morceaux = []
    # Couronne de graduations, avec des trouées, et deux arcs lumineux juste à l'intérieur
    tics = ""
    for i in range(0, 360, 3):
        if 100 <= i < 118 or 280 <= i < 292:
            continue
        a = math.radians(i)
        r1 = 86 if i % 15 == 0 else 89
        tics += '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (
            100 + r1 * math.cos(a), 100 + r1 * math.sin(a), 100 + 95 * math.cos(a), 100 + 95 * math.sin(a))
    morceaux.append(calque("a couronne", '<g style="stroke:var(--a)" stroke-width="1" opacity=".55">%s</g>' % tics
                           + '<circle cx="100" cy="100" r="83" fill="none" style="stroke:var(--a)" stroke-width="1.6" '
                             'stroke-dasharray="70 191 50 210.5" opacity=".9"/>'))
    # Disque sombre dont le bord ondule, plus lumineux vers le centre
    d, _ = courbe(79, 0.025, [(4, 0.6, 0.3), (7, 0.4, 2.0)])
    morceaux.append(calque("a fond", '<defs><radialGradient id="rf"><stop offset="0" style="stop-color:var(--a)" stop-opacity=".22"/>'
                                     '<stop offset=".55" style="stop-color:var(--a)" stop-opacity=".07"/>'
                                     '<stop offset="1" style="stop-color:var(--a)" stop-opacity=".02"/></radialGradient></defs>'
                                     '<path d="%s" fill="#08111b"/><path d="%s" fill="url(#rf)" style="stroke:var(--d)" '
                                     'stroke-width=".7" stroke-opacity=".45"/>' % (d, d)))
    # Fins filaments au bord du disque
    bord, _ = filaments(3, 74, 0.02, [(4, 0.6), (7, 0.4)], "--d", 0.6, 2.4, ecart=0.015)
    morceaux.append(calque("a bord", bord))
    # Fins filaments au centre, qui tournent en sens inverse
    dedans, _ = filaments(3, 28, 0.09, [(2, 0.6), (4, 0.4)], "--b", 0.5, 2.0, ecart=0.06)
    morceaux.append(calque("a dedans", dedans))
    # Poussière lumineuse à l'intérieur de l'anneau (deux nuées qui scintillent l'une après l'autre)
    for classe in ("a pous p1", "a pous p2"):
        nuee = ""
        for _ in range(16):
            a, r = alea.uniform(0, 6.3), alea.uniform(12, 36)
            nuee += '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#fff" opacity="%.2f"/>' % (
                100 + r * math.cos(a), 100 + r * math.sin(a), alea.uniform(0.4, 1.0), alea.uniform(0.35, 0.9))
        morceaux.append(calque(classe, nuee))
    # Anneau principal : deux nappes de filaments qui tournent en sens contraires, chacune avec ses étincelles
    for nappe, couleur in (("ga", "--a"), ("gb", "--b")):
        traits, points = filaments(4, 55, 0.11, [(3, 0.55), (5, 0.30), (2, 0.15)], couleur, 0.9, 3.6)
        morceaux.append(calque("a " + nappe, traits))
        morceaux.append(calque("a %s etin e1" % nappe, etincelles(points, couleur)))
        morceaux.append(calque("a %s etin e2" % nappe, etincelles(points, couleur)))
    return "".join(morceaux)


PAGE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Jarvis</title>
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover, interactive-widget=resizes-content">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Jarvis">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#05090e">
<meta name="referrer" content="no-referrer">
<link rel="icon" href="/icone.png">
<link rel="apple-touch-icon" href="/icone.png">
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{height:100%;margin:0}
body{background:#05090e radial-gradient(ellipse 90% 60% at 50% 38%,#0f1d30 0,#08111c 45%,#04070b 100%) fixed;color:#e8f4ff;
 font-family:"Segoe UI",Roboto,Helvetica,Arial,sans-serif;display:flex;flex-direction:column;
 align-items:center;justify-content:space-between;padding:env(safe-area-inset-top) 18px env(safe-area-inset-bottom);
 overflow:hidden;touch-action:manipulation;--p1:#ff2e97;--p2:#ff8c42;--p3:#9d4dff;--c:var(--p1);--a:var(--p1);--b:var(--p2);--d:var(--p3);
 user-select:none;-webkit-user-select:none}
body.ecoute{--c:#4ff2dc;--a:#4ff2dc;--b:#4ff2dc;--d:#4ff2dc} body.reflechit{--c:#ffa53a;--a:#ffa53a;--b:#ffa53a;--d:#ffa53a}
body.repond{--c:#4fb4ff;--a:#4fb4ff;--b:#4fb4ff;--d:#4fb4ff}
/* Mode nuit : un voile sombre posé par-dessus (un filtre sur toute la page était recalculé à chaque image) */
body.nuit{background:#000} body.nuit:after{content:"";position:fixed;left:0;top:0;right:0;bottom:0;background:rgba(0,0,0,.55);
 pointer-events:none;z-index:4}
button{font-family:inherit;color:inherit;transition:transform .12s,background-color .2s,border-color .2s}
button:active:not(:disabled){transform:scale(.96)}
#haut{width:100%;max-width:680px;display:flex;align-items:center;justify-content:space-between;margin-top:12px;min-height:46px}
#qui{font-size:17px;font-weight:700;padding:10px 20px 10px 16px;border-radius:24px;border:1px solid rgba(255,255,255,.08);
 background:linear-gradient(180deg,rgba(22,36,54,.9),rgba(11,19,29,.9));color:#e8f4ff;max-width:60%;white-space:nowrap;overflow:hidden;
 text-overflow:ellipsis;visibility:hidden;box-shadow:0 4px 14px rgba(0,0,0,.35)}
#qui:before{content:"";display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--p1);margin-right:10px;
 box-shadow:0 0 8px var(--p1);vertical-align:1px}
#roue{width:46px;height:46px;border-radius:50%;border:1px solid rgba(255,255,255,.08);background:linear-gradient(180deg,#16243a,#0b131d);
 padding:10px;visibility:hidden;position:relative;box-shadow:0 4px 14px rgba(0,0,0,.35)}
#roue svg{width:100%;height:100%;display:block;fill:#c9d8e6}
#haut{position:relative}
#micro{position:absolute;right:0;top:56px;width:40px;height:40px;border-radius:50%;border:1px solid rgba(255,255,255,.08);background:linear-gradient(180deg,#16243a,#0b131d);padding:9px;visibility:hidden;box-shadow:0 4px 14px rgba(0,0,0,.35);z-index:3}
#micro svg{width:100%;height:100%;display:block;fill:#c9d8e6}
#micro .barre{display:none}
body.microcoupe #micro{border-color:#ff5a4f;background:linear-gradient(180deg,#4a1a1a,#2a0e0e)}
body.microcoupe #micro svg{fill:#ff8c82}
body.microcoupe #micro .barre{display:block}
#roue.neuf:after{content:"";position:absolute;top:2px;right:2px;width:11px;height:11px;border-radius:50%;background:#ffa53a;box-shadow:0 0 6px #ffa53a}
#etat{margin-top:8px;font-size:13px;font-weight:800;letter-spacing:4px;text-transform:uppercase;color:var(--c);transition:color .3s;
 padding:5px 14px;border-radius:14px;background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.06)}
#scene{position:relative;flex:none}
#rond{position:relative;display:block;width:54vmin;height:54vmin;max-width:330px;max-height:330px;min-width:170px;min-height:170px;border:0;
 border-radius:50%;background:none;padding:0;cursor:pointer;--n:0;transform:scale(calc(1 + var(--n) * .08));
 transition:transform .08s,opacity .4s,box-shadow .4s;box-shadow:0 0 70px -14px var(--c),0 0 26px -8px var(--c)}
#rond:active{transform:scale(.97)}
body.veille #rond{opacity:.5;box-shadow:0 0 50px -18px var(--c)} body.veille #rond:before{animation-duration:20s}
body.ecoute #scene:before{content:"";position:absolute;left:0;top:0;right:0;bottom:0;border-radius:50%;pointer-events:none;
 animation:onde 1.3s ease-out infinite}
@keyframes onde{from{box-shadow:0 0 0 0 rgba(79,242,220,.65)}to{box-shadow:0 0 0 40px rgba(79,242,220,0)}}
/* (le disque, ses filaments et sa couronne sont dessinés dans les calques du réacteur, voir _reacteur_svg) */
/* Le réacteur, comme sur le PC : graduations, anneaux qui tournent en sens contraires, reflet de lumière qui fait le tour,
   cœur qui bat, anneau qui suit la voix. Seules des rotations et des agrandissements : la tablette reste fluide. */
#rond i{position:absolute;border-radius:50%;pointer-events:none;z-index:1}
#rond .a{animation:tour 30s linear infinite;will-change:transform}
/* Chaque anneau est un dessin vectoriel peint une seule fois : la tablette ne fait ensuite que le tourner */
#rond .a:not(.reflet){left:0;top:0;right:0;bottom:0}
#rond i svg{display:block;width:100%;height:100%;overflow:visible}
#rond .couronne{animation-duration:90s;animation-direction:reverse}
#rond .fond{animation-duration:120s}
#rond .bord{animation-duration:46s}
#rond .dedans{animation-duration:16s;animation-direction:reverse}
#rond .pous{animation-duration:40s} #rond .p2{animation-direction:reverse;animation-duration:55s}
#rond .ga{animation-duration:22s} #rond .gb{animation-duration:29s;animation-direction:reverse}
/* étincelles : deux semis sur chaque nappe, allumés l'un après l'autre (seule l'opacité du calque change) */
#rond .etin{animation-name:tour,scint;animation-timing-function:linear,ease-in-out;animation-iteration-count:infinite}
#rond .ga.etin{animation-duration:22s,2.2s} #rond .gb.etin{animation-duration:29s,2.2s;animation-direction:reverse,normal}
#rond .e2{animation-delay:0s,-1.1s} #rond .p2{animation-name:tour,scint;animation-timing-function:linear,ease-in-out;
 animation-iteration-count:infinite;animation-duration:55s,3.2s;animation-direction:reverse,normal}
@keyframes scint{0%,100%{opacity:1}50%{opacity:.12}}
/* Les filaments suivent la voix de Jarvis et le micro (--n, de 0 à 1) : l'anneau s'élargit, le centre se resserre */
#rond .ga,#rond .gb{scale:calc(1 + var(--n) * .13);transition:scale .09s linear}
#rond .dedans{scale:calc(1 + var(--n) * .35);transition:scale .09s linear}
#rond .bord{scale:calc(1 - var(--n) * .03);transition:scale .09s linear}
/* Onde de réveil : un cercle part du cœur et s'efface en atteignant le bord */
#onde_reveil{left:40%;top:40%;right:40%;bottom:40%;border:3px solid var(--c);opacity:0;z-index:2}
#onde_reveil.va{animation:reveil .9s cubic-bezier(.2,.7,.3,1)}
@keyframes reveil{from{transform:scale(.4);opacity:1}to{transform:scale(4.6);opacity:0}}
/* Tablette qui peine : on retire les calques les moins visibles (décidé par la mesure des images par seconde) */
body.leger #rond .e2,body.leger #rond .p2,body.leger #rond .bord,body.leger #rond .reflet{display:none}
body.leger #rond .etin{animation-name:tour}
#rond .noyau{left:43%;top:43%;right:43%;bottom:43%;border:1.5px solid var(--a);
 background:radial-gradient(circle,#fff 0,#fff 18%,var(--a) 34%,rgba(0,0,0,0) 72%);box-shadow:0 0 16px 2px var(--c)}
#rond .reflet{left:10.5%;top:10.5%;right:10.5%;bottom:10.5%;animation-duration:7s;
 background:conic-gradient(transparent 0,transparent 36%,rgba(255,255,255,.9) 46%,transparent 50%,transparent 86%,rgba(255,255,255,.9) 96%,transparent 100%);
 -webkit-mask-image:radial-gradient(closest-side,transparent 93%,#000 94%,#000 99%,transparent 100%);
 mask-image:radial-gradient(closest-side,transparent 93%,#000 94%,#000 99%,transparent 100%)}
#rond .niveau{left:32%;top:32%;right:32%;bottom:32%;border:2px solid var(--c);opacity:0;transform:scale(calc(1 + var(--n) * .55));
 transition:transform .08s,opacity .3s}
body.ecoute #rond .niveau{opacity:.85}
#rond .coeur{left:38%;top:38%;right:38%;bottom:38%;background:radial-gradient(circle,rgba(255,255,255,.55) 0,var(--a) 22%,transparent 68%);opacity:.6;
 animation:coeur 2.6s ease-in-out infinite;will-change:transform}
@keyframes coeur{50%{transform:scale(1.22);opacity:.75}}
#rond .temps{left:-5%;top:-5%;right:-5%;bottom:-5%;display:none;transform:rotate(0deg);
 background:conic-gradient(#fff 0,#fff calc(var(--t,0) * 1%),rgba(255,255,255,.14) calc(var(--t,0) * 1%),rgba(255,255,255,.14) 100%);
 -webkit-mask-image:radial-gradient(closest-side,transparent 95%,#000 96%,#000 99%,transparent 100%);
 mask-image:radial-gradient(closest-side,transparent 95%,#000 96%,#000 99%,transparent 100%)}
body.minute #rond .temps{display:block}
body.veille #rond .reflet{animation-duration:14s}
body.veille #rond .ga{animation-duration:48s} body.veille #rond .gb{animation-duration:62s}
body.veille #rond .ga.etin{animation-duration:48s,3.4s} body.veille #rond .gb.etin{animation-duration:62s,3.4s}
body.ecoute #rond .ga{animation-duration:9s} body.ecoute #rond .gb{animation-duration:12s}
body.ecoute #rond .ga.etin{animation-duration:9s,1.4s} body.ecoute #rond .gb.etin{animation-duration:12s,1.4s}
body.reflechit #rond .ga{animation-duration:3.2s} body.reflechit #rond .gb{animation-duration:4.4s} body.reflechit #rond .dedans{animation-duration:2.4s}
body.reflechit #rond .ga.etin{animation-duration:3.2s,.8s} body.reflechit #rond .gb.etin{animation-duration:4.4s,.8s}
body.reflechit #rond .reflet{animation-duration:1.6s}
body.repond #rond .ga{animation-duration:12s} body.repond #rond .gb{animation-duration:15s}
body.repond #rond .ga.etin{animation-duration:12s,1s} body.repond #rond .gb.etin{animation-duration:15s,1s}
body.repond #rond .coeur{animation-duration:.9s}
#pile{font-size:14px;color:#9fb4c8;margin:0 10px 0 auto;white-space:nowrap} #pile.bas{color:#ff8c42;font-weight:700}
#minuteurs{display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin-top:6px;max-width:640px}
.mn{font-size:17px;font-weight:600;padding:5px 13px;border-radius:15px;border:1px solid #233447;background:#0b131d;color:#e8f4ff;
 font-variant-numeric:tabular-nums}
.mn.rappel{color:#9fb4c8;font-weight:400;font-size:15px} .mn.fini{border-color:#ffa53a;color:#ffa53a}
.mn.rappel:before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--p2);margin-right:7px;vertical-align:1px}
.mn.agenda:before{background:var(--p3);border-radius:2px}
/* Les ateliers du profil enfant : le réacteur remonte, une grande fenêtre s'ouvre en dessous */
#atelier{display:none;position:relative;width:100%;max-width:680px;flex:0 1 auto;max-height:64vh;min-height:0;margin:auto 0;padding:58px 14px 22px;
 border:1px solid #233447;border-radius:22px;background:#0b131d;flex-direction:column;align-items:center;justify-content:center;gap:14px;
 overflow:hidden}
body.atelier #atelier{display:flex}
body.atelier #rond{width:20vmin;height:20vmin;min-width:84px;min-height:84px}
body.atelier #atelier{margin:16px 0 8px} body.atelier #textes{min-height:0;margin-bottom:auto} body.atelier #bulle{font-size:17px;max-height:11vh} body.atelier #entendu{display:none}
body.atelier #minuteurs,body.atelier #forme,body.atelier #etat{display:none}
#at_fermer{position:absolute;top:10px;right:12px;width:42px;height:42px;border-radius:50%;border:1px solid #233447;background:#0e1825;font-size:18px}
#at_etoiles{position:absolute;top:14px;left:18px;font-size:24px;color:#ffd23f;font-weight:800}
#at_etoiles.pop{animation:pop 1s ease-out}
/* Vers la prochaine récompense : dix points, un par étoile de la dizaine en cours */
#at_progres{position:absolute;top:19px;left:50%;transform:translateX(-50%);display:flex;align-items:center;gap:5px;white-space:nowrap}
#at_progres i{width:13px;height:13px;border-radius:50%;border:2px solid rgba(255,210,63,.45)}
#at_progres i.plein{background:#ffd23f;border-color:#ffd23f;box-shadow:0 0 6px #ffd23f}
#at_progres span{margin-left:8px;font-size:14px;color:#c9b56a}
.at_tableau{display:flex;flex-direction:column;align-items:center;gap:14px;text-align:center}
.at_tableau .gros{font-size:min(16vmin,96px);font-weight:800;color:#ffd23f;text-shadow:0 0 24px rgba(255,210,63,.45)}
.at_tableau .ligne_points{display:flex;gap:8px} .at_tableau .ligne_points i{width:26px;height:26px;border-radius:50%;border:3px solid rgba(255,210,63,.4)}
.at_tableau .ligne_points i.plein{background:#ffd23f;border-color:#ffd23f;box-shadow:0 0 10px #ffd23f}
.at_tableau p{margin:0;font-size:20px;color:#e8f4ff} .at_tableau p.doux{font-size:16px;color:#9fb4c8}
@keyframes pop{25%{transform:scale(1.9) rotate(-8deg)}60%{transform:scale(1.2)}}
.at_grand{font-size:min(15vmin,100px);font-weight:800;color:#fff;text-align:center;font-variant-numeric:tabular-nums;white-space:nowrap}
.at_lettres{display:flex;flex-wrap:wrap;gap:8px;justify-content:center}
.at_lettres span{font-size:min(13vmin,84px);font-weight:800;min-width:.62em;text-align:center;color:#e8f4ff;border-bottom:4px solid #233447;
 padding:0 3px;transition:color .15s,transform .15s,border-color .15s}
.at_lettres span.lu{color:var(--p1);transform:scale(1.25);border-color:var(--p1)}
.at_lettres span.blanc{border:0;min-width:.4em}
.at_animal{font-size:min(32vmin,200px);line-height:1.1;filter:blur(26px);transition:filter 10s linear}
.at_animal.net{filter:blur(0)} .at_animal.aide{filter:blur(5px);transition:filter 1s}
#at_choix{display:flex;gap:12px;flex-wrap:wrap;justify-content:center}
#at_choix button{min-width:120px;min-height:74px;font-size:30px;font-weight:800;border-radius:18px;border:2px solid var(--p1);
 background:#0e1825;color:#fff;padding:6px 18px}
#at_corps{display:flex;flex-direction:column;align-items:center;gap:16px;width:100%}
.at_clavier{display:flex;flex-direction:column;gap:6px;align-items:center;width:100%}
.at_rang{display:flex;gap:5px;justify-content:center}
.at_clavier button{width:46px;height:52px;font-size:24px;border-radius:10px;border:1px solid #233447;background:#0e1825;color:#fff;padding:0}
.at_clavier button.large{width:auto;padding:0 16px;font-size:18px} .at_clavier button.espace{min-width:200px} .at_clavier button.ok{background:var(--p1);color:#05090e;border-color:var(--p1);font-weight:800}
.at_tape{font-size:min(11vmin,66px);font-weight:800;min-height:1.25em;min-width:4em;text-align:center;letter-spacing:5px;color:#fff;
 border-bottom:3px solid var(--p1);padding:0 12px}
.at_indice{font-size:30px;color:#ffa53a;letter-spacing:8px;font-weight:700}
svg.at_horloge{width:min(48vmin,300px);height:min(48vmin,300px)}
body.ecoute #rond:before{animation-duration:3s} body.reflechit #rond:before{animation-duration:1s} body.repond #rond:before{animation-duration:4s}
body.repond #rond{animation:voix 1.1s ease-in-out infinite}
@keyframes tour{to{transform:rotate(360deg)}}
@keyframes voix{50%{transform:scale(1.05)}}
.et{position:absolute;width:10px;height:10px;background:#fff;border-radius:50%;opacity:0;pointer-events:none;display:none;
 box-shadow:0 0 8px 2px var(--p3),0 0 16px 4px var(--p1);animation:brille 2.4s ease-in-out infinite}
body.paillettes .et{display:block}
.et:nth-child(2){top:2%;left:16%;animation-delay:0s} .et:nth-child(3){top:12%;right:4%;animation-delay:.5s;width:7px;height:7px}
.et:nth-child(4){bottom:8%;left:2%;animation-delay:1s;width:7px;height:7px} .et:nth-child(5){bottom:0;right:14%;animation-delay:1.5s}
.et:nth-child(6){top:46%;left:-5%;animation-delay:.8s;width:6px;height:6px} .et:nth-child(7){top:40%;right:-5%;animation-delay:1.9s;width:6px;height:6px}
@keyframes brille{0%,100%{opacity:0;transform:scale(.3)}50%{opacity:1;transform:scale(1)}}
#textes{width:100%;max-width:680px;min-height:22vh;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center}
#entendu{font-size:15px;color:#7d93a8;min-height:20px;margin-bottom:8px;font-style:italic}
#bulle{font-size:21px;line-height:1.45;max-height:26vh;overflow-y:auto;-webkit-overflow-scrolling:touch;padding:0 6px;color:#eef6ff;
 font-weight:500;letter-spacing:.1px}
/* La discussion dans un cadre à pans coupés, avec deux équerres lumineuses, comme la fenêtre du PC
   (tout est dessiné en fond : rien ne bouge quand le texte défile) */
#bulle:not(:empty):not(.calme){max-width:640px;margin:0 auto;padding:14px 22px;border:1px solid rgba(140,180,225,.16);
 clip-path:polygon(15px 0,100% 0,100% calc(100% - 15px),calc(100% - 15px) 100%,0 100%,0 15px);
 background:linear-gradient(var(--c),var(--c)) right top/18px 2px no-repeat,linear-gradient(var(--c),var(--c)) right top/2px 18px no-repeat,
  linear-gradient(var(--c),var(--c)) left bottom/18px 2px no-repeat,linear-gradient(var(--c),var(--c)) left bottom/2px 18px no-repeat,
  linear-gradient(to bottom right,transparent calc(50% - 1px),rgba(140,180,225,.35) 50%,transparent calc(50% + 1px)) left top/14px 14px no-repeat,
  linear-gradient(to bottom right,transparent calc(50% - 1px),rgba(140,180,225,.35) 50%,transparent calc(50% + 1px)) right bottom/14px 14px no-repeat,
  linear-gradient(180deg,rgba(15,26,40,.82),rgba(8,14,22,.82))}
#bulle.demande{color:#9fb4c8;font-style:italic} #bulle.erreur{color:#ffb38a} #bulle.calme{color:#8ea3b8;font-size:17px;font-weight:400}
.pastille{display:none;margin-top:12px;font-size:16px;font-weight:600;padding:10px 20px;border-radius:22px;border:1px solid var(--p1);
 background:rgba(11,19,29,.9);color:var(--p1)}
#forme{width:100%;max-width:680px;display:flex;align-items:center;gap:8px;margin:10px 0 18px;padding:6px 6px 6px 8px;border-radius:30px;
 border:1px solid rgba(255,255,255,.08);background:linear-gradient(180deg,rgba(18,30,46,.85),rgba(9,15,23,.85));box-shadow:0 6px 20px rgba(0,0,0,.35)}
#forme:focus-within{border-color:var(--c)}
#champ{flex:1;min-width:0;font-size:17px;padding:10px 10px;border:0;background:transparent;color:#e8f4ff;outline:none;
 user-select:text;-webkit-user-select:text}
#champ::placeholder{color:#6d8296}
#envoi{width:46px;height:46px;flex:none;border-radius:50%;border:0;background:var(--c);color:#05090e;padding:11px;transition:background .3s}
#envoi svg{width:100%;height:100%;display:block;fill:#05090e}
button:disabled,input:disabled{opacity:.4}
#voile{position:fixed;left:0;top:0;right:0;bottom:0;background:rgba(3,6,10,.92);display:none;align-items:center;justify-content:center;
 padding:calc(env(safe-area-inset-top) + 14px) 14px calc(env(safe-area-inset-bottom) + 14px);z-index:5}
#voile.ouvert{display:flex}
.panneau{display:none;position:relative;width:100%;max-width:460px;max-height:100%;overflow-y:auto;-webkit-overflow-scrolling:touch;
 background:linear-gradient(180deg,#101b29,#0a121b);border:1px solid rgba(255,255,255,.07);border-radius:24px;padding:22px 18px 18px;
 box-shadow:0 20px 50px rgba(0,0,0,.55),inset 0 2px 0 -1px var(--p1)}
.panneau.ouvert{display:block;animation:apparait .18s ease-out}
@keyframes apparait{from{opacity:0;transform:translateY(10px)}}
.panneau h2{margin:0 0 8px;font-size:21px;color:var(--p1);text-align:center;letter-spacing:.3px}
.panneau p{margin:8px 0;font-size:16px;line-height:1.45;color:#b9c9d8;text-align:center}
.panneau p.petit{font-size:13.5px;color:#7d93a8}
.ligne{display:flex;align-items:center;width:100%;min-height:54px;margin-top:10px;padding:10px 16px;border-radius:16px;
 border:1px solid rgba(255,255,255,.07);background:linear-gradient(180deg,#132133,#0e1825);font-size:17px;text-align:left;gap:12px}
.ligne.choisi{border-color:var(--p1)}
.ligne .droite{margin-left:auto;color:#7d93a8;font-size:14px;white-space:nowrap}
.ligne.plein{justify-content:center;background:var(--p1);border-color:var(--p1);color:#05090e;font-weight:700}
.ligne.sobre{justify-content:center;color:#9fb4c8}
.ligne small{font-size:13px;color:#7d93a8}
.ligne>.pastilles:last-child{margin-left:auto}
.ligne input[type=range]{flex:1;min-width:0;accent-color:var(--p1)}
.bascule{margin-left:auto;width:50px;height:28px;border-radius:14px;background:#233447;position:relative;flex:none;transition:background .2s}
.bascule:after{content:"";position:absolute;top:3px;left:3px;width:22px;height:22px;border-radius:50%;background:#e8f4ff;transition:left .2s}
.actif .bascule{background:var(--p1)} .actif .bascule:after{left:25px;background:#0a121b}
.points{display:flex;justify-content:center;gap:16px;margin:16px 0 6px}
.points i{width:16px;height:16px;border-radius:50%;border:2px solid var(--p1)} .points i.mis{background:var(--p1)}
#msg_code{min-height:44px;color:#ffb38a}
#touches{display:flex;flex-wrap:wrap;justify-content:center;gap:12px;max-width:300px;margin:0 auto}
#touches button{width:84px;height:62px;border-radius:16px;border:1px solid #233447;background:#0e1825;font-size:26px}
#touches button.sobre{font-size:14px;color:#9fb4c8}
.pastilles{display:flex;gap:5px;flex:none} .pastilles i{width:20px;height:20px;border-radius:50%}
.rang_teinte{margin-top:12px}
.rang_teinte .nom{font-size:13px;color:#7d93a8;margin:0 0 6px 4px;letter-spacing:.5px}
.nuancier{display:grid;grid-template-columns:repeat(7,1fr);gap:8px;justify-items:center;padding:8px;border-radius:16px;
 background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.05)}
.nuancier button{width:36px;height:36px;border-radius:50%;border:0;padding:0;box-shadow:inset 0 0 0 1px rgba(0,0,0,.25)}
.nuancier button.choisi{box-shadow:0 0 0 3px #0a121b,0 0 0 5px #e8f4ff;transform:scale(1.08)}
.titre{font-size:14px;color:#7d93a8;margin:16px 0 0;text-align:center;text-transform:uppercase;letter-spacing:1.5px}
/* Réglages regroupés par rubriques, une icône aux couleurs du thème par ligne */
.sect{font-size:12px;font-weight:700;letter-spacing:1.8px;text-transform:uppercase;color:#6f86a0;margin:20px 0 8px 8px}
.groupe{border:1px solid rgba(255,255,255,.07);border-radius:18px;overflow:hidden;background:linear-gradient(180deg,#122033,#0d1724)}
.groupe .ligne{margin:-1px 0 0;border:0;border-top:1px solid rgba(255,255,255,.07);border-radius:0;background:none;min-height:58px;padding:9px 14px}
.groupe .ligne:active{background:rgba(255,255,255,.04)}
.lib{flex:1;min-width:0}
.ic{width:36px;height:36px;border-radius:11px;background:rgba(255,255,255,.06);display:flex;align-items:center;justify-content:center;flex:none}
.ic svg{width:20px;height:20px;fill:var(--p1)} .ic.c2 svg{fill:var(--p2)} .ic.c3 svg{fill:var(--p3)}
.ic.rouge{background:rgba(255,90,90,.12)} .ic.rouge svg{fill:#ff6b6b} .ligne.danger{color:#ff8a8a}
.ligne.nav:after{content:"";width:8px;height:8px;border-top:2px solid #5d7590;border-right:2px solid #5d7590;transform:rotate(45deg);
 margin:0 4px 0 2px;flex:none}
.groupe .ligne .droite{margin-left:0}
.groupe input[type=range]{height:28px}
#r_fermer{position:sticky;bottom:-18px;margin-top:18px;box-shadow:0 -14px 24px 6px #0a121b}
.panneau h2{font-size:23px;font-weight:800}
/* Les thèmes : des tuiles en dégradé sur deux colonnes */
/* L'aide : des exemples de phrases par thème ; en grand sur le profil d'un enfant */
.aide_theme{font-size:12px;font-weight:700;letter-spacing:1.8px;text-transform:uppercase;color:var(--p1);margin:16px 0 6px 6px}
.aide_phrase{display:block;width:100%;text-align:left;margin:6px 0 0;padding:11px 14px;border-radius:14px;border:1px solid rgba(255,255,255,.07);
 background:linear-gradient(180deg,#132133,#0e1825);font-size:16px;color:#e8f4ff}
.aide_phrase:before{content:"« ";color:#6f86a0} .aide_phrase:after{content:" »";color:#6f86a0}
#p_aide.grand .aide_phrase{font-size:21px;padding:15px 16px} #p_aide.grand .aide_theme{font-size:15px}
#liste_palettes{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
#liste_palettes .ligne{margin:0;flex-direction:column;align-items:stretch;gap:9px;min-height:0;padding:9px 9px 11px;font-size:16px;font-weight:600}
#liste_palettes .ligne span:last-child{text-align:center}
#liste_palettes .ligne.choisi{border-color:var(--p1);box-shadow:0 0 0 1px var(--p1),0 6px 18px -6px var(--p1)}
.bande{display:block;height:40px;border-radius:11px;box-shadow:inset 0 0 0 1px rgba(255,255,255,.12)}
/* Écran principal : un léger quadrillage de points et un reflet du réacteur au sol, dessinés une fois (rien ne bouge) */
body:before{content:"";position:fixed;left:0;top:0;right:0;bottom:0;pointer-events:none;z-index:0;opacity:.5;
 background:radial-gradient(rgba(160,200,255,.07) 1px,transparent 1.6px) 0 0/24px 24px;
 -webkit-mask-image:radial-gradient(ellipse 70% 55% at 50% 40%,#000,transparent);mask-image:radial-gradient(ellipse 70% 55% at 50% 40%,#000,transparent)}
body>*{position:relative;z-index:1} #voile{z-index:5}
#scene:after{content:"";position:absolute;left:8%;right:8%;bottom:-16%;height:14%;pointer-events:none;border-radius:50%;
 background:radial-gradient(ellipse at center,var(--c) 0,transparent 70%);opacity:.22;transition:opacity .4s}
body.veille #scene:after{opacity:.1} body.atelier #scene:after{display:none}
#etat:before{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;background:var(--c);margin-right:9px;vertical-align:1px;
 box-shadow:0 0 6px var(--c)}
body.ecoute #etat:before,body.reflechit #etat:before{animation:clignote 1s ease-in-out infinite}
@keyframes clignote{50%{opacity:.25}}
/* Une idée de demande, qui change toutes les quelques secondes en veille ; on la touche pour l'essayer */
#idee{display:none;margin-top:14px;padding:9px 16px;border-radius:999px;border:1px solid rgba(255,255,255,.1);
  background:rgba(255,255,255,.04);color:#9fb3c8;font-size:16px;max-width:92%;transition:opacity .45s ease}
#idee b{color:var(--c,#4ff2dc);font-weight:600}
body.veille #idee.on{display:inline-block} body.atelier #idee.on{display:none} #idee.cache{opacity:0}
/* 2.24 : tous les écrans. --vh est la hauteur vraiment visible (clavier déduit) et --vt son décalage, donnés par
   ajuster() ; les classes tel, couche, serre, mince et court aussi. Une tablette qui a la place garde son affichage. */
/* Le bandeau de panne a sa propre place au-dessus des commandes. */
#hors{position:fixed;top:var(--vt,0px);left:0;right:0;z-index:3;padding:env(safe-area-inset-top) 8px 0;
 text-align:center;font-size:14px;font-weight:600;line-height:var(--bandeau,26px);background:#7a2a22;color:#fff;pointer-events:none}
body{position:fixed;left:0;right:0;top:calc(var(--vt,0px) + var(--bandeau,0px));height:var(--vh,100%);
 padding-left:max(18px,env(safe-area-inset-left));padding-right:max(18px,env(safe-area-inset-right))}
#voile{top:var(--vt,0px);bottom:auto;height:var(--ecran,100%);
 padding-left:max(14px,env(safe-area-inset-left));padding-right:max(14px,env(safe-area-inset-right))}
body.clavier{padding-bottom:0} body.clavier #forme{margin-bottom:8px}
body.tel #haut{flex:none;margin-top:8px} body.tel #qui{max-width:46%}
body.tel #micro{position:static;flex:none;width:44px;height:44px;margin-left:8px}
body.tel #etat{flex:none;margin-top:6px} body.tel #scene{flex:none;margin-top:8px}
body.tel #rond{width:min(54vmin,calc(var(--vh) * .32));height:min(54vmin,calc(var(--vh) * .32));min-width:0;min-height:0}
@media (min-width:700px){body.tel:not(.serre):not(.couche):not(.atelier) #rond{width:calc(var(--vh) * .42);height:calc(var(--vh) * .42)}}
body.tel #minuteurs{flex:none;max-height:74px;overflow-y:auto}
body.tel #textes{flex:1 1 0;min-height:0;overflow:hidden}
body.tel #textes>*{flex:none} body.tel #entendu:empty{display:none}
body.tel #bulle{flex:0 1 auto;min-height:0;max-height:none;font-size:18px;line-height:1.4} body.tel #bulle.calme{font-size:16px}
body.tel .pastille{margin-top:8px} body.tel #idee{margin-top:10px;font-size:15px}
body.tel #forme{flex:none;margin:8px 0 12px} body.tel.clavier #forme{margin-bottom:6px}
/* Peu de hauteur, écran debout (petit téléphone, ou clavier ouvert) : le réacteur se fait petit */
body.serre #haut{margin-top:4px} body.serre #etat{font-size:11px;letter-spacing:3px;padding:3px 12px;margin-top:2px}
body.serre #rond{width:calc(var(--vh) * .2);height:calc(var(--vh) * .2)} body.serre #idee.on{display:none}
body.serre #bulle:not(:empty):not(.calme){padding:8px 16px}
/* Écran couché : le réacteur à gauche, la réponse et la saisie à droite */
body.couche{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:auto auto minmax(0,1fr) auto;column-gap:22px;justify-items:center}
body.couche #haut{grid-column:2;grid-row:1;max-width:none;margin-top:4px} body.couche #etat{grid-column:1;grid-row:1;align-self:end}
body.couche #scene{grid-column:1;grid-row:2/5;align-self:center;margin:0 10px}
body.couche #rond{width:min(38vw,calc(var(--vh) - 96px));height:min(38vw,calc(var(--vh) - 96px));max-width:300px;max-height:300px}
body.couche #minuteurs{grid-column:2;grid-row:2;max-height:38px} body.couche #textes{grid-column:2;grid-row:3;height:100%;max-width:none}
body.couche #forme{grid-column:2;grid-row:4;max-width:none;margin:6px 0 10px}
body.couche #bulle{max-width:none} body.court #idee.on{display:none}
/* Presque plus de place (écran couché et clavier ouvert) : la réponse et la saisie seulement */
body.mince #etat,body.mince #scene,body.mince #minuteurs,body.mince #idee.on,body.mince #entendu{display:none}
body.mince.couche{display:flex} body.mince.couche #haut{display:none} body.mince.couche #forme{margin:4px 0 6px}
body.mince.couche #textes{flex-direction:row;gap:10px;height:auto;align-items:stretch} body.mince.couche .pastille{margin:0;padding:7px 14px;align-self:center}
body.mince.couche #bulle{max-height:100%;align-self:center}
body.mince #bulle:not(:empty):not(.calme){padding:4px 14px}
/* 2.24 : les mots entendus qui accompagnent une erreur restent lisibles, même couché, clavier ouvert ou dans un atelier */
#entendu.vu:empty{display:none}
body.mince #entendu.vu,body.atelier #entendu.vu{display:block;font-size:13px;min-height:0;margin:0 0 4px;max-height:3em;overflow:hidden;overflow-wrap:anywhere}
body.mince.couche #entendu.vu{align-self:center;max-width:38%;margin:0}
/* Les ateliers : toute la place, et ce qui dépasse défile */
body.tel.atelier #textes{flex:none;margin:6px 0 0;min-height:24px} body.tel.atelier #bulle{font-size:16px;max-height:4.3em}
body.tel.atelier #rond{width:max(64px,calc(var(--vh) * .13));height:max(64px,calc(var(--vh) * .13))}
body.tel.atelier #atelier{flex:1 1 0;max-height:none;margin:6px 0 10px;padding:56px 8px 12px;overflow-y:auto;justify-content:flex-start}
body.tel.atelier #atelier:before,body.tel.atelier #atelier:after{content:"";margin:auto}
body.tel .at_rang{width:100%;gap:4px} body.tel .at_clavier button{flex:1 1 0;min-width:0;max-width:46px;height:46px}
body.tel .at_clavier button.large{flex:0 1 auto;max-width:none;padding:0 12px;font-size:16px} body.tel .at_clavier button.espace{min-width:88px}
body.tel #at_choix button{min-width:96px;min-height:56px;font-size:24px} body.tel .at_indice{font-size:24px;letter-spacing:5px}
body.tel #at_progres{top:40px} body.tel #at_progres i{width:10px;height:10px} body.tel #at_etoiles{top:10px;font-size:20px} body.tel #at_fermer{top:6px;right:8px}
body.couche.atelier{grid-template-rows:auto minmax(0,1fr)} body.couche.atelier #haut{display:none}
body.couche.atelier #scene{grid-row:1/3;margin:0} body.couche.atelier #textes{grid-row:1;height:auto}
body.couche.atelier #atelier{grid-column:2;grid-row:2;align-self:stretch;max-width:none;margin:6px 0 8px}
body.couche .at_clavier button{height:36px}
body.tel #at_corps{gap:8px} body.tel .at_tape{font-size:26px;min-height:1.3em}
body.couche.atelier #atelier{padding-top:44px} body.couche.atelier #at_progres{top:14px} body.couche.atelier #at_fermer{width:36px;height:36px}
/* Les fenêtres */
body.tel .panneau{padding:18px 14px 14px} body.tel .nuancier{grid-template-columns:repeat(auto-fit,minmax(36px,1fr));gap:6px}
body.tel #r_fermer{bottom:-14px} body.tel .ligne{overflow-wrap:anywhere}
body.couche #touches{max-width:440px;gap:8px} body.couche #touches button{width:64px;height:50px}
body.couche .points{margin:6px 0 2px} body.couche #msg_code{min-height:22px;margin:4px 0}
.pas{display:flex;align-items:center;gap:14px;margin:12px 0;text-align:left;font-size:16px;line-height:1.4;color:#d7e4f0}
.pas svg{width:46px;height:46px;flex:none;padding:9px;border-radius:13px;border:2px solid #ffa53a;background:#0b131d;fill:none;stroke:#e8f4ff;
 stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.verif{margin:10px 0;padding:0 0 0 22px;font-size:16px;line-height:1.45;color:#d7e4f0} .verif li{margin:8px 0}
</style>
</head>
<body class="veille">
<div id="haut">
<button id="qui" type="button"></button>
<span id="pile"></span><button id="roue" type="button" aria-label="Réglages"><svg viewBox="0 0 24 24"><path d="M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58c.18-.14.23-.41.12-.61l-1.92-3.32c-.12-.22-.37-.29-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54c-.04-.24-.24-.41-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96c-.22-.08-.47 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58c-.18.14-.23.41-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"/></svg></button>
<button id="micro" type="button" aria-label="Couper le micro"><svg viewBox="0 0 24 24"><path d="M12 15a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v7a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.9V22h2v-3.1a7 7 0 0 0 6-6.9h-2z"/><path class="barre" d="M3.3 4.7 4.7 3.3 20.7 19.3 19.3 20.7z" stroke="#2a0e0e" stroke-width="1.5"/></svg></button>
</div>
<div id="etat">Jarvis</div>
<div id="minuteurs"></div>
<div id="scene"><button id="rond" type="button" aria-label="Parler à Jarvis"><i class="temps"></i>__REACTEUR__<i class="noyau"></i><i id="onde_reveil"></i><i class="a reflet"></i><i class="niveau"></i><i class="coeur"></i></button><i class="et"></i><i class="et"></i><i class="et"></i><i class="et"></i><i class="et"></i><i class="et"></i></div>
<div id="atelier"><span id="at_etoiles"></span><div id="at_progres"></div><button id="at_fermer" type="button" aria-label="Fermer">✕</button>
<div id="at_corps"></div><div id="at_choix"></div></div>
<div id="textes"><div id="entendu"></div><div id="bulle" class="calme"></div>
<button id="ouvrir" class="pastille" type="button">Ouvrir</button><button id="propose" class="pastille" type="button"></button>
<button id="relire" class="pastille" type="button">▶ Écouter la réponse</button>
<button id="idee" type="button"></button></div>
<form id="forme" autocomplete="off">
<input id="champ" type="text" maxlength="400" enterkeyhint="send" placeholder="Ou écris ici…">
<button id="envoi" type="submit" aria-label="Envoyer"><svg viewBox="0 0 24 24"><path d="M3.4 20.4 21 12 3.4 3.6 3.4 10.1 15 12 3.4 13.9z"/></svg></button>
</form>
<audio id="lecteur" preload="auto"></audio>
<div id="hors" role="status" aria-live="polite" style="display:none">PC injoignable</div>

<div id="voile">
<div class="panneau" id="p_bienvenue">
 <h2>Bienvenue sur Jarvis</h2>
 <p id="donnees1"></p>
 <p class="petit" id="donnees2"></p>
 <p>C'est le PC qui répond : garde-le allumé et éveillé, avec Jarvis lancé.</p>
 <button class="ligne plein" type="button" id="b_compris">J'ai compris</button>
</div>
<div class="panneau" id="p_profils">
 <h2>Qui es-tu ?</h2>
 <div id="liste_profils"></div>
 <button class="ligne sobre" type="button" id="b_profils_fermer">Annuler</button>
</div>
<div class="panneau" id="p_code">
 <h2 id="titre_code"></h2>
 <div class="points" id="points"><i></i><i></i><i></i><i></i></div>
 <p id="msg_code"></p>
 <div id="touches"></div>
 <button class="ligne sobre" type="button" id="b_autre">Changer de profil</button>
</div>
<div class="panneau" id="p_reglages">
 <h2>Réglages</h2>
 <div class="sect">Moi</div>
 <div class="groupe">
 <button class="ligne nav" type="button" id="r_profil"><span class="ic"><svg viewBox="0 0 24 24"><path d="M12 12a4.5 4.5 0 1 0 0-9 4.5 4.5 0 0 0 0 9zm0 2c-4 0-8 2-8 5v2h16v-2c0-3-4-5-8-5z"/></svg></span><span class="lib">Profil</span><span class="droite" id="r_profil_nom"></span></button>
 <button class="ligne nav" type="button" id="r_code"><span class="ic c3"><svg viewBox="0 0 24 24"><path d="M7 10V7a5 5 0 0 1 10 0v3h1a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1V11a1 1 0 0 1 1-1h1zm2 0h6V7a3 3 0 0 0-6 0v3z"/></svg></span><span class="lib">Changer mon code</span></button>
 <button class="ligne nav" type="button" id="r_nouvelle"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M4 4h16v12H7l-3 3V4zm7 3v2H9v2h2v2h2v-2h2V9h-2V7h-2z"/></svg></span><span class="lib">Nouvelle conversation</span></button>
 </div>
 <div class="sect">Son et voix</div>
 <div class="groupe">
 <div class="ligne"><span class="ic"><svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9H4zm12.5 3a4.5 4.5 0 0 0-2.5-4v8a4.5 4.5 0 0 0 2.5-4z"/></svg></span><input id="r_volume" type="range" min="0" max="100" step="5" aria-label="Volume"></div>
 <button class="ligne" type="button" id="r_veille"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M12 15a3 3 0 0 0 3-3V5a3 3 0 0 0-6 0v7a3 3 0 0 0 3 3zm5-3a5 5 0 0 1-10 0H5a7 7 0 0 0 6 6.9V22h2v-3.1a7 7 0 0 0 6-6.9h-2z"/></svg></span><span class="lib">Réveil à la voix<br><small>Dis « Jarvis », attends le bip, puis parle</small></span><span class="bascule"></span></button>
 <button class="ligne" type="button" id="r_muet"><span class="ic c3"><svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9H4zm11.6.2 1.4-1.4 2 2 2-2 1.4 1.4-2 2 2 2-1.4 1.4-2-2-2 2-1.4-1.4 2-2z"/></svg></span><span class="lib">Mode silencieux</span><span class="bascule"></span></button>
 </div>
 <div class="sect">Affichage</div>
 <div class="groupe">
 <button class="ligne nav" type="button" id="r_couleurs"><span class="ic"><svg viewBox="0 0 24 24"><path d="M12 3c-5 0-9 3.6-9 8 0 3.3 2.7 5 5 5h1.5c.8 0 1.5.7 1.5 1.5 0 1.4 1 2.5 2.5 2.5C18 20 21 15.5 21 11c0-4.4-4-8-9-8zM7 11.5a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm3-4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm4 0a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3zm3 4a1.5 1.5 0 1 1 0-3 1.5 1.5 0 0 1 0 3z"/></svg></span><span class="lib">Thème</span><span class="pastilles" id="r_pastilles"></span></button>
 <button class="ligne" type="button" id="r_nuit"><span class="ic c3"><svg viewBox="0 0 24 24"><path d="M20 15.3A8 8 0 0 1 8.7 4 8.5 8.5 0 1 0 20 15.3z"/></svg></span><span class="lib">Mode nuit</span><span class="bascule"></span></button>
 </div>
 <div class="sect">Application</div>
 <div class="groupe">
 <button class="ligne nav" type="button" id="r_maj"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M11 4h2v9l3.5-3.5 1.4 1.4L12 16.8 6.1 10.9l1.4-1.4L11 13V4zM5 18h14v2H5z"/></svg></span><span class="lib">Mise à jour</span><span class="droite" id="r_maj_etat"></span></button>
 <button class="ligne nav" type="button" id="r_installer"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M11 4h2v9l3.5-3.5 1.4 1.4L12 16.8 6.1 10.9l1.4-1.4L11 13V4zM5 18h14v2H5z"/></svg></span><span class="lib" id="r_installer_nom">Installer l'application</span></button>
 <button class="ligne nav" type="button" id="r_aide"><span class="ic c3"><svg viewBox="0 0 24 24"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 17h-2v-2h2v2zm2.1-7.7-.9.9c-.7.7-1.2 1.3-1.2 2.8h-2v-.5c0-1.1.5-2.1 1.2-2.8l1.2-1.3c.4-.4.6-.9.6-1.4a2 2 0 0 0-4 0H8a4 4 0 0 1 8 0c0 .9-.4 1.7-.9 2.3z"/></svg></span><span class="lib">Aide : que demander à Jarvis ?</span></button>
 <button class="ligne nav" type="button" id="r_apropos"><span class="ic"><svg viewBox="0 0 24 24"><path d="M12 2a10 10 0 1 0 0 20 10 10 0 0 0 0-20zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z"/></svg></span><span class="lib">À propos</span></button>
 <button class="ligne nav" type="button" id="r_sante"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg></span><span class="lib">Sant&eacute; de Jarvis</span></button>
 <button class="ligne nav" type="button" id="r_signaler"><span class="ic c3"><svg viewBox="0 0 24 24"><path d="M14.4 6L14 4H5v17h2v-7h5.6l.4 2h7V6z"/></svg></span><span class="lib">Signaler un probl&egrave;me</span></button>
 <button class="ligne nav" type="button" id="r_idee"><span class="ic"><svg viewBox="0 0 24 24"><path d="M9 21c0 .55.45 1 1 1h4c.55 0 1-.45 1-1v-1H9v1zm3-19C8.14 2 5 5.14 5 9c0 2.38 1.19 4.47 3 5.74V17c0 .55.45 1 1 1h6c.55 0 1-.45 1-1v-2.26c1.81-1.27 3-3.36 3-5.74 0-3.86-3.14-7-7-7z"/></svg></span><span class="lib">Proposer une am&eacute;lioration</span></button>
 <button class="ligne nav" type="button" id="r_nuitauto"><span class="ic c3"><svg viewBox="0 0 24 24"><path d="M20 15.3A8 8 0 0 1 8.7 4 8.5 8.5 0 1 0 20 15.3z"/></svg></span><span class="lib">Micro coup&eacute; la nuit (22 h &ndash; 7 h)</span></button>
 <button class="ligne nav" type="button" id="r_partage"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M3 13h2v7H3v-7zm4-4h2v11H7V9zm4-6h2v17h-2V3zm4 8h2v9h-2v-9zm4-3h2v12h-2V8z"/></svg></span><span class="lib">Rapports envoy&eacute;s par Jarvis</span></button>
 <button class="ligne nav danger" type="button" id="r_effacer"><span class="ic"><svg viewBox="0 0 24 24"><path d="M6 19c0 1.1.9 2 2 2h8c1.1 0 2-.9 2-2V7H6v12zM19 4h-3.5l-1-1h-5l-1 1H5v2h14V4z"/></svg></span><span class="lib">Effacer mes donn&eacute;es</span></button>
 <button class="ligne nav" type="button" id="r_defaut"><span class="ic c2"><svg viewBox="0 0 24 24"><path d="M13 3a9 9 0 0 0-9 9H1l3.89 3.89.07.14L9 12H6c0-3.87 3.13-7 7-7s7 3.13 7 7-3.13 7-7 7c-1.93 0-3.68-.79-4.94-2.06l-1.42 1.42A8.954 8.954 0 0 0 13 21a9 9 0 0 0 0-18zm-1 5v5l4.28 2.54.72-1.21-3.5-2.08V8H12z"/></svg></span><span class="lib">R&eacute;glages d'origine</span></button>
 <button class="ligne nav danger" type="button" id="r_desinstaller"><span class="ic rouge"><svg viewBox="0 0 24 24"><path d="M9 3h6l1 1h4v2H4V4h4l1-1zM6 8h12l-1 13H7L6 8z"/></svg></span><span class="lib">Désinstaller</span></button>
 </div>
 <button class="ligne plein" type="button" id="r_fermer">Fermer</button>
</div>
<div class="panneau" id="p_partage">
 <h2>Rapports envoy&eacute;s par Jarvis</h2>
 <p class="petit">C'est un r&eacute;glage du PC de la maison. Les noms, villes, adresses mail et num&eacute;ros sont remplac&eacute;s avant l'envoi. Avec le rapport complet, un court extrait audio des demandes rat&eacute;es peut &ecirc;tre joint ; sinon aucune voix n'est envoy&eacute;e.</p>
 <button class="ligne" type="button" id="n_aucun"><span class="lib">Rien : aucun rapport</span></button>
 <button class="ligne" type="button" id="n_technique"><span class="lib">Technique : erreurs, temps de r&eacute;ponse, qualit&eacute; du micro, et seulement les demandes confi&eacute;es &agrave; une IA ou en erreur</span></button>
 <button class="ligne" type="button" id="n_complet"><span class="lib">Complet : la m&ecirc;me chose, plus les conversations</span></button>
 <p class="petit" id="etat_partage"></p>
 <button class="ligne sobre" type="button" id="b_partage_retour">Retour</button>
</div>
<div class="panneau" id="p_effacer">
 <h2>Effacer mes donn&eacute;es ?</h2>
 <p>Tout ce que ce PC a envoy&eacute; dans les rapports est supprim&eacute;, et ce qui attend d'&ecirc;tre envoy&eacute; est vid&eacute;. &Ccedil;a ne peut pas &ecirc;tre annul&eacute;.</p>
 <p class="petit" id="etat_effacer"></p>
 <button class="ligne plein" type="button" id="b_effacer_oui">Oui, tout effacer</button>
 <button class="ligne sobre" type="button" id="b_effacer_non">Annuler</button>
</div>
<div class="panneau" id="p_envoi">
 <h2 id="titre_envoi">Signaler un probl&egrave;me</h2>
 <p class="petit">&Eacute;cris en quelques mots. Rien n'est envoy&eacute; avant que tu touches Envoyer ; les pr&eacute;noms et les villes sont remplac&eacute;s.</p>
 <textarea id="texte_envoi" rows="5" maxlength="1500" style="width:100%;box-sizing:border-box;font-size:17px;padding:12px;border-radius:14px;border:1px solid rgba(255,255,255,.15);background:#0b131d;color:#e8f4ff"></textarea>
 <p class="petit" id="etat_envoi"></p>
 <button class="ligne plein" type="button" id="b_envoi_ok">Envoyer</button>
 <button class="ligne sobre" type="button" id="b_envoi_retour">Retour</button>
</div>
<div class="panneau" id="p_sante">
 <h2>Sant&eacute; de Jarvis</h2>
 <div id="liste_sante"></div>
 <button class="ligne plein" type="button" id="b_sante_relance">V&eacute;rifier de nouveau</button>
 <button class="ligne sobre" type="button" id="b_sante_retour">Retour</button>
</div>
<div class="panneau" id="p_defaut">
 <h2>Remettre les r&eacute;glages d'origine ?</h2>
 <p>Volume, mode silencieux, mode nuit, r&eacute;veil &agrave; la voix et micro. Ton profil et ton th&egrave;me ne changent pas.</p>
 <button class="ligne plein" type="button" id="b_defaut_oui">Tout remettre</button>
 <button class="ligne sobre" type="button" id="b_defaut_non">Annuler</button>
</div>
<div class="panneau" id="p_couleurs">
 <h2>Thème</h2>
 <div id="liste_palettes"></div>
 <div class="titre">Ou choisis tes trois couleurs</div>
 <div class="rang_teinte"><div class="nom">1re couleur</div><div class="nuancier" id="n0"></div></div>
<div class="rang_teinte"><div class="nom">2e couleur</div><div class="nuancier" id="n1"></div></div>
<div class="rang_teinte"><div class="nom">3e couleur</div><div class="nuancier" id="n2"></div></div>
 <button class="ligne plein" type="button" id="b_couleurs_ok">Garder mes trois couleurs</button>
 <button class="ligne sobre" type="button" id="b_couleurs_retour">Retour</button>
</div>
<div class="panneau" id="p_aide">
 <h2>Que demander à Jarvis ?</h2>
 <p class="petit" id="aide_intro">Dis « Jarvis », attends le bip, puis l'une de ces phrases. Touche une phrase pour l'essayer.</p>
 <div id="aide_liste"></div>
 <button class="ligne plein" type="button" id="b_aide_ok">J'ai compris</button>
</div>
<div class="panneau" id="p_apropos">
 <h2>À propos</h2>
 <p id="versions"></p>
 <p id="donnees3"></p>
 <p class="petit" id="donnees4"></p>
 <button class="ligne sobre" type="button" id="b_apropos_retour">Retour</button>
</div>
<div class="panneau" id="p_installer">
 <h2>L'application Jarvis</h2>
 <p id="texte_appli">Avec l'application, Jarvis peut ouvrir les applications de cette tablette et se met à jour tout seul.</p>
 <p id="donnees5"></p>
 <a class="ligne plein" id="lien_apk" href="/jarvis.apk" style="text-decoration:none">1. Télécharger et installer</a>
 <p class="petit">Android demande d'autoriser l'installation : accepte, puis reviens sur cette page.</p>
 <a class="ligne plein" id="lien_appli" href="#" style="text-decoration:none">2. Ouvrir dans l'application</a>
 <button class="ligne sobre" type="button" id="b_installer_retour">Plus tard</button>
</div>
<div class="panneau" id="p_icone">
 <h2>Jarvis sur l'écran d'accueil</h2>
 <p id="icone_safari">Ouvre d'abord cette page dans Safari.</p>
 <div class="pas"><svg viewBox="0 0 24 24"><path d="M12 15V3M8 6.5 12 3l4 3.5M8 10H6v11h12V10h-2"/></svg><span><b>1.</b> Touche <b>Partager</b>. S'il n'est pas visible, touche d'abord « ••• ».</span></div>
 <div class="pas"><svg viewBox="0 0 24 24"><path d="M5 4h14a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zM12 8v8M8 12h8"/></svg><span><b>2.</b> Fais défiler, puis touche <b>Sur l'écran d'accueil</b>.</span></div>
 <div class="pas"><svg viewBox="0 0 24 24"><path d="M4 12.5 9.5 18 20 6.5"/></svg><span><b>3.</b> Touche <b>Ajouter</b>. L'icône Jarvis rejoint tes applications.</span></div>
 <p class="petit">Si l'icône n'affiche rien, reviens dans Safari avec le QR code du PC.</p>
 <button class="ligne plein" type="button" id="b_icone_ok">J'ai compris</button>
</div>
<div class="panneau" id="p_verifier">
 <h2>Jarvis ne répond pas</h2>
 <ol class="verif">
  <li>Le PC est allumé et éveillé.</li>
  <li>Jarvis est lancé sur le PC.</li>
  <li id="verif_wifi">Cette tablette est sur le Wi-Fi de la maison, pas sur le réseau invité.</li>
 </ol>
 <p class="petit">Toujours rien ? Demande un nouveau QR code à Jarvis, sur le PC.</p>
 <button class="ligne plein" type="button" id="b_verif_encore">Réessayer</button>
 <button class="ligne sobre" type="button" id="b_verif_fermer">Fermer</button>
</div>
<div class="panneau" id="p_message">
 <p id="texte_message"></p>
 <button class="ligne plein" type="button" id="b_message_ok">D'accord</button>
</div>
</div>
<script>
(function () {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var rond = $("rond"), etat = $("etat"), bulle = $("bulle"), entendu = $("entendu"), champ = $("champ"),
      forme = $("forme"), lecteur = $("lecteur"), voile = $("voile");
  var NOMS = { veille: "En veille", ecoute: "Je t'écoute", reflechit: "Je réfléchis", repond: "Je réponds" };
  var NUANCES = ["#ff2e97", "#ff5fb7", "#ff3b3b", "#ff8c42", "#ffd23f", "#a3e635", "#3ddc84", "#00e1b4", "#00b4d8", "#3fa9ff",
                 "#5b6cff", "#9d4dff", "#c77dff", "#ffffff"];
  var appli = window.JarvisApp || null;
  var suivi = null, texteComplet = "", fluiditeParole = false, essaiParle = false;
  var mode = "veille", cle = null, debloque = false, serveur = null, profil = null, jeton = null, tablette = "";
  var flux = null, rec = null, morceaux = [], ctx = null, source = null, minuterie = null, adresseSon = null;
  var reglages = { volume: 100, muet: false, nuit: false, veille: true, coupe: false, nuitAuto: false, autoCoupe: false };
  var enVol = false, enAttente = null, voixAttendue = null, parEtapes = false, suiteFin = 0, veilleDite = null, attentiveDite = null, questionEnAttente = false;
  var saisie = "", etapeCode = "", profilCode = null, premierCode = "", ancienCode = null, compteur = null;
  var dernier = null, reprise = null, aFaire = null, lienAttente = null, choix = ["", "", ""], apresMessage = null;
  var neuve = !!(appli && appli.reglerSons);     // l'application fait le bip de réveil, et reconnaît « Jarvis » elle-même si le PC lui prête son détecteur
  var tour = 0;                                  // le numéro de la demande en cours : une réponse arrivée après un abandon est ignorée
  var origine = "";                              // pourquoi Jarvis écoute : "" (le rond), "voix" (on a dit « Jarvis ») ou "question" (il vient d'en poser une)
  var paroleDite = false, minuteurs = [], horloge = null, pileBasse = 100, pileVue = -1;

  // ----- 2.24 : téléphone ou tablette ? (la même page sert aux deux ; en dessous de 600 points de large, c'est un téléphone)
  var telephone = Math.min(screen.width, screen.height) < 600;
  var ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  function mots(t) {                             // les phrases de la page, écrites pour une tablette, dites pour un téléphone
    if (!telephone || !t) { return t; }
    return t.replace(/ette tablette n'est plus reliée/g, "e téléphone n'est plus relié").replace(/ette tablette n'est pas encore reliée/g, "e téléphone n'est pas encore relié")
      .replace(/([Cc])ette tablette/g, "$1e téléphone").replace(/de la\s+tablette/g, "du téléphone").replace(/([Ll])a tablette/g, "$1e téléphone")
      .replace(/ta tablette/g, "ton téléphone");
  }
  function surAccueil() {
    try { return navigator.standalone === true || window.matchMedia("(display-mode: standalone)").matches; } catch (e) { return false; }
  }
  // La hauteur vraiment visible. Sur Android le clavier rétrécit la page ; sur iPhone il la recouvre, et seul visualViewport le dit.
  function ajuster() {
    var vv = window.visualViewport, L = window.innerWidth, H = window.innerHeight, haut = 0;
    if (vv && Math.abs(vv.scale - 1) < 0.02) { H = vv.height; haut = Math.max(0, vv.offsetTop); }     // page agrandie avec les doigts : on ne suit pas
    if (!H || !L) { return; }
    var ouvert = window.innerHeight - H > 100, b = $("hors"), bandeau = b && b.style.display === "block" ? (H < 270 ? 20 : 26) : 0;
    document.body.style.setProperty("--ecran", Math.floor(H) + "px");
    document.body.style.setProperty("--bandeau", bandeau + "px");
    H = Math.max(1, H - bandeau);
    var couche = H < 520 && L >= 480 && L > H * 1.15, avant = document.body.className;
    document.body.style.setProperty("--vh", Math.floor(H) + "px");
    document.body.style.setProperty("--vt", Math.round(haut) + "px");
    [["tel", L < 600 || H <= 640], ["couche", couche], ["serre", H < 520 && !couche], ["mince", H < (couche ? 230 : 340)], ["court", H < 340], ["clavier", ouvert]]
      .forEach(function (c) { if ((" " + document.body.className + " ").indexOf(" " + c[0] + " ") >= 0 !== c[1]) { classe(c[0], c[1]); } });
    if (!ouvert && !haut && window.scrollY) { window.scrollTo(0, 0); }        // Safari laisse parfois la page décalée
    if (avant !== document.body.className && document.activeElement === $("texte_envoi")) { $("texte_envoi").scrollIntoView({ block: "nearest" }); }
  }
  window.addEventListener("resize", ajuster);
  window.addEventListener("orientationchange", function () { setTimeout(ajuster, 300); });
  if (window.visualViewport) { window.visualViewport.addEventListener("resize", ajuster); window.visualViewport.addEventListener("scroll", ajuster); }
  document.addEventListener("focusout", function () { setTimeout(ajuster, 250); });
  ajuster();
  ["texte_appli", "verif_wifi"].forEach(function (i) { $(i).textContent = mots($(i).textContent); });

  // ----- La batterie de la tablette, à côté de la roue ; un message quand elle est faible
  function batterie() {
    var b = null;
    try { if (appli && appli.batterie) { b = JSON.parse(appli.batterie()); } } catch (e) {}
    if (!b || b.niveau < 0) { return; }
    pileVue = b.niveau;                          // envoyée au PC avec la note de chaque minute (voyants du panneau)
    $("pile").textContent = (b.charge ? "⚡ " : "") + b.niveau + " %";
    $("pile").className = !b.charge && b.niveau <= 15 ? "bas" : "";
    if (b.charge || b.niveau > 20) { pileBasse = 100; return; }
    var palier = b.niveau <= 5 ? 5 : b.niveau <= 15 ? 15 : 100;
    if (palier < pileBasse && profil && mode === "veille" && voile.className !== "ouvert" && !atelier) {
      pileBasse = palier;
      montrer(telephone ? "La batterie du téléphone est à " + b.niveau + " %. Pense à le recharger." : "La batterie de la tablette est à " + b.niveau + " %. Pense à la recharger.", "erreur");
      var entetes = { "X-Jarvis-Cle": cle || "", "X-Jarvis-Tablette": tablette, "X-Jarvis-Appareil": telephone ? "telephone" : "tablette", "Content-Type": "application/json" };
      if (silencieux()) { entetes["X-Jarvis-Muet"] = "1"; }
      fetch("/batterie", { method: "POST", headers: entetes, body: JSON.stringify({ niveau: b.niveau }) })   // Jarvis le dit, avec sa voix
        .then(function (r) { return r.json(); })
        .then(function (d) { if (d && d.ok && mode === "veille" && !atelier) { questionEnAttente = false; aFaire = null; dire(d); } })
        .catch(function () {});
    }
  }
  setInterval(batterie, 30000);

  // ----- Les minuteurs de cette tablette et les rappels du profil : un compte à rebours sous « En veille », et l'anneau
  // blanc autour du rond qui se remplit pour le premier minuteur
  function deuxChiffres(n) { return (n < 10 ? "0" : "") + n; }
  function ecrireDuree(s) {
    s = Math.max(0, Math.ceil(s));
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60);
    return (h ? h + ":" + deuxChiffres(m) : m) + ":" + deuxChiffres(s % 60);
  }
  function recevoirMinuteurs(liste) {
    if (!liste || !liste.length && !minuteurs.length) { return; }
    var maintenant = Date.now(), anciens = {};
    minuteurs.forEach(function (m) { anciens[m.id] = m; });
    minuteurs = liste.map(function (m) {
      var a = anciens[m.id];
      return { id: m.id, titre: m.titre, genre: m.genre, message: m.message || "", duree: m.duree || 0, essai: !!m.essai,
               fin: a ? a.fin : maintenant + m.reste * 1000, sonne: a ? a.sonne : m.reste <= 0 };
    });
    for (var id in anciens) {                    // un minuteur qui vient de sonner reste affiché « terminé » un instant
      if (anciens[id].sonne && maintenant - anciens[id].fin < 30000 && !minuteurs.some(function (m) { return m.id === id; })) { minuteurs.push(anciens[id]); }
    }
    dessinerMinuteurs();
  }
  function finMinuteur(m) {
    if (!m.essai) { try { if (appli && appli.sonnerie) { appli.sonnerie(); } } catch (e) {} }   // essai à deux tablettes : pas de sonnerie
    api("/sonne", { id: m.id }, function (d) {
      if (mode !== "veille" || voile.className === "ouvert") { return; }     // Jarvis est occupé : la sonnerie et l'étiquette suffisent
      if (!d || !d.ok) { return montrer(m.titre + " : c'est terminé.", ""); }
      if (d.essai) {                              // essai à deux tablettes : celle-ci parle à l'autre, sans s'écouter elle-même
        essaiParle = true; questionEnAttente = false; majVeille();
        montrer(d.reponse, "demande"); dire(d);
        return;
      }
      montrer(d.reponse, "");
      setTimeout(function () { if (mode === "veille") { questionEnAttente = false; dire(d); } }, 1100);    // après la sonnerie
    });
  }
  function dessinerMinuteurs() {
    var boite = $("minuteurs"), maintenant = Date.now(), premier = null;
    boite.innerHTML = "";
    minuteurs = minuteurs.filter(function (m) { return m.fin - maintenant > -30000; });
    minuteurs.sort(function (a, b) { return a.fin - b.fin; });
    minuteurs.forEach(function (m) {
      var reste = (m.fin - maintenant) / 1000, e = document.createElement("span"), quand = new Date(m.fin);
      if (reste <= 0 && !m.sonne) {
        m.sonne = true;
        if (m.genre === "minuteur") { finMinuteur(m); }
        else if (m.genre === "rappel" && m.message && mode === "veille" && voile.className !== "ouvert") { montrer(m.message, ""); }
      }
      e.className = "mn" + (m.genre !== "minuteur" ? " rappel" : "") + (m.genre === "agenda" ? " agenda" : "") + (reste <= 0 ? " fini" : "");
      e.textContent = m.genre === "agenda"            // un rendez-vous du calendrier familial : son heure, toujours
        ? m.titre + " à " + quand.getHours() + " h " + deuxChiffres(quand.getMinutes())
        : m.titre + " " + (reste <= 0 ? "terminé" : m.genre === "rappel" && reste > 3600
          ? "à " + quand.getHours() + " h " + deuxChiffres(quand.getMinutes()) : ecrireDuree(reste));
      boite.appendChild(e);
      if (!premier && reste > 0 && m.genre === "minuteur") { premier = m; }
    });
    classe("minute", !!premier);
    if (premier && premier.duree) {
      rond.style.setProperty("--t", Math.max(0, Math.min(100, 100 * (1 - (premier.fin - maintenant) / 1000 / premier.duree))).toFixed(1));
    }
    if (minuteurs.length && !horloge) { horloge = setInterval(dessinerMinuteurs, 1000); }
    if (!minuteurs.length && horloge) { clearInterval(horloge); horloge = null; }
  }

  // ----- Les ateliers du profil enfant (calcul, mots, dictée, animaux, heure) : la fenêtre sous le réacteur
  var atelier = null, tape = "", minuteurEpel = null;
  function element(genre, classeCss, texte) {
    var e = document.createElement(genre);
    if (classeCss) { e.className = classeCss; }
    if (texte !== undefined) { e.textContent = texte; }
    return e;
  }
  function fermerAtelier() {
    atelier = null; tape = "";
    if (minuteurEpel) { clearTimeout(minuteurEpel); minuteurEpel = null; }
    classe("atelier", false);
    $("at_corps").innerHTML = ""; $("at_choix").innerHTML = "";
  }
  function dessinHorloge(h, m) {
    var s = '<svg class="at_horloge" viewBox="0 0 200 200"><circle cx="100" cy="100" r="94" fill="#0e1825" stroke="#e8f4ff" stroke-width="5"/>';
    for (var i = 1; i <= 12; i++) {
      var a = i * Math.PI / 6;
      s += '<text x="' + (100 + 74 * Math.sin(a)).toFixed(1) + '" y="' + (100 - 74 * Math.cos(a) + 8).toFixed(1)
        + '" font-size="22" font-weight="700" fill="#e8f4ff" text-anchor="middle" font-family="sans-serif">' + i + "</text>";
    }
    for (var k = 0; k < 60; k++) {
      var b = k * Math.PI / 30, r1 = k % 5 ? 88 : 84;
      s += '<line x1="' + (100 + r1 * Math.sin(b)).toFixed(1) + '" y1="' + (100 - r1 * Math.cos(b)).toFixed(1) + '" x2="'
        + (100 + 92 * Math.sin(b)).toFixed(1) + '" y2="' + (100 - 92 * Math.cos(b)).toFixed(1) + '" stroke="#7d93a8" stroke-width="' + (k % 5 ? 1 : 3) + '"/>';
    }
    var ah = ((h % 12) + m / 60) * 30, am = m * 6;
    s += '<line x1="100" y1="100" x2="100" y2="52" stroke="var(--p1)" stroke-width="9" stroke-linecap="round" transform="rotate(' + ah + ' 100 100)"/>';
    s += '<line x1="100" y1="100" x2="100" y2="26" stroke="#e8f4ff" stroke-width="5" stroke-linecap="round" transform="rotate(' + am + ' 100 100)"/>';
    return s + '<circle cx="100" cy="100" r="7" fill="#e8f4ff"/></svg>';
  }
  function lettresDe(mot, classeCss) {
    var boite = element("div", "at_lettres " + (classeCss || ""));
    for (var i = 0; i < mot.length; i++) { boite.appendChild(element("span", mot[i] === " " ? "blanc" : "", mot[i] === " " ? "" : mot[i])); }
    return boite;
  }
  function repondreAtelier(texte) {         // un bouton de réponse, ou le mot écrit au clavier
    if (mode === "reflechit") { return; }
    if (mode === "ecoute") { try { appli.arreterEcoute(false); } catch (e) {} }
    seTaire();
    montrer(texte, "demande");
    envoyer(JSON.stringify({ texte: texte }), "application/json");
  }
  function clavierAtelier(boite) {
    var affiche = element("div", "at_tape", tape);
    boite.appendChild(affiche);
    var touches = element("div", "at_clavier");
    ["azertyuiop", "qsdfghjklm", "wxcvbn'", "éèêàçù-"].forEach(function (lettres) {     // les rangées d'un clavier français
      var rang = element("div", "at_rang");
      lettres.split("").forEach(function (l) {
        var b = element("button", "", l); b.type = "button";
        b.onclick = function () { if (tape.length < 20) { tape += l; affiche.textContent = tape; } };
        rang.appendChild(b);
      });
      touches.appendChild(rang);
    });
    var bas = element("div", "at_rang");
    var espace = element("button", "large espace", "espace"); espace.type = "button";
    espace.onclick = function () { if (tape && tape.slice(-1) !== " " && tape.length < 20) { tape += " "; affiche.textContent = tape; } };
    bas.appendChild(espace);
    var efface = element("button", "large", "⌫ Effacer"); efface.type = "button";
    efface.onclick = function () { tape = tape.slice(0, -1); affiche.textContent = tape; };
    var valide = element("button", "large ok", "Valider"); valide.type = "button";
    valide.onclick = function () { var mot = tape.trim(); if (mot) { tape = ""; repondreAtelier(mot); } };
    bas.appendChild(efface); bas.appendChild(valide);
    touches.appendChild(bas);
    boite.appendChild(touches);
  }
  function montrerAtelier(a) {
    if (!a) { return; }
    if (a.fermer) { return fermerAtelier(); }
    if (!a.jeu) { if (atelier) { $("at_etoiles").textContent = "★ " + (a.etoiles || 0); } return; }
    var nouveau = !atelier || atelier.jeu !== a.jeu || a.grand !== atelier.grand || a.animal !== atelier.animal
      || JSON.stringify(a.horloge) !== JSON.stringify(atelier.horloge) || a.mot !== atelier.mot || a.longueur !== atelier.longueur;
    atelier = a;
    classe("atelier", true);
    var e = $("at_etoiles");
    e.textContent = "★ " + (a.etoiles || 0);
    if (a.gagnee) { e.className = ""; void e.offsetWidth; e.className = "pop"; }
    var corps = $("at_corps"), choix = $("at_choix"), pr = $("at_progres");
    if (nouveau) { tape = ""; }
    corps.innerHTML = ""; choix.innerHTML = ""; pr.innerHTML = "";
    if (a.prochaine && !a.tableau) {             // les étoiles de la dizaine en cours, et ce qu'elles feront gagner
      for (var p = 0; p < 10; p++) { pr.appendChild(element("i", p < a.prochaine.faites ? "plein" : "", "")); }
      pr.appendChild(element("span", "", "→ " + a.prochaine.quoi));
    }
    if (a.tableau) {                             // « combien j'ai d'étoiles » : le tableau des étoiles
      var tb = element("div", "at_tableau", ""), points = element("div", "ligne_points", "");
      tb.appendChild(element("div", "gros", "★ " + a.tableau.total));
      for (var q = 0; q < 10; q++) { points.appendChild(element("i", q < a.tableau.prochaine.faites ? "plein" : "", "")); }
      tb.appendChild(points);
      tb.appendChild(element("p", "", "Encore " + a.tableau.prochaine.reste + " étoile" + (a.tableau.prochaine.reste > 1 ? "s" : "")
        + " pour gagner " + a.tableau.prochaine.quoi + " !"));
      tb.appendChild(element("p", "doux", (a.tableau.aujourdhui ? a.tableau.aujourdhui + " aujourd'hui. " : "")
        + (a.tableau.gagnes.length ? "Thèmes gagnés : " + a.tableau.gagnes.join(", ") + "." : "")));
      corps.appendChild(tb);
    }
    if (a.grand) { corps.appendChild(element("div", "at_grand", a.grand)); }
    if (a.mot) { corps.appendChild(lettresDe(a.mot)); if (silencieux()) { epeler(); } }
    if (a.animal) {
      var bete = element("div", "at_animal" + (a.choix ? " aide" : ""), a.animal);
      corps.appendChild(bete);
      if (!a.choix) { setTimeout(function () { bete.className = "at_animal net"; }, 60); }   // le flou se dissipe peu à peu
    }
    if (a.horloge) { corps.insertAdjacentHTML("beforeend", dessinHorloge(a.horloge.h, a.horloge.m)); }
    if (a.clavier) {
      if (a.indice) { corps.appendChild(element("div", "at_indice", a.indice)); }
      clavierAtelier(corps);
    }
    (a.choix || []).forEach(function (c) {
      var b = element("button", "", c); b.type = "button";
      b.onclick = function () { repondreAtelier(c); };
      choix.appendChild(b);
    });
  }
  function epeler() {                        // les lettres s'allument une à une pendant que Jarvis les dit
    var lettres = $("at_corps").querySelectorAll(".at_lettres span:not(.blanc)"), n = lettres.length;
    if (!n) { return; }
    var duree = isFinite(lecteur.duration) && lecteur.duration > 0 && !silencieux() ? lecteur.duration : 1 + n * 0.75;
    var debut = Math.min(1.4, duree * 0.3), pas = (duree * 0.97 - debut) / n, i = 0;
    if (minuteurEpel) { clearTimeout(minuteurEpel); }
    function suivante() {
      for (var k = 0; k < n; k++) { lettres[k].className = k === i ? "lu" : ""; }
      i++;
      minuteurEpel = setTimeout(i <= n ? suivante : function () { for (var k = 0; k < n; k++) { lettres[k].className = ""; } }, pas * 1000);
    }
    minuteurEpel = setTimeout(suivante, debut * 1000);
  }
  $("at_fermer").onclick = function () {
    var jeu = atelier && atelier.jeu;
    fermerAtelier();
    if (jeu && jeu !== "mot" && jeu !== "etoiles") { repondreAtelier("on arrête"); }
  };

  function lire(nom) { try { return localStorage.getItem(nom); } catch (e) { return null; } }
  function ecrire(nom, valeur) { try { localStorage.setItem(nom, valeur); } catch (e) {} }
  function versionAppli() { try { return appli ? parseInt(appli.version(), 10) || 0 : 0; } catch (e) { return 0; } }

  try {
    var m = location.hash.match(/cle=([\w-]+)/);
    if (m) { cle = m[1]; }
    if (cle) { localStorage.setItem("jarvis_cle", cle); } else { cle = localStorage.getItem("jarvis_cle"); }
  } catch (e) { /* stockage refusé : la clé de l'adresse suffit */ }
  tablette = lire("jarvis_tablette") || "";
  if (!tablette) { tablette = "t" + Math.random().toString(36).slice(2, 12); ecrire("jarvis_tablette", tablette); }
  try { var r0 = JSON.parse(lire("jarvis_reglages") || "{}"); for (var k in reglages) { if (r0[k] !== undefined) { reglages[k] = r0[k]; } } } catch (e) {}

  // ----- Phrases d'attente (comme sur le PC) : si la reponse tarde, une phrase s'affiche et se dit, puis des relances
  var minPatience = null, nPatience = 0, parlePatience = false, entenduDernier = "";
  var PATIENCE_TAB = ["Je m'en occupe.", "C'est parti.", "Je regarde \u00e7a.", "Une petite seconde.", "Laisse-moi voir."];
  var PATIENCE_SUITE_TAB = ["\u00c7a prend un peu plus de temps que d'habitude.", "Je suis toujours dessus, merci de patienter.", "Encore un petit instant, j'y suis presque."];
  function phrasePatience() {
    var t = (entenduDernier || "").toLowerCase();
    if (/\b(cherche|recherche|trouve|actualit\u00e9s?|infos?|nouvelles|internet|prix)\b/.test(t)) { return "Je cherche sur Internet."; }
    if (/\b(traduis|traduire|corrige|corriger|r\u00e9sume|r\u00e9sumer|r\u00e9dige|r\u00e9diger|\u00e9cris|\u00e9crire)\b/.test(t)) { return "Je m'y mets."; }
    return PATIENCE_TAB[Math.floor(Math.random() * PATIENCE_TAB.length)];
  }
  function arreterPatience() {
    if (minPatience) { clearTimeout(minPatience); minPatience = null; }
    if (parlePatience) { parlePatience = false; try { window.speechSynthesis.cancel(); } catch (e) {} }
    nPatience = 0;
  }
  function suivantePatience(delai) {
    minPatience = setTimeout(function () {
      minPatience = null;
      if (mode !== "reflechit") { return; }
      if (!liaisonSure()) {                      // 2.24 : le PC n'a pas encore donné signe de vie pour cette demande :
        etat.textContent = "Je vérifie la liaison avec le PC…";     // ni phrase ni voix de patience, on attend la vérification
        return suivantePatience(1000);
      }
      var texte = nPatience === 0 ? phrasePatience() : PATIENCE_SUITE_TAB[nPatience - 1];
      etat.textContent = texte;
      if (!silencieux() && !document.hidden) {   // page cachée ou téléphone verrouillé : pas de voix qui partirait au retour
        try {
          var u = new SpeechSynthesisUtterance(texte);
          u.lang = "fr-FR"; u.volume = Math.max(0, Math.min(1, reglages.volume / 100));
          window.speechSynthesis.speak(u); parlePatience = true;
        } catch (e) {}
      }
      nPatience++;
      if (nPatience <= PATIENCE_SUITE_TAB.length) { suivantePatience(10000); }
    }, delai);
  }
  function mettre(nouveau) {
    if (nouveau === "reflechit" && mode !== "reflechit") { arreterPatience(); suivantePatience(5000); }
    else if (nouveau !== "reflechit") { arreterPatience(); }
    if (nouveau === "ecoute" && mode !== "ecoute") {          // réveil : une onde part du cœur et s'efface au bord, comme sur le PC
      var o = $("onde_reveil");
      if (o) { o.className = ""; void o.offsetWidth; o.className = "va"; }
    }
    if (nouveau !== "repond" && suivi) { toutAfficher(); }
    mode = nouveau;
    var c = document.body.className.replace(/\b(veille|ecoute|reflechit|repond)\b/g, "").replace(/\s+/g, " ").trim();
    document.body.className = (nouveau + " " + c).trim();
    etat.textContent = NOMS[nouveau];
    if (nouveau !== "ecoute") { rond.style.setProperty("--n", 0); }
    majVeille();
  }
  // Écoute permanente (dans l'application) : le micro reste ouvert tant que Jarvis attend, et il suffit de dire « Jarvis ».
  function peutVeiller() { return !!(appli && appli.ecouteVeille); }
  function majVeille() {
    if (!peutVeiller()) { return; }
    var voulue = !!(reglages.veille && !reglages.coupe && profil && !document.hidden && !rond.disabled);
    // une fenêtre ouverte (aide, réglages...) n'empêche plus d'appeler « Jarvis » : elle se ferme et il écoute
    var attentive = mode === "veille" && !essaiParle;
    try {
      if (!appli.attentif) { voulue = voulue && attentive; }       // ancienne application : le micro est coupé hors attente
      else if (attentive !== attentiveDite) { attentiveDite = attentive; appli.attentif(attentive); }
      if (appli.parole && (mode === "repond" && !essaiParle) !== paroleDite) { paroleDite = mode === "repond" && !essaiParle; appli.parole(paroleDite); }   // « Jarvis » lui coupe la parole
      if (voulue !== veilleDite) { veilleDite = voulue; appli.ecouteVeille(voulue); }
    } catch (e) {}
  }
  function classe(nom, oui) {
    var c = (" " + document.body.className + " ").replace(" " + nom + " ", " ").trim();
    document.body.className = oui ? (c + " " + nom).trim() : c;
  }
  function montrer(texte, genre) { bulle.textContent = texte; bulle.className = genre || ""; bulle.scrollTop = 0; }
  function natif() { return !!(appli && appli.ecouter); }      // l'application écoute elle-même, avec le micro de la tablette
  function peutEcouter() {
    return natif() || !!(window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  }
  function accueil() {
    var prenom = profil ? profil.prenom : "";
    montrer((prenom ? "Bonjour " + prenom + " ! " : "Bonjour ! ")
      + (peutVeiller() && reglages.veille ? (neuve ? "Dis « Jarvis », attends le bip, puis fais ta demande. Tu peux aussi toucher le rond."
          : "Dis « Jarvis », puis ta demande. Tu peux aussi appuyer sur le rond.")
        : peutEcouter() ? "Appuie sur le rond et parle-moi." : "Écris-moi ta question juste en dessous."), "calme");
    lancerIdees();
  }
  var cleRefusee = false;                        // 2.24 : la page est bloquée (clé absente ou révoquée)
  function bloquer(message) {
    cleRefusee = true;
    fermer();
    montrer(message, "erreur");
    rond.disabled = champ.disabled = $("envoi").disabled = true;
    if (appli && appli.oublier) {
      $("ouvrir").textContent = mots("Relier de nouveau la tablette");
      $("ouvrir").style.display = "inline-block";
      lienAttente = null;
      $("ouvrir").onclick = function () { try { appli.oublier(); } catch (e) {} };
    }
  }

  // ----- Panneaux
  function ouvrir(id) {
    var p = voile.querySelectorAll(".panneau");
    for (var i = 0; i < p.length; i++) { p[i].className = "panneau" + (p[i].id === id ? " ouvert" : ""); }
    voile.className = "ouvert";
    majVeille();
    if (compteur && id !== "p_code") { clearInterval(compteur); compteur = null; }
  }
  function fermer() { voile.className = ""; if (compteur) { clearInterval(compteur); compteur = null; } majVeille(); }
  function message(texte, ensuite) { $("texte_message").textContent = mots(texte); apresMessage = ensuite || null; ouvrir("p_message"); }
  $("b_message_ok").onclick = function () { var f = apresMessage; apresMessage = null; if (f) { f(); } else { fermer(); } };

  var echecsLiaison = 0;
  function liaison(ok) {      // deux \u00e9checs de suite : la banni\u00e8re \u00ab Jarvis ne r\u00e9pond pas \u00bb ; le premier succ\u00e8s la retire
    echecsLiaison = ok ? 0 : echecsLiaison + 1;
    if (ok) { contact = Date.now(); }
    var b = document.getElementById("hors");
    var afficher = echecsLiaison >= 2 ? "block" : "none";
    if (b && b.style.display !== afficher) { b.style.display = afficher; ajuster(); }
  }
  // 2.24 : ce que le PC a répondu. 403 veut dire « clé refusée » pour le serveur historique, mais peut aussi venir d'une
  // fonction ou d'un profil refusés : c'est refuse() qui tranche, avec /etat. Une réponse illisible (502, page d'erreur)
  // est un incident passager, pas un PC injoignable.
  var INCIDENT = "Jarvis a eu un souci passager sur le PC. Réessaie dans un instant.";
  function lireReponse(r) {
    if (r.status === 403) {
      return r.json().then(function (d) { return { refus: true, detail: d && typeof d === "object" ? d : null }; },
                           function () { return { refus: true }; });
    }
    return r.json().then(function (d) { return d === null || d === undefined ? { incident: r.status, erreur: INCIDENT } : d; },
                         function () { return { incident: r.status || 1, erreur: INCIDENT }; });
  }
  function api(chemin, corps, suite) {
    var entetes = { "X-Jarvis-Cle": cle || "", "X-Jarvis-Tablette": tablette, "X-Jarvis-Appareil": telephone ? "telephone" : "tablette" };
    if (jeton) { entetes["X-Jarvis-Profil"] = jeton; }
    var options = { headers: entetes };
    if (corps !== null) { options.method = "POST"; entetes["Content-Type"] = "application/json"; options.body = JSON.stringify(corps); }
    fetch(chemin, options).then(function (r) { liaison(true); return lireReponse(r); })
      .then(suite).catch(function () { liaison(false); suite(null); });
  }

  // ----- 2.24 : le PC est-il joignable ? Une vérification légère, en lecture seule (/etat, avec la clé comme le reste),
  // bornée dans le temps. Avant la première phrase de patience, puis de temps en temps tant que Jarvis réfléchit.
  // Une vraie demande lente (reconnaissance, longue réponse) n'a aucune limite de durée : seul le silence du PC compte.
  var SONDE_MS = 5000, GARDE_MS = 15000, DOUTE_MS = 30000, contact = 0, garde = null, demandeVue = "", enPanne = false;
  var ctrlDemande = null;
  function entetesBase() {
    var e = { "X-Jarvis-Cle": cle || "", "X-Jarvis-Tablette": tablette, "X-Jarvis-Appareil": telephone ? "telephone" : "tablette" };
    if (jeton) { e["X-Jarvis-Profil"] = jeton; }
    return e;
  }
  // suite("ok") : le PC répond ; "refus" : /etat refuse la clé (la vraie révocation) ; "incident" : il répond mal ;
  // "injoignable" : rien dans le délai, ou le réseau a échoué.
  function sonder(suite) {
    var fini = false, ctrl = null, borne = null, options = { headers: entetesBase(), cache: "no-store" };
    try { if (window.AbortController) { ctrl = new AbortController(); options.signal = ctrl.signal; } } catch (e) { ctrl = null; }
    function finir(etatPC) { if (fini) { return; } fini = true; if (borne) { clearTimeout(borne); } suite(etatPC); }
    borne = setTimeout(function () {
      if (fini) { return; }
      try { if (ctrl) { ctrl.abort(); } } catch (e) {}
      liaison(false); finir("injoignable");
    }, SONDE_MS);
    try {
      fetch("/etat", options).then(function (r) {
        if (fini) { return; }
        liaison(true);
        if (r.status === 403) { return finir("refus"); }
        if (!r.ok) { return finir("incident"); }
        return r.json().then(function (d) { finir(d && d.ok ? "ok" : "incident"); }, function () { finir("incident"); });
      }).catch(function () { if (!fini) { liaison(false); } finir("injoignable"); });
    } catch (e) { liaison(false); finir("injoignable"); }
  }
  function liaisonSure() {        // le PC a répondu depuis le départ de cette demande, il y a peu
    if (!garde || garde.tour !== tour) { return true; }
    return contact >= garde.depuis && Date.now() - contact < GARDE_MS + SONDE_MS;
  }
  function arreterGarde() {
    if (garde && garde.minut) { clearTimeout(garde.minut); }
    garde = null;
  }
  function surveillerLiaison(ceTour, delai) {
    arreterGarde();
    var g = garde = { tour: ceTour, depuis: Date.now(), echecs: 0, minut: null };
    function plan(attente) {
      g.minut = setTimeout(function () {
        g.minut = null;
        if (garde !== g || tour !== g.tour || mode !== "reflechit") { return; }
        if (contact >= g.depuis && Date.now() - contact < GARDE_MS - 1000) { return plan(GARDE_MS); }   // il vient de répondre
        sonder(function (etatPC) {
          if (garde !== g || tour !== g.tour || mode !== "reflechit") { return; }
          if (etatPC === "refus") { return revoque(); }
          if (etatPC === "injoignable") {           // deux silences de suite : coupure (le second essai part aussitôt)
            g.echecs++;
            return g.echecs >= 2 ? coupure() : plan(400);
          }
          g.echecs = 0;                             // "ok" ou "incident" : le PC est là, la demande suit son cours
          plan(GARDE_MS);
        });
      }, attente);
    }
    plan(delai);
  }
  function coupure() {            // le PC ne répond plus : la demande est abandonnée ici, jamais renvoyée toute seule
    var vu = demandeVue;
    arreterGarde();
    tour++;
    if (ctrlDemande) { try { ctrlDemande.abort(); } catch (e) {} ctrlDemande = null; }
    horsLigne(vu);
  }
  function montrerEntendu(vu) {   // les mots de CETTE demande avec l'erreur, s'ils sont connus ; sinon rien (jamais une ancienne)
    entendu.textContent = vu ? "« " + vu + " »" : "";
    entendu.className = vu ? "vu" : "";
  }
  function texteDe(corps, type) {
    if (type !== "application/json") { return ""; }
    try { var t = JSON.parse(corps).texte; return typeof t === "string" ? t : ""; } catch (e) { return ""; }
  }
  var repriseEnCours = false;
  function verifierReprise() {    // réseau revenu, page de nouveau visible : le PC répond-il ? Rien n'est renvoyé.
    if (!enPanne || !serveur || repriseEnCours || mode !== "veille") { return; }
    repriseEnCours = true;
    sonder(function (etatPC) {
      repriseEnCours = false;
      if (etatPC === "refus") { return revoque(); }
      if (etatPC !== "ok" || !enPanne || mode !== "veille" || voile.className === "ouvert") { return; }
      enPanne = false;
      $("ouvrir").style.display = "none";
      montrerEntendu("");
      montrer("Jarvis répond de nouveau. Tu peux refaire ta demande.", "calme");
    });
  }
  window.addEventListener("online", function () { setTimeout(verifierReprise, 800); });

  // ----- Couleurs et réglages
  function peindre(couleurs, palette, apercu) {    // apercu : on essaie des couleurs, rien n'est encore gardé
    for (var i = 0; i < 3; i++) { document.body.style.setProperty("--p" + (i + 1), couleurs[i]); }
    classe("paillettes", palette === "paillettes");
    var h = "";
    for (var j = 0; j < 3; j++) { h += '<i style="background:' + couleurs[j] + '"></i>'; }
    $("r_pastilles").innerHTML = h;
    if (!apercu) {                               // le widget de l'écran d'accueil prend les couleurs du profil (application 1.15)
      try { if (appli && appli.couleurs) { appli.couleurs(couleurs[0], couleurs[1], couleurs[2]); } } catch (e) {}
    }
  }
  function appliquer() {
    classe("nuit", reglages.nuit);
    classe("microcoupe", reglages.coupe);
    $("micro").setAttribute("aria-label", reglages.coupe ? "Rallumer le micro" : "Couper le micro");
    $("r_nuitauto").className = "ligne nav" + (reglages.nuitAuto ? " actif" : "");
    lecteur.volume = Math.max(0, Math.min(1, reglages.volume / 100));
    $("r_volume").value = reglages.volume;
    $("r_muet").className = "ligne" + (reglages.muet ? " actif" : "");
    $("r_nuit").className = "ligne" + (reglages.nuit ? " actif" : "");
    $("r_veille").className = "ligne" + (reglages.veille ? " actif" : "");
    $("r_veille").style.display = peutVeiller() ? "" : "none";
    majVeille();
    try { if (neuve) { appli.reglerSons(reglages.volume, silencieux()); } } catch (e) {}     // les bips suivent le volume ; aucun en mode silencieux ou nuit
    if (silencieux()) { cacherRelire(); }         // 2.24 : silence ou nuit, pas de bouton pour faire parler Jarvis
    ecrire("jarvis_reglages", JSON.stringify(reglages));
  }
  function silencieux() { return reglages.muet || reglages.nuit; }

  // ----- Profils
  function trouver(id) {
    var liste = serveur ? serveur.profils : [];
    for (var i = 0; i < liste.length; i++) { if (liste[i].id === id) { return liste[i]; } }
    return null;
  }
  function entrerDans(p, j, discret) {
    profil = p; jeton = j;
    for (var i = 0; i < serveur.profils.length; i++) { if (serveur.profils[i].id === p.id) { serveur.profils[i] = p; } }
    ecrire("jarvis_profil", p.id);
    ecrire("jarvis_jeton", p.enfant ? "" : j);        // un adulte retrouve son profil à la prochaine ouverture, sans retaper son code
    peindre(p.couleurs, p.palette);
    $("qui").textContent = p.prenom || "Jarvis";
    $("qui").style.visibility = $("roue").style.visibility = $("micro").style.visibility = "visible";
    $("propose").style.display = "none";
    rond.disabled = champ.disabled = $("envoi").disabled = false;
    fermer();
    fermerAtelier();
    majVeille();
    batterie();
    window.jarvisNote("");                        // les minuteurs de la tablette et les rappels de ce profil
    if (reprise) { var r = reprise; reprise = null; return envoyer(r.corps, r.type); }
    if (!discret) { entendu.textContent = ""; accueil(); }
  }
  function choisir(p) {
    if (!p) { return listeProfils(false); }
    if (p.enfant) {
      return api("/profil", { id: p.id }, function (d) {
        if (d && d.jeton) { entrerDans(d.profil, d.jeton); } else if (d && d.refus) { refuse(); }
        else if (d && d.erreur) { message(d.erreur, function () { listeProfils(true); }); } else { horsLigne(); }
      });
    }
    profilCode = p; ancienCode = null;
    api("/profil", { id: p.id }, function (d) {
      if (!d) { return horsLigne(); }
      if (d.refus) { return refuse(); }
      if (d.jeton) { return entrerDans(d.profil, d.jeton); }       // son profil était resté ouvert sur cette tablette
      if (d.creer) { return clavier("creer1"); }
      if (d.erreur) { return message(d.erreur, function () { listeProfils(!profil); }); }
      clavier("entrer", "", d.attente);
    });
  }
  function listeProfils(oblige) {
    var boite = $("liste_profils");
    boite.innerHTML = "";
    serveur.profils.forEach(function (p) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "ligne" + (profil && profil.id === p.id ? " choisi" : "");
      var pastilles = '<span class="pastilles">';
      for (var i = 0; i < 3; i++) { pastilles += '<i style="background:' + p.couleurs[i] + '"></i>'; }
      b.innerHTML = pastilles + "</span><span></span><span class='droite'></span>";
      b.children[1].textContent = p.prenom || "Jarvis";
      b.children[2].textContent = p.enfant ? "" : "code";
      b.onclick = function () { choisir(p); };
      boite.appendChild(b);
    });
    $("b_profils_fermer").style.display = oblige ? "none" : "";
    ouvrir("p_profils");
  }
  $("b_profils_fermer").onclick = fermer;
  $("qui").onclick = function () { seTaire(); listeProfils(false); };

  // ----- Code à 4 chiffres
  function points() {
    var p = $("points").children;
    for (var i = 0; i < 4; i++) { p[i].className = i < saisie.length ? "mis" : ""; }
  }
  function attendre(secondes) {
    var fin = Date.now() + secondes * 1000, boutons = $("touches").querySelectorAll("button");
    function tic() {
      var reste = Math.ceil((fin - Date.now()) / 1000), i;
      for (i = 0; i < boutons.length; i++) { boutons[i].disabled = reste > 0; }
      if (reste > 0) { $("msg_code").textContent = "Trop de codes faux. Réessaie dans " + reste + " s."; return; }
      clearInterval(compteur); compteur = null; $("msg_code").textContent = "";
    }
    if (compteur) { clearInterval(compteur); }
    compteur = setInterval(tic, 500); tic();
  }
  function clavier(etape, texte, attente) {
    etapeCode = etape; saisie = ""; points();
    var nom = profilCode.prenom || "";
    $("titre_code").textContent = etape === "entrer" ? "Code de " + nom : etape === "ancien" ? "Ton code actuel"
      : etape === "creer1" ? "Choisis ton code à 4 chiffres" : "Encore une fois, pour être sûr";
    $("msg_code").textContent = mots(texte || "");
    $("b_autre").textContent = profil && etape !== "entrer" ? "Annuler" : "Changer de profil";
    ouvrir("p_code");
    var boutons = $("touches").querySelectorAll("button");
    for (var i = 0; i < boutons.length; i++) { boutons[i].disabled = false; }
    if (attente) { attendre(attente); }
  }
  function codeComplet() {
    var code = saisie;
    if (etapeCode === "entrer") {
      return api("/profil", { id: profilCode.id, code: code }, function (d) {
        if (!d) { return horsLigne(); }
        if (d.refus) { return refuse(); }
        if (d.jeton) { return entrerDans(d.profil, d.jeton); }
        clavier("entrer", d.erreur || "", d.attente);
      });
    }
    if (etapeCode === "ancien") { ancienCode = code; return clavier("creer1"); }
    if (etapeCode === "creer1") { premierCode = code; return clavier("creer2"); }
    if (code !== premierCode) { return clavier("creer1", "Les deux codes ne sont pas pareils. Recommence."); }
    var corps = { id: profilCode.id, code: code };
    if (ancienCode !== null) { corps.ancien = ancienCode; }
    api("/code", corps, function (d) {
      if (!d) { return horsLigne(); }
      if (d.refus) { return refuse(); }
      if (d.jeton) { entrerDans(d.profil, d.jeton); return message("Ton code est enregistré."); }
      if (ancienCode !== null && !d.attente) { ancienCode = null; return clavier("ancien", d.erreur || ""); }
      message(d.erreur || "Je n'ai pas pu enregistrer ce code.", function () { if (profil) { fermer(); } else { listeProfils(true); } });
    });
  }
  (function () {
    var noms = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "Effacer", "0", ""];
    noms.forEach(function (n) {
      var b = document.createElement("button");
      b.type = "button"; b.textContent = n;
      if (n === "Effacer") { b.className = "sobre"; }
      if (n === "") { b.style.visibility = "hidden"; }
      b.onclick = function () {
        if (n === "Effacer") { saisie = saisie.slice(0, -1); return points(); }
        if (saisie.length >= 4) { return; }
        saisie += n; points();
        if (saisie.length === 4) { setTimeout(codeComplet, 120); }
      };
      $("touches").appendChild(b);
    });
  })();
  $("b_autre").onclick = function () { if (profil && etapeCode !== "entrer") { fermer(); } else { listeProfils(!profil); } };

  // ----- La roue des réglages
  function majDisponible() { return appli && serveur && serveur.apk > versionAppli(); }
  function roue() {
    seTaire();
    $("r_profil_nom").textContent = profil.prenom || "Jarvis";
    $("r_code").style.display = profil.enfant ? "none" : "";
    $("r_signaler").style.display = $("r_idee").style.display = $("r_partage").style.display = $("r_effacer").style.display = profil.enfant ? "none" : "";     // les retours sont réservés aux adultes
    $("r_maj").style.display = $("r_desinstaller").style.display = appli ? "" : "none";
    $("r_installer").style.display = !appli && (serveur.apk && /Android/i.test(navigator.userAgent) || ios && !surAccueil()) ? "" : "none";
    $("r_installer_nom").textContent = ios ? "Mettre Jarvis sur l'écran d'accueil" : "Installer l'application";
    $("r_maj_etat").textContent = majDisponible() ? (serveur.apk_nom ? "Installer la version " + serveur.apk_nom : "Installer la nouvelle version") : "Rechercher";
    appliquer();
    ouvrir("p_reglages");
  }
  $("roue").onclick = roue;
  $("r_fermer").onclick = fermer;
  $("r_profil").onclick = function () { listeProfils(false); };
  $("r_volume").oninput = $("r_volume").onchange = function () { reglages.volume = parseInt(this.value, 10) || 0; appliquer(); };
  $("r_muet").onclick = function () { reglages.muet = !reglages.muet; appliquer(); };
  $("r_nuit").onclick = function () { reglages.nuit = !reglages.nuit; appliquer(); };
  $("r_veille").onclick = function () { reglages.veille = !reglages.veille; appliquer(); };
  $("micro").onclick = function () {
    reglages.coupe = !reglages.coupe;
    if (reglages.coupe && mode === "ecoute") { try { appli.arreterEcoute(false); } catch (e) {} mettre("veille"); }
    appliquer();
    api("/note", { texte: reglages.coupe ? "micro coupé avec le bouton" : "micro rallumé avec le bouton" }, function () {});
    if (mode === "veille") { montrer(reglages.coupe ? "Micro coupé. Je n'écoute plus, même si tu dis Jarvis." : "Micro rallumé.", "calme"); }
  };
  // ----- Signaler un probleme, proposer une amelioration (adultes), sante de Jarvis, reglages d'origine
  var genreEnvoi = "probleme";
  function ouvrirEnvoi(genre) {
    genreEnvoi = genre;
    $("titre_envoi").textContent = genre === "idee" ? "Proposer une am\u00e9lioration" : "Signaler un probl\u00e8me";
    $("texte_envoi").value = ""; $("etat_envoi").textContent = ""; $("b_envoi_ok").disabled = false;
    ouvrir("p_envoi");
  }
  $("r_signaler").onclick = function () { ouvrirEnvoi("probleme"); };
  $("r_idee").onclick = function () { ouvrirEnvoi("idee"); };
  $("b_envoi_retour").onclick = function () { ouvrir("p_reglages"); };
  $("b_envoi_ok").onclick = function () {
    var t = $("texte_envoi").value.replace(/\s+/g, " ").trim();
    if (t.length < 5) { $("etat_envoi").textContent = "\u00c9cris au moins quelques mots."; return; }
    $("b_envoi_ok").disabled = true; $("etat_envoi").textContent = "Envoi\u2026";
    api("/message", { genre: genreEnvoi, texte: t }, function (d) {
      if (d && d.ok) { $("etat_envoi").textContent = "Merci, c'est envoy\u00e9."; $("texte_envoi").value = ""; return; }
      $("b_envoi_ok").disabled = false;
      $("etat_envoi").textContent = d && d.erreur ? d.erreur : "Je n'ai pas r\u00e9ussi \u00e0 l'envoyer. R\u00e9essaie plus tard.";
    });
  };
  var COULEURS_SANTE = { ok: "#3ecf8e", attention: "#ffa53a", erreur: "#ff5a4f", inconnu: "#9fb4c8" };
  function ligneSante(nom, etat, detail) {
    var l = document.createElement("div"); l.className = "ligne";
    var p = document.createElement("span");
    p.style.cssText = "display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:12px;flex:none;background:" + (COULEURS_SANTE[etat] || COULEURS_SANTE.inconnu);
    var t = document.createElement("span"); t.className = "lib"; t.textContent = nom + " : " + detail;
    l.appendChild(p); l.appendChild(t);
    return l;
  }
  function verifierSante() {
    var liste = $("liste_sante"); liste.textContent = "Je v\u00e9rifie\u2026";
    var debut = Date.now();
    api("/note", { texte: "" }, function (r) {
      var ping = Date.now() - debut;
      if (!r || r.refus || !r.ok) {
        liste.textContent = "";
        liste.appendChild(ligneSante("Liaison avec le PC", "erreur", "pas de r\u00e9ponse (le PC est-il allum\u00e9, sur le m\u00eame Wi-Fi ?)"));
        return;
      }
      api("/sante", {}, function (d) {
        liste.textContent = "";
        liste.appendChild(ligneSante("Liaison avec le PC", ping > 2500 ? "attention" : "ok", ping > 2500 ? "lente (" + ping + " ms)" : "bonne (" + ping + " ms)"));
        var l = d && d.liste ? d.liste : [];
        for (var i = 0; i < l.length; i++) { liste.appendChild(ligneSante(l[i][0], l[i][1], l[i][2])); }
        liste.appendChild(ligneSante(mots("Micro de la tablette"), reglages.coupe ? "attention" : "ok", reglages.coupe ? "coup\u00e9 avec le bouton" : "ouvert"));
        if (typeof pileVue === "number" && pileVue >= 0) { liste.appendChild(ligneSante("Batterie", pileVue <= 15 ? "attention" : "ok", pileVue + " %")); }
        if (appli) { liste.appendChild(ligneSante("Application", majDisponible() ? "attention" : "ok", majDisponible() ? "une nouvelle version est disponible (r\u00e9glages, Mise \u00e0 jour)" : "\u00e0 jour")); }
      });
    });
  }
  $("r_sante").onclick = function () { ouvrir("p_sante"); verifierSante(); };
  $("b_sante_relance").onclick = verifierSante;
  $("b_sante_retour").onclick = function () { ouvrir("p_reglages"); };
  // ----- Micro coupe la nuit, niveau des rapports, effacement des donnees
  var etaitNuit = null;
  function estNuit() { var h = new Date().getHours(); return h >= 22 || h < 7; }
  function couperMicro(oui, auto) {
    reglages.coupe = oui; reglages.autoCoupe = oui && auto;
    if (oui && mode === "ecoute") { try { appli.arreterEcoute(false); } catch (e) {} mettre("veille"); }
    appliquer();
    api("/note", { texte: oui ? "micro coup\u00e9 pour la nuit" : "micro rallum\u00e9 au matin" }, function () {});
  }
  function majNuitAuto() {
    var nuit = estNuit(), avant = etaitNuit;
    etaitNuit = nuit;
    if (!reglages.nuitAuto) { if (reglages.autoCoupe) { couperMicro(false, false); } return; }
    if (nuit && avant === false && !reglages.coupe) { couperMicro(true, true); }
    else if (!nuit && reglages.autoCoupe) { couperMicro(false, false); }
  }
  $("r_nuitauto").onclick = function () {
    reglages.nuitAuto = !reglages.nuitAuto;
    if (reglages.nuitAuto && estNuit() && !reglages.coupe) { couperMicro(true, true); }
    else if (!reglages.nuitAuto && reglages.autoCoupe) { couperMicro(false, false); }
    else { appliquer(); }
    etaitNuit = estNuit();
  };
  setInterval(majNuitAuto, 30000);
  var NIVEAUX_RAPPORT = ["aucun", "technique", "complet"];
  function marquerNiveau(n) { for (var i = 0; i < 3; i++) { $("n_" + NIVEAUX_RAPPORT[i]).className = "ligne" + (NIVEAUX_RAPPORT[i] === n ? " actif" : ""); } }
  $("r_partage").onclick = function () {
    ouvrir("p_partage"); $("etat_partage").textContent = "";
    api("/partage", {}, function (d) {
      if (d && d.niveau) { marquerNiveau(d.niveau); } else { $("etat_partage").textContent = d && d.erreur ? d.erreur : "Jarvis ne r\u00e9pond pas."; }
    });
  };
  NIVEAUX_RAPPORT.forEach(function (n) {
    $("n_" + n).onclick = function () {
      api("/partage", { niveau: n }, function (d) {
        if (d && d.niveau) { marquerNiveau(d.niveau); $("etat_partage").textContent = "C'est not\u00e9."; }
        else { $("etat_partage").textContent = d && d.erreur ? d.erreur : "Jarvis ne r\u00e9pond pas."; }
      });
    };
  });
  $("b_partage_retour").onclick = function () { ouvrir("p_reglages"); };
  $("r_effacer").onclick = function () { $("etat_effacer").textContent = ""; $("b_effacer_oui").disabled = false; ouvrir("p_effacer"); };
  $("b_effacer_non").onclick = function () { ouvrir("p_reglages"); };
  $("b_effacer_oui").onclick = function () {
    $("b_effacer_oui").disabled = true; $("etat_effacer").textContent = "Effacement\u2026";
    api("/effacer", {}, function (d) {
      if (d && d.ok) { $("etat_effacer").textContent = "C'est effac\u00e9."; return; }
      $("b_effacer_oui").disabled = false;
      $("etat_effacer").textContent = d && d.erreur ? d.erreur : "Pas r\u00e9ussi : le PC n'a pas pu joindre le d\u00e9p\u00f4t. R\u00e9essaie plus tard.";
    });
  };
  $("r_defaut").onclick = function () { ouvrir("p_defaut"); };
  $("b_defaut_non").onclick = function () { ouvrir("p_reglages"); };
  $("b_defaut_oui").onclick = function () {
    reglages.volume = 100; reglages.muet = false; reglages.nuit = false; reglages.veille = true; reglages.coupe = false;
    appliquer();
    ouvrir("p_reglages");
  };
  $("r_nouvelle").onclick = function () {
    api("/nouvelle", {}, function (d) {
      fermer(); entendu.textContent = "";
      montrer(d && d.ok ? "C'est reparti de zéro. De quoi veux-tu parler ?" : "Je n'ai pas réussi, réessaie.", d && d.ok ? "calme" : "erreur");
    });
  };
  $("r_code").onclick = function () { profilCode = profil; ancienCode = null; clavier("ancien"); };
  // ----- L'aide : des exemples de phrases, par thème (en grand et plus simples sur le profil d'un enfant)
  function themesAide() {
    var enfant = !!(profil && profil.enfant);
    var autres = (serveur && serveur.profils || []).filter(function (p) { return profil && p.id !== profil.id; });
    var nom = autres.length ? autres[0].prenom : "Marie";        // un vrai prénom du foyer, pour l'exemple du message
    return enfant ? [
      ["Jouer et apprendre", ["On fait du calcul", "Les tables de 5", "On fait une dictée", "Devine l'animal", "On lit l'heure",
                              "Comment s'écrit papillon ?", "Combien j'ai d'étoiles ?", "Donne-moi mon défi du jour",
                              "Pose-moi une devinette", "On fait un quiz"]],
      ["Questions", ["Raconte-moi une histoire", "Pourquoi le ciel est bleu ?", "Dis-moi une blague", "Combien de pattes a une araignée ?",
                     "Pourquoi les chats ronronnent ?", "Quel est le plus grand animal du monde ?", "Raconte-moi un truc incroyable",
                     "Quelle heure est-il ?", "Quel temps fait-il ?", "C'est quand les vacances ?"]],
      [mots("La tablette"), ["Ouvre YouTube Kids", "Mets un minuteur de 10 minutes", "Combien de temps il reste ?"]],
      ["Parler à la famille", ["Dis à " + nom + " que je t'aime"]],
      ["Si tu n'as pas entendu", ["Répète"]]
    ] : [
      ["Questions", ["Quelle heure est-il ?", "Quel temps fera-t-il demain ?", "Combien font 15 fois 8 ?", "Convertis 3 miles en kilomètres",
                     "Quelle heure est-il à New York ?", "C'est quand le prochain jour férié ?", "C'est quand les vacances scolaires ?",
                     "Y a-t-il une alerte météo ?", "Raconte-moi une anecdote", "Explique-moi comment marche un arc-en-ciel"]],
      ["Cuisine", ["Donne-moi la recette des crêpes", "Suivant", "Minuteur pâtes 10 minutes", "Combien de temps il reste ?",
                   "Une idée de dîner rapide avec des courgettes", "Combien de grammes dans une cuillère à soupe de farine ?"]],
      ["Rappels et famille", ["Rappelle-moi dans 20 minutes de sortir le linge", "Dis à " + nom + " que je rentre tard",
                              "Qu'est-ce qu'on a demain ?", "Mets un réveil à 7 heures", "C'est quand mon prochain rendez-vous ?"]],
      [mots("La tablette"), ["Ouvre YouTube", "Cherche des vidéos de chats sur YouTube", "Montre-moi des images de dauphins",
                       "Cherche un restaurant italien sur Internet"]],
      ["Pendant une réponse", ["Jarvis (pour lui couper la parole)", "Répète"]]
    ];
  }
  // ----- Une idée de demande sous la bulle, qui change toute seule en veille (on la touche pour l'essayer)
  var ideeVue = -1, ideeTimer = null;
  function idees() {
    var liste = [];
    themesAide().forEach(function (t) {
      t[1].forEach(function (p) { if (!/^Jarvis \(|^Dis à |^Suivant$|^Répète$/.test(p)) { liste.push(p); } });
    });
    return liste;
  }
  function changerIdee() {
    var b = $("idee"), liste = idees();
    if (!b || !liste.length) { return; }
    if (mode !== "veille" || document.activeElement === champ || champ.value) { return; }
    b.className = "on cache";
    setTimeout(function () {
      var i = Math.floor(Math.random() * liste.length);
      if (i === ideeVue) { i = (i + 1) % liste.length; }
      ideeVue = i;
      b.innerHTML = "";
      b.appendChild(document.createTextNode("Essaie : "));
      b.appendChild(element("b", "", "« " + liste[i] + " »"));
      b.dataset.phrase = liste[i];
      champ.placeholder = "Ou écris ici… par exemple : " + liste[(i + 7) % liste.length];
      b.className = "on";
    }, 450);
  }
  function lancerIdees() {
    var b = $("idee");
    if (!b || ideeTimer) { return; }
    b.onclick = function () {                     // comme une phrase de l'aide : Jarvis la reçoit comme si on l'avait dite
      var phrase = b.dataset.phrase;
      if (!phrase) { return; }
      debloquer(); seTaire(); entendu.textContent = "";
      montrer(phrase, "demande");
      envoyer(JSON.stringify({ texte: phrase }), "application/json");
    };
    changerIdee();
    ideeTimer = setInterval(changerIdee, 7000);
  }
  function aide() {
    var enfant = !!(profil && profil.enfant), boite = $("aide_liste");
    var themes = themesAide();
    boite.innerHTML = "";
    themes.forEach(function (t) {
      boite.appendChild(element("div", "aide_theme", t[0]));
      t[1].forEach(function (phrase) {
        var b = element("button", "aide_phrase", phrase); b.type = "button";
        if (/^Jarvis \(|^Dis à /.test(phrase)) { b.disabled = true; } else {      // un message laissé pour de vrai : seulement à la voix
          b.onclick = function () {                 // on touche une phrase : Jarvis la reçoit comme si on l'avait dite
            fermer(); debloquer(); seTaire(); entendu.textContent = "";
            montrer(phrase, "demande");
            envoyer(JSON.stringify({ texte: phrase }), "application/json");
          };
        }
        boite.appendChild(b);
      });
    });
    if (!peutVeiller()) {                          // dans un navigateur, le mot « Jarvis » n'est pas écouté : on touche le rond
      $("aide_intro").textContent = "Touche le rond et parle, ou touche une de ces phrases pour l'essayer.";
    }
    ouvrir("p_aide");
    $("p_aide").className = "panneau ouvert" + (enfant ? " grand" : "");
  }
  $("r_aide").onclick = aide;
  $("b_aide_ok").onclick = fermer;
  $("r_apropos").onclick = function () {
    var nomAppli = "";
    try { nomAppli = appli && appli.nom ? appli.nom() : ""; } catch (e) {}
    $("versions").textContent = "Jarvis " + (serveur.version || "") + (appli ? " — application " + (nomAppli || "n° " + versionAppli()) : " — dans le navigateur");
    ouvrir("p_apropos");
  };
  $("b_apropos_retour").onclick = roue;
  $("r_desinstaller").onclick = function () { try { appli.desinstaller(); } catch (e) {} };
  $("r_installer").onclick = function () { installer(); };
  $("b_icone_ok").onclick = function () { fermer(); if (!profil) { demarrer(); } };
  $("b_installer_retour").onclick = function () { fermer(); if (!profil) { demarrer(); } };
  $("r_maj").onclick = function () {
    if (majDisponible()) { $("r_maj_etat").textContent = "Téléchargement…"; try { appli.mettreAJour(); } catch (e) {} return; }
    $("r_maj_etat").textContent = "Recherche…";
    api("/etat", null, function (d) {
      if (d && d.ok) { serveur.apk = d.apk; serveur.apk_nom = d.apk_nom; serveur.version = d.version; }
      $("r_maj_etat").textContent = majDisponible() ? (serveur.apk_nom ? "Installer la version " + serveur.apk_nom : "Installer la nouvelle version") : d && d.ok ? "Tu as la dernière version" : "Jarvis ne répond pas";
      $("roue").className = majDisponible() ? "neuf" : "";
    });
  };
  window.jarvisMaj = function (texte) { $("r_maj_etat").textContent = texte; };
  setInterval(function () { if (serveur && profil && !document.hidden) { window.jarvisNote(""); } }, 60000);   // réglages et page à jour
  // Fluidité : on compte les images affichées pendant 4 secondes, réacteur en marche ; le résultat part au journal du PC.
  // Une tablette qui peine (moins de 40 images par seconde) passe en dessin allégé, et s'en souvient.
  if (lire("jarvis_leger") === "1") { classe("leger", true); }
  function mesurerFluidite(etiquette) {
    if (document.hidden || !window.requestAnimationFrame) { return; }
    var n = 0, t0 = 0, pire = 0, avant = 0;
    function image(t) {
      if (!t0) { t0 = avant = t; }
      n++; pire = Math.max(pire, t - avant); avant = t;
      if (t - t0 < 4000) { return requestAnimationFrame(image); }
      var ips = Math.round(n * 1000 / (t - t0));
      var leger = document.body.className.indexOf("leger") >= 0;
      if (ips < 40 && !leger) { classe("leger", true); ecrire("jarvis_leger", "1"); }
      api("/note", { texte: "fluidité (" + etiquette + ", " + mode + (leger ? ", allégé" : "") + ") : " + ips
        + " images/s, pire image " + Math.round(pire) + " ms, écran " + window.innerWidth + "x" + window.innerHeight
        + " x" + (window.devicePixelRatio || 1) }, function () {});
    }
    requestAnimationFrame(image);
  }
  setTimeout(function () { mesurerFluidite("veille"); }, 9000);
  window.jarvisNote = function (texte) {       // pour le journal du PC ; en retour, les réglages du micro et la version de la page
    api("/note", { texte: String(texte), pile: pileVue }, function (d) {
      if (!d || !d.ok) { return; }
      try { if (appli && appli.reglerMicro && d.micro) { appli.reglerMicro(JSON.stringify(d.micro)); } } catch (e) {}
      if (d.applis === 0) { envoyerApplis(); }    // le PC ne connaît plus les applications de cette tablette
      recevoirMinuteurs(d.minuteurs);
      if (d.page && serveur && serveur.page && d.page !== serveur.page && mode === "veille" && voile.className !== "ouvert") {
        location.reload();                        // la page a été améliorée sur le PC : la tablette la reprend toute seule
      }
    });
  };
  function installer() {
    if (ios) {                                   // pas d'application iPhone : Safari pose une icône sur l'écran d'accueil
      $("icone_safari").style.display = /CriOS|FxiOS|EdgiOS|OPiOS|GSA\//.test(navigator.userAgent) ? "" : "none";
      return ouvrir("p_icone");
    }
    $("lien_appli").href = "intent://relier?h=" + encodeURIComponent(location.host) + "&c=" + encodeURIComponent(cle)
      + "&e=" + encodeURIComponent(serveur.empreinte || "") + "#Intent;scheme=jarvis;package=" + serveur.paquet + ";end";
    ouvrir("p_installer");
  }

  // ----- Couleurs
  function plusProche(teinte) {
    function rvb(h) { h = String(h || "").replace("#", ""); return [0, 2, 4].map(function (i) { return parseInt(h.substr(i, 2), 16) || 0; }); }
    var a = rvb(teinte), meilleure = NUANCES[0], ecart = 1e9;
    NUANCES.forEach(function (c) {
      var b = rvb(c), d = Math.pow(a[0] - b[0], 2) + Math.pow(a[1] - b[1], 2) + Math.pow(a[2] - b[2], 2);
      if (d < ecart) { ecart = d; meilleure = c; }
    });
    return meilleure;
  }
  function nuanciers() {
    for (var n = 0; n < 3; n++) {
      (function (n) {
        var boite = $("n" + n);
        boite.innerHTML = "";
        var proche = plusProche(choix[n]);       // un thème peut avoir une teinte hors du nuancier : on entoure la plus proche
        NUANCES.forEach(function (c) {
          var b = document.createElement("button");
          b.type = "button"; b.style.background = c;
          b.className = proche === c ? "choisi" : "";
          b.onclick = function () { choix[n] = c; peindre(choix, "perso", true); nuanciers(); };
          boite.appendChild(b);
        });
      })(n);
    }
  }
  function garderCouleurs(corps) {
    api("/couleurs", corps, function (d) {
      if (d && d.ok) { profil.couleurs = d.couleurs; profil.palette = d.palette; peindre(d.couleurs, d.palette); return couleurs(); }
      peindre(profil.couleurs, profil.palette);
      message(d && d.erreur ? d.erreur : "Je n'ai pas réussi à garder ces couleurs.", couleurs);
    });
  }
  function couleurs() {
    var boite = $("liste_palettes");
    boite.innerHTML = "";
    var toutes = {}, nom0;
    for (nom0 in serveur.palettes) { toutes[nom0] = serveur.palettes[nom0]; }
    for (nom0 in (profil.gagnes || {})) { toutes[nom0] = profil.gagnes[nom0]; }      // les thèmes gagnés avec les étoiles
    Object.keys(toutes).forEach(function (nom) {
      var c = toutes[nom], b = document.createElement("button");
      b.type = "button";
      b.className = "ligne" + (profil.palette === nom ? " choisi" : "");
      b.innerHTML = '<span class="bande" style="background:linear-gradient(90deg,' + c[0] + ',' + c[1] + ',' + c[2] + ')"></span><span></span>';
      b.children[1].textContent = nom.charAt(0).toUpperCase() + nom.slice(1);
      b.onclick = function () { garderCouleurs({ palette: nom }); };
      boite.appendChild(b);
    });
    choix = profil.couleurs.slice();
    nuanciers();
    ouvrir("p_couleurs");
  }
  $("r_couleurs").onclick = couleurs;
  $("b_couleurs_ok").onclick = function () { garderCouleurs({ perso: choix }); };
  $("b_couleurs_retour").onclick = function () { peindre(profil.couleurs, profil.palette); roue(); };

  function reveillerSon() {                      // la mesure du micro (fin de phrase) : à ouvrir pendant l'appui, sinon Safari la laisse endormie
    if (natif() || !peutEcouter()) { return; }
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      if (AC) { ctx = ctx || new AC(); if (ctx.state !== "running") { ctx.resume(); } }
    } catch (e) {}
  }
  // Au premier appui, un son silencieux : la page a ensuite le droit de faire parler Jarvis
  function debloquer() {
    if (debloque) { return; }
    debloque = true;
    try { lecteur.src = "__SILENCE__"; var p = lecteur.play(); if (p && p.catch) { p.catch(function () {}); } } catch (e) {}
  }

  // ----- Ce que la tablette fait elle-même : ouvrir une application, lancer une recherche
  function agir() {
    var a = aFaire; aFaire = null;
    if (!a) { return; }
    if (a.type === "profil") { return a.id ? choisir(trouver(a.id)) : listeProfils(false); }     // « c'est Marie », « change de profil »
    if (a.type === "aide") { return aide(); }                     // « qu'est-ce que tu sais faire ? » : l'écran d'aide s'ouvre
    try {
      if (a.type === "appli" && appli) { appli.ouvrir(a.paquet); }
      else if (a.type === "lien" && appli) { appli.lien(a.url); }
    } catch (e) {}
  }
  function apresReponse() {     // Jarvis a fini de répondre : ce qu'il devait ouvrir s'ouvre ; s'il a posé une question, il écoute la réponse
    var question = questionEnAttente, action = aFaire;
    questionEnAttente = false;
    agir();
    if (!question || action) { return; }
    if (neuve && natif() && profil && mode === "veille" && voile.className !== "ouvert" && !document.hidden) { return ecouter("question"); }
    suiteFin = Date.now() + 20000;                 // ancienne application : 20 secondes pour répondre sans redire « Jarvis »
  }
  function fin() {
    toutAfficher();
    if (essaiParle) { essaiParle = false; setTimeout(majVeille, 400); }   // fin de la phrase d'essai : elle réécoute
    if (mode === "repond") { mettre("veille"); }
    apresReponse();
  }
  function toutAfficher() {                    // fin de la voix (ou voix coupée) : toute la réponse reste affichée
    if (suivi) { clearInterval(suivi); suivi = null; }
    if (texteComplet) { bulle.textContent = texteComplet; bulle.className = ""; texteComplet = ""; }
  }
  // La forme de la voix (son volume toutes les 50 ms), lue dans le fichier sans le jouer : l'anneau la suit pendant qu'il parle
  function enveloppe(octets, rappel) {
    try {
      var O = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      if (!O) { return; }
      new O(1, 22050, 22050).decodeAudioData(octets.buffer.slice(0), function (b) {
        var ch = b.getChannelData(0), pas = Math.max(1, Math.floor(b.sampleRate * 0.05)), env = [], haut = 0;
        for (var i = 0; i < ch.length; i += pas) {
          var s = 0, n = 0;
          for (var j = i; j < Math.min(ch.length, i + pas); j += 8) { s += ch[j] * ch[j]; n++; }
          var v = Math.sqrt(s / Math.max(1, n)); env.push(v); if (v > haut) { haut = v; }
        }
        rappel(env.map(function (v) { return haut ? Math.min(1, v / haut) : 0; }));
      }, function () {});
    } catch (e) {}
  }
  // La réponse s'écrit au fil de la voix, mot après mot, comme sur le PC
  function suivreVoix(texte, octets, avant, tout) {
    avant = avant || ""; tout = tout || texte;
    if (!fluiditeParole && texte.length > 60) { fluiditeParole = true; setTimeout(function () { mesurerFluidite("parole"); }, 400); }
    var env = null, deja = bulle.textContent === tout;     // déjà affichée en entier : on la laisse
    enveloppe(octets, function (e) { env = e; });
    if (!deja) { texteComplet = tout; bulle.textContent = avant; bulle.className = ""; }
    if (suivi) { clearInterval(suivi); }
    suivi = setInterval(function () {
      if (mode !== "repond") { return toutAfficher(); }
      var t = lecteur.currentTime || 0, d = lecteur.duration;
      if (!deja && d && isFinite(d)) {
        var k = Math.ceil(texte.length * Math.min(1, (t + 0.3) / (d * 0.9))), coupe = texte.indexOf(" ", k);
        var vu = avant + (coupe < 0 ? texte : texte.slice(0, coupe));
        if (bulle.textContent !== vu) { bulle.textContent = vu; bulle.scrollTop = bulle.scrollHeight; }
      }
      if (env) { rond.style.setProperty("--n", (env[Math.floor(t / 0.05)] || 0).toFixed(2)); }
    }, 60);
  }
  function questionPosee(texte) {       // Jarvis pose une question : pendant 20 secondes après sa voix, on lui répond sans redire « Jarvis »
    suiteFin = 0;
    questionEnAttente = /\?\s*$/.test(texte || "");
  }
  // ----- 2.24 : jamais de silence sans le dire. Si aucune voix n'a pu partir (lecture refusée au retour du verrouillage,
  // page cachée, synthèse absente ou muette), un bouton propose d'écouter la réponse : rien ne démarre tout seul,
  // et seulement hors mode silencieux ou nuit. Le bouton ne rejoue que la réponse de la demande en cours.
  var relire = null;
  function proposerRelire(texte, sonPC) {
    if (silencieux() || !texte || mode !== "repond") { return; }
    var son = !!(sonPC && adresseSon);
    if (!son && !window.speechSynthesis) { return; }   // rien à faire entendre : la réponse reste écrite en entier
    relire = { tour: tour, texte: texte, son: son };
    $("relire").style.display = "inline-block";
  }
  function cacherRelire() { relire = null; $("relire").style.display = "none"; }
  $("relire").onclick = function () {            // un appui : le navigateur accepte alors de jouer le son
    var r = relire;
    cacherRelire();
    if (!r || r.tour !== tour || silencieux() || mode !== "veille") { return; }
    debloque = true;
    mettre("repond");
    if (r.son && adresseSon) {                   // la voix du PC d'abord
      var repli = function () { if (mode === "repond") { lecteur.onerror = null; voixTablette(r.texte); } };
      lecteur.onended = fin;
      lecteur.onplaying = null;
      lecteur.onerror = repli;
      try {
        if (lecteur.src !== adresseSon) { lecteur.src = adresseSon; }
        try { lecteur.currentTime = 0; } catch (e) {}
        var p = lecteur.play();
        if (p && p.catch) { p.catch(repli); }
      } catch (e) { repli(); }
      return;
    }
    voixTablette(r.texte);
  };
  function repliVoix(texte, bloque) {           // la voix du PC n'a pas pu être jouée
    if (mode !== "repond") { return; }           // on lui a coupé la parole entre-temps : aucune autre voix
    if (bloque || document.hidden) { proposerRelire(texte, true); return fin(); }   // une autre voix serait bloquée, ou partirait plus tard
    voixTablette(texte, true);
  }
  function voixTablette(texte, sonPC) {
    toutAfficher();
    try {
      if (!window.speechSynthesis || document.hidden) { proposerRelire(texte, sonPC); return fin(); }
      var u = new SpeechSynthesisUtterance(texte), parti = false, fini = false, gardeVoix = null;
      var finir = function () { if (fini) { return; } fini = true; if (gardeVoix) { clearTimeout(gardeVoix); } fin(); };
      u.lang = "fr-FR"; u.volume = Math.max(0, Math.min(1, reglages.volume / 100));
      u.onstart = function () { parti = true; };
      u.onend = finir;
      u.onerror = function () { if (!parti) { proposerRelire(texte, sonPC); } finir(); };
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
      gardeVoix = setTimeout(function () {       // synthèse muette (aucune voix, ou bloquée) : on le dit au lieu d'attendre
        gardeVoix = null;
        if (parti || fini || window.speechSynthesis.speaking) { return; }
        proposerRelire(texte, sonPC);
        try { window.speechSynthesis.cancel(); } catch (e) {}
        finir();
      }, 4000);
    } catch (e) { proposerRelire(texte, sonPC); fin(); }
  }
  function dire(d) {
    cacherRelire();                               // 2.24 : une nouvelle parole remplace le bouton de la précédente
    if (silencieux()) { toutAfficher(); mettre("veille"); return setTimeout(apresReponse, 700); }
    mettre("repond");
    if (d.voix_attente) {                         // la voix arrive dès qu'elle est fabriquée
      var numero = d.voix_attente, parties = d.voix_parties || null;
      d.voix_attente = null; voixAttendue = numero;
      var essaisVoix = 0;
      var prendreVoix = function (v) {
        if (voixAttendue !== numero || mode !== "repond") { return; }
        if (!v && essaisVoix++ < 1) {             // 2.24 : la voix du PC d'abord ; un raté réseau, on la redemande une fois
          return setTimeout(function () { if (voixAttendue === numero && mode === "repond") { api("/voix", { id: numero, partie: 0 }, prendreVoix); } }, 700);
        }
        voixAttendue = null;
        if (!v || !v.voix) { d.voix = null; return dire(d); }
        if (!parties || parties.length < 2) { return jouer(v.voix, d.reponse, "", fin, d.reponse); }
        // longue réponse : la première phrase est dite tout de suite, la suite (fabriquée pendant ce temps) s'enchaîne
        jouer(v.voix, parties[0], "", function () {
          if (mode !== "repond") { return; }
          voixAttendue = numero;
          api("/voix", { id: numero, partie: 1 }, function (v2) {
            if (voixAttendue !== numero || mode !== "repond") { return; }
            voixAttendue = null;
            if (!v2 || !v2.voix) { return fin(); }
            jouer(v2.voix, parties[1], parties[0] + " ", fin, d.reponse);
          });
        }, d.reponse);
      };
      return api("/voix", { id: numero, partie: 0 }, prendreVoix);
    }
    if (!d.voix) { return voixTablette(d.a_dire || d.reponse); }
    jouer(d.voix, d.reponse, "", fin, d.reponse);
  }
  function jouer(voix64, texte, avant, ensuite, tout) {
    try {
      var brut = atob(voix64), octets = new Uint8Array(brut.length);
      for (var i = 0; i < brut.length; i++) { octets[i] = brut.charCodeAt(i); }
      if (adresseSon) { URL.revokeObjectURL(adresseSon); }
      adresseSon = URL.createObjectURL(new Blob([octets], { type: /^UklGR/.test(voix64) ? "audio/wav" : "audio/mpeg" }));
      lecteur.onended = ensuite;
      lecteur.onplaying = atelier && atelier.epeler ? function () { lecteur.onplaying = null; epeler(); } : null;
      lecteur.onerror = function () { toutAfficher(); repliVoix(tout, false); };
      lecteur.src = adresseSon;
      if (!atelier) { suivreVoix(texte, octets, avant, tout); }   // dans un atelier, le texte reste entier (les lettres s'allument déjà)
      var p = lecteur.play();
      // lecture refusée (NotAllowedError : pas d'appui depuis le retour du verrouillage) : le bouton, pas une autre voix
      if (p && p.catch) { p.catch(function (e) { if (mode !== "repond") { return; } toutAfficher(); repliVoix(tout, !!(e && e.name === "NotAllowedError")); }); }
    } catch (e) { toutAfficher(); repliVoix(tout, false); }
  }
  function annuler() {          // on touche le rond pendant que Jarvis réfléchit : la demande est abandonnée, sa réponse sera ignorée
    tour++;
    $("ouvrir").style.display = $("propose").style.display = "none";
    entendu.textContent = "";
    montrer("D'accord, j'arrête.", "calme");
    seTaire();
  }
  function seTaire() {
    toutAfficher();
    cacherRelire();
    aFaire = null; voixAttendue = null; questionEnAttente = false;
    try { lecteur.pause(); } catch (e) {}
    try { if (window.speechSynthesis) { window.speechSynthesis.cancel(); } } catch (e) {}
    mettre("veille");
  }

  function horsLigne(vu) {        // vu : les mots de la demande en cours, s'ils sont connus (2.24)
    fermer();
    arreterGarde();
    enPanne = true;
    montrer("Je n'arrive pas à joindre Jarvis. L'ordinateur est-il allumé ?", "erreur");
    montrerEntendu(vu);
    mettre("veille");
    $("ouvrir").textContent = "Que vérifier ?";
    $("ouvrir").style.display = "inline-block";
    $("ouvrir").onclick = function () { ouvrir("p_verifier"); };
  }
  $("b_verif_fermer").onclick = fermer;
  $("b_verif_encore").onclick = function () {
    if (!serveur) { return location.reload(); }
    fermer();
    montrerEntendu("");
    montrer("Je vérifie la liaison avec le PC…", "calme");
    sonder(function (etatPC) {     // lecture seule : rien n'est renvoyé, ni demande ni note
      if (etatPC === "refus") { return revoque(); }
      if (etatPC === "injoignable") { return horsLigne(); }
      enPanne = false;
      $("ouvrir").style.display = "none";
      if (etatPC !== "ok") { return montrer(INCIDENT, "erreur"); }
      montrer("Jarvis répond de nouveau. Tu peux refaire ta demande.", "calme");
    });
  };
  // La vraie révocation : /etat refuse la clé. Même message et même bouton « Relier de nouveau » qu'avant.
  function revoque() {
    arreterGarde();
    tour++;                                  // une réponse encore en route ne s'affichera pas
    if (mode === "reflechit") { mettre("veille"); }
    bloquer(mots("Cette tablette n'est plus reliée à Jarvis. Demande à un adulte de montrer le QR code de la tablette."));
  }
  // 2.24 : un 403 ailleurs que sur /etat n'est pas forcément une révocation (fonction ou profil refusés, session finie).
  // /etat tranche : refusé aussi, c'est la révocation ; joignable, la tablette reste reliée et utilisable.
  function refuse(d, vu) {
    arreterGarde();
    if (mode === "reflechit") { mettre("veille"); }
    var ceTour = tour, detail = d && d.detail ? d.detail : null;
    sonder(function (etatPC) {
      if (etatPC === "refus") { return revoque(); }
      if (ceTour !== tour) { return; }       // une autre demande est partie entre-temps
      if (etatPC === "injoignable") { return horsLigne(vu); }
      if (detail && detail.session === "finie" && serveur) {    // session expirée : on rouvre le profil, sans rien renvoyer
        jeton = null; ecrire("jarvis_jeton", "");
        return choisir(trouver(profil ? profil.id : serveur.defaut) || trouver(serveur.defaut));
      }
      var texte = detail && typeof detail.erreur === "string" && detail.erreur ? detail.erreur
        : etatPC === "ok" ? "Jarvis n'a pas accepté cette demande. La liaison avec Jarvis reste en place : réessaie, ou change de profil."
        : INCIDENT;
      if (!profil && serveur) { return message(texte, function () { listeProfils(true); }); }   // pas encore de profil : la liste
      montrerEntendu(vu);
      montrer(texte, "erreur");
    });
  }
  function proposer(id) {            // la voix d'un adulte du foyer a été reconnue : on lui propose son profil (avec son code)
    var p = id ? trouver(id) : null;
    if (p && profil && p.id !== profil.id) {
      $("propose").textContent = "C'est toi, " + p.prenom + " ? Passe sur ton profil";
      $("propose").style.display = "inline-block";
      $("propose").onclick = function () { seTaire(); choisir(p); };
    } else { $("propose").style.display = "none"; }
  }
  function recevoir(d) {
    $("ouvrir").style.display = "none";
    if (d && (d.reponse || d.entendu) && voile.className === "ouvert") { fermer(); }   // la réponse s'affiche devant une fenêtre restée ouverte
    enPanne = false;
    if (d && d.refus) { mettre("veille"); return refuse(d, demandeVue); }
    if (d && d.session === "finie") {             // le profil est resté trop longtemps sans rien demander
      mettre("veille"); jeton = null; ecrire("jarvis_jeton", ""); reprise = dernier;
      return choisir(trouver(profil ? profil.id : serveur.defaut) || trouver(serveur.defaut));
    }
    if (d && d.ecoute) { return ecouter(""); }    // on a seulement redit « Jarvis » après le bip : il écoute encore
    if (d.bascule && trouver(d.bascule.profil)) { entrerDans(trouver(d.bascule.profil), d.bascule.jeton, true); }
    if (d.entendu) { entenduDernier = d.entendu; demandeVue = d.entendu; }
    if (d.attente) {                              // comme sur le PC : la phrase comprise s'affiche, puis la réponse la remplace
      entendu.textContent = ""; entendu.className = "";
      montrer(d.entendu || "…", "demande");
      parEtapes = true;
      proposer(d.propose);
      mettre("reflechit");
      var ceTour = tour;
      if (!garde || garde.tour !== ceTour) { surveillerLiaison(ceTour, GARDE_MS); }   // coupure pendant la longue attente
      return api("/resultat", { id: d.attente }, function (r) {
        if (ceTour !== tour) { return; }          // abandonnée entre-temps
        if (r && r.refus) { return refuse(r, demandeVue); }
        if (!r) { return horsLigne(demandeVue); }
        recevoir(r);
      });
    }
    arreterGarde();
    entendu.className = "";
    entendu.textContent = d.entendu && mode === "reflechit" && bulle.className !== "demande" ? "« " + d.entendu + " »" : "";
    if (d.erreur || !d.reponse) {                 // 2.24 : les mots entendus restent affichés avec l'erreur
      montrerEntendu(d.entendu || demandeVue);
      montrer(d.erreur || "Je n'ai pas de réponse.", "erreur");
      return mettre("veille");
    }
    if ((d.voix || d.voix_attente) && !silencieux() && !d.atelier) {     // avec sa voix, la réponse s'écrira au fil des mots
      montrer("…", "calme"); texteComplet = d.reponse;                    // (si la voix manque, toute la réponse s'affiche)
    } else { montrer(d.reponse, ""); }
    questionPosee(d.reponse);
    if (d.suite) { questionEnAttente = true; }    // recette pas à pas : après chaque étape, il écoute « suivant » sans qu'on redise « Jarvis »
    if (d.atelier) { montrerAtelier(d.atelier); } else if (atelier) { fermerAtelier(); }   // une autre demande : la fenêtre se ferme
    recevoirMinuteurs(d.minuteurs);
    if (!parEtapes) { proposer(d.propose); }
    aFaire = d.code ? { type: "profil", id: d.code } : d.profils ? { type: "profil", id: null } : d.action || null;
    if (aFaire && aFaire.type === "lien" && !appli) {      // dans un navigateur : un bouton, qu'on touche pour ouvrir la page
      lienAttente = aFaire.url; aFaire = null;
      $("ouvrir").textContent = "Ouvrir la page";
      $("ouvrir").style.display = "inline-block";
      $("ouvrir").onclick = function () { window.open(lienAttente, "_blank"); };
    }
    dire(d);
  }
  function envoyer(corps, type) {
    dernier = { corps: corps, type: type };
    parEtapes = false;
    demandeVue = texteDe(corps, type);           // la demande en cours, et elle seule (une voix : ses mots arriveront du PC)
    enPanne = false;
    cacherRelire();
    // le PC n'a rien dit depuis un moment (ou vient d'échouer) : on vérifie tout de suite, en même temps que la demande
    var douteux = echecsLiaison > 0 || Date.now() - contact > DOUTE_MS;
    mettre("reflechit");
    var entetes = { "X-Jarvis-Cle": cle || "", "X-Jarvis-Tablette": tablette, "X-Jarvis-Appareil": telephone ? "telephone" : "tablette", "Content-Type": type, "X-Jarvis-Etapes": "1" };
    if (jeton) { entetes["X-Jarvis-Profil"] = jeton; }
    if (silencieux()) { entetes["X-Jarvis-Muet"] = "1"; }
    var ceTour = ++tour;
    surveillerLiaison(ceTour, douteux ? 0 : 3500);
    var options = { method: "POST", headers: entetes, body: corps }, ctrl = null;
    try { if (window.AbortController) { ctrl = new AbortController(); options.signal = ctrl.signal; } } catch (e) { ctrl = null; }
    ctrlDemande = ctrl;                          // seule une coupure constatée l'interrompt (aucune limite de durée)
    fetch("/demande", options)
      .then(function (r) { if (ctrlDemande === ctrl) { ctrlDemande = null; } liaison(true); return lireReponse(r); })
      .then(function (d) { if (ceTour === tour) { recevoir(d); } })
      .catch(function () { if (ceTour === tour) { liaison(false); horsLigne(demandeVue); } });
  }

  // ----- Écouter : on parle, et l'enregistrement s'arrête tout seul au silence -----
  function liberer() {
    if (minuterie) { clearInterval(minuterie); clearTimeout(minuterie); minuterie = null; }
    try { if (source) { source.disconnect(); } } catch (e) {}
    source = null;
    if (flux) { flux.getTracks().forEach(function (p) { p.stop(); }); flux = null; }     // le micro est rendu
  }
  function arreter() {
    if (natif()) {
      try { appli.arreterEcoute(mode === "ecoute"); } catch (e) {}
      if (mode !== "ecoute") { mettre("veille"); }
      return;
    }
    if (minuterie) { clearInterval(minuterie); clearTimeout(minuterie); minuterie = null; }
    if (rec && rec.state !== "inactive") { rec.stop(); } else { liberer(); if (mode === "ecoute") { mettre("veille"); } }
  }
  function finEcoute() {
    var type = (rec && rec.mimeType) || "audio/webm";
    var son = new Blob(morceaux, { type: type });
    liberer();
    if (mode !== "ecoute") { return; }
    if (son.size < 800) { montrer("Je n'ai rien entendu.", "erreur"); return mettre("veille"); }
    montrer("…", "calme");
    envoyer(son, /^audio\//.test(type) ? type : "audio/webm");
  }
  function surveiller() {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) { minuterie = setTimeout(arreter, 8000); return; }
    ctx = ctx || new AC();
    if (ctx.state !== "running") { ctx.resume(); }
    source = ctx.createMediaStreamSource(flux);
    var analyse = ctx.createAnalyser();
    analyse.fftSize = 1024;
    source.connect(analyse);
    var t = new Uint8Array(analyse.fftSize), debut = Date.now(), dernierSon = 0, parle = false, plancher = null;
    minuterie = setInterval(function () {
      analyse.getByteTimeDomainData(t);
      var s = 0;
      for (var i = 0; i < t.length; i++) { var v = (t[i] - 128) / 128; s += v * v; }
      var niveau = Math.sqrt(s / t.length), maintenant = Date.now();
      plancher = plancher === null || niveau < plancher ? niveau : plancher * 0.98 + niveau * 0.02;   // bruit de la pièce
      if (niveau > Math.max(0.035, plancher * 3)) { parle = true; dernierSon = maintenant; }
      rond.style.setProperty("--n", Math.min(1, niveau * 6));
      if ((parle && maintenant - dernierSon > 1400) || (!parle && maintenant - debut > (ctx.state === "running" ? 7000 : 12000)) || maintenant - debut > 20000) { arreter(); }
    }, 80);
  }
  // 2.24 : seul un refus d'autorisation est un « pas le droit » ; micro absent, occupé ou en panne, c'est une panne.
  var REFUS_MICRO = { refus: 1, NotAllowedError: 1, PermissionDeniedError: 1, SecurityError: 1 };
  function microRefuse(raison) {
    montrer(REFUS_MICRO[raison] ? "Je n'ai pas le droit d'utiliser le micro. Autorise-le, ou écris ta question."
      : "Je n'ai pas réussi à utiliser le micro. Réessaie, ou écris ta question.", "erreur");
    mettre("veille");
    if (profil && !cleRefusee) { champ.disabled = $("envoi").disabled = false; }    // seul le micro a échoué : l'écrit reste là
    api("/note", { texte: "micro : " + raison }, function () {});
  }
  window.jarvisNiveau = function (n) { if (mode === "ecoute") { rond.style.setProperty("--n", n); } };
  window.jarvisMicro = function (raison) { if (mode === "ecoute") { microRefuse(raison); } };
  window.jarvisSon = function (texte, type, demande) {
    var brut = "", octets;
    try { brut = atob(texte || ""); } catch (e) {}
    if (brut.length >= 800) {
      octets = new Uint8Array(brut.length);
      for (var i = 0; i < brut.length; i++) { octets[i] = brut.charCodeAt(i); }
    }
    if (demande === false) { return octets ? phraseEntendue(new Blob([octets], { type: type }), type) : null; }
    if (mode !== "ecoute") { return; }
    if (!octets) {                                // personne n'a parlé : Jarvis se rendort
      if (origine === "question" && atelier && atelier.jeu !== "mot" && !atelier.clavier && !atelier.choix) {
        return envoyer(JSON.stringify({ texte: "je ne sais pas" }), "application/json");    // pas de réponse : les choix s'affichent
      }
      if (origine === "voix") { accueil(); } else if (origine !== "question") { montrer("Je n'ai rien entendu.", "erreur"); }
      return mettre("veille");
    }
    montrer("…", "calme");
    envoyer(new Blob([octets], { type: type }), type);
  };
  // L'application a reconnu « Jarvis » : elle a fait le bip et écoute déjà la demande. Rien n'est parti au PC avant.
  window.jarvisReveil = function () {
    if (mode === "repond") { seTaire(); }       // « Jarvis » pendant qu'il parle : il se tait et écoute
    if (mode !== "veille" || !profil || document.hidden || essaiParle) {
      try { appli.arreterEcoute(false); } catch (e) {}
      return;
    }
    debloquer();
    ecouter("voix");
  };
  // Une phrase entendue par l'écoute permanente : le PC dit si elle était pour Jarvis. Sinon, rien ne bouge à l'écran.
  function phraseEntendue(son, type) {
    if (mode !== "veille" || !profil || essaiParle) { return; }
    if (enVol) { enAttente = { son: son, type: type }; return; }     // le PC est occupé : la dernière phrase attend son tour
    enVol = true;
    var suite = Date.now() < suiteFin;
    var entetes = { "X-Jarvis-Cle": cle || "", "X-Jarvis-Tablette": tablette, "X-Jarvis-Appareil": telephone ? "telephone" : "tablette", "Content-Type": type, "X-Jarvis-Veille": suite ? "suite" : "1",
                    "X-Jarvis-Etapes": "1" };
    if (jeton) { entetes["X-Jarvis-Profil"] = jeton; }
    if (silencieux()) { entetes["X-Jarvis-Muet"] = "1"; }
    fetch("/demande", { method: "POST", headers: entetes, body: son })
      .then(function (r) { liaison(true); return lireReponse(r); })
      .then(function (d) {
        enVol = false;
        var suivante = enAttente; enAttente = null;
        if (suivante && (!d || d.ignore) && mode === "veille") { return phraseEntendue(suivante.son, suivante.type); }
        if (!d || d.ignore || mode !== "veille") { return; }
        if (d.incident) { return; }                 // écoute permanente : un incident passager ne s'affiche pas
        if (d.ecoute) { debloquer(); return ecouter(); }
        suiteFin = 0;
        dernier = { corps: son, type: type };
        parEtapes = false;
        demandeVue = "";                            // ses mots arrivent avec la réponse (jamais ceux d'une ancienne demande)
        cacherRelire();
        mode = "reflechit";
        recevoir(d);
      })
      .catch(function () { enVol = false; enAttente = null; });
  }
  var ecouteDepuis = 0;                           // moment où l'écoute a commencé (double appui d'un enfant)
  function ecouter(pourquoi) {
    if (reglages.coupe) { return; }                  // micro coupe avec le bouton : on n'ecoute pas, meme apres une question
    ecouteDepuis = Date.now();
    if (voile.className === "ouvert") { fermer(); }   // on parle à Jarvis : la fenêtre ouverte (aide, réglages) se ferme
    seTaire();
    origine = natif() && pourquoi ? pourquoi : "";
    if (natif()) {
      if (origine !== "question") {               // après une question de Jarvis, sa question reste affichée
        entendu.textContent = "";
        $("ouvrir").style.display = $("propose").style.display = "none";
        montrer("Parle, je t'écoute…", "calme");
      }
      mettre("ecoute");
      if (origine !== "voix") {                   // au mot « Jarvis », l'application écoute déjà
        try { appli.ecouter(); } catch (e) { microRefuse("panne"); }
      }
      return;
    }
    var demandeMicro;
    try { demandeMicro = navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } }); }
    catch (e) { return microRefuse(e && e.name ? e.name : "panne"); }      // pas de micro utilisable dans ce navigateur
    demandeMicro
      .then(function (f) {
        flux = f; morceaux = [];
        rec = new MediaRecorder(f);
        rec.ondataavailable = function (e) { if (e.data && e.data.size) { morceaux.push(e.data); } };
        rec.onstop = finEcoute;
        rec.start();
        entendu.textContent = "";
        $("ouvrir").style.display = $("propose").style.display = "none";
        montrer("Parle, je t'écoute…", "calme");
        mettre("ecoute");
        surveiller();
      })
      .catch(function (e) {
        liberer();
        microRefuse(e && e.name ? e.name : "refus");
      });
  }

  rond.addEventListener("click", function () {
    debloquer();
    if (!profil) { return; }
    if (mode === "veille") { reveillerSon(); }
    // un deuxième appui juste après le premier (les enfants tapent deux fois) ne coupe pas l'écoute qui commence
    if (mode === "ecoute" && Date.now() - ecouteDepuis < 1500) { return; }
    if (mode === "ecoute") { return arreter(); }
    if (mode === "repond") { return seTaire(); }  // on lui coupe la parole ; un nouvel appui, et il écoute
    if (mode === "reflechit") { return annuler(); }
    if (reglages.coupe) { montrer("Le micro est coupé. Touche le micro, " + (document.body.className.indexOf("tel") >= 0 ? "à côté de la roue" : "sous la roue") + ", pour le rallumer, ou écris-moi.", "calme"); return; }
    if (peutEcouter()) { ecouter(""); } else { champ.focus(); }
  });
  forme.addEventListener("submit", function (e) {
    e.preventDefault();
    debloquer();
    var texte = champ.value.replace(/\s+/g, " ").trim();
    if (!texte || mode === "reflechit" || !profil) { return; }
    if (mode === "ecoute") { mode = "veille"; arreter(); }
    seTaire();
    champ.value = "";
    champ.blur();
    entendu.textContent = "";
    $("ouvrir").style.display = $("propose").style.display = "none";
    montrer(texte, "demande");
    envoyer(JSON.stringify({ texte: texte }), "application/json");
  });
  function envoyerApplis() {
    if (!appli || !appli.applis) { return; }
    try { api("/applis", { applis: JSON.parse(appli.applis()) }, function () {}); } catch (e) {}
  }
  document.addEventListener("visibilitychange", function () {
    if (document.hidden && mode === "ecoute") { mode = "veille"; arreter(); mettre("veille"); }
    majVeille();
    if (!document.hidden && serveur && !appli) { window.jarvisNote(""); }     // téléphone déverrouillé : le PC répond-il encore ?
    if (!document.hidden && serveur) { envoyerApplis(); }      // une application installée entre-temps est aussitôt connue
    if (!document.hidden && enPanne) { setTimeout(verifierReprise, 600); }   // 2.24 : de retour, le PC répond-il ? (rien n'est renvoyé)
  });

  // ----- Ouverture
  function demarrer() {
    jeton = jeton || lire("jarvis_jeton") || null;
    choisir(trouver(lire("jarvis_profil") || "") || trouver(serveur.defaut));
  }
  appliquer();
  if (!cle) {
    bloquer(mots("Cette tablette n'est pas encore reliée à Jarvis. Sur l'ordinateur, demande « Jarvis, montre le QR code de la tablette », puis vise-le avec l'appareil photo."));
    return;
  }
  rond.disabled = champ.disabled = $("envoi").disabled = true;
  api("/etat", null, function (d) {
    if (d && d.refus) { return revoque(); }        // /etat lui-même refuse la clé : la vraie révocation
    if (!d || !d.ok) { return horsLigne(); }
    serveur = d;
    var gardees = "Chaque demande (le texte, et la voix quand tu parles) est aussi gardée sur le PC de la maison, rangée par profil : les "
      + d.historique + " dernières, pas plus.";
    $("donnees1").textContent = $("donnees3").textContent = $("donnees5").textContent = d.donnees;
    $("donnees2").textContent = $("donnees4").textContent = gardees;
    $("roue").className = majDisponible() ? "neuf" : "";
    envoyerApplis();
    try { if (appli && appli.reglerMicro && d.micro) { appli.reglerMicro(JSON.stringify(d.micro)); } } catch (e) {}
    var ouverture = "navigateur";       // pour le journal du PC : quelle application, et ce qu'elle sait faire
    try {
      if (appli) {
        ouverture = "application " + (appli.nom ? appli.nom() : "?") + " (n " + versionAppli() + "), micro " + (appli.micro ? appli.micro() : "?")
          + ", écoute permanente " + (peutVeiller() ? (reglages.veille ? "activée" : "coupée") : "absente");
      }
    } catch (e) {}
    api("/note", { texte: "ouverture : " + ouverture }, function () {});
    function suite() {            // dans le navigateur d'une tablette Android : l'application est proposée une fois
      if (!appli && d.apk && /Android/i.test(navigator.userAgent) && !lire("jarvis_appli_vue")) {
        ecrire("jarvis_appli_vue", "1");
        return installer();
      }
      if (!appli && ios && !surAccueil() && !lire("jarvis_icone_vue")) {      // iPhone : l'icône est proposée une fois
        ecrire("jarvis_icone_vue", "1");
        return installer();
      }
      demarrer();
    }
    if (lire("jarvis_vu")) { return suite(); }
    $("b_compris").onclick = function () { ecrire("jarvis_vu", "1"); fermer(); suite(); };
    ouvrir("p_bienvenue");
  });
})();
</script>
</body>
</html>
"""
PAGE = PAGE.replace("__REACTEUR__", _reacteur_svg())
