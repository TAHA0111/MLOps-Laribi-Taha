"""Trafic interne au cluster pendant remplacement de pod, rollout et rollback."""
import json
import os
import subprocess
import time

from maroc_connect.common import ROOT, utcnow, write_json

os.environ["KUBECONFIG"] = str(ROOT / "kubeconfig-local")


def kubectl(*args, input_text=None, check=True):
    result = subprocess.run(["kubectl", "-n", "maroc-connect", *args], input=input_text, capture_output=True, text=True)
    if check and result.returncode:
        raise RuntimeError(result.stderr)
    return result.stdout.strip()


client = """import urllib.request,time,json
ok=0;errors=[]
for i in range(240):
 try:
  with urllib.request.urlopen('http://api:8000/ready', timeout=2) as response:
   assert response.status==200;ok+=1
 except Exception as exc: errors.append(type(exc).__name__)
 time.sleep(.25)
print(json.dumps({'success':ok,'errors':errors}))
"""
job_name = "resilience-" + str(int(time.time()))
security = {"runAsNonRoot": True, "runAsUser": 10001, "seccompProfile": {"type": "RuntimeDefault"}}
job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": job_name}, "spec": {"ttlSecondsAfterFinished": 3600,
    "backoffLimit": 0, "template": {"spec": {"restartPolicy": "Never", "automountServiceAccountToken": False,
    "securityContext": security, "containers": [{"name": "client", "image": "maroc-connect-api:local",
    "imagePullPolicy": "IfNotPresent", "command": ["python", "-c", client],
    "resources": {"requests": {"cpu": "20m", "memory": "64Mi"}, "limits": {"cpu": "100m", "memory": "128Mi"}},
    "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}}}]}}}}
kubectl("create", "-f", "-", input_text=json.dumps(job))
kubectl("wait", "--for=condition=ready", "pod", "-l", f"job-name={job_name}", "--timeout=90s")
pods = json.loads(kubectl("get", "pods", "-l", "app=api", "-o", "json"))["items"]
deleted = pods[0]["metadata"]["name"]
kubectl("delete", "pod", deleted, "--wait=false")
kubectl("rollout", "status", "deployment/api", "--timeout=120s")
kubectl("rollout", "restart", "deployment/api")
kubectl("rollout", "status", "deployment/api", "--timeout=120s")
# Une version volontairement introuvable ne remplace pas les pods sains (maxUnavailable=0).
kubectl("set", "image", "deployment/api", "api=maroc-connect-api:deliberately-missing")
time.sleep(3)
kubectl("rollout", "undo", "deployment/api")
kubectl("rollout", "status", "deployment/api", "--timeout=120s")
kubectl("wait", "--for=condition=complete", f"job/{job_name}", "--timeout=120s")
traffic = json.loads(kubectl("logs", f"job/{job_name}"))
report = {"checked_at": utcnow(), "deleted_pod": deleted, "rollout": "completed", "rollback": "completed",
          "traffic": traffic, "scope": "Cluster local, requêtes readiness internes, pas un SLA de production."}
write_json(ROOT / "reports/k8s-resilience.json", report)
assert traffic["success"] == 240 and not traffic["errors"], report
print(json.dumps(report, indent=2))
