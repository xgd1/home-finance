/* ============================================================
 * 家庭财务系统前端 —— Vue 3 + Element Plus + ECharts
 * 纯 CDN，无构建步骤，由 FastAPI 静态文件服务
 * ============================================================ */
const { createApp, ref, reactive, computed, onMounted, nextTick, watch } = Vue;

/* ── API 封装 ─────────────────────────────────────────── */
const API = {
  async get(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    return r.json();
  },
  async post(url, body) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    return r.json();
  },
  async put(url, body) {
    const r = await fetch(url, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    return r.json();
  },
  async del(url) {
    const r = await fetch(url, { method: "DELETE" });
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    return r.json();
  },
  async upload(url, formData) {
    const r = await fetch(url, { method: "POST", body: formData });
    if (!r.ok) throw new Error((await r.json()).detail || r.statusText);
    return r.json();
  },
};

/* ── 看板视图组件 ────────────────────────────────────── */
const DashboardView = {
  template: `
  <div>
    <div class="summary-cards">
      <div class="summary-card green"><div class="label">总资产</div><div class="value">¥ {{ fmt(d.summary.total_assets) }}</div></div>
      <div class="summary-card red"><div class="label">总负债</div><div class="value">¥ {{ fmt(d.summary.total_liabilities) }}</div></div>
      <div class="summary-card blue"><div class="label">净资产</div><div class="value">¥ {{ fmt(d.summary.net_worth) }}</div></div>
      <div class="summary-card green"><div class="label">上月收入</div><div class="value">¥ {{ fmt(d.summary.last_month_income) }}</div></div>
      <div class="summary-card red"><div class="label">上月支出</div><div class="value">¥ {{ fmt(d.summary.last_month_expense) }}</div></div>
      <div class="summary-card purple"><div class="label">存款本息</div><div class="value">¥ {{ fmt(d.summary.total_deposit_principal + d.summary.total_deposit_interest) }}</div></div>
    </div>

    <div class="chart-row">
      <div class="chart-box">
        <h3>{{ d.period.year }}年{{ d.period.month }}月支出分类</h3>
        <div ref="pieChart" class="chart"></div>
      </div>
      <div class="chart-box">
        <h3>{{ d.period.year }}年{{ d.period.month }}月每日支出</h3>
        <div ref="lineChart" class="chart"></div>
      </div>
    </div>

    <div class="chart-row">
      <div class="chart-box">
        <h3>下月到期账单</h3>
        <table class="data-table" style="box-shadow:none;padding:0">
          <thead><tr><th>类型</th><th>账户</th><th>金额</th><th>到期日</th></tr></thead>
          <tbody>
            <tr v-for="b in d.next_month_bills" :key="b.due_date + b.account">
              <td>{{ b.type }}</td><td>{{ b.account || b.title }}</td>
              <td style="color:#f56c6c">¥ {{ fmt(b.amount) }}</td>
              <td>{{ b.due_date }}</td>
            </tr>
            <tr v-if="!d.next_month_bills.length"><td colspan="4" class="empty-tip">暂无</td></tr>
          </tbody>
        </table>
      </div>
      <div class="chart-box">
        <h3>上月收入来源</h3>
        <div ref="incomeChart" class="chart"></div>
      </div>
    </div>

    <h3 class="section-title">信用卡分期（进行中）</h3>
    <div class="data-table">
      <table>
        <thead><tr><th>标题</th><th>已还/总期数</th><th>每期金额</th><th>剩余金额</th><th>下期到期</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="i in d.active_installments" :key="i.id">
            <td>{{ i.title }}</td>
            <td>{{ i.paid_periods }} / {{ i.total_periods }}</td>
            <td>¥ {{ fmt(i.period_amount) }}</td>
            <td>¥ {{ fmt(i.remaining_amount) }}</td>
            <td>{{ i.next_due_date || '—' }}</td>
            <td><el-button size="small" type="primary" @click="payInstallment(i.id)">还一期</el-button></td>
          </tr>
          <tr v-if="!d.active_installments.length"><td colspan="6" class="empty-tip">暂无分期</td></tr>
        </tbody>
      </table>
    </div>

    <h3 class="section-title">存款 / 理财</h3>
    <div class="data-table">
      <table>
        <thead><tr><th>名称</th><th>类型</th><th>本金</th><th>年化</th><th>开始日</th><th>到期日</th><th>预计收益</th><th>预计本息</th></tr></thead>
        <tbody>
          <tr v-for="d_item in d.deposits" :key="d_item.id">
            <td>{{ d_item.name }}</td>
            <td>{{ d_item.type }}</td>
            <td>¥ {{ fmt(d_item.principal) }}</td>
            <td>{{ d_item.annual_rate }}%</td>
            <td>{{ d_item.start_date }}</td>
            <td>{{ d_item.end_date || '—' }}</td>
            <td style="color:#67c23a">¥ {{ fmt(d_item.estimated_interest) }}</td>
            <td>¥ {{ fmt(d_item.estimated_total) }}</td>
          </tr>
          <tr v-if="!d.deposits.length"><td colspan="8" class="empty-tip">暂无</td></tr>
        </tbody>
      </table>
    </div>

    <h3 class="section-title">家庭债务</h3>
    <div class="data-table">
      <table>
        <thead><tr><th>债权人</th><th>说明</th><th>总额</th><th>已还</th><th>剩余</th><th>到期日</th></tr></thead>
        <tbody>
          <tr v-for="debt in d.debts" :key="debt.id">
            <td>{{ debt.creditor }}</td>
            <td>{{ debt.description }}</td>
            <td>¥ {{ fmt(debt.total_amount) }}</td>
            <td>¥ {{ fmt(debt.paid_amount) }}</td>
            <td style="color:#f56c6c">¥ {{ fmt(debt.remaining) }}</td>
            <td>{{ debt.due_date || '—' }}</td>
          </tr>
          <tr v-if="!d.debts.length"><td colspan="6" class="empty-tip">暂无</td></tr>
        </tbody>
      </table>
    </div>

    <h3 class="section-title">物品资产</h3>
    <div class="summary-cards">
      <div class="summary-card blue"><div class="label">物品总数</div><div class="value">{{ d.assets_summary?.total_count || 0 }} 件</div></div>
      <div class="summary-card green"><div class="label">购入合计</div><div class="value">¥ {{ fmt(d.assets_summary?.total_purchase) }}</div></div>
      <div class="summary-card purple"><div class="label">当前估值</div><div class="value">¥ {{ fmt(d.assets_summary?.total_current) }}</div></div>
      <div class="summary-card red"><div class="label">总贬值</div><div class="value">¥ {{ fmt(d.assets_summary?.total_depreciation) }}</div></div>
    </div>
    <div class="data-table">
      <table>
        <thead><tr><th>名称</th><th>类目</th><th>购入日</th><th>使用年限</th><th>购入价</th><th>当前估值</th><th>贬值</th><th>状况</th></tr></thead>
        <tbody>
          <tr v-for="a in (d.assets || [])" :key="a.id">
            <td>{{ a.name }}</td><td>{{ a.category }}</td>
            <td>{{ a.purchase_date }}</td><td>{{ a.years_held }} 年</td>
            <td>¥ {{ fmt(a.purchase_price) }}</td>
            <td>¥ {{ fmt(a.current_value) }}</td>
            <td :style="{ color: a.depreciation > 0 ? '#f56c6c' : '#67c23a' }">¥ {{ fmt(a.depreciation) }} ({{ a.depreciation_pct > 0 ? '+' : '' }}{{ a.depreciation_pct }}%)</td>
            <td>{{ a.condition }}</td>
          </tr>
          <tr v-if="!(d.assets || []).length"><td colspan="8" class="empty-tip">暂无</td></tr>
        </tbody>
      </table>
    </div>
  </div>
  `,
  setup() {
    const d = ref({
      period: { year: "", month: "" },
      summary: {
        total_assets: 0, total_liabilities: 0, net_worth: 0,
        last_month_income: 0, last_month_expense: 0,
        total_deposit_principal: 0, total_deposit_interest: 0,
        total_credit_debt: 0, total_debt_remaining: 0,
      },
      cards: [], deposits: [], debts: [],
      active_installments: [], next_month_bills: [],
      last_month_expense_by_category: [], last_month_daily_expense: [],
      last_month_income_by_source: [],
    });
    const pieChart = ref(null), lineChart = ref(null), incomeChart = ref(null);

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    let pieEC, lineEC, incomeEC;

    const load = async () => {
      d.value = await API.get("/api/dashboard");
      await nextTick();
      // 饼图
      if (pieChart.value) {
        pieEC = echarts.init(pieChart.value);
        pieEC.setOption({
          tooltip: { trigger: "item", formatter: "{b}: ¥{c} ({d}%)" },
          series: [{
            type: "pie",
            radius: ["40%", "70%"],
            data: d.value.last_month_expense_by_category.map(x => ({
              name: x.category, value: Math.abs(x.amount),
            })),
            label: { formatter: "{b}\\n¥{c}" },
          }],
        });
      }
      // 线图
      if (lineChart.value) {
        lineEC = echarts.init(lineChart.value);
        lineEC.setOption({
          tooltip: { trigger: "axis" },
          xAxis: { type: "category", data: d.value.last_month_daily_expense.map(x => x.date) },
          yAxis: { type: "value" },
          series: [{
            type: "line", smooth: true,
            data: d.value.last_month_daily_expense.map(x => Math.abs(x.amount)),
            areaStyle: { opacity: 0.15 }, itemStyle: { color: "#f56c6c" },
          }],
        });
      }
      // 收入图
      if (incomeChart.value) {
        incomeEC = echarts.init(incomeChart.value);
        incomeEC.setOption({
          tooltip: { trigger: "item" },
          series: [{
            type: "pie", radius: "60%",
            data: d.value.last_month_income_by_source.map(x => ({ name: x.source, value: x.amount })),
          }],
        });
      }
    };

    const payInstallment = async (id) => {
      await API.put(`/api/accounts/installments/${id}/pay`);
      await load();
    };

    onMounted(load);

    return { d, pieChart, lineChart, incomeChart, fmt, payInstallment };
  },
};

