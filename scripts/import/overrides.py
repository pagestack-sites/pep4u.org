# Hand-made changes on top of convert.py's output. Run after it: python3 overrides.py <site repo>
import json, sys
repo = sys.argv[1]
def load(p): return json.load(open(f'{repo}/src/content/pages/{p}.json'))
def save(p, d): open(f'{repo}/src/content/pages/{p}.json', 'w').write(json.dumps(d, indent=2, ensure_ascii=False) + '\n')
SEC = lambda bg='default', pad='normal': {"background": bg, "padding": pad, "anchor": ""}

# ---- Home: no page title (the old home has none); the gala as text beside its picture, with the totals
home = load('index')
home['sections'] = [s for s in home['sections'] if s['type'] != 'page-header']
for i, s in enumerate(home['sections']):
    if s['type'] == 'content' and any('Gala' in b['settings'].get('text', '') for b in s['blocks'] if b['type'] == 'heading'):
        home['sections'][i:i + 1] = [
            {"id": "gala", "type": "image-text", "settings": {
                "title": "Thank You for Making Our 12th Anniversary Gala Unforgettable!", "eyebrow": "",
                "text": "<p>On November 7, our community filled the room to celebrate twelve years of PEP4U, and you made it a night we will never forget. Thanks to our guests, sponsors, donors, and volunteers, the Gala raised <strong>$75,000 net</strong>, bringing us closer to our goal of $110,000.</p><p>We are also grateful to Dennis Kuhl, Chairman of Angels Baseball, for joining us as our guest speaker.</p><p>We are not quite there yet, and gifts to this year's Gala still count. Every dollar helps keep our classes free for everyone living with Parkinson's.</p><ul><li><a href=\"/donate/donate-2/our-sponsors/\">View Sponsors</a></li><li><a href=\"/thankyou/\">See Our Donors and Volunteers</a></li><li><a href=\"/2026-gala-gallery/\">Check out photos from the Gala</a></li></ul>",
                "image": {"src": "/wp-content/uploads/2026/07/2026-Gala-feautred-image-homepage.png", "alt": "PEP4U 12th Anniversary Gala, Saturday 7 November 2026, 5:00 PM"},
                "side": "right", "ratio": "wide", **SEC()},
             "blocks": [{"id": "gala-b", "type": "button", "settings": {"label": "Make a Gala Donation", "href": "https://pep4u-gala-2026.raiselysite.com/donate", "style": "solid"}}]},
            {"id": "gala-totals", "type": "stats", "settings": {"title": "", "eyebrow": "", "intro": "", **SEC('default', 'compact')},
             "blocks": [{"id": "gala-t1", "type": "stat", "settings": {"value": "$75,000", "label": "raised, net"}},
                        {"id": "gala-t2", "type": "stat", "settings": {"value": "$110,000", "label": "Goal"}}]},
        ]
        break
for s in home['sections']:
    if s['type'] == 'content' and any(b['type'] == 'quote' for b in s['blocks']):
        s['settings'].update({"align": "center", "background": "muted"})
save('index', home)
print('home:', [s['type'] for s in home['sections']])

# ---- Contact: the old page shows a broken form shortcode; a real form takes its place
c = load('contact')
for s in c['sections']:
    for b in s.get('blocks', []):
        if b['type'] == 'paragraph' and '[wpforms' in b['settings']['text']:
            s['blocks'].remove(b); break
c['sections'] = [s for s in c['sections'] if '[wpforms' not in s['settings'].get('text', '') and (s['type'] != 'content' or s['blocks'])]
def field(i, label, kind, required=False, width='full'):
    return {"id": f"cf{i}", "type": "form-field", "settings": {"label": label, "kind": kind, "required": required, "options": [], "placeholder": "", "help": "", "width": width}}
form = {"id": "contact-form", "type": "form", "settings": {"title": "Send us a message", "eyebrow": "", "intro": "<p>Or call <a href=\"tel:+19492643341\">949-264-3341</a>, or email <a href=\"mailto:info@pep4u.org\">info@pep4u.org</a>.</p>",
        "formName": "Contact form", "button": "Send", "success": "<p>Thank you. We have your message and will be in touch.</p>", "notice": "", "next": "/thanks/", "layout": "side", **SEC()},
        "blocks": [field(1, 'Name', 'text', True, 'half'), field(2, 'Email', 'email', True, 'half'), field(3, 'Phone', 'phone'), field(4, 'Message', 'textarea', True)]}
c['sections'].insert(1, form)
save('contact', c)
print('contact:', [s['type'] for s in c['sections']])
