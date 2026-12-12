"""Original Wayfarer market pieces. Coordinates in metres, Z up, viewer on -Y."""
import math


def market_stall(add, solid, lathe):
    # A textile arcade over a boarded counter. Construct each stripe as a solid
    # curved profile with its own rolled, scalloped valance.
    add('Foot rail', 'Iron', (0,0,.135), (2.20,1.15,.16), bevel=.026)
    add('Counter shadow', 'Iron', (0,0,.535), (2.06,1.01,.70))
    for j in range(9):
        x = (j-4)*.219
        add('Counter stave', 'Boards', (x,0,.54), (.212,1.037,.69), bevel=.01)
    add('Countertop', 'Iron', (0,0,.90), (2.28,1.24,.115), bevel=.018)
    add('Counter lip', 'Gilt', (0,0,.885), (2.30,1.25,.034), bevel=.009)
    add('Inlaid border', 'Gilt', (0,0,.225), (2.085,1.057,.042))
    for x in (-1.015,1.015):
        for y in (-.48,.48):
            add('Pillar', 'Iron', (x,y,1.09), (.13,.13,2.14), bevel=.012)
            add('Shoe', 'Gilt', (x,y,.085), (.19,.202,.17), bevel=.015)
            add('Neck ring', 'Gilt', (x,y,1.855), (.154,.154,.105), bevel=.012)
            add('Capital', 'Boards', (x,y,2.065), (.196,.196,.24), bevel=.017)
        add('Raft', 'Iron', (x,0,2.077), (.12,1.36,.097))
        add('Gable', 'Iron', (x,.07,2.37), (.104,.096,.515))
        add('Peak', 'Gilt', (x,.07,2.706), (.136,.136,.245),'pin')
        add('Peak jewel', 'Jewel', (x,.07,2.84), (.126,.126,.184),'diamond')
    add('Crest', 'Gilt', (0,.07,2.658), (2.762,.105,.10), bevel=.018)
    for y in (-.692,.692):
        add('Awning support', 'Iron', (0,y,2.052), (2.64,.098,.099))
    add('Medallion', 'Iron', (0,-.534,.55), (.62,.09,.58),'diamond',bevel=.02)
    add('Compass', 'Gilt', (0,-.586,.55), (.46,.043,.435),'star')
    add('Heart', 'Jewel', (0,-.61,.55), (.143,.039,.135),'diamond')
    for i in range(-4,5):
        x=i*.30
        mat='Boards' if i%2==0 else 'Enamel'
        path=[(-.822,2.098),(-.70,2.177),(-.42,2.276),(-.19,2.402),
              (.07,2.669),(.28,2.429),(.53,2.271),(.805,2.153)]
        section=path+[(y,z-.052) for y,z in reversed(path)]
        solid('Canvas sail',mat,[(x+dx,y,z) for dx in (-.1495,.1495) for y,z in section],len(section))
        edge=[(-.149,2.083),(.149,2.083)]
        edge.extend((.149*math.cos(j*math.pi/8),1.977-.118*math.sin(j*math.pi/8)) for j in range(9))
        solid('Valance',mat,[(x+dx,y,z) for y in (-.825,-.77) for dx,z in edge],len(edge))
        if i%2==0:
            add('Valance mark','Gilt',(x,-.828,1.972),(.082,.026,.13),'diamond')
    # A trio of graduated, lidded ceramic tea caddies.
    for i,x in enumerate((-.71,-.40,-.075,.29,.66)):
        h=(.30,.42,.29,.39,.33)[i]
        r=(.139,.165,.141,.182,.162)[i]
        z=.945
        lathe('Tea jar',('Enamel','Boards','Gilt')[i%3],x,-.201,z,
              [(0,r*.68),(.18*h,r*.92),(.58*h,r),(.82*h,.76*r),(h,.7*r)],10)
        lathe('Glazed lid','Iron',x,-.201,z+h, [(-.022,r*.8),(.018,r*.8),(.052,.038)],10)
        add('Stopper','Gilt',(x,-.201,z+h+.067),(.076,.076,.056),'pin')
        add('Label','Gilt' if i!=2 else 'Enamel',(x,-.201-r,z+.50*h),(.097,.052,.127),'diamond')
    for x in (-.81,.81):
        add('Lanyard','Gilt',(x,-.682,1.929),(.026,.026,.361),'pin')
        lathe('Paper lamp','Jewel',x,-.682,1.59,[(0,.054),(.058,.112),(.133,.126),(.21,.105),(.259,.056)])
        for dz in (.008,.251):
            add('Lantern hoop','Iron',(x,-.682,1.59+dz),(.143,.143,.049),'pin')
        add('Tassel','Gilt',(x,-.682,1.532),(.042,.042,.124),'pin')


