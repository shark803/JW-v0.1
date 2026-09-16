#!/usr/bin/env bash
# 验证大模型网关真实接入：加密存 Key → GET 不回显 → 连接测试真实调 → 代码问答返回真模型输出。
# 用环境里的现成网关（ANTHROPIC_BASE_URL / ANTHROPIC_AUTH_TOKEN，Anthropic 兼容）。
set -euo pipefail
PLAT="http://localhost:8000/api/v1"
GW_BASE="${ANTHROPIC_BASE_URL:-https://www.dmxapi.cn}"
GW_KEY="${ANTHROPIC_AUTH_TOKEN:?需要环境变量 ANTHROPIC_AUTH_TOKEN}"
GW_MODEL="claude-haiku-4-5-20251001"   # 便宜小模型，省额度

echo "== 登录平台（admin）=="
TOK=$(curl -s -X POST "$PLAT/auth/login" -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin123"}' | python3 -c "import sys,json;print(json.load(sys.stdin)['token'])")
H=(-H "Authorization: Bearer $TOK")

echo "== [1] 保存网关配置（URL + 协议 + Key 明文→后端加密）=="
curl -s "${H[@]}" "$PLAT/settings" > /tmp/gw.json
python3 - "$GW_BASE" "$GW_MODEL" "$GW_KEY" <<'PY'
import json,sys
s=json.load(open("/tmp/gw.json"))
g=s["modelGateway"]
g["baseUrl"]=sys.argv[1]; g["protocol"]="anthropic"
g["chatModel"]=sys.argv[2]; g["apiKey"]=sys.argv[3]
json.dump(s,open("/tmp/gw2.json","w"),ensure_ascii=False)
PY
curl -s -X PUT "${H[@]}" "$PLAT/settings" -H 'Content-Type: application/json' --data @/tmp/gw2.json >/dev/null

echo "== [2] GET 设置：Key 不回显明文，仅 keyConfigured=true =="
curl -s "${H[@]}" "$PLAT/settings" | python3 -c "import sys,json;g=json.load(sys.stdin)['modelGateway'];print('  apiKey 字段:',repr(g['apiKey']),'| keyConfigured:',g['keyConfigured'],'| protocol:',g['protocol'],'| model:',g['chatModel'])"

echo "== [3] 连接测试（真实调网关）=="
curl -s -X POST "${H[@]}" "$PLAT/settings/model-gateway/test" | python3 -c "import sys,json;d=json.load(sys.stdin);print('  ',d)"

echo "== [4] 代码问答走真实模型（找一个项目）=="
PID=$(curl -s "${H[@]}" "$PLAT/projects" | python3 -c "import sys,json;d=json.load(sys.stdin);print(d[0]['id'] if d else '')")
echo "  项目: $PID"
curl -s -X POST "${H[@]}" "$PLAT/workbench/ask" -H 'Content-Type: application/json' \
  -d "{\"projectId\":\"$PID\",\"branch\":\"main\",\"taskType\":\"code_qa\",\"question\":\"用一句话说明什么是幂等\",\"contextSources\":[\"repo\"],\"collections\":[]}" \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print('  真实回答:',d['answer'][:120]);print('  引用数(真实模式应为0):',len(d['codeCitations']))"
echo "完成。"
