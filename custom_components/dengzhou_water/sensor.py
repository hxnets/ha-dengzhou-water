"""邓州水务传感器"""
import logging
from datetime import timedelta, datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
)
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.helpers.restore_state import RestoreEntity

try:
    from homeassistant.components.sensor import SensorEntity
except ImportError:
    from homeassistant.helpers.entity import Entity as SensorEntity

from .api import DengzhouWaterAPI, DengzhouWaterTokenExpiredError
from .const import (
    DOMAIN,
    CONF_ACCESS_TOKEN,
    CONF_CUST_ID,
    CONF_DWBH,
    CONF_DW_MCH,
    CONF_DZH,
    CONF_SCAN_INTERVAL,
    INTEGRATION_STATUS,
)

_LOGGER = logging.getLogger(__name__)

SENSOR_TYPES = {
    "balance": {
        "name": "账户余额",
        "icon": "mdi:cash",
        "unit": "¥",
        "device_class": "monetary",
        "state_class": "total",
    },
    "breach_penalty": {
        "name": "违约金",
        "icon": "mdi:alert-circle",
        "unit": "¥",
        "device_class": "monetary",
        "state_class": "total",
    },
    "amount": {
        "name": "当前用量",
        "icon": "mdi:water",
        "unit": "m³",
        "device_class": "water",
        "state_class": "total",
    },
    "total_amount": {
        "name": "累计用量",
        "icon": "mdi:water-check",
        "unit": "m³",
        "device_class": "water",
        "state_class": "total_increasing",
    },
    "account_name": {
        "name": "户名",
        "icon": "mdi:account",
        "unit": None,
    },
    "account_address": {
        "name": "用水地址",
        "icon": "mdi:home-map-marker",
        "unit": None,
    },
    "account_no": {
        "name": "户号",
        "icon": "mdi:identifier",
        "unit": None,
    },
    "integration_status": {
        "name": "集成状态",
        "icon": "mdi:heart-pulse",
        "unit": None,
    },
    "last_update_time": {
        "name": "最后更新时间",
        "icon": "mdi:clock-outline",
        "unit": None,
    },
}


def _compute_next_run(interval_days: int) -> datetime:
    """计算下一次更新的时间点（每隔N天）"""
    now = datetime.now()
    return now + timedelta(days=interval_days)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities):
    _unsub = None
    access_token = entry.data[CONF_ACCESS_TOKEN]

    users_config = entry.data.get("users", [])
    if not users_config:
        _LOGGER.error("邓州水务：未找到任何账户配置，请重新配置集成")
        return

    cust_ids = [u[CONF_CUST_ID] for u in users_config]
    _LOGGER.info(f"邓州水务：检测到 {len(cust_ids)} 个账户: {cust_ids}")

    interval_days = entry.options.get(CONF_SCAN_INTERVAL)
    if interval_days is None:
        interval_days = entry.data.get(CONF_SCAN_INTERVAL, 7)
    if interval_days is None:
        interval_days = 7
    interval_days = max(1, min(365, int(interval_days)))

    coordinator = DengzhouWaterDataUpdateCoordinator(hass, entry.entry_id, access_token, users_config, interval_days)

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][f"{entry.entry_id}_coordinator"] = coordinator

    await coordinator.async_config_entry_first_refresh()

    entities = []
    for user_info in users_config:
        cust_id = user_info.get(CONF_CUST_ID)
        dw_mch = user_info.get(CONF_DW_MCH, "未知")
        for sensor_id in SENSOR_TYPES:
            entities.append(
                DengzhouWaterSensor(coordinator, entry, sensor_id, cust_id, dw_mch)
            )

    async_add_entities(entities)

    async def _scheduled_update(now):
        _LOGGER.info(f"邓州水务定时刷新触发（每{interval_days}天）")
        try:
            await coordinator.async_request_refresh()
        except Exception as e:
            _LOGGER.warning(f"邓州水务定时刷新失败: {e}")
        finally:
            nonlocal _unsub
            if _unsub is not None:
                _unsub()
                _unsub = None
            next_run = _compute_next_run(interval_days)
            _LOGGER.info(f"下一次刷新时间: {next_run}")
            _unsub = async_track_point_in_time(hass, _scheduled_update, next_run)

    next_run = _compute_next_run(interval_days)
    _LOGGER.info(f"邓州水务调度: 每{interval_days}天更新一次, 下次触发: {next_run}")
    _unsub = async_track_point_in_time(hass, _scheduled_update, next_run)


