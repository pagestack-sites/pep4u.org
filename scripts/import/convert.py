# Converts PEP4U's WordPress pages (X theme + Cornerstone, rendered HTML) into PageStack page JSON.
# usage: python3 convert.py <dir with html/ and pages*.json> <site repo>
# Writes src/content/pages/<same path>.json for every real page, public/_redirects for the rest,
# and uploads.txt: every /wp-content/uploads file the pages use (to mirror at the same path).
import re, json, sys, os, itertools, html as H
from bs4 import BeautifulSoup, NavigableString, Tag

src, repo = sys.argv[1], sys.argv[2]
ids = itertools.count(1)
def nid(p='s'): return f"{p}{next(ids)}"
SEC = lambda bg='default', pad='normal', anchor='': {"background": bg, "padding": pad, "anchor": anchor}
def node(t, settings, blocks=None, p='s'):
    n = {"id": nid(p), "type": t, "settings": settings}
    if blocks is not None: n["blocks"] = blocks
    return n

# ---------- what to keep, and where the rest goes ----------
SKIP = {  # old path -> where it redirects
  '/blog/': '/', '/test/': '/', '/test2/': '/', '/test-aplos/': '/', '/video-test/': '/', '/revolution-slider-test/': '/',
  '/2023/02/22/untitled-post/': '/', '/2022/12/31/blog-5/': '/', '/2022/12/31/blog-4/': '/', '/2022/12/31/blog-3/': '/',
  '/2022/12/31/blog-2/': '/', '/2022/10/19/hello-world/': '/',
  '/map/': '/exercise/class-calendar/', '/wp-google-maps/': '/exercise/class-calendar/',
  '/about/': '/about/about1/our-history/', '/about/about1/': '/about/about1/our-history/',
  '/about/about1/our-facilities/': '/about/about1/our-history/', '/about/about1/our-video-library/': '/about/about1/pep4u-in-the-news/',
  '/donate/': '/donate/donate-2/how-to-donate/',
  '/education0/': '/education0/education/resource/', '/education0/education/': '/education0/education/resource/',
  '/education0/education/short-educational-video/': '/education0/education/resource/',
  '/education0/education/guest-speakers-education/': '/education0/education/pd-education-hour/',
  '/peer-support0/': '/peer-support0/peer-support/', '/peer-support0/peer-support/holiday-celebrations/': '/peer-support0/peer-support/',
  '/peer-support0/peer-support/outdoor-events/': '/peer-support0/peer-support/', '/peer-support0/peer-support/social-events/': '/peer-support0/peer-support/',
  '/peer-support0/peer-support/patient-caregiver/': '/peer-support0/peer-support/',
  '/exercise0/': '/exercise/', '/exercise/classes/': '/exercise/classes/classes/', '/exercise/classes/classes/hiit-fit/': '/exercise/classes/classes/',
  '/exercise/classes/classes/yoga-for-pd/': '/exercise/classes/classes/yoga-2/',
  '/exercise/photo-video-gallery-classes/': '/exercise/', '/exercise/zoom-link/': '/exercise/',
  '/spanish-language-classes/': '/exercise/classes/classes/', '/karen-skipper-ks/': '/exercise/therapists-trainers/karen-skipper-ks/',
  '/speak/': '/exercise/classes/classes/speak-with-intent/', '/volunteering/': '/donate/donate-2/volunteering-2/',
}
BG = {'#15bdd9': 'inverse', '#8bc241': 'accent'}
uploads = set()

# ---------- links and rich text ----------
def fix_url(u):
    if not u: return u
    u = u.strip()
    m = re.match(r'https?://(?:www\.)?pep4u\.org(/.*)?$', u)
    if m:
        u = m.group(1) or '/'
    if u.startswith('/wp-content/uploads/'):
        uploads.add(u.split('?')[0].split('#')[0])
    elif u.startswith('/') and not re.search(r'\.\w{2,4}$', u.split('?')[0]) and not u.split('?')[0].split('#')[0].endswith('/'):
        base, _, rest = u.partition('#')
        u = base + '/' + (('#' + rest) if rest else '')
    if u in SKIP: u = SKIP[u]
    return u

