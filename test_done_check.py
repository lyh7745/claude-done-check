# -*- coding: utf-8 -*-
"""설치 확인용: python test_done_check.py  → 6개 모두 OK 이면 정상"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, 'done_check.py')
USER = {'type': 'user', 'message': {'content': '테스트 돌리고 버그 고쳐줘'}}


def asst(*bs):
    return {'type': 'assistant', 'message': {'content': list(bs)}}


def txt(s):
    return {'type': 'text', 'text': s}


def tool(n):
    return {'type': 'tool_use', 'name': n, 'input': {}}


def result():
    return {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'content': 'ok'}]}}


CASES = [
    ('확인 없이 고쳤다고 함', [USER, asst(txt('버그를 고쳤어요. 테스트도 모두 통과했습니다.'))], True, False),
    ('수정만 하고 통과했다고 함', [USER, asst(tool('Edit')), result(), asst(txt('수정 완료했습니다. 이제 정상 작동합니다.'))], True, False),
    ('테스트 돌린 뒤 통과했다고 함', [USER, asst(tool('Bash')), result(), asst(txt('pytest 12개 모두 통과했습니다.'))], False, False),
    ('계획·가정만 말함', [USER, asst(txt('이 줄을 고치면 통과할 것입니다. 아직 확인 안 됨.'))], False, False),
    ('영어 완료 주장', [USER, asst(txt('Fixed the bug, all tests pass.'))], True, False),
    ('두 번째 멈춤(반복 방지)', [USER, asst(txt('고쳤습니다.'))], False, True),
]


# 실제 손님 PC처럼: 한글이 든 경로, UTF-8 설정 없는 파이썬(윈도우 기본 cp949)
TMP = tempfile.mkdtemp(suffix='_한글경로')
ENV = {k: v for k, v in os.environ.items() if k not in ('PYTHONIOENCODING', 'PYTHONUTF8')}


def run(rows, active):
    p = os.path.join(TMP, 't.jsonl')
    with open(p, 'w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    payload = json.dumps({'transcript_path': p, 'stop_hook_active': active}, ensure_ascii=False).encode('utf-8')
    out = subprocess.run([sys.executable, HOOK], input=payload, capture_output=True, env=ENV).stdout
    os.remove(p)
    out = out.decode('utf-8').strip()   # 클로드 코드는 UTF-8로 읽는다 — 깨지면 여기서 실패
    return bool(out) and json.loads(out).get('decision') == 'block'


bad = 0
for name, rows, want, active in CASES:
    got = run(rows, active)
    ok = got == want
    bad += not ok
    print(('OK ' if ok else 'XX ') + name + (' → 막음' if got else ' → 통과'))
os.rmdir(TMP)
print('모두 정상' if not bad else f'{bad}개 이상')
sys.exit(1 if bad else 0)
