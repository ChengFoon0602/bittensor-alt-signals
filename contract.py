"""统一数据契约：所有 adapter 输出同构记录，provenance 标明数据性质。"""
import datetime as dt
from dataclasses import dataclass, asdict
from typing import Any


def parse_ts(value: Any) -> int:
    """把源时间戳统一为 Unix 秒：整数直读，ISO 日期按 UTC 零点解析。"""
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    s = str(value).strip()
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return int(dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
                   .replace(tzinfo=dt.timezone.utc).timestamp())
    except ValueError:
        return 0


@dataclass(frozen=True)
class SignalRecord:
    timestamp: int          # 源数据时间（Unix 秒）；链上数据用 block time，社媒用发帖时间
    netuid: int | None      # 子网编号；社媒信号无 netuid 时为 None
    factor_name: str
    value: float
    provenance: str         # subnet_output | chain_data
    source: str             # macrocosmos_sn13 | taoswap | bittensor_rpc
    detail: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
