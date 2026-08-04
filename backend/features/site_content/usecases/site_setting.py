from extensions import db
from features.site_content.domains import site_setting as site_setting_ops


def get_gst_rate():
    return site_setting_ops.get_gst_rate()


def process_gst_rate_update(*, raw_rate):
    rate = site_setting_ops.build_gst_rate(raw_rate)
    site_setting_ops.apply_gst_rate(rate)
    db.session.commit()
    return rate


def get_shipping_settings():
    return site_setting_ops.get_shipping_settings()


def process_shipping_settings_update(*, regions_in, costs_in):
    regions = site_setting_ops.build_shipping_regions(regions_in)
    costs = site_setting_ops.build_shipping_costs(costs_in)
    site_setting_ops.apply_shipping_settings(regions, costs)
    db.session.commit()
    return regions, costs