/* ── 账户管理组件 ────────────────────────────────────── */
const AccountsView = {
  template: `
  <div>
    <div class="toolbar">
      <h3 class="section-title" style="margin:0">账户管理</h3>
      <el-button type="primary" @click="openDialog()">添加账户</el-button>
    </div>
    <div class="data-table">
      <table>
        <thead><tr><th>名称</th><th>银行</th><th>类型</th><th>尾号</th><th>余额/欠款</th><th>额度</th><th>账单日</th><th>还款日</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="a in accounts" :key="a.id">
            <td>{{ a.name }}</td>
            <td>{{ a.bank }}</td>
            <td><span class="badge" :class="a.type === '信用卡' ? 'badge-credit' : 'badge-debit'">{{ a.type }}</span></td>
            <td>{{ a.last4 }}</td>
            <td :style="{ color: a.balance < 0 ? '#f56c6c' : '#67c23a' }">¥ {{ fmt(a.balance) }}</td>
            <td>{{ a.credit_limit ? '¥ ' + fmt(a.credit_limit) : '—' }}</td>
            <td>{{ a.billing_day }}日</td>
            <td>{{ a.due_day }}日</td>
            <td>
              <el-button size="small" @click="openDialog(a)">编辑</el-button>
              <el-button size="small" type="danger" @click="remove(a.id)">删除</el-button>
            </td>
          </tr>
          <tr v-if="!accounts.length"><td colspan="9" class="empty-tip">暂无账户</td></tr>
        </tbody>
      </table>
    </div>

    <template v-for="a in accounts" :key="a.id">
      <template v-if="a.type === '信用卡'">
        <h3 class="section-title">{{ a.name }} — 分期管理</h3>
        <div class="data-table">
          <div style="margin-bottom:12px"><el-button size="small" type="primary" @click="openInstDialog(a.id)">添加分期</el-button></div>
          <table>
            <thead><tr><th>标题</th><th>总金额</th><th>期数</th><th>已还</th><th>每期金额</th><th>剩余</th><th>开始日</th><th>状态</th><th>操作</th></tr></thead>
            <tbody>
              <tr v-for="i in installmentsByAccount(a.id)" :key="i.id">
                <td>{{ i.title }}</td>
                <td>¥ {{ fmt(i.total_amount) }}</td>
                <td>{{ i.total_periods }}</td>
                <td>{{ i.paid_periods }}</td>
                <td>¥ {{ fmt(i.period_amount) }}</td>
                <td>¥ {{ fmt(i.remaining_amount) }}</td>
                <td>{{ i.start_date }}</td>
                <td>{{ i.status }}</td>
                <td>
                  <el-button size="small" @click="payInstallment(i.id)">还一期</el-button>
                  <el-button size="small" type="danger" @click="delInstallment(i.id)">删</el-button>
                </td>
              </tr>
              <tr v-if="!installmentsByAccount(a.id).length"><td colspan="9" class="empty-tip">暂无分期</td></tr>
            </tbody>
          </table>
        </div>
      </template>
    </template>

    <el-dialog v-model="dialogVisible" :title="editing.id ? '编辑账户' : '添加账户'" width="500px">
      <el-form label-width="80px">
        <el-form-item label="名称"><el-input v-model="editing.name" /></el-form-item>
        <el-form-item label="银行"><el-input v-model="editing.bank" /></el-form-item>
        <el-form-item label="类型">
          <el-select v-model="editing.type" style="width:100%">
            <el-option label="借记卡" value="借记卡" />
            <el-option label="信用卡" value="信用卡" />
            <el-option label="定期存款" value="定期存款" />
            <el-option label="理财" value="理财" />
          </el-select>
        </el-form-item>
        <el-form-item label="尾号"><el-input v-model="editing.last4" maxlength="4" /></el-form-item>
        <el-form-item label="余额"><el-input-number v-model="editing.balance" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="额度"><el-input-number v-model="editing.credit_limit" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="账单日"><el-input-number v-model="editing.billing_day" :min="1" :max="28" style="width:100%" /></el-form-item>
        <el-form-item label="还款日"><el-input-number v-model="editing.due_day" :min="1" :max="28" style="width:100%" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="editing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="instDialogVisible" title="添加分期" width="500px">
      <el-form label-width="80px">
        <el-form-item label="标题"><el-input v-model="instEditing.title" /></el-form-item>
        <el-form-item label="总金额"><el-input-number v-model="instEditing.total_amount" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="总期数"><el-input-number v-model="instEditing.total_periods" :min="1" style="width:100%" /></el-form-item>
        <el-form-item label="已还期数"><el-input-number v-model="instEditing.paid_periods" :min="0" style="width:100%" /></el-form-item>
        <el-form-item label="手续费率%"><el-input-number v-model="instEditing.fee_rate" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="每期金额"><el-input-number v-model="instEditing.period_amount" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="开始日"><el-date-picker v-model="instEditing.start_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="instEditing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="instDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveInst">保存</el-button>
      </template>
    </el-dialog>
  </div>
  `,
  setup() {
    const accounts = ref([]);
    const installments = ref({});
    const dialogVisible = ref(false);
    const instDialogVisible = ref(false);
    const editing = ref({});
    const instEditing = ref({});

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2 });

    const load = async () => {
      accounts.value = await API.get("/api/accounts");
      // 加载每个信用卡的分期
      for (const a of accounts.value) {
        if (a.type === "信用卡") {
          installments.value[a.id] = await API.get(`/api/accounts/${a.id}/installments`);
        }
      }
    };

    const installmentsByAccount = (aid) => installments.value[aid] || [];

    const openDialog = (a = null) => {
      editing.value = a ? { ...a } : { name: "", bank: "", type: "借记卡", last4: "", balance: 0, credit_limit: 0, billing_day: 1, due_day: 10, note: "" };
      dialogVisible.value = true;
    };

    const save = async () => {
      if (editing.value.id) {
        await API.put(`/api/accounts/${editing.value.id}`, editing.value);
      } else {
        await API.post("/api/accounts", editing.value);
      }
      dialogVisible.value = false;
      await load();
    };

    const remove = async (id) => {
      if (!confirm("确认删除该账户？")) return;
      await API.del(`/api/accounts/${id}`);
      await load();
    };

    const openInstDialog = (aid) => {
      instEditing.value = { account_id: aid, title: "", total_amount: 0, total_periods: 12, paid_periods: 0, fee_rate: 0, period_amount: 0, start_date: new Date().toISOString().slice(0, 10), note: "" };
      instDialogVisible.value = true;
    };

    const saveInst = async () => {
      await API.post(`/api/accounts/${instEditing.value.account_id}/installments`, instEditing.value);
      instDialogVisible.value = false;
      await load();
    };

    const payInstallment = async (id) => {
      await API.put(`/api/accounts/installments/${id}/pay`);
      await load();
    };

    const delInstallment = async (id) => {
      await API.del(`/api/accounts/installments/${id}`);
      await load();
    };

    onMounted(load);

    return { accounts, installments, dialogVisible, instDialogVisible, editing, instEditing, fmt, installmentsByAccount, openDialog, save, remove, openInstDialog, saveInst, payInstallment, delInstallment };
  },
};

