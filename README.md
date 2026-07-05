# 💰 家庭财务管理系统

一个自部署的家庭资产管理与记账系统，支持微信支付 / 支付宝 / 京东账单自动导入、信用卡分期跟踪、存款理财收益计算、物品资产管理，并提供月度财务看板。

## ✨ 功能一览

### 📊 看板（月度综合视图）
- 总资产 / 总负债 / 净资产一览
- 上月支出分类饼图 + 每日支出曲线（ECharts）
- 上月收入来源分布
- 下月到期账单汇总（信用卡还款 + 分期到期）
- 存款理财、家庭债务、物品资产汇总

### 🏦 账户管理
- 借记卡 / 信用卡 / 定期存款 / 理财，四种类型
- 自动从账单导入的"支付方式"列解析银行名和卡尾号，**自动创建账户**并绑定到每条交易
- 记录信用卡额度、账单日、还款日
- 账户余额核对：显示每张卡的期间交易变动（笔数 / 支出 / 收入 / 净变动），手动输入当前真实余额，系统自动倒推期初余额

### 💳 信用卡分期
- 记录分期总金额、期数、手续费率、每期金额
- 自动计算剩余期数和剩余金额
- 一键"还一期"，预测下月到期账单

### 📥 账单导入（核心功能）
- **微信支付**：支持 xlsx 格式（微信最新导出格式）
- **支付宝**：支持 GBK 编码的 CSV，自动检测编码
- **京东**：支持 CSV 格式
- 自动识别列名（模糊匹配，适应不同平台表头）
- **自动分类**：原始分类名 → 系统分类映射 + 200+ 品牌关键词推断
- **亲属卡交易**自动归入"亲属卡支出"分类
- **中性交易自动跳过**：信用卡还款、零钱提现、花呗还款等不计入收支
- **订单号去重**：重复导入自动跳过
- **支付方式自动建卡**：从"建设银行信用卡(7402)"解析银行名+尾号，自动创建/匹配账户

### 💵 手动收入
- 工资、奖金、理财收益等手动录入
- 关联到账户

### 🏛️ 存款 / 理财
- 定期存款：按年化利率 + 持有天数自动计算预计收益
- 浮动理财：手动更新当前估值，自动算盈亏

### 📋 家庭债务
- 记录债权人、总额、已还金额、到期日
- 自动计算剩余

### 📦 物品资产
- 记录高价值物品：单价、购入时间、开始使用时间、当前估值、状况
- 自动计算贬值额 / 贬值率 / 使用年限
- 状况标签：在用 / 闲置 / 收纳 / 已出售 / 已报废 / 丢失
- 按类目和状况汇总，看板底部展示

### 📝 交易明细
- 每条交易显示来源平台、交易对方、分类、**支付方式**、金额
- 支持按日期、来源筛选
- 手动增删改

## 🛠️ 技术栈

| 层 | 技术 |
|----|------|
| 后端 | FastAPI + SQLAlchemy (async) + PostgreSQL |
| 前端 | Vue 3 + Element Plus + ECharts（CDN 本地化，无构建步骤） |
| 数据库 | PostgreSQL 16 |
| 部署 | Docker Compose（3 容器：db + backend + frontend） |

## 🚀 部署

### 服务器要求
- 已安装 Docker 和 Docker Compose
- 开放 8080 端口（前端面板）

### 快速启动

```bash
# 1. 克隆或上传项目到服务器
git clone https://github.com/xgd1/home-finance.git
cd home-finance

# 2. （可选）修改数据库密码
# 编辑 .env 文件

# 3. 构建并启动
docker compose up -d --build

# 4. 访问
# 前端面板:  http://服务器IP:8080
# 后端 API:  http://服务器IP:8000/api/health
```

### 从 Mac 上传到服务器

