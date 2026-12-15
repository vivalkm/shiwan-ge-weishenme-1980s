"""Render explicit source blocks without changing their text or trusting markup."""
from html import escape


def render(article, rich, img_prefix):
    blocks = article.get('blocks') or [{'kind': 'paragraph', 'text': t} for t in article['paras']]
    result = []
    for i, block in enumerate(blocks):
        kind, text = block['kind'], block['text']
        if block.get('asset'):
            result.append('<p class="body-structured-asset"><img aria-hidden="true" alt="" src="' +
                          escape(img_prefix + block['asset'], quote=True) + '"><span class="sr-only">' +
                          escape(text) + '</span></p>')
        elif kind in ('equation', 'table'):
            result.append('<pre class="body-structured">' + escape(text) + '</pre>')
        else:
            tag = 'h3' if kind == 'heading' else 'p'
            result.append('<' + tag + '>' + rich(text, article['py'][i]) + '</' + tag + '>')
    return '\n'.join(result)
