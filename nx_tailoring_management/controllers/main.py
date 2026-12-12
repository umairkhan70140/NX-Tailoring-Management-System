from lxml import html as html_parser
from odoo import http
from odoo.http import request
from odoo.exceptions import MissingError, UserError
from odoo.tools import html_escape


class TailoringReceiptPrintController(http.Controller):

    @http.route(
        '/tailoring/print/<string:receipt_type>/<int:order_id>',
        type='http',
        auth='user',
        readonly=True,
    )
    def print_receipt(self, receipt_type, order_id, **kwargs):
        Order = request.env['tailoring.order']
        order = Order.browse(order_id)
        if not order.exists():
            raise MissingError("Tailoring order not found.")
        order.check_access('read')

        if not order.order_line_ids:
            raise UserError("Please add at least one garment before printing receipts.")

        qweb = request.env['ir.qweb']
        parts = []

        if receipt_type in ('counter', 'all'):
            html = qweb._render('nx_tailoring_management.report_tailoring_counter_receipt', {'docs': order})
            parts.append(('Counter Copy', html))

        if receipt_type in ('customer', 'all'):
            html = qweb._render('nx_tailoring_management.report_tailoring_customer_receipt', {'docs': order})
            parts.append(('Customer Copy', html))

        if receipt_type in ('tailor', 'all'):
            for line in order.order_line_ids:
                if not line.measurement_line_ids:
                    raise UserError(f"Please enter measurements for {line.garment_type_id.display_name}.")
            html = qweb._render('nx_tailoring_management.report_tailoring_tailor_receipt', {'docs': order.order_line_ids})
            parts.append(('Tailor Copy', html))

        if not parts:
            return request.not_found()

        full_html = self._build_printable_document(parts, order, receipt_type)

        return request.make_response(
            full_html,
            headers=[
                ('Content-Type', 'text/html; charset=utf-8'),
                ('Cache-Control', 'no-cache, no-store, must-revalidate'),
                ('Pragma', 'no-cache'),
                ('Expires', '0'),
            ],
        )

    def _build_printable_document(self, parts, order, receipt_type):
        """
        Extract page elements from rendered QWeb reports, wrap in standard
        80mm thermal receipt styles, dynamically compute exact content heights
        to fit the receipt without arbitrary clipping or blank space, add a
        clean screen preview toolbar, and trigger window.print() on load.
        """
        title = html_escape(f"{order.name} - {receipt_type.replace('_', ' ').title()}")
        body_content = []

        for _, html_part in parts:
            document = html_parser.document_fromstring(str(html_part))
            pages = document.xpath(".//div[contains(concat(' ', normalize-space(@class), ' '), ' page ')]")
            if not pages:
                pages = document.xpath('/html/body') or [document]

            if receipt_type == 'all':
                # Size each combined print page around the complete copy. The
                # Tailor report can contribute several garment fragments.
                copy = html_parser.Element('div', {'class': 'page'})
                for page in pages:
                    page.classes.discard('page')
                    copy.append(page)
                pages = [copy]

            for page in pages:
                body_content.append(html_parser.tostring(page, encoding='unicode', method='html', with_tail=False))

        all_pages_html = "\n".join(body_content)

        return f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8"/>
    <meta name="viewport" content="width=device-width, initial-scale=1.0"/>
    <title>{title}</title>
    <style>
        /* Fallback thermal receipt size */
        @page {{
            size: 80mm 160mm;
            margin: 0;
        }}
        @media print {{
            html, body {{
                width: 80mm !important;
                margin: 0 !important;
                padding: 0 !important;
                background: #fff !important;
                color: #000 !important;
                -webkit-print-color-adjust: exact !important;
                print-color-adjust: exact !important;
            }}
            .container, .page {{
                width: 76mm !important;
                max-width: 76mm !important;
                margin: 0 auto !important;
                padding: 1.5mm 0 !important;
                box-sizing: border-box !important;
                break-inside: avoid !important;
                page-break-inside: avoid !important;
            }}
            .page:not(:last-of-type) {{
                break-after: page !important;
                page-break-after: always !important;
            }}
            .page-break {{
                display: none !important;
            }}
            .no-print, .no-print-bar {{
                display: none !important;
            }}
        }}
        @media screen {{
            body {{
                background-color: #525659;
                margin: 0;
                padding: 55px 10px 40px 10px;
                font-family: Arial, Helvetica, sans-serif;
                display: flex;
                flex-direction: column;
                align-items: center;
            }}
            .page {{
                background-color: #fff;
                width: 80mm;
                max-width: 80mm;
                padding: 2mm 3mm;
                box-shadow: 0 4px 15px rgba(0,0,0,0.35);
                margin-bottom: 25px;
                box-sizing: border-box;
            }}
            .no-print-bar {{
                position: fixed;
                top: 0;
                left: 0;
                right: 0;
                background: #212529;
                color: #fff;
                padding: 10px 20px;
                text-align: center;
                z-index: 99999;
                box-shadow: 0 2px 8px rgba(0,0,0,0.3);
                display: flex;
                justify-content: center;
                align-items: center;
                gap: 12px;
            }}
            .no-print-bar button {{
                padding: 7px 18px;
                font-size: 13px;
                font-weight: bold;
                border-radius: 4px;
                border: none;
                cursor: pointer;
            }}
            .btn-print {{
                background-color: #28a745;
                color: #fff;
            }}
            .btn-close {{
                background-color: #6c757d;
                color: #fff;
            }}
            .page-break {{
                display: none;
            }}
        }}
    </style>
    <script>
        function fitThermalReceiptPages() {{
            var pages = document.querySelectorAll('.page');
            if (!pages.length) return;
            var style = document.getElementById('thermal-page-sizes');
            if (!style) {{
                style = document.createElement('style');
                style.id = 'thermal-page-sizes';
                document.head.appendChild(style);
            }}
            var css = '';
            var maxMm = 0;
            pages.forEach(function(page, i) {{
                var rect = page.getBoundingClientRect();
                var hPx = Math.max(page.scrollHeight, page.offsetHeight, rect.height);
                // 96 CSS pixels per inch, 25.4 mm per inch
                var hMm = Math.ceil(hPx * 25.4 / 96) + 4;
                if (hMm > maxMm) maxMm = hMm;
                page.classList.add('thermal-page-' + i);
                css += '@page page-' + i + ' {{ size: 80mm ' + hMm + 'mm; margin: 0; }}\\n';
                css += '.thermal-page-' + i + ' {{ page: page-' + i + ' !important; }}\\n';
            }});
            css += '@page {{ size: 80mm ' + (maxMm || 160) + 'mm; margin: 0; }}\\n';
            style.textContent = css;
        }}

        document.addEventListener('DOMContentLoaded', fitThermalReceiptPages);
        window.addEventListener('load', function() {{
            var fontsReady = document.fonts ? document.fonts.ready : Promise.resolve();
            fontsReady.then(function() {{
                fitThermalReceiptPages();
                setTimeout(function() {{
                    fitThermalReceiptPages();
                    // Embedded documents are printed by the Odoo client action.
                    // A standalone preview owns its own automatic print only.
                    if (window.self === window.top) {{
                        window.focus();
                        window.print();
                    }}
                }}, 350);
            }});
        }});
    </script>
</head>
<body data-tailoring-receipt-ready="1">
    <div class="no-print-bar no-print">
        <button class="btn-print" onclick="window.print()">🖨️ Print Receipt</button>
        <button class="btn-close" onclick="window.close()">✖ Close Window</button>
    </div>
    {all_pages_html}
</body>
</html>"""