```bash
rsync -avz --exclude '.git' --exclude '.venv' --exclude '__pycache__' \
  ./home-finance/ user@server:/opt/home-finance/

ssh user@server "cd /opt/home-finance && docker compose up -d --build"
```

## 📖 使用流程

1. **导入账单** → 在「导入」页面上传微信 xlsx / 支付宝 / 京东 CSV
   - 系统自动建卡、绑定交易、智能分类、去重
2. **核对余额** → 在「核对」页面查看每张卡的期间变动
   - 用银行 APP 查当前真实余额，填入「当前余额」列，保存
   - 系统自动倒推期初余额
3. **添加账户信息** → 在「账户」页面补充信用卡额度、账单日、还款日
4. **添加分期** → 在信用卡账户下添加分期记录
5. **添加存款/理财** → 在「存款理财」页面录入定期存款
6. **记录收入** → 在「收入」页面手动录入工资
7. **添加债务** → 在「债务」页面录入家庭欠款
8. **登记物品** → 在「物品」页面录入高价值物品
9. **查看看板** → 首页自动展示上月数据和下月到期账单

## 📂 项目结构

```
home-finance/
├── docker-compose.yml          # 3 容器编排
├── .env                        # 环境变量配置
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py             # FastAPI 入口
│       ├── config.py           # 配置
│       ├── database.py         # 异步 DB 引擎
│       ├── models/             # 8 个 ORM 模型
│       │   ├── account.py      # 账户 + 信用卡分期
│       │   ├── transaction.py  # 交易明细
│       │   ├── category.py     # 分类
│       │   ├── debt.py         # 家庭债务
│       │   ├── income.py       # 手动收入
│       │   ├── deposit.py      # 存款/理财
│       │   └── asset.py        # 物品资产
│       ├── schemas/            # Pydantic 模型
│       ├── routers/            # 8 个 API 路由
│       │   ├── accounts.py     # 账户 + 余额核对
│       │   ├── transactions.py # 交易明细
│       │   ├── categories.py   # 分类
│       │   ├── debts.py        # 债务
│       │   ├── incomes.py      # 收入
│       │   ├── deposits.py     # 存款理财
│       │   ├── assets.py       # 物品资产
│       │   ├── import_bill.py  # 账单导入
│       │   └── dashboard.py    # 看板
│       └── services/
│           └── bill_import.py  # CSV/xlsx 解析 + 自动分类 + 建卡
├── frontend/
│   ├── Dockerfile              # Nginx
│   ├── nginx.conf              # 反代 /api → backend
│   └── static/
│       ├── index.html
│       ├── css/app.css
│       ├── js/app.js           # Vue 3 应用（9 个视图组件）
│       └── libs/               # Vue / ECharts / Element Plus 本地化
└── sql/                        # （预留）
```

## 🔧 日常维护

```bash
# 查看运行状态
docker compose ps

# 查看日志
docker compose logs -f backend

# 重启
docker compose restart

# 停止
docker compose down

# 更新代码后重新构建
docker compose up -d --build

# 备份数据库
docker exec home-finance-db pg_dump -U finance finance > backup_$(date +%Y%m%d).sql

# 恢复数据库
docker exec -i home-finance-db psql -U finance finance < backup_20250704.sql

# 设置自动备份（crontab）
0 3 * * * docker exec home-finance-db pg_dump -U finance finance > /opt/home-finance/backups/backup_$(date +\%Y\%m\%d).sql
```

## 📝 账单 CSV/xlsx 获取方式

| 平台 | 路径 | 格式 |
|------|------|------|
| 微信支付 | 微信 → 我 → 服务 → 钱包 → 账单 → 右上角常见问题 → 导出账单记录 | xlsx |
| 支付宝 | 支付宝 → 我的 → 账单 → 右上角⋯ → 开具交易流水证明 | CSV (GBK) |
| 京东 | 京东 APP → 我的 → 我的订单 → 消费明细 → 导出 | CSV |

## 📜 License

MIT