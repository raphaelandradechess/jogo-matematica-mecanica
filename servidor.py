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
def ranks(teams):
    ordered=sorted(teams,key=lambda k:-teams[k]['score']); result={}; prev=None; rank=0
    for i,k in enumerate(ordered):
        if teams[k]['score']!=prev: rank=i+1; prev=teams[k]['score']
        result[k]=rank
    return result

def recovery_limit(n): return 3 if n<=10 else 4 if n<=20 else 5 if n<=30 else 6 if n<=50 else 8

def recompute(r):
    # Replay immutable answers in round order, omitting annulled questions entirely.
    for t in r['teams'].values():
        t.update(score=0,correct=0,wrong=0,missed=0,streak=0,best_streak=0,earned=0,base_earned=0,speed_points=0,combo_points=0,fastest=None,correct_times=[],best_gain=0,rank_change=0,rank=0,max_multiplier=1,valid=0)
    r['round_stats']={}
    for i in sorted(r['closed']):
        cohort={k:r['teams'][k] for k in r['eligible'].get(i,set()) if k in r['teams']}
        present={k:t for k,t in cohort.items() if not t.get('removed')}
        before=ranks(present); prior_record=max((t['best_streak'] for t in present.values()),default=0); fastest=[]; dist=[0]*4
        for k,t in cohort.items():
            t['earned']=t['base_earned']=t['rank_change']=0
            if i in r['annulled']: continue
            t['valid']+=1; rec=r['answers'].get(i,{}).get(k); a=rec['choice'] if rec else None
            if a is not None and k in present: dist[a]+=1
            if a==r['questions'][i][2]:
                elapsed=rec['elapsed']; ratio=max(0,min(1,1-elapsed/r['duration'])) if r['duration'] else 0
                base=1000+round(500*ratio) if r['speed'] and r['duration'] else 1000
                t['streak']+=1; t['best_streak']=max(t['best_streak'],t['streak']); m=multiplier_tenths(r,t['streak']); pts=(base*m+5)//10
                t['correct']+=1; t['score']+=pts; t['earned']=pts; t['base_earned']=base; t['speed_points']+=base-1000; t['combo_points']+=pts-base; t['max_multiplier']=max(t['max_multiplier'],m/10); t['correct_times'].append(elapsed); t['fastest']=min(t['correct_times'])
                if k in present: fastest.append((elapsed,k))
            else:
                t['streak']=0; t['missed' if a is None else 'wrong']+=1
        after=ranks(present)
        for k,t in present.items():
            gain=before[k]-after[k]; t['rank_change']=gain; t['best_gain']=max(t['best_gain'],gain)
        r['round_stats'][i]=dict(fastest=min(fastest)[1] if fastest else None, distribution=dist, recovery=[k for k,t in present.items() if t['rank_change']>=recovery_limit(len(present))], record=max((t['best_streak'] for t in present.values()),default=0),record_updated=(i not in r['annulled'] and max((t['best_streak'] for t in present.values()),default=0)>prior_record))
    for k,rank in ranks(active(r)).items(): r['teams'][k]['rank']=rank
    if r['phase']=='question':
        for t in r['teams'].values(): t.update(earned=0,base_earned=0,rank_change=0)

def reveal(r):
    if r['phase']!='question': return
    r['phase']='reveal'; r['closed'].add(r['index']); recompute(r)

def tick(r):
    if r['phase']=='question':
        members=set(active(r)) & r['eligible'].get(r['index'],set()); answered=r['answers'].get(r['index'],{})
        if (r['deadline'] is not None and now()>=r['deadline']) or (members and all(k in answered for k in members)): reveal(r)

def next_question(r):
    r['index']+=1; r.pop('last_annul',None)
    if r['index']>=len(r['questions']): r['phase']='finished'; r['entry_open']=False; r['ended']=time.time(); return
    r['phase']='question'; r['started']=now(); r['deadline']=r['started']+r['duration'] if r['duration'] else None
    r['eligible'][r['index']]=set(active(r)); r['answers'][r['index']]={}
    for t in r['teams'].values(): t.update(earned=0,base_earned=0,rank_change=0)

