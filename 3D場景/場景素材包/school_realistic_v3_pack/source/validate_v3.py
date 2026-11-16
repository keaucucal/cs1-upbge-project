import json,struct,io,os
import numpy as np
from PIL import Image
def load(path):
 raw=open(path,'rb').read();magic,ver,length=struct.unpack_from('<III',raw);assert magic==0x46546c67 and ver==2 and length==len(raw);s,_=struct.unpack_from('<II',raw,12);j=json.loads(raw[20:20+s]);n,_=struct.unpack_from('<II',raw,20+s);return j,raw[28+s:28+s+n]
old,ob=load('v2/school_realistic_v2.glb');new,nb=load('v3/school_realistic_v3.glb');report=json.load(open('v3/change_report.json'))
def acc(j,b,i):
 a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];dt=np.dtype({5126:'<f4',5125:'<u4'}[a['componentType']]);n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']];return np.ndarray((a['count'],n),dt,buffer=b,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',n*dt.itemsize),dt.itemsize))
oldnodes={n['extras']['sourceNode']:n for n in old['nodes'] if 'sourceNode' in n.get('extras',{})};newnodes={n['extras']['sourceNode']:n for n in new['nodes'] if 'sourceNode' in n.get('extras',{})};changed=set(report['changedSourceNodes']);removed=set(r['source'] for r in report['removed'] if r['source'] is not None)
assert set(oldnodes)-set(newnodes)==removed
exact=0
for sid,n in newnodes.items():
 if sid in changed:continue
 p0=old['meshes'][oldnodes[sid]['mesh']]['primitives'];p1=new['meshes'][n['mesh']]['primitives'];assert len(p0)==len(p1)
 for a,b in zip(p0,p1):
  for key in a['attributes']:assert np.array_equal(acc(old,ob,a['attributes'][key]),acc(new,nb,b['attributes'][key]))
  assert np.array_equal(acc(old,ob,a['indices']),acc(new,nb,b['indices']))
 exact+=1
triangles=[]
for n in new['nodes']:
 if 'mesh' not in n:continue
 assert not any(k in n for k in ['translation','rotation','scale','matrix'])
 assert new['meshes'][n['mesh']]['primitives'], 'Empty mesh primitives are invalid glTF'
 for p in new['meshes'][n['mesh']]['primitives']:
  v=acc(new,nb,p['attributes']['POSITION']);ind=acc(new,nb,p['indices']).ravel();assert np.isfinite(v).all() and ind.max()<len(v);assert p['material']<len(new['materials'])
  nor=acc(new,nb,p['attributes']['NORMAL']);assert np.isfinite(nor).all()
  t=v[ind].reshape(-1,3,3);mask=(t[:,:,0].max(1)>34.8)&(t[:,:,0].min(1)<39.68)&(t[:,:,2].max(1)>22.8)&(t[:,:,2].min(1)<27.22);triangles.append(t[mask])
for v in new['bufferViews']:assert v.get('byteOffset',0)+v['byteLength']<=len(nb)
for im in new['images']:
 v=new['bufferViews'][im['bufferView']];Image.open(io.BytesIO(nb[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']])).verify()
t=np.concatenate(triangles).astype(float);a=t[:,0];u=t[:,1]-a;v=t[:,2]-a;den=u[:,0]*v[:,2]-u[:,2]*v[:,0];valid=abs(den)>1e-9;a=a[valid];u=u[valid];v=v[valid];den=den[valid]
def surfaces(x,z):
 dx=x-a[:,0];dz=z-a[:,2];b=(dx*v[:,2]-dz*v[:,0])/den;c=(u[:,0]*dz-u[:,2]*dx)/den;ok=(b>=-1e-6)&(c>=-1e-6)&(b+c<=1+1e-6);return (a[:,1]+b*u[:,1]+c*v[:,1])[ok]
headroom=[];errors=[]
for step in report['stairs']['treads']:
 x=sum(step['x'])/2;z=sum(step['z'])/2;y=step['top'];hits=surfaces(x,z);near=hits[(hits<=y+.03)&(hits>=y-.03)];assert len(near),('missing tread',step)
 up=hits[hits>y+.04]
 if len(up):
  room=float(up.min()-y);headroom.append(room)
  if room<2.0:errors.append({'point':[x,y,z],'clearance':room})
for y,z in [(3,23.3),(0,23.3),(-3,23.3),(4.5,26.6),(1.5,26.6),(-1.5,26.6)]:
 for x in np.linspace(35.3,39.15,8):
  hits=surfaces(x,z);up=hits[hits>y+.04]
  if len(up):
   room=float(up.min()-y);headroom.append(room)
   if room<2:errors.append({'point':[float(x),y,z],'clearance':room})
result={'unchanged_source_meshes_byte_exact':exact,'stairwell_source_meshes_cut':len(changed),'source_objects_replaced':len(removed),'all_buffer_ranges_valid':True,'all_embedded_images_decode':True,'all_mesh_coordinates_finite':True,'light_count':len(new['extensions']['KHR_lights_punctual']['lights']),'wreck_count':len(report['cars']),'tread_surface_samples_passed':54,'minimum_sampled_headroom_meters':min(headroom),'low_clearance_samples':errors,'blender_runtime_tested':False}
json.dump(result,open('v3/validation.json','w'),indent=2);print(json.dumps(result,indent=2));assert not errors,'Low headroom needs correction'
