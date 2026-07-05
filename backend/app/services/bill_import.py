"""账单导入解析。

支持微信支付（xlsx）、支付宝（csv）、京东（csv）的账单导出。
微信支付目前导出为 xlsx 格式，支付宝和京东通常是 csv。

微信 xlsx 列结构（第 18 行为表头）：
  交易时间, 交易类型, 交易对方, 商品, 收/支, 金额(元), 支付方式, 当前状态, 交易单号, 商户单号, 备注

特殊处理：
  - 亲属卡交易（支出）→ 归入"亲属卡支出"分类
  - 亲属卡交易-退款（收入）→ 归入"退款收入"分类
  - 中性交易（收/支='/'）→ 信用卡还款、零钱提现等，跳过不计入收支
  - 商户消费类型 → 根据"交易对方"和"商品"关键词推断分类
  - 支付方式列 → 自动解析银行名和卡尾号，自动创建/匹配账户，绑定到每条交易
  - 收入且支付方式='/' 但状态含'已存入零钱' → 视为微信零钱账户收入
"""
from __future__ import annotations

import csv
import io
import re
import datetime as dt
from dataclasses import dataclass, field
from typing import Iterator

from ..models.transaction import Transaction
from ..models.category import Category
from ..models.account import Account, AccountType


@dataclass
class ParsedRow:
    tx_date: dt.date
    source: str  # 微信 / 支付宝 / 京东
    raw_category: str
    counterpart: str
    description: str
    amount: float  # 支出为负，收入为正，中性交易为 0（跳过）
    note: str
    trade_no: str
    direction: str  # 支出 / 收入 / 中性交易
    payment_method: str = ""  # 支付方式原文，如"建设银行信用卡(7402)"
    status: str = ""  # 当前状态，如"已存入零钱"


# ── 支付方式解析 ───────────────────────────────────────

def parse_payment_method(pm: str) -> dict | None:
    """从支付方式解析出银行卡/钱包信息。

    支持微信和支付宝的支付方式：
    - 微信零钱、数字人民币钱包
    - 银行信用卡(尾号)、储蓄卡(尾号)
    - 支付宝花呗、账户余额
    """
    if not pm or pm == '/':
        return None
    pm = pm.strip()

    if pm == '零钱':
        return {'bank': '微信', 'type': '借记卡', 'last4': '', 'name': '微信零钱'}

    # 支付宝余额
    if pm in ('账户余额', '账户余额(个人余额)'):
        return {'bank': '支付宝', 'type': '借记卡', 'last4': '', 'name': '支付宝余额'}

    # 支付宝花呗
    if '花呗' in pm:
        return {'bank': '支付宝', 'type': '信用卡', 'last4': '', 'name': '支付宝花呗'}

    # 哈啰骑行卡等特殊支付
    if '骑行卡' in pm:
        return None  # 不建卡

    # 京东账单里的泛化支付方式 — 不是银行卡，不建账户
    if pm in ('微信支付', '余额', '京东余额', '白条', '京东白条', '京豆', 'E卡', '京东E卡'):
        return None  # 不建卡，交易仍保留 payment_method 原文

    # 支付宝花呗分期也跳过（不是银行卡）
    if '花呗分期' in pm:
        return None

    # 数字人民币-XX钱包(NNNN)
    m = re.match(r'数字人民币-(.+?)钱包\((\d+)\)', pm)
    if m:
        bank = m.group(1); last4 = m.group(2)
        return {'bank': bank, 'type': '借记卡', 'last4': last4,
                'name': f'{bank}数字人民币钱包({last4})'}

    # 银行信用卡(NNNN) / 储蓄卡(NNNN)
    m = re.match(r'(.+?)(信用卡|储蓄卡)\((\d+)\)', pm)
    if m:
        bank = m.group(1); card_type_name = m.group(2); last4 = m.group(3)
        account_type = '信用卡' if card_type_name == '信用卡' else '借记卡'
        return {'bank': bank, 'type': account_type, 'last4': last4, 'name': pm}

    return {'bank': '未知', 'type': '借记卡', 'last4': '', 'name': pm}


# ── 列名模糊匹配 ──────────────────────────────────────

def _find_col(headers: list[str], *keywords: str) -> str | None:
    for h in headers:
        hl = str(h).lower().strip()
        for kw in keywords:
            if kw in hl:
                return h
    return None


