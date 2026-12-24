from app.iam.interface.python.resource.api import register_module_resources
from app.iam.interface.python.resource.schemas import (
    PermissionSurfaceEnum,
    RegisterPermissionReq,
    RegisterResourceReq,
)

__all__ = [
    'PermissionSurfaceEnum',
    'RegisterPermissionReq',
    'RegisterResourceReq',
    'register_module_resources',
]
