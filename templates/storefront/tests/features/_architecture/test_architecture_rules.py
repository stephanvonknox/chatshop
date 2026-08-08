"""Executable checks for the layering rules in architecture-new.md, scoped to
backend/features/<feature>/{adapters,domains,usecases}/. Trivially green today
(no features exist yet) -- becomes the permanent CI gate from feature 1 (blog)
onward. See architecture-new.md SS5, SS6, SS8, SS9, SS11 for the prose rules
these checks encode; SS15 exempts the subsystems this repo doesn't use
(queue, FastAPI/Pydantic, multi-tenancy, encryption) so those aren't checked.
"""
import glob
import os
import re

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
FEATURES_GLOB = os.path.join(REPO_ROOT, "backend", "features", "*")


def _files(*parts):
    return sorted(glob.glob(os.path.join(FEATURES_GLOB, *parts)))


def _rel(path):
    return os.path.relpath(path, REPO_ROOT)


def _lines(path):
    with open(path, encoding="utf-8") as f:
        return f.readlines()


# SS5.1 closed operations verb set (domains/) -- flattened from the doc's table.
OPERATION_VERBS = sorted({
    "find", "get", "list", "count", "search", "fetch", "bulk_find", "scan", "exists", "rank", "suggest",
    "create", "bulk_create", "record", "insert", "update", "bulk_update", "patch", "delete", "bulk_delete",
    "soft_delete", "remove", "save", "bulk_save", "upsert", "append", "prepend", "replace", "assign",
    "supersede", "void", "reverse",
    "apply", "transition", "mark", "unmark", "set", "unset", "toggle", "enable", "disable", "activate",
    "deactivate", "suspend", "resume", "arcworkshop", "unarcworkshop", "approve", "reject", "publish", "unpublish",
    "grant", "revoke", "lock", "unlock", "open", "close", "start", "stop", "pause", "renew",
    "build", "compute", "calculate", "derive", "resolve", "lookup", "normalize", "serialize", "deserialize",
    "format", "parse", "validate", "check", "verify", "assert", "ensure", "generate",
    "encrypt", "decrypt", "hash", "sign", "verify_signature", "encode", "decode", "compress", "decompress",
    "convert", "map", "translate", "render", "merge", "split", "join", "flatten", "unflatten", "clone", "copy",
    "cache", "invalidate", "read", "write", "load", "store", "upload", "download", "stream", "pipe", "batch",
    "flush",
    "process", "dispatch", "send", "receive", "enqueue", "dequeue", "schedule", "cancel", "retry", "sync",
    "refresh", "replicate", "reindex", "migrate", "route", "handle", "execute", "run", "trigger", "emit",
    "subscribe", "observe",
    "allocate", "issue", "mint", "next",
    "aggregate", "pivot", "project",
    "establish", "rotate",
}, key=len, reverse=True)

# SS5.2 closed orchestrator verb set (usecases/).
ORCHESTRATOR_VERBS = sorted({
    "process", "dispatch", "handle", "route", "verify", "sync", "refresh", "replicate", "reindex", "migrate",
    "reconcile", "bootstrap", "teardown", "cleanup", "coordinate", "replay", "deduplicate", "quarantine",
    "finalize", "rollback", "reconstruct", "detect", "compensate", "settle",
    "list", "get", "find", "count", "search", "fetch",
    "send", "receive", "enqueue", "dequeue", "schedule", "cancel", "retry", "emit", "subscribe", "observe",
    "deliver", "handoff", "escalate", "forward",
    "grant", "revoke", "approve", "reject", "authorize", "rotate", "challenge",
    "federate", "import", "export", "pull", "push",
    "backfill", "repair", "audit", "aggregate", "throttle", "coalesce",
    "trigger", "execute", "run", "probe",
    "spawn", "join", "fan_out", "fan_in",
    "start", "stop", "pause", "resume",
}, key=len, reverse=True)


def _leading_verb_ok(func_name: str, verbs) -> bool:
    if func_name.startswith("_"):
        return True  # private helpers are exempt (SS5.6/SS8)
    for verb in verbs:
        if func_name == verb or func_name.startswith(verb + "_"):
            return True
    return False


def test_domains_are_anemic():
    """SS6: domains/model.py rows have no methods, @property, @validator,
    @classmethod, @staticmethod."""
    violations = []
    for path in _files("domains", "model.py"):
        for i, line in enumerate(_lines(path), start=1):
            if re.match(r"^\s*def [a-zA-Z_]+\(", line) or re.match(
                r"^\s*@(property|validator|classmethod|staticmethod)\b", line
            ):
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "non-anemic domains/model.py rows:\n" + "\n".join(violations)


def test_domains_never_call_other_domains():
    """SS8/SS11: a domains/<root>.py function may not import another aggregate
    submodule (own, peer, or cross-feature) to call it -- only .domains.model
    (row classes) may be imported."""
    violations = []
    for path in _files("domains", "*.py"):
        if os.path.basename(path) == "model.py":
            continue
        for i, line in enumerate(_lines(path), start=1):
            m = re.match(r"^\s*from features\.[a-z_]+\.domains\b", line)
            if m and ".domains.model" not in line:
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "domain-to-domain import (composition belongs in usecases/):\n" + "\n".join(violations)


