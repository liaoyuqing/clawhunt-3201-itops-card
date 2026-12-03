# -*- coding: utf-8 -*-
"""速查卡内容源：正面巡检 / 证书续期，背面决策树 / 数据库恢复 / 密钥应急。

本模块是 PDF、PPTX 与验证脚本共用的唯一内容真相源。
所有主机、域名、账号一律用「描述词（虚构）」指代，不含任何真实资产信息。
"""

CARD = {
    "title": "会员空间平台 · IT 运维速查卡",
    "subtitle": "A4 双面打印 · 适用岗位：IT 管理员 / 值班工程师 · 阈值按现场基线每季度复核",
    "edition": "版本 v1.0 · 主机与域名均以虚构描述词指代 · 分级：P1 业务不可用或数据风险 / P2 单点异常可降级 / P3 观察项",
    "footer_front": "正面 · 日常巡检 10 项 + HTTPS 证书续期 5 步 · 打印建议：A4 双面、实际大小 100%",
    "footer_back": "背面 · 故障排查决策树 5 节点 + 数据库恢复 6 步 + 密钥泄露应急 5 步",
}

INSPECTION = {
    "title": "一、日常巡检 10 项（逐项核对：检查方式 → 阈值 → 越界动作）",
    "header": ["#", "巡检项", "检查方式", "建议阈值", "越界动作"],
    "rows": [
        {
            "no": "01",
            "name": "磁盘使用率",
            "check": "云监控磁盘曲线 + 主机 df -h 只读核对",
            "threshold": "≤ 85%（单盘），数据盘 ≤ 80%",
            "action": "清理归档与临时文件；连续两天超线则扩容并登记变更",
        },
        {
            "no": "02",
            "name": "数据库连接数",
            "check": "会话统计视图 + 连接池监控面板",
            "threshold": "活跃连接 ≤ 200，占上限 ≤ 70%",
            "action": "查长事务与泄漏连接；重启连接池并记录处置",
        },
        {
            "no": "03",
            "name": "Redis 内存",
            "check": "INFO memory 与实例内存监控",
            "threshold": "used_memory ≤ 70% maxmemory",
            "action": "清理过期键、核对淘汰策略；超 85% 立即扩容",
        },
        {
            "no": "04",
            "name": "当日备份是否成功",
            "check": "备份任务列表 + 备份产物校验记录",
            "threshold": "当日任务 100% 成功且校验通过",
            "action": "立即重跑并比对校验值；连续两次失败升级 P1",
        },
        {
            "no": "05",
            "name": "HTTPS 证书剩余天数",
            "check": "证书到期监控面板 + 在线探测",
            "threshold": "剩余 ≥ 30 天",
            "action": "≤ 30 天启动续期 C1–C5；≤ 7 天按 P1 处理",
        },
        {
            "no": "06",
            "name": "任务队列积压",
            "check": "队列长度与最老消息等待时延",
            "threshold": "积压 ≤ 1000 条，等待 ≤ 10 分钟",
            "action": "查消费者实例与失败重试；临时扩容消费者",
        },
        {
            "no": "07",
            "name": "错误日志数量",
            "check": "日志平台 ERROR 计数（按小时）",
            "threshold": "≤ 50 条/小时，无同类爆发",
            "action": "抽样定位首个异常堆栈，登记并升级研发",
        },
        {
            "no": "08",
            "name": "登录失败次数",
            "check": "认证日志失败计数与来源分布",
            "threshold": "单账号 10 分钟 ≤ 5 次，全站 ≤ 200 次/小时",
            "action": "触发账号锁定与验证码，核对撞库并留取证日志",
        },
        {
            "no": "09",
            "name": "开放 API 调用异常率",
            "check": "网关 5xx 与超时占比面板",
            "threshold": "5xx ≤ 0.5%，超时 ≤ 1%",
            "action": "定位异常接口与调用方；限流并通知对接方",
        },
        {
            "no": "10",
            "name": "对象存储容量",
            "check": "存储桶用量 + 生命周期规则检查",
            "threshold": "≤ 80% 配额，无未配规则的桶",
            "action": "清理过期对象、补齐规则；接近上限申请扩容",
        },
    ],
}

