"""Trusted operator configuration. Requests carry model aliases only."""
import json
import os
import re
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field


class Route(BaseModel):
    model_config = ConfigDict(extra='forbid',allow_inf_nan=False)
    provider: str = Field(pattern='^(ollama|openai)$')
    model: str = Field(min_length=1,max_length=128)
    endpoint: str
    key_env: str | None = None
    input_per_million: float = Field(ge=0,le=100000,default=0)
    output_per_million: float = Field(ge=0,le=100000,default=0)


class Direct(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def routes():
    config = os.getenv('OA_MODELS_FILE')
    if not config:
        return {}
    selected = {}
    for name,entry in json.loads(Path(config).read_text('utf-8-sig')).items():
        route = Route.model_validate(entry)
        url = urlsplit(route.endpoint)
        if (not re.fullmatch('[a-zA-Z0-9_.-]{1,48}',name) or name in ('echo','upper') or
                url.scheme not in ('https','http') or not url.hostname or url.username is not None or
                url.fragment or url.query or
                (url.scheme=='http' and url.hostname not in ('127.0.0.1','localhost','::1'))):
            raise ValueError('Invalid administrator route')
        selected[name] = route
    return selected


def invoke(route,prompt,timeout):
    is_local = route.provider=='ollama'
    body = dict(model=route.model,stream=False,messages=[dict(role='user',content=prompt)])
    if is_local:
        body.update(options=dict(num_predict=128,num_gpu=0,temperature=0),think=False,keep_alive=0)
    else:
        body.update(max_tokens=128)
    req = Request(route.endpoint,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    if route.key_env:
        req.add_header('Authorization','Bearer '+os.environ[route.key_env])
    with build_opener(ProxyHandler({}),Direct()).open(req,timeout=timeout) as resp:
        data = json.loads(resp.read(131072))
    if is_local:
        text=data['message']['content']
        counts=data.get('prompt_eval_count'),data.get('eval_count')
    else:
        text=data['choices'][0]['message']['content']
        use=data.get('usage') or {}
        counts=use.get('prompt_tokens'),use.get('completion_tokens')
    if not isinstance(text,str) or len(text)>4096 or chr(0) in text:
        raise ValueError('Invalid response')
    text.encode('utf8')
    if any(type(n)!=int or not 0<=n<=10000000 for n in counts):
        return text,None,None
    cost = (counts[0]*route.input_per_million + counts[1]*route.output_per_million)/1000000
    return text,sum(counts),cost


_NUMBER = r'[+-]?[0-9]{1,128}(?:\.[0-9]{1,128})?'
_UNIT = r'[^\W\d_°][\w%‰°²³·/^.-]{0,47}|°[CF]|[%‰]'


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('Duplicate keys')
    return result


def _invalid(_):
    raise ValueError('Expected finite JSON')


def _shape(value, depth=0):
    if depth > 64:
        raise ValueError('JSON nesting limit')
    if isinstance(value, dict):
        return {k:_shape(v,depth+1) for k,v in value.items()}
    if isinstance(value, list):
        return [_shape(v,depth+1) for v in value]
    return type(value)


def _parse(text,mode):
    text = text.strip()
    if mode == 'exact':
        return text if text else None
    if mode == 'number':
        return Decimal(text) if re.fullmatch(_NUMBER,text) else None
    if mode == 'unit':
        match = re.fullmatch(rf'({_NUMBER})[ \t]*({_UNIT})',text)
        if not match or re.match(r'[Ee][0-9+-]',match[2]):
            return None
        return Decimal(match[1]),match[2]
    if mode == 'json':
        try:
            obj = json.loads(text, parse_float=Decimal, parse_constant=_invalid,
                             object_pairs_hook=_object)
            if isinstance(obj, (dict,list)):
                return _shape(obj),obj
        except (ValueError,RecursionError,InvalidOperation):
            pass
        return None
    raise ValueError('Unknown scoring mode')


def score(actual,expected,mode='exact',error=False):
    reference = _parse(expected,mode)
    if reference is None:
        raise ValueError('参考答案格式与评分方式不符。')
    result = None if error else _parse(actual,mode)
    valid = result is not None
    exact = not error and actual.strip() == expected.strip()
    number = unit = structure = None
    if mode == 'number':
        number = valid and result == reference
    elif mode == 'unit':
        number = valid and result[0] == reference[0]
        unit = valid and result[1] == reference[1]
    elif mode == 'json':
        structure = valid and result[0] == reference[0]
    return dict(ok=exact if mode=='exact' else valid and result==reference,
                exact=exact,format_ok=valid,number_equal=number,unit_equal=unit,
                structure_ok=structure)


def evaluate(registry,models,cases,mode='exact'):
    # Validate the entire batch before dispatching the first model request.
    for i,case in enumerate(cases,1):
        if _parse(case.expected,mode) is None:
            raise ValueError(f'第 {i} 条参考答案格式与评分方式不符。')
    rows=[]
    deadline=time.monotonic()+60
    for case in cases:
        for name in models:
            start=time.monotonic()
            answer,error='', ''
            tokens,cost=0,0
            called=False
            if start>=deadline:
                error='批次时间用尽，未调用'
            elif name in ('echo','upper'):
                called=True
                answer=case.prompt if name=='echo' else case.prompt.upper()
            else:
                called=True
                try:
                    answer,tokens,cost=invoke(registry[name],case.prompt,min(15,deadline-start))
                except Exception:
                    error='模型未返回有效结果，未自动重试，用量未知'
                    tokens=cost=None
            rows.append(dict(model=name,prompt=case.prompt,expected=case.expected,actual=answer,
                             **score(answer,case.expected,mode,bool(error)),error=error,
                             ms=round((time.monotonic()-start)*1000),tokens=tokens,cost_usd=cost,called=called))
    return dict(mode=mode,rows=rows,total=len(rows),passed=sum(r['ok'] for r in rows),models=models,
                format_passed=sum(r['format_ok'] for r in rows),exact_passed=sum(r['exact'] for r in rows))
