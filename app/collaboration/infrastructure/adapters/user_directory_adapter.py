"""用户目录防腐适配器：iam 批量用户引用 → collaboration 应用层 DTO。"""
from uuid import UUID

from app.collaboration.application.common.dto import UserRefOut
from app.collaboration.application.common.ports import UserDirectoryPort
from app.iam.interface.python import get_super_admin_id as iam_get_super_admin_id
from app.iam.interface.python import get_user_refs as iam_get_user_refs


class UserDirectoryAdapter(UserDirectoryPort):

    async def get_super_admin_id(self) -> UUID | None:
        return await iam_get_super_admin_id()

    async def get_users(self, user_ids: list[UUID]) -> list[UserRefOut]:
        if not user_ids:
            return []
        refs = await iam_get_user_refs(list(user_ids))
        return [
            UserRefOut(
                id=ref.id,
                username=ref.username,
                nickname=ref.nickname,
                avatar_url=ref.avatar_url,
            )
            for ref in refs
        ]
