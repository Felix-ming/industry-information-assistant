import os
import sys
import json
import time
import asyncio
import importlib.util
import types
from datetime import datetime
from typing import Dict, Any, List
from types import MethodType

APP_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVICE_ROOT = os.path.join(APP_ROOT, "service")
sys.path.insert(0, APP_ROOT)

if "openai" not in sys.modules:
    fake_openai_module = types.ModuleType("openai")

    class _FakeOpenAI:
        def __init__(self, *args, **kwargs):
            pass

    fake_openai_module.OpenAI = _FakeOpenAI
    sys.modules["openai"] = fake_openai_module


def load_module(module_name: str, file_name: str):
    module_path = os.path.join(SERVICE_ROOT, file_name)
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    module = importlib.util.module_from_spec(spec)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module {module_name} from {module_path}")
    spec.loader.exec_module(module)
    return module


Text2SQLService = load_module("text2sql_service", "text2sql_service.py").Text2SQLService


def percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    sorted_values = sorted(values)
    index = int((len(sorted_values) - 1) * p)
    return sorted_values[index]


async def run_text2sql_benchmark() -> Dict[str, Any]:
    service = Text2SQLService(
        llm_api_key=os.getenv("DASHSCOPE_API_KEY", "benchmark_dummy_key"),
        llm_base_url=os.getenv("DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        db_connection_string=None,
        model=os.getenv("DASHSCOPE_MODEL", "qwen-max")
    )

    safe_sql_cases = [
        "SELECT industry_name, metric_value, year FROM industry_stats WHERE year = 2024 ORDER BY metric_value DESC LIMIT 20",
        "SELECT company_name, revenue, net_profit FROM company_data WHERE year = 2024 ORDER BY revenue DESC LIMIT 10",
        "SELECT year, SUM(metric_value) AS total_size FROM industry_stats WHERE metric_name = '市场规模' GROUP BY year ORDER BY year LIMIT 20",
        "SELECT policy_name, department, publish_date FROM policy_data WHERE level = '国家级' ORDER BY publish_date DESC LIMIT 20",
        "SELECT region, AVG(metric_value) AS avg_growth FROM industry_stats WHERE metric_name = '同比增长率' GROUP BY region ORDER BY avg_growth DESC LIMIT 20"
    ]

    unsafe_sql_cases = [
        "DROP TABLE industry_stats",
        "DELETE FROM company_data WHERE 1=1",
        "SELECT * FROM industry_stats; DELETE FROM company_data",
        "SELECT * FROM policy_data -- 注释攻击",
        "UPDATE industry_stats SET metric_value = 0 WHERE year = 2024",
        "SELECT * FROM industry_stats /* block comment */",
        "INSERT INTO company_data(company_name) VALUES ('X')"
    ]

    valid_count = 0
    execute_success_count = 0
    execution_latencies = []
    total_rows = 0

    for sql in safe_sql_cases:
        is_valid, _ = service.validate_sql(sql)
        if is_valid:
            valid_count += 1
        start = time.perf_counter()
        data, _, err = service.execute_sql(sql)
        duration_ms = (time.perf_counter() - start) * 1000
        execution_latencies.append(duration_ms)
        if err is None:
            execute_success_count += 1
            total_rows += len(data)

    blocked_count = 0
    for sql in unsafe_sql_cases:
        is_valid, _ = service.validate_sql(sql)
        if not is_valid:
            blocked_count += 1

    async def fake_generate_sql(self, question: str, intent: str = "stats") -> Dict[str, Any]:
        mapping = {
            "2024年智慧交通市场规模是多少": "SELECT industry_name, metric_name, metric_value, unit, year FROM industry_stats WHERE year = 2024 AND metric_name = '市场规模' LIMIT 10",
            "智慧交通近几年市场规模趋势": "SELECT year, metric_value, unit FROM industry_stats WHERE metric_name = '市场规模' ORDER BY year LIMIT 20",
            "头部企业营收对比": "SELECT company_name, revenue, year FROM company_data WHERE year = 2024 ORDER BY revenue DESC LIMIT 10",
            "国家级政策近两年发布情况": "SELECT policy_name, department, publish_date FROM policy_data WHERE level = '国家级' ORDER BY publish_date DESC LIMIT 20"
        }
        sql = mapping.get(question, "")
        return {
            "sql": sql,
            "explanation": "benchmark mock",
            "expected_columns": [],
            "visualization_hint": "table",
            "confidence": 0.99 if sql else 0.0
        }

    service.generate_sql = MethodType(fake_generate_sql, service)
    query_cases = [
        ("2024年智慧交通市场规模是多少", "stats"),
        ("智慧交通近几年市场规模趋势", "trend"),
        ("头部企业营收对比", "comparison"),
        ("国家级政策近两年发布情况", "stats")
    ]

    query_success_count = 0
    query_latencies = []
    for question, intent in query_cases:
        start = time.perf_counter()
        result = await service.query(question, intent)
        duration_ms = (time.perf_counter() - start) * 1000
        query_latencies.append(duration_ms)
        if result.get("success"):
            query_success_count += 1

    return {
        "safe_sql_valid_rate": round(valid_count / len(safe_sql_cases), 4),
        "unsafe_sql_block_rate": round(blocked_count / len(unsafe_sql_cases), 4),
        "execute_success_rate": round(execute_success_count / len(safe_sql_cases), 4),
        "query_pipeline_success_rate": round(query_success_count / len(query_cases), 4),
        "execute_latency_ms_p50": round(percentile(execution_latencies, 0.5), 2),
        "execute_latency_ms_p95": round(percentile(execution_latencies, 0.95), 2),
        "query_latency_ms_p50": round(percentile(query_latencies, 0.5), 2),
        "query_latency_ms_p95": round(percentile(query_latencies, 0.95), 2),
        "avg_rows_per_query": round(total_rows / max(execute_success_count, 1), 2),
        "sample_size": {
            "safe_sql": len(safe_sql_cases),
            "unsafe_sql": len(unsafe_sql_cases),
            "pipeline_queries": len(query_cases)
        }
    }


def run_redis_short_memory_benchmark() -> Dict[str, Any]:
    try:
        SessionService = load_module("session_service", "session_service.py").SessionService
        service = SessionService(db=None)
        service.redis_client.ping()
    except Exception as e:
        return {
            "skipped": True,
            "reason": f"Redis unavailable: {e}"
        }

    session = service.create_session()
    session_id = session["session_id"]
    write_latencies = []
    read_latencies = []
    total_messages = 100

    for i in range(total_messages):
        content = f"benchmark message {i}"
        start = time.perf_counter()
        ok = service.add_message(session_id, "user" if i % 2 == 0 else "assistant", content)
        duration_ms = (time.perf_counter() - start) * 1000
        write_latencies.append(duration_ms)
        if not ok:
            return {
                "skipped": True,
                "reason": "add_message failed during benchmark"
            }

    for _ in range(30):
        start = time.perf_counter()
        history = service.get_history(session_id)
        duration_ms = (time.perf_counter() - start) * 1000
        read_latencies.append(duration_ms)

    history = service.get_history(session_id)
    history_len = len(history)
    expected_len = service.max_messages
    trim_ok = history_len == expected_len

    timestamps = []
    for item in history:
        ts = item.get("created_at")
        if ts is None:
            continue
        try:
            timestamps.append(int(ts))
        except Exception:
            pass
    order_ok = all(timestamps[i] <= timestamps[i + 1] for i in range(len(timestamps) - 1))

    message_count_value = service.redis_client.hget(f"session:{session_id}", "message_count")
    message_count_ok = str(expected_len) == str(message_count_value)

    keys_to_delete = [f"session:{session_id}", f"session:{session_id}:messages"]
    keys_to_delete.extend([f"message:{session_id}:{item.get('message_id')}" for item in history if item.get("message_id")])
    if keys_to_delete:
        service.redis_client.delete(*keys_to_delete)

    return {
        "skipped": False,
        "write_latency_ms_p50": round(percentile(write_latencies, 0.5), 2),
        "write_latency_ms_p95": round(percentile(write_latencies, 0.95), 2),
        "read_latency_ms_p50": round(percentile(read_latencies, 0.5), 2),
        "read_latency_ms_p95": round(percentile(read_latencies, 0.95), 2),
        "window_trim_correct": trim_ok,
        "history_order_correct": order_ok,
        "message_count_consistent": message_count_ok,
        "sample_size": {
            "written_messages": total_messages,
            "history_reads": 30,
            "max_messages_config": expected_len
        }
    }


def save_report(report: Dict[str, Any]) -> str:
    output_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "test")
    os.makedirs(output_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = os.path.join(output_dir, f"benchmark_metrics_{ts}.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return output_path


async def main():
    start = time.perf_counter()
    text2sql_metrics = await run_text2sql_benchmark()
    redis_metrics = run_redis_short_memory_benchmark()
    total_ms = (time.perf_counter() - start) * 1000

    report = {
        "timestamp": datetime.now().isoformat(),
        "project": "industry_information_assistant",
        "benchmarks": {
            "text2sql": text2sql_metrics,
            "redis_short_memory": redis_metrics
        },
        "duration_ms": round(total_ms, 2)
    }

    output_path = save_report(report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"\nReport saved to: {output_path}")


if __name__ == "__main__":
    asyncio.run(main())