def handcart(add, solid, lathe):
    # Wheel planes face the sides of the cart. Profile the hubs and rim separately.
    add('Axle','Iron',(-.18,0,.483),(.132,1.411,.136),bevel=.02)
    add('Undercarriage','Iron',(0,0,.593),(1.72,.92,.147),bevel=.017)
    for j in range(5):
        add('Floor plank','Boards',(0,(j-2)*.191,.685),(1.70,.186,.088))
    for sign in (-1,1):
        for x in (-.776,.776):
            add('Upright','Iron',(x,sign*.453,.935),(.105,.099,.722),bevel=.011)
            add('Post cap','Gilt',(x,sign*.453,1.298),(.137,.14,.08),bevel=.014)
        for j in range(3):
            add('Side plank','Boards',(0,sign*.445,.79+j*.162),(1.603,.078,.147),bevel=.011)
            add('End board','Boards',(sign*.758,0,.79+j*.162),(.069,.873,.147),bevel=.011)
        add('Toprail','Gilt',(0,sign*.453,1.218),(1.64,.089,.056),bevel=.009)
        add('Endrail','Gilt',(sign*.767,0,1.218),(.088,.941,.056),bevel=.009)
        add('Rest','Iron',(.621,sign*.345,.28),(.094,.10,.56),bevel=.012)
        add('Rest boot','Gilt',(.621,sign*.345,.056),(.112,.118,.112),bevel=.013)
        add('Pull shaft','Iron',(1.142,sign*.33,.686),(1.415,.101,.104),bevel=.015,turn=-12)
        add('Hand grip','Enamel',(1.731,sign*.33,.811),(.313,.124,.131),bevel=.02,turn=-12)
        add('Grip cap','Gilt',(1.877,sign*.33,.842),(.054,.135,.137),bevel=.009,turn=-12)
        y=.589*sign
        center=(-.18,y,.483)
        add('Wheel','Iron',center,(.966,.126,.966),'ring',segments=16)
        add('Wheel inlay','Gilt',(-.18,y+.068*sign,.483),(.889,.034,.889),'ring',segments=16)
        for angle in range(0,180,36):
            add('Spoke','Enamel',center,(.852,.073,.06),bevel=.009,turn=angle)
        add('Hub','Iron',center,(.271,.225,.271),'disc',segments=12)
        add('Boss','Gilt',(-.18,sign*.705,.483),(.192,.071,.192),'disc',segments=12)
        add('Hub jewel','Jewel',(-.18,sign*.747,.483),(.108,.047,.108),'diamond')
        for x in (-.776,.776):
            for z in (.79,1.108):
                add('Peg','Gilt',(x,sign*.507,z),(.054,.03,.054),'disc')
    # Cloth bales with rolled ends, two lashings and an inset star on the tailboard.
    for k,(x,z) in enumerate(((-.432,1.107),(.022,1.12),(-.193,1.482))):
        add('Rolled cloth','Enamel' if k!=1 else 'Gilt',(x,0,z),(.448,.846,.448),'disc',segments=12)
        for s in (-1,1):
            add('Tie','Iron',(x,s*.253,z),(.485,.064,.485),'ring',segments=12)
            add('Roll end','Boards',(x,s*.419,z),(.182,.024,.182),'disc',segments=12)
    add('Seal','Iron',(.79,0,.963),(.12,.375,.385),bevel=.036)
    add('Seal star','Gilt',(.852,0,.963),(.29,.039,.293),'star').rotation_euler.z=math.pi/2
    add('Cargo crate','Iron',(.5,0,.965),(.379,.811,.528))


