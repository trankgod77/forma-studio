import os, sqlite3, urllib.request, json
from flask import Flask, render_template, request, jsonify
from pathlib import Path
app=Flask(__name__)
DB=Path(__file__).with_name('leads.db')
with sqlite3.connect(DB) as c:
 c.execute('CREATE TABLE IF NOT EXISTS leads (id INTEGER PRIMARY KEY, name TEXT, phone TEXT, service TEXT, comment TEXT, created TIMESTAMP DEFAULT CURRENT_TIMESTAMP)')
@app.get('/')
def index(): return render_template('index.html')
@app.post('/api/leads')
def lead():
 d=request.get_json(silent=True) or {}; fields=[str(d.get(k,'')).strip() for k in ('name','phone','service','comment')]
 if not fields[0] or len(''.join(filter(str.isdigit,fields[1])))<7 or any(len(x)>1000 for x in fields) or not d.get('consent'): return jsonify(error='Проверьте поля и согласие'),400
 with sqlite3.connect(DB) as c: c.execute('INSERT INTO leads(name,phone,service,comment) VALUES (?,?,?,?)',fields)
 token=os.getenv('BOT_TOKEN'); chat=os.getenv('CHAT_ID'); notified=False
 if token and chat:
  try:
   req=urllib.request.Request(f'https://api.telegram.org/bot{token}/sendMessage',data=json.dumps({'chat_id':chat,'text':'Новая заявка FORMA\n'+'\n'.join(fields)}).encode(),headers={'Content-Type':'application/json'})
   with urllib.request.urlopen(req,timeout=5) as r: notified=json.load(r).get('ok',False)
  except Exception: app.logger.warning('Telegram notification failed')
 return jsonify(ok=True,notified=notified)
if __name__=='__main__': app.run(port=5000)
