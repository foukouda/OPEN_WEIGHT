"""Steady-state temperature of the OPEN_WEIGHT board: 4 copper layers from the real layout, FR4, vias, air on both sides.
usage: thermal.py geometry.json out.json [cell mm]"""
import json,sys,numpy as np
from PIL import Image,ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import cg,LinearOperator
g=json.load(open(sys.argv[1],encoding='utf8')); H=float(sys.argv[3]) if len(sys.argv)>3 else .25
W,D=g['size_mm']; nx,ny=int(round(W/H)),int(round(D/H)); hx,hy=W/nx,D/ny
KCU,KIN,KZ=390.,.8,.3; TCU=[35e-6,15.2e-6,15.2e-6,35e-6]; die=[d['thickness']*1e-3 for d in g['dielectrics']]   # JLC inner copper 0.5 oz
sub=5; cov=[]
for l in range(4):
    im=Image.new('1',(nx*sub,ny*sub)); d=ImageDraw.Draw(im)
    for n,L in g['nets'].items():
        one=Image.new('1',im.size); dd=ImageDraw.Draw(one)
        for q in L[l]:
            if len(q)>2: dd.polygon([((x+W/2)/hx*sub-.5,(y+D/2)/hy*sub-.5) for x,y in q],fill=1)
        im.paste(1,mask=one)
    cov.append(np.array(im,float).reshape(ny,sub,nx,sub).mean((1,3)))
print('copper mm2 per layer',[round(c.sum()*hx*hy,1) for c in cov],flush=True)
half=[0]+[0]*4
kt=[]                                            # in-plane sheet conductance W/K per layer
for l in range(4):
    t=(die[l-1]/2 if l else 0)+(die[l]/2 if l<3 else 0); kt.append(KCU*TCU[l]*cov[l]+KIN*t)
idx=np.arange(4*ny*nx).reshape(4,ny,nx); A=hx*hy*1e-6
I=[];J=[];V=[]
def link(a,b,c): a,b,c=a.ravel(),b.ravel(),np.broadcast_to(c,a.shape).ravel(); I.extend([a,b,a,b]); J.extend([b,a,a,b]); V.extend([-c,-c,c,c])
for l in range(4):
    k=kt[l]; link(idx[l][:,:-1],idx[l][:,1:],2*k[:,:-1]*k[:,1:]/(k[:,:-1]+k[:,1:])*hy/hx); link(idx[l][:-1],idx[l][1:],2*k[:-1]*k[1:]/(k[:-1]+k[1:])*hx/hy)
for l in range(3): link(idx[l],idx[l+1],np.full((ny,nx),KZ*A/die[l]))
for b in g['barrels']:                           # plated barrel, 18 um of copper
    i=min(nx-1,max(0,int((b['xy'][0]+W/2)/hx))); j=min(ny-1,max(0,int((b['xy'][1]+D/2)/hy))); s=KCU*np.pi*b['drill']*1e-3*18e-6
    for l in range(3): link(idx[l][j:j+1,i:i+1],idx[l+1][j:j+1,i:i+1],np.array([[s/die[l]]]))
cx=(np.arange(nx)+.5)*hx-W/2; cy=(np.arange(ny)+.5)*hy-D/2; CX,CY=np.meshgrid(cx,cy)
def solve(h,power,shield=True):
    top=np.full((ny,nx),h); 
    if shield: top[(abs(CX)<10.2)&(abs(CY)<10.2)]=1/(1/h+3e-3/.026)      # 3 mm of still air under the cover; frame conduction ignored
    i,j,v=list(I),list(J),list(V)
    for l,c in((0,top),(3,np.full((ny,nx),h))): i.append(idx[l].ravel()); j.append(idx[l].ravel()); v.append(c.ravel()*A)
    M=coo_matrix((np.concatenate(v),(np.concatenate(i),np.concatenate(j)))).tocsc(); q=np.zeros(M.shape[0])
    for ref,p in power.items():
        if ref=='*': q[idx[0].ravel()]+=p/(nx*ny); continue
        sel=np.zeros((ny,nx),bool); pads=[a for a in g['pads'] if a['ref']==ref and (ref!='IC2' or a['pad']=='11')]
        for a in pads: sel|=(abs(CX-a['xy'][0])<=max(a['size'][0],hx)/2)&(abs(CY-a['xy'][1])<=max(a['size'][1],hy)/2)
        assert sel.any(),ref; q[idx[0][sel]]+=p/sel.sum()
    d=1/M.diagonal(); x,info=cg(M.tocsr(),q,x0=np.full(len(q),sum(power.values())/((top.sum()+h*nx*ny)*A)),rtol=1e-8,maxiter=20000,M=LinearOperator(M.shape,lambda z:d*z)); assert info==0; T=x.reshape(4,ny,nx); out=(T[0]*top*A).sum()+(T[3]*h*A).sum(); return T,out
def pad(T,ref,n):
    a=next(a for a in g['pads'] if a['ref']==ref and a['pad']==n); l=0
    return float(T[l][min(ny-1,int((a['xy'][1]+D/2)/hy)),min(nx-1,int((a['xy'][0]+W/2)/hx))])
# losses in W: LTspice for the leds, resistors; boost at 80 % efficiency (assumed); LDO (6.04-5) V x I + ground current
def losses(cells):
    two=cells==2; b=.061 if two else .040
    return {'IC2':.6*b,'D3':.25*b,'L1':.15*b,'R3':.020,'D1':.0266,'R16':.0166,'D4':.0093,'LDO':.054 if two else .039,'U1':.0275+(.0025 if two else .0006)}
if __name__=='__main__':
    ldo=[r for r in {a['ref'] for a in g['pads']} if r.startswith(('IC','U'))]; LD=[r for r in ldo if r not in('IC2','U1')]; print('regulator',LD)
    T,o=solve(10,{'*':.2},False); print('check uniform 0.2 W: mean rise %.2f K, theory %.2f K, heat out %.4f W'%(T.mean(),.2/(10*2*W*D*1e-6),o))
    res={}
    for name,h,c in(('1 cellule, air libre',10,1),('2 cellules, air libre',10,2),('2 cellules, boitier ferme',5,2)):
        p=losses(c); p[LD[0]]=p.pop('LDO'); T,o=solve(h,p); r={k:round(pad(T,*k.split('.')),3) for k in('IC2.11',LD[0]+'.1','D3.1','D1.2','R3.1','U1.1','U1.12','U1.11','U1.13','U1.14','U1.15','U1.16','J2.1','J2.2','J4.1','J4.2','R1.1','R1.2','R2.1','R2.2','R4.1','R4.2','R5.1','R5.2')}
        j,i=np.unravel_index(T[0].argmax(),T[0].shape); print('%s: P %.0f mW (out %.0f), max %.2f K at (%.1f,%.1f), mean %.2f'%(name,sum(p.values())*1e3,o*1e3,T.max(),cx[i],cy[j],T.mean())); print('   ',r); res[name]=dict(P=sum(p.values()),T=T[0].round(4).tolist(),B=T[3].round(4).tolist(),pads=r)
    json.dump(dict(W=W,D=D,res=res),open(sys.argv[2],'w'))
