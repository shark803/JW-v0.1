#!/usr/bin/env bash
# 验证：平台加密存 GitLab 令牌 → 连接测试 → 读分支 → 任务真实建 MR → GitLab 核对。
set -euo pipefail
PLAT="http://localhost:8000/api/v1"
GL="http://localhost:8929"
CITOK=$(cat /tmp/jw_gitlab_ci_token)
ROOT=$(cat /tmp/jw_gitlab_token)

echo "== 登录平台（admin）=="
TOK=$(curl -s -X POST "$PLAT/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
H=(-H "Authorization: Bearer $TOK")

echo "== [1] 保存 GitLab 令牌（加密存储）=="
curl -s "${H[@]}" "$PLAT/settings" > /tmp/s.json
python3 - "$GL" "$CITOK" <<'PY'
import json,sys
s=json.load(open("/tmp/s.json"))
s["codePlatform"]["platform"]="gitlab"
s["codePlatform"]["baseUrl"]=sys.argv[1]
s["codePlatform"]["token"]=sys.argv[2]   # 明文提交，后端加密
json.dump(s,open("/tmp/s2.json","w"),ensure_ascii=False)
PY
curl -s -X PUT "${H[@]}" "$PLAT/settings" -H 'Content-Type: application/json' --data @/tmp/s2.json >/dev/null
echo "== [2] GET 设置：确认令牌不回显明文，仅 tokenConfigured=true =="
curl -s "${H[@]}" "$PLAT/settings" | python3 -c "import sys,json;c=json.load(sys.stdin)['codePlatform'];print('  token 字段:',repr(c['token']),'| tokenConfigured:',c['tokenConfigured'])"
echo "== [4] 连接测试 =="
curl -s -X POST "${H[@]}" "$PLAT/settings/code-platform/test" | python3 -c "import sys,json;d=json.load(sys.stdin);print('  ',d)"

echo "== [5] 建平台项目指向 fde/fde-demo，并读分支（真实 GitLab）=="
PROJ=$(curl -s -X POST "${H[@]}" "$PLAT/projects" -H 'Content-Type: application/json' \
  -d "{\"name\":\"fde-live\",\"key\":\"fde-live\",\"repoUrl\":\"$GL/fde/fde-demo.git\",\"defaultBranch\":\"main\",\"owner\":\"admin\",\"enableMode\":\"enabled\"}")
PID=$(echo "$PROJ" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
echo "  平台项目: $PID"
curl -s "${H[@]}" "$PLAT/projects/$PID/branches" | python3 -c "import sys,json;d=json.load(sys.stdin);[print('  分支:',b['name'],'(default)' if b['default'] else '','@',b['commit']) for b in d] if isinstance(d,list) else print('  ',d)"

echo "== [6] 建任务 → 真实创建 GitLab MR =="
TASK=$(curl -s -X POST "${H[@]}" "$PLAT/tasks" -H 'Content-Type: application/json' \
  -d "{\"projectId\":\"$PID\",\"type\":\"bugfix\",\"branch\":\"main\",\"description\":\"平台真实建 MR 验证\"}")
TID=$(echo "$TASK" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
echo "  任务: $TID"
PRRES=$(curl -s -X POST "${H[@]}" "$PLAT/tasks/$TID/pr")
echo "$PRRES" | python3 -c "import sys,json;d=json.load(sys.stdin);print('  pr.created:',d['pr']['created'],'| url:',d['pr'].get('url'),'| 状态:',d['status'])"

echo "== [7] 在 GitLab 侧核对 MR 是否真实存在 =="
curl -s -H "PRIVATE-TOKEN: $ROOT" "$GL/api/v4/projects/1/merge_requests?state=opened" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);[print('  MR !%d'%m['iid'],m['title'],'|',m['source_branch'],'→',m['target_branch'],'|',m['web_url']) for m in d] if d else print('  (无开放 MR)')"
echo "完成。"