/* ── 交易明细组件 ────────────────────────────────────── */
const TransactionsView = {
  template: `
  <div>
    <h3 class="section-title">交易明细</h3>
    <div class="data-table">
      <div class="form-row">
        <el-date-picker v-model="filters.start" type="date" placeholder="开始日期" value-format="YYYY-MM-DD" />
        <el-date-picker v-model="filters.end" type="date" placeholder="结束日期" value-format="YYYY-MM-DD" />
        <el-input v-model="filters.source" placeholder="来源" />
        <el-button @click="load">查询</el-button>
        <el-button type="primary" @click="openDialog()">添加记录</el-button>
      </div>
      <table>
        <thead><tr><th>日期</th><th>来源</th><th>对方</th><th>描述</th><th>分类</th><th>支付方式</th><th>金额</th><th>备注</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="t in txs" :key="t.id">
            <td>{{ t.tx_date }}</td>
            <td>{{ t.source }}</td>
            <td>{{ t.counterpart }}</td>
            <td>{{ t.description }}</td>
            <td>{{ t.category_name || t.raw_category || '—' }}</td>
            <td>{{ t.payment_method || t.account_name || '—' }}</td>
            <td :class="t.amount < 0 ? 'badge badge-expense' : 'badge badge-income'">{{ t.amount < 0 ? '-' : '+' }}¥ {{ fmt(Math.abs(t.amount)) }}</td>
            <td>{{ t.note }}</td>
            <td>
              <el-button size="small" @click="openDialog(t)">编辑</el-button>
              <el-button size="small" type="danger" @click="remove(t.id)">删</el-button>
            </td>
          </tr>
          <tr v-if="!txs.length"><td colspan="9" class="empty-tip">暂无记录</td></tr>
        </tbody>
      </table>
    </div>

    <el-dialog v-model="dialogVisible" :title="editing.id ? '编辑记录' : '添加记录'" width="500px">
      <el-form label-width="80px">
        <el-form-item label="日期"><el-date-picker v-model="editing.tx_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="来源"><el-input v-model="editing.source" /></el-form-item>
        <el-form-item label="分类">
          <el-select v-model="editing.category_id" clearable style="width:100%">
            <el-option v-for="c in categories" :key="c.id" :label="c.kind + ' - ' + c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="对方"><el-input v-model="editing.counterpart" /></el-form-item>
        <el-form-item label="描述"><el-input v-model="editing.description" /></el-form-item>
        <el-form-item label="金额"><el-input-number v-model="editing.amount" :precision="2" style="width:100%" />(负=支出, 正=收入)</el-form-item>
        <el-form-item label="备注"><el-input v-model="editing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
  `,
  setup() {
    const txs = ref([]);
    const categories = ref([]);
    const dialogVisible = ref(false);
    const editing = ref({});
    const filters = reactive({ start: "", end: "", source: "" });

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2 });

    const load = async () => {
      const params = new URLSearchParams();
      if (filters.start) params.append("start", filters.start);
      if (filters.end) params.append("end", filters.end);
      if (filters.source) params.append("source", filters.source);
      txs.value = await API.get("/api/transactions?" + params.toString());
      categories.value = await API.get("/api/categories");
    };

    const openDialog = (t = null) => {
      editing.value = t ? { ...t } : { tx_date: new Date().toISOString().slice(0, 10), source: "手动", counterpart: "", description: "", amount: 0, note: "", category_id: null, raw_category: "", trade_no: "" };
      dialogVisible.value = true;
    };

    const save = async () => {
      if (editing.value.id) {
        await API.put(`/api/transactions/${editing.value.id}`, editing.value);
      } else {
        await API.post("/api/transactions", editing.value);
      }
      dialogVisible.value = false;
      await load();
    };

    const remove = async (id) => {
      await API.del(`/api/transactions/${id}`);
      await load();
    };

    onMounted(load);

    return { txs, categories, dialogVisible, editing, filters, fmt, load, openDialog, save, remove };
  },
};

