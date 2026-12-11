import urllib.parse
import re, html
import os,json,secrets,hashlib,hmac,time,urllib.request,urllib.error,base64,socket
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from http.cookies import SimpleCookie
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
if (ROOT/'.env').exists():
 for line in (ROOT/'.env').read_text(encoding='utf-8-sig').splitlines():
  if '=' in line and not line.lstrip().startswith('#'):
   k,v=line.split('=',1);os.environ[k.strip()]=v.strip().strip('"').strip("'") if v.strip() else os.environ.get(k.strip(),'')
def ai_config():
 return (os.getenv('AI_API_KEY') or os.getenv('OPENAI_API_KEY') or '',os.getenv('AI_API_URL') or 'https://api.openai.com/v1/chat/completions',os.getenv('AI_MODEL') or 'gpt-4.1-mini')
def chat_request(key,url,model,messages):
 req=urllib.request.Request(url,data=json.dumps({'model':model,'messages':messages},ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+key,'Content-Type':'application/json'})
 with urllib.request.urlopen(req,timeout=45) as resp: result=json.load(resp)
 answer=result['choices'][0]['message']['content']
 if not isinstance(answer,str) or not answer.strip():raise ValueError('empty answer')
 return answer
def api_error(e):
 code=''
 try:
  data=json.loads(e.read(65536));code=str(data.get('error',{}).get('code') or data.get('error',{}).get('type') or '')[:100]
 except Exception:pass
 messages={400:'Неверный формат запроса или модель несовместима с Chat Completions.',401:'Ключ API не принят. Проверьте поставщика и создайте новый ключ.',403:'Нет разрешения на модель или доступ к API.',404:'Не найден адрес API или модель. Проверьте AI_API_URL и AI_MODEL.',429:'Достигнут лимит запросов, расходов или закончился баланс API.',500:'Ошибка на стороне поставщика ИИ.',503:'Поставщик ИИ временно недоступен.'}
 return {'error':f'API HTTP {e.code}: '+messages.get(e.code,'Поставщик отклонил запрос.')+ (f' ({code})' if code else ''),'upstream_status':e.code,'provider_code':code}
