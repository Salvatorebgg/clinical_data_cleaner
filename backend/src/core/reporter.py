from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib import colors
from reportlab.lib.units import cm
from datetime import datetime
import os


class ReportGenerator:
    def generate_pdf(self, clean_report: dict, impute_report: dict, output_path: str):
        doc = SimpleDocTemplate(
            output_path, pagesize=A4,
            rightMargin=2*cm, leftMargin=2*cm,
            topMargin=2*cm, bottomMargin=2*cm
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'Title', parent=styles['Heading1'],
            fontSize=18, alignment=1, spaceAfter=20
        )
        h2 = styles['Heading2']
        h3 = styles['Heading3']
        normal = styles['Normal']

        story = []

        # 标题
        story.append(Paragraph("Clinical Data Cleaning & Imputation Report", title_style))
        story.append(Paragraph(
            f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", normal
        ))
        story.append(Spacer(1, 0.5*cm))

        # 1. 数据概览
        story.append(Paragraph("1. Data Overview", h2))
        story.append(Paragraph(f"Original shape: {clean_report['original_shape']}", normal))
        story.append(Paragraph(f"Cleaned shape: {clean_report['cleaned_shape']}", normal))
        dup = clean_report.get('duplicates_removed', 0)
        if dup:
            story.append(Paragraph(f"Duplicate rows removed: {dup}", normal))
        story.append(Spacer(1, 0.3*cm))

        # 2. 列名映射表
        story.append(Paragraph("2. Column Name Mapping", h2))
        mapping_data = [['Original', 'Mapped']]
        for k, v in clean_report['column_mapping'].items():
            mapping_data.append([str(k), str(v)])
        t = Table(mapping_data, colWidths=[8*cm, 8*cm])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ffb6c1')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTSIZE', (0, 0), (-1, -1), 9),
        ]))
        story.append(t)
        story.append(Spacer(1, 0.3*cm))

        # 3. 清洗步骤
        story.append(PageBreak())
        story.append(Paragraph("3. Cleaning Steps", h2))
        for i, step in enumerate(clean_report['steps'], 1):
            story.append(Paragraph(f"{i}. {step}", normal))
        story.append(Spacer(1, 0.3*cm))

        # 4. 脏数据替换统计
        dirty = clean_report.get('dirty_replacements', 0)
        if dirty:
            story.append(Paragraph("4. Dirty Marker Replacements", h2))
            story.append(Paragraph(f"Total dirty markers replaced with NaN: {dirty}", normal))
            story.append(Spacer(1, 0.3*cm))

        # 5. 单位剥离记录
        unit_log = clean_report.get('unit_extraction', {})
        if unit_log:
            story.append(Paragraph("5. Unit Extraction", h2))
            unit_data = [['Column', 'Unit Detected']]
            for k, v in unit_log.items():
                unit_data.append([str(k), str(v)])
            t = Table(unit_data, colWidths=[8*cm, 8*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ffb6c1')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
            ]))
            story.append(t)
            story.append(Spacer(1, 0.3*cm))

        # 6. 分类变量标准化
        cat_log = clean_report.get('categorical_standardization', {})
        if cat_log:
            story.append(Paragraph("6. Categorical Standardization", h2))
            cat_data = [['Column', 'Values Standardized']]
            for k, v in cat_log.items():
                cat_data.append([str(k), str(v)])
            t = Table(cat_data, colWidths=[8*cm, 8*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ffb6c1')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
            ]))
            story.append(t)
            story.append(Spacer(1, 0.3*cm))

        # 7. 日期解析与逻辑错误
        date_parse_errors = clean_report.get('date_parsing_errors', [])
        date_logic_errors = clean_report.get('date_logic_errors', [])
        if date_parse_errors or date_logic_errors:
            story.append(Paragraph("7. Date Parsing & Logic Validation", h2))
            if date_parse_errors:
                story.append(Paragraph(f"Parsing failures: {len(date_parse_errors)}", h3))
                for err in date_parse_errors[:20]:
                    story.append(Paragraph(
                        f"  • Row {err['row']} [{err['column']}]: {err['value']}", normal
                    ))
                if len(date_parse_errors) > 20:
                    story.append(Paragraph(f"  ... and {len(date_parse_errors)-20} more", normal))
            if date_logic_errors:
                story.append(Paragraph(f"Logic violations: {len(date_logic_errors)}", h3))
                for err in date_logic_errors[:20]:
                    story.append(Paragraph(
                        f"  • Row {err['row']}: {err.get('description', '')}", normal
                    ))
                if len(date_logic_errors) > 20:
                    story.append(Paragraph(f"  ... and {len(date_logic_errors)-20} more", normal))
            story.append(Spacer(1, 0.3*cm))

        # 8. 删除的列
        story.append(Paragraph("8. Dropped Columns (High Missing Rate)", h2))
        if clean_report['dropped_columns']:
            for c in clean_report['dropped_columns']:
                story.append(Paragraph(f"• {c}", normal))
        else:
            story.append(Paragraph("None", normal))
        story.append(Spacer(1, 0.3*cm))

        # 9. 异常值检测
        story.append(Paragraph("9. Outliers Detected", h2))

        # 9a 硬边界
        hard_stats = clean_report.get('hard_boundary_violations', {})
        if hard_stats:
            story.append(Paragraph("9a. Hard Boundary Violations (Physiologically Impossible)", h3))
            hard_data = [['Column', 'Violation Count']]
            for k, v in hard_stats.items():
                hard_data.append([str(k), str(v)])
            t = Table(hard_data, colWidths=[8*cm, 4*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ff9999')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
            ]))
            story.append(t)
            story.append(Spacer(1, 0.2*cm))

        # 9b IQR/Z-score
        outlier_data = [['Column', 'Outlier Count']]
        for k, v in clean_report['outliers_detected'].items():
            outlier_data.append([str(k), str(v)])
        if len(outlier_data) > 1:
            story.append(Paragraph("9b. Statistical Outliers (IQR / Z-score)", h3))
            t = Table(outlier_data, colWidths=[8*cm, 4*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ffb6c1')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTSIZE', (0, 0), (-1, -1), 9),
            ]))
            story.append(t)
        story.append(Spacer(1, 0.3*cm))

        # 10. BMI一致性
        bmi_flags = clean_report.get('bmi_consistency_flags', [])
        if bmi_flags:
            story.append(Paragraph("10. BMI Consistency Flags", h2))
            for f in bmi_flags[:20]:
                story.append(Paragraph(
                    f"  • Row {f['row']}: recorded BMI={f['bmi_recorded']}, "
                    f"calculated={f['bmi_calculated']}", normal
                ))
            if len(bmi_flags) > 20:
                story.append(Paragraph(f"  ... and {len(bmi_flags)-20} more", normal))
            story.append(Spacer(1, 0.3*cm))

        # 11. 插补信息
        story.append(PageBreak())
        story.append(Paragraph("11. Multiple Imputation", h2))
        story.append(Paragraph(f"Method: {impute_report['method']}", normal))
        story.append(Paragraph(f"Number of imputations: {impute_report['n_imputations']}", normal))
        story.append(Paragraph(f"Random seed: {impute_report['random_state']}", normal))
        story.append(Paragraph(f"Total missing before: {impute_report['total_missing_before']}", normal))
        story.append(Paragraph(f"Total missing after: {impute_report['total_missing_after']}", normal))

        cat_imp = impute_report.get('categorical_imputation', {})
        if cat_imp:
            story.append(Paragraph("Categorical imputation details:", h3))
            for col, info in cat_imp.items():
                story.append(Paragraph(
                    f"  • {col}: strategy={info['strategy']}, filled={info['filled_count']}", normal
                ))

        notes = impute_report.get('convergence_notes', [])
        if notes:
            story.append(Paragraph("Convergence / Fallback Notes:", h3))
            for note in notes:
                story.append(Paragraph(f"  • {note}", normal))

        story.append(Spacer(1, 0.3*cm))

        # 12. 描述统计对比（数值列）
        story.append(Paragraph("12. Descriptive Statistics Comparison (Numeric Columns)", h2))
        stats_before = impute_report.get('stats_before', {})
        stats_after = impute_report.get('stats_after', {})
        for col in stats_before:
            story.append(Paragraph(f"<b>{col}</b>", normal))
            before_vals = stats_before[col]
            after_vals = stats_after.get(col, {})
            rows = [['Metric', 'Before', 'After']]
            for metric in ['count', 'mean', 'std', 'min', '25%', '50%', '75%', 'max']:
                b = before_vals.get(metric, '')
                a = after_vals.get(metric, '')
                rows.append([metric, f"{b:.4f}" if isinstance(b, float) else str(b),
                            f"{a:.4f}" if isinstance(a, float) else str(a)])
            tbl = Table(rows, colWidths=[4*cm, 6*cm, 6*cm])
            tbl.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#ffe4e1')),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
            ]))
            story.append(tbl)
            story.append(Spacer(1, 0.2*cm))

        doc.build(story)
        return output_path
