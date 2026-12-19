import json,sys,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
src,out=sys.argv[1:3]; AMB=25; d=json.load(open(src)); g=json.load(open(sys.argv[3],encoding='utf8')); W,D=d['W'],d['D']
names=[('1 cellule, air libre','1 cellule, carte à l’air libre'),('2 cellules, boitier ferme','2 cellules, petit boîtier fermé')]
vm=AMB+max(np.max(d['res'][k]['T']) for k,_ in names); fig,A=plt.subplots(1,2,figsize=(15,7.2),constrained_layout=True)
lab={'IC2':'IC2 boost','U2':'U2 régulateur','U1':'U1 AD7190','D1':'D1 LED','L1':'L1','J2':'J2','J4':'J4','J1':'J1'}
for a,(k,t) in zip(A,names):
    T=np.array(d['res'][k]['T'])+AMB; im=a.imshow(T,origin='lower',extent=(-W/2,W/2,-D/2,D/2),cmap='inferno',vmin=AMB,vmax=vm,interpolation='bilinear')
    cs=a.contour(T,levels=np.arange(26,45,1),extent=(-W/2,W/2,-D/2,D/2),colors='w',linewidths=.5,alpha=.6); a.clabel(cs,fmt='%d°',fontsize=8)
    for p in g['pads']:
        if 0 in p['layers']: a.add_patch(plt.Rectangle((p['xy'][0]-p['size'][0]/2,p['xy'][1]-p['size'][1]/2),*p['size'],fc='none',ec='w',lw=.25,alpha=.5))
    for r,n in lab.items():
        q=[p['xy'] for p in g['pads'] if p['ref']==r and (r not in('J2','J4') or p['pad'] in '1234')]; x,y=np.mean(q,0); a.text(x,y,n,color='w',ha='center',va='center',fontsize=10,fontweight='bold',bbox=dict(fc='#000a',ec='none',pad=2))
    a.set_title('%s\nmax %.1f °C'%(t,T.max()),fontsize=14,fontweight='bold'); a.set_xticks([]); a.set_yticks([])
fig.colorbar(im,ax=A,shrink=.85,label='Température du dessus (°C), air ambiant à 25 °C'); fig.savefig(out,dpi=100)