RENEWAL = {
    "title": "二、HTTPS 证书续期 5 步（C1 → C5，全程留痕）",
    "steps": [
        {
            "label": "C1",
            "title": "核对到期",
            "body": "查证书到期监控与域名清单，确认剩余天数 ≤ 30 天，登记续期单号。",
        },
        {
            "label": "C2",
            "title": "申请签发",
            "body": "证书管理台提交续期，走 ACME 自动签发或 CSR 送 CA，留存签发回执。",
        },
        {
            "label": "C3",
            "title": "部署证书",
            "body": "新证书与中间链部署到网关证书目录，旧证书改名备份，保留回滚路径。",
        },
        {
            "label": "C4",
            "title": "平滑重载",
            "body": "先做配置语法校验，再 reload 网关，观察 5 分钟错误率与握手成功率。",
        },
        {
            "label": "C5",
            "title": "验证归档",
            "body": "在线探测证书链与到期时间，浏览器与接口双验，更新台账并清理过期证书。",
        },
    ],
}

TREE = {
    "title": "一、故障排查决策树（页面打不开 → Nginx → 后端健康检查接口 → 数据库 → Redis）",
    "header": ["节点", "现象或判据", "检查命令类别", "分支走向"],
    "nodes": [
        {
            "label": "T1",
            "name": "页面打不开（入口）",
            "signal": "浏览器超时、返回 5xx 或白屏",
            "command": "域名解析与连通性：dig / curl -I / 端口探测",
            "next": "解析失败 → 查域名有效期与 DNS 记录；能解析但无响应 → T2",
        },
        {
            "label": "T2",
            "name": "检查 Nginx",
            "signal": "网关 502/504，静态资源 404",
            "command": "服务状态 / 配置语法 / 错误日志尾部：systemctl status nginx、nginx -t、tail error.log",
            "next": "Nginx 正常且上游报错 → T3；配置语法失败 → 回滚上一版配置后回 T1",
        },
        {
            "label": "T3",
            "name": "后端健康检查接口",
            "signal": "健康探针非 200 或超时",
            "command": "探针与进程指标：curl 探针、容器状态、CPU 与内存占用",
            "next": "探针报依赖异常 → T4；探针正常 → 回查上游地址与路由规则",
        },
        {
            "label": "T4",
            "name": "数据库",
            "signal": "连接池耗尽、慢查询堆积、复制延迟",
            "command": "会话与慢查询：连接数统计视图、活动会话列表、复制延迟",
            "next": "连接打满但可用 → 杀长事务并限流后回 T3；数据受损或不可用 → 转 R1–R6",
        },
        {
            "label": "T5",
            "name": "Redis",
            "signal": "命中率骤降、连接被拒、内存打满",
            "command": "内存与连接：INFO 内存与连接段、慢日志、键空间命中率",
            "next": "内存打满 → 清理并扩容后回 T3 复测；连接被拒 → 核对连接数与网络策略后升级 P1",
        },
    ],
}

RECOVERY = {
    "title": "二、数据库恢复 6 步（必须先恢复到临时库校验数据，再切换生产）",
    "steps": [
        {
            "label": "R1",
            "title": "冻结写入",
            "body": "通知相关岗位，应用切只读或维护模式，记录故障时间点与影响面。",
        },
        {
            "label": "R2",
            "title": "选定备份",
            "body": "确认最近成功备份与归档日志连续，确定恢复目标时间点（RPO 口径）。",
        },
        {
            "label": "R3",
            "title": "恢复到临时库",
            "body": "在同版本实例新建临时库，回放备份与归档日志到目标时间点，全程不触碰生产库。",
        },
        {
            "label": "R4",
            "title": "校验数据",
            "body": "在临时库比对行数、抽样核心业务表、检查约束与金额汇总，记录校验结论与校验人。",
        },
        {
            "label": "R5",
            "title": "切换生产",
            "body": "校验通过后把应用连接指向恢复库或提升为主库，切换窗口保持只读，观察 15 分钟。",
        },
        {
            "label": "R6",
            "title": "复核留痕",
            "body": "核对核心接口与报表，恢复写入，归档备份编号、时间点、校验人、审批人与回滚方案。",
        },
    ],
}

