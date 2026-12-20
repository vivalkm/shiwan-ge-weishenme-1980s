"""Check generated HTML against source-derived data, ignoring only ruby pinyin."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class ArticleHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.titles, self.bodies, self.authors, self.links = [], [], [], []
        self.body_depth = 0
        self.in_p = self.in_title = self.in_rt = self.in_author = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'div':
            if self.body_depth:
                self.body_depth += 1
            elif attrs.get('class') == 'body':
                self.body_depth = 1
                self.bodies.append([])
                self.authors.append('')
            if self.body_depth and attrs.get('class') == 'author':
                self.in_author = True
        if tag in ('p', 'pre', 'h3') and self.body_depth:
            self.in_p = True
            self.bodies[-1].append('')
        if tag == 'h1':
            self.in_title = True
            self.titles.append('')
        if tag == 'rt':
            self.in_rt = True
        for name in ('src', 'href'):
            if attrs.get(name):
                self.links.append(attrs[name])

    def handle_endtag(self, tag):
        if tag in ('p', 'pre', 'h3'):
            self.in_p = False
        if tag == 'h1':
            self.in_title = False
        if tag == 'rt':
            self.in_rt = False
        if tag == 'div' and self.body_depth:
            self.body_depth -= 1
            self.in_author = False

    def handle_data(self, data):
        if self.in_rt:
            return
        if self.in_title:
            self.titles[-1] += data
        if self.in_p and self.body_depth:
            self.bodies[-1][-1] += data
        if self.in_author:
            self.authors[-1] += data


def check_html(app, outputs):
    app = Path(app)
    total = 0
    for rel, (_, volume) in outputs.items():
        if not rel.startswith('vols/'):
            continue
        vid = Path(rel).stem
        arts = volume['articles']
        for article in arts:
            path = app / 'export' / vid / f'{article["n"]:03d}.html'
            parser = ArticleHTML()
            parser.feed(path.read_text(encoding='utf-8'))
            if parser.titles != [article['title']] or parser.bodies != [article['paras']]:
                raise ValueError(f'HTML text differs from editable source: {path}')
            author = '（' + article['author'] + '）' if article['author'] else ''
            if parser.authors != [author]:
                raise ValueError(f'HTML author differs: {path}')
            for link in parser.links:
                parsed = urlsplit(link)
                if parsed.scheme or parsed.netloc or not parsed.path:
                    continue
                target = path.parent / unquote(parsed.path)
                if not target.is_file():
                    raise ValueError(f'Broken HTML reference: {path}: {link}')
            total += 1
        book = app / 'export/books' / f'{vid}.html'
        parser = ArticleHTML()
        parser.feed(book.read_text(encoding='utf-8'))
        if parser.bodies != [a['paras'] for a in arts] or parser.titles[1:] != [a['title'] for a in arts]:
            raise ValueError(f'Book HTML text differs: {book}')
        if not (app / 'export' / vid / 'index.html').is_file():
            raise ValueError(f'Missing volume directory: {vid}')
    for name in ('index.html', 'books/index.html'):
        if not (app / 'export' / name).is_file():
            raise ValueError(f'Missing export directory: {name}')
    print(f'HTML text/reference checks passed: {total} articles and 14 volume books')