/* ── 账单导入组件 ────────────────────────────────────── */
const ImportView = {
  template: `
  <div>
    <h3 class="section-title">账单导入</h3>
    <div class="data-table">
      <el-form label-width="100px">
        <el-form-item label="平台">
          <el-select v-model="source" style="width:200px">
            <el-option label="微信支付" value="微信" />
            <el-option label="支付宝" value="支付宝" />
            <el-option label="京东" value="京东" />
          </el-select>
        </el-form-item>
        <el-form-item label="文件">
          <input type="file" ref="fileInput" accept=".csv,.txt,.xlsx,.xls" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="doImport" :loading="loading">导入</el-button>
        </el-form-item>
      </el-form>
      <el-alert v-if="result" :title="msg" type="success" :closable="false" style="margin-top:16px" />
    </div>
  </div>
  `,
  setup() {
    const source = ref("微信");
    const fileInput = ref(null);
    const loading = ref(false);
    const result = ref(null);

    const msg = computed(() => {
      if (!result.value) return "";
      const r = result.value;
      return `导入完成：共 ${r.total} 条，成功 ${r.imported} 条，跳过重复 ${r.skipped} 条`;
    });

    const doImport = async () => {
      if (!fileInput.value.files.length) {
        alert("请选择 CSV 文件");
        return;
      }
      loading.value = true;
      try {
        const fd = new FormData();
        fd.append("file", fileInput.value.files[0]);
        fd.append("source", source.value);
        result.value = await API.upload("/api/import", fd);
      } catch (e) {
        alert("导入失败：" + e.message);
      }
      loading.value = false;
    };

    return { source, fileInput, loading, result, msg, doImport };
  },
};

