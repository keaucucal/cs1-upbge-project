import ctypes as C,os,json,struct,io,sys,math
import numpy as np
from PIL import Image
from scipy.spatial.transform import Rotation
os.environ['EGL_PLATFORM']='surfaceless'
E=C.CDLL('libEGL.so.1');G=C.CDLL('libGL.so.1');P=C.c_void_p;I=C.c_int;U=C.c_uint;F=C.c_float

def ef(n,r,args):f=getattr(E,n);f.restype=r;f.argtypes=args;return f
D=ef('eglGetDisplay',P,[P])(None);aa=I();bb=I();ef('eglInitialize',I,[P,C.POINTER(I),C.POINTER(I)])(D,C.byref(aa),C.byref(bb));ef('eglBindAPI',I,[U])(0x30A2);cfg=P();num=I();ef('eglChooseConfig',I,[P,C.POINTER(I),C.POINTER(P),I,C.POINTER(I)])(D,(I*13)(0x3033,1,0x3040,8,0x3024,8,0x3023,8,0x3022,8,0x3025,24,0x3038),C.byref(cfg),1,C.byref(num))
WIDTH=int(os.getenv('RENDER_W','1280'));HEIGHT=int(os.getenv('RENDER_H','800'));surf=ef('eglCreatePbufferSurface',P,[P,P,C.POINTER(I)])(D,cfg,(I*5)(0x3057,WIDTH,0x3056,HEIGHT,0x3038));ctx=ef('eglCreateContext',P,[P,P,P,C.POINTER(I)])(D,cfg,None,(I*1)(0x3038));ef('eglMakeCurrent',I,[P,P,P,P])(D,surf,surf,ctx)
def gl(n,r,args):f=getattr(G,'gl'+n);f.restype=r;f.argtypes=args;globals()[n]=f
for n,r,a in [('GetString',C.c_char_p,[U]),('CreateShader',U,[U]),('ShaderSource',None,[U,I,C.POINTER(C.c_char_p),P]),('CompileShader',None,[U]),('GetShaderiv',None,[U,U,C.POINTER(I)]),('GetShaderInfoLog',None,[U,I,P,C.c_char_p]),('CreateProgram',U,[]),('AttachShader',None,[U,U]),('LinkProgram',None,[U]),('UseProgram',None,[U]),('GetUniformLocation',I,[U,C.c_char_p]),('Uniform1i',None,[I,I]),('Uniform1f',None,[I,F]),('Uniform3f',None,[I,F,F,F]),('Uniform4f',None,[I,F,F,F,F]),('Uniform3fv',None,[I,I,P]),('Uniform4fv',None,[I,I,P]),('UniformMatrix4fv',None,[I,I,U,P]),('GenVertexArrays',None,[I,C.POINTER(U)]),('BindVertexArray',None,[U]),('GenBuffers',None,[I,C.POINTER(U)]),('BindBuffer',None,[U,U]),('BufferData',None,[U,C.c_ssize_t,P,U]),('EnableVertexAttribArray',None,[U]),('VertexAttribPointer',None,[U,I,U,U,I,P]),('DrawArrays',None,[U,I,I]),('GenTextures',None,[I,C.POINTER(U)]),('BindTexture',None,[U,U]),('TexImage2D',None,[U,I,I,I,I,I,U,U,P]),('TexParameteri',None,[U,U,I]),('GenerateMipmap',None,[U]),('ActiveTexture',None,[U]),('Enable',None,[U]),('BlendFunc',None,[U,U]),('DepthMask',None,[U]),('Disable',None,[U]),('Viewport',None,[I,I,I,I]),('ClearColor',None,[F,F,F,F]),('Clear',None,[U]),('ReadPixels',None,[I,I,I,I,U,U,P]),('Finish',None,[]),('GenFramebuffers',None,[I,C.POINTER(U)]),('BindFramebuffer',None,[U,U]),('FramebufferTexture2D',None,[U,U,U,U,I]),('DrawBuffer',None,[U]),('ReadBuffer',None,[U]),('PolygonOffset',None,[F,F])]:gl(n,r,a)
print('GPU',GetString(0x1F02),flush=True)
def program(vs,fs):
 pr=CreateProgram()
 for ty,src in [(0x8B31,vs),(0x8B30,fs)]:
  sh=CreateShader(ty);s=C.c_char_p(src.encode());ShaderSource(sh,1,C.byref(s),None);CompileShader(sh);ok=I();GetShaderiv(sh,0x8B81,C.byref(ok))
  if not ok.value:buf=C.create_string_buffer(9000);GetShaderInfoLog(sh,9000,None,buf);raise RuntimeError(buf.value)
  AttachShader(pr,sh)
 LinkProgram(pr);return pr
