import io, datetime, json, os, random, secrets, socket, threading, time, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs

ROOT=Path(__file__).resolve().parent
BANK=json.loads((ROOT/'perguntas.json').read_text(encoding='utf-8'))
PAGE=(ROOT/'jogo.html').read_bytes()
LOCK=threading.RLock()
ROOM=None
PORT=int(os.environ.get("PORT", "8765"))
HOST_PASSWORD=os.environ.get("HOST_PASSWORD", "")
import hmac, hashlib
CAPYBARA_CODE=os.environ.get('CAPYBARA_CODE','')
UNLOCK_ATTEMPTS={}
MASCOTS=['cat', 'dog', 'fox', 'wolf', 'panda', 'tiger', 'lion', 'bear', 'rabbit', 'owl', 'monkey', 'frog', 'cow', 'pig', 'sheep', 'horse', 'elephant', 'hippo', 'rhino', 'zebra', 'jaguar', 'koala', 'penguin', 'eagle', 'capybara']
COLORS=['blue', 'red', 'green', 'yellow', 'orange', 'purple', 'pink', 'cyan', 'black', 'gray', 'white', 'brown']
LOOKS={'hair': ['none', 'short', 'straight', 'messy', 'tuft', 'mohawk', 'curly', 'wavy', 'fringe', 'parted', 'bun', 'pony', 'braids'], 'hair_color': ['black', 'darkbrown', 'brown', 'lightbrown', 'darkblond', 'blond', 'ginger', 'red', 'gray', 'white', 'blue', 'purple'], 'eyes': ['normal', 'happy', 'wink', 'angry', 'determined', 'surprised', 'sleepy', 'sad', 'suspicious', 'love', 'confused', 'focused'], 'eye_color': ['black', 'brown', 'honey', 'blue', 'green', 'gray', 'purple', 'red'], 'mouth': ['smile', 'open', 'neutral', 'sad', 'angry', 'surprised', 'tongue', 'smirk', 'teeth', 'whistle', 'confused', 'determined'], 'background': ['solid', 'gears', 'plate', 'safety', 'bolts', 'sparks', 'blueprint'], 'frame': ['none', 'circle', 'metal', 'gear', 'safety', 'neon'], 'frame_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver'], 'fur': ['natural', 'cream', 'brown', 'gray', 'orange', 'pink', 'blue', 'purple', 'green'], 'head': ['none', 'helmet', 'lamp', 'cap', 'mechanic_crown'], 'head_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver'], 'glasses': ['none', 'goggles', 'sunglasses'], 'glasses_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver'], 'ears': ['none', 'earmuffs'], 'ears_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver'], 'face': ['none', 'mustache'], 'face_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver'], 'shield': ['none', 'visor', 'weld'], 'shield_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver'], 'decor': ['none', 'gear', 'wrench'], 'decor_color': ['yellow', 'orange', 'red', 'blue', 'green', 'purple', 'pink', 'black', 'white', 'gray', 'gold', 'silver']}
LOOK_DEFAULTS={'hair': 'none', 'hair_color': 'brown', 'eyes': 'normal', 'eye_color': 'black', 'mouth': 'open', 'background': 'solid', 'frame': 'none', 'frame_color': 'silver', 'fur': 'natural', 'head': 'none', 'glasses': 'none', 'ears': 'none', 'face': 'none', 'shield': 'none', 'decor': 'none', 'head_color': 'yellow', 'glasses_color': 'blue', 'ears_color': 'red', 'face_color': 'black', 'shield_color': 'gray', 'decor_color': 'silver'}
def capy_token():
    return hmac.new(CAPYBARA_CODE.encode(), b'capybara-avatar-v2', hashlib.sha256).hexdigest() if CAPYBARA_CODE else ''
def capy_authorized(d,t=None):
    supplied=d.get('capy_token','')
    return bool(CAPYBARA_CODE and ((t and t.get('capy_allowed')) or (isinstance(supplied,str) and secrets.compare_digest(supplied.encode(),capy_token().encode()))))
def appearance(r,d,t=None):
    mascot=d.get('mascot',t['mascot'] if t else 'cat')
    color=d.get('color',t['color'] if t else 'blue')
    if mascot not in MASCOTS or color not in COLORS: fail('Escolha um personagem e uma cor válidos.')
    allowed=capy_authorized(d,t)
    if mascot=='capybara' and not allowed: fail('Avatar indisponível. Valide seu código especial.')
    look={}
    for k,options in LOOKS.items():
        v=d.get(k,t.get(k,LOOK_DEFAULTS[k]) if t else LOOK_DEFAULTS[k])
        if not isinstance(v,str) or v not in options: fail('Personalização inválida.')
        look[k]=v
    if look['shield']=='weld' and look['head']!='none': fail('A máscara de solda não combina com outro acessório de cabeça.')
    if look['shield']=='visor' and look['head'] in ('cap','mechanic_crown'): fail('A viseira não combina com boné ou coroa.')
    return dict(mascot=mascot,color=color,capy_allowed=allowed,**look)

def public_look(t):
    return {k:t.get(k,v) for k,v in LOOK_DEFAULTS.items()}

def ips():
    found=[]
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',80)); found.append(s.getsockname()[0])
    except OSError: pass
    try: found+=socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError: pass
    return list(dict.fromkeys(x for x in found if not x.startswith('127.') and x!='0.0.0.0'))

HOST_IPS=ips()
def token(): return secrets.token_urlsafe(24)
def now(): return time.monotonic()
def fail(msg): raise ValueError(msg)
def check_password(d):
    if not HOST_PASSWORD or not secrets.compare_digest(str(d.get('password','')).encode(), HOST_PASSWORD.encode()): fail('Senha do professor incorreta.')

def validate_questions(questions):
    if not isinstance(questions,list) or not 1<=len(questions)<=200: fail('O questionário deve ter de 1 a 200 questões.')
    clean=[]
    for i,q in enumerate(questions,1):
        if not isinstance(q,list) or len(q)!=3 or not isinstance(q[0],str) or not q[0].strip() or len(q[0])>1000 or not isinstance(q[1],list) or len(q[1])!=4 or any(not isinstance(x,str) or not x.strip() or len(x)>400 for x in q[1]) or type(q[2])!=int or q[2] not in range(4): fail(f'Questão {i} inválida.')
        clean.append([q[0].strip(),[x.strip() for x in q[1]],q[2]])
    return clean

def multiplier_tenths(r, streak):
    return 10 + min(max(streak, 0), 10) if r.get('multipliers', False) else 10

