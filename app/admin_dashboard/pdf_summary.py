"""Institutional A4 printable PDF summary generator for CIPHER grievances.

Adapts the design principles of CIPHER's M21 PDF renderer using PyMuPDF (already installed),
SIL OFL NotoSans + NotoSansDevanagari fonts, strict HTML escaping, scrubbed PDF metadata,
and server-side PII masking matching the requesting administrator's clearance.
"""

from __future__ import annotations

import html
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pymupdf

from app.admin_dashboard.schemas import AdminCaseDashboardResponse

_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def _esc(val: Any) -> str:
    if val is None or val == "":
        return "—"
    return html.escape(str(val), quote=True)


def _fmt_dt(dt: datetime | None) -> str:
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%d %b %Y, %H:%M UTC")


def _fmt_hours(hours: float | None) -> str:
    if hours is None:
        return "—"
    if hours < 24:
        return f"{hours:.1f}h"
    return f"{hours / 24.0:.1f}d ({hours:.0f}h)"


def _fmt_pct(prob: float | None) -> str:
    if prob is None:
        return "—"
    return f"{prob * 100:.1f}%"


def _sanitize_meta(value: str) -> str:
    return " ".join(value.replace("\r", " ").replace("\n", " ").split())[:120]


def _build_html(dashboard: AdminCaseDashboardResponse, *, profile_label: str) -> str:
    d = dashboard.detail
    g = d.grievance
    pred = dashboard.resolution_prediction
    pi = dashboard.predictive_intelligence
    comp = dashboard.completeness

    redaction_badge = (
        "RESTRICTED / IDENTITY MASKED" if g.identity_hiding and not d.description else "AUTHORIZED ADMIN COPY"
    )

    # Milestones rows
    milestone_rows = ""
    for ms in pred.predicted_milestones:
        ts_str = _fmt_dt(ms.timestamp_utc)
        target_str = f"+{_fmt_hours(ms.target_hours)}" if ms.target_hours is not None else "—"
        milestone_rows += (
            f"<tr>"
            f"<td><b>{_esc(ms.label)}</b></td>"
            f"<td class='mono'>{_esc(target_str)}</td>"
            f"<td>{_esc(ts_str)}</td>"
            f"<td>{_esc(ms.source.replace('_', ' '))}</td>"
            f"<td><b>{_esc(ms.status.replace('_', ' '))}</b></td>"
            f"</tr>"
        )
    if not milestone_rows:
        milestone_rows = "<tr><td colspan='5'>No milestones available.</td></tr>"

    # Status events rows
    status_rows = ""
    for ev in d.status_events:
        trans = f"{ev.from_state} → {ev.to_state}" if ev.from_state else ev.to_state
        status_rows += (
            f"<tr>"
            f"<td><b>{_esc(trans)}</b></td>"
            f"<td>{_esc(_fmt_dt(ev.created_at))}</td>"
            f"<td>{_esc(ev.reason or '—')}</td>"
            f"</tr>"
        )
    if not status_rows:
        status_rows = "<tr><td colspan='3'>No status transitions recorded yet.</td></tr>"

    # Policy rows
    policy_rows = ""
    for pd in d.policy_history[:10]:
        codes = ", ".join(pd.reason_codes) if pd.reason_codes else "—"
        policy_rows += (
            f"<tr>"
            f"<td><b>{_esc(pd.decision)}</b></td>"
            f"<td>{_esc(_fmt_dt(pd.created_at))}</td>"
            f"<td>{_esc(codes)}</td>"
            f"<td>{_esc(pd.decision_rationale or '—')}</td>"
            f"</tr>"
        )
    if not policy_rows:
        policy_rows = "<tr><td colspan='4'>No policy decisions recorded.</td></tr>"

    # Evidence rows
    ev_rows = ""
    for ev in d.evidence[:15]:
        kb = max(1, round(ev.file_size / 1024))
        ev_rows += (
            f"<tr>"
            f"<td>{_esc(ev.original_filename)}</td>"
            f"<td>{_esc(ev.evidence_type)}</td>"
            f"<td class='mono'>{kb} KB</td>"
            f"<td>{_esc(ev.malware_scan_status)}</td>"
            f"<td>{_esc(_fmt_dt(ev.uploaded_at))}</td>"
            f"</tr>"
        )
    if not ev_rows:
        ev_rows = "<tr><td colspan='5'>No evidence records attached.</td></tr>"

    # Audit rows
    audit_rows = ""
    for au in d.recent_audit[:12]:
        audit_rows += (
            f"<tr>"
            f"<td class='mono'>{_esc(au.event_type)}</td>"
            f"<td>{_esc(au.actor_ref or 'SYSTEM')}</td>"
            f"<td>{_esc(_fmt_dt(au.created_at))}</td>"
            f"</tr>"
        )
    if not audit_rows:
        audit_rows = "<tr><td colspan='3'>No audit events recorded.</td></tr>"

    # Horizon rows
    horizon_html = ""
    if pred.horizon_estimates:
        hrows = ""
        for h in pred.horizon_estimates:
            val = _fmt_pct(h.substantive_resolution_prob) if h.supported else "Withheld (> horizon)"
            ov = _fmt_pct(h.overall_closure_prob) if h.supported else "—"
            hrows += (
                f"<tr>"
                f"<td>{_esc(h.label)}</td>"
                f"<td class='mono'>{_esc(val)}</td>"
                f"<td class='mono'>{_esc(ov)}</td>"
                f"</tr>"
            )
        horizon_html = (
            "<h3>Resolution Probability by Horizon (Research Preview)</h3>"
            "<table><thead><tr><th>Horizon</th><th>Substantive Resolution</th><th>Any Closure</th></tr></thead>"
            f"<tbody>{hrows}</tbody></table>"
        )

    prio_label = pi.priority_assessment.recommended_priority if pi else (g.priority or "UNASSESSED")
    sla_label = pi.sla_risk.risk_state if pi else g.sla_status
    median_label = (
        _fmt_hours(pred.actual_resolution_hours)
        if pred.is_terminal and pred.actual_resolution_hours is not None
        else (
            _fmt_hours(pred.derived_p50_median_hours)
            if pred.derived_p50_median_hours is not None
            else pred.availability.replace("_", " ")
        )
    )
    elapsed_label = _fmt_hours(pred.elapsed_hours)
    dup_info = (
        f"{g.duplicate_link.relationship_type} (Root: {g.duplicate_link.root_incident_id})"
        if g.duplicate_link
        else "None linked"
    )
    narrative_text = d.description or "Narrative redacted under identity-protection policy."

    return f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @font-face {{
    font-family: "NotoDeva";
    src: url("NotoSansDevanagari-Regular.ttf");
    font-weight: normal;
  }}
  @font-face {{
    font-family: "NotoDeva";
    src: url("NotoSansDevanagari-Bold.ttf");
    font-weight: bold;
  }}
  @font-face {{
    font-family: "NotoSans";
    src: url("NotoSans-Regular.ttf");
    font-weight: normal;
  }}
  @font-face {{
    font-family: "NotoSans";
    src: url("NotoSans-Bold.ttf");
    font-weight: bold;
  }}
  body {{
    font-family: "NotoSans", "NotoDeva", sans-serif;
    font-size: 9pt;
    color: #17283E;
    line-height: 1.4;
  }}
  .banner {{
    background-color: #17283E;
    color: #FFFFFF;
    padding: 12pt 14pt;
    border-bottom: 3pt solid #B38B52;
    margin-bottom: 12pt;
  }}
  .banner-kicker {{
    font-size: 7pt;
    color: #E5D4B8;
    letter-spacing: 1px;
    text-transform: uppercase;
  }}
  .banner-title {{
    font-size: 15pt;
    font-weight: bold;
    margin: 2pt 0 3pt 0;
  }}
  .banner-meta {{
    font-size: 8pt;
    color: #CBD5E1;
  }}
  h2 {{
    font-size: 10.5pt;
    color: #17283E;
    border-bottom: 1pt solid #B38B52;
    padding-bottom: 2pt;
    margin: 12pt 0 5pt 0;
  }}
  h3 {{
    font-size: 9pt;
    color: #17283E;
    margin: 8pt 0 4pt 0;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 8pt;
    font-size: 7.8pt;
  }}
  th {{
    background-color: #F4F1EA;
    color: #17283E;
    text-align: left;
    font-weight: bold;
    padding: 4pt 5pt;
    border: 0.5pt solid #D8D2C5;
  }}
  td {{
    padding: 4pt 5pt;
    border: 0.5pt solid #E5E0D5;
    vertical-align: top;
  }}
  .kpi-table td {{
    width: 25%;
    background-color: #F8F7F3;
    padding: 6pt 7pt;
    border: 0.5pt solid #D8D2C5;
  }}
  .kpi-label {{
    font-size: 6.5pt;
    color: #536170;
    text-transform: uppercase;
  }}
  .kpi-val {{
    font-size: 11.5pt;
    font-weight: bold;
    color: #17283E;
    margin-top: 2pt;
  }}
  .box {{
    background-color: #F8F7F3;
    border: 0.5pt solid #D8D2C5;
    padding: 7pt 9pt;
    margin-bottom: 8pt;
    font-size: 8.3pt;
  }}
  .notice {{
    background-color: #FBF5EA;
    border-left: 3pt solid #B38B52;
    padding: 5pt 8pt;
    font-size: 7.5pt;
    color: #5C4319;
    margin: 6pt 0 8pt 0;
  }}
  .mono {{
    font-family: monospace;
    font-size: 7.4pt;
  }}
