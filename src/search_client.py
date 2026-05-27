from __future__ import annotations

import os
import re
import time
from dataclasses import dataclass, asdict
from typing import Any
from urllib.parse import quote_plus, urlparse

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv('.env')


@dataclass
class SearchResult:
    query: str
    title: str
    url: str
    snippet: str
    source_type: str = 'web_search'


class SearchClient:
    """公开信息检索客户端。

    默认使用 DuckDuckGo HTML 公开搜索，避免用户必须申请搜索 API；
    如配置 SERPAPI/TAVILY/GOOGLE_CSE，会优先调用对应 API。
    """

    def __init__(self) -> None:
        self.provider = (os.getenv('SEARCH_PROVIDER') or 'duckduckgo').lower().strip()
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/124 Safari/537.36',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.7',
        })

    def build_queries(self, company: str, industry: str | None = None) -> list[str]:
        base = [
            f'{company} 官网 主营业务',
            f'{company} 年报 2024',
            f'{company} 2023 年报',
            f'{company} 2025 战略',
            f'{company} 数字化 转型',
            f'{company} AI 应用 人工智能',
            f'{company} 数据治理 供应链',
        ]
        ind = industry or ''
        text = company + ind
        if any(k in text for k in ['矿', '有色', '金属', '黄金', '铜', '锌', '钼', '钴']):
            base.extend([
                f'{company} 智能矿山 数字化矿山',
                f'{company} 安全生产 设备管理',
                f'{company} ESG 可持续发展 报告',
                f'{company} 海外矿山 全球运营',
                f'{company} 供应链 贸易 价格风险',
            ])
        elif any(k in text for k in ['宁德时代', '比亚迪', '新能源', '动力电池', '储能', '汽车']):
            base.extend([
                f'{company} 动力电池 储能 年报',
                f'{company} 智能制造 质量追溯',
                f'{company} 海外基地 供应链',
                f'{company} 研发投入 数字化 工厂',
            ])
        elif any(k in text for k in ['城投', '产投', '产业发展投资', '高新产业', '园区', '开发投资', '城市建设', '政府/城投']):
            base.extend([
                f'{company} 园区 开发 建设',
                f'{company} 产业 招商 投资',
                f'{company} 国资 平台 项目',
                f'{company} 基础设施 投融资 资产运营',
            ])
        elif any(k in text for k in ['政府', '新区', '开发区', '管委会', '财政', '政务']):
            base.extend([
                f'{company} 政务服务 数据共享',
                f'{company} 财政 项目 监管',
                f'{company} 数字政府 信创',
                f'{company} 公共服务 基层治理',
            ])
        elif any(k in text for k in ['华为', 'ICT', '高科技', '软件', '云', '互联网']):
            base.extend([f'{company} 云 AI 鸿蒙 生态', f'{company} 软件工程 服务 外包', f'{company} 信创 OpenHarmony', f'{company} 研发 数字化 数据治理'])
        elif any(k in text for k in ['能源', '电力', '石油', '石化']):
            base.extend([f'{company} 生产经营一体化 数据治理', f'{company} 智慧能源 安全生产', f'{company} 数字孪生 设备管理'])
        elif any(k in text for k in ['银行', '保险', '证券', '金融']):
            base.extend([f'{company} 金融科技 数据治理', f'{company} 信创 核心系统', f'{company} 大模型 智能客服', f'{company} 风险合规 财富管理 零售银行'])
        return list(dict.fromkeys(base))[:14]

    def search_many(self, queries: list[str], max_results_per_query: int = 4) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for q in queries:
            try:
                results.extend(self.search(q, max_results_per_query))
                time.sleep(0.15)
            except Exception as exc:
                results.append(asdict(SearchResult(q, '检索失败', '', f'{type(exc).__name__}: {exc}', 'error')))
        return self._dedupe(results)

    def search(self, query: str, max_results: int = 4) -> list[dict[str, Any]]:
        if self.provider == 'serpapi' and os.getenv('SERPAPI_API_KEY'):
            return self._serpapi(query, max_results)
        if self.provider == 'tavily' and os.getenv('TAVILY_API_KEY'):
            return self._tavily(query, max_results)
        if self.provider == 'google_cse' and os.getenv('GOOGLE_API_KEY') and os.getenv('GOOGLE_CSE_ID'):
            return self._google_cse(query, max_results)
        return self._duckduckgo(query, max_results)

    def _duckduckgo(self, query: str, max_results: int) -> list[dict[str, Any]]:
        url = 'https://html.duckduckgo.com/html/'
        resp = self.session.get(url, params={'q': query}, timeout=25)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, 'lxml')
        rows: list[dict[str, Any]] = []
        for result in soup.select('.result'):
            a = result.select_one('.result__a')
            if not a:
                continue
            title = self._clean(a.get_text(' ', strip=True))
            href = a.get('href') or ''
            snippet_el = result.select_one('.result__snippet')
            snippet = self._clean(snippet_el.get_text(' ', strip=True) if snippet_el else '')
            if title and href:
                rows.append(asdict(SearchResult(query, title, href, snippet, 'duckduckgo')))
            if len(rows) >= max_results:
                break
        return rows

    def _serpapi(self, query: str, max_results: int) -> list[dict[str, Any]]:
        resp = self.session.get('https://serpapi.com/search.json', params={'api_key': os.getenv('SERPAPI_API_KEY'), 'q': query, 'hl': 'zh-cn', 'num': max_results}, timeout=25)
        resp.raise_for_status()
        organic = resp.json().get('organic_results', [])[:max_results]
        return [asdict(SearchResult(query, i.get('title',''), i.get('link',''), i.get('snippet',''), 'serpapi')) for i in organic]

    def _tavily(self, query: str, max_results: int) -> list[dict[str, Any]]:
        resp = self.session.post('https://api.tavily.com/search', json={'api_key': os.getenv('TAVILY_API_KEY'), 'query': query, 'search_depth': 'basic', 'max_results': max_results, 'include_answer': False}, timeout=25)
        resp.raise_for_status()
        data = resp.json().get('results', [])[:max_results]
        return [asdict(SearchResult(query, i.get('title',''), i.get('url',''), i.get('content',''), 'tavily')) for i in data]

    def _google_cse(self, query: str, max_results: int) -> list[dict[str, Any]]:
        resp = self.session.get('https://www.googleapis.com/customsearch/v1', params={'key': os.getenv('GOOGLE_API_KEY'), 'cx': os.getenv('GOOGLE_CSE_ID'), 'q': query, 'num': max_results}, timeout=25)
        resp.raise_for_status()
        return [asdict(SearchResult(query, i.get('title',''), i.get('link',''), i.get('snippet',''), 'google_cse')) for i in resp.json().get('items', [])]

    def build_evidence_pack(self, company: str, industry: str | None = None, source_file: str | None = None) -> dict[str, Any]:
        source_text = ''
        source_file_path = ''
        source_file_word_count = 0
        if source_file:
            source_file_path = source_file
            with open(source_file, 'r', encoding='utf-8') as f:
                source_text = f.read().strip()
            if not source_text:
                raise ValueError('source-file 文件为空，请粘贴公开资料后重试。')
            source_file_word_count = len(source_text)

        queries = self.build_queries(company, industry)
        # 即使提供了 source-file，也保留联网检索作为补充证据；如果搜索失败或结果少，主证据仍以 source-file 为准。
        results = self.search_many(queries)
        facts = self._results_to_facts(results, company)
        source_entries: list[dict[str, Any]] = []
        if source_text:
            source_entries = [{
                'fact': source_text[:1800],
                'source_title': f'手动资料文件：{source_file}',
                'url': source_file,
                'confidence': 'high',
                'source_type': 'source_file',
                'char_count': source_file_word_count,
            }]
            facts = source_entries + facts

        return {
            'company_name': company,
            'industry_hint': industry or '',
            'search_provider': self.provider,
            'search_queries': queries,
            'source_file_used': bool(source_text),
            'source_file_path': source_file_path,
            'source_type': 'source_file' if source_text else 'web_search',
            'source_file_char_count': source_file_word_count,
            'source_text': source_text[:12000],
            'source_file_entries': source_entries,
            'company_facts': facts,
            'source_list': ([{
                'title': f'手动资料文件：{source_file}',
                'url': source_file,
                'snippet': source_text[:300],
                'query': 'source_file',
                'source_type': 'source_file',
            }] if source_text else []) + [{'title': r.get('title',''), 'url': r.get('url',''), 'snippet': r.get('snippet',''), 'query': r.get('query',''), 'source_type': r.get('source_type','web_search')} for r in results[:20]],
            'raw_results': results[:40],
        }

    def _results_to_facts(self, results: list[dict[str, Any]], company: str) -> list[dict[str, str]]:
        facts = []
        seen = set()
        for r in results:
            text = self._clean((r.get('title','') + '：' + r.get('snippet','')).strip('：'))
            if not text or text in seen or '检索失败' in text:
                continue
            seen.add(text)
            host = urlparse(r.get('url','')).netloc
            conf = 'high' if any(k in host for k in ['com.cn','cninfo','sse','szse']) or company[:2] in text else 'medium'
            facts.append({'fact': text[:260], 'source_title': r.get('title',''), 'url': r.get('url',''), 'confidence': conf})
            if len(facts) >= 18:
                break
        return facts

    def _dedupe(self, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out, seen = [], set()
        for r in results:
            key = r.get('url') or (r.get('title','') + r.get('snippet',''))[:80]
            if key in seen:
                continue
            seen.add(key)
            out.append(r)
        return out

    def _clean(self, text: str) -> str:
        return re.sub(r'\s+', ' ', text or '').strip()