KEEP = {'p', 'br', 'a', 'strong', 'em', 'ul', 'ol', 'li', 'h2', 'h3', 'h4', 'blockquote', 'table', 'thead', 'tbody', 'tr', 'td', 'th', 'img', 'hr'}
def hidden(t):
    st = (t.get('style') or '').replace(' ', '').lower()
    return 'display:none' in st or 'visibility:hidden' in st or any(c in (t.get('class') or []) for c in ('x-new-tab-notice', 'visually-hidden', 'screen-reader-text', 'x-hide-xl', 'x-hide-lg'))
def clean_rich(el):
    """A Cornerstone text element's HTML, reduced to safe content tags."""
    el = BeautifulSoup(str(el), 'lxml')
    for t in el.find_all(True):
        if t.attrs is None or t.decomposed: continue
        if t.name in ('script', 'style', 'noscript') or hidden(t): t.decompose()
    for t in el.find_all(True):
        if t.attrs is None or t.decomposed: continue
        if t.name == 'b': t.name = 'strong'
        elif t.name == 'i' and not t.get_text(strip=True): t.decompose(); continue
        elif t.name == 'i': t.name = 'em'
        elif t.name in ('h1',): t.name = 'h2'
        elif t.name in ('h5', 'h6'): t.name = 'h4'
    for t in el.find_all(True):
        if t.name not in KEEP: t.unwrap(); continue
        keep = {}
        if t.name == 'a' and t.get('href'): keep['href'] = fix_url(t['href'])
        if t.name == 'img' and t.get('src'): keep['src'] = fix_url(t['src']); keep['alt'] = t.get('alt', '') if t.get('alt') != 'Image' else ''
        t.attrs = keep
    body = el.body or el
    h = ''.join(str(c) for c in body.contents)
    h = h.replace('\xa0', ' ')
    h = re.sub(r'\s*\n\s*', ' ', h)
    h = re.sub(r'<(p|strong|em|h[234]|li)>\s*</\1>', '', h)
    h = re.sub(r'(<br/?>\s*)+</p>', '</p>', h)
    h = re.sub(r'<br/>', '<br>', h)
    h = re.sub(r'\s{2,}', ' ', h).strip()
    if h and not h.startswith('<'):
        h = f'<p>{h}</p>'
    # loose text between block tags gets its own paragraph
    h = re.sub(r'(</(?:p|ul|ol|h[234]|table|blockquote)>)\s*([^<\s][^<]*?)\s*(?=<(?:p|ul|ol|h[234]|table|blockquote|hr)\b|$)', r'\1<p>\2</p>', h)
    return h

def text(el): return re.sub(r'\s+', ' ', el.get_text(' ', strip=True)).strip()

# ---------- elements in a column ----------
def elements(root):
    """The Cornerstone elements under root, in order: (kind, data)."""
    out = []
    for c in root.children:
        if not isinstance(c, Tag) or hidden(c): continue
        cls = c.get('class') or []
        if 'x-text-headline' in cls:
            h = c.find(re.compile('^h[1-6]$'))
            if h and text(h): out.append(('heading', {'text': text(h), 'level': h.name}))
        elif 'x-acc' in cls:
            # a fold-out holding a video reads better open: its title, then what was inside
            q = c.select_one('.x-acc-header-text'); a = c.select_one('.x-acc-content')
            if q and a and a.find('iframe'):
                out.append(('heading', {'text': text(q), 'level': 'h3'}))
                out.extend(elements(a))
            elif q and a:
                out.append(('faq', [(text(q), clean_rich(a))]))
        elif 'x-testimonial' in cls:
            q = c.select_one('.x-testimonial-text'); ci = c.select_one('.x-testimonial-cite-text')
            out.append(('quote', {'text': text(q) if q else '', 'cite': text(ci).lstrip('—– ').strip() if ci else ''}))
        elif 'x-image' in cls or c.name == 'img':
            img = c if c.name == 'img' else c.find('img')
            if img and img.get('src'):
                href = c.get('href') if c.name == 'a' else None
                out.append(('image', {'src': fix_url(img['src']), 'alt': '' if img.get('alt') in (None, 'Image') else img['alt'], 'href': fix_url(href) if href else '', 'w': img.get('width'), 'h': img.get('height')}))
        elif 'x-anchor' in cls and c.name == 'a':
            lab = c.select_one('.x-anchor-text-primary')
            img = c.find('img')
            if lab and text(lab):
                out.append(('button', {'label': text(lab), 'href': fix_url(c.get('href', '#'))}))
            elif img:
                out.append(('image', {'src': fix_url(img['src']), 'alt': '', 'href': fix_url(c.get('href', ''))}))
        elif c.name == 'iframe' or 'x-video' in cls or 'x-frame' in cls or 'x-resp-embed' in cls:
            f = c if c.name == 'iframe' else c.find('iframe')
            v = c.find('video') if c.name != 'iframe' else None
            if f and f.get('src'): out.append(('embed', {'url': f['src']}))
            elif v:
                s = v.get('src') or (v.find('source') or {}).get('src')
                if s: out.append(('embed', {'url': fix_url(s)}))
        elif 'x-line' in cls or c.name == 'hr':
            out.append(('divider', {}))
        elif 'x-text' in cls or 'x-content' in cls:
            inner = c.select_one('.x-text-content-text') or c
            # iframes inside a text block become their own embeds
            frames = inner.find_all('iframe')
            for f in frames: f.extract()
            h = clean_rich(inner)
            if re.sub(r'<[^>]+>', '', h).strip() or '<img' in h: out.append(('rich', h))
            for f in frames:
                if f.get('src'): out.append(('embed', {'url': f['src']}))
        elif c.name in ('p', 'ul', 'ol', 'h2', 'h3', 'h4', 'table', 'blockquote'):
            h = clean_rich(c)
            if h: out.append(('rich', h))
        else:
            out.extend(elements(c))
    return out

