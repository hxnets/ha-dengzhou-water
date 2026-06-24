"""邓州水务 Home Assistant 集成"""
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN

PLATFORMS = ["sensor", "button"]

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hass.data.setdefault(DOMAIN, {})
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        hass.data.get(DOMAIN, {}).pop(f"{entry.entry_id}_coordinator", None)
    return unload_ok


async def async_token_expired_notification(hass: HomeAssistant, entry_id: str) -> None:
    try:
        await hass.services.async_call(
            "persistent_notification",
            "create",
            {
                "title": "⚠️ 邓州水务登录已过期",
                "message": "邓州水务集成的登录令牌已过期，数据将停止更新。\n\n请点击下方按钮重新登录：\n\n[重新配置 →](config/config_entries/config_flow?config_flow=dengzhou_water)\n\n进入「设置 → 设备与服务 → 邓州水务 → 重新配置」，微信扫码登录即可。",
                "notification_id": f"dengzhou_water_token_expired_{entry_id}",
            },
            blocking=True,
        )
        _LOGGER.warning("邓州水务: Token过期通知已发送")
    except Exception as e:
        _LOGGER.warning(f"邓州水务: 发送Token过期通知失败: {e}")

    _LOGGER.warning(
        f"邓州水务登录已过期（配置项ID: {entry_id}），请重新配置"
    )
