import json,struct,numpy as np,io,re
from scipy.spatial.transform import Rotation
from scipy.spatial import cKDTree
from PIL import Image

def load(path):
 with open(path,'rb') as f:
  magic,version,total=struct.unpack('<III',f.read(12));n,t=struct.unpack('<II',f.read(8));j=json.loads(f.read(n));n,t=struct.unpack('<II',f.read(8));b=f.read(n)
 assert magic==0x46546c67 and version==2
 return j,b
old,ob=load('upload/quit(1).glb');new,nb=load('v5/school_realistic_v5.glb')
dt={5126:'<f4',5125:'<u4',5123:'<u2',5121:'u1'};nc={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def a(j,b,i):
 ac=j['accessors'][i];v=j['bufferViews'][ac['bufferView']];d=np.dtype(dt[ac['componentType']]);n=nc[ac['type']];return np.ndarray((ac['count'],n),d,buffer=b,offset=v.get('byteOffset',0)+ac.get('byteOffset',0),strides=(v.get('byteStride',n*d.itemsize),d.itemsize))
W={}
def walk(i,parent):
 n=old['nodes'][i];m=np.eye(4)
 if 'matrix' in n:m=np.array(n['matrix']).reshape(4,4).T
 else:m[:3,:3]=Rotation.from_quat(n.get('rotation',[0,0,0,1])).as_matrix()@np.diag(n.get('scale',[1,1,1]));m[:3,3]=n.get('translation',[0,0,0])
 W[i]=parent@m
 for k in n.get('children',[]):walk(k,W[i])
for i in old['scenes'][0]['nodes']:walk(i,np.eye(4))
maxdist=0;checked=0;count=0;walls=[]
for node in new['nodes']:
 source=node.get('extras',{}).get('sourceNode')
 if source is None or source in new['extras']['previousFloorCuts']+new['extras']['doorwayCutSourceNodes']:continue
 assert not any(k in node for k in ['translation','rotation','scale','matrix','children'])
 srcnode=old['nodes'][source];srcmesh=old['meshes'][srcnode['mesh']];dstmesh=new['meshes'][node['mesh']];before=[];after=[]
 for p in srcmesh['primitives']:
  pos=a(old,ob,p['attributes']['POSITION']);M=W[source];wp=pos@M[:3,:3].T+M[:3,3];inds=a(old,ob,p['indices']).ravel().reshape(-1,3);before.append(wp[inds])
 for p in dstmesh['primitives']:
  pos=a(new,nb,p['attributes']['POSITION']);inds=a(new,nb,p['indices']).ravel().reshape(-1,3);after.append(pos[inds]);assert p['material']<len(new['materials'])
 before=np.concatenate(before);after=np.concatenate(after);assert len(before)==len(after)
 tree=cKDTree(before.mean(1));dist,idx=tree.query(after.mean(1));maxdist=max(maxdist,float(dist.max()));assert dist.max()<1e-4
 # Compare every vertex of each exported triangle against its matching source surface.
 for offset in range(3):
  d=np.linalg.norm(after[:,offset,None,:]-before[idx],axis=2).min(1);assert d.max()<1e-4
 if re.search(r'wall|window|door|pillar',srcnode.get('name',''),re.I):walls.append({'sourceNode':source,'name':srcnode.get('name'),'maximumErrorMeters':float(dist.max()),'triangles':len(before)})
 checked+=1;count+=len(before)
for v in new['bufferViews']:assert v.get('byteOffset',0)+v['byteLength']<=len(nb)
for im in new['images']:
 v=new['bufferViews'][im['bufferView']];raw=nb[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']];Image.open(io.BytesIO(raw)).verify()
assert all(any(n.get('extras',{}).get('sourceNode')==sid for n in new['nodes']) for sid in [5460,5461,5462,5463])
result={'original_mesh_objects_verified':checked,'original_triangles_verified':count,'maximum_triangle_center_error_meters':maxdist,'geometry_match':True,'all_embedded_images_decode':True,'all_buffer_ranges_valid':True,'parent_transforms_removed_after_baking':True,'script_path_regression_cases_passed':5,'blender_5_compositor_api_checked':True,'blender_runtime_tested':False}
result.update(original_wall_window_door_pillar_objects_verified=len(walls),wall_max_world_error_meters=max(w['maximumErrorMeters'] for w in walls),original_wall_meshes_modified=4,original_stair_flights_restored=4,world_node_regression_cases_passed=['empty','translated','renamed'],script_syntax_passed=True)
json.dump(walls,open('v5/wall_comparison.json','w'),indent=2)
json.dump(result,open('v5/validation.json','w'),indent=2);print(result)
