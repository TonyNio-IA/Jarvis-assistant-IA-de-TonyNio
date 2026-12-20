"""Le pronom doit désigner une cible vérifiée, même si le service externe est absent."""
import contextlib, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bac_a_sable as b
import jarvis_contexte as ctx
ok=[]
def verifier(cond,p):
    ok.append(bool(cond))
    if not cond: print("NON",p)
for p in ("mets-le plus fort","mets-en un peu plus","mets-la moins fort","mets ceci ailleurs",
          "déplace ça là-bas","envoie ça là-bas","transfère-le ailleurs","fais comme d'habitude",
          "remets comme avant","lance le machin de tout à l'heure","relance le truc d'avant",
          "ouvre le truc","rouvre ce machin","redémarre le bidule","mets ça ailleurs"):
    ctx.nouvelle_conversation()
    b.bloque.clear()
    with contextlib.redirect_stdout(io.StringIO()):
        r=b.c.commande_instantanee([p])
    verifier("?" in str(r) and not b.bloque and not b.c.confirmation_en_attente(),(p,r,len(b.bloque)))
for p, sens in (("mets-le plus fort","monte"),("mets-en un peu moins","baisse"),("mets-la moins fort","baisse")):
    for cible in ("monte le son de la télé","baisse le volume de Spotify","monte le son"):
        r=ctx.reecrire(p,cible,3,"a","a")
        verifier(r and r[0]=="commande" and r[1].startswith(sens) and cible.split(" ",1)[1] in r[1],(p,cible,r))
        r=ctx.reecrire(p,cible,3,"a","b")
        verifier(not r or r[0]!="commande",("autre profil",p,r))
for p in ("ouvre le fichier de tout à l'heure","ouvre mon document","lance Spotify","envoie ça à Marie",
          "mets un peu plus de lait dans la liste","ouvre la chaîne Le Truc","remets le volume à 20"):
    verifier(ctx.reecrire(p,"",None,"","") is None,p)
print(sum(ok),len(ok))
assert all(ok)