def sun_lamp(add, solid, lathe):
    # Stepped octagonal foundation, ribbed silk lantern and two concave roofs.
    def tier(name,mat,profile,n=8):
        lathe(name,mat,0,0,0,profile,n)
    tier('Footing','Iron',[(0,.354),(.072,.354),(.155,.311),(.179,.311)])
    tier('Base trim','Gilt',[(.144,.322),(.193,.322),(.222,.274)])
    tier('Plinth','Boards',[(.21,.273),(.253,.254),(.427,.205),(.476,.24)])
    tier('Crown','Iron',[(.45,.248),(.519,.248),(.56,.195)])
    tier('Shaft','Boards',[(.542,.143),(1.137,.098),(1.277,.145)])
    for z,r,h in ((.548,.174,.064),(.67,.147,.05),(1.141,.135,.053),(1.265,.167,.064)):
        tier('Brass collar','Gilt',[(z-h/2,r),(z+h/2,r)])
    tier('Cup','Iron',[(1.267,.154),(1.366,.285),(1.414,.365),(1.465,.354)])
    tier('Sill','Gilt',[(1.438,.36),(1.484,.366)])
    tier('Luminous silk','Jewel',[(1.469,.249),(1.568,.29),(1.795,.313),(2.03,.261),(2.11,.224)],16)
    for z,r in ((1.553,.296),(1.655,.313),(1.779,.322),(1.911,.302),(2.027,.276)):
        tier('Silk rib','Gilt',[(z-.009,r),(z+.009,r)],16)
    for j in range(8):
        a=(j+.5)*math.tau/8
        x,y=.318*math.cos(a),.318*math.sin(a)
        add('Cage post','Iron',(x,y,1.798),(.035,.035,.681),'pin')
        for z in (1.522,2.061):
            add('Socket','Gilt',(x,y,z),(.068,.068,.105),'pin')
    for s in (-1,1):
        add('Compass surround','Iron',(0,s*.305,1.784),(.292,.063,.382),'diamond',bevel=.015)
        add('Sunburst','Gilt',(0,s*.346,1.784),(.222,.045,.30),'star')
        add('Sun core','Jewel',(0,s*.375,1.784),(.075,.035,.118),'diamond')
    tier('Lintel','Iron',[(2.082,.349),(2.153,.387)])
    tier('Eave lip','Gilt',[(2.129,.52),(2.163,.553),(2.192,.559)])
    tier('Lower roof','Boards',[(2.174,.55),(2.221,.525),(2.261,.344),(2.351,.205),(2.435,.152)])
    tier('Pagoda band','Gilt',[(2.393,.202),(2.459,.204)])
    tier('Upper lip','Gilt',[(2.431,.328),(2.474,.355)])
    tier('Upper roof','Iron',[(2.454,.347),(2.50,.33),(2.556,.191),(2.66,.102)])
    tier('Crown ring','Gilt',[(2.638,.138),(2.701,.138)])
    tier('Finial','Enamel',[(2.686,.069),(2.796,.148),(3.007,.014)])
    for j in range(8):
        a=math.tau*j/8
        x,y=.486*math.cos(a),.486*math.sin(a)
        add('Bell cord','Gilt',(x,y,2.076),(.026,.026,.136),'pin')
        lathe('Bell','Enamel',x,y,1.954,[(0,.053),(.03,.036),(.074,.022)])
        add('Clapper','Gilt',(x,y,1.942),(.024,.024,.049),'pin')
