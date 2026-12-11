import os, uuid, subprocess, shutil
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
app=Flask(__name__); app.config['MAX_CONTENT_LENGTH']=150*1024*1024
ROOT=Path(__file__).resolve().parent; OUT=ROOT/'output'; OUT.mkdir(exist_ok=True)
@app.get('/')
def home(): return send_from_directory(ROOT,'index.html')
@app.post('/script')
def script():
 t=request.json.get('topic','').strip()[:200]
 if not t:return jsonify(error='Введите тему'),400
 if os.getenv('OPENAI_API_KEY'):
  try:
   from openai import OpenAI
   r=OpenAI().responses.create(model=os.getenv('OPENAI_MODEL','gpt-4.1-mini'),input='Напиши короткий русский сценарий вертикального образовательного видео на 30 секунд. Только текст озвучки, без выдуманных фактов и финансовых обещаний. Тема: '+t)
   return jsonify(script=r.output_text,mode='AI')
  except Exception as e:return jsonify(error='Ошибка API: '+str(e)),502
 return jsonify(script=f'Сегодня разберём тему: {t}.\nСначала определим, какие вопросы важно задать.\nЗатем сравним доступные варианты и проверим источники информации.\nСохраните этот ролик, чтобы вернуться к теме позже.',mode='Шаблон — отредактируйте текст')
@app.post('/render')
def render():
 text=request.form.get('script','').strip(); video=request.files.get('video')
 if not text or len(text)>2000:return jsonify(error='Введите сценарий до 2000 символов'),400
 job=OUT/uuid.uuid4().hex; job.mkdir()
 try:
  import edge_tts, asyncio, imageio_ffmpeg
  from PIL import Image,ImageDraw,ImageFont
  async def voice():
   events=[]
   with open(job/'voice.mp3','wb') as f:
    async for chunk in edge_tts.Communicate(text,'ru-RU-DmitryNeural',boundary='WordBoundary').stream():
     if chunk['type']=='audio':f.write(chunk['data'])
     elif chunk['type']=='WordBoundary':events.append(chunk)
   return events
  events=asyncio.run(voice()); ff=imageio_ffmpeg.get_ffmpeg_exe()
  if not events:raise RuntimeError('Не получены тайминги озвучки')
  fontpath=next((p for p in [Path('C:/Windows/Fonts/arial.ttf'),Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'),Path('/System/Library/Fonts/Supplemental/Arial.ttf')] if p.exists()),None)
  if not fontpath:raise RuntimeError('Не найден шрифт Arial или DejaVu Sans')
  font=ImageFont.truetype(str(fontpath),56); groups=[events[i:i+5] for i in range(0,len(events),5)]
  # Render transparent subtitle cards, then concatenate with actual speech timing.
  lines=[]; last=0
  for i,g in enumerate(groups):
   start=g[0]['offset']/1e7; end=groups[i+1][0]['offset']/1e7 if i+1<len(groups) else (g[-1]['offset']+g[-1]['duration'])/1e7+0.4
   im=Image.new('RGBA',(1080,1920)); d=ImageDraw.Draw(im); words=' '.join(x['text'] for x in g).split(); rows=['']
   for w in words:
    s=(rows[-1]+' '+w).strip()
    if d.textlength(s,font=font)>940 and rows[-1]:rows.append(w)
    else:rows[-1]=s
   y=1450-len(rows)*35; d.rounded_rectangle((45,y-25,1035,y+len(rows)*75+25),radius=30,fill=(0,0,0,210))
   for j,row in enumerate(rows):d.text((540,y+j*75),row,font=font,anchor='mt',fill='white')
   name=f'sub{i}.png'; im.save(job/name); lines.extend([f"file '{name}'",f'duration {max(.04,end-last):.4f}']); last=end
  lines.append(f"file '{name}'"); (job/'subs.txt').write_text('\n'.join(lines),encoding='utf8')
  if video:
   video.save(job/'background'); bg=['-stream_loop','-1','-i','background']
  else:bg=['-f','lavfi','-i','color=c=0x17243c:s=1080x1920:r=30']
  cmd=[ff,'-y',*bg,'-f','concat','-safe','0','-i','subs.txt','-i','voice.mp3','-filter_complex','[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1[bg];[bg][1:v]overlay=0:0:repeatlast=1[v]','-map','[v]','-map','2:a','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-r','30','-c:a','aac','-shortest','-movflags','+faststart','result.mp4']
  subprocess.run(cmd,cwd=job,check=True,capture_output=True,timeout=600)
  return jsonify(url=f'/output/{job.name}/result.mp4')
 except Exception as e:
  return jsonify(error=str(e)),500
@app.get('/output/<job>/result.mp4')
def result(job):return send_from_directory(OUT/job,'result.mp4')
if __name__=='__main__':app.run(port=5000,debug=False)
