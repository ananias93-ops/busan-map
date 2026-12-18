# 부산 행사 모으기: 여러 공식 사이트의 제목·기간·장소·링크만 모아 events.json으로 저장
# 사용법: python3 collect.py 출력경로.json
import json, re, sys, html, datetime, subprocess, time, urllib.parse

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
KST = datetime.timezone(datetime.timedelta(hours=9))
TODAY = datetime.datetime.now(KST).date()
UNTIL = TODAY + datetime.timedelta(days=200)


def get(url, data=None, headers=(), ref=None, tries=2):
    for k in range(tries):
        cmd = ['curl', '-sL', '-m', '40', '-A', UA, '--compressed']
        if ref: cmd += ['-e', ref]
        for h in headers: cmd += ['-H', h]
        if data is not None: cmd += ['-X', 'POST', '--data', data]
        r = subprocess.run(cmd + [url], capture_output=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout.decode('utf-8', 'ignore')
        time.sleep(2)
    raise RuntimeError('응답 없음: ' + url)


def txt(s):
    s = re.sub(r'<[^>]+>', ' ', s or '')
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()


def day(s):
    m = re.search(r'(20\d\d)\D{1,3}(\d{1,2})\D{1,3}(\d{1,2})', s or '')
    return datetime.date(int(m[1]), int(m[2]), int(m[3])) if m else None


def kind(t, hint=''):
    s = t + ' ' + hint
    if re.search(r'뮤지컬|콘서트|CONCERT|Concert|연주회|음악회|오페라|발레', s): return '공연'
    if re.search(r'마라톤|대회(?!.*(전|展))|리그|챔피언십|레이스|경기대회', s): return '스포츠'
    if re.search(r'박람회|페어|엑스포|EXPO|Expo|FAIR|Fair|베이비|입주', s): return '박람회'
    if re.search(r'축제|페스티벌|페스타|Festa|FESTA|Festival|FESTIVAL|빛|트리|크리스마스|불꽃|나이트', s): return '축제'
    if re.search(r'콘서트|CONCERT|Concert|공연|음악회|연주회|독주회|리사이틀|오페라|발레|뮤지컬|연극|합창|교향|국악|무용|쇼\b|드론|TOUR|투어', s): return '공연'
    if re.search(r'전시|展|특별전|기획전|미술|아트|비엔날레|사진전|개인전|초대전|미술대전|갤러리', s): return '전시'
    return '행사'


EV, SRC = [], []


def add(cat, title, a, b, place, src, link):
    title = txt(title)
    if not title or not a: return
    b = b or a
    if b < TODAY or a > UNTIL: return
    EV.append([cat, title, a.isoformat(), b.isoformat(), txt(place), src, link])


def source(name, url):
    def wrap(fn):
        n0 = len(EV)
        try:
            fn()
            SRC.append({'name': name, 'url': url, 'n': len(EV) - n0, 'ok': True})
        except Exception as e:
            SRC.append({'name': name, 'url': url, 'n': len(EV) - n0, 'ok': False, 'err': str(e)[:120]})
        return fn
    return wrap


# 1. 비짓부산 축제·행사 일정 (부산시 공식 관광 누리집)
@source('비짓부산', 'https://www.visitbusan.net/index.do?menuCd=DOM_000000204012000000')
def _():
    seen = set()
    d = TODAY.replace(day=1)
    for _ in range(7):
        s = get(f'https://www.visitbusan.net/schedule/list.do?boardId=BBS_0000009&menuCd=DOM_000000204012000000&year={d.year}&month={d.month}')
        for m in re.finditer(r'<a[^>]+href="([^"]*schedule/view\.do[^"]*dataSid=(\d+)[^"]*)"[^>]*>(.*?)</a>', s, re.S):
            if m[2] in seen: continue
            t = txt(m[3]); ds = re.findall(r'20\d\d-\d\d-\d\d', t)
            if not ds: continue
            seen.add(m[2]); title = t.split(ds[0])[0].strip(' |')
            add(kind(title), title, day(ds[0]), day(ds[-1]), '', '비짓부산',
                'https://www.visitbusan.net/schedule/view.do?boardId=BBS_0000009&menuCd=DOM_000000204012000000&dataSid=' + m[2])
        d = (d + datetime.timedelta(days=32)).replace(day=1)


# 2. 대한민국 구석구석 축제 (한국관광공사)
@source('대한민국 구석구석', 'https://korean.visitkorea.or.kr/kfes/list/wntyFstvlList.do')
def _():
    i = 0; ids = set()
    while i < 1200:
        s = get('https://korean.visitkorea.or.kr/kfes/list/selectWntyFstvlList.do',
                json.dumps({'startIdx': i, 'searchType': 'A', 'searchDate': '', 'searchArea': '6', 'searchCate': '',
                            'locationx': 'undefined', 'locationy': 'undefined', 'filterExcluded': True}),
                ['Content-Type: application/json', 'X-Requested-With: XMLHttpRequest'],
                'https://korean.visitkorea.or.kr/kfes/list/wntyFstvlList.do')
        r = json.loads(s).get('resultList') or []
        new = [x for x in r if x['fstvlCntntsId'] not in ids]
        if not new: break
        ids.update(x['fstvlCntntsId'] for x in r)
        for x in new:
            if not (x.get('areaNm') or '').startswith('부산'): continue
            add('축제', x.get('cntntsNm'), day(x.get('fstvlBgngDe')), day(x.get('fstvlEndDe')),
                x.get('dtadr') or x.get('areaNm'), '대한민국 구석구석',
                'https://korean.visitkorea.or.kr/kfes/detail/fstvlDetail.do?fstvlCntntsId=' + x['fstvlCntntsId'])
        i += len(r)


# 3. 벡스코 행사일정
@source('벡스코', 'https://www.bexco.co.kr/kor/CMS/EventScheduleMgr/list.do?mCode=MN214')
def _():
    for p in range(1, 16):
        s = get(f'https://www.bexco.co.kr/kor/CMS/EventScheduleMgr/list.do?mCode=MN214&page={p}')
        got = 0; late = True
        for seq, body in re.findall(r'event_seq=(\d+)">(.*?)</a>', s, re.S):
            g = lambda c: txt((re.search(r'<span class="' + c + r'">(.*?)</span>', body, re.S) or [None, ''])[1])
            title, ds = g('subject'), re.findall(r'20\d\d-\d\d-\d\d', body)
            if not title or not ds: continue
            got += 1; a, b = day(ds[0]), day(ds[-1])
            if a <= UNTIL: late = False
            typ = txt((re.search(r'<span class="eventIcon[^"]*">(.*?)</span>', body, re.S) or [None, ''])[1])
            cat = kind(title)
            if cat == '행사' and typ == '전시': cat = '박람회' if re.search('박람|페어|전$', title) is None else cat
            if cat == '행사' and typ == '전시': cat = '전시'
            add(cat, title, a, b, '벡스코 ' + g('place'), '벡스코',
                f'https://www.bexco.co.kr/kor/CMS/EventScheduleMgr/view.do?mCode=MN214&event_seq={seq}')
        if not got or late: break


# 4. 부산문화회관 공연·전시 달력
@source('부산문화회관', 'https://www.bscc.or.kr/01_perfor/?mcode=0401010100')
def _():
    HALL = {'대': '대극장', '중': '중극장', '소': '소극장', '챔': '챔버홀', '전': '전시실', '기': '', '야': '야외'}
    runs = {}
    d = TODAY.replace(day=1)
    for _ in range(3):
        s = get('https://www.bscc.or.kr/ajax/setCalendar.php',
                f'mcode=0401010100&year={d.year}&month={d.month}&tid=&oid=&vid=&pid=&detail=', ref='https://www.bscc.or.kr/01_perfor/?mcode=0401010100')
        for cell in re.findall(r'<li class="([^"]*)">\s*<div>\s*<span class="week_name">.*?<span class="num">(\d+)</span>(.*?)</div>\s*</li>', s, re.S):
            if 'last' in cell[0] or 'next' in cell[0]: continue
            dt = datetime.date(d.year, d.month, int(cell[1]))
            for ex, hall, name in re.findall(r'<em class="(ex )?[^"]*">([^<]*)</em>(.*?)</li>', cell[2], re.S):
                name = txt(name)
                if not name or re.search(r'준비|철거|반입|반출|리허설|대관|휴관|점검', name): continue
                k = (name, hall, bool(ex))
                r = runs.setdefault(k, [dt, dt]); r[0] = min(r[0], dt); r[1] = max(r[1], dt)
        d = (d + datetime.timedelta(days=32)).replace(day=1)
    for (name, hall, ex), (a, b) in runs.items():
        cat = '전시' if ex else kind(name, '공연')
        if cat == '행사': cat = '공연'
        add(cat, name, a, b, ('부산문화회관 ' + HALL.get(hall.strip(), '')).strip(), '부산문화회관',
            'https://www.bscc.or.kr/01_perfor/?mcode=0401010100')


# 5. 드림씨어터 (부산 뮤지컬 전용극장)
@source('드림씨어터', 'https://www.dreamtheatre.co.kr/Performance/Performance/List')
def _():
    s = get('https://www.dreamtheatre.co.kr/Performance/Performance/List')
    for num, title, per in re.findall(r'<dt>.*?Detail\?num=(\d+)">(.*?)</a>\s*</dt>\s*<dd><em>공연기간</em><span>(.*?)</span>', s, re.S):
        ds = re.findall(r'20\d\d\.\d\d\.\d\d', per)
        if ds: add('공연', re.sub(r'^\s*(공연중|공연예정|예정)\s*', '', txt(title)), day(ds[0]), day(ds[-1]), '드림씨어터', '드림씨어터',
                   'https://www.dreamtheatre.co.kr/Performance/Performance/Detail?num=' + num)


# 6. F1963 (수영구 복합문화공간)
@source('F1963', 'https://www.f1963.org/ko/?c=art&s=1')
def _():
    s = get('https://www.f1963.org/')
    s = s.split('class="tab2"')[1] if 'class="tab2"' in s else s
    for ix, part, title, per in re.findall(r"<a href='\?c=art&s=\d&gbn=view&ix=(\d+)'>\s*<span class='part[^']*'>([^<]*)</span>.*?<em class='tit'>(.*?)</em>\s*<span class='date'>(.*?)</span>", s, re.S):
        ds = re.findall(r'20\d\d\.\d\d\.\d\d', per)
        cat = '전시' if '전시' in part else '공연' if re.search('공연|GMC', part) else kind(txt(title))
        if ds: add(cat, title, day(ds[0]), day(ds[-1]), 'F1963', 'F1963', 'https://www.f1963.org/ko/?c=art&s=2&gbn=view&ix=' + ix)


# 같은 행사 합치기(제목이 거의 같고 기간이 겹치면 하나로, 출처는 모두 남김)
def key(t):
    t = re.sub(r'\[[^\]]*\]|\([^)]*\)|<[^>]*>|「|」|『|』|‘|’|"|\'', '', t)
    t = re.sub(r'제?\s*\d+\s*회|20\d\d|\s|[^\w가-힣]', '', t).lower()
    return t


def merge(ev):
    out = []
    for e in sorted(ev, key=lambda x: (x[2], x[1])):
        k = key(e[1])
        for o in out:
            ok = key(o[1])
            if (k == ok or (len(k) > 5 and len(ok) > 5 and (k in ok or ok in k))) and not (e[3] < o[2] or e[2] > o[3]):
                if e[5] not in o[5]: o[5].append(e[5]); o[6].append(e[6])
                if not o[4] and e[4]: o[4] = e[4]
                if o[0] == '행사' and e[0] != '행사': o[0] = e[0]
                break
        else:
            out.append([e[0], e[1], e[2], e[3], e[4], [e[5]], [e[6]]])
    return out


ev = merge(EV)
res = {'updated': datetime.datetime.now(KST).strftime('%Y-%m-%d %H:%M'), 'src': SRC, 'ev': ev}
json.dump(res, open(sys.argv[1] if len(sys.argv) > 1 else 'events.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(len(EV), '→', len(ev), [(s['name'], s['n'], s['ok'], s.get('err', '')) for s in SRC])
