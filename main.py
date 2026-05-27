from __future__ import annotations

import argparse
import json
import re
import shutil
from copy import deepcopy
from datetime import date, datetime
from pathlib import Path
from typing import Any

from src.llm_client import LLMClient
from src.pdf_exporter import PDFExporter
from src.report_builder import ReportBuilder
from src.search_client import SearchClient
from src.utils import safe_filename, save_json, save_text

PROJECT_ROOT = Path(__file__).parent.resolve()
OUTPUT_DIR = PROJECT_ROOT / "output"

EMPTY_TERMS = ["公开信息不足", "需进一步调研", "信息不足"]
DEMO_FORBIDDEN_TERMS = ["比亚迪", "弗迪电池", "汽车业务", "电池业务"]

# V9：以 playbook 为中心做正向适配，而不是只做禁词兜底。
PLAYBOOKS: dict[str, dict[str, Any]] = {
    "new_energy_manufacturing": {
        "label": "汽车/新能源制造",
        "aliases": ["汽车/新能源制造", "新能源制造", "动力电池", "汽车", "制造业/新能源", "制造"],
        "must_have": ["动力电池", "储能", "智能制造", "质量", "供应链", "产能", "生产基地", "研发"],
        "forbidden": ["矿山", "采选冶", "银行核心", "财政预算", "园区招商", "城市投资"],
        "tags": ["新能源制造", "动力电池", "储能", "智能制造", "质量追溯", "全球产能", "供应链协同", "研发创新", "设备管理", "数据治理"],
        "business_segments": [
            ["动力电池与储能", "动力电池、储能系统及相关材料/组件研发制造。", "生产质量数据治理、BOM/工艺/批次追溯、设备数据采集与分析。"],
            ["全球制造与基地运营", "多基地、多产线、多区域产能布局与交付协同。", "产能计划、APS排程、工厂经营驾驶舱、设备预测性维护。"],
            ["供应链与客户交付", "上游材料、供应商、物流、库存及主机厂客户交付管理。", "供应链可视化、供应商绩效、交付风险预警、海外经营分析。"],
            ["研发与知识资产", "电池技术、工艺知识、试验数据和质量经验沉淀。", "研发知识库、工艺文档助手、质量问题知识图谱。"],
        ],
        "value_chain": [
            ["研发", "试验、工艺、质量知识分散，复用效率不足。", "研发知识库、工艺文档助手、知识图谱"],
            ["生产", "多基地多产线数据口径不一，质量追溯链条长。", "工业数据治理、质量追溯、工厂驾驶舱"],
            ["设备", "设备台账、状态、维修记录分散，预测性维护基础不足。", "设备预测性维护、工业物联网、运维分析"],
            ["供应链", "材料、供应商、库存、物流与交付风险识别滞后。", "供应链协同、供应商绩效、交付风险预警"],
            ["海外经营", "海外基地、客户交付、合规和库存管理复杂度提升。", "海外经营分析、全球供应链可视化"],
        ],
        "opportunities": [
            ["动力电池生产质量数据治理与追溯平台", "电芯/模组/Pack等生产质量数据贯通，支撑质量追溯与改善。", "多基地、多产线质量口径不一，批次/工艺/供应商/售后数据链路长。", "数据治理、工业互联网、质量数据模型、工厂驾驶舱。"],
            ["全球供应链与海外基地经营分析", "订单、库存、物流、供应商和海外基地经营数据可视化。", "全球产能与交付协同复杂，供应链风险和库存状态需要及时识别。", "供应链协同、BI、数据中台、系统集成。"],
            ["研发/工艺知识智能助手", "面向研发、工艺、质量和售后问题的知识复用与问答。", "技术文档、试验数据、质量案例和工艺经验沉淀分散。", "大模型知识库、RAG、Agent工作流、文档智能处理。"],
        ],
        "ai": ["质量追溯分析", "设备预测性维护", "供应链交付风险预测", "研发/工艺知识助手", "工厂经营驾驶舱"],
        "strategy_moves": [
            ["2023", "动力电池与储能行业持续扩产，头部企业强化产能、质量和客户交付能力。", "行业趋势+公开资料", "规模化制造 / 质量一致性"],
            ["2024", "海外基地、供应链安全和客户交付成为新能源制造企业的重要管理命题。", "行业趋势+售前推断", "全球化运营 / 供应链协同"],
            ["2025", "AI与数据应用从单点试点转向质量、设备、供应链和研发知识等业务场景。", "行业趋势+售前推断", "AI场景化 / 数据资产化"],
        ],
        "strategy_requirements": [
            ["规模化制造", "多基地、多产线、工艺、设备和质量数据统一。", "质量追溯、工厂驾驶舱、设备预测性维护。"],
            ["全球化交付", "海外订单、库存、物流、供应商和客户交付数据贯通。", "全球供应链可视化、海外经营分析。"],
            ["研发创新", "研发文档、试验、工艺和问题案例可复用。", "研发知识助手、质量案例库、文档智能处理。"],
        ],
        "visit_questions": [
            ["生产质量", "MES、QMS、ERP、PLM 等系统中的批次、工艺、质量和售后数据是否已贯通？"],
            ["供应链与海外", "海外基地、供应商、库存、物流和客户交付数据是否已形成统一经营视图？"],
            ["AI与知识", "研发、工艺、质量和售后文档是否已有统一知识库？哪些高频问题适合先做PoC？"],
        ],
        "closing": {
            "intro": "建议将新能源制造客户的售前推进分为“产线/基地诊断—质量或供应链PoC—多基地复制”三个阶段。首次拜访应聚焦生产质量、供应链交付和研发知识复用三类高频痛点。",
            "opportunity_conclusion": "若客户关注质量和交付，应优先推进生产质量数据治理；若客户关注海外扩张，应优先推进全球供应链经营分析；若客户希望探索AI，则优先选择研发/工艺知识助手等低风险场景。",
            "final_conclusion": "综合判断，该类客户的数字化机会应围绕质量一致性、全球供应链协同和研发/工艺知识复用展开。不建议首次拜访即推完整平台，而应选择一个基地、一条产线或一个供应链场景开展小切口验证。",
        },
    },
    "financial_services": {
        "label": "金融",
        "aliases": ["金融", "银行", "保险", "证券", "资管", "金融服务"],
        "must_have": ["零售银行", "公司金融", "财富管理", "风险合规", "金融科技", "智能客服", "数据治理", "客户经营"],
        "forbidden": ["矿山", "采选冶", "生产现场", "工业互联网", "设备预测性维护", "动力电池", "产线"],
        "tags": ["金融", "零售银行", "公司金融", "财富管理", "风险合规", "金融科技", "客户经营", "智能客服", "数据治理", "监管合规"],
        "business_segments": [
            ["零售银行与财富管理", "围绕个人客户、银行卡、财富管理、消费金融和客户经营提供服务。", "客户画像、营销洞察、智能客服、客户旅程分析。"],
            ["公司金融与交易银行", "面向企业客户的授信、结算、现金管理、供应链金融等服务。", "企业客户经营、风险监测、流程自动化、经营分析。"],
            ["风险合规与运营", "覆盖授信审批、反欺诈、反洗钱、审计检查、合规与运营作业。", "风控数据治理、合规知识助手、审计线索分析。"],
            ["金融科技与数据平台", "数据平台、模型平台、核心系统、渠道系统和科技运营。", "数据治理、模型治理、系统集成、信创适配与安全运营。"],
        ],
        "value_chain": [
            ["客户经营", "客户触点分散，营销和服务策略难以形成统一视图。", "客户数据治理、经营分析、营销助手"],
            ["风险合规", "监管规则复杂，审计和合规检查依赖人工经验。", "合规知识助手、审计线索分析、风险预警"],
            ["运营服务", "柜面、远程、客服和运营作业流程长。", "智能客服、流程自动化、运营知识库"],
            ["数据管理", "指标口径、主数据、数据资产和模型治理要求高。", "金融数据治理、指标体系、经营驾驶舱"],
            ["科技交付", "核心系统、渠道系统和安全边界要求高。", "系统集成、测试服务、信创适配"],
        ],
        "opportunities": [
            ["金融数据治理与经营分析平台", "客户、产品、渠道、风险、财务等核心数据统一，服务经营决策。", "数据分散、指标口径不一、管理驾驶舱与风险视图建设难度高。", "数据治理、金融BI、指标体系、经营分析平台。"],
            ["风险合规知识助手与审计线索分析", "监管规则、制度流程、审计检查、反洗钱/反欺诈等知识密集场景。", "规则更新快、人工检索成本高、风险线索发现滞后。", "大模型知识库、合规知识助手、流程Agent、数据分析。"],
            ["智能客服与客户经营AI应用", "面向远程银行、客服、营销和财富管理的智能化应用。", "客服压力大，客户经理知识复用不足，服务体验和转化效率需提升。", "智能客服、客户画像、营销助手、知识库和系统集成。"],
        ],
        "ai": ["风险合规知识助手", "智能客服与远程银行助手", "客户经营分析助手", "审计线索分析", "合同/制度文档处理"],
        "strategy_moves": [
            ["2023", "银行业持续强化数字化经营、零售金融、财富管理和风险合规能力。", "公开事实+行业趋势", "数字金融 / 风险合规"],
            ["2024", "金融机构加快大模型、智能客服、数据治理、模型风险管理等场景探索。", "行业趋势+售前推断", "AI应用 / 数据治理"],
            ["2025", "监管合规、客户经营效率和科技降本增效持续成为银行数字化重点。", "行业趋势+售前推断", "智能运营 / 合规科技"],
        ],
        "strategy_requirements": [
            ["客户经营", "客户、产品、渠道和交易数据形成统一视图。", "客户洞察、经营驾驶舱、营销助手。"],
            ["风险合规", "规则、制度、检查、审计和风险数据可追溯。", "合规知识助手、审计线索分析、风险预警。"],
            ["智能服务", "知识库、客服工单、渠道数据和权限边界明确。", "智能客服、远程银行助手、流程Agent。"],
        ],
        "visit_questions": [
            ["客户经营", "当前客户经营、渠道运营和财富管理的关键指标如何统一？哪些数据分散在不同系统？"],
            ["风险合规", "监管规则、内部制度、审计检查和风险事件是否已形成统一知识库和线索分析机制？"],
            ["AI与安全", "哪些低风险高频场景适合先做AI PoC？对数据权限、模型输出和人工复核有什么要求？"],
        ],
        "closing": {
            "intro": "金融客户的售前推进应先确认监管合规与数据安全边界，再选择客服、合规知识、经营分析等低风险场景开展PoC，最后根据业务线反馈推广。",
            "opportunity_conclusion": "若客户关注管理决策，应优先推进金融数据治理与经营分析；若关注监管和内控，应优先推进合规知识助手；若关注客户体验，应从智能客服和客户经营助手切入。",
            "final_conclusion": "综合判断，金融客户具备较高的AI与数据治理合作潜力，但必须以监管合规、数据安全和核心系统边界为前提。售前应避免泛谈大模型，而应选择可控数据范围内的知识助手、经营分析或合规检查场景验证价值。",
        },
    },
    "mining_metals": {
        "label": "矿业/有色金属",
        "aliases": ["矿业/有色金属", "矿业", "有色金属", "金属", "黄金", "铜", "钼", "锌"],
        "must_have": ["矿山", "有色金属", "采选冶", "安全生产", "设备", "供应链", "ESG", "集团经营"],
        "forbidden": ["零售银行", "信用卡", "银行核心", "动力电池", "园区招商"],
        "tags": ["矿业", "有色金属", "全球矿山", "采选冶", "安全生产", "设备管理", "供应链贸易", "ESG", "价格风险", "集团经营分析"],
        "business_segments": [
            ["资源开发与矿山运营", "境内外矿产资源勘探、采矿、选矿和矿山运营管理。", "矿山生产数据、设备台账、安全监控、产量与成本指标统一。"],
            ["冶炼加工", "围绕有色金属开展冶炼加工及相关生产经营。", "冶炼过程数据、能耗、质量、环保与成本分析。"],
            ["贸易与供应链", "涉及矿产品采购、物流、库存、销售、价格风险和跨区域协同。", "供应链可视化、库存与物流分析、价格风险预警。"],
            ["集团经营与ESG", "集团多区域、多项目、多法人经营管理及安全环保合规。", "经营驾驶舱、ESG数据管理、风险合规分析。"],
        ],
        "value_chain": [
            ["经营管理", "跨业务经营数据口径不一，集团视角分析滞后。", "数据治理、指标体系、经营驾驶舱"],
            ["生产/运营", "生产现场和设备数据分散，安全与运营风险预警不足。", "工业互联网、数字孪生、设备预测性维护"],
            ["供应链", "供应链透明度不足，价格和交付风险识别滞后。", "供应链协同、价格风险分析、库存分析"],
            ["合规/ESG", "ESG和合规数据收集分散，报告与监管压力提升。", "ESG数据管理、合规驾驶舱"],
            ["知识协同", "安全、设备、工艺和经营知识沉淀分散。", "知识库、文档助手、流程Agent"],
        ],
        "opportunities": [
            ["矿山生产经营数据治理与集团驾驶舱", "矿山、冶炼、贸易等多业务数据统一，服务集团经营决策。", "数据口径不一、生产经营看不全、跨区域分析滞后。", "数据治理、指标体系、数据中台、经营分析驾驶舱。"],
            ["矿山安全生产与设备资产数字孪生", "矿山/冶炼厂设备资产、巡检、安全监控与预警。", "生产现场复杂、设备重资产、人工巡检效率低、安全风险高。", "数字孪生、工业互联网、设备管理、预测性维护。"],
            ["全球矿产品供应链与价格风险分析", "采购、库存、物流、销售、贸易和价格波动分析。", "全球供应链数据分散，价格波动和交付风险识别不及时。", "供应链协同、BI、数据治理、风险预警。"],
        ],
        "ai": ["智能矿山经营驾驶舱", "设备预测性维护", "安全生产风险预警", "矿山数字孪生", "ESG数据管理"],
        "strategy_moves": [
            ["2023", "围绕主业经营、资源/业务布局和管理效率提升持续推进。", "公开资料+行业合理推断", "主业强化 / 经营提效"],
            ["2024", "大型矿业企业普遍强化全球经营、供应链协同和风险管理能力。", "行业趋势+售前推断", "数字化经营 / 风险可视"],
            ["2025", "AI与数据应用从概念验证转向矿山生产、安全、设备和经营场景落地。", "行业趋势+售前推断", "AI场景化 / 数据资产化"],
        ],
        "strategy_requirements": [
            ["集团经营", "统一指标、统一口径、跨业务数据汇聚。", "数据治理、经营驾驶舱、指标体系。"],
            ["运营风险", "生产、设备、供应链、合规风险可视化。", "风险预警、数字孪生、供应链分析。"],
            ["AI落地", "场景、数据、权限和业务规则明确。", "小切口PoC、知识助手、分析助手。"],
        ],
        "visit_questions": [
            ["经营与数据", "当前最关键的经营指标有哪些？数据分别来自哪些系统？是否存在指标口径不一致？"],
            ["运营与风险", "生产/运营、设备、安全、供应链中哪个环节痛点最强？当前主要依赖系统还是人工经验？"],
            ["AI与PoC", "哪些高频问题适合先做小切口PoC？是否有样本数据、业务专家和预算机制？"],
        ],
        "closing": {
            "intro": "矿业/有色金属客户的售前推进应围绕集团经营、生产安全、设备资产和全球供应链四类高频管理压力展开，先选择一个矿区、冶炼基地或供应链场景做PoC。",
            "opportunity_conclusion": "若客户关注集团管控，应优先推进经营驾驶舱；若关注安全生产，应优先推进数字孪生和设备管理；若关注价格和贸易风险，应推进全球供应链与价格风险分析。",
            "final_conclusion": "综合判断，矿业/有色金属客户适合从生产经营数据治理、安全生产数字孪生和供应链价格风险分析切入。售前应先验证数据来源、设备接入、安全管理和经营指标口径，再进入平台化建设。",
        },
    },
    "urban_investment_platform": {
        "label": "政府/城投/园区平台",
        "aliases": ["政府/城投", "城投", "产投", "园区平台", "城市投资", "产业投资", "园区运营", "开发投资", "国资平台"],
        "must_have": ["园区运营", "产业招商", "项目建设", "基础设施", "国资", "投融资", "资产运营", "企业服务"],
        "forbidden": ["动力电池", "采选冶", "矿山", "银行核心", "产线", "设备预测性维护"],
        "tags": ["政府平台", "城投/产投", "园区运营", "产业招商", "基础设施", "项目建设", "国资监管", "投融资", "资产运营", "企业服务"],
        "business_segments": [
            ["园区开发与城市运营", "承担片区开发、园区建设、基础设施投资和城市配套运营。", "项目建设管理、资产台账、工程进度、资金计划和运营数据统一。"],
            ["产业招商与企业服务", "围绕产业导入、企业落地、政策服务和营商环境建设。", "招商项目库、企业画像、政策兑现、企业服务平台。"],
            ["投融资与国资管理", "承担投融资、产业基金、国有资产运营和项目资本运作。", "投融资台账、资产运营驾驶舱、风险合规和绩效评价。"],
            ["公共服务与治理协同", "支撑园区治理、公共服务、物业/能源/安防等协同运营。", "城市/园区运营驾驶舱、事件协同、数据共享与治理。"],
        ],
        "value_chain": [
            ["项目建设", "项目立项、投资、建设、验收、运营数据割裂。", "项目全生命周期管理、工程驾驶舱"],
            ["产业招商", "招商线索、企业需求、政策兑现和落地进度难跟踪。", "招商项目管理、企业画像、产业地图"],
            ["资产运营", "资产台账、租赁、收益、维护和绩效分散。", "资产运营平台、国资监管驾驶舱"],
            ["投融资", "资金计划、债务、基金和项目收益缺少穿透视图。", "投融资管理、资金风险预警"],
            ["企业服务", "企业诉求、政策服务、审批协同效率有提升空间。", "企业服务平台、政策助手、流程协同"],
        ],
        "opportunities": [
            ["园区招商与企业服务数字化平台", "招商线索、企业库、项目落地、政策兑现和企业服务全流程协同。", "招商项目跟踪难、企业服务分散、政策兑现和落地进度不透明。", "企业服务平台、招商项目管理、产业图谱、低代码流程。"],
            ["项目建设与资产运营驾驶舱", "基础设施、产业项目、资产运营和工程进度统一可视化。", "项目、资产、资金和运营数据分散，领导视角难以穿透。", "数据治理、项目管理、资产运营平台、BI驾驶舱。"],
            ["国资投融资与风险合规管理", "投融资台账、债务风险、产业基金、国资绩效和合规管理。", "资金链条长、项目收益不确定、国资监管和合规压力高。", "投融资管理、风险预警、国资监管、合规数据治理。"],
        ],
        "ai": ["招商政策问答助手", "企业服务工单助手", "项目建设驾驶舱", "资产运营分析", "投融资风险预警"],
        "strategy_moves": [
            ["2023", "地方平台企业持续围绕产业招商、基础设施建设和园区运营提升管理能力。", "行业趋势+公开资料", "产业导入 / 城市开发"],
            ["2024", "城投和产投平台更加重视资产运营、投融资风险和国资监管透明化。", "行业趋势+售前推断", "资产运营 / 风险合规"],
            ["2025", "园区平台数字化从单系统建设转向项目、企业、资产、资金一体化管理。", "行业趋势+售前推断", "一体化运营 / 数据治理"],
        ],
        "strategy_requirements": [
            ["招商运营", "招商线索、企业库、政策、项目落地数据贯通。", "招商项目管理、企业服务平台、产业地图。"],
            ["资产项目", "项目建设、资产台账、运营收益和资金计划统一。", "项目驾驶舱、资产运营平台、经营分析。"],
            ["国资投融", "债务、资金、基金、投资项目和绩效评价可穿透。", "投融资管理、风险预警、国资监管。"],
        ],
        "visit_questions": [
            ["招商与企业服务", "当前招商项目、企业库、政策兑现和企业诉求分别在哪些系统或台账管理？"],
            ["项目与资产", "基础设施和产业项目是否能贯通投资、建设、资产、运营和收益数据？"],
            ["投融资与国资", "债务、基金、资金计划、投资收益和国资监管指标是否已有统一驾驶舱？"],
        ],
        "closing": {
            "intro": "政府/城投/园区平台客户的售前推进应从一个高频治理场景切入，例如招商项目管理、资产运营驾驶舱或投融资风险台账，再扩展到园区一体化运营。",
            "opportunity_conclusion": "若客户关注产业导入，优先推进招商与企业服务平台；若关注资产和项目，优先推进项目建设与资产运营驾驶舱；若关注资金和监管，优先推进投融资与国资风险管理。",
            "final_conclusion": "综合判断，城投/产投/园区平台类客户的数字化机会来自项目、资产、资金、企业服务和产业招商的协同管理。售前应避免套制造业或金融模板，而应围绕区域治理、产业运营和国资监管设计小切口PoC。",
        },
    },
    "government_public": {
        "label": "政务/公共服务",
        "aliases": ["政务", "政府", "新区", "开发区", "财政", "管委会", "公共服务"],
        "must_have": ["政务服务", "数据共享", "基层治理", "财政", "公共服务", "审批", "监管", "一网通办"],
        "forbidden": ["动力电池", "矿山", "采选冶", "银行核心", "产线"],
        "tags": ["政务", "公共服务", "数据共享", "财政管理", "审批服务", "基层治理", "一网通办", "监管协同", "信创", "AI办公"],
        "business_segments": [
            ["政务服务与审批", "围绕事项办理、审批协同、热线诉求和政务服务体验。", "一网通办、流程协同、事项标准化、智能问答。"],
            ["数据共享与治理", "跨部门数据汇聚、共享交换、目录管理和数据资源管理。", "数据治理、数据共享交换、主数据、数据安全。"],
            ["财政/监管/治理", "财政资金、项目监管、绩效、资产和基层治理协同。", "监管驾驶舱、财政数据分析、风险预警。"],
            ["信创与基础设施", "政务云、信创适配、统一身份、办公协同和安全体系。", "信创改造、系统集成、运维服务。"],
        ],
        "value_chain": [["事项服务", "流程跨部门，群众/企业体验需提升。", "一网通办、智能导办"], ["数据共享", "部门数据壁垒，目录和标准不统一。", "数据治理、共享交换"], ["监管治理", "监管对象多，风险线索发现滞后。", "监管驾驶舱、风险预警"], ["财政项目", "资金、项目、绩效和资产链路复杂。", "财政数据分析、项目监管"], ["办公协同", "公文、会议、知识检索效率有提升空间。", "AI办公助手、知识库"]],
        "opportunities": [["政务数据治理与共享交换能力建设", "跨部门数据目录、标准、共享交换和数据安全管理。", "部门数据口径不一、共享效率低、数据资产难以利用。", "数据治理、数据共享、数据安全、接口规范。"], ["财政/项目/监管一体化驾驶舱", "财政资金、项目进度、绩效、资产和监管风险统一展示。", "资金项目链条长，监管信息分散，风险发现滞后。", "数据中台、BI驾驶舱、监管模型、系统集成。"], ["政务AI办公与知识助手", "公文、政策、制度、事项和热线知识智能问答。", "知识分散、政策查询成本高、工作人员经验依赖强。", "大模型知识库、政务助手、流程Agent、权限控制。"]],
        "ai": ["政策问答助手", "公文知识助手", "监管线索分析", "财政项目驾驶舱", "智能导办"],
        "strategy_moves": [["2023", "数字政府建设持续强调数据共享、政务服务和一体化监管。", "行业趋势+公开资料", "数据共享 / 服务优化"], ["2024", "政务领域更加重视信创、数据资源管理和基层治理现代化。", "行业趋势+售前推断", "信创安全 / 数据治理"], ["2025", "AI办公、智能导办和监管辅助开始进入试点应用。", "行业趋势+售前推断", "AI政务 / 智能监管"]],
        "strategy_requirements": [["数据共享", "跨部门数据目录、标准和接口机制明确。", "数据治理、共享交换平台。"], ["监管协同", "对象、事项、项目、资金和风险数据贯通。", "监管驾驶舱、风险预警。"], ["AI办公", "政策、公文、事项知识库和权限边界明确。", "政务知识助手、智能导办。"]],
        "visit_questions": [["数据共享", "当前跨部门共享数据目录、标准和接口由哪个部门牵头？"], ["财政监管", "资金、项目、绩效、资产和风险数据是否已经形成闭环？"], ["AI办公", "哪些公文、政策、事项或热线知识适合先做低风险AI助手试点？"]],
        "closing": {"intro": "政务/公共服务客户的售前推进应先明确牵头部门、数据共享边界和信创安全要求，再从数据共享、监管驾驶舱或AI办公助手等小切口启动。", "opportunity_conclusion": "若客户关注数据资源，优先推进数据治理与共享交换；若关注监管，优先推进财政/项目/监管驾驶舱；若关注办公效率，优先推进政务AI知识助手。", "final_conclusion": "综合判断，政务客户的数字化机会来自跨部门协同、数据共享、监管风险和公共服务效率提升。售前必须先确认数据权责、牵头部门、信创要求和安全边界，再进入PoC。"},
    },
    "ict_hightech": {
        "label": "高科技/ICT",
        "aliases": ["高科技/ICT", "高科技", "ICT", "互联网", "软件", "云", "科技"],
        "must_have": ["云", "AI", "软件", "生态", "研发", "交付", "信创", "数据治理"],
        "forbidden": ["矿山", "采选冶", "财政预算", "园区招商"],
        "tags": ["ICT", "云服务", "AI", "软件生态", "鸿蒙/信创", "研发密集", "全球化", "开发者生态", "人力交付", "数据治理"],
        "business_segments": [["ICT基础设施与云", "通信设备、云计算、算力与企业服务。", "数据治理、云平台集成、联合解决方案。"], ["终端与生态", "终端产品、操作系统与生态伙伴体系。", "生态适配、OpenHarmony/信创、应用迁移测试。"], ["软件研发与交付", "研发、测试、运维、交付和全球项目协同。", "软件工程服务、人力外包、测试自动化。"]],
        "value_chain": [["研发", "研发知识和项目经验分散，复用效率有提升空间。", "研发知识库、测试自动化、文档助手"], ["生态", "生态伙伴多，适配与认证流程复杂。", "生态适配、信创/OpenHarmony迁移测试"], ["交付", "项目交付资源弹性和质量控制压力大。", "软件工程服务、测试服务、项目管理平台"], ["数据", "跨业务数据口径和资产管理需要持续优化。", "数据治理、指标体系、经营分析"]],
        "opportunities": [["数据治理与企业级知识工程", "研发、销售、交付、生态伙伴数据治理与知识复用。", "知识分散、数据口径不一、跨团队协同复杂。", "数据治理、知识库、大模型应用。"], ["软件工程与IT人力交付服务", "研发测试、运维、系统集成和项目交付补充能力。", "研发周期压力、交付资源弹性需求。", "软件工程服务、测试服务、IT人力外包。"], ["信创与开源鸿蒙生态适配", "生态应用开发、迁移、测试与行业联合方案。", "生态伙伴多，行业适配和规模化交付难。", "OpenHarmony、信创适配、系统集成。"]],
        "ai": ["研发知识助手", "售前方案助手", "代码/测试辅助", "生态伙伴问答", "文档智能处理"],
        "strategy_moves": [["2023", "围绕AI、云、软件生态和全球化交付持续推进。", "公开资料+行业趋势", "AI与云 / 生态扩展"], ["2024", "高科技企业普遍强化大模型应用、软件工程效率和生态协同。", "行业趋势+售前推断", "AI工程化 / 交付提效"], ["2025", "信创、AI应用和生态适配需求持续外溢。", "行业趋势+售前推断", "生态适配 / 规模交付"]],
        "strategy_requirements": [["研发提效", "代码、测试、文档和项目知识可复用。", "研发助手、测试自动化、知识工程。"], ["生态适配", "伙伴应用、行业方案和迁移测试标准化。", "信创/OpenHarmony适配、系统集成。"], ["交付资源", "多项目、多团队、跨区域交付能力弹性补充。", "IT人力外包、软件工程服务。"]],
        "visit_questions": [["研发与交付", "哪些研发、测试、运维或项目交付环节最需要外部能力补充？"], ["生态与信创", "是否有OpenHarmony、信创适配或行业联合解决方案建设计划？"], ["AI与知识", "哪些研发/售前/交付知识适合先做AI知识助手PoC？"]],
        "closing": {"intro": "高科技/ICT客户的售前推进应围绕研发交付、生态适配和知识工程展开，重点验证哪些环节需要外部交付能力或联合解决方案。", "opportunity_conclusion": "若客户关注效率，优先推进软件工程和测试服务；若关注生态，优先推进信创/OpenHarmony适配；若关注AI，优先推进研发/售前知识助手。", "final_conclusion": "综合判断，高科技/ICT客户更适合从交付能力补充、生态适配和知识工程切入，而不是泛泛推企业数字化平台。"},
    },
}

