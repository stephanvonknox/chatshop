"""Tiny local Super Admin UI for creating tailored Layer A app bundles."""

from __future__ import annotations

import io
from collections import defaultdict
from pathlib import Path

from flask import Flask, abort, jsonify, redirect, render_template_string, request, send_file, url_for

from .app_factory import (
    GENERATED_APPS_DIR,
    FeatureCatalogError,
    create_app_bundle,
    create_bundle_zip,
    load_catalog,
    resolve_features,
)


app = Flask(__name__)


PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Layer A App Factory</title>
  <style>
    :root {
      color-scheme: light;
      --page: #f3f5f7;
      --panel: #ffffff;
      --panel-soft: #f8fafb;
      --ink: #162026;
      --ink-soft: #35424b;
      --muted: #687782;
      --line: #d9e0e5;
      --line-strong: #bdc8d1;
      --accent: #0f766e;
      --accent-deep: #115e59;
      --accent-soft: #e7f5f2;
      --gold: #b7791f;
      --gold-soft: #fff7e6;
      --rose: #b42318;
      --rose-soft: #fff1ef;
      --violet: #5b45a6;
      --violet-soft: #f1efff;
      --shadow: 0 18px 45px rgba(22, 32, 38, 0.08);
      --shadow-soft: 0 10px 24px rgba(22, 32, 38, 0.06);
      --radius: 8px;
    }
    * {
      box-sizing: border-box;
    }
    html {
      min-width: 320px;
    }
    body {
      margin: 0;
      background: var(--page);
      color: var(--ink);
      font-family:
        Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
        "Segoe UI", Arial, Helvetica, sans-serif;
      line-height: 1.45;
      letter-spacing: 0;
    }
    body::before {
      content: "";
      position: fixed;
      inset: 0;
      pointer-events: none;
      background:
        linear-gradient(90deg, rgba(15, 118, 110, 0.08), transparent 36%),
        linear-gradient(180deg, rgba(255, 255, 255, 0.74), rgba(243, 245, 247, 0.1) 34%),
        radial-gradient(circle at 78% 0%, rgba(183, 121, 31, 0.14), transparent 28%);
    }
    button,
    input {
      font: inherit;
    }
    .shell {
      position: relative;
      min-height: 100vh;
    }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 20;
      border-bottom: 1px solid rgba(217, 224, 229, 0.82);
      background: rgba(255, 255, 255, 0.88);
      backdrop-filter: blur(18px);
    }
    .topbar-inner {
      width: min(1440px, calc(100% - 40px));
      margin: 0 auto;
      min-height: 72px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 20px;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }
    .mark {
      width: 38px;
      height: 38px;
      border: 1px solid rgba(15, 118, 110, 0.24);
      border-radius: var(--radius);
      display: grid;
      place-items: center;
      background:
        linear-gradient(135deg, #ffffff 0%, #dff5ef 48%, #fff2d2 100%);
      box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.88);
      color: var(--accent-deep);
      font-weight: 900;
    }
    .brand-copy {
      min-width: 0;
    }
    .eyebrow {
      margin: 0;
      color: var(--muted);
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
    }
    h1 {
      margin: 0;
      color: var(--ink);
      font-size: 22px;
      line-height: 1.16;
      letter-spacing: 0;
    }
    .top-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }
    .status-pill {
      display: inline-flex;
      align-items: center;
      min-height: 30px;
      padding: 6px 10px;
      border: 1px solid var(--line);
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.72);
      color: var(--ink-soft);
      font-size: 12px;
      font-weight: 800;
      white-space: nowrap;
    }
    .status-pill strong {
      color: var(--accent-deep);
      margin-left: 4px;
    }
    main.workspace {
      width: min(1440px, calc(100% - 40px));
      margin: 28px auto 40px;
      display: grid;
      grid-template-columns: minmax(288px, 360px) minmax(0, 1fr);
      align-items: start;
      gap: 24px;
    }
    .control-panel {
      position: sticky;
      top: 96px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      box-shadow: var(--shadow-soft);
      overflow: hidden;
    }
    .panel-head {
      padding: 18px 18px 14px;
      border-bottom: 1px solid var(--line);
      background:
        linear-gradient(180deg, rgba(248, 250, 251, 0.96), rgba(255, 255, 255, 1));
    }
    .panel-body {
      padding: 18px;
    }
    .panel-footer {
      padding: 14px 18px 18px;
      border-top: 1px solid var(--line);
      background: var(--panel-soft);
    }
    .section-header {
      display: flex;
      align-items: flex-end;
      justify-content: space-between;
      gap: 18px;
      margin: 0 0 18px;
    }
    .section-title {
      min-width: 0;
    }
    h2,
    h3 {
      margin: 0;
      letter-spacing: 0;
    }
    h2 {
      color: var(--ink);
      font-size: 19px;
      line-height: 1.2;
    }
    h3 {
      color: var(--ink-soft);
      font-size: 13px;
      font-weight: 900;
      text-transform: uppercase;
    }
    p {
      color: var(--muted);
      margin: 6px 0 0;
      font-size: 14px;
    }
    .field {
      margin-bottom: 14px;
    }
    .field label {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      color: var(--ink-soft);
      font-size: 13px;
      font-weight: 900;
      margin: 0 0 7px;
    }
    .field span {
      color: var(--muted);
      font-size: 12px;
      font-weight: 800;
    }
    input[type="text"],
    input[type="number"] {
      width: 100%;
      min-height: 42px;
      padding: 10px 12px;
      border: 1px solid var(--line-strong);
      border-radius: 6px;
      background: #fff;
      color: var(--ink);
      font-size: 14px;
      outline: none;
      transition: border-color 150ms ease, box-shadow 150ms ease, background 150ms ease;
    }
    input[type="text"]:focus,
    input[type="number"]:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 4px rgba(15, 118, 110, 0.12);
    }
    button {
      width: 100%;
      min-height: 44px;
      border: 0;
      border-radius: 6px;
      background:
        linear-gradient(180deg, #168178, #0f695f);
      color: white;
      font-weight: 900;
      cursor: pointer;
      box-shadow: 0 10px 22px rgba(15, 118, 110, 0.22);
      transition: transform 150ms ease, box-shadow 150ms ease, filter 150ms ease;
    }
    button:hover {
      transform: translateY(-1px);
      box-shadow: 0 14px 28px rgba(15, 118, 110, 0.28);
      filter: saturate(1.08);
    }
    button:active {
      transform: translateY(0);
    }
    .summary-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      margin-top: 16px;
    }
    .summary-cell {
      border: 1px solid var(--line);
      border-radius: 7px;
      background: #fff;
      padding: 10px;
    }
    .summary-cell span {
      display: block;
      color: var(--muted);
      font-size: 11px;
      font-weight: 900;
      text-transform: uppercase;
    }
    .summary-cell strong {
      display: block;
      margin-top: 3px;
      color: var(--ink);
      font-size: 18px;
      line-height: 1;
    }
    .notice,
    .error {
      margin: 0 0 14px;
      border-radius: 6px;
      padding: 11px 12px;
      font-size: 13px;
      font-weight: 800;
    }
    .notice-actions {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }
    .download-link {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 32px;
      padding: 7px 10px;
      border: 1px solid rgba(15, 118, 110, 0.28);
      border-radius: 6px;
      background: #fff;
      color: var(--accent-deep);
      font-size: 12px;
      font-weight: 900;
      text-decoration: none;
      white-space: nowrap;
      transition: transform 150ms ease, box-shadow 150ms ease;
    }
    .download-link:hover {
      transform: translateY(-1px);
      box-shadow: 0 8px 18px rgba(15, 118, 110, 0.14);
    }
    .notice {
      border: 1px solid rgba(15, 118, 110, 0.22);
      background: var(--accent-soft);
      color: var(--accent-deep);
    }
    .error {
      border: 1px solid rgba(180, 35, 24, 0.22);
      background: var(--rose-soft);
      color: var(--rose);
    }
    .feature-area {
      min-width: 0;
    }
    .feature-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(278px, 1fr));
      gap: 14px;
    }
    .category {
      margin-bottom: 26px;
    }
    .category:last-child {
      margin-bottom: 0;
    }
    .category-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 10px;
      padding-bottom: 9px;
      border-bottom: 1px solid var(--line);
    }
    .category-count {
      color: var(--muted);
      font-size: 12px;
      font-weight: 900;
    }
    .feature {
      border: 1px solid var(--line);
      border-radius: var(--radius);
      background: rgba(255, 255, 255, 0.86);
      min-height: 174px;
      padding: 14px;
      box-shadow: 0 1px 0 rgba(255, 255, 255, 0.95);
      transition: border-color 150ms ease, box-shadow 150ms ease, transform 150ms ease, background 150ms ease;
    }
    .feature.is-partial {
      border-color: rgba(183, 121, 31, 0.38);
      background:
        linear-gradient(180deg, rgba(255, 247, 230, 0.82), #ffffff 58%);
    }
    .feature:hover {
      border-color: rgba(15, 118, 110, 0.36);
      background: #fff;
      box-shadow: var(--shadow-soft);
      transform: translateY(-1px);
    }
    .feature:has(input:checked) {
      border-color: rgba(15, 118, 110, 0.42);
      background:
        linear-gradient(180deg, rgba(231, 245, 242, 0.82), #ffffff 58%);
    }
    .feature-main {
      display: flex;
      gap: 12px;
      align-items: flex-start;
      margin: 0;
      cursor: pointer;
    }
    .feature input[type="checkbox"] {
      position: absolute;
      opacity: 0;
      pointer-events: none;
    }
    .check {
      position: relative;
      flex: 0 0 auto;
      width: 22px;
      height: 22px;
      border: 1px solid var(--line-strong);
      border-radius: 6px;
      background: #fff;
      margin-top: 1px;
      transition: background 150ms ease, border-color 150ms ease, box-shadow 150ms ease;
    }
    .check::after {
      content: "";
      position: absolute;
      left: 6px;
      top: 3px;
      width: 7px;
      height: 12px;
      border: solid white;
      border-width: 0 2px 2px 0;
      opacity: 0;
      transform: rotate(45deg) scale(0.72);
      transition: opacity 150ms ease, transform 150ms ease;
    }
    .feature input:checked + .check {
      border-color: var(--accent);
      background: var(--accent);
      box-shadow: 0 0 0 4px rgba(15, 118, 110, 0.12);
    }
    .feature input:checked + .check::after {
      opacity: 1;
      transform: rotate(45deg) scale(1);
    }
    .feature-copy {
      min-width: 0;
      flex: 1;
    }
    .feature-title-row {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 8px;
    }
    .feature strong {
      color: var(--ink);
      font-size: 15px;
      line-height: 1.24;
    }
    .feature p {
      font-size: 13px;
      line-height: 1.48;
      margin: 0;
    }
    .badge-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 12px;
    }
    .badge {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      padding: 4px 7px;
      border-radius: 999px;
      border: 1px solid var(--line);
      background: var(--panel-soft);
      color: var(--ink-soft);
      font-size: 11px;
      font-weight: 900;
      white-space: nowrap;
    }
    .badge.required {
      border-color: rgba(15, 118, 110, 0.28);
      background: var(--accent-soft);
      color: var(--accent-deep);
    }
    .risk-low {
      border-color: rgba(15, 118, 110, 0.22);
      background: var(--accent-soft);
      color: var(--accent-deep);
    }
    .risk-medium {
      border-color: rgba(183, 121, 31, 0.26);
      background: var(--gold-soft);
      color: #83520f;
    }
    .risk-high {
      border-color: rgba(180, 35, 24, 0.22);
      background: var(--rose-soft);
      color: var(--rose);
    }
    .meta {
      color: var(--muted);
      font-size: 12px;
      margin-top: 10px;
      overflow-wrap: anywhere;
    }
    .subfeature-list {
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px solid var(--line);
      display: grid;
      gap: 8px;
    }
    .subfeature {
      display: flex;
      align-items: center;
      gap: 8px;
      min-height: 28px;
      color: var(--ink-soft);
      font-size: 12px;
      font-weight: 850;
      cursor: pointer;
    }
    .subfeature input[type="checkbox"] {
      position: absolute;
      opacity: 0;
      pointer-events: none;
    }
    .subcheck {
      position: relative;
      width: 17px;
      height: 17px;
      flex: 0 0 auto;
      border: 1px solid var(--line-strong);
      border-radius: 5px;
      background: #fff;
    }
    .subcheck::after {
      content: "";
      position: absolute;
      left: 4px;
      top: 2px;
      width: 5px;
      height: 9px;
      border: solid white;
      border-width: 0 2px 2px 0;
      opacity: 0;
      transform: rotate(45deg);
    }
    .subfeature input:checked + .subcheck {
      border-color: var(--accent);
      background: var(--accent);
    }
    .subfeature input:checked + .subcheck::after {
      opacity: 1;
    }
    .subfeature input:disabled + .subcheck {
      opacity: 0.7;
      cursor: not-allowed;
    }
    .quiet-note {
      color: var(--muted);
      font-size: 12px;
      margin: 0;
    }
    @media (max-width: 980px) {
      main.workspace {
        grid-template-columns: 1fr;
      }
      .control-panel {
        position: static;
      }
    }
    @media (max-width: 720px) {
      .topbar-inner,
      main.workspace {
        width: min(100% - 24px, 1440px);
      }
      .topbar-inner {
        min-height: auto;
        padding: 14px 0;
        align-items: flex-start;
        flex-direction: column;
      }
      .top-actions {
        justify-content: flex-start;
      }
      .section-header {
        align-items: flex-start;
        flex-direction: column;
      }
      .notice-actions {
        align-items: flex-start;
        flex-direction: column;
      }
      .feature-grid {
        grid-template-columns: 1fr;
      }
    }
  </style>
</head>
<body>
  <div class="shell">
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand">
          <div class="mark">A</div>
          <div class="brand-copy">
            <p class="eyebrow">Super Admin</p>
            <h1>Layer A App Factory</h1>
          </div>
        </div>
        <div class="top-actions">
          <div class="status-pill">Factory <strong>local</strong></div>
          <div class="status-pill">Output <strong>Docker</strong></div>
          <div class="status-pill">Selected <strong id="selected-count">0</strong></div>
        </div>
      </div>
    </header>
    <main class="workspace">
      <aside class="control-panel">
        <div class="panel-head">
          <h2>Create Tailored App</h2>
          <p>Golden source stays untouched.</p>
        </div>
        <div class="panel-body">
      {% if created %}
        <div class="notice">
          <div class="notice-actions">
            <span>Generated <strong>{{ created }}</strong>.</span>
            <a class="download-link" href="{{ url_for('download_app', slug=created) }}">Download Zip</a>
          </div>
        </div>
      {% endif %}
      {% if error %}
        <div class="error">{{ error }}</div>
      {% endif %}
          <form method="post" action="{{ url_for('create_app') }}">
            <div class="field">
              <label for="app_name">App name <span>required</span></label>
              <input id="app_name" name="app_name" type="text" placeholder="Client Honey Store" required>
            </div>
            <div class="field">
              <label for="host_port">Host port <span>1024-65535</span></label>
              <input id="host_port" name="host_port" type="number" min="1024" max="65535" value="18080" required>
            </div>
            <button type="submit">Generate Bundle</button>
          </form>
          <div class="summary-grid">
            <div class="summary-cell">
              <span>Parents</span>
              <strong id="selected-count-panel">0</strong>
            </div>
            <div class="summary-cell">
              <span>Children</span>
              <strong id="subfeature-count">0</strong>
            </div>
            <div class="summary-cell">
              <span>High Risk</span>
              <strong id="risk-count">0</strong>
            </div>
            <div class="summary-cell">
              <span>Total</span>
              <strong id="total-count">0</strong>
            </div>
          </div>
        </div>
        <div class="panel-footer">
          <p class="quiet-note">Bundles are written under <strong>superadmin/generated_apps</strong>.</p>
        </div>
      </aside>
      <section class="feature-area">
        <div class="section-header">
          <div class="section-title">
            <h2>Curated Features</h2>
            <p>Select only what this app should ship with.</p>
          </div>
          <div class="status-pill">Runtime guard <strong>next gate</strong></div>
        </div>
        <form id="feature-form" method="post" action="{{ url_for('create_app') }}">
        {% for category, features in categories.items() %}
          <div class="category">
            <div class="category-bar">
              <h3>{{ category|title }}</h3>
              <span class="category-count">{{ features|length }} feature{% if features|length != 1 %}s{% endif %}</span>
            </div>
            <div class="feature-grid">
              {% for feature in features %}
                <div class="feature" data-risk="{{ feature.risk_level }}" data-required="{{ 'true' if feature.required else 'false' }}">
                  <label class="feature-main">
                    <input
                      class="parent-checkbox"
                      type="checkbox"
                      name="features"
                      value="{{ feature.id }}"
                      {% if feature.default_enabled or feature.required %}checked{% endif %}
                      {% if feature.required %}disabled{% endif %}
                    >
                    <span class="check" aria-hidden="true"></span>
                    <span class="feature-copy">
                      <span class="feature-title-row">
                        <strong>{{ feature.name }}</strong>
                      </span>
                      <p>{{ feature.description }}</p>
                      <span class="badge-row">
                        {% if feature.required %}<span class="badge required">Required</span>{% endif %}
                        <span class="badge risk-{{ feature.risk_level }}">{{ feature.risk_level|title }} Risk</span>
                        <span class="badge">{{ feature.category|title }}</span>
                      </span>
                      {% if feature.depends_on %}
                        <span class="meta">Depends on {{ feature.depends_on|join(', ') }}</span>
                      {% endif %}
                    </span>
                  </label>
                  {% if feature.subfeatures %}
                    <div class="subfeature-list">
                      {% for subfeature in feature.subfeatures %}
                        <label class="subfeature">
                          <input
                            class="child-checkbox"
                            type="checkbox"
                            name="subfeatures"
                            value="{{ subfeature.id }}"
                            data-default="{{ 'true' if subfeature.default_enabled or subfeature.required else 'false' }}"
                            {% if (feature.default_enabled and subfeature.default_enabled) or feature.required or subfeature.required %}checked{% endif %}
                            {% if feature.required and subfeature.required %}disabled{% endif %}
                          >
                          <span class="subcheck" aria-hidden="true"></span>
                          <span>{{ subfeature.name }}</span>
                        </label>
                      {% endfor %}
                    </div>
                  {% endif %}
                </div>
              {% endfor %}
            </div>
          </div>
        {% endfor %}
      </form>
    </section>
  </main>
  </div>
  <script>
    const sideForm = document.querySelector('aside form');
    const featureForm = document.getElementById('feature-form');
    const parentCheckboxes = [...featureForm.querySelectorAll('.parent-checkbox')];
    const childCheckboxes = [...featureForm.querySelectorAll('.child-checkbox')];
    const checkboxes = [...parentCheckboxes, ...childCheckboxes];
    const selectedCount = document.getElementById('selected-count');
    const selectedCountPanel = document.getElementById('selected-count-panel');
    const subfeatureCount = document.getElementById('subfeature-count');
    const totalCount = document.getElementById('total-count');
    const riskCount = document.getElementById('risk-count');
    function setPartialState(featureCard) {
      const parent = featureCard.querySelector('.parent-checkbox');
      const children = [...featureCard.querySelectorAll('.child-checkbox')];
      const checkedChildren = children.filter((input) => input.checked);
      featureCard.classList.toggle('is-partial', parent.checked && checkedChildren.length > 0 && checkedChildren.length < children.length);
    }
    function updateCounts() {
      const selectedParents = parentCheckboxes.filter((input) => input.checked).length;
      const selectedChildren = childCheckboxes.filter((input) => input.checked).length;
      selectedCount.textContent = selectedParents;
      selectedCountPanel.textContent = selectedParents;
      subfeatureCount.textContent = selectedChildren;
      totalCount.textContent = checkboxes.length;
      riskCount.textContent = document.querySelectorAll('.feature[data-risk="high"]').length;
      document.querySelectorAll('.feature').forEach(setPartialState);
    }
    parentCheckboxes.forEach((input) => {
      input.addEventListener('change', () => {
        const featureCard = input.closest('.feature');
        const children = [...featureCard.querySelectorAll('.child-checkbox')];
        children.forEach((child) => {
          if (child.disabled) return;
          child.checked = input.checked && child.dataset.default === 'true';
        });
        updateCounts();
      });
    });
    childCheckboxes.forEach((input) => {
      input.addEventListener('change', () => {
        if (input.checked) {
          const parent = input.closest('.feature').querySelector('.parent-checkbox');
          parent.checked = true;
        }
        updateCounts();
      });
    });
    updateCounts();
    sideForm.addEventListener('submit', () => {
      featureForm.querySelectorAll('input[name="features"]:checked, input[name="subfeatures"]:checked').forEach((input) => {
        const hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.name = input.name;
        hidden.value = input.value;
        sideForm.appendChild(hidden);
      });
    });
  </script>
</body>
</html>
"""


def catalog_by_category() -> dict[str, list[dict]]:
    catalog = load_catalog()
    categories: dict[str, list[dict]] = defaultdict(list)
    for feature in catalog["features"]:
        categories[feature.get("category", "other")].append(feature)
    return dict(sorted(categories.items()))


@app.get("/")
def index():
    return render_template_string(
        PAGE,
        categories=catalog_by_category(),
        created=request.args.get("created"),
        error=request.args.get("error"),
    )


@app.get("/api/catalog")
def api_catalog():
    return jsonify(load_catalog())


@app.post("/api/preview")
def api_preview():
    payload = request.get_json(silent=True) or {}
    selected = payload.get("features", []) + payload.get("subfeatures", [])
    try:
        return jsonify(resolve_features(load_catalog(), selected))
    except FeatureCatalogError as exc:
        return jsonify({"error": str(exc)}), 400


def configured_output_root() -> Path:
    return Path(app.config.get("APP_FACTORY_OUTPUT_ROOT", GENERATED_APPS_DIR))


@app.get("/apps/<slug>/download")
def download_app(slug: str):
    try:
        filename, zip_bytes = create_bundle_zip(slug, output_root=configured_output_root())
    except FeatureCatalogError:
        abort(404)
    return send_file(
        io.BytesIO(zip_bytes),
        mimetype="application/zip",
        as_attachment=True,
        download_name=filename,
        max_age=0,
    )


@app.post("/apps")
def create_app():
    selected = request.form.getlist("features") + request.form.getlist("subfeatures")
    app_name = request.form.get("app_name", "").strip()
    host_port = int(request.form.get("host_port", "18080"))
    try:
        result = create_app_bundle(
            app_name,
            selected,
            host_port=host_port,
            output_root=configured_output_root(),
        )
    except FeatureCatalogError as exc:
        return redirect(url_for("index", error=str(exc)))
    return redirect(url_for("index", created=result["slug"]))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5055, debug=False, use_reloader=False)