# ---------- sections ----------
def sec_bg(sec, css):
    for c in sec.get('class') or []:
        if c.startswith('x-') or c.startswith('e'): continue
        for m in re.finditer(r'\.' + re.escape(c) + r'(?![\w-])[^{]*\{([^}]*)\}', css):
            for d in re.findall(r'background(?:-color)?:\s*([^;}]+)', m.group(1)):
                d = d.strip().lower()
                if d in BG: return BG[d]
    return 'default'

def content_blocks(els):
    blocks = []
    for kind, d in els:
        if kind == 'heading':
            lvl = {'h1': 'h2', 'h2': 'h2', 'h3': 'h3'}.get(d['level'], 'h4')
            blocks.append(node('heading', {'text': H.escape(d['text'], quote=False), 'level': lvl}, p='b'))
        elif kind == 'rich':
            blocks.append(node('paragraph', {'text': d, 'size': 'normal'}, p='b'))
        elif kind == 'image':
            blocks.append(node('image', {'image': {'src': d['src'], 'alt': d['alt']}, 'caption': '', 'ratio': 'auto'}, p='b'))
        elif kind == 'button':
            blocks.append(node('button', {'label': d['label'], 'href': d['href'], 'style': 'solid' if not blocks or blocks[-1]['type'] != 'button' else 'outline'}, p='b'))
        elif kind == 'quote':
            blocks.append(node('quote', {'text': H.escape(d['text'], quote=False), 'cite': d['cite']}, p='b'))
        elif kind == 'divider':
            blocks.append(node('divider', {'style': 'line', 'size': 'normal'}, p='b'))
    return blocks

def out_has_split(colels): return False

