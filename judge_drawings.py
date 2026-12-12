import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

REVIEW = Path(__file__).resolve().parent / 'grading'
MANIFEST = json.loads((REVIEW / 'manifest.json').read_text())
rubric = json.loads((REVIEW / 'rubric.json').read_text())
MODEL = rubric['model']
PROMPT = rubric['prompt']
LIMITS = rubric['weights']
SCHEMA={'type':'object','additionalProperties':False,'properties':{**{k:{'type':'integer','minimum':0,'maximum':v} for k,v in LIMITS.items()},'match':{'type':'string'},'discrepancy':{'type':'string'}},'required':[*LIMITS,'match','discrepancy']}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def atomic(p,obj):
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(obj,indent=2)+'\n');tmp.replace(p)
def grade_images(row,candidate,ref,full):
 with tempfile.TemporaryDirectory() as td:
  wd=Path(td);schema=wd/'schema.json';out=wd/'response.json';schema.write_text(json.dumps(SCHEMA))
  paths=[]
  for i,p in enumerate((candidate,ref,full),1):
   dest=wd/f'image{i}{p.suffix}';shutil.copyfile(p,dest);paths+=['--image',str(dest)]
  args=['codex','exec','--ignore-user-config','--skip-git-repo-check','--ephemeral','--json','-s','read-only','-m',MODEL,'-c','model_reasoning_effort="xhigh"','-c','features.shell_tool=false','-c','web_search="disabled"','-c','project_doc_max_bytes=0','--output-schema',str(schema),'-o',str(out),*paths,'-']
  res=subprocess.run(args,input=PROMPT+'\nRequested view: '+row['orientation'],cwd=wd,text=True,capture_output=True,timeout=1500)
  if res.returncode:raise RuntimeError((res.stderr+' '+res.stdout)[-700:])
  events=[json.loads(t) for t in res.stdout.splitlines() if t.strip()]
  if any(e.get('item',{}).get('type') in {'command_execution','mcp_tool_call','file_change'} for e in events):raise RuntimeError('unexpected judge tool use')
  grade=json.loads(out.read_text())
  if not all(type(grade[k]) is int and 0<=grade[k]<=v for k,v in LIMITS.items()):
   raise ValueError('Invalid Astra rubric scores')
  grade.update(page=row['page'],design=row['design'],total=sum(grade[k] for k in LIMITS),judge=MODEL,candidate_sha256=digest(candidate),reference_sha256=digest(ref),full_page_sha256=digest(full))
  return grade