def _parse_amount(s) -> float:
    if s is None:
        return 0.0
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).replace("¥", "").replace(",", "").replace("，", "").strip()
    m = re.search(r"[-+]?\d+\.?\d*", s)
    return float(m.group()) if m else 0.0


def _parse_date(s) -> dt.date | None:
    if s is None:
        return None
    if isinstance(s, dt.datetime):
        return s.date()
    if isinstance(s, dt.date):
        return s
    s = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S",
                "%Y/%m/%d %H:%M", "%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def parse_xlsx(content: bytes, source: str) -> list[ParsedRow]:
    """解析微信 xlsx 账单。前 17 行是说明，第 18 行是表头。"""
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True)
    ws = wb.active
    all_rows = list(ws.iter_rows(values_only=True))
    wb.close()

    header_idx = -1
    for i, row in enumerate(all_rows):
        if row and any(cell and "交易时间" in str(cell) for cell in row):
            header_idx = i
            break

    if header_idx < 0:
        raise ValueError("无法识别 xlsx 表头（未找到含'交易时间'的行）")

    headers = [str(h).strip() if h else "" for h in all_rows[header_idx]]
    data_rows = all_rows[header_idx + 1:]

    return _parse_wechat_rows(headers, data_rows, source, is_dict=False)


def parse_csv(content: bytes, source: str) -> list[ParsedRow]:
    """解析 CSV 内容（支付宝/京东/旧版微信）。

    支付宝 CSV 通常是 GBK 编码，微信旧版 CSV 是 UTF-8-sig。
    自动尝试多种编码解码。
    """
    # 自动检测编码
    text = None
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030", "gb2312"):
        try:
            text = content.decode(enc)
            break
        except (UnicodeDecodeError, LookupError):
            continue
    if text is None:
        text = content.decode("utf-8", errors="replace")

    lines = text.splitlines()
    header_idx = -1
    for i, line in enumerate(lines):
        if "," in line or "\t" in line:
            if any(kw in line for kw in ("交易时间", "创建时间", "日期", "交易号", "订单号")):
                header_idx = i
                break
    if header_idx < 0:
        raise ValueError("无法识别 CSV 表头，请确认文件格式")

    data_text = "\n".join(lines[header_idx:])
    delimiter = "\t" if "\t" in lines[header_idx] else ","
    reader = csv.DictReader(io.StringIO(data_text), delimiter=delimiter)
    headers = list(reader.fieldnames or [])

    if source == "微信":
        return _parse_wechat_rows(headers, list(reader), source, is_dict=True)
    elif source == "支付宝":
        return _parse_alipay_rows(headers, list(reader))
    else:
        return _parse_jd_rows(headers, list(reader))


def _parse_alipay_rows(headers: list[str], data_rows: list) -> list[ParsedRow]:
    """解析支付宝 CSV 行。

    支付宝表头: 交易时间,交易分类,交易对方,对方账号,商品说明,收/支,金额,收/付款方式,交易状态,交易订单号,商家订单号,备注,
    特殊处理:
    - 支付方式有 & 组合（如"浦发银行信用卡(6607)&支付宝立减"），取 & 前面的主卡
    - 支付方式有分期（如"浦发银行信用卡分期(6607) 3期"），解析出卡号
    - 收/支 = "不计收支" → 跳过（花呗还款、退款等）
    - 交易分类已自带合理分类名（交通出行、餐饮美食等），直接用于匹配
    """
    col_date = _find_col(headers, "交易时间")
    col_category = _find_col(headers, "交易分类")
    col_counterpart = _find_col(headers, "交易对方")
    col_desc = _find_col(headers, "商品说明", "商品")
    col_direction = _find_col(headers, "收/支", "收支")
    col_amount = _find_col(headers, "金额")
    col_payment = _find_col(headers, "收/付款方式", "支付方式")
    col_status = _find_col(headers, "交易状态", "状态")
    col_trade_no = _find_col(headers, "交易订单号", "交易号")
    col_note = _find_col(headers, "备注")

    rows: list[ParsedRow] = []
    for raw in data_rows:
        if not isinstance(raw, dict):
            continue

        def get_cell(key):
            return (raw.get(key) or "").strip() if key else ""

        tx_date = _parse_date(get_cell(col_date))
        if not tx_date:
            continue

        amount = _parse_amount(get_cell(col_amount))
        direction = get_cell(col_direction)
        counterpart = get_cell(col_counterpart)
        desc = get_cell(col_desc)
        category = get_cell(col_category)
        payment_method = get_cell(col_payment)
        trade_no = get_cell(col_trade_no).rstrip("\t")
        note = get_cell(col_note)
        status = get_cell(col_status)

        if amount == 0 and not counterpart and not desc:
            continue
        if "不计" in direction:
            continue

        if "支" in direction:
            amount = -abs(amount)
        elif "收" in direction:
            amount = abs(amount)

        # 处理支付方式：取 & 前面的主卡
        if "&" in payment_method:
            payment_method = payment_method.split("&")[0].strip()

        # 处理分期表达式："浦发银行信用卡分期(6607) 3期" → "浦发银行信用卡(6607)"
        payment_method = re.sub(r'信用卡分期\((\d+)\)\s*\d+期', r'信用卡(\1)', payment_method)
        payment_method = re.sub(r'储蓄卡分期\((\d+)\)\s*\d+期', r'储蓄卡(\1)', payment_method)

        rows.append(ParsedRow(
            tx_date=tx_date,
            source="支付宝",
            raw_category=category,
            counterpart=counterpart,
            description=desc or counterpart or category,
            amount=round(amount, 2),
            note=note if note not in ("/", "--") else "",
            trade_no=trade_no,
            direction=direction or ("支出" if amount < 0 else "收入" if amount > 0 else "中性交易"),
            payment_method=payment_method,
            status=status,
        ))
    return rows


