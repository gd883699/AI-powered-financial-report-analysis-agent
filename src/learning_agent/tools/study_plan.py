from pydantic import BaseModel, Field


class StudyPlanItem(BaseModel):
    day: int
    focus: str
    task: str


class StudyPlan(BaseModel):
    goal: str
    items: list[StudyPlanItem] = Field(default_factory=list)


def create_study_plan(goal: str, days: int = 7) -> StudyPlan:
    if days < 1 or days > 30:
        raise ValueError("days must be between 1 and 30")

    items = [
        StudyPlanItem(
            day=day,
            focus=f"{goal} - 第 {day} 天",
            task="阅读相关笔记，整理 3 个关键概念，并完成 1 个小练习。",
        )
        for day in range(1, days + 1)
    ]
    return StudyPlan(goal=goal, items=items)
