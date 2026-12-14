"""Text-preserving report review. Never promote a reference edit to a semantic decision."""
import base64
from collections import Counter, defaultdict
from hashlib import sha256
import json
import re

from omniagent import claims
from omniagent.tables import _value
from . import contextual


def equal(a,b):
    left=_value(a)
    return left is not None and left==_value(b)


def rules(src, rule):
    r=dict(rule or claims.suggest(src))
    values=r.get('values',[r['value']])
    if type(values) is not list or not values or r['value'] not in values:
        raise ValueError('values须为包含主指标value的非空索引列表')
    fields=[*r["keys"],*values]+([] if r["unit"] is None else [r["unit"]])
    if (not r["keys"] or len(fields)!=len(set(fields)) or
        any(type(i) is not int or not 0<=i<len(src["columns"]) for i in fields)):
        raise ValueError("Select distinct identity and value columns / 请选择不同的条件列与数值列")
    if 'values' in r:r['values']=list(values)
    return r


def matrix(source, others, rule):
    names=source["columns"]
    v,u=rule["value"],rule["unit"]
    keys=rule["keys"]
    all_rows=defaultdict(list)
    notes=[]
    for i,s in enumerate([source,*others]):
        if not s.get("rows"):
            notes.append(dict(name=s["name"],sheet=s.get("sheet",""),sha=s.get("sha",""),relation="CONTEXT"))
            continue
        needed=keys+[v]+([] if u is None else [u])
        missing=[names[j] for j in needed if names[j] not in s["columns"]]
        if missing:
            notes.append(dict(name=s["name"],missing=missing,relation="MISSING_FIELDS"))
            continue
        cols=[s["columns"].index(names[j]) for j in needed]
        for j,row in enumerate(s["rows"]):
            identity=tuple(row[k] for k in cols[:len(keys)])
            if all(a.strip() for a in identity):
                physical_line=s['lines'][j] if s.get('lines') else j+2
                column=cols[len(keys)]+1
                letters=''
                while column:
                    column,remainder=divmod(column-1,26)
                    letters=chr(65+remainder)+letters
                cell=letters+str(physical_line) if type(physical_line) is int and physical_line>0 else ''
                all_rows[identity].append(dict(name=s["name"],sheet=s.get("sheet",""),sha=s.get("sha",""),
                    ref=f"R{j+1}",line=physical_line,cell=cell,formula=s.get('formulas',{}).get(cell,''),
                    value=row[cols[len(keys)]],unit=row[cols[-1]] if u is not None else "",primary=i==0))
    return all_rows,notes


def replace_value(c,old,new):
    # Never replace part of a key, a reference or an ambiguous repeated number.
    text=c["text"]
    spans=[m.span() for m in claims.CITE.finditer(text)]
    hits=[m for m in re.finditer(r'(?<![\w.])'+re.escape(old)+r'(?![\d.]|\w*[a-zA-Z]\d)',text,re.ASCII)
          if not any(a<=m.start()<b for a,b in spans)]
    numeric=_value(new.rstrip("%"))
    if len(hits)==1 and numeric and numeric[0]=="number" and new.count("%")==old.count("%"):
        i,j=hits[0].span()
        return text[:i]+new+text[j:]
    return None


def suggestion(c,decision,source,rule,ref,numbers_only=False):
    text=c["text"]
    code=decision["code"]
    if code=="MATCH":return None
    if decision["suggestion"] is not None:
        target="R"+str(decision["suggestion"]+1)
        if claims.CITE.search(text):
            return claims.CITE.sub("["+target+"]",text,count=1)
        return re.sub(r'([。.!！]?)\Z',lambda m:" ["+target+"]"+m[1],text,count=1)
    if code=="VALUE_MISMATCH" and ref is not None:
        row=source["rows"][ref]
        if any(row[i]!=c["cells"][i] for i in rule["keys"]):return None
        changed=replace_value(c,c["cells"][rule["value"]],row[rule["value"]])
        if changed and not c.get('explicit') and not numbers_only:
            identity=tuple(c['cells'][i] for i in rule['keys'])
            matches=[j for j,r in enumerate(source['rows']) if tuple(r[i] for i in rule['keys'])==identity]
            # Combined repair is offered only for one unambiguous source row.
            if matches==[ref]:
                target='R'+str(ref+1)
                changed=re.sub(r'([。.!！]?)\Z',lambda m:' ['+target+']'+m[1],changed,count=1)
        return changed
    return None