INCIDENT = {
    "title": "三、密钥泄露应急 5 步（发现即启动，按 K1 → K5 顺序执行）",
    "steps": [
        {
            "label": "K1",
            "title": "吊销",
            "body": "密钥管理台立即吊销泄露的密钥与令牌，回收关联权限并确认调用被拒。",
        },
        {
            "label": "K2",
            "title": "轮换",
            "body": "生成新密钥写入环境变量与密钥库，按最小权限授权，发布后验证新密钥生效。",
        },
        {
            "label": "K3",
            "title": "排查调用日志",
            "body": "按泄露时间窗检索网关与审计日志，定位异常来源、调用频次与涉及数据范围。",
        },
        {
            "label": "K4",
            "title": "通知相关岗位",
            "body": "同步安全负责人、研发负责人与业务负责人，按预案决定是否上报与对外通报。",
        },
        {
            "label": "K5",
            "title": "复盘",
            "body": "还原时间线，补齐最小权限、轮换周期与告警阈值，输出整改项、责任人与完成时限。",
        },
    ],
}

LEVELS = {
    "title": "三、越界分级与升级口径（P1 立即上报 / P2 当班处置 / P3 记录观察）",
    "header": ["级别", "判定口径", "响应与升级"],
    "rows": [
        {
            "level": "P1",
            "rule": "业务不可用、数据面临风险或出现安全事件",
            "action": "15 分钟内响应并通知值班负责人，2 小时内给出处置方案，全程留痕",
        },
        {
            "level": "P2",
            "rule": "单点功能异常但可降级使用",
            "action": "当班处置并登记变更，次日班前会复盘，同一现象连续出现升级 P1",
        },
        {
            "level": "P3",
            "rule": "指标轻微越界、暂无业务影响",
            "action": "记入交接班记录，观察 24 小时，连续三次出现升级 P2",
        },
    ],
}

POST_RECOVERY = {
    "title": "四、恢复后验证清单（R5 切换后逐项打勾，全部通过才算完成）",
    "items": [
        "□ 登录与权限：管理员与普通会员各登录一次，角色与菜单显示正确",
        "□ 核心列表：会员、商机、工单三张主表可分页、可搜索，统计数与库内一致",
        "□ 金额对账：订单与结算金额抽样 20 条，与恢复前快照逐条一致",
        "□ 附件与消息：文件下载、站内通知、小程序推送各验证一条",
        "□ 异步任务：队列消费恢复、积压清零，定时任务补跑当日遗漏批次",
    ],
}

# 巡检项名称顺序（验收口径：正面正好 10 项，且顺序固定）
INSPECTION_ORDER = [
    "磁盘使用率",
    "数据库连接数",
    "Redis 内存",
    "当日备份是否成功",
    "HTTPS 证书剩余天数",
    "任务队列积压",
    "错误日志数量",
    "登录失败次数",
    "开放 API 调用异常率",
    "对象存储容量",
]


def all_text_blocks():
    """按渲染顺序返回 (区块, 文本) 列表，供扫描类断言复用。"""
    blocks = [("card", CARD["title"]), ("card", CARD["subtitle"]), ("card", CARD["edition"])]
    blocks.append(("inspection", INSPECTION["title"]))
    blocks.extend(("inspection", h) for h in INSPECTION["header"])
    for row in INSPECTION["rows"]:
        blocks.extend(("inspection", row[k]) for k in ("no", "name", "check", "threshold", "action"))
    blocks.append(("renewal", RENEWAL["title"]))
    for s in RENEWAL["steps"]:
        blocks.extend(("renewal", s[k]) for k in ("label", "title", "body"))
    blocks.append(("tree", TREE["title"]))
    blocks.extend(("tree", h) for h in TREE["header"])
    for n in TREE["nodes"]:
        blocks.extend(("tree", n[k]) for k in ("label", "name", "signal", "command", "next"))
    blocks.append(("recovery", RECOVERY["title"]))
    for s in RECOVERY["steps"]:
        blocks.extend(("recovery", s[k]) for k in ("label", "title", "body"))
    blocks.append(("incident", INCIDENT["title"]))
    for s in INCIDENT["steps"]:
        blocks.extend(("incident", s[k]) for k in ("label", "title", "body"))
    blocks.append(("levels", LEVELS["title"]))
    blocks.extend(("levels", h) for h in LEVELS["header"])
    for r in LEVELS["rows"]:
        blocks.extend(("levels", r[k]) for k in ("level", "rule", "action"))
    blocks.append(("post_recovery", POST_RECOVERY["title"]))
    blocks.extend(("post_recovery", item) for item in POST_RECOVERY["items"])
    return blocks
