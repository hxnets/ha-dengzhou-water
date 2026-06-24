"""邓州水务微信扫码登录模块"""
from __future__ import annotations

import base64
import io
import logging
from dataclasses import dataclass

from .api import DengzhouWaterScanLogin

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class ScanLoginSession:
    scan_id: str
    scan_url: str
    qrcode_data_uri: str = ""


@dataclass(slots=True)
class ScanLoginResult:
    success: bool
    token: str = ""
    nickname: str = ""
    headimgurl: str = ""
    message: str = ""


async def async_start_scan_login() -> ScanLoginSession:
    result = await DengzhouWaterScanLogin.get_scan_url()
    scan_id = result.get("id", "")
    scan_url = result.get("url", "")

    if not scan_id:
        raise RuntimeError("获取扫码链接失败")

    qrcode_data_uri = _generate_qrcode_data_uri(scan_url)

    session = ScanLoginSession(scan_id=scan_id, scan_url=scan_url, qrcode_data_uri=qrcode_data_uri)
    _LOGGER.info(f"邓州水务扫码登录会话已创建: id={scan_id}, qrcode={'ok' if qrcode_data_uri else 'fail'}")
    return session


def _generate_qrcode_data_uri(data: str) -> str:
    """生成二维码并返回 base64 data URI"""
    try:
        import qrcode

        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=8,
            border=2,
        )
        qr.add_data(data)
        qr.make(fit=True)

        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
        return f"data:image/png;base64,{b64}"
    except ImportError:
        _LOGGER.warning("qrcode库未安装，请执行: pip install qrcode[pil]")
        return ""
    except Exception as e:
        _LOGGER.error(f"生成二维码失败: {e}")
        return ""


async def async_check_scan_status(session: ScanLoginSession) -> ScanLoginResult:
    try:
        data = await DengzhouWaterScanLogin.check_scan_status(session.scan_id)
        code = data.get("code", 0)
        login_data = data.get("data", {})

        if code == 200 and login_data.get("isLogin"):
            token = login_data.get("token", "")
            nickname = login_data.get("nickname", "")
            headimgurl = login_data.get("headimgurl", "")
            if token:
                return ScanLoginResult(
                    success=True, token=token,
                    nickname=nickname, headimgurl=headimgurl,
                    message="登录成功"
                )
            return ScanLoginResult(success=False, message="token_failed")

    except Exception as e:
        _LOGGER.warning(f"检查扫码状态异常: {e}")

    return ScanLoginResult(success=False, message="scan_waiting")
