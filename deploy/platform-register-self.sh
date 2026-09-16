#!/usr/bin/env bash
# 精卫自举纳管（dogfooding）第 2 步：把 fde/jingwei-platform 登记为精卫平台项目。
# 走平台 REST（localhost:8000，无需 sudo）。可重跑：已登记则识别 409 并复用。
# 依赖既有能力：一仓一项目守卫、按 language=python 自动预置 Skills、Python 沙箱/环境。
set -euo pipefail

PLAT="http://localhost:8000/api/v1"
REPO="http://localhost:8929/fde/jingwei-platform.git"
NAME="jingwei-platform"
SANDBOX="sandbox_light_python"                 # 本轮新增的 Python 沙箱，正好自用
ENVPKG="env_python_wheelhouse_311_105"         # Python 环境包

echo "== 平台登记：$NAME → $REPO =="

# --- 1. 平台登录 ---
TOK=$(curl -s -X POST "$PLAT/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin).get('token',''))")
[ -z "$TOK" ] && { echo "✗ 平台登录失败（确认后端在 :8000、admin/admin123）"; exit 1; }
echo "✓ [1/4] 平台登录成功"

# --- 2. 建项目（Python 栈，自动预置 Skills）；一仓一项目：已绑则 409 ---
RESP=$(curl -s -w "\n%{http_code}" -X POST "$PLAT/projects" \
  -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d "{\"name\":\"$NAME\",\"key\":\"$NAME\",\"repoUrl\":\"$REPO\",\"defaultBranch\":\"main\",\"owner\":\"admin\",\"language\":\"python\",\"enableMode\":\"enabled\"}")
CODE=$(echo "$RESP" | tail -1)
BODY=$(echo "$RESP" | sed '$d')
if [ "$CODE" = "201" ]; then
  PID=$(echo "$BODY" | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
  echo "✓ [2/4] 已创建项目 $PID（Python 栈，已预置 Skills）"
elif [ "$CODE" = "409" ]; then
  echo "✓ [2/4] 该仓库已登记（一仓一项目守卫）：$(echo "$BODY" | python3 -c "import sys,json;print(json.load(sys.stdin).get('detail',''))" 2>/dev/null)"
  # 取回已存在项目 id
  PID=$(curl -s "$PLAT/projects" -H "Authorization: Bearer $TOK" \
    | python3 -c "import sys,json;print(next((p['id'] for p in json.load(sys.stdin) if ':8929/fde/jingwei-platform' in (p.get('repoUrl') or '')),''))")
else
  echo "✗ 建项目失败 HTTP $CODE：$BODY"; exit 1
fi
[ -z "$PID" ] && { echo "✗ 未能确定项目 id"; exit 1; }

# --- 3. 绑定 Python 沙箱策略 + 环境包 ---
curl -s -X PUT "$PLAT/projects/$PID" -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d "{\"sandboxPolicyId\":\"$SANDBOX\",\"environmentId\":\"$ENVPKG\"}" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print('✓ [3/4] 已绑定沙箱',d.get('sandboxPolicyId'),'· 环境',d.get('environmentId'))" 2>/dev/null \
  || echo "   （绑定返回非预期，可在项目配置页手动绑定 $SANDBOX / $ENVPKG）"

# --- 4. 复核 ---
echo "✓ [4/4] 平台项目复核："
curl -s "$PLAT/projects" -H "Authorization: Bearer $TOK" \
  | python3 -c "import sys,json;[print('   -',p['id'],p['name'],'→',p['repoUrl'],'| skills',len(p.get('skillIds',[])),'| 沙箱',p.get('sandboxPolicyId')) for p in json.load(sys.stdin) if p['name']=='$NAME']"

echo ""
echo "完成。精卫已用自身平台纳管：开发工作台选 $NAME 即可读代码/提问/建任务。"
