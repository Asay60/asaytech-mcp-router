"""ASAYTECH MCP Router: deterministic, offline capability planning."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = re.compile(r"[a-z][a-z0-9_.-]{0,63}\Z")
STATUS_PRIORITY = {"mock_ready": 0, "needs_clarification": 1, "approval_required": 2, "denied": 3}
MAX_FILE_BYTES = 1_000_000

class ValidationError(ValueError):
    """Invalid local input; never silently recover by relaxing policy."""

def _duplicates(pairs):
    result={}
    for key, value in pairs:
        if key in result:
            raise ValidationError("Duplicate JSON key")
        result[key]=value
    return result

def _constant(value):
    raise ValidationError("Non-finite JSON numbers are not supported")

def load_json(path):
    path=Path(path)
    with path.open("rb") as handle:
        raw=handle.read(MAX_FILE_BYTES + 1)
    if len(raw)>MAX_FILE_BYTES:
        raise ValidationError("JSON input exceeds size limit")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_duplicates, parse_constant=_constant)

def canonical_digest(value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()

def _name(value):
    return isinstance(value,str) and NAME.fullmatch(value) is not None

def _object(value, keys):
    return isinstance(value,dict) and set(value)==set(keys)

def _schema(schema):
    if not isinstance(schema,dict) or not _object(schema,("type","properties","required","additionalProperties")):
        return False
    props=schema["properties"]
    required=schema["required"]
    if (schema["type"]!="object" or schema["additionalProperties"] is not False
        or not isinstance(props,dict) or not 1<=len(props)<=12
        or not isinstance(required,list) or not all(isinstance(x,str) for x in required)
        or len(required)!=len(set(required)) or not set(required)<=set(props)):
        return False
    for key, rule in props.items():
        if not _name(key) or not isinstance(rule,dict):
            return False
        if rule.get("type")=="string":
            if not _object(rule,("type","minLength","maxLength")):
                return False
            a,b=rule["minLength"],rule["maxLength"]
            if type(a) is not int or type(b) is not int or not 0<=a<=b<=4096:
                return False
        elif rule.get("type")=="integer":
            if not _object(rule,("type","minimum","maximum")):
                return False
            a,b=rule["minimum"],rule["maximum"]
            if type(a) is not int or type(b) is not int or not -1_000_000<=a<=b<=1_000_000:
                return False
        elif rule.get("type")=="boolean":
            if not _object(rule,("type",)):
                return False
        else:
            return False
    return True

def _arguments_valid(args,schema):
    if not isinstance(args,dict):
        return False
    props=schema["properties"]
    if not set(schema["required"])<=set(args)<=set(props):
        return False
    for name,value in args.items():
        r=props[name]
        if r["type"]=="string":
            if not isinstance(value,str) or not r["minLength"]<=len(value)<=r["maxLength"]:
                return False
            if any(ord(c)<32 for c in value):
                return False
        elif r["type"]=="integer":
            if type(value) is not int or not r["minimum"]<=value<=r["maximum"]:
                return False
        elif type(value) is not bool:
            return False
    return True

def _validate_policy(policy):
    if (not _object(policy,("version","roles","capabilities")) or type(policy["version"]) is not int
        or policy["version"]!=1 or not isinstance(policy["roles"],dict)
        or not isinstance(policy["capabilities"],dict)
        or not 1<=len(policy["roles"])<=40 or not 1<=len(policy["capabilities"])<=100):
        raise ValidationError("Invalid policy structure")
    for role, definition in policy["roles"].items():
        if (not _name(role) or not _object(definition,("terms",))
            or not isinstance(definition["terms"],list)
            or not 1<=len(definition["terms"])<=50
            or not all(isinstance(x,str) and 1<=len(x)<=80 and _tokens(x) for x in definition["terms"])):
            raise ValidationError("Invalid role terms")
    for capability, definition in policy["capabilities"].items():
        if (not _name(capability) or not _object(definition,("role","effect","allow_mock_read","schema","bindings"))
            or not isinstance(definition["role"],str) or definition["role"] not in policy["roles"]
            or definition["effect"] not in ("read","external_action")
            or type(definition["allow_mock_read"]) is not bool or not _schema(definition["schema"])
            or not isinstance(definition["bindings"],list) or not 1<=len(definition["bindings"])<=20):
            raise ValidationError("Invalid capability")
        seen=set()
        for binding in definition["bindings"]:
            if (not _object(binding,("server","tool","priority")) or not _name(binding["server"])
                or not _name(binding["tool"]) or type(binding["priority"]) is not int
                or not 1<=binding["priority"]<=1000):
                raise ValidationError("Invalid binding")
            key=(binding["server"],binding["tool"])
            if key in seen:
                raise ValidationError("Duplicate policy binding")
            seen.add(key)

def discover(catalog):
    """Index exported MCP tools/list descriptors by server-qualified name.

    Never trust tool descriptions or annotations as permission grants.
    An unsupported schema is visible but cannot match a policy binding.
    """
    if not isinstance(catalog,list) or len(catalog)>500:
        raise ValidationError("Catalog must be a bounded array")
    index={}
    for row in catalog:
        if (not isinstance(row,dict) or not _name(row.get("server"))
            or not _name(row.get("name")) or not isinstance(row.get("inputSchema"),dict)):
            raise ValidationError("Malformed catalog entry")
        key=row["server"]+"::"+row["name"]
        if key in index:
            raise ValidationError("Duplicate server-qualified tool")
        index[key]={"server":row["server"],"tool":row["name"],"schema":row["inputSchema"]}
    return dict(sorted(index.items()))

def _tokens(text):
    text=unicodedata.normalize("NFKC",text).casefold().replace("\u0307","")
    return re.findall(r"[^\W_]+",text,re.UNICODE)

def suggest(query,policy):
    """Suggest a role only; natural language is never executed or parsed into arguments."""
    _validate_policy(policy)
    if not isinstance(query,str) or len(query)>2000:
        raise ValidationError("Query must be at most 2000 characters")
    tokens=_tokens(query)
    matches={}
    for role,definition in policy["roles"].items():
        hit=[]
        for term in definition["terms"]:
            t=_tokens(term)
            if any(tokens[i:i+len(t)]==t for i in range(len(tokens))):
                hit.append(term)
        if hit:
            matches[role]=sorted(set(hit))
    scores={r:len(m) for r,m in matches.items()}
    if not scores:
        return {"status":"unmatched","role":None,"matches":{}}
    top=max(scores.values())
    winners=sorted(r for r,s in scores.items() if s==top)
    return {"status":"suggested" if len(winners)==1 else "ambiguous",
            "role":winners[0] if len(winners)==1 else None,"matches":matches}

def _validate_request(request):
    if not _object(request,("steps",)) or not isinstance(request["steps"],list) or not 1<=len(request["steps"])<=20:
        raise ValidationError("Request needs 1–20 explicit steps")
    seen=set()
    for step in request["steps"]:
        if not _object(step,("id","capability","arguments")) or not _name(step["id"]) or not _name(step["capability"]):
            raise ValidationError("Malformed request step")
        if step["id"] in seen:
            raise ValidationError("Duplicate request step ID")
        seen.add(step["id"])

def plan(request,policy,catalog):
    _validate_policy(policy)
    _validate_request(request)
    discovered=discover(catalog)
    output=[]
    for step in request["steps"]:
        wanted=step["capability"]
        record={"id":step["id"],"capability":wanted,"role":None,"provider":None,"status":"denied","reason":None,"trace":[]}
        output.append(record)
        rule=policy["capabilities"].get(wanted)
        if rule is None:
            record["reason"]="capability_not_allowlisted"
            continue
        record["role"]=rule["role"]
        record["effect"]=rule["effect"]
        if not _arguments_valid(step["arguments"],rule["schema"]):
            record["reason"]="arguments_rejected"
            continue
        eligible=[]
        for b in sorted(rule["bindings"],key=lambda x:(x["priority"],x["server"],x["tool"])):
            key=b["server"]+"::"+b["tool"]
            candidate=discovered.get(key)
            if candidate is None:
                reason="not_discovered"
            elif not _schema(candidate["schema"]) or canonical_digest(candidate["schema"])!=canonical_digest(rule["schema"]):
                reason="schema_mismatch"
            else:
                eligible.append((b["priority"],key))
                reason="eligible"
            record["trace"].append({"provider":key,"priority":b["priority"],"reason":reason})
        if not eligible:
            record["reason"]="no_trusted_provider"
            continue
        minimum=eligible[0][0]
        winners=[key for priority,key in eligible if priority==minimum]
        if len(winners)!=1:
            record["status"]="needs_clarification"
            record["reason"]="equal_priority"
            continue
        record["provider"]=winners[0]
        if rule["effect"]!="read":
            record["status"]="approval_required"
            record["reason"]="external_action_never_runs_in_demo"
        elif not rule["allow_mock_read"]:
            record["reason"]="read_not_permitted"
        else:
            record["status"]="mock_ready"
            record["reason"]="explicit_read_binding"
    status=max((s["status"] for s in output),key=lambda x:STATUS_PRIORITY[x])
    # Descriptions, annotations and catalog ordering are excluded from fingerprints.
    fingerprint=canonical_digest({"request":request,"policy":policy,"catalog":discovered})
    return {"status":status,"plan_id":fingerprint,"steps":output,"mode":"simulation_only"}

# Explicit local function bindings; no dynamic subprocesses, imports or networking.
def _search(rows,query):
    key=query.casefold()
    return [dict(row) for row in rows if key in (row["title"]+" "+row["text"]).casefold()]

def _exact(rows,field,value):
    return [dict(r) for r in rows if str(r[field]).casefold()==value.casefold()]

MOCK_ADAPTERS={
    ("docs.search","handbook::search"):lambda args,data:_search(data["handbook"],args["query"]),
    ("docs.search","archive::search"):lambda args,data:_search(data["archive"],args["query"]),
    ("repo.read_issue","repository::get_issue"):lambda args,data:_exact(data["repository"],"id",args["issue_id"]),
    ("support.lookup_policy","support::lookup_policy"):lambda args,data:_exact(data["support"],"topic",args["topic"]),
    ("ops.list_inventory","operations::list_inventory"):lambda args,data:_exact(data["operations"],"category",args["category"]),
}

def execute_mock(request,policy,catalog,dataset):
    """Recompute the plan and preflight the whole batch before returning fixture reads."""
    compiled=plan(request,policy,catalog)
    result={"status":compiled["status"],"plan":compiled,"results":[],"mode":"simulation_only"}
    if compiled["status"]!="mock_ready":
        return result
    for record in compiled["steps"]:
        if (record["capability"],record["provider"]) not in MOCK_ADAPTERS:
            result["status"]="denied"
            result["reason"]="no_mock_adapter"
            return result
    values=[]
    try:
        for step,record in zip(request["steps"],compiled["steps"]):
            fn=MOCK_ADAPTERS[(record["capability"],record["provider"])]
            value=fn(step["arguments"],dataset)
            values.append({"id":step["id"],"provider":record["provider"],"value":value})
    except (KeyError,TypeError,ValueError,AttributeError):
        result["status"]="denied"
        result["reason"]="invalid_mock_dataset"
        return result
    result["status"]="completed_mock"
    result["results"]=values
    return result

def audit_record(result):
    """Project an execute_mock result onto a fixed set of decision fields."""
    compiled = result["plan"]
    fields = ("id", "capability", "status", "provider", "reason")
    record = {
        "mode": result["mode"],
        "status": result["status"],
        "plan_id": compiled["plan_id"],
        "steps": [{key: step[key] for key in fields} for step in compiled["steps"]],
    }
    if "reason" in result:
        record["reason"] = result["reason"]
    return record


def demo(policy, catalog):
    dataset = load_json(ROOT / "fixtures" / "mock_data.json")
    examples = ROOT / "examples"
    read = execute_mock(load_json(examples / "read-request.json"), policy, catalog, dataset)
    blocked = execute_mock(load_json(examples / "approval-request.json"), policy, catalog, dataset)
    return {"read": audit_record(read), "blocked": audit_record(blocked)}


def main(argv=None):
    parser=argparse.ArgumentParser(description="Offline multi-MCP planning and mock adapter harness")
    parser.add_argument("--policy",type=Path,default=ROOT/"fixtures"/"policy.json")
    parser.add_argument("--catalog",type=Path,default=ROOT/"fixtures"/"catalog.json")
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("discover",help="List qualified tool names and schemas from a local fixture")
    suggest_parser=sub.add_parser("suggest",help="Suggest a specialist only")
    suggest_parser.add_argument("query")
    plan_parser=sub.add_parser("plan",help="Dry-run an explicit capability request")
    plan_parser.add_argument("request",type=Path)
    sub.add_parser("demo", help="Show audit summaries for both bundled examples")
    run_parser = sub.add_parser("run", help="Run read-only synthetic fixtures; no real MCP")
    audit_parser = sub.add_parser("audit", help="Run a mock batch and show only decision metadata")
    for command in (run_parser, audit_parser):
        command.add_argument("request", type=Path)
        command.add_argument("--dataset", type=Path, default=ROOT/"fixtures"/"mock_data.json")
    audit_parser.add_argument("--output", type=Path, help="Also create a new local JSON file")
    args=parser.parse_args(argv)
    try:
        if args.command=="discover":
            result={"status":"catalog_loaded","tools":discover(load_json(args.catalog))}
        elif args.command=="suggest":
            result=suggest(args.query,load_json(args.policy))
        elif args.command == "demo":
            summaries = demo(load_json(args.policy), load_json(args.catalog))
            print(json.dumps(summaries, indent=2, sort_keys=True))
            if (summaries["read"]["status"] == "completed_mock"
                    and summaries["blocked"]["status"] == "approval_required"):
                return 0
            return 2
        else:
            request=load_json(args.request)
            policy=load_json(args.policy)
            catalog=load_json(args.catalog)
            if args.command=="plan":
                result=plan(request,policy,catalog)
            else:
                result=execute_mock(request,policy,catalog,load_json(args.dataset))
                if args.command == "audit":
                    result = audit_record(result)
        rendered = json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True)
        if args.command == "audit" and args.output is not None:
            with args.output.open("x", encoding="utf-8", newline="\n") as output:
                output.write(rendered + "\n")
        print(rendered)
        return 0 if result["status"] in {"catalog_loaded","suggested","mock_ready","completed_mock"} else 2
    except (OSError,UnicodeError,ValueError,TypeError,RecursionError):
        # Do not echo raw requests, paths or possible private values to logs.
        print(json.dumps({"status":"invalid_input","mode":"simulation_only"}),file=sys.stderr)
        return 2

if __name__=="__main__":
    raise SystemExit(main())
