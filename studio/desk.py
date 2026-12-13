"""Text-preserving report review. Never promote a reference edit to a semantic decision."""
import base64
from collections import defaultdict
from hashlib import sha256
import json
import re

from omniagent import claims
from omniagent.tables import _value


def equal(a,b):
    left=_value(a)
    return left is not None and left==_value(b)


def rules(src, rule):
    r=rule or claims.suggest(src)
    fields=[*r["keys"],r["value"]]+([] if r["unit"] is None else [r["unit"]])
    if (not r["keys"] or len(fields)!=len(set(fields)) or
        any(type(i) is not int or not 0<=i<len(src["columns"]) for i in fields)):
        raise ValueError("Select distinct identity and value columns / 请选择不同的条件列与数值列")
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
                all_rows[identity].append(dict(name=s["name"],sheet=s.get("sheet",""),sha=s.get("sha",""),
                    ref=f"R{j+1}",line=s["lines"][j] if s.get("lines") else j+2,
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


def suggestion(c,decision,source,rule,ref):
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
        return replace_value(c,c["cells"][rule["value"]],row[rule["value"]])
    return None


def check(data):
    source=data["source"]
    rule=rules(source,data.get("rule"))
    text=data["text"]
    options=data.get("others",[])
    if len(options)>40:raise ValueError("Max 40 supporting sheets / 辅助材料最多 40 份")
    extracted=claims.extract_claims(source,text,rule)
    cand=extracted["candidates"]
    records=claims.review(source,rule,cand)
    groups,notes=matrix(source,options,rule)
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
        statement=c["text"]
        start=text.index(statement,cursor)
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
        hint=suggestion(c,dec,source,rule,ref)
        edit=steps.get(str(n),{})
        if edit and edit.get("original")!=statement:raise ValueError("Report changed. Check again / 原文已变，请重新核验")
        note=edit.get("note","").strip()
        who=edit.get("reviewer","").strip()
        resolution=bool(who and note and edit.get("choose") and chosen)
        if conflict and not resolution:hint=None
        supported=claims.exact_statement(c,names[v]) and not claims.needs_review(c,names[v])
        revised=statement
        automatic=False
        if hint and (edit.get("accept") or (mode=="auto" and supported and not conflict)):
            revised=hint
            automatic=revised!=statement and not edit.get("accept")
        follow=claims.extract_claims(source,revised,rule)["candidates"]
        if len(follow)!=1:raise ValueError("Ambiguous change / 修订后无法唯一定位声明")
        point=follow[0]
        result=claims.review(source,rule,[point])[0] if revised!=statement else dec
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
                and (not context or manual_unit in context["text"]) and not claims.needs_review(point,names[v])):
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
    fresh=claims.extract_claims(source,revised,rule)
    rerun=claims.review(source,rule,fresh["candidates"])
    if [x["text"] for x in fresh["candidates"]]!=[e["revised"] for e in entries]:
        raise ValueError("Report boundaries changed / 修订后分句变化，需手工复核")
    for e,outcome in zip(entries,rerun):
        e["recheck"]=outcome["code"]
        if e["status"]=="MATCH" and e["recheck"]!="MATCH":raise ValueError("Recheck failed")
    verified=sum(e["status"]=="MATCH" for e in entries)
    human=sum(e["status"]=="MANUAL" for e in entries)
    return dict(entries=entries,unparsed=fresh["unparsed"],revised=revised,notes=notes,rule=rule,
                supported=sum(e["status"]=="SUPPORTED" for e in entries),verified=verified,human=human,pending=len(entries)-verified-human,
                complete=bool(entries) and verified==len(entries) and not fresh["unparsed"],
                digest=sha256(revised.encode()).hexdigest())


def process(data):
    if data.get('action')=='calculate':
        from omniagent.calculations import calculate
        return calculate(data['request'])
    report=check(data)
    if data.get('action')!='bundle':return report
    from .revision import bundle,read_docx
    docx=base64.b64decode(data["docx"],validate=True) if data.get("docx") else None
    if docx and read_docx(docx)!=data["text"]:
        raise ValueError("Original Word file changed. Reimport the file / 原始 Word 与输入不一致，请重新导入")
    return bundle(data["text"],report["revised"],report["entries"],docx=docx,
                  metadata={**{k:v for k,v in report.items() if k not in ("entries","revised")},
                            "comments":data.get("comments",[]),"mode":data.get("mode","suggest"),
                            "attachments":data.get("attachments",[])})
