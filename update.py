"""HimiReZ Guide Codex auto-updater.

Runs on GitHub Actions every few hours. Reads the channel's public YouTube feed,
finds new character guide videos (builds, kits, rotations), matches them to a
character on the site, and writes guides.json. The site reads it on every visit.
Guides for characters not on the site yet are listed under "_unmatched".
"""
import json, re, sys, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path

CHANNEL_ID = "UCwvyGajAXkqIOfiWX5CAGrg"  # HimiReZ
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
HERE = Path(__file__).parent
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}

GUIDE = r'guide|build|\bkit\b|how to (use|play|build)|rotation|explain|best (weapons?|artifacts?|teams?)|in \d+ ?min|teams? comp'
NOT_GUIDE = r'\bpull(ed|s|ing)?\b|\bwish|summon|should you|pull or skip|who should|abyss|theat(re|er)|stygian'
# extra spellings people use for some characters (site name -> other names)
ALIASES = {
    'Kaedehara Kazuha': ['kazuha', 'kazhua'], 'Raiden Shogun': ['raiden', 'shogun'], 'Itto': ['itto', 'arataki'],
    'Wriothesley': ['wrio', 'wriothesly', 'wriothesley'], 'Lan Yan': ['lanyan', 'lan yan'], 'Yae Miko': ['yae'],
    'Mizuki': ['mizuki'], 'Alhaitham': ['alhaitham', 'alhaitam'], 'Tsaritsa': ['tsaritsa', 'anastasya'],
    'Varesa': ['varesa', 'veresa'], 'Wanderer': ['wanderer', 'scaramouche', 'scara'],
}


def read_feed(path=None):
    if path:
        return Path(path).read_text(encoding='utf-8')
    req = urllib.request.Request(FEED, headers={'User-Agent': 'Mozilla/5.0 (codex-updater)'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode('utf-8')


def clean(t):
    t = re.sub(r'\s*#\S+', '', t)
    t = re.sub(r'\s*[-|]\s*Genshi?m? Impact Shorts?\s*', '', t, flags=re.I)
    t = re.sub(r'^\[\s*hindi\s*\]\s*', '', t, flags=re.I)
    return t.strip(' |-–')


def main():
    xml = read_feed(sys.argv[1] if len(sys.argv) > 1 else None)
    root = ET.fromstring(xml)
    page = (HERE / 'index.html').read_text(encoding='utf-8')
    names = re.findall(r'"n":"([^"]+)"', page)
    base_ids = set(re.findall(r'"id":"([\w-]{11})"', page))
    keys = {n: [n.lower()] + ALIASES.get(n, []) for n in names}

    out_path = HERE / 'guides.json'
    data = json.loads(out_path.read_text(encoding='utf-8')) if out_path.exists() else {}
    unmatched = {u['id']: u for u in data.pop('_unmatched', [])}

    for e in root.findall('a:entry', NS):
        vid = e.findtext('yt:videoId', namespaces=NS)
        raw = e.findtext('a:title', namespaces=NS) or ''
        link = e.find('a:link', NS).get('href') if e.find('a:link', NS) is not None else ''
        tl = raw.lower()
        if not vid or vid in base_ids or not re.search(GUIDE, tl) or re.search(NOT_GUIDE, tl):
            continue
        item = {'id': vid, 't': clean(raw), 'p': e.findtext('a:published', namespaces=NS)}
        kind = 'S' if '/shorts/' in link else 'L'
        hits = [n for n, ks in keys.items() if any(re.search(r'\b' + re.escape(k) + r'\b', tl) for k in ks)]
        if not hits:
            unmatched[vid] = item
            continue
        unmatched.pop(vid, None)
        for n in hits:
            lst = data.setdefault(n, {'L': [], 'S': []})[kind]
            if all(x['id'] != vid for x in lst):
                lst.append(item)
                lst.sort(key=lambda x: x['p'] or '', reverse=True)

    if unmatched:
        data['_unmatched'] = sorted(unmatched.values(), key=lambda x: x['p'] or '', reverse=True)
    text = json.dumps(data, ensure_ascii=False, indent=1) + '\n'
    if not out_path.exists() or out_path.read_text(encoding='utf-8') != text:
        out_path.write_text(text, encoding='utf-8')
        print('guides.json updated')
    else:
        print('No changes')


if __name__ == '__main__':
    main()
