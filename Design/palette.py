"""Hand-voiced tone sources for the large audition pool.
Each row describes a source, not a released preset. A scene adds pitch, gesture,
articulation and a second, complementary source before all candidates are heard
by the renderer and compared in the space of recorded timbres.
"""
from patch import *

# Carrier 1 -> 2 and 3 -> 4 are independent unless a bridge connects them.
# label, wave, carrier 2 ratio, index, attack/decay of modulator 2, remaining
# index envelope, carrier 3 ratio and level, modulator 4 ratio and index, bridge.
FM=[
('Bakelite',2,2,.26,11,263,.106,1,.21,6,.238,0),
('Chrome pin',0,6.02,.32,1,181,0,2,.217,3.51,.21,0),
('Fuse',3,1,.478,12,631,.297,2,.18,3,.218,4),
('Paper horn',2,1,.284,71,381,.553,3,.177,2.01,.311,3),
('Ash tine',1,13.85,.132,1,91,.01,1,.23,3,.182,0),
('Cinder',0,2.003,.133,8,1461,.32,4,.18,1.5,.27,0),
('Bent pin',2,3,.34,19,642,.11,2.005,.269,4.004,.317,4),
('Dolomite',0,3.51,.351,1,276,.041,3,.13,6.91,.314,0),
('Swallow',1,2,.225,127,336,.41,1,.26,4,.417,3),
('Airlock',0,1,.403,4,1405,.572,3,.17,2,.493,2),
('Neon tube',1,3,.49,33,231,.26,1,.223,5.01,.329,4),
('Chisel',2,5.37,.432,2,203,.028,2,.18,2.01,.153,0),
('Snapback',0,2,.514,3,157,.018,3,.18,7,.304,3),
('Kerosene',3,2,.572,148,421,.553,1,.148,2,.295,4),
('Frayed wire',1,5,.369,1,289,.214,2,.284,5.03,.372,0),
('Hot lead',2,1,.34,13,467,.691,1,.211,3,.507,2),
('Porch light',0,8,.226,1,319,.09,4,.159,1.99,.099,0),
('Satin',0,1,.129,5,1319,.25,2,.18,2,.135,0),
('Cabinet',2,4,.211,21,880,.5,3,.129,2,.178,3),
('Gold tooth',1,9.03,.387,4,169,.013,1,.181,2.01,.192,2),
('Cold coin',0,6.71,.368,1,651,.071,2,.238,5.1,.224,0),
('Lucid',1,2,.212,54,1947,.207,3,.141,6,.139,3),
('Bender',3,3,.414,3,537,.415,1,.221,1,.276,2),
('Loose screw',0,7.48,.447,13,311,.026,4,.162,3.13,.403,4),
('Power line',0,1,.486,126,641,.66,2,.191,2,.43,3),
('Tint',0,3,.286,2,512,.252,1,.172,4.01,.168,0),
('Hand bell',0,2.7,.281,1,1556,.082,2,.147,8.12,.232,0),
('Tension',2,2,.24,1,135,.037,1,.193,4,.342,2),
('Bellows',3,1,.256,364,861,.563,2,.277,1.01,.25,3),
('Drum skin',0,1.57,.422,1,95,.011,1,.14,2.11,.271,0),
('Wire brush',0,12.83,.213,1,106,.009,3,.298,5.48,.164,0),
('Shiver',1,2.01,.31,351,1510,.522,4,.16,3.01,.151,4)]
# A discrete harmonic profile, stretch in cents at the top partial, tilt and width.
STOPS=[
('Spinet','9614311201000000',6,-.14,.33),
('Bone','9010502080101040',-3,.13,.61),
('Steam','7512583103142610',2,.14,.71),
('Eclipse','9320504005100031',-4,.061,.47),
('Foil','8330450067100084',38,-.01,.79),
('Subway','9712003102001000',0,-.26,.32),
('Murmur','8625400031000000',-6,-.115,.43),
('Frost','8007102020600900',8,.072,.8),
('Finger organ','9818400310001000',0,-.182,.24),
('Vitrine','9020040640072003',17,-.03,.57),
('Marrow','9421200001000010',0,-.33,.21),
('Saw teeth','9735322123121211',-5,-.02,.54),
('Comb','9080706050403020',2,.04,.45),
('Lapel','5941761200301102',6,-.24,.46),
('Spray','7215436084739539',21,-.28,.68),
('Voice box','5109602463000400',-9,-.042,.36),
('Wool','9510402001000000',-1,-.14,.24),
('Temple','9120008900041020',68,-.146,.47),
('Rosette','8703006130020003',9,-.084,.67),
('Sizzle','7314131517446531',-16,-.21,.781),
('Deep stop','9523112000011000',2,-.39,.14),
('Theater','7853073204400010',0,-.06,.517),
('Cricket','7220003209080803',-41,-.174,.82),
('Monarch','8637802200110311',6,-.097,.49)]
# Per-wave movement, spectral cross-modulation, doubled carrier and support octave.
TABLES=[
('Tinsel','Wire',.63,'Prism',.73,12,1,.169,2,9.5),
('Blowtorch','Rust',.39,'Pulse',.39,0,1,.266,2,13.8),
('Refrain','Choir',.54,'Breath',.24,12,0,0,2,7.7),
('Needle','Hollow',.23,'Pulse',.57,12,4,.238,0,0),
('Draft','Breath',.77,'Pure',.29,0,1,.232,1,7.7),
('Zinc','Brass',.58,'Bow',.36,0,4,.17,2,11.7),
('Quilt','Felt',.45,'Haze',.54,0,0,0,1,5.3),
('Ringtone','Pulse',.13,'Pure',.54,12,1,.247,0,0),
('Poles','Pure',.3,'Wire',.74,12,1,.51,1,8.9),
('Eyeliner','Choir',.24,'Wire',.63,12,4,.361,2,4.7),
('Caramel','Haze',.64,'Hollow',.18,0,1,.164,2,12.4),
('Sextant','Bow',.51,'Felt',.42,0,0,0,3,6.1),
('Rotary','Hollow',.67,'Choir',.53,0,1,.176,2,4.6),
('Black glass','Felt',.21,'Rust',.51,12,4,.362,0,0),
('Brass band','Brass',.35,'Haze',.66,0,1,.136,3,10.6),
('Shrapnel','Prism',.32,'Rust',.28,12,1,.302,1,11.2),
('Dusk','Haze',.26,'Choir',.5,0,0,0,3,18.3),
('Boot disk','Pure',.78,'Pulse',.16,0,1,.336,0,0),
('Recorder','Breath',.11,'Wire',.28,12,0,0,1,3.6),
('Velour','Pure',.39,'Felt',.17,0,1,.11,2,7.7),
('Razor','Pulse',.791,'Wire',.179,0,1,.084,2,11.8),
('Twine','Wire',.07,'Felt',.68,0,4,.17,1,13.6),
('Spark plug','Rust',.63,'Pure',.17,12,4,.47,0,0),
('Alley organ','Hollow',.51,'Brass',.17,0,4,.152,1,6.3),
('Wax','Bow',.21,'Pure',.016,0,1,.157,2,4.3),
('Ribbon','Choir',.78,'Pulse',.42,0,1,.278,2,9.1),
('Fan blade','Prism',.66,'Hollow',.56,0,4,.321,2,7.7),
('Rush','Brass',.71,'Wire',.57,0,1,.181,1,14.6),
('Dissolve','Haze',.54,'Breath',.49,12,0,0,2,5.1),
('Rubber','Pulse',.291,'Hollow',.731,12,1,.183,0,0),
('Carbon fiber','Bow',.16,'Rust',.33,12,4,.192,3,8.8),
('Jet stream','Breath',.67,'Brass',.287,0,1,.091,2,13.)]
VINTAGE=[
('Hinge',3,.61,4,.13,0,.078,0),
('Pewter',4,.31,5,.14,12,.036,2),
('Pipe organ',5,.65,0,.41,12,.0,0),
('Shadow',1,.46,0,.16,0,.125,2),
('Bristle',7,.16,3,.68,12,.065,1),
('Mezzanine',6,.67,1,.37,0,.071,2),
('Turret',2,.39,3,.35,0,.028,3),
('Siphon',3,.14,1,.25,12,.17,1),
('Cream',0,.16,1,.31,0,.051,2),
('Curtain call',4,.67,2,.13,0,.05,3),
('Stone',0,.7,7,.26,12,.186,0),
('Junkyard',2,.75,7,.331,0,.183,1),
('Siren',6,.396,4,.63,12,.12,2),
('Kite',1,.32,6,.54,12,.064,0),
('Flannel',5,.34,4,.019,0,.091,1),
('Snarl',3,.74,2,.61,0,.28,2)]
MAPS=['Side Eye','Pool Cue','Slushy','Silk Tie','Slot Glass','Moth Bite','Cut Diamond','Velvet Rope',
      'Lost Receipt','Bleachers','Arc Light','Gas Leak','Choir Loft','Ice House','Lip Read','Talk Back','Side Chapel',
      'Wet Cement','Heat Map','Coil Spring','Trophy Case','Nickel Roll','Dusk Loom']
