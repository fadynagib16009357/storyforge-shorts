import json,re
S='/tmp/claude-0/-home-claude-storyforge-shorts/174232d5-0c1d-584d-93bb-2ebf70aa7349/scratchpad'
t=json.load(open(S+'/tar3/long_timing.json'));W=t['words'];TOT=t['total'];ST=[x['start'] for x in t['scenes']]+[TOT]
N=lambda s:re.sub(r"[^a-z0-9']","",s.lower())
def w(i,word,nth=1):
    c=0
    for x in W:
        if x[3]==i and N(x[0])==N(word):
            c+=1
            if c==nth:return round(x[1]-.06,3)
    raise SystemExit(f'no word {word} in scene {i}: '+' '.join(x[0] for x in W if x[3]==i))
shots=[];ov=[];sfx=[]
def sh(t0,img,a=(.5,.5,1.04),b=None,tr='cut',**k):
    b=b or (a[0],a[1],a[2]*1.07);shots.append(dict(t=round(t0,3),img=img,a=a,b=b,tr=tr,**k))
def o(kind,t0,t1,**k):ov.append(dict(k=kind,a=round(t0,3),b=round(t1,3),**k))
def fx(t0,n):sfx.append([round(t0,3),n])
LM,WH,YL,RD,BL,GY='#c8f542','#ffffff','#ffd86b','#ff7468','#5cc8ff','#b4c0d4'
def T(t0,t1,txt,y=330,c=WH,z=130,x=110,**k):o('title',t0,t1,txt=txt,x=x,y=y,c=c,z=z,**k)
def K(t0,t1,txt,y=250,c=GY,z=52,x=114,**k):o('title',t0,t1,txt=txt,x=x,y=y,c=c,z=z,f='M',**k)
def call(t0,t1,txt,p,y,c=WH,x=110,z=84):o('call',t0,t1,txt=txt,p=p,x=x,y=y,c=c,z=z)
e=lambda i:ST[i+1]
def chap(i,n,name):o('chap',ST[i]-.35,ST[i]+2.1,n=n,txt=name);fx(ST[i]-.3,'whoosh')
# ---- 1 hook
sh(0,'B-hook',(.52,.44,1.95),(.50,.46,2.2),rf=0);T(-.5,w(0,'normal'),'SKINNY ARMS.',300,z=150);o('hit',0,.5);fx(.02,'boom')
sh(w(0,'soft'),'B-hook',(.60,.68,1.95),(.58,.72,2.25));T(w(0,'soft'),w(0,'normal'),'SOFT BELLY.',465,LM,150);o('hit',w(0,'soft'),w(0,'soft')+.5);fx(w(0,'soft'),'boom')
sh(w(0,'normal'),'v3-surprise',(.60,.46,1.5),(.56,.5,1.12));T(w(0,'normal'),w(0,'so'),'"NORMAL" WEIGHT',180,WH,84);o('hit',w(0,'normal'),w(0,'normal')+.4);fx(w(0,'normal'),'boom')
sh(w(0,'so'),'B-hook',(.56,.40,1.55),(.5,.5,1.04));T(w(0,'why'),ST[1],'WHY DOES',300,WH,130);T(w(0,'this'),ST[1],'THIS HAPPEN?',445,LM,130);fx(w(0,'so')-.1,'riser')
sh(ST[1],'running',(.5,.5,1.04),(.46,.5,1.14))
sh(w(1,'you',3),'small-plate',(.5,.5,1.05),(.48,.6,1.22));T(w(1,'eat'),w(1,'and'),'EAT LESS',300,z=120)
sh(w(1,'and'),'running',(.49,.34,1.9),(.5,.32,2.1));T(w(1,'run'),ST[2],'RUN MORE',300,z=120)
sh(ST[2],'scale-look',(.5,.5,1.2),(.5,.46,1.05));T(w(2,'smaller'),ST[3],'SMALLER.',300,z=120)
sh(w(2,'but'),'mirror-sad',(.285,.42,1.85),(.27,.46,2.05));T(w(2,'exact'),ST[3],'SAME SHAPE.',430,LM,120,x=110)
sh(ST[3],'pointing',(.5,.46,1.04),(.5,.42,1.16))
sh(w(3,'you',2),'v3-frustrated',(.55,.5,1.08),(.58,.42,1.35));T(w(3,"don't"),w(3,'you',3),'NOT A WEIGHT PROBLEM',300,GY,78,strike=1)
sh(w(3,'you',3),'muscle-weak',(.5,.5,1.04),(.55,.5,1.25));T(w(3,'missing'),ST[4],'MISSING MUSCLE',330,WH,130);fx(w(3,'missing'),'boom')
sh(ST[4],'explain',(.55,.5,1.05),(.6,.46,1.2))
sh(w(4,'and'),'gym-bg',(.5,.5,1.05),(.5,.5,1.16));o('fixes',w(4,'four',2),w(4,'the',2))
sh(w(4,'the',2),'thinking',(.55,.46,1.1),(.6,.4,1.35));T(w(4,'costs'),ST[5]-.3,'IT COSTS $0',330,LM,120)
# ---- 2 same weight
chap(5,2,'SAME WEIGHT, DIFFERENT BODY')
sh(ST[5],'two-bodies',(.5,.5,1.02),(.5,.47,1.10));o('tag',w(5,'same')-.25,e(5),txt='SAME WEIGHT',p=[.335,.06],c=WH);o('tag',w(5,'same'),e(5),txt='SAME WEIGHT',p=[.67,.06],c=LM)
sh(ST[6],'scale-look',(.5,.5,1.05),(.5,.6,1.4))
sh(w(6,'it'),'scale-feet',(.55,.6,1.25),(.52,.62,1.5))
sh(w(6,'it',2),'thinking',(.62,.34,1.6),(.64,.32,1.8))
sh(ST[7],'v3-arm-soft',(.5,.5,1.02),(.53,.49,1.12),tr='fade');K(ST[7]+.5,w(8,'even'),'ARM WITH LITTLE MUSCLE',190)
call(w(7,'red'),e(8)-3.2,'MUSCLE',[.560,.47],300,RD);K(w(7,'yellow')+.6,w(8,'even'),"Layout: Gray's Anatomy, plate 413",700,GY,34);call(w(7,'yellow'),e(8)-3.2,'FAT',[.508,.53],560,YL)
sh(w(8,'even'),'arm-pinch',(.55,.45,1.1),(.5,.46,1.45),tr='fade')
sh(w(8,"there's"),'B-hook',(.68,.68,1.6),(.68,.72,1.85))
sh(ST[9],'explain',(.6,.45,1.2),(.62,.43,1.32));T(w(9,'skinny'),w(9,'it'),'"SKINNY FAT"',330,z=130)
sh(w(9,'it'),'arm-pinch',(.55,.38,1.3),(.57,.34,1.5));K(w(9,'medical'),w(9,'it',3),'NOT A MEDICAL TERM',300,WH,64);K(w(9,'insult'),w(9,'it',3),'NOT AN INSULT',390,WH,64)
sh(w(9,'it',3),'scale-look',(.5,.45,1.4),(.5,.42,1.52));T(w(9,'low'),ST[10],'LOW MUSCLE',300,RD,104);T(w(9,'normal'),ST[10],'NORMAL WEIGHT',415,WH,86)
sh(ST[10],'hero',(.45,.5,1.05),(.47,.44,1.2));K(w(10,'cleveland'),w(10,'if'),'CLEVELAND CLINIC',300,LM,60)
sh(w(10,'if'),'mirror-flex',(.5,.5,1.04),(.6,.45,1.25));T(w(10,"isn't"),w(10,"it's"),'LOSE WEIGHT',300,GY,84,strike=1)
m=w(10,"it's");sh(m,'v3-arm-soft',(.53,.49,1.05),(.55,.49,1.12));sh(m+.95,'v3-arm-strong',(.55,.49,1.12),(.56,.49,1.3),tr='fade',d=.8)
T(w(10,'replace'),ST[11]-.3,'REPLACE FAT',330,YL,108);T(w(10,'with'),ST[11]-.3,'WITH MUSCLE',445,RD,108)
# ---- 3 eating less
chap(11,3,'WHY EATING LESS BACKFIRES')
sh(ST[11],'small-plate',(.5,.5,1.05),(.47,.6,1.3))
sh(w(11,'your'),'v3-torso',(.5,.5,1.03),(.55,.5,1.15),tr='fade');K(w(11,'energy'),ST[12],'YOUR BODY NEEDS ENERGY',270,WH,52)
sh(w(11,'it'),'v3-torso',(.70,.66,1.7),(.71,.68,1.95));T(w(11,'fat'),ST[12],'− FAT',330,YL,140)
sh(ST[12],'muscle-weak',(.5,.5,1.1),(.56,.46,1.4));T(w(12,'muscle'),w(12,'the'),'− MUSCLE',330,WH,140);fx(w(12,'muscle'),'boom')
sh(w(12,'the'),'B-hook',(.60,.46,1.9),(.6,.5,2.15))
sh(ST[13],'gym-bg',(.5,.5,1.05),(.5,.48,1.12));o('count',w(13,'twenty-five'),w(13,'those'),n=25,txt='TRIALS',sub='Binmahfoz et al. 2025 · adults with overweight')
o('bars',w(13,'those'),w(13,'and'),title='WHAT YOU LOSE ON A DIET',rows=[['DIET ONLY',[[.62,YL,'FAT'],[.38,RD,'LEAN MASS']]],['DIET + LIFTING',[[.88,YL,'FAT'],[.12,RD,'']]]],sub='Simplified picture, not exact shares')
sh(w(13,'and'),'muscle-strong',(.5,.5,1.3),(.55,.5,1.05));T(w(13,'more',2),ST[14],'KEEP MORE LEAN MASS',330,WH,104)
sh(ST[14],'heart',(.5,.5,1.04),(.49,.46,1.2))
sh(w(14,'cardio',2),'heart',(.5,.36,1.8),(.5,.36,2.1));T(w(14,'great'),w(14,'but'),'GREAT FOR YOUR HEART',300,LM,84)
sh(w(14,'but'),'running',(.5,.5,1.1),(.46,.46,1.25));T(w(14,'weak'),ST[15],'WEAK FOR MUSCLE',300,RD,96)
sh(ST[15],'crunch',(.52,.5,1.2),(.5,.5,1.04));K(w(15,'most'),w(15,'they',2),'MOST RESEARCH: NO SPOT FAT LOSS',150,WH,56)
sh(w(15,'they',2),'crunch',(.55,.52,1.6),(.57,.54,1.85));call(w(15,'muscle'),ST[16],'MUSCLE UNDERNEATH',[.592,.622],250,RD,z=62)
sh(ST[16],'running',(.49,.36,1.5),(.49,.34,1.65));T(w(16,'shrink'),w(16,'if'),'YOU SHRINK',300,GY,110)
sh(w(16,'if'),'curl',(.55,.5,1.08),(.6,.45,1.28));T(w(16,'change'),w(16,"that's"),'YOU CHANGE SHAPE',300,LM,92)
sh(w(16,"that's"),'two-bodies',(.5,.46,1.15),(.5,.42,1.28))
# ---- 4 build muscle
chap(17,4,'FIX 1: BUILD MUSCLE')
sh(ST[17],'grip',(.5,.5,1.05),(.5,.56,1.3))
sh(w(17,'give'),'muscle-strong',(.5,.5,1.1),(.48,.5,1.3))
sh(w(17,'lift'),'curl',(.5,.5,1.05),(.58,.44,1.25));T(w(17,'two'),ST[18],'2 TO 3 DAYS',330,LM,120);K(w(17,'days'),ST[18],'A WEEK',470,WH,60)
a=ST[18];b=w(18,'number');d=(b-a)/4
for q,(im,c) in enumerate((('B-squat',(.66,.5,1.25)),('pushup',(.55,.5,1.15)),('row',(.56,.48,1.2)),('hinge-b',(.56,.5,1.2)))):sh(a+q*d,im,c,(c[0],c[1],c[2]*1.1));fx(a+q*d,'tick')
T(w(18,'four'),b,'4 MOVES',330,LM,150)
def move(i,n,name,t0,t1):K(t0,t1,f'MOVE {n}',250);[T(t0+.12+.12*q,t1,x,315+q*140,LM,150) for q,x in enumerate(name)]
sh(b,'B-squat',(.5,.5,1.03),(.54,.5,1.12));move(18,1,['SQUAT'],b,w(18,'keep'))
sh(w(18,'sit'),'B-squat',(.66,.62,1.75),(.67,.64,1.95));
sh(w(18,'keep'),'B-squat',(.70,.36,1.7),(.71,.32,1.85));T(w(18,'chest'),ST[19],'CHEST UP',330,WH,110)
sh(ST[19],'heels',(.5,.5,1.05),(.5,.62,1.3));o('badge',w(19,'rising'),w(19,'keep'),ok=0,txt='HEELS UP')
sh(w(19,'keep'),'B-squat',(.69,.82,2.1),(.69,.84,2.3));o('badge',w(19,'whole'),w(19,'if'),ok=1,txt='WHOLE FOOT DOWN')
sh(w(19,'if'),'chair-squat-b',(.48,.5,1.06),(.48,.52,1.2));T(w(19,'chair'),ST[20],'START WITH A CHAIR',250,WH,72,x=1010)
sh(ST[20],'pushup',(.5,.5,1.03),(.52,.5,1.12));move(20,2,['PUSH-UP'],ST[20],w(20,'too'))
sh(w(20,'too'),'pushup-bench',(.5,.5,1.05),(.48,.48,1.2));T(w(20,'hands'),w(20,'too',2),'TOO HARD? BENCH',210,WH,78)
sh(w(20,'too',2),'pushup',(.60,.46,1.6),(.62,.5,1.85));T(w(20,'slow'),ST[21],'TOO EASY? SLOW DOWN',210,WH,72)
sh(ST[21],'pushup-sag',(.5,.5,1.06),(.46,.5,1.25));o('badge',w(21,'sag'),w(21,'squeeze'),ok=0,txt='HIPS SAG')
sh(w(21,'squeeze'),'pushup',(.5,.5,1.06),(.5,.5,1.14));o('line',w(21,'one'),ST[22],p=[[.19,.70],[.72,.36]],c=LM);o('badge',w(21,'straight'),ST[22],ok=1,txt='ONE STRAIGHT LINE')
sh(ST[22],'row',(.5,.5,1.03),(.53,.5,1.12));move(22,3,['ROW'],ST[22],w(22,'pull'))
sh(w(22,'pull'),'row',(.56,.50,1.5),(.56,.52,1.65));o('arrow',w(22,'hip')-.2,w(22,"that's"),p=[[.44,.80],[.435,.68],[.455,.57]],c=LM);T(w(22,'hip'),w(22,"that's"),'PULL TO THE HIP',250,WH,78)
sh(w(22,"that's"),'row',(.54,.34,2.0),(.55,.32,2.2));call(w(22,'back'),ST[23],'UPPER BACK',[.515,.28],560,LM,z=80)
sh(ST[23],'backpack',(.52,.5,1.05),(.5,.55,1.25));T(w(23,'backpack'),w(23,'your'),'NO WEIGHTS? BACKPACK.',220,WH,72)
sh(w(23,'your'),'backpack',(.50,.66,1.75),(.5,.68,1.95))
sh(w(23,'it'),'muscle-strong',(.52,.5,1.2),(.5,.5,1.45))
sh(ST[24],'hinge-b',(.5,.5,1.03),(.54,.5,1.12));move(24,4,['HIP','HINGE'],ST[24],w(24,'push')+.4)
sh(w(24,'like'),'hinge-b',(.48,.46,1.6),(.46,.46,1.75));o('arrow',w(24,'closing'),w(24,'your',2),p=[[.46,.40],[.40,.385],[.335,.40]],c=LM);T(w(24,'closing'),w(24,'your',2),'HIPS BACK',220,WH,100)
sh(w(24,'your',2),'hinge-b',(.54,.36,1.5),(.55,.34,1.6));o('line',w(24,'flat')-.35,ST[25],p=[[.42,.36],[.60,.25]],c=LM);o('badge',w(24,'flat'),ST[25],ok=1,txt='FLAT BACK')
sh(ST[25],'hinge-b',(.47,.60,1.9),(.47,.6,2.15));call(w(25,'stretch'),w(25,'if'),'HAMSTRINGS',[.465,.58],300,LM,z=78)
sh(w(25,'if'),'hinge-b',(.50,.36,1.75),(.49,.34,1.95));call(w(25,'lower'),w(25,'go'),'LOWER BACK?',[.455,.345],560,RD,z=78)
sh(w(25,'go'),'grip',(.5,.5,1.2),(.5,.46,1.1));T(w(25,'lighter'),ST[26],'GO LIGHTER',160,WH,110)
sh(ST[26],'gym-bg',(.5,.5,1.1),(.52,.5,1.2));o('sets',w(26,'three'),w(26,'the'))
sh(w(26,'the'),'curl',(.62,.5,1.7),(.6,.48,1.9));T(w(26,'slow'),w(26,'if'),'LAST 2: SLOW',300,WH,96)
sh(w(26,'if'),'grip',(.5,.52,1.1),(.5,.56,1.35));T(w(26,'little'),ST[27],'+ A LITTLE WEIGHT',160,LM,92)
sh(ST[27],'gym-bg',(.48,.5,1.1),(.5,.48,1.22));o('steps',ST[27]+.2,w(27,'same'))
sh(w(27,'same'),'mirror-sad',(.335,.44,1.5),(.33,.42,1.62));T(w(27,'body'),ST[28],'SAME BODY.',300,GY,110)
sh(ST[28],'explain',(.56,.5,1.08),(.6,.46,1.2))
sh(w(28,'monday'),'gym-bg',(.5,.5,1.05),(.53,.48,1.2));o('week',w(28,'monday'),w(28,"that's"),t=[w(28,'monday'),w(28,'thursday'),w(28,'saturday')])
sh(w(28,"that's"),'v3-excited',(.5,.42,1.5),(.5,.42,1.42));T(w(28,"that's")+.1,ST[29]-.3,"THAT'S IT.",330,LM,130)
# ---- 5 protein
chap(29,5,'FIX 2: FEED THE MUSCLE')
sh(ST[29],'protein-table',(.5,.5,1.04),(.46,.5,1.15))
for word,c,l in(('eggs',(.36,.40,2.1),'EGGS'),('chicken',(.28,.66,2.2),'CHICKEN'),('fish',(.50,.60,2.2),'FISH'),('yogurt',(.63,.36,2.2),'YOGURT'),('beans',(.80,.50,2.0),'BEANS')):sh(w(29,word),'protein-table',c,(c[0],c[1],c[2]*1.08));T(w(29,word),{'eggs':w(29,'chicken'),'chicken':w(29,'fish'),'fish':w(29,'yogurt'),'yogurt':w(29,'beans'),'beans':w(29,'something')}[word],l,330,WH,130);fx(w(29,word),'tick')
sh(w(29,'something'),'good-meal',(.5,.5,1.05),(.56,.46,1.25))
sh(ST[30],'bricks',(.5,.5,1.04),(.45,.48,1.15))
sh(w(30,'protein'),'bricks',(.62,.36,1.7),(.6,.4,1.9));T(w(30,'bricks'),w(30,'you'),'PROTEIN = BRICKS',200,LM,84)
sh(w(30,'you'),'muscle-strong',(.5,.5,1.05),(.5,.5,1.25));T(w(30,'both'),ST[31],'YOU NEED BOTH',330,WH,110)
sh(ST[31],'good-meal',(.60,.40,1.6),(.6,.4,1.75));
sh(w(31,'in'),'gym-bg',(.5,.5,1.08),(.5,.5,1.2));o('count',w(31,'forty-nine'),w(31,'the'),n=49,txt='STUDIES',sub='Morton et al. 2018')
o('curve',w(31,'the'),ST[32])
sh(ST[32],'small-plate',(.62,.42,1.5),(.62,.4,1.65));T(w(32,"don't"),w(32,'a'),"DON'T STARVE",300,RD,110)
sh(w(32,'a'),'tired-gym',(.52,.5,1.05),(.56,.46,1.25))
sh(w(32,'eat'),'good-meal',(.5,.5,1.06),(.5,.56,1.25));T(w(32,'real'),ST[33],'EAT REAL MEALS',180,LM,88)
sh(ST[33],'v3-confused',(.5,.5,1.04),(.52,.48,1.12));o('tag',w(33,'bulk'),w(33,'if'),txt='BULK?',p=[.335,.50],c=WH);o('tag',w(33,'cut'),w(33,'if'),txt='CUT?',p=[.755,.72],c=LM)
sh(w(33,'if'),'gym-empty',(.55,.5,1.05),(.6,.46,1.2));T(w(33,'neither'),w(33,'beginners'),'NEITHER.',420,LM,130)
sh(w(33,'beginners'),'v3-excited',(.5,.46,1.06),(.5,.44,1.2));sh(w(33,'gain')-.1,'v3-arm-soft',(.53,.49,1.05),(.55,.49,1.1),tr='fade');sh(w(33,'lose')-.3,'v3-arm-strong',(.55,.49,1.12),(.56,.49,1.25),tr='fade',d=.9);T(w(33,'gain'),ST[34]-.3,'+ MUSCLE',330,RD,120);T(w(33,'lose'),ST[34]-.3,'− FAT',460,YL,120)
# ---- 6 boring ones
chap(34,6,'FIX 3 + 4: THE BORING ONES')
sh(ST[34],'walk-b',(.5,.5,1.04),(.5,.48,1.16));T(w(34,'walk'),w(34,'not')+1,'FIX 3: WALK',300,LM,110)
sh(w(34,'not'),'walk-b',(.5,.30,1.9),(.5,.28,2.05))
sh(w(34,'just'),'walk-b',(.5,.72,1.5),(.5,.74,1.7))
sh(ST[35],'B-sleep',(.5,.5,1.03),(.55,.5,1.12),tr='fade');T(w(35,'sleep'),ST[36],'FIX 4: SLEEP',230,LM,120)
sh(ST[36],'B-sleep',(.5,.5,1.05),(.52,.5,1.1));o('sleep',w(36,'in'),ST[37],t2=w(36,'more'))
sh(ST[37],'awake',(.5,.5,1.05),(.56,.45,1.25));T(w(37,'lean'),w(37,'same'),'MORE LEAN',300,RD,104);T(w(37,'lean')+.12,w(37,'same'),'MASS LOST',415,RD,104)
sh(w(37,'same'),'B-sleep',(.78,.74,1.7),(.8,.72,1.85));T(w(37,'same'),ST[38]-.3,'SAME FOOD.',240,WH,96)
sh(w(37,'different'),'awake',(.58,.32,1.8),(.6,.3,1.95));T(w(37,'different'),ST[38]-.3,'DIFFERENT NIGHTS.',360,LM,82)
# ---- 7 expect
chap(38,7,'WHAT TO EXPECT')
sh(ST[38],'mirror-flex',(.5,.5,1.04),(.6,.46,1.2))
sh(w(38,'stronger')-.5,'curl',(.55,.46,1.15),(.6,.44,1.35));T(w(38,'stronger'),w(38,"that's"),'STRONGER FIRST',300,LM,96)
sh(w(38,"that's"),'pointing',(.5,.4,1.35),(.5,.38,1.45))
sh(ST[39],'v3-frustrated',(.46,.6,1.6),(.52,.5,1.12))
sh(w(39,'even'),'hero',(.5,.46,1.2),(.5,.4,1.4));T(w(39,'working'),ST[40],"IT'S WORKING",300,LM,104)
sh(ST[40],'pushup',(.5,.5,1.06),(.54,.48,1.2));T(w(40,'watch'),w(40,'your'),'WATCH THESE',180,WH,104)
sh(w(40,'your',2),'shirt',(.5,.72,1.7),(.5,.74,1.9));sh(w(40,'your',3),'shirt',(.5,.48,1.1),(.5,.42,1.35))
o('checks',w(40,'your'),ST[41],rows=[['REPS GO UP',w(40,'reps')],['LOOSER WAIST',w(40,'waist')],['FULLER SHOULDERS',w(40,'shirt')]])
sh(ST[41],'explain',(.5,.5,1.05),(.55,.47,1.18))
for q,(x,c) in enumerate((('training',LM),('food',YL),('sleep',BL),('genes',WH))):T(w(41,x),w(41,'nobody'),x.upper(),230+q*120,c,100)
sh(w(41,'nobody'),'pointing',(.5,.42,1.15),(.5,.4,1.28))
sh(ST[42],'doctor',(.5,.5,1.04),(.5,.48,1.14));sh(w(42,'talk'),'doctor',(.55,.42,1.5),(.58,.42,1.65));K(w(42,'talk'),ST[43]-.3,'TALK TO A DOCTOR FIRST',170,WH,60)
# ---- 8 plan
chap(43,8,'YOUR PLAN')
P=[('lift','curl',(.5,.5,1.08),'LIFT','2 to 3 days a week',LM),('protein','protein-table',(.46,.5,1.1),'PROTEIN','every meal',YL),('walk','walk-b',(.5,.46,1.12),'WALK','most days',BL),('sleep','B-sleep',(.6,.5,1.1),'SLEEP','7 to 9 hours','#ff8fb8')]
sh(ST[43],'v3-confident',(.5,.40,1.7),(.5,.5,1.04))
tt=[w(43,'lift'),w(43,'protein'),w(43,'walk'),w(43,'and')]
for (x,im,c,*r),t0 in zip(P,tt):sh(t0,im,c,(c[0],c[1],c[2]*1.1));fx(t0,'tick')
o('plan',tt[0],ST[44],rows=[[r[0],r[1],r[2],t0] for (x,im,c,*r),t0 in zip(P,tt)])
sh(ST[44],'B-hook',(.62,.42,1.3),(.63,.4,1.42));T(w(44,'heavy'),w(44,'you',2),'NEVER TOO HEAVY.',300,GY,86)
sh(w(44,'you',2),'muscle-strong',(.5,.5,1.1),(.5,.5,1.25));T(w(44,'under-built'),w(44,'and'),'JUST UNDER-BUILT.',330,WH,100)
sh(w(44,'and'),'v3-confident',(.5,.46,1.1),(.5,.38,1.3));T(w(44,'fix'),ST[45],'YOU CAN FIX THAT.',160,LM,96)
sh(ST[45],'ending',(.5,.48,1.04),(.5,.46,1.12));o('sub',w(45,'subscribe'),TOT)
shots.sort(key=lambda s:s['t'])
RF={'thinking','explain','arm-pinch','grip','awake','good-meal','doctor','shirt','v3-confused'};seen={}
for q in shots:
    if q['img'] in RF and 'rf' not in q and seen.get(q['img'],-99)<q['t']-12:q['rf']=1;seen[q['img']]=q['t']
