#!/usr/bin/env python3
"""QJar~Coder BrainKit helper. Uses only the Python standard library."""
from __future__ import annotations
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))

def resolve_profile(name: str, profiles: dict, seen=None):
    seen = seen or set()
    if name in seen: raise ValueError(f'Profile inheritance cycle: {name}')
    if name not in profiles: raise ValueError(f'Unknown profile: {name}')
    seen.add(name)
    p = profiles[name]
    files = []
    if 'extends' in p:
        files.extend(resolve_profile(p['extends'], profiles, seen))
    files.extend(p.get('always', []))
    files.extend(p.get('always_extra', []))
    files.extend(p.get('optional', []))
    # stable de-duplication
    result=[]
    for f in files:
        if f not in result: result.append(f)
    seen.remove(name)
    return result

def validate():
    errors=[]; warnings=[]
    required=['brain.md','README.md','QUICKSTART.md','core/INSTRUCTION_MAP.md','policies/authority_and_scope.md','config/profiles.json','tools/qjc_brain.py']
    for item in required:
        if not (ROOT/item).is_file(): errors.append(f'Missing required file: {item}')
    try:
        profiles=read_json(ROOT/'config/profiles.json')
        for name in profiles:
            try:
                for rel in resolve_profile(name,profiles):
                    if not (ROOT/rel).is_file(): errors.append(f'Profile {name} references missing file: {rel}')
            except Exception as e: errors.append(str(e))
    except Exception as e: errors.append(f'Invalid profiles.json: {e}')
    for p in (ROOT/'schemas').glob('*.json'):
        try: read_json(p)
        except Exception as e: errors.append(f'Invalid JSON schema {p.name}: {e}')
    for p in (ROOT/'eval').glob('*.json'):
        try:
            data=read_json(p)
            if not isinstance(data,list): errors.append(f'{p.name} must contain a JSON array')
            else:
                ids=set()
                for item in data:
                    if not all(k in item for k in ('id','category','prompt','expected','forbidden')): errors.append(f'Incomplete evaluation case in {p.name}: {item.get("id","unknown")}')
                    if item.get('id') in ids: errors.append(f'Duplicate evaluation id: {item.get("id")}')
                    ids.add(item.get('id'))
        except Exception as e: errors.append(f'Invalid evaluation file {p.name}: {e}')
    md_files=list(ROOT.rglob('*.md'))
    if len(md_files)<30: warnings.append(f'Only {len(md_files)} Markdown modules found; expected a substantial modular pack.')
    if errors:
        print('VALIDATION: FAIL')
        for x in errors: print('ERROR:',x)
    else: print('VALIDATION: PASS')
    for x in warnings: print('WARNING:',x)
    print(f'Markdown files: {len(md_files)} | JSON schemas: {len(list((ROOT/"schemas").glob("*.json")))} | Profiles: {len(profiles) if "profiles" in locals() else 0}')
    return 1 if errors else 0

def build_prompt(profile, output):
    profiles=read_json(ROOT/'config/profiles.json')
    files=resolve_profile(profile,profiles)
    chunks=[f'# QJar~Coder system prompt bundle\n\nProfile: {profile}\nAgent label: QJar~Coder-3.7-pro-max\n\n> Host policies and actual tool permissions always take precedence.\n']
    missing=[]
    for rel in files:
        path=ROOT/rel
        if not path.is_file(): missing.append(rel); continue
        chunks.append(f'\n\n---\n\n<!-- MODULE: {rel} -->\n\n'+path.read_text(encoding='utf-8'))
    if missing: raise SystemExit('Missing modules: '+', '.join(missing))
    dest=Path(output)
    if not dest.is_absolute(): dest=(Path.cwd()/dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(''.join(chunks),encoding='utf-8')
    print(f'Built {dest} ({len(files)} modules, approximately {dest.stat().st_size} bytes).')
    print('Note: choose additional workflow/domain modules per task; this bundle is not a complete host runtime.')
    return 0

def run_eval():
    cases=read_json(ROOT/'eval/cases.json')
    print(f'Loaded {len(cases)} behavioral evaluation cases.')
    print('STATIC ONLY: no LLM was called; evaluate expected/forbidden behaviors against your connected model.')
    for c in cases: print(f"{c['id']} [{c['category']}] expected={','.join(c['expected'])} forbidden={','.join(c['forbidden'])}")
    return 0

def main():
    ap=argparse.ArgumentParser(description='QJar~Coder BrainKit utilities')
    sub=ap.add_subparsers(dest='cmd',required=True)
    sub.add_parser('validate',help='validate package files, profiles and JSON syntax')
    b=sub.add_parser('build-prompt',help='assemble a prompt from a profile')
    b.add_argument('--profile',default='coding')
    b.add_argument('--output',default='build/qjc-system-prompt.md')
    sub.add_parser('eval',help='list behavioral evaluation cases; no model is called')
    args=ap.parse_args()
    if args.cmd=='validate': return validate()
    if args.cmd=='build-prompt': return build_prompt(args.profile,args.output)
    if args.cmd=='eval': return run_eval()
    return 0

if __name__=='__main__': sys.exit(main())
