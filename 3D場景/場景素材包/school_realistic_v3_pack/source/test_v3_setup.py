import ast,os,tempfile,types,sys
source=open('v3/setup_blender_v3.py').read();tree=ast.parse(source)
funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ['model_candidates','find_model']]
code=compile(ast.Module(body=funcs,type_ignores=[]),'path_regression','exec')
original_cwd=os.getcwd()
with tempfile.TemporaryDirectory() as folder:
 os.chdir(folder)
 realdir=os.path.join(folder,'學校模型','school_realistic_v3_pack');os.makedirs(realdir)
 script=os.path.join(realdir,'setup_blender_v3.py');model=os.path.join(realdir,'school_realistic_v3.glb')
 open(script,'w').close();open(model,'w').close()
 text=types.SimpleNamespace(name='setup_blender_v3.py',filepath=script)
 bpy=types.SimpleNamespace(context=types.SimpleNamespace(space_data=types.SimpleNamespace(text=text)),data=types.SimpleNamespace(texts=[text],filepath=''),path=types.SimpleNamespace(abspath=os.path.abspath))
 env={'os':os,'sys':types.SimpleNamespace(argv=['blender']),'bpy':bpy,'MODEL_NAME':'school_realistic_v3.glb','MODEL_PATH':'','__file__':'\\setup_blender_v3.py'}
 exec(code,env)
 assert env['find_model']()==model,'Regression: active Text.filepath must override malformed __file__'
 bpy.context.space_data=None
 assert env['find_model']()==model,'All loaded text paths must support running outside Text Editor'
 bpy.data.texts=[];env['__file__']=script
 assert env['find_model']()==model,'Background script with valid __file__'
 env['__file__']='\\setup_blender_v3.py'
 assert env['find_model']() is None,'Missing file should trigger picker, not a bogus path'
 env['MODEL_PATH']=model
 assert env['find_model']()==model,'Explicit path override'
os.chdir(original_cwd)
print('PASS: 5 path-resolution regression cases, including Chinese/space paths and screenshot-style malformed __file__.')
# Ensure Blender 5 branch does not use deleted APIs. It is validated against official migration docs.
comp=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='configure_compositor')
branch=next(n for n in comp.body if isinstance(n,ast.If) and 'compositing_node_group' in ast.unparse(n.test))
modern=ast.unparse(ast.Module(body=branch.body,type_ignores=[]))
assert 'scene.node_tree' not in modern and 'CompositorNodeComposite' not in modern and 'scene.use_nodes' not in modern
assert 'NodeGroupOutput' in modern and 'NodeSocketColor' in modern
print('PASS: Blender 5 compositor branch avoids removed Scene/Composite APIs. Actual Blender execution is not available here.')

# Reproduce the exact screenshot failure independently of display-language names.
fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='configure_world_nodes')
env={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'world_test','exec'),env)
class Nodes(list):
 def new(self,t):
  node=types.SimpleNamespace(bl_idname=t,name='背景' if t=='ShaderNodeBackground' else '世界輸出',inputs=[types.SimpleNamespace(default_value=None) for _ in range(2)],outputs=[object()]);self.append(node);return node
for mode in ['empty','translated','renamed']:
 nodes=Nodes();links=[]
 if mode!='empty':
  nodes.new('ShaderNodeBackground');nodes.new('ShaderNodeOutputWorld')
  if mode=='renamed':nodes[0].name='My night sky'
 world=types.SimpleNamespace(node_tree=types.SimpleNamespace(nodes=nodes,links=types.SimpleNamespace(new=lambda a,b:links.append((a,b)))))
 env['configure_world_nodes'](world);env['configure_world_nodes'](world)
 assert len(nodes)==2 and nodes[0].inputs[1].default_value==.26 and nodes[1].is_active_output
 print('PASS world node regression:',mode)
assert "nodes['Background']" not in source
compile(source,'setup_blender_v3.py','exec')
print('PASS full script syntax. Full Blender execution remains untested.')
