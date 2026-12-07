# 전체 시험 3: 기구 빌리기·반납 (태그 화면, 기구 창고, 창고 모드, 태그 연결) — 체험 모드
import asyncio, os, pathlib
from playwright.async_api import async_playwright
ROOT=pathlib.Path(__file__).resolve().parent.parent
CHROME=os.environ.get('CHROME','/usr/bin/google-chrome')
BASE=(ROOT/'index.html').as_uri()
fails=[]
def ok(c,m):
    print(('PASS ' if c else 'FAIL ')+m)
    if not c: fails.append(m)

async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path=CHROME,args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':420,'height':860})
        errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
        async def reload_gear():
            await pg.evaluate("document.querySelector('[data-act=g-reload]') ? document.querySelector('[data-act=g-reload]').click() : null")
            await pg.wait_for_timeout(250)
        async def gear(gid): return await pg.evaluate(f"window.__jjim.gstore().getGear('{gid}')")

        # 처음 상태 초기화
        await pg.goto(BASE+'?test=1&demo'); await pg.evaluate("localStorage.clear()"); await pg.reload(); await pg.wait_for_timeout(300)

        # ---- 1. 학생이 폰으로 태그(주소)를 찍어 빌리기 (점심시간) ----
        LUNCH='2026-12-08T12:30:00'
        await pg.goto(BASE+'?test=1&demo&s=demo&g=g-demo01'); await pg.wait_for_timeout(300)
        ok(await pg.locator('[data-act=g-as][data-as=student]').count()==1,'태그 화면: 누가 빌리나요')
        await pg.evaluate(f"window.__jjim.setNow('{LUNCH}')")
        await pg.click('[data-act=g-as][data-as=student]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('#sp-name').count()==1,'학생: 학년·반·이름 입력')
        await pg.select_option('#sp-grade','5'); await pg.fill('#sp-class','2'); await pg.fill('#sp-name','김하늘'); await pg.click('[data-act=g-profile]'); await pg.wait_for_timeout(300)
        t=await pg.inner_text('main')
        ok('피구공 바구니' in t and '점심시간' in t and await pg.locator('[data-act=g-borrow]').count()==1,'학생 빌리기 화면(점심시간 자동)')
        await pg.click('[data-act=g-borrow]'); await pg.wait_for_timeout(300)
        ok('빌렸어요' in await pg.inner_text('main'),'학생 빌리기 완료')
        g1=await gear('g-demo01'); ok(g1['status']=='out' and '김하늘' in g1['borrower'],'기구 상태: 빌려 감')
        loans=await pg.evaluate("window.__jjim.gstore().allLoans()")
        ok(loans[0]['who']=='student' and loans[0]['via']=='phone' and loans[0]['grade']=='5' and loans[0]['class']=='2','빌리기 기록(학생·폰·학년반)')
        # 2. 한 번에 하나만
        await pg.goto(BASE+'?test=1&demo&s=demo&g=g-demo02'); await pg.wait_for_timeout(300)
        await pg.evaluate(f"window.__jjim.setNow('{LUNCH}')"); await pg.wait_for_timeout(150)
        ok('반납하지 않은 기구' in await pg.inner_text('main'),'학생은 한 번에 하나만')
        # 3. 수업 시간에는 학생 못 빌림 (다른 학생)
        await pg.evaluate("localStorage.setItem('jjim:anon','anon_other')")
        await pg.evaluate("window.__jjim.setNow('2026-12-08T10:00:00')")
        await pg.click('[data-act=g-switch]'); await pg.fill('#sp-name','이바다'); await pg.click('[data-act=g-profile]'); await pg.wait_for_timeout(300)
        ok('점심시간과 쉬는 시간에만' in await pg.inner_text('main'),'수업 시간에는 학생 못 빌림')
        # 쉬는 시간에는 됨
        await pg.evaluate("window.__jjim.setNow('2026-12-08T10:45:00')")
        await pg.click('[data-act=g-switch]'); await pg.click('[data-act=g-profile]'); await pg.wait_for_timeout(300)
        ok('쉬는 시간' in await pg.inner_text('main') and await pg.locator('[data-act=g-borrow]').count()==1,'쉬는 시간에는 학생 빌리기 가능')
        # 4. 다른 사람이 반납(고장 신고)
        await pg.goto(BASE+'?test=1&demo&s=demo&g=g-demo01'); await pg.wait_for_timeout(300)
        t=await pg.inner_text('main')
        ok('김하늘' in t and await pg.locator('[data-act=g-return]').count()==1,'빌려 간 기구: 누가 빌렸는지와 반납 단추')
        await pg.click('[data-act=g-state][data-v=broken]'); await pg.fill('#g-note','공 2개 바람 빠짐'); await pg.click('[data-act=g-return]'); await pg.wait_for_timeout(300)
        ok('반납했어요' in await pg.inner_text('main'),'다른 학생도 반납 가능')
        g1=await gear('g-demo01'); ok(g1['status']=='check' and g1['lastReturn']['note']=='공 2개 바람 빠짐','고장 신고 → 점검 필요')
        lo=[l for l in await pg.evaluate("window.__jjim.gstore().allLoans()") if l['gearId']=='g-demo01'][0]
        ok(lo['returnState']=='broken' and not lo['open'] and '이바다' in lo['returnedBy'],'반납 기록(상태·반납한 사람)')
        await reload_gear()
        ok('점검 중' in await pg.inner_text('main') and await pg.locator('[data-act=g-borrow]').count()==0,'점검 중에는 빌릴 수 없음')

        # ---- 5. 선생님 빌리기 + 찜! 예약 연결 ----
        # 화요일 3교시(10:50~11:30) 강당 = 6-2 체육(김체육)
        await pg.goto(BASE+'?test=1&demo'); await pg.evaluate("localStorage.setItem('jjim:session', JSON.stringify({code:'demo',id:'t_pe'}))")
        await pg.goto(BASE+'?test=1&demo&s=demo&g=g-demo02'); await pg.wait_for_timeout(300)
        await pg.evaluate("window.__jjim.setNow('2026-12-08T10:55:00')")
        await pg.click('[data-act=g-switch]'); await pg.click('[data-act=g-demo-as][data-id=t_pe]'); await pg.wait_for_timeout(300)
        t=await pg.inner_text('main')
        ok('3교시 강당 수업용' in t,'선생님: 찜! 예약 자동 제안(3교시 강당)')
        await pg.click('[data-act=g-borrow]'); await pg.wait_for_timeout(300)
        lo=[l for l in await pg.evaluate("window.__jjim.gstore().allLoans()") if l['gearId']=='g-demo02' and l['open']][0]
        ok(lo['zzimId']=='p_hall|2026-12-08|3' and lo['who']=='teacher' and lo['purpose']=='수업','선생님 빌리기 기록에 찜! 예약 연결')
        # 점검 끝 (체육 선생님은 태그 화면에서도)
        await pg.goto(BASE+'?test=1&demo&s=demo&g=g-demo01'); await pg.wait_for_timeout(400)
        ok(await pg.locator('[data-act=g-checkdone]').count()==1,'체육 선생님: 태그 화면에서 점검 끝 단추')
        await pg.click('[data-act=g-checkdone]'); await pg.wait_for_timeout(300)
        ok((await gear('g-demo01'))['status']=='available','점검 끝 → 다시 빌릴 수 있음')

        # ---- 6. 예약판·담임 화면 ----
        await pg.set_viewport_size({'width':1200,'height':900})
        await pg.goto(BASE+'?test=1&demo'); await pg.wait_for_timeout(400)
        await pg.evaluate("window.__jjim.setNow('2026-12-08T10:55:00')"); await pg.click('[data-act=week][data-d="0"]'); await pg.click('[data-act=place][data-id=p_hall]'); await pg.wait_for_timeout(200)
        ok('기구: 줄넘기 20개 묶음' in await pg.inner_text('[data-k="p_hall|2026-12-08|3"].cell'),'예약판 칸에 빌린 기구 표시')
        # 담임 5-2: 우리 반이 빌린 기구 (이바다는 아직 안 빌림 → 다시 빌려 두기)
        await pg.evaluate("""(async()=>{ const gs=window.__jjim.gstore(); await gs.borrow('g-demo01',{gearId:'g-demo01',gearName:'피구공 바구니',who:'student',uid:'anon_x',grade:'5',class:'2',name:'이바다',purpose:'점심시간',zzimId:'',dueAt:'2026-12-08T13:30:00.000Z',borrowedAt:'2026-12-08T12:31:00.000Z',returnedAt:'',returnedBy:'',returnState:'',returnNote:'',via:'phone'}); })()""")
        await pg.click('[data-act=logout]'); await pg.click('.tlist button:has-text("오솔길")'); await pg.click('[data-act=view][data-v=mine]'); await pg.wait_for_timeout(200)
        t=await pg.inner_text('main')
        ok('우리 반이 빌린 기구' in t and '피구공 바구니' in t,'담임: 우리 반이 빌린 기구')

        # ---- 7. 기구 창고 탭 ----
        await pg.click('[data-act=logout]'); await pg.click('.tlist button:has-text("김체육")'); await pg.click('[data-act=view][data-v=gear]'); await pg.wait_for_timeout(400)
        t=await pg.inner_text('main')
        ok('빌려 간 기구 (2)' in t and '점검 필요 (1)' in t and '라켓 줄' in t,'기구 창고: 지금 상황')
        await pg.evaluate("window.__jjim.setNow('2026-12-08T17:00:00')"); await pg.click('[data-act=ga-reload]'); await pg.wait_for_timeout(300)
        ok(await pg.locator('main li.lateRow').count()>=1 and '아직 안 돌아온 기구' in await pg.inner_text('main'),'늦은 기구 빨간색·하교 전 점검')
        # 기구 등록 + 태그 연결(중복 막기)
        await pg.click('[data-act=ga-new]'); await pg.fill('#ge-name','티볼 배트 바구니'); await pg.fill('#ge-count','6'); await pg.fill('#ge-place','체육 창고 4번')
        await pg.click('[data-act=ge-tag]'); await pg.wait_for_timeout(100)
        await pg.fill('#tagreg-in','04:a1:b2:c3'); await pg.press('#tagreg-in','Enter'); await pg.wait_for_timeout(200)
        ok(await pg.locator('#tagreg-in').count()==1,'이미 학생 이름표인 태그는 연결 막기')
        await pg.fill('#tagreg-in','aa:bb:cc:dd'); await pg.press('#tagreg-in','Enter'); await pg.wait_for_timeout(200)
        ok('AABBCCDD' in await pg.inner_text('.modal'),'태그 연결(대문자 16진수로 저장)')
        await pg.click('[data-act=ge-save]'); await pg.wait_for_timeout(300)
        gl=await pg.evaluate("window.__jjim.gstore().listGear()")
        nb=[x for x in gl if x['name']=='티볼 배트 바구니']
        ok(len(nb)==1 and nb[0]['tagUid']=='AABBCCDD' and nb[0]['count']==6,'기구 등록 저장')
        # 태그·QR, 라벨 인쇄
        await pg.click(f'[data-act=ga-tag][data-id="{nb[0]["id"]}"]'); await pg.wait_for_timeout(100)
        mt=await pg.inner_text('.modal')
        ok(f's=demo&g={nb[0]["id"]}' in mt and await pg.locator('.modal img.qr').count()==1,'태그 주소와 QR')
        await pg.click('.modal [data-act=close]')
        await pg.click('[data-act=ga-labels]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('.label').count()==4 and await pg.locator('.label img.qr').count()==4,'라벨 인쇄 화면(기구마다 이름+QR)')
        await pg.select_option('#lab-paper','a4st'); await pg.wait_for_timeout(150)
        bw=await pg.evaluate("document.querySelector('.label').getBoundingClientRect().width")
        ok(await pg.locator('.labels.a4st .label').count()==4 and 235<bw<245,'21칸 라벨지(63.5mm 칸)')
        await pg.select_option('#lab-paper','lp'); await pg.wait_for_timeout(150)
        await pg.select_option('#lab-size','62x29'); await pg.wait_for_timeout(150)
        css=await pg.evaluate("[...document.querySelectorAll('main style')].map(x=>x.textContent).join('')")
        bw=await pg.evaluate("document.querySelector('.label').getBoundingClientRect().width")
        ok('62mm 29mm' in css and 230<bw<240 and await pg.locator('.labels.lp.small').count()==1,'라벨 프린터 크기(용지=라벨 크기)')
        await pg.fill('#lab-copies','3'); await pg.dispatch_event('#lab-copies','change'); await pg.wait_for_timeout(150)
        ok(await pg.locator('.label').count()==12,'한 개당 장수')
        await pg.click('[data-act=ga-lsel][data-k=none]'); await pg.wait_for_timeout(100)
        await pg.locator('.lab-item').first.check(); await pg.wait_for_timeout(150)
        ok(await pg.locator('.label').count()==3,'고른 기구만 인쇄')
        ok(await pg.evaluate("JSON.parse(localStorage.getItem('jjim:labelopt')).paper")=='lp','용지 설정 기억')
        await pg.click('[data-act=ga-lk][data-k=student]'); await pg.wait_for_timeout(300)
        ok(await pg.locator('.label.stu').count()==await pg.locator('.lab-item').count()*3 or '명렬표를 먼저' in await pg.inner_text('main'),'학생 이름표 라벨')
        await pg.select_option('#lab-paper','a4cut'); await pg.fill('#lab-copies','1'); await pg.dispatch_event('#lab-copies','change'); await pg.wait_for_timeout(100)
        await pg.click('[data-act=ga-back]'); await pg.wait_for_timeout(200)
        await pg.click(f'[data-act=ga-tag][data-id="{nb[0]["id"]}"]'); await pg.wait_for_timeout(100)
        await pg.click('.modal [data-act=ga-label1]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('.labels.a4cut .label').count()==1 and '티볼 배트 바구니' in await pg.inner_text('.labels'),'태그 창에서 이 기구 라벨만 인쇄')
        await pg.click('[data-act=ga-back]'); await pg.wait_for_timeout(200)
        # 기록 거르기
        await pg.select_option('#gf-cls','5-2'); await pg.click('[data-act=gf-apply]'); await pg.wait_for_timeout(100)
        t=await pg.inner_text('main')
        ok('김하늘' in t and '이바다' in t and '고장·모자람 신고' in t and '바람 빠짐' in t,'기록 거르기·고장 신고 모음')
        # 학생 빌리기 끄기
        await pg.uncheck('#gs-on'); await pg.click('[data-act=gs-save]'); await pg.wait_for_timeout(200)
        ok(await pg.evaluate("window.__jjim.S.school.gear.studentOn===false"),'학생 빌리기 끄기 저장')

        # ---- 8. 학생 이름표 ----
        await pg.fill('#st-paste','5 2 9 최바람\n6 1 2 정나래'); await pg.click('[data-act=st-add]'); await pg.wait_for_timeout(400)
        ok('5명' in await pg.inner_text('main'),'명렬표 넣기')
        await pg.click('[data-act=st-link]'); await pg.wait_for_timeout(300)
        first=await pg.inner_text('.modal h2')
        await pg.fill('#tagreg-in','11223344'); await pg.press('#tagreg-in','Enter'); await pg.wait_for_timeout(300)
        second=await pg.inner_text('.modal h2')
        ok(first!=second,'이름표 하나 찍으면 다음 학생으로')
        await pg.click('[data-act=tr-close]'); await pg.wait_for_timeout(300)

        # ---- 9. 창고 모드 ----
        await pg.evaluate("window.__jjim.setNow('2026-12-09T12:30:00')")
        await pg.fill('#k-newpin','1234'); await pg.click('[data-act=k-on]'); await pg.wait_for_timeout(400)
        ok(await pg.locator('.kiosk').count()==1 and '누가 빌리나요' in await pg.inner_text('.kiosk'),'창고 모드 켜기')
        async def scan(v):
            await pg.fill('#kiosk-in', v); await pg.press('#kiosk-in','Enter'); await pg.wait_for_timeout(300)
        # 피구공은 이바다가 빌려 감 → 바구니만 찍어 반납
        await scan('04d5e6f7')
        ok('반납' in await pg.inner_text('.kiosk'),'창고: 빌려 간 바구니 찍으면 반납 화면(소문자)')
        await pg.click('[data-act=k-return]'); await pg.wait_for_timeout(300)
        ok('반납했어요' in await pg.inner_text('.kiosk'),'창고: 바구니만 찍어 반납')
        ok((await gear('g-demo01'))['status']=='available','반납 뒤 창고에 있음')
        await pg.wait_for_timeout(3300)
        # 학생 이름표(콜론·소문자) → 바구니 두 개 연달아
        await scan('04:a1:b2:c3')
        ok('김하늘' in await pg.inner_text('.kiosk') and '바구니를 찍어' in await pg.inner_text('.kiosk'),'창고: 이름표 찍어 누가 정하기')
        await scan('04D5E6F7')
        ok('빌리기' in await pg.inner_text('.kiosk'),'창고: 바구니 찍으면 빌리기 화면')
        await pg.click('[data-act=k-borrow]'); await pg.wait_for_timeout(300)
        ok('빌렸어요' in await pg.inner_text('.kiosk'),'창고: 빌렸어요')
        await pg.wait_for_timeout(3300)
        ok('김하늘' in await pg.inner_text('.kiosk'),'창고: 누가를 잠시 유지')
        # 줄넘기는 선생님이 빌려 둔 상태 → 먼저 반납 처리 후, 10진수로 찍어 빌리기
        await pg.evaluate("(async()=>{ await window.__jjim.gstore().giveBack('g-demo02',{returnedAt:'2026-12-09T12:00:00.000Z',returnedBy:'x',returnState:'ok',returnNote:''}); })()")
        await scan(str(int('04102030',16)))
        ok('줄넘기' in await pg.inner_text('.kiosk') and await pg.locator('[data-act=k-borrow]').count()==1,'창고: 10진수 번호로도 같은 기구')
        await pg.click('[data-act=k-borrow]'); await pg.wait_for_timeout(300)
        ls=[l for l in await pg.evaluate("window.__jjim.gstore().allLoans()") if l['open'] and l['name']=='김하늘']
        ok(len(ls)==2 and all(l['via']=='reader' for l in ls),'창고: 학생 카드로 바구니 두 개 연달아(리더기 기록)')
        await pg.wait_for_timeout(3300)
        await pg.click('[data-act=k-cancel]') if await pg.locator('[data-act=k-cancel]').count() else None
        await scan('FFFF0000')
        ok('등록되지 않은 태그' in await pg.inner_text('.kiosk'),'창고: 등록 안 된 태그 안내')
        await pg.wait_for_timeout(3300)
        # USB QR 리더기: 한글 입력 상태로 찍혀도 읽기
        KO={'r':'ㄱ','s':'ㄴ','e':'ㄷ','f':'ㄹ','a':'ㅁ','q':'ㅂ','t':'ㅅ','d':'ㅇ','w':'ㅈ','c':'ㅊ','z':'ㅋ','x':'ㅌ','v':'ㅍ','g':'ㅎ','k':'ㅏ','o':'ㅐ','i':'ㅑ','j':'ㅓ','p':'ㅔ','u':'ㅕ','h':'ㅗ','y':'ㅛ','n':'ㅜ','b':'ㅠ','m':'ㅡ','l':'ㅣ'}
        ko=lambda t:''.join(KO.get(c,c) for c in t)
        stl=await pg.evaluate("window.__jjim.gstore().listStudents()")
        sb=[x for x in stl if x['name']=='이바다'][0]
        await pg.click('[data-act=k-cancel]') if await pg.locator('[data-act=k-cancel]').count() else None
        await scan('ㅋ캬'+ko('mst-'+sb['id']))
        ok('이바다' in await pg.inner_text('.kiosk') and '바구니를 찍어' in await pg.inner_text('.kiosk'),'QR 리더기: 학생 이름표 QR(한글 입력 상태)')
        await scan(ko('https://musicalpe.github.io/zzim/?s=demo&g=g-demo03&demo'))
        ok('배드민턴 라켓' in await pg.inner_text('.kiosk'),'QR 리더기: 기구 라벨 QR(한글 입력 상태)')
        await pg.wait_for_timeout(3300)
        await pg.click('[data-act=k-cancel]') if await pg.locator('[data-act=k-cancel]').count() else None
        await pg.wait_for_timeout(300)
        await scan('https://musicalpe.github.io/zzim/?s=other1&g=g-demo03')
        ok('다른 학교 라벨' in await pg.inner_text('.kiosk'),'QR 리더기: 다른 학교 라벨 안내')
        await pg.wait_for_timeout(3300)
        # 끄기 확인
        await pg.click('[data-act=k-exit]'); await pg.fill('#k-pin','0000'); await pg.click('[data-act=k-exit-pin]'); await pg.wait_for_timeout(200)
        ok(await pg.locator('.kiosk').count()==1,'창고 모드: 비밀번호 틀리면 안 꺼짐')
        await pg.fill('#k-pin','1234'); await pg.click('[data-act=k-exit-pin]'); await pg.wait_for_timeout(300)
        ok(await pg.locator('.kiosk').count()==0 and '기구 창고' in await pg.inner_text('main'),'창고 모드 끄기')
        # ---- 10. 안드로이드 폰으로 태그에 쓰기 (Web NFC 흉내) ----
        pg3=await b.new_page(viewport={'width':420,'height':860})
        pg3.on('pageerror',lambda e:errs.append(str(e)))
        await pg3.add_init_script("""
          window.__written=[]; window.__readers=[];
          window.NDEFReader=class{ constructor(){ window.__readers.push(this); this.onreading=null; }
            async scan(o){ this.sig=o&&o.signal; }
            async write(m){ if(window.__lockTag) throw new Error('locked'); window.__written.push(m.records[0].data); } };
          window.__nfcTap=(sn)=>{ const r=window.__readers[window.__readers.length-1]; r.onreading && r.onreading({serialNumber:sn}); };
        """)
        await pg3.goto(BASE+'?test=1&demo'); await pg3.wait_for_timeout(300)
        if await pg3.locator('[data-act=logout]').count(): await pg3.click('[data-act=logout]')
        await pg3.click('.tlist button:has-text("김체육")'); await pg3.click('[data-act=view][data-v=gear]'); await pg3.wait_for_timeout(400)
        await pg3.click('[data-act=ga-tag][data-id=g-demo03]'); await pg3.wait_for_timeout(100)
        ok(await pg3.locator('[data-act=ga-write]').count()==1,'안드로이드: 이 폰으로 태그에 쓰기 단추')
        await pg3.click('[data-act=ga-write]'); await pg3.wait_for_timeout(150)
        ok('폰 뒷면을 대' in await pg3.inner_text('.modal'),'안드로이드: 대 달라는 안내')
        await pg3.evaluate("window.__nfcTap('04:a1:b2:c3')"); await pg3.wait_for_timeout(300)
        ok('이미' in await pg3.inner_text('.modal') and await pg3.evaluate("window.__written.length")==0,'안드로이드: 다른 곳에 쓰인 태그면 쓰지 않음')
        await pg3.click('[data-act=ga-write]'); await pg3.wait_for_timeout(150)
        await pg3.evaluate("window.__nfcTap('04:9a:8b:7c')"); await pg3.wait_for_timeout(400)
        w=await pg3.evaluate("window.__written")
        ok(len(w)==1 and 's=demo&g=g-demo03' in w[0],'안드로이드: 태그에 기구 주소 기록')
        ok((await pg3.evaluate("window.__jjim.gstore().getGear('g-demo03')"))['tagUid']=='049A8B7C' and '049A8B7C' in await pg3.inner_text('.modal'),'안드로이드: 같은 순간 태그 번호 연결')
        await pg3.evaluate("window.__lockTag=true"); await pg3.click('[data-act=ga-write]'); await pg3.wait_for_timeout(150)
        await pg3.evaluate("window.__nfcTap('04:11:22:33')"); await pg3.wait_for_timeout(300)
        ok('쓰지 못했어요' in await pg3.inner_text('.modal'),'안드로이드: 잠긴 태그 안내')
        await pg3.close()
        # NFC 없는 기기(PC·아이폰)에서는 안내만
        await pg.click('[data-act=ga-tag][data-id=g-demo01]'); await pg.wait_for_timeout(100)
        ok(await pg.locator('[data-act=ga-write]').count()==0 and '안드로이드 폰의 크롬' in await pg.inner_text('.modal'),'NFC 없는 기기: 쓰기 단추 숨기고 안내')
        await pg.click('.modal [data-act=close]')
        # UID 맞추기 함수
        c=await pg.evaluate("window.__jjim.uidCandidates('04:a2:b3:c4')")
        ok('04A2B3C4' in c and 'C4B3A204' in c,'UID 후보(대문자·바이트 뒤집기)')
        ok(await pg.evaluate("window.__jjim.normUid('3300106756','auto')")=='C4B3A204','UID 10진수 자동 변환')

        ok(not errs,'페이지 오류 없음 '+str(errs[:3]))
        await b.close()
    print('FAILS',len(fails))
    if fails: raise SystemExit(1)
asyncio.run(main())