ALIAS_TO_PLAYBOOK: dict[str, str] = {}
for key, pb in PLAYBOOKS.items():
    ALIAS_TO_PLAYBOOK[pb["label"]] = key
    for alias in pb["aliases"]:
        ALIAS_TO_PLAYBOOK[alias] = key

KEYWORD_CLASSIFIERS: list[tuple[str, list[str], float]] = [
    ("urban_investment_platform", ["城投", "产投", "产业发展投资", "高新产业", "园区", "开发投资", "建设投资", "城市建设", "国资", "新区发展", "投资有限公司"], 0.82),
    ("government_public", ["管委会", "财政局", "政务", "政府", "公共服务", "新区", "开发区", "行政审批"], 0.82),
    ("new_energy_manufacturing", ["宁德时代", "比亚迪", "动力电池", "新能源", "汽车", "储能", "隆基", "亿纬", "吉利", "蔚来", "小鹏", "理想"], 0.86),
    ("financial_services", ["银行", "保险", "证券", "基金", "信托", "金融", "招商银行", "工商银行", "平安"], 0.88),
    ("mining_metals", ["矿", "有色", "金属", "黄金", "钼", "铜", "锌", "钴", "洛阳钼业", "紫金"], 0.88),
    ("ict_hightech", ["华为", "阿里", "腾讯", "字节", "科技", "软件", "云", "ICT", "互联网"], 0.84),
]


