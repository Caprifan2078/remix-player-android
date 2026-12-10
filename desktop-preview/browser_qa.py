import subprocess,tempfile,os,zipfile,json,io,wave,math,struct,time
from playwright.sync_api import sync_playwright, expect
store=tempfile.mkdtemp(prefix='record-qa-')
p=subprocess.Popen([os.environ['REMIX_QA_BINARY'],'--no-launch','--store',store],stdout=subprocess.PIPE,text=True);url=p.stdout.readline().strip();print('Local QA server started',flush=True)
# original and remix, real distinct audio waveforms, titles in RU and EN
zipname=os.path.join(store,'record-sleeve-audio.zip')
tracks=[('Midnight Drive','Nightcall',0,True),('Midnight Drive — Nightcore + Bass','Nightcall',0,False),('Ночной город','Север',2,False),('Ночной город — Slowed','Север',2,False),('Afterglow','Echo Park',4,True),('Afterglow — Deep mix','Echo Park',4,False),('Тихий свет','Север',6,False),('Ocean Avenue','Nocturne',7,False),('Ocean Avenue — Remix','Nocturne',7,False),('Northern Lights','Aster',9,True)]
with zipfile.ZipFile(zipname,'w',zipfile.ZIP_DEFLATED) as z:
 z.writestr('remix-backup-v1',str(len(tracks)));z.writestr('library.json',json.dumps({'tracks':[{'title':t,'artist':a,'group':r,'favorite':f,'lyrics':'[00:00.00] Тестовая строка\n[00:04.00] Вторая строка' if i==0 else ''} for i,(t,a,r,f) in enumerate(tracks)],'preferred':{'0':0},'playlists':{'Ночной микс':[0,2,4]},'translations':{'0':['Test line','Second line']}}))
 for i in range(len(tracks)):
  f=io.BytesIO();w=wave.open(f,'wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b''.join(struct.pack('<h',int(1500*math.sin(2*math.pi*(220+20*i)*j/16000))) for j in range(16000*12)));w.close();z.writestr(f'audio/{i}.wav',f.getvalue())
 z.writestr('complete',b'RPB\x01')
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(channel='msedge',headless=True,args=['--no-sandbox','--autoplay-policy=no-user-gesture-required']);page=browser.new_page(viewport={'width':1440,'height':900},device_scale_factor=1);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url);page.locator('#emptyTitle').wait_for();page.wait_for_timeout(200);page.screenshot(path=os.path.join(store,'empty.png'));print('PASS empty',flush=True)
  page.locator('#file').set_input_files(zipname);expect(page.locator('.track')).to_have_count(6);expect(page.locator('#status')).to_contain_text('Добавлено: 10');print('PASS import 10 WAV',flush=True)
  page.locator('.track').first.click();page.locator('#play').click();expect(page.locator('#play')).to_have_attribute('aria-label','Пауза');expect(page.locator('#elapsed')).not_to_have_text('0:00');print('PASS playback',flush=True);page.screenshot(path=os.path.join(store,'library.png'));page.locator('#versions .version').nth(1).click();expect(page.locator('#playingTitle')).to_contain_text('Nightcore');expect(page.locator('#play')).to_have_attribute('aria-label','Пауза');print('PASS version switch',flush=True)
  page.locator('#seek').fill('500');expect(page.locator('#elapsed')).to_have_text('0:06');page.locator('#play').click();expect(page.locator('#play')).to_have_attribute('aria-label','Воспроизвести');print('PASS seek + pause',flush=True)
  page.locator('#lyricsTab').click();expect(page.locator('#lyricNote')).to_contain_text('тайминг');page.screenshot(path=os.path.join(store,'lyrics.png'));page.locator('#search').fill('Slowed');assert page.locator('.track').count()==1;page.locator('#search').fill('');page.locator('[data-filter="favorites"]').click();assert page.locator('.track').count()==3;page.locator('[data-filter="playlist:Ночной микс"]').click();assert page.locator('.track').count()==3;print('PASS search / favorite / playlist / lyrics',flush=True)
  page.locator('[data-filter="all"]').click();page.locator('#file').set_input_files(zipname);expect(page.locator('#status')).to_contain_text('Дубликатов нет');assert len(os.listdir(os.path.join(store,'audio')))==10;print('PASS no duplicate',flush=True)
  page.reload();expect(page.locator('.track')).to_have_count(6);print('PASS reload persistence',flush=True)
  for w,h in [(1440,900),(1024,700),(760,600)]:
   page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(100);assert page.locator('body').bounding_box()['width'] <= w;assert page.locator('#play').is_visible();print('PASS layout',w,h,flush=True)
  assert not errors,errors;browser.close();print('PASS browser errors=0',flush=True)
finally:p.terminate();p.wait()
