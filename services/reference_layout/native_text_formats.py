"""Answer-free script and task-shape facts from source text, not source answers."""
import re
from .native_printed_labels import MAIN,SUB,CHINESE_MAIN

PINYIN=r'[a-züāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜêńňǹḿ]+'
HEADERS=[('match_words_header',r'汉字找朋友.*连.*词语'),('match_pinyin_header',r'拼一拼.*音节.*汉字.*连'),
         ('write_hanzi_header',r'读拼音.*田字格.*写(?:汉)?字'),('copy_pinyin_header',r'拼音书写.*写到四线格')]


def source_text_format(text):
    original=text.strip()
    for kind,pattern in HEADERS:
        if re.search(pattern,original):return {'kind':kind}
    for pattern in (MAIN,SUB):
        match=pattern.match(text)
        if match:text=text[match.end():];break
    text=text.strip()
    if re.fullmatch(r'[\u4e00-\u9fff]',text):return {'kind':'single_hanzi'}
    if re.fullmatch(PINYIN,text):return {'kind':'pinyin_token'}
    words=text.split()
    if 2<=len(words)<=12 and all(re.fullmatch(PINYIN,w) for w in words):
        return {'kind':'pinyin_sequence','count':len(words)}
    return None


def validate_format(value):
    kinds={k for k,_ in HEADERS}|{'single_hanzi','pinyin_token','pinyin_sequence'}
    if not isinstance(value,dict) or value.get('kind') not in kinds:raise ValueError('NATIVE_TEXT_FORMAT_INVALID')
    expected={'kind','count'} if value['kind']=='pinyin_sequence' else {'kind'}
    if set(value)!=expected or ('count' in value and (type(value['count']) is not int or not 2<=value['count']<=12)):
        raise ValueError('NATIVE_TEXT_FORMAT_INVALID')
    return dict(value)


def matches_format(text,format,numbering=None):
    value=validate_format(format)
    if not isinstance(text,str):return False
    if numbering:
        from .native_numbering_roles import check_generated_numbering
        try:text=check_generated_numbering(text,numbering)
        except ValueError:return False
    text=text.strip();kind=value['kind']
    if kind=='single_hanzi':return bool(re.fullmatch(r'[\u4e00-\u9fff]',text))
    if kind=='pinyin_token':return bool(re.fullmatch(PINYIN,text))
    if kind=='pinyin_sequence':return len(text.split())==value['count'] and all(re.fullmatch(PINYIN,s) for s in text.split())
    return {'match_words_header':lambda:'连' in text and ('字' in text or '词' in text),
        'match_pinyin_header':lambda:'连' in text and ('音节' in text or '拼音' in text),
        'write_hanzi_header':lambda:'拼音' in text and '字' in text and ('写' in text or '填' in text),
        'copy_pinyin_header':lambda:('拼音' in text or '字母' in text) and ('写' in text or '抄' in text)}[kind]()