def _normalize_playbook(industry: str | None) -> str | None:
    if not industry:
        return None
    raw = industry.strip()
    if raw in ALIAS_TO_PLAYBOOK:
        return ALIAS_TO_PLAYBOOK[raw]
    for alias, key in ALIAS_TO_PLAYBOOK.items():
        if alias and alias in raw:
            return key
    return None


def classify_company(company: str, industry_hint: str | None, evidence_pack: dict[str, Any] | None = None) -> dict[str, Any]:
    """Layer A：实体识别与行业分类。输出 label + confidence + evidence。"""
    if industry_hint:
        key = _normalize_playbook(industry_hint)
        if key:
            return {
                "company_name": company,
                "label": PLAYBOOKS[key]["label"],
                "playbook": key,
                "confidence": 0.95,
                "evidence": [f"用户显式指定行业：{industry_hint}"],
                "not_industries": [pb["label"] for k, pb in PLAYBOOKS.items() if k != key][:5],
            }
        # 用户指定了但未命中，仍不硬猜，给中低置信。
        return {"company_name": company, "label": industry_hint, "playbook": "unknown", "confidence": 0.55, "evidence": [f"用户行业提示未命中内置playbook：{industry_hint}"], "not_industries": []}

    text = company
    if evidence_pack:
        text += " " + " ".join([str(f.get("fact", "")) for f in evidence_pack.get("company_facts", [])[:8]])
    scores: list[tuple[str, float, list[str]]] = []
    for key, words, base_conf in KEYWORD_CLASSIFIERS:
        matched = [w for w in words if w.lower() in text.lower()]
        if matched:
            conf = min(0.96, base_conf + 0.02 * (len(matched) - 1))
            scores.append((key, conf, matched[:5]))
    if scores:
        key, conf, matched = sorted(scores, key=lambda x: x[1], reverse=True)[0]
        return {
            "company_name": company,
            "label": PLAYBOOKS[key]["label"],
            "playbook": key,
            "confidence": round(conf, 2),
            "evidence": [f"公司名/公开资料关键词命中：{', '.join(matched)}"],
            "not_industries": [pb["label"] for k, pb in PLAYBOOKS.items() if k != key][:5],
        }
    return {
        "company_name": company,
        "label": "未知行业",
        "playbook": "unknown",
        "confidence": 0.40,
        "evidence": ["公司名和公开资料未命中内置行业规则"],
        "not_industries": [],
    }


