import json,numpy as np
S='/tmp/claude-0/-home-claude-storyforge-shorts/174232d5-0c1d-584d-93bb-2ebf70aa7349/scratchpad';V='/home/claude/samples-wt/bd_concepts/voice/'
t=json.load(open(S+'/tar/long_timing.json'));a=np.load(S+'/tar/long_voice.npz')['audio'].astype(np.float32);SR=t['sr'];sc=t['scenes']
st=[x['start'] for x in sc]+[len(a)/SR];rms=lambda v:np.sqrt((v[np.abs(v)>300]**2).mean())
out=[a[:int(st[0]*SR)]];cur=len(out[0]);ns=[];nw=[]
for i in range(len(sc)):
    seg=a[int(st[i]*SR):int(st[i+1]*SR)];w=[x for x in t['words'] if x[3]==i];off=st[i]
    if i in(0,13,15,37):
        j=json.load(open(V+f's{i}.json'));n=np.load(V+f's{i}.npz')['audio'].astype(np.float32);b=int(.25*SR);e=int(j['speech_end']*SR);n=n[b:e]
        tail=seg[int((sc[i]['speech_end']-st[i])*SR):];sp=seg[:int((sc[i]['speech_end']-st[i])*SR)];g=rms(sp)/rms(n);print(i,'gain',round(float(g),2),'old',round(len(sp)/SR,2),'new',round(len(n)/SR,2))
        seg=np.concatenate([n*g,tail]);w=[[x[0],x[1]-.25+off,x[2]-.25+off,i] for x in j['words']];se=len(n)/SR
    else:se=sc[i]['speech_end']-st[i]
    s0=cur/SR;ns.append({'start':s0,'speech_end':s0+se,'end':s0+len(seg)/SR});nw+=[[x[0],x[1]-off+s0,x[2]-off+s0,i] for x in w];out.append(seg);cur+=len(seg)
A=np.concatenate(out);print('peak',np.abs(A).max());A=A/max(1,np.abs(A).max()/31000)
tot=len(A)/SR+(t['total']-len(a)/SR);np.savez_compressed(S+'/tar3/long_voice.npz',audio=A.astype(np.int16));json.dump({**t,'scenes':ns,'words':nw,'total':tot},open(S+'/tar3/long_timing.json','w'));print('total',tot,t['total']);print([x[0] for x in nw if x[3] in(0,13,15,37)])
