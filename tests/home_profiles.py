"""Semantic profiles independent of household entity IDs."""
MODES=("normal","missing","zero","low","faults","partial","mixed_wifi","lock_history","lock_open","invalid","presence_variants","duration_zero","ac_idle","washer_paused","airer_conflict","airer_motion","unpaid","all_on","out_of_range")

def profile(d,mode):
    values={}
    def put(e,v,**attrs):
        values[e]=(str(v),attrs)
    if mode=="missing":
        return values
    for n,ids in d['family'].items():
        for e in ids:
            put(e,"home" if n in ("爸爸","奶奶") else "not_home")
    for i,(n,row) in enumerate(d['climate'].items()):
        put(row['temp'],20.1+i*.7)
        put(row['hum'],50+i*5)
    for n,row in d['rooms'].items():
        put(row['presence'],"NoOne" if row['kind']=="radar" else "无人")
        put(row['lux'],12)
        put(row['present'],4.5)
        put(row['absent'],8)
    for e in d['batteries'].values():put(e,80)
    for e in d['water'].values():put(e,"否")
    for e in d['curtains'].values():put(e,"closed",current_position=0)
    for e in d['lights'].values():put(e,"off")
    A=d['app']
    for k in ('w','b','a','m','s','p','f'):
        for e in A[k].values():put(e,"off")
    put(A['b']['main'],"off",current_temperature=26)
    put(A['b']['fault'],"No Faults")
    put(A['b']['sterilize'],"Idle")
    put(A['a']['main'],"closed")
    put(A['a']['speed'],0)
    put(A['a']['fault'],"无故障")
    put(A['a']['final'],"2026-11-30T15:00:00+08:00",event_type="最终位置上报",**{'当前位置（事件上报用）':9})
    put(A['p']['main'],"待机中")
    for k in ('fault','bits'):put(A['p'][k],0)
    for k in ('ppc','ro'):put(A['p'][k],95)
    put(d['lock'],"已上锁，反锁：1，童锁：0")
    put(d['lockevent'],"2026-11-30T15:00:00+08:00",锁动作=1)
    put(d['lid'],"开着")
    put(d['heater'],"off")
    put(d['protector'],"无故障")
    for n,e in d['utility'].items():put(e,83.05,**({'arrears':0} if n=='水费' else {}))
    put(d['gasdebt'],0)
    if mode=='zero':
        for row in d['climate'].values():put(row['temp'],0);put(row['hum'],0)
        for row in d['rooms'].values():put(row['lux'],0)
        for e in d['batteries'].values():put(e,0)
        for n,e in d['utility'].items():put(e,0,**({'arrears':0} if n=='水费' else {}))
    elif mode=='low':
        for i,e in enumerate(d['batteries'].values()):put(e,(19.99,20,0,100)[i%4])
        put(A['p']['ppc'],14.99);put(A['p']['ro'],15)
        for i,(n,e) in enumerate(d['utility'].items()):put(e,(24.99,25,49.99,50)[i],**({'arrears':0} if n=='水费' else {}))
    elif mode=='faults':
        put(A['w']['power'],'on');put(A['w']['phase'],'故障');put(A['w']['message'],'故障提示')
        put(A['b']['fault'],'异常');put(A['a']['fault'],'电机故障');put(A['p']['fault'],2);put(d['protector'],'过载')
        put(d['water']['厨房'],'是');put(d['lock'],'门未关')
    elif mode=='partial':
        put(d['climate']['主卧']['temp'],'unavailable');put(d['climate']['次卧']['hum'],'unknown')
        put(next(iter(d['batteries'].values())),'unknown');put(d['water']['阳台'],'unknown');put(A['p']['bits'],'unknown');put(d['gasdebt'],'unknown')
        put(d['utility']['水费'],'unknown');put(next(iter(d['lights'].values())),'unavailable')
    elif mode=='mixed_wifi':
        for i,e in enumerate(d['family']['爸爸']):put(e,'home' if i==0 else 'unknown')
        for i,e in enumerate(d['family']['妈妈']):put(e,'not_home' if i==0 else 'unknown')
        for e in d['family']['奶奶']:put(e,'unknown')
    elif mode=='lock_history':put(d['lock'],'unknown')
    elif mode=='lock_open':put(d['lock'],'已开锁，反锁：0，童锁：1')
    elif mode=='invalid':
        for row in d['climate'].values():put(row['temp'],'nan');put(row['hum'],'inf')
        for row in d['rooms'].values():put(row['lux'],'nan');put(row['presence'],'有人_02')
        for e in d['batteries'].values():put(e,-1)
        put(d['lock'],'unknown');put(d['lockevent'],'not a date',锁动作=1)
        put(A['a']['final'],'not a date',event_type='最终位置上报',**{'当前位置（事件上报用）':9})
    elif mode=='presence_variants':
        for row,s in zip(d['rooms'].values(),('有人_255','有人_255','有人_256','有人','SomeOne')):put(row['presence'],s)
    elif mode=='duration_zero':
        for row in d['rooms'].values():put(row['presence'],'有人');put(row['present'],0);put(row['absent'],0)
    elif mode=='ac_idle':
        put(A['m']['main'],'cool',hvac_action='idle');put(A['s']['main'],'heat',hvac_action='unknown')
    elif mode=='washer_paused':
        put(A['w']['power'],'on');put(A['w']['phase'],'洗涤');put(A['w']['cycle'],'on');put(A['w']['mode'],'暂停');put(A['w']['message'],'无')
    elif mode in ('airer_conflict','airer_motion'):
        put(A['a']['main'],'opening');put(A['a']['speed'],0 if mode=='airer_conflict' else 5)
        put(A['a']['moving'],'2026-11-30T15:01:00+08:00',event_type='位置上报',**{'当前位置（事件上报用）':12})
    elif mode=='unpaid':
        for n,e in d['utility'].items():put(e,-10,**({'arrears':12} if n=='水费' else {}))
        put(d['gasdebt'],8)
    elif mode=='all_on':
        for e in d['lights'].values():put(e,'on')
        for e in d['curtains'].values():put(e,'opening',current_position=52.4)
        put(A['w']['power'],'on');put(A['w']['phase'],'洗涤');put(A['w']['cycle'],'on');put(A['w']['mode'],'启动');put(A['w']['message'],'无')
        put(A['m']['main'],'cool',hvac_action='cooling');put(A['s']['main'],'heat',hvac_action='heating')
        for k in ('heat','vent','blow'):put(A['b'][k],'on')
        put(A['b']['sterilize'],'杀菌进行中');put(A['f']['main'],'on');put(A['p']['main'],'净水中');put(d['heater'],'on');put(d['lid'],'关着')
    elif mode=='out_of_range':
        for row in d['climate'].values():put(row['temp'],81);put(row['hum'],101)
        for row in d['rooms'].values():put(row['lux'],200001);put(row['present'],1000001);put(row['absent'],-1)
        for e in d['curtains'].values():put(e,'open',current_position=101)
        for e in d['batteries'].values():put(e,101)
        put(A['b']['main'],'off',current_temperature=-31)
    return values
