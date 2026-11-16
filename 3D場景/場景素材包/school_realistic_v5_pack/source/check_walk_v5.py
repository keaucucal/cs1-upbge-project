import json,struct,ast,numpy as np
raw=open('v5/school_realistic_v5.glb','rb').read();s=struct.unpack_from('<I',raw,12)[0];j=json.loads(raw[20:20+s]);buf=raw[28+s:]
for f in ast.parse(open('build_v3.py').read()).body:
 if isinstance(f,ast.FunctionDef) and f.name in ['readacc','data','clip_half']:exec(compile(ast.Module(body=[f],type_ignores=[]),'utils','exec'))
tris=[];names=[]
for n in j['nodes']:
 if 'mesh' not in n:continue
 for p in j['meshes'][n['mesh']]['primitives']:
  ts=data(p)[:,:,:3];lo=ts.min(1);hi=ts.max(1);mask=np.all(hi>[34,-3.5,20.7],axis=1)&np.all(lo<[41.2,6.1,28],axis=1);tris.extend(ts[mask]);names.extend([n['name']]*mask.sum())
t=np.array(tris);names=np.array(names);low=t.min(1);high=t.max(1)
a=t[:,0][:,[0,2]];b=t[:,1][:,[0,2]]-a;c=t[:,2][:,[0,2]]-a;det=b[:,0]*c[:,1]-b[:,1]*c[:,0];valid=abs(det)>1e-9;det=np.where(valid,det,1)
def heights(x,z):
 q=np.array([x,z])-a;u=(q[:,0]*c[:,1]-q[:,1]*c[:,0])/det;v=(b[:,0]*q[:,1]-b[:,1]*q[:,0])/det;sel=valid&(u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001);ys=t[:,0,1]+u*(t[:,1,1]-t[:,0,1])+v*(t[:,2,1]-t[:,0,1]);return ys[sel],names[sel]
way=[[36,3,22.15],[36,3,22.61],[36,1.5,25.11],[36,1.5,26.15],[37.28,1.5,26.15],[39.78,0,26.15],[40.5,0,26.15],[40.5,0,21.6],[36,0,21.6],[36,0,22.61],[36,-1.5,25.11],[36,-1.5,26.15],[37.28,-1.5,26.15],[39.78,-3,26.15],[40.5,-3,26.15]]
samples=[]
for a0,b0 in zip(way[:-1],way[1:]):
 a0=np.array(a0);b0=np.array(b0)
 for f in np.linspace(0,1,int(np.linalg.norm(b0-a0)/.08)+2)[:-1]:samples.append(a0+(b0-a0)*f)
fail=[];minhead=99;maxgap=0;results=[]
for point in samples:
 x,expected,z=point;hs,ns=heights(x,z);supports=hs[(hs<=expected+.23)&(hs>=expected-.30)]
 if not len(supports):fail.append({'at':point.tolist(),'problem':'no support','surfaces':list(zip(hs.tolist(),ns.tolist()))});continue
 y=float(max(supports));roof=hs[hs>y+.3];head=float(min(roof)-y) if len(roof) else 99;minhead=min(minhead,head)
 lo=np.array([x-.25,y+.36,z-.25]);hi=np.array([x+.25,y+1.8,z+.25]);sel=np.where(np.all(high>lo+1e-5,axis=1)&np.all(low<hi-1e-5,axis=1))[0];coll=set()
 for ix in sel:
  poly=list(t[ix])
  for ax in range(3):
   for bound,sign in [(lo[ax],1),(hi[ax],-1)]:
    if len(poly)>=3:poly=clip_half(poly,ax,bound,sign)
  if len(poly)>=3:coll.add(names[ix])
 if coll:fail.append({'at':[x,y,z],'problem':'body obstruction','objects':sorted(coll)})
 results.append({'position':[x,y,z],'headroom':head})
r={'sampleCount':len(samples),'bodyWidth':.5,'bodyHeight':1.8,'stepClearance':.36,'minimumVerticalHeadroom':minhead,'failures':fail,'waypoints':way,'engineRuntimeTested':False};json.dump(r,open('v5/walk_check.json','w'),indent=2);print('samples',len(samples),'minhead',minhead,'failures',len(fail));print(json.dumps(fail[:20],indent=2))
