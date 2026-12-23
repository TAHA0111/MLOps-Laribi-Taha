"""Vérifie une connexion Redis autorisée puis refusée par la politique réelle."""
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from maroc_connect.common import utcnow, write_json

ROOT = Path(__file__).resolve().parents[1]
os.environ["KUBECONFIG"] = str(ROOT / "kubeconfig-local")


def k(*args, data=None):
    return subprocess.run(["kubectl", *args], input=data, capture_output=True, text=True, check=True).stdout


if k("config", "current-context").strip() != "kind-maroc-connect":
    raise RuntimeError("Test limité au contexte kind-maroc-connect.")
ns = "maroc-connect"
existing = json.loads(k("-n", ns, "get", "networkpolicy", "-o", "json"))["items"]
if any(p["metadata"]["name"] == "redis-internal" for p in existing):
    raise SystemExit("Politique déjà active : conserver le rapport initial ; ne pas retirer la protection pour rejouer la baseline.")
deployment = json.loads(k("-n", ns, "get", "deployment", "api", "-o", "json"))
image = deployment["spec"]["template"]["spec"]["containers"][0]["image"]
name = "network-policy-demo-" + str(int(time.time()))
job = {"apiVersion": "batch/v1", "kind": "Job", "metadata": {"name": name, "namespace": ns},
       "spec": {"ttlSecondsAfterFinished": 600, "backoffLimit": 0,
                "template": {"metadata": {"labels": {"app": "network-policy-demo"}}, "spec": {
                    "restartPolicy": "Never", "automountServiceAccountToken": False,
                    "securityContext": {"runAsNonRoot": True, "runAsUser": 10001,
                                        "seccompProfile": {"type": "RuntimeDefault"}},
                    "containers": [{"name": "client", "image": image, "imagePullPolicy": "IfNotPresent",
                                    "command": ["python", "-c", "import time;time.sleep(240)"],
                                    "resources": {"requests": {"cpu": "10m", "memory": "32Mi"},
                                                  "limits": {"cpu": "100m", "memory": "96Mi"}},
                                    "securityContext": {"allowPrivilegeEscalation": False,
                                                        "readOnlyRootFilesystem": True,
                                                        "capabilities": {"drop": ["ALL"]}}}]}}}}
k("create", "-f", "-", data=json.dumps(job))
k("-n", ns, "wait", "--for=condition=ready", "pod", "-l", "job-name=" + name, "--timeout=60s")
pod = json.loads(k("-n", ns, "get", "pods", "-l", "job-name=" + name, "-o", "json"))["items"][0]["metadata"]["name"]
probe = r'''
import socket,json
try:
 with socket.create_connection(('redis',6379),timeout=3) as s:
  s.sendall(b'*1\r\n$4\r\nPING\r\n'); answer=s.recv(100).decode()
 print(json.dumps({'connected':True,'pong':answer.strip()=='+PONG'}))
except (OSError,TimeoutError) as e:
 print(json.dumps({'connected':False,'error':type(e).__name__}))
'''
before = json.loads(k("-n", ns, "exec", pod, "--", "python", "-c", probe))
if not before.get("pong"):
    raise RuntimeError("La baseline Redis ne fonctionne pas avant la politique.")
policy = ROOT / "deploy/k8s/network-policy.yaml"
k("apply", "-f", str(policy))
after = None
for _ in range(8):
    after = json.loads(k("-n", ns, "exec", pod, "--", "python", "-c", probe))
    if not after["connected"]:
        break
    time.sleep(2)
allowed = json.loads(k("-n", ns, "exec", "deployment/api", "--", "python", "-c", probe))
report = {"checked_at": utcnow(), "context": "kind-maroc-connect", "policy": "redis-internal",
          "policy_sha256": hashlib.sha256(policy.read_bytes()).hexdigest(),
          "test_client_pod": pod, "before_policy": before, "unauthorized_after_policy": after,
          "authorized_api_after_policy": allowed,
          "passed": bool(before.get("pong") and not after["connected"] and allowed.get("pong")),
          "scope": "Connexions TCP neuves dans le même namespace ; seul app=api accède à Redis. Aucun remplacement du CNI."}
write_json(ROOT / "reports/network-policy-validation.json", report)
print(json.dumps(report, ensure_ascii=False, indent=2))
if not report["passed"]:
    raise SystemExit("Application effective de la NetworkPolicy non validée.")
