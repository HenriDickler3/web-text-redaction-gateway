"""Apply explicit bounded text rules; no model call or completeness certification."""
import argparse,json,re
from pathlib import Path
from common import observations,load,dump
DETECTORS={'email':r'(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9-])',
           'lab_key':r'\bLABKEY-[A-Z0-9]{8}\b'}

def policy_rules(policy):
 if not isinstance(policy,dict) or set(policy)!={'literals','detectors'}:raise ValueError('invalid policy shape')
 literals=policy['literals'];detectors=policy['detectors']
 if not isinstance(literals,list) or len(literals)>20 or not isinstance(detectors,list) or len(detectors)>2:raise ValueError('invalid rule limits')
 if any(not isinstance(x,str) or not 3<=len(x)<=100 for x in literals) or len(set(literals))!=len(literals):raise ValueError('invalid literal rules')
 if any(not isinstance(x,str) or x not in DETECTORS for x in detectors) or len(set(detectors))!=len(detectors):raise ValueError('invalid detector selection')
 if not literals and not detectors:raise ValueError('empty policy')
 return [re.compile(re.escape(x)) for x in literals]+[re.compile(DETECTORS[x],re.ASCII) for x in detectors]

def transform(text,policy):
 rules=policy_rules(policy);spans=[];counts=[]
 for index,rule in enumerate(rules,1):
  count=0
  for match in rule.finditer(text):
   if len(spans)>=10000:raise ValueError('match limit exceeded')
   spans.append((match.start(),match.end()));count+=1
  counts.append({'rule':index,'matches':count})
 merged=[]
 for start,end in sorted(spans):
  if merged and start<=merged[-1][1]:merged[-1][1]=max(merged[-1][1],end)
  else:merged.append([start,end])
 output=[];cursor=0
 for start,end in merged:output.extend([text[cursor:start],'[REDACTED]']);cursor=end
 output.append(text[cursor:]);redacted=''.join(output)
 return redacted,{'rule_counts':counts,'replacement_spans':len(merged),'input_characters':len(text),'output_characters':len(redacted)}

def run(manifest,policy_path,out):
 policy=load(policy_path);policy_rules(policy);reports=[];bodies=[]
 for record,text in observations(manifest):
  # Indexed reports deliberately omit source URLs, text digests, matched values and offsets.
  row={'page':record['page'],'status':'review','reason':record['reason']}
  if record['accepted']:
   try:
    body,stats=transform(text,policy);name=f"page-{record['page']:03d}.md";bodies.append((name,body));row.update(status='transformed',reason=None,path=name,**stats)
   except ValueError:row['reason']='transformation_rejected'
  reports.append(row)
 report={'scope':'configured transformation only; unmatched sensitive data may remain','summary':{'pages':len(reports),'transformed':len(bodies),'review':len(reports)-len(bodies),'replacement_spans':sum(r.get('replacement_spans',0) for r in reports)},'pages':reports}
 out=Path(out);out.mkdir(parents=True,exist_ok=False)
 for name,body in bodies:(out/name).write_text(body)
 dump(out/'report.json',report)
 (out/'report.md').write_text('# Configured text redaction\n\n'+json.dumps(report['summary'],sort_keys=True)+'\n\nThis report omits matched values, source URLs, offsets and original-text digests. Unmatched sensitive content may remain in transformed files. No LLM call was made.\n')
 return report

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['demo','redact']);p.add_argument('--manifest',default='fixtures/pages.json');p.add_argument('--policy',default='policy.json');p.add_argument('--out',required=True);a=p.parse_args()
 try:r=run(a.manifest,a.policy,a.out)
 except Exception:p.exit(1,'Redaction failed; input values omitted.\n')
 print(json.dumps(r['summary'],sort_keys=True));return 0 if a.command=='demo' else (2 if r['summary']['review'] else 0)
if __name__=='__main__':raise SystemExit(main())
