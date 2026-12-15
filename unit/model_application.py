from pathlib import Path
from openpyxl import Workbook
import re
from docx import Document
MODEL_PATH = "ILMembraneBERT/"
MIN_SCORE = 0.3
MAX_LENGTH = 512
RAW_NER_PATH = None


def extract_paragraphs_from_docx(docx_path):
    doc = Document(docx_path)
    return [p.text.strip() for p in doc.paragraphs if p.text.strip()]


def filter_entities_by_score(entities, min_score=0.3):
    return [e for e in entities if e.get("score", 0) >= min_score]



def _metric_from_label(label):
    label = label.lower()
    if "separation_efficiency" in label:
        return "Separation efficiency"
    if "separation_factor" in label:
        return "Separation factor"
    if "rejection" in label:
        return "Rejection"
    if "permeance" in label:
        return "Permeance"
    if "flux" in label:
        return "Flux"
    return ""


METRICS = {'flux','permeance','rejection','separation_efficiency','separation_factor'}
BOUNDARY = re.compile(r'\b(?:while|whereas|but|versus|compared\s+(?:with|to)|in\s+compar(?:-\s*)?ison\s+(?:to|with))\b|;',re.I)

def normalize(text, entities):
    result=[]
    for e in sorted(entities,key=lambda x:int(x['start'])):
        tag=str(e.get('entity_group') or e.get('entity') or e.get('label','')).lower()
        if tag=='o': continue
        kind=re.sub('^[bi]-','',tag)
        if not kind or kind.startswith('label_'): raise ValueError('Provide named NER labels, not numeric IDs')
        a,b=int(e['start']),int(e['end'])
        if not 0<=a<b<=len(text): raise ValueError('Invalid offsets: '+str(e))
        if result and (kind,a,b)==result[-1]: continue
        if result and a<result[-1][2]: raise ValueError('Overlapping spans: '+str(e))
        if tag.startswith('i-') and result and result[-1][0]==kind and not text[result[-1][2]:a].strip():
            result[-1]=(kind,result[-1][1],b)
        else: result.append((kind,a,b))
    return result