def test_domains_no_forbidden_imports():
    """SS8: domains/*.py may not import the framework boundary, external
    clients, or logging."""
    forbidden = re.compile(
        r"^\s*(from|import)\s+(flask|fastapi|app\.queue|app\.clients|app\.api|app\.settings|logging)\b"
    )
    violations = []
    for path in _files("domains", "*.py"):
        for i, line in enumerate(_lines(path), start=1):
            if forbidden.match(line):
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "forbidden import in domains/*.py:\n" + "\n".join(violations)


def test_domains_no_commit_or_rollback():
    """SS8: domains/ operations don't own the transaction."""
    violations = []
    for path in _files("domains", "*.py"):
        for i, line in enumerate(_lines(path), start=1):
            if "session.commit()" in line or "session.rollback()" in line:
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "session.commit()/rollback() in domains/*.py:\n" + "\n".join(violations)


def test_domains_operations_use_closed_verb_set():
    """SS5.1/SS5.7: every public domains/<root>.py function is verb-led from
    the closed operations set."""
    violations = []
    for path in _files("domains", "*.py"):
        if os.path.basename(path) == "model.py":
            continue
        for i, line in enumerate(_lines(path), start=1):
            m = re.match(r"^def ([a-zA-Z_][a-zA-Z0-9_]*)\(", line)
            if m and not _leading_verb_ok(m.group(1), OPERATION_VERBS):
                violations.append(f"{_rel(path)}:{i}: def {m.group(1)}(...)")
    assert not violations, "operation name not in SS5.1 closed verb set:\n" + "\n".join(violations)


def test_usecases_never_raise_domain_errors():
    """SS9: orchestrators never raise a domain error."""
    pattern = re.compile(r"raise\s+(NotFoundError|ConflictError|ValidationError|ExternalServiceError)\(")
    violations = []
    for path in _files("usecases", "*.py"):
        for i, line in enumerate(_lines(path), start=1):
            if pattern.search(line):
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "usecases/*.py raises a domain error (SS9 forbids this):\n" + "\n".join(violations)


def test_usecases_no_framework_imports():
    """SS9: usecases/*.py imports no framework types (Flask substitutes
    FastAPI here per the refactor plan's YAGNI decision)."""
    forbidden = re.compile(r"^\s*(from|import)\s+(flask|fastapi)\b")
    violations = []
    for path in _files("usecases", "*.py"):
        for i, line in enumerate(_lines(path), start=1):
            if forbidden.match(line):
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "framework import in usecases/*.py:\n" + "\n".join(violations)


def test_usecases_operations_use_closed_verb_set():
    """SS5.2/SS5.7: every public usecases/<root>.py orchestrator is verb-led
    from the closed orchestrator set."""
    violations = []
    for path in _files("usecases", "*.py"):
        if os.path.basename(path) == "model.py":
            continue
        for i, line in enumerate(_lines(path), start=1):
            m = re.match(r"^def ([a-zA-Z_][a-zA-Z0-9_]*)\(\s*(session|session,\s*ctx|ctx)\b", line)
            if m and not _leading_verb_ok(m.group(1), ORCHESTRATOR_VERBS):
                violations.append(f"{_rel(path)}:{i}: def {m.group(1)}(...)")
    assert not violations, "orchestrator name not in SS5.2 closed verb set:\n" + "\n".join(violations)


def test_no_cross_feature_usecase_imports():
    """SS11: no usecase calls another feature's usecases -- cross-feature
    work goes through the owning feature's domains/<aggregate>.py."""
    violations = []
    for path in _files("usecases", "*.py"):
        own_feature = os.path.basename(os.path.dirname(os.path.dirname(path)))
        for i, line in enumerate(_lines(path), start=1):
            m = re.match(r"^\s*from features\.([a-z_]+)\.usecases\b", line)
            if m and m.group(1) != own_feature:
                violations.append(f"{_rel(path)}:{i}: {line.strip()}")
    assert not violations, "cross-feature usecases import (SS11 forbids this):\n" + "\n".join(violations)


def test_every_init_is_empty():
    """SS2: every __init__.py under backend/features/<feature>/** is empty --
    no re-exports, no __all__, no module-level aliases."""
    violations = []
    for path in glob.glob(os.path.join(FEATURES_GLOB, "**", "__init__.py"), recursive=True):
        if os.path.getsize(path) != 0:
            violations.append(_rel(path))
    assert not violations, "non-empty __init__.py (SS2 requires zero bytes):\n" + "\n".join(violations)


def test_no_fourth_layer_folder():
    """SS7: no services/, use_cases/, repositories/, controllers/,
    aggregates/, handlers/, infra/ folder under any feature."""
    forbidden_names = {"services", "use_cases", "repositories", "controllers", "aggregates", "handlers", "infra"}
    violations = []
    for feature_dir in glob.glob(FEATURES_GLOB):
        if not os.path.isdir(feature_dir):
            continue
        for name in os.listdir(feature_dir):
            if name in forbidden_names:
                violations.append(os.path.join(_rel(feature_dir), name))
    assert not violations, "forbidden fourth-layer folder (SS7):\n" + "\n".join(violations)