PROFILE = False
def convert_section(sec, css, first):
    bg = sec_bg(sec, css)
    rows = sec.select(':scope > .x-row, :scope > .x-container') or [sec]
    out = []
    parsed = []
    for row in rows:
        inner = row.select_one(':scope > .x-row-inner') or row
        cols = [c for c in inner.find_all(class_='x-col', recursive=False)] or [inner]
        parsed.append((cols, [elements(c) for c in cols]))
    # a heading on its own row, above a row of text beside a picture: the heading belongs to the text
    for i in range(len(parsed) - 1):
        cols, colels = parsed[i]
        ncols, nels = parsed[i + 1]
        flat = [e for ce in colels for e in ce]
        if len(flat) == 1 and flat[0][0] == 'heading' and len(ncols) == 2:
            for j in (0, 1):
                if len(nels[j]) == 1 and nels[j][0][0] == 'image' and nels[1 - j] and nels[1 - j][0][0] != 'heading':
                    nels[1 - j].insert(0, flat[0]); parsed[i] = (cols, [[] for _ in cols]); break
    for cols, colels in parsed:
        allels = [e for ce in colels for e in ce]
        if not allels: continue
        kinds = [k for k, _ in allels]
        # a page title on its own
        if first and not out and kinds == ['heading']:
            out.append(node('page-header', {"title": H.escape(allels[0][1]['text'], quote=False), "eyebrow": "", "intro": "", "align": "left", **SEC('muted', 'compact')}))
            continue
        # text beside one picture (and perhaps a quote under it)
        if len(cols) == 2 and not out_has_split(colels):
            done = False
            for img_i in (0, 1):
                ie, te = colels[img_i], colels[1 - img_i]
                imgs = [d for k, d in ie if k == 'image']; quotes = [d for k, d in ie if k == 'quote']
                if len(imgs) != 1 or len(imgs) + len(quotes) != len(ie) or not te: continue
                if not all(k in ('heading', 'rich', 'button', 'divider') for k, _ in te): continue
                title, body, btns = '', '', []
                for k, d in te:
                    if k == 'heading':
                        if not title and not body: title = d['text']
                        else: body += f"<h3>{H.escape(d['text'], quote=False)}</h3>"
                    elif k == 'rich':
                        if not title and not body:
                            m = re.match(r'\s*<h[234]>(.*?)</h[234]>', d, re.S)
                            if m: title = re.sub(r'<[^>]+>', '', m.group(1)).strip(); d = d[m.end():]
                        body += d
                    elif k == 'divider': body += '<hr>'
                    elif k == 'button': btns.append(node('button', {'label': d['label'], 'href': d['href'], 'style': 'solid' if not btns else 'outline'}, p='b'))
                img = imgs[0]
                try: w, h = float(img.get('w') or 0), float(img.get('h') or 0)
                except ValueError: w = h = 0
                ratio = 'tall' if h > w * 1.1 else 'square' if h > w * 0.85 else 'wide'
                if PROFILE:
                    m = re.match(r'\s*<p>([^<]{2,80})</p>', body)
                    role = ''
                    if m: role = H.unescape(m.group(1)).strip(); body = body[m.end():]
                    out.append(node('profile', {"title": H.escape(title, quote=False), "eyebrow": role, "text": body, "image": {"src": img['src'], "alt": img['alt'] or title}, "details": [], **SEC(bg)}, btns))
                else:
                    out.append(node('image-text', {"title": H.escape(title, quote=False), "eyebrow": "", "text": body, "image": {"src": img['src'], "alt": img['alt']},
                                                   "side": 'left' if img_i == 0 else 'right', "ratio": ratio, **SEC(bg)}, btns))
                if quotes:
                    out.append(node('content', {"width": "narrow", "align": "center", **SEC('muted')}, content_blocks([('quote', q) for q in quotes])))
                done = True
                break
            if done: continue
        # only pictures: a gallery
        if all(k == 'image' for k in kinds) and len(kinds) > 2:
            out.append(node('gallery', {"title": "", "eyebrow": "", "intro": "", "layout": "masonry", "columns": "3", "lightbox": True, **SEC(bg)},
                            [node('photo', {"image": {"src": d['src'], "alt": d['alt']}, "caption": ""}, p='g') for _, d in allels]))
            continue
        # everything else: content, broken around embeds and accordions
        buf = []
        def flush():
            if buf:
                out.append(node('content', {"width": "normal" if len(cols) > 1 else "narrow", "align": "left", **SEC(bg)}, content_blocks(buf)))
                buf.clear()
        for k, d in allels:
            if k == 'embed' and 'zoom.us' in d['url']:
                buf.append(('rich', f'<p><a href="{H.escape(d["url"])}">Watch the recording on Zoom</a></p>'))
            elif k == 'embed':
                flush(); out.append(node('embed', {"title": "", "eyebrow": "", "intro": "", "url": d['url'], "shape": 'tall' if 'calendar.google' in d['url'] else 'wide', "caption": "", **SEC(bg)}))
            elif k == 'faq':
                flush(); out.append(node('faq', {"title": "", "eyebrow": "", "intro": "", "layout": "stacked", **SEC(bg)},
                                             [node('faq-item', {"question": q, "answer": a}, p='q') for q, a in d]))
            else:
                buf.append((k, d))
        flush()
    return out

