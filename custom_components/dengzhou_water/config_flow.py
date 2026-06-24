"""邓州水务配置流程"""
import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, OptionsFlow, ConfigEntry
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import selector

from .api import DengzhouWaterAPI, DengzhouWaterAPIError
from .const import (
    CONF_ACCESS_TOKEN,
    CONF_NICKNAME,
    CONF_HEADIMGURL,
    CONF_CUST_ID,
    CONF_DWBH,
    CONF_DW_MCH,
    CONF_DZH,
    CONF_OLD_NO,
    CONF_SCAN_INTERVAL,
    CONF_SCAN_INTERVAL_UNIT,
    CONF_GENERAL_ERROR,
    STEP_USER,
    STEP_QR_LOGIN,
    STEP_SELECT_METER,
    STEP_RECONFIGURE_QR,
    STEP_RECONFIGURE_SELECT_METER,
    LOGIN_WECHAT,
    ERROR_CANNOT_CONNECT,
    ERROR_QR_NOT_SCANNED,
    ERROR_UNKNOWN,
    ERROR_NO_METERS,
)
from .wechat_auth import async_start_scan_login, async_check_scan_status

_LOGGER = logging.getLogger(__name__)

QR_REFRESH_INTERVAL = 120


class DengzhouWaterConfigFlow(ConfigFlow, domain="dengzhou_water"):

    VERSION = 1

    def __init__(self):
        super().__init__()
        self._scan_session = None
        self._access_token = None
        self._nickname = None
        self._headimgurl = None
        self._login_type = LOGIN_WECHAT
        self._qr_created_at = None
        self._user_list = None

    @staticmethod
    @callback
    def async_get_options_flow(entry):
        return DengzhouWaterOptionsFlow(entry)

    async def async_step_user(self, user_input: dict[str, Any] = None) -> FlowResult:
        return await self._show_qr_form()

    async def _show_qr_form(self, errors: dict = None, force_refresh: bool = False) -> FlowResult:
        import time

        should_refresh = force_refresh
        if self._scan_session and self._qr_created_at:
            elapsed = time.time() - self._qr_created_at
            if elapsed > QR_REFRESH_INTERVAL:
                should_refresh = True

        if should_refresh or not self._scan_session:
            try:
                self._scan_session = await async_start_scan_login()
                self._qr_created_at = time.time()
            except Exception as e:
                _LOGGER.error(f"二维码获取失败: {e}")
                return self.async_show_form(
                    step_id=STEP_QR_LOGIN,
                    data_schema=vol.Schema({}),
                    errors=errors or {CONF_GENERAL_ERROR: ERROR_CANNOT_CONNECT},
                    description_placeholders={
                        "description": "二维码获取失败，请重试。",
                    },
                )

        scan_url = self._scan_session.scan_url
        qrcode_uri = self._scan_session.qrcode_data_uri

        if qrcode_uri:
            description_html = (
                f"<p>请使用微信扫描下方二维码登录邓州水务</p>"
                f"<p><img src=\"{qrcode_uri}\" style=\"width:200px;height:200px;\" alt=\"微信二维码\"/></p>"
                f"<p style=\"margin-top:8px;font-size:12px;color:#666;\">"
                f"扫码登录成功后请点击提交按钮</p>"
            )
        else:
            description_html = (
                f"<p>请使用微信扫描下方二维码登录邓州水务</p>"
                f"<p><a href=\"{scan_url}\" target=\"_blank\">{scan_url}</a></p>"
                f"<p style=\"margin-top:8px;font-size:12px;color:#666;\">"
                f"打开上方链接后，使用微信扫描页面中的二维码</p>"
            )

        return self.async_show_form(
            step_id=STEP_QR_LOGIN,
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={
                "description": description_html,
            },
        )

    async def async_step_qr_login(self, user_input: dict[str, Any] = None) -> FlowResult:
        if user_input is None:
            return await self._show_qr_form()

        errors = {}
        try:
            result = await async_check_scan_status(self._scan_session)
            if result.success and result.token:
                self._access_token = result.token
                self._nickname = result.nickname
                self._headimgurl = result.headimgurl
                await self.async_set_unique_id(result.token[:16])
                self._abort_if_unique_id_configured()
                return await self.async_step_select_meter()
            else:
                errors[CONF_GENERAL_ERROR] = ERROR_QR_NOT_SCANNED
        except Exception as e:
            _LOGGER.exception(f"扫码验证异常: {e}")
            errors[CONF_GENERAL_ERROR] = ERROR_UNKNOWN

        return await self._show_qr_form(errors=errors)

    async def async_step_select_meter(self, user_input: dict[str, Any] = None) -> FlowResult:
        errors = {}

        if not self._access_token:
            return self.async_show_form(step_id=STEP_USER, errors={CONF_GENERAL_ERROR: "missing_token"})

        api = DengzhouWaterAPI(self._access_token)

        try:
            user_list = await api.get_user_list()
            if not user_list:
                errors[CONF_GENERAL_ERROR] = ERROR_NO_METERS
                return self.async_show_form(step_id=STEP_QR_LOGIN, errors=errors)
        except DengzhouWaterAPIError as e:
            _LOGGER.error(f"获取用户列表失败: {e}")
            errors[CONF_GENERAL_ERROR] = ERROR_CANNOT_CONNECT
            return await self._show_qr_form(errors=errors)

        self._user_list = user_list
        meter_options = {"__all__": f"全部账户（共{len(user_list)}个）"}
        for user in user_list:
            cust_id = user.get("custId", "")
            dw_mch = user.get("dwMch", "未知")
            dzh = user.get("dzh", "未知地址")
            meter_options[cust_id] = f"{dw_mch} - {dzh}"

        if user_input is not None:
            selected = user_input.get(CONF_CUST_ID)
            interval_days = user_input.get(CONF_SCAN_INTERVAL, 7)

            if not 1 <= int(interval_days) <= 365:
                errors[CONF_SCAN_INTERVAL] = "请输入1-365"
            elif selected:
                if selected == "__all__":
                    selected_users = [
                        {
                            CONF_CUST_ID: u["custId"],
                            CONF_DWBH: u.get("dwbh", ""),
                            CONF_DW_MCH: u.get("dwMch", ""),
                            CONF_DZH: u.get("dzh", ""),
                            CONF_OLD_NO: u.get("oldNo", ""),
                        }
                        for u in user_list
                    ]
                    title = f"邓州水务（{len(selected_users)}个账户）"
                else:
                    user = next((u for u in user_list if u.get("custId") == selected), None)
                    if user:
                        selected_users = [{
                            CONF_CUST_ID: user["custId"],
                            CONF_DWBH: user.get("dwbh", ""),
                            CONF_DW_MCH: user.get("dwMch", ""),
                            CONF_DZH: user.get("dzh", ""),
                            CONF_OLD_NO: user.get("oldNo", ""),
                        }]
                        title = f"邓州水务 - {user.get('dwMch', selected)}"
                    else:
                        selected_users = []

                return self.async_create_entry(
                    title=title,
                    data={
                        CONF_ACCESS_TOKEN: self._access_token,
                        CONF_NICKNAME: self._nickname or "",
                        CONF_HEADIMGURL: self._headimgurl or "",
                        "users": selected_users,
                        CONF_SCAN_INTERVAL: int(interval_days),
                        CONF_SCAN_INTERVAL_UNIT: "day",
                    },
                )

        data_schema = vol.Schema({
            vol.Required(CONF_CUST_ID, default="__all__"): vol.In(meter_options),
            vol.Required(CONF_SCAN_INTERVAL, default=7): selector({"number": {"min": 1, "max": 365, "mode": "box"}}),
        })

        return self.async_show_form(
            step_id=STEP_SELECT_METER,
            data_schema=data_schema,
            errors=errors,
            description_placeholders={"day": "7"},
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] = None) -> FlowResult:
        return await self._show_reconfigure_qr_form()

    async def _show_reconfigure_qr_form(self, errors: dict = None, force_refresh: bool = False) -> FlowResult:
        import time

        should_refresh = force_refresh
        if self._scan_session and self._qr_created_at:
            elapsed = time.time() - self._qr_created_at
            if elapsed > QR_REFRESH_INTERVAL:
                should_refresh = True

        if should_refresh or not self._scan_session:
            try:
                self._scan_session = await async_start_scan_login()
                self._qr_created_at = time.time()
            except Exception as e:
                _LOGGER.error(f"二维码获取失败: {e}")
                return self.async_show_form(
                    step_id=STEP_RECONFIGURE_QR,
                    data_schema=vol.Schema({}),
                    errors=errors or {CONF_GENERAL_ERROR: ERROR_CANNOT_CONNECT},
                    description_placeholders={
                        "description": "二维码获取失败，请重试。",
                    },
                )

        scan_url = self._scan_session.scan_url
        qrcode_uri = self._scan_session.qrcode_data_uri

        if qrcode_uri:
            description_html = (
                f"<p>请使用微信扫描下方二维码重新登录邓州水务</p>"
                f"<p><img src=\"{qrcode_uri}\" style=\"width:200px;height:200px;\" alt=\"微信二维码\"/></p>"
                f"<p style=\"margin-top:8px;font-size:12px;color:#666;\">"
                f"扫码登录成功后请点击提交按钮</p>"
            )
        else:
            description_html = (
                f"<p>请使用微信扫描下方二维码重新登录邓州水务</p>"
                f"<p><a href=\"{scan_url}\" target=\"_blank\">{scan_url}</a></p>"
                f"<p style=\"margin-top:8px;font-size:12px;color:#666;\">"
                f"打开上方链接后，使用微信扫描页面中的二维码</p>"
            )

        return self.async_show_form(
            step_id=STEP_RECONFIGURE_QR,
            data_schema=vol.Schema({}),
            errors=errors,
            description_placeholders={
                "description": description_html,
            },
        )

    async def async_step_reconfigure_qr(self, user_input: dict[str, Any] = None) -> FlowResult:
        if user_input is None:
            return await self._show_reconfigure_qr_form()

        errors = {}
        try:
            result = await async_check_scan_status(self._scan_session)
            if result.success and result.token:
                self._access_token = result.token
                self._nickname = result.nickname
                self._headimgurl = result.headimgurl
                return await self.async_step_reconfigure_select_meter()
            else:
                errors[CONF_GENERAL_ERROR] = ERROR_QR_NOT_SCANNED
        except Exception as e:
            _LOGGER.exception(f"扫码验证异常: {e}")
            errors[CONF_GENERAL_ERROR] = ERROR_UNKNOWN

        return await self._show_reconfigure_qr_form(errors=errors)

    async def async_step_reconfigure_select_meter(self, user_input: dict[str, Any] = None) -> FlowResult:
        reconfigure_entry = self._get_reconfigure_entry()
        errors = {}

        if not self._access_token:
            return self.async_abort(reason="missing_token")

        api = DengzhouWaterAPI(self._access_token)

        try:
            user_list = await api.get_user_list()
            if not user_list:
                errors[CONF_GENERAL_ERROR] = ERROR_NO_METERS
                return self.async_show_form(step_id=STEP_RECONFIGURE_QR, errors=errors)
        except DengzhouWaterAPIError as e:
            _LOGGER.error(f"获取用户列表失败: {e}")
            errors[CONF_GENERAL_ERROR] = ERROR_CANNOT_CONNECT
            return await self._show_reconfigure_qr_form(errors=errors)

        self._user_list = user_list
        meter_options = {"__all__": f"全部账户（共{len(user_list)}个）"}
        for user in user_list:
            cust_id = user.get("custId", "")
            dw_mch = user.get("dwMch", "未知")
            dzh = user.get("dzh", "未知地址")
            meter_options[cust_id] = f"{dw_mch} - {dzh}"

        if user_input is not None:
            selected = user_input.get(CONF_CUST_ID)
            interval_days = user_input.get(CONF_SCAN_INTERVAL, 7)

            if not 1 <= int(interval_days) <= 365:
                errors[CONF_SCAN_INTERVAL] = "请输入1-365"
            elif selected:
                if selected == "__all__":
                    selected_users = [
                        {
                            CONF_CUST_ID: u["custId"],
                            CONF_DWBH: u.get("dwbh", ""),
                            CONF_DW_MCH: u.get("dwMch", ""),
                            CONF_DZH: u.get("dzh", ""),
                            CONF_OLD_NO: u.get("oldNo", ""),
                        }
                        for u in user_list
                    ]
                    title = f"邓州水务（{len(selected_users)}个账户）"
                else:
                    user = next((u for u in user_list if u.get("custId") == selected), None)
                    if user:
                        selected_users = [{
                            CONF_CUST_ID: user["custId"],
                            CONF_DWBH: user.get("dwbh", ""),
                            CONF_DW_MCH: user.get("dwMch", ""),
                            CONF_DZH: user.get("dzh", ""),
                            CONF_OLD_NO: user.get("oldNo", ""),
                        }]
                        title = f"邓州水务 - {user.get('dwMch', selected)}"
                    else:
                        selected_users = []

                final_data = {
                    CONF_ACCESS_TOKEN: self._access_token,
                    CONF_NICKNAME: self._nickname or "",
                    CONF_HEADIMGURL: self._headimgurl or "",
                    "users": selected_users,
                    CONF_SCAN_INTERVAL: int(interval_days),
                    CONF_SCAN_INTERVAL_UNIT: "day",
                }
                return self.async_update_reload_and_abort(
                    reconfigure_entry,
                    data_updates=final_data,
                    title=title,
                )

        current_users = reconfigure_entry.data.get("users", [])
        current_day = reconfigure_entry.data.get(CONF_SCAN_INTERVAL, 7)
        if isinstance(current_users, list) and len(current_users) > 0:
            if len(current_users) == len(user_list):
                current_selection = "__all__"
            else:
                current_selection = current_users[0].get(CONF_CUST_ID, "__all__")
        else:
            current_selection = "__all__"

        data_schema = vol.Schema({
            vol.Required(CONF_CUST_ID, default=current_selection): vol.In(meter_options),
            vol.Required(CONF_SCAN_INTERVAL, default=current_day): selector({"number": {"min": 1, "max": 365, "mode": "box"}}),
        })

        return self.async_show_form(
            step_id=STEP_RECONFIGURE_SELECT_METER,
            data_schema=data_schema,
            errors=errors,
            description_placeholders={"day": str(current_day)},
        )


class DengzhouWaterOptionsFlow(OptionsFlow):
    def __init__(self, entry: ConfigEntry):
        self.entry = entry

    async def async_step_init(self, user_input: dict[str, Any] = None) -> FlowResult:
        errors = {}

        if user_input is not None:
            interval_days = user_input.get(CONF_SCAN_INTERVAL, 7)
            if not 1 <= int(interval_days) <= 365:
                errors[CONF_SCAN_INTERVAL] = "请输入1-365"
            else:
                user_input[CONF_SCAN_INTERVAL_UNIT] = "day"
                return self.async_create_entry(title="", data=user_input)

        current_day = self.entry.options.get(
            CONF_SCAN_INTERVAL,
            self.entry.data.get(CONF_SCAN_INTERVAL, 7)
        )

        data_schema = vol.Schema({
            vol.Required(CONF_SCAN_INTERVAL, default=current_day): selector({"number": {"min": 1, "max": 365, "mode": "box"}}),
        })

        return self.async_show_form(
            step_id="init",
            data_schema=data_schema,
            errors=errors,
            description_placeholders={"day": str(current_day)},
        )
