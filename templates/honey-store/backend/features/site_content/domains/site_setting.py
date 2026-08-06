import json
from typing import Dict, List, Optional

from extensions import db
from errors import ValidationError

from features.site_content.domains.model import SiteSetting

GST_RATE_KEY = 'gst_rate'
SHIPPING_REGIONS_KEY = 'shipping_regions'
SHIPPING_COSTS_KEY = 'shipping_costs'


def ensure_table_exists(app) -> bool:
    'Create the SiteSetting table if missing (gunicorn imports app without running __main__). Returns False on failure -- caller decides whether/how to log.'
    try:
        with app.app_context():
            SiteSetting.__table__.create(db.engine, checkfirst=True)
        return True
    except Exception:
        return False


def find_value(key: str, default: Optional[str] = None) -> Optional[str]:
    'SELECT (single, optional): a setting\'s raw string value, or default.'
    setting = SiteSetting.query.filter_by(key=key).first()
    if not setting:
        return default
    return setting.value if setting.value is not None else default


def apply_value(key: str, value: str) -> SiteSetting:
    'UPDATE (idempotent upsert): set a setting\'s raw string value.'
    setting = SiteSetting.query.filter_by(key=key).first()
    if not setting:
        setting = SiteSetting(key=key, value=value)
        db.session.add(setting)
    else:
        setting.value = value
    return setting


def get_gst_rate() -> float:
    'Computation (parse+clamp): current GST rate, defaulting/clamping to [0, 100].'
    raw = find_value(GST_RATE_KEY, '0')
    try:
        rate = float(raw) if raw is not None else 0.0
    except Exception:
        rate = 0.0
    return max(0.0, min(rate, 100.0))


def build_gst_rate(raw_input) -> float:
    'Computation (validate): coerce+validate a GST rate input, or raise ValidationError.'
    try:
        rate = float(raw_input)
    except Exception:
        raise ValidationError(code='gst_rate_not_a_number', message='gst_rate must be a number')
    if rate < 0 or rate > 100:
        raise ValidationError(code='gst_rate_out_of_range', message='gst_rate must be between 0 and 100')
    return rate


def apply_gst_rate(rate: float) -> None:
    'UPDATE (idempotent): persist the GST rate.'
    apply_value(GST_RATE_KEY, str(rate))


def parse_shipping_regions(raw: Optional[str]) -> List[str]:
    'Computation (parse): decode+dedupe a stored shipping-regions JSON blob.'
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except Exception:
        return []
    if not isinstance(parsed, list):
        return []
    regions: List[str] = []
    seen = set()
    for item in parsed:
        if not isinstance(item, str):
            continue
        name = item.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        regions.append(name)
    return regions


def parse_shipping_costs(raw: Optional[str]) -> Dict[str, float]:
    'Computation (parse): decode+clean a stored shipping-costs JSON blob.'
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except Exception:
        return {}
    if not isinstance(parsed, dict):
        return {}
    cleaned: Dict[str, float] = {}
    for k, v in parsed.items():
        try:
            grams = int(k)
        except Exception:
            continue
        try:
            cost = float(v)
        except Exception:
            continue
        if grams <= 0 or grams % 250 != 0 or grams > 5000 or cost < 0:
            continue
        cleaned[str(grams)] = cost
    return cleaned


def get_shipping_settings():
    'Read the current shipping regions + costs.'
    regions = parse_shipping_regions(find_value(SHIPPING_REGIONS_KEY, '[]'))
    costs = parse_shipping_costs(find_value(SHIPPING_COSTS_KEY, '{}'))
    return regions, costs


def build_shipping_regions(regions_in) -> List[str]:
    'Computation (validate+normalize): clean a regions list input, or raise ValidationError.'
    if not isinstance(regions_in, list):
        raise ValidationError(code='shipping_regions_not_list', message='regions must be a list of strings')
    regions: List[str] = []
    seen = set()
    for item in regions_in:
        if not isinstance(item, str):
            continue
        name = item.strip()
        if not name or name in seen:
            continue
        seen.add(name)
        regions.append(name)
    return regions


def build_shipping_costs(costs_in) -> Dict[str, float]:
    'Computation (validate+normalize): clean a costs mapping input, or raise ValidationError.'
    if not isinstance(costs_in, dict):
        raise ValidationError(code='shipping_costs_not_dict', message='costs must be an object mapping grams to cost')
    costs: Dict[str, float] = {}
    for k, v in costs_in.items():
        try:
            grams = int(k)
        except Exception:
            raise ValidationError(code='shipping_cost_key_not_int', message='cost keys must be integers (grams)')
        if grams <= 0 or grams % 250 != 0 or grams > 5000:
            raise ValidationError(code='shipping_cost_weight_invalid', message='cost weight must be a multiple of 250g up to 5000g')
        try:
            cost = float(v)
        except Exception:
            raise ValidationError(code='shipping_cost_value_not_number', message='cost values must be numbers')
        if cost < 0:
            raise ValidationError(code='shipping_cost_negative', message='cost values must be >= 0')
        costs[str(grams)] = cost
    return costs


def apply_shipping_settings(regions: List[str], costs: Dict[str, float]) -> None:
    'UPDATE (idempotent): persist shipping regions + costs.'
    apply_value(SHIPPING_REGIONS_KEY, json.dumps(regions))
    apply_value(SHIPPING_COSTS_KEY, json.dumps(costs))