def _check(data):
    source=data["source"]
    rule=rules(source,data.get("rule"))
    text=data["text"]
    options=data.get("others",[])
    if len(options)>40:raise ValueError("Max 40 supporting sheets / 辅助材料最多 40 份")
    context_mode=data.get('contextMode','auto')
    excluded=data.get('excludeContext',[])
    numbers_only=data.get('numbersOnly',False)
    if context_mode not in ('auto','off') or type(numbers_only) is not bool:
        raise ValueError('contextMode仅auto/off；numbersOnly须为布尔值')
    if type(excluded) is not list or any(type(i) is not int or i<0 for i in excluded):
        raise ValueError('excludeContext须为0基非负整数列表')
    full_rule=rule
    def extract(content):
        return contextual.extract(source,content,full_rule,mode=context_mode,excluded=excluded)
    def review(c):
        if c.get('_relation'):
            from .relations import evaluate
            return evaluate(dict(data,text=active_text[0],rule=full_rule),c)
        return contextual.review(source,full_rule,c,numbers_only)
    active_text=[text]
    extracted=extract(text)
    cand=extracted["candidates"]
    records=[review(c) for c in cand]
    groups_by_metric={}
    notes=[]
    for value in full_rule.get('values',[full_rule['value']]):
        groups_by_metric[value],local_notes=matrix(source,options,dict(full_rule,value=value))
        notes.extend(x for x in local_notes if x not in notes)
    v,u=rule["value"],rule["unit"]
    names=source["columns"]
    # Auxiliary tables may contain a key missing from the primary vocabulary.
    # Use them for discovery only, never silently move a citation to a new file.
    alternatives={}
    if options and any(not all(c["cells"][j] for j in rule["keys"]) for c in cand):
        for other in options:
            if not other.get("rows") or not set(names)<=set(other["columns"]):continue
            m=[other["columns"].index(k) for k in names]
            mapped=dict(columns=names,rows=[[row[j] for j in m] for row in other["rows"]])
            for item in claims.extract_claims(mapped,text,rule)["candidates"]:
                identity=tuple(item["cells"][k] for k in rule["keys"])
                if all(identity):alternatives.setdefault((item["line"],item["text"]),set()).add(identity)
    entries=[]
    cursor=0
    steps=data.get("edits",{})
    mode=data.get("mode","suggest")
    if mode not in ("check","suggest","auto"):raise ValueError("Unknown mode")
    if mode=="check":steps={}
    for n,(c,dec) in enumerate(zip(cand,records)):
        rule=dict(full_rule,value=c['_value_col'])
        v,u=rule['value'],rule['unit']
        groups=groups_by_metric[v]
        statement=c["text"]
        start=c['_start']
        cursor=start+len(statement)
        ref=dec["source"]
        identity=tuple(c["cells"][k] for k in rule["keys"])
        peers=groups.get(identity,[])
        if not all(identity):
            peers=[r for key in alternatives.get((c["line"],statement),()) for r in groups[key] if not r["primary"]]
        chosen=[x for x in peers if x["primary"]]
        anchor=chosen[0] if chosen else None
        evidence=[]
        conflict=False
        for row in peers:
            if not anchor:relation="ALTERNATIVE"
            elif row["primary"]:relation="SELECTED"
            elif row["unit"]!=anchor["unit"] or not equal(row["value"],anchor["value"]):
                relation="CONFLICT";conflict=True
            else:relation="SUPPORTS"
            if len(evidence)<8 or (relation=="CONFLICT" and not any(z["relation"]=="CONFLICT" for z in evidence)):
                evidence.append(dict(row,relation=relation))
        code=dec["code"]
        hint=dec.get('hint') if c.get('_relation') else suggestion(c,dec,source,rule,ref,numbers_only)
        edit=steps.get(str(n),{})
        if edit and edit.get("original")!=statement:raise ValueError("Report changed. Check again / 原文已变，请重新核验")
        note=edit.get("note","").strip()
        who=edit.get("reviewer","").strip()
        resolution=bool(who and note and edit.get("choose") and chosen)
        if conflict and not resolution:hint=None
        semantic=contextual.view(c)
        supported=claims.exact_statement(semantic,names[v]) and not claims.needs_review(semantic,names[v])
        revised=statement
        automatic=False
        if hint and (edit.get("accept") or (mode=="auto" and supported and not conflict)):
            revised=hint
            automatic=revised!=statement and not edit.get("accept")
        if revised!=statement:
            active_text[0]=text[:start]+revised+text[cursor:]
            follow=extract(active_text[0])['candidates']
            if len(follow)!=len(cand) or follow[n]['_value_col']!=v:
                raise ValueError("Ambiguous change / 修订后无法唯一定位声明")
            point=follow[n]
            result=review(point)
            active_text[0]=text
        else:
            point=c
            result=dec
        final=result["code"]
        detail=result["reason"]
        if conflict and not resolution:
            final="SOURCE_CONFLICT"
            detail="同一条件在不同来源数值或单位不一致，选择依据并记录理由。"
        actual=point["cells"][v]
        manual_unit=edit.get("unit","").strip()
        context=None
        if edit.get('context'):
            file=edit['context']['file']
            line=edit['context']['line']
            materials=data.get('documentMap',[])
            if (type(file) is not int or not 0<=file<len(materials) or type(line) is not int or line<1):
                raise ValueError("Invalid document or line / 请检查材料与行号")
            doc_index=materials[file]
            if type(doc_index) is not int or not 0<=doc_index<len(options) or not options[doc_index].get('text'):
                raise ValueError("Unknown supporting file / 未知补充材料")
            material=options[doc_index]
            lines=material["text"].splitlines()
            if line>len(lines) or not lines[line-1].strip():
                raise ValueError("No text at this line / 材料行为空")
            context=dict(file=file,name=material["name"],line=line,text=lines[line-1],sha=material["sha"])
        manual=False
        if (final=="SEMANTIC_REVIEW" and u is None and who and note and manual_unit and
                re.fullmatch(r"万元|亿元|元|美元|USD|CNY|EUR|ms|s|kg|件|箱|台|人|次|吨|千克|小时|分钟|mL|kWh|%|‰",manual_unit)
                and (not context or manual_unit in context["text"]) and not claims.needs_review(point,names[v])
                and not contextual.SCOPE.search(point.get('_qualifier_context',''))):
            match=re.search(re.escape(actual)+r"\s*("+re.escape(manual_unit)+r")",point["text"])
            if match:
                trial=dict(point,text=point["text"][:match.start(1)]+point["text"][match.end(1):])
                if claims.review(source,rule,[trial])[0]["code"]=="MATCH":
                    manual=True
                    final="MANUAL"
                    detail="单位由人工补证，原始表格未提供该单位。"
        if resolution and conflict and final=="MATCH":
            final="MANUAL"
            detail="人工选用当前主表，其他来源的冲突仍予保留。"
        hit=result["source"]
        row=source["rows"][hit] if hit is not None else None
        fields=[]
        for k in [*rule["keys"],v]+([] if u is None else [u]):
            given=point["cells"][k]
            raw=row[k] if row else None
            fields.append(dict(column=names[k],index=k,claim=given,raw=raw,
                        state="MISSING" if not given or not raw else "MATCH" if (equal(given,raw) if k==v else given==raw) else "DIFF"))
        unit_state=("MANUAL" if manual else "UNRESOLVED" if not claims.exact_statement(point,names[v])
                    else "NOT_SPECIFIED") if u is None else fields[-1]["state"]
        entries.append(dict(original=statement,revised=revised,status=final,reason=detail,
            role=dec.get('role','point'),problem_id=dec.get('problem_id','point-'+str(start)),relation=result.get('relation'),
            metric=names[v],value_col=v,inherited=list(c.get('inherited',[])),
            reference_checked=bool(point.get('explicit')),numbers_only=numbers_only,
            code=code,source=source["name"],sheet=source.get("sheet",""),sha=source.get("sha",""),
            ref=point["ref"],before_ref=c["ref"],expected=anchor["value"] if anchor else None,
            actual=actual,unit=manual_unit if manual else point["cells"][u] if u is not None else "",
            unit_state=unit_state,reviewer=who,review_time=edit.get("time",""),note=note,context=context,automatic=automatic,conflict=conflict,
            resolved=resolution and conflict,fields=fields,dependencies=evidence,dependency_count=len(peers),
            row=hit,rows=result["evidence_rows"],line=c["line"],start=start,stop=cursor,
            suggested_ref=("R"+str(dec["suggestion"]+1) if hint and revised==statement and dec["suggestion"] is not None else None),
            suggestion=hint,changed=revised!=statement,eligible=supported and not conflict))
    revised=text
    for e in reversed(entries):
        revised=revised[:e["start"]]+e["revised"]+revised[e["stop"]:]
    fresh=extract(revised)
    active_text[0]=revised
    rerun=[review(c) for c in fresh['candidates']]
    if [x["text"] for x in fresh["candidates"]]!=[e["revised"] for e in entries]:
        raise ValueError("Report boundaries changed / 修订后分句变化，需手工复核")
    for e,outcome in zip(entries,rerun):
        e["recheck"]=outcome["code"]
        if e["status"]=="MATCH" and e["recheck"]!="MATCH":raise ValueError("Recheck failed")
    verified=sum(e["status"]=="MATCH" for e in entries)
    human=sum(e["status"]=="MANUAL" for e in entries)
    from .relations import sentence
    for entry in entries:
        if entry['role']=='point':
            _,a,b=sentence(text,entry['start'])
            if any(e['role']=='growth_rate' and a<=e['start']<b for e in entries):
                entry['role']='current_value'
    problems=[dict(id=e['problem_id'],role=e['role'],status=e['status'],reason=e['reason'],start=e['start'],stop=e['stop']) for e in entries if e['status'] not in ('MATCH','MANUAL')]
    problems.extend(dict(id='unparsed-'+str(i),role='uncovered',status='UNCOVERED',reason=u['reason']) for i,u in enumerate(fresh['unparsed']))
    return dict(entries=entries,unparsed=fresh["unparsed"],revised=revised,notes=notes,rule=full_rule,
                problems=problems,problem_count=len(problems),unresolved_count=len(problems),
                contextMode=context_mode,numbersOnly=numbers_only,
                supported=sum(e["status"]=="SUPPORTED" for e in entries),verified=verified,human=human,pending=len(entries)-verified-human,
                complete=bool(entries) and verified==len(entries) and not fresh["unparsed"],
                digest=sha256(revised.encode()).hexdigest())


