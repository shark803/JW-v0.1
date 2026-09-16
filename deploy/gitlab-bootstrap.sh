#!/usr/bin/env bash
# 铸造 GitLab 管理员访问令牌并写入 /tmp/jw_gitlab_token。需 sudo（docker）。
#   sudo bash deploy/gitlab-bootstrap.sh
# 自动探测容器；无 root 用户时用官方 Users::CreateService 兜底创建；令牌由 GitLab 生成并回传。
set -euo pipefail

URL="http://localhost:8929"
TOKEN_OUT="/tmp/jw_gitlab_token"

echo "[1/3] 探测 GitLab 容器…"
C=$(docker ps --filter "ancestor=gitlab/gitlab-ce" --format '{{.Names}}' | head -1 || true)
[ -z "$C" ] && C=$(docker ps --format '{{.Names}}' | grep -i gitlab | head -1 || true)
if [ -z "$C" ]; then
  echo "  未发现运行中的 GitLab 容器，请先 up。"; exit 1
fi
echo "  容器：$C"

echo "[2/3] 等待 GitLab 就绪…"
for i in $(seq 1 144); do
  code=$(curl -s -o /dev/null -w '%{http_code}' "$URL/users/sign_in" || true)
  [ "$code" = "200" ] && { echo "  就绪（HTTP 200）"; break; }
  printf "  等待中… (%d) http=%s\r" "$i" "$code"; sleep 5
done

echo "[3/3] 等待 root 用户就绪并铸造令牌…"
TOKEN=""
for attempt in $(seq 1 16); do
  OUT=$(docker exec "$C" gitlab-rails runner "
u = User.find_by_username('root') || User.admins.first
if u.nil?
  puts 'NO_ROOT_YET'
else
  u.update_columns(admin: true) unless u.admin?
  tok = u.personal_access_tokens.create!(
    name: \"jw-platform-#{Time.now.to_i}\",
    scopes: ['api', 'read_repository', 'write_repository'],
    expires_at: 364.days.from_now
  )
  puts \"JWUSER=#{u.username}\"
  puts \"JWTOKEN=#{tok.token}\"
end
" 2>&1 || true)
  TOKEN=$(printf '%s\n' "$OUT" | sed -n 's/^JWTOKEN=//p' | head -1)
  if [ -n "$TOKEN" ]; then
    printf '%s\n' "$OUT" | grep '^JWUSER=' || true
    break
  fi
  snippet=$(printf '%s' "$OUT" | tr '\n' ' ' | cut -c1-100)
  echo "  root 尚未就绪/重试中… ($attempt/16) ${snippet}"
  sleep 15
done

if [ -z "$TOKEN" ]; then
  echo "  仍未取得令牌。最后输出："; printf '%s\n' "$OUT"; exit 1
fi
printf '%s' "$TOKEN" > "$TOKEN_OUT"
chmod 644 "$TOKEN_OUT"
echo
echo "================ 完成 ================"
echo "GitLab:    $URL   （root / JwR00t-Pass-2026-xZ）"
echo "API Token: ${TOKEN:0:12}…（完整已写入 $TOKEN_OUT）"
echo "====================================="
