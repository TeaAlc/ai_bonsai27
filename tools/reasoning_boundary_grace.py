"""Registered approximate punctuation grace with an exact baseline fallback."""
import sys
sys.dont_write_bytecode=True
import copy
import reasoning_profiles as profiles
import strategic_reasoning as base

POLICY='bounded-punctuation-grace'
VERSION=2
SETTINGS=dict(reasoning_budget_tokens=256,reasoning_budget_message='',reasoning_end_margin=20.0,reasoning_end_min_tokens=0,reasoning_end_check_interval=128)

def native_diagnostics_present(response):
    stats=response.get('reasoning_control_stats')
    if not isinstance(stats,dict):return False
    fields=('accepted_reasoning_tokens_including_prefill','boundary_positions','accepted_marker_tokens')
    if any(type(stats.get(key)) is not int or stats[key]<0 for key in fields):return False
    return all(stats[key]<=stats[fields[0]] for key in fields[1:])

def plan(request,budget=128):
    if budget!=128:raise ValueError('Fixed boundary-grace ablation requires budget128')
    if any(key.startswith('reasoning_end_') for key in request):raise ValueError('Unmodified outer request required')
    first,task,eligible=profiles.plan(request,'bounded-delimiter',budget)
    if eligible:first.update(SETTINGS)
    return first,task,eligible

def run(request,call,budget=128):
    first,task,eligible=plan(request,budget)
    response=call(first)
    profiles.known_return(response)
    if eligible and not native_diagnostics_present(response):raise ValueError('Missing or malformed native control diagnostics; no extra call')
    attempts=[{'request':first,'response':response}]
    events=[{'action':'route','eligible':eligible,'task':task,'settings':copy.deepcopy(SETTINGS) if eligible else {},'notice':'Approximate token-ending punctuation boundary. Not semantic readiness or calibrated confidence; native budget includes prefill.'}]
    normal=base.normal_response(response)
    flags=base.risk_flags(request,response) if normal and eligible else []
    check=base.witness(task,response) if normal and eligible else {'status':'not_checked'}
    capped=response['choices'][0]['finish_reason']=='length'
    fallback=eligible and (capped or (normal and (flags or check['status']=='rejected')))
    events.append({'action':'check','normal':normal,'returned_cap':capped,'risk_flags':flags,'witness':check})
    if fallback:
        second=copy.deepcopy(request)
        response=call(second)
        profiles.known_return(response)
        attempts.append({'request':second,'response':response})
        events.append({'action':'baseline_replay','reason':'Known returned cap or public output risk'})
    result=base.aggregate(attempts,len(attempts)-1,events,POLICY,task)
    result['bonsai_controller']['boundary_grace_version']=VERSION
    return result

def replay(request,response,budget=128):
    pending=iter(response['bonsai_controller']['attempts'])
    def call(expected):
        attempt=next(pending)
        if attempt['request']!=expected:raise ValueError('Changed boundary-grace request')
        return attempt['response']
    rebuilt=run(request,call,budget)
    if next(pending,None) is not None or rebuilt!=response:raise ValueError('Changed boundary-grace transcript')
    return rebuilt
