"""用户目录防腐适配器：iam 批量用户引用 → collaboration 应用层 DTO。"""
from app.collaboration.application.common.dto import UserRefOut
from app.collaboration.application.common.ports import UserDirectoryPort
from app.contracts.iam import UserId
from app.iam.interface.python import (
    get_super_admin_id as iam_get_super_admin_id,
    get_user_refs as iam_get_user_refs,
)


class UserDirectoryAdapter(UserDirectoryPort):

    async def get_super_admin_id(self) -> UserId | None:
        user_id = await iam_get_super_admin_id()
        return UserId(user_id) if user_id is not None else None

    async def get_users(self, user_ids: list[UserId]) -> list[UserRefOut]:
        if not user_ids:
            return []
        refs = await iam_get_user_refs([user_id.value for user_id in user_ids])
        return [
            UserRefOut(
                id=UserId(ref.id),
                username=ref.username,
                nickname=ref.nickname,
                avatar_url=ref.avatar_url,
            )
            for ref in refs
        ]
