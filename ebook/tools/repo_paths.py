"""Translate durable source pointers at filesystem boundaries.

Stable article IDs and scan-evidence records retain their original values.
"""
import re

APP = 'ebook'
VOLUMES = {
    '动物': 'animals', '化学': 'chemistry', '医学': 'medicine',
    '地学': 'earth-science', '天文': 'astronomy', '数学': 'mathematics',
    '植物': 'plants', '气象': 'meteorology', '物理': 'physics',
}
ALIASES = {'电子版': APP, '《十万个为什么》': 'swhy-', **VOLUMES}
LEGACY = {value: key for key, value in ALIASES.items()}
_PHYSICAL = re.compile('|'.join(map(re.escape, ALIASES)))
_LOGICAL = re.compile(r'^ebook(?=/|$)|(?:' + '|'.join(map(re.escape, VOLUMES.values())) + r')(?=_[12](?:\b|_))|swhy-(?=(?:' + '|'.join(map(re.escape, VOLUMES.values())) + r')_[12]\.pdf$)')


def physical(pointer):
    return _PHYSICAL.sub(lambda match: ALIASES[match[0]], str(pointer))


def logical(pointer):
    return _LOGICAL.sub(lambda match: LEGACY[match[0]], str(pointer))