/* ── 收入管理组件 ────────────────────────────────────── */
const IncomesView = {
  template: `
  <div>
    <div class="toolbar">
      <h3 class="section-title" style="margin:0">收入记录</h3>
      <el-button type="primary" @click="openDialog()">添加收入</el-button>
    </div>
    <div class="data-table">
      <table>
        <thead><tr><th>日期</th><th>来源</th><th>金额</th><th>备注</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="i in incomes" :key="i.id">
            <td>{{ i.income_date }}</td>
            <td>{{ i.source }}</td>
            <td style="color:#67c23a">¥ {{ fmt(i.amount) }}</td>
            <td>{{ i.note }}</td>
            <td><el-button size="small" type="danger" @click="remove(i.id)">删</el-button></td>
          </tr>
          <tr v-if="!incomes.length"><td colspan="5" class="empty-tip">暂无收入记录</td></tr>
        </tbody>
      </table>
    </div>
    <el-dialog v-model="dialogVisible" title="添加收入" width="500px">
      <el-form label-width="80px">
        <el-form-item label="日期"><el-date-picker v-model="editing.income_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="来源"><el-input v-model="editing.source" placeholder="工资/奖金/其他" /></el-form-item>
        <el-form-item label="金额"><el-input-number v-model="editing.amount" :precision="2" :min="0" style="width:100%" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="editing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
  `,
  setup() {
    const incomes = ref([]);
    const dialogVisible = ref(false);
    const editing = ref({});

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2 });

    const load = async () => { incomes.value = await API.get("/api/incomes"); };

    const openDialog = () => {
      editing.value = { income_date: new Date().toISOString().slice(0, 10), source: "工资", amount: 0, note: "" };
      dialogVisible.value = true;
    };

    const save = async () => {
      await API.post("/api/incomes", editing.value);
      dialogVisible.value = false;
      await load();
    };

    const remove = async (id) => {
      await API.del(`/api/incomes/${id}`);
      await load();
    };

    onMounted(load);
    return { incomes, dialogVisible, editing, fmt, openDialog, save, remove };
  },
};

