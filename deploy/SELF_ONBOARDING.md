# 精卫自举纳管（dogfooding）——用精卫平台管理精卫自身代码

把精卫（JW-v0.1）整个源码库纳入本地 GitLab（`fde/jingwei-platform`）并登记为精卫平台项目，
让平台治理自己的代码。两个脚本，全程 `localhost` API + git，**无需 sudo**，可重跑。

## 前置

- 本地 GitLab 在跑（:8929），`fde` group 已存在（由 `gitlab-harden.sh` 建）。
- 后端在跑（:8000），可 `admin/admin123` 登录。
- 令牌就绪：`/tmp/jw_gitlab_token`（root）或 `/tmp/jw_gitlab_ci_token`（fde-ci），任一可用。

## 运行

```bash
cd /home/shark803/Agents_Dev/JW-v0.1
bash deploy/gitlab-onboard-self.sh       # 建仓 + 推码
bash deploy/platform-register-self.sh    # 平台登记为项目 + 绑 Python 沙箱/环境
```

## 安全保证（脚本内置）

- **绝不提交密钥**：`git add -A` 前显式校验 `backend/.env` 被 `.gitignore` 忽略；暂存区若含 `.env`/`node_modules`/`.venv` 立即中止。`.gitignore` 已覆盖 `node_modules/`、`frontend/dist/`、`backend/.env` 等，源码净体积 ~2MB。
- **令牌不落库**：令牌只用于 `git push` 的临时 URL，push 完成后 remote 改回**无凭据 URL**（`http://localhost:8929/fde/jingwei-platform.git`），明文不留在 `.git/config`。
- **可重跑幂等**：仓已存在则复用；平台已登记则识别「一仓一项目」409 并复用既有项目。

## 完成后验证

1. GitLab：`http://localhost:8929/fde/jingwei-platform` 有全部源码，**无 `backend/.env`、无 `node_modules`**。
   ```bash
   git -C /home/shark803/Agents_Dev/JW-v0.1 ls-files | grep -E '\.env$|node_modules' || echo 'clean'
   git -C /home/shark803/Agents_Dev/JW-v0.1 remote -v   # URL 不含 token
   ```
2. 平台「项目」列表出现 `jingwei-platform`：Python 栈、已预置 Skills、绑 `sandbox_light_python` + `env_python_wheelhouse_311_105`。
3. 开发工作台选中 `jingwei-platform` 能读到代码树 / 提问 / 建任务 —— 平台真正管起了自己。

## 说明

- 只做「纳管」：建仓 + 推码 + 平台登记 + 策略绑定。不引入 CI/流水线到本仓（后续可按需加）。
- 复用现有 `fde` group（不新建 group、不动 fde-demo）。
- 纯用平台既有能力，未改任何后端/前端代码。