VS='''#version 330 core
layout(location=0)in vec3 pos;layout(location=1)in vec3 norm;layout(location=2)in vec2 uv;
uniform mat4 vp;out vec3 w;out vec3 n;out vec2 t;void main(){w=pos;n=norm;t=uv;gl_Position=vp*vec4(pos,1);}'''
FS='''#version 330 core
in vec3 w;in vec3 n;in vec2 t;out vec4 frag;
uniform sampler2D baseTex,normalTex,ormTex,emTex,shadowTex,localShadowTex;
uniform int hasBase,hasNormal,hasOrm,hasEm,lightCount,mode,hasShadow;
uniform vec4 base;uniform vec3 emissive,camera,moonDir,moonColor;uniform float rough,metal,normalScale,exposure;
uniform vec4 lightPos[64],lightColor[64],lightDir[64];uniform mat4 shadowVP;uniform mat4 localVP[64];uniform int localShadowCount;
float shadow(){vec4 v=shadowVP*vec4(w,1);vec3 p=v.xyz/v.w*.5+.5;if(p.x<0||p.x>1||p.y<0||p.y>1||p.z>1)return 1.;float s=0.;vec2 px=1./vec2(textureSize(shadowTex,0));for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){float d=texture(shadowTex,p.xy+vec2(x,y)*px).r;s+=p.z-.0006>d?.16:1.;}return s/9.;}
float localShadow(int i){if(lightDir[i].w<=0.)return 1.;vec4 v=localVP[i]*vec4(w,1.);vec3 p=v.xyz/v.w*.5+.5;if(p.x<0.||p.x>1.||p.y<0.||p.y>1.||p.z>1.)return 1.;vec2 cell=vec2(i%8,i/8);vec2 coord=(p.xy+cell)/8.;vec2 px=vec2(1./4096.);float sum=0.;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){float d=texture(localShadowTex,coord+vec2(x,y)*px).r;sum+=p.z-.0009>d?.06:1.;}return sum/9.;}
vec3 shade(vec3 al,vec3 N,vec3 V,vec3 L,vec3 energy,float r,float m){float nl=max(dot(N,L),0.);if(nl<=0.)return vec3(0);vec3 H=normalize(L+V);float nv=max(dot(N,V),.001),nh=max(dot(N,H),0.),hv=max(dot(H,V),0.);float a=r*r,a2=a*a;float den=nh*nh*(a2-1.)+1.;float D=a2/(3.14159*den*den+.00001);float k=(r+1.)*(r+1.)/8.;float geo=nv/(nv*(1.-k)+k)*nl/(nl*(1.-k)+k);vec3 f0=mix(vec3(.04),al,m);vec3 fres=f0+(1.-f0)*pow(1.-hv,5.);vec3 spec=D*geo*fres/max(4.*nv*nl,.001);return ((1.-fres)*(1.-m)*al/3.14159+spec)*energy*nl;}
void main(){vec4 b=base;if(hasBase==1){vec4 bt=texture(baseTex,t);b*=vec4(pow(bt.rgb,vec3(2.2)),bt.a);}if(b.a<.025)discard;
vec3 N=normalize(n);if(!gl_FrontFacing)N=-N;vec3 V=normalize(camera-w);
if(hasNormal==1){vec3 q1=dFdx(w),q2=dFdy(w);vec2 st1=dFdx(t),st2=dFdy(t);vec3 T=q1*st2.y-q2*st1.y;T=normalize(T-N*dot(N,T));vec3 B=-normalize(cross(N,T));vec3 nn=texture(normalTex,t).xyz*2.-1.;nn.xy*=normalScale;N=normalize(mat3(T,B,N)*nn);}
float r=rough,m=metal,ao=1.;if(hasOrm==1){vec3 orm=texture(ormTex,t).rgb;r*=orm.g;m*=orm.b;ao=orm.r;}r=clamp(r,.09,1.);
vec3 col;if(mode==1){col=b.rgb*(.28+.55*max(dot(N,normalize(vec3(-.4,1.,.6))),0.));}else{col=b.rgb*mix(vec3(.009,.012,.015),vec3(.046,.063,.076),N.y*.5+.5)*ao;col+=shade(b.rgb,N,V,normalize(-moonDir),moonColor,r,m)*(hasShadow==1?shadow():1.);
for(int i=0;i<lightCount;i++){vec3 delta=lightPos[i].xyz-w;float dist=length(delta),range=lightPos[i].w;if(dist>range)continue;vec3 L=delta/max(dist,.001);float att=pow(clamp(1.-pow(dist/range,4.),0.,1.),2.)/max(dist*dist,.20);if(lightDir[i].w>0.){float co=dot(-L,normalize(lightDir[i].xyz));att*=smoothstep(lightDir[i].w,min(.98,lightDir[i].w+.28),co);}col+=shade(b.rgb,N,V,L,lightColor[i].rgb*lightColor[i].a*att*localShadow(i),r,m);}}
vec3 em=emissive;if(hasEm==1)em*=pow(texture(emTex,t).rgb,vec3(2.2));col+=em;
float fog=1.-exp(-length(camera-w)*.010);col=mix(col,vec3(.018,.032,.041),fog);col*=exposure;col=(col*(2.51*col+.03))/(col*(2.43*col+.59)+.14);col=pow(clamp(col,0.,1.),vec3(1./2.2));frag=vec4(col,b.a);}
'''
PR=program(VS,FS);SP=program('#version 330 core\nlayout(location=0)in vec3 pos;uniform mat4 vp;void main(){gl_Position=vp*vec4(pos,1);}','#version 330 core\nvoid main(){}')
def loc(n,pr=PR):return GetUniformLocation(pr,n.encode())
def mat(n,a,pr=PR):aa=np.asarray(a.T,dtype=np.float32).copy();UniformMatrix4fv(loc(n,pr),1,0,aa.ctypes.data)
def look(eye,target,up=[0,1,0]):
 e=np.array(eye,dtype=float);f=np.array(target)-e;f/=np.linalg.norm(f);s=np.cross(f,up);s/=np.linalg.norm(s);u=np.cross(s,f);v=np.eye(4);v[:3,:3]=[s,u,-f];v[:3,3]=-v[:3,:3]@e;return v

