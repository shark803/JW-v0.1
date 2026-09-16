#!/usr/bin/env bash
# 把本地 GitLab 配为精卫平台默认代码平台连接器，并在平台建一个绑定 fde-demo 仓库的项目。
# 全部走平台 REST（localhost:8000），无需 sudo。
set -euo pipefail

PLAT="http://localhost:8000/api/v1"
GITLAB="http://localhost:8929"
REPO="$GITLAB/fde/fde-demo.git"   # harden 后仓库归属 fde group（旧 root/fde-demo 会 301）

echo "[1/4] 平台登录（admin）…"
TOK=$(curl -s -X POST "$PLAT/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
[ -z "$TOK" ] && { echo "  登录失败"; exit 1; }
echo "  ok"

echo "[2/4] 将默认代码平台连接器指向本地 GitLab…"
curl -s "$PLAT/settings" -H "Authorization: Bearer $TOK" > /tmp/jw_settings.json
# 写入受限 CI 令牌（明文 → 平台加密存储）；缺失则留空由平台保持原值
CI_TOKEN="$(cat /tmp/jw_gitlab_ci_token 2>/dev/null || true)"
python3 - "$GITLAB" "$CI_TOKEN" <<'PY'
import json, sys
gitlab = sys.argv[1]
ci_token = sys.argv[2] if len(sys.argv) > 2 else ""
s = json.load(open("/tmp/jw_settings.json"))
s["codePlatform"]["platform"] = "gitlab"
s["codePlatform"]["baseUrl"] = gitlab
s["codePlatform"]["webhookEnabled"] = True
if ci_token:
    s["codePlatform"]["token"] = ci_token          # 有值 → 平台加密写入
    s["codePlatform"]["tokenConfigured"] = True
json.dump(s, open("/tmp/jw_settings_new.json", "w"), ensure_ascii=False)
PY
curl -s -X PUT "$PLAT/settings" -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  --data @/tmp/jw_settings_new.json \
  | python3 -c "import sys,json;d=json.load(sys.stdin);c=d['codePlatform'];print('  codePlatform →',c['platform'],c['baseUrl'],'tokenConfigured=',c['tokenConfigured'])"

echo "[3/4] 在平台创建绑定该仓库的项目…"
curl -s -X POST "$PLAT/projects" -H "Authorization: Bearer $TOK" -H 'Content-Type: application/json' \
  -d "{\"name\":\"fde-demo\",\"key\":\"fde-demo\",\"repoUrl\":\"$REPO\",\"defaultBranch\":\"main\",\"owner\":\"admin\",\"enableMode\":\"enabled\"}" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print('  项目:',d.get('id'),d.get('name'),'| repo:',d.get('repoUrl'),'| 状态:',d.get('status'))"

echo "[4/4] 复核：平台项目列表中应含 fde-demo（repo 指向 GitLab）"
curl -s "$PLAT/projects" -H "Authorization: Bearer $TOK" \
  | python3 -c "import sys,json;[print('  -',p['name'],'→',p['repoUrl']) for p in json.load(sys.stdin) if 'fde-demo' in p['name'] or 'gitlab' in p.get('repoUrl','').lower() or ':8929' in p.get('repoUrl','')]"
echo "完成。"