/* ── 存款/理财组件 ────────────────────────────────────── */
const DepositsView = {
  template: `
  <div>
    <div class="toolbar">
      <h3 class="section-title" style="margin:0">存款 / 理财</h3>
      <el-button type="primary" @click="openDialog()">添加</el-button>
    </div>
    <div class="data-table">
      <table>
        <thead><tr><th>名称</th><th>类型</th><th>本金</th><th>年化</th><th>开始</th><th>到期</th><th>持有天数</th><th>预计收益</th><th>预计本息</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="d in deposits" :key="d.id">
            <td>{{ d.name }}</td>
            <td>{{ d.type }}</td>
            <td>¥ {{ fmt(d.principal) }}</td>
            <td>{{ d.annual_rate }}%</td>
            <td>{{ d.start_date }}</td>
            <td>{{ d.end_date || '—' }}</td>
            <td>{{ d.days_held }}</td>
            <td style="color:#67c23a">¥ {{ fmt(d.estimated_interest) }}</td>
            <td>¥ {{ fmt(d.estimated_total) }}</td>
            <td><el-button size="small" @click="openDialog(d)">编辑</el-button>
                <el-button size="small" type="danger" @click="remove(d.id)">删</el-button></td>
          </tr>
          <tr v-if="!deposits.length"><td colspan="10" class="empty-tip">暂无</td></tr>
        </tbody>
      </table>
    </div>
    <el-dialog v-model="dialogVisible" :title="editing.id ? '编辑' : '添加'" width="500px">
      <el-form label-width="80px">
        <el-form-item label="名称"><el-input v-model="editing.name" /></el-form-item>
        <el-form-item label="类型">
          <el-select v-model="editing.type" style="width:100%">
            <el-option label="定期存款" value="定期存款" />
            <el-option label="理财产品" value="理财产品" />
          </el-select>
        </el-form-item>
        <el-form-item label="本金"><el-input-number v-model="editing.principal" :precision="2" :min="0" style="width:100%" /></el-form-item>
        <el-form-item label="年化%"><el-input-number v-model="editing.annual_rate" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="开始日"><el-date-picker v-model="editing.start_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="到期日"><el-date-picker v-model="editing.end_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="浮动收益">
          <el-switch v-model="editing.is_floating" />
        </el-form-item>
        <template v-if="editing.is_floating">
          <el-form-item label="当前估值"><el-input-number v-model="editing.current_value" :precision="2" style="width:100%" /></el-form-item>
        </template>
        <el-form-item label="备注"><el-input v-model="editing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
  `,
  setup() {
    const deposits = ref([]);
    const dialogVisible = ref(false);
    const editing = ref({});

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2 });

    const load = async () => { deposits.value = await API.get("/api/deposits"); };

    const openDialog = (d = null) => {
      editing.value = d ? { ...d } : { name: "", type: "定期存款", principal: 0, annual_rate: 0, start_date: new Date().toISOString().slice(0, 10), end_date: null, is_floating: false, current_value: 0, note: "" };
      dialogVisible.value = true;
    };

    const save = async () => {
      if (editing.value.id) {
        await API.put(`/api/deposits/${editing.value.id}`, editing.value);
      } else {
        await API.post("/api/deposits", editing.value);
      }
      dialogVisible.value = false;
      await load();
    };

    const remove = async (id) => { await API.del(`/api/deposits/${id}`); await load(); };

    onMounted(load);
    return { deposits, dialogVisible, editing, fmt, openDialog, save, remove };
  },
};

/* ── 债务管理组件 ────────────────────────────────────── */
const DebtsView = {
  template: `
  <div>
    <div class="toolbar">
      <h3 class="section-title" style="margin:0">家庭债务</h3>
      <el-button type="primary" @click="openDialog()">添加债务</el-button>
    </div>
    <div class="data-table">
      <table>
        <thead><tr><th>债权人</th><th>说明</th><th>总额</th><th>已还</th><th>剩余</th><th>到期日</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="d in debts" :key="d.id">
            <td>{{ d.creditor }}</td>
            <td>{{ d.description }}</td>
            <td>¥ {{ fmt(d.total_amount) }}</td>
            <td>¥ {{ fmt(d.paid_amount) }}</td>
            <td style="color:#f56c6c">¥ {{ fmt(d.remaining) }}</td>
            <td>{{ d.due_date || '—' }}</td>
            <td><el-button size="small" @click="openDialog(d)">编辑</el-button>
                <el-button size="small" type="danger" @click="remove(d.id)">删</el-button></td>
          </tr>
          <tr v-if="!debts.length"><td colspan="7" class="empty-tip">暂无</td></tr>
        </tbody>
      </table>
    </div>
    <el-dialog v-model="dialogVisible" :title="editing.id ? '编辑债务' : '添加债务'" width="500px">
      <el-form label-width="80px">
        <el-form-item label="债权人"><el-input v-model="editing.creditor" /></el-form-item>
        <el-form-item label="说明"><el-input v-model="editing.description" /></el-form-item>
        <el-form-item label="总额"><el-input-number v-model="editing.total_amount" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="已还"><el-input-number v-model="editing.paid_amount" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="到期日"><el-date-picker v-model="editing.due_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="editing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
  `,
  setup() {
    const debts = ref([]);
    const dialogVisible = ref(false);
    const editing = ref({});

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2 });

    const load = async () => { debts.value = await API.get("/api/debts"); };

    const openDialog = (d = null) => {
      editing.value = d ? { ...d } : { creditor: "", description: "", total_amount: 0, paid_amount: 0, due_date: null, note: "", settled: false };
      dialogVisible.value = true;
    };

    const save = async () => {
      if (editing.value.id) {
        await API.put(`/api/debts/${editing.value.id}`, editing.value);
      } else {
        await API.post("/api/debts", editing.value);
      }
      dialogVisible.value = false;
      await load();
    };

    const remove = async (id) => { await API.del(`/api/debts/${id}`); await load(); };

    onMounted(load);
    return { debts, dialogVisible, editing, fmt, openDialog, save, remove };
  },
};

