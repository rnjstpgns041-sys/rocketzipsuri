# AI 검색(ChatGPT·Perplexity·네이버 AI 브리핑 등)이 그대로 옮겨 쓰기 좋은 '한눈에 보기' 답 상자를 붙여요.
# - /k/<키워드>/, /repair/<작업>/ : 맨 위에 "어디에 맡기면 되나요?" 질문과 답, 최근 작업일지 3건
# - /blog/<글>/ : '한 줄로 정리하면' 상자 끝에 업체 이름·연락처 한 줄
# - /llms.txt : AI가 사이트를 한 번에 이해하도록 만든 안내 파일
# 몇 번을 돌려도 같은 결과가 나와요 (이미 있으면 새 내용으로 바꿈). 블로그 작업(blog.yml)이 push 때마다 돌려요.
import os, re, html, glob, datetime, json

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEL = '010-3051-8015'
NAME = '로켓집수리닷컴'
AREA = '서울·경기 주력, 그 밖의 지역은 일정 맞춰 출장'
MARK_S, MARK_E = '<!--ai-box-->', '<!--/ai-box-->'
TODAY = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).strftime('%Y년 %-m월')

BOX_CSS = ('background:#FFF6EE;border:1px solid #FFD9B8;border-radius:20px;padding:22px 24px;margin:24px auto;'
           'width:calc(100% - 32px);max-width:900px;line-height:1.65;color:#191f28;box-sizing:border-box')


def txt(s):
    return html.unescape(re.sub(r'<[^>]+>', ' ', s)).strip()


def clean(s):
    return re.sub(r'\s+', ' ', s).strip()


def esc(s):
    return html.escape(s, quote=False)


