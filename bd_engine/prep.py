import torch,torch.nn as nn,cv2,numpy as np,glob,os,time,onnxruntime as ort
S='/tmp/claude-0/-home-claude-storyforge-shorts/174232d5-0c1d-584d-93bb-2ebf70aa7349/scratchpad';O=S+'/v2/img/'
class Net(nn.Module):
    def __init__(s,nf=64,n=32,up=4):
        super().__init__();b=[nn.Conv2d(3,nf,3,1,1),nn.PReLU(nf)]
        for _ in range(n):b+=[nn.Conv2d(nf,nf,3,1,1),nn.PReLU(nf)]
        b+=[nn.Conv2d(nf,3*up*up,3,1,1)];s.body=nn.ModuleList(b);s.ps=nn.PixelShuffle(up);s.up=up
    def forward(s,x):
        o=x
        for l in s.body:o=l(o)
        return s.ps(o)+nn.functional.interpolate(x,scale_factor=s.up,mode='nearest')
net=Net();net.load_state_dict(torch.load(S+'/up/realesr-general-x4v3.pth',map_location='cpu')['params']);net.eval()
seg=ort.InferenceSession(S+'/up/isnet-general-use.onnx',providers=['CPUExecutionProvider'])
D='/home/claude/samples-wt/bd_concepts/';F=sorted(glob.glob(D+'v2-*.jpg'))+[D+'B-hook.jpg',D+'B-squat.jpg',D+'B-sleep.jpg']
skip={'car-door','chair-squat','hinge','walk'};NOCUT={'gym-bg','muscle-weak','muscle-strong','protein-table','two-bodies','doctor','mirror-sad','mirror-flex','heels'}
for f in F:
    n=os.path.basename(f)[:-4].replace('v2-','');
    if n in skip or os.path.exists(O+n+'.jpg'):continue
    t=time.time();im=cv2.imread(f)
    with torch.no_grad():
        x=torch.from_numpy(im[:,:,::-1].copy()).permute(2,0,1)[None].float()/255;h=x.shape[2];out=[]
        for a in range(0,h,256):
            p,q=max(0,a-16),min(h,a+256+16);y=net(x[:,:,p:q]);out.append(y[:,:,(a-p)*4:(a-p)*4+(min(h,a+256)-a)*4])
        y=torch.cat(out,2).clamp(0,1)[0].permute(1,2,0).numpy()[:,:,::-1]
    y=cv2.resize(y,(2752,1536),interpolation=cv2.INTER_AREA).astype(np.float32)
    base=cv2.resize(im,(2752,1536),interpolation=cv2.INTER_CUBIC).astype(np.float32)/255;y=y*.8+base*.2
    L=y.mean();g=np.clip(1-(.27-L)*1.5,.68,1.0);y=np.clip(y,0,1)**g
    gray=y.mean(2,keepdims=True);y=np.clip(gray+(y-gray)*1.06,0,1);Y=(y*255).astype(np.uint8);cv2.imwrite(O+n+'.jpg',Y,[1,93])
    if n not in NOCUT:
        z=cv2.resize(im,(1024,1024)).astype(np.float32)[:,:,::-1]/255-.5;m=seg.run(None,{seg.get_inputs()[0].name:z.transpose(2,0,1)[None].astype(np.float32)})[0].squeeze();m=(m-m.min())/(m.max()-m.min()+1e-6)
        m=cv2.resize(m,(2752,1536),interpolation=cv2.INTER_CUBIC).clip(0,1);m=np.clip((m-.35)/.4,0,1);m=cv2.GaussianBlur(m,(0,0),2.2);a=m.mean()
        hole=(cv2.dilate((m>.02).astype(np.uint8),np.ones((41,41)))>0);s=cv2.resize(Y,(344,192),interpolation=cv2.INTER_AREA);hs=cv2.resize(hole.astype(np.uint8),(344,192),interpolation=cv2.INTER_NEAREST)
        fill=cv2.GaussianBlur(cv2.inpaint(s,hs,5,cv2.INPAINT_TELEA),(0,0),3);fill=cv2.resize(fill,(2752,1536),interpolation=cv2.INTER_CUBIC);w=cv2.GaussianBlur(hole.astype(np.float32),(0,0),9)[...,None]
        cv2.imwrite(O+n+'-bg.jpg',(Y*(1-w)+fill*w).astype(np.uint8),[1,92]);cv2.imwrite(O+n+'-fg.webp',np.dstack([Y,(m*255).astype(np.uint8)]),[cv2.IMWRITE_WEBP_QUALITY,92]);print(n,'L',round(float(L),2),'mask',round(float(a),2),round(time.time()-t,1),flush=True)
    else:print(n,'L',round(float(L),2),round(time.time()-t,1),flush=True)