WH_=[ST[i] for i in(5,11,17,29,34,38,43)]+[w(19,'keep'),w(21,'squeeze'),w(16,'if'),w(22,'pull'),w(40,'your',2)]
for q in shots:
    if any(abs(q['t']-z)<.02 for z in WH_) and q['tr']=='cut':q['tr']='whip';fx(q['t']-.1,'whoosh')
    if q['img'] in('running','walk-b') and q['a'][2]<1.3:q['a']=(q['a'][0]-.05,q['a'][1],max(q['a'][2],1.14));q['b']=(q['b'][0]+.05,q['b'][1],max(q['b'][2],1.14))
for a,b in zip(shots,shots[1:]):a['e']=b['t']
shots[-1]['e']=TOT
SX={'v3-confused':.6,'v3-confident':.505,'v3-excited':.50,'v3-frustrated':.61,'v3-surprise':.60,'B-hook':.72,'running':.49,'small-plate':.70,'pointing':.5,'curl':.62,'hero':.5,'thinking':.68,'explain':.74,'heart':.49,'awake':.60,'scale-look':.5,'walk-b':.49,'ending':.5,'shirt':.53,'good-meal':.64,'arm-pinch':.60,'tired-gym':.6,'gym-empty':.67,'bricks':.72,'row':.55,'hinge-b':.56,'pushup':.60,'pushup-bench':.5,'chair-squat-b':.48,'B-squat':.70,'backpack':.56}
LEFT={'title','checks','sleep'}
for s in shots:
    if s['img'] not in SX or s['img'] in('pushup','pushup-bench','chair-squat-b','row','hinge-b','backpack'):continue
    cov=sum(max(0,min(s['e'],q['b'])-max(s['t'],q['a'])) for q in ov if q['k'] in LEFT and q.get('x',0)<900)
    if s['t']<w(0,'normal'):continue
    if cov<.3*(s['e']-s['t']):continue
    sx=SX[s['img']];f=[]
    for c in(s['a'],s['b']):
        z=max(c[2],1.42 if sx<.56 else 1.12);cx=max(.5/z,min(c[0],sx-.20/z));f.append((round(cx,3),c[1],z))
    s['a'],s['b']=f
L=[s['e']-s['t'] for s in shots];print(len(shots),'shots avg',round(sum(L)/len(L),2),'max',[(round(x,1),s['img'],s['t']) for x,s in sorted(zip(L,shots),key=lambda q:-q[0])[:6]],'min',round(min(L),2))
# captions: short phrases, word timed
cap=[];cur=[]
for i,x in enumerate(W):
    cur.append([x[0],round(x[1],3),round(x[2],3)]);nx=W[i+1] if i+1<len(W) else None
    if not nx or nx[3]!=x[3] or re.search(r'[.!?]$',x[0]) or (x[0].endswith(',') and len(cur)>=3) or (len(cur)>=6 and not(i+2<len(W) and (re.search(r'[.!?]$',W[i+1][0]) or re.search(r'[.!?]$',W[i+2][0])))) or sum(len(q[0])+1 for q in cur)>38:
        cap.append(cur);cur=[]
for a,b in zip(cap,cap[1:]+[None]):a.append(round(min(b[0][1] if b else TOT,a[-1][2]+.5),3))
json.dump(dict(shots=shots,ov=ov,cap=cap,total=TOT),open('tl.json','w'));json.dump(sfx,open('sfx.json','w'))
print(sorted({s['img'] for s in shots}))