/* ── 物品资产组件 ────────────────────────────────────── */
const AssetsView = {
  template: `
  <div>
    <div class="toolbar">
      <h3 class="section-title" style="margin:0">物品资产</h3>
      <el-button type="primary" @click="openDialog()">添加物品</el-button>
    </div>
    <div class="summary-cards">
      <div class="summary-card blue"><div class="label">物品总数</div><div class="value">{{ summary.total_count || 0 }} 件</div></div>
      <div class="summary-card green"><div class="label">购入合计</div><div class="value">¥ {{ fmt(summary.total_purchase) }}</div></div>
      <div class="summary-card purple"><div class="label">当前估值合计</div><div class="value">¥ {{ fmt(summary.total_current) }}</div></div>
      <div class="summary-card red"><div class="label">总贬值</div><div class="value">¥ {{ fmt(summary.total_depreciation) }}</div></div>
    </div>
    <div class="data-table">
      <table>
        <thead><tr><th>名称</th><th>类目</th><th>购入日</th><th>使用年限</th><th>购入价</th><th>当前估值</th><th>贬值额</th><th>贬值率</th><th>状况</th><th>位置</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="a in assets" :key="a.id">
            <td>{{ a.name }}</td>
            <td>{{ a.category }}</td>
            <td>{{ a.purchase_date }}</td>
            <td>{{ a.years_held }} 年</td>
            <td>¥ {{ fmt(a.purchase_price) }}</td>
            <td>¥ {{ fmt(a.current_value) }}</td>
            <td :style="{ color: a.depreciation > 0 ? '#f56c6c' : '#67c23a' }">¥ {{ fmt(a.depreciation) }}</td>
            <td>{{ a.depreciation_pct > 0 ? '+' : '' }}{{ a.depreciation_pct }}%</td>
            <td><span class="badge" :class="condBadge(a.condition)">{{ a.condition }}</span></td>
            <td>{{ a.location || '—' }}</td>
            <td><el-button size="small" @click="openDialog(a)">编辑</el-button>
                <el-button size="small" type="danger" @click="remove(a.id)">删</el-button></td>
          </tr>
          <tr v-if="!assets.length"><td colspan="11" class="empty-tip">暂无物品</td></tr>
        </tbody>
      </table>
    </div>
    <el-dialog v-model="dialogVisible" :title="editing.id ? '编辑物品' : '添加物品'" width="600px">
      <el-form label-width="90px">
        <el-form-item label="名称"><el-input v-model="editing.name" /></el-form-item>
        <el-form-item label="类目">
          <el-select v-model="editing.category" style="width:100%" allow-create filterable>
            <el-option label="电子产品" value="电子产品" />
            <el-option label="家具" value="家具" />
            <el-option label="家电" value="家电" />
            <el-option label="服饰鞋包" value="服饰鞋包" />
            <el-option label="珠宝手表" value="珠宝手表" />
            <el-option label="图书乐器" value="图书乐器" />
            <el-option label="运动户外" value="运动户外" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
        <el-form-item label="购入日"><el-date-picker v-model="editing.purchase_date" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="购入价"><el-input-number v-model="editing.purchase_price" :precision="2" :min="0" style="width:100%" /></el-form-item>
        <el-form-item label="开始使用"><el-date-picker v-model="editing.used_since" type="date" value-format="YYYY-MM-DD" style="width:100%" /></el-form-item>
        <el-form-item label="当前估值"><el-input-number v-model="editing.current_value" :precision="2" style="width:100%" /></el-form-item>
        <el-form-item label="状况">
          <el-select v-model="editing.condition" style="width:100%">
            <el-option label="在用" value="在用" />
            <el-option label="闲置" value="闲置" />
            <el-option label="收纳" value="收纳" />
            <el-option label="已出售" value="已出售" />
            <el-option label="已报废" value="已报废" />
            <el-option label="丢失" value="丢失" />
          </el-select>
        </el-form-item>
        <el-form-item label="存放位置"><el-input v-model="editing.location" /></el-form-item>
        <el-form-item label="序列号"><el-input v-model="editing.serial_no" /></el-form-item>
        <el-form-item label="备注"><el-input v-model="editing.note" type="textarea" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>
  </div>
  `,
  setup() {
    const assets = ref([]);
    const summary = ref({});
    const dialogVisible = ref(false);
    const editing = ref({});

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const condBadge = (c) => ({
      "在用": "badge-debit",
      "闲置": "badge-credit",
      "收纳": "badge-credit",
      "已出售": "badge-expense",
      "已报废": "badge-expense",
      "丢失": "badge-expense",
    }[c] || "badge-debit");

    const load = async () => {
      assets.value = await API.get("/api/assets");
      summary.value = await API.get("/api/assets/summary");
    };

    const openDialog = (a = null) => {
      editing.value = a ? { ...a } : {
        name: "", category: "电子产品",
        purchase_date: new Date().toISOString().slice(0, 10),
        purchase_price: 0, used_since: null, current_value: 0,
        condition: "在用", location: "", serial_no: "", note: "", archived: false,
      };
      dialogVisible.value = true;
    };

    const save = async () => {
      if (editing.value.id) {
        await API.put(`/api/assets/${editing.value.id}`, editing.value);
      } else {
        await API.post("/api/assets", editing.value);
      }
      dialogVisible.value = false;
      await load();
    };

    const remove = async (id) => { await API.del(`/api/assets/${id}`); await load(); };
    onMounted(load);
    return { assets, summary, dialogVisible, editing, fmt, condBadge, openDialog, save, remove };
  },
};