def evidence_confidence(evidence_pack: dict[str, Any]) -> dict[str, Any]:
    facts = evidence_pack.get("company_facts", []) or []
    source_chars = int(evidence_pack.get("source_file_char_count") or 0)
    source_used = bool(evidence_pack.get("source_file_used"))
    web_facts = [f for f in facts if f.get("source_type") != "source_file"]
    if source_used and source_chars >= 300:
        return {"confidence": 0.92, "reason": f"已读取source-file（{source_chars}字）", "fact_count": len(facts)}
    if len(web_facts) >= 5:
        return {"confidence": 0.82, "reason": f"联网检索获得{len(web_facts)}条事实片段", "fact_count": len(web_facts)}
    if len(web_facts) >= 2:
        return {"confidence": 0.62, "reason": f"联网检索获得{len(web_facts)}条事实片段，证据偏少", "fact_count": len(web_facts)}
    return {"confidence": 0.30, "reason": "联网检索结果过少且未提供有效source-file", "fact_count": len(web_facts)}


def build_run_dir(company: str) -> Path:
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + safe_filename(company)[:60]
    run_dir = OUTPUT_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def build_report_plan(company: str, classification: dict[str, Any], evidence: dict[str, Any], play: dict[str, Any]) -> dict[str, Any]:
    """Layer B/C 之间：先规划再写作，避免一口气生成漂移。"""
    return {
        "company": company,
        "industry_label": classification["label"],
        "playbook": classification["playbook"],
        "classification_confidence": classification["confidence"],
        "classification_evidence": classification["evidence"],
        "must_include": play["must_have"],
        "must_avoid": play["forbidden"],
        "page_plan": [
            {"page": 1, "topic": "执行摘要", "must_include": play["must_have"][:4]},
            {"page": 2, "topic": "公司业务概览", "must_include": [x[0] for x in play["business_segments"][:4]]},
            {"page": 3, "topic": "近三年战略动向", "must_include": [x[0] for x in play["strategy_requirements"]]},
            {"page": 4, "topic": "AI与数据应用机会", "must_include": play["ai"][:5]},
            {"page": 5, "topic": "软通合作切入点", "must_include": [x[0] for x in play["opportunities"]]},
            {"page": 6, "topic": "切入路径、拜访问题与风险提示", "must_include": [x[0] for x in play["visit_questions"]]},
        ],
    }


