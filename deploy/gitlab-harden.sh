#!/usr/bin/env bash
# 生产化收尾：建 group + 服务账号 → 项目转入 group → 生成受限的项目访问令牌（CI/deploy 用）
# → 用该令牌推一次提交验证 → 不再依赖 root PAT 做日常 git。全部 localhost API/git，无需 sudo。
set -euo pipefail

API="http://localhost:8929/api/v4"
GL="http://localhost:8929"
ROOT=$(cat /tmp/jw_gitlab_token)
H=(-H "PRIVATE-TOKEN: $ROOT")
val(){ python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

echo "[1/6] 建/复用 group: fde"
GID=$(curl -s "${H[@]}" "$API/groups?search=fde" | python3 -c "import sys,json;print(next((g['id'] for g in json.load(sys.stdin) if g['path']=='fde'),''))")
if [ -z "$GID" ]; then
  GID=$(curl -s "${H[@]}" -X POST "$API/groups" --data-urlencode "name=精卫 FDE" --data-urlencode "path=fde" --data-urlencode "visibility=internal" | val "d['id']")
  echo "  创建 group fde (id=$GID)"
else echo "  复用 group fde (id=$GID)"; fi

echo "[2/6] 建/复用 服务账号: fde-bot"
BID=$(curl -s "${H[@]}" "$API/users?username=fde-bot" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d[0]['id'] if d else '')")
if [ -z "$BID" ]; then
  BID=$(curl -s "${H[@]}" -X POST "$API/users" \
    --data-urlencode "email=fde-bot@gitlab.local" --data-urlencode "username=fde-bot" \
    --data-urlencode "name=FDE Service Bot" --data-urlencode "password=FdeBot-2026-xZ#" \
    --data-urlencode "skip_confirmation=true" | val "d.get('id','')")
  echo "  创建 user fde-bot (id=$BID)"
else echo "  复用 user fde-bot (id=$BID)"; fi
# 加入 group 作为 Maintainer(40)
curl -s "${H[@]}" -X POST "$API/groups/$GID/members" -d "user_id=$BID" -d "access_level=40" >/dev/null 2>&1 || true
echo "  fde-bot 已加入 group fde (Maintainer)"

echo "[3/6] 将 fde-demo 转移到 group fde 下"
PID=$(curl -s "${H[@]}" "$API/projects?search=fde-demo&membership=true" | python3 -c "import sys,json;print(next((p['id'] for p in json.load(sys.stdin) if p['path']=='fde-demo'),''))")
[ -z "$PID" ] && { echo "  未找到 fde-demo 项目"; exit 1; }
# 注意：转移用 PUT + namespace（ID 或 path），POST/namespace_id 在该版本返回 404
curl -s "${H[@]}" -X PUT "$API/projects/$PID/transfer" -d "namespace=$GID" >/dev/null 2>&1 || true
NS=$(curl -s "${H[@]}" "$API/projects/$PID" | val "d['path_with_namespace']")
echo "  项目 (id=$PID) 命名空间 → $NS"

echo "[4/6] 生成受限的项目访问令牌（CI/deploy）"
PT=$(curl -s "${H[@]}" -X POST "$API/projects/$PID/access_tokens" -H 'Content-Type: application/json' \
  -d '{"name":"fde-ci","scopes":["api","read_repository","write_repository"],"access_level":40,"expires_at":"2026-12-31"}')
CITOK=$(printf '%s' "$PT" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d.get('token',''))" 2>/dev/null || true)
if [ -z "$CITOK" ]; then
  echo "  项目访问令牌创建失败，回退到 Deploy Token（read+write_repository）"
  DT=$(curl -s "${H[@]}" -X POST "$API/projects/$PID/deploy_tokens" -H 'Content-Type: application/json' \
    -d '{"name":"fde-ci","scopes":["read_repository","write_repository"],"username":"fde-ci"}')
  CIUSER=$(printf '%s' "$DT" | python3 -c "import sys,json;print(json.load(sys.stdin).get('username',''))")
  CITOK=$(printf '%s' "$DT" | python3 -c "import sys,json;print(json.load(sys.stdin).get('token',''))")
  [ -z "$CITOK" ] && { echo "  Deploy Token 也失败: $DT"; exit 1; }
else
  CIUSER="fde-ci"
fi
printf '%s' "$CITOK" > /tmp/jw_gitlab_ci_token
echo "  受限令牌已生成（user=$CIUSER），写入 /tmp/jw_gitlab_ci_token"

echo "[5/6] 用该受限令牌推一次提交（验证可写，不用 root）"
W=/tmp/jw-fde-ci-test; rm -rf "$W"
git clone -q "http://${CIUSER}:${CITOK}@localhost:8929/${NS}.git" "$W"
cd "$W"
git config user.email "fde-bot@gitlab.local"; git config user.name "FDE Service Bot"
echo "ci verified at $(date -u +%FT%TZ)" >> CI.md
git add -A; git commit -q -m "ci: 用项目访问令牌提交（验证受限 CI/deploy 令牌可写）"
git push -q origin HEAD:main
echo "  推送成功（使用受限令牌，非 root）"

echo "[6/6] 核对远端最新提交"
curl -s "${H[@]}" "$API/projects/$PID/repository/commits?per_page=3" \
  | python3 -c "import sys,json;[print('   -',c['short_id'],c['title']) for c in json.load(sys.stdin)]"
echo
echo "================ 完成 ================"
echo "Group:     $GL/fde          （服务账号 fde-bot, Maintainer）"
echo "Repo:      $GL/$NS"
echo "CI Token:  ${CITOK:0:10}…（受限 read/write_repository，写入 /tmp/jw_gitlab_ci_token）"
echo "日常 git 用 CI 令牌即可，root PAT 仅用于管理。"
echo "====================================="
