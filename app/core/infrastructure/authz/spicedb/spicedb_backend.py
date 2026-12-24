"""授权引擎后端：SpiceDB（gRPC）。

由 core 授权门面调用：`init` 接收该 backend 负责的连接子集（{连接名: 连接参数}），
为每个连接建客户端并做一次 `ReadSchema` 探活（连通性 + 令牌）；`close` 统一释放。

本文件只负责连接；schema / 关系 / 查询语义归 collaboration 的 adapter。
"""
from typing import Any

import grpc
import grpc.aio
from authzed.api.v1 import AsyncClient, ReadSchemaRequest

_clients: dict[str, '_SpiceDBClient'] = {}


class _BearerMixin:
    """给 RPC 加 `authorization: Bearer <preshared key>`。

    gRPC aio 用 `if/elif isinstance` 给拦截器分类，一个类不能同时被归到多种 arity；
    因此按 arity 拆成两个子类，共用这里的元数据拼装。
    """

    def __init__(self, token: str):
        self._token = token

    def _with_token(self, details: grpc.aio.ClientCallDetails) -> grpc.aio.ClientCallDetails:
        metadata = grpc.aio.Metadata(
            *(details.metadata or ()),
            ('authorization', f'Bearer {self._token}'),
        )
        return grpc.aio.ClientCallDetails(
            details.method,
            details.timeout,
            metadata,
            details.credentials,
            details.wait_for_ready,
        )


class _BearerUnaryUnaryInterceptor(
        _BearerMixin, grpc.aio.UnaryUnaryClientInterceptor):
    async def intercept_unary_unary(self, continuation, client_call_details, request):
        return await continuation(self._with_token(client_call_details), request)


class _BearerUnaryStreamInterceptor(
        _BearerMixin, grpc.aio.UnaryStreamClientInterceptor):
    async def intercept_unary_stream(self, continuation, client_call_details, request):
        return await continuation(self._with_token(client_call_details), request)


class _SpiceDBClient(AsyncClient):
    """明文内网连接的 asyncio 客户端（官方 `InsecureClient` 的异步版本）。

    官方只给同步版；这里用 `grpc.aio` + 拦截器实现同样的令牌注入，并持有 channel 以便关闭。
    """

    def __init__(self, target: str, token: str, options: list | None = None):
        channel = grpc.aio.insecure_channel(
            target,
            options,
            interceptors=[
                _BearerUnaryUnaryInterceptor(token),
                _BearerUnaryStreamInterceptor(token),
            ],
        )
        self._channel = channel
        self.init_stubs(channel)

    async def close(self) -> None:
        await self._channel.close()


def _build_client(options: dict) -> _SpiceDBClient:
    endpoint = options.get('endpoint')
    token = options.get('token')
    if not endpoint:
        raise RuntimeError('authz 连接缺少 endpoint')
    if not token:
        raise RuntimeError('authz 连接缺少 token')
    if not options.get('insecure', False):
        raise RuntimeError(f'authz 连接 {endpoint}：暂未实现 TLS 客户端，请显式配置 insecure: true')
    return _SpiceDBClient(endpoint, token, options.get('options'))


async def init(connections: dict[str, dict]) -> dict[str, Any]:
    global _clients
    if _clients:
        raise RuntimeError('spicedb 授权客户端已初始化')
    clients: dict[str, _SpiceDBClient] = {}
    try:
        for name, options in connections.items():
            client = _build_client(options)
            clients[name] = client
            # 探活：令牌错误 / 端点不可达在此 fail-fast；尚未写入 schema 时返回 NOT_FOUND 属正常
            try:
                await client.ReadSchema(ReadSchemaRequest())
            except grpc.aio.AioRpcError as e:
                if e.code() != grpc.StatusCode.NOT_FOUND:
                    raise
    except Exception:
        for client in clients.values():
            await client.close()
        raise
    _clients = clients
    return dict(_clients)


async def close() -> None:
    global _clients
    for client in _clients.values():
        await client.close()
    _clients = {}