def convert_page(path, raw):
    s = BeautifulSoup(raw, 'lxml')
    css = '\n'.join(t.get_text() for t in s.find_all('style'))
    title = text(s.title).split(' | ')[0] if s.title else ''
    title = H.unescape(title)
    md = s.find('meta', attrs={'name': 'description'})
    desc = md['content'] if md and md.get('content') else ''
    main = s.select_one('#x-main .cs-content') or s.select_one('#x-main .entry-content') or s.select_one('#x-main')
    secs = main.find_all(class_='x-section', recursive=False) or [main]
    sections = []
    for sec in secs:
        sections += convert_section(sec, css, first=not sections)
    if not sections or sections[0]['type'] not in ('page-header', 'profile'):
        sections.insert(0, node('page-header', {"title": H.escape(title, quote=False), "eyebrow": "", "intro": "", "align": "left", **SEC('muted', 'compact')}))
    # drop a repeated title: page header "X" followed by a content block starting with heading "X"
    norm = lambda t: re.sub(r'[^a-z0-9]', '', H.unescape(re.sub(r'<[^>]+>', '', t or '')).lower())
    if len(sections) > 1 and sections[0]['type'] == 'page-header' and sections[1]['type'] == 'content' and sections[1]['blocks']:
        b = sections[1]['blocks'][0]
        t = b['settings'].get('text', '') if b['type'] in ('heading', 'paragraph') else ''
        if b['type'] == 'heading' and norm(t) == norm(sections[0]['settings']['title']):
            sections[1]['blocks'].pop(0)
        elif b['type'] == 'paragraph':
            m = re.match(r'\s*<h2>(.*?)</h2>', t, re.S)
            if m and norm(m.group(1)) == norm(sections[0]['settings']['title']):
                b['settings']['text'] = t[m.end():].strip()
                if not b['settings']['text']: sections[1]['blocks'].pop(0)
        if not sections[1]['blocks']: sections.pop(1)
    # runs of untitled picture-and-text rows (sponsor logos and the like) become one grid of cards
    merged = []
    for sec in sections:
        st = sec['settings']
        if sec['type'] == 'image-text' and not st['title'] and not sec.get('blocks'):
            card = node('card', {"title": "", "text": st['text'], "image": st['image'], "href": ""}, p='k')
            if merged and merged[-1]['type'] == 'cards' and merged[-1]['settings'].get('anchor') == 'logos':
                merged[-1]['blocks'].append(card); continue
            merged.append(node('cards', {"title": "", "eyebrow": "", "intro": "", "columns": "3", "style": "image", **SEC(st['background'], 'normal', 'logos')}, [card]))
        else:
            merged.append(sec)
    for sec in merged:
        if sec['type'] == 'cards' and len(sec['blocks']) == 1:
            c = sec['blocks'][0]['settings']
            sec.update(node('image-text', {"title": "", "eyebrow": "", "text": c['text'], "image": c['image'], "side": "left", "ratio": "wide", **SEC(sec['settings']['background'])}, []))
    sections = merged
    # consecutive content sections with the same background join up
    joined = []
    for sec in sections:
        if joined and sec['type'] == 'content' and joined[-1]['type'] == 'content' and sec['settings']['background'] == joined[-1]['settings']['background']:
            joined[-1]['blocks'] += sec['blocks']
        else:
            joined.append(sec)
    return {"title": title, "description": desc, "layout": {"announcement": False}, "sections": joined}

pages = json.load(open(f'{src}/pages1.json')) + json.load(open(f'{src}/pages2.json')) + json.load(open(f'{src}/posts.json'))
written = []
for p in pages:
    path = p['link'].replace('https://pep4u.org', '')
    if path in SKIP: continue
    f = 'home' if path == '/' else path.strip('/').replace('/', '__')
    raw = open(f'{src}/html/{f}.html').read()
    PROFILE = path.startswith('/exercise/therapists-trainers/') and path != '/exercise/therapists-trainers/' or path in ('/sara/', '/kerry-pickering/')
    page = convert_page(path, raw)
    out = 'index' if path == '/' else path.strip('/')
    dest = f'{repo}/src/content/pages/{out}.json'
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'w').write(json.dumps(page, indent=2, ensure_ascii=False) + '\n')
    written.append((path, len(page['sections'])))

red = ['# Old WordPress addresses: placeholder, test and empty pages, sent to the nearest real page']
for k, v in SKIP.items():
    red.append(f'{k} {v} 301'); red.append(f'{k.rstrip("/")} {v} 301')
open(f'{repo}/public/_redirects', 'w').write('\n'.join(red) + '\n')
open(f'{src}/uploads.txt', 'w').write('\n'.join(sorted(uploads)) + '\n')
for w in sorted(written): print(*w)
print(len(written), 'pages;', len(uploads), 'uploads')