</style>
</head>
<body>
  <div class="banner">
    <div class="banner-kicker">CIPHER • Criminal Intelligence, Processing, Handling &amp; Evidence Response</div>
    <div class="banner-title">Grievance Case Summary: {_esc(g.grievance_id)}</div>
    <div class="banner-meta">
      Domain: {_esc(g.primary_domain or 'UNCLASSIFIED')} &nbsp;|&nbsp;
      Status: {_esc(g.status_label)} &nbsp;|&nbsp;
      Profile: {_esc(profile_label)} &nbsp;|&nbsp;
      {_esc(redaction_badge)} &nbsp;|&nbsp;
      Generated: {_esc(_fmt_dt(dashboard.generated_at))}
    </div>
  </div>

  <table class="kpi-table">
    <tr>
      <td>
        <div class="kpi-label">{'Actual Duration' if pred.is_terminal else 'Elapsed Time'}</div>
        <div class="kpi-val">{_esc(elapsed_label if not pred.is_terminal else median_label)}</div>
      </td>
      <td>
        <div class="kpi-label">{'Final Outcome' if pred.is_terminal else 'Predicted Median (P50)'}</div>
        <div class="kpi-val">{_esc('Resolved' if pred.is_terminal else median_label)}</div>
      </td>
      <td>
        <div class="kpi-label">Priority &amp; SLA State</div>
        <div class="kpi-val">{_esc(prio_label)} • {_esc(sla_label)}</div>
      </td>
      <td>
        <div class="kpi-label">Completeness</div>
        <div class="kpi-val">{comp.score_pct}% ({comp.passed_count}/{comp.total_count})</div>
      </td>
    </tr>
  </table>

  <h2>1. Case Overview &amp; Classification</h2>
  <table>
    <tbody>
      <tr><th style="width:22%">Grievance Reference</th><td class="mono">{_esc(g.grievance_id)}</td><th style="width:22%">Submitted On</th><td>{_esc(_fmt_dt(g.created_at))}</td></tr>
      <tr><th>Domain / Category</th><td>{_esc(g.primary_domain or 'UNCLASSIFIED')} — {_esc(g.category)}</td><th>Subcategory</th><td class="mono">{_esc(g.subcategory_code or '—')}</td></tr>
      <tr><th>Channel / Language</th><td>{_esc(g.originating_channel)} / {_esc(g.language)}</td><th>Location</th><td>{_esc(g.location or 'Not provided / Masked')}</td></tr>
      <tr><th>Assigned Owner</th><td>{_esc(g.assigned_officer_label or 'Unassigned')}</td><th>Duplicate Link</th><td>{_esc(dup_info)}</td></tr>
      <tr><th>Flags</th><td colspan="3">
        Emergency: {'YES' if g.is_emergency else 'No'} &nbsp;|&nbsp;
        Sensitive: {'YES' if g.sensitivity_flag else 'No'} &nbsp;|&nbsp;
        Human Review Required: {'YES' if g.human_review_required else 'No'} &nbsp;|&nbsp;
        NCRP Readiness: {_esc(comp.ncrp_readiness_status.replace('_', ' '))}
      </td></tr>
    </tbody>
  </table>

  <h3>AI / Case Summary</h3>
  <div class="box">{_esc(g.summary or 'Summary unavailable.')}</div>

  <h3>Complaint Narrative</h3>
  <div class="box">{_esc(narrative_text)}</div>

  <h2>2. Case Journey &amp; Predicted Resolution Timeline</h2>
  <div class="notice">
    <b>Notice:</b> Predicted milestones from the calibrated v2_1 engine are research-preview estimates (SYNTHETIC_CALIBRATED_V2) and are <b>not</b> statutory SLA promises. Active department SLA configs are currently unconfigured where indicated.
  </div>
  <table>
    <thead>
      <tr>
        <th style="width:30%">Milestone</th>
        <th style="width:12%">Target</th>
        <th style="width:22%">Timestamp (UTC)</th>
        <th style="width:18%">Source</th>
        <th style="width:18%">Status</th>
      </tr>
    </thead>
    <tbody>{milestone_rows}</tbody>
  </table>

  {horizon_html}

  <h2>3. Status Transition History ({len(d.status_events)})</h2>
  <table>
    <thead>
      <tr>
        <th style="width:28%">Transition</th>
        <th style="width:22%">Timestamp (UTC)</th>
        <th style="width:50%">Reason / Note</th>
      </tr>
    </thead>
    <tbody>{status_rows}</tbody>
  </table>

  <h2>4. Policy Decisions &amp; Safeguards ({len(d.policy_history)})</h2>
  <table>
    <thead>
      <tr>
        <th style="width:22%">Decision</th>
        <th style="width:20%">Timestamp</th>
        <th style="width:26%">Reason Codes</th>
        <th style="width:32%">Rationale</th>
      </tr>
    </thead>
    <tbody>{policy_rows}</tbody>
  </table>

  <h2>5. Evidence Metadata ({len(d.evidence)})</h2>
  <table>
    <thead>
      <tr>
        <th style="width:34%">Filename</th>
        <th style="width:16%">Type</th>
        <th style="width:10%">Size</th>
        <th style="width:18%">Scan Status</th>
        <th style="width:22%">Uploaded (UTC)</th>
      </tr>
    </thead>
    <tbody>{ev_rows}</tbody>
  </table>

  <h2>6. Recent Immutable Audit Log ({len(d.recent_audit)})</h2>
  <table>
    <thead>
      <tr>
        <th style="width:35%">Event Type</th>
        <th style="width:40%">Actor Reference</th>
        <th style="width:25%">Timestamp (UTC)</th>
      </tr>
    </thead>
    <tbody>{audit_rows}</tbody>
  </table>