def _parse_jd_rows(headers: list[str], data_rows: list) -> list[ParsedRow]:
    """解析京东 CSV 行。"""
    rows: list[ParsedRow] = []
    col_date = _find_col(headers, "交易创建时间", "创建时间", "交易时间", "日期", "付款时间")
    col_counterpart = _find_col(headers, "交易对方", "对方")
    col_desc = _find_col(headers, "商品", "商品名称", "描述", "商品说明")
    col_amount = _find_col(headers, "金额")
    col_category = _find_col(headers, "交易类型", "交易分类", "交易来源", "类型")
    col_trade_no = _find_col(headers, "交易单号", "交易号", "订单号", "商户单号", "商家订单号", "交易订单号")
    col_note = _find_col(headers, "备注")
    col_direction = _find_col(headers, "收/支", "收支")
    col_payment = _find_col(headers, "支付方式", "收/付款方式")

    for raw in data_rows:
        if not isinstance(raw, dict):
            continue

        def get_cell(key):
            return (raw.get(key) or "").strip() if key else ""

        tx_date = _parse_date(get_cell(col_date))
        if not tx_date:
            continue
        amount = _parse_amount(get_cell(col_amount))
        direction = get_cell(col_direction)
        if "支" in direction:
            amount = -abs(amount)
        elif "收" in direction:
            amount = abs(amount)
        if amount == 0 and not get_cell(col_counterpart):
            continue
        rows.append(ParsedRow(
            tx_date=tx_date,
            source="京东",
            raw_category=get_cell(col_category),
            counterpart=get_cell(col_counterpart),
            description=get_cell(col_desc) or get_cell(col_counterpart),
            amount=round(amount, 2),
            note=get_cell(col_note),
            trade_no=get_cell(col_trade_no),
            direction=direction or ("支出" if amount < 0 else "收入" if amount > 0 else "中性交易"),
            payment_method=get_cell(col_payment),
        ))
    return rows

