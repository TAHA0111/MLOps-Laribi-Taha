"""Charge HTTP bornée sur /ready pour vérifier le HPA du seul cluster local dédié."""
import json
import os
import subprocess
import time
from pathlib import Path

from maroc_connect.common import utcnow, write_json

ROOT = Path(__file__).resolve().parents[1]
os.environ["KUBECONFIG"] = str(ROOT / "kubeconfig-local")


def k(*args, data=None):
    result = subprocess.run(["kubectl", *args], input=data, capture_output=True, text=True, check=True)
    return result.stdout


if k("config", "current-context").strip() != "kind-maroc-connect":
    raise RuntimeError("Ce test est limité au contexte kind-maroc-connect.")
namespace = "maroc-connect"
deployment = json.loads(k("-n", namespace, "get", "deployment", "api", "-o", "json"))
image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
minimum = json.loads(k("-n", namespace, "get", "hpa", "api", "-o", "json"))["spec"]["minReplicas"]
print("Précondition : attendre deux observations stables au minimum du HPA avant la charge", flush=True)
stable = 0
for _ in range(30):
    deployment = json.loads(k("-n", namespace, "get", "deployment", "api", "-o", "json"))
    if deployment["spec"]["replicas"] == deployment["status"].get("readyReplicas", 0) == minimum:
        stable += 1
        if stable >= 2:
            break
    else:
        stable = 0
    time.sleep(15)
else:
    raise SystemExit("Le déploiement ne s'est pas stabilisé avant la charge.")
initial = deployment["status"].get("readyReplicas", 0)
client = r'''
import concurrent.futures,json,time,httpx
until=time.monotonic()+150
def work(_):
 ok=0;errors=0;samples=[]
 with httpx.Client(timeout=3) as c:
  while time.monotonic()<until:
   try:
    r=c.get('http://api:8000/ready')
    if r.status_code==200:ok+=1
    else:
     errors+=1
     if len(samples)<5:samples.append({'type':'http','status':r.status_code})
   except Exception as e:
    errors+=1
    if len(samples)<5:samples.append({'type':type(e).__name__,'detail':str(e)[:180]})
 return ok,errors,samples
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
 results=list(pool.map(work,range(12)))
print(json.dumps({'success':sum(x[0] for x in results),'errors':sum(x[1] for x in results),'error_samples':[e for x in results for e in x[2]],'duration_seconds':150,'route':'/ready','concurrency':12}),flush=True)
'''
name = "hpa-demo-" + str(int(time.time()))
job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": namespace},
       "spec": {"ttlSecondsAfterFinished": 3600, "backoffLimit": 0,
                "template": {"metadata": {"labels": {"app": "hpa-demo"}}, "spec": {
                    "restartPolicy": "Never", "automountServiceAccountToken": False,
                    "securityContext": {"runAsNonRoot": True, "runAsUser": 10001,
                                        "seccompProfile": {"type": "RuntimeDefault"}},
                    "containers": [{"name": "client", "image": image, "imagePullPolicy": "IfNotPresent",
                                    "command": ["python", "-c", client],
                                    "resources": {"requests": {"cpu": "100m", "memory": "96Mi"},
                                                  "limits": {"cpu": "500m", "memory": "192Mi"}},
                                    "securityContext": {"allowPrivilegeEscalation": False,
                                                        "readOnlyRootFilesystem": True,
                                                        "capabilities": {"drop": ["ALL"]}}}]}}}}
k("create", "-f", "-", data=json.dumps(job))
snapshots = []
deadline = time.monotonic() + 420
traffic = None
print(f"HPA : début, {initial} répliques disponibles ; charge /ready limitée à 150 s", flush=True)
while time.monotonic() < deadline:
    hpa = json.loads(k("-n", namespace, "get", "hpa", "api", "-o", "json"))
    deployment = json.loads(k("-n", namespace, "get", "deployment", "api", "-o", "json"))
    status = hpa.get("status", {})
    snap = {"at": utcnow(), "ready": deployment["status"].get("readyReplicas", 0),
            "replicas": deployment["spec"]["replicas"], "desired": status.get("desiredReplicas"),
            "metrics": status.get("currentMetrics", [])}
    snapshots.append(snap)
    print(json.dumps(snap, ensure_ascii=False), flush=True)
    state = json.loads(k("-n", namespace, "get", "job", name, "-o", "json"))["status"]
    if state.get("failed"):
        raise RuntimeError(k("-n", namespace, "logs", "job/" + name))
    if state.get("succeeded"):
        if traffic is None:
            traffic = json.loads(k("-n", namespace, "logs", "job/" + name))
        if snap["ready"] == snap["replicas"] == hpa["spec"]["minReplicas"]:
            break
    time.sleep(15)
peak = max(s["replicas"] for s in snapshots)
report = {"checked_at": utcnow(), "context": "kind-maroc-connect", "initial_ready": initial,
          "max_observed_replicas": peak, "final_ready": snapshots[-1]["ready"],
          "scaled_up": peak > initial, "scaled_down_to_min": snapshots[-1]["replicas"] == 2,
          "traffic": traffic, "snapshots": snapshots,
          "scope": "Charge HTTP interne sur /ready ; validation du mécanisme HPA, pas un benchmark de prévision ni un SLA public."}
report["passed"] = bool(report["scaled_up"] and report["scaled_down_to_min"] and traffic and traffic["success"] > 0 and traffic["errors"] == 0)
write_json(ROOT / "reports/hpa-validation.json", report)
print(json.dumps({key: value for key, value in report.items() if key != "snapshots"}, ensure_ascii=False, indent=2), flush=True)
if not report["passed"]:
    raise SystemExit("HPA non validé : examiner reports/hpa-validation.json")