/* ── 账户核对组件 ────────────────────────────────────── */
const ReconcileView = {
  template: `
  <div>
    <h3 class="section-title">账户余额核对</h3>
    <div style="margin-bottom:12px;color:#909399;font-size:13px">
      导入账单后系统自动建卡并统计期间变动。填入"当前真实余额"后保存，系统自动倒推期初余额。
      <br>信用卡的余额为负数（欠款），借记卡为正数。
    </div>
    <div class="data-table">
      <table>
        <thead><tr>
          <th>账户</th><th>类型</th><th>尾号</th>
          <th>交易笔数</th><th>期间支出</th><th>期间收入</th><th>净变动</th>
          <th>期初余额(倒推)</th><th>当前余额(手动填)</th><th>操作</th>
        </tr></thead>
        <tbody>
          <tr v-for="r in rows" :key="r.id">
            <td>{{ r.name }}</td>
            <td><span class="badge" :class="r.type === '信用卡' ? 'badge-credit' : 'badge-debit'">{{ r.type }}</span></td>
            <td>{{ r.last4 || '—' }}</td>
            <td>{{ r.tx_count }}</td>
            <td style="color:#f56c6c">¥ {{ fmt(r.total_expense) }}</td>
            <td style="color:#67c23a">¥ {{ fmt(r.total_income) }}</td>
            <td :style="{ color: r.net_change < 0 ? '#f56c6c' : '#67c23a' }">
              {{ r.net_change >= 0 ? '+' : '' }}¥ {{ fmt(r.net_change) }}
            </td>
            <td style="color:#909399">¥ {{ fmt(r.estimated_initial) }}</td>
            <td>
              <el-input-number
                v-model="r.current_balance"
                :precision="2"
                :controls="false"
                size="small"
                style="width:130px"
                @change="recalcRow(r)"
              />
            </td>
            <td>
              <el-button size="small" type="primary" @click="saveBalance(r)">保存</el-button>
            </td>
          </tr>
          <tr v-if="!rows.length"><td colspan="10" class="empty-tip">暂无账户（导入账单后自动创建）</td></tr>
        </tbody>
      </table>
    </div>

    <h3 class="section-title" style="margin-top:24px">汇总</h3>
    <div class="summary-cards">
      <div class="summary-card green"><div class="label">借记卡余额合计</div><div class="value">¥ {{ fmt(totalDebit) }}</div></div>
      <div class="summary-card red"><div class="label">信用卡欠款合计</div><div class="value">¥ {{ fmt(totalCredit) }}</div></div>
      <div class="summary-card blue"><div class="label">净资产</div><div class="value">¥ {{ fmt(totalDebit - totalCredit) }}</div></div>
    </div>
  </div>
  `,
  setup() {
    const rows = ref([]);

    const fmt = (v) => (v || 0).toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

    const load = async () => {
      rows.value = await API.get("/api/accounts/reconcile");
    };

    const recalcRow = (r) => {
      r.estimated_initial = Math.round((r.current_balance - r.net_change) * 100) / 100;
    };

    const saveBalance = async (r) => {
      await API.put(`/api/accounts/${r.id}/balance`, { balance: r.current_balance });
      recalcRow(r);
    };

    const totalDebit = computed(() => {
      return rows.value.filter(r => r.type === "借记卡").reduce((s, r) => s + (r.current_balance || 0), 0);
    });

    const totalCredit = computed(() => {
      return Math.abs(rows.value.filter(r => r.type === "信用卡").reduce((s, r) => s + (r.current_balance || 0), 0));
    });

    onMounted(load);

    return { rows, fmt, recalcRow, saveBalance, totalDebit, totalCredit };
  },
};

/* ── 主应用 ─────────────────────────────────────────── */
const App = {
  template: `
  <div class="nav-bar">
    <div class="logo">💰 家庭财务</div>
    <div class="nav-items">
      <div class="nav-item" :class="{ active: tab === 'dashboard' }" @click="tab = 'dashboard'">看板</div>
      <div class="nav-item" :class="{ active: tab === 'accounts' }" @click="tab = 'accounts'">账户</div>
      <div class="nav-item" :class="{ active: tab === 'reconcile' }" @click="tab = 'reconcile'">核对</div>
      <div class="nav-item" :class="{ active: tab === 'transactions' }" @click="tab = 'transactions'">明细</div>
      <div class="nav-item" :class="{ active: tab === 'import' }" @click="tab = 'import'">导入</div>
      <div class="nav-item" :class="{ active: tab === 'incomes' }" @click="tab = 'incomes'">收入</div>
      <div class="nav-item" :class="{ active: tab === 'deposits' }" @click="tab = 'deposits'">存款理财</div>
            <div class="nav-item" :class="{ active: tab === 'assets' }" @click="tab = 'assets'">物品</div>
      <div class="nav-item" :class="{ active: tab === 'debts' }" @click="tab = 'debts'">债务</div>
    </div>
  </div>
  <div class="main-content">
    <component :is="currentView" />
  </div>
  `,
  setup() {
    const tab = ref("dashboard");
    const views = {
      dashboard: DashboardView, accounts: AccountsView, reconcile: ReconcileView,
      transactions: TransactionsView, import: ImportView,
      incomes: IncomesView, deposits: DepositsView, assets: AssetsView, debts: DebtsView,
    };
    const currentView = computed(() => views[tab.value]);
    return { tab, currentView };
  },
};

const app = createApp(App);
app.use(ElementPlus);
app.mount("#app");