def check(data):
    """Bounded copy previews; an accepted batch is checked as a whole."""
    baseline=_check(dict(data,edits={},mode='check'))
    def repaired(i,trial):
        entry=trial['entries'][i];old=baseline['entries'][i]
        if old.get('relation'):return entry['status']=='MATCH'
        return entry['status'] in ('MATCH','MANUAL','SUPPORTED') or entry['status']=='SEMANTIC_REVIEW' and old['code'] in ('CITATION_KEY_MISMATCH','VALUE_MISMATCH')
    from .insights import analyze
    def conflicts(report):
        return {json.dumps(x,sort_keys=True,ensure_ascii=False) for x in analyze(dict(data,text=report['revised'],rule=report['rule']))['conflicts']}
    original_conflicts=conflicts(baseline)
    def safe(trial,indices,protect):
        return (len(trial['entries'])==len(baseline['entries']) and all(repaired(i,trial) for i in indices)
                and all(trial['entries'][j]['status']=='MATCH' for j,e in enumerate(protect['entries']) if e['status']=='MATCH')
                and not (conflicts(trial)-original_conflicts))
    edits={k:dict(v) for k,v in data.get('edits',{}).items()}
    requested=[]
    for key,edit in edits.items():
        if not edit.get('accept'):continue
        i=int(key)
        if not 0<=i<len(baseline['entries']):raise ValueError('修订编号越界。')
        manual=bool(edit.get('choose') and edit.get('reviewer') and edit.get('note'))
        hint=baseline['entries'][i].get('suggestion')
        if manual or hint and hint!=baseline['entries'][i]['original']:requested.append(i)
        else:edit['accept']=False
    result=_check(dict(data,edits=edits))
    checked=sorted(set(requested+[i for i,e in enumerate(result['entries']) if e.get('automatic')]))
    valid={str(i):True for i in checked}
    if data.get('mode')!='check' and checked and not safe(result,checked,baseline):
        raise ValueError('组合修订未修复原问题、破坏正确项或引入内部冲突，请逐项复核。')
    # Protect the already repaired report, not only the original raw draft.
    protect=result
    budget=8
    offered=0
    for i,e in enumerate(result['entries']):
        if e.get('changed') or not e.get('suggestion') or e['suggestion']==e['original']:continue
        if offered>=budget:continue
        offered+=1
        try:
            preview={k:dict(v) for k,v in edits.items()}
            preview[str(i)]=dict(original=e['original'],accept=True)
            trial=_check(dict(data,mode='suggest',edits=preview))
            if trial['revised']!=result['revised'] and safe(trial,[i],protect):valid[str(i)]=True
        except (ValueError,KeyError,IndexError):pass
    for i,e in enumerate(result['entries']):
        e['suggestion_validated']=str(i) in valid
        e['preview_deferred']=bool(e.get('suggestion') and str(i) not in valid and offered>=budget)
        if str(i) not in valid:e['suggestion']=None;e['suggested_ref']=None;e['eligible']=False
        if e.get('relation'):e['semantic']=e['relation'].get('semantic')
    result['preview']={'budget':budget,'attempted':offered,'batch_checked':bool(requested),'deferred':sum(e['preview_deferred'] for e in result['entries'])}
    return result


