"""邓州水务按钮平台"""
import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN, CONF_ACCESS_TOKEN, CONF_CUST_ID, CONF_DW_MCH

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities,
):
    users_config = config_entry.data.get("users", [])
    if not users_config:
        return

    buttons = []
    for user_info in users_config:
        cust_id = user_info.get(CONF_CUST_ID)
        dw_mch = user_info.get(CONF_DW_MCH, "未知")
        buttons.append(RefreshWaterDataButton(hass, config_entry, cust_id, dw_mch))

    async_add_entities(buttons)
    _LOGGER.info(f"邓州水务按钮实体已注册: {len(buttons)}个")


class RefreshWaterDataButton(ButtonEntity):
    _attr_has_entity_name = True
    _attr_name = "立即查询"
    _attr_icon = "mdi:refresh"

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry, cust_id: str, dw_mch: str):
        self.hass = hass
        self.config_entry = config_entry
        self.cust_id = cust_id
        self.dw_mch = dw_mch
        self._attr_unique_id = f"{DOMAIN}_{cust_id}_refresh"

    @property
    def device_info(self) -> DeviceInfo:
        return {
            "identifiers": {(DOMAIN, self.cust_id)},
            "name": f"邓州水务 - {self.dw_mch}",
            "manufacturer": "邓州水务",
            "model": "智能水表",
        }

    async def async_press(self) -> None:
        _LOGGER.info("用户触发: 立即查询邓州水务数据（%s）", self.cust_id)

        hass_domain = self.hass.data.get(DOMAIN, {})
        coordinator = hass_domain.get(f"{self.config_entry.entry_id}_coordinator")

        if not coordinator:
            _LOGGER.error("coordinator 未初始化，请稍后重试或重启 Home Assistant")
            return

        await coordinator.async_request_refresh()
        _LOGGER.info("邓州水务数据刷新请求已提交")