def persp(fov,aspect,near,far):
 q=1/math.tan(math.radians(fov)*.5);return np.array([[q/aspect,0,0,0],[0,q,0,0],[0,0,(far+near)/(near-far),2*far*near/(near-far)],[0,0,-1,0]],float)
def orth(l,r,b,t,n,f):return np.array([[2/(r-l),0,0,-(r+l)/(r-l)],[0,2/(t-b),0,-(t+b)/(t-b)],[0,0,-2/(f-n),-(f+n)/(f-n)],[0,0,0,1]],float)
path=sys.argv[1] if len(sys.argv)>1 else 'output/school_horror.glb'
with open(path,'rb') as f:f.read(12);sz,_=struct.unpack('<II',f.read(8));j=json.loads(f.read(sz));sz,_=struct.unpack('<II',f.read(8));binary=f.read(sz)
DTS={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4',5122:'<i2'};NCS={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}
def acc(i):
 a=j['accessors'][i];v=j['bufferViews'][a['bufferView']];d=np.dtype(DTS[a['componentType']]);nc=NCS[a['type']];return np.ndarray((a['count'],nc),d,buffer=binary,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',nc*d.itemsize),d.itemsize)).copy()
local={}
for mi,me in enumerate(j['meshes']):
 arr=[]
 for p in me['primitives']:
  if p.get('mode',4)!=4:continue
  a=p['attributes'];pos=acc(a['POSITION']);nor=acc(a['NORMAL']) if 'NORMAL' in a else np.tile([0,1,0],(len(pos),1));uv=acc(a['TEXCOORD_0']) if 'TEXCOORD_0' in a else np.zeros((len(pos),2));idx=acc(p['indices']).ravel() if 'indices' in p else np.arange(len(pos));matid=p.get('material',0)
  transform=j['materials'][matid].get('pbrMetallicRoughness',{}).get('baseColorTexture',{}).get('extensions',{}).get('KHR_texture_transform')
  if transform:uv=uv*np.array(transform.get('scale',[1,1]))+np.array(transform.get('offset',[0,0]))
  arr.append((matid,pos,nor,uv,idx))
 local[mi]=arr
groups={};W={}
def walk(i,parent):
 node=j['nodes'][i];M=np.eye(4)
 if 'matrix' in node:M=np.array(node['matrix']).reshape(4,4).T
 else:M[:3,:3]=Rotation.from_quat(node.get('rotation',[0,0,0,1])).as_matrix()@np.diag(node.get('scale',[1,1,1]));M[:3,3]=node.get('translation',[0,0,0])
 M=parent@M;W[i]=M
 if 'mesh' in node:
  for mi,pos,nor,uv,idx in local[node['mesh']]:
   pp=pos@M[:3,:3].T+M[:3,3];nn=nor@np.linalg.inv(M[:3,:3]);nn/=np.maximum(np.linalg.norm(nn,axis=1,keepdims=True),1e-10);data=np.concatenate([pp,nn,uv],1)[idx].astype('f4');groups.setdefault(mi,[]).append(data)
 for c in node.get('children',[]):walk(c,M)
for root in j['scenes'][j.get('scene',0)]['nodes']:walk(root,np.eye(4))
VAOS={};count=0
for mi,arr in groups.items():
 data=np.concatenate(arr);vao=U();vbo=U();GenVertexArrays(1,C.byref(vao));BindVertexArray(vao);GenBuffers(1,C.byref(vbo));BindBuffer(0x8892,vbo.value);BufferData(0x8892,data.nbytes,data.ctypes.data,0x88E4)
 for a,n,o in [(0,3,0),(1,3,12),(2,2,24)]:EnableVertexAttribArray(a);VertexAttribPointer(a,n,0x1406,0,32,P(o))
 VAOS[mi]=(vao.value,len(data));count+=len(data)
print('geometry',count//3,'triangles',len(VAOS),'batches',flush=True)
del groups,local
TEX={}
def texture(ix):
 if ix in TEX:return TEX[ix]
 im=j['images'][j['textures'][ix]['source']];v=j['bufferViews'][im['bufferView']];p=Image.open(io.BytesIO(binary[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']])).convert('RGBA');p.thumbnail((2048,2048));data=np.array(p).copy();tt=U();GenTextures(1,C.byref(tt));BindTexture(0x0DE1,tt.value);TexImage2D(0x0DE1,0,0x8058,p.width,p.height,0,0x1908,0x1401,data.ctypes.data);TexParameteri(0x0DE1,0x2801,0x2703);TexParameteri(0x0DE1,0x2800,0x2601);TexParameteri(0x0DE1,0x2802,0x2901);TexParameteri(0x0DE1,0x2803,0x2901);GenerateMipmap(0x0DE1);TEX[ix]=tt.value;return tt.value
for mi in VAOS:
 m=j['materials'][mi];p=m.get('pbrMetallicRoughness',{})
 for x in [p.get('baseColorTexture'),p.get('metallicRoughnessTexture'),m.get('normalTexture'),m.get('emissiveTexture')]:
  if x:texture(x['index'])
print('textures loaded',flush=True)
# A directional shadow map over the building.
S=2048;st=U();GenTextures(1,C.byref(st));BindTexture(0x0DE1,st.value);TexImage2D(0x0DE1,0,0x81A6,S,S,0,0x1902,0x1406,None);TexParameteri(0x0DE1,0x2801,0x2601);TexParameteri(0x0DE1,0x2800,0x2601);TexParameteri(0x0DE1,0x2802,0x812F);TexParameteri(0x0DE1,0x2803,0x812F);fb=U();GenFramebuffers(1,C.byref(fb));BindFramebuffer(0x8D40,fb.value);FramebufferTexture2D(0x8D40,0x8D00,0x0DE1,st.value,0);DrawBuffer(0);ReadBuffer(0);Enable(0x0B71);moon=np.array([.45,-.78,.4]);center=np.array([42,8,28]);svp=orth(-70,70,-65,65,1,210)@look(center-moon*100,center);UseProgram(SP);mat('vp',svp,SP);Viewport(0,0,S,S);Clear(0x100);Enable(0x8037);PolygonOffset(1.3,3)
for mi,(vao,cnt) in VAOS.items():
 if 'Glass' in j['materials'][mi].get('name',''):continue
 BindVertexArray(vao);DrawArrays(4,0,cnt)
Disable(0x8037);BindFramebuffer(0x8D40,0);Viewport(0,0,WIDTH,HEIGHT);UseProgram(PR);mat('shadowVP',svp);ActiveTexture(0x84C0+4);BindTexture(0x0DE1,st.value);Uniform1i(loc('shadowTex'),4);Uniform1i(loc('hasShadow'),1)
LP=[];LC=[];LD=[];mooncolor=[.26,.37,.52]
for i,node in enumerate(j['nodes']):
 le=node.get('extensions',{}).get('KHR_lights_punctual')
 if le is None:continue
 l=j['extensions']['KHR_lights_punctual']['lights'][le['light']];matw=W[i]
 if l['type']=='directional':mooncolor=(np.array(l.get('color',[1,1,1]))*l.get('intensity',1)).tolist();continue
 LP.append(list(matw[:3,3])+[l.get('range',20)]);LC.append(l.get('color',[1,1,1])+[l.get('intensity',1)]);LD.append(list(matw[:3,:3]@np.array([0,0,-1]))+[math.cos(l.get('spot',{}).get('outerConeAngle',1.3)) if l['type']=='spot' else -1])
for name,data in [('lightPos',LP),('lightColor',LC),('lightDir',LD)]:
 a=np.array(data,dtype='f4');Uniform4fv(loc(name+'[0]'),len(a),a.ctypes.data)
# Atlas with one physically located shadow view for each spot light.
SZ=4096;lt=U();GenTextures(1,C.byref(lt));BindTexture(0x0DE1,lt.value);TexImage2D(0x0DE1,0,0x81A6,SZ,SZ,0,0x1902,0x1406,None);TexParameteri(0x0DE1,0x2801,0x2600);TexParameteri(0x0DE1,0x2800,0x2600);TexParameteri(0x0DE1,0x2802,0x812F);TexParameteri(0x0DE1,0x2803,0x812F);BindFramebuffer(0x8D40,fb.value);FramebufferTexture2D(0x8D40,0x8D00,0x0DE1,lt.value,0);Clear(0x100);UseProgram(SP);Enable(0x8037);PolygonOffset(1.5,3.);localvps=[]
for i,(pos,direction) in enumerate(zip(LP,LD)):
 if direction[3]>0:
  p=np.array(pos[:3]);di=np.array(direction[:3]);v=persp(math.degrees(math.acos(direction[3]))*2,1,.06,pos[3])@look(p,p+di,[0,0,1] if abs(di[1])>.95 else [0,1,0]);localvps.append(v);Viewport((i%8)*512,(i//8)*512,512,512);mat('vp',v,SP)
  for mi,(vao,cnt) in VAOS.items():
   # Don't let the light's diffuser shadow its own emitter.
   if any(t in j['materials'][mi].get('name','') for t in ['Fluorescent','Glass']):continue
   BindVertexArray(vao);DrawArrays(4,0,cnt)
 else:localvps.append(np.eye(4))
Disable(0x8037);BindFramebuffer(0x8D40,0);Viewport(0,0,WIDTH,HEIGHT);UseProgram(PR);aa=np.array([v.T for v in localvps],dtype='f4');UniformMatrix4fv(loc('localVP[0]'),len(aa),0,aa.ctypes.data);ActiveTexture(0x84C0+5);BindTexture(0x0DE1,lt.value);Uniform1i(loc('localShadowTex'),5);ActiveTexture(0x84C0+4);BindTexture(0x0DE1,st.value)
Uniform1i(loc('lightCount'),len(LP));Uniform3f(loc('moonDir'),*moon);Uniform3f(loc('moonColor'),*mooncolor)
views=json.loads(os.getenv('VIEWS','[]')) or [{'name':'exterior','eye':[98,32,-35],'target':[42,10,28],'fov':55},{'name':'courtyard','eye':[42,4.65,30],'target':[44,6,48],'fov':70},{'name':'corridor','eye':[32.15,4.62,19],'target':[32.15,4.45,46],'fov':75}]
for view in views:
 ClearColor(.018,.027,.034,1);Clear(0x4000|0x100);UseProgram(PR);Uniform1i(loc('mode'),int(os.getenv('CLAY','0')));Uniform1f(loc('exposure'),view.get('exposure',1.4));Uniform3f(loc('camera'),*view['eye']);mat('vp',persp(view.get('fov',60),WIDTH/HEIGHT,.08,300)@look(view['eye'],view['target']))
 for mi,(vao,cnt) in sorted(VAOS.items(),key=lambda item:j['materials'][item[0]].get('alphaMode','OPAQUE')=='BLEND'):
  if j['materials'][mi].get('alphaMode')=='BLEND':Enable(0x0BE2);BlendFunc(0x0302,0x0303);DepthMask(0)
  else:Disable(0x0BE2);DepthMask(1)
  m=j['materials'][mi];p=m.get('pbrMetallicRoughness',{});Uniform4f(loc('base'),*p.get('baseColorFactor',[1,1,1,1]));Uniform1f(loc('rough'),p.get('roughnessFactor',1));Uniform1f(loc('metal'),p.get('metallicFactor',1));Uniform1f(loc('normalScale'),m.get('normalTexture',{}).get('scale',1));em=np.array(m.get('emissiveFactor',[0,0,0]))*m.get('extensions',{}).get('KHR_materials_emissive_strength',{}).get('emissiveStrength',1);Uniform3f(loc('emissive'),*em)
  for unit,(texname,has,texinfo) in enumerate([('baseTex','hasBase',p.get('baseColorTexture')),('normalTex','hasNormal',m.get('normalTexture')),('ormTex','hasOrm',p.get('metallicRoughnessTexture')),('emTex','hasEm',m.get('emissiveTexture'))]):
   Uniform1i(loc(has),int(texinfo is not None));Uniform1i(loc(texname),unit);ActiveTexture(0x84C0+unit);BindTexture(0x0DE1,TEX[texinfo['index']] if texinfo else 0)
  BindVertexArray(vao);DrawArrays(4,0,cnt)
 DepthMask(1);Disable(0x0BE2);Finish();img=np.empty((HEIGHT,WIDTH,4),dtype=np.uint8);ReadPixels(0,0,WIDTH,HEIGHT,0x1908,0x1401,img.ctypes.data);outfile=os.getenv('RENDER_OUT','output')+'/'+view['name']+'.png';Image.fromarray(img[::-1,:,:3]).save(outfile+'.tmp',format='PNG');os.replace(outfile+'.tmp',outfile);check=Image.open(outfile);check.load();print('rendered and verified',outfile,flush=True)
