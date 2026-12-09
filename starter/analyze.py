from dataclasses import dataclass
import json
from pathlib import Path


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    file = Path(path)
    rows = []
    with file.open("r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError("JSON trace không hợp lệ") from exc
            if not isinstance(row, dict) or row.get("split") != "dev":
                raise SplitError("Trace không thuộc split dev")
            rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if type(min_size) is not int or min_size < 1:
        raise ValueError("min_size phải là số nguyên dương")

    grouped: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("split") != "dev":
            raise SplitError("Tác vụ không thuộc split dev")
        if row.get("passed") is not False:
            continue
        family = row.get("family")
        failed_tags = row.get("failed_tags")
        if not isinstance(family, str) or not isinstance(failed_tags, list) or not failed_tags:
            continue
        tag = next((item for item in failed_tags if isinstance(item, str)), None)
        if tag is None:
            continue
        key = f"{family}:{tag}"
        item = grouped.setdefault(key, {"task_ids": set(), "evidence": []})
        task_id = row.get("task_id")
        if isinstance(task_id, str):
            item["task_ids"].add(task_id)
        for event in row.get("events", []) if isinstance(row.get("events"), list) else []:
            if isinstance(event, dict) and event.get("suite") is not None:
                item["evidence"].append({
                    "task_id": task_id,
                    "split": "dev",
                    "event": event,
                })

    clusters = []
    for key in sorted(grouped):
        item = grouped[key]
        task_ids = sorted(item["task_ids"])
        evidence = item["evidence"][:]
        if len(task_ids) >= min_size and len(evidence) >= 2:
            clusters.append(Cluster(key=key, task_ids=task_ids, evidence=evidence))
    return clusters