class Handler(SimpleHTTPRequestHandler):
 def end_headers(self):
  self.send_header('Cache-Control','no-store');super().end_headers()
 def out(self,d,status=200):
  b=json.dumps(d,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  path=urllib.parse.urlsplit(self.path).path
  if path.startswith('/api/'):return self.api()
  allowed={'/','/index.html','/bglib.jpg','/bgwood.jpg','/hero-book.jpg','/window-light.jpg'}|{'/'+p.name for p in ROOT.glob('*.js')}|{'/'+p.name for p in ROOT.glob('*.css')}|{'/covers/'+p.name for p in (ROOT/'covers').glob('*.jpg')}|{'/assets/'+p.name for p in (ROOT/'assets').glob('*.png')}
  if path not in allowed:return self.send_error(404)
  super().do_GET()
 def do_POST(self):
  if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')):return self.out({'error':'Запрос с другого сайта запрещён'},403)
  if 'application/json' not in self.headers.get('Content-Type',''):return self.out({'error':'Нужен JSON'},415)
  self.api()
 def api(self):
  try:
   n=int(self.headers.get('Content-Length',0))
   if n>100000:return self.out({'error':'Слишком большой запрос'},413)
   d=json.loads(self.rfile.read(n)) if n else {};path=self.path.split('?')[0];key,url,model=ai_config();ai=bool(key)
   if path=='/api/ping':return self.out({'ok':True,'version':'9','ai':ai})
   if path=='/api/ai/status':return self.out({'ok':ai,'ai':ai,'model':model,'provider':urllib.parse.urlsplit(url).hostname,'tts':bool((os.getenv('AZURE_SPEECH_KEY') and os.getenv('AZURE_SPEECH_REGION')) or (os.getenv('TTS_API_URL') and (os.getenv('TTS_API_KEY') or key) and os.getenv('TTS_MODEL')))})
   if self.command!='POST':return self.out({'error':'Метод не поддерживается'},405)
   if path=='/api/ai/test':
    if not ai:return self.out({'error':'Впиши новый ключ в .env и перезапусти START.bat'},503)
    return self.out({'ok':True,'text':chat_request(key,url,model,[{'role':'user','content':'Ответь одним словом: готов.'}]),'model':model})
   if path=='/api/ai/tts' and self.command=='POST':
    text=str(d.get('text','')).strip();ttsurl=os.getenv('TTS_API_URL','');ttsk=os.getenv('TTS_API_KEY') or key;ttsm=os.getenv('TTS_MODEL','')
    if not text or len(text)>4000:return self.out({'error':'Текст должен содержать от 1 до 4000 символов.'},400)
    azurekey=os.getenv('AZURE_SPEECH_KEY','');region=os.getenv('AZURE_SPEECH_REGION','');male=d.get('voice')=='male'
    if azurekey and region:
     if not re.fullmatch(r'[a-z0-9]+',region):return self.out({'error':'Неверный регион Azure Speech.'},400)
     locale='kk-KZ' if d.get('language')=='kk' else 'ru-RU'
     voice=({'kk-KZ':('kk-KZ-AigulNeural','kk-KZ-DauletNeural'),'ru-RU':('ru-RU-SvetlanaNeural','ru-RU-DmitryNeural')}[locale])[int(male)]
     ssml=f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{locale}"><voice name="{voice}"><prosody rate="-4%">{html.escape(text)}</prosody></voice></speak>'
     req=urllib.request.Request(f'https://{region}.tts.speech.microsoft.com/cognitiveservices/v1',data=ssml.encode(),headers={'Ocp-Apim-Subscription-Key':azurekey,'Content-Type':'application/ssml+xml','X-Microsoft-OutputFormat':'audio-24khz-96kbitrate-mono-mp3','User-Agent':'OQULA'})
     with urllib.request.urlopen(req,timeout=70) as resp:audio=resp.read(12000000)
     return self.out({'audio':base64.b64encode(audio).decode(),'mime':'audio/mpeg'})
    if not (ttsurl and ttsk and ttsm):return self.out({'error':'Нейросетевой голос не настроен. Настрой .env.'},503)
    payload={'model':ttsm,'input':text,'voice':'cedar' if male else os.getenv('TTS_VOICE','marin'),'response_format':'mp3'}
    if 'gpt-4o-mini-tts' in ttsm:payload['instructions']='Read naturally in the language of the input, with expressive literary pauses and a warm calm voice.'
    req=urllib.request.Request(ttsurl,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+ttsk,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=70) as resp: audio=resp.read(12000000)
    return self.out({'audio':base64.b64encode(audio).decode(),'mime':'audio/mpeg'})
   if path in ('/api/ai/word','/api/ai/check','/api/ai/exam','/api/ai/chat','/api/ai/club') and self.command=='POST':
    if not ai:return self.out({'error':'Настройте AI_API_KEY, AI_API_URL и AI_MODEL'},503)
    prompt={'/api/ai/chat':'Отвечай на вопросы о прочитанном, используя контекст; не раскрывай следующие главы без просьбы. Если контекста недостаточно, скажи об этом.', '/api/ai/club':'Предложи 3 вопроса для семейного обсуждения прочитанного.', '/api/ai/word':'Объясняй слово и предложение в контексте, без спойлеров.', '/api/ai/check':'Оцени ответ на задание. Верни только JSON с pass (boolean), feedback (string). Не выдумывай факты.', '/api/ai/exam':'Оцени литературный ответ или итоговый отчёт. Верни только JSON с score (0–100), feedback, strengths, improvements, followup (пустая строка). Не выдумывай факты.'}[path]
    lang='Қазақ тілінде жауап бер.' if d.get('language')=='kk' else 'Отвечай по-русски.'
    messages=[{'role':'system','content':'Ты Барыс, доброжелательный помощник школьника по чтению. '+prompt+' '+lang}]
    if path=='/api/ai/chat':
     for item in d.get('history',[])[-10:]:
      if isinstance(item,dict) and item.get('role') in ('user','assistant') and isinstance(item.get('content'),str):messages.append({'role':item['role'],'content':item['content'][:6000]})
     messages.append({'role':'user','content':json.dumps({'question':str(d.get('question',''))[:4000],'reading_context':str(d.get('context',''))[:3500]},ensure_ascii=False)})
    else:messages.append({'role':'user','content':json.dumps(d,ensure_ascii=False)})
    answer=chat_request(key,url,model,messages)
    if path in ('/api/ai/word','/api/ai/chat','/api/ai/club'):return self.out({'text':answer})
    answer=answer.strip();answer=answer.removeprefix('```json').removeprefix('```').removesuffix('```').strip();return self.out(json.loads(answer))
   return self.out({'error':'Маршрут не найден'},404)
  except urllib.error.HTTPError as e:self.out(api_error(e),502)
  except (urllib.error.URLError,TimeoutError,socket.timeout):self.out({'error':'Нет связи с поставщиком ИИ. Проверь интернет и адрес API.'},502)
  except Exception:self.out({'error':'Ошибка обработки ответа API'},500)
if __name__=='__main__':
 port=int(os.getenv('OQ_PORT','8000'));ThreadingHTTPServer(('127.0.0.1',port),Handler).serve_forever()
