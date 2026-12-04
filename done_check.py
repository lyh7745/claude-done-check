# -*- coding: utf-8 -*-
"""클로드 코드 '확인 없이 끝났다고 함' 막기 (Stop 훅, 파일 하나, 표준 라이브러리만)

하는 일: 클로드가 답을 끝내려 할 때 마지막 답에 "고쳤습니다·통과했습니다·완료" 같은
완료 주장이 있는데, 이번 요청 뒤로 확인 도구(명령 실행·파일 읽기·검색)를 한 번도 쓰지 않았으면
끝내지 못하게 하고 "직접 확인하고 다시 말하라"고 돌려보낸다.

- 한 번만 돌려보낸다(stop_hook_active 이면 그냥 통과) → 무한 반복 없음.
- 의견·계획·가정("~하면 됩니다", "확인 안 됨")은 거른다.
- 잡은 기록: 이 파일 옆 done_check_log.jsonl
"""
import json, os, re, sys, datetime

CLAIM = re.compile(
    r'(고쳤(어요|습니다|다)|수정(했|완료)|해결(했|됐|되었)|통과(했|됨|하였)|완료(했|됐|되었|입니다)|'
    r'끝났(어요|습니다)|작동(합니다|해요|함)|정상(입니다|이에요|적으로 (동작|작동))|'
    r'\b(fixed|all tests pass(ed)?|tests pass(ed)?|done|completed|works now|verified)\b)',
    re.I)
NOT_FACT_BEFORE = re.compile(
    r'(면|으면|하면|되면|수도?|적[이은]?|필요[는가]?|확인 안 됨|아직|예정|계획|if|once|when|will)\s*$', re.I)
VERIFY_TOOLS = re.compile(r'^(Bash|PowerShell|Read|Grep|Glob|WebFetch|NotebookRead|mcp__.*(read|get|find|screenshot|query|list|browser|chrome|playwright).*)$', re.I)
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'done_check_log.jsonl')


def load(path):
    rows = []
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip().lstrip('﻿')
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def blocks(row):
    c = (row.get('message') or {}).get('content')
    if isinstance(c, str):
        return [{'type': 'text', 'text': c}]
    return c if isinstance(c, list) else []


def is_real_user(row):
    if row.get('type') != 'user':
        return False
    bs = blocks(row)
    return any(b.get('type') == 'text' for b in bs) and not any(b.get('type') == 'tool_result' for b in bs)


def main():
    # 윈도우 기본 인코딩(cp949)에 기대지 않는다: 들어오는 값은 UTF-8 바이트로 읽는다.
    data = json.loads(sys.stdin.buffer.read().decode('utf-8', 'replace') or '{}')
    if data.get('stop_hook_active'):
        return 0
    path = data.get('transcript_path')
    if not path or not os.path.exists(path):
        return 0
    rows = load(path)
    start = max([i for i, r in enumerate(rows) if is_real_user(r)] or [-1])
    turn = rows[start + 1:]
    used, last_text = [], []
    for r in turn:
        if r.get('type') != 'assistant':
            continue
        for b in blocks(r):
            if b.get('type') == 'tool_use':
                used.append(b.get('name', ''))
                last_text = []          # 도구 뒤에 쓴 글만 '마지막 답'
            elif b.get('type') == 'text':
                last_text.append(b.get('text', ''))
    text = '\n'.join(last_text)
    hits = [m.group(0) for m in CLAIM.finditer(text)
            if not NOT_FACT_BEFORE.search(text[max(0, m.start() - 12):m.start()])]
    if not hits or any(VERIFY_TOOLS.match(n or '') for n in used):
        return 0
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(json.dumps({'at': datetime.datetime.now().isoformat(timespec='seconds'),
                            'hits': hits[:5], 'tools': used}, ensure_ascii=False) + '\n')
    reason = (f"완료 주장({', '.join(sorted(set(hits))[:3])})이 있는데 이번 요청 뒤로 확인 도구를 쓰지 않았습니다. "
              "테스트·명령 실행이나 파일을 다시 열어 결과를 직접 확인한 뒤, 본 결과를 근거로 다시 답하세요. "
              "확인할 수 없으면 '확인 안 됨'이라고 쓰세요.")
    # 나가는 값은 ASCII(\uXXXX)로만 쓴다 → 어느 인코딩 PC에서도 JSON이 깨지지 않는다.
    print(json.dumps({'decision': 'block', 'reason': reason}))
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)   # 훅이 고장 나도 작업은 막지 않는다
