import json, sys
a = json.load(open('apex-observations-fp01.json')); t = json.load(open('target-fp01.json'))
import re
def norm_rows(rs): return [' | '.join(c for c in r.split(' | ') if c != '\u270e') for r in rs]
def norm_msgs(ms): return [re.sub(r'^\d+ errors? (has|have) occurred ', '', m) for m in ms if m != 'FP-01 - Simple Form']
for s0 in t['steps']:
    s0['rows'] = norm_rows(s0.get('rows', [])); s0['messages'] = norm_msgs(s0.get('messages', []))
tm = {s['step']: s for s in t['steps']}
diffs = 0
for s in a['steps']:
    x = tm.get(s['step'], {})
    for k in ('rows', 'range', 'messages', 'confirm'):
        if k in s and s[k] != x.get(k):
            diffs += 1
            print(f"DIFF {s['step']} [{k}]\n  APEX:   {s[k]}\n  target: {x.get(k)}")
    if 'form' in s:
        print(f"FORM {s['step']}\n  APEX:   {s['form']}\n  target: {x.get('form')}")
if a['finalState'] != t['finalState']:
    diffs += 1
    print('DIFF final state\n  APEX:  ', a['finalState'], '\n  target:', t['finalState'])
print('differences:', diffs)
