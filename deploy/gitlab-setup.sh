#!/usr/bin/env bash
# 全部走 GitLab API + git（localhost，无需 sudo）：验证连接 → 建项目 → 推代码 → 验证提交。
# 令牌来源：/tmp/jw_gitlab_token，回退到引导脚本铸造的固定令牌。
set -euo pipefail

BASE="http://localhost:8929"
API="$BASE/api/v4"
PROJECT="fde-demo"
WORK="/tmp/jw-fde-demo-repo"

# --- 解析可用令牌 ---
CANDIDATES=()
[ -f /tmp/jw_gitlab_token ] && CANDIDATES+=("$(cat /tmp/jw_gitlab_token)")
CANDIDATES+=("glpat-jwbootstraptoken01" "jwgitlabroottoken0001beef")
TOK=""
for c in "${CANDIDATES[@]}"; do
  [ -z "$c" ] && continue
  uid=$(curl -s -H "PRIVATE-TOKEN: $c" "$API/user" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id','')) if isinstance(d,dict) else print('')" 2>/dev/null || true)
  if [ -n "$uid" ]; then TOK="$c"; break; fi
done
if [ -z "$TOK" ]; then
  echo "✗ 没有可用的 GitLab API 令牌。请确认 bootstrap 已铸令牌（/tmp/jw_gitlab_token）。"
  exit 1
fi
echo "✓ [1/5] 连接成功，令牌可用"
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/user" | python3 -c "import sys,json;d=json.load(sys.stdin);print('   用户:',d['username'],'| 管理员:',d['is_admin'])"
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/version" | python3 -c "import sys,json;d=json.load(sys.stdin);print('   GitLab 版本:',d['version'])"

# --- 建项目（已存在则复用）---
PID=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects?search=$PROJECT&membership=true" | python3 -c "
import sys,json
for p in json.load(sys.stdin):
    if p['path']==('$PROJECT'): print(p['id']); break
" 2>/dev/null || true)
if [ -z "$PID" ]; then
  PID=$(curl -s -X POST -H "PRIVATE-TOKEN: $TOK" "$API/projects" \
    --data-urlencode "name=$PROJECT" --data-urlencode "visibility=internal" \
    --data-urlencode "initialize_with_readme=false" \
    | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('id',''))")
  echo "✓ [2/5] 已创建项目 $PROJECT (id=$PID)"
else
  echo "✓ [2/5] 复用已存在项目 $PROJECT (id=$PID)"
fi
HTTP_URL=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID" | python3 -c "import sys,json;print(json.load(sys.stdin)['http_url_to_repo'])")
NS=$(curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID" | python3 -c "import sys,json;print(json.load(sys.stdin)['path_with_namespace'])")
echo "   仓库: $HTTP_URL  ($NS)"

# --- 准备一个示例项目并推送 ---
rm -rf "$WORK"; mkdir -p "$WORK"; cd "$WORK"
cat > README.md <<EOF
# fde-demo

由精卫 FDE 平台配套 GitLab 验证用示例项目。
EOF
cat > app.py <<EOF
def add(a, b):
    return a + b


if __name__ == "__main__":
    print(add(2, 3))
EOF
git init -q
git config user.email "root@gitlab.local"
git config user.name "root"
git branch -M main
git add -A
git commit -q -m "chore: 初始化 fde-demo 示例项目"
PUSH_URL="http://oauth2:${TOK}@localhost:8929/${NS}.git"
git remote add origin "$PUSH_URL"
echo "✓ [3/5] 本地提交完成，推送中…"
git push -u origin main 2>&1 | tail -3

# --- 验证提交可见 ---
echo "✓ [4/5] 验证远端提交："
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID/repository/commits?per_page=3" \
  | python3 -c "import sys,json;[print('   -',c['short_id'],c['title']) for c in json.load(sys.stdin)]"
echo "   分支："
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID/repository/branches" \
  | python3 -c "import sys,json;[print('   -',b['name'],'(default)' if b['default'] else '') for b in json.load(sys.stdin)]"
echo "   文件树："
curl -s -H "PRIVATE-TOKEN: $TOK" "$API/projects/$PID/repository/tree" \
  | python3 -c "import sys,json;[print('   -',f['name']) for f in json.load(sys.stdin)]"

echo "✓ [5/5] 完成。Web: $BASE/$NS"
echo "PROJECT_HTTP_URL=$HTTP_URL"
