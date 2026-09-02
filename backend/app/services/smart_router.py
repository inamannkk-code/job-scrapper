import re
from typing import Any, Dict, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.smart_rule import SmartRule
from app.models.folder import Folder, job_folders
from app.models.tag import Tag, job_tags


class SmartRouterService:
    """
    Evaluates newly scraped or updated jobs against workspace Smart Ingestion Rules
    and applies automated folder assignments, status tags, and categorization.
    """

    @classmethod
    async def evaluate_and_route_job(
        cls,
        db: AsyncSession,
        workspace_id: str,
        job_id: int,
        job_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        result = await db.execute(
            select(SmartRule)
            .where(SmartRule.workspace_id == workspace_id, SmartRule.is_active.is_(True))
            .order_by(SmartRule.priority.asc())
        )
        rules = result.scalars().all()

        applied_actions: List[Dict[str, Any]] = []

        for rule in rules:
            if cls._match_condition_group(rule.condition_group, job_data):
                actions = rule.actions or {}
                await cls._execute_actions(db, job_id, actions)
                applied_actions.append({"rule_id": rule.id, "rule_name": rule.name, "actions": actions})

        return {"matched_rules_count": len(applied_actions), "applied": applied_actions}

    @classmethod
    def _match_condition_group(cls, group: Dict[str, Any], job_data: Dict[str, Any]) -> bool:
        if not group or not isinstance(group, dict):
            return False

        combinator = group.get("combinator", "AND").upper()
        rules = group.get("rules", [])

        if not rules:
            return False

        results = [cls._match_single_rule(r, job_data) for r in rules]

        if combinator == "OR":
            return any(results)
        return all(results)

    @classmethod
    def _match_single_rule(cls, rule: Dict[str, Any], job_data: Dict[str, Any]) -> bool:
        field = rule.get("field", "")
        operator = rule.get("operator", "equals").lower()
        target_val = rule.get("value")

        actual_val = job_data.get(field)
        if actual_val is None and field == "hiring_company":
            actual_val = job_data.get("company", "")

        actual_str = str(actual_val or "").strip().lower()
        target_str = str(target_val or "").strip().lower()

        if operator == "equals":
            return actual_str == target_str

        elif operator == "contains":
            return target_str in actual_str

        elif operator == "not_contains":
            return target_str not in actual_str

        elif operator == "in_list":
            if isinstance(target_val, list):
                target_items = [str(x).strip().lower() for x in target_val]
                return actual_str in target_items
            return False

        elif operator == "greater_than":
            try:
                act_num = float(actual_val) if actual_val is not None else 0.0
                tgt_num = float(target_val) if target_val is not None else 0.0
                return act_num > tgt_num
            except (ValueError, TypeError):
                return False

        elif operator == "matches_regex":
            try:
                return bool(re.search(str(target_val), str(actual_val or ""), re.IGNORECASE))
            except Exception:
                return False

        return False

    @classmethod
    async def _execute_actions(cls, db: AsyncSession, job_id: int, actions: Dict[str, Any]):
        # 1. Status Update
        if "set_status" in actions:
            new_status = actions["set_status"]
            from app.models.job import Job, JobStatus
            job_res = await db.execute(select(Job).where(Job.id == job_id))
            job = job_res.scalar_one_or_none()
            if job and hasattr(JobStatus, new_status):
                job.status = getattr(JobStatus, new_status)

        # 2. Move / Add to Folder
        if "move_to_folder_id" in actions:
            folder_id = actions["move_to_folder_id"]
            if folder_id:
                try:
                    f_id = int(folder_id)
                    # Check if already linked
                    check_q = select(job_folders).where(
                        job_folders.c.job_id == job_id, job_folders.c.folder_id == f_id
                    )
                    res = await db.execute(check_q)
                    if not res.first():
                        await db.execute(job_folders.insert().values(job_id=job_id, folder_id=f_id))
                except Exception:
                    pass

        # 3. Add Tags
        if "add_tags" in actions and isinstance(actions["add_tags"], list):
            for tag_name in actions["add_tags"]:
                t_name = str(tag_name).strip()
                if not t_name:
                    continue
                tag_q = select(Tag).where(Tag.name == t_name)
                tag_res = await db.execute(tag_q)
                tag = tag_res.scalar_one_or_none()
                if not tag:
                    tag = Tag(name=t_name)
                    db.add(tag)
                    await db.flush()

                # Link tag
                tag_link_q = select(job_tags).where(
                    job_tags.c.job_id == job_id, job_tags.c.tag_id == tag.id
                )
                link_res = await db.execute(tag_link_q)
                if not link_res.first():
                    await db.execute(job_tags.insert().values(job_id=job_id, tag_id=tag.id))