GRAINS=['Snakeskin','Porcelain','Suavity','Mercury','Circuit','Cord','Burn','Crease','Auditorium','Shutter',
        'Tenor','Veil','Elastic','Dawn','Riot','Spring','Ivory','Season','Frost','Chalk',
        'Goldleaf','Swan','Mirrors','Piping','Dirt','Gale','Foam','Umbra','Chalkdust','Eyelid',
        'Moon','Cinders','NerveGas','Plastic','Chimes','Damage','Inlet','Hinges','Halo','Oyster',
        'Oracle','Raster','Rewind','Hush']
MODEL=S['rsModel']['choices']
STUDIO=S['stModel']['choices']
PALETTE={'f':FM,'h':STOPS,'w':TABLES,'v':VINTAGE,'m':MAPS,'g':GRAINS,'r':MODEL,'s':STUDIO}
def pool(kind,subset=None):
    return [f'{kind}{i}'for i in (range(len(PALETTE[kind]))if subset is None else subset)]
def group(s):
    return sum((pool(v)for v in s),[])
def label(code):
    x=PALETTE[code[0]][int(code[1:])]
    return x[0] if isinstance(x,tuple)else x
def voice(code,r,style,octave=0,primary=True,mono=False):
    t=code[0];n=int(code[1:]);x=PALETTE[t][n]
    v=blank()
    # Return the route to the signature color control of this voice.
    sustained=style in ('bed','pad','swell','veil','organ','strings','breath','big','vowel','smooth','wash')
    short=style in ('chop','scoop','mallet','pluck','clock','pluck2','tick','chink','snap')
    if t=='f':
        name,w,ratio,index,attack,decay,sustain,third,g,modratio,ind,bridge=x
        ratio=round(ratio,2)
        op(v,1,1,.694,(2,1282,.81 if sustained else .53,1341),2,index,w,0,-.041,octave)
        op(v,2,ratio,0,(attack,decay,sustain,371),bridge,.237 if bridge else 0,0,0,0,octave)
        op(v,3,third,g,(10 if sustained else 2,decay*1.62,.56 if sustained else .13,931),4,ind,wave=1 if n%4==0 else 0,detune=r.uniform(-5.1,5.1),pan=.294,tune=octave)
        op(v,4,modratio,0,(int(attack*.35+1),decay*.72,.316*sustain,817),0,0,0,0,0,octave)
        mod(v,'Velocity','FM index',.069 if index>.37 else .144,mul(3,113 if short else 426,.024,263))
        return v,('FM index',.205)
    if t=='h':
        name,draw,stretch,tilt,width=x
        d=[int(i)/9 for i in draw]
        partials(v,d,.765,width,stretch/120.,octave,r.uniform(-1.6,1.6),tilt,1 if sustained else 0)
        mod(v,'Velocity','Add tilt',.219,mul(3,166 if short else 653,.037,227))
        if sustained:mod(v,'LFO 2','Add tilt',.157)
        return v,('Add tilt',.414)
    if t=='w':
        name,c,p,d,u,dshift,route,amount,voices,tune=x
        if mono:voices=min(voices,2)
        table(v,'C',c,.548,p,octave,0,voices,tune,-.084,.768,1,route,amount)
        table(v,'D',d,.186 if dshift else .29,u,octave+dshift,r.choice([-3.,4.]) if voices else -1.73,1 if voices>0 else 0,tune*.69,.162)
        mod(v,'Contour','C position',.39 if p<.5 else -.344)
        if not short:mod(v,'LFO 2','D position',.347 if u<.55 else -.289)
        if route and n%2: return v,('CD FM / ring',.198 if route==1 else .41)
        return v,('C position',.57 if p<.5 else -.543)
    if t=='v':
        name,a,m,b,n_,delta,index,st=x
        v.update(waveA=a,waveB=b,levelA=.593,levelB=.26,morphA=m,morphB=n_,coarseA=octave,coarseB=octave+delta,
                fineB=r.uniform(1.8,8.2),panA=-.151,panB=.193,drift=r.uniform(.3,2.2),
                fm=index,phase=2 if sustained else 1,stack=st,detune=r.uniform(3,14),spread=.721)
        mod(v,'Contour','Morph A',.416 if m<.46 else -.35)
        if not short:mod(v,'LFO 2','Fine B',.068)
        return v,('FM B > A',.21)
    if t=='s':
        v.update(stLevel=.872,stModel=n,stTune=octave,stDark=r.uniform(.084,.417),stTouch=.21,stWander=r.uniform(.07,.41),
                 stWidth=r.randint(91,137),stMode=1 if sustained else 0)
        mod(v,'Velocity','Studio soften',-.172,mul(1,182,.023,131))
        return v,('Studio soften',.48)
    if t=='r':
        reed(v,n,.784,r.uniform(.29,.684),r.uniform(.31,.81),
             r.uniform(1.3,2.18)if sustained else r.uniform(.54,1.361),r.uniform(.34,.72),octave,r.uniform(.067,.261),r.uniform(.428,.82))
        mod(v,'Velocity','Strike',.316)
        return v,('Brightness',.398)
    if t=='m':
        sample(v,x,.971,octave,1,r.randint(97,143))
        v['msTouch']=.126
        return v,('Cutoff',.214)
    if t=='g':
        start=.156 if n<20 else .209
        if n in (1,7,10,15,19):start=.388
        mode=r.choice([2,3,4]) if not short else r.choice([0,2,3])
        lo,hi=(127,359) if sustained else (51,159)
        if mode==0:start=r.choice([0,.027,.125])
        grain(v,x,.934,mode,start,r.randint(lo,hi),r.uniform(.052,.64),r.uniform(.026,.263),r.uniform(.34,.88),r.uniform(2.1,10.69),octave)
        if mode>1:
            mod(v,'LFO 2','Grain start',.086)
            return v,('Grain start',.325)
        return v,('Cutoff',.273)
    raise ValueError(code)
