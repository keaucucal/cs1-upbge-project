import os,json,struct,ast,copy,math
import numpy as np
ROOT=os.path.dirname(os.path.abspath(__file__));OUT=ROOT+'/v5';os.makedirs(OUT+'/previews',exist_ok=True)
raw=open(ROOT+'/v4/school_realistic_v4.glb','rb').read();assert len(raw)==struct.unpack_from('<I',raw,8)[0];s=struct.unpack_from('<I',raw,12)[0];j=json.loads(raw[20:20+s]);buf=bytearray(raw[28+s:]);base=copy.deepcopy(j)
source=open(ROOT+'/build_v3.py').read()
for f in ast.parse(source).body:
 if isinstance(f,ast.FunctionDef) and f.name in ['readacc','bv','acc','primitive','mesh','box','rod','data','clip_half','subtract_box','material']:exec(compile(ast.Module(body=[f],type_ignores=[]),'utils','exec'))
roots=j['scenes'][0]['nodes'];added=[];changed=[]
M={m['name']:i for i,m in enumerate(j['materials'])};rust=M['V3_Wreck_Paint'];concrete=M['REAL_Damp_Concrete'];steel=M['REAL_Blackened_Steel'];plaster=M['REAL_Peeling_Plaster']
green=material('V5_Exit_Green',(.015,.35,.11),.5,0,2.5);white=material('V5_Exit_White',(.8,1,.85),.4,0,3);red=material('V5_Fire_Cabinet',(.34,.018,.012),.55,.2);led=material('V5_Fire_Indicator',(1,.045,.012),.4,0,4);arrow=material('V5_Wayfinding_Yellow',(.63,.52,.18),.8)
# Two explicit doorways connect the existing L stairs to the lower pair.
doors=[([39.65,-.05,25.4],[40.08,2.35,26.95]),([35.05,-.05,22.4],[36.95,2.35,22.85])]
for n in j['nodes']:
 sid=n.get('extras',{}).get('sourceNode')
 if sid not in [2779,2782,2783,2784]:continue
 prims=[]
 for p in j['meshes'][n['mesh']]['primitives']:
  new=[]
  for tri in data(p):
   polys=[tri]
   for lo,hi in doors:
    nxt=[]
    for t in polys:
     tp=np.asarray(t)[:,:3]
     if np.all(tp.max(0)>lo) and np.all(tp.min(0)<hi):nxt.extend(subtract_box(t,lo,hi))
     else:nxt.append(t)
    polys=nxt
   new.extend(polys)
  if new:
   ar=np.array(new).reshape(-1,8);prims.append(primitive(ar[:,:3],np.arange(len(ar)).reshape(-1,3),p['material'],ar[:,3:6],ar[:,6:]))
 j['meshes'][n['mesh']]['primitives']=prims;changed.append(sid)
# Continuous intermediate landing and return corridor; floor stays at y=0.
mesh('V5_Middle_Return_Walkway',[
 box([39.65,-.17,21.0],[41.04,0,27.25],concrete),
 box([34.9,-.17,21.0],[39.65,0,22.84],concrete)],{'campus_v5':True,'purpose':'continuous middle landing to basement stair entrance'})
# Close the 4cm gaps before each turning landing, and side gap into the next flight.
mesh('V5_Stair_Landing_Seams',[
 box([34.80,1.35,25.08],[37.36,1.50,25.18],concrete),box([34.80,-1.65,25.08],[37.36,-1.5,25.18],concrete)],{'campus_v5':True})
# Edge guards stop short of the stair entry and doors.
mesh('V5_Return_Walkway_Guards',[
 rod([34.95,.95,21.05],[40.95,.95,21.05],.035,steel),
 *[rod([x,0,21.05],[x,.95,21.05],.025,steel) for x in np.linspace(34.95,40.95,9)],
 rod([40.96,.95,24.6],[40.96,.95,27.2],.03,steel),
 *[rod([40.96,0,z],[40.96,.95,z],.025,steel) for z in [24.6,25.5,26.4,27.2]]],{'campus_v5':True})
lights=j['extensions']['KHR_lights_punctual']['lights']
for l in lights:
 name=l.get('name','')
 if l['type']=='directional':l['intensity']=3.2;l['color']=[.62,.76,1]
 elif 'Interior' in name:l['intensity']*=2.6
 elif 'Street' in name:l['intensity']*=1.7
 elif 'Garage' in name:l['intensity']*=2.5
 elif 'Stair' in name:l['intensity']*=3.0

def point(name,pos,color,power,ran):
 roots.append(len(j['nodes']));j['nodes'].append({'name':name,'translation':list(pos),'extensions':{'KHR_lights_punctual':{'light':len(lights)}}});lights.append({'name':name,'type':'point','color':color,'intensity':power,'range':ran})