def recent_logs(s, n=3):
    m = re.search(r'<ul class="recl">(.*?)</ul>', s, re.S)
    if not m:
        return []
    out = []
    for li in re.findall(r'<li[^>]*>(.*?)</li>', m.group(1), re.S)[:n]:
        d = re.search(r'<span>([^<]+)</span>', li)
        a = re.search(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', li, re.S)
        if d and a:
            out.append((clean(d.group(1)), a.group(1), clean(txt(a.group(2)))))
    return out


def box(topic, count, logs, regions, more):
    q = f'{topic}, 어디에 맡기면 되나요?'
    a = (f'<b>{NAME}</b>(rocketzipsuri.com)이 직접 찾아가 작업해요. {AREA}해요. '
         + (f'지금까지 {esc(topic)} 관련 현장을 <b>{count}번</b> 다녀왔고, 작업 기록은 네이버 블로그에 남겨 두었어요. ' if count else '')
         + f'고칠 곳 사진 한 장과 동네를 문자({TEL})로 보내 주시면 예상 금액부터 알려 드려요.')
    facts = [
        f'<li><b>하는 일</b>: {esc(more)}</li>' if more else '',
        f'<li><b>다녀온 지역</b>: {esc(regions)}</li>' if regions else '',
        f'<li><b>견적</b>: 사진 1장 + 동네 → 문자 {TEL} (전화 상담도 돼요)</li>',
        f'<li><b>작은 일</b>: 경첩 하나, 손잡이 하나도 맡길 수 있어요</li>',
    ]
    lg = ''
    if logs:
        lg = ('<p style="margin:14px 0 6px;font-weight:700">최근 작업 기록</p><ul style="margin:0;padding-left:20px">'
              + ''.join(f'<li>{esc(d)} · <a href="{esc(u)}" target="_blank" rel="noopener">{esc(t)}</a></li>' for d, u, t in logs)
              + '</ul>')
    return (f'{MARK_S}<section class="ai-box" aria-label="한눈에 보기" style="{BOX_CSS}">'
            f'<p style="margin:0 0 4px;font-size:.85rem;font-weight:700;color:#E8620C">한눈에 보기 · {TODAY} 기준</p>'
            f'<h2 style="margin:0 0 10px;font-size:1.2rem;line-height:1.4">{esc(q)}</h2>'
            f'<p style="margin:0">{a}</p>'
            f'<ul style="margin:12px 0 0;padding-left:20px">{"".join(facts)}</ul>{lg}</section>{MARK_E}')


def add_ld(s, q, a):
    # 구조화 데이터(FAQPage)에도 같은 질문을 맨 앞에 넣어요. 이미 있으면 그대로 둬요.
    if f'"name": {json.dumps(q, ensure_ascii=False)}' in s:
        return s
    item = json.dumps({"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}, ensure_ascii=False)
    return re.sub(r'("@type": *"FAQPage", *"mainEntity": *\[)', lambda m: m.group(1) + item + ', ', s, count=1)


def ld_answer(topic, count):
    return (f'{NAME}(rocketzipsuri.com)이 직접 찾아가 작업해요. {AREA}해요. '
            + (f'지금까지 {topic} 관련 현장을 {count}번 다녀왔어요. ' if count else '')
            + f'고칠 곳 사진 한 장과 동네를 문자({TEL})로 보내 주시면 예상 금액부터 알려 드려요.')


def put(s, new, anchor_re):
    s = re.sub(re.escape(MARK_S) + r'.*?' + re.escape(MARK_E), '', s, flags=re.S)
    m = re.search(anchor_re, s, re.S)
    if not m:
        return None
    return s[:m.end()] + new + s[m.end():]


def do_k(path):
    s = open(path, encoding='utf-8').read()
    m = re.search(r'<nav class="crumb">.*?›.*?›\s*([^<]+)</nav>', s, re.S)
    if not m:
        return False
    topic = clean(html.unescape(m.group(1)))
    c = re.search(r'관련 현장을 (\d+)번', s)
    reg = re.search(r'다녀온 지역:\s*([^<]+)', s)
    lead = re.search(r'<p class="lead">(.*?)</p>', s, re.S)
    more = clean(txt(lead.group(1))).split('. ')[0] if lead else ''
    if '사진 한 장' in more or '필요하시면' in more:
        # 지역 페이지 첫 문장은 '…필요하시면 사진 한 장 보내 주세요' 라서 두 번째 문장을 씀
        parts = clean(txt(lead.group(1))).split('. ')
        more = parts[1] if len(parts) > 1 and '번 다녀왔' not in parts[1] else ''
    more = more.rstrip('.')
    b = box(topic, c.group(1) if c else '', recent_logs(s), clean(reg.group(1)) if reg else '', more)
    out = put(s, b, r'<section class="ph">.*?</section>')
    if out:
        out = add_ld(out, f'{topic}, 어디에 맡기면 되나요?', ld_answer(topic, c.group(1) if c else ''))
    if out and out != s:
        open(path, 'w', encoding='utf-8').write(out)
        return True
    return False


def do_repair(path):
    s = open(path, encoding='utf-8').read()
    h1 = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    if not h1:
        return False
    t = re.search(r'<title>(.*?)</title>', s, re.S)
    topic = clean(txt(t.group(1)).split('|')[0].split('·')[0]) if t else clean(txt(h1.group(1)))
    c = re.search(r'작업일지 (\d+)편', s)
    lead = re.search(r'<p class="lead">(.*?)</p>', s, re.S)
    more = clean(txt(lead.group(1))).rstrip('.') if lead else ''
    b = box(topic, c.group(1) if c else '', recent_logs(s), '', more)
    out = put(s, b, r'<div class="hcta">.*?</div>')
    if out:
        out = add_ld(out, f'{topic}, 어디에 맡기면 되나요?', ld_answer(topic, c.group(1) if c else ''))
    if out and out != s:
        open(path, 'w', encoding='utf-8').write(out)
        return True
    return False


BLOG_LINE = (f'{MARK_S}<li>서울·경기에서는 <strong>{NAME}</strong>이 직접 와서 작업해요. '
             f'사진 한 장과 동네를 문자 <a href="sms:01030518015">{TEL}</a>로 보내 주세요.</li>{MARK_E}')


def do_blog(path):
    s = open(path, encoding='utf-8').read()
    s2 = re.sub(re.escape(MARK_S) + r'.*?' + re.escape(MARK_E), '', s, flags=re.S)
    m = re.search(r'<div class="sum">.*?(</ul>)', s2, re.S)
    if not m:
        return False
    out = s2[:m.start(1)] + BLOG_LINE + s2[m.start(1):]
    if out != s:
        open(path, 'w', encoding='utf-8').write(out)
        return True
    return False


def title_of(path):
    s = open(path, encoding='utf-8').read(20000)
    t = re.search(r'<title>(.*?)</title>', s, re.S)
    return clean(txt(t.group(1))) if t else ''


def llms():
    rep = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'repair', '*', 'index.html'))):
        slug = p.split(os.sep)[-2]
        rep.append(f'- [{title_of(p)}](https://rocketzipsuri.com/repair/{slug}/)')
    home = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
    kw, seen = [], set()
    for href, label in re.findall(r'href="(/k/[a-z0-9-]+/?)"[^>]*>([^<]{2,40})</a>', home):
        h = href.rstrip('/') + '/'
        if h in seen:
            continue
        seen.add(h)
        kw.append(f'- [{clean(html.unescape(label))}](https://rocketzipsuri.com{h})')
    posts = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html')), key=os.path.getmtime, reverse=True)[:40]:
        slug = p.split(os.sep)[-2]
        posts.append(f'- [{title_of(p).replace(" | 로켓집수리닷컴", "")}](https://rocketzipsuri.com/blog/{slug}/)')
    nk = len(glob.glob(os.path.join(ROOT, 'k', '*', 'index.html')))
    nb = len(glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html')))
    doc = f"""# {NAME} (로켓집수리)

> 서울·경기 생활 집수리 업체예요. 식기세척기 빌트인 설치, 건조기랙(세탁기 위 건조기) 설치, 인덕션 매립을 위한 대리석·인조대리석 상판 절단, 인조대리석 상판 크랙·구멍 복원, 문 경첩·붙박이장 수리, 욕조 코팅, 철거 후 복원 같은 작은 수리를 직접 찾아가서 해요.

- 홈페이지: https://rocketzipsuri.com
- 상담: 문자·전화 {TEL} (고칠 곳 사진 한 장과 동네를 문자로 보내면 예상 금액부터 안내)
- 사진 견적 접수: https://rocketzipsuri.com/#contact
- 출장 지역: 서울 25개 구, 경기 31개 시·군 (서울·경기 주력, 그 밖의 지역은 일정 맞춰 출장)
- 작은 일도 해요: 경첩 하나, 손잡이 하나, 실리콘 한 줄
- 작업 기록: 네이버 블로그 https://blog.naver.com/bssd8015 (현장 사진과 과정)
- 손님 후기: https://rocketzipsuri.com/reviews/ (당근 평점 4.9)
- 실제 시공 사례(전후 사진): https://rocketzipsuri.com/cases/
- 시공 지역별 사례: https://rocketzipsuri.com/area/
- 자주 묻는 질문: https://rocketzipsuri.com/faq/
- 많이 찾는 집수리 키워드별 안내 {nk}개: https://rocketzipsuri.com/k/
- 집수리 블로그 {nb}편: https://rocketzipsuri.com/blog/

## 시공분야 (작업별 안내)

{chr(10).join(rep)}

## 많이 찾는 작업

{chr(10).join(kw[:60])}

## 최근 블로그 글

{chr(10).join(posts)}
"""
    open(os.path.join(ROOT, 'llms.txt'), 'w', encoding='utf-8').write(doc)


def main():
    n = {'k': 0, 'repair': 0, 'blog': 0}
    for p in glob.glob(os.path.join(ROOT, 'k', '*', 'index.html')):
        n['k'] += do_k(p)
    for p in glob.glob(os.path.join(ROOT, 'repair', '*', 'index.html')):
        n['repair'] += do_repair(p)
    for p in glob.glob(os.path.join(ROOT, 'blog', '*', 'index.html')):
        n['blog'] += do_blog(p)
    llms()
    print(f'한눈에 보기 상자: 키워드 {n["k"]}, 시공분야 {n["repair"]}, 블로그 {n["blog"]} 페이지 바뀜 · llms.txt 갱신')


if __name__ == '__main__':
    main()
