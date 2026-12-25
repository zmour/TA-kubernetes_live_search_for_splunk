"""Reads the Kubernetes API at search time. Only GET calls."""
import json
import re

import ta_core

KINDS = {"pods": "api/v1", "nodes": "api/v1", "services": "api/v1", "events": "api/v1", "namespaces": "api/v1", "persistentvolumes": "api/v1", "persistentvolumeclaims": "api/v1", "replicationcontrollers": "api/v1", "serviceaccounts": "api/v1", "resourcequotas": "api/v1",
         "endpoints": "api/v1", "deployments": "apis/apps/v1", "statefulsets": "apis/apps/v1", "daemonsets": "apis/apps/v1", "replicasets": "apis/apps/v1", "jobs": "apis/batch/v1", "cronjobs": "apis/batch/v1", "ingresses": "apis/networking.k8s.io/v1", "networkpolicies": "apis/networking.k8s.io/v1",
         "horizontalpodautoscalers": "apis/autoscaling/v2", "poddisruptionbudgets": "apis/policy/v1", "roles": "apis/rbac.authorization.k8s.io/v1", "rolebindings": "apis/rbac.authorization.k8s.io/v1", "clusterroles": "apis/rbac.authorization.k8s.io/v1", "clusterrolebindings": "apis/rbac.authorization.k8s.io/v1"}
CLUSTER = {"nodes", "namespaces", "persistentvolumes", "clusterroles", "clusterrolebindings"}
NAME = re.compile(r"[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?")


def flat(value, prefix="", out=None):
    """{"a": {"b": 1}} gives {"a.b": 1}. A list of simple values becomes a multivalue field."""
    out = {} if out is None else out
    for k, v in value.items():
        name = prefix + k
        if isinstance(v, dict):
            flat(v, name + ".", out)
        elif isinstance(v, list):
            if any(isinstance(x, (dict, list)) for x in v):
                out[name] = json.dumps(v, ensure_ascii=False)
            else:
                out[name] = [text(x) for x in v if x is not None]
        elif v is not None:
            out[name] = text(v)
    return out


def text(v):
    return "true" if v is True else "false" if v is False else v if isinstance(v, str) else json.dumps(v)


def summary(rec):
    """The questions people ask first, with short names."""
    status, out = rec.get("status") or {}, {}
    if not isinstance(status, dict):
        return out
    boxes = status.get("containerStatuses") or []
    if boxes:
        out["ready"] = "%d/%d" % (sum(1 for c in boxes if c.get("ready")), len(boxes))
        out["restarts"] = str(sum(c.get("restartCount") or 0 for c in boxes))
        why = [(c.get("state") or {}).get(k, {}).get("reason") for c in boxes for k in ("waiting", "terminated") if k in (c.get("state") or {})]
        out["reason"] = [w for w in why if w]
    for c in status.get("conditions") or []:
        if c.get("type") == "Ready":
            out["condition_ready"] = c.get("status")
    if status.get("phase"):
        out["phase"] = status["phase"]
    return out


def check(value, what):
    if value and not NAME.fullmatch(value):
        raise ta_core.ApiError("Unexpected %s" % what)
    return value


def rows(account, http, cmd, when):
    base, kw = account["url"].rstrip("/"), {"headers": {"Authorization": "Bearer " + account["api_token"], "Accept": "application/json"}}
    if account.get("ca_file"):
        kw["verify"] = account["ca_file"]
    ns, kind = check(cmd.namespace, "namespace"), (cmd.kind or "").lower()
    if cmd.pod:
        if not ns:
            raise ta_core.ApiError("Give the namespace of the pod")
        params = {"timestamps": "true", "tailLines": cmd.limit}
        if cmd.container:
            params["container"] = check(cmd.container, "container")
        if cmd.previous:
            params["previous"] = "true"
        text = http.call("GET", "%s/api/v1/namespaces/%s/pods/%s/log" % (base, ns, check(cmd.pod, "pod")), params=params, **kw).text
        for line in text.splitlines():
            stamp, _, message = line.partition(" ")
            row = {"_raw": message, "namespace": ns, "pod": cmd.pod, "sourcetype": "kubernetes:log"}
            t = ta_core.parse_ts(stamp)
            if t is not None:
                row["_time"] = t
            yield row
        return
    if kind in ("secrets", "secret", "configmaps", "configmap"):
        raise ta_core.ApiError("Secrets and config maps are never read")
    if kind not in KINDS:
        raise ta_core.ApiError("Unknown kind. Use one of: " + ", ".join(sorted(KINDS)))
    path = "%s/%s/%s%s" % (base, KINDS[kind], "namespaces/%s/" % ns if ns and kind not in CLUSTER else "", kind)
    params, sent = {"limit": min(500, cmd.limit)}, 0
    if cmd.label:
        params["labelSelector"] = cmd.label
    if cmd.field:
        params["fieldSelector"] = cmd.field
    while True:
        body = http.json("GET", path, params=params, **kw) or {}
        for rec in body.get("items") or []:
            meta = rec.get("metadata") or {}
            meta.pop("managedFields", None)
            (meta.get("annotations") or {}).pop("kubectl.kubernetes.io/last-applied-configuration", None)
            row = flat(rec)
            row.update({"kind": kind, "name": meta.get("name"), "namespace": meta.get("namespace") or "", "sourcetype": "kubernetes:object", "_raw": json.dumps(rec, ensure_ascii=False)})
            row.update(summary(rec))
            t = ta_core.parse_ts(rec.get("lastTimestamp") or meta.get("creationTimestamp"))
            if t is not None:
                row["_time"] = t
            yield row
            sent += 1
            if sent >= cmd.limit:
                return
        nxt = (body.get("metadata") or {}).get("continue")
        if not nxt:
            return
        params["continue"] = nxt
