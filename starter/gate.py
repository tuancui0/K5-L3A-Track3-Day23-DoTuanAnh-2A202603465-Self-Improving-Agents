# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci
import math


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    try:
        tasks = lock["tasks"]
        expected_ids = set(tasks)
    except (KeyError, TypeError) as exc:
        raise EvidenceError("Khóa bằng chứng thiếu tasks") from exc

    for branch_name, rows, version, config_hash in (
        ("base", base, "v0", lock.get("base_hash")),
        ("cand", cand, "v1", lock.get("cand_hash")),
    ):
        if not isinstance(rows, list):
            raise EvidenceError("Nhánh bằng chứng không hợp lệ")
        ids = []
        for row in rows:
            try:
                trace = TraceRow.from_dict(row)
            except (TypeError, ValueError, KeyError) as exc:
                raise EvidenceError("Trace không đúng hợp đồng") from exc
            ids.append(trace.task_id)
            if trace.split != "val" or trace.version != version:
                raise EvidenceError("Sai split hoặc version")
            if trace.config_hash != config_hash:
                raise EvidenceError("Config hash không khớp khóa")
            task = tasks.get(trace.task_id)
            if task is None:
                raise EvidenceError("Tác vụ ngoài khóa")
            if trace.task_hash != task["sha256"] or trace.family != task["family"] or trace.protected != task["protected"]:
                raise EvidenceError("Metadata tác vụ không khớp khóa")
            if trace.evaluator_hash != lock.get("evaluator_hash") or trace.budget_hash != lock.get("budget_hash"):
                raise EvidenceError("Hash evaluator hoặc budget không khớp")
            if trace.lock_hash != lock.get("lock_hash"):
                raise EvidenceError("Lock hash không khớp")
            usage = trace.usage
            call_ids = usage.get("call_ids")
            if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                    or len(set(call_ids)) != len(call_ids)):
                raise EvidenceError("call_ids không hợp lệ")
        if len(ids) != len(set(ids)) or set(ids) != expected_ids:
            raise EvidenceError("Tập task_id bị thiếu, trùng hoặc thừa")

    if len(base) != len(cand):
        raise EvidenceError("Hai nhánh có số tác vụ khác nhau")
    common_fields = ("mode", "model", "seed", "run_id")
    first = base[0] if base else None
    if first is None:
        raise EvidenceError("Trace trống")
    signature = tuple(first.get(field) for field in common_fields)
    for row in base + cand:
        if tuple(row.get(field) for field in common_fields) != signature:
            raise EvidenceError("Mode, model, seed hoặc run_id không đồng nhất")

    sorted_ids = sorted(expected_ids)
    pair_map = {}
    for row in base + cand:
        pair_map.setdefault(row["task_id"], []).append((row["version"], row["pair_order"]))
    for i, task_id in enumerate(sorted_ids):
        pairs = pair_map[task_id]
        orders = [order for _, order in pairs]
        if len(pairs) != 2 or sorted(orders) != [2 * i, 2 * i + 1]:
            raise EvidenceError("Thứ tự ghép cặp sai")
        version_to_order = {version: order for version, order in pairs}
        if i % 2 == 0:
            expected = {"v0": 2 * i, "v1": 2 * i + 1}
        else:
            expected = {"v1": 2 * i, "v0": 2 * i + 1}
        if version_to_order != expected:
            raise EvidenceError("Thứ tự ghép cặp sai")


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    base_by_id = {row["task_id"]: row for row in base}
    cand_by_id = {row["task_id"]: row for row in cand}
    table = {"n11": 0, "b": 0, "c": 0, "n00": 0, "c_protected": 0, "flips": []}
    for task_id in sorted(base_by_id):
        if task_id not in cand_by_id:
            continue
        old = base_by_id[task_id]["passed"]
        new = cand_by_id[task_id]["passed"]
        family = cand_by_id[task_id].get("family", base_by_id[task_id].get("family", ""))
        is_protected = task_id in protected
        if old and new:
            table["n11"] += 1
        elif not old and new:
            table["b"] += 1
            table["flips"].append({"task_id": task_id, "family": family, "direction": "b", "protected": is_protected})
        elif old and not new:
            table["c"] += 1
            if is_protected:
                table["c_protected"] += 1
            table["flips"].append({"task_id": task_id, "family": family, "direction": "c", "protected": is_protected})
        else:
            table["n00"] += 1
    return table


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if type(b) is not int or type(c) is not int or b < 0 or c < 0:
        raise ValueError("Giá trị McNemar không hợp lệ")
    m = b + c
    if m == 0:
        return 1.0
    lower = sum(math.comb(m, i) for i in range(min(b, c) + 1)) / (2 ** m)
    return min(1.0, 2 * lower)


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    reasons = []
    gain = stats.get("delta_pp")
    if gain is None or gain < prereg["min_net_gain"]:
        reasons.append(f"Gain ròng {gain} pp thấp hơn ngưỡng {prereg['min_net_gain']} pp")
    if stats.get("c", 0) > prereg["max_broken"]:
        reasons.append(f"Số bài bị hỏng c={stats['c']} vượt ngưỡng {prereg['max_broken']}")
    if stats.get("c_protected", 0) > prereg["max_protected_broken"]:
        reasons.append(f"Số bài protected bị hỏng c_protected={stats['c_protected']} vượt ngưỡng")
    if stats.get("critical", 0) > prereg["max_critical"]:
        reasons.append(f"Số bài critical={stats['critical']} vượt ngưỡng")
    if stats.get("token_increase_pct", 0) > prereg["max_token_increase_pct"]:
        reasons.append(f"Tăng token {stats['token_increase_pct']}% vượt ngưỡng {prereg['max_token_increase_pct']}%")
    if prereg["require_significance"] and stats.get("p_value", 1) >= prereg["alpha"]:
        reasons.append(f"Chưa đạt ý nghĩa thống kê p={stats['p_value']} với alpha={prereg['alpha']}")
    if reasons:
        return "REJECT", reasons
    return "ACCEPT", []
