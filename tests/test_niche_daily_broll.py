from pathlib import Path
from app.niche import daily_broll

def test_prompt_fallback_is_four_distinct_scenes(monkeypatch):
 monkeypatch.delenv("GEMINI_API_KEY",raising=False)
 prompts=daily_broll.gemini_scene_prompts()
 assert len(prompts)==4 and len(set(prompts))==4

def test_flux_timeout_hard_capped_at_twelve_seconds(tmp_path):
 calls=[]
 class Response:
  def __enter__(self): return self
  def __exit__(self,*args): return None
  def read(self,size=-1): return b"\x89PNG\r\n\x1a\n"+b"x"*9000
 def opener(request,timeout): calls.append(timeout); return Response()
 daily_broll.fetch_flux_image("neon city",tmp_path/"frame.png",timeout=99,opener=opener)
 assert calls==[12]

def test_four_in_four_out_pruning_caps_pool_at_fifty(tmp_path):
 for i in range(50): (tmp_path/f"{i:03}.mp4").write_bytes(b"x")
 assert daily_broll.prune_pool(tmp_path)==[]
 for i in range(4): (tmp_path/f"new-{i}.mp4").write_bytes(b"x")
 removed=daily_broll.prune_pool(tmp_path)
 assert len(list(tmp_path.glob("*.mp4")))==50 and len(removed)==4

def test_generator_creates_four_outputs_and_prunes(tmp_path,monkeypatch):
 for i in range(49): (tmp_path/f"old-{i:02}.mp4").write_bytes(b"x")
 def fetch(prompt,output,**kwargs): Path(output).write_bytes(b"image"); return Path(output)
 def render(image,output,**kwargs): Path(output).write_bytes(b"clip"); return Path(output)
 monkeypatch.setattr(daily_broll,"fetch_flux_image",fetch)
 monkeypatch.setattr(daily_broll,"render_silent_clip",render)
 made=daily_broll.generate_daily_clips(tmp_path,prompts=["a","b","c","d"])
 assert len(made)==4 and len(list(tmp_path.glob("*.mp4")))<=50

def test_render_command_is_silent_vertical_sixty_fps(monkeypatch,tmp_path):
 commands=[]
 monkeypatch.setattr(daily_broll.shutil,"which",lambda _:"/usr/bin/ffmpeg")
 def runner(command,**kwargs): commands.append(command); Path(command[-1]).write_bytes(b"x"*2048)
 daily_broll.render_silent_clip(tmp_path/"image.png",tmp_path/"clip.mp4",runner=runner)
 cmd=commands[0]
 assert "-an" in cmd and "1080x1920" in cmd[cmd.index("-vf")+1]
 assert cmd[cmd.index("-r")+1]=="60" and cmd[cmd.index("-frames:v")+1]=="720"
 assert cmd[cmd.index("-maxrate")+1]=="2M"