def build_report_data(company: str, classification: dict[str, Any], evidence: dict[str, Any], play: dict[str, Any], generation_mode: str = "API实时分析") -> dict[str, Any]:
    label = classification["label"]
    closing = play["closing"]
    ai_apps = []
    for i, scenario in enumerate(play["ai"][:5]):
        pr = "高" if i < 2 else "中高" if i < 4 else "中"
        ai_apps.append({
            "scenario": scenario,
            "current_judgement": f"与{label}客户的业务链条和管理复杂度相关，适合在明确数据边界后开展试点。",
            "current_judgement_short": "价值明确，需验证数据基础。",
            "prerequisites": "需要确认相关系统、历史数据、权限边界和业务牵头部门。",
            "prerequisites_short": "系统、数据、权限、牵头部门。",
            "poc_shape": f"{scenario}PoC",
            "priority": pr,
            "priority_class": "high" if pr == "高" else "mid",
        })
    opps = []
    for i, o in enumerate(play["opportunities"][:3]):
        pr = "高" if i == 0 else "中高" if i == 1 else "中"
        opps.append({
            "title": o[0], "priority": pr, "priority_class": "high" if pr == "高" else "mid",
            "package_name": f"{o[0]}项目机会包", "target_scene": o[1], "potential_pain_point": o[2],
            "isoftstone_capability_match": o[3], "poc_suggestion": "选择一个代表性业务单元或场景开展4-8周诊断与PoC，先验证数据链路、业务价值和推广可行性。",
            "expected_outputs": "现状诊断、数据/系统链路图、场景原型、价值评估、后续推广路线图。",
            "sales_tactic": "首次拜访不建议推“大而全”平台，应围绕一个高频痛点提出小切口PoC，用可视化成果验证业务价值。",
            "related_cases": "软通能力库中可按该行业匹配数据治理、系统集成、AI应用和行业解决方案相关案例。",
        })
    return {
        "company_name": company,
        "industry_profile": label,
        "generated_date": str(date.today()),
        "generation_mode": generation_mode,
        "classification": classification,
        "scope_note": "本报告定位为售前研究初稿，重点识别客户数字化与AI合作机会，不替代法律、财务、合规或投资用途的完整尽职调查。报告中的售前推断需通过客户访谈、公开资料复核和业务专家评审进一步确认。",
        "customer_tags": play["tags"][:10],
        "executive_summary": {"overall_judgement": f"基于公开信息检索、行业分类和软通能力知识库初步判断，{company}属于{label}客户。其数字化机会应围绕{ '、'.join(play['must_have'][:5]) }等行业高频命题展开，优先选择小切口场景验证业务价值，再扩展为平台化建设。"},
        "executive_intro": f"公开信息和行业特征显示，{company}的机会识别不能停留在“是否有数字化需求”层面，而应围绕其{label}业务链条、管理风险、数据基础和可落地场景进行判断。",
        "management_conclusion": f"本报告建议将{company}定位为“{label}场景下的高复杂度客户”。首次拜访应重点验证业务痛点、已有系统、数据基础、预算路径和内部牵头部门，而不是一次性推完整平台。",
        "opportunity_priorities": [{"direction": o[0], "level": ("高" if i==0 else "中高" if i==1 else "中"), "level_class": ("high" if i==0 else "mid"), "reason": o[2], "reason_short": o[1]} for i, o in enumerate(play["opportunities"][:3])],
        "business_intro": f"从业务结构看，{company}的数字化需求主要来自{label}行业价值链复杂度与组织协同。高置信事实用于描述客户现状，中置信信息用于形成售前假设，无公开依据的内容进入访谈问题。",
        "business_segments": [{"segment": s[0], "description": s[1], "digital_need": s[2], "digital_need_short": s[2]} for s in play["business_segments"]],
        "value_chain": [{"stage": s[0], "pain": s[1], "opportunity": s[2], "data": ""} for s in play["value_chain"]],
        "business_insight": f"{company}的数字化机会不是来自单点工具，而是来自{label}价值链和组织协同带来的管理复杂度。",
        "external_benchmark": f"外部对标：与单一业务企业相比，{label}客户更强调跨系统、跨组织和跨业务单元的数据贯通；售前应优先选择最贴近行业痛点的场景切入。",
        "business_conclusion": f"综上，{company}售前调研应重点验证“数据是否统一、流程是否贯通、经营是否可视、风险是否可预警、知识是否可复用”五类问题，但验证内容必须与{label}业务场景绑定。",
        "strategy_intro": f"近三年战略动向应从公开事实、行业趋势和售前推断三层解读。对{company}这类{label}客户，战略变化通常会转化为数据治理、流程协同、风险管理和AI应用落地需求。",
        "strategic_moves": [{"year": x[0], "event": x[1], "evidence_type": x[2], "direction": x[3], "opportunity_signal": x[3]} for x in play["strategy_moves"]],
        "strategy_it_requirements": [{"direction": x[0], "requirement": x[1], "risk": "需访谈确认", "opportunity": x[2]} for x in play["strategy_requirements"]],
        "strategy_conclusion": f"售前工作的重点应从“客户有没有AI需求”转为“客户在哪些{label}业务链条中存在可验证的管理压力”。",
        "ai_intro": f"对{label}客户而言，AI应用落地的难点通常不在模型本身，而在数据质量、业务规则、权限边界和系统集成。应先选择低风险、高频、容易验证价值的场景做PoC。",
        "ai_applications": ai_apps,
        "ai_questions": [{"topic": x[0], "question": x[1]} for x in play["visit_questions"][:3]] + [{"topic": "试点路径", "question": "哪个部门愿意作为PoC牵头方？可以提供哪些样本数据和业务专家支持？"}],
        "ai_conclusion": "AI场景优先级应遵循“小切口、低风险、可验证”的原则。先做能展示业务价值的PoC，再进入数据治理、模型优化和规模化推广。",
        "opportunity_intro": f"结合客户行业画像、公开信息和软通能力知识库，本报告建议将{company}的合作机会收敛为三个项目化切入点。三者必须与{label}业务场景对应，可根据客户当前关注点选择一个小切口启动。",
        "opportunities": opps,
        "opportunity_conclusion": closing["opportunity_conclusion"],
        "closing_intro": closing["intro"],
        "entry_path": [
            {"stage": "第一阶段：场景诊断", "action": "访谈业务、IT、数据和一线管理部门，梳理系统、数据、流程、痛点和已有项目边界。", "output": "痛点清单、数据资产初表、系统链路图、机会优先级。"},
            {"stage": "第二阶段：小切口PoC", "action": "选择一个高频、低风险、可验证的业务场景做原型验证。", "output": "PoC原型、数据模型、看板/助手、业务价值评估。"},
            {"stage": "第三阶段：规模推广", "action": "将验证通过的能力扩展到更多业务单元，并形成标准化交付包。", "output": "推广路线图、实施计划、预算测算、运维与持续优化机制。"},
        ],
        "visit_questions": [{"topic": x[0], "questions": x[1]} for x in play["visit_questions"]],
        "final_risks": [
            {"type": "行业识别风险", "description": "公司名称、集团业务或地方平台属性可能存在多重身份。", "control": "正式使用前由客户经理和行业顾问确认实体类型与行业分类。"},
            {"type": "信息时效风险", "description": "公开资料可能滞后，无法反映客户最新规划。", "control": "正式使用前更新官网、年报、新闻和公告。"},
            {"type": "商务机会风险", "description": "客户预算、供应商生态、采购路径和牵头部门尚不明确。", "control": "由客户经理确认关系、采购机制和竞争格局。"},
        ],
        "final_conclusion": closing["final_conclusion"],
        "review_mechanism": "建议由售前负责人、行业顾问、解决方案专家和客户经理进行四方复核：售前负责人确认报告逻辑，行业顾问确认客户判断，解决方案专家确认软通能力匹配，客户经理确认商务关系与拜访策略。",
    }