# EXIT glyphs built as readable geometric strokes, not external image dependencies.
glyphs={'E':['111','100','110','100','111'],'X':['101','101','010','101','101'],'I':['111','010','010','010','111'],'T':['111','010','010','010','010']}
def sign(name,center,face='z',direction=-1):
 c=np.array(center,float);u=np.array([1,0,0]) if face=='z' else (np.array([-1,0,0]) if face=='negz' else np.array([0,0,1]));v=np.array([0,1,0]);normal=np.cross(u,v);parts=[]
 def rect(x0,y0,x1,y1,mat,dep=0):
  q=np.array([c+u*x+v*y+normal*dep for x,y in [(x0,y0),(x1,y0),(x1,y1),(x0,y1)]]);parts.append(primitive(q,[(0,1,2),(0,2,3)],mat))
 rect(-.65,-.22,.65,.22,steel);rect(-.62,-.195,.62,.195,green,.008)
 for k,char in enumerate('EXIT'):
  for row,line in enumerate(glyphs[char]):
   for col,on in enumerate(line):
    if on=='1':x=-.18+k*.18+col*.045;y=.115-row*.048;rect(x,y-.04,x+.039,y,white,.012)
 # Left arrow and doorway pictogram.
 pts=[[-.51,0],[-.39,.12],[-.39,.045],[-.25,.045],[-.25,-.045],[-.39,-.045],[-.39,-.12]]
 if direction>0:pts=[[-.76-x,y] for x,y in pts]
 q=np.array([c+u*x+v*y+normal*.013 for x,y in pts]);parts.append(primitive(q,[(0,1,2),(0,2,3),(0,3,4),(0,4,5),(0,5,6)],white))
 mesh(name,parts,{'campus_v5':True});point(name+'_Glow',c+normal*.24,[.2,1,.48],3,5)
sign('V5_EXIT_Basement_Entry',[36,2.5,22.40],face='negz')
sign('V5_EXIT_Middle_Door',[40.08,2.52,26.15],face='x')
sign('V5_EXIT_Main',[33,5.35,21.85],face='negz')
sign('V5_EXIT_Garage',[40.5,-.5,24.1],face='x')
# Wall-mounted fire-hose cabinet in the ground-floor public corridor.
mesh('V5_Fire_Hose_Cabinet',[
 box([33.15,3.30,21.61],[33.90,4.65,21.84],red),
 box([33.20,3.36,21.59],[33.85,4.59,21.61],steel),
 box([33.23,3.39,21.57],[33.82,4.56,21.59],red),
 box([33.72,3.85,21.54],[33.76,4.05,21.57],steel),
 box([33.43,4.73,21.60],[33.62,4.86,21.74],led),
 box([33.45,4.17,21.555],[33.60,4.22,21.57],white),
 box([33.50,4.12,21.555],[33.55,4.27,21.57],white)],{'campus_v5':True})
point('V5_Fire_Cabinet_Glow',[33.52,4.76,21.35],[1,.16,.07],10,4)
for name,pos,power,ran in [('Middle_Return',[40.5,2.15,24],60,7),('Middle_Entry',[36,2.1,21.55],50,6),('Courtyard_Fill',[43,9,30],180,24),('Lower_Fill',[38,-.5,23.5],45,9)]:point('V5_'+name,pos,[.57,.72,1],power,ran)
# A distant moon disc provides a visible celestial source as well as directional illumination.
moonmat=material('V5_Moon_Disc',(.65,.76,1),.8,0,3)
c=np.array([-10,80,-65.]);n=np.array([42,5,28])-c;n/=np.linalg.norm(n);u=np.cross(n,[0,1,0]);u/=np.linalg.norm(u);v=np.cross(n,u);verts=[c]+[c+2.1*(u*math.cos(t)+v*math.sin(t)) for t in np.linspace(0,2*math.pi,65)[:-1]]
mesh('V5_Visible_Moon', [primitive(verts,[(0,k+1,(k+1)%64+1) for k in range(64)],moonmat)],{'campus_v5':True})
# Put the cabinet on the solid left jamb, leaving the existing doorway clear.
for n in j['nodes']:
 if n['name']=='V5_Fire_Hose_Cabinet':
  for p in j['meshes'][n['mesh']]['primitives']:
   ar=data(p).reshape(-1,8);ar[:,0]=(ar[:,0]-33.525)*(2/3)+33.97
   p.update(primitive(ar[:,:3],np.arange(len(ar)).reshape(-1,3),p['material'],ar[:,3:6],ar[:,6:]))
 if n['name']=='V5_Fire_Cabinet_Glow':n['translation'][0]=33.97
 le=n.get('extensions',{}).get('KHR_lights_punctual')
 if le:
  l=lights[le['light']]
  if 'Stair' in n['name'] or n['name'] in ['V5_Middle_Return','V5_Middle_Entry','V5_Lower_Fill']:
   l['type']='spot';l['spot']={'innerConeAngle':.65,'outerConeAngle':1.38};n['rotation']=[-2**-.5,0,0,2**-.5]
# Compact binary, keeping all untouched vertex positions exactly.
start=source.index("j['nodes']=[j['nodes'][i] for i in roots]");end=source.index("j['bufferViews']=newviews",start);exec(source[start:end]);j['bufferViews']=newviews;buf=newbuf;j['buffers']=[{'byteLength':len(buf)}];j['scenes'][0]['name']='Campus_Realistic_v5';j['asset']['generator']='Campus v5 continuous stair access and brighter night';j['extras']={'version':5,'doorwayCutSourceNodes':changed,'previousFloorCuts':base['extras']['modifiedSourceNodes']}
raw=json.dumps(j,separators=(',',':')).encode();raw+=b' '*((-len(raw))%4);buf+=b'\0'*((-len(buf))%4)
with open(OUT+'/school_realistic_v5.glb','wb') as f:f.write(struct.pack('<III',0x46546c67,2,28+len(raw)+len(buf)));f.write(struct.pack('<II',len(raw),0x4e4f534a));f.write(raw);f.write(struct.pack('<II',len(buf),0x004e4942));f.write(buf)
json.dump({'version':5,'doorwayCutSourceNodes':changed,'lights':len(lights),'newObjects':added,'route':'ground L stairs -> middle door -> return corridor -> basement L stairs'},open(OUT+'/change_report.json','w'),indent=2);print('built',len(lights),'lights',flush=True)