class DengzhouWaterDataUpdateCoordinator(DataUpdateCoordinator):

    def __init__(self, hass: HomeAssistant, entry_id: str, access_token: str, users_config: list, interval_days: int = 7):
        self.api = DengzhouWaterAPI(access_token)
        self._entry_id = entry_id
        self.users_config = users_config
        self.interval_days = interval_days
        self._token_expired_notified = False
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(hours=1),
        )

    def _make_user_result(self, cust_id: str) -> dict:
        return {
            "balance": 0,
            "breach_penalty": 0,
            "amount": 0,
            "total_amount": 0,
            "account_name": "未知",
            "account_address": "未知",
            "account_no": "未知",
            "integration_status": "unknown",
            "last_update_time": "未知",
        }

    async def _async_update_data(self) -> dict:
        result = {}
        for user_info in self.users_config:
            cust_id = user_info.get(CONF_CUST_ID)
            result[cust_id] = self._make_user_result(cust_id)
            result[cust_id]["account_name"] = user_info.get(CONF_DW_MCH, "未知")
            result[cust_id]["account_address"] = user_info.get(CONF_DZH, "未知")
            result[cust_id]["account_no"] = user_info.get(CONF_DWBH, "未知")

        token_expired = False

        for user_info in self.users_config:
            cust_id = user_info.get(CONF_CUST_ID)
            try:
                balance_data = await self.api.get_balance(cust_id)
                if balance_data:
                    result[cust_id]["balance"] = float(balance_data.get("balance", 0) or 0)
                    result[cust_id]["breach_penalty"] = float(balance_data.get("breachPenalty", 0) or 0)
                    result[cust_id]["amount"] = float(balance_data.get("amount", 0) or 0)
                    result[cust_id]["total_amount"] = float(balance_data.get("totalAmount", 0) or 0)
                    if balance_data.get("name"):
                        result[cust_id]["account_name"] = balance_data["name"]
                    if balance_data.get("address"):
                        result[cust_id]["account_address"] = balance_data["address"]
                    if balance_data.get("no"):
                        result[cust_id]["account_no"] = balance_data["no"]
                    result[cust_id]["integration_status"] = "normal"
                else:
                    result[cust_id]["integration_status"] = "api_error"
            except DengzhouWaterTokenExpiredError:
                token_expired = True
                result[cust_id]["integration_status"] = "token_expired"
            except Exception as e:
                _LOGGER.error(f"获取余额失败（{cust_id}）: {e}")
                result[cust_id]["integration_status"] = "network_error"

        if token_expired:
            for cust_id in result:
                result[cust_id]["integration_status"] = "token_expired"
            if not self._token_expired_notified:
                self._token_expired_notified = True
                try:
                    from . import async_token_expired_notification
                    await async_token_expired_notification(self.hass, self._entry_id)
                except Exception as e:
                    _LOGGER.error(f"发送Token过期通知失败: {e}")

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for cust_id in result:
            result[cust_id]["last_update_time"] = now_str

        status = result[self.users_config[0][CONF_CUST_ID]]["integration_status"] if self.users_config else "unknown"
        _LOGGER.info(f"邓州水务数据更新完成（{len(self.users_config)}个账户）: 状态={status}")
        return result


class DengzhouWaterSensor(RestoreEntity, CoordinatorEntity, SensorEntity):

    def __init__(self, coordinator: DengzhouWaterDataUpdateCoordinator, entry: ConfigEntry,
                 sensor_id: str, cust_id: str, dw_mch: str):
        super().__init__(coordinator)
        self.coordinator = coordinator
        self.entry = entry
        self.sensor_id = sensor_id
        self.cust_id = cust_id
        self.dw_mch = dw_mch
        self._attr_has_entity_name = True
        self._restored_state = None

        sensor_cfg = SENSOR_TYPES.get(sensor_id, {})
        self._attr_device_class = sensor_cfg.get("device_class")
        self._attr_state_class = sensor_cfg.get("state_class")

    @property
    def unique_id(self) -> str:
        return f"{DOMAIN}_{self.cust_id}_{self.sensor_id}"

    @property
    def name(self) -> str:
        return SENSOR_TYPES[self.sensor_id]["name"]

    @property
    def device_info(self) -> dict:
        return {
            "identifiers": {(DOMAIN, self.cust_id)},
            "name": f"邓州水务 - {self.dw_mch}",
            "manufacturer": "邓州水务",
            "model": "智能水表",
        }

    @property
    def native_value(self):
        if not self.coordinator.data:
            return self._restored_state
        user_data = self.coordinator.data.get(self.cust_id, {})
        value = user_data.get(self.sensor_id)

        if self.sensor_id in ("account_name", "account_address", "account_no", "integration_status", "last_update_time"):
            return str(value) if value is not None else "未知"

        return value

    @property
    def native_unit_of_measurement(self) -> str | None:
        return SENSOR_TYPES[self.sensor_id].get("unit")

    @property
    def icon(self) -> str | None:
        base_icon = SENSOR_TYPES[self.sensor_id].get("icon")
        if self.sensor_id == "integration_status":
            user_data = self.coordinator.data.get(self.cust_id, {}) if self.coordinator.data else {}
            status = user_data.get("integration_status", "unknown")
            if status == "normal":
                return "mdi:check-circle"
            elif status == "token_expired":
                return "mdi:key-alert"
            elif status == "network_error":
                return "mdi:network-off"
            else:
                return "mdi:alert-circle"
        return base_icon

    @property
    def extra_state_attributes(self) -> dict:
        user_data = self.coordinator.data.get(self.cust_id, {}) if self.coordinator.data else {}
        raw_status = user_data.get("integration_status", "unknown")
        attrs = {
            "cust_id": self.cust_id,
            "dw_mch": self.dw_mch,
            "last_update": self.coordinator.last_update_success,
            "integration_status": raw_status,
            "integration_status_cn": INTEGRATION_STATUS.get(raw_status, raw_status),
        }
        if raw_status == "token_expired":
            attrs["操作指引"] = "请在集成配置中重新扫码登录"
        return attrs

    @property
    def available(self) -> bool:
        if not self.coordinator.data:
            return self.coordinator.last_update_success
        return True

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state and last_state.state not in (None, "unknown", "unavailable"):
            try:
                self._restored_state = float(last_state.state)
            except (ValueError, TypeError):
                self._restored_state = last_state.state
        if self.coordinator.data is not None or self._restored_state is not None:
            self.async_write_ha_state()
