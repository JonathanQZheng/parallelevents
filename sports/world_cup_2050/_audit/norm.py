import unicodedata,re
ALIAS={'canadian':'canada','czechia':'czech republic','korea republic':'south korea','usa':'united states','turkiye':'turkey',"cote d ivoire":'ivory coast'}
def strip(s): s=unicodedata.normalize('NFKD',s); return ''.join(c for c in s if not unicodedata.combining(c)).lower()
def tn(s):
    s=strip(s); s=re.sub(r'\b([a-z])\.(?=[a-z]\.)',r'\1',s); s=re.sub(r'\b([a-z])\.',r'\1',s); s=re.sub(r"[.\-'()]",' ',s)
    s=re.sub(r'\s+',' ',s).strip()
    if 'national' in s and not re.search(r'under|\bu ?\d\d|women|olympic|youth|\bb team',s):
        c=re.split(r'\s(men s|men|national)\b',s)[0].strip()
        return ALIAS.get(c,c)+' [NT]'
    s=re.sub(r'\b(fc|f c|cf|afc|sc|ac|club|football|futbol|de|the)\b',' ',s); return re.sub(r'\s+',' ',s).strip()
def cn(s): return re.sub(r'\s+',' ',re.sub(r"[.\-']",' ',strip(s))).strip()
