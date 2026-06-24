"""邓州水务API客户端"""
import asyncio
import logging

import aiohttp

from .const import BASE_URL, API_TIMEOUT

_LOGGER = logging.getLogger(__name__)

_TOKEN_EXPIRED_CODES = {401, 403}


class DengzhouWaterAPI:

    def __init__(self, access_token: str):
        self.access_token = access_token
        self._headers = {
            "token": access_token,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36",
            "Origin": "http://www.dzszlsyxgs.com:8081",
            "Referer": "http://www.dzszlsyxgs.com:8081/",
        }

    async def _request(self, method: str, path: str, **kwargs) -> dict:
        url = f"{BASE_URL}{path}"
        timeout = aiohttp.ClientTimeout(total=API_TIMEOUT)

        try:
            async with aiohttp.ClientSession(timeout=timeout, connector=aiohttp.TCPConnector(ssl=False)) as session:
                async with session.request(method, url, headers=self._headers, **kwargs) as response:
                    if response.status in _TOKEN_EXPIRED_CODES:
                        raise DengzhouWaterTokenExpiredError(f"HTTP {response.status} - Token已失效")

                    data = await response.json()
                    code = data.get("code", 0)

                    if code != 200:
                        msg = data.get("msg", "API error")
                        _LOGGER.error(f"API error: {msg} (code={code})")
                        raise DengzhouWaterAPIError(msg, code)

                    return data.get("data", {})

        except DengzhouWaterTokenExpiredError:
            raise
        except aiohttp.ClientError as e:
            _LOGGER.error(f"Network error: {e}")
            raise DengzhouWaterAPIError(f"Network error: {e}", -1) from e
        except asyncio.TimeoutError as e:
            _LOGGER.error(f"Request timeout: {e}")
            raise DengzhouWaterAPIError("Request timeout", -2) from e

    async def get_user_list(self) -> list:
        data = await self._request("GET", "/api/User/bdUserList")
        return data if isinstance(data, list) else []

    async def get_balance(self, cust_id: str) -> dict:
        return await self._request("GET", f"/api/Query/balance?custId={cust_id}")


class DengzhouWaterAPIError(Exception):

    def __init__(self, message: str, code: int = -1):
        self.message = message
        self.code = code
        super().__init__(self.message)


class DengzhouWaterTokenExpiredError(DengzhouWaterAPIError):

    def __init__(self, message: str = "Token已过期", code: int = 401):
        super().__init__(message, code)


class DengzhouWaterScanLogin:

    @staticmethod
    async def get_scan_url() -> dict:
        url = f"{BASE_URL}/api/Auth2/GetScanUrl"
        timeout = aiohttp.ClientTimeout(total=API_TIMEOUT)
        headers = {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "http://www.dzszlsyxgs.com:8081",
            "Referer": "http://www.dzszlsyxgs.com:8081/",
        }

        try:
            async with aiohttp.ClientSession(timeout=timeout, connector=aiohttp.TCPConnector(ssl=False)) as session:
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    code = data.get("code", 0)
                    if code != 200:
                        msg = data.get("msg", "获取扫码链接失败")
                        raise DengzhouWaterAPIError(msg, code)
                    return data.get("data", {})
        except aiohttp.ClientError as e:
            raise DengzhouWaterAPIError(f"网络错误: {e}", -1) from e
        except asyncio.TimeoutError as e:
            raise DengzhouWaterAPIError("请求超时", -2) from e

    @staticmethod
    async def check_scan_status(scan_id: str) -> dict:
        url = f"{BASE_URL}/api/Auth2/Check?id={scan_id}"
        timeout = aiohttp.ClientTimeout(total=10)
        headers = {
            "Accept": "application/json, text/plain, */*",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Origin": "http://www.dzszlsyxgs.com:8081",
            "Referer": "http://www.dzszlsyxgs.com:8081/",
        }

        try:
            async with aiohttp.ClientSession(timeout=timeout, connector=aiohttp.TCPConnector(ssl=False)) as session:
                async with session.get(url, headers=headers) as response:
                    data = await response.json()
                    return data
        except Exception:
            return {"code": 0, "data": {"isLogin": False}}