def _parse_wechat_rows(
    headers: list[str],
    data_rows: list,
    source: str,
    is_dict: bool = False,
) -> list[ParsedRow]:
    """解析微信账单行（xlsx 和旧版 CSV 共用）。"""
    col_date = _find_col(headers, "交易时间")
    col_type = _find_col(headers, "交易类型")
    col_counterpart = _find_col(headers, "交易对方")
    col_desc = _find_col(headers, "商品")
    col_direction = _find_col(headers, "收/支")
    col_amount = _find_col(headers, "金额")
    col_payment = _find_col(headers, "支付方式")
    col_status = _find_col(headers, "当前状态", "状态")
    col_trade_no = _find_col(headers, "交易单号")
    col_note = _find_col(headers, "备注")

    def get_cell(row, col_name: str) -> str:
        if col_name is None:
            return ""
        if is_dict:
            return row.get(col_name, "") or ""
        idx = headers.index(col_name) if col_name in headers else -1
        return row[idx] if 0 <= idx < len(row) else ""

    rows: list[ParsedRow] = []
    for raw in data_rows:
        tx_date = _parse_date(get_cell(raw, col_date))
        if not tx_date:
            continue
        tx_type = str(get_cell(raw, col_type) or "").strip()
        counterpart = str(get_cell(raw, col_counterpart) or "").strip()
        desc = str(get_cell(raw, col_desc) or "").strip()
        amount = _parse_amount(get_cell(raw, col_amount))
        direction = str(get_cell(raw, col_direction) or "").strip()
        trade_no = str(get_cell(raw, col_trade_no) or "").strip()
        note = str(get_cell(raw, col_note) or "").strip()
        payment_method = str(get_cell(raw, col_payment) or "").strip()
        status = str(get_cell(raw, col_status) or "").strip()

        if amount == 0 and not counterpart and not desc:
            continue
        # 中性交易跳过
        if direction == "/":
            continue
        if "支" in direction:
            amount = -abs(amount)
        elif "收" in direction:
            amount = abs(amount)
        # 亲属卡交易
        if "亲属卡" in tx_type:
            desc = f"[亲属卡] {desc}" if desc and desc != "/" else f"[亲属卡] {counterpart}"

        # 收入但支付方式为空/"/"，且状态含"已存入零钱" → 归入微信零钱
        if direction == "收入" and (not payment_method or payment_method == "/"):
            if "零钱" in status:
                payment_method = "零钱"

        rows.append(ParsedRow(
            tx_date=tx_date, source=source,
            raw_category=tx_type,
            counterpart=counterpart,
            description=desc or counterpart or tx_type,
            amount=round(amount, 2),
            note=note if note != "/" else "",
            trade_no=trade_no,
            direction=direction or ("支出" if amount < 0 else "收入" if amount > 0 else "中性交易"),
            payment_method=payment_method,
            status=status,
        ))
    return rows


# ── 分类匹配 ──────────────────────────────────────────

# 原始分类名 → 系统分类（直接匹配）
CATEGORY_MAP_SYNONYM: dict[str, str] = {
    "亲属卡交易": "亲属卡支出",
    "亲属卡交易-退款": "退款收入",
    "退款": "退款收入",
    "转账": "转账退款",
    "信用卡还款": "转账退款",
    "工资": "工资薪酬",
    "薪酬": "工资薪酬",
    # 支付宝分类名 → 系统分类
    "爱车养车": "交通出行",
    "数码电器": "日用百货",
    "文化休闲": "文教娱乐",
    "服饰装扮": "服饰美容",
    "家居家装": "住房物业",
    "充值缴费": "水电网费",
    "信用借还": "转账退款",
    "亲友代付": "亲属卡支出",
    "投资理财": "投资理财",
}