</body>
</html>
"""


def render_case_summary_pdf(
    dashboard: AdminCaseDashboardResponse,
    *,
    profile_label: str,
) -> bytes:
    """Render an already-authorized and redacted AdminCaseDashboardResponse to A4 PDF bytes."""
    html_content = _build_html(dashboard, profile_label=profile_label)
    story = pymupdf.Story(html=html_content, archive=pymupdf.Archive(str(_FONTS_DIR)))

    mediabox = pymupdf.paper_rect("a4")
    content_rect = mediabox + (30, 28, -30, -34)

    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    more = True
    while more:
        device = writer.begin_page(mediabox)
        more, _ = story.place(content_rect)
        story.draw(device)
        writer.end_page()
    writer.close()

    doc = pymupdf.open(stream=buf.getvalue(), filetype="pdf")
    total_pages = len(doc)
    gid = _sanitize_meta(dashboard.detail.grievance.grievance_id)
    for i, page in enumerate(doc, start=1):
        # Clean institutional footer with page count & disclaimer
        y = mediabox.height - 20
        page.draw_line(pymupdf.Point(30, y - 6), pymupdf.Point(mediabox.width - 30, y - 6), color=(0.82, 0.80, 0.76), width=0.6)
        page.insert_text(
            pymupdf.Point(30, y + 4),
            f"CIPHER Platform — {gid}  |  {_sanitize_meta(profile_label)}",
            fontsize=7,
            color=(0.39, 0.45, 0.52),
        )
        page.insert_text(
            pymupdf.Point(mediabox.width / 2 - 58, y + 4),
            "NOT AN OFFICIALLY SIGNED RECORD",
            fontsize=6.8,
            color=(0.55, 0.42, 0.20),
        )
        page.insert_text(
            pymupdf.Point(mediabox.width - 78, y + 4),
            f"Page {i} of {total_pages}",
            fontsize=7,
            color=(0.39, 0.45, 0.52),
        )

    doc.set_metadata(
        {
            "title": _sanitize_meta(f"CIPHER Case Summary - {gid}"),
            "author": "CIPHER Platform",
            "subject": _sanitize_meta(f"Grievance Summary ({profile_label})"),
            "creator": "CIPHER Printable Summary Engine",
            "producer": "PyMuPDF",
            "keywords": "CIPHER, Grievance Summary, Printable Report",
        }
    )
    out = doc.tobytes(garbage=4, deflate=True)
    doc.close()
    return out
