"""邓州水务集成常量"""

DOMAIN = "dengzhou_water"
PLATFORM_NAME = "邓州水务"

BASE_URL = "http://www.dzszlsyxgs.com:9001"
API_TIMEOUT = 30

CONF_ACCESS_TOKEN = "access_token"
CONF_NICKNAME = "nickname"
CONF_HEADIMGURL = "headimgurl"
CONF_GENERAL_ERROR = "base"

CONF_CUST_ID = "cust_id"
CONF_DWBH = "dwbh"
CONF_DW_MCH = "dw_mch"
CONF_DZH = "dzh"
CONF_OLD_NO = "old_no"

CONF_SCAN_INTERVAL = "scan_interval"
CONF_SCAN_INTERVAL_UNIT = "scan_interval_unit"
DEFAULT_SCAN_INTERVAL_VALUE = 7
DEFAULT_SCAN_INTERVAL_UNIT = "day"

STEP_USER = "user"
STEP_QR_LOGIN = "qr_login"
STEP_SELECT_METER = "select_meter"
STEP_RECONFIGURE = "reconfigure"
STEP_RECONFIGURE_QR = "reconfigure_qr"
STEP_RECONFIGURE_SELECT_METER = "reconfigure_select_meter"

LOGIN_WECHAT = "wechat"

ERROR_CANNOT_CONNECT = "cannot_connect"
ERROR_INVALID_AUTH = "invalid_auth"
ERROR_UNKNOWN = "unknown"
ERROR_QR_NOT_SCANNED = "qr_not_scanned"
ERROR_SCAN_EXPIRED = "scan_expired"
ERROR_TOKEN_FAILED = "token_failed"
ERROR_NO_METERS = "no_meters"

INTEGRATION_STATUS = {
    "normal": "正常",
    "token_expired": "密钥过期",
    "network_error": "网络异常",
    "api_error": "API错误",
}