# 交易对方/商品描述关键词 → 系统分类（基于名称推断）
COUNTERPART_MAP: list[tuple[str, str]] = [
    # 餐饮美食
    ("美团", "餐饮美食"), ("饿了么", "餐饮美食"), ("肯德基", "餐饮美食"),
    ("麦当劳", "餐饮美食"), ("星巴克", "餐饮美食"), ("萨莉亚", "餐饮美食"),
    ("海底捞", "餐饮美食"), ("喜茶", "餐饮美食"), ("瑞幸", "餐饮美食"),
    ("蜜雪冰城", "餐饮美食"), ("必胜客", "餐饮美食"), ("汉堡王", "餐饮美食"),
    ("华莱士", "餐饮美食"), ("外卖", "餐饮美食"), ("咖啡", "餐饮美食"),
    ("奶茶", "餐饮美食"), ("餐厅", "餐饮美食"), ("火锅", "餐饮美食"),
    ("烧烤", "餐饮美食"), ("面馆", "餐饮美食"), ("美食", "餐饮美食"),
    ("甜品", "餐饮美食"), ("寿司", "餐饮美食"), ("manner", "餐饮美食"),
    ("luckin", "餐饮美食"), ("捏捏虎", "餐饮美食"), ("粉面", "餐饮美食"),
    ("正新", "餐饮美食"), ("塔斯汀", "餐饮美食"), ("老乡鸡", "餐饮美食"),
    ("袁记云饺", "餐饮美食"), ("尊宝", "餐饮美食"),
    ("包子", "餐饮美食"), ("大家乐", "餐饮美食"), ("subway", "餐饮美食"),
    ("酒家", "餐饮美食"), ("快餐", "餐饮美食"), ("煲仔饭", "餐饮美食"),
    ("城际", "餐饮美食"), ("功夫", "餐饮美食"), ("拌", "餐饮美食"),
    ("啫", "餐饮美食"), ("狮头", "餐饮美食"),
    # 交通出行
    ("滴滴", "交通出行"), ("高德打车", "交通出行"), ("打车", "交通出行"),
    ("地铁", "交通出行"), ("公交", "交通出行"), ("停车", "交通出行"),
    ("加油", "交通出行"), ("中石化", "交通出行"), ("中石油", "交通出行"),
    ("etc", "交通出行"), ("12306", "交通出行"), ("高铁", "交通出行"),
    ("火车", "交通出行"), ("机票", "交通出行"), ("航空", "交通出行"),
    ("代驾", "交通出行"), ("哈啰", "交通出行"), ("单车", "交通出行"),
    ("停车费", "交通出行"), ("广州体育学院", "交通出行"),
    ("创米出行", "交通出行"), ("岭南通", "交通出行"), ("城投", "交通出行"),
    ("车场", "交通出行"), ("充电", "交通出行"), ("顺易通", "交通出行"),
    # 日用百货
    ("京东", "日用百货"), ("天猫", "日用百货"), ("淘宝", "日用百货"),
    ("盒马", "日用百货"), ("永辉", "日用百货"), ("沃尔玛", "日用百货"),
    ("大润发", "日用百货"), ("家乐福", "日用百货"), ("超市", "日用百货"),
    ("便利店", "日用百货"), ("711", "日用百货"), ("7-11", "日用百货"),
    ("美宜佳", "日用百货"), ("罗森", "日用百货"), ("全家", "日用百货"),
    ("日用", "日用百货"), ("百货", "日用百货"), ("拼多多", "日用百货"),
    ("名创优品", "日用百货"), ("无印良品", "日用百货"), ("muji", "日用百货"),
    ("华润万家", "日用百货"), ("7eleven", "日用百货"), ("eleven", "日用百货"),
    ("魔盒", "日用百货"),
    # 服饰美容
    ("优衣库", "服饰美容"), ("zara", "服饰美容"), ("耐克", "服饰美容"),
    ("nike", "服饰美容"), ("阿迪达斯", "服饰美容"), ("理发", "服饰美容"),
    ("美甲", "服饰美容"), ("美容", "服饰美容"), ("化妆", "服饰美容"),
    ("美发", "服饰美容"), ("服饰", "服饰美容"), ("服装", "服饰美容"),
    # 住房物业
    ("物业", "住房物业"), ("房租", "住房物业"), ("租金", "住房物业"),
    ("房产", "住房物业"), ("住宅", "住房物业"), ("公寓", "住房物业"),
    # 水电网费
    ("电费", "水电网费"), ("水费", "水电网费"), ("燃气", "水电网费"),
    ("煤气", "水电网费"), ("宽带", "水电网费"), ("话费", "水电网费"),
    ("中国移动", "水电网费"), ("中国联通", "水电网费"), ("中国电信", "水电网费"),
    ("国家电网", "水电网费"), ("南方电网", "水电网费"), ("联通", "水电网费"),
    ("电信", "水电网费"), ("移动", "水电网费"),
    # 医疗健康
    ("医院", "医疗健康"), ("药房", "医疗健康"), ("药店", "医疗健康"),
    ("同仁堂", "医疗健康"), ("诊所", "医疗健康"), ("牙科", "医疗健康"),
    ("体检", "医疗健康"), ("核酸", "医疗健康"), ("疫苗", "医疗健康"),
    ("药品", "医疗健康"), ("挂号", "医疗健康"), ("口腔", "医疗健康"),
    ("眼科", "医疗健康"),
    # 文教娱乐
    ("电影", "文教娱乐"), ("影院", "文教娱乐"), ("万达", "文教娱乐"),
    ("演出", "文教娱乐"), ("演唱", "文教娱乐"), ("展览", "文教娱乐"),
    ("博物馆", "文教娱乐"), ("图书", "文教娱乐"), ("书店", "文教娱乐"),
    ("学校", "文教娱乐"), ("培训", "文教娱乐"), ("课程", "文教娱乐"),
    ("教育", "文教娱乐"), ("健身", "文教娱乐"), ("瑜伽", "文教娱乐"),
    ("游泳", "文教娱乐"), ("ktv", "文教娱乐"),
    # 充值游戏
    ("腾讯视频", "充值游戏"), ("爱奇艺", "充值游戏"), ("优酷", "充值游戏"),
    ("哔哩哔哩", "充值游戏"), ("b站", "充值游戏"), ("网易云音乐", "充值游戏"),
    ("qq音乐", "充值游戏"), ("会员", "充值游戏"), ("steam", "充值游戏"),
    ("playstation", "充值游戏"), ("xbox", "充值游戏"), ("任天堂", "充值游戏"),
    ("apple", "充值游戏"),
    # 保险
    ("保险", "保险"), ("社保", "保险"), ("医保", "保险"),
    ("公积金", "保险"), ("人寿", "保险"),
    # 亲属卡
    ("亲属卡", "亲属卡支出"), ("宝宝妹", "亲属卡支出"),
    # 转账退款
    ("红包", "转账退款"), ("广东财政", "转账退款"),
]


