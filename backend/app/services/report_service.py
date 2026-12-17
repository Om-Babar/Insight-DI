import io
import csv
import uuid
from typing import Dict, List, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import text
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

from app.schemas.chatbot import ReportGenerateRequest, BusinessReportData
from app.services.rca_service import RCAService
from app.services.recommendation_service import PrescriptiveEngine
from app.services.adaptive import from_database


class ReportGeneratorService:
    @staticmethod
    def generate_report_data(db: Session, request: ReportGenerateRequest) -> BusinessReportData:
        report_id = f"rpt_{uuid.uuid4().hex[:8]}"
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

        # 1. KPIs
        sql_kpi = """
            SELECT 
                COUNT(order_id) as total_orders,
                ROUND(SUM(total_amount), 2) as total_revenue,
                ROUND(AVG(total_amount), 2) as aov,
                COUNT(DISTINCT customer_id) as total_customers
            FROM orders
        """
        kpi_row = db.execute(text(sql_kpi)).fetchone()
        kpi_dict = {
            "total_orders": kpi_row.total_orders if kpi_row else 0,
            "total_revenue_inr": float(kpi_row.total_revenue or 0.0) if kpi_row else 0.0,
            "aov_inr": float(kpi_row.aov or 0.0) if kpi_row else 0.0,
            "active_customers": kpi_row.total_customers if kpi_row else 0,
        }

        forecast_dict = {}
        forecast_text = ""
        if request.include_forecast or request.forecast_only:
            result = from_database(db, request.horizon_days, scenario=True)
            forecast_dict = {key: result[key] for key in (
                "model_name", "forecast_start_date", "forecast_end_date",
                "total_projected_revenue", "total_lower_bound", "total_upper_bound",
            )}
            forecast_text = (
                f"{result['model_name']} projects INR {result['total_projected_revenue']:,.2f} "
                f"from {result['forecast_start_date']} to {result['forecast_end_date']}. "
                f"Estimated range INR {result['total_lower_bound']:,.2f} to {result['total_upper_bound']:,.2f}. "
            )
        if request.forecast_only:
            return BusinessReportData(
                report_id=report_id, generated_at=now_str, title="Sales forecast",
                executive_summary=forecast_text, revenue_forecast_summary=forecast_dict,
                kpi_scorecard={}, root_cause_findings={}, strategic_recommendations=[], competitive_overview={},
            )

        # 3. RCA Findings
        rca = RCAService.run_root_cause_analysis(db).legacy
        rca_dict = {
            "status": rca.anomaly.status,
            "pct_change": rca.anomaly.percent_change,
            "primary_cause": rca.contributing_factors[0].factor_name if rca.contributing_factors else "Not established",
            "summary": rca.root_cause_summary,
        }

        # 4. Strategic Recommendations
        rec_res = PrescriptiveEngine.generate_recommendations(db)
        recs_list = [
            {
                "title": r.title,
                "priority": r.priority,
                "category": r.category,
                "action": r.action,
                "projected_revenue_lift_inr": r.estimated_revenue_lift_inr,
            }
            for r in rec_res.recommendations[:4]
        ]

        # 5. Competitor Overview
        sql_comp = """
            SELECT 
                c.competitor_name,
                COUNT(c.competitor_id) as matched_skus,
                SUM(CASE WHEN c.competitor_price < p.selling_price THEN 1 ELSE 0 END) as undercuts
            FROM competitors c
            JOIN products p ON c.product_id = p.product_id
            WHERE c.date = (SELECT MAX(date) FROM competitors)
            GROUP BY c.competitor_name
        """
        comp_rows = db.execute(text(sql_comp)).fetchall()
        comp_dict = {
            "competitors_tracked": len(comp_rows),
            "marketplace_breakdown": [
                {"name": r.competitor_name, "matched_skus": r.matched_skus, "undercuts": r.undercuts}
                for r in comp_rows
            ],
        }

        exec_summary = (
            f"InsightDI Executive Report: Enterprise operations generated INR {kpi_dict['total_revenue_inr']:,.2f} "
            f"across {kpi_dict['total_orders']:,} orders. "
            f"{rca_dict['summary']} "
            f"{forecast_text}"
            f"Prioritizing the top {len(recs_list)} prescriptive recommendations is estimated to deliver substantial margin recovery."
        )

        return BusinessReportData(
            report_id=report_id,
            generated_at=now_str,
            title=request.title or "InsightDI Executive Intelligence Report",
            executive_summary=exec_summary,
            kpi_scorecard=kpi_dict,
            revenue_forecast_summary=forecast_dict,
            root_cause_findings=rca_dict,
            strategic_recommendations=recs_list,
            competitive_overview=comp_dict,
        )

    @staticmethod
    def generate_pdf(data: BusinessReportData) -> bytes:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=40,
            leftMargin=40,
            topMargin=40,
            bottomMargin=40,
        )
        styles = getSampleStyleSheet()

        title_style = ParagraphStyle(
            "ReportTitle",
            parent=styles["Heading1"],
            fontSize=22,
            leading=26,
            textColor=colors.HexColor("#1e293b"),
            spaceAfter=10,
        )
        h2_style = ParagraphStyle(
            "ReportH2",
            parent=styles["Heading2"],
            fontSize=14,
            leading=18,
            textColor=colors.HexColor("#0f766e"),
            spaceBefore=14,
            spaceAfter=6,
        )
        body_style = ParagraphStyle(
            "ReportBody",
            parent=styles["Normal"],
            fontSize=10,
            leading=14,
            textColor=colors.HexColor("#334155"),
            spaceAfter=8,
        )

        elements = []

        # Title & Meta
        elements.append(Paragraph(data.title, title_style))
        elements.append(Paragraph(f"<b>Generated:</b> {data.generated_at} | <b>Report ID:</b> {data.report_id}", body_style))
        elements.append(Spacer(1, 10))

        # Executive Summary
        elements.append(Paragraph("Executive Summary", h2_style))
        elements.append(Paragraph(data.executive_summary, body_style))
        elements.append(Spacer(1, 10))

        if not data.kpi_scorecard:
            doc.build(elements)
            return buffer.getvalue()

        # KPI Scorecard Table
        elements.append(Paragraph("Core Business Scorecard", h2_style))
        kpi_table_data = [
            ["Metric", "Value"],
            ["Total Revenue", f"INR {data.kpi_scorecard.get('total_revenue_inr', 0):,.2f}"],
            ["Total Orders", f"{data.kpi_scorecard.get('total_orders', 0):,}"],
            ["Average Order Value (AOV)", f"INR {data.kpi_scorecard.get('aov_inr', 0):,.2f}"],
            ["Active Customer Base", f"{data.kpi_scorecard.get('active_customers', 0):,}"],
        ]
        t = Table(kpi_table_data, colWidths=[200, 300])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f766e")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
            ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f8fafc")),
        ]))
        elements.append(t)
        elements.append(Spacer(1, 14))

        # Strategic Directives Table
        elements.append(Paragraph("Prioritized Strategic Recommendations", h2_style))
        rec_table_data = [["Priority", "Title", "Action", "Projected Lift (INR)"]]
        for r in data.strategic_recommendations:
            rec_table_data.append([
                r.get("priority", "").upper(),
                r.get("title", ""),
                r.get("action", "")[:60] + "...",
                f"INR {r.get('projected_revenue_lift_inr', 0):,.2f}",
            ])
        t_rec = Table(rec_table_data, colWidths=[60, 160, 200, 100])
        t_rec.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ]))
        elements.append(t_rec)

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()

    @staticmethod
    def generate_csv(data: BusinessReportData) -> str:
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow(["InsightDI Intelligence Report Export", data.report_id, data.generated_at])
        writer.writerow([])
        writer.writerow(["Section", "Metric / Attribute", "Value"])

        for k, v in data.kpi_scorecard.items():
            writer.writerow(["KPI Scorecard", k, v])

        for k, v in data.revenue_forecast_summary.items():
            writer.writerow(["Revenue Forecast", k, v])

        for k, v in data.root_cause_findings.items():
            writer.writerow(["Root Cause Analysis", k, v])

        for r in data.strategic_recommendations:
            writer.writerow(["Recommendation", r.get("title"), f"Lift: INR {r.get('projected_revenue_lift_inr')} | Action: {r.get('action')}"])

        return output.getvalue()