def _extract_json(text: str) -> dict[str, Any]:
    raw = text.strip()
    raw = re.sub(r"^```json\s*", "", raw)
    raw = re.sub(r"^```\s*", "", raw)
    raw = re.sub(r"```$", "", raw).strip()
    m = re.search(r"\{.*\}", raw, re.S)
    if m:
        raw = m.group(0)
    return json.loads(raw)


def _deep_merge(base: dict[str, Any], updates: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(base)
    for k, v in updates.items():
        if v in (None, "", []):
            continue
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def generate_report_with_llm(company: str, classification: dict[str, Any], evidence: dict[str, Any], play: dict[str, Any], report_plan: dict[str, Any]) -> dict[str, Any]:
    baseline = build_report_data(company, classification, evidence, play)
    llm = LLMClient()
    system = "你是资深售前咨询顾问和商业尽调报告撰写专家。必须输出严格JSON，不要输出Markdown。"
    prompt = f"""
请在 baseline_report_data 的字段结构内，基于 company_classification、report_plan、evidence_pack 和 industry_playbook，改写成目标公司的客户尽调与合作机会识别报告数据。

硬性要求：
1. 必须围绕目标公司：{company}。
2. 行业分类已被锁定为：{classification['label']}，置信度：{classification['confidence']}。不得自行改成其他行业。
3. 先按照 report_plan 写作，每一页都必须体现该行业的业务链条、风险和机会。
4. 不允许混入其他行业的通用字段。禁止词：{play['forbidden']}。
5. 必须覆盖正向关键词：{play['must_have']}。如果公开资料不足，用行业合理推断+访谈问题补足，但不要整页写“公开信息不足”。
6. 第05页 closing_intro、entry_path、visit_questions、final_risks、final_conclusion 必须根据本行业和前文机会包生成差异化结论，不能使用跨行业通用套话。
7. 输出JSON，字段结构与 baseline_report_data 兼容。不要输出解释文字。

company_classification:
{json.dumps(classification, ensure_ascii=False)}

report_plan:
{json.dumps(report_plan, ensure_ascii=False)}

baseline_report_data:
{json.dumps(baseline, ensure_ascii=False)[:12000]}

evidence_pack:
{json.dumps(evidence, ensure_ascii=False)[:14000]}

industry_playbook:
{json.dumps(play, ensure_ascii=False)[:12000]}
"""
    data = _extract_json(llm.chat(system, prompt))
    merged = _deep_merge(baseline, data)
    merged["company_name"] = company
    merged["industry_profile"] = classification["label"]
    merged["classification"] = classification
    merged["generated_date"] = str(date.today())
    merged["generation_mode"] = "API实时分析"
    return merged


def report_to_text(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False)


def _validation_text(data: dict[str, Any]) -> str:
    keep_keys = {
        "executive_summary", "executive_intro", "management_conclusion", "customer_tags",
        "business_segments", "value_chain", "business_conclusion", "external_benchmark",
        "strategic_moves", "strategy_it_requirements", "strategy_conclusion",
        "ai_applications", "ai_questions", "opportunities", "opportunity_conclusion",
        "closing_intro", "entry_path", "visit_questions", "final_risks", "final_conclusion",
    }
    scoped = {k: v for k, v in data.items() if k in keep_keys}
    if isinstance(scoped.get("opportunities"), list):
        scoped["opportunities"] = [{kk: vv for kk, vv in item.items() if kk != "related_cases"} for item in scoped["opportunities"] if isinstance(item, dict)]
    return json.dumps(scoped, ensure_ascii=False)


def positive_fit_score(core_text: str, play: dict[str, Any]) -> dict[str, Any]:
    terms = play["must_have"]
    hits = [t for t in terms if t in core_text]
    required = max(3, min(5, len(terms) // 2))
    return {"hits": hits, "score": len(hits), "required": required, "missing": [t for t in terms if t not in hits]}


def validate_report(company: str, classification: dict[str, Any], data: dict[str, Any], play: dict[str, Any], strict: bool = True) -> None:
    text = report_to_text(data)
    core_text = _validation_text(data)
    label = classification["label"]
    if "比亚迪" not in company:
        leaked = [t for t in DEMO_FORBIDDEN_TERMS if t in core_text]
        if leaked:
            raise RuntimeError(f"检测到演示样例残留：{leaked}。真实报告已终止生成，请检查模板或演示数据。")
    bad_terms = [t for t in play.get("forbidden", []) if t in core_text]
    if strict and bad_terms:
        raise RuntimeError(f"检测到与行业画像不匹配的核心内容：{bad_terms}。行业：{label}。请检查行业规则或模型输出。")
    fit = positive_fit_score(core_text, play)
    if strict and fit["score"] < fit["required"]:
        raise RuntimeError(f"报告行业适配度不足：{label}关键词覆盖不足。命中{fit['hits']}，缺失{fit['missing'][:6]}。请检查行业识别、evidence_pack或source-file。")
    empty_count = sum(text.count(t) for t in EMPTY_TERMS)
    if strict and empty_count > 8:
        raise RuntimeError(f"报告中占位语过多（{empty_count}次）。请检查联网检索、source-file 或 evidence_pack。")
    if len(data.get("opportunities", [])) < 3:
        raise RuntimeError("合作机会不足3个，报告质量不达标。")


def copy_latest_outputs(run_dir: Path, pdf_path: Path, html_path: Path, company: str) -> None:
    """保留run_id硬隔离，同时复制一份到output根目录，便于用户Finder里直接找。"""
    fname = safe_filename(company)
    root_pdf = OUTPUT_DIR / f"{fname}_客户尽调与合作机会识别报告.pdf"
    root_html = OUTPUT_DIR / f"{fname}_客户尽调与合作机会识别报告.html"
    shutil.copy2(pdf_path, root_pdf)
    shutil.copy2(html_path, root_html)
    save_text(OUTPUT_DIR / "latest_run.txt", str(run_dir))


def run(company: str, industry: str | None = None, demo: bool = False, source_file: str | None = None, strict: bool = True, allow_low_evidence: bool = False) -> Path:
    OUTPUT_DIR.mkdir(exist_ok=True)
    run_dir = build_run_dir(company)
    fname = safe_filename(company)

    search = SearchClient()
    preliminary = classify_company(company, industry)
    if preliminary["confidence"] < 0.75 and strict:
        save_json(run_dir / f"{fname}_classification.json", preliminary)
        raise RuntimeError(f"行业识别置信度不足：{preliminary['confidence']}。请补充 --industry 或 --source-file。识别结果：{preliminary}")

    play = PLAYBOOKS.get(preliminary["playbook"])
    if not play:
        raise RuntimeError(f"未找到行业playbook：{preliminary['playbook']}。请补充 --industry，并扩展config/industry_playbooks。")

    if demo:
        evidence = {"company_facts": [], "source_list": [], "search_queries": [], "evidence_confidence": {"confidence": 1.0, "reason": "demo"}}
        classification = preliminary
        report_plan = build_report_plan(company, classification, evidence, play)
        report_data = build_report_data(company, classification, evidence, play, generation_mode="演示样例，仅用于版式预览")
    else:
        evidence = search.build_evidence_pack(company, preliminary["label"], source_file)
        evc = evidence_confidence(evidence)
        evidence["evidence_confidence"] = evc
        # 结合检索证据再做一次分类，但用户显式industry优先。
        classification = classify_company(company, industry, evidence)
        save_json(run_dir / f"{fname}_classification.json", classification)
        save_json(run_dir / f"{fname}_evidence_pack.json", evidence)
        if classification["confidence"] < 0.75 and strict:
            raise RuntimeError(f"行业识别置信度不足：{classification['confidence']}。请补充 --industry 或 --source-file。识别证据：{classification['evidence']}")
        play = PLAYBOOKS[classification["playbook"]]
        if evc["confidence"] < 0.35 and strict and not allow_low_evidence:
            raise RuntimeError(f"证据构建置信度不足：{evc['confidence']}。{evc['reason']}。请提供 --source-file 或配置更稳定的搜索API。")
        if evidence.get("source_file_used"):
            chars = int(evidence.get("source_file_char_count") or 0)
            if chars < 300:
                print("[WARN] source-file 内容较少，报告可能仍依赖行业规则补足。")
            web_facts = [f for f in evidence.get("company_facts", []) if f.get("source_type") != "source_file"]
            if len(web_facts) < 3:
                print("[INFO] 联网检索结果较少，已读取 source-file，将结合资料文件与行业规则生成报告。")
        elif evc["confidence"] < 0.7:
            print(f"[WARN] {evc['reason']}。将基于行业规则补足分析；如需提升质量，请提供 --source-file。")
        report_plan = build_report_plan(company, classification, evidence, play)
        save_json(run_dir / f"{fname}_report_plan.json", report_plan)
        report_data = generate_report_with_llm(company, classification, evidence, play, report_plan)
        validate_report(company, classification, report_data, play, strict=strict)

    save_json(run_dir / f"{fname}_report_data.json", report_data)
    html_path = run_dir / f"{fname}_客户尽调与合作机会识别报告.html"
    pdf_path = run_dir / f"{fname}_客户尽调与合作机会识别报告.pdf"
    ReportBuilder(PROJECT_ROOT).build_html(report_data, html_path)
    save_text(run_dir / f"{fname}_报告数据说明.txt", "V9：本次运行已使用run_id目录隔离。classification/evidence_pack/report_plan/report_data/HTML/PDF均保存在本目录。")
    PDFExporter().export(html_path, pdf_path)
    copy_latest_outputs(run_dir, pdf_path, html_path, company)
    return pdf_path


def main() -> None:
    parser = argparse.ArgumentParser(description="客户尽调与软通合作机会识别 Skill V9：行业路由与报告规划版")
    parser.add_argument("--company", required=True, help="客户公司名称，例如：招商银行股份有限公司")
    parser.add_argument("--industry", required=False, help="可选行业提示，例如：金融、矿业/有色金属、汽车/新能源制造、政府/城投")
    parser.add_argument("--source-file", required=False, help="可选：手动公开资料文本文件，优先级高于搜索结果")
    parser.add_argument("--demo", action="store_true", help="演示模式：不调用API，仅用于版式预览")
    parser.add_argument("--no-strict", action="store_true", help="关闭严格质量检查，不建议提交作业时使用")
    parser.add_argument("--allow-low-evidence", action="store_true", help="允许低证据置信度继续生成，不建议正式使用")
    args = parser.parse_args()
    pdf_path = run(args.company, args.industry, args.demo, args.source_file, strict=not args.no_strict, allow_low_evidence=args.allow_low_evidence)
    print(f"报告已生成：{pdf_path}")
    print(f"最新报告也已复制到：{OUTPUT_DIR}")


if __name__ == "__main__":
    main()