def match_category(raw_category: str, categories: list[Category]) -> int | None:
    if not raw_category:
        return None
    rc = raw_category.strip()
    for cat in categories:
        if cat.name == rc:
            return cat.id
    for kw, mapped in CATEGORY_MAP_SYNONYM.items():
        if kw in rc:
            for cat in categories:
                if cat.name == mapped:
                    return cat.id
            break
    return None


def match_by_name(text: str, categories: list[Category]) -> int | None:
    if not text:
        return None
    text_lower = text.lower()
    cat_map = {c.name: c for c in categories}
    for keyword, cat_name in COUNTERPART_MAP:
        if keyword.lower() in text_lower:
            cat = cat_map.get(cat_name)
            if cat:
                return cat.id
    return None


# ── 导入时自动建卡 ─────────────────────────────────────

async def _ensure_account(
    payment_method: str,
    session,
) -> int | None:
    """根据支付方式原文，自动创建/匹配账户，返回 account_id。"""
    if not payment_method or payment_method == "/":
        return None

    parsed = parse_payment_method(payment_method)
    if not parsed:
        return None

    name = parsed["name"]
    bank = parsed["bank"]
    type_str = parsed["type"]
    last4 = parsed["last4"]

    # 查找是否已有同名账户
    from sqlalchemy import select
    existing = await session.scalar(
        select(Account).where(Account.name == name).limit(1)
    )
    if existing:
        return existing.id

    # 创建新账户
    account_type = AccountType.credit if type_str == "信用卡" else AccountType.debit
    acc = Account(
        name=name,
        bank=bank,
        type=account_type,
        last4=last4,
        balance=0.0,
        credit_limit=0.0,
        billing_day=1,
        due_day=10,
        note="导入账单自动创建",
        archived=False,
    )
    session.add(acc)
    await session.flush()  # 拿到 id
    return acc.id


async def import_parsed_rows(
    rows: list[ParsedRow],
    session,
) -> dict:
    """将解析后的行写入数据库，自动：去重、分类、建卡、绑定账户。"""
    from sqlalchemy import select

    categories = list(await session.scalars(select(Category)))
    expense_cats = [c for c in categories if c.kind.value == "支出"]
    income_cats = [c for c in categories if c.kind.value == "收入"]

    imported = 0
    skipped = 0
    neutral_skipped = 0
    errors = 0
    accounts_created = 0

    for row in rows:
        if row.direction == "中性交易" or row.amount == 0:
            neutral_skipped += 1
            continue

        if row.trade_no:
            existing = await session.scalar(
                select(Transaction).where(Transaction.trade_no == row.trade_no).limit(1)
            )
            if existing:
                skipped += 1
                continue

        # 分类匹配
        cat_id = None
        cats = expense_cats if row.amount < 0 else income_cats
        cat_id = match_category(row.raw_category, cats)
        if cat_id is None:
            cat_id = match_by_name(row.counterpart, cats)
        if cat_id is None:
            cat_id = match_by_name(row.description, cats)

        # 自动建卡 + 绑定
        account_id = await _ensure_account(row.payment_method, session)

        tx = Transaction(
            tx_date=row.tx_date,
            source=row.source,
            raw_category=row.raw_category,
            category_id=cat_id,
            counterpart=row.counterpart,
            description=row.description,
            amount=row.amount,
            note=row.note,
            trade_no=row.trade_no,
            payment_method=row.payment_method,
            account_id=account_id,
        )
        session.add(tx)
        imported += 1

    await session.commit()
    return {
        "imported": imported,
        "skipped": skipped,
        "neutral_skipped": neutral_skipped,
        "errors": errors,
        "total": len(rows),
    }