def max_score(r):
    base=1500 if r['speed'] and r['duration'] else 1000
    return sum((base*multiplier_tenths(r,n)+5)//10 for n in range(1,len(r['questions'])-len(r['annulled'])+1))

def active(r): return {k:t for k,t in r['teams'].items() if not t.get('removed')}
MODE_NAMES={'classic':'Clássico','survival':'Sobrevivência','team':'Equipes','boss':'Batalha contra o chefão'}
BOSSES=['Robô Supremo','Dragão Mecânico','Titã de Aço','Escorpião Mecânico','Kraken Industrial','Rinoceronte Blindado']
TEAM_NAMES=['Azul','Vermelha','Verde','Amarela','Roxa','Laranja','Rosa','Ciano']
TEAM_COLORS=['#438ce5','#ef5266','#35b875','#eab308','#a66aeb','#f97316','#ec4899','#06b6d4']
def configure_mode(r,d):
    mode=d.get('mode','classic'); cfg=d.get('mode_config',{})
    if mode not in MODE_NAMES or not isinstance(cfg,dict): fail('Modalidade inválida.')
    def choice(k,allowed,default):
        v=cfg.get(k,default)
        if v not in allowed: fail('Configuração inválida: '+k)
        return v
    def flag(k,default=False): return cfg.get(k,default) is True
    c={}
    if mode=='survival':
        c=dict(lives=choice('lives',range(1,6),3),recover=flag('recover'),target=choice('target',[3,5,7,10],5),eliminated=choice('eliminated',['training','spectator'],'training'),continuation=flag('continuation'))
    elif mode=='team':
        n=choice('count',range(2,9),4); names=cfg.get('names',['Equipe '+x for x in TEAM_NAMES][:n]); colors=cfg.get('colors',TEAM_COLORS[:n])
        if not isinstance(names,list) or len(names)!=n or any(not isinstance(x,str) or not x.strip() or len(x)>32 for x in names) or len(set(x.strip().casefold() for x in names))!=n: fail('Use nomes distintos para as equipes.')
        if not isinstance(colors,list) or len(colors)!=n or any(x not in TEAM_COLORS for x in colors) or len(set(colors))!=n: fail('Use cores distintas para as equipes.')
        c=dict(count=n,names=[x.strip() for x in names],colors=colors,formation=choice('formation',['free','random','manual'],'random'),score=choice('score',['sum','average','accuracy'],'average'),balance=flag('balance',True),ranking=flag('ranking',True),podium=flag('podium',True))
    elif mode=='boss':
        boss=choice('boss',BOSSES+['random'],BOSSES[0]); diff=choice('difficulty',['easy','normal','hard','extreme','custom'],'normal'); custom=cfg.get('custom',500000)
        if type(custom)!=int or not 1<=custom<=10**12: fail('Energia personalizada inválida.')
        c=dict(boss=random.choice(BOSSES) if boss=='random' else boss,difficulty=diff,custom=custom,counter=flag('counter'),tolerance=choice('tolerance',[.2,.4,.6],.4),continuation=flag('continuation',True),ranking=flag('ranking',True),podium=flag('podium',True))
    r.update(mode=mode,mode_config=c,match_id=token(),initial_count=0,initial_groups={},boss_initial=0,class_initial=0,outcome=None,outcome_round=None,manual_end=False,exported=False,mode_history={},groups=[])
    if not r['duration']: r['speed']=False

def assign_groups(r,shuffle=False):
    ids=list(active(r)); n=r['mode_config']['count']
    if shuffle: random.shuffle(ids)
    for i,k in enumerate(ids): r['teams'][k]['group']=i%n

def start_mode(r):
    mode=r['mode']; c=r['mode_config']; members=active(r); n=len(members)
    if not n or (mode in ('team','survival') and n<2): fail('Participantes insuficientes para esta modalidade.')
    if mode=='team':
        if n<c['count']: fail('Há menos participantes do que equipes.')
        if c['formation']=='random' and any(t.get('group') not in range(c['count']) for t in members.values()): assign_groups(r,True)
        if any(t.get('group') not in range(c['count']) for t in members.values()): fail('Organize todos os participantes em equipes.')
        r['initial_groups']={g:[k for k,t in members.items() if t['group']==g] for g in range(c['count'])}
        if any(not x for x in r['initial_groups'].values()): fail('Não é possível iniciar com equipes vazias.')
    if mode=='boss':
        base=n*len(r['questions'])*1000
        r['boss_initial']=c['custom'] if c['difficulty']=='custom' else round(base*{'easy':.4,'normal':.6,'hard':.8,'extreme':1}[c['difficulty']])
        if r['boss_initial']>n*max_score(r): fail(f'Energia impossível: máximo teórico {n*max_score(r)}.')
        r['class_initial']=round(base*c['tolerance']) if c['counter'] else 0
    r['initial_count']=n
    recompute(r)

def individual_key(t):
    from fractions import Fraction
    times=t.get('correct_times',[])
    return (-t['score'],-t['correct'],-t['best_streak'],sum(times)/len(times) if t.get('timed_tiebreak') and times else 0)

def rank_key(t):
    if 'lives' in t: return (0 if t['lives']>0 else 1,-t['lives'],-(t.get('eliminated_at') or 0),*individual_key(t))
    return individual_key(t)

def ranks(teams):
    ordered=sorted(teams,key=lambda k:rank_key(teams[k])); result={}; prev=None; rank=0
    for i,k in enumerate(ordered):
        key=rank_key(teams[k])
        if key!=prev: rank=i+1; prev=key
        result[k]=rank
    return result

def group_results(r,round_count,round_index=None):
    from fractions import Fraction
    from statistics import pstdev
    c=r['mode_config']; rows=[]
    for g,ids in r['initial_groups'].items():
        ts=[r['teams'][k] for k in ids]; n=len(ts); points=sum(t['score'] for t in ts); hits=sum(t['correct'] for t in ts); opp=n*round_count
        average=Fraction(points,n); accuracy=Fraction(hits,opp) if opp else Fraction(0); record=Fraction(sum(t['best_streak'] for t in ts),n); times=[v for t in ts for v in t['correct_times']]; mt=sum(times)/len(times) if times and r['duration'] and r['speed'] else 0
        value={'sum':points,'average':average,'accuracy':accuracy*100}[c['score']]; withdrawn=all(t.get('removed') and (round_index is None or t.get('removed_at',-1)<=round_index) for t in ts)
        key=(withdrawn,-value,-(average if c['score']=='accuracy' else accuracy),-record,mt)
        rows.append(dict(group=g,name=c['names'][g],color=c['colors'][g],members=n,points=points,average=float(average),accuracy=float(accuracy*100),correct=hits,opportunities=opp,value=float(value),withdrawn=withdrawn,record=float(record),deviation=pstdev([t['score'] for t in ts]) if n>1 else None,member_ids=[t['id'] for t in ts],_key=key))
    rows.sort(key=lambda x:x['_key']); prev=None; rank=0
    for i,x in enumerate(rows):
        key=x.pop('_key'); rank=i+1 if key!=prev else rank; prev=key; x['rank']=None if x['withdrawn'] else rank
    return rows


def recovery_limit(n): return 3 if n<=10 else 4 if n<=20 else 5 if n<=30 else 6 if n<=50 else 8

def recompute(r):
    # Replay round eligibility and immutable answers; competitive and pedagogical statistics are distinct.
    mode=r.get('mode','classic'); c=r.get('mode_config',{}); survival=mode=='survival'; boss=mode=='boss'; team=mode=='team'
    for t in r['teams'].values():
        t.update(score=0,correct=0,wrong=0,missed=0,streak=0,best_streak=0,earned=0,base_earned=0,speed_points=0,combo_points=0,fastest=None,correct_times=[],best_gain=0,rank_change=0,rank=0,max_multiplier=1,valid=0,timed_tiebreak=bool(r['duration'] and r['speed']),training_correct=0,training_wrong=0,training_missed=0,max_attack=0)
        if survival: t.update(lives=c['lives'],lost=0,recovered=0,eliminated_at=None,life_delta=0)
    r.update(round_stats={},mode_history={},outcome=None,outcome_round=None,groups=[],boss_hp=r.get('boss_initial',0),class_hp=r.get('class_initial',0),last_attack=0,last_counter=0)
    valid_rounds=0; old_group_rank={}
    for i in sorted(r['closed']):
        cohort={k:r['teams'][k] for k in r['eligible'].get(i,set()) if k in r['teams']}
        present={k:t for k,t in cohort.items() if not t.get('removed') or t.get('removed_at',-1)>i or k in r['answers'].get(i,{})}
        before=ranks(present); prior_record=max((t['best_streak'] for t in present.values()),default=0); fastest=[]; dist=[0]*4; attack=counter=0; details={}; frozen=r['outcome'] is not None
        for t in r['teams'].values():
            t['earned']=t['base_earned']=t['rank_change']=0
            if survival: t['life_delta']=0
        if i in r['annulled']: continue
        valid_rounds+=1
        for k,t in cohort.items():
            rec=r['answers'].get(i,{}).get(k); a=rec['choice'] if rec else None; hit=a==r['questions'][i][2]
            if a is not None and k in present: dist[a]+=1
            training=frozen or (survival and t['lives']==0)
            exempt=k in r.get('exempt',{}).get(i,set()) and rec is None
            if training or exempt:
                if not exempt: t['training_correct' if hit else 'training_missed' if a is None else 'training_wrong']+=1
                details[t['id']]=dict(training=True,hit=hit if a is not None else None,points=0,lives=t.get('lives'))
                continue
            t['valid']+=1
            if hit:
                elapsed=rec['elapsed']; ratio=max(0,min(1,1-elapsed/r['duration'])) if r['duration'] else 0
                base=1000+round(500*ratio) if r['speed'] and r['duration'] else 1000
                t['streak']+=1; t['best_streak']=max(t['best_streak'],t['streak']); m=multiplier_tenths(r,t['streak']); pts=(base*m+5)//10
                t['correct']+=1; t['score']+=pts; t['earned']=pts; t['base_earned']=base; t['speed_points']+=base-1000; t['combo_points']+=pts-base; t['max_multiplier']=max(t['max_multiplier'],m/10); t['correct_times'].append(elapsed); t['fastest']=min(t['correct_times']); t['max_attack']=max(t['max_attack'],pts)
                if k in present: fastest.append((elapsed,k))
                if survival and c['recover'] and t['streak']%c['target']==0 and t['lives']<c['lives']: t['lives']+=1; t['recovered']+=1; t['life_delta']=1
                if boss: attack+=pts
            else:
                t['streak']=0; t['missed' if a is None else 'wrong']+=1
                if survival: t['lives']-=1; t['lost']+=1; t['life_delta']=-1; t['eliminated_at']=i+1 if t['lives']==0 else None
                if boss and c['counter']: counter+=1000
            details[t['id']]=dict(training=False,hit=hit if a is not None else None,points=t['earned'],lives=t.get('lives'))
        after=ranks(present)
        for k,t in present.items():
            gain=before[k]-after[k]; t['rank_change']=gain; t['best_gain']=max(t['best_gain'],gain)
        record=max((t['best_streak'] for t in present.values()),default=0)
        r['round_stats'][i]=dict(fastest=min(fastest)[1] if fastest else None,distribution=dist,recovery=[k for k,t in present.items() if t['rank_change']>=recovery_limit(len(present))],record=record,record_updated=record>prior_record)
        if survival and not frozen:
            alive=[t for t in present.values() if t['lives']>0]
            if len(alive)<=1 and r['initial_count']>=2 and present:
                r['outcome']='survivor' if alive else 'all_eliminated'; r['outcome_round']=i+1
        if boss and not frozen:
            r['boss_hp']=max(0,r['boss_hp']-attack); r['class_hp']=max(0,r['class_hp']-counter)
            if r['boss_hp']==0: r['outcome']='victory'; r['outcome_round']=i+1
            elif c['counter'] and r['class_hp']==0: r['outcome']='defeat'; r['outcome_round']=i+1
        if team:
            r['groups']=group_results(r,valid_rounds,i)
            for g in r['groups']:
                rank=g['rank']; g['movement']=(old_group_rank.get(g['group'],rank)-rank) if rank is not None else 0
                old_group_rank[g['group']]=rank or 0
        r['last_attack']=attack; r['last_counter']=counter
        r['mode_history'][i]=dict(details=details,groups=[dict(x) for x in r['groups']],boss_hp=r['boss_hp'],class_hp=r['class_hp'],attack=attack,counter=counter)
    if team:
        prev_groups={g['group']:g for g in r['groups']}; r['groups']=group_results(r,valid_rounds)
        for g in r['groups']: g['movement']=prev_groups.get(g['group'],{}).get('movement',0)
    for k,rank in ranks(active(r)).items(): r['teams'][k]['rank']=rank if valid_rounds else 0
    if r['phase']=='question':
        for t in r['teams'].values(): t.update(earned=0,base_earned=0,rank_change=0)

def reveal(r):
    if r['phase']!='question': return
    r['phase']='reveal'; r['closed'].add(r['index']); recompute(r)

def tick(r):
    if r['phase']=='question':
        members=(set(active(r)) & r['eligible'].get(r['index'],set()))-r.get('exempt',{}).get(r['index'],set()); answered=r['answers'].get(r['index'],{})
        if (r['deadline'] is not None and now()>=r['deadline']) or (all(k in answered for k in members)): reveal(r)

def next_question(r):
    if r.get('outcome') and not r['mode_config'].get('continuation'):
        r.update(phase='finished',entry_open=False,ended=time.time()); return
    r['index']+=1; r.pop('last_annul',None)
    if r['index']>=len(r['questions']): r['phase']='finished'; r['entry_open']=False; r['ended']=time.time(); return
    r['phase']='question'; r['started']=now(); r['deadline']=r['started']+r['duration'] if r['duration'] else None
    r['eligible'][r['index']]=set(active(r)); r['answers'][r['index']]={}
    if r.get('mode')=='survival' and r['mode_config']['eliminated']=='spectator' : r.setdefault('exempt',{})[r['index']]={k for k,t in active(r).items() if t.get('lives',1)==0}
    for t in r['teams'].values(): t.update(earned=0,base_earned=0,rank_change=0)

def response_monitor(r):
    # Host-only: raw answers are compared only after a round has closed.
    phase=r['phase']; i=r['index']
    if phase=='finished': i=max(r['closed'],default=-1)
    if phase not in ('question','reveal','finished') or i<0: return None
    closed=i in r['closed']
    annulled=i in r['annulled']
    eligibility=r['eligible'].get(i,set()); exemptions=r.get('exempt',{}).get(i,set())
    answers=r['answers'].get(i,{})
    statuses={}
    for k,t in active(r).items():
        if k not in eligibility: status='ineligible'
        elif k in exemptions and k not in answers: status='spectator'
        elif annulled: status='annulled'
        elif not closed: status='answered' if k in answers else 'pending'
        elif k not in answers: status='missed'
        else: status='correct' if answers[k]['choice']==r['questions'][i][2] else 'wrong'
        statuses[t['id']]=status
    return dict(number=i+1,phase='annulled' if annulled else 'result' if closed else 'waiting',statuses=statuses)

def state(r,role,t=None):
    tick(r); phase=r['phase']; i=r['index']; q=r['questions'][i] if 0<=i<len(r['questions']) else None; a=r['answers'].get(i,{})
    members=active(r); stats=r['round_stats'].get(i,{})
    def info(k,x):
        rec=a.get(k); return dict(id=x['id'],name=x['name'],mascot=x['mascot'],color=x['color'],**public_look(x),score=x['score'],correct=x['correct'],wrong=x.get('wrong',0),missed=x.get('missed',0),valid=x.get('valid',0),streak=x['streak'],best_streak=x['best_streak'],answered=rec is not None,earned=x['earned'],base_earned=x.get('base_earned',0),multiplier=multiplier_tenths(r,x['streak'])/10,rank=x.get('rank',0),rank_change=x.get('rank_change',0),best_gain=x.get('best_gain',0),connected=now()-x['seen']<9,eligible=k in r['eligible'].get(i,set()) and k not in r.get('exempt',{}).get(i,set()),group=x.get('group'),lives=x.get('lives',r.get('mode_config',{}).get('lives')),life_delta=x.get('life_delta',0) if phase=='reveal' else 0,lost=x.get('lost',0),recovered=x.get('recovered',0),eliminated_at=x.get('eliminated_at'),training_correct=x.get('training_correct',0),training_wrong=x.get('training_wrong',0),training_missed=x.get('training_missed',0),max_attack=x.get('max_attack',0),fastest_time=x.get('fastest'),elapsed=round(rec['elapsed'],2) if rec and phase=='reveal' else None)
    teams=sorted([info(k,x) for k,x in members.items()],key=lambda x:x['rank'] or 1); best=max((x['best_streak'] for x in teams),default=0)
    out=dict(animation=r.get('animation','normal'),title=r['title'],phase=phase,pin=r['pin'],total=len(r['questions']),number=min(i+1,len(r['questions'])),duration=r['duration'],remaining=max(0,r['deadline']-now()) if phase=='question' and r['deadline'] is not None else None,teams=teams,count=len(teams),multipliers=r['multipliers'],max_score=max_score(r),entry_open=r['entry_open'],last_annul=r.get('last_annul'),record_updated=stats.get('record_updated',False),annulled=i in r['annulled'],records=[x for x in teams if best and x['best_streak']==best],recovery=[members[k]['id'] for k in stats.get('recovery',[]) if k in members])
    mode=r.get('mode','classic'); c=r.get('mode_config',{}); out.update(mode=mode,mode_config=c,match_id=r['match_id'],groups=r.get('groups',[]),outcome=r.get('outcome'),outcome_round=r.get('outcome_round'),boss_initial=r.get('boss_initial',0),boss_hp=r.get('boss_hp',0),class_initial=r.get('class_initial',0),class_hp=r.get('class_hp',0),last_attack=r.get('last_attack',0),last_counter=r.get('last_counter',0),total_damage=sum(x['score'] for x in r['teams'].values()),round_hits=sum(z.get('hit') is True and not z.get('training') for z in r['mode_history'].get(i,{}).get('details',{}).values()),round_opportunities=sum(not z.get('training') for z in r['mode_history'].get(i,{}).get('details',{}).values()),initial_count=r['initial_count'],manual_end=r.get('manual_end',False),valid_rounds=len(r['closed']-r['annulled']),exported=r.get('exported',False))
    if phase=='finished' and mode=='boss' and not out['outcome'] and out['valid_rounds'] and not out['manual_end']: out['outcome']='defeat'
    if phase=='finished': out['highlights']=mode_highlights(r) if mode!='boss' or c.get('ranking',True) or role=='host' else [x for x in mode_highlights(r) if x[0] in ('União perfeita','Heróis da batalha')]
    if role=='host': out.update(links=[],history=[dict(number=j+1,question=r['questions'][j][0],annulled=j in r['annulled']) for j in sorted(r['closed']|({i} if phase=='question' else set()))])
    if role=='host': out['response_monitor']=response_monitor(r)
    if role=='host' and phase=='finished': out['replay_quiz']=dict(title=r['title'],questions=r['questions'],sources=r['sources'])
    if q and phase in ('question','reveal'): out.update(question=q[0],options=q[1])
    if q and phase=='reveal' and i not in r['annulled']:
        out.update(correct=q[2],distribution=stats.get('distribution',[0]*4)); k=stats.get('fastest'); out['fastest']=info(k,members[k]) if k in members else None
    if t:
        k=next(k for k,x in r['teams'].items() if x is t); me=info(k,t); me['capy_allowed']=bool(t.get('capy_allowed') and CAPYBARA_CODE); me['answer']=a[k]['choice'] if k in a else None
        ahead=[x['score'] for x in teams if x['score']>t['score']]; me['gap']=min(ahead)-t['score']+1 if ahead else 0; out['me']=me
    return out

def mode_highlights(r):
    ts=list(active(r).values()); out=[]; mode=r['mode']; valid=len(r['closed']-r['annulled'])
    if not valid or not ts: return out
    def best(label,items,key,condition=lambda x:True,minimum=False):
        vals=[(key(x),x['name']) for x in items if condition(x)];
        if not vals: return
        v=(min if minimum else max)(x[0] for x in vals); out.append((label,[n for k,n in vals if k==v],v))
    if mode=='survival':
        if r['outcome']=='survivor': best('Último sobrevivente',ts,lambda t:t['lives'],lambda t:t['lives']>0)
        best('Invicto',ts,lambda t:t['lives'],lambda t:t['lost']==0 and t['valid']>0)
        best('Renascimento',ts,lambda t:t['recovered'],lambda t:t['recovered']>0)
    elif mode=='team':
        gs=[g for g in r['groups'] if not g['withdrawn']]; best('Equipe campeã',gs,lambda g:-g['rank'],lambda g:not r['manual_end']); best('Equipe mais precisa',gs,lambda g:g['accuracy'],lambda g:g['opportunities']>0); best('Equipe perfeita',gs,lambda g:g['accuracy'],lambda g:g['accuracy']==100); best('Equipe equilibrada',gs,lambda g:g['deviation'],lambda g:g['deviation'] is not None,True)
        for g in gs: best('MVP — '+g['name'],[t for t in ts if t.get('group')==g['group']],lambda t:-t['rank'])
        peaks={g['group']:max((x.get('movement',0) for h in r['mode_history'].values() for x in h['groups'] if x['group']==g['group']),default=0) for g in gs}; best('Maior recuperação coletiva',gs,lambda g:peaks[g['group']],lambda g:peaks[g['group']]>0)
        best('Campeão individual',ts,lambda t:-t['rank'],lambda t:not r['manual_end'])
    elif mode=='boss':
        best('Mestre do combate',ts,lambda t:t['score'],lambda t:t['score']>0); best('Ataque poderoso',ts,lambda t:t['max_attack'],lambda t:t['max_attack']>0); best('Defensor da turma',ts,lambda t:t['wrong']+t['missed'],lambda t:t['valid']>0,True)
        perfect=[i+1 for i,h in r['mode_history'].items() if h['details'] and all(z['hit'] is True and not z['training'] for z in h['details'].values())];
        if perfect: out.append(('União perfeita',['Turma'],len(perfect)))
        if r['outcome']=='victory': out.append(('Heróis da batalha',['Turma'],None))
        best('Superação',ts,lambda t:t['best_gain'],lambda t:t['best_gain']>0)
    else:
        best('Campeão',ts,lambda t:-t['rank'],lambda t:not r['manual_end']); best('Maior recuperação',ts,lambda t:t['best_gain'],lambda t:t['best_gain']>0)
    best('Maior sequência',ts,lambda t:t['best_streak'],lambda t:t['best_streak']>0)
    best('Mais rápido',ts,lambda t:t['fastest'],lambda t:t['fastest'] is not None,True)
    if mode!='team': best('Maior precisão',ts,lambda t:t['correct']/t['valid'],lambda t:t['valid']>0)
    return out

def export_xlsx(r):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.chart import BarChart, PieChart, Reference
    from openpyxl.utils import get_column_letter
    wb=Workbook(); ws=wb.active; ws.title='Classificação geral'
    individual=wb.create_sheet('Respostas individuais'); questions=wb.create_sheet('Desempenho por questão'); records=wb.create_sheet('Sequências e recordes'); summary=wb.create_sheet('Resumo')
    def append(sheet, row):
        sheet.append(row)
        # Treat all user-provided strings as literal text, not spreadsheet formulas.
        for c in sheet[sheet.max_row]:
            if isinstance(c.value,str): c.data_type='s'
    append(ws,['Classificação','Participante','Pontuação final','Acertos','Erros','Não respondidas','Aproveitamento','Tempo médio dos acertos (s)','Maior sequência','Bônus velocidade','Bônus multiplicador','Situação'])
    closed=sorted(r['closed']); append(individual,['Participante','Situação']+[f'Q{i+1}' for i in closed]); append(records,['Participante','Maior sequência','Multiplicador máximo','Resposta correta mais rápida (s)','Maior recuperação (posições)','Situação'])
    append(questions,['Questão','Origem','Enunciado','Alternativa A','Alternativa B','Alternativa C','Alternativa D','Gabarito','Situação','A','B','C','D','Acertos','Erros','Não respondidas','Aproveitamento','Tempo médio (s)','Resposta correta mais rápida (s)','Participante mais rápido'])
    teams=sorted(r['teams'].items(),key=lambda kv:(bool(kv[1].get('removed')),rank_key(kv[1]))); counts=[0,0,0]
    for k,t in teams:
        removed=t.get('removed'); status='Removido' if removed else 'Concluído'; n=t.get('valid',0); correct=t['correct']; times=t.get('correct_times',[])
        append(ws,[None if removed else t.get('rank',0),t['name'],t['score'],correct,t.get('wrong',0),t.get('missed',0),correct/n if n else None,sum(times)/len(times) if times else None,t['best_streak'],t.get('speed_points',0),t.get('combo_points',0),status]); ws.cell(ws.max_row,7).number_format='0.0%'; ws.cell(ws.max_row,8).number_format='0.00'
        row=[t['name'],status]
        for i in closed:
            a=r['answers'].get(i,{}).get(k)
            if i in r['annulled']: v='Anulada'
            elif k not in r['eligible'].get(i,set()) or (k in r.get('exempt',{}).get(i,set()) and not a): v='Não participou'
            elif not a: v='NR'
            else: v=('Correta' if a['choice']==r['questions'][i][2] else 'Incorreta')+' · '+'ABCD'[a['choice']]+(' · Treinamento' if r['mode_history'].get(i,{}).get('details',{}).get(t['id'],{}).get('training') else '')
            row.append(v)
        append(individual,row)
        append(records,[t['name'],t['best_streak'],t.get('max_multiplier',1),t.get('fastest'),t.get('best_gain',0),status]); records.cell(records.max_row,3).number_format='0.0"×"'; records.cell(records.max_row,4).number_format='0.00'
        if not removed:
            counts[0]+=correct+t.get('training_correct',0); counts[1]+=t.get('wrong',0)+t.get('training_wrong',0); counts[2]+=t.get('missed',0)+t.get('training_missed',0)
    for i in closed:
        q=r['questions'][i]; annul=i in r['annulled']; members=r['eligible'].get(i,set())-r.get('exempt',{}).get(i,set()); answers=r['answers'].get(i,{}); entries=[(k,answers[k]) for k in members if k in answers]; dist=[sum(a['choice']==j for k,a in entries) for j in range(4)]; good=[(a['elapsed'],k) for k,a in entries if a['choice']==q[2]]; fastest=min(good) if good else None; times=[a['elapsed'] for k,a in entries]; n=len(members)
        values=[None]*11 if annul else dist+[len(good),len(entries)-len(good),n-len(entries),len(good)/n if n else None,sum(times)/len(times) if times else None,fastest[0] if fastest else None,r['teams'][fastest[1]]['name'] if fastest else None]
        append(questions,[i+1,r['sources'][i],q[0],*q[1],'ABCD'[q[2]],'Anulada' if annul else 'Válida',*values]); questions.cell(questions.max_row,17).number_format='0.0%'; questions.cell(questions.max_row,18).number_format='0.00'; questions.cell(questions.max_row,19).number_format='0.00'
    append(summary,['Indicador','Valor']); total=sum(counts)
    for row in [('Questionário',r['title']),('Data (UTC)',datetime.datetime.fromtimestamp(r['created'],datetime.timezone.utc).strftime('%d/%m/%Y %H:%M')),('Participantes',len(active(r))),('Removidos',len(teams)-len(active(r))),('Questões válidas',len(r['closed']-r['annulled'])),('Questões anuladas',len(r['annulled'])),('Aproveitamento geral',counts[0]/total if total else 0),('Duração (min)',round(((r['ended'] or time.time())-(r['began'] or r['created']))/60,2)),('Maior sequência',max((t['best_streak'] for t in active(r).values()),default=0))]: append(summary,row)
    summary['B8'].number_format='0.0%'; append(summary,['Resultado','Quantidade']); start=summary.max_row
    for label,count in zip(['Acertos','Erros','Não respondidas'],counts): append(summary,[label,count])
    chart=PieChart(); chart.title='Distribuição de respostas'; chart.add_data(Reference(summary,min_col=2,min_row=start,max_row=start+3),titles_from_data=True); chart.set_categories(Reference(summary,min_col=1,min_row=start+1,max_row=start+3)); summary.add_chart(chart,'D2')
    if closed:
        chart2=BarChart(); chart2.title='Aproveitamento por questão'; chart2.y_axis.numFmt='0%'; chart2.y_axis.scaling.max=1; chart2.add_data(Reference(questions,min_col=17,min_row=1,max_row=questions.max_row),titles_from_data=True); chart2.set_categories(Reference(questions,min_col=1,min_row=2,max_row=questions.max_row)); summary.add_chart(chart2,'D18')
    append(summary,['Modalidade',MODE_NAMES[r['mode']]])
    append(summary,['Configurações específicas',json.dumps(r['mode_config'],ensure_ascii=False)])
    append(summary,['Configuração geral',f"Tempo: {r['duration']} s; velocidade: {r['speed']}; multiplicadores: {r['multipliers']}"])
    append(summary,['Resultado', 'Inválido (sem questões válidas)' if not r['closed']-r['annulled'] else 'Encerramento manual' if r['manual_end'] else r.get('outcome') or ('defeat' if r['mode']=='boss' else 'Concluído')])
    mode=r['mode']; c=r['mode_config']; hist=r['mode_history']
    if mode=='survival':
        life=wb.create_sheet('Controle de vidas'); history=wb.create_sheet('Histórico de vidas'); elim=wb.create_sheet('Eliminações'); training=wb.create_sheet('Treinamento')
        append(life,['Participante','Iniciais','Restantes','Perdidas','Recuperadas','Pontos competitivos','Posição'])
        append(history,['Questão','Participante','Vidas','Pontos','Treinamento']); append(elim,['Participante','Questão de eliminação','Situação']); append(training,['Participante','Acertos pedagógicos','Erros pedagógicos','Ausências pedagógicas','Aproveitamento total'])
        for k,t in teams:
            append(life,[t['name'],c['lives'],t['lives'],t['lost'],t['recovered'],t['score'],t['rank'] or None]); append(elim,[t['name'],t['eliminated_at'],'Removido' if t.get('removed') else 'Eliminado' if t['lives']==0 else 'Sobrevivente'])
            total=t['valid']+t['training_correct']+t['training_wrong']+t['training_missed']; append(training,[t['name'],t['training_correct'],t['training_wrong'],t['training_missed'],(t['correct']+t['training_correct'])/total if total else None]); training.cell(training.max_row,5).number_format='0.0%'
            for i,h in hist.items():
                z=h['details'].get(t['id']);
                if z: append(history,[i+1,t['name'],z['lives'],z['points'],z['training']])
    elif mode=='team':
        ranking=wb.create_sheet('Classificação coletiva'); composition=wb.create_sheet('Composição das equipes'); perf=wb.create_sheet('Desempenho por equipe'); evolution=wb.create_sheet('Evolução coletiva'); highlights=wb.create_sheet('Destaques')
        append(ranking,['Posição','Equipe','Integrantes iniciais','Pontos','Média','Aproveitamento (%)','Acertos','Oportunidades','Retirada']); append(composition,['Equipe','Participante','Situação']); append(perf,['Questão','Equipe','Acertos','Erros e ausências']); append(evolution,['Questão','Equipe','Pontos','Média','Aproveitamento (%)','Posição']); append(highlights,['Destaque','Equipe ou participante','Valor'])
        for g in r['groups']:
            append(ranking,[g['rank'],g['name'],g['members'],g['points'],g['average'],g['accuracy'],g['correct'],g['opportunities'],g['withdrawn']]); ids=r['initial_groups'][g['group']]; ts=[r['teams'][k] for k in ids]
            for t in ts: append(composition,[g['name'],t['name'],'Removido' if t.get('removed') else 'Ativo'])
        for i,h in hist.items():
            for g in h['groups']:
                vals=[h['details'].get(r['teams'][k]['id'],{}) for k in r['initial_groups'][g['group']]]; hits=sum(z.get('hit') is True for z in vals); append(perf,[i+1,g['name'],hits,g['members']-hits]); append(evolution,[i+1,g['name'],g['points'],g['average'],g['accuracy'],g['rank']])
        for label,names,value in mode_highlights(r): append(highlights,[label,', '.join(names),value])
    elif mode=='boss':
        from openpyxl.chart import LineChart
        battle=wb.create_sheet('Resumo da batalha'); contrib=wb.create_sheet('Contribuições individuais'); attacks=wb.create_sheet('Ataques por questão'); hp=wb.create_sheet('Energia do chefão'); defense=wb.create_sheet('Energia da turma'); highlights=wb.create_sheet('Destaques')
        append(battle,['Indicador','Valor']); append(battle,['Chefão',c['boss']]); append(battle,['Dificuldade',c['difficulty']]); append(battle,['Resultado','Inválido (sem questões válidas)' if not r['closed']-r['annulled'] else r.get('outcome') or ('Encerramento manual' if r['manual_end'] else 'Derrota')]); append(battle,['Rodada decisiva',r['outcome_round']]); append(battle,['Participantes iniciais',r['initial_count']]); append(battle,['Energia inicial',r['boss_initial']]); append(battle,['Energia restante',r['boss_hp']]); append(contrib,['Participante','Dano acumulado','Acertos','Contribuição (%)']); append(attacks,['Questão','Participante','Dano','Treinamento']); append(hp,['Rodada','Energia restante','Dano coletivo']); append(defense,['Rodada','Energia restante','Dano recebido']); append(highlights,['Destaque','Participante','Valor'])
        append(hp,[0,r['boss_initial'],0]); append(defense,[0,r['class_initial'],0]); total=sum(t['score'] for k,t in teams)
        for k,t in teams: append(contrib,[t['name'],t['score'],t['correct'],100*t['score']/total if total else 0])
        names={t['id']:t['name'] for k,t in teams}
        for i,h in hist.items():
            append(hp,[i+1,h['boss_hp'],h['attack']]); append(defense,[i+1,h['class_hp'],h['counter']])
            for ident,z in h['details'].items(): append(attacks,[i+1,names[ident],z['points'],z['training']])
        for label,names,value in mode_highlights(r): append(highlights,[label,', '.join(names),value])
        for sh in [hp,defense] if c['counter'] else [hp]:
            chart=LineChart(); chart.title='Evolução da energia'; chart.add_data(Reference(sh,min_col=2,min_row=1,max_row=sh.max_row),titles_from_data=True); chart.set_categories(Reference(sh,min_col=1,min_row=2,max_row=sh.max_row)); sh.add_chart(chart,'E2')
        if not c['counter']: append(defense,['Contra-ataques desativados',None,None])
    for sheet in wb:
        sheet.freeze_panes='B2'; sheet.sheet_view.showGridLines=False
        if sheet is not summary: sheet.auto_filter.ref=sheet.dimensions
        for c in sheet[1]: c.fill=PatternFill('solid',fgColor='203D60'); c.font=Font(bold=True,color='FFFFFF'); c.alignment=Alignment(wrap_text=True,vertical='center')
        sheet.row_dimensions[1].height=32
        for col in sheet.columns:
            idx=col[0].column; length=max((len(str(c.value or '')) for c in col),default=12); sheet.column_dimensions[get_column_letter(idx)].width=min(55,max(13,length+2))
        for row in sheet.iter_rows(min_row=2):
            for c in row:
                if c.row%2==0: c.fill=PatternFill('solid',fgColor='EEF3F8')
                c.alignment=Alignment(vertical='top',wrap_text=True)
                if sheet is individual and c.column>=3:
                    if str(c.value).startswith('Correta'): c.fill=PatternFill('solid',fgColor='D1FAE5')
                    elif str(c.value).startswith('Incorreta'): c.fill=PatternFill('solid',fgColor='FEE2E2')
                    elif c.value=='Anulada': c.fill=PatternFill('solid',fgColor='E2E8F0')
    out=io.BytesIO(); wb.save(out); return out.getvalue()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,status,data,kind='application/json; charset=utf-8'):
        if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError): pass
    def auth(self, tok):
        if ROOM is None: fail('Nenhuma sala disponível. Peça ao professor para criar uma sala.')
        if tok==ROOM['host']: return 'host',None
        if tok in ROOM['teams']:
            t=ROOM['teams'][tok]
            if t.get('removed'): fail('O professor encerrou sua participação nesta competição.')
            t['seen']=now(); return 'team',t
        fail('Sessão inválida ou encerrada. Entre novamente.')
    def do_GET(self):
        path=urlsplit(self.path)
        if path.path=='/health': self.send(200,{'ok':True}); return
        if path.path=='/': self.send(200,PAGE,'text/html; charset=utf-8'); return
        if path.path=='/api/mascots':
            pin=parse_qs(path.query).get('pin',[''])[0]
            with LOCK:
                available=bool(ROOM and ROOM['pin']==pin and ROOM['entry_open'] and ROOM['phase']!='finished')
                used=[]
                if len(used)==len(MASCOTS): used=[]
            self.send(200,{'available':available,'used':used}); return
        if path.path=='/api/qr':
            pin=parse_qs(path.query).get('pin',[''])[0]
            with LOCK: valid=bool(ROOM and ROOM['pin']==pin and ROOM['phase']!='finished')
            if not valid: self.send(404,{'error':'Sala indisponível.'}); return
            import qrcode, qrcode.image.svg
            host=os.environ.get('RENDER_EXTERNAL_URL') or ('http://'+self.headers.get('Host','localhost'))
            img=qrcode.make(host.rstrip('/')+'/?pin='+pin,image_factory=qrcode.image.svg.SvgPathImage,border=4,box_size=8); buf=io.BytesIO(); img.save(buf); self.send(200,buf.getvalue(),'image/svg+xml'); return
        if path.path=='/api/export':
            try:
                with LOCK:
                    role,t=self.auth(self.headers.get('Authorization','').removeprefix('Bearer '))
                    if role!='host' or ROOM['phase']!='finished': fail('Exportação disponível ao professor no resultado final.')
                    data=export_xlsx(ROOM); ROOM['exported']=True
                self.send(200,data,'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
            except ValueError as e: self.send(400,{'error':str(e)})
            return
        if path.path=='/api/state':
            try:
                with LOCK:
                    role,t=self.auth(self.headers.get('Authorization','').removeprefix('Bearer ')); result=state(ROOM,role,t)
                self.send(200,result)
            except ValueError as e: self.send(400,{'error':str(e)})
        else: self.send(404,{'error':'Página não encontrada.'})
    def do_POST(self):
        global ROOM
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length<0 or length>2000000: fail('Solicitação muito grande.')
            d=json.loads(self.rfile.read(length)); action=d.get('action'); tok=d.get('token','')
            with LOCK:
                if action=='unlock_avatar':
                    if not CAPYBARA_CODE: fail('Código especial ainda não configurado.')
                    ip=self.client_address[0]; stamp=now()
                    for key in list(UNLOCK_ATTEMPTS):
                        if stamp-UNLOCK_ATTEMPTS[key][0]>60: del UNLOCK_ATTEMPTS[key]
                    start,attempts=UNLOCK_ATTEMPTS.get(ip,(stamp,0))
                    if attempts>=5: fail('Muitas tentativas. Tente novamente em um minuto.')
                    UNLOCK_ATTEMPTS[ip]=(start,attempts+1)
                    if not secrets.compare_digest(str(d.get('code','')).encode(),CAPYBARA_CODE.encode()): fail('Código inválido.')
                    result={'capy_token':capy_token()}
                elif action=='check_avatar':
                    result={'unlocked':capy_authorized(d)}
                elif action=='library':
                    check_password(d)
                    result={'questions':BANK}
                elif action=='create':
                    check_password(d)
                    if ROOM and ROOM['phase']!='finished' and tok!=ROOM['host']: fail('Já existe uma sala ativa. Encerre a partida na aba original do professor.')
                    duration=int(d.get('duration',20))
                    if duration not in (0,10,15,20,30,60): fail('Tempo inválido.')
                    questions=validate_questions(d.get('questions',BANK))
                    count=d.get('count',len(questions))
                    if type(count)!=int or not 1<=count<=len(questions): fail('Quantidade de perguntas inválida.')
                    sources=d.get('sources',[])
                    if not isinstance(sources,list) or len(sources)!=len(questions) or any(not isinstance(x,str) for x in sources): sources=[str(d.get('title','Questionário'))]*len(questions)
                    pairs=list(zip(questions,sources))
                    if d.get('shuffle'): random.shuffle(pairs)
                    questions,sources=map(list,zip(*pairs[:count]))
                    if d.get('shuffle_options'):
                        for q in questions:
                            indices=list(range(4)); random.shuffle(indices)
                            q[1]=[q[1][i] for i in indices]; q[2]=indices.index(q[2])
                    title=str(d.get('title','Matemática Aplicada à Mecânica')).strip()[:100] or 'Questionário' 
                    animation=d.get('animation','normal')
                    if animation not in ('reduced','normal','full'): fail('Intensidade inválida.')
                    new_room=dict(animation=animation,title=title,host=token(),pin=str(secrets.randbelow(900000)+100000),phase='lobby',teams={},questions=questions,index=-1,duration=duration,speed=bool(d.get('speed')),multipliers=d.get('multipliers') is True,deadline=None,sources=[x[:100] for x in sources],entry_open=True,answers={},eligible={},closed=set(),annulled=set(),round_stats={},created=time.time(),began=None,ended=None)
                    configure_mode(new_room,d); ROOM=new_room
                    result={'token':ROOM['host'],'state':state(ROOM,'host')}
                elif action=='replay':
                    role,_=self.auth(tok); old=ROOM
                    if role!='host' or old['phase']!='finished': fail('Partida ainda não encerrada.')
                    if not old.get('exported') and d.get('confirm_discard') is not True: fail('Exporte os resultados ou confirme o descarte.')
                    import copy
                    new=copy.deepcopy(old); new.update(phase='lobby',index=-1,entry_open=True,answers={},eligible={},exempt={},closed=set(),annulled=set(),round_stats={},created=time.time(),began=None,ended=None,deadline=None)
                    new.pop('last_annul',None)
                    if 'questions' in d:
                        qs=validate_questions(d['questions']); count=d.get('count',len(qs)); src=d.get('sources',[])
                        if type(count)!=int or not 1<=count<=len(qs): fail('Quantidade inválida.')
                        if not isinstance(src,list) or len(src)!=len(qs) or any(not isinstance(v,str) for v in src): src=[str(d.get('title','Questionário'))]*len(qs)
                        pairs=list(zip(qs,src))
                        if d.get('shuffle'): random.shuffle(pairs)
                        qs,src=map(list,zip(*pairs[:count]))
                        if d.get('shuffle_options'):
                            for q in qs:
                                indices=list(range(4)); random.shuffle(indices); q[1]=[q[1][i] for i in indices]; q[2]=indices.index(q[2])
                        new.update(questions=qs,sources=src,title=str(d.get('title','Questionário'))[:100])
                    duration=d.get('duration',new['duration']); animation=d.get('animation',new['animation'])
                    if duration not in (0,10,15,20,30,60) or animation not in ('reduced','normal','full'): fail('Configuração geral inválida.')
                    new.update(duration=duration,animation=animation,speed=d.get('speed',new['speed']) is True,multipliers=d.get('multipliers',new['multipliers']) is True)
                    configure_mode(new,d)
                    if d.get('keep_players') is not True: new['teams']={}; new['pin']=str(secrets.randbelow(900000)+100000)
                    else:
                        new['teams']={k:t for k,t in new['teams'].items() if not t.get('removed')}
                        for t in new['teams'].values():
                            t.pop('lives',None); t.pop('group',None)
                            if d.get('keep_avatar') is not True: t.update(mascot='cat',color='blue',**LOOK_DEFAULTS)
                    if new['mode']=='team' and new['mode_config']['formation']=='random': assign_groups(new,True)
                    recompute(new); ROOM=new; result={'state':state(ROOM,'host')}
                elif action=='join':
                    if not ROOM or d.get('pin')!=ROOM['pin']: fail('PIN incorreto. Confira o código no projetor.')
                    if not ROOM['entry_open'] or ROOM['phase']=='finished' or (ROOM['phase']!='lobby' and ROOM['mode']!='classic'): fail('Entrada fechada. Use o mesmo celular para reconectar.')
                    name=str(d.get('name','')).strip()[:32]
                    if not name: fail('Digite o nome da equipe.')
                    if any(t['name'].casefold()==name.casefold() for t in ROOM['teams'].values() if not t.get('removed')): fail('Esse nome já está em uso.')
                    k=token(); t=dict(id=secrets.token_hex(8),name=name,seen=now(),score=0,correct=0,streak=0,best_streak=0,earned=0,base_earned=0,**appearance(ROOM,d)); ROOM['teams'][k]=t
                    if ROOM['mode']=='team':
                        c=ROOM['mode_config']; counts=[sum(x.get('group')==g for x in active(ROOM).values()) for g in range(c['count'])]; t['group']=random.choice([g for g,n in enumerate(counts) if n==min(counts)]) if c['formation']=='random' else None
                    result={'token':k,'state':state(ROOM,'team',t)}
                else:
                    role,t=self.auth(tok); r=ROOM; tick(r)
                    if action=='answer':
                        if role!='team' or r['phase']!='question' or d.get('number')!=r['index']+1 or d.get('match_id')!=r['match_id']: fail('A questão já foi encerrada ou mudou.')
                        if tok not in r['eligible'].get(r['index'],set()) or tok in r.get('exempt',{}).get(r['index'],set()): fail('Aguarde a próxima questão.')
                        if tok in r['answers'][r['index']]: fail('Sua resposta já foi registrada.')
                        a=d.get('choice')
                        if type(a)!=int or a not in range(4): fail('Alternativa inválida.')
                        r['answers'][r['index']][tok]=dict(choice=a,elapsed=now()-r['started']); tick(r)
                    elif action=='appearance':
                        if role!='team' or r['phase']!='lobby': fail('A personalização só pode ser alterada antes da competição.')
                        t.update(appearance(r,d,t))
                    elif action=='group' and r['phase']=='lobby' and r['mode']=='team':
                        c=r['mode_config']; group=d.get('group'); target=t if role=='team' else next((x for x in active(r).values() if x['id']==d.get('id')),None)
                        if target is None or type(group)!=int or group not in range(c['count']): fail('Equipe inválida.')
                        if role=='team' and c['formation']!='free': fail('A escolha é feita pelo professor.')
                        if role=='team' and c['balance']:
                            counts=[sum(x is not target and x.get('group')==g for x in active(r).values()) for g in range(c['count'])]
                            if counts[group]>min(counts): fail('Escolha uma equipe com menos integrantes.')
                        target['group']=group
                    elif role!='host': fail('Apenas o professor pode fazer isso.')
                    elif action=='start' and r['phase']=='lobby':
                        start_mode(r)
                        r['entry_open']=False; r['began']=time.time(); next_question(r)
                    elif action=='shuffle_groups' and r['phase']=='lobby' and r['mode']=='team': assign_groups(r,True)
                    elif action=='balance_groups' and r['phase']=='lobby' and r['mode']=='team': assign_groups(r)
                    elif action=='reveal' and r['phase']=='question': reveal(r)
                    elif action=='next' and r['phase']=='reveal': next_question(r)
                    elif action=='finish' and r['phase'] in ('lobby','question','reveal'):
                        if r['phase']=='question': reveal(r)
                        recompute(r); r['manual_end']=not bool(r.get('outcome')) and r['index']<len(r['questions'])-1; r['phase']='finished'; r['entry_open']=False; r['ended']=time.time()
                    elif action=='entry' and (r['phase']=='lobby' or (r['mode']=='classic' and r['phase']!='finished')): r['entry_open']=d.get('open') is True
                    elif action=='annul' and r['phase'] in ('question','reveal','finished'):
                        n=d.get('number'); i=n-1 if type(n)==int else -1
                        if i<0 or i>r['index'] or (i!=r['index'] and i not in r['closed']): fail('Questão indisponível.')
                        if i in r['annulled']: fail('Questão já anulada.')
                        r['annulled'].add(i); r['last_annul']=i+1
                        if i==r['index'] and r['phase']=='question': reveal(r)
                        else: recompute(r)
                        r['exported']=False
                        if r['phase']=='finished' and not r['outcome'] and not r['manual_end'] and r['index']<len(r['questions'])-1: r['phase']='reveal'
                    elif action=='remove' and r['phase']!='finished':
                        target=next((v for v in active(r).values() if v['id']==d.get('id') or v['name']==d.get('name')),None)
                        if not target: fail('Participante não encontrado.')
                        target['removed']=True; target['removed_at']=r['index'] if r['phase']=='question' else r['index']+1
                        if r['phase']=='question':
                            key=next(k for k,v in r['teams'].items() if v is target)
                            if key not in r['answers'][r['index']]: r.setdefault('exempt',{}).setdefault(r['index'],set()).add(key)
                        recompute(r); tick(r)
                    else: fail('Comando indisponível nesta etapa.')
                    result={'state':state(r,role,t)}
            self.send(200,result)
        except (ValueError,TypeError,KeyError,AttributeError) as e: self.send(400,{'error':str(e)})

if __name__=='__main__':
    import sys
    if len(sys.argv)>1: PORT=int(sys.argv[1])
    try: server=ThreadingHTTPServer(('0.0.0.0',PORT),Handler)
    except OSError as e: print('Não foi possível iniciar o servidor:',e); raise SystemExit(1)
    print(f'Professor: http://127.0.0.1:{PORT}/?host=1',flush=True)
    for ip in HOST_IPS: print(f'Equipes: http://{ip}:{PORT}/',flush=True)
    print('Mantenha esta janela aberta durante o jogo. Ctrl+C para encerrar.',flush=True)
    if not os.environ.get('NO_BROWSER') and not os.environ.get('RENDER'): threading.Timer(.7,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}/?host=1')).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
