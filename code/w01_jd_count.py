"""W01 · JD 词频统计

用法：
    python code/w01_jd_count.py                 # 默认读 notes/jd_raw.txt
    python code/w01_jd_count.py 自定义路径.txt

规则：
    每个 JD 以一行 "=== JD 编号 | 公司 | 岗位 | 城市" 开头（"===" 开头即可被识别）。
    统计的是「有多少份 JD 提到了这个词」，不是出现次数——
    一份 JD 里 "RAG" 出现 8 次，和只出现 1 次，对你的学习优先级是同一件事。

输出：
    终端打印 Markdown 表格，同时写入 notes/jd_freq.md
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

# ---------------------------------------------------------------- 关键词表
# 一行一个「能力」，同义词放一个列表里。脚本不会自动合并同义词，
# 所以这里要把你能想到的写法都列上（大小写无所谓，内部会转小写匹配）。
KEYWORDS: dict[str, list[str]] = {
    "Python": ["python"],
    "RAG / 检索增强": ["rag", "检索增强", "知识库问答", "外挂知识库", "知识库检索"],
    "Prompt 工程": ["prompt", "提示词", "提示工程"],
    "向量数据库/检索": ["向量数据库", "向量检索", "milvus", "faiss", "qdrant", "chroma",
                        "pgvector", "embedding 检索", "语义检索", "稠密检索"],
    "LangChain / LlamaIndex": ["langchain", "llamaindex", "llama-index", "langgraph"],
    "FastAPI / 后端服务": ["fastapi", "flask", "django", "后端服务", "接口开发", "restful"],
    "Agent / Function Calling": ["agent", "智能体", "function calling", "工具调用", "tool use",
                                 "react 框架", "多智能体", "multi-agent"],
    "微调 SFT / LoRA": ["sft", "lora", "微调", "fine-tun", "peft", "qlora"],
    "评测 / 效果评估": ["评测", "评估", "benchmark", "召回率", "准确率提升", "ab 测试", "a/b"],
    "Docker / 部署": ["docker", "k8s", "kubernetes", "部署", "容器化", "ci/cd"],
    "数据库 / SQL": ["sql", "mysql", "postgres", "redis", "mongodb", "数据库设计"],
    "异步 / 并发": ["异步", "asyncio", "并发", "多线程", "协程"],
    "重排 Rerank": ["rerank", "重排", "bge-reranker", "精排"],
    "分布式训练 / 推理加速": ["分布式训练", "deepspeed", "megatron", "vllm", "tensorrt",
                              "量化", "推理加速", "tensor parallel"],
    "经典 ML / 深度学习": ["pytorch", "tensorflow", "transformer", "机器学习", "深度学习",
                           "神经网络", "cnn", "lstm"],
    "算法题 / 数据结构": ["算法基础", "数据结构", "leetcode", "刷题", "算法能力"],
    "CUDA / 算子": ["cuda", "算子", "triton", "kernel 优化"],
    "论文 / 顶会": ["论文", "acl", "emnlp", "neurips", "icml", "cvpr", "顶会"],
    "产品 / 业务理解": ["产品思维", "业务理解", "需求分析", "解决方案", "to b", "tob"],
    "英文读写": ["英文", "英语", "paper 阅读", "文献"],
}

# 这些词只出现在「加分项」里才有意义，单独统计一列
BONUS_MARK = "加分"

JD_SEP = re.compile(r"^\s*===.*$", re.MULTILINE)


def split_jds(text: str) -> list[str]:
    """按 '=== JD ...' 分隔符切成若干份 JD。没有分隔符时，整篇当 1 份。"""
    parts = [p.strip() for p in JD_SEP.split(text)]
    parts = [p for p in parts if p]
    return parts or ([text.strip()] if text.strip() else [])


def count(jds: list[str]) -> list[tuple[str, int]]:
    rows: list[tuple[str, int]] = []
    for name, aliases in KEYWORDS.items():
        hit = 0
        for jd in jds:
            low = jd.lower()
            if any(a.lower() in low for a in aliases):
                hit += 1
        rows.append((name, hit))
    rows.sort(key=lambda r: (-r[1], r[0]))
    return rows


def verdict(hit: int, total: int) -> str:
    if total == 0:
        return "-"
    ratio = hit / total
    if ratio >= 0.6:
        return "**硬门槛**"
    if ratio >= 0.3:
        return "加分项"
    if ratio > 0:
        return "噪音"
    return "—"


def main() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # Windows 控制台中文不乱码
    except Exception:
        pass

    root = Path(__file__).resolve().parent.parent
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "notes" / "jd_raw.txt"

    if not src.exists():
        print(f"[!] 找不到文件：{src}")
        print("    先把 JD 摘录粘进 notes/jd_raw.txt，每条以 '=== JD 01 | 公司 | 岗位 | 城市' 开头")
        return

    text = src.read_text(encoding="utf-8")
    jds = split_jds(text)
    total = len(jds)

    print(f"文件：{src}")
    print(f"识别到 JD 份数：{total}")
    if total < 10:
        print("[!] 少于 10 份，统计结果没有决策价值，先补齐 20 份再跑\n")
    else:
        print()

    rows = count(jds)
    lines = [
        f"# JD 词频统计（{total} 份）\n",
        "| 能力 | 覆盖数 | 占比 | 判定 |",
        "|---|---|---|---|",
    ]
    for name, hit in rows:
        pct = f"{hit / total * 100:.0f}%" if total else "-"
        lines.append(f"| {name} | {hit}/{total} | {pct} | {verdict(hit, total)} |")

    md = "\n".join(lines) + "\n"
    print(md)

    out = root / "notes" / "jd_freq.md"
    out.write_text(md, encoding="utf-8")
    print(f"已写入：{out}")

    # 顺手给出「可以直接划掉」的清单，这是这张表最大的价值
    noise = [n for n, h in rows if total and h / total < 0.25]
    if noise:
        print("\n可以暂时不学的（覆盖 < 25%）：")
        for n in noise:
            print(f"  - {n}")


if __name__ == "__main__":
    main()
