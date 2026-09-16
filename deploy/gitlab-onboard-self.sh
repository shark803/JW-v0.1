#!/usr/bin/env bash
# 精卫自举纳管（dogfooding）第 1 步：把精卫自身代码库推到本地 GitLab（fde/jingwei-platform）。
# 全程 GitLab API + git（localhost，无需 sudo）。可重跑：仓已存在则复用，push 幂等。
#
# 安全约束：
#   - 绝不提交 secret：push 前显式校验 backend/.env 被 .gitignore 忽略，否则中止。
#   - 令牌只用于 push URL，push 后把 remote 改回无凭据 URL，明文不落地。
set -euo pipefail

BASE="http://localhost:8929"
API="$BASE/api/v4"
GROUP="fde"
PROJECT="jingwei-platform"
# 仓库根 = 本脚本所在目录的上一级（deploy/ 的父目录）
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "== 精卫自举纳管：仓库根 $ROOT =="

# --- 1. 解析可用令牌（root 优先，回退 CI）---
CANDIDATES=()
[ -f /tmp/jw_gitlab_token ] && CANDIDATES+=("$(cat /tmp/jw_gitlab_token)")
[ -f /tmp/jw_gitlab_ci_token ] && CANDIDATES+=("$(cat /tmp/jw_gitlab_ci_token)")
TOK=""
for c in "${CANDIDATES[@]}"; do
  [ -z "$c" ] && continue
  uid=$(curl -s -H "PRIVATE-TOKEN: $c" "$API/user" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id','')) if isinstance(d,dict) else print('')" 2>/dev/null || true)
  if [ -n "$uid" ]; then TOK="$c"; break; fi
done
[ -z "$TOK" ] && { echo "✗ 无可用 GitLab 令牌（/tmp/jw_gitlab_token 或 jw_gitlab_ci_token）"; exit 1; }
echo "✓ [1/6] GitLab 令牌可用"
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/version" | python3 -c "import sys,json;print('   GitLab',json.load(sys.stdin)['version'])"

cd "$ROOT"

# --- 2. 本地 git 初始化（仅当无 .git）---
if [ ! -d .git ]; then
  git init -q
  git branch -M main
  echo "✓ [2/6] 已 git init（main 分支）"
else
  git rev-parse --abbrev-ref HEAD >/dev/null 2>&1 || git branch -M main
  echo "✓ [2/6] 复用已有 git 仓库"
fi
# 本地提交身份（不写全局配置）
git config user.email "platform@jw.local"
git config user.name "JW Platform"

# --- 3. 安全校验：secret / 大目录不得入库 ---
[ -f .gitignore ] || { echo "✗ 缺少 .gitignore，拒绝继续（防止误提交 node_modules/.env）"; exit 1; }
if [ -f backend/.env ] && ! git check-ignore -q backend/.env; then
  echo "✗ backend/.env 未被 .gitignore 忽略，已中止（严禁提交密钥）"; exit 1
fi
git add -A
# 断言暂存区不含敏感/垃圾路径
if git diff --cached --name-only | grep -E '(^|/)\.env$|(^|/)node_modules/|(^|/)\.venv/' >/dev/null; then
  echo "✗ 暂存区包含 .env / node_modules / .venv，已中止："
  git diff --cached --name-only | grep -E '(^|/)\.env$|(^|/)node_modules/|(^|/)\.venv/' | head
  exit 1
fi
STAGED=$(git diff --cached --name-only | wc -l | tr -d ' ')
echo "✓ [3/6] 安全校验通过，暂存 $STAGED 个文件（无 .env / node_modules / .venv）"

# --- 4. 建/复用 GitLab 项目（fde group 下）---
GID=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/groups/$GROUP" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id','')) if isinstance(d,dict) else print('')" 2>/dev/null || true)
[ -z "$GID" ] && { echo "✗ 未找到 GitLab group '$GROUP'（请先跑 gitlab-harden.sh 建 group）"; exit 1; }
NS_PATH="$GROUP/$PROJECT"
PID=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$(python3 -c "import urllib.parse;print(urllib.parse.quote('$NS_PATH',safe=''))")" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id','')) if isinstance(d,dict) and 'id' in d else print('')" 2>/dev/null || true)
if [ -z "$PID" ]; then
  PID=$(curl -s -X POST -H "PRIVATE-TOKEN: $TOK" "$API/projects" \
    --data-urlencode "name=$PROJECT" --data-urlencode "path=$PROJECT" \
    --data-urlencode "namespace_id=$GID" --data-urlencode "visibility=internal" \
    --data-urlencode "initialize_with_readme=false" \
    | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id',''))")
  [ -z "$PID" ] && { echo "✗ 建仓失败"; exit 1; }
  echo "✓ [4/6] 已创建 $NS_PATH (id=$PID)"
else
  echo "✓ [4/6] 复用已存在 $NS_PATH (id=$PID)"
fi
HTTP_URL=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID" | python3 -c "import sys,json;print(json.load(sys.stdin)['http_url_to_repo'])")

# --- 5. 提交并推送（令牌仅用于 push URL，推后抹除）---
if git diff --cached --quiet; then
  echo "   无新增改动，跳过 commit"
else
  git commit -q -m "chore: 精卫平台自举纳管（dogfooding）"
fi
PUSH_URL="http://oauth2:${TOK}@localhost:8929/${NS_PATH}.git"
git remote remove origin 2>/dev/null || true
git remote add origin "$PUSH_URL"
echo "✓ [5/6] 推送到 $NS_PATH …"
git push -u origin main 2>&1 | tail -3
# 抹掉 remote 里的明文令牌
git remote set-url origin "$HTTP_URL"
echo "   remote 已改为无凭据 URL：$(git remote get-url origin)"

# --- 6. 验证远端 ---
echo "✓ [6/6] 远端校验："
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID/repository/commits?per_page=3" \
  | python3 -c "import sys,json;[print('   -',c['short_id'],c['title']) for c in json.load(sys.stdin)]"
FILES=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID/repository/tree?per_page=100" \
  | python3 -c "import sys,json;print(', '.join(f['name'] for f in json.load(sys.stdin)))")
echo "   顶层：$FILES"
# 反向确认 .env 未上库
if git ls-files | grep -E '(^|/)\.env$' >/dev/null; then
  echo "   ⚠ 警告：git 跟踪了 .env 文件，请检查！"
else
  echo "   ✓ 确认无 .env 入库"
fi

echo ""
echo "完成。Web: $BASE/$NS_PATH"
echo "REPO_HTTP_URL=$HTTP_URL"
echo "下一步：bash deploy/platform-register-self.sh   # 在精卫平台登记为项目"
