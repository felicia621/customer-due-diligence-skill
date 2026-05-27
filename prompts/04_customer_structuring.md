你是一名咨询顾问。请根据已筛选的公开信息，生成“客户尽调与合作机会识别报告”的结构化中间结果。

要求：
1. 不要只写结论，要按“事实依据 - 分析判断 - 风险/机会 - 建议动作”组织。
2. 区分公开事实、行业趋势和售前推断。
3. 对无法从公开信息确认的内容标记为“需访谈确认”。
4. 输出 JSON，不要输出解释性文字。

请尽量输出以下字段：
{
  "overall_judgement": "客户专属核心判断",
  "customer_tags": ["行业标签", "经营标签", "数字化标签", "软通切入标签"],
  "business_segments": [
    {"segment": "业务板块", "description": "业务内容", "digital_need": "对数字化/AI的潜在需求"}
  ],
  "value_chain": [
    {"stage": "研发/采购/生产/物流/销售服务", "data": "典型数据", "pain": "潜在问题", "opportunity": "软通机会"}
  ],
  "strategic_moves": [
    {"year": "2023/2024/2025", "event": "公开战略信号", "evidence_type": "公开事实/行业趋势/售前推断", "direction": "反映方向", "opportunity_signal": "对合作机会的启示"}
  ],
  "strategy_it_requirements": [
    {"direction": "战略方向", "requirement": "客户能力要求", "risk": "可能暴露的问题", "opportunity": "软通切入机会"}
  ],
  "ai_applications": [
    {"scenario": "AI/数据场景", "confirmation": "公开确认程度", "current_judgement": "当前判断", "prerequisites": "前置条件", "priority": "高/中高/中", "priority_class": "high/mid/low"}
  ],
  "ai_questions": [
    {"topic": "主题", "question": "后续访谈需确认的问题"}
  ]
}

公开信息：
{{ filtered_information }}