def compare_inventory(data,report):
    """Count missing identities, not positional differences or changed amounts.

    Prior scope is supplied by the local project. It can only add a review.
    """
    def digest(value):
        return sha256(json.dumps(value,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
    def identity(e):
        if e.get('relation'):
            rel=e['relation']
            dimensions=[row.get('conditions') for row in rel.get('evidence',[])]
            return digest(['relation',e.get('metric'),rel.get('op'),dimensions or e['revised']])
        fields={f['index']:f['claim'] for f in e.get('fields',[])}
        keys=report['rule']['keys']
        return digest(['point',e.get('metric'),[(data['source']['columns'][i],fields.get(i)) for i in keys]])
    inventory=dict(claims=[identity(e) for e in report['entries']],
                   uncovered=[digest(g['text']) for g in report['unparsed']])
    report['inventory']=inventory
    prior=data.get('priorInventory')
    if prior is None:
        return
    if (not isinstance(prior,dict) or prior.keys()!=inventory.keys() or
        any(not isinstance(v,list) or any(not isinstance(s,str) or not re.fullmatch('[0-9a-f]{64}',s)
                                          for s in v) for v in prior.values())):
        raise ValueError('上期核验范围无效，请重新打开上期项目。')
    gap={key:sum((Counter(prior[key])-Counter(items)).values()) for key,items in inventory.items()}
    if any(gap.values()):
        report['scopeGap']=gap
        report['complete']=False
        report['problems'].append(dict(id='period-scope',role='scope',status='REVIEW',
            reason='上期内容未在本期找到，请确认报告范围变化。'))


def process(data):
    if data.get('action')=='calculate':
        from omniagent.calculations import calculate
        return calculate(data['request'])
    report=check(data)
    from .insights import analyze
    report['insights']=analyze(dict(data,text=report['revised'],rule=report['rule']))
    owned=[dict(e['relation'],problem_id=e['problem_id'],role=e['role'],start=e['start'],stop=e['stop']) for e in report['entries'] if e.get('relation')]
    if owned:report['insights']['calculations']=owned
    for i,conflict in enumerate(report['insights'].get('conflicts',[])):
        problem_id='document-conflict-'+str(i)
        conflict['problem_id']=problem_id
        report['problems'].append(dict(id=problem_id,role='document_consistency',status='REVIEW',reason=conflict.get('reason','文档存在内部冲突，请复核。')))
    compare_inventory(data,report)
    report['problem_count']=report['unresolved_count']=len(report['problems'])
    if report['insights'].get('conflicts') or any(x.get('status')!='MATCH' for x in report['insights'].get('calculations',[])):
        report['complete']=False
    if data.get('action')!='bundle':return report
    from .revision import bundle,read_docx
    docx=base64.b64decode(data["docx"],validate=True) if data.get("docx") else None
    if docx and read_docx(docx)!=data["text"]:
        raise ValueError("Original Word file changed. Reimport the file / 原始 Word 与输入不一致，请重新导入")
    return bundle(data["text"],report["revised"],report["entries"],docx=docx,format=data.get('format','zip'),
                  metadata={**{k:v for k,v in report.items() if k not in ("entries","revised")},
                            "comments":data.get("comments",[]),"mode":data.get("mode","suggest"),
                            "attachments":data.get("attachments",[])})
