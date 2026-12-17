import argparse,json,os,sys,urllib.request
WEIGHTS={"auth":25,"security":25,"migration":25,"database":20,"deploy":20,"docker":15,"workflow":15,"config":15,"registration":10,"requirements":10}
def heuristic(files,passed,history):
 score=0; why=[]; joined=" ".join(files).lower()
 for term,w in WEIGHTS.items():
  if term in joined: score+=w; why.append(f"Changed paths contain {term} (+{w})")
 if not passed: score+=50; why.append("Tests failed (+50)")
 fails=sum(x.get("result")=="failed" for x in history.get("recent_deployments",[]))
 if fails: score+=min(20,10*fails); why.append(f"{fails} recent deployment failure(s)")
 score=min(score,100); return {"risk_score":score,"risk_level":"high" if score>=60 else "medium" if score>=30 else "low","rationale":why or ["No high-risk indicators"],"recommended_checks":["Run full regression tests","Verify staging /health endpoint"]}
def llm_assess(files,passed,history):
 prompt={"task":"Assess deployment risk for a FastAPI student-registration application. Return JSON only: risk_score integer 0-100, rationale array, recommended_checks array. Consider changed files, test outcome, and previous deployment failures. Be conservative.","changed_files":files,"tests_passed":passed,"deployment_history":history}
 body=json.dumps({"model":os.getenv("OPENAI_MODEL","gpt-4.1-mini"),"input":json.dumps(prompt)}).encode()
 req=urllib.request.Request("https://api.openai.com/v1/responses",data=body,headers={"Authorization":"Bearer "+os.environ["OPENAI_API_KEY"],"Content-Type":"application/json"})
 with urllib.request.urlopen(req,timeout=45) as res: data=json.load(res)
 out=data.get("output_text")
 if not out:
  out=next(c["text"] for item in data.get("output",[]) for c in item.get("content",[]) if c.get("type")=="output_text")
 result=json.loads(out); score=max(0,min(100,int(result["risk_score"])))
 result["risk_score"]=score; result["risk_level"]="high" if score>=60 else "medium" if score>=30 else "low"; return result
def main():
 p=argparse.ArgumentParser(); p.add_argument('--changed-files',default=''); p.add_argument('--tests-passed',choices=['true','false'],required=True); p.add_argument('--history',default='deployment_history.json'); p.add_argument('--output',default='risk_assessment.json'); a=p.parse_args()
 files=[x for x in a.changed_files.splitlines() if x.strip()]; passed=a.tests_passed=='true'
 try: history=json.load(open(a.history,encoding='utf-8'))
 except FileNotFoundError: history={"recent_deployments":[]}
 mode='llm'
 try:
  if not os.getenv('OPENAI_API_KEY'): raise RuntimeError('OPENAI_API_KEY is not configured')
  result=llm_assess(files,passed,history)
 except Exception as e:
  mode='heuristic_fallback'; result=heuristic(files,passed,history); result['fallback_reason']=str(e)
 result.update({"assessment_mode":mode,"changed_files":files,"tests_passed":passed}); json.dump(result,open(a.output,'w',encoding='utf-8'),indent=2); print(json.dumps(result,indent=2))
 if result['risk_level']=='high' or not passed: sys.exit(2)
if __name__=='__main__': main()
