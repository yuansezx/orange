from datetime import UTC, datetime

from pydantic import model_validator

from app.collaboration.domain.group_relation_request.enums import (
    GroupRelationRequestDirectionEnum,
    GroupRelationRequestStatusEnum,
)
from app.collaboration.domain.group_relation_request.exceptions import (
    InvalidGroupRelationRequestException,
    InvalidGroupRelationRequestStateException,
)
from app.collaboration.domain.shared.enums import GroupRelationRoleEnum
from app.collaboration.domain.shared.value_objects import (
    GroupId,
    GroupRelationRequestId,
)
from app.contracts.iam import UserId
from app.core.domain.entities import AuditableEntity


def _now() -> datetime:
    return datetime.now(UTC)


class GroupRelationRequest(AuditableEntity[UserId]):
    """参与关系请求（邀请 / 申请）。

    没有多级审批，一步决策；生命周期：

        pending ──accept──▶ accepted
           │ ├─reject────▶ rejected
           │ ├─cancel────▶ cancelled ──delete──▶ (软删)
           │ ├─invalidate▶ invalidated
           │ └─return────▶ returned ──resubmit──▶ pending

    - `returned`（要求发起侧修改材料）是**非终态**，可改材料后重提；
    - 同一组对允许**多个活跃请求**；一个通过后，其余活跃请求置为 `invalidated`；
    - 已有参与关系时不能再发起请求；审批时若关系已存在，本次审批置为 `invalidated`；
    - 审批完成后不可撤销、不可删除；要反悔的是它产生的 `group_relation` 边；
    - 删除只用于清理已撤销（`cancelled`）的请求，终态请求保留为历史。

    `created_by` 即发起人（不再单独存 requested_by）；`returned_*` 记录最近一次退回，
    `invalid_reason` 记录失效原因，`resolved_*` 记录终态决策。
    """

    id: GroupRelationRequestId
    source_group_id: GroupId
    target_group_id: GroupId
    direction: GroupRelationRequestDirectionEnum
    proposed_role: GroupRelationRoleEnum
    description: str | None = None
    status: GroupRelationRequestStatusEnum = GroupRelationRequestStatusEnum.PENDING
    # 发起者同时具备审批侧 authority 时发起即通过；与人工审批区分
    auto_approved: bool = False
    # 最近一次退回修改（非终态）；重提后保留作为「上次退回」展示，不参与状态判断
    return_reason: str | None = None
    returned_at: datetime | None = None
    returned_by: UserId | None = None
    # invalidated 的原因（如同组对另一请求已通过 / 关系已存在）
    invalid_reason: str | None = None
    # 终态决策（accepted / rejected / cancelled / invalidated）
    resolved_at: datetime | None = None
    resolved_by: UserId | None = None

    @model_validator(mode='after')
    def _check_not_self(self):
        if self.source_group_id == self.target_group_id:
            raise InvalidGroupRelationRequestException('请求的 source 与 target 不能相同')
        return self

    @classmethod
    def create(cls, *, source_group_id: GroupId, target_group_id: GroupId,
               direction: GroupRelationRequestDirectionEnum,
               proposed_role: GroupRelationRoleEnum, created_by: UserId,
               description: str | None = None) -> 'GroupRelationRequest':
        return cls(
            id=GroupRelationRequestId.new(),
            source_group_id=source_group_id,
            target_group_id=target_group_id,
            direction=direction,
            proposed_role=proposed_role,
            description=description,
            status=GroupRelationRequestStatusEnum.PENDING,
            created_by=created_by,
            created_at=_now(),
        )

    @property
    def is_pending(self) -> bool:
        return self.status is GroupRelationRequestStatusEnum.PENDING

    @property
    def is_active(self) -> bool:
        """未审批完成（pending / returned）——同一组对只能有一条。"""
        return self.status in (
            GroupRelationRequestStatusEnum.PENDING,
            GroupRelationRequestStatusEnum.RETURNED,
        )

    @property
    def is_terminal(self) -> bool:
        return not self.is_active

    def change_material(self, *, description: str | None,
                        proposed_role: GroupRelationRoleEnum,
                        operator_id: UserId) -> None:
        """发起侧修改材料（说明 / 申请角色）；pending / returned 可改。"""
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING,
                            GroupRelationRequestStatusEnum.RETURNED)
        self.description = description
        self.proposed_role = proposed_role
        self._stamp(operator_id)

    def return_for_changes(self, reason: str, operator_id: UserId) -> None:
        """审批侧退回修改：非终态，等发起侧修改后 `resubmit` 回到 pending。"""
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING)
        reason = reason.strip()
        if not reason:
            raise InvalidGroupRelationRequestException('退回修改必须填写原因')
        self.status = GroupRelationRequestStatusEnum.RETURNED
        self.return_reason = reason
        self.returned_at = _now()
        self.returned_by = operator_id
        self._stamp(operator_id)

    def resubmit(self, operator_id: UserId) -> None:
        """退回后重新提交：回到 pending，等待审批侧再次处理；计时从本次提交重新开始。"""
        self._ensure_status(GroupRelationRequestStatusEnum.RETURNED)
        self.status = GroupRelationRequestStatusEnum.PENDING
        self._stamp(operator_id)

    def accept(self, granted_role: GroupRelationRoleEnum, operator_id: UserId) -> None:
        """通过：`granted_role` 是审批侧最终确定的授予角色（可不同于 proposed）。"""
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING)
        self.proposed_role = granted_role
        self._resolve(GroupRelationRequestStatusEnum.ACCEPTED, operator_id)

    def auto_accept(self, operator_id: UserId) -> None:
        """发起即通过：发起者同时具备审批侧 authority，保留请求记录。

        `resolved_by` 记发起人；`auto_approved` 标记区别于人工审批。
        """
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING)
        self.auto_approved = True
        self._resolve(GroupRelationRequestStatusEnum.ACCEPTED, operator_id)

    def reject(self, operator_id: UserId) -> None:
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING)
        self._resolve(GroupRelationRequestStatusEnum.REJECTED, operator_id)

    def cancel(self, operator_id: UserId) -> None:
        """发起侧撤回：审批完成前（pending / returned）可撤销。"""
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING,
                            GroupRelationRequestStatusEnum.RETURNED)
        self._resolve(GroupRelationRequestStatusEnum.CANCELLED, operator_id)

    def invalidate(self, reason: str | None, operator_id: UserId | None) -> None:
        """失效：同组对另一请求已通过 / 关系已存在，本次审批不再可用。"""
        self._ensure_status(GroupRelationRequestStatusEnum.PENDING,
                            GroupRelationRequestStatusEnum.RETURNED)
        self.status = GroupRelationRequestStatusEnum.INVALIDATED
        self.invalid_reason = reason
        self.resolved_at = _now()
        self.resolved_by = operator_id
        self._stamp(operator_id)

    def delete(self, operator_id: UserId) -> None:
        """软删：只允许清理已撤销的请求；终态请求（accepted/rejected/invalidated）保留历史。"""
        self._ensure_status(GroupRelationRequestStatusEnum.CANCELLED)
        self.deleted_at = _now()
        self.deleted_by = operator_id
        self._stamp(operator_id)

    def _ensure_status(self, *allowed: GroupRelationRequestStatusEnum) -> None:
        if self.status not in allowed:
            raise InvalidGroupRelationRequestStateException(
                f'当前状态 {self.status.value} 不允许该操作')

    def _resolve(self, status: GroupRelationRequestStatusEnum,
                 operator_id: UserId | None) -> None:
        self.status = status
        self.resolved_at = _now()
        self.resolved_by = operator_id
        self._stamp(operator_id)

    def _stamp(self, operator_id: UserId | None) -> None:
        self.updated_by = operator_id
        self.updated_at = _now()
