#!/usr/bin/env python3
"""
Local web UI for lead gen.py.

Run:
  python lead_gen_ui.py

Then open:
  http://localhost:8765
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import re
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse


ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "lead_outputs"
LEAD_GEN_PATH = ROOT / "lead gen.py"


def load_lead_gen_module() -> Any:
    spec = importlib.util.spec_from_file_location("lead_gen_script", LEAD_GEN_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {LEAD_GEN_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


LEAD_GEN = load_lead_gen_module()

WORKSPACE_COLUMNS = [
    "lead_status",
    "deal_value",
    "website_problem",
    "outreach_message",
    "notes",
]


HTML = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Lead Gen</title>
  <style>
    :root {
      --ink: #181612;
      --muted: #6d685f;
      --line: #ddd7cb;
      --paper: #fbfaf6;
      --panel: #f2eee5;
      --accent: #0f7b63;
      --accent-dark: #095b49;
      --accent-soft: #dcefe8;
      --amber: #a66a13;
      --amber-soft: #f4e7cf;
      --warn: #b84a2f;
      --white: #fffefa;
      --shadow: 0 18px 50px rgba(48, 39, 25, 0.12);
    }

    * { box-sizing: border-box; }

    [hidden] { display: none !important; }

    body {
      margin: 0;
      min-height: 100vh;
      background:
        linear-gradient(90deg, rgba(24, 22, 18, 0.045) 1px, transparent 1px),
        linear-gradient(180deg, rgba(24, 22, 18, 0.035) 1px, transparent 1px),
        var(--paper);
      background-size: 42px 42px;
      color: var(--ink);
      font-family: "Segoe UI", Candara, Calibri, sans-serif;
    }

    main {
      width: min(1180px, calc(100vw - 32px));
      margin: 0 auto;
      padding: 36px 0 44px;
    }

    header {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 20px;
      align-items: start;
      padding: 0 0 24px;
      border-bottom: 1px solid var(--line);
    }

    .eyebrow {
      margin: 0 0 10px;
      color: var(--accent-dark);
      font-size: 12px;
      font-weight: 850;
      letter-spacing: 0.11em;
      text-transform: uppercase;
    }

    h1 {
      margin: 0;
      max-width: 760px;
      font-family: Georgia, "Times New Roman", serif;
      font-size: clamp(42px, 7vw, 86px);
      line-height: 0.92;
      letter-spacing: 0;
      font-weight: 500;
    }

    .subtitle {
      max-width: 700px;
      margin: 16px 0 0;
      color: var(--muted);
      font-size: 17px;
      line-height: 1.55;
      text-wrap: pretty;
    }

    .status-pill {
      display: inline-flex;
      align-items: center;
      min-height: 36px;
      padding: 8px 12px;
      border: 1px solid var(--line);
      background: var(--white);
      color: var(--muted);
      font-size: 13px;
      white-space: nowrap;
    }

    .quick-panel {
      display: grid;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: center;
      margin-top: 18px;
      padding: 14px 16px;
      border: 1px solid var(--line);
      background: rgba(255, 254, 250, 0.72);
    }

    .quick-panel strong {
      display: block;
      margin-bottom: 4px;
      font-size: 14px;
    }

    .quick-panel span {
      color: var(--muted);
      font-size: 13px;
    }

    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      justify-content: flex-end;
    }

    .chip {
      min-height: 34px;
      height: auto;
      border-color: var(--line);
      background: var(--white);
      color: var(--ink);
      padding: 7px 11px;
      font-size: 13px;
      font-weight: 750;
    }

    .chip:hover { background: var(--accent-soft); color: var(--accent-dark); }

    .panel {
      margin-top: 24px;
      background: var(--white);
      border: 1px solid var(--line);
      box-shadow: var(--shadow);
    }

    form {
      display: grid;
      grid-template-columns: minmax(260px, 1.4fr) minmax(220px, 1fr) 94px 94px auto;
      gap: 12px;
      padding: 18px;
      align-items: end;
    }

    label {
      display: grid;
      gap: 7px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }

    input, select {
      width: 100%;
      height: 46px;
      border: 1px solid var(--line);
      border-radius: 0;
      padding: 0 13px;
      background: var(--paper);
      color: var(--ink);
      font: inherit;
      outline: none;
    }

    input:focus, select:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(15, 123, 99, 0.14);
    }

    .api-row {
      grid-column: 1 / -1;
      display: grid;
      grid-template-columns: minmax(240px, 1fr) auto;
      gap: 12px;
      align-items: end;
      padding-top: 2px;
    }

    .geo-row {
      grid-column: 1 / -1;
      display: grid;
      grid-template-columns: repeat(3, minmax(120px, 1fr));
      gap: 12px;
      padding-top: 2px;
    }

    .toggle {
      height: 46px;
      display: inline-flex;
      align-items: center;
      gap: 9px;
      padding: 0 13px;
      border: 1px solid var(--line);
      background: var(--panel);
      color: var(--ink);
      font-size: 14px;
      font-weight: 650;
      letter-spacing: 0;
      text-transform: none;
    }

    .toggle input {
      width: 16px;
      height: 16px;
      padding: 0;
      accent-color: var(--accent);
    }

    button {
      height: 46px;
      border: 1px solid var(--accent-dark);
      background: var(--accent);
      color: white;
      padding: 0 18px;
      font: inherit;
      font-weight: 800;
      cursor: pointer;
      transition: transform 140ms ease, background 140ms ease;
      white-space: nowrap;
    }

    button:hover { background: var(--accent-dark); }
    button:active { transform: translateY(1px); }
    button:disabled { opacity: 0.58; cursor: wait; }

    .message {
      min-height: 46px;
      display: flex;
      align-items: center;
      padding: 0 18px 18px;
      color: var(--muted);
      font-size: 14px;
    }

    .message.error { color: var(--warn); }

    .result-bar {
      display: none;
      margin-top: 18px;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: center;
      padding: 14px 16px;
      border: 1px solid var(--line);
      background: var(--panel);
    }

    .result-bar.visible { display: grid; }
    .result-bar strong { display: block; font-size: 15px; }
    .result-bar span { color: var(--muted); font-size: 13px; }

    .download {
      display: inline-flex;
      height: 42px;
      align-items: center;
      justify-content: center;
      padding: 0 14px;
      border: 1px solid var(--ink);
      color: var(--ink);
      text-decoration: none;
      font-weight: 800;
      background: var(--white);
      white-space: nowrap;
    }

    .metrics {
      display: none;
      grid-template-columns: repeat(5, minmax(120px, 1fr));
      gap: 10px;
      margin-top: 18px;
    }

    .metrics.visible { display: grid; }

    .metric {
      padding: 14px;
      border: 1px solid var(--line);
      background: var(--white);
    }

    .metric b {
      display: block;
      font-size: 26px;
      line-height: 1;
      font-variant-numeric: tabular-nums;
    }

    .metric span {
      display: block;
      margin-top: 7px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 750;
      letter-spacing: 0.04em;
      text-transform: uppercase;
    }

    .ops-bar {
      display: none;
      grid-template-columns: minmax(220px, 1fr) 160px repeat(5, auto);
      gap: 10px;
      align-items: center;
      margin-top: 18px;
      padding: 12px;
      border: 1px solid var(--line);
      background: var(--panel);
    }

    .ops-bar.visible { display: grid; }

    .secondary-button {
      border-color: var(--line);
      background: var(--white);
      color: var(--ink);
    }

    .secondary-button:hover {
      background: var(--amber-soft);
      color: var(--ink);
    }

    .accent-button {
      border-color: var(--accent-dark);
      background: var(--accent-soft);
      color: var(--accent-dark);
    }

    .accent-button:hover {
      background: var(--accent);
      color: white;
    }

    .danger-button {
      border-color: #d8b4a6;
      background: #fff4ef;
      color: var(--warn);
    }

    .danger-button:hover {
      background: #ffe8dc;
      color: var(--warn);
    }

    .mini-action {
      display: inline-flex;
      height: auto;
      align-items: center;
      justify-content: center;
      min-height: 30px;
      padding: 5px 9px;
      border: 1px solid var(--line);
      background: var(--paper);
      color: var(--ink);
      text-decoration: none;
      font-size: 12px;
      font-weight: 800;
      white-space: nowrap;
    }

    .action-row {
      display: flex;
      gap: 6px;
      flex-wrap: wrap;
      margin-top: 7px;
    }

    .inline-cell-actions {
      display: flex;
      gap: 6px;
      align-items: center;
    }

    .inline-cell-actions .cell-input {
      min-width: 0;
      flex: 1;
    }

    .icon-action {
      width: 34px;
      min-width: 34px;
      height: 34px;
      padding: 0;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: var(--white);
      color: var(--ink);
      font-size: 13px;
      font-weight: 900;
    }

    .icon-action:hover {
      background: var(--accent-soft);
      color: var(--accent-dark);
    }

    .badge {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      padding: 3px 7px;
      border: 1px solid var(--line);
      background: var(--paper);
      color: var(--muted);
      font-size: 12px;
      font-weight: 750;
      white-space: nowrap;
    }

    .badge.good {
      background: var(--accent-soft);
      color: var(--accent-dark);
      border-color: #badbcf;
    }

    .badge.warn {
      background: var(--amber-soft);
      color: var(--amber);
      border-color: #e8c992;
    }

    .recent {
      display: grid;
      gap: 8px;
      margin-top: 18px;
      color: var(--muted);
      font-size: 13px;
    }

    .recent-list {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .workspace-head {
      display: none;
      grid-template-columns: minmax(0, 1fr) auto;
      gap: 12px;
      align-items: center;
      margin-top: 18px;
      padding: 14px 16px;
      border: 1px solid var(--line);
      background: var(--white);
    }

    .workspace-head.visible { display: grid; }

    .workspace-head strong { display: block; }

    .workspace-head span {
      color: var(--muted);
      font-size: 13px;
    }

    .dirty-dot {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      color: var(--amber);
      font-size: 13px;
      font-weight: 800;
    }

    .dirty-dot::before {
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--amber);
    }

    .table-wrap {
      margin-top: 18px;
      overflow: auto;
      border: 1px solid var(--line);
      background: var(--white);
      max-height: 68vh;
      box-shadow: 0 12px 32px rgba(48, 39, 25, 0.08);
    }

    table {
      width: 100%;
      min-width: 1780px;
      border-collapse: separate;
      border-spacing: 0;
      table-layout: fixed;
      font-size: 13px;
    }

    th, td {
      padding: 7px;
      border-bottom: 1px solid var(--line);
      border-right: 1px solid rgba(221, 215, 203, 0.72);
      text-align: left;
      vertical-align: top;
      background: var(--white);
    }

    th {
      position: sticky;
      top: 0;
      background: var(--panel);
      z-index: 1;
      color: var(--muted);
      font-size: 11px;
      line-height: 1.2;
      letter-spacing: 0.08em;
      text-transform: uppercase;
    }

    tbody tr:hover td { background: #fffaf0; }

    td a {
      color: var(--accent-dark);
      word-break: break-word;
    }

    .empty { color: var(--muted); }

    .cell-input, .cell-select, .cell-textarea {
      width: 100%;
      min-height: 36px;
      border: 1px solid #e2dacb;
      border-radius: 6px;
      background: var(--paper);
      color: var(--ink);
      font: inherit;
      padding: 7px 9px;
      overflow: hidden;
    }

    .cell-textarea {
      height: 48px;
      min-height: 48px;
      max-height: 96px;
      resize: vertical;
      line-height: 1.32;
    }

    .cell-input:focus, .cell-select:focus, .cell-textarea:focus {
      background: var(--white);
      border-color: var(--accent);
      box-shadow: 0 0 0 3px rgba(15, 123, 99, 0.12);
      outline: none;
    }

    .cell-input.url-cell {
      white-space: nowrap;
      text-overflow: ellipsis;
    }

    .readonly-rating {
      display: inline-flex;
      min-height: 34px;
      align-items: center;
      padding: 6px 8px;
      border-radius: 6px;
      background: var(--paper);
      color: var(--muted);
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }

    .table-count {
      padding: 8px 10px;
      color: var(--muted);
      font-size: 12px;
      border-top: 1px solid var(--line);
      background: var(--panel);
    }

    @media (max-width: 920px) {
      header { grid-template-columns: 1fr; }
      form { grid-template-columns: 1fr 1fr; }
      .quick-panel { grid-template-columns: 1fr; }
      .chip-row { justify-content: flex-start; }
      .metrics { grid-template-columns: repeat(2, 1fr); }
      .ops-bar { grid-template-columns: 1fr 1fr; }
      .geo-row { grid-template-columns: 1fr 1fr; }
      .api-row { grid-template-columns: 1fr; }
      button { width: 100%; }
    }

    @media (max-width: 620px) {
      main { width: min(100vw - 22px, 1180px); padding-top: 24px; }
      form { grid-template-columns: 1fr; padding: 14px; }
      .geo-row { grid-template-columns: 1fr; }
      .result-bar.visible { grid-template-columns: 1fr; }
      .metrics { grid-template-columns: 1fr; }
      .ops-bar { grid-template-columns: 1fr; }
      h1 { font-size: 44px; }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <p class="eyebrow">Maps lead operations</p>
        <h1>Lead Gen</h1>
        <p class="subtitle">Find local businesses, score the contact quality, filter weak website leads, and open WhatsApp-ready actions from one desk.</p>
      </div>
      <div class="status-pill" id="keyStatus">Checking API key...</div>
    </header>

    <section class="quick-panel">
      <div>
        <strong>Fast searches</strong>
        <span>One click fills proven local lead searches. Edit anything before running.</span>
      </div>
      <div class="chip-row">
        <button class="chip" type="button" data-industry="manufacturers" data-location="Chennai, Tamil Nadu" data-country="in">Manufacturers</button>
        <button class="chip" type="button" data-industry="clinics" data-location="Chennai, Tamil Nadu" data-country="in">Clinics</button>
        <button class="chip" type="button" data-industry="interior designers" data-location="Chennai, Tamil Nadu" data-country="in">Interiors</button>
        <button class="chip" type="button" data-industry="restaurants" data-location="Chennai, Tamil Nadu" data-country="in">Restaurants</button>
      </div>
    </section>

    <section class="panel">
      <form id="leadForm">
        <label>
          Industry
          <input id="industry" name="industry" type="search" placeholder="dentists, interior designers, cafes" required autofocus>
        </label>

        <label>
          Location
          <input id="location" name="location" type="search" placeholder="Chennai, Tamil Nadu">
        </label>

        <label>
          Country
          <input id="country" name="country" maxlength="2" placeholder="in">
        </label>

        <label>
          Leads
          <select id="maxResults" name="maxResults">
            <option value="20">20</option>
            <option value="40" selected>40</option>
            <option value="60">60</option>
            <option value="100">100</option>
          </select>
        </label>

        <button id="searchButton" type="submit">Search</button>

        <div class="geo-row">
          <label>
            Latitude
            <input id="latitude" name="latitude" type="number" step="any" placeholder="13.0827">
          </label>

          <label>
            Longitude
            <input id="longitude" name="longitude" type="number" step="any" placeholder="80.2707">
          </label>

          <label>
            Radius
            <select id="radiusKm" name="radiusKm">
              <option value="">Use city/area</option>
              <option value="1">1 km</option>
              <option value="2">2 km</option>
              <option value="5">5 km</option>
              <option value="10">10 km</option>
              <option value="25">25 km</option>
              <option value="50">50 km</option>
            </select>
          </label>
        </div>

        <div class="api-row">
          <label>
            SerpApi Key
            <input id="apiKey" name="apiKey" type="password" placeholder="Optional if SERPAPI_KEY is already set">
          </label>

          <label class="toggle">
            <input id="socialScan" name="socialScan" type="checkbox" checked>
            Website social scan
          </label>
        </div>
      </form>
      <div class="message" id="message">Type an industry and location, then search.</div>
    </section>

    <section class="result-bar" id="resultBar">
      <div>
        <strong id="resultTitle">CSV ready</strong>
        <span id="resultMeta"></span>
      </div>
      <a class="download" id="downloadLink" href="#">Download CSV</a>
    </section>

    <section class="metrics" id="metrics"></section>

    <section class="ops-bar" id="opsBar">
      <input id="tableSearch" type="search" placeholder="Filter by name, phone, website, area">
      <select id="leadFilter">
        <option value="all">All leads</option>
        <option value="phone">Has phone</option>
        <option value="mobile_only">Mobile only</option>
        <option value="landline">Landline/non-mobile</option>
        <option value="website_missing">No website</option>
        <option value="website">Has website</option>
        <option value="social">Has social</option>
        <option value="whatsapp">WhatsApp-ready</option>
      </select>
      <button class="secondary-button" id="copyPhones" type="button">Copy phones</button>
      <button class="secondary-button" id="copyWhatsApp" type="button">Copy WhatsApp links</button>
      <button class="accent-button" id="rewriteMessages" type="button">Rewrite messages</button>
      <button class="secondary-button" id="addManualRow" type="button">Add row</button>
      <button class="secondary-button" id="saveWorkspace" type="button">Save table</button>
      <button class="secondary-button" id="exportWorkspace" type="button">Export edited CSV</button>
      <button class="danger-button" id="clearTable" type="button">Clear</button>
    </section>

    <section class="recent" id="recentExports" hidden>
      <strong>Open saved lead tables</strong>
      <div class="recent-list" id="recentList"></div>
    </section>

    <section class="workspace-head" id="workspaceHead">
      <div>
        <strong id="workspaceTitle">Lead table</strong>
        <span id="workspaceMeta">Edit directly in the browser. Save keeps your notes and statuses.</span>
      </div>
      <div class="dirty-dot" id="dirtyState" hidden>Unsaved edits</div>
    </section>

    <section class="table-wrap" id="tableWrap" hidden>
      <table>
        <colgroup id="tableCols"></colgroup>
        <thead>
          <tr id="tableHead"></tr>
        </thead>
        <tbody id="resultsBody"></tbody>
      </table>
      <div class="table-count" id="tableCount"></div>
    </section>
  </main>

  <script>
    const form = document.getElementById("leadForm");
    const message = document.getElementById("message");
    const searchButton = document.getElementById("searchButton");
    const resultBar = document.getElementById("resultBar");
    const resultTitle = document.getElementById("resultTitle");
    const resultMeta = document.getElementById("resultMeta");
    const downloadLink = document.getElementById("downloadLink");
    const resultsBody = document.getElementById("resultsBody");
    const tableWrap = document.getElementById("tableWrap");
    const keyStatus = document.getElementById("keyStatus");
    const metrics = document.getElementById("metrics");
    const opsBar = document.getElementById("opsBar");
    const tableSearch = document.getElementById("tableSearch");
    const leadFilter = document.getElementById("leadFilter");
    const copyPhones = document.getElementById("copyPhones");
    const copyWhatsApp = document.getElementById("copyWhatsApp");
    const rewriteMessages = document.getElementById("rewriteMessages");
    const addManualRow = document.getElementById("addManualRow");
    const saveWorkspace = document.getElementById("saveWorkspace");
    const exportWorkspace = document.getElementById("exportWorkspace");
    const clearTable = document.getElementById("clearTable");
    const recentExports = document.getElementById("recentExports");
    const recentList = document.getElementById("recentList");
    const workspaceHead = document.getElementById("workspaceHead");
    const workspaceTitle = document.getElementById("workspaceTitle");
    const workspaceMeta = document.getElementById("workspaceMeta");
    const dirtyState = document.getElementById("dirtyState");
    const tableCols = document.getElementById("tableCols");
    const tableHead = document.getElementById("tableHead");
    const tableCount = document.getElementById("tableCount");
    let currentRows = [];
    let visibleRows = [];
    let currentFilename = "";
    let dirty = false;
    const columns = [
      { key: "name", label: "Name", type: "text", width: 190 },
      { key: "phone", label: "Phone", type: "text", width: 130 },
      { key: "website", label: "Website", type: "url", cls: "url-cell", width: 210 },
      { key: "lead_status", label: "Status", type: "select", width: 110, options: ["New", "Contacted", "Interested", "Follow-up", "Won", "Not fit"] },
      { key: "deal_value", label: "Value", type: "text", width: 80 },
      { key: "website_problem", label: "Problem", type: "textarea", width: 240 },
      { key: "actions", label: "Actions", type: "actions", width: 170 },
      { key: "outreach_message", label: "Message", type: "textarea", width: 300 },
      { key: "notes", label: "Notes", type: "textarea", width: 220 },
      { key: "address", label: "Location", type: "text", width: 270 },
      { key: "rating", label: "Rating", type: "readonly", width: 80 }
    ];

    function setMessage(text, isError = false) {
      message.textContent = text;
      message.classList.toggle("error", isError);
    }

    function setDirty(value) {
      dirty = value;
      dirtyState.hidden = !dirty;
    }

    function guessWebsiteProblem(row) {
      if (!row.website) return "website illa, customer ku full details clear ah kidaikadhu";
      if (/facebook\.com|instagram\.com/i.test(row.website)) return "website place la social page varudhu, product details clear ah theriyadhu";
      if (!row.phone) return "contact number clear ah illa, customer immediate ah call panna mudiyadhu";
      return row.website_problem || "website/contact details innum clear ah irundha customer call easy ah varum";
    }

    function defaultOutreach(row) {
      const company = String(row.name || "unga business").trim() || "unga business";
      return `Hi Sir, unga company ${company} Google la paathen. Unga website la sila problems irukku, idhunala online la neraya customers miss aagalaam. Oru simple idea irukku. Sollalama?`;
    }

    function normalizeRow(row = {}) {
      const next = { ...row };
      next.lead_status = next.lead_status || "New";
      next.deal_value = next.deal_value || "";
      next.website_problem = next.website_problem || guessWebsiteProblem(next);
      next.outreach_message = next.outreach_message || defaultOutreach(next);
      next.notes = next.notes || "";
      return next;
    }

    function linkOrText(value) {
      if (!value) return '<span class="empty">-</span>';
      const first = String(value).split(" | ")[0];
      if (/^https?:\/\//i.test(first)) {
        return `<a href="${escapeHtml(first)}" target="_blank" rel="noreferrer">${escapeHtml(first)}</a>`;
      }
      return escapeHtml(first);
    }

    function phoneDigits(value) {
      return String(value || "").replace(/\D/g, "");
    }

    function isIndianMobile(value) {
      let digits = phoneDigits(value);
      if (digits.length > 10 && digits.startsWith("0")) digits = digits.slice(1);
      if (digits.length === 12 && digits.startsWith("91")) digits = digits.slice(2);
      return digits.length === 10 && /^[6-9]/.test(digits);
    }

    function whatsappNumber(value) {
      let digits = phoneDigits(value);
      if (digits.length === 10 && /^[6-9]/.test(digits)) return `91${digits}`;
      if (digits.length === 11 && digits.startsWith("0") && /^[6-9]/.test(digits.slice(1))) return `91${digits.slice(1)}`;
      if (digits.length === 12 && digits.startsWith("91") && /^[6-9]/.test(digits.slice(2))) return digits;
      return "";
    }

    function rowSocial(row) {
      return row.instagram || row.facebook || row.linkedin || row.twitter_x || row.youtube || row.tiktok || row.whatsapp || row.other_socials || "";
    }

    function leadStatus(row) {
      const hasPhone = Boolean(row.phone);
      const mobile = isIndianMobile(row.phone);
      const hasWebsite = Boolean(row.website);
      const hasSocial = Boolean(rowSocial(row));
      if (!hasWebsite && hasPhone) return { label: "Website lead", tone: "good" };
      if (hasWebsite && hasPhone && !hasSocial) return { label: "Needs social", tone: "warn" };
      if (mobile) return { label: "WhatsApp-ready", tone: "good" };
      if (hasPhone) return { label: "Phone lead", tone: "" };
      return { label: "Needs contact", tone: "warn" };
    }

    function makeWhatsAppLink(row) {
      const number = whatsappNumber(row.phone);
      if (!number) return "";
      const text = row.outreach_message || defaultOutreach(row);
      return `https://wa.me/${number}?text=${encodeURIComponent(text)}`;
    }

    function escapeHtml(value) {
      return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
    }

    function renderMetrics(summary) {
      const items = [
        ["Total", summary.total],
        ["With phone", summary.with_phone],
        ["WhatsApp-ready", summary.mobile_phone],
        ["No website", summary.missing_website],
        ["With social", summary.with_social]
      ];
      metrics.innerHTML = items.map(([label, value]) => `
        <div class="metric">
          <b>${escapeHtml(value)}</b>
          <span>${escapeHtml(label)}</span>
        </div>
      `).join("");
      metrics.classList.add("visible");
    }

    function summarizeRows(rows) {
      return {
        total: rows.length,
        with_phone: rows.filter((row) => row.phone).length,
        mobile_phone: rows.filter((row) => isIndianMobile(row.phone)).length,
        missing_website: rows.filter((row) => !row.website).length,
        with_social: rows.filter((row) => rowSocial(row)).length
      };
    }

    function applyFilters() {
      const needle = tableSearch.value.trim().toLowerCase();
      const mode = leadFilter.value;
      visibleRows = currentRows.filter((row) => {
        const haystack = [row.name, row.phone, row.website, row.address, row.category, row.description].join(" ").toLowerCase();
        if (needle && !haystack.includes(needle)) return false;
        if (mode === "phone" && !row.phone) return false;
        if (mode === "mobile_only" && !isIndianMobile(row.phone)) return false;
        if (mode === "landline" && (!row.phone || isIndianMobile(row.phone))) return false;
        if (mode === "website_missing" && row.website) return false;
        if (mode === "website" && !row.website) return false;
        if (mode === "social" && !rowSocial(row)) return false;
        if (mode === "whatsapp" && !isIndianMobile(row.phone)) return false;
        return true;
      });
      renderRows(visibleRows);
    }

    function renderTableHead() {
      tableCols.innerHTML = columns.map((column) => `<col style="width:${column.width}px">`).join("");
      tableHead.innerHTML = columns.map((column) => `<th>${escapeHtml(column.label)}</th>`).join("");
    }

    function editableCell(row, rowIndex, column) {
      const value = row[column.key] || "";
      if (column.type === "select") {
        return `<select class="cell-select" data-row="${rowIndex}" data-key="${column.key}">
          ${column.options.map((option) => `<option value="${escapeHtml(option)}" ${value === option ? "selected" : ""}>${escapeHtml(option)}</option>`).join("")}
        </select>`;
      }
      if (column.type === "textarea") {
        return `<textarea rows="2" class="cell-textarea ${column.cls || ""}" data-row="${rowIndex}" data-key="${column.key}">${escapeHtml(value)}</textarea>`;
      }
      if (column.type === "readonly") {
        return row.rating ? `<span class="readonly-rating">${escapeHtml(row.rating)} (${escapeHtml(row.reviews || "0")})</span>` : '<span class="empty">-</span>';
      }
      if (column.key === "phone") {
        return `<div class="inline-cell-actions">
          <input class="cell-input ${column.cls || ""}" data-row="${rowIndex}" data-key="${column.key}" value="${escapeHtml(value)}">
          <button class="icon-action" type="button" title="Copy phone number" data-action="copy-phone" data-row="${rowIndex}">Copy</button>
        </div>`;
      }
      if (column.type === "actions") {
        const status = leadStatus(row);
        const waLink = makeWhatsAppLink(row);
        const websiteAction = row.website ? `<a class="mini-action" href="${escapeHtml(row.website)}" target="_blank" rel="noreferrer">Open site</a>` : '<span class="badge good">No website</span>';
        const whatsappAction = waLink ? `<a class="mini-action" href="${escapeHtml(waLink)}" target="_blank" rel="noreferrer">WhatsApp</a>` : '<span class="badge warn">No mobile</span>';
        return `
          <span class="badge ${status.tone}">${escapeHtml(status.label)}</span>
          <div class="action-row">
            ${websiteAction}
            ${whatsappAction}
            <button class="mini-action" type="button" data-action="copy-message" data-row="${rowIndex}">Copy msg</button>
            <button class="mini-action" type="button" data-action="refresh-message" data-row="${rowIndex}">Rewrite</button>
          </div>
        `;
      }
      return `<input class="cell-input ${column.cls || ""}" data-row="${rowIndex}" data-key="${column.key}" value="${escapeHtml(value)}">`;
    }

    function renderRows(rows) {
      renderTableHead();
      resultsBody.innerHTML = rows.map((row) => {
        const rowIndex = currentRows.indexOf(row);
        return `<tr>${columns.map((column) => `<td>${editableCell(row, rowIndex, column)}</td>`).join("")}</tr>`;
      }).join("");
      tableWrap.hidden = rows.length === 0;
      tableCount.textContent = rows.length ? `Showing ${rows.length} lead${rows.length === 1 ? "" : "s"}. Horizontal scroll is enabled for full details.` : "";
      workspaceHead.classList.toggle("visible", currentRows.length > 0);
    }

    async function loadRecentExports() {
      try {
        const response = await fetch("/api/outputs");
        const data = await response.json();
        const files = data.files || [];
        recentExports.hidden = files.length === 0;
        recentList.innerHTML = files.map((file) => `
          <button class="mini-action" type="button" data-open-file="${escapeHtml(file.name)}">${escapeHtml(file.name)}</button>
          ${file.has_workspace ? '<span class="badge good">saved table</span>' : ""}
          <a class="mini-action" href="${file.download_url}">CSV</a>
        `).join("");
      } catch {
        recentExports.hidden = true;
      }
    }

    recentList.addEventListener("click", async (event) => {
      const button = event.target.closest("button[data-open-file]");
      if (!button) return;
      try {
        const response = await fetch(`/api/load-output?filename=${encodeURIComponent(button.dataset.openFile)}`);
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Could not open table.");
        currentFilename = data.filename;
        currentRows = (data.rows || []).map(normalizeRow);
        visibleRows = currentRows;
        tableSearch.value = "";
        leadFilter.value = "all";
        workspaceTitle.textContent = data.filename;
        workspaceMeta.textContent = "Opened saved CSV as an editable browser table.";
        downloadLink.href = data.download_url;
        resultTitle.textContent = `${currentRows.length} leads opened`;
        resultMeta.textContent = data.filename;
        resultBar.classList.add("visible");
        renderMetrics(data.summary || summarizeRows(currentRows));
        opsBar.classList.add("visible");
        renderRows(currentRows);
        setDirty(false);
        setMessage("Opened as an editable lead table.");
      } catch (error) {
        setMessage(error.message, true);
      }
    });

    async function checkStatus() {
      try {
        const response = await fetch("/api/status");
        const data = await response.json();
        keyStatus.textContent = data.has_env_key ? "SERPAPI_KEY ready" : "Enter API key";
      } catch {
        keyStatus.textContent = "Local server";
      }
    }

    document.querySelectorAll(".chip").forEach((button) => {
      button.addEventListener("click", () => {
        document.getElementById("industry").value = button.dataset.industry || "";
        document.getElementById("location").value = button.dataset.location || "";
        document.getElementById("country").value = button.dataset.country || "";
      });
    });

    tableSearch.addEventListener("input", applyFilters);
    leadFilter.addEventListener("change", applyFilters);

    resultsBody.addEventListener("input", (event) => {
      const target = event.target;
      if (!target.dataset || target.dataset.row === undefined || !target.dataset.key) return;
      const row = currentRows[Number(target.dataset.row)];
      if (!row) return;
      row[target.dataset.key] = target.value;
      setDirty(true);
      renderMetrics(summarizeRows(currentRows));
    });

    resultsBody.addEventListener("change", (event) => {
      const target = event.target;
      if (!target.dataset || target.dataset.row === undefined || !target.dataset.key) return;
      const row = currentRows[Number(target.dataset.row)];
      if (!row) return;
      row[target.dataset.key] = target.value;
      setDirty(true);
      renderMetrics(summarizeRows(currentRows));
      applyFilters();
    });

    resultsBody.addEventListener("click", async (event) => {
      const button = event.target.closest("button[data-action]");
      if (!button) return;
      const row = currentRows[Number(button.dataset.row)];
      if (!row) return;
      if (button.dataset.action === "copy-message") {
        await navigator.clipboard.writeText(row.outreach_message || defaultOutreach(row));
        setMessage("Copied message for this lead.");
      }
      if (button.dataset.action === "copy-phone") {
        await navigator.clipboard.writeText(row.phone || "");
        setMessage(row.phone ? "Copied phone number." : "No phone number in this row.");
      }
      if (button.dataset.action === "refresh-message") {
        row.website_problem = guessWebsiteProblem(row);
        row.outreach_message = defaultOutreach(row);
        setDirty(true);
        applyFilters();
        setMessage("Rewrote message from the latest row details.");
      }
    });

    copyPhones.addEventListener("click", async () => {
      const phones = visibleRows.map((row) => row.phone).filter(Boolean).join("\n");
      await navigator.clipboard.writeText(phones);
      setMessage(`Copied ${phones ? phones.split("\n").length : 0} phone numbers.`);
    });

    copyWhatsApp.addEventListener("click", async () => {
      const links = visibleRows.map(makeWhatsAppLink).filter(Boolean).join("\n");
      await navigator.clipboard.writeText(links);
      setMessage(`Copied ${links ? links.split("\n").length : 0} WhatsApp links.`);
    });

    rewriteMessages.addEventListener("click", () => {
      visibleRows.forEach((row) => {
        row.website_problem = guessWebsiteProblem(row);
        row.outreach_message = defaultOutreach(row);
      });
      setDirty(true);
      applyFilters();
      setMessage(`Rewrote ${visibleRows.length} visible messages with company-specific Tanglish.`);
    });

    addManualRow.addEventListener("click", () => {
      currentRows.unshift(normalizeRow({ name: "", phone: "", website: "", address: "", rating: "", reviews: "" }));
      setDirty(true);
      applyFilters();
      renderMetrics(summarizeRows(currentRows));
      setMessage("Added a blank lead row.");
    });

    clearTable.addEventListener("click", () => {
      currentRows = [];
      visibleRows = [];
      currentFilename = "";
      setDirty(false);
      resultBar.classList.remove("visible");
      metrics.classList.remove("visible");
      opsBar.classList.remove("visible");
      workspaceHead.classList.remove("visible");
      tableWrap.hidden = true;
      resultsBody.innerHTML = "";
      tableCount.textContent = "";
      setMessage("Table cleared.");
    });

    async function saveRows() {
      if (!currentRows.length) return;
      const response = await fetch("/api/save-workspace", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ filename: currentFilename, rows: currentRows })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Save failed.");
      currentFilename = data.filename;
      workspaceTitle.textContent = data.filename;
      setDirty(false);
      loadRecentExports();
      return data;
    }

    saveWorkspace.addEventListener("click", async () => {
      try {
        const data = await saveRows();
        setMessage(`Saved ${data.count} rows in the browser workspace.`);
      } catch (error) {
        setMessage(error.message, true);
      }
    });

    exportWorkspace.addEventListener("click", async () => {
      try {
        const response = await fetch("/api/export-workspace", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ filename: currentFilename, rows: currentRows })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || "Export failed.");
        downloadLink.href = data.download_url;
        resultTitle.textContent = `${data.count} edited leads exported`;
        resultMeta.textContent = data.filename;
        resultBar.classList.add("visible");
        loadRecentExports();
        setMessage("Edited CSV exported. Download link updated.");
      } catch (error) {
        setMessage(error.message, true);
      }
    });

    form.addEventListener("submit", async (event) => {
      event.preventDefault();

      const payload = {
        industry: document.getElementById("industry").value.trim(),
        location: document.getElementById("location").value.trim(),
        country: document.getElementById("country").value.trim().toLowerCase(),
        latitude: document.getElementById("latitude").value.trim(),
        longitude: document.getElementById("longitude").value.trim(),
        radius_km: document.getElementById("radiusKm").value,
        max_results: Number(document.getElementById("maxResults").value),
        api_key: document.getElementById("apiKey").value.trim(),
        social_scan: document.getElementById("socialScan").checked
      };

      resultBar.classList.remove("visible");
      metrics.classList.remove("visible");
      opsBar.classList.remove("visible");
      tableWrap.hidden = true;
      searchButton.disabled = true;
      setMessage("Searching Google Maps and preparing the CSV...");

      try {
        const response = await fetch("/api/search", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload)
        });
        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Search failed.");
        }

        resultTitle.textContent = `${data.count} leads exported`;
        resultMeta.textContent = data.query;
        downloadLink.href = data.download_url;
        resultBar.classList.add("visible");
        currentFilename = data.filename || "";
        workspaceTitle.textContent = currentFilename || "New lead table";
        workspaceMeta.textContent = "Fresh search results. Edit cells, save the table, then export when ready.";
        currentRows = (data.rows || []).map(normalizeRow);
        visibleRows = currentRows;
        tableSearch.value = "";
        leadFilter.value = "all";
        renderMetrics(data.summary || summarizeRows(currentRows));
        opsBar.classList.add("visible");
        renderRows(currentRows);
        setDirty(false);
        loadRecentExports();
        setMessage("Done. Your results are now an editable lead table.");
      } catch (error) {
        setMessage(error.message, true);
      } finally {
        searchButton.disabled = false;
      }
    });

    checkStatus();
    loadRecentExports();
  </script>
</body>
</html>
"""


def safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value.strip()).strip("-")
    return cleaned[:70] or "leads"


def radius_to_ll(latitude: float, longitude: float, radius_km: float) -> str:
    zoom_by_radius = {
        1: 15,
        2: 15,
        5: 14,
        10: 13,
        25: 12,
        50: 11,
    }
    zoom = zoom_by_radius[int(radius_km)]
    return f"@{latitude},{longitude},{zoom}z"


def read_json_body(handler: BaseHTTPRequestHandler) -> dict[str, Any]:
    length = int(handler.headers.get("Content-Length", "0") or 0)
    if length <= 0:
        return {}
    payload = handler.rfile.read(length).decode("utf-8", errors="replace")
    return json.loads(payload)


def send_json(handler: BaseHTTPRequestHandler, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def is_indian_mobile(phone: str) -> bool:
    digits = re.sub(r"\D+", "", phone or "")
    if digits.startswith("0") and len(digits) > 10:
        digits = digits[1:]
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return len(digits) == 10 and bool(re.match(r"^[6-9]", digits))


def has_social(row: dict[str, str]) -> bool:
    return any(
        row.get(key)
        for key in (
            "facebook",
            "instagram",
            "linkedin",
            "twitter_x",
            "youtube",
            "tiktok",
            "whatsapp",
            "other_socials",
        )
    )


def summarize_rows(rows: list[dict[str, str]]) -> dict[str, int]:
    return {
        "total": len(rows),
        "with_phone": sum(1 for row in rows if row.get("phone")),
        "mobile_phone": sum(1 for row in rows if is_indian_mobile(row.get("phone", ""))),
        "with_website": sum(1 for row in rows if row.get("website")),
        "missing_website": sum(1 for row in rows if not row.get("website")),
        "with_social": sum(1 for row in rows if has_social(row)),
        "with_email": sum(1 for row in rows if row.get("emails")),
    }


def list_recent_outputs(limit: int = 8) -> list[dict[str, str]]:
    if not OUTPUT_DIR.exists():
        return []

    files = sorted(
        (path for path in OUTPUT_DIR.glob("*.csv") if path.is_file()),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    recent: list[dict[str, str]] = []
    for path in files[:limit]:
        stat = path.stat()
        recent.append(
            {
                "name": path.name,
                "download_url": f"/outputs/{quote(path.name)}",
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
                "size_kb": str(round(stat.st_size / 1024, 1)),
                "has_workspace": workspace_path(path.name).exists(),
            }
        )
    return recent


def workspace_path(filename: str) -> Path:
    safe_name = Path(filename).name
    return OUTPUT_DIR / f"{safe_name}.workspace.json"


def read_output_rows(filename: str) -> tuple[list[dict[str, str]], bool]:
    safe_name = Path(filename).name
    csv_path = OUTPUT_DIR / safe_name
    if not csv_path.exists() or csv_path.suffix.lower() != ".csv":
        raise FileNotFoundError("CSV file was not found.")

    work_path = workspace_path(safe_name)
    if work_path.exists():
        data = json.loads(work_path.read_text(encoding="utf-8"))
        rows = data.get("rows") if isinstance(data, dict) else None
        if isinstance(rows, list):
            return [{str(k): str(v or "") for k, v in row.items()} for row in rows if isinstance(row, dict)], True

    with open(csv_path, newline="", encoding="utf-8-sig") as csv_file:
        reader = csv.DictReader(csv_file)
        return [
            {str(key): str(value or "") for key, value in row.items()}
            for row in reader
        ], False


def normalize_workspace_rows(rows: Any) -> list[dict[str, str]]:
    if not isinstance(rows, list):
        raise ValueError("Rows must be a list.")
    cleaned: list[dict[str, str]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        cleaned.append({str(key): str(value or "") for key, value in row.items() if not str(key).startswith("_")})
    return cleaned


def fieldnames_for_rows(rows: list[dict[str, str]]) -> list[str]:
    preferred = list(LEAD_GEN.CSV_COLUMNS) + WORKSPACE_COLUMNS
    seen: set[str] = set()
    fieldnames: list[str] = []
    for key in preferred:
        if key not in seen:
            seen.add(key)
            fieldnames.append(key)
    for row in rows:
        for key in row:
            if key not in seen and not key.startswith("_"):
                seen.add(key)
                fieldnames.append(key)
    return fieldnames


def write_dynamic_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with open(path, "w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames_for_rows(rows), extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


class LeadGenHandler(BaseHTTPRequestHandler):
    server_version = "LeadGenUI/1.0"

    def log_message(self, format: str, *args: Any) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), format % args))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/":
            self.send_html()
            return

        if parsed.path == "/favicon.ico":
            self.send_favicon()
            return

        if parsed.path == "/api/status":
            send_json(
                self,
                200,
                {"has_env_key": bool(os.getenv("SERPAPI_KEY") or os.getenv("SERP_API_KEY"))},
            )
            return

        if parsed.path == "/api/outputs":
            send_json(self, 200, {"files": list_recent_outputs()})
            return

        if parsed.path == "/api/load-output":
            params = parse_qs(parsed.query)
            filename = params.get("filename", [""])[0]
            try:
                rows, has_workspace = read_output_rows(filename)
            except Exception as exc:
                send_json(self, 404, {"error": str(exc)})
                return
            safe_name = Path(filename).name
            send_json(
                self,
                200,
                {
                    "filename": safe_name,
                    "rows": rows,
                    "summary": summarize_rows(rows),
                    "has_workspace": has_workspace,
                    "download_url": f"/outputs/{quote(safe_name)}",
                },
            )
            return

        if parsed.path.startswith("/outputs/"):
            self.send_output_file(parsed.path.removeprefix("/outputs/"))
            return

        self.send_error(404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path not in {"/api/search", "/api/save-workspace", "/api/export-workspace"}:
            self.send_error(404)
            return

        try:
            payload = read_json_body(self)
            if parsed.path == "/api/search":
                result = self.handle_search(payload)
            elif parsed.path == "/api/save-workspace":
                result = self.handle_save_workspace(payload)
            else:
                result = self.handle_export_workspace(payload)
        except Exception as exc:
            send_json(self, 400, {"error": str(exc)})
            return

        send_json(self, 200, result)

    def send_favicon(self) -> None:
        svg = b'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="10" fill="#0f7b63"/><path d="M17 18h30v7H25v8h18v7H25v6h23v7H17z" fill="#fffefa"/></svg>'''
        self.send_response(200)
        self.send_header("Content-Type", "image/svg+xml")
        self.send_header("Content-Length", str(len(svg)))
        self.end_headers()
        self.wfile.write(svg)

    def send_html(self) -> None:
        body = HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_output_file(self, filename: str) -> None:
        safe_name = Path(unquote(filename)).name
        path = OUTPUT_DIR / safe_name
        if not path.exists() or path.suffix.lower() != ".csv":
            self.send_error(404)
            return

        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{safe_name}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_save_workspace(self, payload: dict[str, Any]) -> dict[str, Any]:
        rows = normalize_workspace_rows(payload.get("rows"))
        if not rows:
            raise ValueError("No rows to save.")

        filename = Path(str(payload.get("filename") or "")).name
        if not filename or Path(filename).suffix.lower() != ".csv":
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            filename = f"lead-table-{stamp}.csv"

        OUTPUT_DIR.mkdir(exist_ok=True)
        path = workspace_path(filename)
        path.write_text(
            json.dumps(
                {
                    "filename": filename,
                    "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "rows": rows,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        return {
            "filename": filename,
            "count": len(rows),
            "summary": summarize_rows(rows),
        }

    def handle_export_workspace(self, payload: dict[str, Any]) -> dict[str, Any]:
        rows = normalize_workspace_rows(payload.get("rows"))
        if not rows:
            raise ValueError("No rows to export.")

        source_name = safe_filename(Path(str(payload.get("filename") or "lead-table")).stem)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        filename = f"{source_name}-edited-{stamp}.csv"
        OUTPUT_DIR.mkdir(exist_ok=True)
        output_path = OUTPUT_DIR / filename
        write_dynamic_csv(output_path, rows)
        return {
            "filename": filename,
            "count": len(rows),
            "summary": summarize_rows(rows),
            "download_url": f"/outputs/{quote(filename)}",
        }

    def handle_search(self, payload: dict[str, Any]) -> dict[str, Any]:
        industry = str(payload.get("industry") or "").strip()
        location = str(payload.get("location") or "").strip()
        country = str(payload.get("country") or "").strip().lower() or None
        latitude_raw = str(payload.get("latitude") or "").strip()
        longitude_raw = str(payload.get("longitude") or "").strip()
        radius_raw = str(payload.get("radius_km") or "").strip()
        api_key = str(payload.get("api_key") or "").strip()
        max_results = int(payload.get("max_results") or 40)
        social_scan = bool(payload.get("social_scan", True))

        if not industry:
            raise ValueError("Enter an industry to search.")
        if max_results < 1 or max_results > 120:
            raise ValueError("Lead count must be between 1 and 120.")
        if country and not re.fullmatch(r"[a-z]{2}", country):
            raise ValueError("Country must be a two-letter code like in, us, ae, or gb.")

        ll = None
        if latitude_raw or longitude_raw or radius_raw:
            if not latitude_raw or not longitude_raw or not radius_raw:
                raise ValueError("Latitude, longitude, and radius must be filled together.")
            latitude = float(latitude_raw)
            longitude = float(longitude_raw)
            radius_km = float(radius_raw)
            if not -90 <= latitude <= 90:
                raise ValueError("Latitude must be between -90 and 90.")
            if not -180 <= longitude <= 180:
                raise ValueError("Longitude must be between -180 and 180.")
            if radius_km not in {1, 2, 5, 10, 25, 50}:
                raise ValueError("Choose one of the available radius values.")
            ll = radius_to_ll(latitude, longitude, radius_km)

        api_key = api_key or os.getenv("SERPAPI_KEY") or os.getenv("SERP_API_KEY") or ""
        if not api_key:
            raise ValueError("Enter a SerpApi key or set SERPAPI_KEY before starting the server.")

        query = industry
        if location and not ll and location.lower() not in query.lower():
            query = f"{industry} in {location}"

        leads = LEAD_GEN.search_google_maps(
            api_key=api_key,
            query=query,
            location=None,
            ll=ll,
            max_results=max_results,
            language="en",
            country=country,
            timeout=15,
            pause=0.7,
        )

        scraped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows: list[dict[str, str]] = []
        for lead in leads:
            website = str(lead.get("website") or "")
            social_info = {}
            if website and social_scan:
                social_info = LEAD_GEN.extract_social_links(website, 15)
            rows.append(
                LEAD_GEN.lead_to_row(
                    lead,
                    query=query,
                    search_location=location,
                    social_info=social_info,
                    scraped_at=scraped_at,
                )
            )

        OUTPUT_DIR.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        filename = f"{safe_filename(query)}-{stamp}.csv"
        output_path = OUTPUT_DIR / filename
        LEAD_GEN.write_csv(str(output_path), rows)

        return {
            "count": len(rows),
            "query": query,
            "filename": filename,
            "rows": rows,
            "summary": summarize_rows(rows),
            "download_url": f"/outputs/{quote(filename)}",
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the local Lead Gen web UI.")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind. Default: 127.0.0.1")
    parser.add_argument("--port", type=int, default=8765, help="Port to bind. Default: 8765")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    server = ThreadingHTTPServer((args.host, args.port), LeadGenHandler)
    print(f"Lead Gen UI running at http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
