"""Patch the verified v2 world-space GLB; retain untouched mesh bytes exactly."""
import os, json, struct, copy, math
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.spatial.transform import Rotation
ROOT=os.path.dirname(os.path.abspath(__file__)); OUT=ROOT+'/v3'
with open(ROOT+'/v2/school_realistic_v2.glb','rb') as f:
 f.read(12);s,_=struct.unpack('<II',f.read(8));j=json.loads(f.read(s));s,_=struct.unpack('<II',f.read(8));buf=bytearray(f.read(s))
base=copy.deepcopy(j); bounds=json.load(open(ROOT+'/bounds.json')); B={b['i']:b for b in bounds}
roots=j['scenes'][0]['nodes']; changed=[]; removed=[]; added=[]; manifest={'version':3}
def readacc(i):
 a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];d=np.dtype({5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']]);n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
 return np.ndarray((a['count'],n),d,buffer=buf,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',d.itemsize*n),d.itemsize)).copy()
def bv(raw,target=None):
 while len(buf)%4:buf.append(0)
 v={'buffer':0,'byteOffset':len(buf),'byteLength':len(raw)}
 if target:v['target']=target
 i=len(j['bufferViews']);j['bufferViews'].append(v);buf.extend(raw);return i
def acc(a,typ):
 a=np.asarray(a,dtype='<u4' if typ=='SCALAR' else '<f4');i=len(j['accessors']);j['accessors'].append({'bufferView':bv(a.tobytes(),34963 if typ=='SCALAR' else 34962),'componentType':5125 if typ=='SCALAR' else 5126,'count':len(a),'type':typ,'min':np.atleast_1d(a.min(0)).tolist(),'max':np.atleast_1d(a.max(0)).tolist()});return i
def texture(path):
 i=len(j['images']);j['images'].append({'name':os.path.basename(path),'mimeType':'image/png','bufferView':bv(open(path,'rb').read())});t=len(j['textures']);j['textures'].append({'source':i,'sampler':len(j['samplers'])-1});return t
def material(name,color,rough=.8,metal=0,emission=0):
 m={'name':name,'doubleSided':True,'pbrMetallicRoughness':{'baseColorFactor':list(color)+[1],'roughnessFactor':rough,'metallicFactor':metal}}
 if emission:m.update(emissiveFactor=list(color),extensions={'KHR_materials_emissive_strength':{'emissiveStrength':emission}})
 i=len(j['materials']);j['materials'].append(m);return i
M={m['name']:i for i,m in enumerate(j['materials'])}
concrete=M['REAL_Damp_Concrete'];steel=M['REAL_Blackened_Steel'];plaster=M['REAL_Peeling_Plaster']
rust=material('V3_Wreck_Paint',(.74,.75,.70),.88,.12)
albedo=texture(OUT+'/textures/wreck_paint_BaseColor.png');j['materials'][rust]['pbrMetallicRoughness']['baseColorTexture']={'index':albedo}
al=np.asarray(Image.open(OUT+'/textures/wreck_paint_BaseColor.png').convert('RGB'),float)/255;lum=al@np.array([.2126,.7152,.0722]);h=(gaussian_filter(lum,.8)-gaussian_filter(lum,12))*.0006;gy,gx=np.gradient(h,1.5/len(h));nn=np.stack([-gx,gy,np.ones_like(gx)],-1);nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
Image.fromarray(np.uint8(np.clip(nn*.5+.5,0,1)*255)).save(OUT+'/textures/wreck_paint_Normal.png');nt=texture(OUT+'/textures/wreck_paint_Normal.png');j['materials'][rust]['normalTexture']={'index':nt,'scale':.55}
rubber=material('V3_Cracked_Tire_Rubber',(.025,.028,.026),.98)
iron=material('V3_Oxidized_Iron',(.16,.085,.037),.89,.35)
dark=material('V3_Engine_Cavities',(.018,.022,.021),.88,.35)
chrome=material('V3_Pitted_Rim',(.25,.28,.26),.54,.72)
seat=material('V3_Torn_Seat_Cloth',(.095,.10,.075),.99)
amber=material('V3_Street_Fluorescent', (1,.63,.29),.4,0,5)
white=material('V3_Interior_Fluorescent',(.73,.88,.83),.4,0,4)
yellow=material('V3_Worn_Step_Edge',(.44,.31,.10),.95)
red=material('V3_Tail_Lens',(.18,.018,.009),.3)
headlamp=material('V3_Broken_Headlamp_Glass',(.22,.23,.18),.52,.1)
def primitive(pos,faces,mat,normals=None,uv=None):
 pos=np.asarray(pos,float);faces=np.asarray(faces,int).reshape(-1,3)
 if normals is None:
  pp=pos[faces];normals=np.cross(pp[:,1]-pp[:,0],pp[:,2]-pp[:,0]);normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1e-10);pos=pp.reshape(-1,3);normals=np.repeat(normals,3,0);faces=np.arange(len(pos)).reshape(-1,3)
 if uv is None:
  uv=np.zeros((len(pos),2));axis=np.argmax(np.abs(normals),axis=1)
  for ax,cols in [(0,(2,1)),(1,(0,2)),(2,(0,1))]:
   sel=axis==ax;uv[sel]=pos[sel][:,cols]/(1.6 if mat==rust else 2)
 return {'attributes':{'POSITION':acc(pos,'VEC3'),'NORMAL':acc(normals,'VEC3'),'TEXCOORD_0':acc(uv,'VEC2')},'indices':acc(faces.ravel(),'SCALAR'),'material':mat}
def mesh(name,prims,extras=None):
 if not prims:return
 mi=len(j['meshes']);j['meshes'].append({'name':name,'primitives':prims});ni=len(j['nodes']);j['nodes'].append({'name':name,'mesh':mi,'extras':extras or {'campus_v3':True}});roots.append(ni);added.append(name);return ni
def box(a,b,mat):
 a=np.asarray(a);b=np.asarray(b);v=np.array([[x,y,z] for x in [a[0],b[0]] for y in [a[1],b[1]] for z in [a[2],b[2]]]);f=[]
 for q in [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]:f.extend([(q[0],q[1],q[2]),(q[0],q[2],q[3])])
 return primitive(v,f,mat)
def rod(a,b,r,mat,segments=12):
 a=np.asarray(a,float);b=np.asarray(b,float);d=b-a;d/=np.linalg.norm(d);u=np.cross(d,[0,1,0] if abs(d[1])<.95 else [1,0,0]);u/=np.linalg.norm(u);v=np.cross(d,u);theta=np.arange(segments)*2*np.pi/segments;rad=np.cos(theta)[:,None]*u+np.sin(theta)[:,None]*v;p=np.concatenate([a+rad*r,b+rad*r]);n=np.concatenate([rad,rad]);faces=[]
 for k in range(segments):q=(k+1)%segments;faces.extend([(k,q,q+segments),(k,q+segments,k+segments)])
 return primitive(p,faces,mat,n)
def hide_node(i,reason):
 if i in roots:roots.remove(i);removed.append({'node':i,'source':j['nodes'][i].get('extras',{}).get('sourceNode'),'reason':reason})
def data(p):
 a=p['attributes'];v=readacc(a['POSITION']);n=readacc(a['NORMAL']);uv=readacc(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else np.zeros((len(v),2));ix=readacc(p['indices']).ravel();return np.column_stack([v,n,uv])[ix].reshape(-1,3,8)
def clip_half(poly,axis,bound,sign):
 out=[]
 for k,p in enumerate(poly):
  q=poly[(k+1)%len(poly)];dp=sign*(p[axis]-bound);dq=sign*(q[axis]-bound)
  if dp>=-1e-8:out.append(p)
  if (dp>1e-8 and dq< -1e-8) or (dp< -1e-8 and dq>1e-8):out.append(p+(q-p)*dp/(dp-dq))
 return out
def subtract_box(tri,lo,hi):
 pending=list(tri);outside=[]
 for ax in range(3):
  for bound,sign in [(lo[ax],1),(hi[ax],-1)]:
   if len(pending)<3:return outside
   part=clip_half(pending,ax,bound,-sign)
   if len(part)>=3:outside.extend([[part[0],part[k],part[k+1]] for k in range(1,len(part)-1)])
   pending=clip_half(pending,ax,bound,sign)
 return outside
# Cut only the existing stairwell, leaving all other world-space positions intact.
shaft=([34.80,-.06,22.80],[39.68,6.04,27.22])
for i,n in enumerate(base['nodes']):
 ex=n.get('extras',{});sid=ex.get('sourceNode');sm=ex.get('sourceMesh')
 if sm is not None and 188<=sm<=222:hide_node(i,'replace with damaged vehicle');continue
 if sid in [5460,5461,5462,5463,739,740,741,742,743,744]:hide_node(i,'continuous stairwell reconstruction');continue
 if n.get('name','').startswith('REAL_Diffuser_') or 'KHR_lights_punctual' in n.get('extensions',{}):hide_node(i,'replace lighting');continue
 if sid is None:continue
 b=B[sid];lo=np.array(b['min']);hi=np.array(b['max']);cuts=[]
 if sm in [0,1,65,99] and np.all(hi>shaft[0]) and np.all(lo<shaft[1]):cuts.append(shaft)
 if sm in list(range(23,35))+list(range(49,54))+[64,73,75,80,81,82,83,84,85] and np.all(hi>[34.8,5.9,22.8]) and np.all(lo<[39.68,8.35,27.22]):cuts.append(([34.8,5.9,22.8],[39.68,8.35,27.22]))
 # Door openings through the existing front wall, at the two occupied levels.
 if sm in [49,50,51,52,53,31,34,84] and hi[2]>22.10 and lo[2]<22.81 and hi[0]>37.3 and lo[0]<39.5:
  for y in [0,3]:
   a=[37.3,y-.02,22.10];b2=[39.5,y+2.3,22.81]
   if np.all(hi>a) and np.all(lo<b2):cuts.append((a,b2))
 if not cuts:continue
 prims=[];edited=False
 for p in j['meshes'][n['mesh']]['primitives']:
  tris=data(p);new=[]
  for tri in tris:
   polys=[tri]
   for a,b2 in cuts:
    nxt=[]
    for t in polys:
     tp=np.asarray(t)[:,:3]
     if np.all(tp.max(0)>a) and np.all(tp.min(0)<b2):nxt.extend(subtract_box(t,a,b2));edited=True
     else:nxt.append(t)
    polys=nxt
   new.extend(polys)
  if new:
   ar=np.array(new).reshape(-1,8);prims.append(primitive(ar[:,:3],np.arange(len(ar)).reshape(-1,3),p['material'],ar[:,3:6],ar[:,6:]))
 if edited:
  j['meshes'][n['mesh']]['primitives']=prims;changed.append(sid)
  if not prims:hide_node(i,'fully removed inside stairwell clearance')
print('stairwell cuts',len(changed),'replaced objects',len(removed),flush=True)
# Stair module: six flights, 9 risers each, landing-to-landing rise 1.5 m.
# Front and rear landings connect continuously from +6 to -3 metres.
st=[];rails=[];treads=[]
for level in [6,3,0]:
 for y,z0,z1 in [(level,22.80,23.80),(level-1.5,26.05,27.22),(level-3,22.80,23.80)]:st.append(box([34.8,y-.16,z0],[39.68,y,z1],concrete))
 for flight,(xa,xb,zstart,direction,top) in enumerate([(34.88,37.05,23.80,1,level),(37.38,39.55,26.05,-1,level-1.5)]):
  for k in range(9):
   y=top-(k+1)/6;za=zstart+direction*k*.25;zb=za+direction*.25;zlo,zhi=sorted([za,zb]);st.append(box([xa,y-.25,zlo],[xb,y,zhi],concrete));treads.append({'level':level,'flight':flight,'step':k,'top':y,'x':[xa,xb],'z':[zlo,zhi]})
   # Thin worn contrasting nosing, physically attached to the tread edge.
   edge=za+direction*.012;st.append(box([xa+.025,y+.001,min(edge,edge+direction*.035)],[xb-.025,y+.004,max(edge,edge+direction*.035)],yellow))
  for x in [xa+.06,xb-.06]:
   a=[x,top+.92,zstart];b=[x,top-1.5+.92,zstart+direction*2.25];rails.append(rod(a,b,.035,iron,16))
   for k in [0,2,4,6,8,9]:
    zz=zstart+direction*k*.25;yy=top-min(k+1,9)/6;rails.append(rod([x,yy,zz],[x,top-k/6+.92,zz],.022,steel))
  # Continuous sloping concrete underside supporting the treads.
  vv=[[x,y,z] for x in [xa,xb] for y,z in [(top-.37,zstart),(top-1.87,zstart+direction*2.25),(top-1.67,zstart+direction*2.25),(top-.17,zstart)]]
  st.append(primitive(vv,[(0,1,2),(0,2,3),(4,6,5),(4,7,6),(0,4,5),(0,5,1)],concrete))
 # Landing guard along the rear edge; no rail across the walking connection.
 y=level-1.5
 for x in np.linspace(34.95,39.5,7):rails.append(rod([x,y,27.12],[x,y+1.02,27.12],.022,steel))
 rails.append(rod([34.95,y+1.02,27.12],[39.5,y+1.02,27.12],.035,iron,16))
mesh('V3_Stair_Concrete_54_Risers',st,{'campus_v3':True,'riserMeters':1/6,'treadMeters':.25,'levels':[6,3,0,-3]});mesh('V3_Stair_Handrails',rails)
# Extend the shaft down to basement, with an unobstructed 2.2 m doorway.
mesh('V3_Basement_Stair_Walls',[
 box([34.62,-3.01,22.65],[34.80,0,27.4],plaster),box([39.68,-3.01,22.65],[39.86,0,27.4],plaster),box([34.8,-3.01,27.22],[39.68,0,27.4],plaster),
 box([34.8,-3.01,22.62],[37.3,0,22.8],plaster),box([39.5,-3.01,22.62],[39.68,0,22.8],plaster),box([37.3,-.7,22.62],[39.5,0,22.8],plaster)])
manifest['stairs']={'risers':54,'riseMeters':1/6,'treadMeters':.25,'clearFlightWidthMeters':2.05,'minimumStackedHeadroomMeters':2.75,'levels':[6,3,0,-3],'treads':treads}
# Rebuild every vehicle as an independent wreck mesh, using original panel shapes
# as the dimensional reference. Refine and deform panels; replace wheels and glazing.
groups=[(6495,6512),(6513,6530),(6531,6547),(6548,6564),(6565,6581)]
glass_ids={188,190,192,194,196,198,206,208,210,211,213};wheel_ids=set(range(201,205))|set(range(218,222));light_ids={199,215}
cars=[]
for car,(first,last) in enumerate(groups):
 bb=B[last];center=np.array(bb['center']);origin=np.array([center[0],-3.005,center[2]]);flip=-1 if car==2 else 1;shift=np.array([-8.2,0,-3.4]) if car==3 else np.zeros(3);rng=np.random.default_rng(850+car);prims=[];wheels=[]
 def local(p):
  q=p-origin;q[:,0]*=flip;return q
 def world(p):
  q=p.copy();q[:,0]*=flip;return q+origin+shift
 def deform(q):
  p=q.copy();u,v,w=q.T
  dent=np.exp(-((u+1.7)**2/.25+(v-.9)**2/.30+(w-.65)**2/.28));p[:,0]+=.12*dent;p[:,2]-=.14*dent
  side=np.exp(-((u-.35-car*.08)**2/.50+(v-.8)**2/.32));p[:,2]-=np.sign(w)*.10*side*np.clip(abs(w)/.75,0,1)
  hood=np.exp(-((u+1.55)**2/.50+(v-1.02)**2/.055));p[:,1]+=hood*(.055*np.sin(u*11+w*5+car)-.085)
  roof=np.exp(-((u-.15)**2/.5+(v-1.75)**2/.055+(w-.2)**2/.5));p[:,1]-=(.075+.018*car)*roof
  return p
 for i,n in enumerate(base['nodes']):
  ex=n.get('extras',{});sid=ex.get('sourceNode',-1);sm=ex.get('sourceMesh',-1)
  if not first<=sid<=last:continue
  if sm in wheel_ids:wheels.append(sid);continue
  for pp in base['meshes'][n['mesh']]['primitives']:
   t=data(pp);q=local(t[:,:,:3].reshape(-1,3)).reshape(-1,3,3);qn=t[:,:,3:6].copy();qn[:,:,0]*=flip
   if sm in light_ids:
    keep=q.mean(1)[:,1]<1.25;q=q[keep];qn=qn[keep]
    if not len(q):continue
   # Subdivision introduces vertices for actual dents, without altering silhouettes abruptly.
   for _ in range(2):
    a,b,c=q[:,0],q[:,1],q[:,2];ab=(a+b)/2;bc=(b+c)/2;ca=(c+a)/2;q=np.concatenate([np.stack([a,ab,ca],1),np.stack([ab,b,bc],1),np.stack([ca,bc,c],1),np.stack([ab,bc,ca],1)])
    a,b,c=qn[:,0],qn[:,1],qn[:,2];ab=(a+b)/2;bc=(b+c)/2;ca=(c+a)/2;qn=np.concatenate([np.stack([a,ab,ca],1),np.stack([ab,b,bc],1),np.stack([ca,bc,c],1),np.stack([ab,bc,ca],1)])
   if sm in glass_ids:
    # Remove central regions and leave irregular perimeter shards, plus radial breaks.
    cent=q.mean(1);lo=q.reshape(-1,3).min(0);hi=q.reshape(-1,3).max(0);axes=np.argsort(hi-lo)[-2:];norm=(cent[:,axes]-lo[axes])/np.maximum(hi[axes]-lo[axes],1e-6);edge=np.min(np.column_stack([norm,1-norm]),axis=1);keep=(edge<.12+.045*np.sin(cent[:,0]*31+cent[:,2]*27))|(rng.random(len(q))<.035);q=q[keep];qn=qn[keep];mat=M['REAL_Broken_Glass']
   elif sm in light_ids:mat=headlamp
   elif sm in [200,217]:mat=dark
   else:mat=rust
   if len(q):
    localpts=q.reshape(-1,3);norm=qn.reshape(-1,3);norm/=np.maximum(np.linalg.norm(norm,axis=1,keepdims=True),1e-9);ref=np.tile([0.,1.,0.],(len(norm),1));ref[np.abs(norm[:,1])>.95]=[1,0,0];t1=np.cross(norm,ref);t1/=np.maximum(np.linalg.norm(t1,axis=1,keepdims=True),1e-9);t2=np.cross(norm,t1);deformed=deform(localpts);dn=np.cross(deform(localpts+t1*.0001)-deformed,deform(localpts+t2*.0001)-deformed);dn/=np.maximum(np.linalg.norm(dn,axis=1,keepdims=True),1e-10);dn[:,0]*=flip;pts=world(deformed)
    if mat==rust:
     c=q.mean(1);is_trim=(c[:,1]<.36)|((c[:,0]<-2.2)&(c[:,1]<.64)&(np.abs(c[:,2])<.65))
     for mask,mm in [(is_trim,dark),(~is_trim,rust)]:
      vv=pts.reshape(-1,3,3)[mask].reshape(-1,3);nn=dn.reshape(-1,3,3)[mask].reshape(-1,3)
      if len(vv):prims.append(primitive(vv,np.arange(len(vv)).reshape(-1,3),mm,nn))
    else:prims.append(primitive(pts,np.arange(len(pts)).reshape(-1,3),mat,dn))
 # New high-segment tires, flat contact patch, separate rim, hubs and bolts.
 for sid in wheels:
  b=B[sid];cen=local(np.array([b['center']]))[0];cen[1]=.32;cx,cy,cz=cen
  for outer,minor,mat in [(.285,.105,rubber),(.195,.028,chrome)]:
   pts=[];norm=[];uv=[];faces=[];seg=64;ring=12
   for k in range(seg):
    th=2*np.pi*k/seg
    for r in range(ring):
     ph=2*np.pi*r/ring;radius=outer+minor*np.cos(ph);x=cx+radius*np.cos(th);y=max(.015,cy+radius*np.sin(th));z=cz+minor*np.sin(ph);pts.append([x,y,z]);norm.append([np.cos(ph)*np.cos(th),np.cos(ph)*np.sin(th),np.sin(ph)]);uv.append([k/seg*6,r/ring])
   for k in range(seg):
    for r in range(ring):a=k*ring+r;b=((k+1)%seg)*ring+r;c=((k+1)%seg)*ring+(r+1)%ring;d=k*ring+(r+1)%ring;faces.extend([(a,b,c),(a,c,d)])
   nw=np.array(norm);nw[:,0]*=flip;prims.append(primitive(world(np.array(pts)),faces,mat,nw,np.array(uv)))
  sign=1 if cz>0 else -1;z=cz+sign*.11
  for k in range(10):
   th=2*np.pi*k/10;aa=world(np.array([[cx,cy,z],[cx+.18*np.cos(th),cy+.18*np.sin(th),z]]));prims.append(rod(aa[0],aa[1],.015,iron,8))
  aa=world(np.array([[cx,cy,z-.015],[cx,cy,z+.015]]));prims.append(rod(aa[0],aa[1],.07,chrome,24))
  # Discrete tread blocks provide geometry variation on close inspection.
  for k in range(48):
   th=2*np.pi*k/48;pt=np.array([cx+.385*np.cos(th),max(.02,cy+.385*np.sin(th)),cz]);ww=world(np.array([pt]))[0];prims.append(box(ww-[.012,.012,.08],ww+[.012,.012,.08],rubber))
 # Cloth seat cushions and exposed cabin floor remain visible through the holes.
 for u in [-.1,.78]:
  for w in [-.44,.44]:
   a=world(np.array([[u-.3,.42,w-.27],[u+.29,.57,w+.27]]));prims.append(box(a.min(0),a.max(0),seat))
   a=world(np.array([[u+.2,.52,w-.27],[u+.32,1.16,w+.27]]));prims.append(box(a.min(0),a.max(0),seat))
 name='V3_Wreck_Car_%02d'%(car+1);mesh(name,prims,{'campus_v3':True,'replacesSourceRange':[first,last],'parkingShiftMeters':shift.tolist(),'damage':'dented refined panels, missing glass, new flattened tires and rusted rims'})
 cars.append({'name':name,'sourceRange':[first,last],'center':(origin+shift).tolist(),'shift':shift.tolist(),'triangles':sum(j['accessors'][p['indices']]['count']//3 for p in prims)})
 print('wreck',car+1,'triangles',cars[-1]['triangles'],flush=True)
manifest['cars']=cars
# All existing light housings get a visible diffuser AND an actual local light.
lights=[];lamp_positions=[]
def light(name,pos,color,intensity,kind='spot',direction=(0,-1,0),ran=12,cone=1.18):
 l={'name':name,'type':kind,'color':list(color),'intensity':intensity};n={'name':name,'translation':list(pos),'extensions':{'KHR_lights_punctual':{'light':len(lights)}}}
 if kind!='directional':l['range']=ran
 if kind=='spot':l['spot']={'innerConeAngle':.5,'outerConeAngle':cone}
 d=np.asarray(direction,float);d/=np.linalg.norm(d);a=np.array([0,0,-1]);axis=np.cross(a,d);dot=np.dot(a,d);q=Rotation.from_rotvec(axis/max(np.linalg.norm(axis),1e-10)*math.acos(np.clip(dot,-1,1))).as_quat() if np.linalg.norm(axis)>1e-9 else ([1,0,0,0] if dot<0 else [0,0,0,1]);n['rotation']=list(q);lights.append(l);roots.append(len(j['nodes']));j['nodes'].append(n);lamp_positions.append({'name':name,'position':list(pos)})
fixtures=[b for b in bounds if b['mesh']==2]
for k,b in enumerate(fixtures):
 x,y,z=b['center'];y=b['min'][1]-.025
 mesh('V3_Interior_Fluorescent_%02d'%k,[box([x-.33,y-.012,z-.33],[x+.33,y,z+.33],white)])
 light('V3_Interior_%02d'%k,[x,y-.12,z],(.72,.87,.82),65,ran=11,cone=1.25)
street=[b for b in bounds if b['mesh']==159]
for k,b in enumerate(street):
 n=next(n for n in base['nodes'] if n.get('extras',{}).get('sourceNode')==b['i']);arr=np.concatenate([data(p).reshape(-1,8) for p in base['meshes'][n['mesh']]['primitives']]);v=arr[:,:3];nor=arr[:,3:6];sel=(nor[:,1]<-.5)&(v[:,1]>b['max'][1]-.75)&(v[:,1]<b['max'][1]-.5);pts=np.unique(np.round(v[sel],5),axis=0);p=pts.mean(0);p[1]=pts[:,1].min()-.012;extent=np.ptp(pts,axis=0)/2;extent[1]=.012;extent[[0,2]]=np.maximum(extent[[0,2]],.10)
 mesh('V3_Street_Fluorescent_%02d'%k,[box(p-extent,p+extent,amber)])
 light('V3_Street_%02d'%k,p-[0,.13,0],(1,.64,.32),430,ran=19,cone=1.05)
for k,(y,z) in enumerate([(5.65,23.3),(2.65,23.3),(-.35,23.3),(1.10,26.65)]):
 x=37.2;mesh('V3_Stair_Fluorescent_%02d'%k,[box([x-.55,y,z-.06],[x+.55,y+.012,z+.06],white),box([x-.59,y+.013,z-.09],[x+.59,y+.10,z+.09],steel),rod([x,y+.10,z],[x,y+.20,z],.012,steel)]);light('V3_Stair_%02d'%k,[x,y-.12,z],(.76,.88,.81),32,ran=8,cone=1.35)
for k,(x,z) in enumerate([(23.5,23),(29,26.5),(37.3,19.8),(29,19.8),(37.2,10.3),(33,23)]):
 y=-.20;mesh('V3_Garage_Fluorescent_%02d'%k,[box([x-.68,y,z-.045],[x+.68,y+.012,z+.045],white),box([x-.72,y+.013,z-.08],[x+.72,y+.1,z+.08],steel),rod([x-.55,y,z],[x-.55,2.72,z],.009,steel,8),rod([x+.55,y,z],[x+.55,2.72,z],.009,steel,8)]);light('V3_Garage_%02d'%k,[x,y-.13,z],(.72,.84,.72),60,ran=10,cone=1.3)
light('V3_Entry',[44.5,5.5,12.5],(1,.61,.31),90,ran=11)
light('V3_Moon',[0,40,0],(.41,.56,.69),1.35,'directional',(.45,-.78,.4))
j['extensions']={'KHR_lights_punctual':{'lights':lights}}
manifest['lighting']={'existingInteriorOn':len(fixtures),'streetlightsOn':len(street),'stairLights':4,'garageLights':6,'total':len(lights),'positions':lamp_positions}
views=[('Basement_Stair',[38.45,-1.35,21.25],[37.2,-1.5,25.7],70),('Stair_Upper',[35.9,4.5,23.3],[36.1,1.6,26],80),('Wreck_Cars',[31.7,-1.35,16.9],[36.2,-1.85,20.7],66),('Street',[28,2,-14],[37.2,5,-7.5],66)]
for name,eye,target,fov in views:
 e=np.array(eye);f=np.array(target)-e;f/=np.linalg.norm(f);r=np.cross(f,[0,1,0]);r/=np.linalg.norm(r);u=np.cross(r,f);idx=len(j['cameras']);j['cameras'].append({'name':'V3_'+name,'type':'perspective','perspective':{'yfov':math.radians(fov),'znear':.05,'zfar':300,'aspectRatio':1.6}});roots.append(len(j['nodes']));j['nodes'].append({'name':'REAL_Camera_'+name,'camera':idx,'translation':eye,'rotation':Rotation.from_matrix(np.column_stack([r,u,-f])).as_quat().tolist()})
# Remove unreachable geometry and binary ranges; node extras preserve source identity.
j['nodes']=[j['nodes'][i] for i in roots];j['scenes']=[{'name':'Campus_Realistic_v3','nodes':list(range(len(j['nodes'])))}]
used=sorted(set(n['mesh'] for n in j['nodes'] if 'mesh' in n));mp={old:new for new,old in enumerate(used)};j['meshes']=[j['meshes'][i] for i in used]
for n in j['nodes']:
 if 'mesh' in n:n['mesh']=mp[n['mesh']]
usedacc=set()
for m in j['meshes']:
 for p in m['primitives']:usedacc.update(p['attributes'].values());usedacc.add(p['indices'])
amap={old:new for new,old in enumerate(sorted(usedacc))};j['accessors']=[j['accessors'][i] for i in sorted(usedacc)]
for m in j['meshes']:
 for p in m['primitives']:p['attributes']={k:amap[v] for k,v in p['attributes'].items()};p['indices']=amap[p['indices']]
usedviews=set(a['bufferView'] for a in j['accessors'])|set(i['bufferView'] for i in j['images']);vmap={old:new for new,old in enumerate(sorted(usedviews))};newbuf=bytearray();newviews=[]
for i in sorted(usedviews):
 v=copy.deepcopy(j['bufferViews'][i]);raw=buf[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']]
 while len(newbuf)%4:newbuf.append(0)
 v['byteOffset']=len(newbuf);newbuf.extend(raw);newviews.append(v)
for a in j['accessors']:a['bufferView']=vmap[a['bufferView']]
for im in j['images']:im['bufferView']=vmap[im['bufferView']]
j['bufferViews']=newviews;buf=newbuf;j['buffers']=[{'byteLength':len(buf)}];j['asset']['generator']='Campus v3: continuous basement stairs, 5 rebuilt wrecks, 48 local lights';j['extras']={'version':3,'units':'meters, Y-up','source':'verified school_realistic_v2.glb','modifiedSourceNodes':changed,'removedSourceNodes':[r['source'] for r in removed if r['source'] is not None]}
manifest['changedSourceNodes']=changed;manifest['removed']=removed;manifest['triangles']=sum(j['accessors'][p['indices']]['count']//3 for m in j['meshes'] for p in m['primitives']);manifest['textureSource']='image-generated albedo; approximate derived normal; not a scanned material'
raw=json.dumps(j,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4);buf+=b'\0'*((-len(buf))%4)
path=OUT+'/school_realistic_v3.glb'
with open(path,'wb') as f:f.write(struct.pack('<III',0x46546c67,2,28+len(raw)+len(buf)));f.write(struct.pack('<II',len(raw),0x4e4f534a));f.write(raw);f.write(struct.pack('<II',len(buf),0x004e4942));f.write(buf)
json.dump(manifest,open(OUT+'/change_report.json','w'),indent=2);json.dump(j,open(ROOT+'/v3_structure.json','w'));print('DONE',os.path.getsize(path),manifest['triangles'],len(lights),'lights',flush=True)
