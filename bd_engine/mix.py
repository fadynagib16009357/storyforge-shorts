import sys,json,numpy as np
sys.path.insert(0,'/home/claude/storyforge-shorts');from storyforge import audio
S='/tmp/claude-0/-home-claude-storyforge-shorts/174232d5-0c1d-584d-93bb-2ebf70aa7349/scratchpad'
v=np.load(S+'/tar3/long_voice.npz')['audio'].astype(np.float32)/32767;t=json.load(open(S+'/tar3/long_timing.json'));fx=sorted(json.load(open('sfx.json')))
m=audio.mix(v,t['sr'],'energy',[{'start':max(0,a)} for a,_ in fx],[n for _,n in fx],t['total'],with_music=False);audio.write_wav(__import__('pathlib').Path('a.wav'),m);print(len(m)/t['sr'],len(fx))
