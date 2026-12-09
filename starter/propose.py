from pathlib import Path
import json
import shutil
import difflib

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    config_dir = Path(config_dir)
    cards = []
    limit = max(0, min(3, max_cards))
    for cluster in clusters[:limit]:
        if not isinstance(cluster, dict) or cluster.get("split") != "dev":
            raise ValueError("Cụm ngoài split dev")
        events = []
        for evidence in cluster.get("evidence", []) if isinstance(cluster.get("evidence"), list) else []:
            if not isinstance(evidence, dict):
                continue
            event = evidence.get("event")
            if isinstance(event, dict):
                summary = {key: event[key] for key in ("suite", "passed", "attempt", "failed_tags") if key in event}
                events.append(summary)
        cards.append({
            "key": cluster.get("key"),
            "count": len(cluster.get("task_ids", [])),
            "events": events,
        })

    config = {}
    prompt = config_dir / "system_prompt.md"
    memory = config_dir / "memory.jsonl"
    config["system_prompt.md"] = prompt.read_text(encoding="utf-8")
    config["memory.jsonl"] = memory.read_text(encoding="utf-8")
    skills = config_dir / "skills"
    if skills.is_dir():
        for path in sorted(skills.glob("*.md")):
            config[f"skills/{path.name}"] = path.read_text(encoding="utf-8")

    content = json.dumps({"split": "dev", "cards": cards, "config": config}, ensure_ascii=False)
    return [{"role": "system", "content": "Bạn đang đề xuất một thay đổi an toàn cho cấu hình agent."},
            {"role": "user", "content": content}]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir, out_dir = Path(base_dir), Path(out_dir)
    if out_dir.exists():
        raise ValueError("Thư mục ứng viên đã tồn tại")
    if proposal.target_file in ("state.json", "PREREG.json"):
        raise ValueError("Tệp nằm ngoài bề mặt cho phép")
    target = base_dir / proposal.target_file
    if proposal.change_type == "add_skill" and target.exists():
        raise ValueError("Skill đã tồn tại")
    before = target.read_text(encoding="utf-8") if target.is_file() else ""
    if proposal.change_type == "edit_prompt":
        after = proposal.content
    elif proposal.change_type == "add_memory":
        if not proposal.content.strip():
            raise ValueError("Thay đổi memory rỗng")
        after = before + ("" if not before or before.endswith("\n") else "\n") + proposal.content.rstrip() + "\n"
    elif proposal.change_type == "add_skill":
        after = proposal.content
    else:
        raise ValueError("Loại thay đổi không hợp lệ")
    if before == after:
        raise ValueError("Thay đổi rỗng")

    shutil.copytree(base_dir, out_dir)
    candidate_target = out_dir / proposal.target_file
    candidate_target.parent.mkdir(parents=True, exist_ok=True)
    candidate_target.write_text(after, encoding="utf-8", newline="\n")
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
