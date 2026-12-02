import json, os, random, secrets, socket, threading, time, webbrowser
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
MASCOTS=['robot', 'dragon', 'lion', 'dino', 'ninja', 'astronaut', 'wolf', 'fox', 'tiger', 'shark', 'eagle', 'alien', 'bear', 'panda', 'owl', 'octopus', 'cat', 'dog', 'unicorn', 'frog', 'penguin', 'gorilla', 'raccoon', 'rabbit']
COLORS=['blue', 'red', 'yellow', 'green', 'purple', 'orange', 'pink', 'gray']

LOOKS={
    'hair':['none','tuft','mohawk','fringe','curly','long','spikes'],
    'hair_color':['black','brown','blond','red','pink','blue','purple','white'],
    'fur':['natural','cream','brown','gray','orange','pink','blue','purple','green'],
    'accessory':['none','glasses','sunglasses','crown','cap','bow','headphones'],
    'outfit':['shirt','tie','bowtie','hoodie','overalls'],
}
LOOK_DEFAULTS={'hair':'none','hair_color':'brown','fur':'natural','accessory':'none','outfit':'shirt'}

def appearance(r,d,t=None):
    mascot=d.get('mascot',t['mascot'] if t else 'cat')
    color=d.get('color',t['color'] if t else 'blue')
    if mascot not in MASCOTS or color not in COLORS: fail('Escolha um personagem e uma cor válidos.')
    look={}
    for k,options in LOOKS.items():
        v=d.get(k,t.get(k,LOOK_DEFAULTS[k]) if t else LOOK_DEFAULTS[k])
        if not isinstance(v,str) or v not in options: fail('Personalização inválida.')
        look[k]=v
    return dict(mascot=mascot,color=color,**look)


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
    base = 1500 if r['speed'] and r['duration'] else 1000
    return sum((base * multiplier_tenths(r, n) + 5)//10 for n in range(1, len(r['questions'])+1))

def reveal(r):
    if r['phase']!='question': return
    r['phase']='reveal'; q=r['questions'][r['index']]; correct=q[2]
    for t in r['teams'].values():
        a=t.get('answer'); pts=0; base=0
        if a is not None and a==correct:
            ratio=max(0,min(1,1-t['elapsed']/r['duration'])) if r['duration'] else 0
            base=1000+round(500*ratio) if r['speed'] and r['duration'] else 1000
            t['streak']+=1; t['best_streak']=max(t['best_streak'],t['streak'])
            pts=(base*multiplier_tenths(r,t['streak'])+5)//10
            t['score']+=pts; t['correct']+=1
        else:
            t['streak']=0
        t['earned']=pts; t['base_earned']=base

def tick(r):
    if r['phase']=='question' and ((r['deadline'] is not None and now()>=r['deadline']) or (r['teams'] and all(t.get('answer') is not None for t in r['teams'].values()))): reveal(r)

def next_question(r):
    r['index']+=1
    if r['index']>=len(r['questions']): r['phase']='finished'; return
    r['phase']='question'; r['started']=now(); r['deadline']=r['started']+r['duration'] if r['duration'] else None
    for t in r['teams'].values(): t.update(answer=None,elapsed=0,earned=0,base_earned=0)

def state(r, role, t=None):
    tick(r); phase=r['phase']; q=r['questions'][r['index']] if 0<=r['index']<len(r['questions']) else None
    out=dict(title=r.get('title','Matemática Aplicada à Mecânica'),phase=phase,pin=r['pin'],total=len(r['questions']),number=min(r['index']+1,len(r['questions'])),duration=r['duration'],remaining=max(0,r['deadline']-now()) if phase=='question' and r['deadline'] is not None else None,teams=sorted([dict(name=x['name'],mascot=x['mascot'],color=x['color'],**public_look(x),score=x['score'],correct=x['correct'],streak=x['streak'],best_streak=x['best_streak'],answered=x.get('answer') is not None,earned=x.get('earned',0),base_earned=x.get('base_earned',0),multiplier=multiplier_tenths(r,x['streak'])/10) for x in r['teams'].values()],key=lambda x:-x['score']),count=len(r['teams']),multipliers=r.get('multipliers',False),max_score=max_score(r))
    if role=='host': out['links']=[]
    if q and phase in ('question','reveal'): out.update(question=q[0],options=q[1])
    if q and phase=='reveal': out['correct']=q[2]; out['distribution']=[sum(x.get('answer')==i for x in r['teams'].values()) for i in range(4)]
    if t: out['me']=dict(name=t['name'],mascot=t['mascot'],color=t['color'],**public_look(t),score=t['score'],streak=t['streak'],best_streak=t['best_streak'],answer=t.get('answer'),earned=t.get('earned',0),base_earned=t.get('base_earned',0),multiplier=multiplier_tenths(r,t['streak'])/10)
    return out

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
        if tok in ROOM['teams']: return 'team',ROOM['teams'][tok]
        fail('Sessão inválida ou encerrada. Entre novamente.')
    def do_GET(self):
        path=urlsplit(self.path)
        if path.path=='/health': self.send(200,{'ok':True}); return
        if path.path=='/': self.send(200,PAGE,'text/html; charset=utf-8'); return
        if path.path=='/api/mascots':
            pin=parse_qs(path.query).get('pin',[''])[0]
            with LOCK:
                available=bool(ROOM and ROOM['pin']==pin and ROOM['phase']=='lobby')
                used=[]
                if len(used)==len(MASCOTS): used=[]
            self.send(200,{'available':available,'used':used}); return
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
                if action=='library':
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
                    if d.get('shuffle'): random.shuffle(questions)
                    questions=questions[:count]
                    if d.get('shuffle_options'):
                        for q in questions:
                            indices=list(range(4)); random.shuffle(indices)
                            q[1]=[q[1][i] for i in indices]; q[2]=indices.index(q[2])
                    title=str(d.get('title','Matemática Aplicada à Mecânica')).strip()[:100] or 'Questionário' 
                    ROOM=dict(title=title,host=token(),pin=str(secrets.randbelow(900000)+100000),phase='lobby',teams={},questions=questions,index=-1,duration=duration,speed=bool(d.get('speed')),multipliers=d.get('multipliers') is True,deadline=None)
                    result={'token':ROOM['host'],'state':state(ROOM,'host')}
                elif action=='join':
                    if not ROOM or d.get('pin')!=ROOM['pin']: fail('PIN incorreto. Confira o código no projetor.')
                    if ROOM['phase']!='lobby': fail('A partida já começou. Use o mesmo celular para reconectar.')
                    name=str(d.get('name','')).strip()[:32]
                    if not name: fail('Digite o nome da equipe.')
                    if any(t['name'].casefold()==name.casefold() for t in ROOM['teams'].values()): fail('Esse nome já está em uso.')
                    k=token(); t=dict(name=name,score=0,correct=0,streak=0,best_streak=0,answer=None,earned=0,**appearance(ROOM,d)); ROOM['teams'][k]=t; result={'token':k,'state':state(ROOM,'team',t)}
                else:
                    role,t=self.auth(tok); r=ROOM; tick(r)
                    if action=='answer':
                        if role!='team' or r['phase']!='question' or d.get('number')!=r['index']+1: fail('A questão já foi encerrada ou mudou.')
                        if t['answer'] is not None: fail('Sua resposta já foi registrada.')
                        a=d.get('choice')
                        if type(a)!=int or a not in range(4): fail('Alternativa inválida.')
                        t['answer']=a; t['elapsed']=now()-r['started']; tick(r)
                    elif action=='appearance':
                        if role!='team' or r['phase']!='lobby': fail('A personalização só pode ser alterada antes da competição.')
                        t.update(appearance(r,d,t))
                    elif role!='host': fail('Apenas o professor pode fazer isso.')
                    elif action=='start' and r['phase']=='lobby':
                        if not r['teams']: fail('Aguarde pelo menos uma equipe.')
                        next_question(r)
                    elif action=='reveal' and r['phase']=='question': reveal(r)
                    elif action=='next' and r['phase']=='reveal': next_question(r)
                    elif action=='finish' and r['phase'] in ('lobby','question','reveal'):
                        if r['phase']=='question': reveal(r)
                        r['phase']='finished'
                    elif action=='remove' and r['phase']=='lobby':
                        for k,v in list(r['teams'].items()):
                            if v['name']==d.get('name'): del r['teams'][k]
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
