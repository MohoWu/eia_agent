from ast import Set
from pydantic import BaseModel, Field
from typing import Set, Literal, List


class PlanOutput(BaseModel):
    next_agent: Literal["interviewer", "drafter", "none"] = Field(
        description="下一个要执行的agent"
    )
    reason_for_next_agent: str = Field(description="为什么选择下一个要执行的agent")
    section_in_focus: str = Field(description="目前要focus的section")
    reason_for_section_in_focus: str = Field(
        description="为什么选择当前章节作为聚焦章节"
    )
    # response: str = Field(
    #     description="如果next_agent为none，则需要写一个针对用户上一个信息的回复"
    # )
    user_feedback: str = Field(description="用户对当前章节草稿的反馈")
    # section_status: Literal["not_started", "interviewing", "drafting", "completed"] = (
    #     Field(description="当前章节状态")
    # )
    # reason_for_section_status: str = Field(description="为什么选择当前章节的状态")


class InterviewOutput(BaseModel):
    # response: str = Field(description="对话的回复")
    gathered_facts: List[str] = Field(
        description="通过与报告编写者的对话，收集到的与职位相关的信息",
    )
    is_ready_to_draft: bool = Field(
        description="根据已收集的事实和历史对话,对比章节指南，判断是否所有指南要求都已被具体事实满足。如果所有指南要求都已被具体事实满足，将'is_ready_to_draft'设置为True。"
    )
    reason_for_is_ready_to_draft: str = Field(
        description="为什么所有指南要求都已被具体事实满足。"
    )
    reason_for_not_ready_to_draft: str = Field(
        description="为什么所有指南要求都未被具体事实满足。"
    )


class DrafterOutput(BaseModel):
    section_draft: str = Field(description="报告的草稿")
    # response: str = Field(description="对话的回复")


class PlannerValidation(BaseModel):
    changing_section_allowed: bool = Field(description="是否允许更改section_in_focus。")
    reason_for_changing_section_allowed: str = Field(
        description="为什么允许或不允许更改section_in_focus。"
    )
