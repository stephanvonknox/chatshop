"""Tiny local Super Admin UI for creating tailored Layer A app bundles."""

from __future__ import annotations

import io
import json
import re
from collections import defaultdict
from pathlib import Path

import requests
from dotenv import load_dotenv
from flask import (
    Flask, Response, abort, jsonify, redirect, render_template_string, request,
    send_file, url_for,
)

from .app_factory import (
    GENERATED_APPS_DIR,
    FeatureCatalogError,
    build_theme_overrides,
    create_app_bundle,
    create_app_workspace,
    create_bundle_zip,
    extract_theme_palette_smart,
    load_catalog,
    parse_spec_markdown,
    resolve_features,
    slugify,
)
from .process_manager import REGISTRY, is_alive, launch_generated_app, stop_generated_app

# Loads GROQ_API_KEY (and optional GROQ_MODEL) for llm_theme's Groq-backed
# palette extraction -- a no-op if superapp/.env doesn't exist, so this
# is safe even in environments with no Groq key configured at all.
load_dotenv(Path(__file__).with_name(".env"))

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
    .spec-dropzone {
      display: flex;
      align-items: center;
      justify-content: center;
      text-align: center;
      min-height: 72px;
      padding: 12px;
      border: 2px dashed var(--line-strong);
      border-radius: 8px;
      background: var(--panel-soft);
      color: var(--muted);
      font-size: 13px;
      font-weight: 800;
      cursor: pointer;
      transition: border-color 150ms ease, background 150ms ease, color 150ms ease;
    }
    .spec-dropzone:hover,
    .spec-dropzone.is-dragover {
      border-color: var(--accent);
      background: var(--accent-soft);
      color: var(--accent-deep);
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
          <div class="status-pill">Output <strong>Live subpath</strong></div>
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
            <span>Generated <strong>{{ created }}</strong> -- live at
              <a href="/{{ created }}/">/{{ created }}/</a>.</span>
            <a class="download-link" href="{{ url_for('download_app', slug=created) }}">Download Zip</a>
          </div>
        </div>
      {% endif %}
      {% if error %}
        <div class="error">{{ error }}</div>
      {% endif %}
          <form id="generate-form" method="post" action="{{ url_for('create_app_with_styles') }}" enctype="multipart/form-data">
            <div class="field">
              <label for="app_name">App name <span>required</span></label>
              <input id="app_name" name="app_name" type="text" placeholder="Client Honey Store" required>
            </div>
            <div class="field" style="margin-top:18px">
              <label>Design brief <span>.md, required</span></label>
              <div id="spec-dropzone" class="spec-dropzone">
                <span id="spec-dropzone-text">Drag a .md file here, or click to choose</span>
                <input id="spec-file" name="styles_md" type="file" accept=".md" hidden>
              </div>
              <p class="quiet-note" style="margin-top:8px">
                Pick features below, then attach a brief with a
                <strong>## Palette</strong> section -- that's the only part
                colors are read from; everything else is theme context, not
                a feature checklist (pick those below instead).
              </p>
            </div>
            <button type="submit">Generate &amp; Launch</button>
          </form>
          {% if live_apps %}
          <div class="field" style="margin-top:18px">
            <label>Live apps<span>{{ live_apps|length }}</span></label>
            {% for entry in live_apps %}
              <div class="summary-cell" style="margin-bottom:8px">
                <span>{{ entry.slug }} &middot; port {{ entry.port }} &middot; {{ 'healthy' if entry.healthy else 'starting' }}</span>
                <strong><a href="/{{ entry.slug }}/">/{{ entry.slug }}/</a></strong>
              </div>
            {% endfor %}
          </div>
          {% endif %}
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
          <p class="quiet-note">Bundles are written under <strong>superapp/generated_apps</strong> and
            served live under <strong>/&lt;app-name&gt;/</strong> by this factory server.</p>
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
    const generateForm = document.getElementById('generate-form');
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
    generateForm.addEventListener('submit', () => {
      featureForm.querySelectorAll('input[name="features"]:checked, input[name="subfeatures"]:checked').forEach((input) => {
        const hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.name = input.name;
        hidden.value = input.value;
        generateForm.appendChild(hidden);
      });
    });

    const specDropzone = document.getElementById('spec-dropzone');
    const specFileInput = document.getElementById('spec-file');
    const specDropzoneText = document.getElementById('spec-dropzone-text');

    // Only stages the file into the (single, unified) generate-form --
    // actual submission happens on the Generate & Launch click, alongside
    // app_name and the feature checklist. Auto-submitting on drop (the old
    // behavior) is what let a dropped .md silently generate a completely
    // separate app from whatever was typed/checked elsewhere on the page.
    function setSpecFile(file) {
      if (!file) return;
      if (!file.name.toLowerCase().endsWith('.md')) {
        specDropzoneText.textContent = file.name + ' -- not a .md file';
        return;
      }
      specDropzoneText.textContent = file.name + ' -- ready';
    }
    specDropzone.addEventListener('click', () => specFileInput.click());
    specFileInput.addEventListener('change', () => setSpecFile(specFileInput.files[0]));
    ['dragenter', 'dragover'].forEach((eventName) => {
      specDropzone.addEventListener(eventName, (event) => {
        event.preventDefault();
        specDropzone.classList.add('is-dragover');
      });
    });
    ['dragleave', 'drop'].forEach((eventName) => {
      specDropzone.addEventListener(eventName, (event) => {
        event.preventDefault();
        specDropzone.classList.remove('is-dragover');
      });
    });
    specDropzone.addEventListener('drop', (event) => {
      const file = event.dataTransfer.files[0];
      specFileInput.files = event.dataTransfer.files;
      setSpecFile(file);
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
    live_apps = [
        {"slug": slug, "port": entry["port"], "healthy": is_alive(slug) and entry.get("healthy")}
        for slug, entry in sorted(REGISTRY.items())
    ]
    return render_template_string(
        PAGE,
        categories=catalog_by_category(),
        created=request.args.get("created"),
        error=request.args.get("error"),
        live_apps=live_apps,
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


def _generate_and_launch(
    app_name: str,
    selected: list[str],
    theme_overrides: dict | None = None,
    spec_text: str | None = None,
):
    try:
        # Stop any previous process for this slug *before* wiping its
        # directory: regenerating a currently-running app otherwise leaves
        # its old subprocess holding the SQLite/log file handles open,
        # and shutil.rmtree() (inside create_app_workspace) fails with
        # "Device or resource busy" on Windows.
        stop_generated_app(slugify(app_name))
        result = create_app_workspace(
            app_name,
            selected,
            output_root=configured_output_root(),
        )
    except FeatureCatalogError as exc:
        return redirect(url_for("index", error=str(exc)))

    app_dir = Path(result["path"])
    if theme_overrides:
        (app_dir / "theme.json").write_text(json.dumps(theme_overrides, indent=2), encoding="utf-8")
    # Snapshot the source spec into the bundle -- same STYLES.md convention
    # as /apps/generate's create_app() -- so an operator can audit what the
    # theme was actually extracted from later. /apps/from-spec used to
    # discard the upload right after use, leaving no way to tell whether a
    # bad-looking theme came from a bad extraction or a bad brief.
    if spec_text:
        (app_dir / "STYLES.md").write_text(spec_text, encoding="utf-8")

    launch_result = launch_generated_app(result["slug"], app_dir)
    if not launch_result["healthy"]:
        return redirect(url_for(
            "index",
            error=(
                f"{result['slug']} was generated but didn't come up healthy in time -- "
                f"check superapp/generated_apps/{result['slug']}/run.log."
            ),
        ))
    return redirect(url_for("index", created=result["slug"]))


@app.post("/apps")
def create_app():
    selected = request.form.getlist("features") + request.form.getlist("subfeatures")
    app_name = request.form.get("app_name", "").strip()
    return _generate_and_launch(app_name, selected)


@app.post("/apps/generate")
def create_app_with_styles():
    """Phase E: the canonical UI route for generating an app.

    Per the locked spec, ``generate`` now requires **BOTH** a feature
    checklist (form fields ``features`` / ``subfeatures``) AND a
    ``styles.md`` upload (form field ``styles_md``). Either missing
    short-circuits with a redirect carrying a clear error message -- we
    don't half-generate a bundle.

    The styles.md snapshot lands under ``<bundle>/STYLES.md`` so an
    operator can audit the source-of-truth brief later.
    """
    from .app_factory import (
        create_app as factory_create_app,
        MissingGenerationInput,
    )

    app_name = request.form.get("app_name", "").strip()
    if not app_name:
        return redirect(url_for("index", error="App name is required."))

    selected = request.form.getlist("features") + request.form.getlist("subfeatures")
    if not selected:
        return redirect(
            url_for("index", error="Pick at least one feature in the right panel.")
        )

    upload = request.files.get("styles_md")
    if upload is None or not upload.filename:
        return redirect(
            url_for("index", error="Upload a styles.md design brief along with the feature checklist.")
        )
    if not upload.filename.lower().endswith(".md"):
        return redirect(url_for("index", error="styles.md must be a .md file."))

    raw = upload.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return redirect(url_for("index", error="styles.md must be UTF-8 text."))
    if not text.strip():
        return redirect(url_for("index", error="styles.md is empty."))

    # Persist the upload to a tmp file so the existing factory's
    # ``styles_md_path`` argument can read it; that API expects a path,
    # not a string body.
    import tempfile
    tmp = tempfile.NamedTemporaryFile(
        prefix="chatshop-styles-", suffix=".md", delete=False,
    )
    try:
        tmp.write(raw)
        tmp.close()
        try:
            stop_generated_app(slugify(app_name))
            result = factory_create_app(
                app_name=app_name,
                selected_features=selected,
                styles_md_path=tmp.name,
                output_root=configured_output_root(),
            )
        except MissingGenerationInput as exc:
            return redirect(url_for("index", error=str(exc)))
    finally:
        try:
            Path(tmp.name).unlink(missing_ok=True)
        except Exception:
            pass

    app_dir = Path(result["path"])
    launch_result = launch_generated_app(result["slug"], app_dir)
    if not launch_result["healthy"]:
        return redirect(url_for(
            "index",
            error=(
                f"{result['slug']} was generated but didn't come up healthy in time -- "
                f"check superapp/generated_apps/{result['slug']}/run.log."
            ),
        ))
    return redirect(url_for("index", created=result["slug"]))


# Backward-compat alias: ``/apps/from-markdown`` was the pre-Phase-E
# single-input path. It's still accepted (returns 405) so old URLs and
# test fixtures that hit it don't 404 outright -- but it's no longer
# the canonical path. Phase E replaces it with /apps/generate.
@app.post("/apps/from-markdown")
def create_app_from_markdown_alias():
    return redirect(url_for("index", error=(
        "The single-input ``from-markdown`` endpoint has been replaced by "
        "``/apps/generate`` -- the canonical path requires a styles.md "
        "upload plus a feature checklist."
    )), code=308)


@app.post("/apps/from-spec")
def create_app_from_spec():
    upload = request.files.get("spec")
    if not upload or not upload.filename:
        return redirect(url_for("index", error="Choose a .md spec file first."))
    if not upload.filename.lower().endswith(".md"):
        return redirect(url_for("index", error="Spec must be a .md file."))

    raw = upload.read()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return redirect(url_for("index", error="Spec file must be UTF-8 text."))

    try:
        app_name, selected = parse_spec_markdown(text, load_catalog())
    except FeatureCatalogError as exc:
        return redirect(url_for("index", error=str(exc)))

    colors = extract_theme_palette_smart(text)
    theme_overrides = build_theme_overrides(colors) if colors else None

    return _generate_and_launch(app_name, selected, theme_overrides=theme_overrides, spec_text=text)

    return _generate_and_launch(app_name, selected)


_HOP_BY_HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "content-encoding", "content-length",
}
_REWRITABLE_CONTENT_TYPES = ("text/html", "text/css", "application/javascript", "text/javascript")
# Generated pages/JS reference their own assets and API with root-absolute
# paths ('/static/...', '/api/...') since Layer A was never built to be
# subpath-mounted. Rewriting every quoted "/x" to "/<slug>/x" in HTML/CSS/JS
# responses is what makes those links resolve back through this same proxy
# instead of 404ing against the factory server's own routes.
_ROOT_ABSOLUTE_PATH = re.compile(r'''(["'`])/(?!/)''')
# <meta http-equiv="refresh" content="0; url=/privacy"> (policy.html and
# similar) is a root-absolute path that isn't itself immediately preceded by
# a quote -- the quote wraps the whole "0; url=/privacy" attribute value, so
# _ROOT_ABSOLUTE_PATH never sees it. Left unrewritten, the browser follows
# it straight to this factory server's own top-level route instead of
# staying under /<slug>/, breaking the page (and any theme on it) outright.
_META_REFRESH_URL = re.compile(r"(url=)/(?!/)", re.IGNORECASE)
# alpine-api.js builds its API base as a template literal --
# `${this.baseURL}/api` -- then calls this.request('/cart') with a
# separately quoted, relative fragment meant to be appended to that base.
# _ROOT_ABSOLUTE_PATH can't see the template-literal /api (not preceded by
# a quote) but DOES rewrite the quoted fragment on its own, so the two
# combine into the wrong order at runtime (/api/<slug>/cart instead of
# /<slug>/api/cart). Fix: protect this.request(...) arguments from the
# generic rewrite (they must stay relative) and prefix the base instead.
_REQUEST_CALL_ARG = re.compile(r"(this\.request\(\s*)([\"'`])(/[^\"'`]*)\2")


def _protect_request_fragments(text: str) -> "tuple[str, dict[str, str]]":
    placeholders: dict[str, str] = {}

    def _replace(match: "re.Match") -> str:
        token = f"__PROTECTED_REQUEST_ARG_{len(placeholders)}__"
        placeholders[token] = match.group(0)
        return token

    return _REQUEST_CALL_ARG.sub(_replace, text), placeholders


def _restore_request_fragments(text: str, placeholders: dict) -> str:
    for token, original in placeholders.items():
        text = text.replace(token, original)
    return text


def _rewrite_root_absolute_paths(content: bytes, content_type: str, slug: str) -> bytes:
    if not content_type.startswith(_REWRITABLE_CONTENT_TYPES):
        return content
    text = content.decode("utf-8", errors="replace")
    text, placeholders = _protect_request_fragments(text)
    text = text.replace("${this.baseURL}/api", f"${{this.baseURL}}/{slug}/api")
    text = _ROOT_ABSOLUTE_PATH.sub(rf"\1/{slug}/", text)
    text = _META_REFRESH_URL.sub(rf"\1/{slug}/", text)
    text = _restore_request_fragments(text, placeholders)
    return text.encode("utf-8")


@app.route("/<slug>/", defaults={"subpath": ""}, methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
@app.route("/<slug>/<path:subpath>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def proxy_generated_app(slug: str, subpath: str):
    """Reverse-proxy /<slug>/... to that generated app's own subprocess,
    so it's browsable at http://127.0.0.1:5055/<slug>/ with no Docker."""
    entry = REGISTRY.get(slug)
    if not entry or not is_alive(slug):
        abort(404)

    target = f"http://127.0.0.1:{entry['port']}/{subpath}"
    forward_headers = {k: v for k, v in request.headers.items() if k.lower() != "host"}
    upstream = requests.request(
        method=request.method,
        url=target,
        headers=forward_headers,
        params=request.args,
        data=request.get_data(),
        cookies=request.cookies,
        allow_redirects=False,
        timeout=15,
    )
    content_type = upstream.headers.get("Content-Type", "")
    body = _rewrite_root_absolute_paths(upstream.content, content_type, slug)

    theme_css = entry.get("theme_css")
    if theme_css and content_type.startswith("text/html"):
        style_tag = f"<style>{theme_css}</style>".encode("utf-8")
        if b"</head>" in body:
            body = body.replace(b"</head>", style_tag + b"</head>", 1)
        else:
            body = style_tag + body

    response_headers = []
    for name, value in upstream.headers.items():
        if name.lower() in _HOP_BY_HOP_HEADERS:
            continue
        if name.lower() == "location" and value.startswith("/") and not value.startswith(f"/{slug}/"):
            value = f"/{slug}{value}"
        response_headers.append((name, value))
    return Response(body, upstream.status_code, response_headers)


if __name__ == "__main__":
    from .process_manager import cleanup_orphaned_processes
    cleaned = cleanup_orphaned_processes(GENERATED_APPS_DIR)
    if cleaned:
        print(f"Cleaned up {len(cleaned)} orphaned process(es) from a previous session: {cleaned}")
    app.run(host="127.0.0.1", port=5055, debug=False, use_reloader=False)
