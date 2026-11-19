"""Native UPBGE diagnostic component: ray/floor checks, not a keyboard playtest.

Loaded only by scripts/validate_native.py into an unsaved diagnostic copy.
"""
import bge, json, traceback
from pathlib import Path
from dataclasses import asdict
from collections import OrderedDict
from mathutils import Vector
import escape_runtime

class NativeSmoke(bge.types.KX_PythonComponent):
    args = OrderedDict()
    def start(self,args):
        self.scene=bge.logic.getCurrentScene()
        self.events=[]
        self.frame=0
        self.start_time=bge.logic.getRealTime()
        self.step=0
        self.ending=None
        self.playing_frame=None
        self.held_intro=False
        self.actions=[('office_door',(38,-16,3.7)),('key',(121.8,.75,.7)),('crowbar',(119.15,4.3,.7)),('room_return',(118.6,.9,.7)),('power_door',(42,-16,3.7)),('power_panel',(158.8,2.25,.7)),('room_return',(158.8,.85,.7)),('lab_door',(45,-16,3.7)),('usb',(198.3,.8,.7)),('computer',(200.95,1.0,.7)),('room_return',(198.3,.8,.7)),('exit',(33,-20,3.7))]
    def record(self,kind,**fields):
        self.events.append(dict(kind=kind,**fields))
        print('NATIVE_SMOKE',self.events[-1],flush=True)
        (ARTIFACT_ROOT / 'native-gameplay.json').write_text(json.dumps(self.events,ensure_ascii=False,indent=2))
    def update(self):
        self.frame+=1
        try:
            if bge.logic.getRealTime()-self.start_time>120:
                raise RuntimeError('Native validation timed out')
            if self.ending is not None:
                if self.frame-self.ending==5: bge.logic.endGame()
                return
            if self.frame==5:
                ui=self.scene.objects['Delta Round UI'].components[0]
                self.record('ui_start',phase=ui.object['round_phase'])
                ui.activate('start')
            ui=self.scene.objects['Delta Round UI'].components[0]
            if DIAGNOSTIC_SKIP and self.frame==30:
                if ui.movie: ui.movie.close()
                ui.movie=None
                ui.object['round_phase']='playing'
                ui.sync_phase()
                self.record('diagnostic_skip',note='Fast mode bypasses UI input skip; covered separately')
            if self.playing_frame is None:
                if ui.object['round_phase'] != 'playing':
                    if ui.intro_error: raise RuntimeError(ui.intro_error)
                    return
                self.playing_frame=self.frame
                self.record('intro_finished',phase=ui.object['round_phase'])
            tick=self.frame-self.playing_frame+60
            if tick%30==20:
                player=self.scene.objects['球體']
                floor,point,normal=player.rayCast(player.worldPosition-Vector((0,0,2)),player.worldPosition+Vector((0,0,.1)),2.1,'',0,0)
                self.record('transition_floor',scene=escape_runtime.get_round().view().scene,spawn=escape_runtime.get_round().view().spawn,position=list(player.worldPosition),floor=floor.name if floor else None)
                if floor is None: raise RuntimeError('No floor under transition spawn')
            if tick<60: return
            if tick%30==0:
                if self.step>=len(self.actions):
                    self.record('done',view=asdict(escape_runtime.get_round().view()),phase=ui.object['round_phase'])
                    bge.render.makeScreenshot(str(ARTIFACT_ROOT / 'success.png'))
                    self.ending=self.frame
                    return
                identity,position=self.actions[self.step]
                self.scene.objects['球體'].worldPosition=position
                self.scene.objects['球體'].worldLinearVelocity=(0,0,0)
                return
            if tick%30!=15: return
            identity,position=self.actions[self.step]
            game=escape_runtime.get_round()
            player=self.scene.objects['球體']
            hit,point,normal=player.rayCast(player.worldPosition-Vector((0,0,2)),player.worldPosition+Vector((0,0,.1)),2.1,'',0,0)
            self.record('floor',room=game.view().scene,position=list(player.worldPosition),floor=hit.name if hit else None)
            if hit is None: raise RuntimeError('No supporting floor')
            candidates=[o for o in self.scene.objects if o.get('escape_target')==identity and o.get('escape_room')==game.view().scene]
            if not candidates: raise RuntimeError('No target '+identity+' in '+game.view().scene)
            camera=self.scene.objects['REAL_Camera_Courtyard']
            obj=next((o for o in candidates if o.get('escape_hitbox')), min(candidates,key=lambda o:(o.worldPosition-camera.worldPosition).length))
            destination=obj.worldPosition.copy()
            if obj.meshes:
                mesh=obj.meshes[0]
                verts=[obj.worldTransform @ mesh.getVertex(i,j).XYZ for i in range(len(mesh.materials)) for j in range(mesh.getVertexArrayLength(i))]
                if verts: destination=Vector(tuple((min(v[i] for v in verts)+max(v[i] for v in verts))/2 for i in range(3)))
            camera.worldOrientation=(destination-camera.worldPosition).to_track_quat('-Z','Y').to_matrix()
            hit,point,normal=camera.rayCast(destination,camera.worldPosition,2.7,'',0,0)
            passed=hit is not None and hit.get('escape_target')==identity
            self.record('ray',identity=identity,room=game.view().scene,hit=hit.name if hit else None,passed=passed,distance=(destination-camera.worldPosition).length)
            if not passed: raise RuntimeError('Target not first-hit reachable: '+identity)
            escape_runtime.update(self.scene)
            self.record('prompt',identity=identity,text=game.prompt(identity))
            escape_runtime.interact(self.scene, identity)
            bge.render.makeScreenshot(str(ARTIFACT_ROOT / ('step-%02d.png'%self.step)))
            self.step+=1
        except Exception:
            self.record('error',traceback=traceback.format_exc())
            bge.logic.endGame()
