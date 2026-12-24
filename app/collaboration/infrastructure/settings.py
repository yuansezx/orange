"""collaboration 模块配置（分节 YAML 的 `collaboration` 段）。"""
from pydantic import BaseModel, Field
from pydantic_settings import (
    PydanticBaseSettingsSource,
    SettingsConfigDict,
    YamlConfigSettingsSource,
)
from pydantic_settings.sources import InitSettingsSource

from app.core.infrastructure.settings import AppBaseSettings


class _OptionalYamlConfigSettingsSource(YamlConfigSettingsSource):
    """容忍缺少 `collaboration:` 段的 YAML 源；缺失时按空数据（默认值）处理。"""

    def __init__(self, settings_cls):
        try:
            super().__init__(settings_cls)
        except KeyError:
            self.yaml_file_path = settings_cls.model_config.get('yaml_file')
            self.yaml_file_encoding = settings_cls.model_config.get('yaml_file_encoding')
            self.yaml_config_section = settings_cls.model_config.get(
                'yaml_config_section')
            self.yaml_data = {}
            InitSettingsSource.__init__(self, settings_cls, {})


class GroupAuthzConfig(BaseModel):
    """组授权引擎：引用 core.authz 的哪条命名连接。"""
    connection: str = 'default'
    # 单次引擎调用超时（秒）；fail-closed，超时即报错
    timeout_seconds: float = 5.0


class CollaborationSettings(AppBaseSettings):
    model_config = SettingsConfigDict(
        yaml_file=['config_dev.yaml', 'config.yaml', 'config_prod.yaml'],
        yaml_config_section='collaboration',
        yaml_file_encoding='utf-8',
        env_file='.env',
        env_file_encoding='utf-8',
        extra='ignore'
    )

    group_authz: GroupAuthzConfig = Field(default_factory=GroupAuthzConfig)

    @classmethod
    def settings_customise_sources(
            cls,
            settings_cls,
            init_settings: PydanticBaseSettingsSource,
            env_settings: PydanticBaseSettingsSource,
            dotenv_settings: PydanticBaseSettingsSource,
            file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        yaml_settings = _OptionalYamlConfigSettingsSource(settings_cls)
        return init_settings, env_settings, dotenv_settings, yaml_settings, file_secret_settings


COLLABORATION_SETTINGS = CollaborationSettings()