def match_entities(text,entities,sentence_id=''):
    spans=normalize(text,entities)
    def word(x): return text[x[1]:x[2]] if x else ''
    def unique(xs): return list({word(x):x for x in xs}.values())
    def only(xs):
        u=unique(xs)
        return u[0] if len(u)==1 else None
    def between(x,y): return text[x[2]:y[1]].lower()
    def select(k): return [x for x in spans if x[0]==k]
    ms=select('membrane_name')
    cs=select('separation_component')
    cuts=[0]+[m.end() for m in BOUNDARY.finditer(text) if not any(x[1]<=m.start()<x[2] for x in spans)]+[len(text)]
    out=[]
    for v in spans:
        k,a,b=v
        if k not in METRICS or not re.search(r"\d",word(v)): continue
        left=max(i for i in cuts if i<=a);right=min(i for i in cuts if i>a)
        def local(xs):return [x for x in xs if left<=x[1]<right]
        M=local(ms);C=local(cs);V=local(select(k));i=V.index(v)
        S=local(select('separation_system'))
        if k=='separation_factor' and S: C=S
        if not C: C=S
        clause=text[left:right].lower()
        ordered=bool(re.search(r'respec(?:-\s*)?tively',clause))
        m=only(M);c=only(C);notes=[];rules=[]
        if m: rules.append('single membrane in clause')
        if c: rules.append('single target in clause')
        def follows(x,y):
            return y[1]>=x[2] and bool(re.fullmatch(r'\s*%?\s*\(?\s*(?:for|of|by|achieved by)\s+(?:the\s+)?',between(x,y)))
        # Disambiguate repeated lists and ranges before assigning the closest explicit complement.
        if len(M)>1 and len(M)==len(V) and (ordered or all(x<y for x,y in zip([z[1] for z in M],[z[1] for z in V]))):
            m=M[i];rules.append('parallel membranes')
            if not ordered and max(x[1] for x in M)<V[0][1]:notes.append('order inferred')
        if len(C)>1 and len(C)==len(V) and ordered:
            c=C[i];rules.append('parallel targets')
        if len(M)>1 and len(C)>1 and len(M)*len(C)==len(V) and ordered and len(unique(M))==len(M) and len(unique(C))==len(C):
            if M[-1][1]<C[0][1] and C[-1][1]<V[0][1]:
                m,c=M[i//len(C)],C[i%len(C)]
                rules.append('membrane-major matrix');notes.append('verify matrix order')
            elif C[-1][1]<M[0][1] and M[-1][1]<V[0][1]:
                m,c=M[i%len(M)],C[i//len(M)]
                rules.append('target-major matrix');notes.append('verify matrix order')
        if len(M)>1 and len(V)==2*len(M) and 'from' in clause and ' to ' in clause:
            if M[-1][1]<V[0][1] and ordered:
                m=M[i%len(M)];rules.append('two ordered conditions')
            elif all(V[2*j+1][2]<=x[1] and (j==len(M)-1 or x[2]<=V[2*j+2][1]) for j,x in enumerate(M)):
                m=M[i//2];rules.append('range per membrane')
        # Never give the last value the first target in "x and y for A and B".
        def direct(xs):
            for j,x in enumerate(xs):
                if follows(v,x):
                    if j+1<len(xs) and re.fullmatch(r'[\s,]*(?:and\s+)?',between(x,xs[j+1])):return None
                    return x
        dm,dc=direct(M),direct(C)
        if dm:m=dm;rules.append('explicit membrane')
        if dc:c=dc;rules.append('explicit target')
        # A target list can be shared across comparative clauses.
        if not C and len(cs)==len(V)>1 and len(unique(cs))==len(cs) and cs[-1][1]<left and 'respectively' in text[:left].lower():
            c=cs[i];rules.append('shared target list');notes.append('verify shared targets')
        if not M and only(ms):notes.append('membrane outside clause')
        if not dc and any(local(select(t)) for t in ('flux','permeance')) and local(select('rejection')):
            water=[x for x in C if re.fullmatch(r'(?:pure\s+)?water',word(x),re.I)]
            solute=[x for x in C if x not in water]
            if k in ('flux','permeance'):
                if only(water): c=only(water);rules.append('water transport')
                elif c and re.match(r'\s*[- ]?\s*(?:rejection|retention)',text[c[2]:],re.I):
                    c=None;notes.append('target applies to rejection')
            elif k=='rejection' and only(solute):c=only(solute);rules.append('solute rejection')
        if not m and len(ms)==len(select(k))>1 and 'respectively' in text.lower() and not M:
            m=ms[select(k).index(v)]; notes.append('shared membrane list')
        if len(M)>1 and len(V)==len(M) and not ordered and not dm:
            m=M[i];notes.append('inferred parallel order')
        if not c and not C and only(cs) and k=='rejection':
            c=only(cs);notes.append('shared target')
        if len(M)>1 and len(V)==2*len(unique(M)) and ' to ' in clause:
            after=[x for x in M if x[1]>V[0][1]]
            if len(after)==len(V)//2 and all(V[2*j+1][2]<=x[1] and (j==len(after)-1 or x[2]<=V[2*j+2][1]) for j,x in enumerate(after)):
                m=after[i//2];rules.append('paired ranges')
        if len(M)>1 and not dm and not ordered and 'range per membrane' not in rules:
            notes.append('check membrane order')
        if ordered and len(M)>1 and len(M)!=len(V) and not m:
            notes.append('check missing entities')
        if len(V)>1 and len(M)>len(V) and (ordered or 'membrane' in clause):
            before=[x for x in M if x[2]<=V[0][1]]
            after=[x for x in M if x[1]>=V[-1][2]]
            if len(after)==len(V):m=after[i]
            elif len(before)>=len(V) and ordered:m=before[-len(V)+i]
        if len(M)>1 and ordered and len(V)==len(M)+1 and V[0][2]<V[1][1] and '(' in between(V[0],V[1]) and i:
            m=M[i-1]
        if len(M)>1 and len(M)==len(V) and ordered:m=M[i]
        if len(M)>1 and len(V)==len(M)*2 and M[0][1]>V[-1][2] and 'from' in clause and ' to ' in clause:
            m=M[i%len(M)]
        if len(M)>1 and len(V)==len(M)*2 and all(V[2*j+1][2]<=x[1] and (j==len(M)-1 or x[2]<=V[2*j+2][1]) for j,x in enumerate(M)):
            m=M[i//2]
        if len(M)>1 and len(C)>1 and len(M)*len(C)==len(V):
            size=len(C)
            if all(x[1]<V[j*size][1] and (not j or x[1]>V[j*size-1][2]) for j,x in enumerate(M)) or all(x[1]>V[(j+1)*size-1][1] and (j==len(M)-1 or x[1]<V[(j+1)*size][1]) for j,x in enumerate(M)):
                m=M[i//size];c=C[i%size]
        if len(M)==2 and len(V)==4 and not m and 'from' in clause and ' to ' in clause:
            m=M[i%2]
        if len(M)>1 and len(V)%len(M)==0 and all(x[1]>V[-1][1] for x in M) and ordered:
            if len(C)>1 and C[0][1]<V[0][1]<C[-1][1]:
                m=M[i%len(M)]
        if not dm and not m:
            near=[x for x in M if x[1]>b and re.fullmatch(r'\s*(?:for|of)?\s*\(\s*',between(v,x))]
            if near:m=near[0]
        if k in ('rejection','separation_efficiency'):
            lead=[x for x in C if re.match(r'\s+(?:rejection|retention|removal)',text[x[2]:],re.I)]
            if not dc and not c and only(lead):c=only(lead)
            if not c and len(cs)>1 and len(V)==len(cs) and ordered:c=cs[i]
        if k in ('flux','permeance'):
            wat=[x for x in cs if re.fullmatch(r'(?:pure )?water|synthetic wastewater',word(x),re.I)]
            if not dc and only(wat) and not c:c=only(wat)
            if c and not dc and re.match(r'\s*(?:rejection|retention)',text[c[2]:],re.I) and not re.search(r'water',word(c),re.I):c=None
        if k=='separation_factor' and not c and len(S)==len(V):c=S[i]
        if not C and cs and len(M)>1 and len(V)==len(cs)*len(M) and max(x[1] for x in cs)<left and 'respectively' in text[:left].lower():
            c=cs[i%len(cs)];m=M[i//len(cs)]
        if len(C)>1 and not dc and C[0][1]<V[0][1] and C[-1][1]>V[0][1]:
            preceding=[x for x in C if x[2]<=a]
            if preceding and not c:c=preceding[-1]
        if k=='rejection' and not c and only(cs):c=only(cs)
        if not c and k in ('flux','permeance') and len(C)>1 and not dc:
            water=[x for x in C if re.match(r'^\s*(?:flux|permeance)',text[x[2]:],re.I)]
            if only(water):c=only(water)
        if not c and k=='rejection' and len(C)==len(V) and all(x[1]>v0[2] and (j==len(V)-1 or x[1]<V[j+1][1]) for j,(x,v0) in enumerate(zip(C,V))):c=C[i]
        if k=='separation_factor' and len(S)==len(V) and len(M)>1 and len(V)%len(M)==0 and not ordered:
            if all(x[1]<V[j*(len(V)//len(M))][1] for j,x in enumerate(M)):
                m=M[i//(len(V)//len(M))];c=S[i]
        if len(M)>1 and len(V)==len(M)*2 and 'from' in clause and ' to ' in clause and M[-1][1]<V[0][1]:
            m=M[i%len(M)]
        if not C and len(cs)==len(V)>1 and cs[-1][1]<left and ordered:
            c=cs[i]
        if k in ('flux','permeance') and not dc and select('rejection'):
            if c and (re.match(r'\s+(?:rejection|concentration)',text[c[2]:],re.I) or re.search(r'rejection of\s*$',text[:c[1]],re.I)):
                c=None
        if k=='rejection' and not dc:
            explicit=[x for x in C if re.search(r'(?:rejections?|retention) (?:of|to)\s*$',text[:x[1]],re.I)]
            if not c and only(explicit):c=only(explicit)
        if not m and len(M)==len(V)+1 and len(V)>1 and ordered and M[-1][1]<V[0][1]:
            m=M[i+1]
        if len(M)>=2 and len(V)>1 and len(M)==len(V) and len(C)==len(V) and len(unique(C))==len(C) and C[-1][1]<V[0][1] and ordered:
            c=C[i]
        if len(M)>1 and len(V)>=len(M) and ordered and 'respectively' in clause:
            first_end=left+clause.index('respectively')
            first_values=[q for q in V if q[1]<first_end]
            if len(first_values)==len(M) and v in first_values:m=M[i]
        if k in ('flux','permeance') and len(M)>1:
            post=[q for q in M if q[1]>=b and re.fullmatch(r'\s*(?:[Llgk][^,;()]{0,32})?\s+of\s+',between(v,q))]
            if post:m=post[0]
        if k=='rejection' and len(V)==1 and len(M)>1 and re.search(r'\brejection of\s+\S+,\s*followed by',text[b:right]):
            prev=[q for q in M if q[2]<=a]
            if prev:m=prev[-1]
        if len(M)==2 and len(V)==2 and text[:left].rstrip().endswith(('compared with','compared to')) and 'from' in clause and ' to ' in clause:
            m=M[i]
        if len(M)>2 and len(V)>1 and len(M)==len(V)+2 and ordered:
            subcodes=[q for q in M if re.fullmatch(r'[A-Z]+\d+',word(q))]
            if len(subcodes)==len(V):m=subcodes[i]
        if k=='rejection' and not c and not C and len(cs)>1:
            targets=[q for q in cs if re.match(r'\s*rejection',text[q[2]:],re.I)]
            if only(targets):c=only(targets)
        if k=='rejection' and len(M)>1 and len(V)%len(M)==0 and M[0][1]>V[-1][1] and len(C)>1:
            prior=[x for x in C if x[2]<=a]
            if prior and C[0][1]<V[0][1]<C[-1][1]:
                m=M[i%len(M)];c=prior[-1]
        if k=='rejection' and len(V)>1 and ordered:
            suffix=[x for x in M if x[1]>V[-1][1]]
            if len(suffix)==len(V)+1 and 'filled' in between(suffix[-2],suffix[-1]):m=suffix[i]
        unit=None
        if k in ('flux','permeance'):
            units=local(select(k+'_unit'))
            unit=next((x for x in units if x[1]>=b and not between(v,x).strip()),None)
            if not unit and len(V)>1 and units:
                shared=next((q for q in units if q[1]>=b and not re.search(r'[;.]\\s+[A-Z][a-z]+\\s',text[b:q[1]])),None)
                if shared and len({re.sub(r'\\s','',word(q)) for q in units})==1:unit=shared
            if not unit and only(units) and len(V)>1 and units[-1][1]>=V[-1][2]:
                unit=units[-1];rules.append('shared unit');notes.append('verify shared unit')
            if not unit:notes.append('missing unit')
        if not m:notes.append('unresolved membrane')
        if not c:notes.append('unresolved target')
        val=word(v)
        if k in ('rejection','separation_efficiency') and '%' not in val and '%' in word(V[-1]) and (all('%' not in word(q) for q in V[:-1]) or (i+1<len(V) and '%' in word(V[i+1]) and between(v,V[i+1]).strip() in ('and',','))):
            val+='%';notes.append('shared percent')
        if k in ('rejection','separation_efficiency') and '%' not in val and re.match(r'\s*%',text[b:]):val+='%'
        out.append(dict(sentence_id=sentence_id,membrane=word(m),target=word(c),target_kind=c[0] if c else '',metric=k,value=val,unit=word(unit),
                        status='review' if notes else 'candidate',reason=' | '.join(notes),rule=' | '.join(rules),
                        membrane_start=m[1] if m else '',target_start=c[1] if c else '',value_start=a,value_end=b,text=text))
    return out


def recover_context(text, spans):
    out=list(spans)
    def put(a,b,kind='membrane_name'):
        if kind=='membrane_name' and re.match(r'(?:L/m|Lm[-−0-9]|J[wW]|MWCO|BF4|MPa|kg/|mL/)',text[a:b]):return
        hits=[x for x in out if x['start']<b and x['end']>a]
        if kind=='membrane_name' and any(x['entity_group'].endswith('_unit') for x in hits):return
        if any(x['start']<a or x['end']>b for x in hits):return
        if len(hits)==1 and hits[0]['entity_group']==kind and hits[0]['start']==a and hits[0]['end']==b:return
        for x in hits:out.remove(x)
        out.append(dict(start=a,end=b,word=text[a:b],entity_group=kind,score=''))
    rx=r'(?<![\w/+-])(?:[A-Z][A-Za-z]*\d+(?:\.\d+)?(?:%[A-Z]+|[A-Za-z]*)|[A-Z][A-Za-z0-9]*(?:[-/]\s*[A-Za-z0-9]+)+(?:\.\d+)?)(?![\w/+-])'
    codes=list(re.finditer(rx,text))
    def stem(m):return re.split(r'\d',m[0])[0]
    for x in codes:
        a,b=x.span()
        if not re.search(r'\d',x[0]) or re.match(r'(?:Fig|Table|Eq|Na|Mg|Ca|Li|Fe|Cu|SO|CO|Ti|H2|Al|KCl|NH|CH)',x[0]) and not re.match(r'Ca[A-Z]',x[0]):continue
        if re.search(r'(?:Cl|(?<!R)O|SO|NO)\d',x[0]) or re.match(r'\s*(?:ions?|rejection|salt)\b',text[b:],re.I):continue
        context=bool(re.match(r'\s+(?:membrane|configuration)',text[b:],re.I) or re.search(r'(?:membrane|achieved by|for)\s+$',text[:a],re.I))
        if re.match(r'^(?:RO|NF|UF|MF)\d',x[0]):context=True
        if sum(stem(z)==stem(x) for z in codes)>1 or context or any(z['entity_group']=='membrane_name' and a<=z['start']<b for z in out):
            if re.match(r'\s*%\s+membrane',text[b:]):b+=text[b:].index('%')+1
            put(a,b)
    for pattern in (r'\b[A-Z][\w/]*(?:-\s*[\w/]+)+\s+\d+(?=,| and )',
                    r'(?<=\()[A-Z]{2,}(?:-\s*\d+(?:\.\d+)?)?(?=\))',
                    r'\b[A-Z]{2,}(?:/[A-Za-z]+)+\s*\([A-Z]+\)',
                    r'\b[A-Z][A-Za-z0-9/-]*–[A-Z]+\(\d+%\)',
                    r'\b[A-Z]{2,}(?:-[A-Z]+)+-\d+(?:\.\d+)?',
                    r'\b[A-Z]+-\s*[A-Z]+-\d+'):
        found=list(re.finditer(pattern,text))
        if len(found)>1:
            for x in found:put(*x.span())
    for x in re.finditer(r'\b[A-Z]{2,}/[A-Z]{2,}(?= (?:or|configuration))',text):put(*x.span())
    for x in re.finditer(r'\b(?:pure|neat|bare|pristine|unmodified|as-spun)\s+[A-Z][A-Za-z0-9/-]*\b',text):
        if any(z['entity_group']=='membrane_name' and x.start()<=z['start']<x.end() for z in out):put(*x.span())
    for x in re.finditer(r'\bpristine membranes?\b',text):put(*x.span())
    for x in re.finditer(r'\b(?:[A-Z][A-Za-z0-9]*/)+[A-Za-z][\w/]*',text):
        if any(z['entity_group']=='membrane_name' and x.start()<=z['start']<x.end() for z in out):put(*x.span())
    for x in re.finditer(r'\b(?:pure water|water|synthetic wastewater)(?=\s+(?:flux|feed|permea|during))',text,re.I):
        put(*x.span(),'separation_component')
    for x in re.finditer(r'\bagainst\s+([A-Z]{2,})(?=,)',text):put(*x.span(1),'separation_component')
    for x in re.finditer(r'\b[A-Z]{2,}(?:-\s*[A-Z]+)?(?=[, ]|$)',text):
        if text[x.end():].startswith('-'):continue
        if re.search(r'(?:flux|rejection) of [A-Z, -]*$',text[:x.start()]) and text.count(x[0].split('-')[0]+'-')>=2:put(*x.span())
    for x in re.finditer(r'\b(?:[A-Z]{2,}\d+-[a-z]+|(?:NF|RO|UF|MF)-\s*[A-Z]+)\b',text):
        if any(x.start()<=z['start']<x.end() for z in out):put(*x.span())
    for x in re.finditer(r'\b(?:solute|salt|water|[A-Z][a-z]?\([IVX]+\))(?=\s+(?:rejection|flux|permeance))',text,re.I):
        put(*x.span(),'separation_component')
    for x in re.finditer(r'(?<=% )([A-Z][a-z]?\([IVX]+\))',text):put(*x.span(),'separation_component')
    for x in re.finditer(r'\b(?:[A-Z][A-Za-z0-9/-]+)-membrane\b',text):
        put(*x.span())
    for pattern in (r'\b\d+\s+bilayers?\s+of\s+[A-Z][\w/]+(?=\s+membrane)',
                    r'[<>]?\d+(?:[–-]\d+)?\s*nm/[A-Z]\w*(?=\s+membrane)',
                    r'\b[A-Z]#\d+\b',r'\b[A-Z]\d+\s*\([A-Z][\w.-]*\)',
                    r'\b[A-Z][a-z]+(?::[A-Z][a-z]?-[\d.]+)?\s+[A-Z]{2}-[A-Z]\b',
                    r'\b[A-Z]{2,}(?=,\s+[A-Z]{2,}-\w+\d+)',
                    r'\b(?:virgin|modified)\s+[A-Z][\w-]+(?: blend)?\b'):
        for x in re.finditer(pattern,text):
            hits=[q for q in out if q['start']<x.end() and q['end']>x.start()]
            if pattern.startswith(r'\b[A-Z]\d+') and len(hits)==1 and '(' in hits[0]['word'] and hits[0]['word'].endswith('))'):
                out.remove(hits[0])
            put(*x.span())
    out=[q for q in out if not (q['word'].lower()=='pristine' and re.match(r'\s+[A-Z]+\d',text[q['end']:]))]
    for z in out:
        if z['entity_group']=='membrane_name':
            z['word']=re.sub(r'(?:-membrane|\s+(?:composite|hybrid|multilayered))$','',z['word'])
            z['end']=z['start']+len(z['word'])
    for z in out[:]:
        k=z['entity_group'];a,b=z['start'],z['end']
        if k=='separation_component' and z['word'].endswith('-') and text[b:].startswith('rejection'):
            z.update(word=z['word'][:-1],end=b-1)
        if k not in METRICS:continue
        left,right=text[:a],text[b:]
        if (re.match(r'\s*%?\s*(?:improvement|enhancement|higher than|increase in)\b',right,re.I)
            or re.search(r'\bPSI values? (?:is|are) [^;]*$',left,re.I)
            or re.search(r'\b(?:maximum )?concentration of [^,;]{1,50} was up to\s*$',left,re.I)
            or re.search(r'(?:η\s*=|η\s*=\s*[0-9.]+\s*×)\s*$',left)):
            out.remove(z)
    for z in out:
        if z['entity_group']=='flux_unit' and re.search(r'(?:MPa|bar)\s*[−-]\s*1',z['word'],re.I) and re.search(r'\bpermean|permeabil',text,re.I):
            z['entity_group']='permeance_unit'
            for value in out:
                if value['entity_group']=='flux' and value['end']<=z['start'] and not text[value['end']:z['start']].strip():
                    value['entity_group']='permeance'
    for x in re.finditer(r'\b[A-Z]{2,}-[A-Z]{2,}\b',text):
        if any(q['entity_group']=='membrane_name' and q['start']==x.start() for q in out):put(*x.span())
    for x in re.finditer(r'\b[A-Z][a-z]+ [A-Z]{2,}(?=,)',text):
        if any(q['entity_group']=='membrane_name' and q['end']==x.end() for q in out):put(*x.span())
    for x in re.finditer(r'(?<![\w.])\d+(?:\.\d+)?\s*±\s*\d+(?:\.\d+)?\s*%?',text):
        a,b=x.start(),x.start()+len(x[0].rstrip())
        hits=[q for q in out if q['start']<b and q['end']>a and q['entity_group'] in METRICS]
        if hits:
            kind=hits[0]['entity_group']
            if not x[0].endswith('%') and re.search(r'\bflux\b',text,re.I) and re.search(r'bar\s*[-−]1',text,re.I):
                kind='permeance'
            put(a,b,kind)
    for x in re.finditer(r'\bL\s*m\s*[-−]2\s*h\s*[-−]1\s*(?:bar|MPa)\s*[-−]1\b',text):
        put(*x.span(),'permeance_unit')
        for q in out:
            if q['entity_group']=='flux' and q['end']<=x.start() and not text[q['end']:x.start()].strip():
                q['entity_group']='permeance'
    for x in re.finditer(r'\[[A-Z]{2,}\](?:[A-Z][A-Za-z]*\d*)',text):
        if re.search(r'\bILs?\b|ionic liquid',text,re.I):put(*x.span(),'separation_component')
    for x in re.finditer(r'\b(?:L[Mm]H)\b',text):
        if re.search(r'\bflux',text,re.I):put(*x.span(),'flux_unit')
    return sorted([z for z in out if z['word'] not in ('compar-','comparable','modified','commercial','TMP')],key=lambda z:z['start'])

def repair(text,entities):
    """Repair spans from NER offsets only. Never use the reference table."""
    records=[]
    for ent in sorted(entities,key=lambda e:e['start']):
        a,b,k=ent['start'],ent['end'],ent['entity_group']
        if k not in METRICS|{'flux_unit','permeance_unit','membrane_name','separation_component','separation_system'}:continue
        if records:
            prev=records[-1];p=prev['entity_group'];gap=text[prev['end']:a];token=text[a:b]
            merge=False
            if p==k and k in METRICS:
                merge=(gap=='' and not prev['word'].endswith('%')) or bool(re.fullmatch(r'\s*[±.–-]\s*',gap))
                if not gap.strip() and (token.strip() in ('%','±','％') or prev['word'].endswith('±')):merge=True
                if token.strip() in (',',';'):continue
            elif p.endswith('_unit') and k.endswith('_unit'):
                merge=bool(re.fullmatch(r'[\s·⋅/−.⁻-]*',gap))
            elif k==p:
                merge=bool(re.fullmatch(r'[/@+–-]*',gap))
            if merge:
                prev.update(end=b,word=text[prev['start']:b],score=min(prev['score'],ent['score']))
                continue
        records.append(dict(ent,word=text[a:b]))
    final=[]
    for j,r in enumerate(records):
        a,b,k=r['start'],r['end'],r['entity_group']
        lo=final[-1]['end'] if final else 0
        hi=records[j+1]['start'] if j+1<len(records) else len(text)
        if k in METRICS:
            if not re.search(r'\d',r['word']):continue
            if a and text[a-1].isalpha() and not (text[a] in '-−+' and re.search(r'\b(?:to|from)$',text[:a],re.I)):continue
            if k in ('rejection','separation_efficiency') and '%' not in r['word']:
                suffix=re.match(r'\s*%',text[b:hi])
                if suffix:b+=len(suffix[0])
            if a>lo and text[a-1] in '~≈<>≤≥':a-=1
        elif k.endswith('_unit'):
            last=next((x for x in reversed(final) if x['entity_group'] in ('flux','permeance')),None)
            if last and not text[last['end']:a].strip():k=last['entity_group']+'_unit'
        else:
            while a>lo and text[a-1].isalnum() and text[a].isalnum():a-=1
            while b<hi and text[b].isalnum() and text[b-1].isalnum():b+=1
            if k=='membrane_name':
                b-=len(re.search(r'(?:\s+control)?$',text[a:b],re.I)[0])
                if not text[a:b].strip():continue
        final.append(dict(r,entity_group=k,start=a,end=b,word=text[a:b]))
    codes=list(re.finditer(r'(?<![\w/])[A-Z]{2,}[A-Za-z0-9/]*(?:-[A-Za-z]+)*-\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?%?(?!\w)',text))
    if len(codes)>1 and re.search(r'membranes?',text,re.I):
        for code in codes:
            a,b=code.span()
            hits=[x for x in final if x['start']<b and x['end']>a]
            if any(x['start']<a or x['end']>b or x['entity_group'] not in METRICS|{'membrane_name'} for x in hits):continue
            final=[x for x in final if x not in hits]
            final.append(dict(entity_group='membrane_name',start=a,end=b,word=code[0],score=''))
        final.sort(key=lambda x:x['start'])
        final=[x for x in final if x['word'].lower() not in ('comparable','modified','commercial')]
    return recover_context(text,final)

EXTRA=['Status','Rule','Review_Reason','File_Name','Paragraph_Index','Sentence_In_Paragraph']
def build_tuple_predictions(text,entities,sentence_id):
    spans=repair(text,entities)
    scores={e['start']:e['score'] for e in spans}
    rows=[]
    for x in match_entities(text,spans,sentence_id):
        a,b,c=x['membrane_start'],x['target_start'],x['value_start']
        rows.append(dict(Sentence_ID=sentence_id,Membrane_Name=x['membrane'],
            Target_Type=x['target_kind'],Component_or_System=x['target'],Metric=_metric_from_label(x['metric']),
            Value=x['value'],Unit=x['unit'],Membrane_Start=a,Component_Start=b,Value_Start=c,
            Membrane_Score=scores.get(a,''),Component_Score=scores.get(b,''),Value_Score=scores[c],
            Text=text,Status=x['status'],Rule=x['rule'],Review_Reason=x['reason']))
    return rows

def sentences(text,entities):
    p=0
    for m in re.finditer(r'[。！？]|[.!?](?=\s+[A-Z])',text):
        if re.search(r'\b(?:e\.g|i\.e|Fig|Figs|vs|Dr|al|Eq|Ref|No)\.$',text[:m.end()],re.I):continue
        if any(e['start']<m.end()<e['end'] for e in entities):continue
        yield p,m.end()
        p=m.end()
    if text[p:].strip():yield p,len(text)


def process_paragraph(text, ner_pipeline, idx, min_score=MIN_SCORE):
    """ Preserve each entity's character position before merging or deduplication.
    After sentence splitting, convert the offsets to sentence-internal coordinates."""
    entities = filter_entities_by_score(ner_pipeline(text), min_score)
    rows = []
    for start, end in sentences(text, entities):
        sub = [dict(e, start=int(e["start"])-start, end=int(e["end"])-start)
               for e in entities if start <= e["start"] < end]
        rows.extend(build_tuple_predictions(text[start:end], sub, idx))
    return rows


def process_single_file(docx_path, ner_pipeline, min_score=MIN_SCORE, sentence_id_prefix=""):
    rows = []
    paragraphs = extract_paragraphs_from_docx(docx_path)
    for i, text in enumerate(paragraphs, 1):
        sid = f"{sentence_id_prefix}S{i:03d}"
        try:
            rows.extend(process_paragraph(text, ner_pipeline, sid, min_score))
        except Exception as exc:
            raise RuntimeError(
                f"Failed to process non-empty paragraph {i} in {docx_path}"
            ) from exc
    print(
        f"{docx_path.name}: {len(paragraphs)} paragraphs, "
        f"generated {len(rows)} records"
    )
    return rows


def combine_value_unit(value, unit):
    value = str(value).strip() if value is not None else ""
    unit = str(unit).strip() if unit is not None else ""
    if not value or not unit or value.endswith(unit):
        return value
    return value + ("" if unit in ("%", "％", "‰") else " ") + unit


def save_results(rows, output):
    wb = Workbook()
    sheet = wb.active
    sheet.title = "Records"
    sheet.append(["Sentence_ID", "Membrane_Name", "Separation_Component",
                  "Separation_System", "Metric", "Value", "Text"])
    for r in rows:
        target = r["Component_or_System"]
        component = target if r["Target_Type"] == "separation_component" else ""
        system = target if r["Target_Type"] == "separation_system" else ""
        value = combine_value_unit(r["Value"], r.get("Unit"))
        sheet.append([r["Sentence_ID"], r["Membrane_Name"], component, system,
                      r["Metric"], value, r["Text"]])
        for cell in sheet[sheet.max_row]:
            if cell.data_type == "f":
                cell.data_type = "s"
    wb.save(output)


def batch_process(input_dir, output_excel, model_path, min_score=MIN_SCORE):
    import torch
    from transformers import AutoTokenizer, AutoModelForTokenClassification, pipeline
    source = Path(input_dir)
    output = Path(output_excel)
    model_path = Path(model_path)
    if not model_path.is_dir() and not model_path.is_absolute():
        model_path = Path(__file__).resolve().parent / model_path
    if not model_path.is_dir():
        raise FileNotFoundError(f"Please check MODEL_PATH; model directory not found: {model_path}")
    if source.is_file() and source.suffix.lower() == ".docx":
        files = [source]
    elif source.is_dir():
        files = sorted(f for f in source.iterdir() if f.is_file() and
                       f.suffix.lower() == ".docx" and not f.name.startswith("~$"))
    else:
        raise FileNotFoundError(f"Please check Args().plain_text_path; path not found: {source}")
    if not files:
        raise FileNotFoundError(f"No DOCX documents found in {source}")
    output.parent.mkdir(parents=True, exist_ok=True)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    device_id = 0 if torch.cuda.is_available() else -1

    print("=" * 60)
    print("MembraneBERT Batch Extraction")
    print(f"Device: {device}")
    print(f"Model: {model_path}")
    print(f"Confidence threshold: {min_score}")
    print("=" * 60)

    tokenizer = AutoTokenizer.from_pretrained(model_path, model_max_length=MAX_LENGTH, use_fast=True)
    model = AutoModelForTokenClassification.from_pretrained(model_path).to(device)
    model.eval()

    ner_pipeline_obj = pipeline(
        "ner",
        model=model,
        tokenizer=tokenizer,
        aggregation_strategy="simple",
        stride=64,
        device=device_id
    )


    all_rows = []
    for path in files:
        prefix = "" if len(files) == 1 else path.stem + "_"
        all_rows.extend(process_single_file(path, ner_pipeline_obj, min_score, prefix))
    save_results(all_rows, output)


def replay_predictions(path):
    import json
    source = Path(path)
    data = json.loads(source.read_text(encoding="utf-8-sig"))
    rows = []
    for item in data:
        rows.extend(process_paragraph(item["text"], lambda _: item["entities"], item["id"]))
    save_results(rows, source.with_name("separation_membrane.xlsx"))


if __name__ == "__main__" and RAW_NER_PATH:
    replay_predictions(RAW_NER_PATH)
elif __name__ == "__main__":
    from unit.path import Args
    args = Args()
    batch_process(
        input_dir=args.plain_text_path,
        output_excel=Path(args.result_json_path) / "separation_membrane.xlsx",
        model_path=MODEL_PATH,
        min_score=MIN_SCORE,
    )