def state(r,role,t=None):
    tick(r); phase=r['phase']; i=r['index']; q=r['questions'][i] if 0<=i<len(r['questions']) else None; a=r['answers'].get(i,{})
    members=active(r); stats=r['round_stats'].get(i,{})
    def info(k,x):
        rec=a.get(k); return dict(id=x['id'],name=x['name'],mascot=x['mascot'],color=x['color'],**public_look(x),score=x['score'],correct=x['correct'],wrong=x.get('wrong',0),missed=x.get('missed',0),valid=x.get('valid',0),streak=x['streak'],best_streak=x['best_streak'],answered=rec is not None,earned=x['earned'],base_earned=x.get('base_earned',0),multiplier=multiplier_tenths(r,x['streak'])/10,rank=x.get('rank',0),rank_change=x.get('rank_change',0),best_gain=x.get('best_gain',0),connected=now()-x['seen']<9,eligible=k in r['eligible'].get(i,set()),elapsed=round(rec['elapsed'],2) if rec and phase=='reveal' else None)
    teams=sorted([info(k,x) for k,x in members.items()],key=lambda x:-x['score']); best=max((x['best_streak'] for x in teams),default=0)
    out=dict(animation=r.get('animation','normal'),title=r['title'],phase=phase,pin=r['pin'],total=len(r['questions']),number=min(i+1,len(r['questions'])),duration=r['duration'],remaining=max(0,r['deadline']-now()) if phase=='question' and r['deadline'] is not None else None,teams=teams,count=len(teams),multipliers=r['multipliers'],max_score=max_score(r),entry_open=r['entry_open'],last_annul=r.get('last_annul'),record_updated=stats.get('record_updated',False),annulled=i in r['annulled'],records=[x for x in teams if best and x['best_streak']==best],recovery=[members[k]['id'] for k in stats.get('recovery',[]) if k in members])
    if role=='host': out.update(links=[],history=[dict(number=j+1,question=r['questions'][j][0],annulled=j in r['annulled']) for j in sorted(r['closed']|({i} if phase=='question' else set()))])
    if q and phase in ('question','reveal'): out.update(question=q[0],options=q[1])
    if q and phase=='reveal' and i not in r['annulled']:
        out.update(correct=q[2],distribution=stats.get('distribution',[0]*4)); k=stats.get('fastest'); out['fastest']=info(k,members[k]) if k in members else None
    if t:
        k=next(k for k,x in r['teams'].items() if x is t); me=info(k,t); me['capy_allowed']=bool(t.get('capy_allowed') and CAPYBARA_CODE); me['answer']=a[k]['choice'] if k in a else None
        ahead=[x['score'] for x in teams if x['score']>t['score']]; me['gap']=min(ahead)-t['score']+1 if ahead else 0; out['me']=me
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
    teams=sorted(r['teams'].items(),key=lambda kv:(bool(kv[1].get('removed')),-kv[1]['score'])); counts=[0,0,0]
    for k,t in teams:
        removed=t.get('removed'); status='Removido' if removed else 'Concluído'; n=t.get('valid',0); correct=t['correct']; times=t.get('correct_times',[])
        append(ws,[None if removed else t.get('rank',0),t['name'],t['score'],correct,t.get('wrong',0),t.get('missed',0),correct/n if n else None,sum(times)/len(times) if times else None,t['best_streak'],t.get('speed_points',0),t.get('combo_points',0),status]); ws.cell(ws.max_row,7).number_format='0.0%'; ws.cell(ws.max_row,8).number_format='0.00'
        row=[t['name'],status]
        for i in closed:
            a=r['answers'].get(i,{}).get(k)
            if i in r['annulled']: v='Anulada'
            elif k not in r['eligible'].get(i,set()): v='Não participou'
            elif not a: v='NR'
            else: v=('Correta' if a['choice']==r['questions'][i][2] else 'Incorreta')+' · '+'ABCD'[a['choice']]
            row.append(v)
        append(individual,row)
        append(records,[t['name'],t['best_streak'],t.get('max_multiplier',1),t.get('fastest'),t.get('best_gain',0),status]); records.cell(records.max_row,3).number_format='0.0"×"'; records.cell(records.max_row,4).number_format='0.00'
        if not removed:
            counts[0]+=correct; counts[1]+=t.get('wrong',0); counts[2]+=t.get('missed',0)
    for i in closed:
        q=r['questions'][i]; annul=i in r['annulled']; members=r['eligible'].get(i,set()) & set(active(r)); answers=r['answers'].get(i,{}); entries=[(k,answers[k]) for k in members if k in answers]; dist=[sum(a['choice']==j for k,a in entries) for j in range(4)]; good=[(a['elapsed'],k) for k,a in entries if a['choice']==q[2]]; fastest=min(good) if good else None; times=[a['elapsed'] for k,a in entries]; n=len(members)
        values=[None]*11 if annul else dist+[len(good),len(entries)-len(good),n-len(entries),len(good)/n if n else None,sum(times)/len(times) if times else None,fastest[0] if fastest else None,r['teams'][fastest[1]]['name'] if fastest else None]
        append(questions,[i+1,r['sources'][i],q[0],*q[1],'ABCD'[q[2]],'Anulada' if annul else 'Válida',*values]); questions.cell(questions.max_row,17).number_format='0.0%'; questions.cell(questions.max_row,18).number_format='0.00'; questions.cell(questions.max_row,19).number_format='0.00'
    append(summary,['Indicador','Valor']); total=sum(counts)
    for row in [('Questionário',r['title']),('Data (UTC)',datetime.datetime.fromtimestamp(r['created'],datetime.timezone.utc).strftime('%d/%m/%Y %H:%M')),('Participantes',len(active(r))),('Removidos',len(teams)-len(active(r))),('Questões válidas',len(r['closed']-r['annulled'])),('Questões anuladas',len(r['annulled'])),('Aproveitamento geral',counts[0]/total if total else 0),('Duração (min)',round(((r['ended'] or time.time())-(r['began'] or r['created']))/60,2)),('Maior sequência',max((t['best_streak'] for t in active(r).values()),default=0))]: append(summary,row)
    summary['B8'].number_format='0.0%'; append(summary,['Resultado','Quantidade']); start=summary.max_row
    for label,count in zip(['Acertos','Erros','Não respondidas'],counts): append(summary,[label,count])
    chart=PieChart(); chart.title='Distribuição de respostas'; chart.add_data(Reference(summary,min_col=2,min_row=start,max_row=start+3),titles_from_data=True); chart.set_categories(Reference(summary,min_col=1,min_row=start+1,max_row=start+3)); summary.add_chart(chart,'D2')
    if closed:
        chart2=BarChart(); chart2.title='Aproveitamento por questão'; chart2.y_axis.numFmt='0%'; chart2.y_axis.scaling.max=1; chart2.add_data(Reference(questions,min_col=17,min_row=1,max_row=questions.max_row),titles_from_data=True); chart2.set_categories(Reference(questions,min_col=1,min_row=2,max_row=questions.max_row)); summary.add_chart(chart2,'D18')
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
                    data=export_xlsx(ROOM)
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
                    ROOM=dict(animation=animation,title=title,host=token(),pin=str(secrets.randbelow(900000)+100000),phase='lobby',teams={},questions=questions,index=-1,duration=duration,speed=bool(d.get('speed')),multipliers=d.get('multipliers') is True,deadline=None,sources=[x[:100] for x in sources],entry_open=True,answers={},eligible={},closed=set(),annulled=set(),round_stats={},created=time.time(),began=None,ended=None)
                    result={'token':ROOM['host'],'state':state(ROOM,'host')}
                elif action=='join':
                    if not ROOM or d.get('pin')!=ROOM['pin']: fail('PIN incorreto. Confira o código no projetor.')
                    if not ROOM['entry_open'] or ROOM['phase']=='finished': fail('Entrada fechada. Use o mesmo celular para reconectar.')
                    name=str(d.get('name','')).strip()[:32]
                    if not name: fail('Digite o nome da equipe.')
                    if any(t['name'].casefold()==name.casefold() for t in ROOM['teams'].values() if not t.get('removed')): fail('Esse nome já está em uso.')
                    k=token(); t=dict(id=secrets.token_hex(8),name=name,seen=now(),score=0,correct=0,streak=0,best_streak=0,earned=0,base_earned=0,**appearance(ROOM,d)); ROOM['teams'][k]=t; result={'token':k,'state':state(ROOM,'team',t)}
                else:
                    role,t=self.auth(tok); r=ROOM; tick(r)
                    if action=='answer':
                        if role!='team' or r['phase']!='question' or d.get('number')!=r['index']+1: fail('A questão já foi encerrada ou mudou.')
                        if tok not in r['eligible'].get(r['index'],set()): fail('Aguarde a próxima questão.')
                        if tok in r['answers'][r['index']]: fail('Sua resposta já foi registrada.')
                        a=d.get('choice')
                        if type(a)!=int or a not in range(4): fail('Alternativa inválida.')
                        r['answers'][r['index']][tok]=dict(choice=a,elapsed=now()-r['started']); tick(r)
                    elif action=='appearance':
                        if role!='team' or r['phase']!='lobby': fail('A personalização só pode ser alterada antes da competição.')
                        t.update(appearance(r,d,t))
                    elif role!='host': fail('Apenas o professor pode fazer isso.')
                    elif action=='start' and r['phase']=='lobby':
                        if not active(r): fail('Aguarde pelo menos uma equipe.')
                        r['entry_open']=False; r['began']=time.time(); next_question(r)
                    elif action=='reveal' and r['phase']=='question': reveal(r)
                    elif action=='next' and r['phase']=='reveal': next_question(r)
                    elif action=='finish' and r['phase'] in ('lobby','question','reveal'):
                        if r['phase']=='question': reveal(r)
                        recompute(r); r['phase']='finished'; r['entry_open']=False; r['ended']=time.time()
                    elif action=='entry' and r['phase']!='finished': r['entry_open']=d.get('open') is True
                    elif action=='annul' and r['phase'] in ('question','reveal'):
                        n=d.get('number'); i=n-1 if type(n)==int else -1
                        if i<0 or i>r['index'] or (i!=r['index'] and i not in r['closed']): fail('Questão indisponível.')
                        if i in r['annulled']: fail('Questão já anulada.')
                        r['annulled'].add(i); r['last_annul']=i+1
                        if i==r['index'] and r['phase']=='question': reveal(r)
                        else: recompute(r)
                    elif action=='remove' and r['phase']!='finished':
                        target=next((v for v in active(r).values() if v['id']==d.get('id') or v['name']==d.get('name')),None)
                        if not target: fail('Participante não encontrado.')
                        target['removed']=True; recompute(r); tick(r)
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
